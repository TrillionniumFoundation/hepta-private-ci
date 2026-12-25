"""Verify immutable readback; never invoke HIA, a model, or a cloud runtime."""
import hashlib
import itertools
import json
from collections import Counter
from pathlib import Path

from floor_actor_contract import (
    INVALID, BudgetSession, consume_word, decode_input, reference_word,
)


def load(path):
    return json.loads(path.read_text())


def verify(root):
    result_root = root / "results"
    retained = result_root / "retained"
    manifest = load(root / "SOURCE_MANIFEST.json")
    for name, identity in manifest["files"].items():
        data = (root / name).read_bytes()
        assert len(data) == identity["bytes"], name
        assert hashlib.sha256(data).hexdigest() == identity["sha256"], name
    artifact_index = load(result_root / "VERIFIED_ARTIFACT_FILES.json")
    for entry in artifact_index:
        data = (result_root / entry["file"]).read_bytes()
        assert len(data) == entry["bytes"], entry["name"]
        assert hashlib.sha256(data).hexdigest() == entry["artifact"]["sha256"]

    measurement = load(retained / "measurements.json")
    evaluation = load(retained / "evaluation.json")
    build = load(retained / "build.json")
    core = load(retained / "candidate_core.json")
    workload = load(root / "WORKLOAD.json")
    assert evaluation["report_complete"] is True
    assert evaluation["planned_workload_complete"] is True
    assert evaluation["termination_confirmed"] is True
    assert evaluation["adopted"] is False
    assert evaluation["outcome"] == measurement["outcome"] == "unchanged"
    assert measurement["planned_cases"] == len(measurement["observations"]) == 256
    assert measurement["planned_workload_complete"] is True
    assert measurement["baseline_artifact"] == measurement["candidate_artifact"]
    assert evaluation["candidate_artifact"] == build["native_artifact"]
    assert evaluation["candidate_core_sha256"] == evaluation["baseline_core_sha256"]
    assert len(core["functions"]) == 1
    assert len(core["functions"][0]["blocks"]) == 1
    assert core["functions"][0]["blocks"][0]["term"]["op"] == "ret"
    assert core["functions"][0]["effects"] == []
    core_hash = evaluation["candidate_core_sha256"]
    image_hash = measurement["candidate_artifact"]["sha256"]
    native_calls = vm_calls = 0
    for label in ("baseline", "candidate"):
        native = measurement["native_runs"][label]
        vm = measurement["reference_runs"][label]
        assert native["traps"] == []
        assert native["normal"]["status"] == vm["status"] == "returned"
        for report in (native["normal"]["report"], vm["report"]):
            assert report["complete"] is True
            assert report["planned_cases"] == report["completed_cases"] == 256
            assert report["repetitions"] == 1 and report["warmup"] == 0
            assert len(report["observations"]) == 256
        assert native["normal"]["report"]["artifact_sha256"] == image_hash
        assert vm["report"]["artifact_sha256"] == core_hash
        assert vm["report"]["native_code_executed"] is False
        native_calls += native["normal"]["report"]["measured_calls"]
        vm_calls += vm["report"]["completed_cases"]

    values = Counter()
    exact_native_table = {}
    wrapper_accepted = wrapper_rejected = 0
    for code, row in enumerate(measurement["observations"]):
        assert row["index"] == code and row["arguments"] == [code]
        assert row["function"] == "floor_actor"
        try:
            expected = reference_word(code)
        except ValueError:
            expected = INVALID
        assert workload["cases"][code]["expected"] == {
            "status": "returned", "values": [expected]
        }
        for label in ("baseline", "candidate"):
            native = row[label + "_native"]
            vm = row[label + "_vm"]
            assert native["status"] == vm["status"] == "returned"
            assert native["values"] == vm["values"] == [expected]
            assert native["mismatch"] is False
            assert measurement["native_runs"][label]["normal"]["report"]["observations"][code] == native
            assert measurement["reference_runs"][label]["report"]["observations"][code] == vm
        assert row["baseline_vm"] == row["candidate_vm"]
        exact_native_table[code] = row["candidate_native"]["values"][0]
        values[expected] += 1
        try:
            transition = consume_word(code, exact_native_table[code])
        except ValueError:
            assert expected == INVALID
            wrapper_rejected += 1
        else:
            assert expected != INVALID
            bucket, horizon, budget = decode_input(code)
            assert transition["remaining_budget"] + transition["charged_units"] == budget
            wrapper_accepted += 1
    assert native_calls == vm_calls == 512
    assert wrapper_accepted == 96 and wrapper_rejected == 160
    assert values == Counter({1024: 16, 1312: 30, 1600: 44,
                              49: 1, 50: 1, 337: 1, 338: 1,
                              341: 1, 342: 1, INVALID: 160})

    # A deterministic offline composition of the already observed native
    # transition table. This is not another execution of the ELF or a model.
    costs = Counter()
    max_calls = 0
    for first, second in itertools.product(range(16), repeat=2):
        session = BudgetSession()
        for bucket in (first, second, 0):
            if session.done:
                break
            code = session.issue(bucket)
            session.consume(exact_native_table[code])
        assert session.done and session.charged + session.remaining == 40
        costs[session.charged] += 1
        max_calls = max(max_calls, session.calls)
    assert costs == Counter({4: 224, 22: 28, 40: 4}) and max_calls == 3

    proof = load(retained / "native_proof.json")
    checks = {c["claim"]: c for c in proof["checks"]}
    assert set(checks) == {"encoding_check", "lowering_refinement"}
    for check in checks.values():
        assert check["status"] == "proved"
        assert check["subject"]["native_artifact"] == evaluation["candidate_artifact"]
        assert check["global_safety_proved"] is False
        assert check["execution_authority_granted"] is False
    lower = load(retained / "lowering_refinement_evidence.json")
    assert lower["method"] == "independent_safe_core_machine_validation"
    assert lower["outcome"] == "proved" and lower["deadline_met"] is True
    assert [x["result"] for x in lower["validation"]["obligations"]] == [
        "sat", "unsat", "unsat", "unsat", "unsat"
    ]
    assert lower["validation"]["checker"]["producer_reemission_used"] is False
    return {
        "schema": "hepta.hia.floor-actor-cap40.retained-readback.v2",
        "all_passed": True,
        "readback_only": True,
        "artifact_bytes_verified": len(artifact_index),
        "unique_u8_inputs": 256,
        "native_calls": native_calls,
        "vm_calls": vm_calls,
        "baseline_candidate_same_artifact": True,
        "returned_value_counts_per_run": dict(values),
        "consumer_accepts": wrapper_accepted,
        "consumer_rejects": wrapper_rejected,
        "offline_native_table_path_compositions": 256,
        "offline_path_cost_counts": dict(costs),
        "maximum_decisions": max_calls,
        "all_five_independent_lowering_obligations_passed": True,
        "native_artifact_sha256": image_hash,
        "core_sha256": core_hash,
        "extra_native_or_model_executions": 0,
        "performance_gain_claimed": False,
        "arbitrary_model_optimality_claimed": False,
    }


if __name__ == "__main__":
    root = Path(__file__).resolve().parent
    result = verify(root)
    target = root / "results" / "READBACK_VERIFICATION.json"
    data = json.dumps(result, indent=2, allow_nan=False) + "\n"
    if target.exists() and target.read_text() != data:
        raise RuntimeError("Refusing to overwrite a differing readback result")
    if not target.exists():
        target.write_text(data)
    print(data, end="")
