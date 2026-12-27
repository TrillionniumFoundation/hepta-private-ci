"""Chronological Y calibration using only preceding market dates for each threshold."""
from pathlib import Path
import json
import sys
import numpy as np
from sweep import load,SCALE
from offset_panels import data, evaluate, path
from offset_check import summary


def train(q,pay,kind):
    maximum=-np.rint(q[:,:,1].max(2)*SCALE)
    cuts=maximum[np.isfinite(maximum)]
    grid=np.unique(np.r_[0,cuts,cuts+1])
    actions=path(np.rint(q*SCALE),grid)
    v=evaluate(actions,pay).sum(2)
    pass_id=np.flatnonzero(((v[:,:,0]>0)&(v[:,:,1]>0)&(v[:,:,3]==0)).all(1))
    if not len(pass_id): return None
    i=max(pass_id,key=lambda i:(v[i,:,1].min(),v[i,:,0].min(),-abs(grid[i]),-grid[i]))
    shift=grid[i]
    left=cuts[cuts<shift]
    right=cuts[cuts>=shift]
    if kind=='midpoint' and len(left) and len(right):
        shift=(left.max()+right.min())/2
        assert np.array_equal(path(np.rint(q*SCALE),np.array([shift]))[0],actions[i])
    return float(shift/SCALE)


def main(root):
    m=load(root)
    s=dict(np.load(root/'control/sample.npz',allow_pickle=False))
    s.update(Y_z=m['logits'],Y_cost=m['cost']-.1)
    days,q,pay=data(s,'Y')
    dates=np.unique(days)
    assert len(dates)==9 and (np.diff(days)>=0).all()
    assert np.ptp(days.reshape(9,10),axis=1).max()==0
    # The input timestamp has to precede all next-day orders, with room for settlement.
    slots=s['Y_t'].reshape(9,40)
    assert (slots[1:,0]-slots[:-1,-1]>311000).all()
    controls=dict(source=[],frozen_B=[],rolling=[],rolling_center=[],expanding=[])
    shifts=[]
    for d in range(3,9):
        a=slice(10*(d-3),10*d)
        b=slice(0,10*d)
        roll=train(q[a],pay[a],'minimum')
        center=train(q[a],pay[a],'midpoint')
        grow=train(q[b],pay[b],'minimum')
        if d==3: frozen=roll
        shifts.append(dict(test_day=str(np.datetime64(int(dates[d]),'D')),rolling=roll,
                           rolling_center=center,expanding=grow))
        for key,w in zip(controls,[0.,frozen,roll,center,grow],strict=True):
            # The day is unobserved during estimation. An abstention policy is fixed for that day.
            x=np.zeros((10,4),dtype=np.int8) if w is None else path(q[d*10:d*10+10],np.array([w]))[0]
            controls[key].append(x)
    record=json.loads(Path(__file__).with_name('offset_check.json').read_text())['trials']
    assert shifts[3]['rolling']==record['selected']['weights'][0]
    assert abs(shifts[3]['rolling_center']-record['C_midpoint']['weights'][0])<1e-14
    out={}
    for k,xx in controls.items():
        x=np.stack(xx)
        v=evaluate(x.reshape(1,60,4),pay[30:])[0].reshape(12,6,10,4).sum(2)
        out[k]={'full_six':summary(x.ravel(),v),'last_three':summary(x[3:].ravel(),v[:,3:])}
    return dict(shifts=shifts,arms=out)


if __name__=='__main__':
    if not __debug__: raise SystemExit('assertions required')
    print(json.dumps(main(Path(sys.argv[1])),indent=2,allow_nan=False))
