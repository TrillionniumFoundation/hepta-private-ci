"""Original exact components and owner steps, with explicit native MEM binding."""

from pathlib import Path
import math

import numpy as np

from hepta_cells.component_types import digest
from hepta_pred1.models import softmax
from owner_data import BUDGET, GROUP, TOTAL, components, part
from models import load_models
from native_provider import make_target, require
from evaluation import compare_control, compare_head


def current(config, run, kernel):
    root = Path(config["predecessor"])
    cells = components(root / "inputs/artifacts", root, run=run)
    source = load_models(root / "producer-mem", run)["mem_candidate"]
    cells["mem"] = make_target(source, kernel, saved_bundle=config["target_bundle"])
    cells["pred"] = load_models(root / "producer-pred", run)["pred_candidate"]
    return cells, source


def episode(owner, config, data, index, kernel):
    run = "native-forward:" + str(index)
    snapshot = config["accepted_snapshot"]
    cells, source = current(config, run, kernel)
    for name in ("mem", "pred"):
        partition = part(name, run)
        if not owner.db.execute("SELECT 1 FROM cells WHERE partition=?", (partition.digest,)).fetchone():
            owner.create(partition, cells[name], budget=BUDGET, total_work_units=TOTAL)

    def consume(label, steps, **kwargs):
        return owner.consume(GROUP, run + ":" + label, snapshot, steps, **kwargs)

    perceived = consume("perception", [(part("perc"), cells["perc"], run + ":perceive", {"inputs": [data["cue"][index].tolist()]})])
    cue = perceived["step_receipts"][0]["output"]["logits"][0]
    steps = [(part("mem", run), cells["mem"], "goal:read", {"inputs": [cue]})]
    steps.extend((part("pred", run), cells["pred"], "observe:" + str(cursor),
        {"operation": "observe", "observation": event.tolist(), "cursor": cursor}) for cursor, event in enumerate(data["history"][index]))
    steps.extend((part("pred", run), cells["pred"], "predict:" + str(action),
        {"operation": "predict", "action": [float(action)]}) for action in (-1, 1))
    modeled = consume("models", steps)
    mem_receipt = modeled["step_receipts"][0]
    actual = mem_receipt["output"]
    native_row = actual["measurement"]["native_rows"][0]
    before_reference = kernel.calls
    host_goal, native_goal, head = compare_head(cue, source, actual["logits"][0], native_row)
    outcomes = softmax(np.asarray([row["output"]["logits"] for row in modeled["step_receipts"][-2:]]))
    controlled = consume("control", [(part("ctrl"), cells["ctrl"], run + ":score:" + str(action),
        {"left": native_goal.tolist(), "right": outcomes[position].tolist()}) for position, action in enumerate((-1, 1))])
    values = [row["output"]["value"] for row in controlled["step_receipts"]]
    control = compare_control(host_goal, native_goal, outcomes, values, head)
    require(kernel.calls == before_reference, "consumer reference executed native inference")
    action = (-1, 1)[values[1] > values[0]]
    verified = consume("verify", [(part("verify"), cells["verify"], run + ":verify",
        {"action": action, "consumer": controlled["consumer_id"], "snapshot": digest(snapshot)})])
    require(verified["step_receipts"][0]["output"]["passed"] is True, "original VERIFY refused native-driven action")
    evidence = {"native_mem_receipt_digest": digest(mem_receipt), "head": head, "control": control,
                "no_parameter_or_eligibility_update": True, "oracle_native_calls": 0}

    def finalized(conn, accepted, request_digest, receipts):
        require(accepted == snapshot and receipts[0]["output"]["value"] == action, "native action finalization differs")
        return evidence

    acted = consume("action", [(part("act"), cells["act"], run + ":emit", {"left": [action], "right": [1]})],
        finalizer=finalized, finalizer_digest=digest(evidence))
    return {"episode": index, "action": action, "correct_descriptive": bool(action == data["optimal_action"][index]),
            "comparison": evidence, "native_mem_identity": mem_receipt["identity_digest"],
            "consumers": {label: digest(receipt) for label, receipt in (
                ("perception", perceived), ("models", modeled), ("control", controlled), ("verify", verified), ("action", acted))},
            "external_effects": 0}
