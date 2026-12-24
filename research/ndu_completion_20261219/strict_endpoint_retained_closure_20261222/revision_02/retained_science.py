"""Retained JSON consistency and original five scalar gates; no array/model reevaluation."""
import hashlib
import struct
from retained_io import need, same
from retained_identity import FROZEN, RUN

SEEDS = (7103, 8207, 9301)
KEY = "parameter::theta.image_refiner__2__bias"
BASE_FILES = {"START.json", "DRIVER_RESULT.json", "MANIFEST.json", "RESULT.json",
              "INPUT_ORDER.json", "CANDIDATE_PLAN.json", "SEARCH_EVENTS.jsonl.gz", "SEARCH_RESULT.json",
              "DIRECTION_ADMISSION_PLAN.json", "DIRECTION_ADMISSION_RESULT.json"}
TRIAL_FILES = {"RESERVATION.json", "PROPOSAL.json", "CANDIDATE_BIAS.npz", "SUMMARY.json",
               "MODEL_ROLES.json", "WITNESSES_TRACE.jsonl.gz", "WITNESSES_COMPLETE.json",
               "DECISION.json", "TRIAL_RESULT.json"}
EXTRA = {"PARENT_ARRAY_PLAN.json", "PARENT_ARRAY_CHECKS.jsonl.gz", "PARENT_ARRAY_RESULT.json",
         "WORK_COMPARISON.json", "PARENT_DIRECTION_ADMISSION_PLAN.json", "PARENT_DIRECTION_ADMISSION_RESULT.json"}
OUTER = {"CHILD_REQUEST.json", "events.jsonl", "stdout.bin", "stderr.bin", "RESULT.json", "MANIFEST.json"}
FLAGS = {"CE_upper_negative", "CE_lower_nonpositive", "quality_decreases", "reward_decreases",
         "MAC_increases", "correctness_decreases", "pixel_error_increases"}


def rational(v):
    need(type(v) is dict and set(v) == {"numerator_hex", "denominator_hex"}
         and all(type(x) is str and len(x) <= 2048 for x in v.values()), "bounded_saved_rational")
    n, d = int(v["numerator_hex"], 16), int(v["denominator_hex"], 16)
    need(d > 0 and max(abs(n).bit_length(), d.bit_length()) <= 8192, "saved_rational_domain")
    return n, d


def interval(v):
    need(type(v) is dict and set(v) == {"lo", "hi", "denominator_power"}
         and type(v["denominator_power"]) is int and v["denominator_power"] == 160
         and type(v["lo"]) is str and type(v["hi"]) is str
         and len(v["lo"]) <= 2048 and len(v["hi"]) <= 2048, "saved_160bit_interval")
    lo, hi = int(v["lo"]), int(v["hi"])
    need(lo <= hi and max(abs(lo).bit_length(), abs(hi).bit_length()) <= 8192,
         "ordered_bounded_interval")
    return lo, hi


def deterministic(value):
    if type(value) is dict:
        out = {}
        for k, v in value.items():
            if k in {"cpu_ns", "wall_ns"}:
                need(type(v) is int and v >= 0, "preserved_separate_actual_cost")
            else:
                out[k] = deterministic(v)
        return out
    if type(value) is list:
        return [deterministic(x) for x in value]
    return value


def expected_files(trials):
    result = set(BASE_FILES)
    for t in trials:
        prefix = str(t["seed"])+"/k"+str(t["k"])+"/"
        result.update(prefix+n for n in TRIAL_FILES)
        for i in range(0, 512, 32):
            result.add(prefix+"TRACE_"+str(i).zfill(3)+".jsonl.gz")
            result.add(prefix+"ARRAYS_"+str(i).zfill(3)+".npz")
    return result


