"""Cross-fitted residual link with a selective second invocation. Offline only."""
import csv, hashlib, io, json, os, sys
from collections import defaultdict
from pathlib import Path
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','BLIS_NUM_THREADS'):
    os.environ[k]='1'
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]/'decentralized-cell-learning-r13-20261212'
if not ROOT.exists():ROOT = HERE.parent/'r13'
sys.path.insert(0,str(ROOT/'wsp'))
import dynamic as d
from dynamic import X,Y,y,np

SEEDS = (17,29,43)
N = len(X)
assert N==15607 and Y.shape==(N,27)
ALIAS = np.unique(X,axis=0,return_inverse=True)[1]
I = np.arange(318)
A = np.r_[0:62,62:256:2]
B = np.r_[0:62,63:256:2]
assert len(A)==len(B)==159
EYE = np.eye(27)
REPLAY = ('avg','add','serial','reverse','cut','miswire')
BASIC = ('a','b','central','wsp','matched')
ROUTED = ('gate','reverse_gate','margin','random','hit','positive','cost05','cost20',
          'gate_cut','gate_miswire','gate_add','gate_avg')


def separate(train, hold):
    assert len(hold)>0
    ok = np.ones(len(train),bool)
    for u in (d.owner,d.prefix,ALIAS):
        ok &= ~np.isin(u[train],u[hold])
    z = train[ok]
    for u in (d.owner,d.prefix,ALIAS):
        assert not np.intersect1d(u[z],u[hold]).size
    return z


def dictionary(rows):
    x = X[rows].astype(float)
    assert len(x)>0
    c = np.empty((d.P,27))
    c[:61] = x.T @ Y[rows]
    c[61] = Y[rows].sum(0)
    for j in range(27):
        m=x[y[rows]==j]
        c[62:,j]=(m.T@m)[d.A,d.B]
    return d.choose(c,256)


def solve(x,z):
    return d.ridge(x.T@x,x.T@z)


def fit(rows,first=None,controls=False):
    # This is the only step that reads training labels for the heads.
    branches=[]
    for bit in (0,1):
        p = np.flatnonzero(X[rows,47]==bit)
        ids = dictionary(rows[p])
        u = d.feat(X[rows[p]],ids)
        t = Y[rows[p]]
        h = dict(ids=ids, a=solve(u[:,A],t), b=solve(u[:,B],t))
        if first is not None:
            a,b = (z[p] for z in first)
            h['add'] = solve(u[:,B],t-a)
            for name,prev,col in [('serial',a,B),('reverse',b,A)]:
                code = EYE[prev.argmax(1)]
                z = np.column_stack((u[:,col[:132]],code))
                assert z.shape[1]==159
                h[name] = solve(z,t-prev)
        if controls:
            h['wsp'] = solve(u,t)
            h['matched'] = solve(u[:,:212],t)
            h['central'] = solve(u[:,np.r_[A,B]],t)
            # Duplicated affine coordinates in the central fit have equal
            # optimum coefficients. Collapse them with half ridge penalty.
            g = u[:,:256].T@u[:,:256]
            g.flat[::257] += np.r_[np.full(62,2.),np.full(194,4.)]
            q = np.linalg.solve(g,u[:,:256].T@t)
            assert abs(u[:,np.r_[A,B]]@h['central']-u[:,:256]@q).max()<1e-9
        branches.append(h)
    return branches


def predict(model,x,mode,first=None,keep_last=None):
    # Service boundary. No row IDs or targets enter the heads.
    out = np.empty((len(x),27))
    for bit,h in enumerate(model):
        p = np.flatnonzero(x[:,47]==bit)
        if not len(p):continue
        if mode in BASIC or mode=='add':
            col = dict(a=A,b=B,wsp=I,central=np.r_[A,B],matched=I[:212],add=B)[mode]
            if mode=='matched':
                for width in (211,212):
                    q=p[keep_last[p]==(width==212)]
                    if len(q):
                        z=d.feat(x[q],h['ids'][:width])
                        out[q]=z@h[mode][:width]
                continue
            z = d.feat(x[p],h['ids'][col]) if mode!='central' else d.feat(x[p],h['ids'][:256])[:,col]
            out[p] = z@h[mode]
            if mode=='add':out[p] += first[p]
        elif mode=='avg':
            z = d.feat(x[p],h['ids'][B])
            out[p] = (first[p]+z@h['b'])/2
        else:
            backward = mode=='reverse'
            assert mode in ('serial','reverse','cut','miswire')
            col = (A if backward else B)[:132]
            signal = first[p].argmax(1)
            if mode=='miswire':signal=(signal+1)%27
            code = np.zeros((len(p),27)) if mode=='cut' else EYE[signal]
            z = np.column_stack((d.feat(x[p],h['ids'][col]),code))
            out[p] = first[p]+z@h['reverse' if backward else 'serial']
    return out


def state(x,out):
    runner = np.partition(out,-2,axis=1)[:,-2]
    gap = out.max(1)-runner
    bucket = np.searchsorted([.1,.2,.35,.5],gap,side='right')
    cell = bucket+5*(out.argmax(1)==0)+10*x[:,47]
    assert cell.min()>=0 and cell.max()<20
    return cell,gap


