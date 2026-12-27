"""Reference masked two-layer BP. Each row is a teacher prefix in training only."""
from time import process_time_ns
import numpy as np

from order_repeat import ask,check,remove,score,steps

PASSES = (1,4,8,16,32)
SEEDS = (11701,11702,11703)


def inputs(states,d):
    x = np.zeros((len(states),2*d+1))
    for i,(q,p) in enumerate(states):
        x[i,:d] = np.bincount(q,minlength=d)
        x[i,d+p+1] = 1
    return x


def init(rng,d):
    return [rng.normal(0,1/(2*d+1)**.5,(2*d+1,32)),np.zeros(32),
            rng.normal(0,1/32**.5,(32,d)),np.zeros(d)]


def forward(x,params):
    a,b,c,e = params
    h = np.tanh(x@a+b)
    logits = h@c+e
    logits[x[:,:c.shape[1]]==0] = -np.inf
    return h,logits


def gradient(x,y,params):
    h,z = forward(x,params)
    residual = np.exp(z-z.max(axis=1,keepdims=True))
    residual /= residual.sum(axis=1,keepdims=True)
    residual[np.arange(len(y)),y] -= 1
    residual /= len(y)
    inner = (residual@params[2].T)*(1-h*h)
    return [x.T@inner,inner.sum(axis=0),h.T@residual,residual.sum(axis=0)]


def run(queries,d,params):
    answers = [[] for q in queries]
    active = [(i,q,-1) for i,q in enumerate(queries)]
    while active:
        x = inputs([(q,p) for i,q,p in active],d)
        _,z = forward(x,params)
        check(np.isfinite(z.max(axis=1)).all())
        queued = []
        for (i,q,p),a in zip(active,z.argmax(axis=1),strict=True):
            y = int(a)
            answers[i].append(y)
            rest = remove(q,y)
            if rest:
                queued.append((i,rest,y))
        active = queued
    return [tuple(y) for y in answers]


def train(bank,test,d,seed):
    known = {ask(s) for s in bank}
    queries = [ask(s) for s in test]
    start = process_time_ns()
    rng = np.random.default_rng(seed)
    params = init(rng,d)
    first = [np.zeros_like(v) for v in params]
    second = [np.zeros_like(v) for v in params]
    records = [step for s in bank for step in steps(s)]
    x = inputs([(q,p) for q,p,y in records],d)
    y = np.array([a for q,p,a in records])
    check((x[np.arange(len(y)),y]>0).all())
    num = 0
    results = {}
    clocks = {}
    elapsed = 0
    for epoch in range(1,max(PASSES)+1):
        idx = rng.permutation(len(x))
        for j in range(0,len(x),128):
            b = idx[j:j+128]
            grad = gradient(x[b],y[b],params)
            num += 1
            for k,g in enumerate(grad):
                first[k] = .9*first[k]+.1*g
                second[k] = .999*second[k]+.001*g*g
                m = first[k]/(1-.9**num)
                v = second[k]/(1-.999**num)
                params[k] -= .01*m/(np.sqrt(v)+1e-8)
        if epoch in PASSES:
            elapsed += process_time_ns()-start
            then = process_time_ns()
            pred = run(queries,d,params)
            clocks[str(epoch)] = [elapsed,process_time_ns()-then]
            results[str(epoch)] = score(test,pred,known)
            start = process_time_ns()
    return results,clocks
