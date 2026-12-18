"""One old-data fit of the frozen core; execution approval belongs to the outer wrapper."""
import argparse
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import signal
import sys
import traceback

from fit_telemetry import Capture, write


def stamp():
    return datetime.now(timezone.utc).isoformat()


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def execute(output):
    here, core = Path(__file__).resolve().parent, Path(__file__).resolve().parent.parent
    config = json.loads((here / "EXECUTION_PROTOCOL.json").read_text())
    output = Path(output).resolve()
    if output.exists():
        raise ValueError("A new fit output namespace is required")
    output.mkdir(parents=True)
    result = {"schema": "hepta.three-node-development-fit-result.v1", "complete": False,
              "fatal": None, "started_utc": stamp(), "source_commit": config["core_source_commit"],
              "fit_solves_entered": 0, "fit_solves_completed": 0,
              "new_content_reads": 0, "model_calls": 0, "autodiff_steps": 0}
    write(output / "ATTEMPT.json", result)
    capture = None
    def alarm(signum, frame):
        raise TimeoutError("Frozen training wall budget exceeded")
    signal.signal(signal.SIGALRM, alarm)
    signal.alarm(config["runtime"]["training_wall_seconds"])
    try:
        if (platform.python_version() != "3.12.16"
                or importlib.metadata.version("numpy") != "2.3.5"):
            raise AssertionError("Exact registered Python and NumPy are required")
        for name, digest in config["core_sha256"].items():
            if sha(core / name) != digest:
                raise AssertionError("Frozen core differs: " + name)
        for name, digest in config["execution_sha256"].items():
            if sha(here / name) != digest:
                raise AssertionError("Frozen execution source differs: " + name)
        sys.path.insert(0, str(core))
        import numpy as np
        import development_data
        import fit_heads
        import policy_math
        from replay import all_decisions
        from development_evaluation import evaluate
        for name in ("development_data", "development_quality", "fit_heads", "policy_math", "policy", "observables"):
            if Path(sys.modules[name].__file__).resolve() != core / (name + ".py"):
                raise AssertionError("An imported core module has a different origin")
        if "torch" in sys.modules:
            raise AssertionError("Backbone framework import is not part of this fit")
        episodes, data_record = development_data.load(core)
        write(output / "DEVELOPMENT_LABELS.json", data_record)
        with Capture(fit_heads.solve, output) as capture:
            head0, head1, fit_record = fit_heads.fit(episodes)
        if capture.entered != 2 or capture.completed != 2:
            raise AssertionError("Exactly two completed fixed ridge solves are required")
        if (head0.tolist() != capture.records[1]["coefficients"]
                or head1.tolist() != capture.records[0]["coefficients"]):
            raise AssertionError("Captured partial coefficients differ from final heads")
        del fit_record["head0"], fit_record["head1"]
        write(output / "FIT_CONTEXT.json", fit_record)
        with (output / "FIT_ARRAYS.npz").open("xb") as stream:
            np.savez_compressed(stream, head0=head0, head1=head1,
                                risk_grid=np.asarray(fit_record["risk_grid"], dtype=np.float64))
        coefficient_sha = hashlib.sha256(head0.tobytes() + head1.tobytes()).hexdigest()
        policy_record = {"schema": "hepta.three-node-frozen-policy.v1",
                         "core_source_commit": config["core_source_commit"],
                         "core_sha256": config["core_sha256"], "head0": head0.tolist(),
                         "head1": head1.tolist(), "coefficient_sha256": coefficient_sha,
                         "alpha": 0.5, "kappa_binary64": policy_math.KAPPA,
                         "utility_rate": policy_math.UTILITY_RATE, "ridge": policy_math.RIDGE,
                         "eta0": list(policy_math.EVALUATION_RISKS),
                         "budgets": list(policy_math.EVALUATION_BUDGETS),
                         "training_data_sha256": data_record["input_sha256"],
                         "scope": "Old-eight only; coefficients fixed before new-eight scoring."}
        write(output / "POLICY.json", policy_record)
        decisions = all_decisions(episodes, head0, head1)
        write(output / "DEVELOPMENT_DECISIONS.json", decisions)
        write(output / "DEVELOPMENT_EVALUATION.json", evaluate(decisions, episodes))
        if hashlib.sha256(head0.tobytes() + head1.tobytes()).hexdigest() != coefficient_sha:
            raise AssertionError("Policy coefficients changed during replay")
        if any(sha(core / name) != digest for name, digest in config["core_sha256"].items()):
            raise AssertionError("Frozen core changed during fit")
        if any(sha(here / name) != digest for name, digest in config["execution_sha256"].items()):
            raise AssertionError("Frozen execution source changed during fit")
        result.update(complete=True, coefficient_sha256=coefficient_sha,
                      policy_sha256=sha(output / "POLICY.json"), cohorts=12, risk_training_points=64,
                      training_targets=3840, child_target_decisions=768,
                      development_policy_cases=144, development_ce_cells=48,
                      new_eight_quality_seen=False,
                      source_unchanged=True, blind_validation_completed=False)
    except BaseException:
        result["fatal"] = traceback.format_exc()
    finally:
        signal.alarm(0)
        sys.setprofile(None)
        if capture is not None:
            result["fit_solves_entered"] = capture.entered
            result["fit_solves_completed"] = capture.completed
        result["completed_utc"] = stamp()
        write(output / "TRAINING_RESULT.json", result)
        manifest = {f.name: {"bytes": f.stat().st_size, "sha256": sha(f)}
                    for f in sorted(output.iterdir()) if f.is_file()}
        write(output / "training-artifact-manifest.json", manifest)
    print(json.dumps({k: result.get(k) for k in ("complete", "source_commit",
          "fit_solves_entered", "fit_solves_completed", "coefficient_sha256", "fatal")}), flush=True)
    return 0 if result["complete"] else 4


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    raise SystemExit(execute(parser.parse_args().output))