def scalar_gates(summary, proposed, decision):
    lo, hi = interval(summary["root_net_CE_gain"])
    a, b = interval(summary["root_net_CE"]["candidate"])
    c, d = interval(summary["root_net_CE"]["baseline"])
    need((lo, hi) == (a-d, b-c), "stored_root_interval_subtraction")
    delta = {k: rational(v) for k, v in summary["mean_delta"].items()}
    need(set(delta) == {"quality", "reward", "correct", "pixel_error", "macs"}, "all_mean_metrics")
    n, den = rational(proposed["slot"]["actual_directional_products"][0])
    need(n > 0, "positive_original_reference_prediction")
    gates = dict(root_net_CE_strict_increase=lo > 0,
                 mean_quality_nondecrease=delta["quality"][0] >= 0,
                 mean_pixel_error_nonincrease=delta["pixel_error"][0] <= 0,
                 actual_reference_Armijo_quarter=lo*4*den >= n*(1 << 160),
                 mean_path_MAC_nonincrease=delta["macs"][0] <= 0)
    old = {k: gates[k] for k in ("root_net_CE_strict_increase", "mean_quality_nondecrease",
                                "mean_pixel_error_nonincrease")}
    need(same(summary["independent_acceptance_checks"], old)
         and summary["accepted_for_retained_training_domain"] is all(old.values())
         and same(decision["checks"], gates) and decision["accepted"] is all(gates.values())
         and same(decision["actual_root_gain"], summary["root_net_CE_gain"]),
         "all_five_original_scalar_gates")
    pn, pd = rational(decision["reference_prediction"])
    an, ad = rational(decision["armijo_rhs"])
    mn, md = rational(summary["mean_integer_MAC_delta"])
    need(pn*den == n*pd and an*4*den == n*ad
         and mn*delta["macs"][1] == delta["macs"][0]*md
         and summary["integer_MAC_identity_verified"] is True, "saved_prediction_quarter_and_MAC")
    need(all(decision[k] is False for k in ("actual_qplus_gradient_claimed",
         "finite_search_success_guaranteed", "production_adopted", "real_holdout_qualified")),
         "unchanged_scientific_scope")
    return gates


