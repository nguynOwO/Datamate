"""CPU baseline: inference never reads answer labels."""
import argparse,calendar,csv,hashlib,itertools,json,math,re,sqlite3,time,unicodedata,zipfile
from collections import Counter
from datetime import date,datetime,timedelta
from decimal import Decimal,ROUND_HALF_UP,InvalidOperation
from pathlib import Path
from xml.etree import ElementTree as ET
import pandas as pd
VERSION="0.3.0"
from analytics import plan_analytics,execute_analytics,identity,plan_group_filter,execute_group_filter
NS="{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
def norm(x):
    s=unicodedata.normalize("NFD",str(x or "").lower().replace("đ","d"))
    return re.sub(r"\s+"," ","".join(c for c in s if unicodedata.category(c)!="Mn")).strip()
def key(x): return re.sub(r"[^a-z0-9]","",norm(x))
def blank(x): return x is None or str(x).strip()=="" or (isinstance(x,float) and math.isnan(x))
def money(x):
    if blank(x): return None
    if isinstance(x,(int,float)): return Decimal(str(x))
    s=norm(x).replace(" ",""); mult=Decimal(1)
    embedded=re.fullmatch(r"([+-]?\d+)tr(\d{1,3})",s)
    if embedded:
        whole=Decimal(embedded[1]); fraction=Decimal(embedded[2])*Decimal(10)**(6-len(embedded[2]))
        return whole*1000000+(fraction if whole>=0 else -fraction)
    if s.endswith("tr"): s=s[:-2]; mult=Decimal(1000000)
    elif s.endswith("k"): s=s[:-1]; mult=Decimal(1000)
    s=re.sub(r"(vnd|dong|d)$","",s); s=re.sub(r"[^\d,.\-+]","",s)
    if "," in s and "." in s:
        s=s.replace(",","") if s.rfind(".")>s.rfind(",") else s.replace(".","").replace(",",".")
    elif "," in s or "." in s:
        sep="," if "," in s else "."; parts=s.split(sep)
        s=s.replace(sep,"") if len(parts)>2 or (len(parts[-1])==3 and mult==1) else s.replace(sep,".")
    try: return Decimal(s)*mult
    except InvalidOperation: return None
def quantity(x):
    if blank(x):return None
    if isinstance(x,(int,float,Decimal)):return Decimal(str(x))
    # Unit labels may contain numbers: "1 bao 25kg" is one bag, not 125.
    m=re.fullmatch(r"\s*([+-]?\d+(?:[.,]\d+)*)\s*(?:[^\d\s.,+\-/].*)?",str(x))
    return money(m[1]) if m else None

def parse_date(x,year=None):
    if blank(x): return None
    if isinstance(x,datetime): return x.date()
    if isinstance(x,date): return x
    if isinstance(x,(int,float)) or re.fullmatch(r"\d{5}(?:\.\d+)?",str(x)):
        n=float(x)
        if 20000<n<80000: return date(1899,12,30)+timedelta(days=int(n))
    s=norm(x); m=re.match(r"(\d{4})-(\d{1,2})-(\d{1,2})",s)
    if m:
        try: return date(*map(int,m.groups()))
        except ValueError: return None
    s=re.sub(r"\s+thg\s+","/",s); s=re.sub(r"(\d)/(\d{1,2})\s+(\d{4})",r"\1/\2/\3",s)
    m=re.match(r"(\d{1,2})[/-](\d{1,2})(?:[/-](\d{4}))?",s)
    if m:
        d,mo,y=m.groups()
        try: return date(int(y or year),int(mo),int(d))
        except (ValueError,TypeError): return None
    return None
