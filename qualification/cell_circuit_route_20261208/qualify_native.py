#!/usr/bin/env python3
"""Real two-process Circuit execution and failure controls; no learning claim."""

import copy
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import time

from native_inference_port import action_contract_schema

Q = 1 << 24


def head(name, weights):
    return {"cell_id": name, "input_width": 2, "action_width": 2,
            "weights_q24": weights + [0] * 4, "bias_q24": [0, 0, 0, 0], "abstain_threshold_q24": Q}


def fixture():
    values = [[Q, 0], [0, Q], [Q, Q], [0, 0], [1, 0], [0, 1], [8 * Q, Q], [Q, 8 * Q], [Q, 0]]
    return {"profile": "hepta.native.cell-circuit.v1", "encoder_identity": "qualification-typed-identity-v1",
            "generation": 1, "input_schema": "qualification-two-exact-q24-coordinates-v1",
            "output_schema": action_contract_schema(("A", "B")), "minimum_margin_q24": 1,
            "router": head("cell:router", [Q, 0, 0, Q]), "abstain_edge": "route:abstain",
            "branches": [{"edge_id": "route:a", "head": head("cell:a", [Q, 0, 0, 0])},
                         {"edge_id": "route:b", "head": head("cell:b", [0, 0, 0, Q])}],
            "cases": [{"request_id": f"qualification:case:{i}", "features_q24": x} for i, x in enumerate(values)]}


def database(output):
    for path in output.rglob("*"):
        if path.is_file():
            with path.open("rb") as file:
                if file.read(16) != b"SQLite format 3\0":
                    continue
            with sqlite3.connect(str(path)) as db:
                if db.execute("SELECT 1 FROM sqlite_master WHERE name='circuit_v2_runs'").fetchone():
                    return path
    raise AssertionError("native Circuit database missing")


def state(output):
    with sqlite3.connect(str(database(output))) as db:
        return {"runs": db.execute("SELECT run_id,state FROM circuit_v2_runs ORDER BY run_id").fetchall(),
                "activations": db.execute("SELECT run_id,activation_id,node_id,state FROM circuit_v2_activations ORDER BY run_id,activation_id").fetchall()}


