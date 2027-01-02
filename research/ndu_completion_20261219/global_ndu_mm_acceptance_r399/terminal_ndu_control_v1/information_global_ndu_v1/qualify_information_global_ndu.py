"""Four fixed regressions for the new complete-information NDU entry only."""
from fractions import Fraction as F
from information_partition import InformationProblem
from information_oracle import InformationOracle
from qualify_information_partition import build
import finite_terminal_reference as ref

IDS = ("HIDDEN_COMPLETE_GLOBAL_NDU", "VISIBLE_COMPLETE_GLOBAL_NDU",
       "SHARED_PREFIX_ROOT_BUDGET_REFUSAL", "SHARED_PREFIX_POLICY_WORK_REFUSAL")
COUNTERS = ("call_attempts", "calls_started", "calls_returned",
            "policy_evaluations_started", "policy_evaluations_returned",
            "root_slots_started", "objective_band_returns",
            "original_root_calls_entered", "original_isqrt_returns")


def check(report, name, passed):
    item = {"id": name, "passed": type(passed) is bool and passed}
    report["checks"].append(item)
    if not item["passed"]:
        raise AssertionError(name)


def snapshot(journal):
    return {name: journal[name] for name in COUNTERS} | {
        "arithmetic_operations": journal["arithmetic_operations"]}


def invoke(report, case, oracle, kind):
    record = {"kind": kind, "status": "ENTERED", "before": snapshot(case["journal"])}
    case["calls"].append(record)
    report["oracle_attempts"] += 1
    try:
        result = oracle.global_ndu() if kind == "global_ndu" else oracle.moment(kind)
        record["returned_result"] = result
        record["status"] = "RETURNED"
        report["oracle_returns"] += 1
        return result
    except BaseException as error:
        record["status"] = "REFUSED"
        record["error"] = {"type": type(error).__name__, "message": str(error)}
        raise
    finally:
        record["after"] = snapshot(case["journal"])


