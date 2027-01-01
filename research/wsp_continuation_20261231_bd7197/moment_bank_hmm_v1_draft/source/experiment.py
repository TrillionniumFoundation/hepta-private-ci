"""One predeclared finite HMM moment-bank experiment; no original panel inputs."""
import sys
sys.dont_write_bytecode = True
import time
PROGRAM_ENTRY = time.monotonic()
import os
import resource
import signal

resource.setrlimit(resource.RLIMIT_AS, (268435456, 268435456))
resource.setrlimit(resource.RLIMIT_CPU, (60, 60))
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
FORBIDDEN_ATTEMPTS = []
F32_INTEGRITY_IO = {"read_attempts": 0, "completed_reads": 0, "completed_bytes": 0}

def stop(signum, frame):
    raise TimeoutError("Predeclared absolute experiment deadline reached")

signal.signal(signal.SIGALRM, stop)
signal.signal(signal.SIGTERM, stop)
signal.signal(signal.SIGINT, stop)
signal.setitimer(signal.ITIMER_REAL, max(.001, PROGRAM_ENTRY + 58 - time.monotonic()))

def prohibit(event, args):
    if event == "import" and str(args[0]).split(".")[0] in {
            "numpy", "scipy", "torch", "tensorflow", "random", "secrets"}:
        FORBIDDEN_ATTEMPTS.append({"event": event, "name": str(args[0])})
        raise RuntimeError("Unplanned numerical or random import")
    if event.startswith(("socket.", "subprocess.", "os.exec", "os.spawn")) or event in {
            "os.fork", "os.forkpty", "os.system"}:
        FORBIDDEN_ATTEMPTS.append({"event": event})
        raise RuntimeError("Child process or network operation forbidden")

sys.addaudithook(prohibit)
import argparse
import hashlib
import json
import math
from fractions import Fraction as Q
from pathlib import Path
import struct
import traceback

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "source"

def need(value, message):
    if not value:
        raise ValueError(message)

def digest(data):
    return hashlib.sha256(data).hexdigest()

def frac(x):
    return {"numerator": str(x.numerator), "denominator": str(x.denominator)}

