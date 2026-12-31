"""Post-lock reference scorer. No model code, weight selection or item-level reporting."""
import json,math,sqlite3
from collections import Counter,defaultdict
from rq_main import ARMS
from rq_frame import frame,parse,db
from sheet_split import check,sha,write
from rq_sql import execute,cast
TESTS=('erase','ewma','coupled','expiry','bag')
def exact(r):
    j,a,c=r
    return j,a,frozenset((col,op,str(x).lower())for col,op,x in c)
def compare(conn,k,t,request,gold,answer):
    if request is None:return (0,0,0,0,0,0)
    got=execute(conn,k,t,request,True)
    eq=exact(request)==exact(gold)
    ex=answer is not None and got is not None and got[0]==answer[0]
    row=answer is not None and got is not None and got[1]==answer[1]
    return tuple(map(int,(True,eq,ex,eq and ex,row,got is not None)))
def counterfactual(types,gold,pred):
    """Search one finite witness, not a completeness test for SQL equivalence."""
    con=sqlite3.connect(':memory:')
    check(all(x in ('real','text')for x in types),'types')
    con.execute('CREATE TABLE table_1_0 ('+', '.join('col'+str(j)+' '+t for j,t in enumerate(types))+')')
    n=0
    try:
        for query in (gold,pred):
            for variant in (1,2,3):
                row=[(1000+97*j+23*variant) if ty=='real'else 'x'+str(j)+'v'+str(variant)for j,ty in enumerate(types)]
                for j,op,x in query[2]:
                    v=cast(types[j],x)
                    if op==0:row[j]=v
                    elif types[j]=='real':row[j]=v+(1 if op==1 else -1)*variant
                    else:return None
                con.execute('INSERT INTO table_1_0 VALUES ('+','.join('?'*len(row))+')',row)
                n+=1
                p=execute(con,'1-0',types,pred)
                g=execute(con,'1-0',types,gold)
                if p is not None and g is not None and p!=g:return n
        return 0
    except (OverflowError,ValueError,sqlite3.Error):
        return None
    finally:con.close()
def signs(groups):
    w=sum(v>0 for v in groups.values())
    l=sum(v<0 for v in groups.values())
    n=w+l
    # Null symmetric cluster signs conditional on non-ties. Single-sided, Bonferroni.
    m=min(w-1,l)
    small=sum(math.comb(n,k) for k in range(m+1))
    numerator=small if l<=w-1 else (1<<n)-small
    return dict(win=w,loss=l,tie=len(groups)-n,p=numerator/(1<<n),numerator=str(numerator),
                power=n,passed=numerator*20*len(TESTS)<=(1<<n))
def score(a,h):
    raw=(a.out/'rq_seal.json').read_bytes()
    check(a.pin and sha(raw)==a.pin,'receipt required before reading references')
    seal=json.loads(raw)
    check(seal['protocol']==h and seal['partition']==a.split,'binding')
    raw=(a.out/'private_predictions.json').read_bytes()
    check(sha(raw)==seal['predictions'],'predictions')
    predictions=json.loads(raw)
    t,q,fr,meta=frame(a.data,a.split)
    check(meta==seal['data'] and len(q)==len(predictions),'denominator')
    tabs,pairs,labels=parse(a.data,a.split,True)
    check(tabs==t and pairs==q,'label pairing')
    dbconn,pin=db(a.data,a.split)
    allcounts={b:{k:Counter()for k in ARMS}for b in ['all','clean']}
    pairs={k:Counter()for k in ARMS}
    groups={k:Counter()for k in TESTS}
    agg=defaultdict(Counter);where=defaultdict(Counter)
    fake=Counter();dataset=Counter()
    for (key,txt),ref,(cl,clean),bundle in zip(q,labels,fr,predictions,strict=True):
        check(set(bundle)==set(ARMS),'arms')
        t1=t[key]['types']
        goal=[ref['sel'],ref['agg'],ref['conds']]
        value=execute(dbconn,key,t1,goal,True)
        dataset['gold_failure']+=value is None
        dataset['clean_failure']+=clean and value is None
        metrics={}
        for k in ARMS:
            r=bundle[k]
            issued,eq,ex,ok,rows,ran=compare(dbconn,key,t1,r,goal,value)
            metrics[k]=ok
            for b in (['all','clean']if clean else ['all']):
                allcounts[b][k].update(n=1,issued=issued,logical=eq,execution=ex,joint=ok,rows=rows,
                                        evaluated=ran,bad_attempt=issued-ok,spurious=ex*(1-eq))
            if k=='clock'and clean:
                for group in [agg[str(ref['agg'])],where[str(len(ref['conds']))]]:
                    group.update(n=1,logical=eq,execution=ex,joint=ok)
                if ex and not eq:
                    w=counterfactual(t1,goal,r)
                    fake.update(total=1,failed=int(w is None),undetected=int(w==0),contradiction=int(bool(w)))
        if clean:
            for k in ARMS:
                delta=metrics['clock']-metrics[k]
                pairs[k].update(changed=int(bundle['clock']!=bundle[k]),repair=int(delta>0),loss=int(delta<0))
                if k in groups:groups[k][cl]+=delta
    dbconn.close()
    clean=allcounts['clean']
    for k in ARMS:
        p=pairs[k]
        check(p['repair']-p['loss']==clean['clock']['joint']-clean[k]['joint'],'pair')
    sign={k:signs(v)for k,v in groups.items()}
    # Evidence is conditional on this generator and content partition only.
    check(len(groups['erase'])==meta['clean_clusters'],'cluster coverage')
    dims=clean['strict']
    qualification=dict(accuracy=10*clean['clock']['joint']>=7*meta['clean_n'],
        shortlist=dims['issued']*10>=dims['n'] and dims['joint']*100>=97*dims['issued'],
        temporal=sign['erase']['passed']and clean['clock']['joint']>clean['erase']['joint'],
        specific=all(sign[k]['passed']and clean['clock']['joint']>clean[k]['joint']for k in TESTS))
    report=dict(seal=a.pin,protocol=h,split=a.split,database=pin,table=allcounts,paired=pairs,signs=sign,
                aggregate=dict(agg),where=dict(where),reference=dataset,collision=fake,qualification=qualification)
    print(write(a.out/'rq_result.json',report))
    print(json.dumps(dict(main=clean['clock'],strict=clean['strict'],tests=pairs,goals=qualification,fake=fake)))
