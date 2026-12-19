"""Inspect label-type coverage of a business split; evaluation only, never imported by inference."""
import argparse,json
from collections import Counter
from pathlib import Path
from baseline import read_jsonl

def audit(data,split):
    data=Path(data)
    questions=read_jsonl(data/'questions.jsonl')
    refs={r['id']:r for r in read_jsonl(data/'answers.jsonl')}
    all_types=sorted({r['type'] for r in refs.values()})
    report={'note':'Diagnostic on train labels; do not interpret as an independent test or use test labels.', 'partitions':{}}
    assigned=set()
    for part,ids in split.items():
        if not isinstance(ids,list): continue
        overlap=assigned.intersection(ids)
        if overlap: raise ValueError('Business leakage across partitions: '+str(sorted(overlap)))
        assigned.update(ids)
        selected=[q for q in questions if q['business_id'] in ids]
        types=Counter(refs[q['id']]['type'] for q in selected)
        report['partitions'][part]={'businesses':len(ids),'questions':len(selected),'types':{t:types[t] for t in all_types},'missing_types':[t for t in all_types if not types[t]]}
    report['unassigned_businesses']=sorted({q['business_id'] for q in questions}-assigned)
    return report

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--data',required=True);p.add_argument('--split-file',required=True);p.add_argument('--output',required=True);a=p.parse_args()
    result=audit(a.data,json.loads(Path(a.split_file).read_text(encoding='utf-8')))
    Path(a.output).parent.mkdir(parents=True,exist_ok=True)
    Path(a.output).write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(result,ensure_ascii=False,indent=2))
