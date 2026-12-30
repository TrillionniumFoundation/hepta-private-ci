"""Exact ten-bias HIA edits on fixed score partitions, without optimization by gradient."""
from pathlib import Path
import sys,time,json
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
import command_bank as bank
import command_native as c
from command_native import check,file_sha,lock_weights,dispatch,grade
NAMES=('global','winner','pair','ordered')
S=2**24

def routes(q):
    a,b=np.argsort(-q,axis=1,kind='stable')[:,:2].T
    return {'global':np.zeros_like(a),'winner':a,'pair':10*np.minimum(a,b)+np.maximum(a,b),
            'ordered':10*a+b},a,b

def evidence(q,ask):
    ids=np.arange(len(q))
    r,a,b=routes(q)
    ok=ask(ids,a)
    no=ids[~ok]
    right=no[ask(no,b[no])]
    gap=q[ids,a]-q[ids,b]
    seen=ids[ok].tolist()
    # Same contiguous input batches for each route. Within each batch sort by gap.
    order=[]
    for sub in np.array_split(ids,4):
        order.append(sorted([int(i) for i in right if sub[0]<=i<=sub[-1]],key=lambda i:(int(gap[i]),i)))
    check(len(right)==sum(map(len,order)) and len(seen)==2112,'common answers')
    return r,a,b,seen,order

def predict(lib,x,origin,r,ids,table):
    pred=np.empty(len(x),dtype='<i8')
    check(set(map(int,r)).issubset(ids.tolist()),'missing route')
    for key,b in zip(ids,table,strict=True):
        use=np.flatnonzero(r==key)
        if len(use):
            w=origin.copy()
            w[:,-1]=b
            pred[use]=dispatch(lib,x[use],w).argmax(1)
    return pred

def all_keys(mode):
    if mode=='global':return [0]
    if mode=='winner':return list(range(10))
    return [10*i+j for i in range(10) for j in range(10) if (i<j if mode=='pair' else i!=j)]

