"""A second direct check of the recorded pre-action vectors, including the full first-token argmax."""
from pathlib import Path
import json
import sys

import numpy as np

from open_admit import read
from open_decoder import Engine,body,distance,reference,require
from open_source import Checkpoint
from open_tasks import examples,features,render

PROBES = (0,26,63,64,94,141)


def compare(gpu,model,items,record):
    result = []
    for i in PROBES:
        tokens = model.encode(render(model.key,items[i][1],""))
        x = model.embeds(tokens)
        observed = gpu.prefill(x)
        gold = reference(model.shape,model,x)
        diff = distance(observed,gold)
        error = float(np.max(np.abs((gold[-1]@model.letters.astype(np.float64).T)
                                    -(observed[-1]@model.letters.T))))
        require(np.array_equal(record[i],observed[-1]),"same prefix")
        require(diff<.001 and error<.01 and
                (gold[-1]@model.letters.astype(np.float64).T).argmax()==
                (observed[-1]@model.letters.T).argmax(),"independent prefix")
        result.append([i,len(tokens),diff,error])
    return result


def full(model,hidden):
    # Walk the entire readout, keeping maxima and indices only. No decoded text.
    h = hidden.astype(np.float64)
    scores = np.full(len(h),-np.inf)
    chosen = np.zeros(len(h),np.int64)
    for i in range(0,len(model.output),2048):
        w = model.unpack(model.output[i:i+2048]).astype(np.float64)
        logits = h@w.T
        ix = logits.argmax(axis=1)
        best = logits[np.arange(len(h)),ix]
        changed = best>scores
        chosen[changed] = ix[changed]+i
        scores[changed] = best[changed]
    candidates = h@model.letters.astype(np.float64).T
    require(np.all(scores+1e-8>=candidates.max(axis=1)),"global rank")
    sparse = candidates.argmax(axis=1)
    diff = np.sort(candidates,axis=1)
    letter = np.isin(chosen,model.ids)
    return dict(in_menu=int(letter.sum()),by_letter=[int((chosen==j).sum()) for j in model.ids],
                full_finish=int((chosen==model.ids[-1]).sum()),menu_finish=int((sparse==4).sum()),
                gap=np.percentile(diff[:,-1]-diff[:,-2],[0,25,50,75,100]).tolist(),
                loss=np.percentile(scores-candidates.max(axis=1),[0,25,50,75,100]).tolist(),
                preference=sparse)


def study(key,folder,previous,lib):
    items = list(examples())
    _,x = features(items)
    rows,_,lock = read(previous,key,items,x)
    h = np.load(Path(previous)/"embeddings.npy",allow_pickle=False)
    model = Checkpoint(folder,key)
    with Engine(lib,model.shape,model) as gpu:
        checks = compare(gpu,model,items,h)
    info = full(model,h)
    preference = info.pop("preference")
    initial = np.stack([v[3][0][1] for v in rows["free"]])
    require(np.array_equal(initial.argmax(axis=1),preference),"first action")
    return dict(key=key,checks=checks,vocab=info,trace=lock["traces"],rows=len(items))


if __name__=="__main__":
    print(body(study(*sys.argv[1:])).decode())
