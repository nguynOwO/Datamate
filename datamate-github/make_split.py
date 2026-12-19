"""Recreate a deterministic business holdout. This script does not read labels."""
import argparse,json,hashlib
from pathlib import Path
p=argparse.ArgumentParser()
p.add_argument("--data",required=True)
p.add_argument("--output",default="split.json")
a=p.parse_args()
questions=[json.loads(x) for x in (Path(a.data)/"questions.jsonl").read_text(encoding="utf-8-sig").splitlines() if x.strip()]
ids=sorted({q["business_id"] for q in questions})
ranked=sorted(ids,key=lambda x:hashlib.sha256(("datamate-v1-20261028:"+x).encode()).hexdigest())
n=max(1,round(len(ids)*.2))
result={"method":"Deterministic SHA256 business split; no labels used for assignment. Not industry-stratified.","development":sorted(ranked[n:]),"validation":sorted(ranked[:n])}
Path(a.output).write_text(json.dumps(result,indent=2),encoding="utf-8")

