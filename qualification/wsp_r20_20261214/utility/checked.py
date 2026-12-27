"""Validation boundary for settlement replay. Frozen replay.py stays byte-identical."""
import sys
import math
import json
import numpy as np
import law,replay

def check(ok,msg):
    if not ok:raise ValueError(msg)

def settle(actions,marks,lag,fee):
    """One day, with settlement recorded as (gross return, cost) or a pair of NaNs."""
    a=np.asarray(actions)
    y=np.asarray(marks)
    check(a.ndim==1 and 0<len(a)<=40 and len(a)%4==0 and a.dtype.kind in 'iu','actions shape')
    check(np.isin(a,[-1,0,1]).all(),'actions')
    a=a.astype(np.int64)
    check((np.abs(a.reshape(-1,4)).sum(1)<=2).all(),'rights')
    check(y.dtype==np.float64 and y.shape==(len(a),3,2),'marks shape')
    check(np.array_equal(np.isnan(y[:,:,0]),np.isnan(y[:,:,1])),'partial mark')
    check(not np.isinf(y).any() and not (y[:,:,1]<0).any(),'invalid mark')
    check(type(lag) is int and 0<=lag<3,'lag')
    check(type(fee) in (int,float) and fee in (0.,.1,.25,.5),'fee')
    with np.errstate(invalid='ignore',over='raise'):
        try:totals=replay.score(a,y,lag,fee)
        except FloatingPointError as exc:raise ValueError('cash overflow') from exc
    check(np.isfinite(totals).all(),'nonfinite result')
    check(totals[4]==np.count_nonzero(np.isnan(y[:,lag,0])&(a!=0)),'wrong gap count')
    check(totals[1]<=totals[2],'invalid interval')
    return totals

def trials():
    ok=np.zeros((4,3,2))
    active=np.array([0,1,0,-1])
    cases=[]
    def reject(*args):
        try:settle(*args)
        except ValueError as e:cases.append(str(e))
        else:raise RuntimeError('accepted invalid input')
    for v in (np.inf,-np.inf,np.nan):
        y=ok.copy()
        y[1,1,0]=v
        reject(active,y,1,.1)
    for i,j in [(0,1),(2,0)]:
        y=ok.copy()
        y[i,j,1]=-1
        reject(active,y,1,.1)
    y=ok.copy()
    y[1,1]=np.nan
    z=settle(active,y,1,.1)
    check(z[4]==1 and z[1]<z[2] and z[0]==-.1,'missing active mark')
    check(settle([0,0,0,0],y,1,.1)==[0.]*7,'missing inactive mark')
    for a in ([0,0],[0,2,0,0],[0,-1,1,1],[0.,1.,0.,0.],[True,False,True,True]):
        reject(a,ok,1,.1)
    for lag,fee in [(-1,.1),(0,math.inf),(True,.1),(2,.01),(3,.1)]:
        reject(active,ok,lag,fee)
    y=ok.copy()
    y[3,1,0]=-1.7e308
    y[1,1,0]=1.7e308
    reject(active,y,1,.1)
    return dict(invalid_rejected=len(cases),valid_gaps=2)

def check_archive(source):
    d=law.load(source)
    n=0
    for k in 'TAYWXZ':
        p=law.panel(d,k)
        # Slice by hour to cover asynchronous training clocks as well.
        for i in range(0,len(p.t),4):
            y=p.y[i:i+4]
            for a in (np.array([1,-1,0,0]),np.array([0,0,-1,1])):
                for l,f in replay.SC:
                    check(settle(a,y,l,f)==replay.score(a,y,l,f),'scoring drift')
                    n+=1
    return n

if __name__=='__main__':
    if not __debug__:raise SystemExit('assertions required')
    result=trials()
    if len(sys.argv)>1:result['archive_matches']=check_archive(sys.argv[1])
    print(json.dumps(result,indent=1))
