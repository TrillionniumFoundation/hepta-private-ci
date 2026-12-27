"""Fixed-metric extrapolation with actual local residual and update serialization."""
import numpy as np
from scipy.linalg import cho_factor,cho_solve
from time import perf_counter_ns as now
from .archive import need
from .majorize import eval_rows
from .model import readout


def packet(a,short):
    body = (a[:,:-1] if short else a).astype("<f8",copy=False).tobytes()
    table = np.frombuffer(body,dtype="<f8").reshape(len(a),-1)
    if short:
        table = np.column_stack([table,-table.sum(axis=1)])
    return table,len(body)


def step(source,w,short):
    grad = w.copy()
    grad[-1] = 0
    loss = .5*np.sum(w[:-1]**2)
    size = 0
    for x,y in source:
        ce,e = eval_rows(x@w,y)
        raw,n = packet(x.T@e,short)
        grad += raw
        loss += ce
        size += n
    return float(loss),grad,size


def accelerated(x,y,group,short=False,steps=64):
    t = now()
    k = int(y.max())+1
    g = np.zeros((x.shape[1],x.shape[1]))
    c = np.zeros((len(g),k))
    source = []
    for i in np.unique(group):
        idx = group==i
        a = x[idx].astype(np.float64)
        b = y[idx]
        source.append((a,b))
        g += a.T@a
        c += a.T@np.eye(k)[b]
    reg = np.eye(len(g))
    reg[-1,-1] = 0
    ch = cho_factor(.5*g+reg)
    cur = readout(g,c)
    # Common intercept shifts cancel in softmax. Start from the full ridge.
    # All subsequent parameter deltas sum to zero in exact arithmetic.
    cur,size = packet(cur,False)
    init = size*len(source)
    old = cur
    rows = {}
    models = {}
    times = {}
    checks = 0
    cumulative_bytes = 0
    for j in range(steps):
        beta = max(0,j-1)/(j+2)
        z = cur+beta*(cur-old)
        before,grad,up = step(source,z,short)
        delta,body = packet(cho_solve(ch,grad),short)
        new = z-delta
        cumulative_bytes += up+len(source)*body
        old,cur = cur,new
        stop = now()
        # Re-evaluate the accepted point solely for diagnostics.
        val = .5*np.sum(cur[:-1]**2)
        for a,b in source:
            val += eval_rows(a@cur,b)[0]
        bound = .5*float(np.sum(grad*delta))
        need(np.isfinite(val) and before-val>=bound-1e-6,"failed majorization")
        rows[j+1] = [before,float(val),bound,cumulative_bytes]
        if j+1 in (1,4,8,16,32,64,steps):
            models[j+1] = cur.copy()
        after = now()
        checks += after-stop
        times[j+1] = [stop-t-checks+(after-stop),after-t]
    return models,dict(initial=init,updates=rows,gram=len(source)*8*(len(g)*(len(g)+1)//2+c.size)),times
