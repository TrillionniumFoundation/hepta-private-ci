"""Verify every ticket, predecessor, current snapshot and retained outbox."""
from dataclasses import asdict
import json

import torch
from durable_state_v1.budget_types import Binding
from durable_real_forward_v1.durable_bridge import decode
from joint_state_v1.joint_owner import CONTROL_ACTIONS
from real_adapters import canonical_digest
from state_codec import tree_digest

from .common import canonical, digest
from .contract import (need, sha_field, MEMBERS, KINDS, BATCHES, AXES, INITIAL, OPERATIONS,
                       RETAINED, QUOTES, INPUTS, VERSION)
from .model_words import tensor_words


def owner_json(text):
    need(type(text) is str and len(text.encode("utf-8")) <= 131072, "OWNER_JSON_BYTES")
    value = json.loads(text)
    need(canonical(value).decode("ascii") == text, "OWNER_CANONICAL_JSON")
    return value


def plan(closed):
    result = [(BATCHES[0], [("controller", "setup", (0, 0, 0, 0), "succeeded")])]
    for index, action in ((1, "initialize"), (2, "readout")):
        rows = [("controller", "dispatch", (0, 0, 0, 0), "succeeded")]
        rows += [(name, action, QUOTES[kind, action],
                  "stopped" if action == "readout" else "succeeded")
                 for name, kind in zip(MEMBERS, KINDS)]
        result.append((BATCHES[index], rows))
    if closed:
        result.append((BATCHES[3], [("controller", "close", (0, 0, 0, 0), "stopped")]))
    return result


def decode_snapshot(row, m):
    raw = row["payload"]
    need(digest(raw) == row["payload_digest"], "SNAPSHOT_PAYLOAD_SHA")
    def read():
        value = decode(raw)
        need(tree_digest(value) == row["state_digest"], "SNAPSHOT_STATE_SHA")
        return value
    return m.step("owner_decode", 2 * len(raw) + 4096, read)


def _events(view, run, closed):
    events = view["events"]
    need(len(events) == (38 if closed else 34)
         and all(row["run_id"] == run for row in events), "COMPLETE_OWNER_EVENT_COUNT")
    need(all(events[i]["sequence"] < events[i+1]["sequence"]
             for i in range(len(events)-1)), "OWNER_EVENT_ORDER")
    kinds = [e["kind"] for e in events]
    expected = ["create_joint_run"] + ["register_state"] * 5
    for _, rows in plan(closed):
        expected += ["admit"] * len(rows) + ["admit_batch"]
        expected += ["complete_state"] * len(rows) + ["complete_batch"]
    need(kinds == expected, "NO_UNDECLARED_OWNER_ACTION")
    parsed = [dict(e, payload=owner_json(e["payload"])) for e in events]
    first = parsed[0]
    need(first["process_id"] is None and first["payload"] == dict(
        limits=dict(zip(AXES, INITIAL)), maximum_retained_bytes=RETAINED,
        coordinator="controller"), "ORIGINAL_RUN_CREATION")
    starts = {}
    for e, name in zip(parsed[1:6], ("controller",) + MEMBERS):
        f = e["payload"]["frontier"]
        need(e["process_id"] == name and f["run_id"] == run
             and f["process_id"] == name and f["epoch"] == 0 and f["revision"] == 0,
             "COMPLETE_INITIAL_FRONTIERS")
        sha_field(f["state_digest"])
        starts[name] = f
    return parsed, starts


