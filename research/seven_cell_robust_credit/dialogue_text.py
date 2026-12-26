"""Fixed sparse readouts. No executable checkpoint format or service calls."""
from collections import Counter
from functools import lru_cache
import json
import math
from pathlib import Path
import re
import sys

import numpy as np
import sklearn
from sklearn.feature_extraction.text import HashingVectorizer
from sklearn.linear_model import SGDClassifier
from scipy.special import expit

from dialogue_source import HERE,check,digest,dump,put,read

TRAIN="fee416bbc6fcd359c245a2772a9ec09967324f1a59fe697d46ebf929f4fafa7b"
W=1<<18
DELIM=re.compile(r"[a-z0-9]+|[?!$]")
CUT=123067


def token(text):
    return DELIM.findall(text.lower())


def analyzer(row):
    services,clock,prompt,context=row
    yield "age"+str(min(12,clock))
    yield "sources"+str(len(services))
    for key in services:
        yield "api"+key
        yield "family"+key.split("_")[0]
    for i,text in enumerate([prompt,*reversed(context)]):
        words=token(text)
        prefix="p"+str(i)+"."
        yield prefix+"words"+str(min(12,len(words)//2))
        for p in words:
            yield prefix+p
        for p,q in zip(words,words[1:]):
            yield prefix+p+"."+q
        if words:
            yield prefix+"begin"+words[0]
            yield prefix+"end"+words[-1]
        if i==0:
            for s in services:
                for p in words:
                    yield s+"."+p


def matrix(turns,contexts):
    encoder=HashingVectorizer(analyzer=analyzer,alternate_sign=False,n_features=W,norm="l2",dtype=np.float64)
    return encoder.transform((u[4],u[3],u[5],past) for u,past in zip(turns,contexts,strict=True))


def training(root):
    canonical=HERE/"dialogue_train.json"
    check(digest(canonical)==TRAIN,"SGD partition")
    ref=json.loads(canonical.read_bytes())
    schema=root/"free"/"schema.json"
    check(digest(schema)==ref["schema"] and digest(HERE/"dialogue_source.py")==ref["source"],"reader")
    for name,h in ref["parts"].items():
        check(digest(root/name/"turns")==h,"train member")
    inventory=json.loads(schema.read_bytes())
    turns=list(read(root/"free"/"turns"))
    history=[row[1] for row in read(root/"memory"/"turns")]
    labels=[row[1] for row in read(root/"judge"/"turns")]
    check(len(turns)==len(history)==len(labels)==ref["turns"] and
          all((i<CUT)==(row[1]<=96) for i,row in enumerate(turns)),"split")
    return inventory,turns,history,labels


def learn(rows,past,targets,dest):
    matrix_x=matrix(rows,past)
    model=SGDClassifier(loss="log_loss",shuffle=True,alpha=0.000003,random_state=241225,
                        tol=None,max_iter=22,n_jobs=1,average=True)
    model.fit(matrix_x,targets)
    check(list(model.classes_)==[0,1,2],"states")
    coefficients=np.column_stack([model.coef_,model.intercept_])
    check(np.isfinite(coefficients).all() and np.max(np.abs(coefficients))<2048,"fit limits")
    data=np.rint(coefficients*1000000).astype("<i4")
    put(dest,data.tobytes())
    return dict(sha=digest(dest),bytes=dest.stat().st_size,nonzero=int(np.count_nonzero(data)),
                rows=matrix_x.shape[0],features=matrix_x.shape[1],entries=int(matrix_x.nnz))


def fit(root,dest):
    schema,turns,hist,targets=training(root)
    rows=turns[:CUT]
    labels=[]
    counts=Counter()
    services=set()
    for row,target in zip(rows,targets[:CUT],strict=True):
        services.update(row[4])
        if target:
            [(s,m)]=target
            check(s in row[4],"training support")
            labels.append(schema[s][m][0])
            counts[s,m]+=1
        else:
            labels.append(0)
    y=np.asarray(labels,dtype=np.int32)
    dest.mkdir(mode=0o700)
    lookup=dict(counts=[[*k,v] for k,v in sorted(counts.items())],services=sorted(services))
    put(dest/"routing.json",dump(lookup))
    free=learn(rows,[[]]*CUT,y,dest/"free.bin")
    paid=learn(rows,hist[:CUT],y,dest/"paid.bin")
    return dict(training=TRAIN,methods=len(counts),services=len(services),
                routing=digest(dest/"routing.json"),categories=dict(Counter(labels)),free=free,paid=paid,
                source=digest(Path(__file__)),numpy=np.__version__,sklearn=sklearn.__version__)


def load_readout(folder,key,lock):
    path=folder/(key+".bin")
    check(digest(path)==lock[key]["sha"] and path.stat().st_size==3*(W+1)*4,"readout")
    data=np.fromfile(path,dtype="<i4").reshape(3,W+1)
    return data.astype(np.float64)/1e6


def router(folder,lock):
    route=folder/"routing.json"
    check(digest(route)==lock["routing"],"routing")
    assignments=json.loads(route.read_bytes())
    return {(s,m):n for s,m,n in assignments["counts"]},set(assignments["services"])


@lru_cache(maxsize=512)
def words(s,m,desc):
    name=re.sub("([A-Z])",r" \1",s.split("_")[0]+" "+m)
    return frozenset(token(name+" "+desc))-frozenset("a the in is at on to this for an of and".split())


def decide(scores,schema,counts,row,past):
    options=row[4]
    # Labels are never consulted for tie-breaking. Compare in integer confidence units.
    winner=None
    for mode in sorted(range(3),key=lambda k:(-scores[k],k)):
        if mode==0:
            return []
        methods=[(s,m) for s in options for m,x in schema[s].items() if x[0]==mode]
        if not methods:
            continue
        if len(methods)==1:
            return [list(methods[0])]
        current=set(token(row[5]))
        history=set(token(" ".join(past)))
        def merit(item):
            s,m=item
            keys=words(s,m,schema[s][m][1])
            return 4*len(current&keys)+len(history&keys)+math.log1p(counts.get(item,0))
        winner=max(sorted(methods),key=merit)
        return [list(winner)]
    raise ValueError("WAIT must be available")


def predict(readout,rows,history,schema,counts):
    check(len(rows)==len(history),"context alignment")
    if not rows:
        return [],[]
    scores=matrix(rows,history)@readout[:,:W].T+readout[:,W]
    probs=expit(scores)
    probs=probs/probs.sum(axis=1,keepdims=True)
    conf=np.rint(1024*probs).astype(np.int32).tolist()
    decisions=[decide(c,schema,counts,r,p) for c,r,p in zip(conf,rows,history,strict=True)]
    return conf,decisions


if __name__=="__main__":
    print(json.dumps(fit(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
