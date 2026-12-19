"""Offline experimental planner protocol. Model text is data, never executable code."""
import json,re
from decimal import Decimal
from datetime import date

SIMPLE={'quantity':'number','revenue':'number','order_count':'number','cancel_count':'number','cancel_rate':'percent','aov':'number','peak_revenue_day':'date','gross_profit':'number'}
FIELDS={'pid','product','cid','customer','product_group','employee'}
SCHEMA='''Return ONLY a JSON object, no markdown. Allowed:
{"metric":"quantity|revenue|order_count|cancel_count|cancel_rate|aov|peak_revenue_day|gross_profit", "start":"YYYY-MM-DD","end":"YYYY-MM-DD","type":"number|percent|date","filters":[{"field":"pid|product|cid|customer|product_group|employee","value":"EXACT value from schema"}]}
For rank also include dimension product|customer|employee, measure quantity|revenue|orders|profit, k integer 1..20, type string (one entity) or list (requested list).
For quantity include unit (the counting unit explicitly requested); use base quantities only when units are established. "Bao nhieu ly" asks quantity, NEVER revenue or order_count. No unit-price queries.
Do not add filters for default order status. Filters must be explicitly mentioned in the question; schema examples are not requested filters.
Metric/type: quantity, revenue, order_count, cancel_count, aov, gross_profit -> number; cancel_rate -> percent; peak_revenue_day -> date. NEVER use type sum.
For unsupported questions return {"metric":"abstain"}. Do not invent computations outside this schema. No stock, debt, net profit, payment/channel filters, lunar dates, multiple periods, comparisons or multiple requested values. Preserve ALL conditions. Do not drop a condition to fit the schema. Dates inclusive. This month ends at as_of_date; weeks start Monday. Rank best-selling products by base quantity, customers by revenue unless order count specified, employees by revenue. Filters are AND equalities; no OR, fuzzy matches or negation. Quantity/profit ranking only for products; order ranking only for customers.
'''

def strict_json(raw):
    if not isinstance(raw,str) or len(raw)>20000:raise ValueError('Invalid model output size')
    def pairs(items):
        result={}
        for k,v in items:
            if k in result:raise ValueError('Duplicate JSON key: '+k)
            result[k]=v
        return result
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda x:(_ for _ in ()).throw(ValueError('Non-finite JSON')))

def validate_plan(obj):
    if not isinstance(obj,dict):raise ValueError('Plan must be an object')
    if obj=={'metric':'abstain'}:return None
    metric=obj.get('metric')
    required={'metric','start','end','type','filters'}
    if metric=='quantity':required.add('unit')
    if metric=='rank':required|={'dimension','measure','k'}
    elif metric not in SIMPLE:raise ValueError('Unsupported metric')
    if metric=='quantity' and (not isinstance(obj.get('unit'),str) or obj['unit'] not in {'ly','cái','chai','lon','gói','viên','kg','bao','hộp','thùng','m3','m2','m','đĩa','phần','cuộn'}):raise ValueError('Invalid quantity unit')
    if set(obj)!=required:raise ValueError('Missing or additional plan keys')
    for field in ['start','end']:
        x=obj[field]
        if not isinstance(x,str) or len(x)!=10 or date.fromisoformat(x).isoformat()!=x:raise ValueError('Invalid date')
    if obj['start']>obj['end']:raise ValueError('Reversed period')
    if metric=='rank':
        d=obj['dimension'];m=obj['measure'];k=obj['k']
        if d not in {'product','customer','employee'}:raise ValueError('Invalid dimension')
        allowed={'product':{'quantity','revenue','profit'},'customer':{'revenue','orders'},'employee':{'revenue'}}
        if m not in allowed[d]:raise ValueError('Invalid rank measure')
        if type(k) is not int or not 1<=k<=20:raise ValueError('Invalid k')
        if obj['type'] not in {'string','list'} or (obj['type']=='string' and k!=1):raise ValueError('Invalid rank output')
    elif obj['type']!=SIMPLE[metric]:raise ValueError('Metric and output type disagree')
    if not isinstance(obj['filters'],list) or len(obj['filters'])>3:raise ValueError('Invalid filters')
    seen=set()
    for f in obj['filters']:
        if not isinstance(f,dict) or set(f)!={'field','value'}:raise ValueError('Invalid filter structure')
        if f['field'] not in FIELDS or f['field'] in seen:raise ValueError('Invalid or duplicate filter field')
        if not isinstance(f['value'],str) or not f['value'].strip() or len(f['value'])>240:raise ValueError('Invalid filter value')
        seen.add(f['field'])
    return obj