ALIASES={
"oid":["Mã hóa đơn","Mã đơn hàng","Mã đơn","MaHoaDon","Order ID","Mã chứng từ","Mã bill","Mã GD","Mã giao dịch","Số CT"],
"date":["Ngày","Ngày bán","Ngày đặt hàng","Ngày giao dịch","NgayBan","Ngày tháng","Ngày mua","Ngày lập","NgayLap","Thời gian","ngay_ban"],
"status":["Trạng thái","Trạng thái đơn","Trạng thái đơn hàng","Trạng thái xử lý","Tình trạng","TinhTrang","Tình trạng đơn","Status","Kết quả","Xử lý","Ghi chú TT"],
"amount":["Thành tiền","Thanh tien","Thành tiền (đ)","TriGia","Trị giá","Amount","T.Tiền","Tiền bán"],
"header_amount":["Tổng tiền hàng","TongTienHang","Tiền hàng trước giảm","Tien hang"],
"qty":["Số lượng","SL","SoLuong","Số lượng sản phẩm","Số lượng bán","SL bán","Sluong","Slg","S.L","Số lượng hàng"],
"base_qty":["Số lượng quy đổi","SLQuyDoi","Số lượng lẻ","SL cơ bản","Quy ra ĐV lẻ","SL quy đổi","SL lẻ"],
"product":["Tên hàng","Tên hàng hóa","Tên sản phẩm","Tên SP","TenHang","Nội dung","Mặt hàng","Sản phẩm","Hàng bán","Chi tiết hàng"],
"pid":["Mã hàng","Mã hàng hóa","Mã SKU","MaHangHoa","Mã sản phẩm","Mã mặt hàng","ID SP","Mã hàng bán"],
"customer":["Tên khách hàng","Khách hàng","Tên KH","Tên khách","TenKH","Đối tác","Bên mua","Khách hàng (tên)"],
"cid":["Mã KH","Mã khách hàng","MaKhachHang","Customer ID","Mã KH mua","Mã khách mua","Số KH"],
"unit":["Đơn vị tính","ĐVT","DVT","DonVi","DonViTinh","Đơn vị (tính)"]}
ALIASES.update({
"product_group":["Nhóm hàng", "Nhóm hàng hóa", "Nhóm hàng(3 Cấp)", "Loại sản phẩm"],
"unit_cost":["Giá vốn","GiaVon","Giá vốn đơn vị"],
"employee":["Người bán","Nhân viên","Mã nhân viên","Nhân viên bán hàng"],
"factor":["Hệ số","Hệ số QĐ","Tỉ lệ quy đổi","Quy đổi"],
"large_unit":["ĐV lớn","ĐV nhập","Đơn vị quy đổi"],
"small_unit":["ĐV nhỏ","Đơn vị gốc","Đơn vị cơ bản"],
})
LOOKUP={key(v):k for k,vs in ALIASES.items() for v in vs}
def description_role(desc):
    d=norm(desc)
    for prefix,role in [("nhom hang","product_group"),("gia von","unit_cost"),("nhan vien","employee"),("nguoi ban","employee"),("ma don","oid"),("ngay ban","date"),("trang thai don","status"),("thanh tien sau giam","amount"),("so luong da doi","base_qty"),("so luong","qty"),("ten hang","product"),("ma hang","pid"),("ten khach","customer"),("ma khach","cid"),("don vi tinh","unit")]:
        if d.startswith(prefix): return role
def readme_mappings(text):
    result={}; current=None
    for line in text.splitlines():
        m=re.match(r"## Cột trong \x60([^\x60]+)\x60",line)
        if m: current=m[1]; result[current]={}; continue
        if line.startswith("## "): current=None
        m=re.match(r"- \*\*(.+?)\*\*:\s*(.*)",line)
        if current and m:
            role=description_role(m[2])
            if role: result[current][key(m[1])]=role
    return result
def excel_rows(z,path,strings):
    with z.open(path) as h:
        for _,e in ET.iterparse(h,events=("end",)):
            if e.tag!=NS+"row": continue
            values=[]
            for c in e.findall(NS+"c"):
                ref=c.attrib.get("r","A1"); letters=re.match(r"[A-Z]+",ref).group(); col=0
                for a in letters: col=col*26+ord(a)-64
                while len(values)<col: values.append(None)
                t=c.attrib.get("t"); v=c.find(NS+"v"); value=v.text if v is not None else None
                if t=="s" and value is not None: value=strings[int(value)]
                elif t=="inlineStr": value="".join(x.text or "" for x in c.iter(NS+"t"))
                elif t not in ("str","e","b") and value is not None:
                    try: value=float(value); value=int(value) if value.is_integer() else value
                    except ValueError: pass
                values[col-1]=value
            yield values
            e.clear()
