import csv
import hashlib
import json
from fractions import Fraction as Q
from pathlib import Path

import numpy as np

BASE=Path("/home/qian-qi/HeptaRuntimeTasks/ndu-portfolio-audit-20261208-456586")
OLD=BASE/"encoder-information-audit-v1"
AUDIO=BASE/"public-audio-residual-metric-v1"
DATA=Path("/home/qian-qi/HeptaRuntimeTasks/ndu-output-portfolio-456586c72ec9/proper-learning-kaggle-qualification-readback-v1/retained/original-data/qualification")
OUT=BASE/"conditional-joint-template-delivery-v1"
D=1<<48
KDEN=3<<192
HS=[1/32,1/16,1/8,1/4,1/2,1.,2.,float("inf")]
HNAME=["1/32","1/16","1/8","1/4","1/2","1","2","infinity"]
ARMS=["fit_prior","initial_32","initial_40","final_32","final_40"]
def chk(x,msg):
    if not x:raise ValueError(msg)
def read(p):return json.loads(p.read_bytes())
def write(p,obj):
    with p.open("x") as f:json.dump(obj,f,sort_keys=True,separators=(",",":"),allow_nan=False);f.write("\n")
def sha(p):
    h=hashlib.sha256()
    with p.open("rb") as f:
        while block:=f.read(1<<20):h.update(block)
    return h.hexdigest()
def uniform(n,tags):
    chk(0<n<1<<256,"Invalid integer domain")
    for j in range(256):
        msg=json.dumps(["hepta-joint-template-delivery-v1",*tags,j],separators=(",",":"),ensure_ascii=True).encode()
        a=int.from_bytes(hashlib.sha256(msg).digest(),"big")
        if a<((1<<256)//n)*n:return a%n
    raise ArithmeticError("Hash rejection exhausted")
def cat(weights,u):
    for k,x in enumerate(weights):
        u-=int(x)
        if u<0:return k
    raise ValueError("Draw beyond mass")
def dyadic(values):
    a=np.asarray(values,dtype=np.float64);chk(a.shape==(64,) and np.isfinite(a).all() and (a>=0).all(),"Invalid template masses")
    rat=[float(x).as_integer_ratio() for x in a];den=max(t[1] for t in rat)
    nums=[x*(den//w) for x,w in rat];z=sum(nums);chk(z>0,"No template support")
    q,r=zip(*(divmod(v*D,z) for v in nums));q=list(q)
    for k in sorted(range(64),key=lambda k:(-r[k],k))[:D-sum(q)]:q[k]+=1
    chk(sum(q)==D and all((n>0 or q[k]==0) for k,n in enumerate(nums)),"Illegal quantization")
    return np.asarray(q,dtype=np.int64)
def inputs_manifest(path):
    return {str(x.relative_to(path)):{"sha256":sha(x),"bytes":x.stat().st_size} for x in sorted(path.rglob("*")) if x.is_file() and x.name!="INPUT_MANIFEST.json"}
