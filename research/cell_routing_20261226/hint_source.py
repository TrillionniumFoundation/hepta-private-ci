"""Pinned HINT3 v2 inputs. Use the first two fields, never test comments as features."""
from collections import Counter
import csv
from hashlib import sha256
import io
from pathlib import Path
import sys

import numpy as np

from clinc_panel import normalized
from massive_encoder import load
from massive_panel import body,digest,require
from massive_second import encode
from wide_source import pin

REV="99965c892ea9a6801a87083d3861b0b04c91a4e7"
FILES={
    "curekart_test.csv":"47bf651cafa8b8f476ca4bea3052ee9a29c5bc6a4d841f2162f12ad16064f5a0",
    "curekart_train.csv":"99620b357d20801cbbebe2823d606d1afecd9414074d97a7386aaf2493f8911f",
    "powerplay11_test.csv":"a2d5d03202e8ca116444162560647d0a7633c622fa782c09fe5cb7e196d462a9",
    "powerplay11_train.csv":"16847d06e62244ef902fe62a61261e8daec61d14335e535fcddf1752a8c8449b",
    "sofmattress_test.csv":"9c4746f7cf445b5db276260e1c05b9e7b102fa2bca0ce1ace20f51df0ba53aae",
    "sofmattress_train.csv":"0addf4dc4b9df1e71509da5318d5a9f6e9a5d6eb98b9584d55cab3da7badf4b1"}
SIZES={"curekart":(599,991,28,532),"powerplay11":(471,983,57,674),
       "sofmattress":(328,397,21,144)}
OTHER="NO_NODES_DETECTED"


def contents(folder,domain,split):
    name=domain+"_"+split+".csv"
    raw=(folder/split/name).read_bytes()
    require(sha256(raw).hexdigest()==FILES[name],"release")
    header,*rows=csv.reader(io.StringIO(raw.decode("utf-8-sig"),newline=""),strict=True)
    require(header[:2]==["sentence","label"] and len(header)==2+int(name=="powerplay11_train.csv"),
            "columns")
    require(all(len(r)==len(header) and normalized(r[0]) and r[1] for r in rows),"rows")
    return [(r[0],r[1]) for r in rows]


def prepare(folder,domain):
    train=contents(folder,domain,"train")
    test=contents(folder,domain,"test")
    vocab=sorted(set(k for _,k in train))
    require(OTHER not in vocab and set(k for _,k in test)-set(vocab)=={OTHER},"unexpected action")
    require((len(train),len(test),len(vocab),sum(k==OTHER for _,k in test))==SIZES[domain],"size")
    known=[normalized(x) for x,_ in train]
    groups={s:i for i,s in enumerate(sorted(set(known)))}
    seen=Counter(normalized(x) for x,_ in test)
    keep=[normalized(x) not in groups and seen[normalized(x)]==1 for x,_ in test]
    inputs=dict(x=[x for x,k in train],p=[s.replace("_"," ").lower() for s in vocab],
                z=[x for x,k in test])
    arrays=dict(y=np.array([vocab.index(k) for x,k in train],np.int64),
                test=np.array([vocab.index(k) if k!=OTHER else -1 for x,k in test],np.int64),
                group=np.array([groups[x] for x in known],np.int64),keep=np.array(keep,bool))
    return inputs,arrays


def run(folder,model,out):
    out.mkdir()
    net,tok,versions=load(model)
    meta={}
    for domain in SIZES:
        texts,arrays=prepare(folder,domain)
        cert={"labels":{k:digest(v.tolist()) for k,v in arrays.items()},"features":{}}
        for k,words in texts.items():
            a,detail=encode(words,tok,net)
            require(a.shape==(len(words),384) and np.isfinite(a).all(),"features")
            arrays[k]=a
            cert["features"][k]=dict(text=digest(words),vectors=pin(a),pieces=detail[2],n=len(a))
            print(domain,k,len(a),detail[-1],flush=True)
        with (out/(domain+".npz")).open("xb") as f:
            np.savez(f,**arrays)
        meta[domain]=cert
    with (out/"hint_source.json").open("xb") as f:
        f.write(body(dict(data=meta,versions=versions,source=REV))+b"\n")


if __name__=="__main__":
    run(*map(Path,sys.argv[1:]))
