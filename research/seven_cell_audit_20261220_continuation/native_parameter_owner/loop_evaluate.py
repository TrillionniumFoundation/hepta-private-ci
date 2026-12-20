"""Fresh independent labels and actual native free-rollout admission scores."""

from hepta_cells.component_types import Partition, StepContext
from hepta_cells.native_temporal_parameters import NativeTemporalParameters
from loop_artifacts import clock, elapsed, file_row, load_index, sha, write
from loop_data import decision, events, require, rows, score
from loop_owner import BUDGET, Loader, runtime


def parameters(root, index, case):
    result = {}
    for name in ("source", "candidate"):
        entry = index["cases"][case][name]
        if entry is None:
            continue
        require(entry["path"] == name + ".parameters.json", "parameter filename")
        path = root / case / entry["path"]
        value = NativeTemporalParameters.decode(path.read_bytes())
        require(
            sha(path) == entry["sha256"] == value.digest()
            and value.component_identity.digest == entry["identity"]
            and [value.lambda_q8, value.omega_q8] == entry["coefficients_q8"],
            "actual parameter artifact differs from sealed candidate",
        )
        result[name] = value
    require("source" in result, "complete sealed source required")
    return result


def rollout(load, case, name, parameter, episode, trajectory):
    part = Partition("native-parameter-eval", case, "pred", f"eval:{name}:{episode}")
    model = load(part, {"bundle": parameter.record()})
    state = model.initial_state()
    output, predictions = [], []
    for step, payload in enumerate(events(trajectory, model.execution_binding)):
        context = StepContext(part, f"step:{step:03d}", model.identity, None, BUDGET)
        result = model.step(payload, state, context)
        require(result.work_units == 1, "single actual native block step")
        predictions.append(result.output["state_q24"][0])
        output.append(result.output)
        state = result.state
    return {
        "model_identity": model.identity.digest,
        "execution_binding": model.execution_binding,
        "predictions_q24": predictions,
        "outputs": output,
        "final_state": state,
    }


def evaluate_case(root, protocol, index, case):
    start = clock()
    target = root / case / "evaluation"
    target.mkdir()
    models = parameters(root, index, case)
    native = runtime(root, protocol)
    load = Loader(native, protocol, case)
    trajectories, truth, predictions, model_costs = (
        [],
        [],
        {name: [] for name in models},
        {},
    )
    try:
        for episode in range(8):
            trajectory = rows(protocol, case, "evaluation", episode)
            require(
                all(row["T"] > 0 for row in trajectory["rows"]),
                "evaluation must not dilute scores with zero time",
            )
            trajectories.append(trajectory)
            truth.extend(row["Z"] for row in trajectory["rows"])
            write(target / f"TARGETS_{episode:02d}.json", trajectory)
            for name, model in models.items():
                before, native_ns = native.calls, native.native_ns
                result = rollout(load, case, name, model, episode, trajectory)
                result["actual_native_calls"] = native.calls - before
                result["actual_native_ns"] = native.native_ns - native_ns
                require(
                    result["actual_native_calls"] == 16, "native evaluation step count"
                )
                predictions[name].extend(result["predictions_q24"])
                cost = model_costs.setdefault(name, {"native_calls": 0, "native_ns": 0})
                cost["native_calls"] += result["actual_native_calls"]
                cost["native_ns"] += result["actual_native_ns"]
                write(target / f"{name.upper()}_{episode:02d}.json", result)
        scores = {name: score(value, truth) for name, value in predictions.items()}
        scores["zero"] = score([[0, 0] for _ in truth], truth)
        chosen = decision(scores["source"], scores.get("candidate"), scores["zero"])
        result = {
            "case": case,
            "source_identity": models["source"].component_identity.digest,
            "candidate_identity": models["candidate"].component_identity.digest
            if "candidate" in models
            else None,
            "dataset_digest": index["cases"][case]["dataset_digest"],
            "observation_manifest_digest": index["cases"][case][
                "observation_manifest_digest"
            ],
            "scores": scores,
            "decision": chosen,
            "evaluation_state_targets": len(truth),
            "native_forward_calls": native.calls,
            "native_forward_ns": native.native_ns,
            "costs_by_model": model_costs,
            "timing": elapsed(start),
            "kind": "predeclared functional finite-family evaluation",
            "rollout": "each method retains its own native hidden state from the common zero reset; no teacher forcing",
        }
        require(
            len(truth) == 128 and native.calls == len(models) * 128,
            "complete fixed evaluation panel",
        )
        write(target / "RESULT.json", result)
        return result
    finally:
        write(
            target / "COST.json",
            {
                "actual_native_calls": native.calls,
                "actual_native_ns": native.native_ns,
                "completed_teacher_episodes": len(trajectories),
                "generated_state_targets": len(truth),
                "timing": elapsed(start),
            },
        )


def evaluate(root, index_pin):
    start = clock()
    protocol, index = load_index(root, index_pin)
    require(
        set(index["cases"]) == set(protocol["cases"]),
        "complete three-case candidate set required",
    )
    results = {}
    try:
        for case in protocol["cases"]:
            results[case] = evaluate_case(root, protocol, index, case)
    finally:
        write(
            root / "EVALUATION_COST.json",
            {
                "completed_cases": list(results),
                "actual_native_calls_completed_cases": sum(
                    value["native_forward_calls"] for value in results.values()
                ),
                "generated_state_targets_completed_cases": sum(
                    value["evaluation_state_targets"] for value in results.values()
                ),
                "timing": elapsed(start),
                "partial_failure_costs": "each started case retains evaluation/COST.json",
            },
        )
    load_index(root, index_pin)
    files = [
        file_row(root, path)
        for case in protocol["cases"]
        for path in sorted((root / case / "evaluation").glob("*.json"))
    ]
    files.append(file_row(root, root / "EVALUATION_COST.json"))
    write(
        root / "EVALUATION.json",
        {
            "schema": "hepta.native-parameter-owner-evaluation.v1",
            "index_sha256": index_pin,
            "evaluation_profile": protocol["evaluation"],
            "cases": results,
            "files": files,
            "native_forward_calls": sum(
                value["native_forward_calls"] for value in results.values()
            ),
            "new_evaluation_state_targets": 384,
            "new_training_state_targets": 0,
            "timing": elapsed(start),
            "scope": protocol["scope"],
        },
    )
