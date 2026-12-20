"""Check failure artifacts without installing dependencies or running a model."""
import ast
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
PILOT = HERE.parents[1] / "generative_text_pilot" / "transport_v1_source"
SOURCE_SHA256 = "34f1e6058c6c44ba8b8603ce8893e74683ea3e4529773658338ab776a78532cc"


def main():
    source = (PILOT / "run_cloud.py").read_bytes()
    assert hashlib.sha256(source).hexdigest() == SOURCE_SHA256
    plan = json.loads((PILOT / "PLAN.json").read_text())
    inputs = json.loads((PILOT / "INPUTS.json").read_text())
    parsed = ast.parse(source)
    try_index = next(i for i, node in enumerate(parsed.body) if isinstance(node, ast.Try))
    original = parsed.body[try_index]
    final_start = next(
        i for i, node in enumerate(original.body)
        if isinstance(node, ast.Assert) and ast.unparse(node.test) == "len(records) == 32"
    )
    results = []
    initial_directory = Path.cwd()
    real_run = subprocess.run
    for case in ("dependency_failure", "completion_marker_write_failure"):
        namespace = {"PLAN": plan, "INPUTS": inputs, "SOURCE_SHA256": SOURCE_SHA256}
        with tempfile.TemporaryDirectory(prefix="ndu-pilot-review-", dir="/tmp") as work:
            os.chdir(work)
            captured = io.StringIO()
            try:
                with contextlib.redirect_stdout(captured):
                    if case == "dependency_failure":
                        def fail_dependency(*args, **kwargs):
                            raise RuntimeError("injected failure at https://invalid.example/test")
                        subprocess.run = fail_dependency
                        exec(compile(source, "frozen_pilot", "exec"), namespace)
                    else:
                        # Execute the real initialization and terminal exception handling.
                        # The simulated prefix is already retained; no decoder runs here.
                        prefix = ast.Module(body=parsed.body[:try_index], type_ignores=[])
                        exec(compile(prefix, "frozen_pilot_prefix", "exec"), namespace)
                        namespace["records"] = [{} for _ in range(32)]
                        namespace["attempts"] = [
                            {"synchronized_completed": True, "output_retained": True}
                            for _ in range(32)
                        ]
                        namespace["stage"] = "generate"
                        namespace["torch"] = SimpleNamespace(
                            cuda=SimpleNamespace(max_memory_allocated=lambda: 0)
                        )
                        real_write = namespace["write"]
                        def fail_marker(name, value):
                            if name == "PREDICTIONS_FIXED_BEFORE_SCORING.json" and value["outputs_fixed"]:
                                raise OSError("injected completion marker write failure")
                            return real_write(name, value)
                        namespace["write"] = fail_marker
                        tail = ast.Try(
                            body=original.body[final_start:], handlers=original.handlers,
                            orelse=original.orelse, finalbody=original.finalbody,
                        )
                        terminal = ast.Module(
                            body=[tail] + parsed.body[try_index + 1:], type_ignores=[]
                        )
                        ast.fix_missing_locations(terminal)
                        exec(compile(terminal, "frozen_pilot_terminal", "exec"), namespace)
            except SystemExit as error:
                assert error.code == 1
            else:
                raise AssertionError("injected failure must exit with status 1")
            finally:
                subprocess.run = real_run
                os.chdir(initial_directory)
            out = Path(work) / "ndu_text_pilot"
            manifest = json.loads((out / "RUN_MANIFEST.json").read_text())
            marker = json.loads((out / "PREDICTIONS_FIXED_BEFORE_SCORING.json").read_text())
            assert manifest["passed"] is False and marker["outputs_fixed"] is False
            if case == "dependency_failure":
                assert manifest["stage"] == "dependencies"
                assert manifest["dispatch_intents"] == 0
                assert manifest["uncertain_physical_call_count"] == 0
                assert "https://" not in manifest["failure"]["bounded_message_urls_redacted"]
            else:
                assert manifest["stage"] == "generate"
                assert manifest["dispatch_intents"] == 32
                assert manifest["synchronized_completed_calls"] == 32
                assert manifest["output_retained_calls"] == 32
                assert manifest["uncertain_physical_call_count"] == 0
            results.append({
                "case": case, "passed": True, "exit_code": 1,
                "actual_model_calls": 0, "actual_dependency_subprocesses": 0,
                "simulated_prior_calls": 32 if case == "completion_marker_write_failure" else 0,
                "manifest_failure_type": manifest["failure"]["type"],
                "retained_artifacts": sorted(p.name for p in out.iterdir()),
            })
    evidence = {"source_sha256": SOURCE_SHA256, "tests": results,
                "claim": "Failure bookkeeping only; no provider, GPU or model execution evidence."}
    (HERE / "failure_injection.json").write_text(json.dumps(evidence, indent=2) + "\n")
    print(json.dumps(evidence, indent=2))


if __name__ == "__main__":
    main()
