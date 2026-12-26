"""Verify saved risk159 dual witnesses without solvers or project-code imports."""
import argparse
import gzip
import hashlib
import io as byte_streams
import json
import math
import os as operating_system
import resource
import signal
import time
from collections import Counter, deque
from fractions import Fraction
from pathlib import Path

for environment_variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    operating_system.environ[environment_variable] = "1"
import numpy

SCIENTIFIC_PROTOCOL_IDENTITY = {"bytes": 5311, "sha256": "d4614bd44dfef980d168f26dac99e2c5ce0b63cf0618ff9917ff99ce12e20cbe"}
EVALUATION_PROTOCOL_IDENTITY = {"bytes": 1117, "sha256": "816261dec454f0d3075a65a6de8f7b76c685d13515d300745ec61356c85796bc"}


def require(condition, error_identifier):
    if not condition:
        raise ValueError(error_identifier)


def identity(content):
    return {"bytes": len(content), "sha256": hashlib.sha256(content).hexdigest()}


def read_bytes(path, expected_identity=None):
    source_path = Path(path)
    require(not source_path.is_symlink(), "E_INPUT_SYMLINK")
    before = source_path.stat()
    require(before.st_size <= 8 * 1024**2, "E_INPUT_SIZE")
    content = source_path.read_bytes()
    after = source_path.stat()
    require((before.st_size, before.st_mtime_ns) == (after.st_size, after.st_mtime_ns), "E_INPUT_CHANGED")
    if expected_identity is not None:
        require(identity(content) == {field: expected_identity[field] for field in ("bytes", "sha256")}, "E_INPUT_IDENTITY")
    return content


def read_json(path, expected_identity=None):
    content = read_bytes(path, expected_identity)
    return json.loads(gzip.decompress(content) if content[:2] == b"\x1f\x8b" else content)


def reference_locations(reference_path):
    if reference_path.is_file():
        descriptor = read_json(reference_path)
        fields = ("protocol", "evaluation_protocol", "preparation_result", "dataset_root", "preparation_root")
        require(set(descriptor) == set(fields), "E_REFERENCE_DESCRIPTOR")
        return {field: reference_path.parent / Path(descriptor[field]) for field in fields}
    protocol_path = reference_path / "PROTOCOL.json"
    protocol = read_json(protocol_path, SCIENTIFIC_PROTOCOL_IDENTITY)
    return {"protocol": protocol_path, "evaluation_protocol": reference_path / "EVALUATION_PROTOCOL.json",
            "preparation_result": reference_path / "PREPARATION_RESULT.json",
            "dataset_root": reference_path / Path(protocol["dataset_root"]),
            "preparation_root": reference_path / Path(protocol["preparation_output"])}


def formal_support(state_keys, actions, raw_edges):
    state_index = {state_key: position for position, state_key in enumerate(state_keys)}
    require(len(state_index) == len(state_keys), "E_DUPLICATE_STATE")
    reached = {0}
    pending = deque([0])
    zero_probability_edges = 0
    while pending:
        position = pending.popleft()
        physical_state, accumulated_fee = state_keys[position]
        selected_action = actions[position]
        if selected_action not in (1, 2, 3):
            continue
        for probability, successor, edge_fee in raw_edges[physical_state][selected_action - 1]:
            successor_position = state_index[(successor, accumulated_fee + Fraction(edge_fee))]
            require(successor_position > position, "E_GRAPH_ORDER")
            zero_probability_edges += probability == 0
            if successor_position not in reached:
                reached.add(successor_position)
                pending.append(successor_position)
    return reached, zero_probability_edges


