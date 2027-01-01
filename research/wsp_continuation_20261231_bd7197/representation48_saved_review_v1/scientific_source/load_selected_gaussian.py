"""DRAFT bounded loader for existing selected frames and original rule bytes.
No Gaussian construction/transition, direct DP, model, RNG or fitting call.
The independent owner must bind expected frame hashes/model identity to the
original successful run; local checksum equality is not source authority.
"""
import hashlib
import json
import math
import struct

FRAME = struct.Struct("<4sBBHIIII")
RULE_SHA = ("b675c739c9b95aebdd95a0c9de1eb70aadb0e6a4d616154942ebcd5ca92ab5b1",
            "961d9cce0831c2d17d35d167fc96a93769e598daf0059d1cb741a4aa4089a6d1")


def need(ok, message):
    if not ok:
        raise ValueError(message)


def unique(pairs):
    output = {}
    for k, v in pairs:
        need(k not in output, "duplicate frame key")
        output[k] = v
    return output


def load_selected(raw_frames, expected_frame_sha256s, p_rule, h_rule, *,
                  expected_model_id, original_gaussian_module, guard, ledger):
    need(type(ledger) is dict and ledger == {}, "fresh loader ledger")
    ledger.update(started=True, completed=False, rule_calls_entered=0,
                  rule_calls_completed=0, frames_entered=0, frames_completed=0,
                  F64_mass_values_decoded=0)
    need(type(raw_frames) is tuple and len(raw_frames) == 64
         and type(expected_frame_sha256s) is tuple and len(expected_frame_sha256s) == 64,
         "complete selected frame inventory")
    need(type(expected_model_id) is str and len(expected_model_id) == 64, "original model identity")
    rules = []
    for raw, side, digest in zip((p_rule, h_rule), ("upper", "lower"), RULE_SHA):
        guard()
        need(type(raw) is bytes and len(raw) < 1024**2
             and hashlib.sha256(raw).hexdigest() == digest, "original qualified uniform rule")
        ledger["rule_calls_entered"] += 1
        parsed = original_gaussian_module.read_qualified_rule(raw, side)
        ledger["rule_calls_completed"] += 1
        need(parsed[0] == digest and parsed[1] == (1, 1), "fixed uniform prior rule")
        rules.append(parsed)
    config = dict(schema="hepta.gaussian-node-bayes.reference.r0", horizon=64,
                  p_rule_sha256=RULE_SHA[0], h_rule_sha256=RULE_SHA[1], initial_plus=[1, 2],
                  first_observation_has_hazard=False,
                  literal_weight_normalization="one joint F64 fsum before first observation",
                  complement_profile="F64 subtraction from one")
    identity = hashlib.sha256(json.dumps(config, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    need(identity == expected_model_id, "saved Gaussian identity must bind these exact rules and T64")
    states = []
    for flow, (raw, digest) in enumerate(zip(raw_frames, expected_frame_sha256s)):
        guard()
        ledger["frames_entered"] += 1
        need(type(raw) is bytes and FRAME.size+8*2178+32 <= len(raw) <= 32768
             and hashlib.sha256(raw).hexdigest() == digest, "selected original frame")
        magic, version, sparse, reserved, n, kept, meta_n, mask_n = FRAME.unpack_from(raw)
        need((magic, version, sparse, reserved, n, kept, mask_n)
             == (b"HGF1", 1, 0, 0, 2178, 2178, 0)
             and meta_n <= 2016 and len(raw) == FRAME.size+meta_n+8*2178+32, "dense T64 state shape")
        need(hashlib.sha256(raw[:-32]).digest() == raw[-32:], "original frame checksum")
        meta = json.loads(raw[FRAME.size:FRAME.size+meta_n], object_pairs_hook=unique)
        need(type(meta) is dict and set(meta) == {"flow", "method", "cursor", "model_id"}
             and type(meta["flow"]) is int and type(meta["cursor"]) is int
             and meta == dict(flow=flow, method="gaussian", cursor=64, model_id=identity),
             "original terminal metadata")
        masses = struct.unpack_from("<2178d", raw, FRAME.size+meta_n)
        ledger["F64_mass_values_decoded"] += 2178
        need(all(math.isfinite(v) and v > 0 for v in masses), "finite positive complete saved state")
        states.append(masses)
        ledger["frames_completed"] += 1
    need((ledger["rule_calls_entered"], ledger["rule_calls_completed"],
          ledger["frames_entered"], ledger["frames_completed"], ledger["F64_mass_values_decoded"])
         == (2, 2, 64, 64, 139392), "complete loader counts")
    ledger["rule_F64_literals_inferred_on_success"] = 132
    ledger["Gaussian_constructors"] = ledger["Gaussian_steps"] = ledger["direct_steps"] = 0
    ledger["completed"] = True
    return tuple(states), rules[0][2], rules[1][2], ledger
