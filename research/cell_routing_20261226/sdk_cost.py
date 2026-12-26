"""Common-target batch fit, repeated-prefix fit, and sequential insert/retract checks."""
from hashlib import sha256
import random
import sys
from time import perf_counter_ns,process_time_ns

import numpy as np

from sdk_student import (SEEDS,body,demos,direct,iterative,need,points,setup,tasks,train)


def gradient_fit(x,y):
    # Half the sum of squared errors plus 2 ||W||². Exact gradient of the linear layer.
    w = np.zeros((x.shape[1],y.shape[1]))
    top = np.linalg.eigvalsh(x.T@x)[-1]+4
    for i in range(4096):
        g = x.T@(x@w-y)+4*w
        if np.max(np.abs(g))<=1e-10:
            return w,i,float(top)
        w -= g/top
    raise ValueError("gradient tolerance")


def edit(p,w,x,y,sign):
    need(sign in (-1,1),"membership")
    v = p@x
    den = 1+sign*(x@v)
    need(den>0.,"definiteness")
    gain = v*(sign/den)
    return p-np.outer(gain,v),w+np.outer(gain,y-x@w),den


def online(x,y):
    p = np.eye(x.shape[1])*.25
    w = np.zeros((x.shape[1],y.shape[1]))
    for i in range(len(x)):
        p,w,_ = edit(p,w,x[i],y[i],1)
    return w


def rebuild(x,y):
    w = None
    for i in range(1,len(x)+1):
        w = direct(x[:i],y[:i])
    return w


def cumulative(x,y):
    # Keep the same sufficient statistics and solve afresh after each accepted example.
    a = 4*np.eye(x.shape[1])
    b = np.zeros((x.shape[1],y.shape[1]))
    for r,z in zip(x,y):
        a += np.outer(r,r)
        b += np.outer(r,z)
        w = np.linalg.solve(a,b)
    return w


def verify(prefix):
    x,y = points(prefix,demos([0,1]))
    a,b = points(prefix,list(tasks("familiar"))+list(tasks("compose")))
    optimum = direct(x,y)
    g,count,top = gradient_fit(x,y)
    methods = [iterative(x,y),g,online(x,y),rebuild(x,y),cumulative(x,y)]
    need(all(np.max(np.abs(w-optimum))<=1e-9 for w in methods),"solutions")
    need(all(np.array_equal(a@w>=.5,b) for w in [optimum,*methods]),"same test")
    p = .25*np.eye(x.shape[1])
    w = np.zeros_like(optimum)
    active = set()
    phases = [list(range(80)),list(range(0,80,2)),list(range(1,80,2))]
    reverse = list(range(79,-1,-1))
    removes = list(range(80))
    random.Random(626).shuffle(removes)
    schedule = [(1,phases[0]),(-1,phases[1]),(-1,phases[2]),(1,reverse),(-1,removes)]
    small = 2.
    error = 0.
    history = sha256()
    steps,near,flips,qflips = 0,0,0,0
    for sign,ids in schedule:
        for i in ids:
            steps += 1
            need((i in active)==(sign==-1),"apply once")
            active.add(i) if sign==1 else active.remove(i)
            p,w,den = edit(p,w,x[i],y[i],sign)
            small = min(small,den)
            xr,yr = x[sorted(active)],y[sorted(active)]
            gold = direct(xr,yr)
            err = np.max(np.abs(w-gold))
            error = max(error,float(err))
            need(np.max(np.abs(p@(xr.T@xr+4*np.eye(x.shape[1]))-np.eye(x.shape[1])))<=1e-9,"inverse")
            need(err<1e-9,"head")
            d = np.abs(a@gold-.5)
            near += int(np.sum(d<=1e-10))
            flips += int(np.sum((a@w>=.5)!=(a@gold>=.5)))
            qflips += int(np.sum((np.rint(2**24*(a@w))>=2**23)!=(np.rint(2**24*(a@gold))>=2**23)))
            need(np.all((d<=1e-10)|((a@w>=.5)==(a@gold>=.5))),"stable decision")
            codes = np.where(d<=1e-10,2,a@gold>=.5)
            history.update(body([i,sign,codes.tolist()]))
        if not active:
            need(np.max(np.abs(w))<1e-9 and np.max(np.abs(p-.25*np.eye(len(p))))<1e-9,"empty")
    residual = x.T@(x@g-y)+4*g
    return dict(steps=steps,ties=near,flips=flips,q24_flips=qflips,digest=history.hexdigest(),error=error,denominator=float(small),
                gradient_steps=count,largest=top,gradient_error=float(np.linalg.norm(residual)),
                margin=float(np.min(np.abs(a@optimum-.5))))

def benchmark(prefix):
    x,y = points(prefix,demos([0,1]))
    calls = {
        "direct":lambda:direct(x,y),
        "cg":lambda:iterative(x,y),
        "gradient":lambda:gradient_fit(x,y),
        "rank1_80":lambda:online(x,y),
        "resolve_80":lambda:cumulative(x,y),
        "rebuild_80":lambda:rebuild(x,y),
        "logistic":lambda:train(x,y,False,SEEDS[0]),
        "relu":lambda:train(x,y,True,SEEDS[0])
    }
    raw = {k:[] for k in calls}
    state = random.Random(626)
    for fn in calls.values():
        fn()
    for trial in range(15):
        order = list(calls)
        state.shuffle(order)
        for name in order:
            rep = 32 if name=="direct" else (4 if name=="cg" else 1)
            fn = calls[name]
            start = perf_counter_ns()
            cpu = process_time_ns()
            for _ in range(rep):
                output = fn()
            cpu = process_time_ns()-cpu
            wall = perf_counter_ns()-start
            need(output is not None,"output")
            raw[name].append([cpu//rep,wall//rep])
    return raw


def summary(raw):
    return {k:[[s[0],s[7],s[-1]] for col in zip(*v) for s in [sorted(col)]] for k,v in raw.items()}


if __name__=="__main__":
    owner,prefix = setup(sys.argv[1])
    checks = verify(prefix)
    raw = benchmark(prefix)
    print(body(dict(checks=checks,ns=raw,range=summary(raw),numpy=np.__version__)).decode())
