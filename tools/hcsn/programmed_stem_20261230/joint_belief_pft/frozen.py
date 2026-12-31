"""Frozen TRAIN-only DMR reconstruction and exact rank witnesses."""
from pathlib import Path
import hashlib
import json
import sys
import os

ROOT = Path(__file__).resolve().parent
ENGINE = ROOT.parent
WORK = Path(os.environ.get("BELIEF_WORK", ENGINE.parent / "work")).resolve()
PARTS = ENGINE / "joint_belief_parts"
UPSTREAM = WORK / "joint_belief_pft" / "joint_margin_dual.py"
SOURCE = "f5aff438ab086ab6370c2c814fb5eddd190ffc3c9f7f3cd826f5cb30dcc192a2"
PRIME = 2147483647


def check(value, msg="contract mismatch"):
    if not value:
        raise ValueError(msg)


def sha(b):
    return hashlib.sha256(b).hexdigest()


for path, digest in (
    (PARTS / "parts.py", "54f2869be5db61a6ff90da793b3f6995fa1d00ae58720692da23e98cc56f4333"),
    (ENGINE / "joint_belief/inputs.py", "a3b916d32c24d65e43000745e86af91441fb931c460c003b615667d5bb8f3035"),
    (PARTS / "FIELDS.json", "849b488607c24cde55ea0b90a0deb252a5283b3fcd491e6e743bae831d0df67b"),
):
    check(sha(path.read_bytes()) == digest, path.name)

sys.path[:0] = [str(PARTS), str(WORK / "np")]
from parts import training, data, get, np


def tasks():
    _, plans, train, _ = training(WORK / "lp25")
    baseline = json.loads((PARTS / "FIELDS.json").read_bytes())["cases"]
    for name in ("hcsn", "ewma"):
        key = name + "_DMR"
        p, b = train[key], baseline[key]
        check(sha(p["rms"].tobytes()) == b["scales"] and sha(p["H"].tobytes()) == b["design"])
        roles = np.asarray(plans[name]["constraint_roles"])
        chosen = np.flatnonzero(roles == "selected_static_truth")
        old = np.flatnonzero(roles != "selected_static_truth")
        check(chosen.tolist() == [0, 1, 8, 9, 14, 15, 20, 21] and len(old) == 346)
        h, r, y, m = p["H"][p["indices"]], p["rms"], p["y"], p["mu"]
        check(h.shape == (354, 60) and np.min(r) > 0 and np.min(m) > 0)
        check(set(y) == {-1, 1} and np.isfinite(h).all())
        prior = p["prior"]
        check(np.array_equal(prior[0], -prior[1]))
        yield name, dict(h=h, r=r, X=h/r, y=y, labels=(y > 0).astype(int), m=m, roles=roles,
                         prior=prior, W=prior.astype(float)*r, chosen=chosen, old=old,
                         reference=get(b["stored"], "<f4").reshape(2, 60),
                         l1_dual=get(b["dual"], "<f8"))


def exact_minor(h):
    # Reduction of stored dyadic rationals modulo an odd prime.
    # Products and subtractions remain inside signed int64.
    def reduce_scalar(x):
        a, b = float(x).as_integer_ratio()
        return a * pow(b, -1, PRIME) % PRIME

    v = np.array([[reduce_scalar(x) for x in row] for row in h], dtype=np.int64)
    order = np.arange(len(h))
    picks = []
    for j in range(h.shape[1]):
        t = len(picks)
        candidates = np.flatnonzero(v[t:, j])
        if not len(candidates):
            continue
        k = t + int(candidates[0])
        order[[t, k]] = order[[k, t]]
        v[[t, k]] = v[[k, t]]
        picks.append([int(order[t]), j])
        v[t] = (v[t] * pow(int(v[t, j]), -1, PRIME)) % PRIME
        v[t+1:] = (v[t+1:] - v[t+1:, j:j+1]*v[t]) % PRIME
    return picks


def rank_report(p, k):
    h = p["h"][p["old"], k:]
    x = h / p["r"][k:]
    s = np.linalg.svd(x, compute_uv=False)
    picks = exact_minor(h)
    return dict(minor=picks, prime=PRIME, width=x.shape[1], rank_lower=len(picks),
                sigma_min_scaled=float(s[-1]), sigma_max_scaled=float(s[0]),
                rank_scaled_numpy=int(np.linalg.matrix_rank(x)))


if __name__ == "__main__":
    for name, p in tasks():
        for k in (0, 24):
            report = rank_report(p, k)
            report.pop("minor")
            print(name, k, report, flush=True)
