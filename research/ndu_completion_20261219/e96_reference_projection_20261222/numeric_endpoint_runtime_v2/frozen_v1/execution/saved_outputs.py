"""Saved-output closure for both fixed phases; no model, gradient, q+ compilation or exp/log rerun."""
from fractions import Fraction as F
import hashlib
import struct

ROLES = ("baseline", "candidate")
ROUTES = ("STOP", "T", "TI", "I", "IT")
METRICS = ("quality", "reward", "correct", "pixel_error", "macs")
FLAGS = ("CE_upper_negative", "CE_lower_nonpositive", "quality_decreases",
         "reward_decreases", "MAC_increases", "correctness_decreases", "pixel_error_increases")


def fraction(boot, value):
    n, d = int(value["numerator_hex"], 16), int(value["denominator_hex"], 16)
    boot.need(d > 0, "saved_positive_fraction_denominator")
    return F(n, d)


def interval(boot, value):
    boot.need(set(value) == {"lo", "hi", "denominator_power"} and value["denominator_power"] == 160,
              "saved_interval_layout")
    lo, hi = int(value["lo"]), int(value["hi"])
    boot.need(lo <= hi, "ordered_saved_interval")
    return lo, hi


def minus(a, b):
    return a[0] - b[1], a[1] - b[0]


def over(a, n):
    return a[0] // n, -((-a[1]) // n)


def qualification(boot, inner, result, plan, helper, work):
    cases = helper.read_json(inner / "CASES.json")
    boot.need(cases == result["cases"] and len(cases) == len({r["name"] for r in cases}) == plan["cases"] == 10
              and sum(len(r["checks"]) for r in cases) == plan["checks"] == 45
              and all(r["passed"] is True and all(type(v) is bool and v for v in r["checks"].values()) for r in cases),
              "all_ten_saved_cases_and_checks")
    boot.need(sum(len(r["checks"]) for r in cases[:9]) == plan["geometry_checks"] == 30
              and cases[-1]["name"] == "full_graph_independent_scalar_chain"
              and len(cases[-1]["checks"]) == plan["graph_checks"] == 15, "two_qualification_groups")
    actual = result["observed"]["combined"]
    for key in ("cases", "checks", "aggregate_rows", "aggregate_finishes", "geometry_calls",
                "graph_cases", "graph_checks", "full_architecture_trees", "forward_Dense_calls",
                "forward_MAC", "reverse_API_calls", "reverse_MAC"):
        boot.need(actual[key] == plan[key] == result["planned"][key], "qualification_saved_work:" + key)
    boot.need(result["retained_training_reads"] == result["STEP600_reads"] == result["optimizer_steps"]
              == result["sampler_draws"] == 0
              and result["general_true_gradient_error_bound_established"] is False, "finite_qualification_scope")
    work.fold("reference", result["graph_evidence"]["actual_graph"], 0)
    actual_graph = work.report()["totals"]
    boot.need(actual_graph["dense_returned"] == 15 and actual_graph["macs_returned"] == 646432
              and actual_graph["reverse_returned"] == 3, "saved_actual_fixture_graph")
    return dict(acceptance={}, traces={}, candidates={}, folded_work=actual_graph,
                actual_cases=len(cases), actual_checks=sum(len(r["checks"]) for r in cases),
                scope="Saved finite case results and actual fixture work; no qualification rerun or gradient error bound.")


