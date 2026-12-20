"""Cold, complete-restore barrier before a fresh fixed evaluation panel."""

import traceback
from pathlib import Path

from . import data, reporting
from .native_bridge import Forward
from .stages import load_sealed
from .study_io import (
    add_cost,
    bump,
    compact,
    digest,
    file_row,
    list_files,
    read,
    require,
    sha,
    write,
    write_bytes,
)


def fit_postcheck(root, protocol, source_pin, fit_pin, cost, models, seal):
    before = dict(cost)
    bump(cost, "fit_postcheck_attempts")
    restored, restored_seal = load_sealed(root, protocol, source_pin, fit_pin, cost)
    require(
        restored == models and restored_seal == seal, "fit changed during evaluation"
    )
    bump(cost, "fit_postcheck_completed")
    return {
        "status": "PASS",
        "external_fit_pin": fit_pin,
        "restored_cases": len(restored),
        "cost": {
            key: value - before.get(key, 0)
            for key, value in cost.items()
            if value != before.get(key, 0)
        },
    }


def evaluate(root, protocol, source_pin, fit_pin, cost):
    root = Path(root)
    models, seal = load_sealed(root, protocol, source_pin, fit_pin, cost)
    folder = root / "evaluation"
    folder.mkdir(exist_ok=False)
    try:
        return evaluate_released(
            root, protocol, source_pin, fit_pin, cost, models, seal, folder
        )
    except BaseException as original:
        original_error = traceback.format_exc()
        check, check_error, check_exception = None, None, None
        try:
            check = fit_postcheck(
                root, protocol, source_pin, fit_pin, cost, models, seal
            )
        except BaseException as validation_error:  # noqa: BLE001 -- keep both failures.
            check_error = traceback.format_exc()
            check_exception = validation_error
        failure = {
            "status": "FAIL",
            "original_error": original_error,
            "fit_postcheck": check,
            "fit_postcheck_error": check_error,
            "cost_at_failure": dict(cost),
        }
        failures = [original] + ([] if check_exception is None else [check_exception])
        try:
            write(folder / "FAILURE_POSTCHECK.json", failure)
        except BaseException as persistence_error:  # noqa: BLE001 -- no overwritten error.
            raise BaseExceptionGroup(
                "evaluation/final-fit-check/failure-journal errors",
                failures + [persistence_error],
            ) from None
        if check_exception is not None:
            raise BaseExceptionGroup(
                "evaluation and final fit validation both failed", failures
            ) from None
        raise RuntimeError(
            "evaluation failed; original and fit postcheck outcomes "
            "retained in evaluation/FAILURE_POSTCHECK.json"
        ) from original


