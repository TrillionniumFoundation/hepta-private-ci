"""Reconcile the abstract phase state with one actual shared owner and tensors."""
from dataclasses import asdict
import json

import torch

from contract import (AXES, HORIZON, KINDS, MAXIMUM_OWNER_OPERATIONS, MAX_PROGRESS,
    NEXT_COST, digest, legal_actions, limits, next_action, objective, owner_remaining, phase, remaining)
from state_codec import tree_digest


def purity_mark(store, inputs, processes, meter):
    return dict(global_rng=tree_digest(torch.get_rng_state()), input_digest=tree_digest(inputs),
        model_parameters=store.parameter_digests(),
        process_states={kind:tree_digest(process.payload) for kind,process in processes.items()},
        neural_counters=json.loads(json.dumps(meter.rows)))


def require_pure(before, store, inputs, processes, meter):
    after = purity_mark(store, inputs, processes, meter)
    if before != after:
        raise ValueError("metadata planning changed a model, raw input, actual state, RNG or neural counter")
    return digest(after)


def observe(owner, run_id, processes, controller_frontier, controller_binding,
            slot, progress, mac_budget, controller_pending=False, extra_operations=0):
    """One consistent SQLite view; no action is executed while discovering legality."""
    expected_objective = digest(objective(mac_budget))
    snapshot = owner.inspect(run_id)
    run = snapshot["run"]
    if (run["objective"] != expected_objective or run["initial"] != dict(zip(AXES, limits(mac_budget)))
            or run["maximum_operations"] != MAXIMUM_OWNER_OPERATIONS
            or run["remaining"] != dict(zip(AXES, remaining(mac_budget, progress)))
            or run["used_operations"] != MAXIMUM_OWNER_OPERATIONS-owner_remaining(slot,progress)+extra_operations):
        raise ValueError("actual shared balance, objective or operation quota differs from quotient")
    rows = {row["process_id"]:row for row in snapshot["processes"]}
    if set(rows) != {*KINDS, "controller"}:
        raise ValueError("unexpected shared-owner process set")
    for index, kind in enumerate(KINDS):
        process, row = processes[kind], rows[kind]
        process.adapter.validate(process.payload)
        if (process.failed or process.payload["action_index"] != progress[index]
                or process.payload["phase"] != phase(kind,progress[index])
                or tree_digest(process.payload) != process.frontier.state_digest
                or row["binding"] != asdict(process.binding)
                or process.binding.objective_digest != expected_objective):
            raise ValueError("actual model state or immutable binding differs from phase quotient")
        actual = {key:row[key] for key in asdict(process.frontier)}
        if actual != asdict(process.frontier):
            raise ValueError("local model frontier is stale")
        expected_status = "stopped" if progress[index] == MAX_PROGRESS[index] else "active"
        if row["status"] != expected_status or row["pending_operation"] is not None:
            raise ValueError("model frontier is pending, failed or externally changed")
        action = next_action(kind,progress[index])
        if action is not None:
            local = action.split(".")[1]
            if local not in process.adapter.legal_actions(process.payload):
                raise ValueError("abstract action is unavailable in the real phase")
            if process.adapter.quote(local,process.payload) != dict(zip(AXES,NEXT_COST[action])):
                raise ValueError("actual model quote differs from the frozen price map")
    controller = rows["controller"]
    actual = {key:controller[key] for key in asdict(controller_frontier)}
    status = "pending" if controller_pending else "active"
    if (actual != asdict(controller_frontier) or controller["binding"] != asdict(controller_binding)
            or controller["status"] != status
            or (controller["pending_operation"] is not None) != controller_pending):
        raise ValueError("controller frontier is stale or does not own this decision")
    legal = legal_actions(slot,progress,mac_budget)
    projection = dict(run=run, processes=[{key:row[key] for key in
        ("process_id","epoch","revision","state_digest","status","pending_operation","binding")}
        for row in snapshot["processes"]])
    return dict(signature=digest(projection), legal_actions=[action for action,_ in legal],
        remaining=run["remaining"], owner_operations_remaining=MAXIMUM_OWNER_OPERATIONS-run["used_operations"],
        state_digest_by_process={kind:process.frontier.state_digest for kind,process in processes.items()})


def physical_step(process, action, raw_input, operation_id):
    committed = process.step(action, raw_input, operation_id)
    if action == "readout":
        emitted = committed.emission
        if not isinstance(emitted,torch.Tensor):
            raise ValueError("readout did not return a committed actual tensor")
        retained = process.payload["history"][-1]
        if process.adapter.kind == "text":
            correct = emitted.dtype == torch.uint8 and int(emitted.item()) == retained
        else:
            correct = torch.equal(emitted,retained)
            if emitted.untyped_storage().data_ptr() == retained.untyped_storage().data_ptr():
                raise ValueError("committed emission aliases retained state")
        if not correct or emitted.numel()*emitted.element_size() != committed.record["observed_cost"]["output_bytes"]:
            raise ValueError("real emission and physical output-byte accounting differ")
    elif committed.emission is not None:
        raise ValueError("non-readout returned an undeclared emission")
    return committed
