"""Read archived arrays/bytes only; never import a model or execute an operator."""
import hashlib
import json
from pathlib import Path
import sys

import numpy as np


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def array(value):
    return np.frombuffer(bytes.fromhex(value["hex"]), dtype=value["dtype"]).reshape(value["shape"])


def main():
    root = Path(sys.argv[1]).resolve()
    source = root / "cloud/originals/source"
    results = source / "results"
    plan = json.loads((source / "PLAN.json").read_text())
    manifest = json.loads((source / "PRE_EXECUTION_SOURCE_MANIFEST.json").read_text())
    report = json.loads((results / "report.json").read_text())
    bootstrap = json.loads((root / "cloud/originals/bootstrap.json").read_text())
    assert report["plan_sha256"] == sha((source / "PLAN.json").read_bytes()) == "c5b20bc8f51f0f80ba31087c5681170dd340e488f4aa75bf03985f9a9d59bee5"
    assert sha((source / "PRE_EXECUTION_SOURCE_MANIFEST.json").read_bytes()) == "aabf6f68ce5180bddad315a94b6efe87a30c234139c8b6ebcfae31a70e74d986"
    for name, value in manifest["files"].items():
        raw = (source / name).read_bytes()
        assert sha(raw) == value["sha256"] and raw == (root / name).read_bytes(), name
    artifacts = json.loads((results / "ARTIFACT_MANIFEST.json").read_text())
    actual_paths = {str(p.relative_to(results)) for p in results.rglob("*") if p.is_file() and p.name != "ARTIFACT_MANIFEST.json"}
    assert actual_paths == set(artifacts)
    for name, value in artifacts.items():
        raw = (results / name).read_bytes()
        assert sha(raw) == value["sha256"] and len(raw) == value["bytes"], name
    assert sha((results / "report.json").read_bytes()) == bootstrap["report_sha256"]
    assert bootstrap["attempted_campaigns"] == bootstrap["completed_campaigns"] == 1
    assert bootstrap["returncode"] == 0 and not bootstrap["automatic_retry"]
    assert (root / "cloud/originals/experiment.stderr").read_bytes() == b""
    assert report["attempted_cases"] == report["completed_cases"] == report["passed_cases"] == len(plan["cases"]) == 2
    assert report["all_checks_passed"] and report["counts_complete"] and report["counts_pass"] and report["refusal_cases_pass"]
    assert report["observed_optimizer_steps"] == report["new_independent_tasks"] == 0
    totals = json.loads(json.dumps(report["parent_calls"]))
    checks, refusals, worker_pids = [], [], []
    for spec, row in zip(plan["cases"], report["cases"], strict=True):
        assert row["id"] == spec["id"] and row["passed"] and row["completed"]
        directory = results / spec["id"]
        fixtures = source / "fixtures" / spec["id"]
        child = json.loads((directory / "worker-result.json").read_text())
        assert child == row["child"] and child["passed"]
        worker_pids.append(child["pid"])
        process = json.loads((directory / "worker-process.json").read_text())
        request_raw = (directory / "worker-request.json").read_bytes()
        request = json.loads(request_raw)
        assert process["exit_code"] == 0 and process["command"][-1] == sha(request_raw)
        assert process["command"][2] == "worker" and (directory / "worker.stderr").read_bytes() == b""
        for name, key in [("step2.snapshot", "step2_sha256"), ("terminal_pending.snapshot", "pending_sha256"), ("taught.snapshot", "taught_sha256"), ("immediate.proposal", "proposal_sha256")]:
            assert sha((directory / name).read_bytes()) == request[key]
        for step in (3, 4, 5):
            assert (directory / f"parent_step{step:03}.snapshot").read_bytes() == (directory / f"worker_step{step:03}.snapshot").read_bytes()
        step2 = json.loads((directory / "step2.snapshot").read_text())
        with np.load(fixtures / "trace-prefix.npz", allow_pickle=False) as old:
            for key, old_key in (("h", "t001_state"), ("e", "t001_compressed")):
                assert np.allclose(array(step2[key]), old[old_key], atol=plan["tolerances"]["bptt_atol"], rtol=plan["tolerances"]["bptt_rtol"])
        terminal = json.loads((directory / "terminal_pending.snapshot").read_text())
        late = json.loads((directory / "worker_late_pending.snapshot").read_text())
        assert terminal["ordinal"] == 5 and late["ordinal"] == 7 and terminal["phase"] == late["phase"] == "pending"
        assert terminal["ticket_hex"] == late["ticket_hex"]
        ticket_raw = bytes.fromhex(terminal["ticket_hex"])
        ticket = json.loads(ticket_raw)
        assert sha(ticket_raw) == request["ticket_digest"] and ticket["identity"] == spec["identity"]
        assert ticket["objective"] == spec["objective"] and ticket["rows"] == spec["row_ids"]
        assert ticket["h"] == terminal["h"] and ticket["e"] == terminal["e"]
        immediate = (directory / "immediate.proposal").read_bytes()
        assert immediate == (directory / "delayed.proposal").read_bytes()
        proposal = json.loads(immediate)
        assert proposal["terminal_ordinal"] == 5 and proposal["ticket_digest"] == request["ticket_digest"]
        old_result = json.loads((fixtures / "result.json").read_text())
        vector = np.array([array(proposal["gradients"][name])[tuple(index)] for name, index in old_result["coordinates"]])
        with np.load(fixtures / "gradients.npz", allow_pickle=False) as prior:
            tol = plan["tolerances"]
            assert np.allclose(vector, prior["bptt"], atol=tol["bptt_atol"], rtol=tol["bptt_rtol"])
            assert all(np.allclose(vector, row, atol=tol["fd_atol"], rtol=tol["fd_rtol"]) for row in prior["finite_difference"])
            checks.append({"case": spec["id"], "coordinates": len(vector), "archived_fd_grid_count": len(prior["finite_difference"]), "max_abs_vs_archived_bptt": float(np.max(np.abs(vector-prior["bptt"]))), "max_abs_vs_archived_fd": float(np.max(np.abs(vector-prior["finite_difference"]))), "proposal_bytes_equal": True, "pending_ticket_bytes_equal": True})
        for name, events in child["calls"].items():
            for event, count in events.items():
                totals[name][event] += count
        refusals.extend(row["negatives"] + child["negatives"])
        assert all(item["remains_pending"] and item["real_method_calls"] == 0 for item in row["pending_checks"])
    assert len(set(worker_pids)) == 2
    assert totals == report["calls"]
    for name, count in plan["budget"]["expected_source_calls"].items():
        assert totals[name]["attempted"] == totals[name]["returned"] == count
        assert totals[name]["nonnull_returned"] == (0 if name == "__init__" else count)
    assert sorted(row["id"] for row in refusals) == sorted(plan["refusal_cases"])
    assert all(row["state_unchanged"] and row["real_method_calls"] == 0 for row in refusals)
    outcome = {"schema": "hepta.diag-lifecycle.readback-qa.v1", "all_checks_passed": True, "frozen_files_verified": len(manifest["files"]), "result_artifacts_verified": len(artifacts), "checks": checks, "observed_worker_pids": worker_pids, "refusals_verified": len(refusals), "calls": totals, "scope": "Independent byte/array/log inspection only; zero model import, construction, operator, backward, optimizer or finite-difference execution"}
    raw = (json.dumps(outcome, indent=2, allow_nan=False) + "\n").encode()
    with (root / "QA.json").open("xb") as stream:
        stream.write(raw)
    print(raw.decode(), end="")


if __name__ == "__main__":
    main()