def check(io, mf, outer, freeze):
    def read(name):
        return io.json(RUN/name, mf[name], "saved/"+name)
    science, driver = read("science/RESULT.json"), read("science/DRIVER_RESULT.json")
    need(outer["passed"] is True and type(outer["actual_child_exit"]) is int
         and outer["actual_child_exit"] == 0 and outer["output_complete"] is True
         and outer["timed_out"] is False and outer["first_error"] is None
         and outer["errors"] == outer["io_errors"] == []
         and outer["automatic_retry"] is False and outer["tool_terminal_observed_here"] is False,
         "successful_saved_pre_final_outer_snapshot")
    need(driver["passed"] is driver["science_called"] is True
         and driver["phase"] == "science" and driver["first_error"] is driver["worker_failure"] is None
         and driver["errors"] == [] and driver["io_after_result"]["errors"] == []
         and same(outer["identity_before"], outer["identity_after"])
         and same(driver["identity_before"], driver["identity_after"])
         and same(driver["identity_before"], outer["identity_before"]), "identical_original_parent_child_snapshots")
    need(science["schema"] == "hepta.root-law-bias.finite-backtrack-result.v1"
         and science["passed"] is science["work_plan_validated"] is True
         and science["failure"] is None and same(science["plan"], freeze["plan"]["science"])
         and same(outer["limits"], freeze["limits"]["science"])
         and same(science["input_before"], science["input_after"])
         and same(science["input_before"], outer["identity_before"]["previous"]["actual_training_inputs"])
         and same(science["array_before"], science["array_after"])
         and science["io_before_final_result"]["errors"] == [], "original_science_and_inputs_complete")
    need(all(science[k] is False for k in ("production_adopted", "real_holdout_qualified",
         "integer_program_gradient_claimed", "finite_eight_step_success_guaranteed"))
         and science["new_reverse_API_calls"] == science["optimizer_steps"] == science["explicit_sampler_draws"] == 0
         and science["upstream_reverse_API_calls"] == 4608 and science["reverse_macs"] is None,
         "retained_training_and_upstream_gradient_scope")
    need(set(science["model_cleanup"]) == {"7103", "8207", "9301"}
         and all(all(row[k] is True for k in ("restored", "observer_restored", "gradients_clean"))
                 and row["cleanup_role_copy_attempted"] is False for row in science["model_cleanup"].values())
         and same(driver["numerical_environment"], dict(numpy="2.3.5", torch="2.14.0+cpu",
                                                       intraop_threads=1, interop_threads=1)),
         "original_complete_model_cleanup_and_environment")
    trials = science["trials"]
    need(type(trials) is list and len(trials) == 16, "all_sixteen_real_trials")
    expected = expected_files(trials)
    files = outer["science"]["files"]
    need(len(expected) == len(files) == 666 and set(files) == expected
         and same(read("science/MANIFEST.json"), {n: p for n, p in files.items() if n != "MANIFEST.json"}),
         "complete_inner_manifest_and_variable_inventory")
    need(same({n: mf["science/"+n] for n in files}, files)
         and set(outer["science"]["extra_parent_files"]) == EXTRA
         and len(outer["science"]["extra_parent_files"]) == 6
         and set(mf) | {"MANIFEST.json"} == {"science/"+n for n in expected} | OUTER | EXTRA,
         "complete_678_explicit_outer_set")
    ids = read("science/INPUT_ORDER.json")["ids"]
    need(len(ids) == len(set(ids)) == 512 and all(type(v) is int for v in ids)
         and hashlib.sha256(struct.pack("<512q", *ids)).hexdigest() == science["array_before"]["ids"]["sha256"],
         "same_all_512_training_inputs")
    plan = read("science/CANDIDATE_PLAN.json")
    need(set(plan["candidates"]) == {"7103", "8207", "9301"}
         and same(plan["source_bindings"], science["direction_sources"])
         and plan["schedule"] == "k-major_then_seed_ascending" and plan["k"] == list(range(8)),
         "frozen_24_candidate_plan")
    for seed in SEEDS:
        need(len(plan["candidates"][str(seed)]) == 8, "all_eight_slots_per_seed")
        for k, candidate in enumerate(plan["candidates"][str(seed)]):
            name = "fixed_directions/CANDIDATE_"+str(seed)+"_"+str(k)+".json"
            saved = io.json(FROZEN/name, freeze["files"][name], "stored_direction/"+name)
            need(same(candidate, saved) and saved["seed"] == seed and saved["k"] == k
                 and saved["qualified"] is True and saved["status"] == "formed"
                 and saved["endpoint_evaluated"] is False and saved["slot"]["qualified"] is True,
                 "same_complete_original_wrapper_and_slot")
    search = read("science/SEARCH_RESULT.json")
    need(same(search, science["search"]) and same(search["seeds"], science["endpoint_summaries"])
         and search["complete"] is True and search["failed"] is search["active"] is None
         and search["cursor"] == 24 and search["physical_attempts"] == search["completed_trials"] == 16,
         "complete_original_search")
    selected, position, reports = {}, 0, []
    for k in range(8):
        for seed in SEEDS:
            label = str(seed)
            row = search["seeds"][label]["slots"][k]
            need(row["seed"] == seed and row["k"] == k and row["qualified"] is True,
                 "every_original_slot_retained")
            if label in selected:
                need(row["state"] == "not_run_after_first_accept" and row["physical_attempted"] is False
                     and row["decision"] is None, "exact_first_accept_stop")
                continue
            need(position < len(trials), "no_missing_actual_trial")
            t = trials[position]
            prefix = label+"/k"+str(k)+"/"
            need(t["seed"] == seed and t["k"] == k and t["prefix"] == prefix
                 and all(t[n] is True for n in ("complete", "restored", "observer_restored",
                                              "gradients_clean", "evidence_closed"))
                 and t["failure"] is t["partial_preservation"] is None
                 and t["cleanup_errors"] == [] and t["witnesses_compared"] == 10,
                 "complete_ordered_original_trial")
            for name, value in (("TRIAL_RESULT.json", t), ("SUMMARY.json", t["summary"]),
                                ("DECISION.json", t["decision"]),
                                ("PROPOSAL.json", plan["candidates"][label][k])):
                need(same(read("science/"+prefix+name), value), "full_original_trial_document:"+name)
            summary, proposed = t["summary"], plan["candidates"][label][k]
            gates = scalar_gates(summary, proposed, t["decision"])
            need(row["physical_attempted"] is True and same(row["decision"], t["decision"])
                 and row["state"] == ("accepted" if all(gates.values()) else "evaluated_rejected")
                 and summary["seed"] == seed and summary["rows"] == 512
                 and same(summary["input_ids"], ids) and set(summary["negative_rows"]) == FLAGS
                 and same(summary["negative_counts"], {n: len(v) for n, v in summary["negative_rows"].items()}),
                 "all_trial_negative_rows_and_saved_disposition")
            for rows in summary["negative_rows"].values():
                indices = [v["input_index"] for v in rows]
                need(indices == sorted(set(indices)) and all(type(i) is int and 0 <= i < 512 for i in indices)
                     and all(v["identifier"] == ids[v["input_index"]] for v in rows),
                     "complete_saved_negative_input_identity")
            roles = read("science/"+prefix+"MODEL_ROLES.json")
            need(same(roles["current_identity"], roles["original_identity"]) and roles["assignments"] == 2069
                 and roles["optimizer_steps"] == 0 and roles["analytic_proposals"] == 1
                 and len(roles["assignment_events"]) == 2069
                 and all(v["index"] == i and v["copy_returned"] is v["validated"] is True
                         for i, v in enumerate(roles["assignment_events"]))
                 and same({n: v for n, v in roles["candidate_identity"].items() if n != KEY},
                          {n: v for n, v in roles["original_identity"].items() if n != KEY}),
                 "all_model_roles_restored_and_nonbias_parameters_fixed")
            role_order = [r for role in ("baseline", "candidate") for _ in range(5) for r in (role, "baseline")]
            role_order += [r for _ in range(512) for role in ("baseline", "candidate") for r in (role, "baseline")]
            role_order += ["baseline"]
            need(same(roles["assignment_events"], [dict(index=i, role=role, copy_returned=True, validated=True)
                                                   for i, role in enumerate(role_order)]),
                 "all_2069_original_role_assignments_in_order")
            candidate = outer["science"]["candidates"][prefix[:-1]]
            need(same(roles["candidate_identity"][KEY], candidate)
                 and candidate["sha256"] == proposed["slot"]["candidate_bias_sha256"]
                 and same(candidate, outer["science"]["trial_checks"][prefix[:-1]]["candidate"])
                 and same(t["decision"], outer["science"]["trial_checks"][prefix[:-1]]["decision"])
                 and same(summary["negative_counts"], outer["science"]["trial_checks"][prefix[:-1]]["negative_counts"]),
                 "parent_candidate_and_all_trial_checks_bound")
            if all(gates.values()):
                selected[label] = k
            reports.append(dict(seed=seed, k=k, accepted=all(gates.values()), checks=gates,
                actual_root_gain=summary["root_net_CE_gain"], mean_delta=summary["mean_delta"],
                negative_counts=summary["negative_counts"], reference_prediction=t["decision"]["reference_prediction"],
                physical_evaluator_cost_scope="Original full paired evaluation, not single chosen-path inference."))
            position += 1
    need(position == 16 and selected == {"7103": 4, "8207": 5, "9301": 4},
         "same_three_original_first_accepts")
    acceptance = {str(seed): True for seed in SEEDS}
    need(same(acceptance, outer["science"]["acceptance"]) and same(acceptance, driver["proposal_acceptance"]),
         "same_saved_parent_child_acceptance")
    for label, value in search["seeds"].items():
        need(value["selected_k"] == selected[label] and value["status"] == "accepted"
             and value["accepted_for_retained_training_domain"] is True and value["selection_provisional"] is False
             and value["real_holdout_qualified"] is value["production_adopted"] is False,
             "original_training_selection_scope")
    return science, driver, reports