def _tickets(view, run, closed, starts, events):
    operations = {row["operation_id"]: row for row in view["operations"]}
    batches = {row["batch_id"]: row for row in view["joint_batches"]}
    wanted = {batch + ":" + name for batch, rows in plan(closed) for name, _, _, _ in rows}
    need(set(operations) == wanted and len(operations) == len(view["operations"])
         and set(batches) == {b for b, _ in plan(closed)}
         and len(batches) == len(view["joint_batches"]), "COMPLETE_TICKET_SET")
    previous = {k: dict(v) for k, v in starts.items()}
    position = 6
    for batch, rows in plan(closed):
        actual = []
        for offset, (name, action, cost, outcome) in enumerate(rows):
            key = batch + ":" + name
            row = operations[key]
            ticket = owner_json(row["ticket"])
            frontier = dict(previous[name], revision=previous[name]["revision"] + 1)
            expected = dict(frontier=frontier, operation_id=key, action=action,
                            cost=dict(zip(AXES, cost)))
            need(row["run_id"] == run and row["process_id"] == name
                 and ticket == expected and row["outcome"] == outcome,
                 "ADMITTED_ACTUAL_TICKET")
            admission = events[position + offset]
            need(admission["process_id"] == name and admission["payload"] == expected,
                 "TICKET_ADMISSION_EVENT")
            sha_field(row["result_digest"])
            result = dict(frontier, state_digest=row["result_digest"])
            completion = events[position + len(rows) + 1 + offset]
            payload = completion["payload"]
            need(completion["process_id"] == name
                 and payload["frontier"] == result and payload["operation_id"] == key
                 and payload["outcome"] == outcome, "TICKET_COMPLETION_EVENT")
            previous[name] = result
            actual.append(ticket)
        row = batches[batch]
        need(row["run_id"] == run and row["outcome"] == "committed"
             and owner_json(row["tickets"]) == actual, "COMPLETE_ATOMIC_BATCH")
        need(events[position + len(rows)]["payload"] == dict(
             batch_id=batch, operation_ids=[t["operation_id"] for t in actual]),
             "WHOLE_BATCH_ADMISSION")
        completed = events[position + 2 * len(rows) + 1]["payload"]
        need(completed["batch_id"] == batch
             and completed["frontiers"] == [previous[n] for n, _, _, _ in rows],
             "WHOLE_BATCH_COMPLETION")
        position += 2 * len(rows) + 2
    return operations, previous


def _model_payload(name, kind, value, binding):
    need(type(value) is dict and set(value) == {
        "schema", "kind", "adapter_digest", "phase", "action_index",
        "states", "logits", "pending", "history", "rng_state"}, "MODEL_PAYLOAD_FIELDS")
    identity = canonical_digest(dict(kind=kind, binding=binding, input_digest=INPUTS[kind],
        seed=2991, text_prompt_bytes=64, text_output_bytes=16, temperature="0.8",
        input_batch=1, dtype="float32", device="cpu"))
    need(value["schema"] == "hepta.real-forward-state.v1" and value["kind"] == kind
         and value["adapter_digest"] == identity and value["phase"] == "TERMINAL"
         and type(value["action_index"]) is int and value["action_index"] == 2
         and all(value[k] is None for k in ("logits", "pending", "rng_state"))
         and type(value["history"]) is list and len(value["history"]) == 1,
         "ACTUAL_COMPLETED_MODEL_PAYLOAD")
    states = value["states"]
    need(type(states) in (list, tuple) and len(states) == 2, "ACTUAL_HCSN_STATES")
    for pair in states:
        need(type(pair) in (list, tuple) and len(pair) == 2, "HCSN_STATE_PAIR")
        for tensor in pair:
            need(type(tensor) is torch.Tensor and tensor.dtype == torch.float32
                 and tensor.device.type == "cpu" and tuple(tensor.shape) == (1, 32)
                 and bool(torch.isfinite(tensor).all()), "HCSN_STATE_TENSOR")
    return tensor_words(value["history"][0], kind)


