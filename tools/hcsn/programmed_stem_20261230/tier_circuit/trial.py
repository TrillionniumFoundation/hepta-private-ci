"""Preregistered development comparison. No other natural-language inputs are read."""
import argparse
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from circuit import (HERE, ROOT, P, PROTOCOL, PARAMETERS, COMMIT, ARMS, source,
                     reference, np, compact, forward, materialize, digest, require)

sys.path.insert(0, str(ROOT/"intent_stream"))
from verify import read_validation, MODEL, TASKS, drive
from benchmark import static_batch
from intent_control.transformer import transformer
from tier_check.audit import by_length
from tier_check.zero_gate import protect


def source_ids():
    names = ["circuit.py", "synthetic.py", "SYNTHETIC.json", "trial.py",
             "../tier_check/audit.py", "../tier_check/zero_gate.py", "../intent_stream/verify.py",
             "../intent_stream/benchmark.py", "../intent_field/field.py", "../intent_field/WEIGHTS.json",
             "../tier_intent/run.py", "../tier_intent/compile.py", "../intent_control/transformer.py",
             "../stem.py", "../hia_theta.py"]
    return {f: digest((HERE/f).read_bytes()) for f in names}


def load(folder):
    rows = read_validation(folder)
    raw = [drive(text, MODEL) for text, _ in rows]
    actual = np.array([label for _, label in rows])
    require(list(TASKS)==P["tasks"] and len(raw)==700 and sum(map(len, raw))==6414)
    return raw, actual


def grade(y, p, ref):
    data = {}
    for arm, q, old in zip(("parent", "both"), p, ref):
        changed = q != old
        data[arm] = dict(correct=int(sum(y==q)), abstain=int(sum(q<0)),
                         by_class=np.bincount(y[y==q], minlength=7).tolist(),
                         changed_vs_plain=int(sum(changed)),
                         new_correct=int(sum((y==q) & changed)),
                         regressions=int(sum((y==old) & changed)),
                         predictions=digest(q.tobytes()))
    return data


def evaluate(repo, data, tier):
    ids = source_ids()
    synthetic = json.loads((HERE/"SYNTHETIC.json").read_bytes())
    require(synthetic["compiler"]==ids["circuit.py"] and synthetic["protocol"]==PROTOCOL
            and synthetic["parameters"]==PARAMETERS and synthetic["program"]==ids["synthetic.py"])
    raw, y = load(data)
    x, groups = reference.pack(raw)
    physical, ideal, verification = {}, {}, {}
    with TemporaryDirectory(dir=HERE) as tmp:
        folder = Path(tmp)
        prog, store = source.sources(repo, folder)
        for arm in ARMS:
            if tier == "smoke" or arm == "full":
                path = folder/arm
                if arm == "reset_context":
                    path = folder/"full"
                    manifest = verification["full"]["model"]
                else:
                    cfg, manifest = materialize(prog, store, tier, path, arm)
                actual, log = forward(store, cfg, path, x, groups, arm=="reset_context")
                if tier == "smoke" and arm != "reset_context":
                    alt, inspect = reference.forward(store, cfg, path, x, groups)
                    require(actual.tobytes()==alt.tobytes() and log["all_heads"]==inspect["all_outputs"])
                if tier == "smoke":
                    require(manifest["payloads"]==synthetic["arms"][arm]["payloads"], "synthetic payload mismatch")
                verification[arm] = {"model":manifest, "forward":log}
                physical[arm] = actual
            ideal[arm] = compact(x, groups, cfg, arm)
    threshold = 1.e-4 if tier == "smoke" else 1.e-3
    for arm, values in physical.items():
        distance = float(np.abs(values-ideal[arm]).max())
        verification[arm].update(token_error=distance, tolerance=threshold, numerical_pass=distance<threshold)
    # Controls are F64 projections for the larger width. Also report the same F64
    # completion for the fully connected arm, so controls are comparable in kind.
    tokens = {k: physical.get(k, ideal[k]) for k in ARMS}
    tokens["compact_same"] = ideal["full"]
    tokens["compact_plain"] = reference.compact(x, groups)
    if tier == "smoke":
        for k in ARMS[1:]:
            tokens[k+"_ideal"] = ideal[k]
    metrics, candidate, calls, predicted = {}, {}, {}, {}
    for key, token in tokens.items():
        candidate[key], calls[key] = by_length(token, groups)
    candidate["static"] = np.vstack([static_batch(row) for row in raw])
    candidate["transformer"] = np.vstack([transformer(row) for row in raw])
    require(set(P["arms"]) <= set(candidate), "missing preregistered arm")
    before = {}
    for name, pool in candidate.items():
        before[name] = reference.classify(pool, raw)
        predicted[name] = protect(tier, raw, before[name])
    for name, decisions in predicted.items():
        row = grade(y, decisions, predicted["compact_plain"])
        row.update(protected_changes=int(np.sum(before[name]!=decisions)),
                   pooled_error_vs_full=float(np.max(abs(candidate[name]-candidate["full"]))),
                   hia_calls=calls.get(name, 0),
                   kind=("dense" if name in physical else
                         "closed form" if name in tokens else "external control"))
        if name in tokens:
            row.update(token_error_vs_full=float(np.max(abs(tokens[name]-physical["full"]))))
        metrics[name] = row
    required = ["write_off", "read_off", "mismatch", "reset_context", "compact_plain"]
    def beats(main, arms):
        return all(metrics[main][h]["correct"]>metrics[k][h]["correct"]
                   for h in ("parent", "both") for k in arms)
    projected = [(k+"_ideal" if k+"_ideal" in metrics else k) for k in required]
    validity = all(v["numerical_pass"] for v in verification.values())
    gate = dict(numeric=validity,
                internal_benefit=validity and beats("full", required),
                low_dimensional_benefit=beats("compact_same", projected),
                external_advantage=validity and beats("full", ["static", "transformer"]),
                exceeds_same_math=validity and beats("full", ["compact_same"]),
                size_advantage_established=False)
    return dict(protocol=PROTOCOL, protocol_commit=COMMIT, parameters=PARAMETERS, source=ids, tier=tier,
                rows=len(y), tokens=len(x), tasks=TASKS, verification=verification, grades=metrics,
                gate=gate, authority="DENY_ALL", executed=False)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("repo", type=Path)
    p.add_argument("data", type=Path)
    p.add_argument("tier", choices=P["presets"])
    p.add_argument("--save", type=Path)
    args = p.parse_args()
    result = evaluate(args.repo, args.data, args.tier)
    encoded = json.dumps(result, sort_keys=True, allow_nan=False, indent=2)+"\n"
    if args.save:
        with args.save.open("x") as f:
            f.write(encoded)
    else:
        require((HERE/(args.tier.upper()+".json")).read_text()==encoded, "saved replay")
    print(args.tier, result["gate"])
