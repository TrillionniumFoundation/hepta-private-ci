"""Blind split, independent-account prune and matched routing interventions on R13."""
import csv, hashlib, io, itertools, json, math, os, sys
from collections import Counter, defaultdict
from pathlib import Path
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','BLIS_NUM_THREADS'):
    os.environ[key]='1'
HERE=Path(__file__).resolve().parent
R13=HERE.parents[1]/'decentralized-cell-learning-r13-20261212'
if not R13.exists():R13=HERE.parent/'r13'
sys.path.insert(0,str(R13/'wsp'))
import dynamic as d
from dynamic import np,X,Y,y
from sklearn.metrics import adjusted_rand_score
from scipy.sparse import csr_matrix
N=len(X)
A=np.column_stack([X,np.ones(N)])
assert A.shape==(15607,62) and Y.shape==(N,27)
alias=np.unique(X,axis=0,return_inverse=True)[1]
SEEDS=[13,17,23,31,41]
MIN=128
WIDTH=62

def ridge(g,t):
    return d.ridge(g.copy(),t)

def moments(z):
    x=A[z]
    return x.T@x,x.T@Y[z]

def weight(z):
    return ridge(*moments(z))

def partition(z,j):
    ok=X[z,j]!=0
    return z[~ok],z[ok]

def candidates(z):
    counts=X[z].sum(0)
    for j in np.flatnonzero((counts>=MIN)&(counts+MIN<=len(z))):
        a,b=partition(z,j)
        if min(len(np.unique(d.owner[a])),len(np.unique(d.owner[b])))>=8:
            yield int(j),a,b

def grow(z,level=0):
    if level==3 or len(z)<2*MIN:return None
    g,t=moments(z)
    parent=np.sum(ridge(g,t)*t)
    gain=0.
    selected=None
    for j,a,b in candidates(z):
        u,v=moments(a if len(a)<len(b) else b)
        val=np.sum(ridge(u,v)*v)+np.sum(ridge(g-u,t-v)*(t-v))-parent
        if val>gain+1e-9:
            gain=val
            selected=(j,a,b)
    if selected is None:return None
    j,a,b=selected
    def obj(rows):
        x=A[rows]
        b=weight(rows)
        return np.sum((x@b-Y[rows])**2)+4*np.sum(b*b)
    assert abs(obj(z)-obj(a)-obj(b)-gain)<1e-6
    return j,grow(a,level+1),grow(b,level+1)

def all_cuts(tree,fit,cal):
    # At depth 3 there are at most 26 admissible prunings.
    loss=np.sum((A[cal]@weight(fit)-Y[cal])**2)
    yield None,loss,1
    if tree is None:return
    j,l,r=tree
    f,g=partition(fit,j)
    a,b=partition(cal,j)
    for (x,h,u),(w,v,s) in itertools.product(all_cuts(l,f,a),all_cuts(r,g,b)):
        yield (j,x,w),h+v,u+s

def prune(tree,fit,cal,penalty):
    loss=np.sum((A[cal]@weight(fit)-Y[cal])**2)
    if tree is not None:
        j,l,r=tree
        f,g=partition(fit,j)
        a,b=partition(cal,j)
        l,p=prune(l,f,a,penalty)
        r,q=prune(r,g,b,penalty)
        val=p+q+penalty
        if val<loss-1e-9:return (j,l,r),val
    return None,loss

def count(tree):
    return 1 if tree is None else count(tree[1])+count(tree[2])

def shape(tree):
    return 'x' if tree is None else '('+shape(tree[1])+shape(tree[2])+')'

def topology(tree):
    return '.' if tree is None else '%s(%s %s)'%(tree[0],topology(tree[1]),topology(tree[2]))

def reroute(tree,fit,rng):
    # Backtrack only if an unlabeled split leaves too few rows or owners below it.
    if tree is None:return None
    _,l,r=tree
    pool=[(j,a,b) for j,a,b in candidates(fit) if len(a)>=MIN*count(l) and len(b)>=MIN*count(r)]
    if rng is None:pool.sort(key=lambda v:-len(v[1])*len(v[2]))
    else:rng.shuffle(pool)
    for j,a,b in pool:
        try:return j,reroute(l,a,rng),reroute(r,b,rng)
        except LookupError:continue
    raise LookupError('parent topology is a witness to feasibility')

