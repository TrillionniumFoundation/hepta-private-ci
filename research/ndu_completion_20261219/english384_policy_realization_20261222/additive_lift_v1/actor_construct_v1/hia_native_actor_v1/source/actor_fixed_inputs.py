"""Fixed actual-input binding for the additive HIA actor candidate.
Only named original bytes enter registration. Targets and retained outputs
remain comparison evidence and are absent from native parameter/input buffers.
No module-level filesystem access, import of HIA, or target execution.
"""
from __future__ import annotations
from actor_numeric_interface import (
    ACTIONS, SIDES, check_pin, need, register_parameters, register_public240,
    whole_pin,
)

INPUT_CLOSURE = {
    "blob_sha": "8aaa2cf430b0aea53ab1997dc8fb2a5abc8d77f9",
    "bytes": 1589955,
    "sha256": "75e34b8814acd7705ea9143e1ca48b531bb4eefa90ca412917dbb3b3e4cad1b3"
}
ORIGINAL_PINS = {
    "PUBLIC_240.json": {
        "bytes": 1509030,
        "sha256": "9d8652063fb165fc7e1468bd7a81e65f12f62da2198ca1f43abad316485b347b"
    },
    "CRITIC_Q24.json": {
        "bytes": 20034,
        "sha256": "48970daed49ced94bf8dfc4fcd714a5ca3ee3ad671d9092e3a879d9d13a35587"
    },
    "CRITIC_emit_left_HEAD.json": {
        "bytes": 7178,
        "sha256": "adc7e164d8282f6a5ea7a1297670ecdd0da1569de8ccb64d1966615319fba826"
    },
    "CRITIC_emit_right_HEAD.json": {
        "bytes": 7173,
        "sha256": "f1e84f872f8dcb3b18e79ef4efaa4c0282718baa5167e9b6534bee22037746cb"
    },
    "CRITIC_left_left_HEAD.json": {
        "bytes": 6994,
        "sha256": "360016c17066ad1230d3817a9faeaed75757cd1b96294561bee2510b5d9e6c02"
    },
    "CRITIC_left_right_HEAD.json": {
        "bytes": 7217,
        "sha256": "b2acbbc147eb96e91049390359e309f45880f8d8c18e19cb81b0096bc4144455"
    },
    "CRITIC_right_left_HEAD.json": {
        "bytes": 7125,
        "sha256": "10e0dca80356c07471e1dc04d074295def47b99466f0b2001a0da9f8d29801db"
    },
    "CRITIC_right_right_HEAD.json": {
        "bytes": 6160,
        "sha256": "a42838ec53990618a29d79b3072228ef9d899c42f029a1a72c27a85b6d53d7ef"
    },
    "CRITIC_abstain_left_HEAD.json": {
        "bytes": 6559,
        "sha256": "e14679bb4218bc0c15d2973bf67341965e3f55ef9f447abe55c183a1a4bfab7a"
    },
    "CRITIC_abstain_right_HEAD.json": {
        "bytes": 6584,
        "sha256": "e3b226f09435233034c20ac7a6e3dd1a7b679f86169e29fa50fa353f79191259"
    }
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
    for action in ACTIONS for side in SIDES)
BINARY_NAMES = ("ACTOR_PARAMETERS.bin", "ACTOR_INPUT_ROWS.bin")


def admit_actual_inputs(read_original, canonical, tick, out):
    """read_original(name, expected_pin) returns the whole original bytes.
    Its physical file/metadata admission and accounting belong to the outer.
    canonical is the unchanged original english_pair_math.canonical.
    This stage reads exactly ten named originals once; no archive search.
    """
    out.update(schema="hepta.hia.actor-fixed-input-admission.v1",
               complete=False, reads_attempted=0, reads_returned=0,
               inputs=[], registrations=None, first_error=None,
               target_calls=0, original_reader_calls=0, owner_states_created=0)
    try:
        originals = {}
        need(tuple(ORIGINAL_PINS) == ORDER, "fixed ten original input order")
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
