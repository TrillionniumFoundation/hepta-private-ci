"""Independent compact/standalone controls solely from observed binary prefixes."""
import math

import numpy as np


def coefficients(sign,duration):
    x = .825-.4*sign
    z = math.exp(-x)
    call = (1-z)**2*(469/2474*(2+z)+2944/11133*(3+2*z+z*z))
    call += (640/3711)*(x*z**4-(1-z))
    put = (1+3*x)*math.exp(-3*x)
    hit = (.625+.5*x)*z*z
    rate = .5+hit
    steady = .5/rate
    end = (3*min(1.,max(call,0.))+9*put+4*steady*hit)/16
    b = math.exp(-.75*duration)
    a = math.exp(-rate*duration)
    c = .1875*hit*(b-a)/(rate-.75)
    return b,c,(1-b)*end-c*steady,a,(1-a)*steady


def plain(x):
    """One row for the forecast *following* each observed bit. No HCSN features."""
    samples = [0]
    transitions = [[0,0],[0,0]]
    restart = [[1.],[1.]]
    average = .5
    for t,bit in enumerate(x):
        if t:
            transitions[x[t-1]][bit] += 1
        row = transitions[bit]
        samples.append(samples[-1]+bit)
        average = (4*average+bit)/5
        base = [(samples[-1]+.5)/(t+2),(row[1]+.5)/(sum(row)+1),average]
        for i,rate in enumerate((1/128,1/16)):
            p = [(.5+samples[t]-samples[j])/(t-j+1) for j in range(t+1)]
            mass = [prior*(q if bit else 1-q) for q,prior in zip(p,restart[i])]
            norm = math.fsum(mass)
            restart[i] = [(1-rate)*m/norm for m in mass]+[rate]
            base.append(math.fsum(w*(.5+samples[-1]-samples[j])/(t+2-j)
                                  for j,w in enumerate(restart[i])))
        yield base+[.99 if bit else .01]


def clocks(x):
    schedule = (.91,.135)
    law = {(s,t):coefficients(s,t) for s in (-1,1) for t in schedule}
    state = dict.fromkeys(law,(.5,.5))
    for bit in x:
        pair = []
        for duration in schedule:
            for sign in (-1,1):
                k = sign,duration
                b,c,e,a,r = law[(2*bit-1)*sign,duration]
                v,w = state[k]
                state[k] = (b*v+c*w+e,a*w+r)
            contrast = state[1,duration][0]-state[-1,duration][0]
            pair.append(.5+1.5*contrast/.7285917876150405)
        yield pair


def blend(x,table):
    n,k = table.shape
    weights = np.full(k,1./k)
    issued = np.empty(n)
    for t in range(n):
        if t:
            likelihood = table[t-1] if x[t] else 1-table[t-1]
            post = weights*likelihood.clip(.001,.999)
            weights = ((t+7)*post/post.sum()+1/k)/(t+8)
        issued[t] = weights@table[t]
    return issued


def generate(history,compact=False):
    """Given N observations, forecast bits 8..N (zero indexed), using 8 initial bits."""
    x = np.asarray(history)
    if x.ndim!=1 or len(x)<8 or not np.isin(x,[0,1]).all():
        raise ValueError("expected at least eight binary observations")
    x = x.astype(int).tolist()
    base = np.array(list(plain(x)))
    table = [blend(x,base),base[:,2]]
    if compact:
        table.insert(0,blend(x,np.column_stack((base,list(clocks(x))))))
    return np.column_stack(table)[7:],base[7:]
