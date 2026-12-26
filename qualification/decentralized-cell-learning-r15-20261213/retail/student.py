"""Leave-one-account-out policy. User goal cards and pending inventory at inference."""
import csv
import hashlib
import json
import os
import re
import sys
from collections import Counter
from pathlib import Path
os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np

from upstream import HERE,REASONS,SOURCES,toolkit,owner,logs,writes

def text(task):
    card=task['user_scenario']['instructions']
    return ' '.join(str(card.get(k) or '') for k in
                    ('reason_for_call','task_instructions','known_info','unknown_info')).lower()

def pending(db,u):
    return {} if u is None else {k:db.orders[k] for k in db.users[u].orders if db.orders[k].status=='pending'}

def features(card,orders):
    tokens=re.findall('[a-z]+',card)
    bag=np.zeros(256)
    for gram in [*tokens,*(a+' '+b for a,b in zip(tokens,tokens[1:]))]:
        key=hashlib.sha256(gram.encode()).digest()
        bag[key[0]]+=1 if key[1]%2 else -1
    bag/=max(1,np.linalg.norm(bag))
    cost={k:sum(x.price for x in o.items) for k,o in orders.items()}
    cues=['cancel','pending','mistake','no longer','not need','return','exchange','refund',
          'change','modify','all','except','never','rather','if ','only','do not','instead',
          'damag','not available','address','credit','lost','different','wrong','ordered']
    z=np.array([s in card for s in cues],dtype=float)
    out=[]
    for key,order in orders.items():
        names={x.name.lower() for x in order.items}
        matches=[x for x in names if x in card]
        partial=[x for x in names if any(len(t)>3 and t in tokens for t in x.split())]
        rules=[1.,len(orders)==1,len(orders)>2,len(order.items)==1,key.lower() in card,
               any(x.item_id in card for x in order.items),bool(matches),bool(partial),
               len(matches)==len(names),cost[key]==max(cost.values()),cost[key]==min(cost.values())]
        c=np.array(rules,dtype=float)
        out.append(np.r_[c,z,bag,c[1:,None].__mul__(z[[0,1,2,3,10,11,14,15]]).ravel()*.4])
    return out

def outcomes(orders,record,success=False):
    votes=np.zeros((len(orders),3))
    for reward,calls in record:
        if success and not reward:
            continue
        chosen={k:REASONS.index(r)+1 for k,r in calls if k in orders and r in REASONS}
        for i,key in enumerate(orders):
            votes[i,chosen.get(key,0)]+=1
    return votes

def simulator(db,Tool,u,commands):
    if u is None:
        assert not commands
        return b''
    # Each run receives new copies of only the affected simulated account and its orders.
    obj=Tool()
    user=db.users[u].model_copy(deep=True)
    orders={k:db.orders[k].model_copy(deep=True) for k in user.orders}
    obj.db=db.model_copy(update={'users':{u:user},'products':{},'orders':orders})
    for key,r in commands:
        assert key in orders
        obj.cancel_pending_order(key,r)
    return obj.db.model_dump_json().encode()

def responses(rows,orders):
    return [(k,REASONS[c-1]) for k,c in zip(orders,rows,strict=True) if c]

def score(target,pred,correct):
    a,b=dict(target),dict(pred)
    return [int(correct),int(bool(a)),len(b),len(a),len(b.keys()-a.keys()),len(a.keys()-b.keys()),
            sum(a[k]!=b[k] for k in a.keys()&b.keys()),int(correct and bool(a))]

COLS='equal,positive,student_writes,target_writes,extra,missed,wrong_reason,positive_equal'.split(',')
def train_predict(XX,Y,idx,j):
    # Solve a primal/dual-equivalent ridge objective in example space.
    x=XX[idx]
    M=x@x.T+np.eye(len(idx))
    z=np.linalg.solve(M,Y[idx].reshape(len(idx),-1))
    return (XX[j]@x.T@z).reshape(len(j),-1,3)

