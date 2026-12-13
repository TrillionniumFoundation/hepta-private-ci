"""Archived V10 inputs. Separate routing features from truth and semantic transcripts."""
import sys, os
from pathlib import Path
for var in ["OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS"]:
    os.environ[var]="1"
SOURCE=Path(os.environ.get("CELL_R10",Path(__file__).resolve().parents[2]/"cell-r10"))
sys.path.insert(0,str(SOURCE/"capped"))
import generate as gen
import numpy as np
from collections import Counter,defaultdict
import hashlib,struct,csv,json
from itertools import product
from retrieval import training_scores

FILES={"plain1":"retention/answers.txt","plain2":"second/second.txt",
       "r1":"augmented/r1.txt","r2":"augmented/r2.txt",
       "active1":"augmented/active1.txt","active2":"augmented/active2.txt"}
OLD=list(FILES)[:4]
ACTIVE=list(FILES)[4:]

def inputs(repo):
    names,texts,z,caps,lift,plans=gen.create(repo)
    train=gen.project(repo)[2]
    rank,_,wb=zip(*struct.iter_unpack(">HBB",(SOURCE/"retention/incumbent.bin").read_bytes()))
    w=[names[i] for i in wb]
    a,p=plans["original"]
    union=p|lift
    scores=training_scores(texts,train,union,z,w)
    return names,texts,z,w,rank,caps,lift,plans,scores

def answers(names,plans):
    ret={}
    for tag,file in FILES.items():
        index=sorted(plans["uncapped" if tag in ACTIVE else "original"][1])
        keep=set()
        for line in (SOURCE/file).read_text().splitlines():
            if not line.strip():
                continue
            n,reason=line.split()
            assert 1<=int(n)<=len(index) and reason in names
            i=index[int(n)-1]
            assert i not in keep
            keep.add(i)
        ret[tag]=keep
    return ret

def truth(repo,texts):
    data=gen.corpus(repo,"data_full")
    lookup={gen.norm(t):y for split in ("test","oos_test") for t,y in data[split]}
    return [lookup[t]for t in texts]
