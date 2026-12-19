"""Local scoring approximation of published rules, NOT the official scorer."""
import argparse,json,math,re,unicodedata
from collections import Counter,defaultdict
from decimal import Decimal,ROUND_HALF_UP
from pathlib import Path
from baseline import read_jsonl
def normalize_string(x):
    s=unicodedata.normalize("NFC",x).lower()
    return " ".join("".join(c if c.isalnum() or c.isspace() else " " for c in s).split())
def numeric(x): return type(x) in (int,float) and math.isfinite(x)
def number_match(a,b,percent=False):
    if not (numeric(a) and numeric(b)): return False
    if percent:
        return Decimal(str(a)).quantize(Decimal(".01"),rounding=ROUND_HALF_UP)==Decimal(str(b)).quantize(Decimal(".01"),rounding=ROUND_HALF_UP)
    return abs(a-b)<=1e-7  # floating-point noise only; never a relative monetary tolerance
def atom(a,b,aliases=None):
    if isinstance(b,str):
        return isinstance(a,str) and normalize_string(a) in {normalize_string(x) for x in [b]+(aliases or []) if isinstance(x,str)}
    return number_match(a,b)
def correct(pred,ref):
    t=ref["type"]
    if pred.get("type")!=t: return False
    a=pred.get("answer"); b=ref.get("answer"); aliases=ref.get("alias",[])
    if t=="unanswerable": return True
    if t in ("number","percent"): return number_match(a,b,t=="percent")
    if t=="boolean": return type(a) is bool and a==b
    if t=="date": return type(a) is str and a==b
    if t=="string": return atom(a,b,aliases)
    if t=="list":
        if not isinstance(a,list) or len(a)!=len(b): return False
        return all(atom(x,y,aliases[i] if i<len(aliases) and isinstance(aliases[i],list) else []) for i,(x,y) in enumerate(zip(a,b)))
    if t=="table":
        if not isinstance(a,dict) or not isinstance(a.get("columns"),list) or not isinstance(a.get("rows"),list): return False
        ac=a["columns"]; bc=b["columns"]
        if len(ac)!=len(bc) or len(a["rows"])!=len(b["rows"]): return False
        if not all(isinstance(x,str) for x in ac): return False
        an=[normalize_string(x) for x in ac]; bn=[normalize_string(x) for x in bc]
        indices=[an.index(x) for x in bn] if len(set(an))==len(an) and set(an)==set(bn) else list(range(len(bc)))
        used=set()
        for i,row in enumerate(b["rows"]):
            row_alias=aliases[i] if i<len(aliases) and isinstance(aliases[i],list) else []
            found=False
            for j,pr in enumerate(a["rows"]):
                if j in used or not isinstance(pr,list) or len(pr)!=len(row): continue
                if all(atom(pr[indices[k]],value,row_alias if k==0 else []) for k,value in enumerate(row)):
                    used.add(j); found=True; break
            if not found: return False
        return True
    return False
def score(pred,ref):
    if pred is None or pred.get("type")=="abstain": return 0
    if "reason" in pred and not isinstance(pred["reason"],str): return 0
    return 1 if correct(pred,ref) else -1
def evaluate(data,predictions,split_file=None,partition=None):
    data=Path(data); qs=read_jsonl(data/"questions.jsonl"); refs={r["id"]:r for r in read_jsonl(data/"answers.jsonl")}
    if split_file: 
        ids=set(json.loads(Path(split_file).read_text())[partition]); qs=[q for q in qs if q["business_id"] in ids]
    records=read_jsonl(predictions); ids=[x["id"] for x in records]
    if len(set(ids))!=len(ids): raise ValueError("Duplicate prediction IDs")
    preds={x["id"]:x for x in records}; counts=Counter(); bybiz=defaultdict(Counter); bytype=defaultdict(Counter); errors=[]
    for q in qs:
        ref=refs[q["id"]]; pred=preds.get(q["id"]); s=score(pred,ref); label={1:"correct",-1:"wrong",0:"abstain"}[s]
        counts[label]+=1; bybiz[q["business_id"]][label]+=1; bytype[ref["type"]][label]+=1
        if s==-1: errors.append({"question":q,"reference":ref,"prediction":pred})
    def summarize(c):
        n=sum(c.values()); attempted=c["correct"]+c["wrong"]
        return {"N":n,"correct":c["correct"],"wrong":c["wrong"],"abstain":c["abstain"],"PA":round((c["correct"]-c["wrong"])/n,6) if n else 0,"coverage":round(attempted/n,6) if n else 0,"answered_accuracy":round(c["correct"]/attempted,6) if attempted else None}
    return {"scorer":"local approximation, not official","overall":summarize(counts),"by_business":{k:summarize(v) for k,v in bybiz.items()},"by_type":{k:summarize(v) for k,v in bytype.items()},"errors":errors}
if __name__=="__main__":
    p=argparse.ArgumentParser(); p.add_argument("--data",required=True); p.add_argument("--predictions",required=True); p.add_argument("--report",required=True); p.add_argument("--split-file"); p.add_argument("--partition",choices=["development","validation"]); a=p.parse_args()
    result=evaluate(a.data,a.predictions,a.split_file,a.partition)
    Path(a.report).parent.mkdir(parents=True,exist_ok=True); Path(a.report).write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(result["overall"],indent=2))

