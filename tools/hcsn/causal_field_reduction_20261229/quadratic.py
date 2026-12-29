"""Second-order local response projected by the balanced input/output directions."""
from pathlib import Path
import argparse
import json
import math
import sys
import time
import numpy as np

from realization import HERE, HORIZON, PINS, PRIMARY, check, digest, load, coefficients
from reduced import inputs, read, bound
from experiment import metrics, time_call
from stem import law

R = 16
H = HORIZON//2
STEP = 2.**-12


def projections(model,G):
    """Compute columns of the right and left bases without materializing R_48 or O_48."""
    M = np.block([[G[1+i+j] for j in range(H)] for i in range(H)])
    u,s,v = np.linalg.svd(M,full_matrices=False)
    z = np.sqrt(s[:R])[:,None]
    past = (v[:R]/z).reshape(R,H,32)[:,::-1]
    future = (u[:,:R].T/z).reshape(R,H,28)[:,::-1]
    d,L = model.d,model.layers
    V = np.empty((L,2,R,d))
    W = np.empty_like(V)
    x = past@model.input.astype("d").T
    for l in range(L):
        db,g,da,kb,ka,out,_ = coefficients(model,l)
        raw = (x.reshape(-1,d)@model.matrix(l,0).astype("d").T).reshape(x.shape)
        a,b = np.zeros((2,R,d))
        for t in range(H):
            b,a = db*b+g*a+kb*raw[:,t],da*a+ka*raw[:,t]
            raw[:,t] = out*b
        V[l] = b,a
        x += (raw.reshape(-1,d)@model.matrix(l,3).astype("d").T).reshape(x.shape)
    del x,raw
    y = future@model.head[:,:-1].astype("d")
    for l in reversed(range(L)):
        db,g,da,kb,ka,out,_ = coefficients(model,l)
        raw = (y.reshape(-1,d)@model.matrix(l,3).astype("d")).reshape(y.shape)
        a,b = np.zeros((2,R,d))
        for t in range(H):
            v = b+out*raw[:,t]
            raw[:,t] = kb*v+ka*a
            b,a = db*v,g*v+da*a
        W[l] = b,a
        y += (raw.reshape(-1,d)@model.matrix(l,0).astype("d")).reshape(y.shape)
    gram = sum(W[l,k]@V[l,k].T for l in range(L) for k in (0,1))
    gap = float(abs(gram-np.eye(R)).max())
    check(gap<1e-9,"balanced basis")
    return V,W,gap


def second(m,l,h):
    """Mixed and pure second-order terms of a single continuous state update."""
    clock = m.bias(l,1).astype("d")
    b,g,x,a,y = law(np.zeros_like(clock),clock)
    a0 = y/(1-a)
    b0 = (x+g*a0)/(1-b)
    def sample(u,v):
        z = np.full_like(clock,u)
        db,r,rb,da,ra = law(z,clock+v)
        return np.stack((db,r,da,db*b0+r*a0+rb,da*a0+ra))
    pp,pn,np_,nn = [sample(j*h,k*h)[3:] for j,k in ((1,1),(1,-1),(-1,1),(-1,-1))]
    xp,xn = sample(h,0),sample(-h,0)
    vd = (xp[:3]-xn[:3])/(2*h)
    vt = (sample(0,h)[:3]-sample(0,-h)[:3])/(2*h)
    pure = (xp[3:]+xn[3:]-2*sample(0,0)[3:])/(2*h*h)
    cross = (pp-pn-np_+nn)/(4*h*h)
    return vd,vt,pure,cross