def tables(path):
    for f in sorted(path.iterdir()):
        if f.suffix==".csv":
            with f.open(encoding="utf-8-sig",newline="") as h:
                sample=h.read(8192); h.seek(0)
                try: dialect=csv.Sniffer().sniff(sample,delimiters=",;\t")
                except csv.Error: dialect=csv.excel
                yield f.name,"",csv.reader(h,dialect)
        elif f.suffix==".xlsx":
            with zipfile.ZipFile(f) as z:
                strings=[]
                if "xl/sharedStrings.xml" in z.namelist():
                    root=ET.fromstring(z.read("xl/sharedStrings.xml"))
                    strings=["".join(t.text or "" for t in si.iter(NS+"t")) for si in root]
                rels={e.attrib["Id"]:e.attrib["Target"] for e in ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))}
                for sh in ET.fromstring(z.read("xl/workbook.xml")).find(NS+"sheets"):
                    rid=sh.attrib["{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"]
                    target=rels[rid]; target=target.lstrip("/") if target.startswith("/") else "xl/"+target
                    yield f.name,sh.attrib["name"],excel_rows(z,target,strings)
        elif f.suffix==".sqlite":
            c=sqlite3.connect(f.resolve().as_uri()+"?mode=ro",uri=True)
            try:
                for (name,) in c.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name").fetchall():
                    if name.startswith("sqlite_"): continue
                    safe=name.replace('"','""'); cur=c.execute(f'SELECT * FROM "{safe}"')
                    yield f.name,name,itertools.chain([[x[0] for x in cur.description]],cur)
            finally: c.close()