def readout(tree,tr,te,check=False):
    # One affine head activated per row. Parent weights are for analysis only.
    paths=[]
    parents=[]
    route=np.empty(len(te),dtype=int)
    depth=np.zeros(len(te),dtype=int)
    out=np.empty((len(te),27))
    def visit(node,a,p,path):
        if node is None:
            g,t=moments(a)
            if check:
                sums=[moments(a[d.source[a]==s]) for s in np.unique(d.source[a])]
                gram,cross=[sum(u) for u in zip(*sums)]
                assert np.array_equal(g,gram) and np.array_equal(t,cross)
            w=ridge(g,t)
            route[p]=len(paths)
            depth[p]=len(path)
            out[p]=A[te[p]]@w
            paths.append(w)
            return
        j,l,r=node
        if check:parents.append((path,j,a,p))
        b,c=partition(a,j)
        mask=X[te[p],j]!=0
        visit(l,b,p[~mask],path+'0')
        visit(r,c,p[mask],path+'1')
    visit(tree,tr,np.arange(len(te)),'')
    if check:
        # Explicit block-sparse central model, same coefficients and hidden gate.
        rows=np.repeat(np.arange(len(te)),WIDTH)
        cols=(WIDTH*route[:,None]+np.arange(WIDTH)).ravel()
        design=csr_matrix((A[te].ravel(),(rows,cols)),shape=(len(te),WIDTH*len(paths)))
        z=design@np.vstack(paths)
        assert np.max(np.abs(z-out))<1e-10
        assert np.array_equal(z.argmax(1),out.argmax(1))
    return out,route,depth,paths,parents

def central(tr,te,n):
    x=X[tr].astype(float)
    c=np.zeros((d.P,27))
    c[:61]=x.T@Y[tr]
    c[61]=Y[tr].sum(0)
    for j in range(27):
        rows=x[y[tr]==j]
        c[62:,j]=(rows.T@rows)[d.A,d.B]
    ids=d.choose(c,WIDTH*(n-1))
    x=d.feat(X[tr],ids)
    assert x.shape[1]==n*WIDTH
    return d.feat(X[te],ids)@ridge(x.T@x,x.T@Y[tr])

def evals(out,te):
    pick=out.argmax(1)
    correct=pick==y[te]
    active=y[te]!=0
    return np.column_stack((correct,correct&active,(pick!=0)&~active,np.sum((out-Y[te])**2,1)))

def shuffle(paths,route,te,seed):
    n=len(paths)
    rng=np.random.default_rng(seed)
    if n==1:q=np.arange(n)
    else:
        while True:
            q=rng.permutation(n)
            if np.all(q!=np.arange(n)):break
    out=np.empty((len(te),27))
    for i,j in enumerate(q):
        mask=route==i
        out[mask]=A[te[mask]]@paths[j]
    return out

def divide(tr,f,s):
    tail=np.unique(d.owner[tr])
    np.random.default_rng(19991*f+s).shuffle(tail)
    mask=np.isin(d.owner[tr],tail[:math.ceil(len(tail)/4)])
    cal=tr[mask]
    fit=tr[~mask&~np.isin(alias[tr],alias[cal])&~np.isin(d.prefix[tr],d.prefix[cal])]
    for col in [d.owner,alias,d.prefix]:
        assert not np.intersect1d(col[fit],col[cal]).size
    return fit,cal

def summarize(scores):
    hit,act,err,loss=scores.sum(axis=0)
    return [round(float(x),7) for x in (hit,act,err,hit-err,loss/len(scores))]

def contrasts(scores,primary):
    u=np.unique(d.owner)
    assert len(u)==87
    draw=np.random.default_rng(8732).integers(len(u),size=(10000,len(u)))
    counts=np.array([sum(d.owner==k) for k in u])[draw].sum(1)
    def ci(v):
        bins=np.array([v[d.owner==k].sum() for k in u])
        return [round(float(x),6) for x in np.quantile(100*bins[draw].sum(1)/counts,[.025,.975])]
    controls={}
    main=scores[primary].mean(0)
    for name,rows in scores.items():
        v=rows.mean(0)
        gap=main-v
        controls[name]=dict(mean=summarize(v),seed=[summarize(x) for x in rows],
          source=[summarize(v[d.source==k]) for k in range(4)],
          hit_gap_pp=ci(gap[:,0]),net_gap_pp=ci(gap[:,0]-gap[:,2]))
    return controls

def analyze(scores,logs,collapse,stability):
    controls=contrasts(scores,'learned')
    info=dict(hist=Counter(t['leaves'] for t in logs),roots=Counter(t['root'] for t in logs),
          mean_leaves=round(float(np.mean([t['leaves'] for t in logs])),3),
          ablated=len(collapse),beneficial=sum(row['hit']>0 for row in collapse),
          harmful=sum(row['hit']<0 for row in collapse),
          net_beneficial=sum(row['net']>0 for row in collapse),
          net_harmful=sum(row['net']<0 for row in collapse),
          compared=len(stability))
    for name in ('learned','random','balanced'):
        info[name+'_depth']=round(sum(t[name+'_depth'] for t in logs)/(len(SEEDS)*N),8)
        info[name+'_ari']=round(float(np.mean([x[name] for x in stability])),8)
        info[name+'_root_agree']=sum(x[name+'_root'] for x in stability)
    return dict(info=info,metrics=controls)

