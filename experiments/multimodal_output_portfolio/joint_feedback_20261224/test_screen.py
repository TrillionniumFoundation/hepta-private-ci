"""Portable test harness for the supplied x86-64 paired kernel with synthetic rows."""
import ctypes as c
from pathlib import Path
import subprocess
import tempfile
import numpy as np
from saved import check


def test():
    src = Path(__file__).with_name("pair_screen.c")
    with tempfile.TemporaryDirectory() as tmp:
        so = str(Path(tmp)/"p.so")
        subprocess.run(["gcc","-std=c11","-O3","-fno-fast-math","-ffp-contract=off","-shared",
                        "-fPIC",str(src),"-lm","-o",so],check=True)
        lib = c.CDLL(so)
        f = lib.pair_screen
        f.argtypes = [c.c_void_p]*11
        f.restype = None
        gen = np.random.default_rng(77)
        exact,ambiguous = 0,0
        for i in range(164):
            w = gen.uniform(-.5,.5,(64,257,16)).astype("f")
            b = gen.uniform(-1.,1.,(64,257)).astype("f")
            h = gen.uniform(-1.,1.,16).astype("f")
            pair = np.ascontiguousarray(np.tanh(h+np.array([[-.02],[.02]],dtype="f")))
            if i==0:
                w.fill(0)
                b.fill(0)
            elif i==1:
                b[:,256] = -30
            else:
                b[:,256] = -30
                b[i%64,256] = 30
                if i>=100:
                    # For each possible EOS position, impose a margin greater than
                    # every roundoff bound at preceding positions.
                    b[np.arange(64),np.arange(64)] = 12
            old = w@h+b
            top = old.argmax(1).astype(np.int64)
            norm = np.linalg.norm(w.astype(float),axis=-1).max(1)*(1+1e-12)
            offset = np.abs(b.astype(float)).max(1)
            out = np.zeros((2,64),np.uint8)
            stats = np.zeros(4,np.uint32)
            n = np.zeros(2,np.int32)
            f(*(v.ctypes.data for v in (w,b,old,top,h,pair,norm,offset,out,stats,n)))
            for x,y,l in zip(pair,out,n):
                if l<0:
                    check(i<100,"missed clear-margin row")
                    ambiguous += 1
                    if i<2:
                        check(l==-1-i,"ambiguity and missing EOS")
                else:
                    check(i>=2,"early end")
                    labels = (w@x+b).argmax(1)
                    check(labels[l]==256 and (labels[:l]==y[:l]).all(),"paired logits")
                    exact+=1
        check(exact+ambiguous==328 and ambiguous>=4,"coverage")
        print(dict(exact=exact,fallback=ambiguous,inputs=328))


if __name__=="__main__":
    test()