def main(repo,out):
    db,tasks,Tool=toolkit(repo)
    traces,meta=logs(repo,tasks)
    owners=[owner(db,t) for t in tasks]
    orders=[pending(db,u) for u in owners]
    cards=[text(t) for t in tasks]
    x=[];y=[];q=[];indices=[]
    for i,t in enumerate(tasks):
        current=orders[i]
        indices.append(np.arange(len(x),len(x)+len(current)))
        if not current:
            assert not writes(t)
            continue
        x.extend(features(cards[i],current))
        per_source=np.stack([outcomes(current,traces[t['id'],s]) for s in SOURCES],axis=1)
        assert np.all(per_source.sum(axis=2)==4)
        avg=per_source.mean(axis=1,keepdims=True)
        y.extend(np.concatenate([avg,per_source],axis=1)/4)
        q.extend(sum(outcomes(current,traces[t['id'],s],True) for s in SOURCES))
    x=np.array(x)
    y=np.array(y)
    q=np.array(q)
    records=[]
    cache={}
    assignment=list(dict.fromkeys(owners))
    agreement=0.
    for i,t in enumerate(tasks):
        o=orders[i]
        u=owners[i]
        valid=indices[i]
        identity=assignment.index(u)
        if len(valid):
            if u not in cache:
                other=[j for j in range(len(tasks)) if owners[j]==u]
                goal_cards={cards[j] for j in other}
                tr=np.concatenate([idx for j,idx in enumerate(indices)
                                  if owners[j]!=u and cards[j] not in goal_cards])
                test=np.concatenate([indices[j] for j in other])
                assert len(set(tr)&set(test))==0
                scores=train_predict(x,y,tr,test)
                sidx=tr[q[tr].sum(axis=1)>0]
                succ=train_predict(x,q/q.sum(axis=1,keepdims=True).clip(min=1),sidx,test)
                e=np.max(abs(scores[:,0]-scores[:,1:].mean(axis=1)))
                agreement=max(agreement,e)
                assert e<1e-9
                assert np.array_equal(scores[:,0].argmax(1),scores[:,1:].mean(axis=1).argmax(1))
                cache[u]=dict(zip(test,np.concatenate([scores,succ],axis=1)))
            policy=np.stack([cache[u][j] for j in valid])
            decisions=policy.argmax(axis=2).T.tolist()
        else:
            decisions=[[] for _ in range(6)]
        outputs=dict(zip(['pooled',*SOURCES,'success'],[responses(r,o) for r in decisions]))
        outputs['keep']=[]
        outputs['keyword']=[(k,REASONS[int('mistake' in cards[i])]) for k in o if 'cancel' in cards[i]]
        target=writes(t)
        gold=simulator(db,Tool,u,target)
        for name,calls in outputs.items():
            state=simulator(db,Tool,u,calls)
            good=state==gold
            assert good==(dict(target)==dict(calls))
            records.append([i,identity,name,*score(target,calls,good)])
    out.mkdir(exist_ok=True,parents=True)
    with (out/'accounts.csv').open('w') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(['row','anonymous_account','method',*COLS])
        w.writerows(records)
    stats={}
    by={}
    for name in outputs:
        counts=np.array([r[3:] for r in records if r[2]==name])
        stats[name]=dict(zip(COLS,counts.sum(axis=0).tolist()))
        a=np.zeros(len(assignment))
        np.add.at(a,[assignment.index(u) for u in owners],counts[:,0])
        by[name]=a
    rng=np.random.default_rng(151)
    ix=rng.integers(0,len(assignment),size=(20000,len(assignment)))
    den=np.bincount([assignment.index(u) for u in owners])[ix].sum(axis=1)
    contrast={k:np.quantile((by['pooled']-v)[ix].sum(axis=1)/den,[.025,.975]).tolist()
              for k,v in by.items()}
    report=dict(tasks=len(tasks),accounts=len(set(owners)-{None}),no_owner=owners.count(None),
                pending_rows=len(x),cards=len(set(cards)),sources=meta,
                all_decisions_match_central=True,max_roundoff_below_1e9_inverse=bool(agreement<1e-9),
                results=stats,pooled_minus_others_description=contrast)
    (out/'report.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
    for key,val in stats.items():
        print(key,*val.values())

if __name__=='__main__':
    main(sys.argv[1],Path(sys.argv[2]) if len(sys.argv)>2 else HERE)
