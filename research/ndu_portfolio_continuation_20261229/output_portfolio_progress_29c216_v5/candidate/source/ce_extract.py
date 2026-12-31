"""Read actual retained schemas; preserve complete operands, never call a parent."""
import ce_exact as E
from ce_origin import INPUT_SHA
from ce_bounds import ENABLED

Q4_OWN_FIELDS = ("schema", "tag", "beta", "kind", "node_order", "rows", "choices", "root",
                 "fixed_external_mu", "complete_nodes", "complete_action_slots", "own_children_only")
ORACLE_CASE_FIELDS = ("schema", "input_sha256", "oracle_theory_git", "positivity_git", "specification",
                     "scale_bits", "coefficient_convention", "theta_jets", "origins", "risk_rows",
                     "request_value_jets", "answer_jet", "answer_intervals", "counts", "ledger")
THEORY = "d09c90fadf878ebe46fe1bc393bd2fce89837bb1"
POSITIVITY = "115b006ff244a1fc960443049a5fc3444a7d87e8"
CONTRACT = "c76f2cf94c78097c98bd444b81e77aac9eee6761"


def point_specs(registry):
    specs = []
    for index, point in enumerate(registry):
        for direction in range(3):
            bounds = [[x["q"], x["q"]] for x in point["theta"]]
            specs.append({"id": "point/" + point["id"] + "/theta" + str(direction + 1),
                          "path": "cases/p%02d_d%d.json" % (index, direction),
                          "kind": "point", "theta_id": point["id"], "direction": direction,
                          "bounds": bounds, "epsilon": None})
    for direction in range(3):
        for denominator in (64, 128):
            bounds = [[["0", "1"], ["0", "1"]] for _ in range(3)]
            bounds[direction] = [["-1", str(denominator)], ["1", str(denominator)]]
            specs.append({"id": "segment/theta%d/e%d" % (direction + 1, denominator),
                          "path": "cases/s_d%d_e%d.json" % (direction, denominator),
                          "kind": "segment", "theta_id": None, "direction": direction,
                          "bounds": bounds, "epsilon": ["1", str(denominator)]})
    return specs


