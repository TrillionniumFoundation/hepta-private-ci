"""Authored bounded exact/F64 qualification; not run by importing this module."""
import sys
sys.dont_write_bytecode = True
import argparse
import hashlib
import itertools
import json
from pathlib import Path
import resource
import time
import traceback

CONFIGURATIONS = ((1, 1, 1, 1), (2, 1, 1, 3), (2, 2, 2, 2))
ABS_TOLERANCE = 2e-12


def qualify(deadline):
    from continuous_count import ContinuousCountBayes, State
    from path_oracle import snapshot
    cases = []
    total_paths = total_steps = 0
    maximum_error = 0.0
    for shapes in CONFIGURATIONS:
        model = ContinuousCountBayes(64, *shapes)
        for length in range(8):
            for observations in itertools.product((-1, 1), repeat=length):
                if time.monotonic() >= deadline:
                    raise TimeoutError("qualification wall budget")
                state = model.initial()
                evidence = 1.0
                for y in observations:
                    result = model.step(y, state)
                    state = result.state
                    evidence *= result.evidence
                    total_steps += 1
                exact = snapshot(observations, shapes)
                total_paths += exact["enumerated_paths"]
                actual = model.summary(state)
                errors = [abs(evidence - float(exact["evidence"]))]
                for key in ("posterior_plus", "posterior_p_mean", "posterior_h_mean",
                            "covariance_p_sign", "covariance_h_sign", "covariance_p_h"):
                    errors.append(abs(actual[key] - float(exact[key])))
                for sign, flips, correct, mass in model._entries(state):
                    original = exact["joint"].get((1 if sign else -1, flips, correct), 0)
                    errors.append(abs(mass - float(original)))
                next_step = model.step(1, state)
                total_steps += 1
                errors.append(abs(next_step.forecast_plus - float(exact["forecast_plus"])))
                error = max(errors)
                maximum_error = max(maximum_error, error)
                if error > ABS_TOLERANCE:
                    raise AssertionError(("independent enumeration differs", shapes, observations, error))
                cases.append(dict(shapes=shapes, observations=observations,
                                  max_absolute_error=error, scalar_comparisons=len(errors),
                                  hidden_path_weights=exact["enumerated_paths"]))
    rejected = []
    for name, thunk in (
            ("horizon_65", lambda: ContinuousCountBayes(65)),
            ("shape_zero", lambda: ContinuousCountBayes(8, 0, 1, 1, 1)),
            ("shape_bool", lambda: ContinuousCountBayes(8, True, 1, 1, 1)),
            ("observation_zero", lambda: model.step(0)),
            ("observation_bool", lambda: model.step(True)),
            ("wrong_identity", lambda: model.validate(State("0" * 64, 0, (0.5, 0.5)))),
            ("bad_shape", lambda: model.validate(State(model.identity, 1, (0.5, 0.5)))),
            ("nonfinite_mass", lambda: model.validate(State(model.identity, 0, (float("nan"), 0.5)))),
            ("cursor_65", lambda: model.validate(State(model.identity, 65, (0.5, 0.5))))):
        try:
            thunk()
        except ValueError:
            rejected.append(name)
        else:
            raise AssertionError(("missing domain rejection", name))
    bound = ContinuousCountBayes(1)
    terminal = bound.step(1).state
    try:
        bound.step(-1, terminal)
    except ValueError:
        rejected.append("exhausted_declared_horizon")
    else:
        raise AssertionError("horizon was extended")
    if len(cases) != 765 or total_steps != 5379 or total_paths != 196602:
        raise AssertionError(("frozen counts differ", len(cases), total_steps, total_paths))
    return dict(schema="hepta.continuous-count-bayes.qualification.v1",
                cases=cases, rejected_inputs=rejected, cases_count=len(cases),
                enumeration_forward_step_calls=total_steps,
                total_forward_step_calls_entered=total_steps + 4,
                total_forward_step_calls_completed=total_steps + 1,
                rejected_forward_step_calls=3, enumerated_hidden_path_weights=total_paths,
                max_absolute_error=maximum_error, tolerance=ABS_TOLERANCE,
                models_trained=0, fresh_observations_generated=0,
                provider_jobs=0, native_calls=0, owner_authorization_proved=False)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    parser.add_argument("--protocol", required=True)
    args = parser.parse_args()
    started = time.monotonic()
    protocol_bytes = Path(args.protocol).read_bytes()
    protocol = json.loads(protocol_bytes)
    if protocol["stage"] != "small_math_qualification" or protocol["execution_authorized"] is not True:
        raise ValueError("explicit separately frozen execution protocol required")
    for entry in protocol["sources"]:
        path = Path(__file__).resolve().parent / entry["name"]
        data = path.read_bytes()
        if len(data) != entry["bytes"] or hashlib.sha256(data).hexdigest() != entry["sha256"]:
            raise ValueError("frozen source differs")
    root = Path(args.output)
    root.mkdir()
    (root / "PROTOCOL.json").write_bytes(protocol_bytes)
    resource.setrlimit(resource.RLIMIT_CPU, (100, 105))
    resource.setrlimit(resource.RLIMIT_AS, (512 * 1024 ** 2, 512 * 1024 ** 2))
    try:
        result = qualify(started + 120)
        result["elapsed_before_result_write_seconds"] = time.monotonic() - started
        (root / "RESULT.json").write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")
        if time.monotonic() >= started + 120:
            raise TimeoutError("result custody exceeded wall budget")
    except BaseException:
        (root / "FAILURE.txt").write_text(traceback.format_exc())
        raise
    print(json.dumps(dict(cases=result["cases_count"],
                          forward_step_calls=result["total_forward_step_calls_entered"],
                          enumerated_hidden_path_weights=result["enumerated_hidden_path_weights"],
                          output_complete=True)), flush=True)


if __name__ == "__main__":
    main()
