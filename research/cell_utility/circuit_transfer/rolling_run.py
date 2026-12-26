"""Paired host timing with independent from-scratch reconstruction outside the clock."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json
import sys

import numpy as np
import rolling as r
from rolling import f,e,t,require,D,Q,METHODS


def streams(tele,folder):
    corpus = f.td.archive(tele)
    src = f.modes.sources()
    for topic in f.td.TOPICS:
        study = f.td.partition(corpus,topic)
        epochs = {n:f.read(folder,src["ordinary","no-user",n],n,set(study.blocks[0])) for n in e.TARGETS}
        for target in e.TARGETS:
            alt, = set(e.TARGETS)-{target}
            stream = [epochs[alt if i%2 else target][token] for i,token in enumerate(e.rotation(study)[:128])]
            require(len(stream)==128 and stream[0],"full stream")
            yield topic,target,stream


def digest(a):
    return sha256(a.astype("<i8").tobytes()).hexdigest()


def reference(topic,target,stream):
    lock = json.loads((f.modes.HERE/"feature_gap_lock.json").read_bytes())
    all_rows,truth = [],[]
    labels = e.ORIGINAL
    q = np.zeros((D,14),np.int64)
    mapping = {}
    max_error = 0.
    for i,rows in enumerate(stream):
        before = f.select(f.design(rows,mapping),"CT")
        pred = tuple(labels[j] for j in (before@q).argmax(1))
        all_rows.extend(rows)
        actions = [p.event.name for p in all_rows]
        labels = e.ORIGINAL+tuple(sorted(set(actions)-set(e.ORIGINAL)))
        mapping = f.repair(actions+[n for p in all_rows for n in p.history])
        x = f.select(f.design(all_rows,mapping),"CT").astype(float)
        y = np.eye(len(labels))[[labels.index(n) for n in actions]]
        g,h = x.T@x,x.T@y
        w = np.linalg.solve(g+4*np.eye(D),h)
        q = np.rint(w*Q).astype(np.int64)
        if i+1 in (32,128):
            item = lock[topic+"/"+target+"/"+str(i+1)+"/even"]
            require(digest(q)==item["hashes"]["CT"],"locked head")
        if i<4 or (i+1)%16==0:
            theta = w+np.eye(D,len(labels))/16
            explicit = x.T@(x@theta-y)+4*theta
            folded = g@theta+4*theta-h
            max_error = max(max_error,float(np.abs(explicit-folded).max()))
            require(max_error<1e-8,"backprop check")
        truth.append((pred,labels,mapping,digest(g),digest(h),q))
    return truth,max_error


def profile(method,stream,truth):
    learner = r.Online(method)
    totals = Counter()
    receipt = sha256()
    for i,(packets,item) in enumerate(zip(stream,truth,strict=True)):
        pred,stats = r.transaction(learner,i,packets)
        expected,labels,table,g,h,q = item
        require(learner.labels==labels and learner.map==table and
                digest(learner.g)==g and digest(learner.h)==h,"stale statistics")
        changes = int((q!=learner.q).sum())
        diff = sum(a!=b for a,b in zip(pred,expected,strict=True))
        receipt.update(bytes([stats["retry"]]))
        receipt.update(digest(learner.q).encode())
        receipt.update(json.dumps(pred).encode())
        totals["wrong_grid"] += changes
        totals["changed_models"] += int(changes!=0)
        totals["coefficients"] += q.size
        totals["episodes"] += 1
        totals["positions"] += len(packets)
        totals["switch"] += diff
        totals["hits"] += sum(a==s.event.name for a,s in zip(pred,packets,strict=True))
        totals["cold_words"] += sum(s.event.name not in (truth[i-1][1] if i else e.ORIGINAL)
                                    for s in packets)
        totals["moved_steps"] += int(stats["moved"]>0)
        for k,v in stats.items():
            if k in ("residual","active"):
                totals[k] = max(totals[k],v)
            else:
                totals[k] += v
    return dict(**totals,digest=receipt.hexdigest())


CLOCKS = ("solve","wall","cpu","predict")


def run(tele,folder,limit=6):
    all_data = []
    for topic,target,stream in streams(tele,folder):
        truth,error = reference(topic,target,stream)
        records = {}
        for reverse in (False,True,False,True):
            for method in METHODS[::-1] if reverse else METHODS:
                result = profile(method,stream,truth)
                clocks = {k:result.pop(k) for k in CLOCKS}
                clocks["build"] = clocks["cpu"]-clocks["predict"]-clocks["solve"]
                require(clocks["build"]>=0,"timing")
                data = records.setdefault(method,dict(results=result,ns=[]))
                require(data["results"]==result,"repeat disagreement")
                data["ns"].append(clocks)
        all_data.append(dict(held=topic,target=target,grad_max=error,methods=records))
        if len(all_data)==limit:
            break
    return dict(streams=all_data,production=False)


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:3])),sort_keys=True,separators=(",",":")))
