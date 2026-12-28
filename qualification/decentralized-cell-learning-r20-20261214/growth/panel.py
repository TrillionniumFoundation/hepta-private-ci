"""Task coverage, distinct sources, duplicates and computation are varied separately."""
from sample import *
from solve import invmul
from evaluate import correct,false,utility
import hashlib
from collections import defaultdict

def fit(kern,knew,label,reg=4.):
    return knew@invmul(kern+reg*np.eye(len(kern)),d.Y[label])

def run(s):
    P=defaultdict(lambda:np.full((len(SEEDS),len(ALL)),-1,dtype=np.int8))
    logs=[]
    sizes=[]
    total=0
    for c,f,te,seed,bags in splits(s):
        t=SEEDS.index(seed)
        valid=[row for row in bags if row[2]>=8]
        assert 43<=len(valid)<=57
        sizes.append(len(valid))
        train=np.array([[q[1][j][:8] for j in sorted(q[1])] for q in valid[:32]])
        assert train.shape==(32,3,8)
        for ids in (d.prefix,alias,c.masks[2][0]):
            assert len(np.unique(ids[train]))==train.size
        def record(key,scores):
            pred=scores.argmax(1)
            assert np.all(P[key][t,te]<0)
            P[key][t,te]=pred
        def process(claim,ids):
            r=ids.ravel()
            a=d.X[r].astype(float)
            b=c.B[r,:512]
            x=d.X[te].astype(float)
            z=c.B[te,:512]
            aa=a@a.T
            xa=x@a.T
            bb=b@b.T
            zb=z@b.T
            one=fit(aa+1,xa+1,r)
            two=fit(bb+1,zb+1,r)
            joint=fit(aa+bb+1,xa+zb+1,r)
            for name,v in [('state',one),('text',two),('average',(one+two)/2),('joint',joint)]:
                record(claim+'/'+name,v)
            if claim=='32x2':
                aa=np.column_stack([a,np.ones(len(a))]).astype(np.int64)
                label=d.Y[r].astype(np.int64)
                x=np.column_stack([x,np.ones(len(x))])
                g=aa.T@aa
                m=aa.T@label
                def learner(g,m,coeff):return invmul(g+coeff*np.eye(len(g)),m.astype(float))
                base=learner(g,m,4)
                check=x@base
                assert np.max(abs(check-one))<1e-9 and np.array_equal(check.argmax(1),one.argmax(1))
                for holders in (1,4,32):
                    parts=np.repeat(np.arange(32)%holders,6)
                    h=sum(aa[parts==u].T@aa[parts==u] for u in range(holders))
                    q=sum(aa[parts==u].T@label[parts==u] for u in range(holders))
                    assert np.array_equal(h,g) and np.array_equal(q,m)
                    assert np.array_equal(learner(h,q,4),base)
                clone=np.tile(aa,(4,1))
                y4=np.tile(label,(4,1))
                c4=clone.T@clone
                t4=clone.T@y4
                assert np.array_equal(c4,4*g) and np.array_equal(t4,4*m)
                w=learner(c4,t4,16)
                assert np.max(abs(w-base))<1e-11 and np.array_equal((x@w).argmax(1),check.argmax(1))
                unscaled=x@learner(c4,t4,4)
                assert np.max(abs(unscaled-x@learner(g,m,1)))<1e-9
                record('copies',unscaled)
                changed=int(np.sum(unscaled.argmax(1)!=one.argmax(1)))
                logs.append(dict(seed=seed,fold=f,n=len(te),eligible=len(valid),unadjusted_changes=changed))
        for n in (8,16,32):
            for depth in ((2,4,8) if n==8 else (2,4)):
                process(f'{n}x{depth}',train[:n,:,:depth])
        for j in range(3):process('source'+str(j),train[:8,j,:6])
        total+=1
        if t==4:print('completed',f,flush=True,file=sys.stderr)
    assert total==100 and len(P)==41 and all(np.min(x)>=0 for x in P.values())
    assert all(sum(v['n'] for v in logs if v['seed']==seed)==len(ALL) for seed in SEEDS)
    scores={}
    for key,b in P.items():
        arms=[]
        for p in b:
            h=correct(p);wrong=false(p)
            arms.append([h.sum(),h[d.y!=0].sum(),wrong.sum(),h.sum()-wrong.sum()])
        scores[key]=dict(totals=np.asarray(arms).tolist(),mean=np.mean(arms,axis=0).tolist(),
            decisions=hashlib.sha256(b.tobytes()).hexdigest())
    users,owner=np.unique(d.owner,return_inverse=True)
    assert len(users)==87
    mass=np.bincount(owner)
    weights=np.random.default_rng(2841).multinomial(len(users),np.ones(len(users))/len(users),size=10000)
    n=weights@mass
    def diff(old,new):
        a=[P[v] for v in old]
        b=P[new]
        result={}
        for tag,fun in [('hit',correct),('net',utility),('false_fire',false)]:
            delta=np.array(list(map(fun,b)))-np.mean([np.array(list(map(fun,q)))for q in a],axis=0)
            v=np.bincount(owner,weights=delta.mean(0))
            result[tag]=dict(delta=float(v.sum()),seeds=delta.sum(1).tolist(),positive=int(sum(v>1e-9)),
                negative=int(sum(v< -1e-9)),interval_pp=np.quantile(100*(weights@v)/n,[.025,.975]).tolist())
        return result
    pairs={'clone_state':diff(['32x2/state'],'copies')}
    for method in ('joint','state','text','average'):
        for a,b in (('8x8','16x4'),('16x4','32x2'),('8x8','32x2'),('8x2','32x2'),('8x4','32x4'),('32x2','32x4')):
            pairs[f'{a}_to_{b}/{method}']=diff([a+'/'+method],b+'/'+method)
        pairs['sources/'+method]=diff([f'source{i}/'+method for i in range(3)],'8x2/'+method)
    for k in ('8x8','16x4','32x2','32x4'):
        pairs[k+'/join']=diff([k+'/average'],k+'/joint')
    return dict(arms=scores,checks=logs,pairs=pairs,eligible=[min(sizes),max(sizes)],seeds=SEEDS)
if __name__=='__main__':
    if not __debug__:raise ValueError('assertions required')
    print(json.dumps(run(Path(sys.argv[1])),indent=1,sort_keys=True))
