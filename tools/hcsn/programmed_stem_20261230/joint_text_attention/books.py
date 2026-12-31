from pathlib import Path
import sys,json,hashlib,time
D=Path(__file__).resolve().parent
E=D.parent
W=E.parent/"work"
sys.path[:0]=[str(D),str(W/"np"),str(E/"joint_books"),str(E/"joint_story")]

import re
def sha(x):return hashlib.sha256(x).hexdigest()
def require(ok,msg="invariant"):
    if not ok:raise ValueError(msg)

for line in (D/"DEP.sha256").read_text().splitlines():
    pin,p=line.split()
    require(sha((E/p).read_bytes())==pin,p)

import numpy as np
import control,smooth
from sparse_read import Summary,restore
from radix import direct
from arithmetic import step
IDS=("12","1342","84","2009","1661","2701")
REF=json.loads((E/"joint_books/RESULTS.json").read_bytes())
FIT=json.loads((E/"joint_story/RESULTS.json").read_bytes())["edits"]
META=json.loads((E/"joint_books/BOOKS.json").read_bytes())
def block(name):
    require(name in IDS)
    window=REF["books"][name]["window"]
    label=re.compile(rb'(?i)^\*\*\* START OF (?:THE|THIS) PROJECT GUTENBERG EBOOK [^\n]*\*\*\* *\r?\n')
    file=W/"books31"/(name+".txt")
    require(file.stat().st_size==META[name]["size"])
    # No full text load or body-end scan. Stop at the metadata marker,
    # seek directly to the locked middle segment and hash only that part.
    with file.open("rb",buffering=0) as f:
        while f.tell()<32768:
            raw=f.readline(4096)
            require(bool(raw) and raw.endswith(b"\n"),"metadata marker")
            if label.match(raw.removeprefix(b"\xef\xbb\xbf")):break
        else:raise ValueError("missing marker")
        pos=window["offset"]
        require(pos==(META[name]["bytes"]-32769)//2)
        f.seek(pos,1)
        b=f.read(32769)
    require(len(b)==32769 and sha(b)==window["source"],"middle")
    a=np.frombuffer(b,"u1")
    x=a[:-1].reshape(512,64)
    y=a[1:].astype("i8")
    return x,y,np.tile(np.arange(1,65),len(x))

def physical():
    ref=REF["control"]
    parent=W/"story31"/(ref["parent"]+".f32")
    _,matrix,c,receipt=control.read(parent)
    require(receipt["matrix"]==ref["matrix"])
    require(receipt["words"]==ref["words"])
    require(matrix.tobytes()==(W/"books31"/(ref["matrix"]+".f32")).read_bytes())
    return c,receipt
def heads(c):
    source=W/"story31"/"fit02"
    banks={}
    for seed,info in FIT.items():
        blocks=restore((source/(seed+".col")).read_bytes(),info["file"])
        bank=smooth.produce(blocks,c)
        banks[seed]={k:bank[k] for k in ("kn4","kn8")}
        for k in banks[seed]:
            require(banks[seed][k].measure==REF["head"][seed][k])
    return banks
def predict(keys,y,n,model):
    stats=Summary()
    for lo in range(0,len(y),1024):
        s=slice(lo,lo+1024)
        prob,_=model.conditional(keys[:,s],n[s])
        stats.add(prob,y[s])
    return stats.finish()