def accepted_verification(raw):
    obj=strict_json(raw)
    return isinstance(obj,dict) and set(obj)=={'supported','faithful','reason'} and obj['supported'] is True and obj['faithful'] is True and isinstance(obj['reason'],str)

def execute_validated(plan,df,meta,question,as_of):
    from baseline import execute_plan,period
    from analytics import identity
    p=validate_plan(plan)
    if p is None:return {'type':'abstain','reason':'Model declined'}
    from baseline import norm
    from analytics import query_identity
    q=query_identity(question)
    qty=re.search(r'\b(?:bao nhieu|bnhiu|bn|may|nhieu) (ly|cai|chai|lon|goi|vien|kg|bao|hop|thung|m3|m2|dia|phan|cuon)\b',q)
    if qty and p['metric']!='quantity':return {'type':'abstain','reason':'Quantity question cannot use monetary/order metric'}
    if p['metric']=='quantity' and (not qty or query_identity(p['unit'])!=qty[1]):return {'type':'abstain','reason':'Requested unit not established'}
    if re.search(r'\bdon gia\b|\bgia ban\b',q):return {'type':'abstain','reason':'Unit-price query unsupported'}
    known=period(question,date.fromisoformat(as_of))
    if known and (str(known[0])!=p['start'] or str(known[1])!=p['end']):
        return {'type':'abstain','reason':'Model dates disagree with deterministic time parser'}
    selected=df
    for f in p['filters']:
        field=f['field']
        if not re.search(r'(?<!\w)'+re.escape(query_identity(f['value']))+r'(?!\w)',q):return {'type':'abstain','reason':'Filter not explicitly mentioned in question'}
        if field not in df or df[field].isna().any():return {'type':'abstain','reason':'Filter field missing or incomplete: '+field}
        # Resolve against actual values; do not use invented or fuzzy entity matches.
        target=identity(f['value'])
        actual={str(v) for v in df[field].unique() if identity(v)==target}
        if not actual:return {'type':'abstain','reason':'Filter value not present in data'}
        if field=='product' and p['metric']=='quantity':
            # Fold accentless spelling only when there is one accented identity.
            folded=query_identity(f['value'])
            mask=df[field].map(query_identity)==folded
            variants={identity(v) for v in df.loc[mask,field]}
            accented={v for v in variants if v!=query_identity(v)}
            if len(accented)>1:return {'type':'abstain','reason':'Ambiguous product spelling'}
            if 'pid' in df and df.loc[mask,'pid'].dropna().nunique()>1:
                return {'type':'abstain','reason':'Product spelling maps to multiple codes'}
            selected=selected[selected[field].map(query_identity)==folded]
        else:
            selected=selected[selected[field].map(identity)==target]
    # For order metrics a product filter selects orders containing the item.
    # This is intentionally unsupported for now, to avoid changing the denominator/AOV.
    if p['metric'] in {'order_count','cancel_count','cancel_rate','aov'} and any(f['field'] in {'pid','product','product_group'} for f in p['filters']):
        return {'type':'abstain','reason':'Product-filtered order metric not implemented'}
    if p['metric']=='quantity':
        if p['end']<meta['coverage_start'] or p['start']>meta['coverage_end']:return {'type':'unanswerable'}
        sub=selected[(selected['date']>=date.fromisoformat(p['start']))&(selected['date']<=date.fromisoformat(p['end']))&(selected['_state']=='valid')]
        if not {'unit','qty','_base_qty'}<=set(sub.columns) or sub.empty:return {'type':'abstain','reason':'Quantity/unit evidence unavailable'}
        if sub[['unit','qty','_base_qty']].isna().any().any():return {'type':'abstain','reason':'Incomplete quantity evidence'}
        if not sub['unit'].map(query_identity).eq(query_identity(p['unit'])).all() or not (sub['qty']==sub['_base_qty']).all():return {'type':'abstain','reason':'Mixed/converted units require explicit base-unit mapping'}
        total=sum(sub['_base_qty'],Decimal(0))
        return {'type':'number','answer':int(total) if total==int(total) else float(total)}
    return execute_plan(p,selected,meta)
