"""Frozen contracts for one independent observation validation; no fitting API."""
import hashlib
import io
import json
import math
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
FIELDS_SHA = "b8b2231e129099fe51d1b8320aa10b37bef7b3b32fd7faf8a6a9b8973c9c5ade"
SEED_BASE, PAIRS, BOOTSTRAPS = 67010000, 128, 2000
BOOTSTRAP_BASE = 68000000
SCENARIOS = (
    ("static_iid", "static", 64, .65, 0., ()),
    ("markov_iid", "markov", 64, .8, .125, ()),
    ("forced_iid", "forced", 64, .8, 0., (48,)),
    ("static_long_shift", "static", 128, .6, 0., ()),
    ("markov_high_hazard", "markov", 64, .8, .25, ()),
    ("double_switch", "forced", 96, .8, 0., (32, 80)),
)
OWN_FILES = ("__init__.py", "contract.py", "run.py", "verify.py", "execute.py",
             "PROTOCOL_ZH.md", "SOURCE_MANIFEST.json")
MODES = ("erase_fast", "erase_slow", "erase_both", "reset_belief", "erase_both_reset_belief")
PARENTS = {r:r+"_parent" for r in ("hcsn", "ewma")}
PRIMARY = {r:r+"_posterior" for r in ("hcsn", "ewma")}


def write_json(path, value):
    path = Path(path)
    temporary = path.with_name(path.name+".pending")
    temporary.write_text(json.dumps(value, indent=2, allow_nan=False)+"\n")
    temporary.replace(path)


def fingerprint():
    manifest = json.loads((HERE/"SOURCE_MANIFEST.json").read_text())
    result = {}
    for item in manifest["dependencies"]:
        actual = hashlib.sha256((ROOT/item["path"]).read_bytes()).hexdigest()
        if actual != item["sha256"]:
            raise ValueError("Frozen source changed: "+item["path"])
        result[item["path"]] = actual
    for name in OWN_FILES:
        result[str((HERE/name).relative_to(ROOT))] = hashlib.sha256((HERE/name).read_bytes()).hexdigest()
    return result


def load_fields(path):
    raw = Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != FIELDS_SHA:
        raise ValueError("The admitted field archive changed")
    result = {}
    with np.load(io.BytesIO(raw), allow_pickle=False) as data:
        if set(data.files) != {r+s for r in ("hcsn", "ewma") for s in ("_prior", "_posterior_probe")}:
            raise ValueError("Exactly two parents and two admitted fields required")
        for name in data.files:
            a = np.array(data[name], copy=True)
            if a.dtype != np.dtype("<f4") or a.shape != (2,48) or not np.isfinite(a).all():
                raise ValueError("Finite stored two-by-48 F32 field required")
            if not np.array_equal(a[0], -a[1]):
                raise ValueError("Stored field must remain centered")
            a.flags.writeable = False
            result[name] = a
    return result


def score(field, h):
    values = np.asarray(h, dtype=np.float64) @ field.astype(np.float64).T
    return float(values[1]-values[0])


def joint(bayes):
    mass = np.exp(bayes.log_weights)
    mass /= mass.sum()
    q = np.stack((mass*np.exp(-np.logaddexp(0.,-bayes.log_odds)),
                  mass*np.exp(-np.logaddexp(0.,bayes.log_odds))), axis=1).reshape(24)
    if not np.isfinite(q).all() or np.any(q<=0) or abs(float(q.sum())-1)>1e-12:
        raise ValueError("Finite interior posterior required")
    return q


def comparisons(methods):
    pairs = []
    for name in methods:
        if name in PARENTS.values():
            continue
        if "_posterior_" in name:
            base = PRIMARY[name.split("_",1)[0]]
        else:
            base = PARENTS["ewma" if name.startswith("ewma") else "hcsn"]
        pairs.append((name,base))
    pairs += [(PRIMARY[r], base) for r in PRIMARY for base in ("unknown_bayes","known_process_bayes")]
    pairs.append(("hcsn_posterior","ewma_posterior"))
    return pairs


def summarize(rows, scenario_index):
    labels = np.asarray([r["label"] for r in rows])
    methods = sorted(rows[0]["scores"])
    predictions = {m:np.asarray([r["scores"][m]>0 for r in rows])*2-1 for m in methods}
    correct = {m:predictions[m]==labels for m in methods}
    indices = np.random.Generator(np.random.PCG64(BOOTSTRAP_BASE+scenario_index)).integers(
        PAIRS,size=(BOOTSTRAPS,PAIRS))
    result = dict(independent_pairs=PAIRS, episodes=2*PAIRS, methods={}, comparisons={})
    for m in methods:
        result["methods"][m] = dict(correct=int(correct[m].sum()),accuracy=float(correct[m].mean()),
            zero_scores=sum(r["scores"][m]==0 for r in rows))
    for name, base in comparisons(methods):
        a,b = correct[name],correct[base]
        delta = (a.astype(float)-b.astype(float)).reshape(PAIRS,2).mean(axis=1)
        mean = float(delta.mean())
        radius = math.sqrt(2*math.log(40)/PAIRS)
        simultaneous = math.sqrt(2*math.log(480)/PAIRS)
        result["comparisons"][name+"__vs__"+base] = dict(
            repairs=int(np.sum(~b&a)), regressions=int(np.sum(b&~a)),
            both_correct=int(np.sum(b&a)), both_wrong=int(np.sum(~b&~a)),
            mean_accuracy_change=mean, paired_accuracy_change=delta.tolist(),
            descriptive_bootstrap_95=np.quantile(delta[indices].mean(axis=1),(.025,.975),method="linear").tolist(),
            pointwise_hoeffding_95=[max(-1.,mean-radius),min(1.,mean+radius)],
            simultaneous_primary_12_hoeffding_95=(
                [max(-1.,mean-simultaneous),min(1.,mean+simultaneous)]
                if (name,base) in [(PRIMARY[r],PARENTS[r]) for r in PRIMARY] else None))
    b = np.asarray([r["scores"]["unknown_bayes"] for r in rows])
    result["bank_model_disagreement_penalty"] = {
        PRIMARY[r]:float(np.mean(abs(b)*(predictions[PRIMARY[r]]!=predictions["unknown_bayes"]))) for r in PRIMARY}
    return result