def load_business(path):
    readme=(path/"README.md").read_text(encoding="utf-8") if (path/"README.md").exists() else ""
    maps=readme_mappings(readme); lineparts=[]; headerparts=[]; inventory=[]; conversions=[]; catalogs=[]
    for filename,sheet,rows in tables(path):
        known={**LOOKUP,**maps.get(filename,{})}; preview=list(itertools.islice(rows,20)); best=None
        for i,row in enumerate(preview):
            roles={}
            for j,col in enumerate(row):
                role=known.get(key(col))
                if role and role not in roles: roles[role]=j
            if len(roles)>=3 and (best is None or len(roles)>len(best[1])): best=(i,roles)
        if best is None: continue
        # Conversion tables can use informal product labels absent in sales schemas.
        if "factor" in best[1] and "product" not in best[1] and "pid" not in best[1]:
            for j,col in enumerate(preview[best[0]]):
                if key(col) in {"hang","tenmon"}: best[1]["product"]=j
        idx,roles=best; linegrain="qty" in roles and ("product" in roles or "pid" in roles)
        if linegrain and "amount" not in roles:
            for j,c in enumerate(preview[idx]):
                if key(c) in {"tongtien","tong","tien"}: roles["amount"]=j; break
        isline=linegrain and "amount" in roles and ("date" in roles or "oid" in roles)
        isheader=not linegrain and {"date","status","oid"}<=roles.keys()
        if not (isline or isheader):
            if {"pid","product"}<=roles.keys() and not ({"date","oid","qty"}&roles.keys()):
                for raw in itertools.chain(preview[idx+1:],rows):
                    catalogs.append({k:raw[j] if j<len(raw) else None for k,j in roles.items()})
                continue
            if "factor" in roles and ("product" in roles or "pid" in roles):
                for raw in itertools.chain(preview[idx+1:],rows):
                    conversions.append({k:raw[j] if j<len(raw) else None for k,j in roles.items()})
            continue
        tag=key(filename+" "+sheet)
        if any(x in tag for x in ["nhaphang","phieunhap","chitietnhap","sogiaohang"]): continue
        ym=re.search(r"(20\d{2})",sheet); year=int(ym[0]) if ym else None; records=[]
        for raw in itertools.chain(preview[idx+1:],rows):
            raw=list(raw)
            if not any(not blank(x) for x in raw): continue
            nonempty=[x for x in raw if not blank(x)]
            if len(nonempty)==1 and re.match(r"^(ghi chu|tong cong|cong cuoi|tong so)",norm(nonempty[0])): continue
            rec={k:(raw[j] if j<len(raw) else None) for k,j in roles.items()}
            if blank(rec.get("oid")) and blank(rec.get("qty")) and any(re.match(r"^(tong ngay|tong thang|tong cong|cong cuoi|ghi chu|cong$|tong$)",norm(v)) for v in raw if isinstance(v,str)): continue
            if key(rec.get("oid")) in {"tong","tongcong","mahoadon","madonhang"}: continue
            if "date" in roles: rec["date"]=parse_date(rec.get("date"),year)
            rec["_raw_signature"]=hashlib.sha256(json.dumps(raw,ensure_ascii=False,default=str).encode()).hexdigest()
            rec["_source"]=filename+"::"+sheet; records.append(rec)
        frame=pd.DataFrame(records)
        if frame.empty: continue
        inventory.append({"file":filename,"sheet":sheet,"rows":len(frame),"kind":"lines" if isline else "orders","roles":list(roles)})
        (lineparts if isline else headerparts).append(frame)
    lines=pd.concat(lineparts,ignore_index=True) if lineparts else pd.DataFrame()
    headers=pd.concat(headerparts,ignore_index=True) if headerparts else pd.DataFrame()
    for df in [lines,headers]:
        if df.empty: continue
        for field in ["oid","status","customer","cid"]:
            if field in df: df[field]=df[field].map(lambda x:None if blank(x) else str(x).strip())
        if "oid" in df:
            df["oid"]=df.groupby("_source",sort=False)["oid"].ffill()
            for field in ["date","status","customer","cid","employee"]:
                if field in df: df[field]=df.groupby("oid",sort=False)[field].ffill()
            df.drop_duplicates(["oid","_raw_signature"],inplace=True); df.dropna(subset=["oid"],inplace=True)
    if not headers.empty:
        headers=headers.dropna(subset=["date"])
        check=headers.groupby("oid").agg({"date":"nunique","status":"nunique"})
        if ((check["date"]>1)|(check["status"]>1)).any(): raise ValueError("Conflicting order headers")
        headers=headers.drop_duplicates("oid")
    if not lines.empty and not {"date","status"}<=set(lines.columns):
        if headers.empty: raise ValueError("Line items lack order date/status")
        keep=[c for c in ["oid","date","status","customer","cid","employee"] if c in headers and (c=="oid" or c not in lines)]
        lines=lines.merge(headers[keep],on="oid",how="left",validate="many_to_one")
    source=lines if not lines.empty else headers
    if source.empty or not {"date","status"}<=set(source.columns): raise ValueError("No supported sales ledger")
    source=source.copy().dropna(subset=["date"])
    for col in ["amount","header_amount","qty","base_qty","unit_cost"]:
        if col in source: source[col]=source[col].map(quantity if col in ("qty","base_qty") else money)
    def state(x):
        s=norm(x)
        if re.search(r"\bhuy\b|\bcancel(?:led|ed)?\b|khong giao duoc",s): return "cancel"
        if re.search(r"tra hang|doi tra|return|refund|hoan tra|tra lai|hang tra ve|hoan hang",s): return "return"
        if re.search(r"hoan thanh|thanh cong|cho giao|dang gui|da giao|da lay|xong|^ok$|completed|delivered|dang giao|dang van chuyen|shipping|dang xu ly|da duyet|dat hang",s): return "valid"
        return "unknown"
    source["_state"]=source["status"].map(state)
    if "qty" in source: source.loc[source["qty"].map(lambda x:x is not None and x<0),"_state"]="return"
    if "oid" in source:
        states=source.groupby("oid")["_state"].agg(lambda x:"return" if "return" in set(x) else "cancel" if "cancel" in set(x) else "unknown" if "unknown" in set(x) else "valid")
        source["_state"]=source["oid"].map(states)
        source["date"]=source.groupby("oid")["date"].transform("min")
    if (source["_state"]=="unknown").any(): raise ValueError("Unrecognized sales status: "+str(source.loc[source["_state"]=="unknown","status"].value_counts().head().to_dict()))
    amount="amount" if "amount" in source else "header_amount"
    if amount not in source: raise ValueError("Revenue line amounts unavailable")
    if source[amount].isna().any(): raise ValueError("Unparsed revenue amount: "+str(source.loc[source[amount].isna()].head(3).to_dict("records")))
    source["_revenue"]=source[amount]
    # Explicit converted quantities take priority. Otherwise use the business's own
    # conversion table/README, never infer pack sizes from a product's name.
    factors={}
    for c in conversions:
        product=c.get("pid") if not blank(c.get("pid")) else c.get("product")
        unit=c.get("large_unit") if not blank(c.get("large_unit")) else c.get("unit")
        f=money(c.get("factor"))
        if not blank(product) and not blank(unit) and f is not None and f>0:
            factors[(identity(product),identity(unit))]=f
    for line in readme.splitlines():
        m=re.match(r"\s*-\s+(.+?):\s*1\s+(.+?)\s*=\s*([0-9.,]+)\s+(.+?)\s*$",line)
        if m:
            f=money(m[3])
            if f is not None and f>0:factors[(identity(m[1]),identity(m[2]))]=f
    if "base_qty" in source:source["_base_qty"]=source["base_qty"]
    elif "qty" in source and "unit" in source and ("pid" in source or "product" in source):
        source["_base_qty"]=None
        entity="pid" if "pid" in source else "product"
        for (p,u),indices in source.groupby([entity,"unit"],dropna=False).groups.items():
            if blank(p) or blank(u):continue
            factor=factors.get((identity(p),identity(u)),Decimal(1))
            source.loc[indices,"_base_qty"]=source.loc[indices,"qty"]*factor
    if catalogs:
        cat=pd.DataFrame(catalogs)
        join="pid" if "pid" in source and "pid" in cat else "product"
        if join in source and join in cat:
            cat=cat.dropna(subset=[join]).copy()
            cat["_join"]=cat[join].map(identity)
            for field in ["product","product_group"]:
                if field not in cat or field==join:continue
                mapping={}
                for entity,group in cat.dropna(subset=[field]).groupby("_join"):
                    values=group[field].map(identity).unique()
                    if len(values)==1:mapping[entity]=group.iloc[0][field]
                mapped=source[join].map(lambda x:mapping.get(identity(x)))
                source[field]=source[field].fillna(mapped) if field in source else mapped
    end=source["date"].max()
    m=re.search(r"c[oó] đến hết (\d{1,2}/\d{1,2}/\d{4})",readme)
    if m: end=parse_date(m[1])
    return source,{"tables":inventory,"rows":len(source),"coverage_start":str(source["date"].min()),"coverage_end":str(end),"has_order_id":"oid" in source,"revenue_field":amount}
