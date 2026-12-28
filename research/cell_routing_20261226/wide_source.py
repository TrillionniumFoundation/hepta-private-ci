"""Full-dimensional frozen E5 inputs. No test labels or test representations in fitting."""
from collections import defaultdict
import csv
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from clinc_panel import TRAIN,VALID,extract
from massive_capture import PANEL,TEXT
from massive_data import FRONT,N
from massive_encoder import VERSION,load
from massive_panel import body,digest,read,require,views
from massive_second import encode
from paired_extension import project_a,project_b

REV="57ec275d8078af65b7731c2a98be812d844a6d6b"
BANK={"categories.json":"53261da888122daf2d120d925458631d9619e15d82e56052e7a42e535ce32b63","test.csv":"d12d6e3bc4c3103966ae786dc435913c0c563dfa328f5a3646d0e62cfeeb474d","train.csv":"b06e26ac675513959a63135f11b94ea7786ed02da65db93a5650d8838cbc664b"}


def raw(folder,file):
    data=(folder/file).read_bytes()
    require(sha256(data).hexdigest()==BANK[file],"banking source")
    return data.decode("utf-8")


def banking(folder,split):
    categories=json.loads(raw(folder,"categories.json"))
    require(split in ("train","test") and len(set(categories))==len(categories)==77,"bank labels")
    header,*rows=csv.reader(raw(folder,split+".csv").splitlines(keepends=True),strict=True)
    require(header==["text","category"] and len(rows)==(10003 if split=="train" else 3080)
            and len({s for s,_ in rows if s.strip()})==len(rows),"banking rows")
    return categories,[(s,categories.index(label)) for s,label in rows]


def fewshot(folder):
    categories,rows=banking(folder,"train")
    buckets=defaultdict(list)
    for i,(_,k) in enumerate(rows):
        buckets[k].append(i)
    key=lambda i:sha256(f"bank-528c-shot/{i}".encode()).digest()
    require(min(map(len,buckets.values()))>=10,"quota")
    ids=sorted([i for k in range(77) for i in sorted(buckets[k],key=key)[:10]],key=key)
    require(len(ids)==len(set(ids))==770,"shot")
    return categories,[rows[i][0] for i in ids],[rows[i][1] for i in ids],ids


def text(a,b,c):
    meta,words=views(read(a))
    require(sha256(body(meta)+b"\n").hexdigest()==PANEL and
            sha256(body(words)+b"\n").hexdigest()==TEXT,"MASSIVE")
    info,labels,_=extract(b)
    bank,train,y,ids=fewshot(c)
    yield "a",words[:N],meta["actions"],words[N:FRONT],None,None
    yield "b",labels[:TRAIN],info["actions"],labels[TRAIN:TRAIN+VALID],None,None
    yield "c",train,bank,[],y,ids


def pin(array):
    return sha256(array.astype("<f8").tobytes()).hexdigest()


def run(a,b,c,model,out):
    from massive_data import ROOT
    out.mkdir()
    net,tok,versions=load(model)
    report=dict(revision=VERSION,versions=versions,bank=REV,tasks={})
    for task,training,labels,dev,y,ids in text(a,b,c):
        terms=[s.replace("_"," ") for s in labels]
        rows={}
        features={}
        for name,corpus in (("x",training),("terms",terms),("dev",dev)):
            if not corpus:
                continue
            z,detail=encode(corpus,tok,net)
            require(z.shape==(len(corpus),384) and np.max(abs(np.linalg.norm(z,axis=1)-1))<1e-5,"E5")
            rows[name]=dict(text=digest(corpus),tokens=detail[1],pieces=detail[2],count=len(corpus),values=pin(z))
            features[name]=z
            print(task,name,detail[-1],flush=True)
        if task=="a":
            project_a(list(features.values()))
        if task=="b":
            project_b(list(features.values()),ROOT)
        if task=="c":
            features["y"]=np.array(y,dtype=np.int64)
            rows["y"]=dict(selected=digest(ids),labels=digest(y))
        with (out/(task+".npz")).open("xb") as f:
            np.savez(f,**features)
        report["tasks"][task]=rows
    with (out/"wide_source.json").open("xb") as f:
        f.write(body(report)+b"\n")


if __name__=="__main__":
    run(*map(Path,sys.argv[1:]))
