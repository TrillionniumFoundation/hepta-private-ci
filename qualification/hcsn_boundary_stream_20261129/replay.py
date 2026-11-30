"""Recompute all utterance decisions from the eleven sealed logits per seed."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from scipy.special import logsumexp


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def compare(root, seed):
    folder = root / f"hcsn-uci-stream-{seed}" / "stream-result"
    run = json.loads((folder/"result.json").read_text())
    seal = json.loads((folder/"seal.json").read_text())
    names = ["raw"] + [m+"_"+feature for m in ("frozen","trained")
                       for feature in ("projected_all","boundary_all","boundary_last","physical_all","physical_last")]
    assert set(names) == set(seal) == set(run["models"]) and run["seed"] == seed
    labels = np.repeat(np.arange(10), 220)
    rows, predictions = {}, {}
    for name in names:
        npz = folder/(name+"_held.npz")
        assert sha(npz) == run["models"][name]["prediction_sha256"]
        assert sha(folder/(name+".npz")) == seal[name]["sha256"]
        with np.load(npz, allow_pickle=False) as v:
            assert np.array_equal(v["label"],labels)
            logits = v["logits"]
            assert logits.shape == (2200,10) and np.isfinite(logits).all()
            predicted = logits.argmax(axis=1)
            assert np.array_equal(predicted,v["predicted"])
        predictions[name] = predicted
        correct = predicted == labels
        nll = float((logsumexp(logits,axis=1)-logits[np.arange(2200),labels]).mean())
        acc = int(correct.sum()) / len(labels)
        assert abs(nll-run["models"][name]["nll"]) < 3e-12 and abs(acc-run["models"][name]["accuracy"]) < 1e-12
        rows[name] = dict(correct=int(correct.sum()),accuracy=acc,nll=nll,
                          feature_dim=seal[name]["d"],head_sha256=seal[name]["sha256"],
                          prediction_sha256=run["models"][name]["prediction_sha256"])
    for name in names:
        rows[name]["correct_when_raw_wrong"] = int(((predictions[name]==labels)&(predictions["raw"]!=labels)).sum())
        rows[name]["wrong_when_raw_correct"] = int(((predictions[name]!=labels)&(predictions["raw"]==labels)).sum())
    assert rows["raw"]["correct"] == {71:2014,137:2045,263:2031}[seed]
    assert rows["frozen_physical_last"]["correct"] == {71:1335,137:1288,263:1318}[seed]
    return dict(seed=seed, rows=rows, decoding=run["decoding"], synthetic=run["synthetic"])


if __name__ == "__main__":
    p=argparse.ArgumentParser()
    p.add_argument("root",type=Path);p.add_argument("output",type=Path)
    args=p.parse_args()
    seeds=[compare(args.root,seed) for seed in (71,137,263)]
    mean={k:{m:float(np.mean([s["rows"][k][m] for s in seeds])) for m in ("nll","accuracy")}
          for k in seeds[0]["rows"]}
    payload=dict(held_utterances=2200,official_held_speakers=22,seeds=seeds,mean=mean)
    args.output.write_text(json.dumps(payload,indent=2,allow_nan=False)+"\n")
    print(json.dumps(mean,indent=2))
