"""Export train-only standardization and check both retained checkpoints."""
from pathlib import Path
from hashlib import sha256
import argparse
import json

import numpy as np
from sklearn.datasets import load_digits
from experiment import load_data
import flow
from inference import classify


def export(folder):
    records = {}
    for task in ("digits","audio"):
        if task == "digits":
            x = load_digits().images[:1078]
            query = load_digits().images[1437:]
        else:
            with np.load(folder / "new_cal.npz",allow_pickle=False) as a:
                x = a["x"].astype(float)
            with np.load(folder / "new_test.npz",allow_pickle=False) as a:
                query = a["x"]
        model = Path(f"checkpoints/{task}_13_hx.npz")
        normalized = load_data(task,folder)[2][0]
        records[task] = dict(shape=list(x.shape[1:]),mean=x.mean((0,1)).tolist(),
                             scale=(x.std((0,1))+1e-6).tolist(),sha256=sha256(model.read_bytes()).hexdigest())
        np.testing.assert_array_equal((query-records[task]["mean"])/records[task]["scale"],normalized)
    Path("checkpoints/preprocess.json").write_text(json.dumps(records,indent=2)+"\n")
    for task, q in [("digits",load_digits().images[1437:]),("audio",query)]:
        with np.load(f"checkpoints/{task}_13_hx.npz",allow_pickle=False) as weights:
            y = flow.run("hx",dict(weights),load_data(task,folder)[2][0])[0]
        np.testing.assert_array_equal(classify(task,q)[0],y)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--audio",type=Path,default=Path("../audio"))
    export(ap.parse_args().audio)
