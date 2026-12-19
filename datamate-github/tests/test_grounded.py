import unittest
import pandas as pd
from grounded_planner import grounded_plan
class GroundingTests(unittest.TestCase):
 def test_quantity_and_scope(self):
  df=pd.DataFrame({'product':['Trà sữa ô long (L)','Cà phê muối (M)']})
  p,r=grounded_plan('tháng 11/2025 mặt hàng trà sữa ô long (l) bán đc total bn ly','2025-12-01',df)
  self.assertEqual(p['unit'],'ly');self.assertEqual(p['start'],'2025-11-01')
  for q in ['tháng 11/2025 trà sữa ô long (l) bán bao nhiêu ly ca sáng','tháng 11/2025 trà sữa ô long (l) và cà phê muối (m) bán bao nhiêu ly']:
   self.assertIsNone(grounded_plan(q,'2025-12-01',df)[0])
 def test_typo_and_aov(self):
  p,r=grounded_plan('tir lệ huyr đơn tháng 5/2026 là bn %','2026-06-01')
  self.assertEqual(p['metric'],'cancel_rate')
  p,r=grounded_plan('Xem giúp doanh thu trung bình trên một đơn tháng 6/2025 là bao nhiêu?','2025-07-01')
  self.assertEqual(p['metric'],'aov')

 def test_model_context_dates_and_relevant_entities(self):
  from llm_experiment import build_context
  df=pd.DataFrame({'product':['Trà sữa','Cà phê'],'product_group':['Đồ uống','Đồ ăn']})
  q={'question':'Doanh thu tháng 6/2025 bao nhiêu?','as_of_date':'2025-08-01'}
  ctx=build_context(q,df,{'coverage_start':'2025-01-01','coverage_end':'2025-12-31'},'', 'rules')
  self.assertEqual(ctx['deterministic_period'],{'start':'2025-06-01','end':'2025-06-30'})
  self.assertEqual(ctx['schema']['fields']['product_group']['examples'],[])
  q['question']='Tháng 6/2025 Trà sữa bán bao nhiêu ly?'
  ctx=build_context(q,df,{'coverage_start':'2025-01-01','coverage_end':'2025-12-31'},'', 'rules')
  self.assertEqual(ctx['schema']['fields']['product']['examples'],['Trà sữa'])
