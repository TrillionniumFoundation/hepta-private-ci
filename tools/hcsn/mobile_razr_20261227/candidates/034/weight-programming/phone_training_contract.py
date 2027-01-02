"""HOST-only feature ABI and supervised-data admission before the existing editor.

No IO, fitting, device action or weight deployment. Extract digests must be
approved by independent original capture/extraction audit, outside requests.
A digest establishes byte identity, not that a device action really happened.
The default authority is one historical B1 extract; it cannot supply held-out
episodes. Tests use a visibly separate synthetic authority.
"""
from dataclasses import dataclass
import hashlib
import json
import math
import re
import struct

# Wrapper-only names: HCSNRZR1 publishes no feature or state ABI string.
LEGACY_INPUT = "hepta.host.hcsn-rzr1.feature32.v1"
LEGACY_STATE = "hepta.host.hcsn-rzr1.state64f32.v1"
NEUTRAL_INPUT = "hepta.phone-neutral32-owned-notally.v1"
GENERIC_INPUT = "explicit-numeric32-box-v1"
LEASED_STATE = "hepta.leased-stem-state-owner.316f64.v1"
PHONE_HEAD = "hepta.phone-effect-support-28x71.v1"
REQUEST_SCHEMA = "hepta.phone-stem.frozen-scalar-f32-edit-request.v1"
ARITHMETIC = "hepta.phone-readout.scalar-f32-separate-mul-add.reference.v1"
B1_SHA = "11122f4b8d24ad8348dbae1c72a62163c55a3a9a72057b2f5923b930808eb0d6"
INPUT_NAMES = (
    "intent_known", "intent_note", "intent_flight", "intent_product",
    "stage_entry", "stage_form", "stage_results", "stage_verify",
    "candidate_visible", "candidate_enabled", "candidate_editable",
    "candidate_clickable", "candidate_scrollable", "candidate_back_available",
    "candidate_target_match", "observation_complete", "task_fields_complete",
    "literal_available", "goal_evidence_present", "previous_effect_verified",
    "candidate_observe", "candidate_click", "candidate_set_text", "candidate_finish",
    "uncertainty", "budget_remaining", "deadline_remaining", "action_cost",
    "target_changed", "current_owner_verified", "prior_failed", "bias_one")
NEUTRAL_NAMES = ("independent_receipt_reserved_zero",) + INPUT_NAMES[1:]
ACTION_HEAD = {"click": 21, "type": 22}
POSITIVE = "verified_positive_action_coordinate"

class Refused(ValueError):
    pass

def need(ok, code):
    if not ok:
        raise Refused(code)

