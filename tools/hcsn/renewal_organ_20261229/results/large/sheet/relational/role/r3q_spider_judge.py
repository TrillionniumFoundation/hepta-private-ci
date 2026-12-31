"""Constrained AST and parameterized SELECT only. Never execute a reference SQL string."""
import math,sqlite3
from collections import Counter,defaultdict
from r3q_spider_io import identifier,CATEGORIES,PRIMARY,SPLITS,fingerprint,Source
from r3q_spider_infer import ARMS
from sheet_split import check,canonical,sha,write
import json,gzip,hashlib
AGG=('','MAX','MIN','COUNT','SUM','AVG')
REL=('=','>','<')
class Unsupported(ValueError):pass
def require(ok,label):
    if not ok:raise Unsupported(label)
def number(x):
    return type(x)in (int,float)and math.isfinite(x)
def literal(x):
    if number(x):return x
    require(type(x)is str,'nested_or_column')
    if len(x)>=2 and x[0]in ("'",'"')and x[-1]==x[0]:return x[1:-1]
    return x
def simple(unit):
    require(isinstance(unit,list)and len(unit)==3 and not unit[0]and unit[2]is None,'arithmetic')
    a,j,d=unit[1]
    require(type(a)is int and 0<=a<len(AGG)and type(j)is int and j>=0 and not d,'column_or_distinct')
    return a,j
def parse(s,labels):
    require(not any(s.get(k)for k in ('union','intersect','except')),'set')
    f=s['from']
    require(len(f['table_units'])==1 and not f['conds']and f['table_units'][0][0]=='table_unit','join_or_nested')
    table=f['table_units'][0][1]
    require(type(table)is int and 0<=table<len(labels['table_names']),'table')
    require(not s['groupBy']and not s['having'],'group')
    require(not s['orderBy']and s['limit']is None,'order_or_limit')
    distinct,items=s['select']
    require(not distinct and len(items)==1,'multi_or_distinct')
    outer,target=items[0]
    agg,j=simple(target)
    require(type(outer)is int and 0<=outer<len(AGG)and not(outer and agg),'aggregate')
    a=outer or agg
    cols=labels['column_names_original']
    valid=lambda x:0<x<len(cols)and cols[x][0]==table
    require((a==3 and j==0)or valid(j),'star_or_column')
    clauses=s['where']
    require(len(clauses)<=7 and (not clauses or len(clauses)%2==1),'filter_length')
    out=[]
    for i,row in enumerate(clauses):
        if i%2:
            require(row=='and','disjunction')
            continue
        neg,op,unit,x,y=row
        require(not neg and op in (2,3,4)and y is None,'comparison')
        tag,c=simple(unit)
        require(not tag and valid(c)and c not in [v[0]for v in out]and c!=j,'overlap')
        out.append([c,op-2,literal(x)])
    return [table,j,a,sorted(out)]
def same(x,y,fold=False):
    if not x or not y:return False
    return x[:3]==y[:3]and len(x[3])==len(y[3])and all(
        u[:2]==v[:2]and (u[2]==v[2]or fold and type(u[2])==type(v[2])==str and u[2].casefold()==v[2].casefold())
        for u,v in zip(x[3],y[3]))
def run(source,k,pred):
    if not pred:return None
    t,j,a,where=pred
    labels=source.schema[k]
    check(type(t)is int and 0<=t<len(labels['table_names_original'])and type(a)is int and 0<=a<6,'address')
    table=identifier(labels['table_names_original'][t])
    def col(i):
        if i==0:
            check(a==3 and i==j,'star')
            return '*'
        entries=labels['column_names_original']
        check(type(i)is int and 0<i<len(entries)and entries[i][0]==t,'column')
        return identifier(entries[i][1])
    item=col(j)
    if a:item=AGG[a]+'('+item+')'
    sql='SELECT '+item+' FROM '+table
    params=[];parts=[]
    for c,op,v in where:
        check(type(op)is int and 0<=op<3 and c>0 and (type(v)is str or number(v)),'predicate')
        parts.append(col(c)+' '+REL[op]+' ?');params.append(v)
    if parts:sql+=' WHERE '+' AND '.join(parts)
    try:return Counter(row[0]for row in source.db(k).execute(sql,params))
    except (sqlite3.Error,OverflowError):return None
