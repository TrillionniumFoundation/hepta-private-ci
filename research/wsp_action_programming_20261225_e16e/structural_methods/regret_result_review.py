import argparse
import ast
from collections import defaultdict
from fractions import Fraction
import gzip
import hashlib
import json
import math
from pathlib import Path
import resource
import signal
import struct
import sys
import time
import zipfile


WORLD_COUNT = 177
STATE_COUNT = 80425
LAWS = ("learned", "independent")
BASELINES = ("e6", "zero159")
METRICS = ("mean", "pooled_CVaR95", "calls", "J", "F_eta", "eta_gap")
QUANTILE_LEVEL = Fraction(19, 20)
RISK_PRICE = Fraction(1, 4)
CALL_PRICE = Fraction(1, 100)
CPU_DEADLINE = 52


def require(condition, message):
    if not condition:
        raise ValueError(message)


def budget_check():
    if time.process_time() >= CPU_DEADLINE:
        raise TimeoutError("Independent review CPU allocation exhausted")


def interrupted(signum, frame):
    raise TimeoutError("Independent review process resource limit")


def identity(payload):
    return {"bytes": len(payload), "sha256": hashlib.sha256(payload).hexdigest()}


def file_identity(path):
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as stream:
        while block := stream.read(1048576):
            size += len(block)
            digest.update(block)
            budget_check()
    return {"bytes": size, "sha256": digest.hexdigest()}


def check_pin(observed, expected):
    require(all(observed[field] == expected[field] for field in ("bytes", "sha256")), "Artifact identity mismatch")


def member_path(root, relative):
    relative_path = Path(relative)
    require(not relative_path.is_absolute() and ".." not in relative_path.parts, "Unsafe member path")
    resolved = (root / relative_path).resolve(strict=True)
    require(resolved.is_relative_to(root.resolve()), "Artifact escapes its declared root")
    return resolved


def read_bytes(path, expected=None, limit=4194304):
    require(path.stat().st_size <= limit, "Artifact exceeds declared read limit")
    payload = path.read_bytes()
    observed = identity(payload)
    if expected is not None:
        check_pin(observed, expected)
    return payload, observed


def read_json(path, expected=None):
    payload, observed = read_bytes(path, expected)
    return json.loads(gzip.decompress(payload) if payload[:2] == b"\x1f\x8b" else payload), observed


