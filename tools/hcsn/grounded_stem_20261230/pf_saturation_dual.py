"""Read-only real Stem replay of the first eight mirrored pairs per condition.

The primary panel lives in the independently frozen pf_saturation.cjs.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np


MASK = (1 << 32) - 1
REPS = ("hcsn", "ewma")
ARMS = ("saturation", "linear", "sum", "cubic")
MODEL = "tools/hcsn/task_edit_20261230_r2/model.py"
SHA = "5271d78e737546038f73feb27693d1cd2df09102d45fa79e86ee27894ab2a599"


def check(condition, message):
    if not condition:
        raise RuntimeError(message)


def words(tag):
    seed = hashlib.sha256(tag.encode()).digest()
    a, b, c, d = (int.from_bytes(seed[i:i+4], "little") for i in range(0, 16, 4))
    check(a | b | c | d, "zero stream")

    def rotate(x, k):
        return ((x << k) | (x >> (32-k))) & MASK
    while True:
        value = rotate((b * 5) & MASK, 7) * 9 & MASK
        t = (b << 9) & MASK
        c ^= a
        d ^= b
        b ^= c
        a ^= d
        c ^= t
        d = rotate(d, 11)
        yield value


def episode(commit, i, j, spec):
    _, n, p, h, changes = spec
    tag = f"pf-saturation-v1/{commit}/{i}/{j}"
    stream = words(tag)
    flips = [next(stream) / 2**32 for _ in range(n)]
    inputs = np.empty((n, 32), dtype=np.float64)
    y = 1
    for t in range(n):
        if t in changes or (t and flips[t] < h):
            y = -y
        inputs[t, 0] = y if next(stream) / 2**32 < p else -y
    distract = words(tag + "/distractors")
    inputs[:, 1:] = np.array([next(distract) / 2**31 - 1. for _ in range(31*n)]).reshape(n, 31)
    return inputs, y


def stored(model, data, commit):
    binding = dict(protocol="pf-saturation-v1", commit=commit, parents=data["fixed"])
    material = {rep+"_"+arm: data["bank"][rep][arm]["w"] for rep in REPS for arm in ARMS}
    payload = model.dumps_fields(material, binding)
    result = model.loads_fields(payload, binding)
    check(sorted(result) == sorted(material), "field keys")
    for name, w in result.items():
        check(np.array_equal(w, np.asarray(material[name], dtype=float)), "not F32")
    return result


def run(root, commit, data):
    check(hashlib.sha256((root/MODEL).read_bytes()).hexdigest() == SHA, "unpinned task model")
    check(commit == data["namespace"] == data["slice"]["namespace"], "commit mismatch")
    frozen = json.loads(Path(__file__).with_name("pf_saturation_check.json").read_bytes())
    check(data["scenes"] == frozen["scenes"], "frozen scenes")
    for rep in REPS:
        for arm in ARMS:
            check(data["bank"][rep][arm]["w"] == frozen["bank"][rep][arm]["w"], "frozen F32")
        check(np.max(np.abs(np.array(data["bank"][rep]["scale"])
                            - frozen["bank"][rep]["scale"])) < 1e-14, "clock scale")
    check(data["slice"]["N"] == 8, "unfixed prefix size")
    example = words("test")
    check([next(example) for _ in range(6)] == [2201614437,1370285562,2222320052,
                                               1842227055,2226658765,3550518130], "stream")
    sys.path.insert(0, str(root.resolve()))
    from tools.hcsn.task_edit_20261230_r2 import model as m
    cells = m.CLOCK.load_cells()
    check({name: c.identity for name, c in cells.items()} == data["fixed"], "identity")
    fields = stored(m, data, commit)
    norms = {}
    authored = {}
    for rep in REPS:
        prior = m.ObservationBank(cells).prior(rep)
        for arm in ARMS:
            name = rep+"_"+arm
            authored[name] = float(np.linalg.norm(fields[name].astype(float)-prior.astype(float)))
            stored_prior=prior.astype("<f4").astype(float)
            norms[name]=float(np.linalg.norm(fields[name].astype(float)-stored_prior))
            check(max(authored[name],norms[name])<=12,"authored and F32 budget")
            check(abs(norms[name] - data["bank"][rep][arm]["storedNorm"]) < 1e-10, "field norm")
    checks, calls, rows = [], 0, 0
    for i, scene in enumerate(data["scenes"]):
        expected = data["slice"]["results"][i]
        check(expected["name"] == scene[0], "scenario")
        correct, peak, small, drift = {}, [float("inf")]*2, [0, 0], [0., 0.]
        for j in range(8):
            pattern, label = episode(commit, i, j, scene)
            for sign in (1, -1):
                inputs = pattern.copy()
                inputs[:, 0] *= sign
                bank = m.ObservationBank(cells)
                for x in inputs:
                    bank.observe(x)
                result = bank.terminal(ablate=True)
                check(result["core_calls"] == 2*len(pattern) + 4, "core calls")
                calls += result["core_calls"]
                rows += 1
                predictions = {}
                for k, rep in enumerate(REPS):
                    h = result[rep]
                    for arm in ARMS:
                        name = rep+"_"+arm
                        predictions[name] = float(m.score(fields[name], h))
                    predictions[rep+"_fast"] = float(h[0])
                    predictions[rep+"_slow"] = float(h[2])
                    field = fields[rep+"_saturation"]
                    if rep == "hcsn":
                        ablated = result["ablations"]
                    else:
                        ablated = {}
                        for key, ids in (("erase_fast", [0, 1]), ("erase_slow", [2, 3]),
                                         ("erase_both", [0, 1, 2, 3])):
                            v = h[:4].copy()
                            v[ids] = 0.
                            ablated[key] = m.features(v)
                    for key, z in ablated.items():
                        name = rep+"_"+("clear" if key == "erase_both" else key)
                        predictions[name] = float(m.score(field, z))
                    score = predictions[rep+"_saturation"]
                    F, S = data["bank"][rep]["scale"]
                    f, s = h[0]/F, h[2]/S
                    raw = (f + 32*s*s*(f+s))/512
                    drift[k] = max(drift[k], abs(float(raw-score)))
                    peak[k] = min(peak[k], abs(score))
                    small[k] += int(abs(score) <= 1e-6)
                for our, old in (("clock", "clock_gate"), ("bayes", "unknown_bayes"),
                                 ("last", "last"), ("majority", "majority"), ("zero", "uniform")):
                    predictions[our] = result["baselines"][old]
                check(len(predictions) == 23, "method count")
                for key, s in predictions.items():
                    check(np.isfinite(s), "score")
                    correct[key] = correct.get(key, 0) + int((1 if s > 0 else -1) == sign*label)
        for key, c in correct.items():
            check(c == expected["scores"][key]["correct"], (scene[0], key, c))
        for k in range(2):
            ref = expected["margin"][k]
            check(abs(peak[k] - ref["min"]) < 1e-11, "minimum margin")
            check(small[k] == ref["small"] and abs(drift[k]-ref["drift"]) < 1e-11, "rounding")
        checks.append(dict(name=scene[0], correct=correct, peakDrift=drift,
                           minAbs=peak, small=small))
    return dict(commit=commit, numpy=np.__version__, python=sys.version,
                coreCalls=calls, episodes=rows, norms=norms, authored=authored,
                fieldHashes={name: m.field_hash(w) for name, w in fields.items()},
                scope="first 8 mirrored pairs of each condition; 23 consumers", results=checks)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("root", type=Path)
    cli.add_argument("commit")
    cli.add_argument("result", type=Path)
    args = cli.parse_args()
    print(json.dumps(run(args.root, args.commit, json.loads(args.result.read_bytes())),
                     indent=2, sort_keys=True, allow_nan=False))
