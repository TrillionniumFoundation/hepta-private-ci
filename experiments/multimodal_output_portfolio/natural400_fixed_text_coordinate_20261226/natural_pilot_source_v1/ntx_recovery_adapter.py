"""Thin mapping of shared successful-C restoration; no bank or model calls."""
from hashlib import sha256
import json
import sys
from fractions import Fraction as Q
from natural400_frozen_c import Recovery, FrozenCInitial, SOURCE_MANIFEST
from nhp_contract import CInitial, C_SOURCE, C_ENVIRONMENT, digest, word

LABELS = ("observations", "actual_static_tree", "actual_complete_emissions",
          "actual_hard_scores", "actual_static_objective")

def from_recovered(value, expected_binding_sha256):
    if type(value) is not FrozenCInitial:
        raise TypeError("The exact unified-restorer return is required")
    digest(expected_binding_sha256)
    p = value.provenance; gate = p["gate"]
    if (p["split"] != "train" or p["source_manifest"] != C_SOURCE
            or SOURCE_MANIFEST != C_SOURCE or gate["binding_sha256"] != expected_binding_sha256
            or gate["all_47_original_cases_passed"] is not True
            or p["new_initializers"] != 0 or p["new_models"] != 0
            or p["new_codec_calls"] != 0 or p["targets_recovered"] is not False):
        raise ValueError("Original train-only successful-C provenance required")
    captures = p["captures"]
    if type(captures) is not dict or set(captures) != set(LABELS):
        raise ValueError("Exactly five original train snapshots are required")
    archive = gate.get("outer_original_archive")
    if (type(archive) is not dict or set(archive) != {"bytes", "sha256"}
            or type(archive["bytes"]) is not int or archive["bytes"] <= 0):
        raise ValueError("Admitted original outer-archive identity is required")
    digest(archive["sha256"])
    rows = value.score_tree["exact_hard_scores"][()]
    if type(rows) is not tuple or len(rows) != 8:
        raise ValueError("Complete original eight hard-score rows required")
    qualities = tuple(row["gross_quality"] for row in rows)
    if any(type(x) is not Q for x in qualities):
        raise TypeError("Original hard qualities must remain Fractions")
    baseline = CInitial(
        C_SOURCE, gate["science_manifest"]["sha256"], archive["sha256"],
        expected_binding_sha256, C_ENVIRONMENT, value.owner.identity,
        value.owner.input_weights.identity, value.owner.head_owner.identity,
        value.kernel.source_id, value.observations.identity,
        tuple(packet.identity for packet in value.observations.packets),
        value.root_features.tobytes(order="C"),
        tuple(tuple(sha256(raw).hexdigest() for raw in row["payloads"])
              for row in value.emissions[()]), qualities,
        word(value.historical_ce), word(value.historical_ndu),
        tuple(captures[label]["name"] for label in LABELS)).validate()
    return {"owner": value.owner, "kernel": value.kernel, "baseline": baseline,
            "parameter_words": value.parameter_words,
            "restored_observations": value.observations,
            "original_C_provenance": p, "C_objective_record": value.objective_record,
            "C_root_state": value.root_state,
            "C_original_hard_rows": rows,
            "C_original_net_rewards": tuple(row["external_net_reward"] for row in rows),
            "baseline_binding_identity": baseline.identity(),
            "new_scientific_calls": 0}

def recover_inputs(binding, expected_binding_sha256, *, retain):
    digest(expected_binding_sha256)
    raw = json.dumps(binding, sort_keys=True, separators=(",", ":")).encode()
    if sha256(raw).hexdigest() != expected_binding_sha256:
        raise ValueError("Root-frozen complete C input binding differs")
    if not callable(retain): raise TypeError("Immediate retained-return callback required")
    retain({"operation": "pilot_C_recovery", "phase": "request",
            "binding": binding, "binding_sha256": expected_binding_sha256})
    recovery = Recovery(binding, retain=retain)
    primary = traceback = value = None
    try: value = recovery.load("train")
    except BaseException as error: primary, traceback = error, sys.exc_info()[2]
    try: recovery.close()
    except BaseException as error:
        if primary is None: primary, traceback = error, sys.exc_info()[2]
        else:
            try: print("C recovery close failed: "+repr(error), file=sys.stderr, flush=True)
            except BaseException: pass
    if primary is not None: raise primary.with_traceback(traceback)
    result = from_recovered(value, expected_binding_sha256)
    retain({"operation": "pilot_C_recovery", "phase": "returned", "return": result})
    return result
