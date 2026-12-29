"""Independent recurrences, suffix products and direct context likelihood checks."""
import math
import numpy as np
from ..brier_guard_20261228.reduced import clocks,plain,coefficients,blend


def context(sequence):
    # Recompute every depth-five suffix node's KT and mixture likelihood after each event.
    n = np.zeros((63,2),dtype=int)
    likelihood = np.ones(63,dtype=np.longdouble)
    path = [0,1,3,7,15,31]
    for symbol in sequence:
        for node in path:
            likelihood[node] *= (n[node,symbol]+.5)/(n[node].sum()+1.)
            n[node,symbol] += 1
        next_path = [0]
        bits = [symbol]+[(node-1)%2 for node in path[1:5]]
        if len(bits)<5:
            bits += [0]*(5-len(bits))
        for bit in bits:
            next_path.append(next_path[-1]*2+1+bit)
        path = next_path
        def mass(y):
            p = likelihood.copy()
            if y is not None:
                for node in next_path:
                    p[node] *= (n[node,y]+.5)/(n[node].sum()+1.)
            for parent in range(30,-1,-1):
                p[parent] = (p[parent]+p[parent*2+1]*p[parent*2+2])/2
            return p[0]
        yield float(mass(1)/mass(None))


def diagonal(x):
    # Closed form. Each summand has the retention of all later updates.
    n = len(x)
    prev = np.r_[-1,x[:-1]]
    g = np.column_stack([np.ones(n),np.where(prev<0,1.,np.where(prev==x,.5,2.)),prev==0,prev==1])
    area = np.array([.91,.135])[None,:,None]*g[:,None,:]*.75
    insert = -np.expm1(-area)
    integral = np.cumsum(area,axis=0)
    avg = np.empty_like(area)
    for i in range(n):
        retain = np.exp(integral[:i+1]-integral[i])
        avg[i] = .5*np.exp(-integral[i])+np.sum(retain*insert[:i+1]*x[:i+1,None,None],axis=0)
    fast,slow = avg[:,0],avg[:,1]
    out = np.column_stack([fast[:,0],slow[:,0],fast[:,1],slow[:,1],fast[np.arange(n),2+x],
                           slow[np.arange(n),2+x]])
    return out


def forecast(history):
    x = np.asarray(history[:-1],int)
    simple = np.array(list(plain(x)))
    tree = np.array(list(context(x)))[:,None]
    hcsn = np.array(list(clocks(x)))
    multi = diagonal(x)
    fixed = multi[:,:2]
    routed = .5*fixed+.25*(multi[:,2:4]+multi[:,4:6])
    def mix(v):
        return blend(x,np.column_stack((simple,v)))
    mean = fixed.mean(axis=1)
    result = dict(beta=simple[:,0],ema=simple[:,2],markov=simple[:,1],cp16=simple[:,4],
        ctw5=tree[:,0],plain6=blend(x,simple),renew=hcsn.mean(axis=1),no_cross=mean,diagonal=mean,
        static8=mean,select8=routed.mean(axis=1),select6mix=blend(x,multi),renew_plus=mix(hcsn),
        no_cross_plus=mix(fixed),diagonal_plus=mix(fixed),select_plus=mix(routed),select12=mix(multi),
        ctw_plus=mix(tree))
    return {k:v[7:].clip(0.,1.) for k,v in result.items()}


def witness():
    result = {}
    for duration in (.91,.135):
        matrices = []
        for sign in (-1,1):
            b,c,_,a,_ = coefficients(sign,duration)
            matrices.append(np.array([[b,c],[0,a]]))
        A,B = matrices
        result[str(duration)] = float((A@B-B@A)[0,1])
    return result
