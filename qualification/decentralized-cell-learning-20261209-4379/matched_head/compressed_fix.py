"""Finite-dictionary compression stress, not fresh agent evidence."""
from pathlib import Path
import sys,json,lzma
from random import Random
import numpy as np
from threadpoolctl import threadpool_limits
from matched import pinned

REG=2.0


def basis(x):
    origin=x[0]
    q,r=np.linalg.qr((x[1:]-origin).T,mode='reduced')
    z=np.vstack([np.zeros(len(x)-1),r.T])
    assert np.max(np.abs(origin+z@q.T-x))<1.e-12
    return q,np.column_stack((z,np.ones(len(x))))


def fit(x,q,a,counts):
    n=counts.sum(axis=1)
    if not n.sum():
        return None
    h=a.T@(n[:,None]*a)
    raw=h.copy()
    ix=np.arange(len(h)-1)
    h[ix,ix]+=REG
    assert np.array_equal(h,raw+np.diag([REG]*(len(h)-1)+[0.]))
    assert h[-1,-1]==n.sum()
    theta=np.linalg.solve(h,a.T@counts)
    w=q@theta[:-1]
    return w,theta[-1]-x[0]@w


def reference(x,counts):
    n=counts.sum(axis=1)
    keep=n>0
    keys=x[keep]
    c=counts[keep]
    weights=n[keep]
    mean=(weights@keys)/weights.sum()
    center=c.sum(axis=0)/weights.sum()
    u=keys-mean
    v=c/weights[:,None]-center
    kernel=u@u.T
    kernel.flat[::len(keys)+1]+=REG/weights
    w=u.T@np.linalg.solve(kernel,v)
    return w,center-mean@w


def check(x,q,a,counts,val):
    candidate=fit(x,q,a,counts)
    if candidate is None:
        return None
    w,b=candidate
    v,c=reference(x,counts)
    n=counts.sum(axis=1)
    e=n[:,None]*(x@w+b)-counts
    residual=np.concatenate([x.T@e+REG*w,e.sum(axis=0)[None,:]])
    rhs=np.concatenate([x.T@counts,counts.sum(axis=0)[None,:]])
    rel=float(np.linalg.norm(residual)/max(1.,np.linalg.norm(rhs)))
    dx=float(max(np.abs(w-v).max(),np.abs(b-c).max()))
    diff=float(np.max(np.abs((val@v+c)-(val@w+b))))
    return [int(n.sum()),int((n>0).sum()),rel,dx,diff,rel<=1e-10 and dx<=1e-10 and diff<=1e-10]

def main(path):
    s=json.loads(pinned(path,'f2747bda8f716d4ad374aa83b16dbbefb97dfc6efb93cfc391a3faa6399b77c1'))['splits']
    d=Path(__file__).resolve().parent.parent/'observed_action_stream'
    logs=json.loads(lzma.decompress(pinned(d/'LAST_RESULT.json.xz',
        '7315f1d095fd6005f3532f8d479896a2a679ef6227ab2469e5d28a70b03126d5')))['extended']
    assert [r['task'] for r in logs]==[r['episode']['episode_id'] for r in s['router_fit']]
    truth=['ABCD'.index(r['observed_positive']) for r in logs]
    values=np.array([r['features_q24'] for r in s['router_fit']+s['router_select']],dtype=float)/(1<<24)
    profiles={}
    with threadpool_limits(limits=1,user_api='blas'):
        for width in [31,3072]:
            x=values[:8,:width].copy()
            val=values[8:,:width].copy()
            q,a=basis(x)
            for mode in ['uniform','skew','one_key']:
                rng=Random(438925000+['uniform','skew','one_key'].index(mode))
                slots=[]
                for i in range(4096):
                    key=rng.randrange(8) if mode=='uniform' or (mode=='skew' and i%64==0) else 0
                    action=truth[key] if rng.randrange(10)>0 else (truth[key]+1)%4
                    slots.append((key,action))
                shards=np.zeros((4,8,4),dtype=np.int64)
                checks=[]
                ids=set()
                withdrawal=list(range(4096))
                rng.shuffle(withdrawal)
                for phase,indices in [('insert',range(4096)),('delete',withdrawal)]:
                    for j,i in enumerate(indices,1):
                        key,action=slots[i]
                        if phase=='insert':
                            assert i not in ids
                            ids.add(i)
                            shards[i%4,key,action]+=1
                        else:
                            ids.remove(i)
                            shards[i%4,key,action]-=1
                        if j&(j-1) and j!=4095:
                            continue
                        merged=shards.sum(axis=0)
                        rebuild=np.zeros_like(merged)
                        for num in ids:
                            rebuild[slots[num]]+=1
                        assert np.array_equal(merged,rebuild) and (shards>=0).all()
                        checks.append([phase,j,check(x,q,a,merged,val)])
                assert len(ids)==0 and checks[-1][-1] is None
                profiles[f'{width}_{mode}']=checks
    print(json.dumps({'schema':'hepta.weighted-key-compression.v1',
             'columns':['active','used_keys','scaled_normal_residual','max_parameter_diff','max_test_diff','passed'],
             'profiles':profiles,'historical_keys':8,'synthetic_only':True,'new_user_or_teacher_observations':0,
             'new_encoder_forwards':0},indent=2))


if __name__=='__main__':
    main(Path(sys.argv[1]))
