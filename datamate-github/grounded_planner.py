"""Ground common question variants in actual sales data; no labels or model required."""
import re
from datetime import date
from baseline import plan_question,period,FILLER
from analytics import query_identity

def normalize_question(question):
    s=question
    for pattern,replacement in [(r'\bthangs\b','tháng'),(r'\bhuyr\b','hủy'),(r'\btir\b','tỉ'),(r'\bnaof\b','nào')]:
        s=re.sub(pattern,replacement,s,flags=re.I)
    s=re.sub(r'trung bình trên (?:một|1) đơn','trung bình mỗi đơn',s,flags=re.I)
    return s

def grounded_plan(question,as_of,df=None):
    q=normalize_question(question)
    p,error=plan_question(q,as_of)
    if p:return p,'grammar'
    if df is None or 'product' not in df:return None,None
    bounds=period(q,date.fromisoformat(as_of))
    if not bounds:return None,None
    start,end,rest=bounds
    text=query_identity(rest)
    units={'ly':'ly','cai':'cái','chai':'chai','lon':'lon','goi':'gói','vien':'viên','kg':'kg','bao':'bao','hop':'hộp','thung':'thùng','m3':'m3','m2':'m2','dia':'đĩa','phan':'phần','cuon':'cuộn'}
    match=re.search(r'\b(?:bao nhieu|bnhiu|bn|may|nhieu) ('+'|'.join(units)+r')\b',text)
    if not match:return None,None
    names={}
    for name in df['product'].dropna().unique():names.setdefault(query_identity(name),str(name))
    found=[name for name in names if name and re.search(r'(?<!\w)'+re.escape(name)+r'(?!\w)',text)]
    if not found:return None,None
    # Prefer the whole product name over a substring, but reject two distinct mentions.
    longest=max(found,key=len)
    if any(name not in longest for name in found):return None,None
    remaining=re.sub(r'(?<!\w)'+re.escape(longest)+r'(?!\w)',' ',text)
    remaining=re.sub(r'\b(?:bao nhieu|bnhiu|bn|may|nhieu) '+match[1]+r'\b',' ',remaining)
    allowed=set(FILLER)|set('mat hang san pham sp mon total so luong'.split())
    if set(remaining.split())-allowed:return None,None
    return {'metric':'quantity','unit':units[match[1]],'start':str(start),'end':str(end),'type':'number','filters':[{'field':'product','value':names[longest]}]},'quantity'
