"""Exploratory model selection with full refits in blockwise circular-shift controls."""
import ctypes as ct
import json
import numpy as np
from pathlib import Path
import subprocess,sys,tempfile
import benchmark as b

def build():
    with tempfile.TemporaryDirectory() as temp:
        so=Path(temp)/"shift.so"
        subprocess.run(["g++","-std=c++17","-fPIC","-shared","-O3",str(b.HERE/"shift.cc"),"-o",str(so)],check=True)
        f=ct.CDLL(str(so)).refit
        i32=np.ctypeslib.ndpointer(np.int32,flags=("ALIGNED","C_CONTIGUOUS"))
        f.argtypes=[np.ctypeslib.ndpointer(np.uint8,flags=("ALIGNED","C_CONTIGUOUS")),
                    ct.c_int,i32,ct.c_int,i32,ct.c_int,i32]
        f.restype=None
        return f

def reduce(fits,names):
    a=np.stack(fits)
    best=np.argmax(a[:,:,:,0]/a[:,:,:,1],0)
    rows=a[best,np.arange(best.shape[0])[:,None],np.arange(5)]
    count=rows[:,:,2:4].sum(1)
    f1=2*count[:,0]/count[:,1]
    return dict(n=len(f1)-1,s=float(f1[0]),hits=int(count[0,0]),pred=int(count[0,1]-19),
                shifted_quantiles=np.quantile(f1[1:],[.025,.5,.975]).tolist(),
                p=float(np.mean(f1>=f1[0])),folds=[names[j] for j in best[0]],
                rows=rows[0,:,4].tolist())

def main(folder=None):
    f=b.build()
    refit=build()
    rng=np.random.default_rng(1983)
    offset=rng.integers(0,2000,(1024,5),dtype=np.int32)
    offset[0]=0
    x,y=b.data(folder)
    audit={}
    agg=[]
    for name in ("results","soft"):
        meta=json.loads((b.HERE/(name+".json")).read_text())
        files=[]
        keys=[]
        for tag,r in meta.items():
            model,*rest=tag.split("_")
            if name=="soft":
                kind="_".join(rest[:-2])
                reset=tuple(map(float,rest[-2:]))
            else:
                kind="_".join(rest)
                reset=None
            e,p=b.simulate(f,x,model,kind,reset)
            out=np.zeros((len(offset),5,5),np.int32)
            refit(e,len(p),np.ascontiguousarray(y,np.int32),len(y),offset,len(offset),out)
            assert out[0,:,4].tolist()==r["selected"]
            audit[tag]=reduce([out],[tag])
            assert abs(audit[tag]["s"]-r["tolerance_ms"]["4"]["F1"])<1e-13
            if kind=="hx":
                files.append(out)
                keys.append(tag)
                agg.append((out,tag))
        audit[name+"_joint"]=reduce(files,keys)
    audit["all_hx"]=reduce(*zip(*agg))
    return audit
if __name__=="__main__":
    print(json.dumps(main(*sys.argv[1:]),separators=(",",":")))
