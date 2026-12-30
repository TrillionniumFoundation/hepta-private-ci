"""One manually assigned Transformer block. Numeric token scores only."""
import argparse
from functools import lru_cache
import json
import math
from pathlib import Path

import numpy as np


CLASSES, D, HEADS, DK, FF, MAX_LENGTH = 7, 24, 3, 8, 21, 512
EPS = 1e-6
SCALE = math.sqrt(DK)
# (dot-product gain, key mass gain, positional gain, output share)
HEAD_PARAMETERS = (
    (1/16, 0.00, 0.14, 0.20),
    (1/64, 0.18, 0.10, 0.35),
    (1/32, 0.55, 0.18, 0.45),
)
HINGES = ((1., .20), (3., .40), (6., .75))
FILE = Path(__file__).resolve().with_name("WEIGHTS.json")


def compile_weights():
    a = {}
    a["input"] = np.zeros((CLASSES, D))
    a["input_bias"] = np.zeros(D)
    a["input_bias"][16:] = [16., -16.]*4
    a["position"] = np.zeros((MAX_LENGTH, D))
    for i in range(MAX_LENGTH):
        x = 3./(3+i)
        a["position"][i, 14:16] = (x, -x)
    for k in ("attention", "feedforward"):
        a[k+"_gamma"] = np.full(D, math.sqrt(2048/D))
        a[k+"_beta"] = np.zeros(D)
    a["qkv"] = np.zeros((D, 3*D))
    a["qkv_bias"] = np.zeros(3*D)
    a["out"] = np.zeros((D, D))
    a["out_bias"] = np.zeros(D)
    a["first"] = np.zeros((D, FF))
    a["first_bias"] = np.zeros(FF)
    a["second"] = np.zeros((FF, D))
    a["second_bias"] = np.zeros(D)
    a["readout"] = np.zeros((D, CLASSES))
    a["readout_bias"] = np.zeros(CLASSES)
    for c in range(CLASSES):
        a["input"][c, c] = a["readout"][c, c] = 1.
        a["input"][c, c+CLASSES] = -1.
        for h, (content, mass, early, share) in enumerate(HEAD_PARAMETERS):
            j = h*DK
            a["qkv"][c, j+c] = 1.
            a["qkv_bias"][j+7] = SCALE
            a["qkv"][c, D+j+c] = SCALE*content
            a["qkv"][c, D+j+7] = mass
            a["qkv"][14, D+j+7] = early
            a["qkv"][c, 2*D+j+c] = 1.
            a["out"][j+c, c] = share
            a["out"][j+c, c+CLASSES] = -share
        for i, (threshold, gain) in enumerate(HINGES):
            j = i*CLASSES+c
            a["first"][c, j] = 1.
            a["first_bias"][j] = -threshold
            a["second"][j, c] = gain
            a["second"][j, c+CLASSES] = -gain
    return a


def serialize(weights):
    fields = {}
    for name, a in sorted(weights.items()):
        v = a.ravel()
        fields[name] = {"shape": list(a.shape),
                        "values": [[int(j), float(v[j])] for j in np.flatnonzero(v)]}
    config = {"dtype": "float64", "order": "C", "fill": 0, "eps": EPS,
              "heads": HEADS, "head_width": DK, "tensors": fields}
    return (json.dumps(config, sort_keys=True, allow_nan=False, separators=(",", ":"))+"\n").encode()


def export(path):
    """Write one independent set of all dense parameter values in sparse JSON form."""
    with Path(path).open("xb") as f:
        f.write(serialize(compile_weights()))


@lru_cache(maxsize=1)
def parameters():
    raw = FILE.read_bytes()
    if raw != serialize(compile_weights()):
        raise ValueError("frozen Transformer weights differ from the analytic program")
    tensors = {}
    for name, spec in json.loads(raw)["tensors"].items():
        a = np.zeros(spec["shape"], dtype=np.float64)
        for j, v in spec["values"]:
            a.flat[j] = v
        a.setflags(write=False)
        tensors[name] = a
    return tensors


def _normalize(x, weights, name):
    u = x - x.mean(axis=1, keepdims=True)
    variance = (u*u).mean(axis=1, keepdims=True)
    return (u/np.sqrt(variance+EPS))*weights[name+"_gamma"] + weights[name+"_beta"]


def _forward(x, w, measure=None):
    """Dense pre-LN MHA and FFN, with an optional operation ledger."""
    n = len(x)
    def tally(name, ops, exp=0, sqrt=0, comparisons=0):
        if measure is not None:
            measure[name] = {"basic": ops, "exp": exp, "sqrt": sqrt, "comparisons": comparisons}

    if not n:
        return np.zeros(CLASSES, dtype=np.float64)
    h = x @ w["input"] + w["input_bias"]
    h += w["position"][:n]
    tally("embedding", 2*n*CLASSES*D+2*n*D)
    z = _normalize(h, w, "attention")
    tally("pre_attention_norm", n*(7*D+1), sqrt=n)
    packed = z @ w["qkv"] + w["qkv_bias"]
    q, k, v = packed.reshape(n, 3, HEADS, DK).transpose(1, 2, 0, 3)
    tally("qkv", 2*n*D*(3*D)+3*n*D)
    attn = q @ k.swapaxes(-1, -2)
    attn /= SCALE
    tally("scaled_scores", 2*HEADS*n*n*DK+HEADS*n*n)
    attn -= attn.max(axis=-1, keepdims=True)
    np.exp(attn, out=attn)
    attn /= attn.sum(axis=-1, keepdims=True)
    tally("softmax", HEADS*n*(3*n-1), exp=HEADS*n*n, comparisons=HEADS*n*(n-1))
    z = (attn @ v).transpose(1, 0, 2).reshape(n, D)
    tally("value_mix", 2*HEADS*n*n*DK)
    del attn, q, k, v, packed
    h += z @ w["out"] + w["out_bias"]
    tally("out_residual", 2*n*D*D+2*n*D)
    z = _normalize(h, w, "feedforward")
    tally("pre_ffn_norm", n*(7*D+1), sqrt=n)
    mid = z @ w["first"] + w["first_bias"]
    np.maximum(mid, 0, out=mid)
    h += mid @ w["second"] + w["second_bias"]
    tally("ffn_residual", 4*n*D*FF+n*FF+2*n*D, comparisons=n*FF)
    y = h.mean(axis=0) @ w["readout"] + w["readout_bias"]
    tally("pool_readout", n*D + 2*D*CLASSES+CLASSES)
    return y


def transformer(scores):
    """(n, 7) finite numeric evidence in [0,16] -> (7,) unnormalized float64.

    A zero-row matrix returns neutral zeros. Text, object arrays and boolean
    values are invalid. This API has no label or raw-text channel.
    """
    a = np.asarray(scores)
    if (a.ndim != 2 or a.shape[1] != CLASSES or len(a) > MAX_LENGTH or
            a.dtype.kind not in "fiu"):
        raise ValueError("expected a numeric matrix with 0..512 rows and seven columns")
    a = np.asarray(a, dtype=np.float64)
    if not np.isfinite(a).all() or (a < 0).any() or (a > 16).any():
        raise ValueError("evidence must be finite and in [0,16]")
    return _forward(a, parameters())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--export", type=Path, required=True)
    export(parser.parse_args().export)
