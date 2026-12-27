"""Explicit updated-data binding for the unchanged additive HIA actor.
Only named original bytes enter registration. Targets and retained outputs
remain comparison evidence and are absent from native parameter/input buffers.
No module-level filesystem access, import of HIA, or target execution.
"""
from __future__ import annotations
import json
from actor_numeric_interface import (
    ACTIONS, SIDES, check_pin, need, register_parameters, register_public240,
    whole_pin,
)

INPUT_CLOSURE = {
    "blob_sha": "c5956024fbaba986154a10d479a4006d89810f3d",
    "bytes": 1989822,
    "sha256": "5a22afb52910fd5a159426889e3d4f9a6d27a4eb4dd8702c18da416cbf894783"
}
ORIGINAL_PINS = {
    "PUBLIC_240.json": {
        "bytes": 1511980,
        "sha256": "c99b2e90ebaa3101d0f40d5d20d81dedec772373e44a83423292b6f30f8ee32c"
    },
    "CRITIC_Q24.json": {
        "bytes": 20039,
        "sha256": "1d1f3cefa70d62efeaf2a25d7ef0e48980b525233c744aa38e44d94cfddcabb6"
    },
    "CRITIC_emit_left_HEAD.json": {
        "bytes": 7178,
        "sha256": "18af393c04ec640b8501c1774535555c80584cbc423537a9aaf6d8b118745aae"
    },
    "CRITIC_emit_right_HEAD.json": {
        "bytes": 7173,
        "sha256": "8d9b7ac9c06bcd09a486931c0b530528b398069175d7ba49b366b8ff092acec3"
    },
    "CRITIC_left_left_HEAD.json": {
        "bytes": 6994,
        "sha256": "b9f39eac16b1bda7d28d0ab5ae225e1fcc5d721de6177263eb0102ef94f768a5"
    },
    "CRITIC_left_right_HEAD.json": {
        "bytes": 7217,
        "sha256": "155e0b4b5756eb93553ab92ea40e83d12e1a9c846428c9e9794486f8c8411a7d"
    },
    "CRITIC_right_left_HEAD.json": {
        "bytes": 7125,
        "sha256": "7fad97d60d4710f46bc6e0a8e12b6f17a2e83ca1c0ee356c8ba290f5ce297bc5"
    },
    "CRITIC_right_right_HEAD.json": {
        "bytes": 6162,
        "sha256": "080f32f8e9c14529380454d7f73bcfe3e1081541a7bb8717226097ae6dcad8ae"
    },
    "CRITIC_abstain_left_HEAD.json": {
        "bytes": 6561,
        "sha256": "e848c410b4cc2d469aa4102a23b93f9605be0b93a1726bce12ef6388b5ca2845"
    },
    "CRITIC_abstain_right_HEAD.json": {
        "bytes": 6584,
        "sha256": "44fe6ad039bf97f0023b4194ef6d843f4f174c334c0294cbfd82198a8ecc878c"
    },
    "READOUT_240.json": {
        "bytes": 190147,
        "sha256": "04171dba0f0a13d026c785c434bbfc454c34f59be99a8fc937d17af5548ac20c"
    }
}
BASELINE_PUBLIC_PIN = {
    "bytes": 1509030,
    "sha256": "9d8652063fb165fc7e1468bd7a81e65f12f62da2198ca1f43abad316485b347b"
}
HEAD_IDENTITY = {
    "encoder_digest": "8c9ab4a8c2402315d9720099f7e72559da6af12ea1440b030029ef3cd9ab75d2",
    "tokenizer_digest": "be50c3628f2bf5bb5e3a7f17b1f74611b2561a3a27eeab05e5aa30f411572037",
    "normalizer_digest": "b8c2650a1205aacdbcb4306f3e810bad06c4edfd967925406c1c5332d5213786",
    "quantization_digest": "3b4a7c2bf8341a66cb5b9929b63f674ed5b00342a10c9791a0511e2e47429adf",
    "preprocessing_digest": "92fc0e971f990c54cf671a021dc6d66d3eac257ec8bc11948e984e73479288fd",
    "adapter_digest": "ee9ab1c892cffa61926ba2f255350b728841e48473becfdda48876a94b8970b0"
}
ORDER = ("PUBLIC_240.json", "CRITIC_Q24.json") + tuple(
    "CRITIC_" + action + "_" + side + "_HEAD.json"
    for action in ACTIONS for side in SIDES) + ("READOUT_240.json",)
BINARY_NAMES = ("ACTOR_PARAMETERS.bin", "ACTOR_INPUT_ROWS.bin")


