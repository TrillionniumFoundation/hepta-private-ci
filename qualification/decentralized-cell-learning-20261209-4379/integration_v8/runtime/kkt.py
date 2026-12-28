"""Sparse streams of dense edits. No forest of duplicate rows and no language model calls."""
from pathlib import Path
import json,platform,random,time,sys
import numpy as np
from threadpoolctl import threadpool_limits
import matched as m

root=Path(__file__).resolve().parent
def fit(x,y,targets,reg,name):
    if name in ['solve','chol']:
        return m.all_fits(x,y,targets,reg,name,None)
    out=[]
    nend=targets[-1]
    # The right hand side has one zero boundary row per output.
    K=np.empty((nend+1,nend+1));Y=np.empty((nend+1,y.shape[1]))
    start=0
    for n in targets:
        A=K[:n+1,:n+1];R=Y[:n+1]
        if name=='append':
            G=x[start:n]@x[:n].T
            A[start:n,:n]=G
            A[:start,start:n]=G[:,:start].T
            A[start:n,start:n].flat[::n-start+1]+=reg
            R[start:n]=y[start:n]
        elif name=='kkt':
            A[:n,:n]=x[:n]@x[:n].T
            A[:n,:n].flat[::n+1]+=reg
            R[:n]=y[:n]
        else:
            assert name=='double_center'
            D=x[:n]@x[:n].T
            u=D.mean(1);D-=u[:,None];D-=u[None,:];D+=u.mean()
            D.flat[::n+1]+=reg
            y0=y[:n].mean(0)
            alpha=np.linalg.solve(D,y[:n]-y0)
            W=x[:n].T@(alpha-alpha.mean(0))
            out.append((W,y0-x[:n].mean(0)@W,1))
            continue
        R[n]=0.;A[n,:n]=1.;A[:n,n]=1.;A[n,n]=0.
        sol=np.linalg.solve(A,R)
        out.append((x[:n].T@sol[:n],sol[n],1))
        start=n
    return out

def main():
    base=m.read('MATCHED.json')
    assert m.sha((root/'matched.py').read_bytes())==base['source']
    rr=m.read('PANEL.json')
    z=(root/'q24.bin').read_bytes()
    assert m.sha(z)==base['reference_q24_sha256']
    X=np.frombuffer(z,dtype='<i4').astype('float64').reshape(48,1024)/2**24
    y=np.array([m.read('SCORES.json')['actions'].index(r['action']) for r in rr])
    tr=sorted((i for i,r in enumerate(rr) if r['split']=='train'),key=lambda i:(rr[i]['group'],y[i]))
    te=[i for i in range(len(rr)) if i not in tr]
    x=X[tr];Y=np.eye(4)[y[tr]]
    result=dict(source=m.sha(Path(__file__).read_bytes()),protocol=m.sha((root/'KKT_PROTOCOL.json').read_bytes()),
              reference_q24_sha256=base['reference_q24_sha256'],runs={})
    for s,targets in [('final',[24]),('six_prefixes',list(range(4,25,4))),('fine',list(range(4,25)))]:
        reg=base['runs']['final' if s=='final' else 'six_prefixes']['reg']
        order=['solve','chol','kkt','append','double_center']
        rng=random.Random(4380)
        seen={};times={k:[] for k in order};orders=[]
        for iteration in range(-3,31):
            q=order.copy();rng.shuffle(q)
            for method in q:
                st=time.perf_counter_ns()
                candidate=fit(x,Y,targets,reg,method)
                dt=time.perf_counter_ns()-st
                if iteration>=0:times[method].append(dt)
                seen[method]=candidate
            if iteration>=0:orders.append(q)
        stats={}
        for method in order:
            check=m.validate(x,Y,X[te],y[te],seen['chol'],seen[method],targets,reg)
            assert not any(c['train_differences']+c['test_differences'] for c in check)
            ns=np.array(times[method])
            ref=np.array(times['solve'])
            stats[method]=dict(median_us=float(np.median(ns)/1000),
                q25_us=float(np.quantile(ns,.25)/1000), q75_us=float(np.quantile(ns,.75)/1000),
                paired_solve_over_method=float(np.median(ref/ns)),faster_than_solve=int(sum(ns<ref)),
                max_rel_gradient=max(c['relative_grad'] for c in check),max_dW=max(c['max_dW'] for c in check),
                max_db=max(c['max_db'] for c in check),action_differences=0,
                utility_trajectory=[c['eval_hits'] for c in check],times_ns=ns.tolist())
            row=stats[method]
            print(s,method,row['median_us'],round(row['paired_solve_over_method'],4),row['faster_than_solve'],row['max_rel_gradient'])
        result['runs'][s]=dict(reg=reg,targets=targets,methods=stats,paired_orders=orders)
    name=sys.argv[1] if len(sys.argv)>1 else 'KKT.json'
    assert Path(name).name==name
    with (root/name).open('x') as f:json.dump(result,f,indent=2)
if __name__=='__main__':
    with threadpool_limits(limits=1):main()
