"""One bounded lifecycle campaign; archived BPTT/FD oracles are only read."""

import hashlib
import json
from pathlib import Path
import platform
import resource
import subprocess
import sys
import time
import traceback

import numpy as np

ROOT = Path(__file__).resolve().parent
L = None
NAMES = ("__init__", "initial_state", "_step", "_head", "_coarsened_loss_and_gradient",
         "forward", "loss_and_grads", "fit_step")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write(path, raw):
    with path.open("xb") as stream:
        stream.write(raw)
    return sha(raw)


def write_json(path, value):
    return write(path, (json.dumps(value, indent=2, allow_nan=False) + "\n").encode())


class Profile:
    """Non-mutating code-object entry/return counts for the real source methods."""

    def __init__(self):
        self.codes = {getattr(L.Model, n).__code__: n for n in NAMES}
        self.counts = {n: {"attempted": 0, "returned": 0, "nonnull_returned": 0} for n in NAMES}

    def __call__(self, frame, event, value):
        name = self.codes.get(frame.f_code)
        if name and event == "call":
            self.counts[name]["attempted"] += 1
            if name in ("forward", "loss_and_grads", "fit_step"):
                raise RuntimeError("frozen lifecycle campaign prohibits replay/backward/optimizer")
        if name and event == "return":
            self.counts[name]["returned"] += 1
            self.counts[name]["nonnull_returned"] += value is not None

    def copy(self):
        return json.loads(json.dumps(self.counts))


def load_case(spec):
    directory = ROOT / "fixtures" / spec["id"]
    model = L.Model("diag_ssm", 2, 2, 4, 3, spec["seed"])
    with np.load(directory / "parameters.npz", allow_pickle=False) as params:
        model.params = {name: params[name].copy() for name in params.files}
    assert L.identity(model)[0] == spec["identity"]
    with np.load(directory / "inputs.npz", allow_pickle=False) as values:
        inputs = {name: values[name].copy() for name in values.files}
    return model, inputs


def target_for(spec, inputs):
    return {"evidence_id": spec["objective"]["evidence_id"],
            "allowed": inputs["allowed"].copy(), "weights": inputs["weights"].copy()}


def refuse(label, code, function, trace, profile, rows):
    before, counts = trace.snapshot(), profile.copy()
    try:
        function()
    except L.Refusal as error:
        assert str(error) == code, (label, str(error), code)
    else:
        raise AssertionError("expected refusal missing: " + label)
    assert trace.snapshot() == before and profile.copy() == counts, label
    rows.append({"id": label, "code": code, "state_unchanged": True, "real_method_calls": 0})
    print(json.dumps({"event": "refusal_passed", "id": label, "code": code}), flush=True)


def temporary(model, name, value, function):
    original = model.params[name]
    model.params[name] = value
    try:
        return function()
    finally:
        model.params[name] = original


def damaged(raw, key):
    data = json.loads(raw)
    text = data[key]["hex"]
    data[key]["hex"] = ("1" if text[0] == "0" else "0") + text[1:]
    return L.canonical(data)


def oracle_check(spec, proposal, plan):
    data = json.loads(proposal)
    directory = ROOT / "fixtures" / spec["id"]
    old = json.loads((directory / "result.json").read_text())
    meta = json.loads((directory / "parameters.json").read_text())
    assert set(data["gradients"]) == set(meta)
    gradients = {n: L.unpacked(v, tuple(meta[n]["shape"])) for n, v in data["gradients"].items()}
    vector = np.array([gradients[n][tuple(index)] for n, index in old["coordinates"]])
    with np.load(directory / "gradients.npz", allow_pickle=False) as prior:
        tol = plan["tolerances"]
        assert np.isclose(float.fromhex(data["loss_hex"]), old["loss"], atol=tol["bptt_atol"], rtol=tol["bptt_rtol"])
        assert np.allclose(vector, prior["bptt"], atol=tol["bptt_atol"], rtol=tol["bptt_rtol"])
        assert all(np.allclose(row, vector, atol=tol["fd_atol"], rtol=tol["fd_rtol"])
                   for row in prior["finite_difference"])
        return {"coordinates": len(vector), "max_abs_vs_archived_bptt": float(np.max(np.abs(vector-prior["bptt"]))),
                "max_abs_vs_all_archived_fd": float(np.max(np.abs(vector-prior["finite_difference"]))),
                "all_archived_oracle_checks_passed": True}


