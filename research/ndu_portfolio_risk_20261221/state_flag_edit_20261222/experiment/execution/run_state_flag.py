"""One declared source search; preserve setup, science and finalization failures."""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import sys
import time
import traceback


def main():
    parser = argparse.ArgumentParser()
    for name in ("root", "output", "receipt"):
        parser.add_argument("--" + name, type=Path, required=True)
    for name in ("freeze-sha256", "publication", "receipt-sha256"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    args.output.mkdir(exist_ok=False)
    started, result, gate, before = time.monotonic(), {"passed": False}, None, None
    journal = (args.output / "events.jsonl").open("x", encoding="utf-8")
    io_errors = []
    def emit(row):
        try:
            journal.write(json.dumps(row, sort_keys=True, allow_nan=False) + "\n")
            journal.flush(); os.fsync(journal.fileno())
        except BaseException:
            io_errors.append(traceback.format_exc())
            raise
    try:
        spec = importlib.util.spec_from_file_location("state_flag_gate", args.root / "execution/state_flag_gate.py")
        gate = importlib.util.module_from_spec(spec); sys.modules[spec.name] = gate
        spec.loader.exec_module(gate)
        before = gate.snapshot(args.root, args.freeze_sha256, args.publication, args.receipt, args.receipt_sha256)
        sys.path.insert(0, str(args.root / "source"))
        from state_flag_runner import run
        result = run(args.root, args.output, emit)
    except BaseException:
        result.update(passed=False, failure=traceback.format_exc())
    finally:
        try:
            if gate is None or before is None:
                raise RuntimeError("initial source/runtime gate incomplete")
            result["identity_after"] = gate.snapshot(args.root, args.freeze_sha256, args.publication,
                                                    args.receipt, args.receipt_sha256)
            gate.need(result["identity_after"] == before, "sources and runtime changed")
            for name in ("state_flag_runner", "state_flag_io", "state_flag_kernel", "model",
                         "path_math", "torch_objective", "proposal_masses", "coupled_uniforms"):
                gate.need(name in sys.modules and Path(sys.modules[name].__file__).resolve()
                          == args.root / "source" / (name + ".py"), "scientific module identity")
        except BaseException:
            result.update(passed=False, final_failure=traceback.format_exc())
        try:
            journal.flush(); os.fsync(journal.fileno()); journal.close()
        except BaseException:
            io_errors.append(traceback.format_exc())
        result.update(identity_before=before, io_errors=io_errors,
                      elapsed_before_final_artifacts_seconds=time.monotonic() - started,
                      publication=args.publication)
        result["passed"] = result.get("passed") is True and not io_errors
        if gate is not None:
            gate.save(args.output / "RESULT.json", result)
            gate.save(args.output / "MANIFEST.json", gate.inventory(args.output))
        else:
            with (args.output / "FAILED_SETUP.json").open("x", encoding="utf-8") as stream:
                json.dump(result, stream, sort_keys=True, allow_nan=False)
                stream.flush(); os.fsync(stream.fileno())
    print(json.dumps({"passed": result["passed"], "model_scope": "fixed three-seed grid"}), flush=True)
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
