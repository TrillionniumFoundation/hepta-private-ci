"""Frozen, label-free preflight descriptors and rules. Input prepared 20-D query only."""
import numpy as np
FEATURES=('gain','tail_gain','absolute_gain','edge_gain','event_rms','raw_rms',
          'query_frames','longest_event','rate_cv','mean_jump','peak_jump','phase_skew')
def descriptors(clips,frames,event_kernel):
    x,p=frames(clips,1)
    u,v=frames(clips,4)
    events=event_kernel.events((x,p))
    b,q=events.data
    output=[]
    for i in range(len(clips)):
        raw=x[p[i]:p[i+1]].astype('f8')
        n=len(raw)
        classic=np.repeat(u[v[i]:v[i+1]],4,axis=0)[:n]
        t=slice(q[i],q[i+1])
        dwell=events.end[t]-events.start[t]
        fitted=np.repeat(b[t],dwell,axis=0)
        assert len(fitted)==n and n>=4
        A=np.sum((raw-classic)**2,axis=1)
        B=np.sum((raw-fitted)**2,axis=1)
        jumps=np.sum(np.diff(raw,axis=0)**2,axis=1)
        center=events.start[t][1:]-1
        edge=(jumps[center].sum()-jumps[3::4].sum())/(jumps.sum()+1e-12)
        phase=np.array([jumps[j::4].sum() for j in range(4)])
        output.append([(A.mean()-B.mean())/(A.mean()+1e-12),
              (np.quantile(A,.90)-np.quantile(B,.90))/(np.quantile(A,.90)+1e-12),
              A.mean()-B.mean(),edge,np.sqrt(B.mean()),np.sqrt(A.mean()),n,
              dwell.max(),dwell.std()/dwell.mean(),jumps.mean(),np.sqrt(jumps.max()),
              (phase.max()-phase.min())/(phase.sum()+1e-12)])
    z=np.array(output)
    assert np.isfinite(z).all()
    return z

def absolute_gate(X):
    """No reference corpus. Save 20% of mean squared reconstruction loss with no larger P90."""
    return (X[:,0]>=.2)&(X[:,1]>=0)

def threshold_rules(train):
    """No labels. All cuts computed locally on the training side of the split."""
    out=[('never',None,0,0)]
    for i,name in enumerate(FEATURES):
        for frac in (.05,.20):
            for sign in (1,-1):
                cut=float(np.quantile(sign*train[:,i],1-frac))
                out.append((name+('_high_' if sign==1 else '_low_')+str(int(100*frac)),i,sign,cut))
    return out

def apply(X,rule):
    _,i,s,c=rule
    return np.zeros(len(X),bool) if i is None else (s*X[:,i]>c)

def primary_rule(train):
    return threshold_rules(train)[1]  # highest 5% relative reconstruction improvement
