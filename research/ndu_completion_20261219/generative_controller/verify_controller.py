"""Information separation, retained costs, budgeting and strict metric compatibility."""
import copy
import json
from fractions import Fraction as F
from pathlib import Path
import subprocess
import sys
import tempfile

import freeze_decisions as freeze
import score_decisions as score

HERE = Path(__file__).resolve().parent
PILOT = HERE.parent/"generative_text_pilot"


def fixture():
    inputs = json.loads((PILOT/"INPUTS.json").read_text())
    plan = json.loads((PILOT/"PLAN.json").read_text())
    rows, attempts = [], []
    for packet in inputs["packets"]:
        i, damaged = packet["packet_index"], packet["damaged_text"]
        options = (damaged, damaged.replace("_", "x"), "z"+damaged[1:], "é"*len(damaged), damaged+" extra")
        previous = None
        for action, raw in (("initial", options[i % 5]), ("refine", damaged.replace("_", "x"))):
            cleaned, projected, observable, _ = freeze.observe(raw, damaged)
            n = (40 if i % 3 == 0 else 12) if action == "initial" else 8
            row = {"packet_index": i, "action": action, "raw_text": raw, "raw_text_sha256": freeze.sha(raw.encode()),
                   "cleaned": cleaned, "known_projected": projected, "observable": observable,
                   "prompt": freeze.prompt(damaged, previous), "seed": (2026121900 if action == "initial" else 2026122000)+i,
                   "input_token_count": 100+i, "output_token_count": n, "output_token_ids": [5]*(n-1)+[151645],
                   "effective_eos_token_ids": [151643, 151645], "eos_observed": True,
                   "generation_call_wall_seconds": (0.2 if action == "initial" else 0.5)+i/100,
                   "cuda_event_span_milliseconds": 100+i}
            rows.append(row)
            attempts.append({"packet_index": i, "action": action, "seed": row["seed"],
                             "dispatch_intent_recorded": True, "synchronized_completed": True, "output_retained": True})
            previous = cleaned
    outputs = {"complete": True, "target_content_received": False, "records": rows}
    runtime = {"passed": True, "target_bytes_received": 0, "model_training_calls": 0, "source_sha256": "0"*64,
               "plan": plan, "wall_seconds": 99.0, "generation_attempts": attempts, "dispatch_intents": 32,
               "synchronized_completed_calls": 32, "output_retained_calls": 32, "uncertain_physical_call_count": 0}
    digest = freeze.sha(json.dumps(outputs).encode())
    fixed = {"outputs_fixed": True, "model_calls": 32, "outputs_sha256": digest, "source_sha256": "0"*64, "target_content_received": False}
    return inputs, outputs, runtime, fixed, digest