def rebuild_inputs(locations, receipt, archive):
    require(receipt["source_protocol"] == SCIENTIFIC_PROTOCOL_IDENTITY, "E_SCIENTIFIC_PROTOCOL_BINDING")
    protocol = read_json(locations["protocol"], SCIENTIFIC_PROTOCOL_IDENTITY)
    evaluation_protocol = read_json(locations["evaluation_protocol"], EVALUATION_PROTOCOL_IDENTITY)
    require(evaluation_protocol["scientific_protocol"] == SCIENTIFIC_PROTOCOL_IDENTITY, "E_EVALUATION_SCIENTIFIC_BINDING")
    preparation = read_json(locations["preparation_result"], evaluation_protocol["preparation"])
    dataset = read_json(locations["dataset_root"] / "DATASET.json", protocol["dataset"])
    radius = Fraction(protocol["fit"]["radius"])
    require(radius == Fraction(receipt["radius"]) and 0 < radius < 1, "E_RADIUS")
    require(Fraction(receipt["fit_margin"]) == Fraction(1, 2**20), "E_MARGIN_PROFILE")
    risk_threshold = Fraction(protocol["risk"]["eta"])
    output_entry = dataset["global_arrays"]["out"]
    parent_outputs = numpy.frombuffer(read_bytes(locations["dataset_root"] / output_entry["file"], output_entry), dtype="<f8").reshape(-1, 4)
    matrix = archive["teacher_support_matrix"]
    require(matrix.ndim == 2 and matrix.shape[1] == 159 and numpy.isfinite(matrix).all(), "E_MATRIX")
    alias_groups = {scope: {} for scope in ("all_states", "teacher_support", "root")}
    conflicting_groups = {scope: set() for scope in alias_groups}
    conflicts = Counter()
    counts = Counter()
    exact_right_sides, world_indices = [], []
    largest_parent_score = Fraction(0)
    largest_gap_error = Fraction(0)
    for world_number, (case, prepared_case) in enumerate(zip(dataset["cases"], preparation["cases"], strict=True)):
        world = read_json(locations["dataset_root"] / case["world"]["file"], case["world"])
        saved = read_json(locations["preparation_root"] / prepared_case["case"]["file"], prepared_case["case"])
        require(case["name"] == prepared_case["name"] == saved["name"], "E_WORLD_NAME_BINDING")
        require(saved["world"] == case["world"] and saved["features"] == case["features"], "E_WORLD_FEATURE_BINDING")
        require(prepared_case["targets"] == saved["targets"] and prepared_case["audit"] == saved["augmented"], "E_PREPARED_CASE_BINDING")
        hidden = numpy.load(byte_streams.BytesIO(read_bytes(locations["dataset_root"] / case["features"]["file"], case["features"])), allow_pickle=False)
        state_keys = [(position, Fraction(fee)) for position, fee in saved["keys"]]
        actions = bytes.fromhex(saved["teacher_actions_hex"])
        require(len(actions) == len(state_keys) and state_keys[0] == (0, Fraction(0)), "E_STATE_ACTIONS")
        learned_law = world["raw_laws"]["learned"]
        support, zero_edges = formal_support(state_keys, actions, learned_law["edges"])
        counts.update(all_states=len(state_keys), teacher_support_states=len(support), zero_probability_edges_on_support=zero_edges)
        for position, (physical_state, accumulated_fee) in enumerate(state_keys):
            negative_hinge, central_hinge, positive_hinge = [max(accumulated_fee + offset - risk_threshold, Fraction(0)) for offset in (-1, 0, 1)]
            risk_scale = 1 + Fraction(5, 2) * (positive_hinge - negative_hinge)
            terminal_shift = Fraction(5, 2) * (negative_hinge + positive_hinge - 2 * central_hinge) / risk_scale
            belief_score = float(2 * Fraction(learned_law["posterior"][physical_state]) - 1)
            scores = numpy.array([0., *parent_outputs[case["start"] + physical_state, :3], -belief_score - float(terminal_shift), belief_score - float(terminal_shift)])
            desired_action, legal_mask = actions[position], world["masks"][physical_state]
            require(legal_mask[desired_action] and numpy.isfinite(scores).all(), "E_SCORES")
            alias_key = (hidden[physical_state].tobytes() + numpy.zeros(4).tobytes(), scores.tobytes(), bytes(legal_mask))
            scopes = ["all_states"] + (["teacher_support"] if position in support else []) + (["root"] if position == 0 else [])
            for scope in scopes:
                first_action = alias_groups[scope].setdefault(alias_key, desired_action)
                if first_action != desired_action:
                    conflicts[scope] += 1
                    conflicting_groups[scope].add(alias_key)
            if position not in support:
                continue
            features = numpy.concatenate([hidden[physical_state], [float(accumulated_fee), float(Fraction(6 - world["states"][physical_state]["tick"], 6)), float(terminal_shift), float(risk_scale)]])
            require(features.shape == (53,) and features[48] == 1 and numpy.isfinite(features).all() and numpy.max(numpy.abs(features)) <= 6, "E_FEATURES")
            largest_parent_score = max(largest_parent_score, *(abs(Fraction(float(score))) for score in scores[1:4]))
            for competitor, legal in enumerate(legal_mask):
                if not legal or competitor == desired_action:
                    continue
                exact_gap = Fraction(float(scores[competitor])) - Fraction(float(scores[desired_action]))
                if desired_action not in (1, 2, 3) and competitor not in (1, 2, 3):
                    counts["fixed_support_conflicts"] += exact_gap > 0 or (exact_gap == 0 and competitor < desired_action)
                    continue
                coefficients = numpy.zeros((3, 53))
                if desired_action in (1, 2, 3):
                    coefficients[desired_action - 1] = numpy.add(numpy.zeros(53), features)
                if competitor in (1, 2, 3):
                    coefficients[competitor - 1] = numpy.subtract(numpy.zeros(53), features)
                constraint_number = len(exact_right_sides)
                require(coefficients.ravel().tobytes() == matrix[constraint_number].tobytes(), "E_REBUILT_MATRIX")
                rounded_gap = float(scores[competitor] - scores[desired_action])
                compiled_right_side = float(rounded_gap + 2.**-20)
                require(numpy.float64(compiled_right_side).tobytes() == archive["teacher_support_rhs"][constraint_number].tobytes(), "E_REBUILT_RHS")
                gap_error = abs(Fraction(rounded_gap) - exact_gap)
                largest_gap_error = max(largest_gap_error, gap_error)
                counts["gap_rounding_differences"] += gap_error != 0
                exact_right_sides.append(exact_gap)
                world_indices.append(world_number)
    require(len(exact_right_sides) == len(matrix) == receipt["counts"]["teacher_support_constraints"], "E_CONSTRAINT_COUNT")
    require(counts["all_states"] == receipt["counts"]["all_states"] and counts["teacher_support_states"] == receipt["counts"]["teacher_support_states"], "E_STATE_COUNT")
    world_count = len(dataset["cases"])
    frequencies = numpy.bincount(world_indices, minlength=world_count)
    weights = 1. / (world_count * frequencies[world_indices])
    require(weights.tobytes() == archive["teacher_support_weights"].tobytes(), "E_WEIGHTS")
    summary = {"counts": dict(counts), "support_matrix_rhs_weights_word_equal": True, "worlds": world_count,
               "contributing_worlds": int(numpy.count_nonzero(frequencies)), "weight_sum": float(weights.sum()),
               "maximum_gap_rounding_error": str(largest_gap_error),
               "ablation_aliases": {scope: {"conflicting_occurrences": conflicts[scope], "conflicting_groups": len(conflicting_groups[scope])} for scope in alias_groups}}
    return matrix, exact_right_sides, radius, max(1, math.ceil(largest_parent_score)), summary