def month_end(y,m): return date(y,m,calendar.monthrange(y,m)[1])
def period(q,today):
    s=norm(q); s=re.sub(r"\b(hnay|hn)\b","hom nay",s); s=re.sub(r"\b(hqua|hqa)\b","hom qua",s); s=re.sub(r"\bthg\b","thang",s)
    patterns=[
        (r"\btu dau nam(?: (?:toi|den) (?:het )?(?:hom nay|nay))?\b",lambda m:(date(today.year,1,1),today)),
        (r"\b(?:tu dau )?thang nay(?: (?:toi|den) (?:het )?hom nay)?\b",lambda m:(today.replace(day=1),today)),
        (r"\btuan (?:truoc|roi)\b",lambda m:(today-timedelta(days=today.weekday()+7),today-timedelta(days=today.weekday()+1))),
        (r"\btuan nay\b",lambda m:(today-timedelta(days=today.weekday()),today)),
        (r"\bhom qua\b",lambda m:(today-timedelta(days=1),today-timedelta(days=1))),
        (r"\bhom nay\b",lambda m:(today,today)),
        (r"\b(\d+) ngay (?:gan nhat|vua qua)\b",lambda m:(today-timedelta(days=int(m[1])-1),today)),
        (r"\bthang (\d{1,2})(?:/| nam |[- ])(20\d{2})\b",lambda m:(date(int(m[2]),int(m[1]),1),month_end(int(m[2]),int(m[1])))),
        (r"\bquy (\d)(?:/| nam |[- ])(20\d{2})\b",lambda m:(date(int(m[2]),(int(m[1])-1)*3+1,1),month_end(int(m[2]),int(m[1])*3))),
        (r"\bngay (\d{1,2})/(\d{1,2})/(20\d{2})\b",lambda m:(date(int(m[3]),int(m[2]),int(m[1])),)*2)]
    for pat,fn in patterns:
        m=re.search(pat,s)
        if m:
            try: bounds=fn(m)
            except (ValueError,OverflowError): return None
            if bounds[0]>bounds[1]: return None
            return (*bounds,(s[:m.start()]+" "+s[m.end():]).strip())
    return None