def parent_case(spec, plan, profile):
    directory = ROOT / "results" / spec["id"]
    directory.mkdir()
    model, inputs = load_case(spec)
    trace = L.DiagonalDerivativeTrace(model, spec["identity"], spec["sequence"], spec["row_ids"])
    negatives, pending_checks = [], []
    for ordinal in range(2):
        trace.advance(spec["sequence"], ordinal, spec["row_ids"], inputs["x"][:, ordinal])
        write(directory / f"parent_step{ordinal+1:03}.snapshot", trace.snapshot())
    raw2 = trace.snapshot()
    pin2 = write(directory / "step2.snapshot", raw2)
    with np.load(ROOT / "fixtures" / spec["id"] / "trace-prefix.npz", allow_pickle=False) as old:
        tol = plan["tolerances"]
        assert np.allclose(trace.h, old["t001_state"], atol=tol["bptt_atol"], rtol=tol["bptt_rtol"])
        assert np.allclose(trace.e, old["t001_compressed"], atol=tol["bptt_atol"], rtol=tol["bptt_rtol"])
    if spec["negative_fixtures"]:
        invoke = lambda: trace.advance(spec["sequence"], 2, spec["row_ids"], inputs["x"][:, 2])
        restore = lambda raw=raw2, sequence=spec["sequence"]: L.DiagonalDerivativeTrace.restore(
            model, spec["identity"], sequence, spec["row_ids"], raw, pin2)
        cases = [("duplicate_ordinal", "OBSERVATION_ORDER", lambda: trace.advance(spec["sequence"], 1, spec["row_ids"], inputs["x"][:, 2])),
                 ("skipped_ordinal", "OBSERVATION_ORDER", lambda: trace.advance(spec["sequence"], 3, spec["row_ids"], inputs["x"][:, 2])),
                 ("wrong_sequence", "SEQUENCE_ROWS", lambda: trace.advance("wrong", 2, spec["row_ids"], inputs["x"][:, 2])),
                 ("reversed_rows", "SEQUENCE_ROWS", lambda: trace.advance(spec["sequence"], 2, spec["row_ids"][::-1], inputs["x"][:, 2])),
                 ("changed_encoder_on_advance", "MODEL_VERSION", lambda: temporary(model, "Wx", model.params["Wx"] + .125, invoke)),
                 ("changed_encoder_on_restore", "MODEL_VERSION", lambda: temporary(model, "Wx", model.params["Wx"] + .125, restore)),
                 ("wrong_layout", "PARAMETER_LAYOUT", lambda: temporary(model, "Wx", model.params["Wx"].T.copy(), invoke)),
                 ("snapshot_h_digest", "SNAPSHOT_DIGEST", lambda: restore(damaged(raw2, "h"))),
                 ("snapshot_e_digest", "SNAPSHOT_DIGEST", lambda: restore(damaged(raw2, "e"))),
                 ("wrong_restore_sequence", "SNAPSHOT_SEQUENCE", lambda: restore(sequence="wrong"))]
        for label, code, function in cases:
            refuse(label, code, function, trace, profile, negatives)
    for ordinal in range(2, 5):
        trace.advance(spec["sequence"], ordinal, spec["row_ids"], inputs["x"][:, ordinal])
        write(directory / f"parent_step{ordinal+1:03}.snapshot", trace.snapshot())
    action = inputs["action"].copy()
    if spec["negative_fixtures"]:
        refuse("wrong_action_at_freeze", "ACTION_BINDING", lambda: trace.freeze_terminal(spec["objective"], action + 1), trace, profile, negatives)
    ticket = trace.freeze_terminal(spec["objective"], action)
    pending_raw = trace.snapshot()
    pending_pin = write(directory / "terminal_pending.snapshot", pending_raw)
    target = target_for(spec, inputs)
    if spec["negative_fixtures"]:
        action += 1
        assert trace.snapshot() == pending_raw  # Frozen action is copied into immutable ticket bytes.
        wrong_mask = target_for(spec, inputs)
        wrong_mask["allowed"][0] = np.roll(wrong_mask["allowed"][0], 1)
        wrong_weight = target_for(spec, inputs)
        wrong_weight["weights"][0] *= 2
        wrong_id = dict(target, evidence_id="different-target-evidence")
        cases = [("wrong_head_at_teach", "MODEL_VERSION", lambda: temporary(model, "Wy", model.params["Wy"] + .125, lambda: trace.teach(ticket, target))),
                 ("wrong_target_identity", "TARGET_IDENTITY", lambda: trace.teach(ticket, wrong_id)),
                 ("wrong_target_mask", "TARGET_BODY", lambda: trace.teach(ticket, wrong_mask)),
                 ("wrong_target_weight", "TARGET_BODY", lambda: trace.teach(ticket, wrong_weight)),
                 ("wrong_ticket", "TICKET_DIGEST", lambda: trace.teach("0" * 64, target))]
        for label, code, function in cases:
            refuse(label, code, function, trace, profile, negatives)
        incomplete = target_for(spec, inputs)
        incomplete["allowed"][0] = True
        for label, value in [("absent_evidence", None), ("absent_label_body", dict(target, allowed=None)), ("noninformative_row", incomplete)]:
            before, counts = trace.snapshot(), profile.copy()
            assert trace.teach(ticket, value) is None and trace.snapshot() == before and profile.copy() == counts
            pending_checks.append({"id": label, "remains_pending": True, "real_method_calls": 0})
            print(json.dumps({"event": "pending_preserved", "id": label}), flush=True)
    proposal = trace.teach(ticket, target)
    proposal_pin = write(directory / "immediate.proposal", proposal)
    taught_pin = write(directory / "taught.snapshot", trace.snapshot())
    request = {"case_id": spec["id"], "step2_sha256": pin2, "pending_sha256": pending_pin,
               "taught_sha256": taught_pin, "proposal_sha256": proposal_pin, "ticket_digest": ticket}
    request_path = directory / "worker-request.json"
    request_pin = write_json(request_path, request)
    command = [sys.executable, str(ROOT / "experiment.py"), "worker", str(request_path), request_pin]
    started = time.perf_counter()
    with (directory / "worker.stdout").open("xb") as stdout, (directory / "worker.stderr").open("xb") as stderr:
        result = subprocess.run(command, cwd=ROOT, stdout=stdout, stderr=stderr, timeout=60, check=False)
    worker_process = {"command": command, "exit_code": result.returncode, "wall_s": time.perf_counter()-started}
    write_json(directory / "worker-process.json", worker_process)
    assert result.returncode == 0, worker_process
    child = json.loads((directory / "worker-result.json").read_text())
    assert child["passed"] and L.identity(model)[0] == spec["identity"] and model.steps == 0
    return {"id": spec["id"], "passed": True, "completed": True, "negatives": negatives,
            "pending_checks": pending_checks, "action_alias_isolation": True if spec["negative_fixtures"] else None,
            "oracle": oracle_check(spec, proposal, plan), "child": child, "observed_optimizer_steps": model.steps}


