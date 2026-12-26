"""Check stored tables, regenerate blind prompts and independently rescore edits."""
import csv
import hashlib
import json
from pathlib import Path
from statistics import mean

import blind
import paired
import weight_only

ROOT = Path(__file__).resolve().parent


def verify_round(prefix, payload, score):
    record = json.loads((ROOT / f"{prefix}_result.json").read_text())
    answers = (ROOT / f"{prefix}_answers.json").read_bytes()
    prompt = "mod3" if prefix == "blind" else prefix
    assert (ROOT / "prompts" / f"{prompt}.txt").read_bytes() == payload
    assert hashlib.sha256(payload).hexdigest() == record["prompt_sha256"]
    assert hashlib.sha256(answers).hexdigest() == record["answers_sha256"]
    rows = score(json.loads(answers))
    assert rows == record["rows"]
    repaired = [r for r in rows if r["injected"] in {"in", "out", "dead", "swap"}]
    control = [r for r in rows if r not in repaired]
    return dict(repaired=sum(r["passed"] and r["coordinate_match"] for r in repaired),
                repair_cases=len(repaired), abstained=sum(r["changed"] == 0 for r in control),
                control_cases=len(control))


def blind_rounds():
    original = list(blind.cases())
    p, info = paired.batch()
    w, details, labels = weight_only.reorder()

    def last(answers):
        rows = paired.check(w, details, answers)
        for row in rows:
            row["paired_run"] = labels[row["case"]]
            del row["p1_unseen"]
        return rows

    pure = weight_only.render(w)
    assert not any(line.startswith(b"[") for line in pure.splitlines())
    return {
        "blind": verify_round("blind", blind.prompt(original).encode(),
                              lambda a: blind.score(original, a)),
        "paired": verify_round("paired", paired.render(p), lambda a: paired.check(p, info, a)),
        "weight_only": verify_round("weight_only", pure, last),
    }


def tables():
    summary = {}
    for file, n in [("results", 180), ("joint", 180), ("budget", 384), ("fwsp", 54)]:
        with (ROOT / (file + ".csv")).open() as f:
            rows = list(csv.DictReader(f))
        seen = set()
        groups = {}
        for r in rows:
            method = r.get("method", r.get("policy"))
            case = r["seed"], r["fault"], method
            assert case not in seen
            seen.add(case)
            assert int(r["passed"]) == (float(r["full_accuracy"]) >= .99)
            if "dense" not in method:
                assert int(r["changed"]) <= 40
            if method == "hard":
                assert float(r["drift"]) <= 1e-7
            if file == "budget" and method in ("extended", "random", "ranked", "unconditioned"):
                assert int(r["diagnostic_ops"]) == (1 if r["fault"] == "intact" else 561)
            label = "single" if r["fault"] in ("in", "out", "swap", "dead") else r["fault"]
            groups.setdefault((label, method), []).append(r)
        assert len(seen) == n
        summary[file] = {f"{label}/{method}": dict(
            trials=len(rows), passed=sum(int(r["passed"]) for r in rows),
            mean_unseen=mean(float(r["unseen_accuracy"]) for r in rows))
            for (label, method), rows in sorted(groups.items())}
    return summary


if __name__ == "__main__":
    report = dict(agents=blind_rounds(), tables=tables())
    print(json.dumps(report, indent=2))
