"""Additional blinded policies using training-only TF-IDF. No test labels or answers."""
import os
for lib in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ[lib] = "1"

import argparse
from collections import Counter
from pathlib import Path
import re
import struct
from generate import ROOT, K, create, project, payload, sha
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer


def training_scores(texts, train, candidate, z, w):
    order = sorted(candidate)
    samples = sorted(train, key=lambda s: sha(s.encode()))
    target = np.array([train[s] for s in samples])
    values = None
    for a,ng in [("word",(1,2)),("char_wb",(3,5))]:
        model = TfidfVectorizer(analyzer=a, ngram_range=ng, sublinear_tf=True)
        features = model.fit_transform(samples)
        component = (model.transform(texts[i] for i in order) @ features.T).toarray()
        if values is None:
            values = component
        else:
            values += component
    nearest = []
    triples = []
    for c in sorted(set(target)-{"oos"}):
        group = values[:,target==c]
        nearest.append(group.max(axis=1))
        triples.append(np.partition(group, -3, axis=1)[:,-3:].mean(axis=1))
    top = np.sort(np.stack(nearest),axis=0)
    neg = values[:,target=="oos"].max(axis=1)
    regex = {}
    for line in (ROOT/"retention/semantics.tsv").read_text().splitlines():
        key, body = line.split("\t")
        regex[key] = re.compile(r"(?<!\w)(?:" + body + r")(?!\w)")
    hit = [int(any(regex[c].search(texts[i].replace("’","'").rstrip("?.!, "))
                   for c in [z[i],w[i]])) for i in order]
    scores = dict(nearest=top[-1],contrast=top[-1]-neg,
                  three=np.stack(triples).max(axis=0),margin=top[-1]-top[-2],
                  lexical=top[-1]+3*np.array(hit))
    return {name:dict(zip(order,values.round(12))) for name,values in scores.items()}


def extra_plans(repo):
    names,texts,z,caps,lift,base = create(repo)
    train = project(repo)[2]
    rank,_,iw = zip(*struct.iter_unpack(">HBB",(ROOT/"retention/incumbent.bin").read_bytes()))
    w = [names[j] for j in iw]
    a0,p0 = base["original"]
    pair,paired = base["pair_rank"]
    fixed = base["release_rank"][0]
    extras = lift - paired
    remaining = paired & p0
    choices = remaining | lift
    assert (len(fixed),len(remaining),len(choices),len(extras)) == (374,534,569,20)
    scores = training_scores(texts,train,choices,z,w)
    plans = {}
    def keep(idx,values,n):
        return set(sorted(idx,key=lambda i: (-values[i],-rank[i]))[:n])
    for name,values in scores.items():
        for scope, idx in [("all",choices),("old",remaining)]:
            free = keep(idx,values,20)
            plans[name+"_"+scope] = (fixed, choices-free)
    for key,rule in [("nearest",lambda i:(-scores["nearest"][i],-rank[i])),
                     ("lowrisk",lambda i:-rank[i]),
                     ("uncertain",lambda i:(z[i]==w[i],-rank[i]))]:
        for n in (1,5,10):
            entered = set(sorted(extras,key=rule)[:n])
            freed = keep(remaining,scores["nearest"],n)
            plans[key+"_partial"+str(n)] = (pair-entered,(paired-freed)|entered)
    for auto,paid in plans.values():
        assert len(paid)==K and not (auto & paid)
        assert paid <= (p0|lift) and (auto|paid)<=(a0|p0)
        assert max(rank[i] for i in auto) < 1220
        assert not Counter(z[i] for i in auto) - Counter(caps)
    assert len(plans)==19
    return names,texts,z,caps,lift,{k:base[k] for k in ["original","uncapped"]}|plans


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions must be enabled")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo",type=Path)
    parser.add_argument("--plan",default="nearest_all")
    parser.add_argument("--out",type=Path,help="Private path outside evidence tree, optional")
    args = parser.parse_args()
    _,texts,_,_,_,plans = extra_plans(args.repo)
    if args.plan not in plans:
        parser.error("Plans: " + ", ".join(plans))
    auto,paid = plans[args.plan]
    data = payload(texts,paid)
    if args.out:
        if args.out.resolve().is_relative_to(ROOT):
            parser.error("Keep private text outside the evidence tree")
        with args.out.open("xb") as f:
            f.write(data)
    print(args.plan,len(auto),len(paid),sha(data))