def integer_word(value, exponent):
    numerator, denominator = float(value).as_integer_ratio()
    require(denominator & (denominator - 1) == 0, "E_DYADIC_WORD")
    return numerator << (exponent - (denominator.bit_length() - 1))


def verify_witnesses(matrix, weak_right_sides, radius, parent_bound, review):
    matrix_exponent = max(float(value).as_integer_ratio()[1].bit_length() - 1 for value in matrix.ravel())
    unit_roundoff = Fraction(1, 2**53)
    rounding_factor = 128 * unit_roundoff / (1 - 128 * unit_roundoff)
    action_error_bound = rounding_factor * (parent_bound + 53 * 6) + Fraction(1, 2**1000)
    summaries = {}
    for mode, margin in (("weak_closed", Fraction(0)), ("strong_adjustable_margin", Fraction(1, 2**20))):
        saved = review["dual_witnesses"][mode]
        require(Fraction(saved["radius"]) == radius, "E_WITNESS_RADIUS")
        right_sides = [value + margin for value in weak_right_sides]
        multipliers = saved["sparse_lambda"]
        indices = [position for position, value in multipliers]
        require(multipliers and len(set(indices)) == len(indices), "E_MULTIPLIER_INDICES")
        require(all(type(position) is int and 0 <= position < len(matrix) and math.isfinite(value) and value >= 0 for position, value in multipliers), "E_MULTIPLIERS")
        right_exponent = max(value.denominator.bit_length() - 1 for value in right_sides)
        multiplier_exponent = max(float(value).as_integer_ratio()[1].bit_length() - 1 for position, value in multipliers)
        integer_dot = 0
        integer_transpose = [0] * matrix.shape[1]
        for position, multiplier in multipliers:
            integer_multiplier = integer_word(multiplier, multiplier_exponent)
            right_side = right_sides[position]
            integer_dot += (right_side.numerator << (right_exponent - (right_side.denominator.bit_length() - 1))) * integer_multiplier
            for column in numpy.flatnonzero(matrix[position]):
                integer_transpose[column] += integer_word(matrix[position, column], matrix_exponent) * integer_multiplier
        dual_dot = Fraction(integer_dot, 2**(right_exponent + multiplier_exponent))
        transpose_norm_squared = Fraction(sum(value * value for value in integer_transpose), 2**(2 * (matrix_exponent + multiplier_exponent)))
        require(dual_dot > 0 and transpose_norm_squared > 0, "E_DUAL_DOMAIN")
        lower_norm_squared = dual_dot * dual_dot / transpose_norm_squared
        require(dual_dot == Fraction(saved["dual_dot"]) and transpose_norm_squared == Fraction(saved["dual_vector_norm_squared"]), "E_DUAL_IDENTITY")
        require(lower_norm_squared == Fraction(saved["lower_norm_squared"]), "E_LOWER_BOUND_IDENTITY")
        allowance = 2 * action_error_bound * sum((Fraction(value) for position, value in multipliers), Fraction(0))
        reduced_dot = dual_dot - allowance
        summaries[mode] = {"integer_recheck_passed": True, "original_exact_lower_bound_equal": True,
            "lower_norm_squared_sha256": hashlib.sha256(str(lower_norm_squared).encode()).hexdigest(),
            "lower_norm_display": math.sqrt(float(lower_norm_squared)), "radius": str(radius),
            "radius_excluded_exact": dual_dot * dual_dot > radius * radius * transpose_norm_squared,
            "uniform_action_error_bound_display": float(action_error_bound), "weighted_roundoff_allowance_display": float(allowance),
            "conditional_F64_exclusion": reduced_dot > 0 and reduced_dot * reduced_dot > radius * radius * transpose_norm_squared,
            "actual_BLAS_arithmetic_profile_qualified": False, "nonzero_multiplier_count": sum(value > 0 for position, value in multipliers)}
    return summaries


