"""Read first-run artifacts and closed forms; never import or run the solver.

This is an artifact/analytic readback, not a second qualification.  No terminal
state enumeration, variable elimination, random sampling or CTMC execution.
"""
from fractions import Fraction as F
import hashlib
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def read(name):
    return json.loads((HERE / name).read_bytes())


def chain_polynomial(means):
    a, b, c = means
    # (3+s0*s1)(3+s1*s2)/16, using s1^2 = 1 before expectation.
    return (9 + 3*a*b + 3*b*c + a*c) / 16


def first_unaries(spec, snapshot, steps):
    """Closed-form registered reference rows for snapshot-digest readback only."""
    if spec["reference"] == "binary_unit_flip_log2_half":
        decay = F(1, 2**steps)
        return [[(1 + decay*(1 if x == y else -1))/2 for y in range(2)]
                for x in snapshot]
    v, w = [1, 0, -1], [1, -2, 1]
    return [[F(1, 3) + F(v[x]*v[y], 2**(rate*steps + 1))
             + F(w[x]*w[y], 6*2**(3*rate*steps)) for y in range(3)]
            for x, rate in zip(snapshot, spec["rates"])]


def main():
    checks = {}

    def check(name, value):
        if name in checks:
            raise ValueError("duplicate readback label")
        checks[name] = bool(value)
        if not value:
            raise AssertionError(name)

    manifest, review = read("SOURCE_MANIFEST.json"), read("ROOT_STATIC_REVIEW.json")
    result, first = read("first_run/results.first.json"), read("FIRST_EXECUTION.json")
    fixed, stdout = read("fixed_inputs.json"), read("first_run.stdout.json")
    check("root_review_authorized_original_six", review["decision"] == "freeze_and_run_first_fixed_qualification"
          and review["files"] == manifest["files"] and len(manifest["files"]) == 6)
    check("root_review_hash", identity((HERE/"ROOT_STATIC_REVIEW.json").read_bytes())["sha256"]
          == manifest["root_static_review_sha256"])
    for name, expected in manifest["files"].items():
        raw = (HERE/name).read_bytes()
        check("source:"+name, identity(raw) == expected)
        check("snapshot:"+name, (HERE/"first_source_snapshot"/name).read_bytes() == raw)
    check("execution_manifest_hash", identity((HERE/"SOURCE_MANIFEST.json").read_bytes())["sha256"]
          == first["source_manifest_sha256"])
    check("recorded_first_success", first["first_execution"] is True and first["returncode"] == 0
          and first["failure"] is None and result["passed"] is True and result["failure"] is None)
    check("reported_source_identity", result["source_identity"] == manifest["files"])
    check("all_recorded_554_assertions", len(result["checks"]) == 554
          and all(x is True for x in result["checks"].values()))
    for name, expected in first["logs"].items():
        check("log:"+name, identity((HERE/name).read_bytes()) == expected)
    check("stdout_result_agreement", all(stdout[k] == result[k] for k in stdout))
    check("no_extra_execution_claim", all(result[k] is False for k in [
        "parent_scientific_source_executed", "native_or_cloud_executed",
        "continuous_jump_paths_simulated", "monte_carlo_performed"]))

    expected_metrics = dict(snapshots=13, dense_terminal_assignments=2523,
                            cavity_entries_compared=96, instantaneous_edges_compared=47,
                            endpoint_entries_compared=323, grid_paths_compared=64,
                            message_packets_validated=60)
    check("metric_totals", result["metrics"] == expected_metrics)
    check("endpoint_check_record_count", sum(":endpoint:" in name for name in result["checks"]) == 323)
    check("grid_path_check_record_count", sum(name.startswith("path:") for name in result["checks"]) == 65)
    check("model_identity_and_order", [m["name"] for m in result["models"]]
          == [m["name"] for m in fixed["models"]])
    totals = {k: 0 for k in ["snapshots", "cavity_entries", "endpoint_entries", "logical_packets",
                            "rational_message_entries", "reported_packet_json_bytes",
                            "reported_value_json_bytes", "dense_oracle_assignments"]}
    operation_totals = {stage: {k: 0 for k in ["additions", "multiplications", "divisions", "index_steps"]}
                        for stage in ["contraction_reverse_counts", "local_control_counts"]}
    model_summaries = []
    persisted_packets = 0
    for spec, model in zip(fixed["models"], result["models"]):
        name, domains = spec["name"], spec["domains"]
        terminal_size = math.prod(domains)
        query_count = sum(terminal_size if q["snapshots"] == "all" else len(q["snapshots"])
                          for q in spec["queries"])
        check(name+":snapshot_count", len(model["snapshots"]) == query_count)
        check(name+":order", model["order"] == spec["order"])
        for index, snapshot in enumerate(model["snapshots"]):
            plan = snapshot["plan"]
            label = name+":"+str(index)
            check(label+":fixed_plan", all(plan[k] == value for k, value in spec["expected_plan"].items()))
            check(label+":bag_dimensions", plan["max_bag_entries"]
                  == max(math.prod(domains[v] for v in bag["scope"]) for bag in plan["bags"])
                  and plan["bag_assignment_sum"]
                  == sum(math.prod(domains[v] for v in bag["scope"]) for bag in plan["bags"]))
            check(label+":stored_table_count", snapshot["logical_fraction_table_and_adjoint_entries"]
                  == 2*(plan["input_factor_entries"]+plan["separator_entries"]))
            communication = snapshot["communication"]
            check(label+":logical_not_network", communication["actual_network_sent"] is False)
            check(label+":message_entries", communication["rational_entries"]
                  == plan["nonroot_bidirectional_entries"]+plan["scalar_root_bidirectional_entries"])
            totals["snapshots"] += 1
            totals["cavity_entries"] += sum(domains)
            totals["endpoint_entries"] += terminal_size
            totals["dense_oracle_assignments"] += terminal_size*(1+sum(d-1 for d in domains))
            for key, field in [("logical_packets", "packets"), ("rational_message_entries", "rational_entries"),
                               ("reported_packet_json_bytes", "packet_json_bytes"),
                               ("reported_value_json_bytes", "value_json_bytes")]:
                totals[key] += communication[field]
            for stage in operation_totals:
                for key in operation_totals[stage]:
                    operation_totals[stage][key] += snapshot[stage][key]

        # Only each model's first transcript was persisted by the frozen qualifier.
        snapshot = model["snapshots"][0]
        packets = read("first_run/transcripts/"+name+".json")
        persisted_packets += len(packets)
        expected_edges = {}
        roots = []
        for bag in snapshot["plan"]["bags"]:
            if bag["separator"]:
                expected_edges[("forward", bag["variable"], bag["parent"])] = bag["separator"]
                expected_edges[("reverse_adjoint", bag["parent"], bag["variable"])] = bag["separator"]
            else:
                roots.append(bag["variable"])
        if len(roots) > 1:
            for root in roots:
                expected_edges[("forward_scalar", root, -1)] = []
                expected_edges[("reverse_scalar", -1, root)] = []
        unaries = first_unaries(spec, snapshot["snapshot"], snapshot["remaining_steps"])
        snapshot_digest = identity(canonical({"snapshot": snapshot["snapshot"],
            "unaries": [[f"{x.numerator}/{x.denominator}" for x in row] for row in unaries]}))["sha256"]
        seen, values = set(), []
        for index, packet in enumerate(packets):
            body = packet["body"]
            key = (body["phase"], body["source_bucket"], body["target_bucket"])
            check(name+":packet_hash:"+str(index), packet["body_sha256"] == identity(canonical(body))["sha256"])
            check(name+":packet_binding:"+str(index), body["model_digest"] == identity(canonical(spec))["sha256"]
                  and body["snapshot_digest"] == snapshot_digest
                  and body["epoch"] == "factor-graph-first-20261214"
                  and body["time_key"] == [spec["reference"], snapshot["remaining_steps"]]
                  and body["schema"] == "hepta.finite-factor-graph.message.v1")
            check(name+":packet_scope:"+str(index), key in expected_edges and key not in seen
                  and body["scope"] == expected_edges[key]
                  and len(body["values"]) == math.prod(domains[v] for v in body["scope"]))
            seen.add(key)
            parsed = [F(x) for x in body["values"]]
            check(name+":packet_rational_encoding:"+str(index), all(x >= 0 for x in parsed)
                  and [f"{x.numerator}/{x.denominator}" for x in parsed] == body["values"])
            values.extend(parsed)
        comm = snapshot["communication"]
        check(name+":complete_persisted_transcript", seen == set(expected_edges))
        measured = dict(packets=len(packets), rational_entries=len(values),
                        value_json_bytes=sum(len(canonical(p["body"]["values"])) for p in packets),
                        packet_json_bytes=sum(len(canonical(p)) for p in packets),
                        maximum_numerator_bits=max(max(1, abs(x.numerator).bit_length()) for x in values),
                        maximum_denominator_bits=max(x.denominator.bit_length() for x in values))
        check(name+":persisted_message_measurements", all(comm[k] == value for k, value in measured.items()))
        model_summaries.append({"name": name, "snapshots": query_count,
            "width": spec["expected_plan"]["width"], "max_bag_entries": spec["expected_plan"]["max_bag_entries"],
            "sum_bag_entries": spec["expected_plan"]["bag_assignment_sum"],
            "logical_table_and_adjoint_entries": snapshot["logical_fraction_table_and_adjoint_entries"],
            "per_snapshot_contraction_reverse_counts": snapshot["contraction_reverse_counts"],
            "first_persisted_message_measurements": measured})
    totals["dense_oracle_assignments"] += 2*8  # Two declared wrong-overlap factor expectations.
    check("independent_combinatorial_counts", totals["snapshots"] == 13 and totals["cavity_entries"] == 96
          and totals["endpoint_entries"] == 323 and totals["logical_packets"] == 60
          and totals["dense_oracle_assignments"] == 2523 and persisted_packets == 16)

    # Analytic spin polynomial; no sum over terminal configurations.
    binary = result["models"][0]
    for index, snapshot in enumerate(binary["snapshots"]):
        means = [F((-1)**x, 2**snapshot["remaining_steps"]) for x in snapshot["snapshot"]]
        h = chain_polynomial(means)
        check("closed_form:chain_h:"+str(index), F(snapshot["h"]) == h)
        for variable in range(3):
            cavity = []
            for endpoint_spin in [1, -1]:
                replaced = means.copy()
                replaced[variable] = F(endpoint_spin)
                cavity.append(chain_polynomial(replaced))
            check("closed_form:chain_cavity:"+str(index)+":"+str(variable),
                  [F(x) for x in snapshot["cavities"][variable]] == cavity)
            flipped = means.copy()
            flipped[variable] *= -1
            check("closed_form:chain_rate:"+str(index)+":"+str(variable),
                  F(snapshot["rates"][variable][3]) == chain_polynomial(flipped)/h)
    zero = result["models"][2]["snapshots"][0]
    check("closed_form:zero_entries_and_components", F(zero["h"]) == 1
          and [[F(x) for x in row] for row in zero["cavities"]]
          == [[F(1), F(1,2)], [F(1), F(1,2)], [F(1,3), F(1)]]
          and [F(row[3]) for row in zero["rates"]] == [F(1,2), F(1,2), F(1,3)])
    cycle_factors = fixed["models"][1]["factors"]
    check("cycle_equal_values_preserve_four_occurrences", len({f["id"] for f in cycle_factors}) == 4
          and all(f["values"] == cycle_factors[0]["values"] for f in cycle_factors)
          and result["models"][1]["snapshots"][0]["plan"]["input_factor_entries"] == 48)
    info = result["auxiliaries"]["bridge_information"]
    keys = set(info["conditional_log_prime_coefficients"]) | set(info["entropy_log_prime_coefficients"])
    check("information_cost_coefficient_identity", all(
        F(info["conditional_log_prime_coefficients"].get(k, "0"))
        == F(info["marginal_log_prime_coefficients"].get(k, "0"))
        + F(info["entropy_log_prime_coefficients"].get(k, "0")) for k in keys))
    check("ten_rejections_preserved", len(result["auxiliaries"]["rejections"]) == 10)
    check("semantic_counterexample_not_hidden", result["auxiliaries"]["semantic_message_limit"]
          ["rehashed_numeric_change_accepted_by_identity_gate"] is True)
    output = {
        "schema": "hepta.finite-factor-graph.first-artifact-readback.v1",
        "passed": all(checks.values()), "checks": checks,
        "source_manifest_identity": identity((HERE/"SOURCE_MANIFEST.json").read_bytes()),
        "result_identity": identity((HERE/"first_run/results.first.json").read_bytes()),
        "readback_source_identity": identity(Path(__file__).read_bytes()),
        "scientific_qualifier_rerun": False, "scientific_core_imported": False,
        "terminal_state_enumeration_repeated": False, "native_or_cloud_execution": False,
        "closed_form_method": "Binary spin polynomial (9+3m0m1+3m1m2+m0m2)/16; cavity substitutes a fixed endpoint spin. Zero-unary factor products and formal logarithm coefficient identity.",
        "recorded_assertions": 554, "metrics": result["metrics"],
        "independent_count_readback": totals, "recorded_operation_totals": operation_totals,
        "models": model_summaries, "persisted_packets_independently_rehashed": persisted_packets,
        "reported_total_logical_packets": 60,
        "limitation": "All 60 logical messages were validated in the first qualification; only 16 first-snapshot packet bodies were persisted and independently rehashed here. Ternary dense-oracle checks are read from the frozen first run, not repeated."
    }
    with (HERE/"FIRST_READBACK.json").open("x", encoding="utf-8") as handle:
        json.dump(output, handle, indent=2, sort_keys=True, ensure_ascii=False)
        handle.write("\n")
    print(json.dumps({"passed": output["passed"], "readback_checks": len(checks),
                      "totals": totals, "operation_totals": operation_totals}, indent=2))


if __name__ == "__main__":
    main()
