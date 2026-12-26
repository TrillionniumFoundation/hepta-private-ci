"""Invoke qualified host algorithms on actual retained inputs, without surrogate predictions."""
import pathlib
from bindings import Q, require, pinned, decode, put_json, numeric_sha
from head_artifacts import checked_profile, validate_document
from native_inputs import ActualBatch, original_call, parameters, returned_geometry
from feature_native import FeatureBatch, returned_features

def parent_document(parent_pin, batch):
    profile = checked_profile(batch.facts["invocation"]["profile"])
    parent = validate_document(decode(pinned(parent_pin, 65536)), profile)
    require(parent["query_q24"] == batch.full_head["query_q24"]
            and parent["key_q24"] == batch.full_head["key_q24"], "same actual fixed Q/K")
    return parent

def exact_batch_features(batch, eligibility_rows, modules):
    require(type(batch) is ActualBatch and len(eligibility_rows) == 16, "complete actual batch")
    phi, targets, scores, sources = [], [], [], []
    for i, row in enumerate(eligibility_rows):
        window, call, call_pin = original_call(batch, i)
        require(row["original_A2_call"] == call_pin and row["window_id"] == window.original["id"]
                and row["score_q24"] == call["score_q24"] and row["target"] == window.target
                and row["x_q24"] == list(window.values), "same actual native/Reader source")
        actual = returned_geometry(row, batch, i, modules["wire"])
        x = [list(window.values[12*j:12*(j+1)]) for j in range(16)]
        phi.append(modules["exact_learning"].exact_phi_from_retained_weights(x, actual["weights"]))
        targets.append(window.target); scores.append(call["score_q24"])
        sources.append({"actual_reader_result": call_pin, "native": row["native"]})
    return phi, targets, scores, sources

def exact_rows_wire(rows):
    return [[[value.numerator, value.denominator] for value in row] for row in rows]

def reverse_step(directory, batch, parent_pin, eligibility_rows, modules, dependencies, dependency_pin):
    require(type(batch) is ActualBatch and batch.facts["invocation"]["arm"] == "reverse_mode",
            "actual reverse-mode arm")
    directory = pathlib.Path(directory)
    parent = parent_document(parent_pin, batch)
    phi, targets, scores, sources = exact_batch_features(batch, eligibility_rows, modules)
    inputs = put_json(directory / "BASELINE_INPUTS.json", {
        "schema": "hepta.learn.har.a4-reverse-inputs.v2", "a2_input": batch.input_pin,
        "current_head": batch.head_pin, "generation_parent": parent_pin,
        "source_batch": batch.source_batch, "actual_sources": sources, "exact_phi": exact_rows_wire(phi), "targets": targets,
        "actual_reader_scores": scores, "dependency_observation": dependency_pin,
        "actual_dependency_report": decode(pinned(dependency_pin, 1048576)),
    }, 1048576)
    algorithm = modules["reverse_mode"].ReverseMode(dependencies)
    result = algorithm.step(phi, targets, parameters(batch.full_head)[24:], parameters(parent)[24:], scores)
    raw = put_json(directory / "ORIGINAL_BASELINE_RESULT.json", result, 1048576)
    require(result["status"] == "NUMERIC_CANDIDATE_ONLY" and result["autograd_grad_invocations"] == 1
            and algorithm.gradient_attempts == algorithm.gradient_returns == 1
            and result["theta_before_q24"] == parameters(batch.full_head)[24:]
            and result["fixed_generation_parent_q24"] == parameters(parent)[24:]
            and result["actual_reader_scores_q24_from_caller"] == scores,
            "one actual qualified reverse-mode return")
    return put_json(directory / "STEP_RESULT.json", {
        "schema": "hepta.learn.har.a4-method-step.v2", "method": "reverse_mode",
        "status": "NUMERIC_STEP_ONLY", "inputs": inputs, "original_result": raw,
        "current_head": batch.head_pin, "generation_parent": parent_pin,
        "theta25_from_original_result": result["theta_after_q24"],
        "original_module_provenance_flag_unchanged": result["reader_provenance_authenticated_here"],
        "actual_Reader_provenance_checked_here": True, "adoption_authority": False,
    }, 65536)

