"""Saved-byte/record closure after real child wait; no scientific imports or new model/law execution."""
import ast
from collections import Counter
import gzip
import hashlib
import json
import math
import struct
import zipfile

NEGATIVE = ("CE_upper_negative", "CE_lower_nonpositive", "quality_decreases", "reward_decreases",
            "MAC_increases", "correctness_decreases", "pixel_error_increases")
MACS = {"encoder.0": 4096, "encoder.2": 512, "text_head": 160, "image_head": 1024,
        "text_refiner.0": 2880, "text_refiner.2": 320, "image_refiner.0": 2880, "image_refiner.2": 2048}
KEY = "parameter::theta.image_refiner__2__bias"


def read_json(path):
    return json.loads(path.read_bytes())


def candidate_bytes(boot, path, proposal, roles):
    with zipfile.ZipFile(path) as archive:
        infos = archive.infolist()
        boot.need(len(infos) == 1 and infos[0].filename == "image_refiner_2_bias.npy"
                  and 512 <= infos[0].file_size <= 4096, "single_saved_bias_array")
        raw = archive.read(infos[0])
    boot.need(raw[:6] == b"\x93NUMPY" and raw[6:8] in (b"\x01\x00", b"\x02\x00"), "bias_npy_magic")
    width = 2 if raw[6] == 1 else 4
    size = int.from_bytes(raw[8:8 + width], "little")
    end = 8 + width + size
    boot.need(size <= 2048 and end + 512 == len(raw), "bias_npy_extent")
    header = ast.literal_eval(raw[8 + width:end].decode("latin1"))
    boot.need(header == dict(descr="<f8", fortran_order=False, shape=(64,)), "bias_f64_layout")
    values = struct.unpack("<64d", raw[end:])
    identity = dict(shape=[64], dtype="torch.float64", sha256=hashlib.sha256(raw[end:]).hexdigest())
    boot.need(all(math.isfinite(v) for v in values)
              and [v.hex() for v in values] == proposal["proposed_bias_hex"]
              and identity == roles["candidate_identity"][KEY], "actual_saved_candidate_bits")
    return identity


def records(boot, path, count):
    observed, size = 0, 0
    with gzip.open(path, "rb") as stream:
        while True:
            raw = stream.readline((1 << 24) + 1)
            if not raw:
                break
            size += len(raw)
            boot.need(raw.endswith(b"\n") and len(raw) <= 1 << 24 and size <= 1 << 27
                      and observed < count, "bounded_trace_read")
            yield observed, json.loads(raw)
            observed += 1
    boot.need(observed == count, "complete_saved_trace")
    return size


def sign(boot, value):
    n, d = int(value["numerator_hex"], 16), int(value["denominator_hex"], 16)
    boot.need(d > 0, "positive_saved_fraction_denominator")
    return (n > 0) - (n < 0)


