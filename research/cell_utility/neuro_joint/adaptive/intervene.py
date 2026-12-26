"""Counterfactual edge replacements. All maps fixed before evaluation."""
import json
from pathlib import Path
import sys

import numpy as np

from hia_online.check import require
from hia_online.joint import native_joint
from hia_online.study_pair import score
from hia_online.study_joint import moments
from moments import native
from prefix import root
from transfer_domain.score import read_target
from ..study import outcome,paired
from .compare import HERE,edge_map,recurrence,rows,source


def contrasts(seq):
    edges = edge_map(seq)
    freq = np.zeros(64,dtype=np.int64)
    co = np.zeros((64,64),dtype=np.int64)
    for e in seq:
        x = np.asarray(e["features"])
        freq += x[:-1].sum(axis=0)
        co += x[1:].T@x[:-1]
    np.fill_diagonal(co,0)
    def choose(i):
        m = freq.copy()
        m[i] = 0
        return int(m.argmax())
    choices = dict(learned=edges,
                   retained=[v if v==8 else None for v in edges],
                   removed=[v if v!=8 else None for v in edges],
                   frequency=[choose(i) if v is not None else None for i,v in enumerate(edges)])
    for signal in (8,18):
        choices["shared_"+str(signal)] = [
            signal if v is not None and i!=signal else None for i,v in enumerate(edges)]
    return choices,dict(transitions=sum(len(e["features"])-1 for e in seq),
                        ties=sum(int((co[i]==co[i,v]).sum()>1)
                                 for i,v in enumerate(edges) if v is not None),
                        unique_maxima=sum(int((co[i]==co[i,v]).sum()==1)
                                         for i,v in enumerate(edges) if v is not None),
                        bit8=int(freq[8]),bit18=int(freq[18]),max_previous=int(freq.max()),
                        rank8=int((freq>freq[8]).sum())+1,rank18=int((freq>freq[18]).sum())+1)


def extract(seq,choices,binary):
    result,audit = {},{}
    cache = {}
    for k,edges in choices.items():
        identity = root(edges)
        if identity not in cache:
            data = native(binary,dict(encoder=root("visible-64-v1"),episodes=seq,sources=edges))
            expected,p = recurrence(seq,edges,"learned")
            a = np.array(data["learned"]["activations"])
            require(np.array_equal(expected,a) and np.array_equal(p,data["learned"]["projections"]),
                    "native activation "+k)
            require(len(data["learned"]["terminal"])==len(seq),"missing scope")
            cache[identity] = a
        a = cache[identity]
        result[k] = np.c_[a>0,np.ones(len(a),dtype=np.int64)]
        ref = cache[root(choices["learned"])]
        audit[k] = dict(amplitude_different=int(np.any(ref!=a,axis=1).sum()),
                        support_different=int(np.any((ref>0)!=(a>0),axis=1).sum()),
                        edge_count=sum(v is not None for v in edges),config=identity)
    return result,audit


def evaluate(seq,y,keys,choices,heads,bin_dir):
    views,audit = extract(seq,choices,bin_dir/"adaptive")
    baseline = views["learned"]@heads["pooled"]
    results,cor = {},{}
    for mode in ("refit","frozen"):
        results[mode] = {}
        for k,x in views.items():
            w = heads["pooled" if mode=="frozen" or k=="learned" else k]
            actual = x@w
            stats = score(bin_dir/"replay",x,y,w.T)
            name = k+"-"+mode
            cor[name] = outcome(x,y,w)
            flips = int((np.sign(actual[:,0]-actual[:,1])!=np.sign(baseline[:,0]-baseline[:,1])).sum())
            results[mode][k] = dict(flips=flips,**stats)
    comparison = paired(keys,y,dict(trace=cor["learned-refit"],**cor))["variants"]
    return dict(activation=audit,metrics=results,paired_differences=comparison)


def run(chain,toolchain,compiler,archive,folder,bin_dir):
    train,y = source(archive)
    choices,counts = contrasts(train)
    original = json.loads((HERE/"results.json").read_bytes())
    require(root(choices["learned"])==original["edge_inventory"],"training drift")
    views,audit = extract(train,choices,bin_dir/"adaptive")
    groups = {k:moments(x,np.eye(2,dtype=np.int64)[y]) for k,x in views.items()}
    groups["pooled"] = groups.pop("learned")
    heads,info = native_joint(chain,toolchain,compiler,groups)
    panels = {}
    for teacher in ("o4","gpt"):
        eps,_ = read_target(folder,teacher)
        seq,labels,keys = rows(eps,"telecom",teacher)
        result = evaluate(seq,np.array(labels),keys,choices,heads,bin_dir)
        stat = result["metrics"]["refit"]["learned"]
        require(dict(stat,flips=0)==dict(original["panels"][teacher]["stats"]["learned"],flips=0),
                "original replay")
        panels[teacher] = result
    return dict(population=counts,training=audit,solver=info,panels=panels)


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
