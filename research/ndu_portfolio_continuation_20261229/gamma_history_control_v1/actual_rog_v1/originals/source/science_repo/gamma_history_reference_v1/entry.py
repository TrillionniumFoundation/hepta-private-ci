"""One independent exact-probability/P512 reference, after candidate sealing."""
import hashlib
import json
from fractions import Fraction
from .guard import ReferenceMeter, final_work, library_snapshot
from .grid import SCALE, Interval512
from .inverse import Implicit
from .probability import exact_states
from .problem import (ACTIONS, PROFILE_WORDS, load_emissions, parameters,
                      all_histories, legal, action, fee, ratio)

OUTPUT_LIMIT = 4 * 1024 * 1024
RECORD_RESERVATION = 8388608


def backup(engine, positive, children, tariff, remaining, row):
    meter, a = engine.meter, engine.a
    with meter.block("backup_outer", 4096):
        meter.tick("backup_entry", 32)
        lower = engine.phi(tuple(pair[0] for pair in children), positive)
        upper = engine.phi(tuple(pair[1] for pair in children), positive)
        cost = a.exact(tariff)
        rhs = Interval512(lower.lo - cost.hi, upper.hi - cost.lo)
        row.update(probability_positive=ratio(positive), fee=ratio(tariff),
                   child_bounds_units=children, raw_rhs_units=(rhs.lo, rhs.hi))
        inverse = engine.inverse(rhs, row)
        result = a.intersect(inverse, -(32 + remaining) * (SCALE // 32), 0)
        row.update(bounds_units=(result.lo, result.hi), local_returned=True)
    row["completed"] = True
    return result.lo, result.hi


def evaluate_reference(weights_raw, selected, *, work, trace):
    if type(trace) is not dict or trace:
        raise TypeError("fresh reference trace required")
    meter = None
    try:
        meter = ReferenceMeter(work, trace)
        work.take("reference.record_reservation", RECORD_RESERVATION)
        trace["library_before"] = library_snapshot(work)
        with meter.block("admission_and_control", 1048576):
            histories = all_histories()
            if (type(selected) is not tuple or len(selected) != 73
                    or any(type(x) is not str or x not in legal(h)
                           for x, h in zip(selected, histories))):
                raise ValueError("73 legal sealed pure action IDs required")
            emissions = load_emissions(weights_raw, meter)
            _, states, phase_positive, evidence = exact_states(emissions, meter)
            index_of = {h: i for i, h in enumerate(histories)}
            engine = Implicit(meter, parameters())
            trace.update(optimal_actions=[], policy_observation_actions=[],
                         optimal_values={}, selected_policy_values={})
            for index in reversed(range(73)):
                meter.tick("history_control", 64)
                history = histories[index]
                remaining = 2 - len(history)
                optimal_rows, policy_rows = {}, {}
                for action_id in legal(history):
                    row = dict(history_id=index, action_id=action_id, completed=False)
                    trace["optimal_actions"].append(row)
                    if action_id.startswith("STOP_"):
                        scores = ((0, -SCALE // 4) if action_id == "STOP_MINUS"
                                  else (-SCALE, 0))
                        children = tuple((value, value) for value in scores)
                        positive = phase_positive[index]
                        child_ids = ()
                    else:
                        sensor, duration = action(action_id)
                        child_ids = tuple(index_of[history + ((sensor, duration, y),)]
                                          for y in (-1, 1))
                        if evidence[child_ids[0]] + evidence[child_ids[1]] != evidence[index]:
                            raise ArithmeticError("full conditional binary evidence sum")
                        positive = evidence[child_ids[1]] / evidence[index]
                        children = tuple(trace["optimal_values"][j] for j in child_ids)
                    row["children"] = child_ids
                    optimal_rows[action_id] = backup(engine, positive, children,
                                                       fee(action_id), remaining, row)
                    if not child_ids:
                        policy_rows[action_id] = optimal_rows[action_id]
                    else:
                        policy_row = dict(history_id=index, action_id=action_id,
                                          children=child_ids, completed=False)
                        trace["policy_observation_actions"].append(policy_row)
                        policy_children = tuple(trace["selected_policy_values"][j]
                                                for j in child_ids)
                        policy_rows[action_id] = backup(engine, positive, policy_children,
                                                        fee(action_id), remaining, policy_row)
                trace["optimal_values"][index] = (max(x[0] for x in optimal_rows.values()),
                                                   max(x[1] for x in optimal_rows.values()))
                trace["selected_policy_values"][index] = policy_rows[selected[index]]
            if (len(states) != 91 or len(trace["optimal_actions"]) != 182
                    or len(trace["policy_observation_actions"]) != 36
                    or trace["completed_blocks"].get("count_term") != 105004
                    or trace["completed_blocks"].get("backup_outer") != 218
                    or trace.get("h_calls", 0) > 55808):
                raise ArithmeticError("independent finite reference call ledger")
            expected_units = 13690240 + 1536 * trace.get("h_calls", 0)
            if work.units - trace["entry_units_before"] != expected_units:
                raise ArithmeticError("complete independent reference reservation ledger changed")
            final_work(work, meter.binding)
            if library_snapshot(work) != trace["library_before"]:
                raise ArithmeticError("reference must not call or reset original P256 kernels")
            document = dict(
                schema="gamma-history-reference-v1",
                status="PROVISIONAL_BEFORE_FINAL_DEADLINE",
                source_numeric_inputs="original weights and literal fixed problem only",
                selected_input_scope="73 untrusted legal pure action IDs, not candidate numeric values",
                objective_words=PROFILE_WORDS, binary_axis=(-1, 1), histories=histories,
                selected=selected, states=tuple(states[name] for name in sorted(states)),
                optimal_actions=trace["optimal_actions"],
                policy_observation_actions=trace["policy_observation_actions"],
                optimal_bounds=tuple(trace["optimal_values"][i] for i in range(73)),
                selected_policy_bounds=tuple(trace["selected_policy_values"][i] for i in range(73)),
                entry_units_before=trace["entry_units_before"],
                work_before=trace["work_before"], work_after_reservations=work.snapshot(),
                original_library_before=trace["library_before"],
                original_library_after=library_snapshot(work),
                local_units_by_kind=trace["local_units_by_kind"],
                completed_blocks=dict(trace["completed_blocks"]),
                h_calls=trace.get("h_calls", 0),
                root_endpoint_calls=trace.get("root_endpoint_calls", 0),
                output_stage="all numeric values complete; enclosing control block final check pending")
            raw = (json.dumps(document, sort_keys=True, separators=(",", ":"),
                              ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")
            trace["document"] = raw
            if len(raw) > OUTPUT_LIMIT:
                raise ValueError("independent reference output capacity")
            trace["document_sha256"] = hashlib.sha256(raw).hexdigest()
        trace["work_after"] = work.snapshot()
        final_work(work, meter.binding)
        work.check()
        trace["returned"] = True
        return raw
    except BaseException as primary:
        if meter is not None:
            meter.failed(primary)
        else:
            try:
                trace["primary"], trace["primary_traceback"] = primary, primary.__traceback__
            except BaseException:
                pass
        raise
