"""Validated analytical plans. No labels, model calls, or business-specific branches."""
import re,unicodedata
from decimal import Decimal,ROUND_HALF_UP

def identity(value):
    s=unicodedata.normalize('NFC',str(value)).lower()
    return ' '.join(''.join(c if c.isalnum() or c.isspace() else ' ' for c in s).split())

def plan_analytics(s,start,end,filler):
    words=set(re.findall(r'[a-z0-9]+',s))
    common=set('gi chi j ha e coi liet ke danh sach top nhung nao ai nhat nhieu chi tieu mua mat san pham sp mon chay hot don hang lan doanh thu tong tien so theo tinh xet cao lon gioi loi lai gop ban khach nhan vien la duoc'.split())
    nmatch=re.search(r'\b(?:top\s+)?(\d+)\s+(?:mat hang|san pham|sp|mon|hang|khach)',s)
    n=int(nmatch[1]) if nmatch else 1
    if not 1<=n<=100: return None
    if nmatch: words.discard(nmatch[1])
    if words-(set(filler)|common): return None
    rank=bool(re.search(r'\bnhat\b|\btop\b',s))
    dimension=None; measure=None
    if rank:
        if re.search(r'\bnhan vien\b',s): dimension='employee';measure='revenue'
        elif re.search(r'\bkhach\b',s) or (re.search(r'\bai\b',s) and 'mua' in words):
            dimension='customer';measure='orders' if ('don' in words or 'lan' in words) else 'revenue'
        elif re.search(r'\b(?:mat hang|san pham|sp|mon|hang)\b',s):
            dimension='product'
            measure='profit' if re.search(r'\bloi\b|\blai gop\b',s) else 'revenue' if 'doanh thu' in s or 'tien' in words else 'quantity'
        if dimension:
            return {'metric':'rank','dimension':dimension,'measure':measure,'k':n,'start':str(start),'end':str(end),'type':'list' if nmatch else 'string'}
    if not rank and re.search(r"\blai gop\b",s):
        return {"metric":"gross_profit","start":str(start),"end":str(end),"type":"number"}
    return None

def plan_group_filter(s,start,end):
    if "nhom" not in s or "doanh thu" not in s:return None
    return {"metric":"group_revenue","question_scope":s,"start":str(start),"end":str(end),"type":"percent" if re.search(r"%|phan tram|ti trong|ty trong",s) else "number"}

def query_identity(value):
    s=unicodedata.normalize('NFD',identity(value).replace('đ','d'))
    return ''.join(c for c in s if unicodedata.category(c)!='Mn')

def execute_group_filter(plan,all_rows,valid,filler):
    if 'product_group' not in all_rows:return abstain('Product groups unavailable')
    if all_rows['product_group'].isna().any():return abstain('Incomplete product group mapping')
    s=query_identity(plan['question_scope'])
    candidates=[]
    for group in all_rows['product_group'].dropna().unique():
        name=query_identity(group)
        pattern=r'\bnhom(?: hang)? '+re.escape(name)+r'\b'
        if re.search(pattern,s):candidates.append((name,pattern))
    if not candidates:return abstain('Group not grounded in catalog')
    longest=max(len(x[0]) for x in candidates)
    candidates=[x for x in candidates if len(x[0])==longest]
    if len(candidates)!=1:return abstain('Ambiguous product group')
    name,pattern=candidates[0];remaining=re.sub(pattern,' ',s,count=1)
    allowed=set(filler)|set('doanh thu nhom hang chiem phan tram ti ty trong dong gop nha thuoc'.split())
    if set(remaining.split())-allowed:return abstain('Unsupported conditions after group binding')
    selected=valid[valid['product_group'].map(query_identity)==name]
    total=sum(selected['_revenue'],Decimal(0))
    plan['resolved_group']=name
    if plan['type']=='percent':
        denominator=sum(valid['_revenue'],Decimal(0))
        if not denominator:return abstain('Zero revenue denominator')
        return {'type':'percent','answer':float((total*100/denominator).quantize(Decimal('.01'),rounding=ROUND_HALF_UP))}
    return {'type':'number','answer':int(total.quantize(Decimal(1),rounding=ROUND_HALF_UP))}

def abstain(reason): return {'type':'abstain','reason':reason}

def execute_analytics(plan,valid,metadata):
    if plan['metric']=='gross_profit':
        if 'unit_cost' not in valid or 'qty' not in valid or valid[['unit_cost','qty']].isna().any().any():return abstain('Line cost unavailable')
        amount=sum(valid['_revenue']-valid['qty']*valid['unit_cost'],Decimal(0))
        return {'type':'number','answer':int(amount.quantize(Decimal(1),rounding=ROUND_HALF_UP))}
    dimension=plan['dimension'];measure=plan['measure'];df=valid.copy()
    if df.empty: return abstain('No candidates to rank')
    if dimension=='product':
        if 'product' not in df or df['product'].isna().any():return abstain('Product names needed to exclude service lines')
        if 'pid' in df:
            if df['pid'].isna().any():return abstain('Partial product codes')
            df['_entity']=df['pid'].astype(str).str.strip()
        else:
            if df['product'].isna().any():return abstain('Partial product names')
            df['_entity']=df['product'].map(identity)
        if 'product' in df:
            df=df[~df['product'].map(identity).eq('phí phục vụ')]
        if df.empty:return abstain('No merchandise candidates')
    elif dimension=='customer':
        if 'cid' in df:
            df=df[df['cid'].notna() & df['cid'].astype(str).str.strip().ne('')].copy()
            df['_entity']=df['cid'].astype(str).str.strip()
        elif 'customer' in df:
            df=df[df['customer'].notna()].copy();df['_entity']=df['customer'].map(identity)
            df=df[~df['_entity'].isin(['','khách lẻ','khach le','khách vãng lai','khach vang lai','kl','lẻ','le'])]
        else:return abstain('Customer identity unavailable')
    else:
        if 'employee' not in df:return abstain('Employee field unavailable')
        if df['employee'].isna().any():return abstain('Partial employee field')
        df['_entity']=df['employee'].astype(str).str.strip()
    if df.empty:return abstain('No identified candidates')
    if measure=='quantity':
        if '_base_qty' not in df or df['_base_qty'].isna().any():return abstain('Unit conversion not established')
        amounts=df.groupby('_entity')['_base_qty'].sum()
    elif measure=='profit':
        if 'unit_cost' not in df or 'qty' not in df or df[['unit_cost','qty']].isna().any().any():return abstain('Line cost unavailable')
        df['_profit']=df['_revenue']-df['qty']*df['unit_cost'];amounts=df.groupby('_entity')['_profit'].sum()
    elif measure=='orders':
        if 'oid' not in df:return abstain('Order identifiers unavailable')
        amounts=df.groupby('_entity')['oid'].nunique()
    else: amounts=df.groupby('_entity')['_revenue'].sum()
    # Codes are the authoritative identity and also the tie-breaker. If no code,
    # use normalized names without stripping Vietnamese accents.
    ranked=sorted(amounts.index,key=lambda x:(-amounts[x],x))[:plan['k']]
    output=[]
    code='pid' if dimension=='product' else 'cid' if dimension=='customer' else 'employee'
    name='product' if dimension=='product' else 'customer'
    for entity in ranked:
        rows=df[df['_entity']==entity]
        if code in df:output.append(str(rows.iloc[0][code]).strip())
        else:output.append(str(rows.iloc[0][name]).strip())
    if not output:return abstain('No ranked output')
    return {'type':plan['type'],'answer':output if plan['type']=='list' else output[0]}
