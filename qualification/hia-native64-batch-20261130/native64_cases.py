"""Strict source/ABI adapters for the fixed native64 execution protocol."""
import copy
import hashlib
import json
import struct
import time

import compile_native64 as scalar
from compile_bytebatch import K, EXTENT

BUFFER_PROFILE = "hepta.hia.agent.borrowed-byte-snapshots.v1"
EXPORTS = (("evaluate_batch", EXTENT),)
SIGNATURES = {"evaluate_batch": {"params": ["readbuf", "readbuf", "readbuf", "mutbuf", "usize"],
                               "returns": ["u32"], "abi": BUFFER_PROFILE,
                               "max_buffer_bytes": EXTENT}}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def packed(values):
    return struct.pack("<" + "q" * len(values), *values)


def serialized(value):
    if isinstance(value, bytes):
        return {"bytes_hex": value.hex()}
    if isinstance(value, dict):
        return {key: serialized(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [serialized(item) for item in value]
    return value


def buffer_case(weights, bias, features, count, outputs=None):
    arguments = [{"bytes_hex": packed(v).hex()} for v in (weights, bias, features)]
    arguments += [{"byte_length": count * K * 8, "fill_byte": 0}, count]
    result = {"function": "evaluate_batch", "arguments": arguments}
    if outputs is not None:
        arrays = [packed(weights), packed(bias), packed(features), packed(outputs)]
        result["expected"] = {"status": "returned", "values": [0],
            "buffers": [{"argument": i, "kind": "mutbuf" if i == 3 else "readbuf",
                         "byte_length": len(raw), "sha256": sha(raw)}
                        for i, raw in enumerate(arrays)]}
    return result


def checked_native(run_native_batch, artifact, signatures, cases, *, repetitions,
                   warmup, record, buffer=False):
    started = time.perf_counter_ns()
    result = run_native_batch(artifact, signatures, cases, warmup=warmup,
        repetitions=repetitions, timeout_ms=3000, memory_bytes=268435456,
        foreign_buffer_exports=EXPORTS if buffer else (), capture_buffers=buffer)
    result["outer_invocation_wall_ns"] = str(time.perf_counter_ns() - started)
    record(serialized(result))
    checked_at = time.perf_counter_ns()
    if result["status"] != "returned" or result["termination_confirmed"] is not True:
        raise RuntimeError("native invocation refused: " + json.dumps(serialized(result)))
    report = result["report"]
    if (len(report["observations"]) != len(cases) or report["measured_calls"] != len(cases) * repetitions
            or report["repetitions"] != repetitions or report["warmup"] != warmup):
        raise ValueError("native cardinality")
    for case, observation in zip(cases, report["observations"]):
        if observation["mismatch"] or observation["status"] != "returned":
            raise ValueError("native mismatch")
        for key, expected in case["expected"].items():
            if observation.get(key) != expected:
                raise ValueError("native observation identity")
    if buffer:
        captured = result["captured_buffers"]
        if [row["argument"] for row in captured] != [0, 1, 2, 3]:
            raise ValueError("captured buffer cardinality")
        for i, row in enumerate(captured):
            expected = cases[0]["expected"]["buffers"][i]
            if len(row["data"]) != expected["byte_length"] or sha(row["data"]) != expected["sha256"]:
                raise ValueError("owned captured bytes")
            if i < 3 and row["data"] != bytes.fromhex(cases[0]["arguments"][i]["bytes_hex"]):
                raise ValueError("read-only input mutated")
    result["checked_after_readback_ns"] = str(time.perf_counter_ns() - checked_at)
    return result


def binding_refusals(head, layout, program, binding, features, request):
    original = request(head, binding, features, scalar)
    cases = []
    for name in ["wrong_head_digest", "wrong_encoder", "wrong_generation", "wrong_layout"]:
        changed_binding, changed_input = copy.deepcopy(binding), copy.deepcopy(original)
        if name == "wrong_head_digest":
            changed_binding["head_digest"] = "f" * 64
        elif name == "wrong_encoder":
            changed_input["encoder_digest"] = "e" * 64
        elif name == "wrong_generation":
            changed_input["generation"] += 1
        else:
            changed_input["layout_sha256"] = "0" * 64
        try:
            scalar.bound_arguments(head, layout, program, changed_binding, changed_input)
        except ValueError as error:
            cases.append({"case": name, "status": "refused", "error": str(error),
                          "native_execution": False})
        else:
            raise ValueError("binding accepted " + name)
    return cases


def negative_cases(head, features):
    weights, bias = head["weights_q24"], head["bias_q24"]
    bad_feature = features.copy(); bad_feature[0] = scalar.M + 1
    bad_weight = weights.copy(); bad_weight[0] = scalar.M + 1
    bad_bias = bias.copy(); bad_bias[-1] = -1
    cases = [
        ("scalar_feature_above_bound", {"function": "row_0", "arguments": bad_feature}, False),
        ("buffer_feature_above_bound", buffer_case(weights, bias, bad_feature, 1), True),
        ("buffer_weight_above_bound", buffer_case(bad_weight, bias, features, 1), True),
        ("buffer_negative_uncertainty", buffer_case(weights, bad_bias, features, 1), True),
        ("buffer_short_features", buffer_case(weights, bias, features[:-1], 1), True),
        ("buffer_short_output", buffer_case(weights, bias, features, 1), True),
        ("buffer_zero_batch", buffer_case(weights, bias, [], 0), True),
        ("buffer_batch_above64", buffer_case(weights, bias, features * 65, 65), True),
    ]
    cases[5][1]["arguments"][3]["byte_length"] -= 8
    return cases