def fit(mode,e,q,x,W,lib,eng,inherit=()):
    r,a,b,seen,batches=e
    group=r[mode]
    keys=all_keys(mode)
    solvers={k:c.Joint(W[:,-1],eng) for k in keys}
    for i in seen:check(solvers[group[i]].add(q[i],int(a[i])),'first')
    # If all candidates terminate at j, mergeable iff each induced path back to j is nonpositive.
    exact=set()
    if mode=='ordered':
        for i in sum(batches,[]):
            f=solvers[group[i]].control.F
            j=int(b[i])
            threshold=[-((int(q[i,j])-int(v)-int(h<j))//S) for h,v in enumerate(q[i])]
            if max(int(f[j,h])+w for h,w in enumerate(threshold))<=0:exact.add(i)
    admitted=set()
    for i in sorted(inherit):
        check(solvers[group[i]].add(q[i],int(b[i])),'inheritance')
        admitted.add(i)
    history=[]
    ids=np.array(keys,dtype='<i8')
    tables=[]
    for batch in batches:
        for i in batch:
            if i not in admitted and solvers[group[i]].add(q[i],int(b[i])):admitted.add(i)
        pairs=[solvers[k].solve() for k in keys]
        table=np.stack([p[0] for p in pairs])
        after=predict(lib,x,W,group,ids,table)
        check(np.array_equal(after[seen],a[seen]),'all correct retained')
        at=sorted(admitted)
        check(np.array_equal(after[at],b[at]),'edits retained')
        history.append(dict(admitted=len(admitted),max_radius=int(max(p[1] for p in pairs)),
            changed=int((after!=a).sum()),edited_routes=int(np.any(table!=W[:,-1],1).sum())))
        tables.append(table)
    if mode=='ordered':check(admitted==exact,'sharp capacity')
    check(set(inherit)<=admitted,'nested sets')
    return ids,np.stack(tables),admitted,dict(history=history,parents=len(inherit),
        exact=len(exact) if mode=='ordered' else None,protected=len(seen),groups=len(ids),
        attempted=sum(map(len,batches)),calls=sum(s.calls for s in solvers.values()))

def src():return dict(main=file_sha(Path(__file__)),control=c.sources(),bank=file_sha(Path(bank.__file__)))
def capture(root,pin,library,engine,out):
    start=time.monotonic()
    out.mkdir(mode=0o700)
    lib=c.g.runtime(library)
    eng=c.native.library(engine)
    with bank.read(root,pin) as f:
        x=f['validation'];W=f['origin'];y=f['validation_truth']
        s=dispatch(lib,x,W)
        obs=evidence(s,lambda ids,p:y[ids]==p)
        arrays={}
        audit={}
        accepted={}
        for mode,base in [(k,None) for k in NAMES]+[('winner','global'),('ordered','nested_winner')]:
            tag=('nested_' if base else '')+mode
            keys,tables,kept,log=fit(mode,obs,s,x,W,lib,eng,() if not base else accepted[base])
            arrays[tag+'_keys']=keys
            arrays[tag+'_body']=tables
            audit[tag]=log
            accepted[tag]=kept
            check(np.array_equal(s,dispatch(lib,x,W)),'restore')
        check(accepted['nested_ordered']==accepted['ordered'],'same capacity')
        check(np.array_equal(arrays['ordered_body'][-1],arrays['nested_ordered_body'][-1]),'unique minimizer')
        arrays=lock_weights(out/'routes.npz',arrays)
        test=f['testing']
        routing,original,_=routes(dispatch(lib,test,W))
        votes={'origin':original}
        for tag in audit:
            mode=tag.removeprefix('nested_')
            keys=arrays[tag+'_keys']
            for j,table in enumerate(arrays[tag+'_body'],1):
                votes[tag+'_'+str(j)]=predict(lib,test,W,routing[mode],keys,table)
    lock_weights(out/'votes.npz',votes)
    record=dict(origin=pin,source=src(),library=c.g.LIB,engine=c.native.LIB,
        first_bits=len(s),second_bits=len(s)-len(obs[3]),frozen_routes=True,
        variants=audit,native_test=len(test)*len(votes),rollback=True,unique_ordered=True,
        tables=file_sha(out/'routes.npz'),votes=file_sha(out/'votes.npz'),gpu=False,elapsed=time.monotonic()-start)
    with (out/'seal.json').open('x') as f:json.dump(record,f,sort_keys=True)
    return dict(pin=file_sha(out/'seal.json'),receipt=record)
def report(v,y,who):
    scores={}
    _,ids=np.unique(who,return_inverse=True)
    for k,p in v.items():
        r=grade(p,y)
        d=c.compare(p,v['origin'],y,ids)
        scores[k]=dict(correct=r['correct'],macro=r['macro'],**d,utility=d['wins']-2*d['losses'])
    return scores
def evaluate(root,out,pin):
    check(file_sha(out/'seal.json')==pin,'pin')
    m=json.loads((out/'seal.json').read_bytes())
    check(m['source']==src() and file_sha(out/'routes.npz')==m['tables'] and file_sha(out/'votes.npz')==m['votes'],'freeze')
    with bank.read(root,m['origin']) as f,np.load(out/'votes.npz',allow_pickle=False) as v:
        y=f['testing_truth'];who=f['testing_who'];keep=f['keep']
        full=report(v,y,who)
        clean=report({k:p[keep] for k,p in v.items()},y[keep],who[keep])
        check(full['origin']['correct']==2417 and clean['origin']['correct']==2353,'shared parent')
    a=m['variants']
    more=a['ordered']['exact']>a['global']['history'][-1]['admitted']
    beats=all(t['ordered_4'][metric]>t[k][metric] for t in (full,clean)
        for metric in ('correct','macro') for k in ('global_4','origin'))
    return dict(full=full,unique=clean,pin=pin,capacity=more,better=beats,
          passes=more and beats,lossless=full['ordered_4']['losses']==0)
if __name__=='__main__':
    mode=sys.argv[1];args=sys.argv[2:]
    if mode=='capture':d=capture(Path(args[0]),args[1],*map(Path,args[2:]))
    elif mode=='grade':d=evaluate(Path(args[0]),Path(args[1]),args[2])
    else:raise ValueError('mode')
    print(json.dumps(d,sort_keys=True,allow_nan=False,indent=1))
