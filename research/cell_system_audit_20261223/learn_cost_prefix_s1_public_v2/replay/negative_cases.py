"""Twelve fixed cost-only invariant groups. All inputs are explicit metadata derivatives."""
import pathlib
from copy import deepcopy
import traceback
from incremental_cost import VerifiedCostPrefix, AppendTicket
from incremental_cost_store import canonical, persist_projection, require, sha

CASES = (
    "duplicate_phase", "duplicate_receipt", "overlap", "decreasing_output",
    "unknown_stops_next", "nullable_and_interval_projection", "invalid_complete_counts",
    "caller_mutation", "retained_mismatch", "missing_cost",
    "foreign_or_stale_ticket", "record_bound_and_budget",
)


def observe(io, root, label, function):
    io.put_json(root / (label + ".BEGIN.json"),
                {"schema": "hepta.cost-prefix.synthetic-call.v1", "label": label,
                 "artificial_cost_metadata": True, "native_reader_model_calls": 0}, 65536)
    try:
        value = function()
    except BaseException as error:
        outcome = {"returned": False, "type": type(error).__name__,
                   "message": str(error), "traceback": traceback.format_exc()}
    else:
        if type(value) is AppendTicket:
            value = {"returned_type": "AppendTicket", "old_count": value.old_count,
                     "old_identity": value.old_identity, "record_bytes_utf8": value.record_bytes.decode(),
                     "cost_path": value.cost_path}
        elif type(value) is VerifiedCostPrefix:
            value = {"returned_type": "VerifiedCostPrefix", "state": value.diagnostic_state()}
        outcome = {"returned": True, "value": value}
    io.put_json(root / (label + ".OUTCOME.json"), outcome, 4 * 1048576)
    return outcome


def next_row(base, label):
    row = deepcopy(base)
    row["phase_id"] = "s1.synthetic." + label
    row["receipt_sha256"] = sha(("S1 ARTIFICIAL COST " + label).encode())
    start = base["finished_ns"]
    require(type(start) is int, "fixed original COMPLETE seed row")
    row["started_ns"] = start
    row["observed_through_ns"] = start + 1
    row["finished_ns"] = start + 1
    return row


