"""Independent archived-coefficient certificates and actual-path replay; no fit."""
import os
for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[key] = "1"
from fractions import Fraction
from itertools import combinations
from pathlib import Path
import hashlib
import importlib.util
import json
import math
import platform
import time
import numpy as np

ROOT = Path(__file__).parent
RESULT = ROOT / "extracted/result"
COLLECTIONS = ROOT.parent / "results"
TRAIN = Path("/home/agent/ndu_generator_bridge_r2/restored/old_bundle/data/train.npz")
MODEL = Path("/home/agent/ndu_generator_bridge_r2/restored/source/numpy_model.py")
OUT = ROOT / "INDEPENDENT_EXACT_PORTFOLIO_REVIEW.json"
TOLERANCE = 2e-12

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def rational(item):
    value = Fraction(int(item["numerator"]), int(item["denominator"]))
    assert float(value) == item["float"]
    return value

def identity(array):
    array = np.ascontiguousarray(array)
    header = json.dumps({"shape": list(array.shape), "dtype": array.dtype.str}, sort_keys=True).encode()
    return hashlib.sha256(header + b"\0" + array.tobytes()).hexdigest()

def main():
    assert not OUT.exists()
    started, cpu = time.perf_counter(), time.process_time()
    protocol = json.loads((ROOT / "extracted/src/PROTOCOL.json").read_text())
    summary = json.loads((RESULT / "STUDY_SUMMARY.json").read_text())
    coefficients = json.loads((RESULT / "COEFFICIENTS.json").read_text())["coefficients"]
    solutions = json.loads((RESULT / "SOLUTIONS.json").read_text())
    assert len(solutions) == 4 * 39 == 156
    assert sha(TRAIN) == protocol["original_training"]["sha256"]
    assert sha(MODEL) == protocol["reference_numpy_model"]["sha256"]
    with np.load(TRAIN, allow_pickle=False) as archive:
        data = {key: archive[key].copy() for key in archive.files}
    assert len(data["id"]) == 1078
    assert {key: identity(value) for key, value in data.items()} == summary["training_array_identities"]
    exact, parameters = {}, {}
    for candidate in protocol["candidates"]:
        collection = COLLECTIONS / ("r3_seed" + str(candidate["seed"]))
        for name, expected in protocol["frozen_r3_sources"].items():
            assert sha(collection / "r3" / name) == expected
        source = collection / "result"
        assert sha(source / "CANDIDATE_SEAL.json") == candidate["candidate_seal_sha256"]
        assert sha(source / (candidate["model"] + ".npz")) == candidate["parameters_sha256"]
        law = source / (candidate["model"] + "_training_law.npz")
        assert sha(law) == candidate["training_law_sha256"]
        with np.load(law, allow_pickle=False) as values:
            assert np.array_equal(values["id"], data["id"])
            means = tuple(sum((Fraction.from_float(float(x)) for x in values[key]), Fraction()) / 1078
                          for key in ("moment", "macs"))
        recorded = coefficients[candidate["id"]]
        assert means == (rational(recorded["moment"]), rational(recorded["expected_compute"]))
        exact[candidate["id"]] = means
        with np.load(source / (candidate["model"] + ".npz"), allow_pickle=False) as values:
            parameters[candidate["id"]] = {key: values[key].copy() for key in values.files}
    feasible = []
    enumerated_total = 0
    for ordinal, solution in enumerate(solutions):
        group, budget_index = divmod(ordinal, 39)
        pool = protocol["pools"][group]
        budget = Fraction(protocol["budget_grid"][budget_index])
        assert (solution["pool_index"], solution["budget_index"], solution["pool"]) == (group, budget_index, pool["name"])
        assert rational(solution["budget"]) == budget
        names = pool["candidate_ids"]
        minimum = min(exact[name][1] for name in names)
        assert rational(solution["minimum_candidate_compute"]) == minimum
        if budget < minimum:
            assert solution["status"] == "infeasible" and solution["weights"] == []
            continue
        assert solution["status"] == "optimal"
        vertices = [(exact[name][0], exact[name][1], {name: Fraction(1)})
                    for name in names if exact[name][1] <= budget]
        for first, second in combinations(names, 2):
            m1, c1 = exact[first]
            m2, c2 = exact[second]
            if c1 == c2:
                continue
            weight = (c2 - budget) / (c2 - c1)
            if 0 < weight < 1:
                vertices.append((weight * m1 + (1 - weight) * m2, budget,
                                 {first: weight, second: 1 - weight}))
        best = min(vertices, key=lambda item: (item[0], item[1], len(item[2]), tuple(sorted(item[2]))))
        weights = {item["name"]: rational(item["weight"]) for item in solution["weights"]}
        assert weights == best[2] and sum(weights.values()) == 1 and all(value > 0 for value in weights.values())
        objective = sum(weights[name] * exact[name][0] for name in weights)
        cost = sum(weights[name] * exact[name][1] for name in weights)
        assert (objective, cost) == best[:2]
        assert objective == rational(solution["objective_moment"]) and cost == rational(solution["expected_compute"])
        multiplier = rational(solution["dual_multiplier"])
        assert multiplier >= 0 and cost <= budget and multiplier * (cost - budget) == 0
        intercept = min(exact[name][0] + multiplier * exact[name][1] for name in names)
        dual = intercept - multiplier * budget
        assert objective == dual == rational(solution["dual_value"])
        proof = solution["optimality_proof"]
        assert rational(proof["primal_dual_gap"]) == rational(proof["complementarity_residual"]) == 0
        assert proof["enumerated_vertices"] == len(vertices)
        assert rational(solution["budget_slack"]) == budget - cost
        for name in names:
            reduced = exact[name][0] + multiplier * exact[name][1] - intercept
            assert reduced >= 0 and reduced == rational(proof["reduced_costs"][name])
            if name in weights:
                assert reduced == 0
        enumerated_total += len(vertices)
        feasible.append(solution)
    assert len(feasible) == 131 and len(solutions) - len(feasible) == 25
    # Actual data happened to choose pure policies; no mixture lottery was exercised.
    assert all(len(solution["weights"]) == 1 for solution in feasible)
    traces = [json.loads(line) for line in (RESULT / "AUDIT_TRACES.jsonl").read_text().splitlines()]
    assert len(traces) == len(feasible) * 16 == 2096
    with np.load(RESULT / "AUDIT_OUTPUTS.npz", allow_pickle=False) as archive:
        arrays = {key: archive[key].copy() for key in archive.files}
    image_stream = np.frombuffer((RESULT / "AUDIT_IMAGES.f64le").read_bytes(), dtype="<f8").reshape(-1, 64)
    assert np.array_equal(image_stream, arrays["image"])
    spec = importlib.util.spec_from_file_location("independent_r5_reference_model", MODEL)
    model = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(model)
    names = [item["id"] for item in protocol["candidates"]]
    maxima = {name: 0.0 for name in ("scores", "action_probability", "token_probability", "image", "path_probability", "quality", "net", "moment")}
    def compare(name, actual, recorded):
        error = float(np.max(np.abs(np.asarray(actual) - np.asarray(recorded))))
        maxima[name] = max(maxima[name], error)
        assert error <= TOLERANCE, (name, error)
    above_budget = 0
    route_cost = {"STOP": 5992, "T": 9292, "TI": 14220, "I": 11020, "IT": 14220}
    for index, trace in enumerate(traces):
        solution, row = feasible[index // 16], index % 16
        group, budget_index = solution["pool_index"], solution["budget_index"]
        selected = solution["weights"][0]["name"]
        selection = trace["selection"]
        assert trace["audit_index"] == index and trace["input_id"] == int(data["id"][row])
        assert (trace["pool_index"], trace["budget_index"]) == (group, budget_index)
        assert selection["selected_policy"] == selected and rational(trace["selected_policy_weight"]) == 1
        assert selection["whole_policy_selected_before_generation"] and selection["candidate_forward_calls"] == 1
        assert selection["selector_random_bit_requests"] == selection["selector_integer_rejections"] == 0
        weights = {key[2:]: value for key, value in parameters[selected].items() if key.startswith("g/")}
        h, text_logits, image_logits = (value[0] for value in model._draft(weights, np.asarray(data["x"][row], np.float32)[None, :]))
        rng = np.random.default_rng(np.random.SeedSequence([protocol["execution_semantics"]["model_seed_sequence_prefix"], group, budget_index, row]))
        probabilities = model._softmax(text_logits)
        token = int(rng.choice(10, p=probabilities))
        probability, calls, cost, route = float(probabilities[token]), 1, 5792, ""
        for event_index, event in enumerate(trace["actual_policy_trace"]):
            assert token == event["token"] and cost == event["spent_before"]
            context = model._context(h, token, model._sigmoid(image_logits))
            features = np.concatenate((context, model._softmax(text_logits)))
            head = {"": "root", "T": "after_t", "I": "after_i"}[route]
            scores = features @ parameters[selected]["p/" + head + ".weight"][token] + parameters[selected]["p/" + head + ".bias"][token]
            compare("scores", scores, event["scores"])
            if not route:
                action_p = model._softmax(np.concatenate(([0.0], (scores - 0.02) / 0.05)))
                choice = int(rng.choice(3, p=action_p)); action = ("", "T", "I")[choice]; controller = 200
            else:
                continuation = float(model._sigmoid((scores[0] - 0.02) / 0.05))
                action_p = np.asarray([1 - continuation, continuation])
                choice = int(rng.choice(2, p=action_p)); action = "" if choice == 0 else ("I" if route == "T" else "T"); controller = 100
            calls += 1
            compare("action_probability", action_p, event["action_probabilities"])
            assert event["action"] == (action or "STOP") and event["controller_macs"] == controller
            probability *= float(action_p[choice]); cost += controller
            if action == "T":
                text_logits = text_logits + model._refine(weights, "text_refiner", context)
                probabilities = model._softmax(text_logits); token = int(rng.choice(10, p=probabilities)); calls += 1
                compare("token_probability", probabilities, event["token_probabilities"])
                assert token == event["next_token"]
                probability *= float(probabilities[token]); cost += 3200
            elif action == "I":
                image_logits = image_logits + model._refine(weights, "image_refiner", context); cost += 4928
            route += action
            if not action:
                assert event_index == len(trace["actual_policy_trace"]) - 1
        image = model._sigmoid(image_logits)
        assert trace["route"] == (route or "STOP") and cost == trace["macs"] == route_cost[route or "STOP"] <= 18000
        assert token == trace["token"] and calls == trace["model_choice_calls"]
        compare("image", image, arrays["image"][index])
        assert identity(arrays["image"][index]) == trace["image_identity"]
        compare("path_probability", probability, trace["component_path_probability_float"])
        compare("path_probability", probability, trace["extended_mixture_path_probability_float"])
        target = np.asarray(data["target"][row], np.float64)
        quality_weights = 1 + 3 * target; quality_weights /= quality_weights.sum()
        quality = float((token == int(data["label"][row])) * (1 - np.sum(quality_weights * (image - target) ** 2)))
        net = quality - 5e-6 * cost; moment = math.exp(-2 * net)
        for key, value in (("quality", quality), ("net", net), ("moment", moment)):
            compare(key, value, trace[key]); compare(key, value, arrays[key][index])
        for key, value in (("input_id", data["id"][row]), ("pool_index", group), ("budget_index", budget_index), ("candidate_index", names.index(selected)), ("token", token), ("macs", cost), ("selector_bits", 0), ("selector_rejections", 0), ("model_choice_calls", calls)):
            assert arrays[key][index] == value
        exceeds = Fraction(cost) > rational(solution["budget"])
        assert trace["path_exceeds_expected_budget"] == exceeds
        above_budget += int(exceeds)
    assert above_budget == summary["selector_and_dispatch_work"]["audit_paths_above_expected_budget"] == 154
    report = {"schema": "hepta.ndu.independent-exact-portfolio-review.v1", "all_passed": True,
              "review_source_sha256": sha(Path(__file__)), "original_zip_sha256": sha(ROOT / "portfolio_artifacts.zip"),
              "coefficient_means_recomputed_exactly": 18, "training_rows_per_coefficient": 1078,
              "registered_lps_checked": 156, "feasible": 131, "infeasible": 25,
              "vertices_independently_enumerated": enumerated_total, "all_exact_primal_dual_gaps_zero": True,
              "two_policy_solutions": 0, "mixture_lottery_exercised_on_real_data": False,
              "actual_full_paths_replayed": 2096, "pixels_compared": 2096 * 64,
              "archived_npz_image_stream_bitwise_equal": True, "actual_paths_above_expected_budget": above_budget,
              "maximum_absolute_differences": maxima, "f64_replay_absolute_tolerance": TOLERANCE,
              "selected_dense_mac_hard_cap": 18000, "actual_max_dense_macs": int(arrays["macs"].max()),
              "used_r5_optimizer_or_dispatch": False, "used_r3_rollout": False,
              "new_data_read": False, "parameters_trained_or_modified": False,
              "scope": "Stored F64 original-training law coefficients, finite candidate LP, and finite seeded execution audit; expected MAC is not a per-path or all-overhead budget guarantee.",
              "wall_seconds": time.perf_counter() - started, "process_cpu_seconds": time.process_time() - cpu,
              "environment": {"python": platform.python_version(), "numpy": np.__version__}}
    OUT.write_text(json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n")
    print(json.dumps(report, allow_nan=False))

if __name__ == "__main__":
    try:
        main()
    except BaseException as error:
        failure = ROOT / "INDEPENDENT_EXACT_PORTFOLIO_REVIEW_FAILED.json"
        if not failure.exists():
            failure.write_text(json.dumps({"all_passed": False, "error_type": type(error).__name__, "error": str(error)}, indent=2) + "\n")
        raise
