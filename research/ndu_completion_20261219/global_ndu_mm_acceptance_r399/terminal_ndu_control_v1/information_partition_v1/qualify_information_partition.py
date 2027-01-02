"""Fixed new information-partition regressions; no old solver, Bellman or roots."""
from fractions import Fraction as F
from finite_terminal_control import Terminal, Action, Branch, Problem
from information_partition import InformationProblem
from information_oracle import InformationOracle
import finite_terminal_reference as ref

IDS = ("HIDDEN_LABEL_ALIGNED", "VISIBLE_SINGLETON_INFORMATION",
       "ACTION_LABEL_MISMATCH", "REPEATED_INFORMATION_VISIT",
       "FORGOTTEN_OWN_ACTION", "POLICY_COUNT_CAP",
       "WORK_CAP_AFTER_ONE_COMPLETE_CALL")
OBJECTIVES = ("mean_min", "mean_max", "second_max", "center")


def check(report, name, passed):
    item = {"id": name, "passed": type(passed) is bool and passed}
    report["checks"].append(item)
    if not item["passed"]:
        raise AssertionError(name)


def build(raw):
    nodes = []
    for node in raw["nodes"]:
        if node["kind"] == "terminal":
            nodes.append(Terminal(ref.rational(node["payoff"])))
        elif node["kind"] == "branch":
            actions = tuple(Action(a["name"], tuple(
                (ref.rational(e["probability"]), e["child"])
                for e in a["transitions"])) for a in node["actions"])
            nodes.append(Branch(actions))
        else:
            raise ValueError("fixed node kind")
    return Problem(tuple(nodes), *(ref.rational(raw[name]) for name in
                   ("beta", "delta", "lower", "upper", "lambda_upper")),
                   raw["policy_scope"], raw["payoff_scope"])


def invoke(report, case, oracle, kind, eta, scale):
    record = {"kind": kind, "eta": eta, "lambda": scale, "status": "ENTERED"}
    case["invocations"].append(record)
    report["oracle_attempts"] += 1
    try:
        result = oracle.center(eta, scale) if kind == "center" else oracle.moment(kind)
        record["returned_result"] = result
        record["status"] = "RETURNED"
        report["oracle_returns"] += 1
        return result
    except BaseException as error:
        record["status"] = "REFUSED"
        record["error"] = {"type": type(error).__name__, "message": str(error)}
        raise


def inspect_return(report, case, raw, result, kind, tree):
    label = raw["id"] + "." + kind
    actual_call = case["journal"]["calls"][-1]
    expected = raw["expected"]
    rows = expected["policies"]
    check(report, label + ".complete_count",
          len(actual_call["policies"]) == expected["policy_count"]
          == result["policy_count"] == len(rows))
    references = []
    case["references"].append({"kind": kind, "policies": references})
    values = []
    for index, (item, data) in enumerate(zip(actual_call["policies"], rows)):
        prefix = label + ".policy." + str(index)
        assignment = tuple(tuple(pair) for pair in data["assignment"])
        choices = {int(key): value for key, value in data["choices"].items()}
        atoms = tuple((a["node"], ref.rational(a["probability"]),
                       ref.rational(a["payoff"])) for a in data["atoms"])
        moments = tuple(ref.rational(data[key]) for key in ("mean", "second", "variance"))
        check(report, prefix + ".plan", item["assignment"] == assignment
              and item["choices"] == choices and item["status"] == "RETURNED")
        check(report, prefix + ".law", item["law_return"] == (atoms, *moments))
        direct = {"index": index, "moments": {}, "center": {}}
        references.append(direct)
        got = ref.moments(tuple((p, y) for _node, p, y in atoms), direct["moments"])
        report["reference_moment_calls"] += 1
        check(report, prefix + ".independent_moments", got == moments)
        if kind == "center":
            eta, scale = ref.rational(raw["center"]["eta"]), ref.rational(raw["center"]["lambda"])
            value = ref.surrogate(moments[0], moments[1], tree.beta, tree.delta,
                                  eta, scale, direct["center"])
            report["reference_center_calls"] += 1
        else:
            value = moments[1] if kind == "second_max" else moments[0]
        direct["value"] = value
        values.append(value)
        check(report, prefix + ".value", item["value"] == value)
    expected_value = min(values) if kind == "mean_min" else max(values)
    expected_index = values.index(expected_value)
    check(report, label + ".exact_value", result["value"] == expected_value
          == ref.rational(expected["values"][kind]))
    selected = actual_call["policies"][expected_index]
    check(report, label + ".selected", result["selected_policy_index"] == expected_index
          and result["choices"] == selected["choices"]
          and result["assignment"] == selected["assignment"]
          and result["law_return"] == selected["law_return"])
    check(report, label + ".declared_only",
          result["physical_information_admitted"] is False
          and result["physical_law_admitted"] is False)


