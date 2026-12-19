import sys,unittest,tempfile,csv,json,uuid,shutil
from contextlib import contextmanager
from pathlib import Path
from datetime import date
from decimal import Decimal
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from baseline import money,parse_date,period,plan_question,load_business,execute_plan,run
from evaluate import score,correct
@contextmanager
def fixture_dir():
    root=Path.cwd()/"work"
    p=root/("test-"+uuid.uuid4().hex)
    p.mkdir(parents=True)
    try: yield str(p)
    finally:
        assert p.resolve().parent==root.resolve()
        shutil.rmtree(p)

class CoreTests(unittest.TestCase):
    def test_money_formats(self):
        for value,expected in [("1tr090",1090000),("2tr5",2500000),("25.000đ",25000),("25,000.0000",25000),("1,84tr",1840000),("48,5k",48500),("12.45",12.45),("-50.000đ",-50000)]:
            self.assertEqual(money(value),Decimal(str(expected)))
    def test_excel_date(self):
        self.assertEqual(parse_date(45658),date(2025,1,1))
        self.assertEqual(parse_date("1 thg 6 2025"),date(2025,6,1))
        self.assertEqual(parse_date("02/03",2025),date(2025,3,2))
        self.assertIsNone(parse_date("31/02/2025"))
    def test_previous_week(self):
        p=period("doanh thu tuần rồi",date(2026,3,4))
        self.assertEqual(p[:2],(date(2026,2,23),date(2026,3,1)))
    def test_month_to_date(self):
        p=period("doanh thu tháng này",date(2026,3,4))
        self.assertEqual(p[:2],(date(2026,3,1),date(2026,3,4)))
    def test_leap_year(self):
        self.assertEqual(period("tháng 2/2024 doanh thu",date(2026,3,4))[:2],(date(2024,2,1),date(2024,2,29)))
    def test_question_scope_guard(self):
        for q in ["doanh thu tháng này thuốc kê đơn","doanh thu tháng này ca sáng","doanh thu tháng này so với tháng trước","doanh thu tháng này của Coca Cola"]:
            self.assertIsNone(plan_question(q,"2026-03-04")[0])
        self.assertEqual(plan_question("Tháng này tổng doanh thu bao nhiêu?","2026-03-04")[0]["metric"],"revenue")
    def test_unanswerable_vs_abstain(self):
        self.assertEqual(score({"type":"unanswerable"},{"type":"unanswerable"}),1)
        self.assertEqual(score({"type":"unanswerable"},{"type":"number","answer":0}),-1)
        self.assertEqual(score({"type":"abstain"},{"type":"unanswerable"}),0)
    def test_exact_type(self):
        self.assertFalse(correct({"type":"number","answer":True},{"type":"number","answer":1}))
        self.assertFalse(correct({"type":"number","answer":"100"},{"type":"number","answer":100}))
        self.assertFalse(correct({"type":"number","answer":100000001},{"type":"number","answer":100000000}))
    def test_alias_and_accents(self):
        ref={"type":"string","answer":"Cà phê sữa","alias":["SP01"]}
        self.assertTrue(correct({"type":"string","answer":" sp01 "},ref))
        self.assertFalse(correct({"type":"string","answer":"ca phe sua"},ref))
    def test_ordered_list(self):
        self.assertFalse(correct({"type":"list","answer":[2,1]},{"type":"list","answer":[1,2]}))
    def test_table_reorder(self):
        ref={"type":"table","answer":{"columns":["name","amount"],"rows":[["A",1],["B",2]]}}
        self.assertTrue(correct({"type":"table","answer":{"columns":["amount","name"],"rows":[[2,"B"],[1,"A"]]}},ref))
    def test_business_semantics(self):
        with fixture_dir() as td:
            p=Path(td); rows=[
                ["Mã đơn","Ngày bán","Trạng thái","Tên hàng","Số lượng","Thành tiền"],
                ["A","01/01/2025","Hoàn thành","X",1,100],
                ["A","","","Y",1,50],
                ["A","","","Y",1,50], # duplicate within order
                ["B","01/01/2025","Đang giao","X",1,100],
                ["C","01/01/2025","Hoàn thành","X",2,200],
                ["C","02/01/2025","Trả hàng","X",-1,-100], # whole order invalid even before return date
                ["D","01/01/2025","Đã hủy","X",1,100],
                ["", "", "", "TỔNG NGÀY 01/01", "", 999999],
                ["", "", "TỔNG NGÀY 01/01", "", "", 999999]]
            with (p/"sales.csv").open("w",encoding="utf-8",newline="") as f: csv.writer(f).writerows(rows)
            df,meta=load_business(p)
            plan={"metric":"revenue","start":"2025-01-01","end":"2025-01-01","type":"number"}
            self.assertEqual(execute_plan(plan,df,meta)["answer"],250)
            plan["metric"]="order_count"
            self.assertEqual(execute_plan(plan,df,meta)["answer"],2)
            plan["metric"]="cancel_rate"; plan["type"]="percent"
            self.assertEqual(execute_plan(plan,df,meta)["answer"],25)
            plan.update(start="2020-01-01",end="2020-01-31")
            self.assertEqual(execute_plan(plan,df,meta)["type"],"unanswerable")
    def test_inference_does_not_read_labels(self):
        with fixture_dir() as td:
            p=Path(td); business=p/"data"/"demo"; business.mkdir(parents=True)
            with (business/"sales.csv").open("w",encoding="utf-8",newline="") as f:
                csv.writer(f).writerows([["Mã đơn","Ngày bán","Trạng thái","Tên hàng","Số lượng","Thành tiền"],["A","01/01/2025","Hoàn thành","X",1,100]])
            (p/"questions.jsonl").write_text(json.dumps({"id":"example","business_id":"demo","question":"Doanh thu hôm nay bao nhiêu?","as_of_date":"2025-01-01"},ensure_ascii=False)+"\n",encoding="utf-8")
            (p/"answers.jsonl").write_text("THIS IS DELIBERATELY NOT JSON",encoding="utf-8")
            run(p,p/"out.jsonl",p/"logs")
            result=json.loads((p/"out.jsonl").read_text(encoding="utf-8"))
            self.assertEqual(result,{"id":"example","type":"number","answer":100})

    def test_no_id_duplicates_preserved(self):
        with fixture_dir() as td:
            p=Path(td)
            with (p/"sales.csv").open("w",encoding="utf-8",newline="") as f:
                csv.writer(f).writerows([["Ngày bán","Trạng thái","Tên hàng","Số lượng","Thành tiền"],["01/01/2025","Hoàn thành","X",1,100],["01/01/2025","Hoàn thành","X",1,100]])
            df,meta=load_business(p)
            plan={"metric":"revenue","start":"2025-01-01","end":"2025-01-01","type":"number"}
            self.assertEqual(execute_plan(plan,df,meta)["answer"],200)
            plan["metric"]="order_count"
            self.assertEqual(execute_plan(plan,df,meta)["type"],"abstain")

    def test_transport_is_not_cancelled(self):
        with fixture_dir() as td:
            p=Path(td)
            with (p/"sales.csv").open("w",encoding="utf-8",newline="") as f:
                csv.writer(f).writerows([["Mã đơn","Ngày bán","Trạng thái","Tên hàng","Số lượng","Thành tiền"],
                    ["A","01/01/2025","Đang vận chuyển","X",1,70],
                    ["B","01/01/2025","Khách hủy","X",1,100],
                    ["C","01/01/2025","Không giao được","X",1,100]])
            df,meta=load_business(p)
            plan={"metric":"revenue","start":"2025-01-01","end":"2025-01-01","type":"number"}
            self.assertEqual(execute_plan(plan,df,meta)["answer"],70)
            plan.update(metric="cancel_rate",type="percent")
            self.assertEqual(execute_plan(plan,df,meta)["answer"],66.67)

    def test_cong_footer_and_real_product(self):
        with fixture_dir() as td:
            p=Path(td)
            with (p/"sales.csv").open("w",encoding="utf-8",newline="") as f:
                csv.writer(f).writerows([["Mã đơn","Ngày bán","Trạng thái","Tên hàng","Số lượng","Thành tiền"],
                    ["A","01/01/2025","Hoàn thành","Cộng",1,100],
                    ["", "", "", "Cộng", "",100]])
            df,meta=load_business(p)
            self.assertEqual(len(df),1)
            self.assertEqual(df.iloc[0]["_revenue"],100)

    def test_peak_day_uses_valid_sales(self):
        import pandas as pd
        df=pd.DataFrame({"date":[date(2025,1,1),date(2025,1,2),date(2025,1,2)],
                         "_state":["valid","valid","cancel"],"_revenue":[Decimal(100),Decimal(50),Decimal(900)]})
        meta={"coverage_start":"2025-01-01","coverage_end":"2025-01-31","has_order_id":False}
        plan,error=plan_question("Tháng 1/2025 ngày nào bán được nhiều tiền nhất?","2025-02-01")
        self.assertIsNone(error)
        self.assertEqual(execute_plan(plan,df,meta),{"type":"date","answer":"2025-01-01"})
        df.loc[1,"_revenue"]=Decimal(100)
        self.assertEqual(execute_plan(plan,df,meta)["type"],"abstain")

    def test_growth_month_to_date_and_full_month(self):
        p,e=plan_question("Doanh thu tháng này tăng hay giảm bao nhiêu % so với cùng kỳ tháng trước?","2024-03-15")
        self.assertIsNone(e)
        self.assertEqual((p["compare_start"],p["compare_end"]),("2024-02-01","2024-02-15"))
        p,e=plan_question("So với tháng trước đó, doanh thu tháng 3/2024 tăng hay giảm mấy phần trăm?","2024-04-01")
        self.assertIsNone(e)
        self.assertEqual(p["compare_end"],"2024-02-29")

    def test_growth_leap_year_and_scope(self):
        p,e=plan_question("So cùng kỳ năm trước, doanh thu tháng này tăng bao nhiêu %?","2024-02-29")
        self.assertIsNone(e)
        self.assertEqual(p["compare_end"],"2023-02-28")
        for q in ["Doanh thu ca sáng tháng này tăng bao nhiêu % so với tháng trước?",
                  "Doanh thu tuần này tăng bao nhiêu % so với tháng trước?",
                  "Ngày nào doanh thu Coca Cola cao nhất tháng 3/2025?",
                  "Ngày nào doanh thu cao nhất tháng 3/2025 và tháng 4/2025?"]:
            self.assertIsNone(plan_question(q,"2025-04-05")[0])

    def test_negative_growth_and_missing_comparison(self):
        import pandas as pd
        df=pd.DataFrame({"date":[date(2025,1,2),date(2025,2,2)],"_state":["valid","valid"],"_revenue":[Decimal(200),Decimal(150)]})
        meta={"coverage_start":"2025-01-01","coverage_end":"2025-02-28","has_order_id":False}
        p,e=plan_question("Doanh thu tháng 2/2025 thay đổi bao nhiêu % so với tháng trước?","2025-03-01")
        self.assertIsNone(e)
        self.assertEqual(execute_plan(p,df,meta),{"type":"percent","answer":-25.0})
        df.loc[0,"_revenue"]=Decimal(0)
        self.assertEqual(execute_plan(p,df,meta)["type"],"abstain")
        meta["coverage_start"]="2025-02-01"
        self.assertEqual(execute_plan(p,df,meta)["type"],"unanswerable")

if __name__=="__main__": unittest.main()

