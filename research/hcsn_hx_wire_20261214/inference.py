"""Score one or more feature sequences with the BP or direct checkpoints."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import numpy as np
from scipy.special import softmax
import flow

HERE = Path(__file__).resolve().parent


DIRECT = {
    "audio": "2699f047b79b5cc6cdb9f39de34a324f2c5e72ab34f64fa2a07878cdb142ebbe",
    "digits": "8d3c1f24a271d153bb82ce195c3f164a9655be95ede48ced716abe3188ecdcbc",
}


def load_checkpoint(domain,method):
    if method=="direct":
        weights = json.loads((HERE/"active_edit.json").read_text())[domain]["weights"]
        payload = json.dumps(weights,sort_keys=True,separators=(",",":")).encode()
        if sha256(payload).hexdigest()!=DIRECT[domain]:
            raise ValueError("direct weight digest")
        return {k:np.asarray(v,dtype=np.float64) for k,v in weights.items()}
    if method!="bp":
        raise ValueError("choose bp or direct")
    stats = json.loads((HERE / "checkpoints/preprocess.json").read_text())[domain]
    path = HERE / "checkpoints" / f"{domain}_13_hx.npz"
    if sha256(path.read_bytes()).hexdigest() != stats["sha256"]:
        raise ValueError("checkpoint digest")
    with np.load(path,allow_pickle=False) as source:
        return dict(source)


def classify(domain, x, *, method="bp"):
    stats = json.loads((HERE / "checkpoints/preprocess.json").read_text())[domain]
    params = load_checkpoint(domain,method)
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
    p.add_argument("--method",choices=("bp","direct"),default="bp")
    a = p.parse_args()
    scores, messages = classify(a.domain,np.load(a.features,allow_pickle=False),method=a.method)
    print(json.dumps({"method":a.method,"classes":scores.argmax(1).tolist(),"probabilities":softmax(scores,axis=1).tolist(),
                      "boundary_shape":list(messages.shape)},allow_nan=False))
