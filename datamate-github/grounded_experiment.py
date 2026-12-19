"""Evaluate deterministic extensions on all baseline abstains, without reading labels."""
import argparse,json,time,itertools
from pathlib import Path
from baseline import read_jsonl,load_business,execute_plan
from grounded_planner import grounded_plan,normalize_question
from planner_protocol import execute_validated

def run(data,base,output,logs,split_file,partition):
    start=time.perf_counter();data=Path(data);output=Path(output);logs=Path(logs)
    if output.resolve()==Path(base).resolve():raise ValueError('Do not overwrite baseline')
    output.parent.mkdir(parents=True,exist_ok=True);logs.mkdir(parents=True,exist_ok=True)
    ids=set(json.loads(Path(split_file).read_text())[partition])
    qs=sorted([q for q in read_jsonl(data/'questions.jsonl') if q['business_id'] in ids],key=lambda q:(q['business_id'],q['id']))
    preds={p['id']:p for p in read_jsonl(base)}
    assert all(q['id'] in preds for q in qs)
    counts={'attempted':0,'added':0,'load_errors':0}
    with output.open('w',encoding='utf-8') as out,(logs/'questions.jsonl').open('w',encoding='utf-8') as log:
        for bid,group in itertools.groupby(qs,key=lambda q:q['business_id']):
            group=list(group);df=None;meta=None;error=None
            if any(preds[q['id']]['type']=='abstain' for q in group):
                try:df,meta=load_business(data/'data'/bid)
                except Exception as exc:error=str(exc);counts['load_errors']+=1
            for q in group:
                answer=preds[q['id']];record={'id':q['id'],'question':q['question'],'business_id':bid}
                if answer['type']=='abstain' and df is not None:
                    counts['attempted']+=1
                    try:
                        plan,route=grounded_plan(q['question'],q['as_of_date'],df);record.update(plan=plan,route=route)
                        if plan:
                            a=execute_validated(plan,df,meta,normalize_question(q['question']),q['as_of_date']) if route=='quantity' else execute_plan(plan,df,meta)
                            record['candidate']=a
                            if a['type']!='abstain':answer={'id':q['id'],**{k:v for k,v in a.items() if k!='reason'}};counts['added']+=1
                    except Exception as exc:record['error']=str(exc)
                if error:record['error']=error
                record['final_answer']=answer
                out.write(json.dumps(answer,ensure_ascii=False)+'\n');out.flush()
                log.write(json.dumps(record,ensure_ascii=False)+'\n');log.flush()
            print(bid,counts,flush=True)
    result={**counts,'elapsed_seconds':time.perf_counter()-start,'partition':partition,'kind':'grounded-extension'}
    (logs/'run.json').write_text(json.dumps(result,indent=2));return result
if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in ['data','baseline','output','logs','split-file','partition']:p.add_argument('--'+k,required=True)
    a=p.parse_args();print(run(a.data,a.baseline,a.output,a.logs,a.split_file,a.partition))