def evaluate_released(root, protocol, source_pin, fit_pin, cost, models, seal, folder):
    write(
        folder / "ALL_MODELS_RESTORED.json",
        {
            "source_pin": source_pin,
            "external_fit_pin": fit_pin,
            "restored_cases": len(models),
            "restored_parameter_pairs": 128,
            "evaluation_generator_calls_so_far": 0,
            "fit_seal": file_row(root, root / "FIT_SEAL.json"),
        },
    )
    forward = Forward(root, protocol, folder / "NATIVE_PREDICTION_TRACE.jsonl", cost)
    scores, aliases, retained = {}, [], []
    try:
        for seed in protocol["seed_indices"]:
            seed_folder = folder / ("seed-" + str(seed))
            seed_folder.mkdir()
            panel = data.evaluation(protocol, seed, cost)
            write(seed_folder / "EVALUATION_DATA.json", panel)
            inputs_hash = digest(compact(panel["inputs"]))
            targets = [row["Z"] for row in panel["observations"]]
            zero = [[0, 0] for _ in targets]
            write(seed_folder / "ZERO_OUTPUT.json", {"states": zero})
            zero_score = reporting.score(zero, targets, cost)
            pairs = sorted(
                {
                    tuple(model["coefficients_q8"])
                    for a in protocol["amplitudes_q24"]
                    for model in models[(seed, a)].values()
                    if model["coefficients_q8"] is not None
                }
            )
            cache = {}
            for pair in pairs:
                coefficients = list(pair)
                key = {
                    "forward_library_sha256": protocol["libraries"]["forward"][
                        "library_sha256"
                    ],
                    "coefficients_q8": coefficients,
                    "evaluation_inputs_sha256": inputs_hash,
                    "initial_state_q24": list(protocol["evaluation"]["initial_q24"]),
                }
                identity = digest(compact(key))
                predictions, state = [], None
                for row in panel["inputs"]:
                    if row["step"] == 0:
                        state = list(protocol["evaluation"]["initial_q24"])
                    require(state is not None, "reset before every free rollout")
                    state = forward.step(
                        state,
                        row,
                        coefficients,
                        f"seed={seed}/model={identity}/"
                        f"ep={row['episode']}/step={row['step']}",
                    )
                    predictions.append(list(state))
                metric = reporting.score(predictions, targets, cost)
                path = seed_folder / ("PREDICTION-" + identity + ".json")
                write(path, {"key": key, "states": predictions, "metric": metric})
                cache[pair] = {
                    "artifact": file_row(root, path),
                    "metric": metric,
                    "identity": identity,
                }
                bump(cost, "distinct_native_parameter_rollouts")
            for amplitude in protocol["amplitudes_q24"]:
                arm_scores = {}
                for arm in protocol["arms"]:
                    theta = models[(seed, amplitude)][arm]["coefficients_q8"]
                    if theta is None:
                        metric = zero_score
                        artifact = file_row(root, seed_folder / "ZERO_OUTPUT.json")
                    else:
                        item = cache[tuple(theta)]
                        metric, artifact = item["metric"], item["artifact"]
                    arm_scores[arm] = metric
                    aliases.append(
                        {
                            "seed": seed,
                            "amplitude_q24": amplitude,
                            "arm": arm,
                            "coefficients_q8": theta,
                            "prediction": artifact,
                        }
                    )
                if amplitude == 0:
                    require(
                        arm_scores["ordinary_native_ls"]
                        == arm_scores["known_noise_host_correction"],
                        "A0 prediction and exact metric equivalence",
                    )
                scores[(seed, amplitude)] = arm_scores
                retained.append(
                    {"seed": seed, "amplitude_q24": amplitude, "scores": arm_scores}
                )
                bump(cost, "evaluated_cases")
    except BaseException as original:
        try:
            forward.close()
        except BaseException as close_error:  # noqa: BLE001 -- preserve both errors.
            raise BaseExceptionGroup(
                "evaluation and journal close both failed", [original, close_error]
            ) from None
        raise
    else:
        forward.close()
    require(len(scores) == protocol["case_count"], "all 32 cases retained")
    write(folder / "CASE_SCORES.json", retained)
    write(folder / "PREDICTION_ALIASES.json", aliases)
    report = reporting.summarize(protocol, models, scores)
    write_bytes(folder / "REPORT.md", reporting.markdown(report).encode())
    check = fit_postcheck(root, protocol, source_pin, fit_pin, cost, models, seal)
    write(folder / "FIT_POSTCHECK_SUCCESS.json", check)
    index = {
        "source_pin": source_pin,
        "external_fit_pin": fit_pin,
        "case_count": len(scores),
        "files": list_files(folder),
    }
    write(folder / "INDEX.json", index)
    prior_cost = {}
    prior_runs = sorted((root / "runs").glob("*/RUN.json"))
    for path in prior_runs:
        run = read(path)
        require(
            run["status"] == "PASS" and run["source_pin"] == source_pin,
            "all existing stage receipts must be successful and bound",
        )
        add_cost(prior_cost, run["cost"])
    total = dict(prior_cost)
    add_cost(total, cost)
    result = {
        "schema": "hepta.known-noise.result.v1",
        "status": "PASS",
        "meaning_of_PASS": "complete execution and fixed-protocol accounting only",
        "source_pin": source_pin,
        "external_fit_pin": fit_pin,
        "protocol_sha256": sha(root / "PROTOCOL.json"),
        "evaluation_index": file_row(root, folder / "INDEX.json"),
        "summary": report,
        "completed_prior_runs": [file_row(root, p) for p in prior_runs],
        "fit_cost_from_original_seal": seal["fit_cost"],
        "evaluation_cost": dict(cost),
        "total_algorithm_counts": total,
        "runtime_receipt": "runs/evaluate/RUN.json, written after this result",
        "failure_policy": "partial failures retained; no PASS result on incomplete stage",
    }
    write(root / "RESULT.json", result)
    return file_row(root, root / "RESULT.json")
