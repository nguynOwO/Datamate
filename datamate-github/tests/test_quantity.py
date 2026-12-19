import unittest
from datetime import date
from decimal import Decimal
import pandas as pd
from planner_protocol import execute_validated
class QuantityTests(unittest.TestCase):
    def setUp(self):
        self.df=pd.DataFrame({'date':[date(2025,11,2)]*2,'_state':['valid','cancel'],'product':['Trà sữa ô long (L)']*2,'unit':['ly']*2,'qty':[Decimal(69),Decimal(10)],'_base_qty':[Decimal(69),Decimal(10)],'_revenue':[Decimal(3516000),Decimal(500000)]})
        self.meta={'coverage_start':'2025-01-01','coverage_end':'2025-12-31'}
        self.q='tháng 11/2025 mặt hàng trà sữa ô long (l) bán đc total bn ly'
        self.p={'metric':'quantity','unit':'ly','start':'2025-11-01','end':'2025-11-30','type':'number','filters':[{'field':'product','value':'Trà sữa ô long (L)'}]}
    def test_quantity_not_revenue(self):
        self.assertEqual(execute_validated(self.p,self.df,self.meta,self.q,'2025-12-01')['answer'],69)
        p={k:v for k,v in self.p.items() if k!='unit'};p['metric']='revenue'
        self.assertEqual(execute_validated(p,self.df,self.meta,self.q,'2025-12-01')['type'],'abstain')
    def test_unknown_unit_conversion_abstains(self):
        self.df.loc[0,'unit']='thùng'
        self.assertEqual(execute_validated(self.p,self.df,self.meta,self.q,'2025-12-01')['type'],'abstain')
    def test_unrequested_filter_blocked(self):
        p={k:v for k,v in self.p.items() if k!='unit'};p['metric']='revenue'
        self.assertEqual(execute_validated(p,self.df,self.meta,'Doanh thu tháng 11/2025 bao nhiêu?','2025-12-01')['type'],'abstain')

    def test_accentless_product_variant(self):
        self.df.loc[1,'product']='Tra sua o long (L)'
        self.df.loc[1,'_state']='valid'
        self.assertEqual(execute_validated(self.p,self.df,self.meta,self.q,'2025-12-01')['answer'],79)
    def test_distinct_codes_not_merged(self):
        self.df['pid']=['P1','P2']
        self.assertEqual(execute_validated(self.p,self.df,self.meta,self.q,'2025-12-01')['type'],'abstain')

    def test_ambiguous_diacritics_not_merged(self):
        self.df['product']=['Tràm','Trám']
        self.p['filters']=[{'field':'product','value':'Tràm'}]
        q='Tháng 11/2025 Tràm bán bao nhiêu ly?'
        self.assertEqual(execute_validated(self.p,self.df,self.meta,q,'2025-12-01')['type'],'abstain')
