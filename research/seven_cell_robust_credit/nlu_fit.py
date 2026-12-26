"""Two text kernels fit only on folds 0..9 and two frozen decision functions fit only on 10..12."""
from collections import Counter
from copy import deepcopy
import json
from pathlib import Path
import sys

import numpy as np
import scipy
from scipy.linalg import solve
import sklearn
from sklearn.feature_extraction.text import TfidfVectorizer
from count_fit import proposals
from dialogue_credit import apply_tree,fit_tree
from mixed_fit import pad
from nlu_source import PLAN,HERE,digest,check,dump,put,pin
from stack_live import Stack
from trace_source import rows
from trace_state import pack_tree,Tree

UNIT=1<<24
LOCK="7637bacf0671b8e53caeb9835d87172768e7a03bb47ffb7493339eae23f2e74a"


def read(root,domain,phase,channel):
    name=f"nlu_{domain}_{phase}_input.json"
    record=json.loads((HERE/name).read_bytes())
    path=root/(domain+"_"+phase)/channel
    check(record["plan"]==PLAN and digest(HERE/"NLU_PLAN.md")==PLAN and domain==record["domain"] and
          phase==record["phase"] and record["source"]==digest(HERE/"nlu_source.py"),"partition")
    check(digest(path)==record[channel],"channel")
    records=[]
    for i,(j,value) in enumerate(rows(path)):
        check(i==j,"position")
        records.append(value)
    check(len(records)==record["rows"],"length")
    return records,record


def features(words):
    for mode,n in [("word",(1,2)),("char_wb",(3,5))]:
        tf=TfidfVectorizer(analyzer=mode,ngram_range=n,norm="l2",dtype=np.float64)
        x=tf.fit_transform(words)
        yield tf,x


def codes(probs,labels):
    check(np.isfinite(probs).all(),"finite scores")
    values=np.rint(np.clip(probs,0,1)*UNIT).astype(np.int64).tolist()
    base=[tuple(k for k,p in zip(labels,row,strict=True) if p*2>=UNIT) for row in values]
    return base,values


def forward(readers,w,query,labels):
    gram=sum((tf.transform(query)@x.T).toarray() for tf,x in readers)*.5
    return codes(gram@w,labels)


def fit(api,root,domain,dest):
    text,info=read(root,domain,"fit","free")
    targets,_=read(root,domain,"fit","judge")
    query,config=read(root,domain,"a","free")
    outcomes,_=read(root,domain,"a","judge")
    vocab=info["labels"]
    check(config["labels"]==vocab,"fixed labels")
    train=np.array([[int(k in row) for k in vocab] for row in targets],dtype=np.float64)
    readers=list(features(text))
    gram=sum((x@x.T).toarray() for _,x in readers)*.5
    ridge=gram+.25*np.eye(len(gram))
    w=solve(ridge,train,assume_a="pos")
    residual=float(np.abs(ridge@w-train).max())
    check(residual<1e-10,"fit residual")
    dest.mkdir(mode=0o700)
    put(dest/"weights",w.astype("<f8").tobytes())
    base,prob=forward(readers,w,query,vocab)
    params={"exact":([],[]),"pair":([],[])}
    correct=0
    for b,s,p,y in zip(base,query,prob,outcomes,strict=True):
        t=tuple(y)
        correct+=int(b==t)
        for candidate,obs in proposals(vocab,0,s,0,b,p):
            hit=int(candidate==t)
            params["exact"][0].append(obs)
            params["exact"][1].append(hit)
            if candidate!=b:
                params["pair"][0].append(obs)
                params["pair"][1].append(hit-int(b==t))
    saved={}
    for tag,(design,response) in params.items():
        raw=fit_tree(design,response)
        predictor=deepcopy(raw)
        copies=pad(predictor)
        pack=pack_tree(predictor)
        engine=Tree(api,predictor)
        expected=apply_tree(raw,design)
        err=0
        changes=0
        for row,val in zip(design,expected,strict=True):
            q,flag=engine.evaluate(row)
            err=max(err,abs(float(val)-q*pack["factor"]/(1<<64)))
            changes+=int(bool(flag)!=(val>0))
        engine.verify()
        check(err<1e-11,"A numeric correspondence")
        path=dest/(tag+".json")
        put(path,dump(dict(raw=raw,fixed=predictor)))
        saved[tag]=dict(file=digest(path),pack=pack,replicated=copies,max_gap=err,
                        sign_changes=changes,values=Counter(response),rows=len(design))
    files=["nlu_source.py","nlu_fit.py","NLU_PLAN.md","nlu_kernel.json","nlu_cells.hepta","parts.py",
           "mixed_fit.py","count_fit.py","dialogue_credit.py","forest_live.py","trace_state.py",
           "stack_live.py","mixed_score.py","trace_source.py","quarter_bare.py","count_fit.json"]
    files.extend(f"nlu_{domain}_{p}_input.json" for p in ["fit","a"])
    return dict(plan=PLAN,domain=domain,stack=api.lock,gate=LOCK,code={name:digest(HERE/name) for name in files},
                inputs=len(text),A=len(query),original=correct,sensitive=info["sensitive"],labels=vocab,
                weights=digest(dest/"weights"),residual=residual,shape=list(w.shape),vocabulary=[x.shape[1] for _,x in readers],
                parameters=saved,observed=pin(dump([base,prob])),
                versions=dict(numpy=np.__version__,sklearn=sklearn.__version__,scipy=scipy.__version__))


if __name__=="__main__":
    api=Stack(Path(sys.argv[1]))
    try:
        print(json.dumps(fit(api,Path(sys.argv[2]),sys.argv[3],Path(sys.argv[4])),sort_keys=True,indent=2))
    finally:
        api.close()
