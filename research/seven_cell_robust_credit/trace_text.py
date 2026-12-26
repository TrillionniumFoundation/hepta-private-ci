"""Two separate bag-of-words multilabel readers. No service list, actions, context cache or test-time training."""
from collections import Counter
import json
from pathlib import Path
import sys

import numpy as np
import sklearn
from sklearn.linear_model import SGDClassifier
from scipy.special import expit
from dialogue_text import W,matrix
from trace_source import HERE,check,digest,dump,put,rows

TRAIN="f59446297a8ff1c640002d159e44ed1fd4c76e357882b1a62b247b16b0633766"
BASIS="45ef84a8074385bcc9332027269de2cceda6a6f09e7dcb1865854083e6480e36"
ONE=1<<24


def training(src,part):
    lock=HERE/"trace_train.json"
    check(digest(lock)==TRAIN and digest(HERE/"dialogue_text.py")==BASIS,"training pins")
    book=json.loads(lock.read_bytes())
    check(digest(HERE/"trace_source.py")==book["source"],"format")
    cut=book["stats"]["fit"]
    arrays=[]
    for key in ("free","memory","judge"):
        file=src/key/"turns"
        check(digest(file)==book["parts"][key],"training channel")
        data=list(rows(file))
        check(len(data)==book["turns"],"length")
        use=data[:cut] if part=="fit" else data[cut:]
        if key=="free":
            check(all((r[1]<=12)==(part=="fit") and r[4]==[] for r in use),"boundary")
        arrays.append(use if key=="free" else [value for _,value in use])
    return arrays


def train(reader,free,hist,y,path):
    design=matrix(free,hist)
    weights=[]
    for k in range(y.shape[1]):
        model=SGDClassifier(loss="log_loss",shuffle=True,alpha=0.000003,random_state=241225,
                            tol=None,max_iter=22,n_jobs=1,average=True)
        model.fit(design,y[:,k])
        check(list(model.classes_)==[0,1],"both labels")
        w=np.append(model.coef_[0],model.intercept_[0])
        check(np.all(np.isfinite(w)) and np.max(np.abs(w))<2048,"range")
        weights.append(np.rint(w*1000000).astype("<i4"))
    payload=np.stack(weights)
    put(path,payload.tobytes())
    return dict(name=reader,bytes=payload.nbytes,nonzero=int(np.count_nonzero(payload)),model=digest(path),
                features=W,entries=int(design.nnz))


def fit(src,folder):
    free,history,targets=training(src,"fit")
    counts=Counter(a for t in targets for a in t)
    vocab=sorted(counts)
    y=np.array([[int(value in row) for value in vocab] for row in targets],dtype=np.int8)
    folder.mkdir(mode=0o700)
    plain=train("free",free,[[]]*len(free),y,folder/"free.bin")
    full=train("paid",free,history,y,folder/"paid.bin")
    return dict(free=plain,paid=full,training=TRAIN,features=BASIS,vocabulary=vocab,support=dict(counts),
                turns=len(free),source=digest(Path(__file__)),numpy=np.__version__,sklearn=sklearn.__version__)


def predict(src,record,which,free,hist):
    check(digest(HERE/"dialogue_text.py")==record["features"]==BASIS and digest(Path(__file__))==record["source"],
          "model code")
    check(all(row[4]==[] for row in free),"no domain hints")
    if which=="free":
        check(not any(hist),"empty memory")
    check(which in ("free","paid"),"registered reader")
    raw=src/(which+".bin")
    check(digest(raw)==record[which]["model"],"parameters")
    labels=record["vocabulary"]
    weights=np.fromfile(raw,dtype="<i4").reshape(len(labels),W+1)/1000000
    scores=matrix(free,hist)@weights[:,:W].T+weights[:,W]
    guess=[[labels[k] for k,v in enumerate(row) if v>=0] for row in scores]
    levels=np.rint(expit(scores)*ONE).astype(np.int64).tolist()
    return guess,levels


if __name__=="__main__":
    print(json.dumps(fit(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
