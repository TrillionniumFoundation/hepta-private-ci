"""Analytically programmed recurrent encoder. All drivers are in [-1,1]."""
from pathlib import Path
import hashlib
import re
import struct
import numpy as np
from hia_theta import ThetaMemory

# Port of direct_stem_20261227/upstream/model.py channels and affine coefficients.
# Coordinate order is (boundary, ready), gamma=3/4. Input is constant per event.
def advance(x, b, a, dt):
    if not np.isfinite(dt) or dt < 0 or dt > 1e6:
        raise ValueError("duration out of profile")
    z = 0.825 - x
    y = np.maximum(z, 0.)
    r = np.exp(-y)
    d = -np.expm1(-y)
    call = d*d*((469/2474)*(2+r)+(2944/11133)*(3+2*r+r*r))
    call += (640/3711)*(y*r**4-d)
    put = (1+3*y)*np.exp(-3*y)
    hit = np.where(z>=0, (.625+.5*y)*r*r, 1-.375*np.exp(2*np.minimum(z, 0)))
    lam = .5 + hit
    eq = .5/lam
    steady = (3*np.clip(call,0,1)+9*put+4*eq*hit)/16
    w = abs(lam-.75)*dt
    h = np.divide(-np.expm1(-w),w,out=np.ones_like(w),where=w!=0)
    g = (.75*.25)*hit*dt*np.exp(-np.minimum(lam,.75)*dt)*h
    b1 = b + (-np.expm1(-.75*dt))*(steady-b) + g*(a-eq)
    a1 = a + (-np.expm1(-lam*dt))*(eq-a)
    return b1, a1


def recurrent(drives, backend="f64", dt=2., use_theta=True):
    """[batch,time,channels] -> [batch,time,3*channels]. No labels or batch statistics."""
    drives = np.asarray(drives, dtype=float)
    if drives.ndim!=3 or not drives.size or not np.isfinite(drives).all() or abs(drives).max()>1:
        raise ValueError("expected finite normalized event sequences")
    b = np.full_like(drives[:,0], .375)
    a = np.ones_like(b)
    theta = ThetaMemory(backend=backend)
    traces = []
    for x in drives.transpose(1,0,2):
        b, a = advance(x,b,a,dt)
        if (b<0).any() or (b>1).any() or (a<0).any() or (a>1).any():
            raise ArithmeticError("state invariant violated")
        features = [4*(b-.375), 2*(.75-a)]
        if use_theta:
            features.append(3*(theta.step(b,dt)-.375))
        traces.append(np.concatenate(features,axis=1))
    return np.stack(traces,axis=1), theta.native_calls


def q24_digest(domain, vector):
    x = np.asarray(vector)
    if x.dtype.kind!='i' or x.ndim!=1 or not 1<=len(x)<=4096 or np.any(x<-(8<<24)) or np.any(x>8<<24):
        raise ValueError("invalid signed Q24 vector")
    return hashlib.sha256(domain.encode("ascii")+struct.pack(">Q",len(x))+x.astype(">i8").tobytes()).hexdigest()


def envelope(raw, encoder_digest, generation, request_id):
    """Produce the compact vector and shared-encoder digest inputs, without a runtime receipt."""
    if type(raw)!=bytes or len(raw)!=16 or max(raw)>100:
        raise ValueError("expected exactly 8 coordinate pairs in 0..100")
    if type(generation)!=int or not 1<=generation<2**64:
        raise ValueError("invalid generation")
    if type(request_id)!=str or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,128}",request_id):
        raise ValueError("invalid request")
    if (type(encoder_digest)!=str or encoder_digest=="0"*64
            or not re.fullmatch(r"[0-9a-f]{64}",encoder_digest)):
        raise ValueError("invalid encoder digest")
    xy = np.frombuffer(raw, "u1").astype(float).reshape(1,8,2)/50-1
    inp = np.rint(xy.ravel()*(1<<24)).astype(np.int64)
    h = encode((inp/(1<<24)).reshape(1,8,2), "full")[0]
    out = np.rint(h.ravel()*(1<<24)).astype(np.int64)
    return dict(request_id=request_id,generation=generation,encoder_digest=encoder_digest,
                input_features_q24=inp.tolist(),feature_vector_q24=out.tolist(),
                input_digest=q24_digest("hepta.neuron.shared-encoder.input.q24.v1",inp),
                feature_digest=q24_digest("hepta.neuron.shared-encoder.feature.q24.v1",out),
                neuron_input_digest=q24_digest("hepta.neuron.input-features.q24.v1",out))


def token_drives(xy):
    # Coordinates, velocities and diagonal projections, all authored weights.
    x = np.asarray(xy, dtype=float)
    if x.ndim!=3 or x.shape[1:]!=(8,2) or not np.isfinite(x).all() or abs(x).max()>1:
        raise ValueError("expected 8 normalized pen coordinates")
    v = .5*np.diff(x,axis=1,prepend=x[:,:1])
    return np.concatenate([x,v,x@np.array([[.5,.5],[.5,-.5]])],axis=2)


def attention(x):
    """One fixed-weight pre-normalized attention block, a small control only."""
    t = np.arange(x.shape[1])
    phase = 2*np.pi*t/len(t)
    pos = np.stack([np.cos(phase),np.sin(phase)],axis=1)
    h = np.concatenate([x,np.broadcast_to(pos, x.shape[:2]+(2,))],axis=2)
    def rms(v):
        return v/np.sqrt((v*v).mean(-1,keepdims=True)+1e-6)
    u = rms(h)
    scores = (u@u.swapaxes(-1,-2))/np.sqrt(h.shape[-1])
    p = np.exp(scores-scores.max(-1,keepdims=True))
    h = h + (p/p.sum(-1,keepdims=True))@u
    # FFN with fixed paired ReLU weights and a residual connection.
    u = rms(h)
    h += .5*(np.maximum(u,0)-np.maximum(-u,0))
    return h


def encode(xy,arm="full",backend="f64"):
    x = token_drives(xy)
    if arm=="raw":
        h = x
    elif arm=="attention":
        h = attention(x)
    elif arm=="no_memory":
        h = recurrent(x,backend,use_theta=False)[0]
    elif arm=="reset":
        h = recurrent(x.reshape(-1,1,x.shape[-1]),backend)[0].reshape(len(x),8,-1)
    elif arm=="terminal":
        h = recurrent(x,backend)[0][:,-1]
    elif arm=="full":
        h = recurrent(x,backend)[0]
    else:
        raise ValueError("unknown arm")
    return h.reshape(len(x),-1)


def fingerprint(*arrays):
    digest = hashlib.sha256()
    for a in arrays:
        a = np.ascontiguousarray(a)
        digest.update(str((a.shape,a.dtype.str)).encode()+a.tobytes())
    return digest.hexdigest()
