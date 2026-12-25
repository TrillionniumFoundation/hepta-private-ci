"""Verify anonymous interventions and evaluate transport on independent chart changes."""
import argparse
import json
from collections import Counter
from transport import (HERE, Path, States, T, anonymous, match_ops, np, render, sha,
                       transfer, transform)

HASH = "d4a83780225184b6861c5dc5d24f83885856bd468be8b29b3e502c8929a8112c"
METHODS = ("raw_delta", "orthogonal", "linear", "refactor")
ALLOWED = [["H"], ["R"], ["H", "R"], ["KEEP"], ["REJECT"], ["BIND"]]


def decide(pin, evidence):
    # Recompute from the public, rounded measurements only.
    if pin == "?":
        return ["BIND"]
    state = np.array(evidence[:4]).reshape(2, 2) <= T
    if np.any(state.sum(1) != 1):
        return ["REJECT"]
    return [name for name, stale in zip("HR", ~state[:, int(pin == "Y")]) if stale] or ["KEEP"]


def evaluate(data, current, source, target, act):
    return {method: data.evaluate(*data.preview(
        transfer(current, source, data.models[target], act, method)), target)
        for method in METHODS}


def checks(data):
    text = (HERE / "versions.txt").read_bytes()
    assert sha(text) == HASH and render(data.issue()) == text
    answers = (HERE / "versions_answers.json").read_bytes()
    selected = json.loads(answers)
    table = text.decode().splitlines()[-len(anonymous()):]
    results, binding = [], []
    seen = Counter()
    for ans, row, (code, (pin, layout, mode)) in zip(selected, table, anonymous().items(), strict=True):
        key, target, *vals = row.split()
        vals = list(map(float, vals))
        assert key == code == ans["id"] and target == pin and set(ans) == {"id", "ops"}
        plan = ans["ops"]
        assert plan in ALLOWED
        predicted = decide(pin, vals)
        m, path = data.case(layout, mode)
        exact = data.evidence(m, path)
        assert exact == vals
        truth = match_ops(pin, exact)
        assert predicted == truth
        rec = dict(id=code, proposed=plan, expected=truth, correct=plan == truth,
                   solver=predicted, condition=float(np.linalg.cond(transform(mode)["1"])))
        if pin == "?":
            rec["kind"] = "unbound"
            targets = [match_ops(v, exact) for v in ("X", "Y")]
            assert targets[0] != targets[1]
            binding.append(dict(id=code, under_X=targets[0], under_Y=targets[1]))
        elif truth == ["KEEP"]:
            rec["kind"] = "equivalent"
            rec["unmodified"] = data.evaluate(m, path, pin)
            assert rec["unmodified"]["accepted"]
        elif truth == ["REJECT"]:
            rec["kind"] = "outside"
        else:
            rec["kind"] = "migrate"
            assert truth == [layer for layer, tag in zip("HR", layout) if tag != pin]
            rec["before"] = data.evaluate(m, path, pin)
            if plan in ALLOWED[:3]:
                source = {k: data.models[layout[int(k[0] == "3")]][k] for k in m}
                rec["after"] = evaluate(data, m, source, pin, plan)
        results.append(rec)
        seen[rec["kind"]] += 1
    revised = [r for r in results if r["kind"] == "migrate"]
    return dict(prompt_sha256=HASH, answer_sha256=sha(answers), counts=seen,
                agent_correct=sum(r["correct"] for r in results),
                rule_correct=sum(r["solver"] == r["expected"] for r in results),
                transport_passes={key: sum(r["after"][key]["accepted"] for r in revised)
                                  for key in METHODS},
                unbound_counterfactuals=binding, rows=results)


def independent_sweep(data):
    trials = []
    # Use both X -> Y and Y -> X, even for unstable source charts. Unstable cases
    # remain off-line counterfactuals and would be rejected before migration.
    for src, tgt in (("X", "Y"), ("Y", "X")):
        for mode in ("plain", "stretch", "rotate", "balanced", "mild", "hard", "severe", "extreme"):
            model, path = data.case(src * 2, mode)
            initial = data.evaluate(model, path, src)
            test = evaluate(data, model, data.models[src], tgt, ["H", "R"])
            trials.append(dict(direction=src + tgt, chart=mode, initial=initial,
                               condition=float(np.linalg.cond(transform(mode)["1"])), methods=test))
    totals = {}
    for name, rows in [("all", trials), ("valid_source", [r for r in trials if r["initial"]["accepted"]])]:
        totals[name] = dict(n=len(rows), passes={
            m: sum(r["methods"][m]["accepted"] for r in rows) for m in METHODS})
    return dict(summary=totals, trials=trials)


def main(folder):
    data = States(folder)
    blind, stress = checks(data), independent_sweep(data)
    out = dict(arm=blind, stress=stress, scratch_restores=data.g.restored, tolerance=T)
    (HERE / "versions_result.json").write_text(json.dumps(out, allow_nan=False, indent=2) + "\n")
    print(blind["agent_correct"], blind["rule_correct"], blind["counts"], blind["transport_passes"])
    print(stress["summary"], data.g.restored)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("archive", type=Path)
    main(parser.parse_args().archive)
