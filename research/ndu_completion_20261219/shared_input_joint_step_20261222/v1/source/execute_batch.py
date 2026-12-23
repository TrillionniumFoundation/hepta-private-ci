"""One managed shared-input batch; no source-level numerical execution."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import signal
import sys
import time
import traceback


def bootstrap(args):
    here = Path(__file__).resolve().parent
    data = (here / "SOURCE_FREEZE.json").read_bytes()
    if hashlib.sha256(data).hexdigest() != args.freeze_sha256:
        raise ValueError("bootstrap_freeze_identity")
    frozen = json.loads(data)
    if {p.name for p in here.iterdir()} != set(frozen["sources"]) | {"SOURCE_FREEZE.json"}:
        raise ValueError("bootstrap_closed_source_directory")
    for name, row in frozen["sources"].items():
        path = here / name
        if Path(name).name != name or not path.is_file() or path.is_symlink():
            raise ValueError("bootstrap_regular_source_member")
        raw = path.read_bytes()
        if len(raw) != row["bytes"] or hashlib.sha256(raw).hexdigest() != row["sha256"]:
            raise ValueError("bootstrap_source_identity:" + name)
    if "gate" in sys.modules:
        raise ValueError("bootstrap_gate_already_loaded")
    sys.path.insert(0, str(here))
    import gate
    return gate


class Ledger:
    def __init__(self, output, gate, math_module, io_errors):
        self.output, self.gate, self.math, self.io_errors = output, gate, math_module, io_errors
        self.stream = (output / "records.jsonl").open("x", encoding="utf-8")
        self.entries = []

    def artifact(self, name, value):
        try:
            self.math.require(Path(name).name == name, "phase_artifact_name")
            path = self.output / "phases" / name
            self.gate.save(path, self.math.json_ready(value))
            fixed = self.gate.identity(path)
            row = dict(kind="artifact", name=name, bytes=fixed["bytes"], sha256=fixed["sha256"])
            self.stream.write(json.dumps(row, allow_nan=False, sort_keys=True,
                                         separators=(",", ":")) + "\n")
            self.stream.flush(); os.fsync(self.stream.fileno())
            self.entries.append(row)
        except BaseException:
            self.io_errors.append(traceback.format_exc())
            raise


def main():
    started, cpu_started = time.monotonic(), time.process_time()
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    for name in ("freeze-sha256", "publication", "publication-sha256"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    def timeout(signum, frame):
        raise TimeoutError("shared_batch_115s_work_reserve")
    signal.signal(signal.SIGALRM, timeout)
    signal.setitimer(signal.ITIMER_REAL, max(0.001, started + 115 - time.monotonic()))
    gate = bootstrap(args)
    before, frozen = gate.snapshot(args)
    output = args.output
    roots = (Path(__file__).resolve().parent, Path(frozen["reference_root"]),
             Path(frozen["reference_root"]).parent / "fixtures_v1")
    gate.need(output.is_absolute() and all(not output.is_relative_to(p) and not p.is_relative_to(output)
                                          for p in roots), "separate_fresh_output")
    output.mkdir(exist_ok=False)
    (output / "phases").mkdir()
    gate.save(output / "IDENTITIES_BEFORE.json", before)
    ledger, after, error, loaded = None, None, None, False
    io_errors, batch = [], None
    result = dict(schema="hepta.shared-input-joint-step.science-result.v1", passed=False,
        source_freeze_sha256=args.freeze_sha256, publication_sha256=args.publication_sha256,
        science_absolute_seconds=120, work_reserve_deadline_seconds=115,
        attempted_iterations=0, accepted_iterations=0, artifact_count=0,
        model_calls=0, RNG_calls=0, FD_calls=0, retries=0, backtracking_attempts=0)
    try:
        sys.path.insert(1, frozen["reference_root"])
        sys.path.append(frozen["numpy_site"]); loaded = True
        import step_math as sm
        import batch_core
        import external_inputs
        import run_batch
        gate.need(batch_core.original.np.__version__ == "2.3.5", "actual_numpy_version")
        gate.snapshot(args, loaded=True)
        plan = json.loads((roots[0] / "WORK_PLAN.json").read_text())
        gate.need([v.hex() for v in external_inputs.INITIAL_THETA] ==
                  [float(v).hex() for v in plan["initial_shared_theta"]]
                  and list(sm.MASK) == plan["mask"] and sm.RADIUS_TEXT == plan["radius"]
                  and external_inputs.MAX_ITERATIONS == plan["maximum_iterations"],
                  "fixed_parameters_mask_radius")
        declared = tuple((r["id"], r["feature"], r["weight"], r["budget"])
                         for r in plan["external_inputs"])
        gate.need(external_inputs.DECLARED_INPUTS == declared, "fixed_public_input_table")
        ledger = Ledger(output, gate, sm, io_errors)
        batch = run_batch.run(ledger, started + 115)
        result["work"] = gate.batch_contract(batch, plan, ledger.entries)
        result.update(attempted_iterations=batch["attempted_iterations"],
                      accepted_iterations=batch["accepted_iterations"], status=batch["status"],
                      cumulative_margin=batch["cumulative_margin"],
                      independent_final_minus_initial=batch["independent_final_minus_initial"],
                      batch_result=gate.identity(output / "phases/BATCH_RESULT.json"))
    except BaseException:
        error = traceback.format_exc()
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        if ledger is not None:
            for action in (ledger.stream.flush, lambda: os.fsync(ledger.stream.fileno()), ledger.stream.close):
                try: action()
                except BaseException: io_errors.append(traceback.format_exc())
            result.update(artifact_count=len(ledger.entries), artifacts=ledger.entries)
        try:
            after, _ = gate.snapshot(args, loaded=loaded)
            gate.need(before == after, "source_input_runtime_changed")
            gate.save(output / "IDENTITIES_AFTER.json", after)
        except BaseException:
            io_errors.append(traceback.format_exc())
        result.update(error=error, io_errors=io_errors, source_input_runtime_before_after_equal=before == after,
                      wall_before_result_seconds=time.monotonic() - started,
                      cpu_before_result_seconds=time.process_time() - cpu_started)
        result["passed"] = error is None and not io_errors and before == after and time.monotonic() < started + 120
        gate.save(output / "RESULT.json", result)
        gate.save(output / "MANIFEST.json", dict(files=gate.inventory(output)))
    gate.need(time.monotonic() < started + 120, "science_deadline_before_stdout")
    print(json.dumps({key: result[key] for key in
        ("passed", "attempted_iterations", "accepted_iterations", "artifact_count")}), flush=True)
    gate.need(time.monotonic() < started + 120, "science_deadline_after_stdout")
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