def sync_counts(report):
    journals = [case["journal"] for case in report["cases"]]
    report["policy_evaluations_returned"] = sum(
        j.get("policy_evaluations_returned", 0) for j in journals)
    report["candidate_arithmetic_operations"] = sum(
        j.get("arithmetic_operations", 0) for j in journals)
    report["maximum_candidate_fraction_bits"] = max(
        (j.get("maximum_fraction_bits", 0) for j in journals), default=0)


def qualify(spec, report):
    if type(report) is not dict or report:
        raise ValueError("fresh qualification report required")
    report.update({"schema": "hepta.information-partition.qualification.v1",
                   "status": "ENTERED", "input": spec, "cases": [], "checks": [],
                   "constructor_attempts": 0, "constructor_returns": 0,
                   "admission_refusals": 0, "oracle_attempts": 0,
                   "oracle_returns": 0, "work_refusals": 0,
                   "reference_moment_calls": 0, "reference_center_calls": 0,
                   "old_solve_calls": 0, "old_bellman_calls": 0,
                   "root_calls": 0, "model_calls": 0,
                   "first_error": None, "secondary_errors": []})
    try:
        if spec["schema"] != "hepta.information-partition.fixed-inputs.v1":
            raise ValueError("fixed input schema")
        if tuple(case["id"] for case in spec["cases"]) != IDS:
            raise ValueError("fixed new information menu required")
        for raw in spec["cases"]:
            case = {"id": raw["id"], "input": raw, "journal": {},
                    "constructor_returned": False, "invocations": [], "references": []}
            report["cases"].append(case)
            tree = build(raw["tree"])
            problem = InformationProblem(tree, tuple(raw["information"]))
            report["constructor_attempts"] += 1
            try:
                oracle = InformationOracle(problem, journal=case["journal"], **raw["limits"])
            except BaseException as error:
                case["constructor_error"] = {"type": type(error).__name__, "message": str(error)}
                if raw["mode"] != "admission_refusal":
                    raise
                expected = raw["expected"]
                check(report, raw["id"] + ".exact_refusal", case["constructor_error"]
                      == {"type": expected["error_type"], "message": expected["message"]})
                check(report, raw["id"] + ".original_first_error",
                      case["journal"]["first_error"] == case["constructor_error"])
                check(report, raw["id"] + ".no_oracle_execution",
                      case["journal"]["status"] == "FAILED"
                      and case["journal"]["calls"] == []
                      and case["journal"]["policy_evaluations_started"] == 0)
                report["admission_refusals"] += 1
                case["status"] = "EXPECTED_ADMISSION_REFUSAL"
                continue
            case["constructor_returned"] = True
            report["constructor_returns"] += 1
            check(report, raw["id"] + ".constructor_expected",
                  raw["mode"] in ("complete", "work_refusal"))
            eta, scale = ref.rational(raw["center"]["eta"]), ref.rational(raw["center"]["lambda"])
            if raw["mode"] == "complete":
                for kind in OBJECTIVES:
                    result = invoke(report, case, oracle, kind, eta, scale)
                    inspect_return(report, case, raw, result, kind, tree)
                check(report, raw["id"] + ".ready_after_complete",
                      case["journal"]["status"] == "READY"
                      and case["journal"]["calls_returned"] == 4
                      and case["journal"]["first_error"] is None)
                case["status"] = "COMPLETE"
            else:
                result = invoke(report, case, oracle, "center", eta, scale)
                inspect_return(report, case, raw, result, "center", tree)
                try:
                    invoke(report, case, oracle, "mean_max", eta, scale)
                except BaseException as error:
                    case["work_error"] = {"type": type(error).__name__, "message": str(error)}
                else:
                    raise AssertionError("work refusal did not occur")
                expected = raw["expected"]
                check(report, raw["id"] + ".exact_work_refusal",
                      case["work_error"] == {"type": expected["error_type"],
                                             "message": expected["message"]})
                journal = case["journal"]
                check(report, raw["id"] + ".first_error", journal["first_error"] == case["work_error"])
                check(report, raw["id"] + ".prefix_retained",
                      journal["status"] == "FAILED" and journal["calls_returned"] == 1
                      and journal["calls_started"] == 1
                      and journal["policy_evaluations_returned"] == 2
                      and journal["calls"][0]["returned_result"] == result
                      and journal["calls"][1]["policies"] == [])
                report["work_refusals"] += 1
                case["status"] = "EXPECTED_WORK_REFUSAL"
        sync_counts(report)
        for key, expected in spec["expected_counts"].items():
            check(report, "total." + key, report[key] == expected)
        check(report, "reference.counts",
              report["reference_moment_calls"] == 26 and report["reference_center_calls"] == 8)
        hidden = report["cases"][0]["invocations"][-1]["returned_result"]["value"]
        visible = report["cases"][1]["invocations"][-1]["returned_result"]["value"]
        check(report, "hidden_information_changes_feasible_value", visible - hidden == F(1, 2))
        report["status"] = "COMPLETE"
        return report
    except BaseException as error:
        report["status"] = "FAILED"
        report["first_error"] = {"type": type(error).__name__, "message": str(error)}
        raise
    finally:
        sync_counts(report)
