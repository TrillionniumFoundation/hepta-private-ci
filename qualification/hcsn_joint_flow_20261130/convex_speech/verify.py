"""Reload six heads, reproduce all predictions, and tabulate paired differences."""
from hashlib import sha256
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.special import logsumexp

from compare import metrics


def main():
    a=argparse.ArgumentParser();a.add_argument("cache",type=Path);a.add_argument("--results",type=Path,default=Path("results"))
    a.add_argument("--out",type=Path,default=Path("paired.json"));args=a.parse_args()
    with np.load(args.cache) as f:test=f["test"]
    y=np.repeat(np.arange(10),220);stats={}
    for mode in ("float","2","8"):
        x=test if mode=="float" else np.rint(test*(2**int(mode)-1))/(2**int(mode)-1)
        outputs={};errors={}
        for method in ("ridge","logistic"):
            tag=mode+"-"+method; r=json.loads((args.results/(tag+".json")).read_text())
            path=args.results/(tag+".npz")
            if sha256(path.read_bytes()).hexdigest()!=r["weights_sha256"]:raise ValueError(tag)
            with np.load(path) as w:
                logits=x@w['w']+w['b'];t=float(w['scale'])
            metric=metrics(logits,y,t)
            if metric['prediction_digest']!=r['held']['prediction_digest'] or abs(metric['ce']-r['held']['ce'])>1e-12:raise ValueError("mismatch")
            outputs[method]=logits.argmax(axis=1)==y
            errors[method]=logsumexp(t*logits,axis=1)-t*logits[np.arange(len(y)),y]
        p=outputs['ridge'];q=outputs['logistic'];loss=errors['logistic']-errors['ridge']
        stats[mode]=dict(ridge_only_correct=int(sum(p&~q)),logistic_only_correct=int(sum(q&~p)),
                         both_correct=int(sum(p&q)),both_incorrect=int(sum(~(p|q))),mean_paired_ce_difference=float(loss.mean()),
                         by_digit=[dict(digit=d,ridge_correct=int(p[y==d].sum()),logistic_correct=int(q[y==d].sum()),
                           mean_ce_difference=float(loss[y==d].mean())) for d in range(10)])
    args.out.write_text(json.dumps(stats,indent=2)+"\n")


if __name__=="__main__":main()