def durable_json(path, obj):
    data = (json.dumps(obj, sort_keys=True, indent=2) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    need(path.read_bytes() == data, "Durable JSON readback mismatch")
    return {"path": path.name, "bytes": len(data), "sha256": digest(data)}

def describe(path):
    track = path.name == "MOMENT_HEADS_F32LE.bin"
    if track:
        F32_INTEGRITY_IO["read_attempts"] += 1
    data = path.read_bytes()
    if track:
        F32_INTEGRITY_IO["completed_reads"] += 1
        F32_INTEGRITY_IO["completed_bytes"] += len(data)
    return {"path": path.name, "bytes": len(data), "sha256": digest(data)}

def assert_sources(freeze):
    for item in freeze["source_files"]:
        path = ROOT / item["path"]
        data = path.read_bytes()
        need(len(data) == item["bytes"] and digest(data) == item["sha256"],
             "Frozen source bytes changed: " + item["path"])

def load_metadata():
    parser = argparse.ArgumentParser()
    parser.add_argument("--freeze-sha", required=True)
    parser.add_argument("--review-sha", required=True)
    args = parser.parse_args()
    need(os.environ.get("PYTHONHASHSEED") == "0", "Fixed PYTHONHASHSEED=0 required")
    frozen_raw = (ROOT / "SOURCE_FREEZE.json").read_bytes()
    review_raw = (ROOT / "INDEPENDENT_SOURCE_REVIEW.json").read_bytes()
    need(digest(frozen_raw) == args.freeze_sha, "Source freeze hash mismatch")
    need(digest(review_raw) == args.review_sha, "Independent review hash mismatch")
    freeze, review = json.loads(frozen_raw), json.loads(review_raw)
    need(freeze["schema"] == "hepta.moment-bank-hmm.source-freeze.v1", "Freeze schema")
    need(review["schema"] == "hepta.moment-bank-hmm.independent-source-review.v1"
         and review["review_pass"] is True
         and review["source_freeze_sha256"] == args.freeze_sha,
         "Independent source admission absent")
    need(freeze["python_version"] == sys.version, "Python build changed after freeze")
    need(freeze["scientific_executions"] == 0, "Freeze is not pre-execution")
    assert_sources(freeze)
    cfg = json.loads((SOURCE / "CONFIG.json").read_bytes())
    need(cfg == freeze["configuration"], "Frozen configuration changed")
    need(cfg["tree_counts_by_horizon"] == [2, 6, 38, 1446], "Fixed tree counts changed")
    need(cfg["transition_hazard"] == {"numerator": 1, "denominator": 8}, "Fixed hazard")
    need(cfg["observation_correct_probability"] == {"numerator": 4, "denominator": 5},
         "Fixed observation probability")
    need(cfg["continue_reward"] == {"numerator": -1, "denominator": 100},
         "Fixed continuation reward")
    need(cfg["information_structure"]["realized_initial_hidden_state_observed"] is False
         and cfg["information_structure"]["realized_initial_accumulated_reward_observed"] is False,
         "Policy class sees initial law and future observations, not realized Z0 or R0")
    need(cfg["horizon"] == 3 and cfg["square_root_decimal_digits"] == 60,
         "Fixed horizon or precision changed")
    return cfg, freeze, args

def new_counters():
    return {
        "moment_policy_nodes_constructed": 0, "moment_continuation_backups": 0,
        "conditional_law_reference_calls_started": 0,
        "conditional_law_reference_calls_completed": 0,
        "reference_recursive_node_visits": 0, "reference_terminal_paths": 0,
        "initial_law_tree_distributions_constructed": 0,
        "exact_mean_comparisons_passed": 0, "exact_second_moment_comparisons_passed": 0,
        "integer_square_root_calls": 0, "exact_sqrt_enclosures_verified": 0,
        "distinct_moment_group_adjacent_separations_verified": 0,
        "f32_scalars_serialized": 0, "f32_consumption_read_attempts": 0,
        "f32_consumption_file_readbacks": 0,
        "f32_consumption_serialized_bytes_read": 0, "f32_scalars_decoded": 0,
        "exact_f32_coefficient_error_checks": 0, "f32_dual_output_head_calls": 0,
        "f64_row_dots": 0, "f64_multiplications": 0, "f64_additions": 0,
        "binary64_objective_sqrt_calls": 0, "f32_selected_trees_qualified": 0,
        "original_checkpoint_reads": 0, "original_panel_rows": 0,
        "model_training_steps": 0, "random_samples": 0,
        "explicit_rng_api_calls": 0, "native_calls": 0,
    }

def construct_moment_bank(cfg, counters):
    hazard = Q(1, 8)
    correct = Q(4, 5)
    reward = Q(-1, 100)
    kernels = []
    for observation in (0, 1):
        k0 = [[((1-hazard) if z == zp else hazard)
               * (correct if observation == zp else 1-correct)
               for zp in (0, 1)] for z in (0, 1)]
        kernels.append((k0,
                        [[reward*v for v in row] for row in k0],
                        [[reward*reward*v for v in row] for row in k0]))
    for z in (0, 1):
        need(sum(kernels[o][0][z][zp] for o in (0, 1) for zp in (0, 1)) == 1,
             "Kernel mass is not one")
    trees, moments = [], []
    for horizon in range(4):
        level_trees = [(0, -1, -1), (1, -1, -1)]
        level_moments = [
            ((Q(0), Q(-1)), (Q(0), Q(1))),
            ((Q(-1), Q(0)), (Q(1), Q(0))),
        ]
        if horizon:
            previous = moments[-1]
            for left in range(len(previous)):
                for right in range(len(previous)):
                    children = (previous[left], previous[right])
                    d, f = [], []
                    for z in (0, 1):
                        first, second = Q(0), Q(0)
                        for observation in (0, 1):
                            child_d, child_f = children[observation]
                            k0, k1, k2 = kernels[observation]
                            for zp in (0, 1):
                                first += k1[z][zp] + k0[z][zp]*child_d[zp]
                                second += (k2[z][zp] + 2*k1[z][zp]*child_d[zp]
                                           + k0[z][zp]*child_f[zp])
                        d.append(first)
                        f.append(second)
                    level_trees.append((2, left, right))
                    level_moments.append((tuple(d), tuple(f)))
                    counters["moment_continuation_backups"] += 1
        need(len(level_trees) == cfg["tree_counts_by_horizon"][horizon],
             "Complete tree count mismatch")
        counters["moment_policy_nodes_constructed"] += len(level_trees)
        trees.append(level_trees)
        moments.append(level_moments)
    return trees, moments

def enumerate_full_conditional_law(trees, root_index, initial_state, counters):
    """Independent path law: no K0/K1/K2 or moment-backup calls."""
    counters["conditional_law_reference_calls_started"] += 1
    masses = {}

    def visit(horizon, index, state, depth, reward_cents, probability_numerator):
        counters["reference_recursive_node_visits"] += 1
        action, left, right = trees[horizon][index]
        if action in (0, 1):
            payoff = reward_cents + (0 if action == state else -100)
            mass = probability_numerator * 40**(3-depth)
            masses[payoff] = masses.get(payoff, 0) + mass
            counters["reference_terminal_paths"] += 1
            return
        need(horizon > 0 and depth < 3, "Impossible continue branch")
        for next_state in (0, 1):
            transition_numerator = 7 if state == next_state else 1
            for observation in (0, 1):
                observation_numerator = 4 if observation == next_state else 1
                child = left if observation == 0 else right
                visit(horizon-1, child, next_state, depth+1, reward_cents-1,
                      probability_numerator*transition_numerator*observation_numerator)

    visit(3, root_index, initial_state, 0, 0, 1)
    need(sum(masses.values()) == 40**3, "Independent conditional law mass mismatch")
    need(all(-103 <= payoff <= 0 and mass > 0 for payoff, mass in masses.items()),
         "Independent conditional support mismatch")
    counters["conditional_law_reference_calls_completed"] += 1
    return masses

def compose_initial_law(conditional, initial, counters):
    """Combine full payoff laws with the fixed initial joint law, in integer cents."""
    masses = {}
    need(initial["probability_denominator"] == 4
         and sum(initial["probability_numerators"]) == 4, "Initial law normalization")
    for z in (0, 1):
        weight = initial["probability_numerators"][z]
        offset = initial["accumulated_reward_cents"][z]
        for reward_cents, numerator in conditional[z].items():
            total = reward_cents + offset
            masses[total] = masses.get(total, 0) + weight*numerator
    denominator = 4*40**3
    need(sum(masses.values()) == denominator, "Full Y law mass mismatch")
    need(all(-403 <= payoff <= 0 and mass > 0 for payoff, mass in masses.items()),
         "Full Y law support mismatch")
    mean = Q(sum(payoff*mass for payoff, mass in masses.items()), 100*denominator)
    second = Q(sum(payoff*payoff*mass for payoff, mass in masses.items()),
               10000*denominator)
    counters["initial_law_tree_distributions_constructed"] += 1
    return masses, denominator, mean, second

def initial_features(initial):
    p = tuple(Q(n, 4) for n in initial["probability_numerators"])
    r = tuple(Q(n, 100) for n in initial["accumulated_reward_cents"])
    s = tuple(p[z]*r[z] for z in (0, 1))
    t = tuple(p[z]*r[z]*r[z] for z in (0, 1))
    features = p+s+t
    need(all(Q.from_float(float(x)) == x for x in features),
         "Fixed input moments are not exactly representable in binary64")
    return features

def exact_objective_interval(mean, variance, counters):
    need(variance >= 0, "Negative exact variance")
    scale = 10**60
    radicand = 1+variance
    scaled_numerator = radicand.numerator*scale*scale
    denominator = radicand.denominator
    k = math.isqrt(scaled_numerator // denominator)
    counters["integer_square_root_calls"] += 1
    need(k*k*denominator <= scaled_numerator
         and scaled_numerator < (k+1)*(k+1)*denominator,
         "Exact integer square-root enclosure failed")
    exact = k*k*denominator == scaled_numerator
    lower_sqrt, upper_sqrt = Q(k, scale), Q(k if exact else k+1, scale)
    lower = mean-Q(1, 10)*(upper_sqrt-1)
    upper = mean-Q(1, 10)*(lower_sqrt-1)
    need(lower <= upper, "Objective enclosure order failed")
    counters["exact_sqrt_enclosures_verified"] += 1
    return lower, upper

def compile_and_read_f32(moments, out, counters):
    exact_rows = []
    for d, f in moments:
        exact_rows.extend(((d[0], d[1], Q(1), Q(1), Q(0), Q(0)),
                           (f[0], f[1], 2*d[0], 2*d[1], Q(1), Q(1))))
    exact_flat = [x for row in exact_rows for x in row]
    need(len(exact_flat) == 17352, "F32 coefficient count mismatch")
    raw = struct.pack("<17352f", *(float(x) for x in exact_flat))
    counters["f32_scalars_serialized"] = len(exact_flat)
    need(len(raw) == 69408, "F32 file byte count mismatch")
    path = out / "MOMENT_HEADS_F32LE.bin"
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    counters["f32_consumption_read_attempts"] += 1
    consumed = path.read_bytes()
    counters["f32_consumption_file_readbacks"] += 1
    counters["f32_consumption_serialized_bytes_read"] += len(consumed)
    need(consumed == raw, "Actual F32 file readback mismatch")
    decoded = struct.unpack("<17352f", consumed)
    counters["f32_scalars_decoded"] += len(decoded)
    need(all(math.isfinite(x) for x in decoded), "Nonfinite F32 coefficient")
    maximum_error = Q(0)
    for value, exact in zip(decoded, exact_flat):
        maximum_error = max(maximum_error, abs(Q.from_float(value)-exact))
        counters["exact_f32_coefficient_error_checks"] += 1
    rows = [decoded[i:i+6] for i in range(0, len(decoded), 6)]
    heads = [(rows[2*i], rows[2*i+1]) for i in range(1446)]
    return heads, {"path": path.name, "bytes": len(consumed), "sha256": digest(consumed),
                   "maximum_absolute_coefficient_error_exact": frac(maximum_error)}

def actual_f64_head(head, features, counters):
    outputs = []
    for row in head:
        total = 0.0
        for coefficient, feature in zip(row, features):
            product = coefficient*float(feature)
            counters["f64_multiplications"] += 1
            total = total+product
            counters["f64_additions"] += 1
        outputs.append(total)
        counters["f64_row_dots"] += 1
    counters["f32_dual_output_head_calls"] += 1
    mean, second = outputs
    variance = second-mean*mean
    need(all(math.isfinite(x) for x in (mean, second, variance)) and variance >= 0,
         "Actual F64 readout invalid; no variance clamping allowed")
    objective = mean-0.1*(math.sqrt(1.0+variance)-1.0)
    counters["binary64_objective_sqrt_calls"] += 1
    need(math.isfinite(objective), "Actual objective is not finite")
    return mean, second, variance, objective

def run_experiment(cfg, out, counters, progress):
    trees, moment_levels = construct_moment_bank(cfg, counters)
    moment_root = moment_levels[-1]
    durable_json(out / "TREE_BANK.json", {
        "schema": "hepta.moment-bank-hmm.complete-trees.v1",
        "action_codes": {"0": "stop_guess_minus", "1": "stop_guess_plus", "2": "continue"},
        "tuple_fields": ["action", "negative_observation_child", "positive_observation_child"],
        "tree_counts": [len(level) for level in trees],
        "levels": trees,
    })
    progress("complete_moment_bank")
    conditional_laws = []
    for index in range(1446):
        conditional_laws.append(tuple(enumerate_full_conditional_law(trees, index, z, counters)
                                      for z in (0, 1)))
        if (index+1) % 16 == 0 or index == 1445:
            progress("independent_conditional_laws", completed_root_trees=index+1)
    heads, weight_descriptor = compile_and_read_f32(moment_root, out, counters)
    progress("actual_f32_bytes_written_and_read")
    law_summaries, ordering_passes, selected_passes = [], [], []
    maximum_mean_error, maximum_second_error = Q(0), Q(0)
    case_path = out / "EXACT_MOMENTS_LAWS_AND_F32_READOUTS.jsonl"
    with case_path.open("xb") as case_stream:
        for law_index, initial in enumerate(cfg["initial_laws"]):
            features = initial_features(initial)
            p, s, t = features[:2], features[2:4], features[4:6]
            groups = {}
            candidate_intervals = []
            selected_index, selected_float = None, None
            for index, (d, f) in enumerate(moment_root):
                mean = sum(s)+sum(p[z]*d[z] for z in (0, 1))
                second = sum(t)+2*sum(s[z]*d[z] for z in (0, 1))+sum(p[z]*f[z] for z in (0, 1))
                masses, denominator, reference_mean, reference_second = compose_initial_law(
                    conditional_laws[index], initial, counters)
                need(mean == reference_mean, "Independent full-law mean mismatch")
                counters["exact_mean_comparisons_passed"] += 1
                need(second == reference_second, "Independent full-law second-moment mismatch")
                counters["exact_second_moment_comparisons_passed"] += 1
                variance = second-mean*mean
                lower, upper = exact_objective_interval(reference_mean,
                                                       reference_second-reference_mean**2, counters)
                candidate_intervals.append((lower, upper))
                key = (mean, variance)
                if key in groups:
                    need(groups[key]["bounds"] == (lower, upper), "Same exact moments changed bounds")
                    groups[key]["indices"].append(index)
                else:
                    groups[key] = {"mean": mean, "variance": variance, "bounds": (lower, upper),
                                   "indices": [index]}
                mean_hat, second_hat, variance_hat, objective_hat = actual_f64_head(
                    heads[index], features, counters)
                maximum_mean_error = max(maximum_mean_error, abs(Q.from_float(mean_hat)-mean))
                maximum_second_error = max(maximum_second_error, abs(Q.from_float(second_hat)-second))
                if selected_index is None or objective_hat > selected_float:
                    selected_index, selected_float = index, objective_hat
                record = {
                    "law_index": law_index, "law_id": initial["id"], "tree_index": index,
                    "mean_exact": frac(mean), "second_moment_exact": frac(second),
                    "variance_exact": frac(variance),
                    "full_y_law": {
                        "outcome_unit": "one_cent",
                        "probability_denominator": denominator,
                        "outcome_mass_numerators": [[payoff, masses[payoff]] for payoff in sorted(masses)],
                    },
                    "objective_lower_exact": frac(lower), "objective_upper_exact": frac(upper),
                    "actual_f64_readout_hex": {
                        "mean": mean_hat.hex(), "second_moment": second_hat.hex(),
                        "variance": variance_hat.hex(), "objective": objective_hat.hex(),
                    },
                }
                case_stream.write((json.dumps(record, sort_keys=True, separators=(",", ":"))+"\n").encode())
                if (index+1) % 64 == 0 or index == 1445:
                    case_stream.flush()
                    os.fsync(case_stream.fileno())
                    progress("exact_law_and_actual_f32_comparisons", law_index=law_index,
                             completed_trees_in_law=index+1)
            ordered = sorted(groups.values(), key=lambda item: (item["bounds"][0], item["indices"][0]))
            ambiguous_pairs = []
            for left, right in zip(ordered, ordered[1:]):
                if left["bounds"][1] < right["bounds"][0]:
                    counters["distinct_moment_group_adjacent_separations_verified"] += 1
                else:
                    ambiguous_pairs.append([left["indices"][0], right["indices"][0]])
            ordering_pass = not ambiguous_pairs
            ordering_passes.append(ordering_pass)
            selected_qualified = False
            exact_best_indices = []
            regret_interval = None
            if ordering_pass:
                exact_best_indices = ordered[-1]["indices"]
                selected_qualified = selected_index in exact_best_indices
                top_low, top_high = ordered[-1]["bounds"]
                chosen_low, chosen_high = candidate_intervals[selected_index]
                if selected_qualified:
                    regret_interval = {"lower": frac(Q(0)), "upper": frac(Q(0))}
                else:
                    regret_interval = {
                        "lower": frac(max(Q(0), top_low-chosen_high)),
                        "upper": frac(top_high-chosen_low),
                    }
            if selected_qualified:
                counters["f32_selected_trees_qualified"] += 1
            selected_passes.append(selected_qualified)
            group_records = [{
                "tree_indices": group["indices"], "mean_exact": frac(group["mean"]),
                "variance_exact": frac(group["variance"]),
                "objective_lower_exact": frac(group["bounds"][0]),
                "objective_upper_exact": frac(group["bounds"][1]),
            } for group in ordered]
            ranking = {
                "schema": "hepta.moment-bank-hmm.exact-global-order.v1",
                "law_index": law_index, "law": initial,
                "input_features_exact": [frac(x) for x in features],
                "distinct_exact_mean_variance_groups": len(ordered),
                "strict_interval_order_for_all_distinct_groups": ordering_pass,
                "unseparated_distinct_group_representatives": ambiguous_pairs,
                "same_mean_variance_ties_only_claimed_when_strict_order_passes": True,
                "exact_global_best_tree_indices": exact_best_indices,
                "selected_actual_f32_tree_index": selected_index,
                "selected_actual_binary64_objective_hex": selected_float.hex(),
                "selected_tree_is_true_global_optimum": selected_qualified,
                "selected_tree_true_objective_regret_interval": regret_interval,
                "groups_in_ascending_objective_interval_order": group_records,
            }
            ranking_descriptor = durable_json(out / ("LAW_"+str(law_index)+"_EXACT_ORDER.json"), ranking)
            law_summaries.append({key: value for key, value in ranking.items()
                                  if key != "groups_in_ascending_objective_interval_order"})
            law_summaries[-1]["complete_ranking"] = ranking_descriptor
            progress("complete_initial_law", law_index=law_index,
                     strict_order_pass=ordering_pass, f32_selection_pass=selected_qualified)
        case_stream.flush()
        os.fsync(case_stream.fileno())
    need(describe(out / "MOMENT_HEADS_F32LE.bin") == {
         key: weight_descriptor[key] for key in ("path", "bytes", "sha256")},
         "Actual consumed weight file changed")
    expected = {
        "moment_policy_nodes_constructed": 1492, "moment_continuation_backups": 1484,
        "conditional_law_reference_calls_started": 2892,
        "conditional_law_reference_calls_completed": 2892,
        "reference_recursive_node_visits": 174956, "reference_terminal_paths": 131940,
        "initial_law_tree_distributions_constructed": 5784,
        "exact_mean_comparisons_passed": 5784, "exact_second_moment_comparisons_passed": 5784,
        "integer_square_root_calls": 5784, "exact_sqrt_enclosures_verified": 5784,
        "f32_scalars_serialized": 17352, "f32_consumption_read_attempts": 1,
        "f32_consumption_file_readbacks": 1,
        "f32_consumption_serialized_bytes_read": 69408, "f32_scalars_decoded": 17352,
        "exact_f32_coefficient_error_checks": 17352, "f32_dual_output_head_calls": 5784,
        "f64_row_dots": 11568, "f64_multiplications": 69408, "f64_additions": 69408,
        "binary64_objective_sqrt_calls": 5784,
    }
    need(all(counters[key] == value for key, value in expected.items()), "Completed operation count mismatch")
    all_orderings = all(ordering_passes)
    all_selections = all(selected_passes)
    return {
        "all_5784_exact_moment_pairs_pass": True,
        "all_11568_scalar_moment_equalities_pass": True,
        "all_four_exact_global_orders_pass": all_orderings,
        "all_four_actual_f32_selections_are_exact_optima": all_selections,
        "scientific_qualification_pass": all_orderings and all_selections,
        "full_result_count": 5784, "complete_reference_laws": describe(case_path),
        "actual_f32_weight_bank": weight_descriptor,
        "maximum_absolute_actual_mean_error_exact": frac(maximum_mean_error),
        "maximum_absolute_actual_second_moment_error_exact": frac(maximum_second_error),
        "law_summaries": law_summaries,
        "expected_completed_operation_counts": expected,
        "not_a_2_by_48_checkpoint_edit": True, "not_a_training_baseline_comparison": True,
        "not_an_out_of_distribution_guarantee": True, "production_adoption_count": 0,
    }

def main():
    counters = new_counters()
    out, freeze, args, cfg = None, None, None, None
    work_result = None
    error = None
    proposed_code = 1
    progress_index = 0
    report = {
        "schema": "hepta.moment-bank-hmm.scientific-result.v1",
        "status": "not_started", "counts_finalized": False,
        "scientific_qualification_pass": False,
        "original_360_second_contract_reused": False,
        "original_v5_strict_failure_changed": False,
        "source_preparation_is_not_scientific_execution": True,
        "external_exit_zero_required_for_execution_qualification": True,
        "process_initialization_entropy_not_instrumented": True,
    }
    try:
        cfg, freeze, args = load_metadata()
        free_disk = os.statvfs(ROOT)
        need(free_disk.f_bavail*free_disk.f_frsize >= 34603008,
             "At least 33 MiB of free scratch space required before scientific intent")
        prospective_out = ROOT / "actual_once"
        prospective_out.mkdir(exist_ok=False)
        out = prospective_out
        report.update(execution_id=cfg["execution_id"], status="running",
                      source_freeze_sha256=args.freeze_sha,
                      independent_source_review_sha256=args.review_sha)
        durable_json(out / "EXECUTION_INTENT.json", {
            "schema": "hepta.moment-bank-hmm.execution-intent.v1",
            "execution_id": cfg["execution_id"],
            "source_freeze_sha256": args.freeze_sha,
            "independent_source_review_sha256": args.review_sha,
            "pid": os.getpid(), "pgid": os.getpgrp(), "python_executable": sys.executable,
            "python_version": sys.version, "program_entry_monotonic": PROGRAM_ENTRY,
            "main_absolute_deadline_monotonic": PROGRAM_ENTRY+58,
            "finalization_absolute_deadline_monotonic": PROGRAM_ENTRY+63,
            "declared_external_timeout_term_seconds": 64,
            "declared_external_kill_after_seconds": 1,
            "resource_limits": cfg["resources"],
            "intent_durable_before_any_tree_reference_weight_or_head_calculation": True,
            "automatic_retry": False,
        })
        dir_fd = os.open(out, os.O_DIRECTORY)
        try:
            os.fsync(dir_fd)
        finally:
            os.close(dir_fd)

        def progress(phase, **details):
            nonlocal progress_index
            durable_json(out / ("PROGRESS_"+format(progress_index, "04d")+".json"), {
                "schema": "hepta.moment-bank-hmm.durable-progress.v1",
                "phase": phase, "counters": dict(counters), "details": details,
                "elapsed_from_program_entry_seconds": time.monotonic()-PROGRAM_ENTRY,
                "counters_are_completed_at_this_snapshot_not_final_if_process_stops": True,
            })
            progress_index += 1

        progress("intent_complete_no_scientific_calls")
        work_result = run_experiment(cfg, out, counters, progress)
        report.update(work_result)
        report["counts_finalized"] = True
        report["status"] = "scientific_calculations_complete"
        if work_result["scientific_qualification_pass"]:
            proposed_code = 0
        else:
            error = "Predeclared exact ordering or F32 selection qualification failed"
    except BaseException as exc:
        error = type(exc).__name__ + ": " + str(exc)
        report["traceback"] = traceback.format_exc()
        report["status"] = "failed"
        proposed_code = 1
    finally:
        # A bounded finalization window replaces the main-work deadline.
        signal.setitimer(signal.ITIMER_REAL, max(.001, PROGRAM_ENTRY+63-time.monotonic()))
        if out is not None and out.exists():
            source_unchanged = False
            if freeze is not None:
                try:
                    assert_sources(freeze)
                    source_unchanged = True
                except BaseException as exc:
                    error = (error+"; " if error else "") + "Final source check: "+str(exc)
                    proposed_code = 1
            usage = resource.getrusage(resource.RUSAGE_SELF)
            elapsed = time.monotonic()-PROGRAM_ENTRY
            cpu_snapshot = usage.ru_utime+usage.ru_stime
            rss = usage.ru_maxrss*1024
            resource_snapshot_pass = elapsed <= 63 and cpu_snapshot <= 60 and rss <= 268435456
            if not resource_snapshot_pass or FORBIDDEN_ATTEMPTS or not source_unchanged:
                proposed_code = 1
            if proposed_code != 0:
                report["status"] = "failed"
            report.update(
                counters=dict(counters), error=error,
                f32_integrity_io_snapshot_before_manifest=dict(F32_INTEGRITY_IO),
                sources_unchanged_after_computation=source_unchanged,
                forbidden_process_network_or_import_attempts=list(FORBIDDEN_ATTEMPTS),
                actual_affinity=sorted(os.sched_getaffinity(0)),
                resource_snapshot_before_terminal_write={
                    "elapsed_seconds_from_program_entry": elapsed,
                    "process_cpu_seconds_since_process_start": cpu_snapshot,
                    "maximum_rss_bytes": rss,
                    "address_space_soft_hard": list(resource.getrlimit(resource.RLIMIT_AS)),
                    "cpu_soft_hard": list(resource.getrlimit(resource.RLIMIT_CPU)),
                    "snapshot_within_declared_limits": resource_snapshot_pass,
                },
                worker_proposed_exit_code=proposed_code,
                actual_external_exit_is_not_inferred_from_this_file=True,
                no_automatic_retry=True,
            )
            result_desc = durable_json(out / "RESULT.json", report)
            existing = [p for p in sorted(out.iterdir()) if p.is_file()]
            manifest_entries = [describe(p) for p in existing]
            total = sum(item["bytes"] for item in manifest_entries)
            output_budget_pass = total+1048576 <= 33554432
            if not output_budget_pass:
                proposed_code = 1
            manifest_desc = durable_json(out / "ARTIFACT_MANIFEST.json", {
                "schema": "hepta.moment-bank-hmm.artifact-manifest.v1",
                "files": manifest_entries, "bytes_before_manifest_and_terminal": total,
                "one_mib_terminal_reserve": 1048576,
                "within_output_budget_with_reserve": output_budget_pass,
                "source_freeze_and_review_retained_separately": True,
                "external_terminal_observation_required": True,
            })
            elapsed_after_manifest = time.monotonic()-PROGRAM_ENTRY
            if elapsed_after_manifest > 63:
                proposed_code = 1
            io_complete = None
            if work_result is not None:
                io_complete = (F32_INTEGRITY_IO == {"read_attempts": 2, "completed_reads": 2, "completed_bytes": 138816}
                               and counters["f32_consumption_read_attempts"] == 1
                               and counters["f32_consumption_file_readbacks"] == 1
                               and counters["f32_consumption_serialized_bytes_read"] == 69408)
                if not io_complete:
                    proposed_code = 1
            terminal_desc = durable_json(out / "WORKER_TERMINAL.json", {
                "schema": "hepta.moment-bank-hmm.worker-proposed-terminal.v1",
                "execution_id": cfg["execution_id"] if cfg else None,
                "result": result_desc, "artifact_manifest": manifest_desc,
                "worker_proposed_exit_code": proposed_code,
                "f32_io_completion_check_pass": io_complete,
                "f32_integrity_io_after_manifest": dict(F32_INTEGRITY_IO),
                "f32_consumption_file_readbacks": counters["f32_consumption_file_readbacks"],
                "f32_consumption_serialized_bytes_read": counters["f32_consumption_serialized_bytes_read"],
                "f32_total_completed_worker_file_reads": counters["f32_consumption_file_readbacks"]+F32_INTEGRITY_IO["completed_reads"],
                "f32_total_completed_worker_file_bytes": counters["f32_consumption_serialized_bytes_read"]+F32_INTEGRITY_IO["completed_bytes"],
                "scientific_calculations_complete": work_result is not None,
                "counts_finalized": bool(report["counts_finalized"]),
                "elapsed_after_manifest_seconds": elapsed_after_manifest,
                "external_process_exit_observation_required": True,
                "original_panel_and_checkpoint_calls": 0,
                "production_adoption_count": 0,
            })
            dir_fd = os.open(out, os.O_DIRECTORY)
            try:
                os.fsync(dir_fd)
            finally:
                os.close(dir_fd)
            final_elapsed = time.monotonic()-PROGRAM_ENTRY
            final_usage = resource.getrusage(resource.RUSAGE_SELF)
            final_cpu = final_usage.ru_utime+final_usage.ru_stime
            if final_elapsed > 63 or final_cpu > 60 or final_usage.ru_maxrss*1024 > 268435456:
                proposed_code = 1
            print(json.dumps({
                "worker_exit_code": proposed_code, "result": result_desc,
                "worker_terminal": terminal_desc,
                "elapsed_after_all_durable_writes_seconds": final_elapsed,
                "cpu_after_all_durable_writes_seconds": final_cpu,
                "maximum_rss_bytes": final_usage.ru_maxrss*1024,
                "external_exit_observation_required": True,
            }, sort_keys=True), flush=True)
        else:
            print(json.dumps({"worker_exit_code": 1, "status": "pre_science_admission_failed",
                              "error": error, "scientific_calculations_started": False}),
                  flush=True)
            proposed_code = 1
        signal.setitimer(signal.ITIMER_REAL, 0)
    return proposed_code

if __name__ == "__main__":
    raise SystemExit(main())
