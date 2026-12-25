"""Recompute aggregate prompts, apply sealed proposals, then verify untouched days."""
import argparse
import json
from pathlib import Path

from experiment import (ACTIONS, GAUGE, HERE, INVERSE, TOL, Data, anonymize, draw,
                        metrics, np, sha)

SEALED = "1f4d2afcc7f7120b0f3f8665864c0ce52722c8e9700627dd339547d08d3f75fb"
CHOICES = {"KEEP", "REJECT", "JOIN", *ACTIONS}


def validate(obj, ids):
    if not isinstance(obj, list) or len(obj) != len(ids):
        raise ValueError("one proposal per anonymous case")
    decisions = {}
    for code, answer in zip(ids, obj, strict=True):
        if set(answer) != {"id", "ops"} or answer["id"] != code:
            raise ValueError("case set or order changed")
        ops = answer["ops"]
        if not isinstance(ops, list) or not 1 <= len(ops) <= 2 or not set(ops) <= CHOICES:
            raise ValueError("invalid action")
        if len(ops) == 2 and ({"KEEP", "REJECT"} & set(ops) or ops[0][0] == ops[1][0]):
            raise ValueError("incompatible actions")
        decisions[code] = sorted(ops)
    return decisions


def labels(faults):
    change = [k for k in faults if k not in GAUGE]
    if not change:
        return "healthy", ["KEEP"]
    if any(k not in INVERSE for k in change):
        return "unsupported", ["REJECT"]
    return ("single" if len(change) == 1 else "joint"), sorted(INVERSE[k] for k in change)


def analytic(obs, mask=None):
    # Only the displayed (rounded) aggregate probes are used. The cosine-law
    # coefficient tests direction, a different measurement from raw factor drift.
    out = ["JOIN"] if obs[2] > 0 and mask != "join" else []
    for j, name in enumerate("HRKV"):
        if mask == name:
            continue
        d, n = obs[3 + 2 * j:5 + 2 * j]
        gain = (n * n + 1 - d * d) / 2
        if abs(n * n - gain * gain) > 1e-4:
            return ["REJECT"]
        if abs(gain - 1) < 1e-4:
            continue
        candidates = [op for op, mult in ACTIONS.items()
                      if op.startswith(name) and abs(mult * gain - 1) < 1e-4]
        if not candidates:
            return ["REJECT"]
        out += candidates
    if len(out) > 2 or (not out and max(obs[-3:]) > 0):
        return ["REJECT"]
    return sorted(out) or ["KEEP"]


def factor_alerts(obs):
    # Conservative no-write baseline based on raw LoRA difference flags alone.
    return ["REJECT"] if any(obs[:2]) else ["KEEP"]


def active_path(graph, trial):
    """Roll two rights per hour and restore the four-slot ordering including gaps."""
    schedule = np.zeros((len(np.unique(graph.day)) * 40, 3), dtype=int)
    best = np.argmax(np.concatenate([np.zeros((len(graph.ids), 2, 1)),
                                     trial["adv"]], axis=-1), axis=-1)
    schedule[graph.ids, 1:] = best
    first = int(np.unique(graph.day[graph.test]).size)
    schedule = schedule[-first * 40:].reshape(-1, 4, 3)
    rights = np.full(len(schedule), 2)
    out = []
    for slot in range(4):
        action = schedule[np.arange(len(schedule)), slot, rights]
        out.append(action)
        rights -= action != 0
        assert np.all(rights >= 0)
    return np.array(out).T


def quality(graph, trial):
    ref, ix = graph.base_path, graph.test
    keys = ("hp", "rp", "kp", "vp", "logits", "q", "adv")
    delta = {key: metrics(trial[key][ix], ref[key][ix])[0] for key in keys}
    delta["join"] = float(np.mean(trial["ids"][ix] != ref["ids"][ix]))
    effective = max(metrics(trial[k], ref[k])[0] for k in ("hidden", "row"))
    dmax = max(effective, max(delta.values()))
    switches = int(np.count_nonzero(active_path(graph, trial) != active_path(graph, ref)))
    return {"max_relative_drift": dmax, "action_changes": switches,
            "advantage_drift": delta["adv"], "logit_drift": delta["logits"],
            "posterior_drift": delta["q"], "restored": dmax <= TOL and switches == 0}


