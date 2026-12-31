"""Sealed prediction scoring. Only aggregated counts leave the owner."""
import gzip,hashlib,json,math
from collections import defaultdict,Counter
from rq_judge import exact,compare,counterfactual
from rq_sql import execute
from r2q_policy import ARMS,TEST
from r2q_frame import frame,project,db
from sheet_split import write,sha,check
def audit(a,h):
    raw=(a.out/'r2q_seal.json').read_bytes()
    check(a.pin and a.pin==sha(raw),'seal required')
    seal=json.loads(raw)
    check(seal['split']==a.split and seal['protocol']==h,'lock')
    data=a.out/'private_predictions.jsonl.gz'
    acc=hashlib.sha256()
    with gzip.open(data,'rb')as stream:
        n=0
        for line in stream:
            check(set(json.loads(line))==set(ARMS),'arms')
            acc.update(line);n+=1
    check(acc.hexdigest()==seal['predictions']and n==seal['data']['raw'],'predictions')
    t,q,groups,meta=frame(a.data,a.split)
    check(meta==seal['data'],'membership')
    t2,q2,refs=project(a.data,a.split,True)
    check(t==t2 and q2==q,'ordered views')
    del t2,q2
    connection,pin=db(a.data,a.split)
    return data,t,q,groups,meta,refs,connection,pin
def signs(v):
    w=sum(z>0 for z in v.values());l=sum(z<0 for z in v.values());n=w+l
    small=0;term=1
    for i in range(min(w-1,l)+1):
        small+=term
        term=term*(n-i)//(i+1)
    num=small if l<=w-1 else (1<<n)-small
    return dict(win=w,loss=l,tie=len(v)-n,p=num/(1<<n),exponent=n,nonzero_bits=num.bit_length(),
                passed=num*20*len(TEST)<=(1<<n))
def score(a,h):
    path,t,q,groups,meta,ref,conn,pin=audit(a,h)
    counts={s:{k:Counter()for k in ARMS}for s in ('all','clean')}
    effects={k:Counter()for k in ARMS}
    temporal={k:Counter()for k in TEST}
    wrong=Counter();impacts=defaultdict(Counter);failed=Counter();acc=hashlib.sha256()
    with gzip.open(path,'rb')as stream:
        for (k,text),z,(group,clean),line in zip(q,ref,groups,stream,strict=True):
            acc.update(line);ans=json.loads(line)
            check(set(ans)==set(ARMS),'arms')
            typ=t[k]['types'];gold=[z['sel'],z['agg'],z['conds']]
            value=execute(conn,k,typ,gold,True)
            failed['all']+=int(value is None)
            failed['clean']+=int(clean and value is None)
            metrics={};cache={}
            for arm in ARMS:
                pred=ans[arm];identity=json.dumps(pred,ensure_ascii=False)
                if identity not in cache:cache[identity]=compare(conn,k,typ,pred,gold,value)
                issued,eq,ex,ok,row,done=cache[identity]
                metrics[arm]=ok
                for s in ('all','clean')if clean else ('all',):
                    counts[s][arm].update(n=1,issued=issued,logical=eq,execution=ex,joint=ok,rows=row,
                                      evaluated=done,wrong=issued-ok,spurious=ex*(1-eq))
                if arm=='edited'and clean and ex and not eq:
                    v=counterfactual(typ,gold,pred)
                    wrong.update(total=1,failed=int(v is None),unresolved=int(v==0),contradiction=int(bool(v)))
            if not clean:continue
            for arm in ARMS:
                delta=metrics['edited']-metrics[arm]
                effects[arm].update(changed=int(ans['edited']!=ans[arm]),repair=int(delta>0),loss=int(delta<0))
                if arm in temporal:temporal[arm][group]+=delta
            if ans['strict']is not None:
                check(ans['edited']==ans['strict']==ans['old'],'protected outputs')
                impacts['strict'].update(n=1,right=metrics['edited'])
            if ans['old']is not None and ans['edited']is not None:
                changed=''.join(str(i)for i in range(3)if exact(ans['old'])[i]!=exact(ans['edited'])[i])
                if changed:
                    impacts['changed_'+changed].update(n=1,right=metrics['edited'],old=metrics['old'])
            for category in ('agg_'+str(z['agg']),'len_'+str(len(z['conds']))):
                impacts[category].update(n=1,right=metrics['edited'],old=metrics['old'])
    conn.close()
    check(acc.hexdigest()==json.loads((a.out/'r2q_seal.json').read_bytes())['predictions'],'readback')
    tests={k:signs(v)for k,v in temporal.items()}
    clean=counts['clean']
    for arm in ARMS:
        ef=effects[arm]
        check(ef['repair']-ef['loss']==clean['edited']['joint']-clean[arm]['joint'],'paired')
    check(all(len(v)==meta['clean_clusters']for v in temporal.values()),'cluster')
    for s,table in counts.items():
        for field in table['gate']:
            if field!='n':check(table['gate'][field]==table['strict'][field]+table['added'][field],'disjoint')
    yes=lambda arm:tests[arm]['passed']and effects[arm]['repair']>effects[arm]['loss']
    gate=clean['gate'];new=clean['added'];old=effects['old']
    passes=dict(upgrade=yes('old')and 4*old['loss']<=old['repair']and old['repair']-old['loss']>=meta['clean_n']/100,
         self_edit=yes('manual')and effects['manual']['repair']>=4*effects['manual']['loss'],
         gate=4*gate['issued']>=meta['clean_n']and 100*gate['joint']>=97*gate['issued']and
              new['issued']>0 and 100*new['joint']>=95*new['issued'],
         new_memory=yes('nohead'),specific=all(yes(k)for k in TEST[2:]))
    result=dict(seal=a.pin,database=pin,protocol=h,split=a.split,table=counts,effects=effects,
                tests=tests,passes=passes,stages=dict(impacts),spurious=wrong,reference_failure=failed)
    print(write(a.out/'r2q_result.json',result))
    print(json.dumps(dict(clean=clean,effects=effects,tests=tests,passes=passes,spurious=wrong)))
