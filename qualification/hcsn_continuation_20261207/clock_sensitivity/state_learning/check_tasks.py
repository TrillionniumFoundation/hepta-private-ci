"""Independent new instances and event-density shift; no encoder-dependent target."""
import numpy as np

from trace import DT,HERE
import sys
sys.path.insert(0,str(HERE/'dynamic_development'))
from task_family import events,targets,snapshot,FAMILIES
from gated_trace import features as hold

CHECK_TIMES=(.9,1.6,2.4)
REGIMES=(('normal',900109),('dense',900113))


def dense_events(seed,count):
    rng=np.random.default_rng(seed)
    raw=np.zeros((count,96,5))
    initial=rng.uniform(-1,1,(count,2))
    raw[:,:4,0],raw[:,:4,1]=initial[:,0,None],1.
    raw[:,:4,2],raw[:,:4,3]=initial[:,1,None],1.
    channels=rng.integers(0,2,(count,7))
    starts=np.asarray((10,22,34,46,58,70,82))[None]+rng.integers(-2,3,(count,7))
    values=rng.uniform(-1,1,(count,7))
    for row in range(count):
        for j in range(7):
            k,start=int(channels[row,j])*2,int(starts[row,j])
            raw[row,start:start+3,k]=values[row,j]
            raw[row,start:start+3,k+1]=1.
    return raw


def generate(regime,seed):
    if (regime,seed) not in REGIMES:raise ValueError('only sealed new check populations')
    raw=(events if regime=='normal' else dense_events)(seed,128)
    truth=targets(raw,CHECK_TIMES)
    coarse,fine=targets(raw[:16],CHECK_TIMES,10),targets(raw[:16],CHECK_TIMES,20)
    reference_error=max(float(abs(coarse[f]-fine[f]).max()) for f in FAMILIES)
    if reference_error>1e-8:raise ArithmeticError('new independent target reference check failed')
    target=np.concatenate(tuple(truth[f] for f in FAMILIES),axis=-1)
    shared=[];maximum=0.
    for factor in (1,2):
        for at in CHECK_TIMES:
            x=np.repeat(raw[:,:round(at/DT)],factor,axis=1)
            value,_=hold(x,DT/factor)
            age=np.zeros((len(x),2))
            for t in range(x.shape[1]):age=np.where(x[:,t,[1,3]]>.5,0.,age+DT/factor)
            state=np.column_stack((value[:,:2],age))
            maximum=max(maximum,float(abs(state-snapshot(x,DT/factor)).max()))
            shared.append(state)
    if maximum>2e-14:raise ArithmeticError('actual shared slow state differs from input-event oracle')
    return raw,np.asarray(shared),np.concatenate((target,target)),{
        'reference_rk4_error':reference_error,'actual_hold_oracle_error':maximum,
        'population':seed,'regime':regime,'latent_trajectories':128,
        'target_equations_import_cell_encoder':False,'new_mathematical_task_family':False}
