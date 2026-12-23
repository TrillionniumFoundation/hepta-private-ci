"""Independent arithmetic audit of the sealed benchmark's path/HIA contract.

No training, generation, native execution, or timing is performed. The checker
does not import the producer's records, quantizer, or integer-reference code.
"""
import argparse
from fractions import Fraction
import hashlib
import io
import json
from pathlib import Path
import zipfile

import numpy as np

BENCHMARK_SHA = "74ab71402d70a001af6b91dd2c504df4ce5f79f4c6c44045cc76baad7cc5e9c6"
CONFIRMATION_SHA = "fb65bafe5905fddebe487cb5bf810bef3347a7f9381cd57ebefc4b0bec7f6264"
SEEDS = (1103, 2207, 3301)
ARMS = ("raw_json_frozen", "prepared_arrays_frozen", "prepared_numpy", "prepared_hia", "static_t")
ROUTES = ("", "T", "TI", "I", "IT")
ACTIONS = ("STOP", "T", "I")
N, BASE, BUDGET, WIDTH = 3823, 5792, 18000, 100
COST = (0, 3200, 4928)
SCALE, OFFSET, U32_MAX = 1 << 24, 1 << 31, (1 << 32)-1


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def arrays(archive, name):
    with np.load(io.BytesIO(archive.read(name)), allow_pickle=False) as loaded:
        return {key: loaded[key].copy() for key in loaded.files}


def quantize_exact(value):
    """Nearest/even using the exact ratio of the archived binary64 value."""
    require(np.isfinite(value), "Nonfinite score")
    numerator, denominator = float(value).as_integer_ratio()
    quotient, remainder = divmod(numerator*SCALE, denominator)
    if 2*remainder > denominator or (2*remainder == denominator and quotient % 2):
        quotient += 1
    encoded = quotient+OFFSET
    require(0 <= encoded <= U32_MAX, "Q24 score outside u32 range")
    error = abs(Fraction(encoded-OFFSET, SCALE)-Fraction(numerator, denominator))
    require(error <= Fraction(1, 2*SCALE), "Q24 exact error bound exceeded")
    return encoded, error


def integer_choice(arguments):
    """Declarative legal-action maximization; ties prefer T, threshold means STOP."""
    st, si, threshold, remaining, state, width = arguments
    require(all(type(value) is int and 0 <= value <= U32_MAX for value in arguments), "Invalid u32 ABI")
    if width not in (90, 100) or remaining > BUDGET:
        return 0
    reserve = width if state == 0 else 0
    candidates = []
    if state in (0, 2) and remaining >= COST[1]+reserve and st > threshold:
        candidates.append((st, -1, 1))
    if state in (0, 1) and remaining >= COST[2]+reserve and si > threshold:
        candidates.append((si, -2, 2))
    return max(candidates)[2] if candidates else 0


def path_record(values, index):
    count = int(values["trace_length"][index])
    require(1 <= count <= 2, (index, "Invalid trace length"))
    trace = []
    for step in range(count):
        key = index+(step,)
        score_count = int(values["trace_scores_count"][key])
        require(0 <= score_count <= 2, (index, step, "Invalid score arity"))
        action = int(values["trace_action"][key])
        require(0 <= action <= 2, (index, step, "Invalid action"))
        require(np.all(values["trace_scores"][key][score_count:] == 0), "Nonzero score padding")
        trace.append(dict(token=int(values["trace_token"][key]), action=ACTIONS[action],
            spent_before=int(values["trace_spent_before"][key]),
            controller_macs=int(values["trace_controller_macs"][key]),
            scores=values["trace_scores"][key][:score_count].tolist() if score_count else None))
    for step in range(count, 2):
        key = index+(step,)
        require(all(int(values[name][key]) == -1 for name in
                    ("trace_token", "trace_action", "trace_spent_before", "trace_controller_macs")), "Invalid absent trace padding")
        require(values["trace_scores_count"][key] == 0 and not values["trace_scores"][key].any(), "Invalid absent score padding")
    code = int(values["route_code"][index])
    require(0 <= code < len(ROUTES), "Invalid route code")
    return dict(route=ROUTES[code], token=int(values["token"][index]),
        macs=int(values["macs"][index]), forced_stop=bool(values["forced_stop"][index]), trace=trace)


