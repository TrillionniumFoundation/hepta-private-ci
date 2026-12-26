"""No barrier readings. Terminal scores on full-length unlabelled inputs only."""
from fiber import (np,arc,ROOT,HERE,DOMAINS,train,threadpool_limits,json,score_jacobian,
                   vector,model,logits,maxabs,cho_factor,cho_solve,svdvals,
                   argparse,Path,sha256)
from scipy.linalg.blas import dsyrk
from time import thread_time
import sys


def inputs(raw,n,cap):
    rng=np.random.default_rng(6128)
    idx={k:rng.permutation(len(rows)) for k,rows in raw.items()}
    # Include rare first-column digits among the selected records, label-blind.
    first=raw['digits'][:,:,0].max(1)
    special=np.argsort(first)[-8:]
    idx['digits']=np.r_[special,idx['digits'][~np.isin(idx['digits'],special)]]
    rows=[]
    for k,count in zip(DOMAINS,((n+1)//2,n//2)):
        x=raw[k][idx[k][:count]]
        if cap:
            x=x*np.minimum(1.,cap/np.maximum(np.linalg.norm(x,axis=-1,keepdims=True),1.e-12))
        rows.append((k,x))
    return rows


def rank(p,rows):
    w=vector(p)
    a=np.empty((10*sum(len(x) for _,x in rows),len(w)))
    score_jacobian(p,rows,a)
    rng=np.random.default_rng(98)
    v=rng.normal(size=len(w)); v/=np.linalg.norm(v)
    eps=1.e-5
    fd=(logits(model(w+eps*v),rows)-logits(model(w-eps*v),rows))/(2*eps)
    err=maxabs(fd-a@v)
    if err>1.e-7:
        raise AssertionError(err)
    s=svdvals(a,check_finite=False,overwrite_a=True)
    return dict(rows=a.shape[0],cols=a.shape[1],direction=err,
                rank=int((s>s[0]*1.e-11).sum()),smin=float(s[-1]),smax=float(s[0]),
                condition=float(s[0]/s[-1]),tail=s[-8:].tolist())


def solve(base,target,rows,steps):
    w=vector(base).copy()
    a=np.empty((len(target),len(w)))
    trace=[]
    for i in range(steps):
        residual=target-logits(model(w),rows)
        trace.append([i,float(np.linalg.norm(residual)/np.sqrt(len(target)))])
        score_jacobian(model(w),rows,a)
        scale=np.sqrt(np.einsum("ij,ij->j",a,a)/len(target)+1.e-10)
        a/=scale
        gram=dsyrk(1.,a.T,trans=0,lower=1)
        damping=max(1.e-11,.001*.1**i)
        gram.flat[::len(w)+1]+=damping*len(target)
        fac=cho_factor(gram,lower=True,overwrite_a=True,check_finite=False)
        delta=cho_solve(fac,a.T@residual,check_finite=False)/scale
        del fac,gram
        for j in range(10):
            alt=w+delta*2.**(-j)
            u=target-logits(model(alt),rows)
            if np.linalg.norm(u)<np.linalg.norm(residual):
                w=alt
                break
        else:
            break
    last=target-logits(model(w),rows)
    trace.append([len(trace),float(np.linalg.norm(last)/np.sqrt(len(last)))])
    return model(w),trace


def errors(reference,estimate,sets):
    w=vector(reference)
    r=dict(relative=float(np.linalg.norm(vector(estimate)-w)/np.linalg.norm(w)))
    for k in DOMAINS:
        x=sets[k][2][0]
        expected=arc.network(reference,k,x,'arc')[0]
        pred=arc.network(estimate,k,x,'arc')[0]
        r[k]=dict(flips=int((expected.argmax(1)!=pred.argmax(1)).sum()),
                  logit_rms=float(np.sqrt(np.mean((pred-expected)**2))))
    return r


def run(sets):
    teacher,base=train(sets,13)
    raw={k:sets[k][0][0] for k in DOMAINS}
    trials={}
    for n,cap in ((179,0.),(179,2.),(240,2.)):
        rows=inputs(raw,n,cap)
        diagnostics=rank(teacher,rows)
        label=f'n{n}_radius{cap:g}'
        print(label,diagnostics['rank'],diagnostics['condition'],file=sys.stderr,flush=True)
        rec=dict(jacobian=diagnostics)
        fitted=None
        if cap:
            # Only here does the estimator receive the exact terminal score observations.
            obs=logits(teacher,rows)
            t=thread_time()
            fitted,trace=solve(base,obs,rows,9)
            rec.update(trajectory=trace,cpu_s=thread_time()-t)
        trials[label]=(rec,fitted)
    result={'start':errors(teacher,base,sets)}
    for name,(rec,fitted) in trials.items():
        if fitted is not None:
            rec['errors']=errors(teacher,fitted,sets)
        result[name]=rec
    return result


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--audio',type=Path,default=ROOT.parent/'audio')
    args=ap.parse_args()
    with threadpool_limits(1):
        r=run({k:arc.load_data(k,args.audio) for k in DOMAINS})
        r.update(code=sha256(Path(__file__).read_bytes()).hexdigest(),
                 source=sha256((HERE/'fiber.py').read_bytes()).hexdigest())
        print(json.dumps(r,allow_nan=False,indent=1))
