"""Post-hoc interval correction, fixed before a fresh test."""
from study import *
import quantized
def task(args):
    i,kind=args
    seed=100623816+6997*(i*len(CLASSES)+CLASSES.index(kind)+1)
    rng=np.random.default_rng(seed)
    p=permuted(rng)
    q,loc=inject(rng,p,kind)
    train,roots,later,_=data(seed+42)
    x=np.vstack((train[0],roots[0][:96]))
    y=net(p,x)
    rows=[]
    for n in (8,32,128):
        for dtype in (np.float16,np.float32):
            ref=y[:n].astype(dtype)
            proposal,count=quantized.solve(q,x[:n],ref)
            t,k=apply(q,proposal)
            recovered=max(float(abs(p[m]-t[m]).max()) for m in KEYS)<=1.e-9
            rows.append(dict(group=kind if kind in ('clean','double') else 'single',
                    label=dtype.__name__+'_'+str(n),writes=int(k is not None),restored=int(recovered),
                    ambiguity=int(count>1),none=int(count==0),wrong=int(k is not None and not recovered),
                    downstream_err=int(np.max(abs(net(p,later[0])-net(t,later[0])))>1.e-9)))
    return rows
if __name__=='__main__':
    import multiprocessing as mp
    from collections import Counter
    out={}
    with mp.get_context('fork').Pool(3) as pool:
        for run in pool.imap(task,[(i,k) for i in range(16) for k in CLASSES]):
            for r in run:
                g,label=r.pop('group'),r.pop('label')
                c=out.setdefault(g,{}).setdefault(label,Counter())
                c['n']+=1
                c.update(r)
    print(json.dumps(dict(seed=100623816,results=out),indent=2))