def extract(originals, parent_bindings):
    rt = originals.rt
    fixed, fpin = originals.role_file("q4", "producer", "FIXED_INPUTS.original.json")
    oracle_fixed, opin = originals.role_file("oracle", "producer", "math/INPUT.original.json")
    E.equal(fpin, {"bytes": 14846, "sha256": INPUT_SHA}, "fixed_input.pin")
    E.equal(opin, fpin, "two_complete_fixed_inputs.pin")
    E.equal(oracle_fixed, fixed, "two_complete_fixed_inputs.content")
    registry = fixed["theta_registry"]
    E.need(type(registry) is list and len(registry) == 13, "FIXED_13_REGISTRY", "input")
    E.equal(fixed["h"], {"q": ["1", "4"]}, "input.h")
    E.equal(fixed["gamma"], {"q": ["4", "5"]}, "input.gamma")
    E.equal(fixed["beta_primary"], {"q": ["1", "2"]}, "input.beta")
    E.equal(fixed["price"], {"q": ["1", "2000"]}, "input.price")
    index, ipin = originals.role_file("q4", "producer", "MATH_INDEX.json")
    E.fields(index, ("schema", "files", "registered_points", "summary_file", "source_only_prior"), "math_index")
    E.equal(index["schema"], "ndu.q4.math-index.v1", "math_index.schema")
    E.equal(index["registered_points"], [x["id"] for x in registry], "math_index.registry")
    E.equal(index["summary_file"], "SUMMARY.json", "math_index.summary")
    E.equal(index["source_only_prior"], True, "math_index.original_status")
    E.need(type(index["files"]) is list and len(index["files"]) == 40, "ALL_40_MATH_RECORDS", "math_index")
    files = {}
    for row in index["files"]:
        E.fields(row, ("file", "pin"), "math_index.row")
        E.need(type(row["file"]) is str and row["file"] not in files, "UNIQUE_MATH_NAME", "math_index")
        E.equal(row["pin"], originals.manifests[("q4", "producer")]["files"].get(row["file"]),
                "math_index.manifest/" + row["file"])
        files[row["file"]] = row["pin"]
    E.equal(originals.summaries[("q4", "producer")]["math_index"], ipin, "producer.math_index")
    own_values = []
    previous_choices = None
    for i, point in enumerate(registry):
        rt.clock.work_phase = "extract/q4_point/" + str(i)
        rt.clock.work()
        name = "P%02d.OWN.json" % i
        E.need(name in files, "REGISTERED_OWN_FILE", name)
        own, pin = originals.role_file("q4", "producer", name)
        E.equal(pin, files[name], name + ".index")
        E.fields(own, Q4_OWN_FIELDS, name)
        for key, value in {
            "schema": "ndu.q4.complete-values.v1", "tag": "P%02d_own" % i,
            "kind": "OWN_POLICY", "beta": {"q": ["1", "2"]},
            "fixed_external_mu": [{"q": ["1", "2"]}, {"q": ["1", "2"]}],
            "complete_nodes": 564, "complete_action_slots": 814, "own_children_only": True
        }.items():
            E.equal(own[key], value, name + "." + key)
        E.need(type(own["choices"]) is dict and len(own["choices"]) == 564 and
               type(own["rows"]) is dict and set(own["rows"]) == set(own["choices"]),
               "COMPLETE_OWN_POLICY", name)
        if previous_choices is None:
            previous_choices = own["choices"]
        else:
            E.equal(own["choices"], previous_choices, name + ".same_history_policy")
        own_values.append({"id": point["id"], "root": own["root"], "source": {"file": name, "pin": pin}})
    moment, mpin = originals.role_file("q4", "producer", "Q4.MOMENT.json")
    reverse, rpin = originals.role_file("q4", "producer", "Q4.REVERSE.json")
    E.equal(moment["schema"], "ndu.q4.moment-jvp.v1", "moment.schema")
    E.equal(reverse["schema"], "ndu.q4.reverse-q-psi.v1", "reverse.schema")
    E.equal(moment["beta"], {"q": ["1", "2"]}, "moment.beta")
    E.equal(reverse["beta"], {"q": ["1", "2"]}, "reverse.beta")
    E.equal(moment["fixed_h_beta_mu"], True, "moment.fixed_parameters")
    E.equal(moment["max_differentiated"], False, "moment.not_max")
    E.equal(moment["primitive_derivative_scope"],
            "total shared-theta at fixed history, consumed once", "moment.total_jvp_scope")
    E.equal(reverse["physical_parent_pullback_performed"], False, "reverse.no_double_chain")
    E.equal(reverse["fixed_external_mu"], [{"q": ["1", "2"]}, {"q": ["1", "2"]}], "reverse.mu")
    oracle_result, oracle_result_pin = originals.role_file("oracle", "producer", "math/RESULT.json")
    E.fields(oracle_result, ("schema", "input_sha256", "oracle_theory_git", "contract_git", "positivity_git",
                           "status", "cases", "finite_difference_bounds", "counts", "scope",
                           "output_budget_before_result", "actual_H_identity"), "oracle.result")
    for key, value in {
        "schema": "ndu.Q4.interval-jet-oracle.result.v1", "input_sha256": INPUT_SHA,
        "oracle_theory_git": THEORY, "positivity_git": POSITIVITY, "contract_git": CONTRACT,
        "status": "COMPLETE_INTERVAL_ENCLOSURES", "actual_H_identity": None
    }.items():
        E.equal(oracle_result[key], value, "oracle.result." + key)
    E.equal(oracle_result["scope"], {
        "own_Q4_only": True, "fixed_external_mu": True, "physical_graph_reexecuted": False,
        "optimal_value_claimed": False, "source_or_H_lifecycle_admission": False
    }, "oracle.result.scope")
    E.equal(oracle_result["counts"], originals.summaries[("oracle", "reader")]["counts"],
            "oracle.full_counts_join")
    E.equal(oracle_result["finite_difference_bounds"],
            originals.summaries[("oracle", "reader")]["finite_difference_bounds"],
            "oracle.full_saved_FD_join")
    specs = point_specs(registry)
    E.need(len(specs) == 45 and type(oracle_result["cases"]) is list and
           len(oracle_result["cases"]) == 45 and
           type(oracle_result["finite_difference_bounds"]) is list and
           len(oracle_result["finite_difference_bounds"]) == 6, "ALL_ORACLE_SPECS", "oracle")
    answers, case_sources = [], []
    for number, (spec, summary) in enumerate(zip(specs, oracle_result["cases"])):
        rt.clock.work_phase = "extract/oracle_case/" + str(number)
        rt.clock.work()
        E.fields(summary, ("specification", "pin", "answer_intervals", "counts"), spec["id"])
        E.equal(summary["specification"], spec, spec["id"] + ".summary_spec")
        case, pin = originals.role_file("oracle", "producer", "math/" + spec["path"])
        E.equal(pin, summary["pin"], spec["id"] + ".summary_pin")
        E.fields(case, ORACLE_CASE_FIELDS, spec["id"])
        for key, value in {
            "schema": "ndu.Q4.interval-jet-oracle.case.v1", "input_sha256": INPUT_SHA,
            "oracle_theory_git": THEORY, "positivity_git": POSITIVITY,
            "specification": spec, "scale_bits": 128, "coefficient_convention": "derivative/factorial"
        }.items():
            E.equal(case[key], value, spec["id"] + "." + key)
        E.equal(case["answer_intervals"], summary["answer_intervals"], spec["id"] + ".answer_join")
        E.equal(case["counts"], summary["counts"], spec["id"] + ".count_join")
        E.need(type(case["answer_intervals"]) is list and len(case["answer_intervals"]) == 4,
               "ALL_FOUR_JET_COEFFICIENTS", spec["id"])
        answers.append(case["answer_intervals"])
        case_sources.append({"file": "math/" + spec["path"], "pin": pin, "specification": spec})
    points = []
    for i, point in enumerate(registry):
        points.append({
            "id": point["id"], "theta": [x["q"] for x in point["theta"]],
            "q4_own": own_values[i]["root"], "oracle_jets": answers[3 * i:3 * i + 3],
            "source_records": {"q4_own": own_values[i]["source"],
                               "oracle_cases": case_sources[3 * i:3 * i + 3]}
        })
    segments = []
    for j in range(6):
        d = j // 2
        denominator = (64, 128)[j % 2]
        segments.append({
            "direction": d, "denominator": denominator, "answer_intervals": answers[39 + j],
            "original_fd_record": oracle_result["finite_difference_bounds"][j],
            "source_record": case_sources[39 + j]
        })
    parent_bindings = dict(parent_bindings)
    parent_bindings["q4_moment"] = mpin
    parent_bindings["q4_reverse"] = rpin
    parent_bindings["oracle_result"] = oracle_result_pin
    parent_bindings["fixed_input"] = fpin
    return {
        "schema": "ndu.q4.candidate-evidence.v1", "input_sha256": INPUT_SHA,
        "enabled_certificates": ENABLED, "points": points, "segments": segments,
        "moment_gradient": moment["gradient"], "reverse_gradient": reverse["gradient"],
        "parent_bindings": parent_bindings,
        "scope": {"fixed_policy_only": True, "fixed_mu": True, "beta": ["1", "2"],
                  "new_forward": False, "new_sqrt": False, "new_model_fd": False,
                  "parent_math_is_delegated_to_exact_root_admissions": True}
    }