def check_path(record, arm, margin, native_args, native_actions, location):
    spent, route, prior_token, prior_action = BASE, "", None, None
    maximum_error, native_calls = Fraction(0), 0
    threshold_distance, root_score_distance = float("inf"), float("inf")
    for step, entry in enumerate(record["trace"]):
        state = {"": 0, "T": 1, "I": 2}[route]
        action = ACTIONS.index(entry["action"])
        require(0 <= entry["token"] <= 9, (location, "Invalid observed token"))
        if prior_action is not None and prior_action != 1:
            require(entry["token"] == prior_token, (location, "Token changed without text sampling"))
        require(entry["spent_before"] == spent, (location, "Discontinuous cost ledger"))
        controller = 0 if arm == 4 else WIDTH*(2 if state == 0 else 1)
        require(entry["controller_macs"] == controller, (location, "Controller fee differs"))
        spent += controller
        reserve = WIDTH if arm != 4 and state == 0 and action else 0
        require(spent+COST[action]+reserve <= BUDGET, (location, "Reserved budget exceeded"))
        legal = (0, 1, 2) if state == 0 else (0, 2) if state == 1 else (0, 1)
        require(action in legal, (location, "Repeated/illegal refiner"))
        if arm == 4:
            require(entry["scores"] is None and action == (1 if step == 0 else 0), "Static T schedule differs")
        else:
            scores = entry["scores"]
            require(scores is not None and len(scores) == (2 if state == 0 else 1), "Wrong dynamic score arity")
            require(all(np.isfinite(score) for score in scores), "Nonfinite dynamic scores")
            winner = 1 if state == 0 and scores[0] >= scores[1] else 2 if state == 0 else 2 if state == 1 else 1
            best = max(scores)
            floating_choice = winner if best > margin else 0
            require(action == floating_choice, (location, "Observed action differs from float score policy"))
            threshold_distance = min(threshold_distance, *(abs(value-margin) for value in scores))
            if state == 0:
                root_score_distance = abs(scores[0]-scores[1])
            if arm == 3:
                score_pair = scores if state == 0 else [margin, scores[0]] if state == 1 else [scores[0], margin]
                encoded = [quantize_exact(value) for value in [*score_pair, margin]]
                maximum_error = max(maximum_error, *(value[1] for value in encoded))
                arguments = tuple([value[0] for value in encoded]+[BUDGET-spent, state, WIDTH])
                require(tuple(map(int, native_args[step])) == arguments, (location, "Native ABI arguments differ"))
                require(int(native_actions[step]) == action, (location, "Archived native action differs"))
                require(integer_choice(arguments) == action, (location, "Independent integer maximization differs"))
                native_calls += 1
        prior_token, prior_action = entry["token"], action
        spent += COST[action]
        if action:
            route += ACTIONS[action]
            require(len(route) < 2 or step+1 == len(record["trace"]), "Further call after both refiners")
        else:
            require(step+1 == len(record["trace"]), "Further call after STOP")
    require(len(route) == 2 or prior_action == 0, (location, "Missing terminal STOP control call"))
    require(record["route"] == route and record["macs"] == spent <= BUDGET, (location, "Final route/MAC ledger differs"))
    require(record["forced_stop"] == (len(route) == 2), (location, "Forced-stop flag differs"))
    require(0 <= record["token"] <= 9, "Invalid terminal token")
    if prior_action != 1:
        require(record["token"] == prior_token, (location, "Terminal token changed without text sampling"))
    if arm == 3:
        for step in range(len(record["trace"]), 2):
            require(not native_args[step].any() and native_actions[step] == -1, "Native padding differs")
    return dict(native_calls=native_calls, maximum_error=maximum_error,
                threshold_distance=threshold_distance, root_score_distance=root_score_distance)