def compile_field(m,G,w):
    V,W,gap = projections(m,G)
    L,d = m.layers,m.d
    depth = R+28
    terms = R+32
    adj = np.zeros((L,3,depth,d))
    h = np.zeros((depth,d))
    h[R:] = m.head[:,:-1]
    for l in reversed(range(L)):
        _,_,_,kb,ka,out,_ = coefficients(m,l)
        mix = (h@m.matrix(l,3).astype("d"))*out
        adj[l,2] = mix
        adj[l,0] = mix
        adj[l,0,:R] += W[l,0]
        adj[l,1,:R] = W[l,1]
        h += (adj[l,0]*kb+adj[l,1]*ka)@m.matrix(l,0).astype("d")
    U = np.zeros((terms,d))
    U[R:] = m.input.T
    quadratic = np.zeros((depth,terms,terms))
    output = np.zeros((terms,R))
    derivative_error = 0.
    def term(gate,x,y):
        # For each output, sum over channels its coefficient times x_i outer y_i.
        return ((gate[:,None,:]*x[None,:,:]).reshape(-1,d)@y.T).reshape(depth,terms,terms)
    for l in range(L):
        db,g,da,kb,ka,out,_ = coefficients(m,l)
        drive,clock,gate = [U@m.matrix(l,j).astype("d").T for j in range(3)]
        b,a = np.zeros((2,terms,d))
        b[:R],a[:R] = V[l]
        b1,a1 = db*b+g*a+kb*drive,da*a+ka*drive
        output += b1@W[l,0].T+a1@W[l,1].T
        vd,vt,pure,cross = second(m,l,STEP)
        half = second(m,l,STEP*.5)
        derivative_error = max(derivative_error,*(float(abs(x-y).max()) for x,y in
                                    zip((vd,vt,pure,cross),half,strict=True)))
        sb,sa,sm = adj[l]
        # db is independent of drive. A pure clock perturbation at rest has zero effect.
        quadratic += term(sb,clock,b*vt[0]+a*vt[1]+drive*cross[0])
        quadratic += term(sb,drive,a*vd[1]+drive*pure[0])
        quadratic += term(sa,clock,a*vt[2]+drive*cross[1])
        quadratic += term(sa,drive,a*vd[2]+drive*pure[1])
        sigma = 1/(1+np.exp(-m.bias(l,2).astype("d")))
        quadratic += term(sm,gate,(1-sigma)*b1)
        U += (b1*out)@m.matrix(l,3).astype("d").T
    j = np.column_stack((output,U@m.head[:,:-1].astype("d").T))
    expected = np.block([[w["A"],w["B"]],[w["C"],w["D"]]]).T
    drift = float(abs(j-expected).max())
    check(drift<1e-9 and derivative_error<1e-5,"projected linearization")
    sym = (quadratic+quadratic.transpose(0,2,1))*.5
    return sym,dict(left_right_gap=gap,first_order_gap=drift,
                    max_derivative_change_half_step=derivative_error)


def predict(w,H2,x):
    n,T,_ = x.shape
    a,b = np.zeros((2,n,R))
    out = np.empty((n,T,28))
    matrix = H2.reshape((R+28,-1))
    for i in range(T):
        u = x[:,i]
        z = np.column_stack((a,u))
        q = (z[:,:,None]*z[:,None,:]).reshape(n,-1)@matrix.T
        out[:,i] = (a+b)@w["C"].T+u@w["D"].T+w["bias"]+q[:,R:]
        a,b = a@w["A"].T+u@w["B"].T,b@w["A"].T+q[:,:R]
    return out


def run(folder):
    receipts = json.loads((HERE/"WEIGHTS.json").read_bytes())
    physical = json.loads((HERE/"SYNTHETIC.json").read_bytes())["records"]
    times,rows = {},[]
    for src,cap in zip(receipts,physical,strict=True):
        name = src["size"]
        m = load(name)
        G,s,planes = read(folder,src)
        w = planes[R]
        start = time.process_time()
        H2,stats = compile_field(m,G,w)
        build = time.process_time()-start
        with (folder/(name+"-second.npy")).open("xb") as f:
            np.save(f,H2,allow_pickle=False)
        # Read observed responses only after all weights for this size are fixed.
        x = inputs(m,bound(G,planes[PRIMARY])[1])
        raw = np.load(folder/(name+"-synthetic.npy"),allow_pickle=False)
        check(digest(raw)==cap["outputs"] and digest(x)==cap["inputs"],"identity")
        y = raw.astype("d").reshape(len(x),HORIZON,28)
        out = predict(w,H2,x)
        times[name] = dict(build=build,predict=time_call(lambda:predict(w,H2,x)))
        row = dict(size=name,tensor_sha256=digest(H2),tensor_bytes=H2.nbytes,
                   diagnostics=stats,physical=metrics(out,y))
        rows.append(row)
        print(name,row["physical"]["peak"],row["physical"]["rmse"],file=sys.stderr,flush=True)
    (folder/"quadratic_times.json").write_text(json.dumps(times,indent=2))
    return dict(order=R,states=2*R,step=STEP,records=rows)


if __name__=="__main__":
    a = argparse.ArgumentParser()
    a.add_argument("folder",type=Path)
    print(json.dumps(run(a.parse_args().folder),indent=2,sort_keys=True,allow_nan=False))