def worker(spec, request, directory, plan, profile):
    model, inputs = load_case(spec)
    trace = L.DiagonalDerivativeTrace.restore(model, spec["identity"], spec["sequence"], spec["row_ids"],
             (directory / "step2.snapshot").read_bytes(), request["step2_sha256"])
    for ordinal in range(2, 5):
        trace.advance(spec["sequence"], ordinal, spec["row_ids"], inputs["x"][:, ordinal])
        write(directory / f"worker_step{ordinal+1:03}.snapshot", trace.snapshot())
    ticket = trace.freeze_terminal(spec["objective"], inputs["action"])
    assert ticket == request["ticket_digest"] and sha(trace.snapshot()) == request["pending_sha256"]
    for ordinal in range(5, 7):
        trace.advance(spec["sequence"], ordinal, spec["row_ids"], inputs["x"][:, ordinal-5])
        write(directory / f"worker_step{ordinal+1:03}.snapshot", trace.snapshot())
    raw = trace.snapshot()
    pin = write(directory / "worker_late_pending.snapshot", raw)
    delayed = L.DiagonalDerivativeTrace.restore(model, spec["identity"], spec["sequence"], spec["row_ids"],
               (directory / "worker_late_pending.snapshot").read_bytes(), pin)
    proposal = delayed.teach(ticket, target_for(spec, inputs))
    assert sha(proposal) == request["proposal_sha256"]
    assert proposal == (directory / "immediate.proposal").read_bytes()
    write(directory / "delayed.proposal", proposal)
    taught = L.DiagonalDerivativeTrace.restore(model, spec["identity"], spec["sequence"], spec["row_ids"],
              (directory / "taught.snapshot").read_bytes(), request["taught_sha256"])
    negatives = []
    if spec["negative_fixtures"]:
        refuse("duplicate_teach_after_taught_restore", "PHASE", lambda: taught.teach(ticket, target_for(spec, inputs)), taught, profile, negatives)
    assert model.steps == 0 and L.identity(model)[0] == spec["identity"]
    return {"id": spec["id"], "passed": True, "fresh_process_restore_step2": True,
            "same_process_reload_late_pending": True, "proposal_bytes_equal": True,
            "terminal_ordinal": json.loads(proposal)["terminal_ordinal"], "active_ordinal_at_teach": delayed.ordinal,
            "oracle": oracle_check(spec, proposal, plan), "negatives": negatives,
            "observed_optimizer_steps": model.steps}


