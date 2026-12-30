"""Full authored pen bank: deterministic compatibility and assumed moment tests."""
import json,sys,hashlib
from pathlib import Path
import numpy as np
import scipy

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE),str(HERE.parent)]
import joint as J
from joint import check


def source_check():
    doc = json.loads((HERE/'SOURCES.json').read_bytes())
    for k,pin in doc['engine'].items():
        check(hashlib.sha256((HERE.parent/k).read_bytes()).hexdigest()==pin,k)


source_check()
from knowledge_stem import direct as D
import stem


def inputs(weights):
    xy,y = D.pen_cell.prototypes(False)
    x = D.pen(xy)
    w,labels = D.load(weights,'full','pen')
    fingerprint = stem.fingerprint(w,labels)
    lock = json.loads((HERE.parent/'knowledge_stem/WEIGHTS.json').read_bytes())
    check(fingerprint == lock['full']['pen']['fingerprint'], 'weight identity')
    check(np.array_equal(labels,y) and np.array_equal(w,D.field(x,'full')),
          'authored template rebuild')
    return x,w,y,fingerprint


def extreme(v):
    return float(np.max(np.abs(v)))


def measure(weights):
    x,w,y,identity = inputs(weights)
    drives = .6*np.concatenate([x,-x])
    n,t,c = drives.shape
    unique,rev = np.unique(drives,return_inverse=True)
    rev = rev.reshape(drives.shape)
    ops = np.empty((len(unique),52))
    for i,value in enumerate(unique):
        op = J.segment(*J.rates(float(value)),2.)
        ops[i] = np.concatenate([p.ravel() for p in op])
        if (i+1)%10000==0:
            print('distinct drives',i+1,flush=True)
    theta = stem.ThetaMemory(backend='f64')
    H = J.theta_weights(np.full(t,2.),theta.rates,theta.weights)
    m = np.tile([.375,1.,0.,0.], (n*c,1))
    covs = {K:np.zeros((n*c,4,4)) for K in (1,16)}
    b = np.full(n*c,.375)
    a = np.ones(n*c)
    means,errors = [],{}
    def update(name,values):
        errors[name] = max(errors.get(name,0.),extreme(values))
    for j in range(t):
        idx = rev[:,j,:].ravel()
        V = ops[idx]
        T = V[:,:16].reshape(-1,4,4)
        W = (V[:,20:36]+m[:,1:2]*V[:,36:52]).reshape(-1,4,4)
        m = (T @ m[...,None]).squeeze(-1)+V[:,16:20]
        check(np.isfinite(m).all(), 'mean')
        means.append(m)
        b,a = stem.advance(drives[:,j,:].ravel(),b,a,2.)
        update('boundary',m[:,0]-b)
        update('ready',m[:,1]-a)
        update('count_mean_conservation',m@J.INVARIANT-1.)
        for K,C in covs.items():
            Vnext = T @ C @ T.transpose(0,2,1) + W/K
            check(np.isfinite(Vnext).all(),'covariance')
            update('ready_binomial',Vnext[:,1,1]-a*(1-a)/K)
            update('count_cov_conservation',Vnext@J.INVARIANT)
            update('asymmetry',Vnext-Vnext.transpose(0,2,1))
            update('negative_eigenvalue',min(0.,np.linalg.eigvalsh(Vnext).min()))
            covs[K] = Vnext
        update('scaling',covs[1]-16*covs[16])
    traj = np.stack(means,axis=1).reshape(n,c,t,4).transpose(0,2,1,3)
    th = H @ traj[:,:,:,0]
    z = np.concatenate([4*(traj[:,:,:,0]-.375),2*(.75-traj[:,:,:,1]),
                        3*(th-.375)],axis=2)
    z_ref,_ = stem.recurrent(drives,dt=2.,use_theta=True)
    update('before_polarity_diff',z-z_ref)
    hi,lo = np.split(z,2)
    signal = hi-lo
    signal[:,1:,:16] -= np.exp(-1.5)*signal[:,:-1,:16].copy()
    h = signal.reshape(len(w),-1)
    h /= np.linalg.norm(h,axis=1,keepdims=True)
    key = h.astype('<f4')
    diagnostic = dict(key_diff_count=int(np.count_nonzero(key!=w)),key_count=w.size,
                      key_max_abs=extreme(key-w),
                      q24_diff_count=int(np.count_nonzero(np.rint(key.astype('f8')*2**24) !=
                                                        np.rint(w.astype('f8')*2**24))),
                      largest_changed_entry=extreme(np.where(key!=w,np.maximum(abs(key),abs(w)),0)))
    check(max(errors.values())<2e-12 and diagnostic['key_max_abs']<=2**-22,
          'deterministic compatibility')
    return dict(evidence='authored pen prototypes only',rows=len(w),n_channels=c,
       active_channel_slots=8,polarities=2,segments=t,steps=drives.size,unique=len(unique),
       K=list(covs),initial=[.375,1,0,0],duration=2.,fingerprint=identity,
       numpy=np.__version__,scipy=scipy.__version__,max_abs=errors,**diagnostic)


if __name__ == '__main__':
    obj = measure(Path(sys.argv[1]))
    with Path(sys.argv[2]).open('x') as out:
        json.dump(obj,out,sort_keys=True,indent=1)
        out.write('\n')
    print(json.dumps(obj))
