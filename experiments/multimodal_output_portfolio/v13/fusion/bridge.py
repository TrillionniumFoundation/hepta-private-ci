"""Use V12's archived learner, decoder and anchor bundle, without re-fitting on evaluation."""
import base64
import io
import json
import subprocess
import sys
import tempfile
from pathlib import Path
import numpy as np
from fusion import V12, Solver, execute

with tempfile.TemporaryDirectory() as d:
    for name, flags in [("positive_arm",[]),("positive_policy",["--stop"])]:
        Path(d,name+".py").write_bytes(subprocess.check_output(
            [sys.executable,"-B",str(V12/"joint"/"repair.py"),*flags]))
    sys.path.insert(0,d)
    from portable import load, train, torch, DEFAULT
    from experiment import qualities
    sys.path.remove(d)

WIDTH = [32,32,36,108]
MISSING = 64


@torch.no_grad()
def encode(model, m, raw):
    obs = [torch.zeros((len(raw),d)) for d in WIDTH]
    obs[m] = torch.as_tensor(raw,dtype=torch.float32)
    if obs[m].shape != (len(raw),WIDTH[m]) or not obs[m].isfinite().all():
        raise ValueError("malformed sensor")
    return model.network.net(obs,model.network.tables).double().softmax(1).numpy()


def signal(model, m, raw):
    sym = encode(model,m,raw).argmax(1)
    sym[(np.asarray(raw)==0).all(1)] = MISSING
    return sym


def kernel(model, m, draws=512, seed=7813010):
    """Finite readout law estimated from learned anchors and the benchmark noise model."""
    with np.load(io.BytesIO(base64.b64decode(json.loads(DEFAULT.read_text())["arrays"])),
                 allow_pickle=False) as data:
        centers = data[f"anchors{m}"]
    rng = np.random.default_rng(seed+m)
    draws_per_block = 32
    if draws < 1:
        raise ValueError("draws")
    counts = np.zeros((64,64))
    for i in range(0,draws,draws_per_block):
        y = np.tile(np.arange(64), min(draws-i,draws_per_block))
        obs = centers[y] + rng.normal(size=(len(y),WIDTH[m])) * rng.uniform(.03,.45,(len(y),1))
        sym = signal(model,m,obs)
        np.add.at(counts,(y,sym),1)
    # One pseudocount distributed uniformly over the 64 visible symbols.
    return np.c_[.85*(counts+1/64)/(draws+1),np.full(64,.15)]


def token_classes(model):
    text = next(model.decoder.tiers()).reshape(3,64,4,8)
    tokens = text[:,:,0].argmax(-1)
    if not (tokens == tokens[0]).all():
        raise ValueError("hard first token is not stable across exits")
    if not np.array_equal(tokens[0],np.arange(64)//16):
        raise ValueError("unexpected code to token mapping")
    return tokens[0]


def start_policy(model,p,law,locked,optimize_opening,fees):
    from opening import best_draft
    if np.shape(law)!=(64,65):
        raise ValueError("expected 64 visible symbols plus missing")
    args = p,law,model.cost,token_classes(model),[locked]
    code = best_draft(*args,**fees)[0] if optimize_opening else None
    return Solver(*args,code=code,**fees)


def run_one(model, m, initial, t, delayed_reader, law, attempt, locked=False, optimize_opening=False, guard=None, **fees):
    """Supply an eager input and a callable returning a delayed raw measurement."""
    if m == t or m not in range(4) or t not in range(4):
        raise ValueError("expected two distinct sensors")
    p = encode(model,m,np.asarray(initial)[None])
    solver = start_policy(model,p,law,locked,optimize_opening,fees)
    def read():
        return int(signal(model,t,np.asarray(delayed_reader())[None])[0])
    return execute(solver.pre(),0,int(solver.code[0]),model.decoder,attempt,read,locked,65,guard=guard)


def actual_scores(model):
    targets = [q.double().numpy() for q in train.dictionary("cpu")[1]]
    u,_,decoded = qualities(list(model.decoder.tiers()),targets)
    if not (decoded == np.arange(64)).all():
        raise ArithmeticError("full semantic recovery no longer valid")
    return np.exp(-2*u)


if __name__ == "__main__":
    torch.set_num_threads(1)
    g = load(None)
    print(token_classes(g))
    print(actual_scores(g).shape)
    for m in range(4):
        print(m,kernel(g,m,64).trace())
