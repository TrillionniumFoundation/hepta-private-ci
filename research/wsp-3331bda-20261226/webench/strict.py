"""Conservative interface for the corrected complete-orbit contract only."""
import numpy as np
from twins import info
def certified(a,*,complete_orbit_contract=False):
    if not complete_orbit_contract:return None
    if not __debug__:raise RuntimeError("checks required")
    trace,plans,_=info(a)
    if not trace['unique']:return None
    return plans['direct']
def weak():
    x=np.array([[1.,0.],[0.,0.]])
    b=np.array([1.,2.])
    a=dict(W1=x,b1=b,W2=np.ones((1,2)),b2=np.zeros(1),gens=np.eye(2)[::-1][None],num_damaged=np.array([1.]))
    strong=np.array([[1.,0.,1.],[0.,1.,1.]])
    other=np.array([[1.,1.,2.],[0.,0.,2.]])
    return a,strong,other