def summarize(records):
    out = {}
    for group in ("healthy", "single", "joint", "unsupported", "repairable", "all"):
        rows = [r for r in records if group == "all" or r["group"] == group or
                (group == "repairable" and r["group"] in ("single", "joint"))]
        out[group] = dict(n=len(rows), correct=sum(r["correct"] for r in rows),
                          exact_blocks=sum(r["exact_blocks"] for r in rows),
                          restored=sum(r["after"]["restored"] for r in rows),
                          attempts=sum(r["attempted_edit"] for r in rows),
                          rejected=sum(r["proposal"] == ["REJECT"] for r in rows),
                          rolled_back_by_gate=sum(r["attempted_edit"] and not r["gate"]
                                                  for r in rows))
    return out


def run(folder, answer_path):
    cases = anonymize()
    graph = Data(folder)
    raw_answers = answer_path.read_bytes()
    proposed = validate(json.loads(raw_answers), cases)
    obs, original = {}, {}
    for key, faults in cases.items():
        trial = graph.trials(faults)
        obs[key] = graph.observe(trial, graph.diag)
        original[key] = quality(graph, trial)
    if sha(draw(obs)) != SEALED or sha((HERE / "task.txt").read_bytes()) != SEALED:
        raise ValueError("prompt or rounded diagnostics differ from sealed arm")
    plans = {
        "agent": proposed,
        "aggregate_solver": {key: analytic(vec) for key, vec in obs.items()},
        "factor_alert": {key: factor_alerts(vec) for key, vec in obs.items()},
        "always_keep": {key: ["KEEP"] for key in cases},
        **{"omit_" + mask: {key: analytic(vec, mask) for key, vec in obs.items()}
           for mask in ("H", "R", "K", "V", "join")},
    }
    result = {}
    for name, selected in plans.items():
        records = []
        for key, faults in cases.items():
            group, truth = labels(faults)
            chosen = selected[key]
            edit = chosen not in (["KEEP"], ["REJECT"])
            outcome = quality(graph, graph.trials(faults, chosen)) if edit else original[key]
            exact = chosen == truth
            block_ids = lambda a: sorted(k if k in ("KEEP", "REJECT") else k[0] for k in a)
            records.append(dict(id=key, group=group, proposal=chosen, target=truth,
                                attempted_edit=edit, gate=edit and outcome["restored"],
                                exact_blocks=block_ids(chosen) == block_ids(truth),
                                correct=exact and (truth == ["REJECT"] or outcome["restored"]),
                                before=original[key], after=outcome))
        result[name] = dict(summary=summarize(records))
        if name in ("agent", "aggregate_solver"):
            result[name]["arms"] = records
    assert result["aggregate_solver"]["summary"]["all"]["correct"] == len(cases)
    report = dict(
        task_sha256=SEALED, answers_sha256=sha(raw_answers),
        window=dict(diagnostic=len(graph.diag), held=len(graph.test),
                    held_slots=active_path(graph, graph.base_path).size,
                    held_reference_actions=int(np.count_nonzero(active_path(graph, graph.base_path)))),
        restored_scratch_images=graph.restored, baseline_max_logit_error=graph.error,
        baseline_agreement=sum(plans["agent"][key] == plans["aggregate_solver"][key] for key in cases),
        methods=result,
    )
    (HERE / "results.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print("window", report["window"], "images", graph.restored, "error", graph.error)
    print("agent", result["agent"]["summary"])
    for name, val in result.items():
        print(name, val["summary"]["all"]["correct"], "/", len(cases))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("archive", type=Path)
    p.add_argument("answers", type=Path, nargs="?", default=HERE / "answers.json")
    args = p.parse_args()
    run(args.archive, args.answers)