def interrupted(*unused_arguments):
    raise TimeoutError("E_RESOURCE_LIMIT")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ("reference", "constraints", "review-result", "output"):
        parser.add_argument("--" + argument, type=Path, required=True)
    arguments = parser.parse_args()
    require(not arguments.output.exists(), "E_OUTPUT_EXISTS")
    resource.setrlimit(resource.RLIMIT_CPU, (33, 36))
    signal.signal(signal.SIGXCPU, interrupted)
    signal.signal(signal.SIGALRM, interrupted)
    signal.alarm(60)
    result = {"schema": "portable-risk159-dual-witness-verification-v1", "completed": False,
              "solver_calls": 0, "teacher_DP_calls": 0, "model_forwards": 0, "new_fits": 0, "sampling": 0}
    try:
        review = read_json(arguments.review_result)
        require(review["completed"] and review["schema"] == "independent-dual-witness-recheck-v1", "E_REVIEW_SCHEMA")
        constraint_path = arguments.constraints / "CONSTRAINTS.private.npz" if arguments.constraints.is_dir() else arguments.constraints
        receipt = read_json(constraint_path.parent / "AUDIT.json")
        require(receipt["constraints"] == review["constraints"], "E_CONSTRAINT_BINDING")
        packed = read_bytes(constraint_path, receipt["constraints"])
        with numpy.load(byte_streams.BytesIO(packed), allow_pickle=False) as archive:
            matrix, right_sides, radius, parent_bound, audit = rebuild_inputs(reference_locations(arguments.reference), receipt, archive)
        for scope, summary in audit["ablation_aliases"].items():
            require(all(summary[field] == review["ablation_aliases"][scope][field] for field in summary), "E_ALIAS_IDENTITY")
        result.update(audit=audit, dual_witnesses=verify_witnesses(matrix, right_sides, radius, parent_bound, review),
                      source=identity(read_bytes(__file__)), review_result=identity(read_bytes(arguments.review_result)),
                      constraints=receipt["constraints"], numpy_version=numpy.__version__, completed=True)
    except BaseException as error:
        result["failure_class"] = type(error).__name__
        result["failure_identifier"] = str(error) if type(error) is ValueError and str(error).startswith("E_") else "E_VERIFICATION_FAILED"
    finally:
        signal.alarm(0)
        result["CPU_seconds"] = time.process_time()
        result["peak_rss_kib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        arguments.output.parent.mkdir(parents=True, exist_ok=True)
        with arguments.output.open("x", encoding="utf-8") as destination:
            json.dump(result, destination, sort_keys=True, indent=2, allow_nan=False)
            destination.write("\n")
        print(json.dumps({"completed": result["completed"], "CPU_seconds": result["CPU_seconds"]}))
    return 0 if result["completed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
