"""Active experiments, minimizing the worst remaining class of quantized responses."""
from study import *
import quantized
from collections import Counter
def enumerate_grid(boxes,cap=4096):
    counts=np.array([u-l+1 for k,i,l,u in boxes],dtype=int)
    total=counts.sum()
    ranks=np.arange(total) if total<=cap else np.linspace(0,total-1,cap,dtype=int)
    groups=[]
    start=0
    for (k,i,l,u),n in zip(boxes,counts):
        keep=ranks[(ranks>=start)&(ranks<start+n)]
        if len(keep):
            groups.append((k,i,(l+(keep-start))/quantized.S))
        start+=n
    return groups

def choose(p,x,boxes,dtype):
    grid=enumerate_grid(boxes)
    a=x@p['w1'].T+p['b1']
    h=np.tanh(a)
    z=h@p['w2'].T+p['b2']
    parts=[]
    for key,idx,steps in grid:
        j=idx[0]
        if key.endswith('1'):
            f=x[:,idx[1]] if key=='w1' else np.ones(len(x))
            changes=np.tanh(a[:,j,None]+f[:,None]*steps)-h[:,j,None]
            y=z[:,None,:]+changes[:,:,None]*p['w2'][:,j]
        else:
            f=h[:,idx[1]] if key=='w2' else np.ones(len(x))
            y=np.repeat(z[:,None,:],len(steps),axis=1)
            y[:,:,j]+=f[:,None]*steps
        parts.append(y.astype(dtype))
    outputs=np.concatenate(parts,axis=1)
    outputs[outputs==0]=0.
    # Each grouping is by the whole four-component rounded answer.
    packed=outputs.view('V'+str(outputs.itemsize*4)).squeeze(2)
    ranks=[]
    for i,row in enumerate(packed):
        c=np.unique(row,return_counts=True)[1]
        ranks.append((int(c.max()),int(c@c),i))
    return min(ranks)[2]

def fit(p,x,teacher,pool,mode,rand_order):
    y=teacher(x)
    available=list(rand_order if mode=='random' else range(len(pool)))
    history=[]
    for _ in range(8 if mode!='none' else 0):
        _,boxes,n=quantized.candidates(p,x,y)
        if n<2:
            break
        which=0 if mode=='random' else choose(p,pool[available],boxes,y.dtype)
        selected=available.pop(which)
        obs=pool[selected:selected+1]
        history.append(selected)
        x=np.vstack([x,obs])
        y=np.vstack([y,teacher(obs)])
    proposal,n=quantized.solve(p,x,y)
    return proposal,n,history

def task(pair):
    i,kind=pair
    seed=730130108+3251*(len(CLASSES)*i+CLASSES.index(kind)+1)
    rng=np.random.default_rng(seed)
    p=permuted(rng)
    q,loc=inject(rng,p,kind)
    tr,roots,later,_=data(seed+81)
    x=tr[0]
    pool=np.vstack((roots[0][:96],later[0][:32]))
    hold=np.vstack((roots[0][96:],later[0][32:]))
    assert len(set(map(tuple,np.vstack([x,pool,hold]))))==len(x)+len(pool)+len(hold)
    order=rng.permutation(len(pool)).tolist()
    out=[]
    for dtype in (np.float16,np.float32):
        teacher=lambda a:net(p,a).astype(dtype)
        for mode in ('none','random','active'):
            start=time.process_time_ns()
            prop,n,history=fit(q,x,teacher,pool,mode,order)
            spent=(time.process_time_ns()-start)/1e6
            edited,key=apply(q,prop)
            assert len(set(history))==len(history)<=8
            accepted=(key is not None and np.array_equal(net(edited,hold).astype(dtype),teacher(hold)))
            exact=max(float(abs(p[m]-edited[m]).max()) for m in KEYS)<=1.e-9
            record=dict(n=1,issued=len(history),cpu_ms=spent,proposed=int(key is not None),approved=int(accepted),
                    rejected_by_holdout=int(key is not None and not accepted),bad=int(accepted and not exact),
                    repaired=int(accepted and exact),ambiguous=int(n>1),no_candidate=int(n==0))
            out.append((kind if kind not in KEYS else 'single',dtype.__name__,mode,record))
    return out
def main():
    import multiprocessing as mp
    out={}
    with mp.get_context('fork').Pool(3) as pool:
        for run in pool.imap(task,[(i,k) for i in range(16) for k in CLASSES]):
            for group,prec,method,metrics in run:
                out.setdefault(group,{}).setdefault(prec,{}).setdefault(method,Counter()).update(metrics)
    print(json.dumps(dict(seed=730130108,results=out),indent=2))
if __name__=='__main__':
    main()