def science(boot, inner, result, plan, helper, work):
    ids = helper.read_json(inner / "INPUT_ORDER.json")["ids"]
    boot.need(len(ids) == len(set(ids)) == 512 and all(type(v) is int for v in ids)
              and hashlib.sha256(struct.pack("<512q", *ids)).hexdigest() == result["array_before"]["ids"]["sha256"],
              "complete_saved_input_order")
    traces, negatives = {}, {str(s): {k: [] for k in FLAGS} for s in plan["seeds"]}
    moments = {str(s): {role: [0, 0] for role in ROLES} for s in plan["seeds"]}
    means = {str(s): {role: {k: F(0) for k in METRICS} for role in ROLES} for s in plan["seeds"]}
    conditional = {str(s): [0, 0] for s in plan["seeds"]}

    def visit(name, count, action):
        iterator = helper.records(boot, inner / name, count)
        while True:
            try:
                index, row = next(iterator)
            except StopIteration as end:
                size = end.value
                break
            action(index, row)
        report = result["io_before_final_result"]
        boot.need(report["records_written"][name] == count and report["raw_reserved_bytes"][name] == size,
                  "saved_trace_count_and_bytes")
        traces[name] = dict(records=count, uncompressed_bytes=size)

    for seed in plan["seeds"]:
        def reference(index, row):
            boot.need(row["seed"] == seed and row["input_index"] == index and row["identifier"] == ids[index]
                      and row["complete"] is True, "saved_reference_order")
            work.fold("reference", row, 0)
        visit(str(seed) + "/REFERENCE_TRACE.jsonl.gz", 512, reference)
    completed = helper.read_json(inner / "WITNESSES_COMPLETE.json")
    specs = [dict(seed=s, weight_role=a, route=r, input_index=0, identifier=ids[0])
             for s in plan["seeds"] for a in ROLES for r in ROUTES]
    boot.need(len(completed) == len(specs) == 30, "all_directed_witnesses")

    def witness(index, row):
        item = completed[index]
        boot.need(row["spec"] == specs[index] and row["complete"] is True and row["baseline_restored"] is True
                  and {k: v for k, v in item.items() if k != "full_endpoint_comparison"} == row
                  and item["full_endpoint_comparison"]["terminal_equal"] is True
                  and item["full_endpoint_comparison"]["actor_fields_equal"] is True, "saved_directed_witness")
        work.fold("witness", row, {"STOP": 2, "T": 4, "TI": 4, "I": 3, "IT": 4}[row["spec"]["route"]])
    visit("WITNESSES_TRACE.jsonl.gz", 30, witness)
    for seed in plan["seeds"]:
        label = str(seed)
        for start in range(0, 512, 32):
            def pair(i, row):
                index = start + i
                boot.need(row["complete"] is True and row["seed"] == seed and row["input_index"] == index
                          and row["identifier"] == ids[index] and set(row["endpoints"]) == set(ROLES),
                          "saved_pair_order")
                values, ce = {}, {}
                for role in ROLES:
                    endpoint = row["endpoints"][role]
                    boot.need(endpoint["spec"] == dict(seed=seed, weight_role=role, input_index=index, identifier=ids[index])
                              and endpoint["baseline_restored"] is True, "saved_endpoint_role")
                    work.fold("endpoint", endpoint, 141)
                    values[role] = {k: fraction(boot, endpoint["metrics"]["expected"][k]) for k in METRICS}
                    ce[role] = interval(boot, endpoint["metrics"]["qplus_CE"])
                    for key in METRICS:
                        means[label][role][key] += values[role][key]
                    moment = interval(boot, row["root_mixture_row_moments"][role])
                    boot.need(moment[0] > 0, "positive_actual_saved_moment")
                    for j in (0, 1):
                        moments[label][role][j] += moment[j]
                delta = {k: values["candidate"][k] - values["baseline"][k] for k in METRICS}
                gain = minus(ce["candidate"], ce["baseline"])
                saved = row["paired"]
                boot.need(interval(boot, saved["paired_CE_gain"]) == gain
                          and all(fraction(boot, saved["expected_deltas"][k]) == v for k, v in delta.items()),
                          "saved_pair_arithmetic")
                flags = dict(CE_upper_negative=gain[1] < 0, CE_lower_nonpositive=gain[0] <= 0,
                    quality_decreases=delta["quality"] < 0, reward_decreases=delta["reward"] < 0,
                    MAC_increases=delta["macs"] > 0, correctness_decreases=delta["correct"] < 0,
                    pixel_error_increases=delta["pixel_error"] > 0)
                boot.need(saved["negative_or_unresolved"] == flags
                          and all(type(v) is bool for v in saved["negative_or_unresolved"].values()),
                          "all_actual_negative_flags")
                for key, flag in flags.items():
                    if flag:
                        negatives[label][key].append(dict(input_index=index, identifier=ids[index]))
                for j in (0, 1):
                    conditional[label][j] += gain[j]
            visit(label + "/TRACE_" + str(start).zfill(3) + ".jsonl.gz", 32, pair)
    io = result["io_before_final_result"]
    boot.need(set(traces) == set(io["records_written"]) and sorted(traces) == io["streams_closed"]
              and len(traces) == 52 and sum(r["records"] for r in traces.values()) == 3102, "all_saved_streams_closed")
    folded = work.compare(result["actual_work"], plan)
    reads = result["source_npz_reads"]
    boot.need(len(reads) == 11 and len({r["path"] for r in reads}) == 10
              and all(r["opened"] and r["returned"] for r in reads) and result["all_witnesses_compared"] == 30
              and result["reverse_macs"] is None and result["optimizer_steps"] == result["explicit_sampler_draws"] == 0,
              "complete_fixed_execution")
    candidates, acceptance = {}, {}
    for seed in plan["seeds"]:
        label = str(seed)
        summary, roles, proposal = [helper.read_json(inner / label / name) for name in
                                   ("SUMMARY.json", "MODEL_ROLES.json", "PROPOSAL.json")]
        boot.need(summary == result["endpoint_summaries"][label] and proposal == result["proposals"][label]
                  and summary["rows"] == 512 and summary["input_ids"] == ids
                  and summary["negative_rows"] == negatives[label]
                  and summary["negative_counts"] == {k: len(v) for k, v in negatives[label].items()},
                  "complete_summary_and_all_negative_rows")
        for role, field in (("baseline", "mean_before"), ("candidate", "mean_after")):
            boot.need(interval(boot, summary["root_moment"][role]) == over(moments[label][role], 512)
                      and all(fraction(boot, summary[field][k]) == means[label][role][k] / 512 for k in METRICS),
                      "saved_uniform_root_moment_and_mean")
        delta = {k: (means[label]["candidate"][k] - means[label]["baseline"][k]) / 512 for k in METRICS}
        gain = minus(interval(boot, summary["root_net_CE"]["candidate"]),
                     interval(boot, summary["root_net_CE"]["baseline"]))
        boot.need(interval(boot, summary["root_net_CE_gain"]) == gain
                  and interval(boot, summary["mean_conditional_net_CE_gain"]) == over(conditional[label], 512)
                  and all(fraction(boot, summary["mean_delta"][k]) == v for k, v in delta.items()),
                  "root_and_conditional_objectives_separate")
        gates = dict(root_net_CE_strict_increase=gain[0] > 0,
                     mean_quality_nondecrease=delta["quality"] >= 0, mean_pixel_error_nonincrease=delta["pixel_error"] <= 0)
        boot.need(summary["independent_acceptance_checks"] == gates
                  and summary["accepted_for_retained_training_domain"] is all(gates.values()), "independent_seed_gates")
        boot.need(roles["current_identity"] == roles["original_identity"] and roles["assignments"] == 2069
                  and len(roles["assignment_events"]) == 2069 and all(e["copy_returned"] and e["validated"]
                      for e in roles["assignment_events"])
                  and {k: v for k, v in roles["candidate_identity"].items() if k != helper.KEY}
                      == {k: v for k, v in roles["original_identity"].items() if k != helper.KEY},
                  "whole_model_role_identity_and_cost")
        boot.need(proposal["rows"] == 512 and proposal["reference_passes"] == proposal["candidate_count"] == 1
                  and proposal["optimizer_steps"] == proposal["line_searches"] == 0
                  and len(proposal["proposed_bias_hex"]) == len(proposal["original_bias_hex"]) == 64
                  and all(abs(F.from_float(float.fromhex(a)) - F.from_float(float.fromhex(b))) <= F(1, 16)
                      for a, b in zip(proposal["proposed_bias_hex"], proposal["original_bias_hex"])),
                  "one_stored_bounded_proposal")
        cleanup, reference = result["model_cleanup"][label], result["reference_summaries"][label]
        boot.need(all(cleanup[k] is True for k in ("restored", "observer_restored", "gradients_clean"))
                  and reference["complete"] is True and reference["completed_rows"] == 512
                  and reference["flag_restoration"] is reference["model_restoration"] is True, "restoration_after_reverse")
        candidates[label] = helper.candidate_bytes(boot, inner / label / "CANDIDATE_BIAS.npz", proposal, roles)
        acceptance[label] = all(gates.values())
    return dict(traces=traces, folded_work=folded, candidates=candidates, acceptance=acceptance,
                scope="Saved bytes, candidate identity, work and exact record arithmetic; no new model, gradient, q+ law or exp/log.")


