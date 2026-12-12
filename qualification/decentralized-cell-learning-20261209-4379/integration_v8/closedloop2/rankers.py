"""Released historical exposures and fresh training lookups, kept as different sources."""
from collections import Counter,defaultdict
import os
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):os.environ[k]='1'
import numpy as np
from market import *

HISTORY={
 'gpt-4o-retail':'27f588d9157513c3ad11de3db9e824021152d580',
 'sonnet-35-new-retail':'f2296500688950bac6c54578752ef134961aee06'}
STATIC='count_cheapest'
RANKS=['first','reverse','cheapest','most_unique',STATIC,'popularity','feature_ridge',
       'posterior','archive_advice','training_advice','half_advice','lines_no_cache']


def historical(train):
    memory={p:[] for p in train}
    n=Counter()
    for filename,pin in HISTORY.items():
        raw=gitfile('historical_trajectories/'+filename+'.json',pin)
        for row in json.loads(raw):
            uid=row['info']['task']['user_id']
            owner=profile(uid)
            if owner not in memory or not 0<=row['trial']<4:continue
            n['episodes']+=1
            orders=set()
            articles=set()
            tr=row['traj']
            for i,m in enumerate(tr):
                if m['role']!='assistant':continue
                calls=m.get('tool_calls') or []
                if not calls:continue
                name=calls[0]['function']['name']
                if name not in ('get_user_details','get_order_details','get_product_details'):continue
                obs=tr[i+1]
                check(len(calls)==1 and obs['role']=='tool' and obs['name']==name
                      and obs['tool_call_id']==calls[0]['id'],'binding')
                try:
                    args=calls[0]['function']['arguments']
                    if isinstance(args,str):args=json.loads(args)
                    result=json.loads(obs['content'])
                    if name=='get_user_details' and args['user_id']==uid:
                        orders.update(result['orders'])
                    if name=='get_order_details' and args['order_id'] in orders and result['order_id']==args['order_id']:
                        articles.update(x['product_id'] for x in result['items'])
                    if name=='get_product_details':
                        n['observed_product_reads']+=1
                        p=args['product_id']
                        if p not in articles or result['product_id']!=p:continue
                        status={sku(p,i):(v['available'],cents(v['price'])) for i,v in result['variants'].items()}
                        memory[owner].append((tok(p),status))
                        n['bound_product_reads']+=1
                except (KeyError,TypeError,ValueError):
                    n['unparsed']+=1
    check(n['episodes']==512,'training history')
    return memory,dict(n)


def train_cases(raw,tools,owners):
    cases={}
    costs=Counter()
    for owner,uid in owners.items():
        view=view_for(raw,uid)
        frame=prefix(tools,view)
        costs['prefix']+=frame.prefix
        cache={}
        for query in frame.requests:
            for p in query.lines:
                if p not in cache:
                    cache[p]=receive(tools,view,frame,p)
                    costs['catalogue']+=1
        cases[owner]=frame.requests,cache
    return cases,dict(costs)


def count(query,p):
    return sum(v<=query.cap for v in query.lines[p].values())


def fingers(q,p):
    vals=list(q.lines[p].values())
    feasible=count(q,p)
    return [1.,min(len(vals),4)/4,min(feasible,4)/4,feasible/len(vals),int(feasible>0),
            min(min(vals)/max(q.cap,1),4)/4,min(max(vals)/max(q.cap,1),4)/4,
            min(q.quantities[p],5)/5,q.percentile/100,
            int(q.status[0]=='open'),int(q.status[0]=='delivered')]


def fit(cases,history,exclude=None):
    old={}
    new={}
    conflict=set()
    counts=Counter()
    X,Y,W=[],[],[]
    for u,(queries,inventory) in cases.items():
        if u==exclude:continue
        for p,d in inventory.items():
            check(new.setdefault(p,d)==d,'catalogue disagreement')
        for p,d in history[u]:
            counts[p]+=1
            if old.setdefault(p,d)!=d:conflict.add(p)
        active=[q for q in queries if q.lines]
        for q in active:
            for p in q.lines:
                X.append(fingers(q,p))
                Y.append(int(winner(q,p,inventory[p]) is not None))
                W.append(1/(len(active)*len(q.lines)))
    for p in conflict:del old[p]
    x=np.array(X)
    y=np.array(Y)
    w=np.array(W)/sum(W)
    G=x.T@(x*w[:,None])
    h=x.T@(y*w)
    coeff=np.linalg.solve(G+np.eye(len(G))*0.01,h)
    rates={p:Fraction(1+sum(x[0] for x in vals.values()),2+len(vals)) for p,vals in old.items()}
    return dict(archive=old,training=new,rates=rates,frequency=counts,coef=coeff,
                summary=dict(historical_products=len(old),conflicted=len(conflict),contemporary_products=len(new),
                             supervised_product_cases=len(y),inventory_overlap=len(set(old)&set(new)),
                             inventory_disagreements=sum(old[p]!=new[p] for p in set(old)&set(new)),
                             coefficient_sha256=sha256(coeff.astype('<f8').tobytes()).hexdigest()))


def priority(q,p,cache):
    if p not in cache or not set(q.lines[p])<=cache[p].keys():return 1
    return 0 if winner(q,p,cache[p]) else 2


def order(mode,q,model):
    candidates=list(q.lines)
    if mode=='first':return candidates
    if mode=='reverse':return candidates[::-1]
    if mode=='lines_no_cache':return list(q.line_order)
    def score(p):
        low=min(q.lines[p].values())
        if mode=='cheapest':return low,
        if mode=='most_unique':return -len(q.lines[p]),
        static=(-count(q,p),low)
        if mode==STATIC:return static
        if mode=='popularity':return (-model['frequency'][p],*static)
        if mode=='feature_ridge':return (-float(np.dot(model['coef'],fingers(q,p))),*static)
        if mode=='posterior':return ((1-model['rates'].get(p,Fraction(1,2)))**count(q,p),*static)
        if mode=='archive_advice':return (priority(q,p,model['archive']),*static)
        if mode=='training_advice':return (priority(q,p,model['training']),*static)
        if mode=='half_advice':
            return (priority(q,p,model['training']) if int(p[-1],16)%2==0 else 1,*static)
        raise ValueError('unexpected ranker')
    return sorted(candidates,key=score)
