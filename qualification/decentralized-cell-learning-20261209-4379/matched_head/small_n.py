"""Post-hoc small-N path: unscaled rows and a bordered inverse."""
import math,json,lzma,sys,time
from pathlib import Path
from statistics import median
from random import Random
import numpy as np
from scipy.linalg.blas import dger
from threadpoolctl import threadpool_limits
from prefix import batch, online
from matched import pinned


def small(x,y,reg):
    n,d=x.shape
    mu=x[0].copy()
    nu=y[0].copy()
    w=np.zeros((d,y.shape[1]),order='F')
    inv=np.zeros((n-1,n-1))
    E=np.empty((n-1,d))
    yield w,nu.copy()
    for j in range(1,n):
        m=j-1
        dx=x[j]-mu
        dy=y[j]-nu
        base=reg*(1+1/j)
        if m:
            old=E[:m]
            Q=inv[:m,:m]
            z=old@dx
            g=Q@z
            direction=dx-old.T@g
            tau=base+dx@direction
        else:
            tau=base+dx@dx
            direction=dx
        if not math.isfinite(tau) or tau<base:
            raise ArithmeticError('invalid bordered solve')
        inv[m,m]=1/tau
        if m:
            delta=g/tau
            Q+=np.outer(g,delta)
            inv[m,:m]=-delta
            inv[:m,m]=-delta
        E[m]=dx
        w=dger(1/tau,direction,dy-w.T@dx,a=w.copy(order='F'),overwrite_a=1)
        mu+=dx/(j+1)
        nu+=dy/(j+1)
        yield w,nu-w.T@mu


def batch_f(x,y,reg):
    for n in range(1,len(x)+1):
        if n==1:
            yield np.zeros((x.shape[1],y.shape[1]),order='F'),y[0].copy()
            continue
        mu=x[:n].mean(axis=0)
        nu=y[:n].mean(axis=0)
        U=x[:n]-mu
        H=U@U.T
        H.flat[::n+1]+=reg
        Wt=np.linalg.solve(H,y[:n]-nu).T@U
        yield Wt.T,nu-Wt@mu


def run_condition(x,y,val,lam,seed,clock):
    methods={'append_inverse':small,'append_cholesky':online,'batch_f':batch_f,'batch':batch}
    ref=list(batch(x,y,lam))
    out={}
    for name,f in methods.items():
        tests=[]
        for n,((w,b),(v,c)) in enumerate(zip(f(x,y,lam),ref,strict=True),start=1):
            delta=float(max(np.abs(w-v).max(),np.abs(b-c).max()))
            ref_logits=val@v+c
            mismatches=(np.argmax(val@w+b,axis=1)!=np.argmax(ref_logits,axis=1))
            gaps=-np.diff(np.sort(ref_logits,axis=1)[:,::-1],axis=1)[:,0]
            U=x[:n]-x[:n].mean(axis=0)
            V=y[:n]-y[:n].mean(axis=0)
            residue=float(np.linalg.norm(U.T@(U@w-V)+lam*w)/max(1.,np.linalg.norm(U.T@V)))
            tests.append([delta,residue,int(mismatches.sum()),int((mismatches&(gaps>1e-10)).sum())])
        out[name]={'pass':all(max(a,b)<=1e-10 and d==0 for a,b,c,d in tests),'tests':tests}
    if clock:
        rng=Random(seed)
        for i in range(-3,31):
            order=list(methods)
            rng.shuffle(order)
            for name in order:
                start=time.perf_counter_ns()
                captures=list(methods[name](x,y,lam))
                ns=time.perf_counter_ns()-start
                if i>=0:
                    out[name].setdefault('ns',[]).append(ns)
                del captures
        for r in out.values():
            r['median_ns']=median(r['ns'])
    return out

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
                        seed=43798000+len(out)
                        out.append({'kind':kind,'width':width,'lambda':reg,'direction':direction,'seed':seed,
                            'methods':run_condition(train,target,x[8:,:width].copy(),reg,seed,timed)})
    print(json.dumps({'schema':'hepta.small-n.v2','rows':out,'new_labels':0,
        'new_encodings':0,'columns':['max_parameter_error','residual',
                                    'argmax_mismatch','argmax_mismatch_with_batch_gap_gt_1e-10']},indent=2))


if __name__=='__main__':
    main(Path(sys.argv[1]))
