"""Use the already fixed initialization params and held-out fit-only rows."""
import argparse
import json
from pathlib import Path
import numpy as np
from primal import REFERENCE
from diagnose import convert,sha256
from mixed_diagnose import compare_mixed


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--source",type=Path,default=Path(__file__).with_name("initial_train_diagnostic"))
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=False)
    with np.load(REFERENCE/"data/pendigits_u8.npz",allow_pickle=False) as data:
        train=data["train"].copy()
    rng=np.random.default_rng(20261208851);fit=[]
    for label in range(10):
        ids=rng.permutation(np.flatnonzero(train[:,-1]==label))
        fit.extend(ids[len(ids)//5:])
    fit=np.sort(fit)
    inputs,_=convert(train[fit[256:512]])
    rows=[]
    for seed in (85101,85102,85103):
        for pricing in ("live","frozen"):
            path=args.source/f"{pricing}_{seed}_params.npz"
            with np.load(path,allow_pickle=False) as data:
                params={k:data[k].copy() for k in data.files}
            report,arrays=compare_mixed(params,inputs,pricing)
            report.update(seed=seed,checkpoint_sha256=sha256(path),
                          interpretation="Untrained initialization, unchanged prior fit-only calibration; no test/validation arrays or label-quality conclusions")
            stem=f"{pricing}_{seed}"
            (args.output/f"{stem}.json").write_text(json.dumps(report,indent=2)+"\n")
            np.savez_compressed(args.output/f"{stem}.npz",**arrays)
            rows.append(report)
    (args.output/"RESULT.json").write_text(json.dumps(dict(scope="Mixed precision train-only initialization diagnostic",rows=rows),indent=2)+"\n")
    print(json.dumps([dict(seed=r["seed"],pricing=r["pricing"],modes=[dict(mode=x["mode"],logit_max=x["maximum_logit_error"],argmax_change=x["argmax_changed_fraction"]) for x in r["rows"]]) for r in rows],indent=2))


if __name__=="__main__":main()