FILLER=set("cho minh toi hoi giup gium xem check voi nhe nha a ah vay z nhi nhiu nhieu bn bnhiu bao tong cong ca cua hang shop tiem quan trong vao la duoc dc da co thi tinh ra nay het tu den mot tien dong vnd ban thu ve".split())
def plan_question(question,as_of):
    question=norm(question)
    for old,new in [("dthu","doanh thu"),("doanhthu","doanh thu"),("revenue","doanh thu"),("thg","thang"),("trc","truoc"),("hnay","hom nay"),("nhiu","nhieu")]:
        question=re.sub(r"\b"+old+r"\b",new,question)
    # Remove only an explicit comparison period; all remaining tokens are checked below.
    comparison=None
    compare=re.search(r"\b(?:so voi|so vs|so|hon hay kem) (cung ky nam (?:truoc|ngoai)|(?:cung ky )?thang (?:lien )?truoc(?: do)?)\b",question)
    if compare and re.search(r"%|phan tram",question):
        comparison=compare[1]
        question=question[:compare.start()]+" "+question[compare.end():]
    p=period(question,date.fromisoformat(as_of))
    if not p: return None,"unsupported_time"
    start,end,s=p; s=re.sub(r"\bdthu\b","doanh thu",s); s=re.sub(r"\bdoanhthu\b","doanh thu",s)
    analytical=plan_analytics(s,start,end,FILLER)
    if analytical and not comparison: return analytical,None
    if comparison:
        if start.day!=1 or start.year!=end.year or start.month!=end.month:
            return None,"unsupported_comparison_period"
        if "nam" in comparison:
            y,m=start.year-1,start.month
        else:
            prev=start-timedelta(days=1); y,m=prev.year,prev.month
        # MTD comparison uses matching days; explicit full months use the whole prior month.
        full=end==month_end(start.year,start.month) and "thang nay" not in question
        other_end=month_end(y,m) if full else date(y,m,min(end.day,calendar.monthrange(y,m)[1]))
        extra=set(re.findall(r"[a-z0-9]+",s))-(FILLER|set("doanh thu tang hay giam thay doi phan tram so voi vs hon kem may".split()))
        if extra or "doanh thu" not in s: return None,"unsupported_comparison_scope"
        return {"metric":"revenue_growth","start":str(start),"end":str(end),"compare_start":str(date(y,m,1)),"compare_end":str(other_end),"type":"percent"},None
    if re.search(r"\bngay nao\b",s) and re.search(r"\bnhat\b",s) and re.search(r"doanh thu|ban",s):
        metric="peak_revenue_day"; allowed="ngay nao doanh thu cao lon nhat nhieu dat xet theo"
    elif re.search(r"(?:ti le|ty le|phan tram|%)",s) and re.search(r"huy",s):
        metric="cancel_rate"; allowed="ti ty le phan tram don hang bi huy"
    elif re.search(r"(?:trung binh|binh quan)",s) and re.search(r"don",s):
        metric="aov"; allowed="gia tri trung binh binh quan moi don hang doanh thu"
    elif re.search(r"huy",s) and re.search(r"don",s):
        metric="cancel_count"; allowed="so dem may don hang bi huy"
    elif re.search(r"\bdon\b",s) and re.search(r"so|bao|may|dem",s):
        metric="order_count"; allowed="so dem may don hang"
    elif re.search(r"doanh thu|ban.*(?:tien|nhieu)|thu.*(?:tien|nhieu)",s):
        metric="revenue"; allowed="doanh thu"
    else: return None,"unsupported_metric"
    extra=set(re.findall(r"[a-z0-9]+",s))-(FILLER|set(allowed.split()))
    if extra:
        filtered=plan_group_filter(s,start,end)
        if filtered:return filtered,None
        return None,"unsupported_filter:"+",".join(sorted(extra))
    return {"metric":metric,"start":str(start),"end":str(end),"type":"date" if metric=="peak_revenue_day" else "percent" if metric=="cancel_rate" else "number"},None
