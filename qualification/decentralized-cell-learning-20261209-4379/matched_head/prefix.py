"""Every prefix, same ridge, free bias. Compare materialized model paths."""
import json,lzma,math,sys,time
from pathlib import Path
from random import Random
from statistics import median
import numpy as np
from scipy.linalg import solve_triangular
from threadpoolctl import threadpool_limits
from matched import pinned


def batch(x,y,reg):
    for n in range(1,len(x)+1):
        if n==1:
            yield np.zeros((x.shape[1],y.shape[1])),y[0].copy()
            continue
        mx=x[:n].mean(axis=0)
        my=y[:n].mean(axis=0)
        u=x[:n]-mx
        k=u@u.T
        k.flat[::n+1]+=reg
        w=u.T@np.linalg.solve(k,y[:n]-my)
        yield w,my-mx@w


def online(x,y,reg,primal=False):
    n,d=x.shape
    mu,nu=x[0].copy(),y[0].copy()
    w=np.zeros((d,y.shape[1]))
    if primal:
        P=np.eye(d)/reg
    else:
        U=np.empty((n-1,d))
        L=np.zeros((n-1,n-1))
    yield w,nu.copy()
    for j in range(1,n):
        m=j-1
        t=math.sqrt(j/(j+1))
        ex=x[j]-mu
        ey=y[j]-nu
        u=t*ex
        v=t*ey
        if primal:
            z=P@u
            scale=1+u@z
            if not scale>=1:
                raise ArithmeticError('primal')
            P=P-np.outer(z/scale,z)
            gain=z/scale
        else:
            old=U[:m]
            prev=L[:m,:m]
            if m:
                h=solve_triangular(prev,old@u,lower=True,check_finite=False)
                g=solve_triangular(prev,h,lower=True,trans='T',check_finite=False)
                L[m,:m]=h
                step=u-old.T@g
                tau=reg+u@u-h@h
            else:
                tau=reg+u@u
                step=u
            if not (math.isfinite(tau) and tau>=reg):
                raise ArithmeticError('dual')
            U[m]=u
            L[m,m]=math.sqrt(tau)
            gain=step/tau
        w=w+np.outer(gain,v-u@w)
        mu+=ex/(j+1)
        nu+=ey/(j+1)
        yield w,nu-mu@w


def condition(x,y,test,reg,timing,seed):
    methods={'prefix_batch':batch,'append_dual':online}
    if x.shape[1]==31:
        methods['append_primal']=lambda a,b,c:online(a,b,c,True)
    ref=list(batch(x,y,reg))
    result={}
    for name,fn in methods.items():
        rows=[]
        for n,((w,b),(wr,br)) in enumerate(zip(fn(x,y,reg),ref,strict=True),start=1):
            u=x[:n]-x[:n].mean(axis=0)
            v=y[:n]-y[:n].mean(axis=0)
            residual=u.T@(u@w-v)+reg*w
            rel=float(np.linalg.norm(residual)/max(1.,np.linalg.norm(u.T@v)))
            diff=float(max(np.abs(w-wr).max(),np.abs(b-br).max()))
            lhs=test@w+b
            rhs=test@wr+br
            mask=np.argmax(lhs,axis=1)!=np.argmax(rhs,axis=1)
            gaps=-np.diff(np.sort(rhs,axis=1)[:,::-1],axis=1)[:,0]
            stable=mask & (gaps>1e-10)
            rows.append([rel,diff,float(np.abs(lhs-rhs).max()),int(mask.sum()),int(stable.sum())])
        result[name]={'rows':rows,'pass':all(z[0]<=1e-10 and z[1]<=1e-10 and z[4]==0 for z in rows)}
    if timing:
        rng=Random(seed)
        for i in range(-3,31):
            order=list(methods)
            rng.shuffle(order)
            for name in order:
                start=time.perf_counter_ns()
                path=list(methods[name](x,y,reg))
                elapsed=time.perf_counter_ns()-start
                if i>=0:
                    result[name].setdefault('times_ns',[]).append(elapsed)
                del path
        for r in result.values():
            r['median_ns']=median(r['times_ns'])
    return result


def main(path):
    d=Path(__file__).resolve().parent.parent/'observed_action_stream'
    a=json.loads(lzma.decompress(pinned(d/'ID_JOIN_RESULT.json.xz',
        'd700443862d06e3f3de537806b428239450bf0f7588b62a5bc71ba0657e9d68e')))
    b=json.loads(lzma.decompress(pinned(d/'LAST_RESULT.json.xz',
        '7315f1d095fd6005f3532f8d479896a2a679ef6227ab2469e5d28a70b03126d5')))
    s=json.loads(pinned(path,'f2747bda8f716d4ad374aa83b16dbbefb97dfc6efb93cfc391a3faa6399b77c1'))['splits']
    raw=s['router_fit']+s['router_select']
    x=np.asarray([r['features_q24'] for r in raw],dtype=np.float64)/(1<<24)
    labels=a['arms']['proposal']['training_rows']
    assert [r['task'] for r in labels]==[r['task'] for r in b['extended']]==[r['episode']['episode_id'] for r in raw[:8]]
    out=[]
    with threadpool_limits(limits=1,user_api='blas'):
        for kind,ys in [('first',[r['admitted'] for r in labels]),
                         ('positive',[r['observed_positive'] for r in b['extended']])]:
            y=np.eye(4)[['ABCD'.index(a) for a in ys]]
            for width in [31,3072]:
                for reg in [.125,2.,32.]:
                    for direction in [1,-1]:
                        train=x[:8,:width][::direction].copy()
                        target=y[::direction].copy()
                        timed=direction==1 and reg==2.
                        seed=43794000+len(out)
                        out.append({'kind':kind,'width':width,'lambda':reg,'direction':direction,'seed':seed,
                            'methods':condition(train,target,x[8:,:width].copy(),reg,timed,seed)})
    print(json.dumps({'schema':'hepta.rank-one-prefix.v1','rows':out,'new_labels':0,
        'new_encodings':0,'columns':['residual','max_parameter_error','max_test_logit_error',
                                    'argmax_mismatch','argmax_mismatch_with_batch_gap_gt_1e-10']},indent=2))


if __name__=='__main__':
    main(Path(sys.argv[1]))
