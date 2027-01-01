"""Complete 73-history control; no model fitting, cap expansion or internal Work."""
import hashlib
import json
from fractions import Fraction
from categorical256_ndu_interval_v1 import interval_fixed as f
from .admission import admit
from .backup import binary_backup
from .capture import begin, call_records, remember_failure, ControlInputError
from .probabilities import phase_row, observation_row
from .profile import (VERSION, WORDS, OUTPUT_BYTES, COMPLETE_RESERVATION, HistoryControlResult,
                      legal_actions, observation, observation_fee, ratio)
from .tree import build_tree
from .work_gate import final_work, library_snapshot


def solve_fixed(weights_path, *, work, trace):
    if type(trace) is not dict or trace:
        raise ControlInputError("fresh empty trace required")
    try:
        begin(work, trace, VERSION)
        trace["library_before"] = library_snapshot(work)
        problem_id = admit(weights_path, work, trace)
        model, histories, lookup = build_tree(weights_path, work, trace)
        trace.update(probability_rows=[], action_records=[], selected={}, bounds={})
        for index in reversed(range(len(histories))):
            work.take("history_backup_entry", 256)
            history = histories[index]
            remaining = 2 - len(history)
            nominal, radius, phase = phase_row(trace["summaries"][index], index, work)
            phase_index = len(trace["probability_rows"])
            trace["probability_rows"].append(phase)
            results = []
            for action_id in legal_actions(history):
                work.take("action_record_entry", 256)
                row = dict(history_id=index, action_id=action_id, completed=False)
                trace["action_records"].append(row)
                if action_id.startswith("STOP_"):
                    children = ()
                    selected_children = ()
                    scores = ((0, -f.SCALE // 4) if action_id == "STOP_MINUS"
                              else (-f.SCALE, 0))
                    child_bounds = tuple((x, x) for x in scores)
                    fee, p, tau, row_index = Fraction(0), nominal, radius, phase_index
                    row["terminal_scores_units"] = scores
                else:
                    sensor, duration = observation(action_id)
                    children = tuple(lookup[history + ((sensor, duration, sign),)]
                                     for sign in (-1, 1))
                    child_bounds = tuple(trace["bounds"][child] for child in children)
                    selected_children = tuple(trace["selected"][child] for child in children)
                    fee = observation_fee(sensor, duration)
                    p, tau, probability = observation_row(
                        trace["summaries"][index], trace["summaries"][children[0]],
                        trace["summaries"][children[1]], index, action_id, work)
                    row_index = len(trace["probability_rows"])
                    trace["probability_rows"].append(probability)
                row.update(children=children, child_bounds_units=child_bounds,
                           selected_child_actions=selected_children, fee=ratio(fee),
                           probability_row=row_index)
                bounds = binary_backup(work, trace, row, child_bounds, p, tau, fee, remaining)
                results.append((action_id, bounds))
            selected = max(range(len(results)), key=lambda j: results[j][1][0])
            trace["selected"][index] = results[selected][0]
            trace["bounds"][index] = (results[selected][1][0],
                                     max(bounds[1] for _, bounds in results))
            work.check()
        work.take("candidate_document_reservation", OUTPUT_BYTES)
        if (len(trace["action_records"]) != 182 or len(trace["probability_rows"]) != 109
                or len(trace["selected"]) != 73):
            raise ArithmeticError("fixed complete-action count mismatch")
        if work.units - trace["entry_units_before"] != COMPLETE_RESERVATION:
            raise ArithmeticError("complete candidate reservation ledger changed")
        selected = tuple(trace["selected"][i] for i in range(73))
        bounds = tuple(trace["bounds"][i] for i in range(73))
        root = bounds[0]
        document = dict(
            schema=VERSION, status="PROVISIONAL_BEFORE_FINAL_DEADLINE",
            problem_id=problem_id, gamma_model_id=model.model_id,
            weights_sha256=trace["weights_read"]["expected_sha256"],
            objective_words=WORDS, histories=histories,
            source_versions=tuple({k: r[k] for k in ("module", "actual_sha256",
                "version_before", "version_after")} for r in trace["source_reads"]),
            weights_version=trace["weights_read"]["version_before"],
            model_weights_versions=(trace["model_weights_version_before"],
                                    trace["model_weights_version_after"]),
            binary_axis=(-1, 1), states=trace["states"],
            summaries=tuple(trace["summaries"][i] for i in range(73)),
            probability_rows=trace["probability_rows"], actions=trace["action_records"],
            selected=selected, bounds_units=bounds, root_gap_units=root[1] - root[0],
            calls=call_records(trace), actual_counts=dict(trace["actual_counts"]),
            internal_predict_zero_count_scope="72 implied on full successful observe sequence; not separately instrumented on failure",
            entry_units_before=trace["entry_units_before"],
            work_before=trace["work_before"], work_before_stage="after_input_work_gate_65536",
            work_after_reservations=work.snapshot(),
            library_before=trace["library_before"], library_after=library_snapshot(work),
            natural_calibration_error=None, physical_sensor_cost=None,
            objective_scope="new fixed finite problem; original unit h; physical ticks only in Gamma kernel")
        raw = (json.dumps(document, sort_keys=True, separators=(",", ":"),
                          ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")
        trace["document"] = raw
        if len(raw) > OUTPUT_BYTES:
            raise ValueError("candidate document byte capacity")
        result = HistoryControlResult(problem_id, raw, selected, root, root[1] - root[0],
                                      len(trace["states"]), len(trace["action_records"]))
        trace["provisional"] = result
        trace["document_sha256"] = hashlib.sha256(raw).hexdigest()
        final_work(work, trace["work_binding"])
        trace["work_after"] = work.snapshot()
        work.check()
        trace["returned"] = True
        return result
    except BaseException as primary:
        remember_failure(trace, work, primary)
        raise