def main():
    global L
    plan = json.loads((ROOT / "PLAN.json").read_text())
    manifest = json.loads((ROOT / "PRE_EXECUTION_SOURCE_MANIFEST.json").read_text())
    for name, expected in manifest["files"].items():
        assert sha((ROOT / name).read_bytes()) == expected["sha256"], name
    sys.path.insert(0, str(ROOT / "source/scripts"))
    import diag_trace as implementation
    L = implementation
    profile, started = Profile(), time.perf_counter()
    sys.setprofile(profile)
    if len(sys.argv) == 4 and sys.argv[1] == "worker":
        path = Path(sys.argv[2]); assert sha(path.read_bytes()) == sys.argv[3]
        request = json.loads(path.read_text())
        spec = next(s for s in plan["cases"] if s["id"] == request["case_id"])
        try:
            report = worker(spec, request, path.parent, plan, profile)
        except Exception as error:
            report = {"passed": False, "error": {"type": type(error).__name__, "message": str(error), "traceback": traceback.format_exc()}}
        sys.setprofile(None)
        report.update({"calls": profile.copy(), "wall_s": time.perf_counter()-started, "pid": __import__("os").getpid()})
        write_json(path.parent / "worker-result.json", report)
        print(json.dumps(report), flush=True)
        return 0 if report["passed"] else 1
    output = ROOT / "results"; output.mkdir(exist_ok=False)
    cases = []
    for spec in plan["cases"]:
        print(json.dumps({"event": "case_attempted", "id": spec["id"]}), flush=True)
        try:
            assert sys.getprofile() is profile
            result = parent_case(spec, plan, profile)
        except Exception as error:
            result = {"id": spec["id"], "passed": False, "completed": False,
                      "error": {"type": type(error).__name__, "message": str(error), "traceback": traceback.format_exc()}}
        cases.append(result); write_json(output / spec["id"] / "parent-result.json", result)
        print(json.dumps({"event": "case_finished", "id": spec["id"], "completed": result["completed"], "passed": result["passed"]}), flush=True)
    sys.setprofile(None)
    totals = profile.copy()
    complete_counts = all("child" in row for row in cases)
    for row in cases:
        if "child" in row:
            for name, count in row["child"]["calls"].items():
                for event, value in count.items(): totals[name][event] += value
    counts_pass = complete_counts and all(totals[n]["attempted"] == totals[n]["returned"] == count
        and totals[n]["nonnull_returned"] == (0 if n == "__init__" else count)
        for n, count in plan["budget"]["expected_source_calls"].items())
    negatives = [n for row in cases for n in row.get("negatives", []) + row.get("child", {}).get("negatives", [])]
    negative_pass = sorted(n["id"] for n in negatives) == sorted(plan["refusal_cases"])
    optimizer_steps = sum(row["observed_optimizer_steps"] + row["child"]["observed_optimizer_steps"] for row in cases) if complete_counts else None
    report = {"schema": "hepta.diag-derivative-lifecycle.result.v1", "plan_sha256": sha((ROOT/"PLAN.json").read_bytes()),
              "attempted_cases": len(cases), "completed_cases": sum(r["completed"] for r in cases),
              "passed_cases": sum(r["passed"] for r in cases), "cases": cases, "calls": totals,
              "parent_calls": profile.copy(),
              "observed_optimizer_steps": optimizer_steps,
              "counts_complete": complete_counts, "counts_pass": counts_pass, "refusal_cases_pass": negative_pass,
              "all_checks_passed": all(r["passed"] for r in cases) and counts_pass and negative_pass,
              "wall_s": time.perf_counter()-started, "maxrss_KiB": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
              "environment": {"python": sys.version, "numpy": np.__version__, "platform": platform.platform()},
              "new_independent_tasks": 0, "scope": "New lifecycle module on reused data/oracles; no parameter update or EVAL authority"}
    write_json(output / "report.json", report)
    write_json(output / "ARTIFACT_MANIFEST.json", {str(p.relative_to(output)): {"bytes": p.stat().st_size, "sha256": sha(p.read_bytes())}
               for p in sorted(output.rglob("*")) if p.is_file()})
    print(json.dumps({k: report[k] for k in ("attempted_cases", "completed_cases", "passed_cases", "all_checks_passed", "calls", "wall_s")}), flush=True)
    return 0 if report["all_checks_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