def utility(out,rows):
    pred = out.argmax(1)
    hit = (pred==y[rows]).astype(int)
    false = ((pred!=0)&(y[rows]==0)).astype(int)
    return hit,hit-false


def calibrate(rows,first,next_score):
    cell,_=state(X[rows],first)
    counts = np.bincount(cell,minlength=20)
    ans = {}
    for label,u,v in zip(('hit','net'),utility(first,rows),utility(next_score,rows)):
        sums = np.bincount(cell,weights=v-u,minlength=20).astype(int)
        assert sums.sum()==(v-u).sum()
        ans[label] = (sums+64*(sums.sum()/len(rows)))/(counts+64)
        ans[label+'_sums'] = sums
    return dict(ans,counts=counts)


def crossfit(rows,group,router,log):
    a = np.full((len(rows),27),np.nan)
    b = np.full_like(a,np.nan)
    next_a,next_b = np.full_like(a,np.nan),np.full_like(a,np.nan)
    for g in np.unique(group[rows]):
        p = np.flatnonzero(group[rows]==g)
        held = rows[p]
        tr = separate(rows,held)
        log.append((int(g),len(tr),len(held),len(np.unique(d.owner[tr]))))
        if router:
            inner = crossfit(tr,group,False,log)[:2]
        else:
            inner = None
        model = fit(tr,inner)
        a[p] = predict(model,X[held],'a')
        b[p] = predict(model,X[held],'b')
        if router:
            next_a[p] = predict(model,X[held],'serial',a[p])
            next_b[p] = predict(model,X[held],'reverse',b[p])
    for u in ([a,b,next_a,next_b] if router else [a,b]):
        assert np.isfinite(u).all()
    return a,b,next_a,next_b


def choose(x,first,table,mode,seed):
    # Exact-batch quota, no test labels. The forward direction is determined
    # by the caller before observing any test outcomes.
    cell,gap=state(x,first)
    n = len(x)
    k = n//3
    if mode=='random':
        return np.sort(np.random.default_rng(seed).permutation(n)[:k])
    if mode=='margin':
        return np.sort(np.argsort(gap,kind='stable')[:k])
    gain=table['hit' if mode=='hit' else 'net'][cell]
    selected=np.lexsort((np.arange(n),gap,-gain))[:k]
    price={'positive':0,'cost05':.05,'cost20':.20}.get(mode)
    if price is not None:selected=selected[gain[selected]>price]
    return np.sort(selected)


def evaluate(out,rows,hops,width):
    pick=out.argmax(1)
    hit=pick==y[rows]
    active=y[rows]!=0
    return np.column_stack((hit,hit&active,(pick!=0)&~active,np.sum((out-Y[rows])**2,1),
                            np.broadcast_to(hops,(len(rows),)),np.broadcast_to(width,(len(rows),))))


def batch(f,train,held,s):
    rng=np.random.default_rng(65537*f+s)
    split=np.full(N,-1,int)
    owners = np.unique(d.owner[train])
    rng.shuffle(owners)
    for j,ids in enumerate(np.array_split(owners,3)):
        split[np.isin(d.owner,ids)] = j
    assert split[train].min()==0 and split[held].max()==-1
    log=[]
    a,b,fa,fb = crossfit(train,split,True,log)
    assert len(log)==9
    tables = [calibrate(train,a,fa),calibrate(train,b,fb)]
    model = fit(train,(a,b),True)
    x=X[held]
    n=len(x)
    k=n//3
    target=159*(n+k)
    keep_last = np.arange(n)<target-211*n
    assert 0<=target-211*n<=n and (211+keep_last).sum()==target
    reference={}
    for mode in BASIC:
        reference[mode]=predict(model,x,mode,keep_last=keep_last)
    ref = d.scores(d.rebuild(train),held)
    assert abs(ref-reference['wsp']).max()<1e-9
    assert np.array_equal(ref.argmax(1),reference['wsp'].argmax(1))
    # All-row counterfactual outcomes only for isolated ablation checks.
    for mode in REPLAY:
        first=reference['b' if mode=='reverse' else 'a']
        reference[mode]=predict(model,x,mode,first)
    arm={}
    for mode,out in reference.items():
        hops = int(mode in REPLAY)
        width = 211+keep_last if mode=='matched' else (159 if mode in ('a','b') else 318)
        arm[mode]=(out,hops,width)
    logs=[]
    used=None
    for mode in ROUTED:
        reverse=mode=='reverse_gate'
        first=reference['b' if reverse else 'a']
        ids=choose(x,first,tables[int(reverse)],mode,131*f+s)
        if mode=='gate':used=ids
        if mode.startswith('gate_'):assert np.array_equal(ids,used)
        if mode not in ('positive','cost05','cost20'):assert len(ids)==k
        second = mode[5:] if mode.startswith('gate_') else ('reverse' if reverse else 'serial')
        # Invoke the second head only on the chosen rows.
        out=first.copy()
        out[ids]=predict(model,x[ids],second,first[ids])
        assert np.all(np.abs(out[ids]-reference[second][ids])<1e-9)
        assert np.array_equal(out[ids].argmax(1),reference[second][ids].argmax(1))
        hops=np.zeros(n,int)
        hops[ids]=1
        width=159*(1+hops)
        assert width.sum()<=target
        arm[mode]=(out,hops,width)
    for side,table in enumerate(tables):
        for cell in range(20):
            logs.append(dict(fold=f,seed=s,first='b' if side else 'a',cell=cell,
                n=table['counts'][cell],hit=table['hit_sums'][cell],net=table['net_sums'][cell]))
    # All decisions and arm assignments are fixed before outer labels are read.
    result={mode:evaluate(out,held,hops,width) for mode,(out,hops,width) in arm.items()}
    audit=dict(fold=f,seed=s,n=n,train=len(train),quota=k,
               nested=' '.join('/'.join(map(str,a)) for a in log))
    return result,logs,audit,arm

