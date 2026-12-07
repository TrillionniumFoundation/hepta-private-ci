"""Alternative valid programs and a trivial-invalid control for the oracle.

This checks the executable observation mechanism on existing development tasks.
It creates no new confirmation population and fits no predictor parameters.
"""

import argparse
import json
from pathlib import Path

from .model_protocol import digest
from .software_tasks import cases, execute


def alternative_source(case):
    family, p = case["family"], case["parameters"]
    if family == "affine_clip":
        return (f"def solve(x):\n    result = x * {p['a']} + {p['b']}\n"
                f"    if result < {p['lo']}:\n        return {p['lo']}\n"
                f"    if result > {p['hi']}:\n        return {p['hi']}\n    return result\n")
    if family == "interval_count":
        return f"def solve(xs):\n    return len([x for x in xs if not x < {p['lo']} and x < {p['hi']}])\n"
    if family == "stable_unique":
        return ("def solve(xs):\n    result = []\n    seen = set()\n    for x in xs:\n"
                f"        if x not in seen and len(result) < {p['limit']}:\n"
                "            result.append(x)\n            seen.add(x)\n    return result\n")
    if family == "window_sum":
        return ("def solve(xs):\n    result = []\n"
                f"    for end in range({p['width']}, len(xs)+1):\n"
                f"        result.append(sum(xs[end-{p['width']}:end]))\n    return result\n")
    if family == "split_clean":
        return ("def solve(text):\n    result = []\n"
                f"    for field in text.split({p['sep']!r}):\n"
                "        field = field.strip()\n        if field:\n            result.append(field.lower())\n    return result\n")
    if family == "remove_prefix":
        return f"def solve(items):\n    return [s.removeprefix({p['prefix']!r}) for s in items]\n"
    raise ValueError("unknown controlled family")


def qualify(output):
    root = Path(output)
    root.mkdir(parents=True, exist_ok=False)
    groups = {}
    for case in cases("development", 2):
        groups.setdefault(case["source_group"], case)
    records = []
    for case in groups.values():
        for kind, source, expected_error in (("alternative_valid", alternative_source(case), False),
                                              ("trivial_invalid", "def solve(value):\n    return None\n", True)):
            public = {**case["public"], "source": source}
            changed = {**case, "public": public, "task_id": digest(public)}
            outcome = execute(changed)
            records.append(dict(control=kind, source_group=case["source_group"], public=public,
                                expected_goal_error=expected_error, outcome=outcome,
                                passed=outcome["goal_error"] is expected_error))
    (root/"observations.jsonl").write_text("".join(json.dumps(row, sort_keys=True)+"\n" for row in records))
    summary = dict(schema="hepta.software-verifier-controls.v1", source="existing development groups only",
                   actual_child_executions=len(records), accepted_valid=sum(row["passed"] for row in records if row["control"] == "alternative_valid"),
                   rejected_invalid=sum(row["passed"] for row in records if row["control"] == "trivial_invalid"),
                   all_controls_pass=all(row["passed"] for row in records), records_sha256=digest(records),
                   independent_new_confirmation_samples=0)
    (root/"summary.json").write_text(json.dumps(summary, sort_keys=True, indent=2)+"\n")
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output")
    result = qualify(parser.parse_args().output)
    print(json.dumps(result, sort_keys=True))
    raise SystemExit(0 if result["all_controls_pass"] else 1)