def verify():
    args = fixture()
    inputs, outputs, runtime, fixed, digest = args
    result = freeze.build(*args)
    checks = []
    def check(name, condition):
        assert condition, name
        checks.append(name)
    check("all frozen policies retained", len(result["policies"]) == 11)
    check("actual full batch charged", result["actual_batch"]["all_recorded_call_cost"]["call_count"] == 32)
    check("initial prefix retains initial cost", all(r["trace_cost"]["call_count"] == 1 for r in result["policies"]["initial/cleaned"]))
    check("refinement retains both call costs", all(r["trace_cost"]["call_count"] == 2 for r in result["policies"]["refine/cleaned"]))
    check("copy is separately labelled empty prefix", all(r["prefix_actions"] == [] and r["trace_cost"]["call_count"] == 0 for r in result["policies"]["input_copy"]))
    for i in range(16):
        expected_constraint = "refine" if i % 5 in (2, 3, 4) else "initial"
        expected_unknown = "refine" if i % 5 != 1 else "initial"
        expected_budget = expected_unknown if i % 3 != 0 else "initial"
        check("constraint gate "+str(i), result["policies"]["constraint_gate/cleaned"][i]["selected_action"] == expected_constraint)
        check("unknown gate "+str(i), result["policies"]["constraint_or_unknown_gate/cleaned"][i]["selected_action"] == expected_unknown)
        check("token reserve "+str(i), result["policies"]["constraint_or_unknown_token96/cleaned"][i]["selected_action"] == expected_budget)
    check("actual selected token budget", all(r["trace_cost"]["output_token_count"] <= 96 for r in result["policies"]["constraint_or_unknown_token96/cleaned"]))
    changed = copy.deepcopy(args)
    for row in changed[1]["records"]:
        if row["action"] == "refine":
            row["raw_text"] = "unknown future"
            row["raw_text_sha256"] = freeze.sha(row["raw_text"].encode())
            values = freeze.observe(row["raw_text"], inputs["packets"][row["packet_index"]]["damaged_text"])
            row["cleaned"], row["known_projected"], row["observable"] = values[:3]
            row["generation_call_wall_seconds"] += 123
    changed_result = freeze.build(*changed)
    actions = lambda item: {k: [r["selected_action"] for r in rows] for k, rows in item["policies"].items()}
    check("future payload and cost cannot change selection", actions(result) == actions(changed_result))
    failures = []
    mutations = [
        ("unknown physical effect", lambda a: a[2].update(uncertain_physical_call_count=1)),
        ("failed runtime", lambda a: a[2].update(passed=False)),
        ("missing branch", lambda a: a[1]["records"].pop()),
        ("bad response hash", lambda a: a[1]["records"][0].update(raw_text_sha256="0"*64)),
        ("unobserved refine conditioning", lambda a: a[1]["records"][1].update(prompt="projected predecessor")),
        ("token bound violation", lambda a: a[1]["records"][0].update(output_token_count=65)),
        ("unknown completion", lambda a: a[2]["generation_attempts"][0].update(synchronized_completed=False)),
        ("forged observable", lambda a: a[1]["records"][0]["observable"].update(known_violations=999)),
        ("negative measured time", lambda a: a[1]["records"][0].update(generation_call_wall_seconds=-1)),
        ("nonfinite measured time", lambda a: a[1]["records"][0].update(generation_call_wall_seconds=float("nan"))),
        ("target receipt", lambda a: a[2].update(target_bytes_received=1)),
        ("changed model revision", lambda a: a[2]["plan"]["model"].update(revision="other")),
    ]
    for name, mutate in mutations:
        altered = copy.deepcopy(args)
        mutate(altered)
        try:
            freeze.build(*altered)
        except (ValueError, KeyError) as error:
            failures.append({"case": name, "rejected": True, "reason": str(error)})
        else:
            raise AssertionError("accepted "+name)
    # Known-byte correctness does not imply semantic completion; both targets preserve identical observations.
    targets = lambda char: {"packets": [{"packet_index": p["packet_index"], "target_text": p["damaged_text"].replace("_", char)} for p in inputs["packets"]]}
    scored_x = score.evaluate(result, targets("x"))
    scored_y = score.evaluate(result, targets("y"))
    check("alternative hidden targets change quality", scored_x["policies"] != scored_y["policies"])
    check("score never changes frozen choices", actions(result) == actions(freeze.build(*args)))
    m = score.text_metrics("a"*64, "ax", "a_")
    check("long UTF8 legacy contract remains zero", m["legacy_text_valid"] is False and m["legacy_byte_edit_quality"] == "0")
    unicode_m = score.text_metrics("aé", "ax", "a_")
    check("byte metric is separate from codepoint metric", unicode_m["legacy_byte_edit_quality"] == "1/3" and unicode_m["unicode_character_edit_quality"] == "1/2")
    check("known constraint independent of hidden accuracy", score.text_metrics("ay", "ax", "a_")["known_character_accuracy"] == "1")
    check("CE deterministic translation", F(score.ce([F(3, 4)], [2], F(1, 8))) == F(1, 2))
    numeric = {"fixture": {i: [F(1), F(1, 2), F(3, 4)] for i in range(16)}}
    joint = score.evaluate(result, targets("x"), numeric)
    check("all numeric comparator paths scored", "joint/fixture" in joint["policies"]["refine/cleaned"]["groups"]["all_development"]["empirical_ce_rho_1"])
    # Exercise the actual two-process serialization boundary, not only in-memory functions.
    with tempfile.TemporaryDirectory(prefix="ndu-controller-check-") as directory:
        base = Path(directory)
        (base/"inputs.json").write_bytes((PILOT/"INPUTS.json").read_bytes())
        freeze.write(base/"outputs.json", outputs)
        fixed_file = dict(fixed, outputs_sha256=freeze.sha((base/"outputs.json").read_bytes()))
        for name, value in (("runtime", runtime), ("fixed", fixed_file), ("targets", targets("x"))):
            freeze.write(base/(name+".json"), value)
        command = [sys.executable, str(HERE/"freeze_decisions.py")]
        for name in ("inputs", "outputs", "runtime", "fixed"):
            command += ["--"+name, str(base/(name+".json"))]
        command += ["--out", str(base/"selection")]
        subprocess.run(command, check=True, capture_output=True, text=True)
        decision_path = base/"selection"/"DECISIONS.json"
        before = freeze.sha(decision_path.read_bytes())
        subprocess.run([sys.executable, str(HERE/"score_decisions.py"), "--decisions", str(decision_path),
                        "--fixed", str(base/"selection"/"DECISIONS_FIXED_BEFORE_SCORING.json"),
                        "--targets", str(base/"targets.json"), "--out", str(base/"scores.json")], check=True, capture_output=True, text=True)
        check("CLI scorer cannot mutate selected payloads", before == freeze.sha(decision_path.read_bytes()))
        check("CLI target-read order marker", json.loads((base/"scores.json").read_text())["targets_read_after_decision_identity_checked"] is True)
    return {"schema": "hepta.ndu.controller-functional-verification.v1", "passed": True,
            "positive_checks": len(checks), "checks": checks, "rejections": failures,
            "synthetic_packets": 16, "synthetic_generation_rows": 32, "real_gpu_calls": 0,
            "synthetic_fixture_is_scientific_model_result": False,
            "source_sha256": {p.name: freeze.sha(p.read_bytes()) for p in
                              (HERE/"freeze_decisions.py", HERE/"score_decisions.py", Path(__file__))}}


if __name__ == "__main__":
    result = verify()
    freeze.write(HERE/"verification_results.json", result)
    print({"passed": result["passed"], "positive_checks": result["positive_checks"], "rejected_invalid_records": len(result["rejections"])})
