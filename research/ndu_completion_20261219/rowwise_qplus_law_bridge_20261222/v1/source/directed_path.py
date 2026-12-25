"""Thirty fixed directed paths; cells depend only on the current returned q+ table."""
import time
import traceback
import torch
from forward_ledger import Ledger, need, finite, word_hex
from row_ops import draft_row, choose_token, actor_row, advance_row, terminal, decision_record
from positive_midpoint import compile_positive_midpoint, select_cell
from exact_law import reference_node

Q = 1 << 52
WITNESSES = {"STOP": (("p0", 0), ("actor0", 0)),
             "T": (("p0", 0), ("actor0", 1), ("pt", 1), ("actorT", 0)),
             "TI": (("p0", 0), ("actor0", 1), ("pt", 1), ("actorT", 2)),
             "I": (("p0", 0), ("actor0", 2), ("actorI", 0)),
             "IT": (("p0", 0), ("actor0", 2), ("actorI", 1), ("pit", 1))}


def compile_node(probability, name, records):
    finite(probability, name)
    need(probability.numel() in (3, 10), "node_width")
    values = tuple(float(v) for v in probability.reshape(-1))
    row = dict(name=name, probability_f64_le_hex=word_hex(probability), probability=values, returned=False)
    records.append(row)
    w, c = time.perf_counter_ns(), time.process_time_ns()
    try:
        table = compile_positive_midpoint(values, Q)
        row["compiled"] = table
        reference = reference_node(values)
        need(tuple(table["counts"]) == reference.counts
             and all(reference.p[i] * table["total_weight"] == v for i, v in enumerate(table["weights"])),
             "independent_node_exactness")
        row["returned"] = True
        return reference, table
    except BaseException as error:
        row.update(error_type=type(error).__name__, error=str(error))
        raise
    finally:
        row.update(wall_ns=time.perf_counter_ns() - w, cpu_ns=time.process_time_ns() - c)


class Directed:
    def __init__(self, route, record):
        need(route in WITNESSES, "fixed_witness_route")
        self.expected, self.records = WITNESSES[route], record.setdefault("nodes", [])

    def draw(self, probability, name):
        index = len(self.records)
        need(index < len(self.expected) and self.expected[index][0] == name, "directed_node_order")
        _, table = compile_node(probability, name, self.records)
        chosen = self.expected[index][1]
        need(table["counts"][chosen] > 0, "directed_positive_support")
        cell = 0 if chosen == 0 else table["boundaries"][chosen - 1]
        selected = select_cell(table, cell)
        need(selected == chosen, "directed_cell")
        self.records[-1].update(cell=cell, selected=selected, random_draw=False)
        return selected


def attempt(model, x, spec, checkpoint, record):
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    record.update(spec=dict(spec), complete=False, decisions=[], sampling="directed", random_draws=0)
    ledger, primary, output = None, None, None
    try:
        need(spec["route"] in WITNESSES and spec["input_index"] == 0, "directed_plan")
        ledger = Ledger(model, checkpoint, 14496, spec)
        sampler = Directed(spec["route"], record)
        ledger.install()
        with torch.inference_mode():
            state = draft_row(model, x, ledger)
            state = choose_token(state, sampler.draw(state.probability, "p0"))
            while not all(state.used):
                decision = actor_row(model, state, ledger)
                entry = decision_record(decision)
                record["decisions"].append(entry)
                action = sampler.draw(decision.probability, entry["state"])
                entry["action"] = action
                if action == 0:
                    state = decision.after
                    break
                state = advance_row(model, decision, action, ledger)
                if action == 1:
                    state = choose_token(state, sampler.draw(state.probability, "pit" if state.used[1] else "pt"))
            payload, output = terminal(state)
            need(payload["route"] == spec["route"] and len(record["nodes"]) == len(sampler.expected)
                 and ledger.returned_macs == payload["macs"], "complete_directed_path")
            record["terminal"] = payload
    except BaseException as error:
        primary = error
        record["failure"] = dict(type=type(error).__name__, message=str(error), traceback=traceback.format_exc())
    finally:
        if ledger is not None:
            try:
                ledger.restore()
            except BaseException as error:
                record["restore_failure"] = dict(type=type(error).__name__, message=str(error))
                if primary is None:
                    primary = error
            record["dense"] = ledger.report()
        record.update(wall_ns=time.perf_counter_ns() - wall, cpu_ns=time.process_time_ns() - cpu,
                      complete=primary is None and output is not None and ledger is not None
                      and ledger.restore_observed is True)
    if primary is not None:
        raise primary
    need(record["complete"], "directed_complete")
    return output