def check(boot, output, plan):
    inner = output / "science"
    files = boot.inventory(inner)
    boot.need(read_json(inner / "MANIFEST.json") == {n: p for n, p in files.items() if n != "MANIFEST.json"},
              "complete_science_manifest")
    expected = {"START.json", "DRIVER_RESULT.json", "MANIFEST.json", "RESULT.json",
                "INPUT_ORDER.json", "WITNESSES_TRACE.jsonl.gz", "WITNESSES_COMPLETE.json"}
    for seed in plan["seeds"]:
        expected.update(str(seed) + "/" + n for n in
            ("FIT_TRACE.jsonl.gz", "FIT_LOGITS.npz", "PROPOSAL.json", "CANDIDATE_BIAS.npz",
             "SUMMARY.json", "MODEL_ROLES.json"))
        for start in range(0, 512, 32):
            expected.update(str(seed) + "/" + kind + "_" + str(start).zfill(3) + extension
                            for kind, extension in (("TRACE", ".jsonl.gz"), ("ARRAYS", ".npz")))
    boot.need(set(files) == expected and len(files) == 121
              and max(p["bytes"] for p in files.values()) <= 1 << 27
              and sum(p["bytes"] for p in files.values()) <= 1 << 30, "exact_complete_output_set")
    driver, result = [read_json(inner / n) for n in ("DRIVER_RESULT.json", "RESULT.json")]
    boot.need(driver["passed"] is True and driver["science_called"] is True
              and driver["first_error"] is None and driver["errors"] == []
              and driver["identity_before"] == driver["identity_after"], "complete_driver")
    boot.need(result["passed"] is True and result["failure"] is None and result["work_plan_validated"] is True
              and result["plan"] == plan and result["input_before"] == result["input_after"]
              and result["array_before"] == result["array_after"]
              and result["io_before_final_result"]["errors"] == [] and driver["io_after_result"]["errors"] == [],
              "complete_scientific_result")
    work, total, phases = result["actual_work"], Counter(), {p: Counter() for p in ("fit", "witness", "endpoint")}
    ids = read_json(inner / "INPUT_ORDER.json")["ids"]
    boot.need(len(ids) == len(set(ids)) == 512 and all(type(v) is int for v in ids)
              and hashlib.sha256(struct.pack("<512q", *ids)).hexdigest() == result["array_before"]["ids"]["sha256"],
              "saved_input_order_identity")
    complete_witnesses = read_json(inner / "WITNESSES_COMPLETE.json")
    boot.need(len(complete_witnesses) == 30, "all_completed_witness_records")
    traces, negative = {}, {str(s): {k: [] for k in NEGATIVE} for s in plan["seeds"]}

    def fold(row, phase, nodes):
        boot.need(row["complete"] is True and row["dense"]["binding_restore_observed"] is True, "actual_attempt_closed")
        calls, saved_nodes = row["dense"]["calls"], row.get("nodes", [])
        boot.need(len(saved_nodes) == nodes and all(n["returned"] is True and "compiled" in n for n in saved_nodes),
                  "complete_actual_nodes")
        local = Counter(attempts=1, completed_attempts=1, dense_attempted=len(calls),
            dense_operation_returned=len(calls), dense_validated=len(calls),
            qplus_node_attempts=nodes, qplus_nodes_completed=nodes)
        cost = 0
        for i, call in enumerate(calls):
            kind, name = call["kind"], call["name"]
            boot.need(kind in ("actor", "generator") and call["index"] == i
                      and call["operation_returned"] is True and call["returned"] is True
                      and call["macs"] == (288 if kind == "actor" else MACS[name])
                      and call["cumulative_before"] == cost, "saved_dense_return_and_fee")
            cost += call["macs"]
            boot.need(call["cumulative_after"] == cost, "saved_dense_cumulative")
            local[kind + "_returns"] += 1
            local[kind + "_macs"] += call["macs"]
            for layer, key in (("encoder.0", "encoder0_returns"), ("image_refiner.2", "image_refiner2_returns"),
                               ("text_refiner.2", "text_refiner2_returns")):
                local[key] += int(kind == "generator" and name == layer)
        local.update(attempted_macs=cost, returned_macs=cost)
        boot.need(row["dense"]["attempted_macs"] == row["dense"]["returned_macs"] == cost
                  and row["dense"]["generator_macs"] == local["generator_macs"]
                  and row["dense"]["actor_macs"] == local["actor_macs"], "saved_dense_ledger")
        total.update(local)
        phases[phase].update(local)

    def visit(name, count, action):
        iterator = records(boot, inner / name, count)
        while True:
            try:
                i, row = next(iterator)
            except StopIteration as final:
                size = final.value
                break
            action(i, row)
        boot.need(count == result["io_before_final_result"]["records_written"][name]
                  and size == result["io_before_final_result"]["raw_reserved_bytes"][name], "trace_count_and_bytes")
        traces[name] = dict(records=count, uncompressed_bytes=size)

    for seed in plan["seeds"]:
        def fit(i, row):
            boot.need(row["seed"] == seed and row["input_index"] == i and row["identifier"] == ids[i]
                      and len(row["contexts"]) == 10 and all(x["accumulated"] is True for x in row["contexts"]),
                      "fit_saved_order")
            fold(row, "fit", 0)
        visit(str(seed) + "/FIT_TRACE.jsonl.gz", 512, fit)
    specs = [dict(seed=s, weight_role=a, route=r, input_index=0, identifier=ids[0])
             for s in plan["seeds"] for a in plan["weight_roles"] for r in plan["witness"]["routes"]]

    def witness(i, row):
        completed = complete_witnesses[i]
        boot.need(row["spec"] == specs[i] and row["complete"] is True and row["baseline_restored"] is True
                  and {k: v for k, v in completed.items() if k != "full_endpoint_comparison"} == row
                  and completed["full_endpoint_comparison"]["terminal_equal"] is True
                  and completed["full_endpoint_comparison"]["actor_fields_equal"] is True, "actual_selected_witness")
        fold(row["path"], "witness", {"STOP": 2, "T": 4, "TI": 4, "I": 3, "IT": 4}[row["spec"]["route"]])
    visit("WITNESSES_TRACE.jsonl.gz", 30, witness)
    for seed in plan["seeds"]:
        for start in range(0, 512, 32):
            def pair(i, row):
                index = start + i
                boot.need(row["complete"] is True and row["seed"] == seed and row["input_index"] == index
                          and row["identifier"] == ids[index] and set(row["endpoints"]) == set(plan["weight_roles"]),
                          "paired_saved_order")
                for role, endpoint in row["endpoints"].items():
                    boot.need(endpoint["spec"] == dict(seed=seed, weight_role=role, input_index=index, identifier=ids[index])
                              and endpoint["baseline_restored"] is True, "complete_endpoint_role")
                    fold(endpoint, "endpoint", 141)
                flags = row["paired"]["negative_or_unresolved"]
                boot.need(set(flags) == set(NEGATIVE) and all(type(v) is bool for v in flags.values()), "saved_negative_flags")
                for key, value in flags.items():
                    if value:
                        negative[str(seed)][key].append(dict(input_index=index, identifier=ids[index]))
            visit(str(seed) + "/TRACE_" + str(start).zfill(3) + ".jsonl.gz", 32, pair)
    boot.need(set(traces) == set(result["io_before_final_result"]["records_written"])
              and sorted(traces) == result["io_before_final_result"]["streams_closed"], "all_52_streams_closed")
    boot.need(all(total[k] == v for k, v in work["total"].items())
              and all(all(phases[p][k] == v for k, v in work["phases"][p].items()) for p in phases),
              "saved_work_refold_equal")
    expected_total = plan["total"]
    for key, source in (("attempts", "attempts"), ("dense_attempted", "dense_calls"), ("returned_macs", "total_macs"),
                        ("generator_returns", "generator_calls"), ("actor_returns", "actor_calls"),
                        ("generator_macs", "generator_macs"), ("actor_macs", "actor_macs"),
                        ("qplus_node_attempts", "qplus_nodes")):
        boot.need(total[key] == expected_total[source], "fixed_total:" + key)
    boot.need(work["paired_rows"] == 1536 and work["volumes_written"] == 48 and result["all_witnesses_compared"] == 30
              and result["proposals_completed"] == 3 and len(result["npz_reads"]) == 12
              and all(r["opened"] and r["returned"] for r in result["npz_reads"])
              and len({r["path"] for r in result["npz_reads"]}) == 10, "all_fixed_phases")
    candidates, acceptances = {}, {}
    for seed in plan["seeds"]:
        label = str(seed)
        summary = read_json(inner / label / "SUMMARY.json")
        roles, proposal = [read_json(inner / label / n) for n in ("MODEL_ROLES.json", "PROPOSAL.json")]
        boot.need(summary == result["summaries"][label] and summary["rows"] == 512 and summary["input_ids"] == ids
                  and summary["negative_rows"] == negative[label]
                  and summary["negative_counts"] == {k: len(v) for k, v in negative[label].items()}, "all_negative_rows_retained")
        checks = dict(mean_quality_nondecrease=sign(boot, summary["mean_delta"]["quality"]) >= 0,
                      mean_pixel_error_nonincrease=sign(boot, summary["mean_delta"]["pixel_error"]) <= 0,
                      mean_conditional_net_CE_strict_increase=int(summary["mean_conditional_CE_gain"]["lo"]) > 0)
        boot.need(summary["independent_acceptance_checks"] == checks
                  and summary["accepted_for_retained_training_domain"] == all(checks.values()), "independent_gates_not_pooled")
        boot.need(roles["current_identity"] == roles["original_identity"] and roles["assignments"] == 2069
                  and len(roles["assignment_events"]) == 2069 and all(e["copy_returned"] and e["validated"]
                  for e in roles["assignment_events"]) and roles["optimizer_steps"] == 0
                  and roles["analytic_proposals"] == 1 and proposal["rows"] == 512
                  and {k:v for k,v in roles["candidate_identity"].items() if k != KEY}
                    == {k:v for k,v in roles["original_identity"].items() if k != KEY}, "saved_full_candidate_identity")
        boot.need(result["model_cleanup"][label]["restored"] is True
                  and result["model_cleanup"][label]["observer_restored"] is True, "final_restore")
        candidates[label] = candidate_bytes(boot, inner / label / "CANDIDATE_BIAS.npz", proposal, roles)
        acceptances[label] = all(checks.values())
    tracked = {n:p for n,p in files.items() if n not in {"START.json", "DRIVER_RESULT.json", "MANIFEST.json"}}
    boot.need(sum(p["bytes"] for p in tracked.values()) == driver["io_after_result"]["compressed_written_bytes"]
              and driver["proposal_acceptance"] == acceptances, "final_output_bytes_and_acceptance")
    return dict(files=files, traces=traces, folded_work=dict(total), candidates=candidates, acceptance=acceptances,
                scope="Saved structure, byte-identical candidate, complete returned work and negative-row retention; no new model/law evaluation.")