def judge(a,seal):
    from r3q_spider_main import protocol
    folder=a.dest/'spider'
    raw=(folder/'r3q_spider_seal.json').read_bytes()
    check(sha(raw)==seal,'forecast')
    source=Source(a.corpus)
    record=json.loads(raw)
    check(record['protocol']==protocol(a,source),'protocol')
    path=folder/'private_spider.gz'
    h=hashlib.sha256()
    with gzip.open(path,'rb')as f:
        for line in f:h.update(line)
    check(h.hexdigest()==record['predictions'],'bundle')
    stats={};paired=defaultdict(Counter);summary=defaultdict(Counter)
    with gzip.open(path,'rb')as f:
        for split in SPLITS:
            d=Counter();arms=defaultdict(Counter);unsupported=Counter();trace=[]
            cat,side=(split.split('/')if '/'in split else (split,None))
            for row in source.rows(split):
                k=row['db_id']
                p=json.loads(next(f))
                check(set(p)==set(ARMS),'arms')
                d['n']+=1
                try:target=parse(row['sql'],source.schema[k])
                except Unsupported as err:
                    unsupported[str(err)]+=1
                    trace.append((k,None,{}))
                    continue
                d.update(supported=1,sum_truth=target[2]==4,count_star=target[1]==0,
                         filters=bool(target[3]),count=target[2]==3)
                gold=run(source,k,target)
                d['reference_executable']+=gold is not None
                cache={};hits={}
                for arm,pred in p.items():
                    key=canonical(pred)
                    if key not in cache:cache[key]=run(source,k,pred)
                    result=cache[key]
                    table=bool(pred and pred[0]==target[0])
                    logical=same(pred,target);execute=gold is not None and gold==result
                    hit=logical and execute;hits[arm]=hit
                    arms[arm].update(table=table,logical=logical,folded=same(pred,target,True),executed=execute,
                        joint=hit,done=result is not None,sum_joint=hit and target[2]==4,
                        count_joint=hit and target[2]==3,filtered_joint=hit and bool(target[3]))
                for arm in ARMS:
                    arms[arm].update(vs_star_gain=hits[arm]and not hits['star'],vs_star_harm=hits['star']and not hits[arm],
                         vs_typed_gain=hits[arm]and not hits['typed'],vs_typed_harm=hits['typed']and not hits[arm],
                         changed=p[arm]!=p['star'])
                trace.append((k,target,hits))
            check(d['n']==d['supported']+sum(unsupported.values())==record['counts'][split]['n'],'all rows')
            stats[split]=dict(total=d,unsupported=unsupported,arms=arms)
            if side=='pre':previous=trace
            if side=='post':
                c=paired[cat]
                for old,new in zip(previous,trace,strict=True):
                    c['pairs']+=1
                    if old[0]!=new[0]or not same(old[1],new[1]):continue
                    c['same_supported_target']+=1
                    for arm in ARMS:
                        u=old[2][arm];v=new[2][arm]
                        c[arm+'_kept']+=u and v
                        c[arm+'_lost']+=u and not v
                        c[arm+'_gain']+=v and not u
                summary['total'].update(d)
                for arm in ARMS:summary[arm].update(arms[arm])
        check(not f.read(1),'no tail')
    source.close()
    rec=dict(seal=seal,splits=stats,paired=paired,nlq_post=summary)
    print(write(folder/'r3q_spider_score.json',rec))
    print('dev',stats[PRIMARY])
    print('nlq',summary)
    return rec
