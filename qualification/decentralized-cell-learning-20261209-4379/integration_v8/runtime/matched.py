"""Exact same representational input and ridge objective. Timing excludes encoding and all feature generation."""
from pathlib import Path
import hashlib,json,math,os,platform,random,time,sys
import numpy as np
import scipy
from scipy.linalg import cho_factor,cho_solve
from threadpoolctl import threadpool_info,threadpool_limits

root=Path(__file__).resolve().parent
sha=lambda b:hashlib.sha256(b).hexdigest()
read=lambda f:json.loads((root/f).read_bytes())
def chol(A,B):return cho_solve(cho_factor(A,lower=True,overwrite_a=True,check_finite=False),B,check_finite=False)
def dual(x,y,reg,via):
    mx=x.mean(0);my=y.mean(0);X=x-mx;Y=y-my
    G=X@X.T
    G.flat[::1+len(x)]+=reg
    a=chol(G,Y) if via=='chol' else np.linalg.solve(G,Y)
    W=X.T@a
    return W,my-mx@W,1

def reverse(x,y,reg,mode,W=None):
    mx=x.mean(0);my=y.mean(0);X=x-mx;Y=y-my
    H=X.T@Y
    tol2=2.5e-17*np.sum(H*H)
    if W is None:W=np.zeros_like(H)
    else:W=W.copy()
    # Residual is minus the reverse-linear gradient, with the intercept profiled out.
    R=X.T@(Y-X@W)-reg*W
    rr=np.sum(R*R)
    P=R
    count=0
    while rr>tol2:
        if mode=='gd':
            Z=X@R
            alpha=rr/(np.sum(Z*Z)+reg*rr)
            W+=alpha*R
            R=X.T@(Y-X@W)-reg*W
            rr=np.sum(R*R)
        else:
            Q=X.T@(X@P)+reg*P
            alpha=rr/np.sum(P*Q)
            W+=alpha*P
            R=R-alpha*Q
            new=np.sum(R*R)
            P=R+(new/rr)*P
            rr=new
        count+=1
        if count>5000:raise ArithmeticError('iteration cap')
    return W,my-mx@W,count

def helmert(n):
    result=np.zeros((n-1,n))
    for i in range(1,n):
        result[i-1,:i]=-1/math.sqrt(i*(i+1));result[i-1,i]=math.sqrt(i/(i+1))
    assert np.max(abs(result.T@result-(np.eye(n)-1/n)))<1e-14
    return result

def appender(x,y,targets,reg,H):
    # H depends only on the schedule. H[:n-1] has no support in future columns.
    P=None;U=None;W=None;start=0;out=[]
    for end in targets:
        S=H[start:end-1,:end]
        B=S@x[:end];V=S@y[:end]
        A=B@B.T
        A.flat[::1+len(B)]+=reg
        if start:
            J=U@B.T
            C=P@J
            A-=J.T@C
            V-=B@W
            prev=P
            right=B.T-U.T@C
        else:right=B.T
        K=chol(A,np.eye(len(B)))
        if start:
            W=W+right@(K@V)
            D=C@K
            P=np.empty((end-1,end-1))
            P[:start,:start]=prev+D@C.T
            P[:start,start:]=-D
            P[start:,:start]=-D.T
            P[start:,start:]=K
            U=np.concatenate([U,B],axis=0)
        else:
            P=K
            W=right@(K@V)
            U=B
        out.append((W,y[:end].mean(0)-x[:end].mean(0)@W,1))
        start=end-1
    return out

def all_fits(x,y,targets,reg,method,H):
    if method=='schur_append':return appender(x,y,targets,reg,H)
    prev=None;out=[]
    for n in targets:
        if method in ('chol','solve'):
            item=dual(x[:n],y[:n],reg,method)
        else:
            item=reverse(x[:n],y[:n],reg,method,prev if method=='warm_cg' else None)
        prev=item[0]
        out.append(item)
    return out