def main():
    if len(sys.argv) != 3:
        raise SystemExit("usage: qualify_native.py native-binary fresh-evidence-directory")
    binary, root = map(lambda x: Path(x).resolve(), sys.argv[1:])
    root.mkdir(parents=True, exist_ok=False)
    runs = []

    def write_profile(name, value):
        path = root / (name + ".json")
        path.write_text(json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n")
        return path

    def invoke(label, phase, profile, output, expected):
        command = [str(binary), phase, str(profile), str(output)]
        start = time.perf_counter_ns()
        cpu = os.times()
        with (root / (label + ".stdout")).open("xb") as out, (root / (label + ".stderr")).open("xb") as err:
            process = subprocess.Popen(command, stdout=out, stderr=err)
            code = process.wait(timeout=120)
        end = os.times()
        entry = {"label": label, "pid": process.pid, "command": command, "exit": code,
                 "wall_ns": time.perf_counter_ns() - start,
                 "children_cpu_seconds": end.children_user + end.children_system - cpu.children_user - cpu.children_system,
                 "expected_success": expected}
        runs.append(entry)
        (root / "PROCESS_RECEIPTS.json").write_text(json.dumps(runs, indent=2) + "\n")
        if (code == 0) != expected:
            raise AssertionError(f"unexpected {label} result {code}: {(root / (label + '.stderr')).read_text()}")
        return (root / (label + ".stderr")).read_text()

    base = fixture()
    profile = write_profile("fixture", base)
    output = root / "positive"
    invoke("positive-prepare", "prepare", profile, output, True)
    prepared = state(output)
    assert len(prepared["runs"]) == 9
    assert sum(x[3] == "ready" for x in prepared["activations"]) == 9
    invoke("positive-resume", "resume", profile, output, True)
    completed = state(output)
    assert len(completed["runs"]) == 16 and len(completed["activations"]) == 39
    assert all(x[3] == "completed" for x in completed["activations"])
    assert sum(x[1] == "abstained" for x in completed["runs"]) == 2
    before = [json.loads(x) for x in (output / "prepare.jsonl").read_text().splitlines()]
    after = [json.loads(x) for x in (output / "resume.jsonl").read_text().splitlines()]
    assert sum(x["child_evaluations"] for x in before) == 0
    assert sum(x["child_evaluations"] for x in after) == 7
    assert all(x["recovered_exact_decision"] for x in after)
    assert before[0]["router_logits_q24"] == before[8]["router_logits_q24"]
    assert before[0]["decision_digest"] != before[8]["decision_digest"]
    # Remove only our report-file exclusivity gate; the native terminal-run gate
    # must independently reject redispatch before a second child calculation.
    (output / "resume.jsonl").rename(output / "resume.first.jsonl")
    error = invoke("completed-repeat", "resume", profile, output, False)
    assert "terminal Circuit V2 run cannot be claimed" in error
    assert state(output) == completed

    tampered = copy.deepcopy(base)
    tampered["router"]["weights_q24"][0] += 1
    changed_profile = write_profile("changed-profile", tampered)
    error = invoke("changed-profile-recovery", "resume", changed_profile, output, False)
    assert "frozen profile changed before recovery" in error
    assert state(output) == completed

    one = copy.deepcopy(base)
    one["cases"] = one["cases"][:1]
    one_profile = write_profile("one", one)
    altered = root / "altered-ledger"
    invoke("altered-prepare", "prepare", one_profile, altered, True)
    with sqlite3.connect(str(database(altered))) as db:
        payload = json.loads(db.execute("SELECT completion_json FROM circuit_v2_activations WHERE activation_id=1").fetchone()[0])
        payload["selected_edge_id"] = "route:b"
        payload["decision_receipt"]["selected_edge_id"] = "route:b"
        db.execute("UPDATE circuit_v2_activations SET completion_json=? WHERE activation_id=1", (json.dumps(payload),))
    altered_state = state(altered)
    error = invoke("altered-resume", "resume", one_profile, altered, False)
    assert "recomputed route differs from committed native decision" in error
    assert state(altered) == altered_state

    invalid_child = copy.deepcopy(one)
    invalid_child["branches"][1]["head"]["weights_q24"][:4] = [8 * Q] * 4
    invalid_child["cases"][0]["features_q24"] = [8 * Q, Q]
    unselected_profile = write_profile("unselected-invalid-child", invalid_child)
    unselected = root / "unselected-invalid-child"
    invoke("unselected-prepare", "prepare", unselected_profile, unselected, True)
    invoke("unselected-resume", "resume", unselected_profile, unselected, True)
    assert len(state(unselected)["runs"]) == 2
    invalid_child["cases"][0]["features_q24"] = [Q, 8 * Q]
    selected_profile = write_profile("selected-invalid-child", invalid_child)
    selected = root / "selected-invalid-child"
    invoke("selected-prepare", "prepare", selected_profile, selected, True)
    error = invoke("selected-resume", "resume", selected_profile, selected, False)
    assert "OutputRangeViolation" in error
    pending = state(selected)
    assert len(pending["runs"]) == 2 and all(x[1] == "running" for x in pending["runs"])
    assert sum(x[3] == "claimed" for x in pending["activations"]) == 2

    # This is a separately declared utility-routing profile. The strict-margin
    # profile above still abstains on the same ties. Candidate order is frozen.
    greedy = copy.deepcopy(base)
    greedy["selection_rule"] = "first_maximum"
    greedy["minimum_margin_q24"] = 0
    greedy["output_schema"] = action_contract_schema(("A", "B"), "first_maximum", 0)
    greedy["cases"] = greedy["cases"][2:4]
    greedy_profile = write_profile("greedy-ties", greedy)
    greedy_output = root / "greedy-ties"
    invoke("greedy-prepare", "prepare", greedy_profile, greedy_output, True)
    invoke("greedy-resume", "resume", greedy_profile, greedy_output, True)
    greedy_rows = [json.loads(x) for x in (greedy_output / "resume.jsonl").read_text().splitlines()]
    assert all(x["selected_edge"] == "route:a" for x in greedy_rows)
    assert sum(x["child_evaluations"] for x in greedy_rows) == 2
    greedy_state = state(greedy_output)
    assert len(greedy_state["runs"]) == 4
    assert all(x[1] == "succeeded" for x in greedy_state["runs"])

    summary = {"status": "passed", "binary_sha256": hashlib.sha256(binary.read_bytes()).hexdigest(),
               "positive_qualification_rows": 9, "unique_positive_feature_vectors": 8,
               "positive_native_router_evaluations_across_two_processes": 18,
               "positive_native_child_evaluations": 7, "positive_native_circuit_runs": 16,
               "positive_completed_activations": 39,
               "separate_greedy_tie_rows": 2, "separate_greedy_child_evaluations": 2,
               "controls": ["completed redispatch refused", "profile substitution refused",
                            "persisted decision substitution refused", "unselected failing child not executed",
                            "selected failing child remains incomplete"],
               "prepared_state": prepared, "completed_state": completed, "failed_child_state": pending,
               "production_authority_claimed": False, "learning_utility_claimed": False,
               "fresh_encoder_forwards": 0, "processes": runs}
    (root / "QUALIFICATION.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps({k: v for k, v in summary.items() if k not in ["processes", "prepared_state", "completed_state", "failed_child_state"]}))


if __name__ == "__main__":
    main()
