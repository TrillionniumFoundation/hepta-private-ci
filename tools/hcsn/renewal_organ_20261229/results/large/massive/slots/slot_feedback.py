"""A finite targeted repair using binary feedback on potential flips, with a costed local oracle."""
from slot_capacity import *
from collections import defaultdict,Counter
import hashlib
COST='e9d70a6dead521751eb66a75e38a76c57ae21c179cfdba234dcb067d211fd658'
DIRECTIONS={k:(2 if k%8==0 else 9)for k in range(1,513)}
def offer(A,P,spans):
    old=P.argmax(1)
    groups=groupids(A,spans,old,'context')
    t=np.where(A[:,201]>0,BELL,BOOK)
    req=P.max(1)-P[np.arange(len(t)),t]+(old<t)
    caps=16*(A[:,ACTIVE]@np.array(LIMIT))
    need((req>=0).all() and np.array_equal(req==0,old==t)and np.max(groups)<=512,'margin')
    return groups,req,caps,old,t
def proposals(groups,req,caps,mask):
    jobs=defaultdict(lambda:defaultdict(list))
    for j in np.flatnonzero((req>0)&(req<=caps)&(groups>0)&np.repeat(mask,2)):
        jobs[int(groups[j])][int(req[j])].append(int(j))
    return {k:dict(z)for k,z in jobs.items()}
def repair(jobs,ask):
    field=np.zeros(513,dtype='i4')
    support=Counter();negative=0;queries=0;total=0;exposure=0
    for k in sorted(jobs):
        thresholds=jobs[k]
        total+=sum(map(len,thresholds.values()))
        for q in sorted(thresholds):
            ok=True
            for j in thresholds[q]:
                queries+=1
                if not ask(j,DIRECTIONS[k]):
                    ok=False;negative+=1
                    break
            if not ok:break
            field[k]=q
            support[k]+=len(thresholds[q])
        if field[k]>0:exposure+=1
    return field,support,dict(groups=len(jobs),eligible=total,queries=queries,negative=negative,
        approved=sum(support.values()),active=exposure,lower_bound=sum(support.values())+negative)
def guarded(field,support,m):
    return np.array([v if support[j]>=m else 0 for j,v in enumerate(field)],'i4')
def stream(jobs,ask):
    # Online until a veto is encountered. Only consecutive successful thresholds become visible.
    # With unsorted arrival retain (level, feedback) counts until a batch is closed.
    allrows=sorted((i,k,v)for k,z in jobs.items()for v,jj in z.items()for i in jj)
    seen=defaultdict(set);bad=defaultdict(lambda:2**31)
    used=0;down=0
    for i,k,v in allrows:
        if v>=bad[k]:continue
        used+=1
        if ask(i,DIRECTIONS[k]):seen[k].add(v)
        else:
            bad[k]=v
            if max(seen[k],default=0)>=v:down+=1
    result=np.zeros(513,'i4')
    for k,values in seen.items():result[k]=max([u for u in values if u<bad[k]],default=0)
    return result,dict(queries=used,retreat=down)
def panel(source_dir,pred,storage):
    seal=pinned(pred/'slot_seal.json',SEAL)
    need(sha((source_dir/'slot_source.json').read_bytes())==seal['source'],'panel')
    X=get(source_dir,'x')
    mask=np.array(get(source_dir,'keep'))
    A,C,P,spans=bank(X,'hcsn',storage/'intent_1B.npz')
    need(spans==pinned(pred/'terms.json',seal['terms'])['hcsn'],'spans')
    need(sha(P.argmax(1).astype('u1').tobytes())==seal['arms']['base'],'prior')
    return A,C,P,spans,mask
def bitsource(source_dir):
    answers=get(source_dir,'y')
    def ask(i,dest):
        return answers[i//2][i%2][0]==dest
    return ask
def solve(d,source_dir,pred,storage,capacities):
    A,C,P,spans,mask=panel(source_dir,pred,storage)
    group,req,caps,old,t=offer(A,P,spans)
    ask=bitsource(source_dir)
    def update(mask):
        jobs=proposals(group,req,caps,mask)
        field,support,info=repair(jobs,ask)
        alt,st=stream(jobs,ask)
        need(np.array_equal(alt,field),'online')
        return field,support,dict(ordered=info,stream=st)
    field,support,info=update(mask)
    # Compare the query-based result to the full-label optimizer only after solving.
    prev=pinned(capacities/'slot_capacity.json',COST)
    need(prev['results']['context']['field']['weights']==field[1:].tolist(),'optimum')
    q=facts(source_dir,pred,storage)
    folds=np.random.default_rng(963042).permutation(len(mask))%5
    thresholds=[1,2,3,4,6,8,12,16]
    out={m:np.zeros(len(A),'i4')for m in thresholds}
    split=[]
    for i in range(5):
        f,s,row=update(mask&(folds!=i))
        split.append(row)
        use=np.repeat(mask&(folds==i),2)
        for m in thresholds:out[m][use]=guarded(f,s,m)[group[use]]
    perf={}
    for m in thresholds:
        bounded=guarded(field,support,m)
        perf[str(m)]=dict(n=int((bounded!=0).sum()),replay=evaluate(q,mask,bounded[group]),held=evaluate(q,mask,out[m]))
    save(d,'slot_feedback.json',dict(seal=SEAL,capacity=COST,cost=info,split=split,thresholds=perf,
        field=field.tolist(),support=dict(support)))