def check(boot, output, plan, phase, root):
    if phase == "science" and plan["schema"] == "hepta.root-law-bias.finite-backtrack-work.v1":
        checker = boot.load("backtrack_saved", root / "execution/backtrack_saved.py")
        return checker.check(boot, output, plan, root, (fraction, interval, minus, over))
    inner = output / "science"
    helper = boot.load("parent_saved_helpers", root / "execution/parent_complete_outputs.py")
    saved_work = boot.load("root_law_saved_work", root / "execution/saved_work.py")
    files = boot.inventory(inner)
    boot.need(helper.read_json(inner / "MANIFEST.json") == {k: v for k, v in files.items() if k != "MANIFEST.json"},
              "complete_inner_manifest")
    expected = {"START.json", "DRIVER_RESULT.json", "MANIFEST.json", "RESULT.json"}
    if phase == "qualification":
        expected |= {"CASES.json", "GRAPH_LITERAL_OUTPUTS.npz"}
    else:
        boot.need(phase == "science", "saved_phase")
        expected |= {"INPUT_ORDER.json", "WITNESSES_TRACE.jsonl.gz", "WITNESSES_COMPLETE.json"}
        for seed in plan["seeds"]:
            expected.update(str(seed) + "/" + n for n in ("REFERENCE_TRACE.jsonl.gz", "REFERENCE_VALUES.npz",
                            "PROPOSAL.json", "CANDIDATE_BIAS.npz", "SUMMARY.json", "MODEL_ROLES.json"))
            for start in range(0, 512, 32):
                expected.update(str(seed) + "/" + kind + "_" + str(start).zfill(3) + extension
                                for kind, extension in (("TRACE", ".jsonl.gz"), ("ARRAYS", ".npz")))
    boot.need(set(files) == expected and len(files) == (6 if phase == "qualification" else 121)
              and max(v["bytes"] for v in files.values()) <= 1 << 27
              and sum(v["bytes"] for v in files.values()) <= plan["limits_proposed"]["output_limit_bytes"],
              "exact_bounded_inner_output_set")
    driver, result = [helper.read_json(inner / n) for n in ("DRIVER_RESULT.json", "RESULT.json")]
    boot.need(driver["passed"] is True and driver["phase"] == phase and driver["science_called"] is True
              and driver["first_error"] is None and not driver["errors"]
              and driver["identity_before"] == driver["identity_after"]
              and result["passed"] is True and result["failure"] is None and result["work_plan_validated"] is True
              and result["plan"] == plan and not driver["io_after_result"]["errors"], "complete_real_child_result")
    work = saved_work.SavedWork(boot.need)
    if phase == "qualification":
        answer = qualification(boot, inner, result, plan, helper, work)
    else:
        boot.need(result["input_before"] == result["input_after"] and result["array_before"] == result["array_after"]
                  and not result["io_before_final_result"]["errors"], "science_inputs_and_io")
        answer = science(boot, inner, result, plan, helper, work)
    tracked = {k: v for k, v in files.items() if k not in {"START.json", "DRIVER_RESULT.json", "MANIFEST.json"}}
    boot.need(sum(v["bytes"] for v in tracked.values()) == driver["io_after_result"]["compressed_written_bytes"]
              and driver["proposal_acceptance"] == answer["acceptance"], "final_bytes_and_acceptance")
    return dict(files=files, **answer)
