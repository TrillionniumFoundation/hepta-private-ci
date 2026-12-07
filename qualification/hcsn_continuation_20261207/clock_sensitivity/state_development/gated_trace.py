"""Ordinary event-gated persistent memory and an explicit forgetting control.

These task-specific write markers are observed input channels, not target access.
This mechanism is ordinary persistent state; no biological advantage is claimed.
"""
import numpy as np


def features(x, dt, mode='hold'):
    if mode not in ('hold','decay'):
        raise ValueError('declare hold or fixed 0.5-second decay')
    value=np.zeros((len(x),2))
    total=np.zeros_like(value)
    duration=np.zeros_like(value)
    previous=np.zeros(value.shape,dtype=bool)
    decay=np.exp(-dt/.5)
    event_starts,write_samples=0,0
    for t in range(x.shape[1]):
        active=x[:,t,[1,3]]>.5
        starts=active & ~previous
        total[starts],duration[starts]=0.,0.
        total[active]+=dt*x[:,t,[0,2]][active]
        duration[active]+=dt
        if mode=='decay':
            value[~active]*=decay
        value[active]=total[active]/duration[active]
        event_starts+=int(starts.sum())
        write_samples+=int(active.sum())
        previous=active
    query=x[:,-1,4]
    result=np.column_stack((value,value*query[:,None],query))
    return result,{'mode':mode,'state_float_scalars':6,'state_boolean_scalars':2,
        'feature_scalars':5,'event_starts':event_starts,'write_samples':write_samples,
        'steps':x.shape[1],'query_updates_memory':False,'targets_accessed':False}


def scenarios(original):
    """Read/write separation probes with explicit targets and observed markers."""
    from memory_probe import counterfactuals
    result={}
    for gap in (0,10,20,40):
        result[f'gap_{gap}']=counterfactuals(original,gap)[:2]
    x,target,a,b=counterfactuals(original,0)
    swapped=np.zeros_like(x)
    values_a=np.tile(a,2)
    values_b=np.tile(b,2)
    swapped[:,:4,2],swapped[:,:4,3]=values_b[:,None],1.
    swapped[:,20:24,0],swapped[:,20:24,1]=values_a[:,None],1.
    swapped[:,30:,4]=x[:,30:,4]
    result['reordered_writes']=(swapped,target)
    interference=x.copy()
    rng=np.random.default_rng(880523)
    noise=rng.uniform(-2,2,(len(original),4,2))
    interference[:,25:29,0]=np.tile(noise[:,:,0],(2,1))
    interference[:,25:29,2]=np.tile(noise[:,:,1],(2,1))
    result['unmarked_interference']=(interference,target)
    overwritten=x.copy()
    new_a=rng.uniform(-1,1,len(original))
    overwritten[:,25:29,0]=np.tile(new_a,2)[:,None]
    overwritten[:,25:29,1]=1.
    result['marked_a_overwrite']=(overwritten,np.r_[new_a,b])
    early=x.copy()
    early[:,8:12,4]=-x[:,-1,4,None]
    result['early_read_only_query']=(early,target)
    return result