def inspect_return(report, case, raw, result, kind, tree):
    label = raw["id"] + ".call." + str(len(case["calls"]) - 1)
    call = case["journal"]["calls"][-1]
    expected = raw["expected"]
    check(report, label + ".complete_policy_count",
          len(call["policies"]) == len(expected["policies"])
          == expected["policy_count"] == result["policy_count"])
    references = []
    case["references"].append({"kind": kind, "policies": references})
    lows, highs = [], []
    for index, (item, data) in enumerate(zip(call["policies"], expected["policies"])):
        prefix = label + ".policy." + str(index)
        assignment = tuple(tuple(pair) for pair in data["assignment"])
        choices = {int(k): value for k, value in data["choices"].items()}
        atoms = tuple((a["node"], ref.rational(a["probability"]),
                       ref.rational(a["payoff"])) for a in data["atoms"])
        expected_moments = tuple(ref.rational(data[k]) for k in ("mean", "second", "variance"))
        check(report, prefix + ".complete_plan_and_law",
              item["status"] == "RETURNED" and item["assignment"] == assignment
              and item["choices"] == choices
              and item["law_return"] == (atoms, *expected_moments))
        direct = {"index": index, "moments": {}, "root": {}, "objective": {}}
        references.append(direct)
        moments = ref.moments(tuple((p, y) for _node, p, y in atoms), direct["moments"])
        report["reference_moment_calls"] += 1
        check(report, prefix + ".independent_moments", moments == expected_moments)
        if kind == "global_ndu":
            direct["target"] = 1 + moments[2] / tree.delta
            band = ref.independent_root(direct["target"], direct["root"], report["reference_roots"])
            direct["root_return"] = band
            objective = ref.objective_from_band(moments[0], tree.beta, tree.delta,
                                               band, direct["objective"])
            direct["objective_return"] = objective
            report["reference_objective_calls"] += 1
            check(report, prefix + ".original_objective_band",
                  item["objective_status"] == "RETURNED"
                  and item["objective_return"] == (objective, band)
                  and item["J_band"] == objective and item["root_band"] == band
                  and item["value"] == objective[0])
            roots = item["arithmetic"]["root_calls"]
            check(report, prefix + ".one_original_root",
                  len(roots) == item["original_root_calls_entered"]
                  == item["original_isqrt_returns"] == 1)
            witness = roots[0]
            check(report, prefix + ".integer_witness",
                  witness["lower_square_times_denominator"] <= witness["scaled_numerator"]
                  < witness["next_square_times_denominator"]
                  and witness["radicand"] == direct["target"])
            lows.append(objective[0])
            highs.append(objective[1])
        else:
            check(report, prefix + ".unchanged_mean_entry",
                  item["value"] == moments[0] and "objective_return" not in item
                  and item["arithmetic"].get("root_calls", []) == [])
            lows.append(moments[0])
    selected_index = lows.index(max(lows))
    selected = call["policies"][selected_index]
    check(report, label + ".selected_plan",
          result["value"] == max(lows) and result["selected_policy_index"] == selected_index
          and result["choices"] == selected["choices"]
          and result["assignment"] == selected["assignment"]
          and result["law_return"] == selected["law_return"])
    if kind == "global_ndu":
        gap = max(highs) - max(lows)
        check(report, label + ".global_enclosure",
              result["global_lower"] == max(lows) and result["global_upper"] == max(highs)
              and result["selected_global_gap_upper"] == gap
              and F(0) <= gap <= ref.rational(expected["global_gap_upper"]))
        check(report, label + ".full_policy_bands",
              result["policy_objectives"] == tuple({
                  "index": item["index"], "assignment": item["assignment"],
                  "J_band": item["J_band"], "root_band": item["root_band"]}
                  for item in call["policies"])
              and result["J_band"] == selected["J_band"]
              and result["root_band"] == selected["root_band"])
        check(report, label + ".objective_and_scope",
              result["status"] == "COMPLETE_BOUNDED_DECLARED_INFORMATION_NDU"
              and result["objective_family"] == "global_terminal_ndu"
              and result["value_kind"] == "selected_J_lower"
              and result["beta"] == tree.beta and result["delta"] == tree.delta
              and result["support"] == (tree.lower, tree.upper)
              and result["root_fractional_bits"] == 64
              and result["paid_cost_admitted"] is False
              and result["statistical_error_admitted"] is False)
        check(report, label + ".fixed_optimizer", selected_index == expected["selected_policy_index"])
        if expected["policy_count"] == 4:
            check(report, label + ".visible_exact_optimum",
                  result["global_lower"] == result["global_upper"] == F(1) and gap == 0)
        else:
            check(report, label + ".hidden_nondegenerate_band",
                  result["global_lower"] < result["global_upper"] < F(1, 2)
                  and gap == F(1, 1 << 66))
    else:
        check(report, label + ".fixed_mean_value", result["value"] == ref.rational(expected["mean_max"]))
    check(report, label + ".declarations_not_physical_auth",
          result["physical_information_admitted"] is False
          and result["physical_law_admitted"] is False)


def sync_counts(report):
    journals = [case["journal"] for case in report["cases"]]
    for name in ("policy_evaluations_returned", "root_slots_started", "objective_band_returns",
                 "original_root_calls_entered", "original_isqrt_returns"):
        report[name] = sum(j.get(name, 0) for j in journals)
    report["candidate_arithmetic_operations"] = sum(
        j.get("arithmetic_operations", 0) for j in journals)
    report["maximum_candidate_fraction_bits"] = max(
        (j.get("maximum_fraction_bits", 0) for j in journals), default=0)
    report["reference_root_calls"] = report["reference_roots"]["returned"]