def rational_encoding(value):
    magnitude = abs(value.numerator)
    numerator = magnitude.to_bytes((magnitude.bit_length() + 7) // 8, "big")
    denominator = value.denominator.to_bytes((value.denominator.bit_length() + 7) // 8, "big")
    return bytes([value < 0]) + len(numerator).to_bytes(8, "big") + numerator + len(denominator).to_bytes(8, "big") + denominator


def scalar(value):
    displayed = float(value)
    lower = math.nextafter(displayed, -math.inf) if Fraction(displayed) > value else displayed
    upper = math.nextafter(displayed, math.inf) if Fraction(displayed) < value else displayed
    result = {"display": displayed, "lower": lower, "upper": upper,
              "exact_rational_identity_sha256": hashlib.sha256(rational_encoding(value)).hexdigest()}
    if max(abs(value.numerator).bit_length(), value.denominator.bit_length()) <= 4096:
        result["exact"] = str(value)
    return result


def verify_scalar(value, saved):
    require(Fraction(saved["lower"]) <= value <= Fraction(saved["upper"]), "Reported scalar enclosure mismatch")
    require(hashlib.sha256(rational_encoding(value)).hexdigest() == saved["exact_rational_identity_sha256"], "Reported exact scalar identity mismatch")
    if "exact" in saved:
        require(value == Fraction(saved["exact"]), "Reported exact scalar mismatch")


def exact_sum(values):
    values = list(values)
    denominator = 1
    for value in values:
        denominator = math.lcm(denominator, value.denominator)
    require(denominator.bit_length() <= 1048576, "Exact aggregation denominator cap")
    return Fraction(sum(value.numerator * (denominator // value.denominator) for value in values), denominator)


def cdf_metrics(payoff, calls, eta):
    ordered = sorted((-reward, mass) for reward, mass in payoff.items() if mass)
    require(ordered and all(mass > 0 for unused_loss, mass in ordered), "Invalid CDF masses")
    mass_denominator = 1
    value_denominator = eta.denominator
    for loss, mass in ordered:
        mass_denominator = math.lcm(mass_denominator, mass.denominator)
        value_denominator = math.lcm(value_denominator, loss.denominator)
    require(mass_denominator.bit_length() <= 1048576, "CDF denominator cap")
    cumulative = 0
    weighted_loss = 0
    eta_excess = 0
    quantile = None
    quantile_previous = 0
    quantile_cumulative = 0
    scaled_rows = []
    eta_integer = eta.numerator * (value_denominator // eta.denominator)
    digest = hashlib.sha256(rational_encoding(Fraction(mass_denominator)))
    for loss, mass in ordered:
        mass_integer = mass.numerator * (mass_denominator // mass.denominator)
        loss_integer = loss.numerator * (value_denominator // loss.denominator)
        previous = cumulative
        cumulative += mass_integer
        weighted_loss += loss_integer * mass_integer
        eta_excess += max(loss_integer - eta_integer, 0) * mass_integer
        if quantile is None and 20 * cumulative >= 19 * mass_denominator:
            quantile = loss
            quantile_previous, quantile_cumulative = previous, cumulative
        scaled_rows.append((loss_integer, mass_integer))
        digest.update(rational_encoding(loss))
        digest.update(rational_encoding(Fraction(cumulative)))
    require(cumulative == mass_denominator, "Pooled CDF does not normalize to one")
    require(20 * quantile_previous < 19 * mass_denominator <= 20 * quantile_cumulative, "Left quantile boundary mismatch")
    quantile_integer = quantile.numerator * (value_denominator // quantile.denominator)
    excess = sum(max(loss_integer - quantile_integer, 0) * mass_integer for loss_integer, mass_integer in scaled_rows)
    denominator = value_denominator * mass_denominator
    mean = Fraction(-weighted_loss, denominator)
    tail = quantile + 20 * Fraction(excess, denominator)
    utility = mean - RISK_PRICE * tail - CALL_PRICE * calls
    support = mean - RISK_PRICE * eta - 5 * Fraction(eta_excess, denominator) - CALL_PRICE * calls
    require(utility >= support, "Fixed-eta support exceeds optimized CVaR objective")
    return {"mean": mean, "pooled_CVaR95": tail, "calls": calls, "J": utility,
            "F_eta": support, "eta_gap": utility - support}, {
                "atoms": len(ordered), "left_VaR95": scalar(quantile), "mass_before_VaR": scalar(Fraction(quantile_previous, mass_denominator)),
                "mass_through_VaR": scalar(Fraction(quantile_cumulative, mass_denominator)), "full_CDF_encoding_sha256": digest.hexdigest(),
                "CDF_mass_denominator_bits": mass_denominator.bit_length()}


def self_check():
    examples = (({Fraction(1): Fraction(94, 100), Fraction(): Fraction(4, 100), Fraction(-3): Fraction(2, 100)}, Fraction(6, 5)),
                ({Fraction(1): Fraction(19, 20), Fraction(-3): Fraction(1, 20)}, Fraction(3)),
                ({Fraction(-2): Fraction(1)}, Fraction(2)))
    for distribution, expected_tail in examples:
        computed, unused_cdf = cdf_metrics(distribution, Fraction(1), Fraction(1))
        require(computed["pooled_CVaR95"] == expected_tail, "Independent CDF arithmetic check failed")
    return {"quantile_atom_and_exact_boundary_checks": len(examples), "passed": True}


def load_reference(reference_path, contract):
    mapping = {}
    origin = reference_path
    if reference_path.is_file():
        mapping, unused_identity = read_json(reference_path)
        origin = reference_path.parent
    protocol_path = origin / mapping.get("protocol", "PROTOCOL.json")
    protocol, protocol_identity = read_json(protocol_path)
    require(protocol_identity["sha256"] == contract["scientific_protocol_sha256"], "Scientific protocol identity mismatch")
    evaluation, evaluation_identity = read_json(origin / mapping.get("evaluation_protocol", "EVALUATION_PROTOCOL.json"))
    require(evaluation_identity["sha256"] == contract["prior_evaluation_protocol_sha256"], "Evaluation protocol identity mismatch")
    preparation, preparation_identity = read_json(origin / mapping.get("preparation_result", "PREPARATION_RESULT.json"), evaluation["preparation"])
    dataset_root = (origin / mapping["dataset_root"]) if "dataset_root" in mapping else Path(protocol["dataset_root"])
    prepared_root = (origin / mapping["preparation_root"]) if "preparation_root" in mapping else Path(protocol["preparation_output"])
    dataset, dataset_identity = read_json(dataset_root / "DATASET.json", protocol["dataset"])
    require(len(dataset["cases"]) == len(preparation["cases"]) == WORLD_COUNT, "Reference world count mismatch")
    require(Fraction(protocol["risk"]["alpha"]) == QUANTILE_LEVEL and Fraction(protocol["risk"]["gamma"]) == RISK_PRICE, "Risk contract mismatch")
    require(Fraction(protocol["risk"]["cost_per_decision"]) == CALL_PRICE and Fraction(protocol["risk"]["lambda_hinge"]) == 5, "Cost contract mismatch")
    return {"protocol": protocol, "dataset": dataset, "preparation": preparation,
            "dataset_root": dataset_root, "prepared_root": prepared_root,
            "identities": {"scientific_protocol": protocol_identity, "evaluation_protocol": evaluation_identity,
                           "preparation_result": preparation_identity, "dataset": dataset_identity}}


def numpy_header(stream):
    require(stream.read(6) == b"\x93NUMPY", "Invalid frozen array format")
    version = stream.read(2)
    require(version in (b"\x01\x00", b"\x02\x00"), "Unsupported frozen array version")
    header_size = int.from_bytes(stream.read(2 if version[0] == 1 else 4), "little")
    require(header_size <= 65536, "Oversized array header")
    header = ast.literal_eval(stream.read(header_size).decode("latin1").strip())
    require(header["descr"] == "<f8" and header["fortran_order"] is False, "Array dtype or order mismatch")
    return header["shape"]


def verify_constraint_weights(run_root, family, audit, scopes):
    archive_pin = family["constraints"]
    archive_path = member_path(run_root, archive_pin["file"])
    check_pin(file_identity(archive_path), archive_pin)
    reports = {}
    with zipfile.ZipFile(archive_path) as archive:
        expected = {scope + suffix + ".npy" for scope in scopes for suffix in ("_matrix", "_rhs", "_weights")}
        require(set(archive.namelist()) == expected and len(archive.namelist()) == len(expected), "Constraint archive members mismatch")
        for scope in scopes:
            with archive.open(scope + "_matrix.npy") as stream:
                shape = numpy_header(stream)
            require(len(shape) == 2 and shape[1] == 159 and shape[0] == audit["counts"][scope + "_adjustable_pairs"], "Constraint dimensions mismatch")
            for suffix in ("_rhs", "_weights"):
                with archive.open(scope + suffix + ".npy") as stream:
                    require(numpy_header(stream) == (shape[0],), "Constraint vector shape mismatch")
                    require(shape[0] * 8 <= 8388608, "Constraint vector size cap")
                    payload = stream.read(shape[0] * 8 + 1)
                require(len(payload) == shape[0] * 8, "Constraint vector byte count mismatch")
                values = [value[0] for value in struct.iter_unpack("<d", payload)]
                require(all(math.isfinite(value) for value in values), "Nonfinite constraint coefficient")
                if suffix == "_weights":
                    require(all(value > 0 for value in values), "Nonpositive regret weight")
                    reports[scope] = {"rows": shape[0], "weight_minimum": min(values), "weight_maximum": max(values),
                                      "positive_finite_weights": True, "weight_data_sha256": hashlib.sha256(payload).hexdigest()}
    return reports


def budgets(candidate, baseline):
    return {"mean": candidate["mean"] >= baseline["mean"], "risk": candidate["pooled_CVaR95"] <= baseline["pooled_CVaR95"],
            "calls": candidate["calls"] <= baseline["calls"], "NDU_strict": candidate["J"] > baseline["J"]}


def optional_regret_replay(reference, cases, labels, eta, metrics, progress):
    if time.process_time() >= 37:
        return {"completed": False, "omitted": True, "reason": "Less than fifteen CPU seconds remain after required verification"}
    started = time.process_time()
    upper_totals = {label: [] for label in labels}
    gap_totals = {label: [] for label in labels}
    identity_totals = {label: [] for label in labels}
    visited_worlds = 0
    try:
        for case in cases:
            budget_check()
            world, unused_pin = read_json(member_path(reference["dataset_root"], case["source_world"]["file"]), case["source_world"])
            keys, teacher_actions = case["keys"], case["teacher_actions"]
            positions = {key: position for position, key in enumerate(keys)}
            masks = [world["masks"][physical] for physical, fee in keys]
            raw = world["raw_laws"]["learned"]
            physical_edges = []
            for physical, mask in enumerate(world["masks"]):
                choices = [None] * 6
                for action in (1, 2, 3):
                    original = raw["edges"][physical][action - 1]
                    if not mask[action]:
                        require(not original, "Illegal learned continuation edge")
                        continue
                    decoded = [(Fraction(float(probability)), child, Fraction(float(fee))) for probability, child, fee in original]
                    total = exact_sum(probability for probability, child, fee in decoded)
                    require(total > 0 and all(probability >= 0 and child > physical and fee >= 0 for probability, child, fee in decoded), "Invalid learned DAG row")
                    choices[action] = [(probability / total, child, fee) for probability, child, fee in decoded]
                physical_edges.append(choices)
            edges = []
            posterior = []
            for position, (physical, fee) in enumerate(keys):
                choices = [None] * 6
                posterior.append(Fraction(float(raw["posterior"][physical])))
                for action in (1, 2, 3):
                    if physical_edges[physical][action] is not None:
                        choices[action] = [(probability, positions[child, fee + price], price) for probability, child, price in physical_edges[physical][action]]
                        require(all(child > position for probability, child, price in choices[action]), "Augmented graph is not acyclic")
                edges.append(choices)
            values = [Fraction()] * len(keys)
            regrets = [None] * len(keys)
            for position in reversed(range(len(keys))):
                if position % 128 == 0:
                    budget_check()
                fee = keys[position][1]
                payoff_values = (Fraction(-fee), Fraction(1) - fee, Fraction(-1) - fee)
                utilities = [reward - 5 * max(-reward - eta, Fraction()) for reward in payoff_values]
                belief = posterior[position]
                alternatives = [utilities[0] - CALL_PRICE, None, None, None,
                                (1 - belief) * utilities[1] + belief * utilities[2] - CALL_PRICE,
                                belief * utilities[1] + (1 - belief) * utilities[2] - CALL_PRICE]
                for action in (1, 2, 3):
                    if edges[position][action] is not None:
                        alternatives[action] = exact_sum(probability * values[child] for probability, child, price in edges[position][action]) - CALL_PRICE
                selected = teacher_actions[position]
                require(masks[position][selected], "Illegal saved teacher action")
                values[position] = alternatives[selected]
                regrets[position] = [values[position] - alternative if legal else None for alternative, legal in zip(alternatives, masks[position], strict=True)]
                require(all(regret is None or regret >= 0 for regret in regrets[position]), "Frozen teacher is not Bellman optimal")
            require(values[0] == case["teacher_root"], "Frozen teacher root value mismatch")
            upper = [Fraction()] * len(keys)
            upper[0] = Fraction(1)
            for position, choices in enumerate(edges):
                upper[position] = min(Fraction(1), upper[position])
                for action in (1, 2, 3):
                    for probability, child, price in choices[action] or ():
                        upper[child] += upper[position] * probability
            cache = {}
            for label in labels:
                budget_check()
                actions = case["actions"][label]
                if actions not in cache:
                    visits = [Fraction()] * len(keys)
                    visits[0] = Fraction(1)
                    payoff = defaultdict(Fraction)
                    calls = Fraction()
                    telescoped = Fraction()
                    bound = Fraction()
                    for position, action in enumerate(actions):
                        require(masks[position][action], "Illegal frozen evaluated action")
                        bound += upper[position] * regrets[position][action]
                        mass = visits[position]
                        require(0 <= mass <= upper[position], "Actual occupancy exceeds all-policy envelope")
                        if not mass:
                            continue
                        calls += mass
                        telescoped += mass * regrets[position][action]
                        fee = keys[position][1]
                        if action == 0:
                            payoff[-fee] += mass
                        elif action in (4, 5):
                            correct = posterior[position] if action == 5 else 1 - posterior[position]
                            payoff[1 - fee] += mass * correct
                            payoff[-1 - fee] += mass * (1 - correct)
                        else:
                            for probability, child, price in edges[position][action]:
                                visits[child] += mass * probability
                    cache[actions] = {"payoff": {reward: mass for reward, mass in payoff.items() if mass},
                                      "calls": calls, "identity": telescoped, "bound": bound}
                replay = cache[actions]
                saved = case["saved"]["learned"][label]
                require(replay["payoff"] == saved["payoff"] and replay["calls"] == saved["calls"], "Independent learned-law replay differs from saved PMF or calls")
                support_without_eta = saved["mean"] - 5 * exact_sum(mass * max(-reward - eta, Fraction()) for reward, mass in saved["payoff"].items()) - CALL_PRICE * saved["calls"]
                gap = values[0] - support_without_eta
                require(gap == replay["identity"] and 0 <= gap <= replay["bound"], "Bellman regret identity or all-policy bound failed")
                gap_totals[label].append(gap / WORLD_COUNT)
                identity_totals[label].append(replay["identity"] / WORLD_COUNT)
                upper_totals[label].append(replay["bound"] / WORLD_COUNT)
            visited_worlds += 1
            progress["optional_worlds_completed"] = visited_worlds
        teacher_support = exact_sum(case["teacher_root"] / WORLD_COUNT for case in cases) - RISK_PRICE * eta
        reported = {}
        for label in labels:
            gap = exact_sum(gap_totals[label])
            require(gap == teacher_support - metrics["learned"][label]["F_eta"], "Pooled fixed-eta regret identity mismatch")
            reported[label] = {"actual_fixed_eta_gap": scalar(gap), "visitation_regret": scalar(exact_sum(identity_totals[label])),
                               "all_policy_actual_action_regret_upper": scalar(exact_sum(upper_totals[label]))}
        return {"completed": True, "worlds": visited_worlds, "labels": len(labels), "law": "learned",
                "frozen_teacher_Bellman_verification": True, "new_teacher_policy_generation": False,
                "independent_learned_PMF_and_calls_replay": True, "actual_action_bounds": reported,
                "CPU_seconds": time.process_time() - started}
    except Exception as error:
        return {"completed": False, "worlds_completed": visited_worlds, "error_type": type(error).__name__,
                "error": str(error), "global_bound_claim": False, "CPU_seconds": time.process_time() - started}


def analyze(options, progress, derived):
    preflight, preflight_identity = read_json(options.preflight)
    check_pin(identity(Path(__file__).read_bytes()), preflight["verifier_source"])
    run_root = options.run.resolve(strict=True)
    intent, intent_identity = read_json(run_root / "INTENT.json", preflight["intent"])
    family, family_identity = read_json(run_root / "FAMILY_BEFORE_EVALUATION.json", preflight["family"])
    protocol = intent["protocol"]
    directions = protocol["directions"]
    edited = sorted(direction + "__" + suffix for direction in directions for suffix in ("endpoint", "ray"))
    labels = [*BASELINES, *edited]
    require(labels == preflight["labels"] and len(labels) == 10 and set(family["parameters"]) == set(edited), "Frozen family mismatch")
    require(family["candidate_reselection"] is False and Fraction(protocol["world_weight"]) == Fraction(1, WORLD_COUNT), "Family or world weights changed")
    result, result_identity = read_json(run_root / "RESULT.private.json")
    require(result["completed"] is True, "Experiment has not completed successfully; outcome reads are forbidden")
    check_pin(family_identity, result["family"])
    require(result["constraints"] == family["constraints"], "Constraint provenance mismatch")
    progress["phase"] = "required_independent_PMF_verification"
    checks = self_check()
    reference = load_reference(options.reference, protocol)
    eta = Fraction(reference["protocol"]["risk"]["eta"])
    radius = Fraction(protocol["radius"])
    require(radius == Fraction(reference["protocol"]["fit"]["radius"]), "Radius contract mismatch")
    parameters, parameter_reports = {}, {}
    for label in edited:
        pin = family["parameters"][label]
        payload, unused_identity = read_bytes(member_path(run_root, pin["file"]), pin)
        require(len(payload) == 159 * 8, "Wrong parameter shape")
        values = struct.unpack("<159d", payload)
        require(all(math.isfinite(value) for value in values), "Nonfinite parameter")
        norm_squared = exact_sum(Fraction(value) ** 2 for value in values)
        require(norm_squared <= radius * radius, "Parameter violates exact norm radius")
        parameters[label] = values
        parameter_reports[label] = {"pin": pin, "norm_squared": scalar(norm_squared), "exact_radius_pass": True}
    for direction in directions:
        require(result["fits"][direction]["parameters"] == family["parameters"][direction + "__endpoint"], "Endpoint fit pin mismatch")
        point = Fraction(result["searches"][direction]["chosen"]["position"])
        require(0 <= point <= 1, "Ray point outside frozen segment")
        reconstructed = tuple(float(Fraction(value) * point) for value in parameters[direction + "__endpoint"])
        require(struct.pack("<159d", *reconstructed) == struct.pack("<159d", *parameters[direction + "__ray"]), "Ray parameter is not correctly rounded endpoint scaling")
    audit_pin = result["constraint_audit"]
    audit, audit_identity = read_json(member_path(run_root, audit_pin["file"]), audit_pin)
    weight_report = verify_constraint_weights(run_root, family, audit, protocol["scopes"])
    actions_manifest, actions_identity = read_json(run_root / "ALL_ACTIONS_BEFORE_INDEPENDENT_PMFS.json")
    pmf_manifest, pmf_identity = read_json(run_root / "ALL_PMFS.json")
    require(actions_manifest["complete"] and pmf_manifest["complete"], "Incomplete action or PMF manifest")
    require(len(actions_manifest["actions"]) == len(pmf_manifest["records"]) == WORLD_COUNT, "Wrong action or PMF world count")
    derived.update(schema="regret-derived-review-index-v1", originals_unchanged=True,
                   original_manifests={"actions": actions_identity, "PMFs": pmf_identity}, entries=[])
    pools = {law: {label: defaultdict(Fraction) for label in labels} for law in LAWS}
    call_lists = {law: {label: [] for label in labels} for law in LAWS}
    action_streams = {label: bytearray() for label in labels}
    cases = []
    for source_case, preparation_case, action_pin, pmf_pin in zip(reference["dataset"]["cases"], reference["preparation"]["cases"], actions_manifest["actions"], pmf_manifest["records"], strict=True):
        budget_check()
        name = source_case["name"]
        prepared, unused_pin = read_json(member_path(reference["prepared_root"], preparation_case["case"]["file"]), preparation_case["case"])
        require(name == preparation_case["name"] == prepared["name"], "Reference world mapping mismatch")
        require(source_case["world"] == prepared["world"] and source_case["features"] == prepared["features"], "Reference world or feature pin mismatch")
        keys = [(physical, Fraction(fee)) for physical, fee in prepared["keys"]]
        require(keys[0] == (0, Fraction()) and keys == sorted(set(keys)), "Invalid augmented-state order")
        action_relative, pmf_relative = "actions/" + action_pin["file"], "pmfs/" + pmf_pin["file"]
        require(Path(action_pin["file"]).name == action_pin["file"] and Path(pmf_pin["file"]).name == pmf_pin["file"], "Expected original basename manifest convention")
        actions, unused_pin = read_json(member_path(run_root, action_relative), action_pin)
        record, unused_pin = read_json(member_path(run_root, pmf_relative), pmf_pin)
        require(actions["name"] == record["name"] == name and set(actions["actions"]) == set(labels), "Action/PMF world or label mismatch")
        require(set(record["laws"]) == set(LAWS), "Wrong law set")
        decoded_actions = {label: bytes.fromhex(actions["actions"][label]) for label in labels}
        require(all(len(values) == len(keys) and all(action < 6 for action in values) for values in decoded_actions.values()), "Invalid frozen action vector")
        for label in labels:
            action_streams[label].extend(decoded_actions[label])
        saved_values = {}
        for law in LAWS:
            require(set(record["laws"][law]) == set(labels), "Wrong saved PMF labels")
            saved_values[law] = {}
            for label in labels:
                saved = record["laws"][law][label]
                payoff = {Fraction(reward): Fraction(mass) for reward, mass in saved["payoff"]}
                require(len(payoff) == len(saved["payoff"]) and all(-3 <= reward <= 1 and mass > 0 for reward, mass in payoff.items()), "Invalid saved payoff atoms")
                require(exact_sum(payoff.values()) == 1, "Per-world PMF normalization mismatch")
                mean = exact_sum(reward * mass for reward, mass in payoff.items())
                calls = Fraction(saved["calls"])
                require(mean == Fraction(saved["mean"]) and 1 <= calls <= 7, "Per-world mean or call summary mismatch")
                for reward, mass in payoff.items():
                    pools[law][label][reward] += mass / WORLD_COUNT
                call_lists[law][label].append(calls / WORLD_COUNT)
                saved_values[law][label] = {"payoff": payoff, "mean": mean, "calls": calls}
        cases.append({"name": name, "keys": keys, "actions": decoded_actions, "saved": saved_values,
                      "teacher_actions": bytes.fromhex(prepared["teacher_actions_hex"]), "teacher_root": Fraction(prepared["teacher_root_value"]),
                      "source_world": source_case["world"]})
        derived["entries"].append({"name": name, "states": len(keys), "action": {"original_pin": action_pin, "resolved_relative_file": action_relative},
                                    "PMF": {"original_pin": pmf_pin, "resolved_relative_file": pmf_relative}})
    require(len({case["name"] for case in cases}) == WORLD_COUNT and all(len(stream) == STATE_COUNT for stream in action_streams.values()), "World or augmented-state totals mismatch")
    metrics, cdf_details, budget_results = {}, {}, {}
    require(set(result["evaluation"]["labels"]) == set(labels), "Reported evaluation family differs")
    for law in LAWS:
        metrics[law], cdf_details[law] = {}, {}
        for label in labels:
            budget_check()
            metrics[law][label], cdf_details[law][label] = cdf_metrics(pools[law][label], exact_sum(call_lists[law][label]), eta)
            for metric in METRICS:
                verify_scalar(metrics[law][label][metric], result["evaluation"]["metrics"][law][label][metric])
        budget_results[law] = {baseline: {label: budgets(metrics[law][label], metrics[law][baseline]) for label in labels} for baseline in BASELINES}
        require(budget_results[law] == result["evaluation"]["budgets"][law], "Reported budget decision mismatch")
    teacher_support = exact_sum(case["teacher_root"] / WORLD_COUNT for case in cases) - RISK_PRICE * eta
    verify_scalar(teacher_support, audit["teacher_F_eta"])
    ray_actions = {}
    for direction in directions:
        expected_pin = result["searches"][direction]["expected_actions"]
        expected, unused_pin = read_bytes(member_path(run_root, expected_pin["file"]), expected_pin)
        actual = bytes(action_streams[direction + "__ray"])
        require(len(expected) == len(actual) == STATE_COUNT, "Expected ray action count mismatch")
        mismatch_count = sum(left != right for left, right in zip(expected, actual, strict=True))
        require(mismatch_count == result["real_affine_action_mismatches"][direction], "Reported action mismatch count differs")
        if not mismatch_count:
            for metric in METRICS:
                verify_scalar(metrics["learned"][direction + "__ray"][metric], result["searches"][direction]["chosen"]["metrics"][metric])
        ray_actions[direction] = {"expected": expected_pin, "actual": identity(actual), "mismatch_count": mismatch_count,
                                  "learned_ray_metrics_identical_if_actions_match": mismatch_count == 0}
    summary = {"schema": "regret-independent-outcome-review-v1", "completed": True, "primary_verification_complete": True,
               "worlds": WORLD_COUNT, "augmented_states": STATE_COUNT, "labels": labels, "laws": list(LAWS),
               "world_weight": "1/177", "alpha": str(QUANTILE_LEVEL), "risk_price": str(RISK_PRICE), "call_price": str(CALL_PRICE),
               "metrics": {law: {label: {metric: scalar(value) for metric, value in values.items()} for label, values in candidates.items()} for law, candidates in metrics.items()},
               "CDF_details": cdf_details, "budgets": budget_results, "parameters": parameter_reports, "constraint_weights": weight_report,
               "ray_actions": ray_actions, "all_action_vector_sha256": {label: hashlib.sha256(stream).hexdigest() for label, stream in action_streams.items()},
               "teacher_F_eta": scalar(teacher_support), "arithmetic_checks": checks,
               "identities": {"preflight": preflight_identity, "INTENT": intent_identity, "family": family_identity,
                              "completed_RESULT": result_identity, "constraint_audit": audit_identity, "action_manifest": actions_identity, "PMF_manifest": pmf_identity,
                              "reference": reference["identities"]},
               "original_risk_summary_imported": False, "new_Actor_calls": 0, "new_fits": 0, "new_entropy": 0,
               "original_files_modified": False, "population_or_holdout_claim": False,
               "independent_law_calls_scope": "Exact aggregation of pinned saved per-world expected calls; no independent-law path replay"}
    summary["required_verification_CPU_seconds"] = time.process_time()
    progress["phase"] = "optional_actual_regret_replay"
    summary["optional_actual_regret"] = optional_regret_replay(reference, cases, labels, eta, metrics, progress)
    read_bytes(run_root / "RESULT.private.json", result_identity)
    read_bytes(run_root / "FAMILY_BEFORE_EVALUATION.json", family_identity)
    return summary


def main():
    parser = argparse.ArgumentParser(description="Independently verify a completed frozen regret family from saved exact PMFs; stdout only.")
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--preflight", type=Path, required=True)
    options = parser.parse_args()
    resource.setrlimit(resource.RLIMIT_CPU, (55, 57))
    signal.signal(signal.SIGXCPU, interrupted)
    signal.signal(signal.SIGALRM, interrupted)
    signal.alarm(180)
    sys.set_int_max_str_digits(200000)
    progress, derived = {"phase": "preflight"}, {}
    try:
        summary = analyze(options, progress, derived)
    except Exception as error:
        summary = {"completed": False, "primary_verification_complete": False, "error_type": type(error).__name__,
                   "error": str(error), "progress": progress, "original_files_modified": False}
    finally:
        signal.alarm(0)
    summary["CPU_seconds_total"] = time.process_time()
    summary["verifier_source"] = identity(Path(__file__).read_bytes())
    print(json.dumps({"public_summary": summary, "derived_review_index": derived}, ensure_ascii=False, sort_keys=True, indent=2))
    return 0 if summary["completed"] else 1


if __name__ == "__main__":
    sys.exit(main())
