"""Black-box perturbations of the archived C++ implementation on artificial bytes only."""
import sys,json
import numpy as np
from counts import STUDY,HERE
from review import sha
sys.path.insert(0,str(STUDY))
import checks

def source_scores(train,q):
    n=len(q)
    out=np.empty((n,64,5)); bins=np.empty((n,64),'u1')
    checks.library.data(train,len(train),q,n*64,out,bins,np.empty(4))
    return out,bins

def conditional(e,b,t,pi,f,w):
    def cumulative(n):
        if n==0: return np.zeros(len(e))
        args=(e[:,:n].copy().reshape(-1,5),b[:,:n].copy().ravel(),pi,f,w)
        return checks.run(*args,length=n)[0]
    return np.exp(cumulative(t)-cumulative(t+1))

def main():
    checks.setup()
    ref=json.loads((STUDY/'RESULT.json').read_bytes())
    assert all(sha(STUDY/k)==v for k,v in ref['source'].items())
    rng=np.random.default_rng(210602)
    train=np.r_[rng.integers(0,256,8192,'u1'),rng.integers(0,5,8192,'u1')]
    expert_error=0.; mixture_error=0.; cuts=[0,1,2,3,8,32,62,63]
    arms=['uniform','static','iid','no_wait','physical','relaxed','constant']
    for t in cuts:
        # Hold the entire observable prefix fixed. Enumerate a candidate byte and
        # randomise every later byte twice. No held corpus byte is involved.
        q=rng.integers(0,256,(512,65),'u1')
        q[:,:t+1]=rng.integers(0,5,t+1,'u1')
        q[:,t+1]=np.tile(np.arange(256,dtype='u1'),2)
        e,b=source_scores(train,q)
        assert (e[:,:t]==e[0,:t]).all() and (b[:,:t+1]==b[0,:t+1]).all()
        assert np.array_equal(e[:256,t],e[256:,t])
        expert_error=max(expert_error,float(abs(e[:256,t].sum(axis=0)-1).max()))
        for arm in arms:
            p=ref['fit'][arm]
            z=conditional(e,b,t,np.array(p['pi']),np.array(p['hazards']),p['refractory'])
            assert np.array_equal(z[:256],z[256:])
            mixture_error=max(mixture_error,float(abs(z[:256].sum()-1)))
    assert max(expert_error,mixture_error)<1e-12
    return dict(source_sha256=ref['source']['lm.cpp'],synthetic_only=True,
                cut_positions=cuts,n_candidates_per_cut=256,repetitions=2,arms=arms,
                unchanged_past_emissions=True,unchanged_current_bins=True,unchanged_prefix_scores=True,
                max_expert_mass_error=expert_error,max_policy_mass_error=mixture_error)

if __name__=='__main__':
    r=main()
    print(r)
    (HERE/'CAUSAL.json').write_text(json.dumps(r,indent=2,allow_nan=False)+'\n')

