"""Score every eight-bit context without fetching any workflow or reading any run."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import sys
import tempfile
import time
from check_design import check

os.environ["OPENBLAS_NUM_THREADS"]="1"
os.environ["OMP_NUM_THREADS"]="1"
os.environ["MKL_NUM_THREADS"]="1"
sys.dont_write_bytecode=True
import numpy as np

HERE=Path(__file__).resolve().parent
BLEND=HERE.with_name("causal_risk_blend_20261229")
DESIGN="a9eedecd386533642539a349b93cbf1fb5c0fac6d49bc9add0b462ca632bbf36"
RELEASE="29a266de424cbe9aee465b47fb329a4e65d176c6bacbdad5d783f313c6fc26d2"
PREV="4ae8ed68ba8aeae977038e2a3e2f4bc3a0092dc44d37a0c6cb952f89804b9041"


def pin(b):
    return hashlib.sha256(b).hexdigest()


def require(x,label):
    if not x:
        raise ValueError(label)


def checked(path,expected):
    data=path.read_bytes()
    require(pin(data)==expected,str(path.name))
    return data


def output(name,payload,create):
    path=HERE/name
    data=(json.dumps(payload,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    if create:
        with path.open("xb") as f:
            f.write(data)
    require(data==path.read_bytes(),name)
    print(name,len(data),pin(data))


check()
checked(HERE/"DESIGN.sha256",DESIGN)
for row in checked(BLEND/"SHA256SUMS",PREV).decode().splitlines():
    h,rel=row.split("  ")
    checked(BLEND/rel,h)
sys.path.insert(0,str(BLEND))
from supplement import Stem,native,WIDTH,STEM
sources=json.loads(checked(STEM/"RELEASE.json",RELEASE))["files"]
for f in ("stem.py","native.py","q24_renewal.hepta"):
    checked(STEM/f,sources[f][1])


def binary():
    return ((np.arange(256,dtype="i4")[:,None]>>np.arange(7,-1,-1))&1).astype("i4")


def compute_one(size,events):
    folder=STEM/"results"/size
    weights=checked(folder/"weights.npz",sources["results/"+size+"/weights.npz"][1])
    stored=json.loads(checked(folder/"manifest.json",sources["results/"+size+"/manifest.json"][1]))
    t=time.monotonic()
    with tempfile.TemporaryDirectory(dir=HERE) as temp:
        model=Stem.load(folder/"weights.npz")
        require(model.preset==size and model.materialize()==stored,"physical model")
        engine=native.Native(temp)
        h,_=model.run(events,native=engine)
        y=np.ascontiguousarray(model.predict(h)[:,-1,2,0],dtype="<f4")
        require(y.shape==(256,) and np.isfinite(y).all(),"raw PRED")
        require(engine.report["pairs"]==events.shape[0]*events.shape[1]*model.d*model.layers,
                "state accounting")
        print(size,"seconds",round(time.monotonic()-t,3),"pairs",engine.report["pairs"],
              "PRED",pin(y.tobytes()),"range",float(y.min()),float(y.max()),flush=True)
        return dict(physical_sha256=stored["sha256"],count=stored["weights"],bytes=stored["bytes"],
                    tensors=len(stored["tensors"]),weights_sha256=pin(weights),
                    raw_pred_f32le=y.tobytes().hex(),raw_pred_sha256=pin(y.tobytes()),
                    clipped=int(((y<0)|(y>1)).sum()),native=engine.report)


def run():
    x=np.zeros((256,8,32),dtype="<f4")
    x[:,:,0]=2*binary()-1
    return dict(schema="HCSN-blind-physical-1",design=DESIGN,release=RELEASE,source=PREV,
                rows=256,history=8,input_sha256=pin(x.tobytes()),numpy=np.__version__,
                inference="one cold batch per width, discrete prefixes only",
                gpu=False,optimizer_steps=0,gradient_steps=0,workflow_records_read=0,
                models={k:compute_one(k,x) for k in WIDTH})


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--create",action="store_true")
    args=p.parse_args()
    output("BODY.json",run(),args.create)