def execute_plan(plan,df,metadata):
    start=date.fromisoformat(plan["start"]); end=date.fromisoformat(plan["end"])
    if end<date.fromisoformat(metadata["coverage_start"]) or start>date.fromisoformat(metadata["coverage_end"]):
        return {"type":"unanswerable","reason":"Requested period wholly outside data coverage"}
    sub=df[(df["date"]>=start)&(df["date"]<=end)]; metric=plan["metric"]; valid=sub[sub["_state"]=="valid"]
    if metric in ("rank","gross_profit"):return execute_analytics(plan,valid,metadata)
    if metric=="group_revenue":return execute_group_filter(plan,df,valid,FILLER)
    if metric=="revenue_growth":
        cstart=date.fromisoformat(plan["compare_start"]); cend=date.fromisoformat(plan["compare_end"])
        if cend<date.fromisoformat(metadata["coverage_start"]) or cstart>date.fromisoformat(metadata["coverage_end"]):
            return {"type":"unanswerable","reason":"Comparison period wholly outside data coverage"}
        prev=df[(df["date"]>=cstart)&(df["date"]<=cend)&(df["_state"]=="valid")]
        before=sum(prev["_revenue"],Decimal(0)); after=sum(valid["_revenue"],Decimal(0))
        if before==0: return {"type":"abstain","reason":"Zero comparison denominator"}
        return {"type":"percent","answer":float(((after-before)*100/before).quantize(Decimal(".01"),rounding=ROUND_HALF_UP))}
    if metric=="peak_revenue_day":
        totals=valid.groupby("date")["_revenue"].sum()
        if totals.empty: return {"type":"abstain","reason":"No valid sales to rank"}
        winners=totals[totals==totals.max()]
        if len(winners)!=1: return {"type":"abstain","reason":"Ambiguous top day"}
        return {"type":"date","answer":str(winners.index[0])}
    if metric=="revenue":
        return {"type":"number","answer":int(sum(valid["_revenue"],Decimal(0)).quantize(Decimal(1),rounding=ROUND_HALF_UP))}
    if not metadata["has_order_id"]: return {"type":"abstain","reason":"Reliable order identifiers unavailable"}
    orders=sub.drop_duplicates("oid"); count=int((orders["_state"]=="valid").sum()); cancelled=int((orders["_state"]=="cancel").sum())
    if metric=="order_count": value=count
    elif metric=="cancel_count": value=cancelled
    elif metric=="cancel_rate":
        if not len(orders): return {"type":"abstain","reason":"Zero denominator"}
        value=float((Decimal(cancelled)*100/Decimal(len(orders))).quantize(Decimal(".01"),rounding=ROUND_HALF_UP))
    elif metric=="aov":
        if not count: return {"type":"abstain","reason":"Zero denominator"}
        value=int((sum(valid["_revenue"],Decimal(0))/count).quantize(Decimal(1),rounding=ROUND_HALF_UP))
    else: return {"type":"abstain","reason":"Unsupported metric"}
    return {"type":plan["type"],"answer":value}