def audit(benchmark_path, confirmation_path):
    raw = benchmark_path.read_bytes()
    require(sha(raw) == BENCHMARK_SHA, "Benchmark archive identity differs")
    archive = zipfile.ZipFile(io.BytesIO(raw))
    require(len(archive.namelist()) == len(set(archive.namelist())) == 24, "Archive members differ")
    manifest_document = json.loads(archive.read("FILE_MANIFEST.json"))
    require(manifest_document["self_and_archive_excluded"] is True, "Unexpected manifest self coverage")
    manifest = manifest_document["files"]
    require(set(manifest) == set(archive.namelist())-{"FILE_MANIFEST.json"}, "Manifest coverage differs")
    for name, identity in manifest.items():
        value = archive.read(name)
        require(len(value) == identity["bytes"] and sha(value) == identity["sha256"], "Manifest identity differs: "+name)
    identities = json.loads(archive.read("INPUT_IDENTITIES.json"))
    for name, digest in identities["source_sha256"].items():
        require(sha(archive.read("source/"+name)) == digest, "Producer source identity differs")
    require(sha(archive.read("source/numpy_model.py")) == identities["frozen_model_sha256"], "Frozen model identity differs")
    gate_hashes = identities["confirmation_input"]["hia_file_sha256"]
    for name, digest in gate_hashes.items():
        require(sha(archive.read("source/hia_gate/"+name)) == digest, "HIA source/artifact identity differs")
    proof = json.loads(archive.read("source/hia_gate/verification.json"))
    claims = {entry["claim"]: entry for entry in proof["checks"]}
    require(set(claims) == {"core_admission", "encoding_check", "lowering_refinement"}, "HIA proof claims differ")
    require(all(entry["status"] == "proved" for entry in claims.values()), "Unproved HIA claim")
    refinement = claims["lowering_refinement"]
    require(refinement["checker"]["method"] == "independent_safe_core_machine_validation", "HIA checker method differs")
    require(refinement["subject"]["native_artifact"]["sha256"] == gate_hashes["gate.so"]
            and refinement["subject"]["candidate_core_sha256"] == gate_hashes["gate.core.json"], "HIA proof subject differs")
    confirmation_raw = confirmation_path.read_bytes()
    require(sha(confirmation_raw) == CONFIRMATION_SHA, "Confirmation archive identity differs")
    with zipfile.ZipFile(io.BytesIO(confirmation_raw)) as confirmation:
        policies_raw = confirmation.read("v2_selection/policies.json")
    require(sha(policies_raw) == identities["policy_sha256"], "Frozen policy identity differs")
    policies = json.loads(policies_raw)
    canonical = arrays(archive, "canonical_outputs.npz")
    timed = arrays(archive, "all_timed_paths.npz")
    summary = json.loads(archive.read("results.json"))
    require(summary["completed"] and summary["rounds"] == 3, "Benchmark incomplete")
    require(summary["seeds"] == list(SEEDS) and summary["arms"] == list(ARMS), "Summary ordering differs")
    require(np.array_equal(canonical["generator_seed"], SEEDS), "Canonical seed ordering differs")
    require(np.array_equal(canonical["official_tra_row_id"], np.arange(N)), "Canonical row ordering differs")
    require(tuple(canonical["arm_name"]) == ARMS, "Canonical arm ordering differs")
    shapes = dict(route_code=(), token=(), macs=(), forced_stop=(), trace_length=(),
        trace_token=(2,), trace_action=(2,), trace_spent_before=(2,),
        trace_controller_macs=(2,), trace_scores=(2, 2), trace_scores_count=(2,), image=(64,))
    for name, extra in shapes.items():
        require(canonical[name].shape == (3, 5, N)+extra, "Canonical shape differs: "+name)
    require(canonical["image"].dtype == np.float32 and canonical["trace_scores"].dtype == np.float64, "Canonical float precision differs")
    require(np.isfinite(canonical["image"]).all() and np.all((canonical["image"] >= 0) & (canonical["image"] <= 1)), "Invalid generated pixels")
    require(timed["output_digests"].shape == (3, N, 3, 5, 32), "Timed identity layout differs")
    require(timed["canonical_native_arguments"].shape == (3, N, 2, 6)
            and timed["canonical_native_arguments"].dtype == np.uint32, "Native argument layout differs")
    require(timed["canonical_native_actions"].shape == (3, N, 2), "Native action layout differs")
    require(not archive.read("repeat_changes.jsonl") and not timed["repeat_changed"].any(), "Repeated paths changed; this sealed-artifact audit must be extended")
    maximum_error, calls, decisions, maximum_macs = Fraction(0), 0, 0, 0
    minimum_threshold, minimum_root_pair = float("inf"), float("inf")
    routes = {arm: {route or "STOP": 0 for route in ROUTES} for arm in ARMS}
    for si, seed in enumerate(SEEDS):
        selected = policies[str(seed)]
        require(selected["static_route"] == "T", "Frozen baseline differs")
        policy = selected["policies"]["100"]
        require(policy["width"] == WIDTH and np.isfinite(policy["margin"]), "Frozen width/margin differs")
        for arm in range(5):
            for row in range(N):
                index = (si, arm, row)
                record = path_record(canonical, index)
                checked = check_path(record, arm, float(policy["margin"]),
                    timed["canonical_native_arguments"][si, row],
                    timed["canonical_native_actions"][si, row], (seed, ARMS[arm], row))
                header = json.dumps(record, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
                identity = hashlib.sha256(header+b"\0"+canonical["image"][index].tobytes()).digest()
                require(np.array_equal(timed["output_digests"][si, row, :, arm],
                        np.broadcast_to(np.frombuffer(identity, np.uint8), (3, 32))), "Canonical/repeated path digest differs")
                calls += checked["native_calls"]
                maximum_error = max(maximum_error, checked["maximum_error"])
                minimum_threshold = min(minimum_threshold, checked["threshold_distance"])
                minimum_root_pair = min(minimum_root_pair, checked["root_score_distance"])
                decisions += len(record["trace"])
                maximum_macs = max(maximum_macs, record["macs"])
                routes[ARMS[arm]][record["route"] or "STOP"] += 1
    for name in ("native_integer_mismatches", "native_float_action_changes"):
        require(timed[name].shape == (3, 3, N) and not timed[name].any(), "Producer all-round native check differs: "+name)
    require(summary["native_integer_mismatches"] == summary["native_quantized_float_action_changes"] == 0, "Native summary differs")
    require(float(maximum_error) == summary["maximum_quantization_error"], "Maximum quantization summary differs")
    require(summary["timed_paths"] == 3*3*5*N and summary["warmup_paths"] == 480, "Executed path count differs")
    return dict(schema="hepta.ndu.inference-benchmark.hia-path-audit.v1", passed=True,
        archive_sha256=BENCHMARK_SHA, confirmation_archive_sha256=CONFIRMATION_SHA,
        checker_sha256=sha(Path(__file__).read_bytes()), policy_sha256=sha(policies_raw),
        verified_manifest_payload_files=len(manifest), canonical_paths=3*5*N,
        canonical_dynamic_paths=3*4*N, canonical_static_paths=3*N,
        canonical_trace_decisions=decisions, canonical_hia_decisions=calls,
        full_timed_path_digests_checked=3*3*5*N,
        repeated_hia_decisions_bound_to_same_canonical_paths=3*calls,
        independent_integer_action_mismatches=0, independent_quantized_float_action_changes=0,
        independent_native_abi_argument_mismatches=0, path_ledger_or_token_invariant_failures=0,
        maximum_registered_macs=maximum_macs, hard_budget=BUDGET,
        maximum_quantization_absolute_error=float(maximum_error),
        maximum_quantization_error_exact=dict(numerator=str(maximum_error.numerator), denominator=str(maximum_error.denominator)),
        q24_error_bound=2**-25, minimum_score_threshold_distance=minimum_threshold,
        minimum_root_t_i_score_distance=minimum_root_pair, routes=routes,
        proof_metadata_subject_and_hashes_checked=True, proof_checker_rerun=False,
        native_binary_reexecuted=False, target_arrays_read=False, generator_replayed=False,
        optimizer_updates=0, timing_measurements=0,
        checker_development=dict(first_failure_receipt_sha256="047445f4b58092f022c55635d42a11243c7bd8b53d4939655180dbfb3d43d64c",
            correction="First parser assumed a bare manifest; corrected to the sealed archive's files member. The failure preceded path evaluation. No experiment, artifact, or numerical tolerance changed."),
        scope=["Independent integer maximization, exact-rational Q24 rounding, every canonical path ledger and allowed token invariants.",
               "All 172035 timed identities reconstruct from the first-round canonical records; no later path changed.",
               "The 480 warmup integer claims have no full archived step traces; their source and producer summary are reviewed, not independently replayed here.",
               "Token resampling probabilities and neural score correctness are outside this arithmetic audit; preserved identity and separate generation/source audits cover different questions.",
               "Formal HIA proof metadata is bound to the fixed binary; this checker does not rerun the formal proof checker or native binary.",
               "No speed conclusion follows from this semantic GO; wall-clock audit is separate."])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--benchmark", type=Path, required=True)
    parser.add_argument("--confirmation", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    require(not args.output.exists(), "Preserve previous audit output")
    try:
        result = audit(args.benchmark, args.confirmation)
    except Exception as error:
        result = dict(schema="hepta.ndu.inference-benchmark.hia-path-audit.v1", passed=False,
                      error_type=type(error).__name__, error=str(error),
                      checker_sha256=sha(Path(__file__).read_bytes()))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
    print(json.dumps(dict(passed=result["passed"], receipt_sha256=sha(args.output.read_bytes()),
                          error=result.get("error"))))
    if not result["passed"]:
        raise SystemExit(1)
