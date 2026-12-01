"""Paired photo comparisons between the trained hidden cell and earlier models."""
import argparse
import json
from pathlib import Path
import numpy as np

SEEDS=(1543,1559,1571)
DIRS=("it","ti","ia","ai","at","ta")


def table(path):
    with np.load(path,allow_pickle=False) as a:
        return np.stack([a[k] for k in DIRS])


def main(learned,frozen,raw,bp):
    ours=np.mean([table(learned/f"held-{s}-native.npz") for s in SEEDS],axis=0)
    refs={"frozen_native":np.mean([table(frozen/f"held-{s}-native.npz") for s in SEEDS],axis=0),
          "raw_cca":table(raw),"historical_bp":np.mean([table(bp/f"{s}-full"/"held-s6120.npz") for s in SEEDS],axis=0)}
    rng=np.random.default_rng(92117)
    effect={name:(ours-other).mean(0) for name,other in refs.items()}
    chunks={k:[] for k in effect}
    for _ in range(100):
        weight=rng.multinomial(1000,np.full(1000,.001),size=200)/1000
        for k,diff in effect.items():
            chunks[k].append(weight @ diff)
    out={k:dict(mean=diff.mean(0).tolist(),marginal_95=np.quantile(np.vstack(chunks[k]),[.025,.975],axis=0).tolist(),
                per_direction={s:a.mean(0).tolist() for s,a in zip(DIRS,ours-refs[k])}) for k,diff in effect.items()}
    (learned/"reference_comparisons.json").write_text(json.dumps(out,indent=2)+"\n")
    print(json.dumps({k:[v["mean"][1],v["mean"][3],np.array(v["marginal_95"])[:,[1,3]].tolist()] for k,v in out.items()}))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for label in ["learned","frozen","raw","bp"]:p.add_argument(label,type=Path)
    args=p.parse_args();main(args.learned,args.frozen,args.raw,args.bp)
