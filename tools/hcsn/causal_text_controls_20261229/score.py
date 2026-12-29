"""Aggregate-only byte scores. No sample text, count table or individual predictions exported."""
import argparse
import json
import math
import os
from pathlib import Path
import sys

sys.dont_write_bytecode=True
os.environ["OPENBLAS_NUM_THREADS"]="1"
import numpy as np
from protocol import BOOK,LIMIT,MANIFEST,SPLITS,load,require,sha,targets,windows
from manual import VOCAB,predict
from counts import Interpolated

HERE=Path(__file__).resolve().parent
NAMES=["manual_en","bigram_0.1"]+[f"wb{k}" for k in range(6)]
SHAPE=(len(NAMES),256)
ALPHABET=np.arange(256)
INDEX=np.arange(len(NAMES))
PLAN="natural-english-byte-controls-v1"


def seal():
    raw=(HERE/"FREEZE.sha256").read_bytes()
    names=[]
    for line in raw.decode("ascii").splitlines():
        digest,name=line.split()
        require(Path(name).name==name and sha((HERE/name).read_bytes())==digest,"changed frozen rules")
        names.append(name)
    require(set(names)=={"manual.py","counts.py","protocol.py","score.py","test_controls.py","PROTOCOL.md"},
            "freeze inventory")
    return sha(raw)


class Aggregate:
    def __init__(self):
        self.n=self.nwindows=0
        self.total=np.zeros(len(NAMES))
        self.best=np.zeros(len(NAMES),dtype=np.int64)
        self.five=np.zeros(len(NAMES),dtype=np.int64)
        self.residual=0.

    def add(self,loss,rank,err):
        self.n+=1
        self.total+=loss
        self.best+=(rank==1)
        self.five+=(rank<=5)
        self.residual=max(self.residual,err)

    def report(self):
        scores={}
        for j,name in enumerate(NAMES):
            loss=float(self.total[j]/self.n)
            scores[name]=dict(nll_nats_per_byte=loss,bits_per_byte=loss/math.log(2),
                              perplexity=math.exp(loss),top1=float(self.best[j]/self.n),
                              top5=float(self.five[j]/self.n))
        return dict(target_bytes=self.n,windows=self.nwindows,max_probability_mass_error=self.residual,
                    scores=scores)


def check_distributions(p,y):
    require(p.shape==SHAPE and np.isfinite(p).all() and (p>0).all(),"probability")
    err=float(abs(p.sum(axis=1)-1).max())
    require(err<1e-12,"normalization")
    selected=p[INDEX,y]
    threshold=selected[:,None]
    rank=1+np.sum((p>threshold)|((p==threshold)&(ALPHABET<y)),axis=1)
    return -np.log(selected),rank,err


def score(root,split,development=None):
    pin=seal()
    if split=="test":
        require(development is not None,"validation receipt required")
        dev=Path(development).read_bytes()
        old=json.loads(dev)
        require(old["schema"]==PLAN and old["freeze_sha256"]==pin and
                old["edition"]==BOOK and old["split"]=="validation","development receipt")
    else:
        require(development is None,"unexpected validation receipt")
    chapters=load(root,split)
    train=SPLITS["train"]
    hold=SPLITS[split]
    model=Interpolated(row for _,row in windows(chapters,train))
    require(model.training_targets==targets(chapters,train),"train coverage")
    by={i:Aggregate() for i in hold}
    all_stats=Aggregate()
    for i,row in windows(chapters,hold):
        by[i].nwindows+=1
        all_stats.nwindows+=1
        for j in range(1,len(row)):
            context=row[:j]
            p=np.stack([predict(context),model.bigram[context[-1]],*model.predict_all(context)])
            # No target byte is passed to either predictor.
            item=check_distributions(p,row[j])
            by[i].add(*item)
            all_stats.add(*item)
    require(all_stats.n==targets(chapters,hold) and all(stat.n==len(chapters[i])-1
            for i,stat in by.items()),"evaluation coverage")
    return dict(schema=PLAN,edition=BOOK,manifest=MANIFEST,freeze_sha256=pin,split=split,
                validation_sha256=sha(dev) if split=="test" else None,
                chapter_ids=hold,window=LIMIT,manual_word_types=len(VOCAB),
                book_fitted=dict(train_chapters=train,training_target_bytes=model.training_targets,
                                 suffix_statistics=model.sizes),
                by_chapter={str(i):stat.report() for i,stat in by.items()},overall=all_stats.report())


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("root",type=Path)
    parser.add_argument("split",choices=("validation","test"))
    parser.add_argument("--development",type=Path)
    args=parser.parse_args()
    print(json.dumps(score(args.root,args.split,args.development),sort_keys=True,indent=2,
                     allow_nan=False))
