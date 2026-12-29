"""Inference and exact power-envelope stability checks for binary64 coefficients."""
from pathlib import Path
import numpy as np
from realization import HORIZON, ORDERS, PRIMARY, PINS, check, digest


def markov(w):
    z = np.empty((HORIZON+1,28,32))
    z[0] = w["D"]
    x = w["B"]
    for t in range(1,HORIZON+1):
        z[t] = w["C"]@x
        x = w["A"]@x
    return z


def infer(w,x,state=None):
    """Return all seven heads and resumable state at the next event boundary."""
    n,t,_ = x.shape
    A,B,C,D,bias = (w[k] for k in ("A","B","C","D","bias"))
    check(x.shape[2]==32 and n>0 and t>0 and np.all(abs(x)<=1),"inputs")
    if state is None:
        state = np.zeros((n,len(A)))
    check(state.shape==(n,len(A)) and np.isfinite(state).all(),"state")
    result = np.empty((n,t,28))
    for tick in range(t):
        u = x[:,tick]
        result[:,tick] = state@C.T+u@D.T+bias
        state = state@A.T+u@B.T
    return result,state


def convolution(G,x,bias):
    n,t,_ = x.shape
    check(t<=len(G),"finite horizon")
    z = np.zeros((n,t,28))
    for lag in range(t):
        z[:,lag:] += x[:,:t-lag]@G[lag].T
    return z+bias


def stable(A):
    # Each entry in the integer matrix is in units 2**(-90). The norm error
    # is an outward upper bound in those same units. Products use Python ints.
    n = len(A)
    Q = 1<<90
    M = np.array([[round(float(x)*Q) for x in row] for row in A],dtype=object)
    e = n
    bounds = []
    for j in range(13):
        norm = max(sum(abs(x) for x in row) for row in M)
        bound = norm+e
        bounds.append(float(bound/Q))
        if bound<Q:
            return dict(certified=True,power=1<<j,numerator=str(bound),denominator=str(Q),
                        infinity_bound=float(bound/Q),bounds=bounds)
        if j==12:
            break
        e = ((2*norm+e)*e+Q-1)//Q+n
        M = ((M@M)+Q//2)//Q
    return dict(certified=False,bounds=bounds)


def read(folder,source):
    name = source["size"]
    check(PINS[name]==source["source"],"model pin")
    G = np.load(folder/(name+"-marks.npy"),allow_pickle=False)
    s = np.load(folder/(name+"-singular.npy"),allow_pickle=False)
    check(digest(G)==source["impulse"] and digest(s)==source["singular"],"response")
    result = {}
    for r in ORDERS:
        with np.load(folder/f"{name}-{r}.npz",allow_pickle=False) as w:
            plane = {k:w[k] for k in ("A","B","C","D","bias")}
        check({k:digest(x) for k,x in plane.items()}==source["orders"][str(r)]["sha256"],"realization")
        result[r] = plane
    return G,s,result


def bound(G,w):
    # Tight l-infinity induced bound for zero-state linear systems at horizon 96.
    E = markov(w)[:HORIZON]-G[:HORIZON]
    total = abs(E).sum((0,2))
    row = int(total.argmax())
    witness = np.sign(E[::-1,row,:])
    cap = total.reshape(7,4).max(axis=1).tolist()
    return row,witness,dict(peak=float(total[row]),row=row,by_head=cap)


def inputs(m,witness):
    x = np.zeros((10,HORIZON,32),dtype="f")
    x[1,0,0] = 1
    ticks = [0,1,4,12,34,62,93,95]
    amps = [1.,-.75,.5,-.125,-.5,.375,.875,-.625]
    for i,(t,a) in enumerate(zip(ticks,amps,strict=True)):
        x[2,t,(3*i)%32] = a
        x[2,t,(3*i+13)%32] = -.5*a
        x[3,t,:16] = a*np.where((np.arange(16)+3*i)%5<3,1,-1)
        x[4,t,16:] = .75*a*np.where((np.arange(16)+i)%7<3,1,-1)
    x[5] = x[3]+x[4]
    i,j = np.indices((HORIZON,32))
    x[6] = ((19*i+23*j+3*i*j)%33-16)/128
    # Choose a deterministic departure from equilibrium in the first circuit.
    vector = np.sign(m.matrix(0,0)[0].astype("d")@m.input.astype("d"))
    x[7,:32] = vector
    x[7,32:64] = -.625*np.roll(vector,7)
    x[7,64:] = .875*np.roll(vector,13)
    x[8] = -x[7]
    x[9] = witness
    check(np.max(abs(x))==1,"input box")
    return x
