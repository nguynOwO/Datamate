"""Token-length diagnostics only; loads tokenizer, never model weights."""
import argparse,json,math
from pathlib import Path
from transformers import AutoTokenizer
p=argparse.ArgumentParser();p.add_argument('--model',required=True);p.add_argument('--data',required=True);p.add_argument('--output',required=True);a=p.parse_args()
tok=AutoTokenizer.from_pretrained(a.model,local_files_only=True,trust_remote_code=False)
report={}
for name in ['train','eval']:
    lengths=[]
    for line in (Path(a.data)/(name+'.jsonl')).read_text(encoding='utf-8').splitlines():
        row=json.loads(line)
        prompt=tok.apply_chat_template(row['messages'][:2],tokenize=False,add_generation_prompt=True,enable_thinking=False)
        lengths.append(len(tok.encode(prompt,add_special_tokens=False))+len(tok.encode(row['messages'][2]['content'],add_special_tokens=False))+1)
    lengths.sort()
    report[name]={'count':len(lengths),'min':lengths[0] if lengths else None,'median':lengths[len(lengths)//2] if lengths else None,'p95':lengths[max(0,math.ceil(len(lengths)*.95)-1)] if lengths else None,'max':lengths[-1] if lengths else None,'retained_by_limit':{str(n):sum(x<=n for x in lengths) for n in [6144,8192,10240,12000]}}
out=Path(a.output);out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report,indent=2))