def admit_actual_inputs(read_original, canonical, tick, out, baseline_public_raw):
    """read_original(name, expected_pin) returns the whole original bytes.
    Its physical file/metadata admission and accounting belong to the outer.
    canonical is the unchanged original english_pair_math.canonical.
    This data successor reads eleven fixed files, including the new original
    READOUT and a derived PUBLIC capsule. Baseline public bytes are separately
    pinned and joined; no target/expected values enter either native buffer.
    """
    out.update(schema="hepta.hia.actor-fixed-input-admission.v1",
               complete=False, reads_attempted=0, reads_returned=0,
               inputs=[], registrations=None, first_error=None,
               target_calls=0, original_reader_calls=0, owner_states_created=0)
    try:
        originals = {}
        need(tuple(ORIGINAL_PINS) == ORDER, "fixed eleven successor input order")
        for name in ORDER:
            tick()
            out["reads_attempted"] += 1
            raw = read_original(name, dict(ORIGINAL_PINS[name]))
            out["reads_returned"] += 1
            checked = check_pin(raw, ORIGINAL_PINS[name])
            originals[name] = raw
            out["inputs"].append(dict(name=name, **checked))
        heads = [[originals["CRITIC_" + a + "_" + s + "_HEAD.json"]
                  for s in SIDES] for a in ACTIONS]
        head_pins = [[ORIGINAL_PINS["CRITIC_" + a + "_" + s + "_HEAD.json"]
                      for s in SIDES] for a in ACTIONS]
        parameters = register_parameters(
            originals["CRITIC_Q24.json"], ORIGINAL_PINS["CRITIC_Q24.json"],
            heads, head_pins, HEAD_IDENTITY)
        public = register_public240(
            originals["PUBLIC_240.json"], ORIGINAL_PINS["PUBLIC_240.json"],
            canonical)
        baseline_pin = check_pin(baseline_public_raw, BASELINE_PUBLIC_PIN)
        baseline = json.loads(baseline_public_raw)
        readout = json.loads(originals["READOUT_240.json"])
        need(baseline["schema"] == "hepta.actor-native.public240.v1"
             and baseline["only_public_inputs"] is True
             and len(baseline["rows"]) == 240,
             "whole original baseline public-only input")
        need(readout["complete"] is True and readout["matches"] == 240
             and readout["mismatches"] == 0
             and readout["same_selected_full_table"] is True
             and len(readout["rows"]) == 240,
             "accepted new original Reader capture")
        invariant = ("index", "x_q24", "legal", "target", "public_key_sha256")
        for index, (old, current, actual) in enumerate(zip(
                baseline["rows"], public["rows"], readout["rows"])):
            tick()
            need(old["index"] == current["index"] == actual["index"] == index
                 and all(old[name] == current[name] for name in invariant),
                 "all public words masks order target and key unchanged")
            need(actual["public_key_sha256"] == current["public_key_sha256"]
                 and actual["legal"] == current["legal"]
                 and actual["target"] == actual["selected"] == current["target"]
                 and actual["matches"] is True,
                 "new actual Reader canonical public key and selected slot")
            need(actual["baseline_scores_q32"] == old["expected_scores_q32"]
                 and actual["scores_q32"] == current["expected_scores_q32"]
                 and actual["projection_q24"] == current["expected_projection_q24"],
                 "new actual expected scores and projections; no old-output substitution")
        out["data_successor"] = {
            "baseline_public": baseline_pin, "rows_joined": 240,
            "new_readout": check_pin(originals["READOUT_240.json"],
                                    ORIGINAL_PINS["READOUT_240.json"]),
            "native_inputs_exclude_expected_outputs": True,
            "training_calls": 0, "old_scores_used_as_new_expectations": False}
        tick()
        out["registrations"] = {
            "parameters": parameters["registration"],
            "public": public["registration"],
        }
        out["complete"] = True
        return parameters, public
    except BaseException as error:
        out["first_error"] = {"type": type(error).__name__, "message": str(error)}
        raise


def save_native_inputs(parameters, public, save_new, tick, out):
    """Exactly two new binary files; save_new must be create-only and verified.
    Each returned pin must describe the complete raw bytes supplied. The outer
    records creation and full-readback metadata, including any failed prefix.
    """
    out.update(schema="hepta.hia.actor-fixed-input-materialization.v1",
               complete=False, writes_attempted=0, writes_returned=0,
               files=[], first_error=None, target_calls=0)
    try:
        data = (parameters["parameter_bytes"], public["packed_rows"])
        need(tuple(map(len, data)) == (25632, 1543680),
             "exact admitted native binary dimensions")
        for name, raw in zip(BINARY_NAMES, data):
            tick()
            out["writes_attempted"] += 1
            actual = save_new(name, raw)
            out["writes_returned"] += 1
            need(type(actual) is dict
                 and actual["bytes"] == whole_pin(raw)["bytes"]
                 and actual["sha256"] == whole_pin(raw)["sha256"],
                 "full create-only binary readback pin")
            out["files"].append({"name": name, "pin": whole_pin(raw),
                                 "readback": actual})
        tick()
        out["complete"] = True
        return out
    except BaseException as error:
        out["first_error"] = {"type": type(error).__name__, "message": str(error)}
        raise