def run_negative_cases(output, *, io, schema, reference, original_seed, owner_binding):
    output = pathlib.Path(output)
    require(not output.exists(), "new invariant output directory")
    output.mkdir()
    base = deepcopy(original_seed)
    require(base["category"] == "unit_science" and base["status"] == "COMPLETE"
            and base["counts"]["reader_calls"]["exact"] > 0
            and base["retained_unit_output_bytes"] > 0, "fixed actual metadata seed")
    io.put_json(output / "ORIGINAL_SEED_METADATA.json", base, 65536)
    results = []
    for name in CASES:
        root = output / name
        root.mkdir()
        row = next_row(base, name)
        initial = [deepcopy(base)]
        binding = {**owner_binding, "synthetic_invariant_group": name}
        def fresh(rows=None):
            return VerifiedCostPrefix.from_originals(
                initial if rows is None else rows, schema, reference, binding)
        def append(prefix, value, leaf="COST_PROJECTION.json"):
            ticket = prefix.prepare_append(value, cost_path=root / leaf)
            witness = persist_projection(io, root / leaf,
                                         {"cost_record": value, "artificial_cost_metadata": True})
            prefix.commit_after_cost_retained(ticket, witness)
            return prefix.report()
        expected_error = None
        if name == "duplicate_phase":
            row["phase_id"] = base["phase_id"]
            expected_error = "duplicate phase identity"
        elif name == "duplicate_receipt":
            row["receipt_sha256"] = base["receipt_sha256"]
            expected_error = "same raw receipt double counted"
        elif name == "overlap":
            row["started_ns"] = base["finished_ns"] - 1
            expected_error = "overlapping/reordered phases"
        elif name == "decreasing_output":
            row["retained_unit_output_bytes"] = base["retained_unit_output_bytes"] - 1
            expected_error = "create-only retained output decreased"
        elif name == "unknown_stops_next":
            unknown = next_row(base, "unknown_prefix")
            unknown["finished_ns"] = None
            unknown["status"] = "UNKNOWN"
            for key in schema.INTERVAL_COUNTS:
                unknown["counts"][key]["exact"] = None
            initial.append(unknown)
            row = next_row(base, "after_unknown")
            row["started_ns"] = unknown["observed_through_ns"]
            row["finished_ns"] = row["observed_through_ns"] = row["started_ns"] + 1
            expected_error = "new phase after unresolved unit work"
        elif name == "invalid_complete_counts":
            row["counts"]["reader_completed_records"] -= 1
            expected_error = "complete missing Reader records"
        io.put_json(root / "CASE_INPUT.json",
                    {"schema": "hepta.cost-prefix.invariant-input.v1", "name": name,
                     "artificial_cost_metadata": True, "initial_records": initial,
                     "proposed_record": row, "expected_reference_error": expected_error}, 65536)
        if expected_error is not None:
            old = observe(io, root, "REFERENCE", lambda: reference.audit(initial + [row]))
            prefix = fresh()
            new = observe(io, root, "INCREMENTAL",
                          lambda: prefix.prepare_append(row, cost_path=root / "COST_PROJECTION.json"))
            require(not old["returned"] and not new["returned"]
                    and old["type"] == new["type"] == "ValueError"
                    and old["message"] == new["message"] == expected_error,
                    "same original semantic rejection")
            state = prefix.diagnostic_state()
            require(state["broken"] and state["records"] == len(initial),
                    "invalid append blocked without consuming old records")
        elif name == "nullable_and_interval_projection":
            row.update(status="FAILED", cpu_ns=None, cpu_coverage="UNKNOWN",
                       rss_bytes=None, rss_basis="UNKNOWN", bytes_written=None)
            for key in schema.INTERVAL_COUNTS:
                row["counts"][key]["exact"] = None
            io.put_json(root / "ACTUAL_MUTATED_INPUT.json", row, 65536)
            prefix = fresh()
            old = observe(io, root, "REFERENCE", lambda: reference.audit(initial + [row]))
            new = observe(io, root, "INCREMENTAL", lambda: append(prefix, row))
            require(old["returned"] and new["returned"] and old["value"] == new["value"],
                    "NULL and interval propagation agrees on every field")
            unit = new["value"]["units"][row["unit"]]
            require(unit["cpu_ns_complete_tree"] is None and unit["bytes_written"] is None
                    and unit["counts"]["reader_calls"]["exact"] is None
                    and not unit["recorded_costs_complete"], "unknown not zero")
        elif name == "caller_mutation":
            prefix = fresh()
            before = prefix.report()
            changed_binding = deepcopy(binding)
            changed_binding["synthetic_invariant_group"] = "different_owner"
            io.put_json(root / "MUTATED_OWNER_BINDING.json", changed_binding, 65536)
            wrong_owner = observe(io, root, "FOREIGN_BINDING", lambda: prefix.require_binding(changed_binding))
            require(not wrong_owner["returned"] and wrong_owner["type"] == "ValueError"
                    and wrong_owner["message"] == "same immutable cost-prefix owner",
                    "cached prefix cannot transfer to a changed binding")
            exposed = prefix.snapshot()
            exposed[0]["counts"]["reader_calls"]["reserved"] = -1
            io.put_json(root / "MUTATED_EXTERNAL_SNAPSHOT.json", exposed, 65536)
            require(prefix.report() == before, "caller cannot mutate owned prefix")
            ticket = prefix.prepare_append(row, cost_path=root / "COST_PROJECTION.json")
            row["counts"]["reader_calls"]["reserved"] += 1
            io.put_json(root / "ACTUAL_MUTATED_INPUT.json", row, 65536)
            witness = persist_projection(io, root / "COST_PROJECTION.json", {"cost_record": row})
            new = observe(io, root, "COMMIT", lambda: prefix.commit_after_cost_retained(ticket, witness))
            require(not new["returned"] and new["type"] == "ValueError"
                    and new["message"] == "same pending row and actual retained COST",
                    "mutated caller row cannot commit old prepared identity")
        elif name == "retained_mismatch":
            prefix = fresh()
            ticket = prefix.prepare_append(row, cost_path=root / "COST_PROJECTION.json")
            other = deepcopy(row)
            other["receipt_sha256"] = sha(b"S1 explicit different retained receipt")
            io.put_json(root / "ACTUAL_MUTATED_INPUT.json", other, 65536)
            witness = persist_projection(io, root / "COST_PROJECTION.json", {"cost_record": other})
            new = observe(io, root, "COMMIT", lambda: prefix.commit_after_cost_retained(ticket, witness))
            require(not new["returned"] and new["type"] == "ValueError"
                    and new["message"] == "same pending row and actual retained COST",
                    "retained different row rejected")
        elif name == "missing_cost":
            prefix = fresh()
            prefix.prepare_append(row, cost_path=root / "COST_PROJECTION.json")
            missing = {"path": str(root / "COST_PROJECTION.json"), "bytes": 0, "sha256": sha(b"")}
            new = observe(io, root, "READ_MISSING_COST", lambda: io.pinned(missing, 65536).decode())
            gate = observe(io, root, "NEXT_QUERY", lambda: prefix.unit_report(row["unit"]))
            require(not new["returned"] and new["type"] == "FileNotFoundError"
                    and not gate["returned"] and gate["type"] == "ValueError"
                    and gate["message"] == "cost prefix blocked or uncommitted",
                    "missing COST cannot clear original reservation")
        elif name == "foreign_or_stale_ticket":
            prefix, foreign = fresh(), fresh()
            ticket = prefix.prepare_append(row, cost_path=root / "COST_PROJECTION.json")
            other_ticket = foreign.prepare_append(row, cost_path=root / "FOREIGN_COST.json")
            witness = persist_projection(io, root / "COST_PROJECTION.json", {"cost_record": row})
            wrong = observe(io, root, "FOREIGN_COMMIT",
                            lambda: foreign.commit_after_cost_retained(ticket, witness))
            require(not wrong["returned"] and wrong["type"] == "ValueError"
                    and wrong["message"] == "one exact pending cost-prefix ticket"
                    and foreign.diagnostic_state()["broken"], "foreign ticket blocked")
            prefix.commit_after_cost_retained(ticket, witness)
            cold = fresh(initial + [row])
            require(cold.diagnostic_state()["prefix_identity"] == prefix.diagnostic_state()["prefix_identity"],
                    "same canonical ordered records have the same cold/hot prefix identity")
            other_unit = deepcopy(row)
            other_unit["unit"] = next(u for u in schema.UNITS if u != base["unit"])
            ordered = [deepcopy(base), other_unit]
            io.put_json(root / "ORDERED_METADATA_INPUTS.json", {"forward": ordered, "reverse": ordered[::-1]}, 65536)
            first_order, second_order = fresh(ordered), fresh(ordered[::-1])
            require(first_order.report() == second_order.report()
                    and first_order.diagnostic_state()["prefix_identity"] != second_order.diagnostic_state()["prefix_identity"],
                    "same commutative report does not erase ordered prefix identity")
            require(prefix.final_compare_with_reference() == reference.audit(initial + [row]),
                    "one actual retained commit has the full original report")
            stale = observe(io, root, "STALE_COMMIT",
                            lambda: prefix.commit_after_cost_retained(ticket, witness))
            require(not stale["returned"] and stale["type"] == "ValueError"
                    and stale["message"] == "one exact pending cost-prefix ticket",
                    "same ticket cannot commit twice")
        elif name == "record_bound_and_budget":
            over = [deepcopy(base) for _ in range(schema.MAX_RECORDS + 1)]
            io.put_json(root / "ACTUAL_OVERBOUND_INPUT.json", over, 64 * 1048576)
            old = observe(io, root, "REFERENCE_BOUND", lambda: reference.audit(over))
            new = observe(io, root, "INCREMENTAL_BOUND", lambda: fresh(over))
            require(not old["returned"] and not new["returned"]
                    and old["type"] == new["type"] == "ValueError"
                    and old["message"] == new["message"] == "record list bound",
                    "same full-record bound")
            del over
            row.update(stage="train", learning_generation=1,
                       finished_ns=row["started_ns"] + schema.ACTIVE_LIMIT_NS + 1,
                       observed_through_ns=row["started_ns"] + schema.ACTIVE_LIMIT_NS + 1,
                       rss_basis="SIMULTANEOUS_TREE_PEAK", rss_bytes=schema.RSS_LIMIT_BYTES + 1,
                       retained_unit_output_bytes=schema.OUTPUT_LIMIT_BYTES + 1)
            row["counts"]["reader_calls"]["reserved"] = schema.READER_TRAIN_LIMIT + 1
            io.put_json(root / "ACTUAL_BUDGET_INPUT.json", row, 65536)
            prefix = fresh()
            old = observe(io, root, "REFERENCE_BUDGET", lambda: reference.audit(initial + [row]))
            new = observe(io, root, "INCREMENTAL_BUDGET", lambda: append(prefix, row))
            require(old["returned"] and new["returned"] and old["value"] == new["value"],
                    "budget flags preserve every original report field")
            report = new["value"]["units"][base["unit"]]
            require(all(v == "VIOLATION" for v in report["budget_status"].values())
                    and report["training_reader_budget"]["1"] == "VIOLATION",
                    "no raised or hidden budget")
            upper = deepcopy(row)
            upper["rss_basis"] = "TREE_PEAK_UPPER_BOUND"
            io.put_json(root / "ACTUAL_UPPER_BOUND_INPUT.json", upper, 65536)
            upper_prefix = fresh()
            old_upper = observe(io, root, "REFERENCE_UPPER", lambda: reference.audit(initial + [upper]))
            new_upper = observe(io, root, "INCREMENTAL_UPPER",
                                lambda: append(upper_prefix, upper, "UPPER_COST.json"))
            require(old_upper["returned"] and new_upper["returned"]
                    and old_upper["value"] == new_upper["value"]
                    and new_upper["value"]["units"][base["unit"]]["budget_status"]["rss"] == "INCOMPLETE",
                    "upper bound is not an actual RSS violation or success")
        else:
            raise ValueError("unhandled fixed invariant group")
        result = {"name": name, "status": "PASS", "artificial_cost_metadata": True,
                  "original_seed_sha256": sha(canonical(base)), "native_reader_model_calls": 0}
        if "prefix" in locals():
            result["last_prefix_diagnostic_state"] = prefix.diagnostic_state()
        io.put_json(root / "CASE_RESULT.json", result, 65536)
        results.append(result)
    require([r["name"] for r in results] == list(CASES), "exact fixed invariant roster")
    return results
