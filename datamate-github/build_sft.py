"""Development-only, execution-checked planner distillation. Never use validation labels."""
import argparse,json,itertools,hashlib
from pathlib import Path
from collections import Counter
from baseline import read_jsonl,load_business
from grounded_planner import grounded_plan,normalize_question
from planner_protocol import validate_plan,execute_validated
from llm_experiment import build_context,SYSTEM
from evaluate import correct

def encode_example(tokenizer,row,max_length):
    prompt=tokenizer.apply_chat_template(row['messages'][:2],tokenize=False,add_generation_prompt=True,enable_thinking=False)
    prefix=tokenizer.encode(prompt,add_special_tokens=False)
    target=tokenizer.encode(row['messages'][2]['content'],add_special_tokens=False)+[tokenizer.eos_token_id]
    if len(prefix)+len(target)>max_length:return None
    return {'input_ids':prefix+target,'attention_mask':[1]*(len(prefix)+len(target)), 'labels':[-100]*len(prefix)+target}

def build(data,split,output):
    data=Path(data);output=Path(output);output.mkdir(parents=True,exist_ok=True)
    split=json.loads(Path(split).read_text(encoding='utf-8'))
    dev=set(split['development']);val=set(split['validation'])
    if dev & val:raise ValueError('Overlapping business split')
    qs=sorted([q for q in read_jsonl(data/'questions.jsonl') if q['business_id'] in dev],key=lambda q:(q['business_id'],q['id']))
    wanted={q['id'] for q in qs}
    refs={r['id']:r for r in read_jsonl(data/'answers.jsonl') if r['id'] in wanted}
    rules=(data/'rulebook.md').read_text(encoding='utf-8');counts=Counter();rows=[]
    for bid,group in itertools.groupby(qs,key=lambda q:q['business_id']):
        df,meta=load_business(data/'data'/bid)
        readme=(data/'data'/bid/'README.md').read_text(encoding='utf-8')
        for q in group:
            counts['seen']+=1
            plan,route=grounded_plan(q['question'],q['as_of_date'],df)
            if not plan:counts['unsupported']+=1;continue
            plan={**plan,'filters':plan.get('filters',[])}
            try:
                validate_plan(plan)
                answer=execute_validated(plan,df,meta,normalize_question(q['question']),q['as_of_date'])
            except (ValueError,KeyError,TypeError):counts['invalid_or_unsupported_plan']+=1;continue
            if answer['type']=='abstain' or not correct(answer,refs[q['id']]):counts['execution_or_reference_rejected']+=1;continue
            ctx=build_context(q,df,meta,readme,rules)
            rows.append({'id':q['id'],'business_id':bid,'metric':plan['metric'],'route':route,'messages':[{'role':'system','content':SYSTEM},{'role':'user','content':json.dumps(ctx,ensure_ascii=False)},{'role':'assistant','content':json.dumps(plan,ensure_ascii=False)}]})
            counts['accepted']+=1
        print(bid,dict(counts),flush=True)
    businesses=sorted({r['business_id'] for r in rows},key=lambda b:hashlib.sha256(('sft-holdout-v1:'+b).encode()).hexdigest())
    if len(businesses)<2:raise ValueError('Not enough businesses')
    held=set(businesses[:max(1,len(businesses)//5)])
    for name,subset in [('train',[r for r in rows if r['business_id'] not in held]),('eval',[r for r in rows if r['business_id'] in held])]:
        (output/(name+'.jsonl')).write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in subset),encoding='utf-8')
        counts[name+'_rows']=len(subset)
    report={'counts':dict(counts),'internal_eval_businesses':sorted(held),'excluded_validation_businesses':sorted(val),'metrics':dict(Counter(r['metric'] for r in rows)),'note':'Grammar-derived, execution-checked silver labels. Correct result is not proof of semantic correctness. No unsupported->abstain targets.'}
    (output/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8');return report
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--data',required=True);p.add_argument('--split',default='split.json');p.add_argument('--output',required=True);a=p.parse_args();print(build(a.data,a.split,a.output))
