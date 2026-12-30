"""A single bounded, explicitly versioned global-NDU training experiment."""
import argparse
import json
import os
from pathlib import Path
import sys
import time
import traceback

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from training_environment import ENTRY, environment, sources

INPUT_SHA = "c17e123ebb9951eeb019404fb664f20fda1a2b249a90a6d388ffe68f5b29013b"


def main():
    parser = argparse.ArgumentParser()
    for name in ("repo", "inputs", "input-manifest-sha256", "source-freeze",
                 "freeze-sha256", "expected-torch", "expected-python", "output"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    os.umask(0o077)
    started = time.monotonic()
    repo = Path(args.repo).resolve()
    if Path(__file__).resolve() != repo / ENTRY or args.input_manifest_sha256 != INPUT_SHA:
        raise ValueError("canonical training entry and unique prepared development64 inputs")
    before = sources(repo, args.source_freeze, args.freeze_sha256)
    actual_environment = environment(args.expected_torch, args.expected_python)
    old = repo / "research/ndu_portfolio_continuation_20261229/natural_inputs/content_ndu_gradient_v1"
    sys.path.insert(0, str(old))
    sys.path.insert(0, str(HERE))
    from training_experiment import run
    result = run(args, before, actual_environment, started)
    print(json.dumps(dict(passed=result["passed"], status=result.get("status"),
        execution_complete=result["execution_complete"],
        recorded_accepted_updates=result.get("recorded_accepted_updates"),
        actual_work=result["actual_work"],
        implicit_forward_attempts=result["implicit_forward_attempts"],
        implicit_backward_attempts=result["implicit_backward_attempts"],
        scalar_iterations=result["scalar_iterations"],
        scientific_seconds_before_result_write=result.get("scientific_seconds_before_result_write"),
        quality_is_separate_from_functional_update=True), sort_keys=True))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except SystemExit:
        raise
    except BaseException as error:
        failure = dict(schema="hepta.global-ndu-training-bootstrap-failure.v1",
            error_type=type(error).__name__, error=str(error)[:1024],
            traceback=traceback.format_exc()[-8192:], scientific_retry_performed=False,
            scientific_completion_not_inferred=True)
        try:
            with (Path.cwd() / "TRAINING_BOOTSTRAP_FAILURE.json").open("x") as stream:
                json.dump(failure, stream, sort_keys=True)
                stream.write("\n")
                stream.flush()
                os.fsync(stream.fileno())
        except BaseException:
            pass
        raise
