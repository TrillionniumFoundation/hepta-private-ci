"""Fresh paired event intervention and seen/interpolated/extrapolated read times."""
from pathlib import Path
import sys
import numpy as np

HERE=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(HERE/'dynamic_development'))
sys.path.insert(0,str(HERE/'state_development'))
from task_family import events,targets,snapshot,FAMILIES
from gated_trace import features as hold

TIMES=(.8,.9,1.4,1.6,2.,2.4)
DT=.025
REGIMES=('normal','paired_extra_write')


def generate():
    original=events(900127,128);extra=original.copy()
    rng=np.random.default_rng(900131)
    channels=rng.integers(0,2,128);starts=35+rng.integers(-1,2,128);values=rng.uniform(-1,1,128)
    for row in range(128):
        channel,start=int(channels[row])*2,int(starts[row])
        if np.any(extra[row,start:start+3,[1,3]]):raise ArithmeticError('extra write overlaps an old marker')
        extra[row,start:start+3,channel]=values[row]
        extra[row,start:start+3,channel+1]=1.
    if not np.array_equal(original[:,:32],extra[:,:32]):raise ArithmeticError('paired past changed before .8 seconds')
    result={}
    for regime,raw in zip(REGIMES,(original,extra)):
        truth=targets(raw,TIMES)
        coarse,fine=targets(raw[:16],TIMES,10),targets(raw[:16],TIMES,20)
        error=max(float(abs(coarse[f]-fine[f]).max()) for f in FAMILIES)
        if error>1e-8:raise ArithmeticError('independent target reference failed')
        target=np.concatenate(tuple(truth[f] for f in FAMILIES),axis=-1)
        shared=[];maximum=0.
        for factor in (1,2):
            for at in TIMES:
                x=np.repeat(raw[:,:round(at/DT)],factor,axis=1)
                value,_=hold(x,DT/factor);age=np.zeros((len(x),2))
                for step in range(x.shape[1]):age=np.where(x[:,step,[1,3]]>.5,0.,age+DT/factor)
                state=np.column_stack((value[:,:2],age))
                maximum=max(maximum,float(abs(state-snapshot(x,DT/factor)).max()));shared.append(state)
        if maximum>2e-14:raise ArithmeticError('slow-state implementation disagrees with event oracle')
        result[regime]={'raw':raw,'shared':np.asarray(shared),'target':np.concatenate((target,target)),
            'reference_error':error,'hold_oracle_error':maximum}
    if not np.array_equal(result['normal']['target'][[0,6]],result['paired_extra_write']['target'][[0,6]]):
        raise ArithmeticError('future extra event changed the world before intervention')
    return result


def stratum(at):
    return 'seen' if at in (.8,1.4,2.) else ('interpolation' if at in (.9,1.6) else 'extrapolation')
