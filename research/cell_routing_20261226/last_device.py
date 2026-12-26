"""CUDA instrumentation and a small direct check that the installed projection actually changed."""
import ctypes as ct
import sys
import numpy as np

from open_decoder import Engine,Shape,array,body,distance,mock,reference,require,table


def final_key(s):
    return f"model.layers.{s.layers-1}.mlp.down_proj.weight"


class Last(Engine):
    def __init__(self,library,shape,params):
        super().__init__(library,shape,params)
        p,i = ct.c_void_p,ct.c_int
        self.c.capture_last.argtypes = [p,i,p,p,p,p,p]
        self.c.capture_last.restype = i
        self.c.replace_last_down.argtypes = [p,i,i,p]
        self.c.replace_last_down.restype = i

    def capture(self,embedding):
        s,n = self.shape,len(embedding)
        require(self.obj and 0<n<=512,"capture")
        x = array(embedding,(n,s.d))
        t = table(s,n)
        a = np.empty_like(x)
        h = np.empty(s.ff,np.float32)
        r = np.empty(s.d,np.float32)
        err = self.c.capture_last(self.obj,n,*[b.ctypes.data for b in (x,t,a,h,r)])
        require(not err and all(np.isfinite(v).all() for v in (a,h,r)),"activation")
        return a,h,r

    def install(self,value):
        require(self.obj,"active")
        s = self.shape
        new = array(value,(s.d,s.ff))
        require(self.c.replace_last_down(self.obj,s.d,s.ff,new.ctypes.data)==0,"install")


def test(lib):
    rng = np.random.default_rng(661)
    cases = [(Shape(71,4,2,16,123,3,True,1e-6,1000000),(1,2,17,64,197,512)),
             (Shape(127,4,1,64,217,2,False,1e-5,100000),(1,3,64,179,512)),
             (Shape(1024,16,8,128,3072,1,True,1e-6,1000000),(1,7,101)),
             (Shape(960,15,5,64,2560,1,False,1e-5,100000),(1,17,103))]
    out = []
    for s,ns in cases:
        w = mock(s,rng)
        z = w[final_key(s)]
        modified = (z+rng.normal(0,.06/np.sqrt(s.ff),z.shape)).astype(np.float32)
        with Last(lib,s,w.__getitem__) as machine:
            for n in ns:
                u = rng.normal(0,.3,(n,s.d)).astype(np.float32)
                a,h,r = machine.capture(u)
                require(np.array_equal(a,machine.prefill(u)),"duplicate")
                machine.install(modified)
                b,k,t = machine.capture(u)
                require(np.array_equal(k,h) and np.array_equal(b,machine.prefill(u)),"same activation")
                cpu = reference(s,lambda key:modified if key==final_key(s) else w[key],u)
                expected = r.astype(np.float64)+(modified.astype(np.float64)-z)@h
                check = expected*w["model.norm.weight"]/np.sqrt(np.mean(expected**2)+s.eps)
                gaps = [distance(b,cpu),distance(t,expected),distance(b[-1],check)]
                require(max(gaps)<3e-5 and not np.array_equal(r,t),"physical down projection")
                machine.install(z)
                require(np.array_equal(machine.prefill(u),a),"restore")
                out.append([s.d,s.ff,n,*gaps])
            for bad in (z[:-1],z[:,:-1],z*np.nan):
                try:
                    machine.install(bad)
                except ValueError:
                    continue
                raise ValueError("invalid matrix accepted")
    return out


if __name__=="__main__":
    print(body(test(sys.argv[1])).decode())