def qualify(spec, report):
    if type(report) is not dict or report:
        raise ValueError("fresh global NDU qualification report required")
    report.update({"schema": "hepta.information-global-ndu.qualification.v1",
                   "status": "ENTERED", "input": spec, "cases": [], "checks": [],
                   "constructor_attempts": 0, "constructor_returns": 0,
                   "oracle_attempts": 0, "oracle_returns": 0, "expected_refusals": 0,
                   "reference_moment_calls": 0, "reference_objective_calls": 0,
                   "reference_roots": {"entered": 0, "returned": 0},
                   "old_solve_calls": 0, "old_bellman_calls": 0,
                   "old_qualification_calls": 0, "model_calls": 0,
                   "first_error": None, "secondary_errors": []})
    try:
        if spec["schema"] != "hepta.information-global-ndu.fixed-inputs.v1":
            raise ValueError("fixed new global NDU input schema required")
        if tuple(raw["id"] for raw in spec["cases"]) != IDS:
            raise ValueError("fixed four new global NDU cases required")
        for raw in spec["cases"]:
            case = {"id": raw["id"], "input": raw, "journal": {},
                    "calls": [], "references": [], "constructor_returned": False}
            report["cases"].append(case)
            tree = build(raw["tree"])
            report["constructor_attempts"] += 1
            oracle = InformationOracle(InformationProblem(tree, tuple(raw["information"])),
                                       journal=case["journal"], **raw["limits"])
            case["constructor_returned"] = True
            report["constructor_returns"] += 1
            same_arithmetic = oracle.arithmetic
            for index, kind in enumerate(raw["sequence"]):
                prefix = raw["id"] + ".call." + str(index)
                try:
                    result = invoke(report, case, oracle, kind)
                except BaseException as error:
                    actual_error = {"type": type(error).__name__, "message": str(error)}
                    case["expected_error_observation"] = actual_error
                    if raw["mode"] not in ("root_refusal", "work_refusal"):
                        raise
                    check(report, prefix + ".last_declared_refusal",
                          index == len(raw["sequence"]) - 1
                          and actual_error == raw["expected"]["error"])
                    journal, call = case["journal"], case["calls"][-1]
                    check(report, prefix + ".same_original_error",
                          journal["first_error"] == actual_error
                          == journal["calls"][-1]["first_error"])
                    check(report, prefix + ".no_partial_enumeration",
                          journal["calls"][-1]["policies"] == []
                          and journal["calls"][-1]["status"] == "FAILED"
                          and "returned_result" not in journal["calls"][-1])
                    for name in ("calls_started", "calls_returned", "policy_evaluations_started",
                                 "policy_evaluations_returned", "root_slots_started",
                                 "objective_band_returns", "original_root_calls_entered",
                                 "original_isqrt_returns", "arithmetic_operations"):
                        check(report, prefix + ".unchanged_after_preflight." + name,
                              call["before"][name] == call["after"][name])
                    check(report, prefix + ".completed_prefix_retained",
                          all(earlier["status"] == "RETURNED"
                              and journal["calls"][i]["returned_result"]
                              is earlier["returned_result"]
                              for i, earlier in enumerate(case["calls"][:-1])))
                    if raw["mode"] == "root_refusal":
                        check(report, prefix + ".root_budget_independent",
                              journal["calls"][-1]["required_policy_evaluations"]
                              <= raw["limits"]["max_policy_evaluations"]
                              and journal["calls"][-1]["required_root_slots"]
                              > raw["limits"]["max_root_calls"])
                    else:
                        check(report, prefix + ".shared_policy_budget",
                              journal["calls"][-1]["required_policy_evaluations"]
                              > raw["limits"]["max_policy_evaluations"])
                    report["expected_refusals"] += 1
                    case["status"] = "COMPLETE_WITH_EXPECTED_REFUSAL"
                else:
                    check(report, prefix + ".unexpected_success",
                          raw["mode"] == "complete" or index < len(raw["sequence"]) - 1)
                    inspect_return(report, case, raw, result, kind, tree)
                check(report, prefix + ".same_arithmetic_object",
                      oracle.arithmetic is same_arithmetic)
            for name, value in raw["expected"]["counters"].items():
                check(report, raw["id"] + ".counter." + name, case["journal"][name] == value)
            if raw["mode"] == "complete":
                check(report, raw["id"] + ".ready_after_full_result",
                      case["journal"]["status"] == "READY"
                      and case["journal"]["first_error"] is None)
                case["status"] = "COMPLETE"
            else:
                check(report, raw["id"] + ".failed_state_preserved",
                      case["journal"]["status"] == "FAILED")
        sync_counts(report)
        for key, value in spec["expected_counts"].items():
            check(report, "total." + key, report[key] == value)
        check(report, "reference_root_complete",
              report["reference_roots"]["entered"] == report["reference_roots"]["returned"] == 10)
        report["status"] = "COMPLETE"
        return report
    except BaseException as error:
        report["status"] = "FAILED"
        report["first_error"] = {"type": type(error).__name__, "message": str(error)}
        raise
    finally:
        sync_counts(report)
