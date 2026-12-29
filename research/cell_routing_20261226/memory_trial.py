"""Replay a sealed second-book evaluation with isolated memory channels."""
import json
from pathlib import Path
import sys
from time import perf_counter_ns as clock

import numpy as np

from memory_fit import (sources,save,check,digest,restore,score,neural,chunks,cache_scores,
                        SEAL,SOURCE,PLAN,HERE)
from memory_windows import (LAGS,groups,stats,count_predictions,neural_predictions,
                            validate,fused)

LOCK = "b79f99ff2ed30b19e0e8c5cad108bc3a42bf6d64"
FIT = "6378aa69c9ea5c3909df876bc065fb1c606d63077b65c67a2bbcc2d49407d713"
PRIOR = "d972b5651e0d903506e00fd7dab2df0f83c9810c6ec35c7aa551c22518e0dbbc"


def evaluate(root,fit,out):
    check(digest(fit)==FIT,"validation")
    proof = json.loads(fit.read_bytes())
    check(proof["plan"]==PLAN and proof["source"]==SOURCE and proof["seal"]==SEAL,"fit")
    for k,h in proof["scripts"].items():
        check(digest(HERE/k)==h,k)
    alpha = proof["alpha"]
    check(all(row["beta"]==1/16 for row in proof["rows"]),"pre-selected == fixed")
    source,classes,weights,bank,chapters,train_ns = sources(root)
    path = root/"private_results/RESULT.json"
    check(digest(path)==PRIOR,"previous")
    prior = json.loads(path.read_bytes())
    check(prior["completed"] and prior["training_seal_sha256"]==SEAL and prior["training"]==weights,
          "sealed")
    prep = json.loads((root/"PREPARATION.json").read_bytes())
    freeze = source.verify_freeze(root/"science_repo")[0]
    book,original,desc = source.load_confirmation(prep["confirmation_source"]["path"],
                                                 freeze["confirmation_source_sha256"])
    check(desc==prior["confirmation_manifest"],"confirm")
    data = groups(book,original,desc)
    batches = chunks(book,tuple(book))
    bigram = source.bigram_metrics(book,tuple(book),bank.first)
    check(bigram["nll_nats_per_byte"]==prior["confirmation_bigram"]["nll_nats_per_byte"],"baseline")
    start = clock()
    base = cache_scores(bank,batches,alpha)
    book_ns = clock()-start
    result = dict(plan=PLAN,lock=LOCK,fit=FIT,source=SOURCE,seal=SEAL,original=PRIOR,
        keys=len(bank.global_table),alpha=alpha,train_ns=train_ns,book_ns=book_ns,
        baseline=bigram["nll_nats_per_byte"],targets=len(base),static=score(base[:,0]),
        cache=score(base[:,1]),lags=LAGS,groups={},rows=[],production=False,settlement=False)
    codes = {}
    local = {}
    out.mkdir(mode=0o700)
    for tag,(w,ids) in data.items():
        row = dict(n=len(w),chapters=len(np.unique(ids)),identity=
                   int(np.all(w[:,:64]==np.roll(w[:,:64],1,axis=0),1).sum()),
                   training_matches=sum(any(v.astype(np.uint8).tobytes() in chapters[j].tobytes()
                   for j in range(1,9)) for v in w))
        signals = count_predictions(bank,w,alpha)
        for key,p in zip(("static","cache","clear"),signals,strict=True):
            row[key],codes[tag+"_"+key] = stats(p,ids)
        result["groups"][tag] = row
        local[tag] = signals[1]
        print(tag,len(w),flush=True)
    for r,u,h in zip(weights,proof["rows"],prior["confirmation"],strict=True):
        check(r["arm"]==h["arm"]==u["key"] and r["seed"]==h["seed"]==u["seed"] and
              r["checkpoint_sha256"]==u["check"]==h["checkpoint_sha256"],"model")
        model = restore(root,source,classes,r)
        start = clock()
        probs,original_book = neural(model,batches)
        elapsed = clock()-start
        check(abs(original_book-h["book_metrics"]["nll_nats_per_byte"])<2.e-7,"whole replay")
        name = u["key"]+"_"+str(u["seed"])
        record = dict(key=u["key"],seed=u["seed"],check=u["check"],beta=u["beta"],
            original=original_book,book_error=abs(original_book-h["book_metrics"]["nll_nats_per_byte"]),
            neural=score(probs),mix=score(fused(base[:,1],probs,u["beta"])),book_ns=elapsed)
        for tag,(w,ids) in data.items():
            raw = neural_predictions(model,w)
            combined = fused(local[tag],raw,u["beta"])
            a,b = stats(raw,ids)
            c,d = stats(combined,ids)
            if tag=="original":
                record["prefix_error"] = validate(b,h["prefix_utility"])
            record[tag+"_raw"] = a
            record[tag+"_mix"] = c
            codes[name+"_"+tag+"_raw"] = b
            codes[name+"_"+tag+"_mix"] = d
        print(name,record["book_error"],record["prefix_error"],flush=True)
        result["rows"].append(record)
    for k,v in codes.items():
        np.save(out/(k+".npy"),v,allow_pickle=False)
    result["vectors"] = {k:digest(out/(k+".npy")) for k in codes}
    result["scripts"] = {k:digest(HERE/k) for k in ("memory_windows.py","memory_trial.py")}
    check(digest(path)==PRIOR and digest(root/"private_results/TRAINING_SEAL.json")==SEAL,"stable")
    save(out/"memory_trial.json",result)


if __name__=="__main__":
    evaluate(*(Path(v).resolve() for v in sys.argv[1:]))
