"""Compare prediction files on a fixed labeled development/validation split."""
import argparse,json
from pathlib import Path
from collections import Counter
from baseline import read_jsonl
from evaluate import evaluate,score

def compare(data,before,after,split_file,partition):
    data=Path(data)
    qs=read_jsonl(data/'questions.jsonl');refs={a['id']:a for a in read_jsonl(data/'answers.jsonl')}
    selected=set(json.loads(Path(split_file).read_text(encoding='utf-8'))[partition])
    old={p['id']:p for p in read_jsonl(before)};new={p['id']:p for p in read_jsonl(after)}
    changes=Counter();regressions=[]
    for q in qs:
        if q['business_id'] not in selected:continue
        a=score(old.get(q['id']),refs[q['id']]);b=score(new.get(q['id']),refs[q['id']])
        changes[f'{a} -> {b}']+=1
        if b<a:regressions.append(q['id'])
    return {'partition':partition,'before':evaluate(data,before,split_file,partition)['overall'],
            'after':evaluate(data,after,split_file,partition)['overall'],
            'score_transitions':dict(changes),'regression_ids':regressions}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--data',required=True);p.add_argument('--before',required=True);p.add_argument('--after',required=True);p.add_argument('--split-file',required=True);p.add_argument('--partition',choices=['development','validation'],required=True);p.add_argument('--output',required=True);a=p.parse_args()
    r=compare(a.data,a.before,a.after,a.split_file,a.partition)
    Path(a.output).parent.mkdir(parents=True,exist_ok=True)
    Path(a.output).write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(r,ensure_ascii=False,indent=2))
