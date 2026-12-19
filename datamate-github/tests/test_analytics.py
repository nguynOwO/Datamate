import unittest,csv
from datetime import date
from decimal import Decimal
from pathlib import Path
import pandas as pd
from test_core import fixture_dir
from baseline import plan_question,execute_plan,load_business,quantity
from analytics import identity

class AnalyticsTests(unittest.TestCase):
    def test_product_ranking_uses_converted_units_and_excludes_service(self):
        df=pd.DataFrame({'date':[date(2025,1,1)]*4,'_state':['valid']*3+['return'],
            'pid':['P2','P1','P0','P3'],'product':['A','B','Phí phục vụ','C'],
            '_base_qty':[Decimal(6),Decimal(6),Decimal(999),Decimal(999)],'_revenue':[100,50,900,900]})
        p,e=plan_question('Top 3 mặt hàng bán chạy nhất tháng 1/2025 là gì?','2025-02-01')
        self.assertIsNone(e)
        m={'coverage_start':'2025-01-01','coverage_end':'2025-01-31'}
        self.assertEqual(execute_plan(p,df,m),{'type':'list','answer':['P1','P2']})
    def test_customers_with_same_name_stay_separate(self):
        df=pd.DataFrame({'date':[date(2025,1,1)]*4,'_state':['valid']*4,
            'cid':['K1','K2',None,'K1'],'customer':['Lan','Lan','Khách lẻ','LAN'],
            'oid':['O1','O2','O3','O1'],'_revenue':[50,80,1000,40]})
        p,e=plan_question('2 khách mua nhiều tiền nhất tháng 1/2025 là ai?','2025-02-01')
        m={'coverage_start':'2025-01-01','coverage_end':'2025-01-31'}
        self.assertEqual(execute_plan(p,df,m)['answer'],['K1','K2'])
        p['measure']='orders'
        self.assertEqual(execute_plan(p,df,m)['answer'],['K1','K2'])
    def test_quantity_does_not_read_digits_from_unit(self):
        self.assertEqual(quantity('1 bao 25kg'),Decimal(1))
        self.assertEqual(quantity('2 xe 4m3'),Decimal(2))
        self.assertEqual(quantity('1,5 kg'),Decimal('1.5'))
        self.assertEqual(quantity('-1 cuộn 10m'),Decimal(-1))
        self.assertIsNone(quantity('1/2 kg'))

    def test_anonymous_customer_aliases(self):
        df=pd.DataFrame({'date':[date(2025,1,1)]*3,'_state':['valid']*3,
            'customer':['kl','lẻ','Chị Lan'],'_revenue':[1000,900,10]})
        p,e=plan_question('Khách nào mua nhiều tiền nhất tháng 1/2025?','2025-02-01')
        m={'coverage_start':'2025-01-01','coverage_end':'2025-01-31'}
        self.assertEqual(execute_plan(p,df,m)['answer'],'Chị Lan')

    def test_name_identity_keeps_accents(self):
        self.assertEqual(identity('  Cà-Phê  '),identity('CÀ PHÊ'))
        self.assertNotEqual(identity('Hồ'),identity('Hò'))
    def test_rank_unknown_filter_rejected(self):
        for q in ['Top 3 hàng bán chạy nhất tháng này tại chi nhánh A',
                  'Khách mua nhiều tiền nhất tháng này bằng tiền mặt',
                  'Top 3 hàng bán chạy nhất tháng này so với tháng trước']:
            self.assertIsNone(plan_question(q,'2025-02-01')[0])
    def test_conversion_readme_and_table(self):
        with fixture_dir() as td:
            p=Path(td)
            with (p/'sales.csv').open('w',encoding='utf-8',newline='') as f:
                csv.writer(f).writerows([['Mã đơn','Ngày bán','Trạng thái','Tên hàng','Số lượng','Đơn vị tính','Thành tiền'],
                    ['A','01/01/2025','Hoàn thành','Trà',2,'thùng',10],
                    ['B','01/01/2025','Hoàn thành','Bánh',3,'hộp',20]])
            (p/'README.md').write_text('- Trà: 1 thùng = 24 chai\n',encoding='utf-8')
            with (p/'conversion.csv').open('w',encoding='utf-8',newline='') as f:
                csv.writer(f).writerows([['Tên sản phẩm','Đơn vị quy đổi','Tỉ lệ quy đổi','Đơn vị cơ bản'],['Bánh','hộp',6,'cái']])
            df,m=load_business(p)
            self.assertEqual(list(df['_base_qty']),[Decimal(48),Decimal(18)])
    def test_profit_uses_cost_on_sales_line(self):
        df=pd.DataFrame({'date':[date(2025,1,1)]*2,'_state':['valid']*2,'pid':['P1','P2'],
            'product':['A','B'],'qty':[Decimal(2),Decimal(1)],'unit_cost':[Decimal(40),Decimal(5)],'_revenue':[Decimal(100),Decimal(50)]})
        p,e=plan_question('Tháng 1/2025 mặt hàng nào lời nhất?','2025-02-01')
        m={'coverage_start':'2025-01-01','coverage_end':'2025-01-31'}
        self.assertEqual(execute_plan(p,df,m)['answer'],'P2')
        df.loc[0,'unit_cost']=None
        self.assertEqual(execute_plan(p,df,m)['type'],'abstain')

    def test_group_binding_and_denominator(self):
        df=pd.DataFrame({'date':[date(2025,1,1)]*3,'_state':['valid','valid','cancel'],
            'product_group':['cà phê','trà sữa','cà phê'],'_revenue':[Decimal(30),Decimal(70),Decimal(1000)]})
        p,e=plan_question('Tháng 1/2025 nhóm cà phê chiếm bao nhiêu % doanh thu?','2025-02-01')
        m={'coverage_start':'2025-01-01','coverage_end':'2025-01-31'}
        self.assertEqual(execute_plan(p,df,m),{'type':'percent','answer':30.0})
        p,e=plan_question('Doanh thu nhóm cà phê tháng 1/2025 ca sáng bao nhiêu?','2025-02-01')
        self.assertEqual(execute_plan(p,df,m)['type'],'abstain')
        p,e=plan_question('Doanh thu nhóm nước ép tháng 1/2025 bao nhiêu?','2025-02-01')
        self.assertEqual(execute_plan(p,df,m)['type'],'abstain')
    def test_group_join_does_not_multiply_sales(self):
        with fixture_dir() as td:
            p=Path(td)
            with (p/'sales.csv').open('w',encoding='utf-8',newline='') as f:
                csv.writer(f).writerows([['Mã đơn','Ngày bán','Trạng thái','Mã hàng','Tên hàng','Số lượng','Thành tiền'],
                    ['A','01/01/2025','Hoàn thành','P1','X',1,100]])
            with (p/'catalog.csv').open('w',encoding='utf-8',newline='') as f:
                csv.writer(f).writerows([['Mã hàng','Tên hàng','Nhóm hàng'],['P1','X','cà phê'],['P1','X','cà phê']])
            df,m=load_business(p)
            self.assertEqual(len(df),1)
            self.assertEqual(df.iloc[0]['product_group'],'cà phê')
    def test_gross_profit_amount(self):
        df=pd.DataFrame({'date':[date(2025,1,1)]*2,'_state':['valid','return'],
            'qty':[Decimal(2),Decimal(1)],'unit_cost':[Decimal(35),Decimal(5)],'_revenue':[Decimal(100),Decimal(1000)]})
        p,e=plan_question('Tổng lãi gộp tháng 1/2025 bao nhiêu?','2025-02-01')
        m={'coverage_start':'2025-01-01','coverage_end':'2025-01-31'}
        self.assertEqual(execute_plan(p,df,m),{'type':'number','answer':30})

    def test_product_names_joined_before_service_exclusion(self):
        with fixture_dir() as td:
            p=Path(td)
            with (p/'sales.csv').open('w',encoding='utf-8',newline='') as f:
                csv.writer(f).writerows([['Mã đơn','Ngày bán','Trạng thái','Mã hàng','Số lượng','Số lượng quy đổi','Thành tiền'],
                    ['A','01/01/2025','Hoàn thành','P1',1,1,100],['B','01/01/2025','Hoàn thành','P2',100,100,1000]])
            with (p/'catalog.csv').open('w',encoding='utf-8',newline='') as f:
                csv.writer(f).writerows([['Mã hàng','Tên hàng','Nhóm hàng'],['P1','Trà','nước'],['P2','Phí phục vụ','dịch vụ']])
            df,m=load_business(p)
            plan,e=plan_question('Mặt hàng bán chạy nhất tháng 1/2025 là gì?','2025-02-01')
            self.assertEqual(execute_plan(plan,df,m)['answer'],'P1')
    def test_product_rank_requires_service_identification(self):
        df=pd.DataFrame({'date':[date(2025,1,1)],'_state':['valid'],'pid':['P1'],'_base_qty':[1],'_revenue':[100]})
        plan,e=plan_question('Mặt hàng bán chạy nhất tháng 1/2025 là gì?','2025-02-01')
        m={'coverage_start':'2025-01-01','coverage_end':'2025-01-31'}
        self.assertEqual(execute_plan(plan,df,m)['type'],'abstain')