def rounded(x):
    return round(float(x),8)


def stats(v):
    hits,active,err,sq,hops,budget=v.sum(0)
    return [rounded(x) for x in (hits,active,err,hits-err,sq/len(v),hops,budget)]


def intervals(scores,primary,controls):
    # Cluster together all predictions of the same account across folds,
    # sources and seeds. Frozen decisions: no refit on each bootstrap.
    users=np.unique(d.owner)
    assert len(users)==87
    draw=np.random.default_rng(9851).integers(len(users),size=(10000,len(users)))
    sizes=np.array([np.sum(d.owner==u) for u in users])[draw].sum(1)
    def region(x):
        bins=np.array([x[d.owner==u].sum() for u in users])
        z=100*bins[draw].sum(1)/sizes
        return [rounded(x) for x in np.quantile(z,[.025,.975])]
    a=scores[primary]
    out={}
    for name in controls:
        b=scores[name]
        q=a-b
        hit=q[:,:,0]
        net=hit-q[:,:,2]
        out[name]=dict(hit_pp=region(hit.mean(0)),net_pp=region(net.mean(0)),
                       hit=[rounded((hit==s).sum()/len(SEEDS)) for s in (1,-1)],
                       net=rounded(net.sum()/len(SEEDS)))
    return out


def csv_bytes(rows):
    s=io.StringIO()
    w=csv.DictWriter(s,fieldnames=rows[0].keys(),lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    return s.getvalue().encode()


def run():
    labels=BASIC+REPLAY+ROUTED
    scores={k:np.full((len(SEEDS),N,6),np.nan) for k in labels}
    chosen=np.full((len(labels),len(SEEDS),N),255,dtype='u1')
    calls=np.full_like(chosen,255)
    charts=[]
    audit=[]
    for f,parts,held in d.splits(True):
        tr=np.sort(np.concatenate(parts))
        for j,s in enumerate(SEEDS):
            result,logs,row,arm=batch(f,tr,held,s)
            charts.extend(logs)
            audit.append(row)
            for i,k in enumerate(labels):
                chosen[i,j,held]=arm[k][0].argmax(1)
                calls[i,j,held]=arm[k][1]
                scores[k][j,held]=result[k]
        print(f,flush=True,file=sys.stderr)
    assert chosen.max()<27 and calls.max()<2
    assert all(np.isfinite(v).all() for v in scores.values())
    assert np.all(scores['wsp'][:,:,0].sum(1)==10649)
    metrics={}
    for k,v in scores.items():
        mean=v.mean(0)
        metrics[k]=dict(mean=stats(mean),by_seed=[stats(s) for s in v],by_source=[
            stats(mean[d.source==q]) for q in range(4)])
    report=dict(
        design_sha256=hashlib.sha256((HERE/'design.md').read_bytes()).hexdigest(),
        label_order=labels,metrics=metrics,seeds=SEEDS,
        comparisons={k:intervals(scores,k,v) for k,v in {
            'gate':('a','matched','margin','random','hit','reverse_gate','gate_cut','gate_miswire','gate_add',
                    'gate_avg','serial','wsp'),
            'serial':('a','b','central','wsp','avg','add','reverse','cut','miswire'),
            'positive':('a','gate','matched','wsp')}.items()})
    packed=io.BytesIO()
    np.savez_compressed(packed,chosen=chosen,calls=np.packbits(calls,axis=2))
    report['decisions_sha256']=hashlib.sha256(chosen.tobytes()+calls.tobytes()).hexdigest()
    return {'results.json':(json.dumps(report,sort_keys=True,indent=2)+'\n').encode(),
            'cells.csv':csv_bytes(charts),'folds.csv':csv_bytes(audit),
            'decisions.npz':packed.getvalue()}


if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    for name,raw in run().items():
        path=HERE/name
        if '--write' in sys.argv:path.write_bytes(raw)
        elif name.endswith('.npz'):
            with np.load(path) as old, np.load(io.BytesIO(raw)) as new:
                assert all(np.array_equal(old[k],new[k]) for k in old.files)
        else:assert raw==path.read_bytes(),name
    print('verified nested routing for all 60 fits')
