"""Compare retained bytes and fixed interface cases, without numerical oracles."""
from copy import deepcopy
from hashlib import sha256
import json
import struct

from scripts.hepta_cells.hia_moment_h0_consumer import ConsumerRejected
from scripts.hepta_cells.hia_moment_horizon_consumer import decode_observation
from service_workflow import require, save, workload_case


def verify_measurements(measured, frames):
    require(measured["planned_cases"] == len(frames)
            and len(measured["observations"]) == len(frames), "evaluation case count changed")
    native_calls = 0
    for label in ("baseline", "candidate"):
        run = measured["native_runs"][label]["normal"]
        require(run["status"] == "returned" and run["termination_confirmed"] is True,
                "evaluation native termination not confirmed")
        report = run["report"]
        require(report["complete"] is True and report["completed_cases"] == len(frames)
                and report["measured_calls"] == len(frames)
                and report["warmup"] == 0 and report["repetitions"] == 1,
                "evaluation native report differs from fixed plan")
        native_calls += report["measured_calls"]
    vm_cases = 0
    for index, (row, frame) in enumerate(zip(measured["observations"], frames, strict=True)):
        case = workload_case(frame)
        require(row["index"] == index and row["function"] == "f0"
                and row["arguments"] == case["arguments"], "representative order/input changed")
        for label in ("baseline_vm", "candidate_vm", "baseline_native", "candidate_native"):
            observed = row[label]
            require({key: observed[key] for key in ("status", "values", "buffers")} == case["expected"],
                    "evaluation differs from retained, previously qualified full-buffer result")
            if label.endswith("native"):
                require(observed["mismatch"] is False, "native mismatch flagged")
            else:
                vm_cases += 1
    return {"evaluation_native_calls": native_calls, "evaluation_vm_cases": vm_cases}


def check_observation(observation, frame, state, *, current=True):
    expected = (bytes.fromhex(frame["source_hex"]), bytes.fromhex(frame["expected_output_hex"]), b"")
    require(observation.buffers == expected
            and observation.core_status == int(frame["expected_packed_code_decimal"]),
            "lease result differs from prior complete numerical result")
    require((observation.action is None) == (not current or frame["kind"] != "legal" or observation.mass == 0),
            "rejection or zero mass produced an executable action")
    require(state["termination_confirmed"] is True and state["release_confirmed"] is True
            and state["buffers_hex"] == [data.hex() for data in expected],
            "complete buffers or confirmed release missing")


def response_faults(positive, zero, frames, output):
    """Mutate diagnostic copies only; no service, artifact creation or new execution."""
    rows = []
    labels = ("unconfirmed_termination", "packed_abi_rejection", "unstripped_packed_status",
              "generation_changed", "missing_output_artifact", "output_digest_changed",
              "output_h_changed", "output_qrg_changed", "denominator_changed",
              "zero_mass_positive_value", "action_tie_changed", "output_extent_changed")
    for index, label in enumerate(labels):
        original = zero if index == 9 else positive
        evidence = json.loads(original.public_evidence_json)
        response = deepcopy(evidence["response"])
        buffers = list(original.buffers)
        if index == 0:
            response["termination_confirmed"] = False
        elif index == 1:
            response.update(status="abi_rejected", abi_status=1)
        elif index == 2:
            response["values"] = [(1 << 32) | 96]
        elif index == 3:
            response["generation"] = "999"
        elif index == 4:
            del response["buffers"][1]["artifact"]
        elif index == 5:
            response["buffers"][1]["sha256"] = "0" * 64
        elif index == 11:
            response["buffers"][1]["byte_length"] = 95
        else:
            words = list(struct.unpack("<12Q", buffers[1]))
            if index == 6:
                words[8] = (words[8] + 1) % 3
            elif index == 7:
                words[9] = 4 if words[9] != 4 else 1
            elif index == 8:
                words[5] += 1
            elif index == 9:
                words[7], words[2] = 1, 1
            else:
                words[1] = (words[1] + 1) % 3
            buffers[1] = struct.pack("<12Q", *words)
            digest = sha256(buffers[1]).hexdigest()
            response["buffers"][1]["sha256"] = digest
            response["buffers"][1]["artifact"]["sha256"] = digest
        source = bytes.fromhex(frames["zero_h2" if index == 9 else "h1_action0"]["source_hex"])
        try:
            decode_observation(source, response, evidence["lease"], tuple(buffers))
        except ConsumerRejected as error:
            rows.append({"label": label, "message": str(error), "native_calls": 0,
                         "diagnostic_copy_not_issued_artifact": True, "response_copy": response,
                         "buffers_hex": [data.hex() for data in buffers]})
        else:
            raise ValueError(label + " diagnostic unexpectedly accepted")
    require(len(rows) == 12, "diagnostic roster changed")
    save(output / "RESPONSE_FAULTS.json", rows)
    return rows
