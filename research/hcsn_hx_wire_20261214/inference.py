"""Score one or more feature sequences with the retained seed-13 checkpoints."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import numpy as np
from scipy.special import softmax
import flow

HERE = Path(__file__).resolve().parent


def classify(domain, x):
    stats = json.loads((HERE / "checkpoints/preprocess.json").read_text())[domain]
    path = HERE / "checkpoints" / f"{domain}_13_hx.npz"
    if sha256(path.read_bytes()).hexdigest() != stats["sha256"]:
        raise ValueError("checkpoint digest")
    with np.load(path,allow_pickle=False) as source:
        params = dict(source)
    x = np.asarray(x, dtype=np.float64)
    if x.ndim == 2:
        x = x[None]
    if x.ndim != 3 or list(x.shape[1:]) != stats["shape"] or not np.isfinite(x).all():
        raise ValueError(f"expected finite {domain} features [N,T,D] with T,D={stats['shape']}")
    normalized = (x - np.array(stats["mean"])) / np.array(stats["scale"])
    logits,_,_,diag = flow.run("hx",params,normalized)
    return logits,diag["wire"]


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("domain",choices=["audio","digits"])
    p.add_argument("features",type=Path,help="npy containing row pixels or six-frame audio features")
    a = p.parse_args()
    scores, messages = classify(a.domain,np.load(a.features,allow_pickle=False))
    print(json.dumps({"classes":scores.argmax(1).tolist(),"probabilities":softmax(scores,axis=1).tolist(),
                      "boundary_shape":list(messages.shape)},allow_nan=False))
