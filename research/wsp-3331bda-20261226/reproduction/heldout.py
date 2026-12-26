"""Infer the intervention across the active Qwen columns. No new decoding."""
from tensor_replay import np,io,download,json,Path,P,fp,hashlib,replay_and_revert
import sys

def read(root):
    source=download(root)
    records=json.loads(source[P+'edit/manifest.json'])['tensors']
    result={}
    with np.load(io.BytesIO(source[P+'edit/edit.npz']),allow_pickle=False) as patch:
        for i,k in enumerate(('15','19')):
            raw=(root/('span-'+k)).read_bytes()
            if hashlib.sha256(raw).hexdigest()!=records[i]['base_sha256']:
                raise ValueError('wrong input')
            idx=patch[f't{i}_idx']
            val=patch[f't{i}_val']
            w=np.frombuffer(raw,dtype='<u2')
            replay_and_revert(w,idx,val,records[i])
            target=w.copy()
            target[idx]=val
            cols=np.unique(idx%3584)
            original,edited=[fp(v.reshape(1024,3584)[:,cols]) for v in (w,target)]
            result[k]=original,edited-original
    return result

def unit(v):
    n=np.linalg.norm(v)
    if not n>0:
        raise ValueError('zero direction')
    return v/n
def action(v,x):
    return -6*np.outer(v,v@x)
def solve(x,d):
    _,vectors=np.linalg.eigh(d.T@d)
    v=unit(d@vectors[:,-1])
    col=np.outer(v,v@x)
    return v,float(-np.vdot(col,d)/np.vdot(col,col))
def gradient(x,d,v):
    # Ambient derivative of 0.5 * || -6u u^T X - D ||_F^2.
    err=action(v,x)-d
    return -6*(err@(x.T@v)+x@(err.T@v))
def steps(x,d,init,budgets=(1,8,128)):
    v=unit(init)
    a=1/(36*np.linalg.norm(x,ord=2)**2)
    history={}
    for i in range(1,max(budgets)+1):
        g=gradient(x,d,v)
        u=g-v*(g@v)
        lr=a
        orig=np.linalg.norm(action(v,x)-d)
        for _ in range(24):
            proposal=unit(v-lr*u)
            if np.linalg.norm(action(proposal,x)-d)<=orig+1.e-14:
                break
            lr*=.5
        else:
            raise ArithmeticError('descent failed')
        v=proposal
        if i in budgets:
            history[i]=v
    return history

def evaluate(store,iterations=32):
    rng=np.random.default_rng(73799128)
    rows={k:[] for k in store}
    for run in range(iterations):
        pairs={k:list(np.split(rng.permutation(d.shape[1]),2)) for k,(x,d) in store.items()}
        for phase in range(2):
            fitted={}
            for k,(x,d) in store.items():
                tr=pairs[k][phase]
                fitted[k]=solve(x[:,tr],d[:,tr])
            for k,(x,d) in store.items():
                tr,te=pairs[k][phase],pairs[k][1-phase]
                a,b=x[:,tr],d[:,tr]
                test,tgt=x[:,te],d[:,te]
                v,alpha=fitted[k]
                other=next(fitted[s][0] for s in fitted if s!=k)
                rand=unit(rng.standard_normal(len(v)))
                score=lambda h:float(np.linalg.norm(h-tgt)/np.linalg.norm(tgt))
                curve=dict(estimated_alpha=alpha,estimated=score((alpha/6)*action(v,test)),
                      fixed6=score(action(v,test)),delete=score(action(v,test)/6),
                      random=score(action(rand,test)),cross_layer=score(action(other,test)),
                      linear_min_norm=score(b@np.linalg.lstsq(a,test,rcond=None)[0]),
                      one_column=score(action(unit(b[:,0]),test)),cross_abs_cos=float(abs(v@other)))
                for t,h in steps(a,b,b[:,0]).items():
                    curve['gd_'+str(t)]=score(action(h,test))
                rows[k].append(curve)
    return {k:{m:dict(zip(('min','median','max'),map(float,np.quantile([v[m] for v in vs],[0,.5,1]))))
            for m in vs[0]} for k,vs in rows.items()}
if __name__=='__main__':
    print(json.dumps(dict(seed=73799128,partitions=32,bidirectional=True,
        mask_known=True,generation=False,results=evaluate(read(Path(sys.argv[1]))))))