def finite(v):
    if type(v) not in (int, float):
        return False
    try:
        return math.isfinite(v)
    except OverflowError:
        return False

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def encoded(obj):
    return (json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()

def vector(v, n, code):
    need(type(v) in (list, tuple) and len(v) == n and all(finite(x) for x in v), code)
    return tuple(float(x) for x in v)

def digest(v, code):
    need(type(v) is str and re.fullmatch(r"[0-9a-f]{64}", v), code)
    return v

def identity(v, code):
    need(type(v) is str and 0 < len(v) <= 128, code)
    return v

def validate_input(abi, values):
    x = vector(values, 32, "INPUT32")
    need(abi in (LEGACY_INPUT, NEUTRAL_INPUT, GENERIC_INPUT), "UNKNOWN_INPUT_ABI")
    need(all((-1 if abi == GENERIC_INPUT else 0) <= v <= 1 for v in x), "INPUT_DOMAIN")
    if abi != GENERIC_INPUT:
        need(x[31] == 1, "PHONE_BIAS_ONE")
    if abi == LEGACY_INPUT:
        need(all(struct.unpack("<f", struct.pack("<f", v))[0] == v for v in x), "LEGACY_INPUT_IS_F32")
    if abi == NEUTRAL_INPUT:
        need(struct.pack("<d", x[0]) == bytes(8), "CANDIDATE_IS_NOT_A_FACT")
    return x

def adapt_legacy_notally_candidate(abi, values):
    """Exact existing Java mapping: copy 1..31; put +0 at receipt slot 0.

    A lossy Notes-only mapping, not a receipt, state/weight conversion or grant.
    """
    need(abi == LEGACY_INPUT, "EXPLICIT_LEGACY_ABI_REQUIRED")
    x = validate_input(abi, values)
    need(x[:4] == (1.0, 1.0, 0.0, 0.0), "EXISTING_NOTALLY_MAPPING_ONLY")
    return {"input_abi": NEUTRAL_INPUT,
            "values": list(validate_input(NEUTRAL_INPUT, (0.0,) + x[1:])),
            "dropped_semantics": ["intent_known"], "receipt_injected": False,
            "state_converted": False, "grants_input_authority": False}

def validate_runtime_pair(input_abi, state_abi, values):
    if input_abi == LEGACY_INPUT:
        need(state_abi == LEGACY_STATE, "STATE_ABI_MISMATCH")
        x = vector(values, 64, "LEGACY_STATE64")
        need(all(0 <= v <= 1 and struct.unpack("<f", struct.pack("<f", v))[0] == v for v in x),
             "LEGACY_STATE_F32_DOMAIN")
        return x
    need(input_abi == NEUTRAL_INPUT and state_abi == LEASED_STATE, "STATE_ABI_MISMATCH")
    return vector(values, 316, "LEASED_STATE316")

def source_ref(ref):
    need(type(ref) is dict, "SOURCE_REFERENCE")
    digest(ref.get("sha256"), "SOURCE_SHA256")
    need(type(ref.get("bytes")) is int and ref["bytes"] > 0 and
         type(ref.get("archive_member")) is str and 0 < len(ref["archive_member"]) <= 4096, "SOURCE_REF")
    if "json_pointer" in ref:
        need(type(ref["json_pointer"]) is str and ref["json_pointer"].startswith("/"), "SOURCE_POINTER")
    return ref["sha256"]

def _object(pairs):
    out = {}
    for k, v in pairs:
        need(k not in out, "DUPLICATE_JSON_KEY")
        out[k] = v
    return out

def _json(raw):
    need(type(raw) is bytes and 0 < len(raw) <= 8 * 1024 * 1024, "BOUNDED_EPISODE_BYTES")
    try:
        obj = json.loads(raw, object_pairs_hook=_object,
                         parse_constant=lambda _: (_ for _ in ()).throw(Refused("JSON_NONFINITE")))
    except (UnicodeError, json.JSONDecodeError, RecursionError) as exc:
        raise Refused("EPISODE_JSON") from exc
    need(type(obj) is dict, "EPISODE_OBJECT")
    return obj

def validate_episode(raw):
    """Consistency of extractor bytes, not a substitute for original audit."""
    e = _json(raw)
    need(e.get("schema") in ("hepta.leased316.actual027-B1.effect-labelled-episode.v1",
         "hepta.phone.effect-labelled-episode.v1"), "EPISODE_SCHEMA")
    need((e.get("input_feature_abi"), e.get("state_abi"), e.get("phone_head_abi")) ==
         (NEUTRAL_INPUT, LEASED_STATE, PHONE_HEAD), "EPISODE_ABI")
    episode = identity(e.get("episode_id"), "EPISODE_ID")
    identity(e.get("workflow_id"), "WORKFLOW_ID")
    identity(e.get("model_run_id"), "MODEL_RUN_ID")
    rows, effects = e.get("candidates"), e.get("independent_effects")
    need(type(rows) is list and 1 <= len(rows) <= 512 and type(effects) is list and len(effects) <= 512,
         "BOUNDED_EPISODE_ROWS")
    proof, sources = {}, set()
    for p in effects:
        need(type(p) is dict, "EFFECT_OBJECT")
        for name in ("dispatch", "post_observation", "effect_pointer", "child_pointer"):
            sources.add(source_ref(p.get(name)))
        if p.get("supervision_status") != POSITIVE:
            need(p.get("supervised_head") is None and p.get("supervised_candidate_key") is None,
                 "UNKNOWN_EFFECT_IS_NOT_LABEL")
            continue
        need(type(p.get("action")) is str and p["action"] in ACTION_HEAD and
             type(p.get("supervised_head")) is int and p["supervised_head"] == ACTION_HEAD[p["action"]],
             "ACTUAL_ACTION_HEAD_MAPPING")
        need(p.get("numeric_state_committed") is True, "ACTUAL_EFFECT_COMMIT_REQUIRED")
        key = p.get("supervised_candidate_key")
        need(type(key) is list and len(key) == 2 and all(type(v) is str for v in key), "EFFECT_KEY")
        key = tuple(key)
        need(key not in proof, "DUPLICATE_EFFECT_CANDIDATE")
        c = p.get("state_commit")
        need(type(c) is dict and c.get("kind") == "verified_effect_commit" and type(c.get("fact")) is int
             and c["fact"] == 1 and (c.get("round_id"), c.get("candidate_id")) == key,
             "SAME_INDEPENDENT_STATE_COMMIT")
        for name in ("state_sha256", "parent_state_sha256", "receipt_sha256"):
            digest(c.get(name), "COMMIT_STATE_OR_RECEIPT_SHA")
        for name in ("owner_dispatch_pointer", "owner_commit_pointer"):
            sources.add(source_ref(p.get(name)))
        proof[key] = p
    seen, stems, heads, extracted = set(), set(), set(), []
    for row in rows:
        need(type(row) is dict and row.get("episode_id") == episode, "ROW_EPISODE_ID")
        need(type(row.get("event_index")) is int and row["event_index"] >= 0,
             "ORIGINAL_EVENT_INDEX")
        c = row.get("original_candidate")
        need(type(c) is dict and c.get("kind") == "actual_leased_stem_numeric_candidate" and
             c.get("task_id") == episode, "ORIGINAL_NUMERIC_CANDIDATE")
        key = (identity(c.get("owner_round_id"), "ROUND_ID"), identity(c.get("owner_candidate_id"), "CANDIDATE_ID"))
        need(row.get("candidate_key") == list(key) and key not in seen, "UNIQUE_CANDIDATE_KEY")
        seen.add(key)
        sources.add(source_ref(row.get("source")))
        validate_input(NEUTRAL_INPUT, c.get("neutral_input32"))
        x = vector(c.get("features71"), 71, "FEATURES71")
        need(x[68] in (-1, 0, 1) and x[69] == (1 if x[68] == 0 else 0) and x[70] == 1,
             "READOUT_FACT_UNKNOWN_BIAS_COLUMNS")
        vector(c.get("phone_heads28"), 28, "ORIGINAL_HEADS28")
        need(c.get("state_values") == 316 and c.get("state_scalar") == "f64" and
             c.get("numeric_state_committed") is False and c.get("grants_input_authority") is False,
             "ORIGINAL_UNCOMMITTED_STATE_ABI")
        parent = digest(c.get("committed_parent_state_sha256"), "ORIGINAL_PARENT_STATE_SHA")
        digest(c.get("candidate_state_sha256"), "ORIGINAL_CANDIDATE_STATE_SHA")
        digest(c.get("graph_sha256"), "ORIGINAL_OBSERVATION_GRAPH_SHA")
        identity(c.get("observation_id"), "ORIGINAL_OBSERVATION_ID")
        stems.add(digest(c.get("stem_sha256"), "STEM_SHA"))
        heads.add(digest(c.get("phone_head_sha256"), "HEAD_SHA"))
        targets, mask, p = [None] * 28, [False] * 28, proof.get(key)
        if p is not None:
            h = p["supervised_head"]
            need(c.get("selected") is True and c.get("selected_head_index") == h and
                 type(p.get("child_index")) is int and p["child_index"] > 0 and
                 p.get("candidate_event_index") == row.get("event_index") and
                 p.get("child_index") == row.get("positive_effect_child_index") and
                 p["state_commit"]["parent_state_sha256"] == parent, "SAME_EXECUTED_STATE_AND_ACTION")
            targets[h], mask[h] = 1.0, True
            need(row.get("supervision_status") == POSITIVE, "POSITIVE_ROW_STATUS")
        else:
            need(row.get("positive_effect_child_index") is None and
                 type(row.get("supervision_status")) is str and
                 row["supervision_status"].startswith("unknown_"), "UNEXECUTED_IS_UNKNOWN")
        need(type(row.get("targets28")) is list and
             all(v is None or finite(v) for v in row["targets28"]) and
             type(row.get("target_mask28")) is list and all(type(v) is bool for v in row["target_mask28"])
             and row["target_mask28"] == mask and row.get("targets28") == targets,
             "LABELS_MUST_EQUAL_ACTUAL_EFFECTS")
        extracted.append({"episode_id": episode, "candidate_key": list(key), "features": list(x),
                          "targets": targets, "mask": mask, "parent_state_sha256": parent,
                          "candidate_state_sha256": c["candidate_state_sha256"]})
    need(set(proof) <= seen and len(stems) == len(heads) == 1, "ONE_MODEL_COMPLETE_EFFECT_JOIN")
    return {"episode_id": episode, "workflow_id": e["workflow_id"], "model_run_id": e["model_run_id"],
            "rows": extracted, "stem_sha256": next(iter(stems)), "head_sha256": next(iter(heads)),
            "source_sha256s": sorted(sources), "positive_coordinates": len(proof),
            "unknown_coordinates": 28 * len(rows) - len(proof),
            "state_evidence": "original-owner-bound-state-hashes", "full_recurrent_state_available": False}

@dataclass(frozen=True)
class SourceAuthority:
    """Trusted integration input: never deserialize from an edit request."""
    approved_extract_sha256s: frozenset
    scope: str = "independently-audited-device-extracts"

DEFAULT_AUTHORITY = SourceAuthority(frozenset((B1_SHA,)))

def admit_episode(raw, *, authority=DEFAULT_AUTHORITY):
    need(type(raw) is bytes and type(authority) is SourceAuthority and
         sha(raw) in authority.approved_extract_sha256s, "EXTRACT_NOT_EXTERNALLY_ADMITTED")
    return {"sha256": sha(raw), "summary": validate_episode(raw)}

def compile_readout_request(training, heldout, *, protection, validation_policy,
                            max_stored_update_norm, authority=DEFAULT_AUTHORITY):
    """Compile existing editor inputs, never user-invented expected labels.

    This is readout-only. It cannot train a stem, encoder, tokenizer or full
    recurrent state. Existing solver retention/performance/budget checks remain.
    """
    need(type(training) is list and type(heldout) is list and
         1 <= len(training) <= 512 and 1 <= len(heldout) <= 512,
         "INDEPENDENT_TRAINING_AND_HELDOUT_EPISODES_REQUIRED")
    train = [admit_episode(v, authority=authority) for v in training]
    test = [admit_episode(v, authority=authority) for v in heldout]
    all_e = train + test
    for name in ("episode_id", "workflow_id", "model_run_id"):
        ids = [v["summary"][name] for v in all_e]
        need(len(ids) == len(set(ids)), "EPISODE_REUSE_OR_RELABEL")
    train_sources = {s for v in train for s in v["summary"]["source_sha256s"]}
    test_sources = {s for v in test for s in v["summary"]["source_sha256s"]}
    need(not train_sources.intersection(test_sources), "HELDOUT_SOURCE_REUSED")
    need(len({v["summary"]["stem_sha256"] for v in all_e}) == 1 and
         len({v["summary"]["head_sha256"] for v in all_e}) == 1, "CROSS_MODEL_SUPERVISION")
    rows = [r for v in train for r in v["summary"]["rows"]]
    need(1 <= len(rows) <= 512 and any(any(r["mask"]) for r in rows), "TRAINING_LABELS_REQUIRED")
    need(type(protection) is list and len(protection) == len(rows) and
         all(type(r) is list and len(r) == 28 and all(type(v) is bool for v in r) for r in protection),
         "EXPLICIT_PROTECTION_MASK_REQUIRED")
    need(finite(max_stored_update_norm) and max_stored_update_norm > 0,
         "EXPLICIT_STORED_F32_UPDATE_BUDGET_REQUIRED")
    need(type(validation_policy) is list and 1 <= len(validation_policy) <= 512, "HELDOUT_POLICY_REQUIRED")
    test_rows = {(v["summary"]["episode_id"], tuple(r["candidate_key"])): r
                 for v in test for r in v["summary"]["rows"]}
    validation, used = [], set()
    for policy in validation_policy:
        need(type(policy) is dict and set(policy) == {"episode_id", "candidate_key",
             "candidate_heads", "minimum_score", "minimum_margin", "protected_heads"},
             "EXPLICIT_HELDOUT_POLICY_FIELDS")
        need(type(policy["candidate_key"]) is list and len(policy["candidate_key"]) == 2 and
             all(type(v) is str for v in policy["candidate_key"]), "HELDOUT_CANDIDATE_KEY")
        identity(policy["episode_id"], "HELDOUT_EPISODE_ID")
        key = (policy["episode_id"], tuple(policy["candidate_key"]))
        need(key in test_rows and key not in used, "ORIGINAL_HELDOUT_CANDIDATE_REQUIRED")
        used.add(key)
        row = test_rows[key]
        expected = [i for i, v in enumerate(row["mask"]) if v]
        need(len(expected) == 1, "HELDOUT_ACTUAL_EFFECT_REQUIRED")
        heads, keep = policy["candidate_heads"], policy["protected_heads"]
        need(type(heads) is list and 2 <= len(heads) <= 28 and
             all(type(h) is int and 0 <= h < 28 for h in heads) and
             len(set(heads)) == len(heads) and expected[0] in heads, "HELDOUT_CANDIDATE_HEADS")
        need(type(keep) is list and len(keep) <= 28 and all(type(h) is int and 0 <= h < 28 for h in keep)
             and len(set(keep)) == len(keep), "HELDOUT_PROTECTED_HEADS")
        need(finite(policy["minimum_score"]) and policy["minimum_score"] >= 0 and
             finite(policy["minimum_margin"]) and policy["minimum_margin"] > 0, "HELDOUT_SCORE_MARGIN")
        validation.append({"episode_id": key[0], "features": row["features"], "expected_head": expected[0],
                           "candidate_heads": heads, "minimum_score": policy["minimum_score"],
                           "minimum_margin": policy["minimum_margin"], "protected_heads": keep})
    request = {"schema": REQUEST_SCHEMA, "arithmetic_profile": ARITHMETIC,
               "original_sha256": train[0]["summary"]["head_sha256"],
               "features": [r["features"] for r in rows], "targets": [r["targets"] for r in rows],
               "mask": [r["mask"] for r in rows], "training_episode_ids": [r["episode_id"] for r in rows],
               "protection": protection, "validation": validation,
               "max_stored_update_norm": max_stored_update_norm}
    raw = encoded(request)
    certificate = {"schema": "hepta.phone-readout.evidence-compiled-request.v1", "request_sha256": sha(raw),
                   "authority_scope": authority.scope, "extract_sha256s": [v["sha256"] for v in all_e],
                   "training_episodes": len(train), "heldout_episodes": len(test),
                   "labels_derived_from_independent_effects": True, "original_state_hash_binding_checked": True,
                   "raw_device_capture_reaudited_here": False, "full_recurrent_state_available": False,
                   "fitting_executed": False, "weights_written": False, "phone_operations": 0,
                   "deployment_allowed": False, "foundation_training_or_generalization_claimed": False}
    return raw, certificate