def validate(x,y,evalx,evaly,ref,outputs,targets,reg):
    metrics=[]
    for n,(W,b,count),(W0,b0,_) in zip(targets,outputs,ref,strict=True):
        resid=x[:n]@W+b-y[:n]
        objective=0.5*(np.sum(resid**2)+reg*np.sum(W**2))
        normal=x[:n].T@resid+reg*W
        nr=float(np.linalg.norm(normal)/np.linalg.norm((x[:n]-x[:n].mean(0)).T@(y[:n]-y[:n].mean(0))))
        assert nr<=1e-8 and np.max(abs(resid.sum(0)))<1e-11
        def choose(t):
            top=np.sort(t,axis=1)
            return np.where(top[:,-1]-top[:,-2]>1e-12,t.argmax(1),-1)
        def compare(t):
            return int(np.sum(choose(t@W+b)!=choose(t@W0+b0)))
        metrics.append(dict(n=n,steps=count,relative_grad=nr,objective=float(objective),
                        max_dW=float(np.max(abs(W-W0))),max_db=float(np.max(abs(b-b0))),
                        train_differences=compare(x[:n]),test_differences=compare(evalx),
                        eval_hits=int(np.sum(choose(evalx@W+b)==evaly))))
    return metrics

def main():
    panel=read('PANEL.json');f=read('VERIFIED.json');prior=read('SCORES.json')
    assert sha((root/'MATCH_PROTOCOL.json').read_bytes())=='b309472a8ba735558e47634db2cca44b77485a2c338815294b777f461caaede2'
    assert sha((root/'PANEL.json').read_bytes())==read('MATCH_PROTOCOL.json')['panel']
    raw=(root/'q24.bin').read_bytes()
    assert sha(raw)==f['q24_sha256']==prior['model_evidence']
    assert f['keys']==[r['key'] for r in panel]
    Z=np.frombuffer(raw,dtype='<i4').astype(np.float64).reshape(48,1024)/2**24
    T=np.array([prior['actions'].index(v['action']) for v in panel])
    tr=sorted((i for i,v in enumerate(panel) if v['split']=='train'),key=lambda i:(panel[i]['group'],T[i]))
    te=[j for j in range(len(T)) if j not in tr]
    x=np.ascontiguousarray(Z[tr]);y=np.eye(4)[T[tr]]
    H=helmert(len(x))
    info=dict(cpu=platform.machine(),system=platform.system(),python=platform.python_version(),numpy=np.__version__,scipy=scipy.__version__,
        blas=[{k:o.get(k) for k in ('user_api','internal_api','num_threads','version','architecture')} for o in threadpool_info()],
        reference_q24_sha256=f['q24_sha256'],protocol=sha((root/'MATCH_PROTOCOL.json').read_bytes()),
        source=sha(Path(__file__).read_bytes()),classifier_cost_only=True,rounds=31,warmup=3,timing='perf_counter_ns',
        thread_limit=1,order_seed=4379,encoder_forwards_s=f['forward_seconds'],runs={})
    for schedule,targets,causal in [('final',[24],False),('six_prefixes',list(range(4,25,4)),True)]:
        q=x[:targets[0]];q=q-q.mean(0)
        reg=float(np.trace(q@q.T)/len(q))
        k='qwen_train_groups_1' if causal else 'qwen_primary'
        assert abs(reg-prior['results'][k]['lambda_sum'])<1e-14
        choices=['chol','solve','gd','cg']+(['warm_cg','schur_append'] if causal else [])
        rng=random.Random(4379);timings={w:[] for w in choices}
        seen={};orders=[]
        for trial in range(-3,31):
            order=choices.copy();rng.shuffle(order)
            if trial>=0:orders.append(order)
            for label in order:
                start=time.perf_counter_ns()
                candidate=all_fits(x,y,targets,reg,label,H)
                dt=time.perf_counter_ns()-start
                if trial>=0:timings[label].append(dt)
                seen[label]=candidate
        stats={}
        for label,ts in timings.items():
            vals=np.array(ts)/1000
            m=validate(x,y,Z[te],T[te],seen['chol'],seen[label],targets,reg)
            stats[label]={'median_us':float(np.median(vals)), 'q25_us':float(np.quantile(vals,.25)),
                          'q75_us':float(np.quantile(vals,.75)),'times_ns':ts,'checks':m,
                          'paired_ratio_to_chol':float(np.median(np.array(ts)/np.array(timings['chol'])))}
            print(schedule,label,round(stats[label]['median_us'],2),[z['steps'] for z in m],max(z['relative_grad'] for z in m),
                sum(z['train_differences']+z['test_differences'] for z in m),[z['eval_hits'] for z in m])
        info['runs'][schedule]=dict(targets=targets,reg=reg,methods=stats,paired_orders=orders)
    name=sys.argv[1] if len(sys.argv)==2 else 'MATCHED.json'
    assert Path(name).name==name
    with (root/name).open('x') as f:json.dump(info,f,indent=2)
if __name__=='__main__':
    with threadpool_limits(limits=1):main()