def validate_view(view, run, objective, bindings, closed, m, decoded_control=None):
    def validate():
        need(type(bindings) is dict and set(bindings) == set(("controller",) + MEMBERS),
             "ALL_FIVE_BINDINGS")
        for row in bindings.values():
            Binding(**row)
            need(row["objective_digest"] == objective, "COMMON_OBJECTIVE")
        r = view["run"]
        need(r["run_id"] == run and r["objective"] == objective
             and owner_json(r["initial"]) == dict(zip(AXES, INITIAL))
             and owner_json(r["remaining"]) == dict(zip(AXES, (0, 0, 0, 0)))
             and r["maximum_operations"] == OPERATIONS
             and r["used_operations"] == (12 if closed else 11), "ACTUAL_RUN_BUDGET")
        need(view["joint"] == dict(run_id=run, coordinator="controller"),
             "ACTUAL_COORDINATOR")
        events, starts = _events(view, run, closed)
        operations, last = _tickets(view, run, closed, starts, events)
        processes = {p["process_id"]: p for p in view["processes"]}
        snapshots = {p["process_id"]: p for p in view["snapshots"]}
        need(set(processes) == set(bindings) == set(snapshots)
             and len(processes) == len(view["processes"])
             and len(snapshots) == len(view["snapshots"]), "COMPLETE_CURRENT_MEMBERS")
        completed_events = {e["payload"]["operation_id"]: e["payload"]
                            for e in events if e["kind"] == "complete_state"}
        decoded = {}
        for name in ("controller",) + MEMBERS:
            p, s = processes[name], snapshots[name]
            status = "active" if name == "controller" and not closed else "stopped"
            allowed = CONTROL_ACTIONS if name == "controller" else ("initialize", "readout", "stop")
            need(p["run_id"] == run and s["run_id"] == run
                 and owner_json(p["binding"]) == bindings[name]
                 and owner_json(p["actions"]) == sorted(allowed)
                 and p["epoch"] == 0 and p["revision"] == last[name]["revision"]
                 and p["state_digest"] == last[name]["state_digest"]
                 and p["status"] == status and p["pending_operation"] is None
                 and s["revision"] == p["revision"]
                 and s["state_digest"] == p["state_digest"], "CURRENT_DURABLE_BINDING")
            final_op = next(k for k, row in operations.items()
                            if row["process_id"] == name
                            and owner_json(row["ticket"])["frontier"]["revision"] == p["revision"])
            event = completed_events[final_op]
            need(event["payload_bytes"] == len(s["payload"])
                 and event["payload_digest"] == s["payload_digest"],
                 "LATEST_SNAPSHOT_COMPLETION_RECEIPT")
            decoded[name] = (decoded_control if name == "controller" and decoded_control is not None
                             else decode_snapshot(s, m))
        control = decoded["controller"]
        need(control["schema"] == "hepta.joint-controller-state.v1"
             and control["bank_schema"] == VERSION and control["objective_digest"] == objective
             and control["phase"] == ("TERMINAL" if closed else "READY")
             and control["bank_stage"] == ("CLOSE_PAYLOAD" if closed else "READOUT")
             and control["member_states"] == {n: last[n]["state_digest"] for n in MEMBERS},
             "COMMITTED_BANK_CONTROLLER")
        outputs = {row["operation_id"]: row for row in view["outbox"]}
        need(set(outputs) == set(operations) and len(outputs) == len(view["outbox"]),
             "ALL_UNACKNOWLEDGED_OUTBOXES")
        words = {}
        for key, row in outputs.items():
            need(row["run_id"] == run and row["process_id"] == operations[key]["process_id"]
                 and type(row["acknowledged"]) is int and row["acknowledged"] == 0
                 and digest(row["emission"]) == row["emission_digest"], "OUTBOX_IDENTITY")
            event = completed_events[key]
            need(event["emission_bytes"] == len(row["emission"])
                 and event["emission_digest"] == row["emission_digest"],
                 "OUTBOX_COMPLETION_RECEIPT")
            name = row["process_id"]
            nonempty = key == BATCHES[2] + ":" + name and name in MEMBERS
            need(bool(row["emission"]) == nonempty, "ONLY_READOUT_OUTPUT")
            if nonempty:
                kind = KINDS[MEMBERS.index(name)]
                history = _model_payload(name, kind, decoded[name], bindings[name])
                def read(row=row, kind=kind):
                    return tensor_words(decode(row["emission"]), kind)
                words[name] = m.step("owner_decode", 2 * len(row["emission"]) + 4096, read)
                need(words[name] == history, "OUTBOX_EQUALS_COMMITTED_HISTORY")
        retained = sum(len(s["payload"]) for s in snapshots.values())
        emitted = sum(len(s["emission"]) for s in outputs.values())
        need(view["retention"] == dict(run_id=run, maximum_bytes=RETAINED,
             retained_bytes=retained + emitted), "ACTUAL_RETENTION_LEDGER")
        return dict(view=view, control=control, decoded=decoded, words=words,
            bindings=bindings, initial_frontiers=starts, frontiers=last,
            events=events, snapshot_bytes=retained, output_bytes=emitted)
    return m.step("owner_rows", 262144, validate)