def box_fit(directory, feature_batch, eligibility_rows, modules, dependencies, dependency_pin):
    """256 actual native W; no redundant training Reader calls for the solver."""
    require(type(feature_batch) is FeatureBatch, "actual R1 parent and whole original role")
    feature_batch.training.recheck()
    training_windows, actual_parent = feature_batch.training.windows, feature_batch.parent
    require(len(training_windows) == len(eligibility_rows) == 256, "complete fixed population")
    actual_head_pin = actual_parent.head_pin
    original_head_readback_pin = actual_parent.facts["raw_result"]
    profile = checked_profile(actual_parent.facts["invocation"]["profile"])
    parent = validate_document(decode(pinned(actual_head_pin, 65536)), profile)
    require(parent == actual_parent.head, "same retained original head")
    phi, targets, sources = [], [], []
    for index, (window, row) in enumerate(zip(training_windows, eligibility_rows, strict=True)):
        require(row["window_id"] == window.original["id"] and row["x_q24"] == list(window.values)
                and row["target"] == window.target and type(window.target) is int,
                "original256 training rows")
        require(row["current_head_id"] == numeric_sha(parameters(parent)), "same actual parent arrays")
        actual = returned_features(feature_batch, index, row["native"], modules["wire"])
        x = [list(window.values[12*j:12*(j+1)]) for j in range(16)]
        phi.append(modules["exact_learning"].exact_phi_from_retained_weights(x, actual["weights"]))
        targets.append(window.target); sources.append(row["native"])
    directory = pathlib.Path(directory)
    inputs = put_json(directory / "BASELINE_INPUTS.json", {
        "schema": "hepta.learn.har.a4-bvls-inputs.v2", "generation_parent": actual_head_pin,
        "original_R1_head_readback": original_head_readback_pin,
        "original_training_role": feature_batch.binding_pin,
        "actual_native_sources": sources, "exact_phi": exact_rows_wire(phi), "targets": targets,
        "dependency_observation": dependency_pin, "training_Reader_calls": 0,
    }, 8*1048576)
    pinned(dependency_pin, 1048576)
    result = modules["box_lsq"].fit_box(dependencies, phi, targets, parameters(parent)[24:])
    raw = put_json(directory / "ORIGINAL_BASELINE_RESULT.json", result, 8*1048576)
    return put_json(directory / "STEP_RESULT.json", {
        "schema": "hepta.learn.har.a4-method-step.v2", "method": "box_lsq",
        "status": "NUMERIC_STEP_ONLY" if result["status"] == "NUMERIC_CANDIDATE_ONLY" else "FAILED_NO_CANDIDATE",
        "inputs": inputs, "original_result": raw, "current_head": actual_head_pin,
        "generation_parent": actual_head_pin, "theta25_from_original_result": result["theta_q24"],
        "adoption_authority": False,
    }, 65536)

