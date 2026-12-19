import json,unittest
from pathlib import Path
from datetime import date
from decimal import Decimal
from types import SimpleNamespace
import pandas as pd
from test_core import fixture_dir
from planner_protocol import strict_json,validate_plan,accepted_verification,execute_validated
from llm_experiment import run,candidate

def plan():return {'metric':'revenue','start':'2026-03-01','end':'2026-03-04','type':'number','filters':[]}
class ProtocolTests(unittest.TestCase):
    def test_smoke_sum_type_rejected(self):
        p=plan();p['type']='sum'
        with self.assertRaises(ValueError):validate_plan(p)
    def test_unknown_keys_and_duplicate_json_rejected(self):
        with self.assertRaises(ValueError):strict_json('{"metric":"revenue","metric":"abstain"}')
        for extra in ['code','sql','confidence']:
            p=plan();p[extra]='anything'
            with self.assertRaises(ValueError):validate_plan(p)
    def test_invalid_date_and_rank_rejected(self):
        p=plan();p['end']='2026-02-30'
        with self.assertRaises(ValueError):validate_plan(p)
        p.update(metric='rank',end='2026-03-04',dimension='customer',measure='profit',k=1,type='string')
        with self.assertRaises(ValueError):validate_plan(p)
    def test_verifier_requires_literal_true(self):
        self.assertTrue(accepted_verification('{"supported":true,"faithful":true,"reason":"ok"}'))
        self.assertFalse(accepted_verification('{"supported":1,"faithful":true,"reason":"ok"}'))
        self.assertFalse(accepted_verification('{"supported":true,"faithful":false,"reason":"dropped filter"}'))
    def test_filter_grounding_and_date_guard(self):
        df=pd.DataFrame({'date':[date(2026,3,2)]*2,'_state':['valid','valid'],'product':['A','B'],'_revenue':[Decimal(10),Decimal(90)]})
        meta={'coverage_start':'2026-03-01','coverage_end':'2026-03-31'}
        p=plan();p['filters']=[{'field':'product','value':'A'}]
        self.assertEqual(execute_validated(p,df,meta,'Doanh thu tháng này của A','2026-03-04')['answer'],10)
        p['filters'][0]['value']='Invented'
        self.assertEqual(execute_validated(p,df,meta,'Doanh thu tháng này','2026-03-04')['type'],'abstain')
        p['filters']=[];p['end']='2026-03-31'
        self.assertEqual(execute_validated(p,df,meta,'Doanh thu tháng này','2026-03-04')['type'],'abstain')
    def test_verifier_rejection_preserves_abstain(self):
        class Fake:
            count=0
            def generate(self,*args):
                self.count+=1
                return json.dumps(plan()) if self.count==1 else '{"supported":true,"faithful":false,"reason":"missing filter"}'
        df=pd.DataFrame({'date':[date(2026,3,2)],'_state':['valid'],'_revenue':[Decimal(10)]})
        meta={'coverage_start':'2026-03-01','coverage_end':'2026-03-31'}
        ans,log=candidate({'question':'Doanh thu tháng này','as_of_date':'2026-03-04'},df,meta,'','',Fake())
        self.assertEqual(ans['type'],'abstain')
    def test_runner_does_not_replace_baseline_or_read_labels(self):
        with fixture_dir() as td:
            root=Path(td);data=root/'train';biz=data/'data'/'demo';biz.mkdir(parents=True)
            (biz/'sales.csv').write_text('Mã đơn,Ngày bán,Trạng thái,Tên hàng,Số lượng,Thành tiền\nA,02/03/2026,Hoàn thành,X,1,42\n',encoding='utf-8')
            qs=[{'id':str(i),'business_id':'demo','question':'Doanh thu tháng này bao nhiêu?','as_of_date':'2026-03-04'} for i in range(2)]
            (data/'questions.jsonl').write_text('\n'.join(json.dumps(q) for q in qs),encoding='utf-8')
            (data/'answers.jsonl').write_text('NOT VALID JSON',encoding='utf-8')
            (data/'rulebook.md').write_text('Sales rulebook.',encoding='utf-8')
            split=root/'split.json';split.write_text(json.dumps({'development':['demo'],'validation':[]}))
            base=root/'baseline.jsonl';base.write_text('{"id":"0","type":"number","answer":999}\n{"id":"1","type":"abstain"}\n')
            original=base.read_bytes()
            class Fake:
                count=0
                def __init__(self,*a):pass
                def generate(self,*a):
                    self.count+=1
                    return json.dumps(plan()) if self.count%2 else '{"supported":true,"faithful":true,"reason":"ok"}'
            a=SimpleNamespace(data=str(data),output=str(root/'candidate.jsonl'),logs=str(root/'logs'),baseline=str(base),split_file=str(split),partition='development',limit=2,seconds=30,model='fake')
            result=run(a,Fake);preds=[json.loads(x) for x in Path(a.output).read_text().splitlines()]
            self.assertEqual(preds[0]['answer'],999);self.assertEqual(preds[1]['answer'],42)
            self.assertEqual(base.read_bytes(),original);self.assertEqual(result['accepted'],1)

    def test_invalid_proposal_is_kept_in_audit_log(self):
        class Fake:
            def generate(self,*args):return '{"metric":"revenue","type":"sum"}'
        ans,log=candidate({'question':'test','as_of_date':'2026-03-04'},pd.DataFrame(),{'coverage_start':'2026-01-01','coverage_end':'2026-12-31'},'','',Fake())
        self.assertEqual(ans['type'],'abstain')
        self.assertIn('sum',log['proposal_raw'])
        self.assertIn('Invalid proposal',log['rejection'])
