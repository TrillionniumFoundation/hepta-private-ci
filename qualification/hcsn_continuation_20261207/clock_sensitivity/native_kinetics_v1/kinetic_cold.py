"""Fresh-process full-state/head consumer; no fit, teacher, reset or adoption."""
import io
import json
import os
from pathlib import Path

import numpy as np

from kinetic_capsule import ColdReader
from kinetic_inputs import TRAIN, exact_file
from kinetic_state_values import records
from original_cut import PREFIX, source_module


def faults(state, reader, item, cut, root, pins, capture, costs, index):
    before = costs["state"]["kernel_attempts"]
    try:
        reader.restore(item["state_path"], item["state_receipt"], cut, root, pins, capture,
            costs["load"], costs["state"], costs["capsule"])
    except RuntimeError as error:
        if str(error) != "cold reader is one-shot, including failed attempts":
            raise
        costs["diagnostics"]["duplicate_restore_rejections"] += 1
    else:
        raise ArithmeticError("cold reader accepted a second restore")
    if item["seed"] != 930823 or item["arm"] != "sham":
        return
    wrong = dict(item["state_receipt"], coordinate_sha256="0" * 64)
    try:
        ColdReader().restore(item["state_path"], wrong, cut, root, pins, capture,
            costs["load"], costs["state"], costs["capsule"])
    except ValueError as error:
        if str(error) != "state/clock/coordinate qualification differs":
            raise
        costs["diagnostics"]["same_clock_coordinate_rejections"] += 1
    else:
        raise ArithmeticError("same-clock different coordinates accepted")
    case = index % 4
    if case == 0:
        state._meta["credit_axes"] = list(reversed(state._meta["credit_axes"]))
        expected = "kinetic coordinates, axis or clock record changed"
    elif case == 1:
        changed = state._a["params.input"].copy()
        changed.flat[0] = np.nextafter(changed.flat[0], np.inf)
        state._a["params.input"] = state._params["input"] = changed
        expected = "full static parameter/clock bytes changed"
    elif case == 2:
        if state._clock.arrays:
            name = sorted(state._clock.arrays)[0]
            state._clock.arrays[name] = state._clock.arrays[name].copy()
            expected = "clock no longer uses the stamped array"
        else:
            state._direction_zero = state._direction_zero.copy()
            expected = "conditional parameter direction was rebound"
    else:
        state._history = state._history.copy()
        state._history.flat[0] = np.nextafter(state._history.flat[0], np.inf)
        expected = "consumed input prefix changed"
    try:
        state.read(capture, costs["state"])
    except (ValueError, ArithmeticError) as error:
        if str(error) != expected:
            raise
        capture["negative_rejection"] = {"case": case, "error": str(error), "tick": state.tick}
        costs["diagnostics"]["static_state_rejections"] += 1
    else:
        raise ArithmeticError("mutated complete state/clock was accepted")
    if costs["state"]["kernel_attempts"] != before:
        raise ArithmeticError("negative checks performed a kernel step")


def run_cold(request, cut, evidence, root, pins, costs):
    if request["schema"] != "hepta.kinetic-complete-cold-research.v1" or request["authority"] != "UNANCHORED" or os.getpid() == request["parent_pid"]:
        raise ValueError("fresh process and exact research request required")
    parent = Path(request["parent_output"]).resolve(strict=True)
    if len(request["items"]) != 72:
        raise ValueError("fixed full 72-context cold roster")
    stream_module = source_module("kinetic_event_stream", Path(root) / PREFIX / "event_continuation/event_stream.py")
    streams = {}
    for seed_text, identity in request["events"].items():
        seed = int(seed_text)
        body = exact_file(identity["path"], identity["sha256"], costs["inputs"], identity["bytes"])
        streams[seed] = stream_module.EventStreamV1.from_bytes(body, identity["sha256"]).raw()
        costs["inputs"]["event_decodes"] += 1
    rows, negative_index = [], 0
    for number, item in enumerate(request["items"]):
        if not Path(item["state_path"]).resolve(strict=True).is_relative_to(parent) or not Path(item["head"]["path"]).resolve(strict=True).is_relative_to(parent):
            raise ValueError("cold member escaped the actual owned parent artifact")
        with evidence.stage(f"cold-{number:02d}", {"item": item, "fresh_pid": os.getpid()}) as (record, capture, path):
            reader = ColdReader()
            state = reader.restore(item["state_path"], item["state_receipt"], cut, root, pins, capture,
                costs["load"], costs["state"], costs["capsule"])
            if state.tick != item["from_tick"]:
                raise ValueError("exact restored integer start tick")
            body = exact_file(item["head"]["path"], item["head"]["sha256"], costs["inputs"], item["head"]["bytes"])
            head = {}
            with np.load(io.BytesIO(body), allow_pickle=False) as data:
                for name in data.files:
                    value = data[name]
                    capture["cold_head_return__" + name] = value
                    costs["inputs"]["decoded_arrays"] += 1
                    costs["inputs"]["decoded_bytes"] += value.nbytes
                    head[name] = value
            if records(head, costs["head"]) != item["head"]["arrays"] or set(head) != {"weights", "scale", "units", "original_output_scale"}:
                raise ValueError("full typed FP64 readout carrier differs")
            read = state.advance(streams[item["seed"]], item["to_tick"], capture, costs["state"])
            costs["head"]["predict_matmuls"] += 1
            read["complete_head_prediction"] = (read["full_feature"] / head["scale"]) @ head["weights"] * head["units"]
            capture.update({"cold_read__" + name: value for name, value in read.items()})
            metadata, arrays = state.snapshot(costs["state"])
            original = metadata.pop("original_documents")
            capture.update({"cold_original_document__" + name: raw for name, raw in original.items()})
            capture.update({"cold_final__" + name: value for name, value in arrays.items()})
            if (records(arrays, costs["state"]) != item["expected_complete_arrays"]
                    or records(read, costs["state"]) != item["expected_read"] or metadata != item["expected_state"]):
                raise ArithmeticError("fresh complete cold state/readout bytes differ from warm continuation")
            record.update(complete_array_count=len(arrays), readout_array_count=len(read), bit_identity=True,
                state_reset=False, fitting=False, authority="UNANCHORED")
            rows.append({"context": item["context"], "seed": item["seed"], "arm": item["arm"], "passed": True})
            faults(state, reader, item, cut, root, pins, capture, costs, negative_index)
            if item["seed"] == 930823 and item["arm"] == "sham":
                negative_index += 1
    return {"schema": "hepta.kinetic-cold-result.v1", "rows": rows, "pid": os.getpid(),
        "complete_count": len(rows), "costs": costs, "fits": 0, "teacher": 0, "future": 0,
        "native_integration": False, "authority": "UNANCHORED"}
