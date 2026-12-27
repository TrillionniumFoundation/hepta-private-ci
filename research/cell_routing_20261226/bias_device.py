"""Separate numerical implementation for attention projections with biases and no Q/K norm."""
import ctypes as ct
import sys

import numpy as np

from open_decoder import Engine,LAYOUT,Shape,array,body,distance,mock,reference,require,table

SHAPE = Shape(896,14,2,64,4864,24,False,1e-6,1000000)


def sizes(s):
    require(not s.qk,"no query/key normalization")
    for layer in range(s.layers):
        for i,heads in enumerate((s.heads,s.kv,s.kv),1):
            yield f"model.layers.{layer}.{LAYOUT[i]}.bias",(heads*s.width,)


class Biased(Engine):
    def __init__(self,lib,s,source):
        values = np.concatenate([array(source(k),size) for k,size in sizes(s)])
        self.delta = None
        super().__init__(lib,s,source)
        try:
            p,i = ct.c_void_p,ct.c_int
            c = self.c
            c.offsets.argtypes = [p,p,i]
            c.offsets.restype = p
            c.free_offsets.argtypes = [p]
            c.free_offsets.restype = None
            c.with_offsets.argtypes = [p,i,p,p,p]
            c.with_offsets.restype = i
            self.delta = c.offsets(self.obj,values.ctypes.data,values.size)
            require(self.delta,"projection parameters")
        except BaseException:
            self.close()
            raise

    def close(self):
        if self.delta:
            self.c.free_offsets(self.delta)
            self.delta = None
        super().close()

    def prefill(self,emb):
        require(self.obj and self.delta and 0<len(emb)<=512,"model")
        x = array(emb,(len(emb),self.shape.d))
        y = np.empty_like(x)
        r = table(self.shape,len(x))
        v = self.c.with_offsets(self.delta,len(x),x.ctypes.data,r.ctypes.data,y.ctypes.data)
        require(v==0 and np.isfinite(y).all(),f"biased prefill {v}")
        return y


def host(s,source,emb):
    """Compute all positions with double precision and a per-row causal mask."""
    n = len(emb)
    require(not s.qk and 0<n<=512,"host")
    x = np.asarray(emb,dtype=np.float64)
    phase = np.outer(np.arange(n),np.power(float(s.theta),-np.arange(0,s.width,2)/s.width))
    co = np.cos(phase)[:,None,:]
    si = np.sin(phase)[:,None,:]
    mask = np.triu(np.full((n,n),-np.inf),k=1)

    def rotate(v):
        a,b = np.split(v,2,axis=-1)
        return np.concatenate((a*co-b*si,b*co+a*si),axis=-1)

    def norm(v,w):
        return v/np.sqrt((v*v).mean(axis=1,keepdims=True)+s.eps)*w

    def broadcast(v):
        return v[:,np.arange(s.heads)//(s.heads//s.kv),:]

    for i in range(s.layers):
        def get(j,suffix="weight"):
            return source(f"model.layers.{i}.{LAYOUT[j]}.{suffix}").astype(np.float64)

        z = norm(x,get(0))
        q,k,v = [(z@get(j).T+get(j,"bias")).reshape(n,-1,s.width) for j in (1,2,3)]
        a = np.einsum("nhd,mhd->hnm",rotate(q),broadcast(rotate(k)))/np.sqrt(s.width)+mask
        probs = np.exp(a-a.max(axis=2,keepdims=True))
        probs /= probs.sum(axis=2,keepdims=True)
        mix = np.einsum("hnm,mhd->nhd",probs,broadcast(v)).reshape(n,-1)
        x = x+mix@get(4).T
        z = norm(x,get(5))
        gate = z@get(6).T
        mixing = gate/(1+np.exp(-np.clip(gate,-700,700)))
        x = x+(mixing*(z@get(7).T))@get(8).T
    return norm(x,source("model.norm.weight").astype(np.float64))


def suite(lib):
    rng = np.random.default_rng(807)
    cases = [(Shape(83,6,2,16,117,3,False,1e-5,1000000),(1,2,7,31,32,63,128,255,512)),
             (Shape(896,14,2,64,4864,1,False,1e-6,1000000),(1,4,23,91))]
    result = []
    for s,ns in cases:
        params = mock(s,rng)
        params.update({name:rng.uniform(-.35,.35,sz).astype(np.float32) for name,sz in sizes(s)})
        inputs = rng.standard_normal((max(ns),s.d)).astype(np.float32)
        record = []
        with Biased(lib,s,params.__getitem__) as engine:
            full = engine.prefill(inputs)
            for n in ns:
                x = inputs[:n]
                h = engine.prefill(x)
                truth = host(s,params.__getitem__,x)
                gaps = [distance(h,truth),distance(h,full[:n])]
                require(max(gaps)<.0002 and np.array_equal(h,engine.prefill(x)),"host and replay")
                record.append([n,*gaps])
            without = Engine.prefill(engine,inputs)
            effect = distance(full,without)
            require(effect>.01,"bias present")
        for name,_ in sizes(s):
            params[name].fill(0)
        with Biased(lib,s,params.__getitem__) as engine:
            h = engine.prefill(inputs)
            require(np.array_equal(h,without),"remove biases")
            check = distance(host(s,params.__getitem__,inputs[:7]),reference(s,params.__getitem__,inputs[:7]))
            require(check<1e-11,"CPU boundary")
        result.append(dict(width=s.d,checks=record,effect=effect,boundary=check))
    return result


if __name__=="__main__":
    print(body(suite(sys.argv[1])).decode())
