"""Find two feasible suffixes with different outputs, without using hidden features."""
from itertools import product
import json
from pathlib import Path
import sys

import numpy as np

from seven_roles import check,encode,names,pin,put
from stream_votes import HERE,load,reorder


def evidence(bank,prefix):
    # All coordinates after the prefix range independently from 0 to 255.
    values=np.array([row for row,_ in bank],dtype=np.int64)
    y=np.array([y for _,y in bank])
    n=len(bank)
    p=np.abs(values[:,:len(prefix)]-prefix).sum(1)
    suffix=values[:,len(prefix):]
    d=suffix.shape[1]
    if not d:
        return None
    first=None
    def take(trials):
        nonlocal first
        scores=p[None,:]+np.abs(trials[:,None,:]-suffix[None,:,:]).sum(2)
        best=np.argpartition(scores*n+np.arange(n),6,axis=1)[:,:7]
        votes=np.stack([(y[best]==label).sum(1) for label in range(int(y.max())+1)],axis=1)
        guesses=votes.argmax(1)
        if first is None:
            first=(guesses[0],trials[0].tolist())
        choices=np.flatnonzero(guesses!=first[0])
        if len(choices):
            return [first[1],trials[choices[0]].tolist()]
        return None
    result=take(suffix)
    if result is not None:
        return result
    if d<=9:
        result=take(np.array(list(product((0,255),repeat=d))))
        if result is not None:
            return result
    rng=np.random.default_rng(75001+d)
    for i in range(16):
        queries=rng.integers(0,256,size=(128,d))
        if i%2:
            queries=(queries>=128)*255
        result=take(queries)
        if result is not None:
            return result
    return None


def main(visible,provided,stream,out):
    meta=load(HERE/"seven_live_predictions.json")
    for k,path in (("visible",visible),("provided",provided)):
        check(meta[k]==pin(path.read_bytes()),k)
    check(pin(stream.read_bytes())==load(HERE/"stream_lock.json")["outputs"],"outputs")
    public,paid,rows=map(load,(visible,provided,stream))
    result={}
    for key in names:
        src=public[key]
        initial=[evidence(src["bank"],query) for query in src["c"]]
        after={}
        for config,items in rows[key].items():
            bank,keys=reorder(src["bank"],src["width"]//2,config[:-1])
            batch=int(config[-1])
            check(batch in (1,4),"batch")
            checks={}
            for i,item in enumerate(items):
                if not item["rounds"]:
                    continue
                h=(item["rounds"]-1)*batch
                while h>=0:
                    q=src["c"][i]+[paid[key][str(i)][j] for j in keys[:h]]
                    pair=evidence(bank,q)
                    if pair:
                        checks[str(i)]=dict(seen=h,pair=pair)
                        break
                    h-=batch
            after[config]=checks
        result[key]=dict(initial=initial,after=after)
    put(out,result)
    print(pin(encode(result)))


if __name__=="__main__":
    main(*map(Path,sys.argv[1:]))
