"""Replay full dense states, then compute the seven complete signed heads using HIA."""
import argparse
import json
import tempfile
from pathlib import Path

import numpy as np

from .evaluate import scenarios
from .qualify_hia import build, CompiledGate, require, Q
from .runtime import Reader, FAMILIES, linear
from .program import roles
from ..direct_stem_20261227.program import dct_basis


def qualify(root, patches, size, gate, save):
    inputs = scenarios()[1][-2:, :15].copy()
    at = 6
    calls = gate.dot_calls
    with Reader(root/size) as model:
        identity = model.identity
        h, heads, state = model.forward(inputs)
        _, _, prefix = model.forward(inputs[:, :at])
        suffix, out, terminal = model.forward(inputs[:, at:], prefix)
        diff = lambda a,b: float(abs(a-b).max())
        hdiff = diff(h[:, at:], suffix)
        sdiff = max(diff(a,b) for x,y in zip(state,terminal) for a,b in zip(x,y))
        head_diff = max(diff(heads[k][:, at:], out[k]) for k in FAMILIES)
        require(max(hdiff,sdiff,head_diff) < 2e-5, "resume error")
        keys = h.reshape(-1, model.cfg.width)
        chosen = np.arange(0, len(keys), 3)
        native = {}
        errors = {}
        readouts = {k:model.pair("heads."+k) for k in FAMILIES}
        basis = dct_basis(model.cfg.width)
        with np.load(patches/size/"patch.npz", allow_pickle=False) as patch:
            require(str(patch["parent"]) == identity, "parent mismatch")
            for role in ("CTRL","ACT"):
                w, b = readouts[role]
                w2, _ = roles(basis, role, fee=2.)
                edit = gate.mix(w, w2, gate.cap(Q, Q//2))
                require(np.array_equal(edit, patch["fee_"+role]), "edit identity")
                readouts["fee_"+role] = edit, b
        for name,(weights,bias) in readouts.items():
            actual = np.array([[gate.dot(np.append(x, 1.), np.append(w, b))
                                for w,b in zip(weights,bias)] for x in keys[chosen]])
            target = linear(keys, weights, bias)[chosen]
            native[name] = actual
            errors[name] = diff(actual, target)
            require(errors[name] < 1e-5, "HIA/F32 mismatch")
        # Compare four candidate scores plus an explicit no-op (score 0).
        allowed = inputs.reshape(-1,32)[chosen,12:16].astype(bool)
        actions = {}
        for name in ("ACT", "fee_ACT"):
            def select(scores):
                scores = np.where(allowed, scores, -np.inf)
                return np.argmax(np.column_stack([np.zeros(len(scores)),scores]),axis=1)
            gpu_free = linear(keys, *readouts[name])[chosen]
            require(np.array_equal(select(native[name]),select(gpu_free)), "decision mismatch")
            actions[name] = select(native[name]).tolist()
        np.savez_compressed(save/(size+".npz"), keys=keys[chosen], allowed=allowed,
                            identity=np.array(identity), **native)
        return dict(parent=identity, resume_max=dict(hidden=hdiff,state=sdiff,head=head_diff),
                    width=model.cfg.width, calls=gate.dot_calls-calls,
                    hia_f32_max_abs=errors, actions=actions,
                    note="CPU body, fresh HIA dot over full width including bias. No production owner.")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for a in ["models", "patches", "output"]:
        p.add_argument(a, type=Path)
    p.add_argument("sizes", nargs="+")
    a = p.parse_args()
    a.output.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory() as tmp:
        libs, info = build(tmp)
        gate = CompiledGate(libs)
        (a.output/"compiler.json").write_text(json.dumps(info, indent=2)+"\n")
        for size in a.sizes:
            data = qualify(a.models, a.patches, size, gate, a.output)
            print(size, data["resume_max"], data["calls"], max(data["hia_f32_max_abs"].values()), flush=True)
            (a.output/(size+".json")).write_text(json.dumps(data, indent=2, allow_nan=False)+"\n")