def dump(table):
    o=io.StringIO()
    w=csv.DictWriter(o,fieldnames=table[0].keys(),lineterminator='\n')
    w.writeheader()
    w.writerows(table)
    return o.getvalue()

def run():
    scores=defaultdict(lambda:np.full((len(SEEDS),N,4),np.nan))
    logs=[]
    collapse=[]
    stab=[]
    digest=hashlib.sha256()
    for f,groups,te in d.splits(True):
        tr=np.sort(np.concatenate(groups))
        shared=evals(A[te]@weight(tr),te)
        fixed=evals(d.scores(d.rebuild(tr,0),te),te)
        wsp=evals(d.scores(d.rebuild(tr),te),te)
        memo={}
        routes=[]
        for si,s in enumerate(SEEDS):
            fit,cal=divide(tr,f,s)
            raw=grow(fit)
            cuts=list(all_cuts(raw,fit,cal))
            tree,u=prune(raw,fit,cal,2)
            zero,v=prune(raw,fit,cal,0)
            assert abs(u-min(b+2*(k-1) for _,b,k in cuts))<1e-7 and abs(v-min(b for _,b,k in cuts))<1e-7
            bal=reroute(tree,fit,None)
            rnd=reroute(tree,fit,np.random.default_rng(9173*f+s))
            assert shape(bal)==shape(tree)==shape(rnd)
            n=count(tree)
            row=dict(fold=f,seed=s,train=len(tr),growth=len(fit),cal=len(cal),test=len(te),
                     grown=count(raw),cuts=len(cuts),unpenalized=count(zero),leaves=n,
                     root=-1 if tree is None else tree[0])
            cases={}
            for name,current in [('full',raw),('zero',zero),('balanced',bal),('random',rnd),('learned',tree)]:
                out,rt,depth,paths,parents=readout(current,tr,te,name=='learned')
                row[name]=topology(current)
                row[name+'_depth']=int(depth.sum())
                cases[name]=rt,(-1 if current is None else current[0])
                scores[name][si,te]=evals(out,te)
            routes.append(cases)
            scores['shared'][si,te]=shared
            scores['pre47'][si,te]=fixed
            scores['wsp'][si,te]=wsp
            if n not in memo:memo[n]=evals(central(tr,te,n),te)
            scores['pairs'][si,te]=memo[n]
            digest.update(out.argmax(1).astype('u1').tobytes())
            digest.update(rt.astype('u1').tobytes())
            scores['rewire'][si,te]=np.mean([evals(shuffle(paths,rt,te,9817*f+127*s+j),te) for j in range(8)],0)
            for path,j,a,p in parents:
                merged=evals(A[te[p]]@weight(a),te[p])
                m=scores['learned'][si,te[p]]
                diff=m-merged
                ht,ac,er,ls=diff.sum(0)
                collapse.append(dict(fold=f,seed=s,path=path or 'root',field=j,coverage=len(p),
                   hit=int(ht),active=int(ac),false=int(er),net=int(ht-er),sq=round(float(ls),6)))
            logs.append(row)
        for i,j in itertools.combinations(range(len(routes)),2):
            ln=dict(fold=f,first=SEEDS[i],second=SEEDS[j])
            for name in ('learned','random','balanced'):
                x,u=routes[i][name]
                v,w=routes[j][name]
                ln[name]=round(float(adjusted_rand_score(x,v)),8)
                ln[name+'_root']=int(u==w)
            stab.append(ln)
        print(f,flush=True,file=sys.stderr)
    assert all(np.isfinite(x).all() for x in scores.values())
    result=analyze(scores,logs,collapse,stab)
    result['prediction_digest']=digest.hexdigest()
    result['design_sha256']=hashlib.sha256((HERE/'design.md').read_bytes()).hexdigest()
    return {'results.json':json.dumps(result,indent=2,sort_keys=True)+'\n','folds.csv':dump(logs),
            'collapse.csv':dump(collapse),'stability.csv':dump(stab)}

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    for name,value in run().items():
        if '--write' in sys.argv:(HERE/name).write_text(value)
        else:assert (HERE/name).read_text()==value,name
    print('all 100 partitions agree')
