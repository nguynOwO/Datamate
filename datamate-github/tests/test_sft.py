import json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from build_sft import build,encode_example
class FakeTokenizer:
    eos_token_id=99
    def apply_chat_template(self,*args,**kwargs):return 'PROMPT'
    def encode(self,text,**kwargs):return list(range(len(text)))
class SFTTests(unittest.TestCase):
    def test_only_completion_has_loss_and_no_truncation(self):
        row={'messages':[{}, {}, {'content':'{}'}]}
        x=encode_example(FakeTokenizer(),row,9)
        self.assertEqual(x['labels'],[-100]*6+[0,1,99])
        self.assertIsNone(encode_example(FakeTokenizer(),row,8))
    def test_validation_excluded_and_wrong_execution_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);qs=[]
            for bid in ['a','b','validation']:
                (p/'data'/bid).mkdir(parents=True);(p/'data'/bid/'README.md').write_text('')
                qs.append({'id':bid,'business_id':bid,'question':'x','as_of_date':'2026-01-02'})
            qs.append({'id':'wrong','business_id':'a','question':'x','as_of_date':'2026-01-02'})
            (p/'questions.jsonl').write_text('\n'.join(map(json.dumps,qs)))
            # Intentionally no reference for validation.
            (p/'answers.jsonl').write_text('\n'.join(json.dumps({'id':i,'type':'number','answer':v}) for i,v in [('a',1),('b',1),('wrong',2)]))
            (p/'rulebook.md').write_text('rules');(p/'split.json').write_text(json.dumps({'development':['a','b'],'validation':['validation']}))
            plan={'metric':'revenue','start':'2026-01-01','end':'2026-01-02','type':'number'}
            with patch('build_sft.load_business',return_value=(None,{})) as load,patch('build_sft.grounded_plan',return_value=(plan,'grammar')),patch('build_sft.execute_validated',return_value={'type':'number','answer':1}),patch('build_sft.build_context',return_value={}):
                r=build(p,p/'split.json',p/'out')
            self.assertEqual(r['counts']['accepted'],2)
            self.assertEqual(r['counts']['execution_or_reference_rejected'],1)
            self.assertEqual(load.call_count,2)
            train=[json.loads(x) for x in (p/'out/train.jsonl').read_text().splitlines()]
            ev=[json.loads(x) for x in (p/'out/eval.jsonl').read_text().splitlines()]
            self.assertFalse({x['business_id'] for x in train}&{x['business_id'] for x in ev})
            self.assertNotIn('validation',{x['business_id'] for x in train+ev})