def read_jsonl(path): return [json.loads(x) for x in Path(path).read_text(encoding="utf-8-sig").splitlines() if x.strip()]
def run(split,output,logs,cache=None,businesses=None):
    split=Path(split); output=Path(output); output.parent.mkdir(parents=True,exist_ok=True); logs=Path(logs); logs.mkdir(parents=True,exist_ok=True)
    questions=read_jsonl(split/"questions.jsonl")
    if businesses: questions=[q for q in questions if q["business_id"] in businesses]
    questions.sort(key=lambda q:(q["business_id"],q["id"])); started=time.perf_counter(); stats=Counter(); audit={}
    with output.open("w",encoding="utf-8") as out,(logs/"questions.jsonl").open("w",encoding="utf-8") as log:
        for business,group in itertools.groupby(questions,key=lambda q:q["business_id"]):
            group=list(group); plans={q["id"]:plan_question(q["question"],q["as_of_date"]) for q in group}
            df=None; meta={}; error=None; tload=time.perf_counter()
            if any(p for p,e in plans.values()):
                try:
                    source=split/"data"/business
                    fingerprint=hashlib.sha256(json.dumps([VERSION,str(source.resolve()),[(str(f.relative_to(source)),f.stat().st_size,f.stat().st_mtime_ns) for f in sorted(source.rglob("*")) if f.is_file()]]).encode()).hexdigest()
                    cached=Path(cache)/(fingerprint+".pkl") if cache else None
                    if cached and cached.exists(): df,meta=pd.read_pickle(cached)
                    else:
                        df,meta=load_business(source)
                        if cached:
                            cached.parent.mkdir(parents=True,exist_ok=True); pd.to_pickle((df,meta),cached)
                except Exception as exc: error=f"{type(exc).__name__}: {exc}"
            audit[business]={"load_seconds":round(time.perf_counter()-tload,3),"error":error,**meta}
            for q in group:
                t=time.perf_counter(); plan,reason=plans[q["id"]]
                if not plan: answer={"type":"abstain"}
                elif error: answer={"type":"abstain"}; reason="ingestion_error:"+error
                else:
                    try: answer=execute_plan(plan,df,meta); reason=answer.pop("reason",None)
                    except Exception as exc: answer={"type":"abstain"}; reason=f"execution_error:{exc}"
                result={"id":q["id"],**answer}
                out.write(json.dumps(result,ensure_ascii=False)+"\n"); out.flush()
                log.write(json.dumps({"id":q["id"],"business_id":business,"question":q["question"],"plan":plan,"final_answer":result,"elapsed_seconds":round(time.perf_counter()-t,6),"reason":reason},ensure_ascii=False)+"\n")
                log.flush()
                stats[answer["type"]]+=1
            print(business,dict(stats),error or "",flush=True)
    (logs/"ingestion.json").write_text(json.dumps(audit,ensure_ascii=False,indent=2),encoding="utf-8")
    result={"version":VERSION,"questions":len(questions),"outputs":dict(stats),"elapsed_seconds":round(time.perf_counter()-started,3)}
    (logs/"run.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
    return result
if __name__=="__main__":
    a=argparse.ArgumentParser(); a.add_argument("--data",default="/data"); a.add_argument("--output",default="/result/submission.jsonl"); a.add_argument("--logs",default="/result/logs"); a.add_argument("--cache",default=None,help="Trusted local cache only.")
    a.add_argument("--split-file"); a.add_argument("--partition",choices=["development","validation"],default="development"); args=a.parse_args()
    businesses=set(json.loads(Path(args.split_file).read_text())[args.partition]) if args.split_file else None
    print(json.dumps(run(args.data,args.output,args.logs,args.cache,businesses),indent=2))

