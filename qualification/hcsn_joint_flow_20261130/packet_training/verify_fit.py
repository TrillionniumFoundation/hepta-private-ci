"""Reload all saved speech weights, check all deterministic deployment predictions."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys
from zipfile import ZipFile

import numpy as np
from threadpoolctl import threadpool_limits

from fit import all_features, initial_margins, round_values


def main():
    ap=argparse.ArgumentParser();ap.add_argument("speech_code",type=Path);ap.add_argument("archive",type=Path)
    ap.add_argument("--out",type=Path,default=Path("replay.json"));args=ap.parse_args()
    sys.path.insert(0,str(args.speech_code.resolve()))
    import speech
    root=Path(__file__).resolve().parent
    report=json.loads((root/"results.json").read_text());file=root/"weights.npz"
    if sha256(file.read_bytes()).hexdigest()!=report["parameter_sha256"]:raise ValueError("weight digest")
    with ZipFile(args.archive) as src:raw,y=speech.load_utterances(src,"Test_Arabic_Digit.txt",2200)
    with np.load(file) as w,threadpool_limits(limits=1):
        x=initial_margins((raw-w["train_mean"])/w["train_std"])
        knots=np.geomspace(.01,1,5)
        rows=[]
        for r in report["rows"]:
            name=f"{r['method']}_{r['bits']}_{r['seed']}"
            z=all_features(x,w[name+"_g"],knots)
            q,_=round_values(z,r["bits"])
            scores=q@w[name+"_w"]+w[name+"_b"]
            pred=scores.argmax(axis=1)
            n=int((pred==y).sum())
            if n!=r["deployed_correct"]:raise AssertionError(name)
            rows.append(dict(name=name,correct=n,prediction_sha256=sha256(pred.astype('<i2').tobytes()).hexdigest()))
    args.out.write_text(json.dumps(dict(checked=len(rows),rows=rows),indent=2)+"\n")


if __name__=="__main__":main()