def scheduled_direction(schedule_pin, seed, generation, step):
    schedule = decode(pinned(schedule_pin, 65536))
    require(schedule["schema"] == "hepta.learn.har.schedule.v1"
            and schedule["seed"] == seed and schedule["numpy_version"] == "2.3.5"
            and schedule["bit_generator"] == "PCG64"
            and schedule["initialization_is_label_independent"] is True,
            "precommitted data-independent schedule")
    require(type(generation) is int and generation in (1, 2)
            and type(step) is int and 0 <= step < 32, "fixed two epochs by sixteen batches")
    value = schedule["generations"][generation-1]
    require(value["generation"] == generation, "original schedule generation")
    direction = value["two_sided_directions"][step//16][step%16]
    require(len(direction) == 25 and all(type(x) is int and x in (-1, 1) for x in direction),
            "original fixed signs")
    return direction

def two_sided_step(directory, current_pin, parent_pin, plus_batch, minus_batch, schedule_pin, step, modules):
    require(type(plus_batch) is ActualBatch and type(minus_batch) is ActualBatch,
            "two complete actual Reader batches")
    first, second = plus_batch.facts["invocation"], minus_batch.facts["invocation"]
    require(first["arm"] == second["arm"] == "two_sided"
            and first["unit_id"] == second["unit_id"]
            and first["learning_generation"] == second["learning_generation"]
            and first["windows"] == second["windows"]
            and plus_batch.source_batch == minus_batch.source_batch
            and plus_batch.source_batch["step"] == step
            and plus_batch.source_batch["schedule"] == schedule_pin
            and first["ordinal"] == 2*step and second["ordinal"] == 2*step+1,
            "same original unit/batch and fixed plus/minus order")
    profile = checked_profile(first["profile"])
    current = validate_document(decode(pinned(current_pin, 65536)), profile)
    parent = validate_document(decode(pinned(parent_pin, 65536)), profile)
    require(current["query_q24"] == parent["query_q24"] == plus_batch.full_head["query_q24"] == minus_batch.full_head["query_q24"]
            and current["key_q24"] == parent["key_q24"] == plus_batch.full_head["key_q24"] == minus_batch.full_head["key_q24"],
            "same frozen Q/K")
    theta, reference = parameters(current)[24:], parameters(parent)[24:]
    core = modules["exact_learning"]
    direction = scheduled_direction(schedule_pin, first["seed"], first["learning_generation"], step)
    expected_plus, expected_minus = core.two_sided_points(theta, direction)
    require(parameters(plus_batch.full_head)[24:] == expected_plus
            and parameters(minus_batch.full_head)[24:] == expected_minus, "actual Reader consumed the fixed two points")
    targets = [window.target for window in plus_batch.windows]
    require(targets == [window.target for window in minus_batch.windows], "same original labels")
    plus_scores = [original_call(plus_batch, i)[1]["score_q24"] for i in range(16)]
    minus_scores = [original_call(minus_batch, i)[1]["score_q24"] for i in range(16)]
    f_plus = core.half_squared_objective(plus_scores, targets, expected_plus, reference)
    f_minus = core.half_squared_objective(minus_scores, targets, expected_minus, reference)
    result = core.two_sided_update(theta, direction, f_plus, f_minus)
    directory = pathlib.Path(directory)
    inputs = put_json(directory / "BASELINE_INPUTS.json", {
        "schema": "hepta.learn.har.a4-two-sided-inputs.v2", "current_head": current_pin,
        "generation_parent": parent_pin, "actual_plus_input": plus_batch.input_pin,
        "actual_minus_input": minus_batch.input_pin, "actual_plus_result": plus_batch.facts["raw_result"],
        "actual_minus_result": minus_batch.facts["raw_result"], "schedule": schedule_pin,
        "step": step, "source_batch": plus_batch.source_batch, "direction": direction, "actual_plus_loss": [f_plus.numerator, f_plus.denominator],
        "actual_minus_loss": [f_minus.numerator, f_minus.denominator], "Reader_calls": 32, "native_calls": 0,
    }, 65536)
    original = put_json(directory / "ORIGINAL_BASELINE_RESULT.json", {
        "schema": "hepta.learn.har.a4-original-two-sided-return.v2",
        "theta_after_q24": result, "actual_plus_loss": [f_plus.numerator, f_plus.denominator],
        "actual_minus_loss": [f_minus.numerator, f_minus.denominator],
        "actual_plus_result": plus_batch.facts["raw_result"], "actual_minus_result": minus_batch.facts["raw_result"],
        "inputs": inputs, "new_model_calls_in_update": 0,
    }, 65536)
    return put_json(directory / "STEP_RESULT.json", {
        "schema": "hepta.learn.har.a4-method-step.v2", "method": "two_sided",
        "status": "NUMERIC_STEP_ONLY", "inputs": inputs, "original_result": original,
        "current_head": current_pin,
        "generation_parent": parent_pin, "theta25_from_original_result": result,
        "adoption_authority": False,
    }, 65536)
