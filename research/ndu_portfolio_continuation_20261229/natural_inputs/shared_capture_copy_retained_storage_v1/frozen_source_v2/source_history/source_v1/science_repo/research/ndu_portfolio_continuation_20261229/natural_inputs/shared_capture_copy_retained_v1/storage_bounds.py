"""Per-prefix retained upper bounds derived from schemas, never caller byte forecasts."""
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
from .retained_contract import (AUTHORITY, PROFILE, WIRE, MEMBERS, AXES, FULL_LIMITS,
    MAX_RETAINED, MAX_PROOF_JSON, Unsupported, canonical, digest, envelope, stage_envelopes,
    plan_actions)
from .scope_readback import (capture_joint, capture_pending, assert_current,
                             assert_current_joint, ProofScope)
from .storage_bindings import source_generation

CATALOG_SHA = "3da1ae7ce426f99d795aa4ce547e63e3f798bd4b09c34b984ac6a5c4a878be14"

def _plans():
    from shared_capture_copy_catalog_v1 import copy_catalog
    path = Path(copy_catalog.__file__).resolve(strict=True)
    if (hashlib.sha256(path.read_bytes()).hexdigest() != CATALOG_SHA
            or Path(copy_catalog.all_plans.__code__.co_filename).resolve() != path):
        raise Unsupported("the original frozen executable 15-plan catalog")
    from shared_capture_conditional_selector_v1 import portfolio_catalog, return_contract
    for module, expected in ((portfolio_catalog, "a943a34a6451c0b7bdc53d6fd80fdbe24c358759c90c5f2805716da9f99b4d66"),
                             (return_contract, "d8a6cd3e6695cdcb01eebb0aae8f9820950206027f6acf507d895a16cf04dd69")):
        if hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest() != expected:
            raise Unsupported("original catalog price and shared contract dependency")
    plans = copy_catalog.all_plans()
    expected = [mode + "_video" + str(k) for mode in ("absent", "learned", "copy") for k in range(5)]
    if [p["key"] for p in plans] != expected:
        raise Unsupported("exact full catalog")
    for plan in plans:
        if ([row["actions"] for row in plan["steps"]] !=
                [[list(action) for action in row] for row in plan_actions(plan["image_mode"], plan["video"])]
                or any(c > limit for c, limit in zip(plan["physical_cost"], FULL_LIMITS))
                or 3 + plan["generation_owner_operations"] + plan["cleanup_owner_operations"] + 1 > 32):
            raise Unsupported("fixed temporal order, four costs and owner operations")
    return plans

def _table(scope):
    if type(scope) is not ProofScope:
        raise Unsupported("actual scope object")
    state = scope.record()
    if (state["authority"] != AUTHORITY or state["profile"] != PROFILE or state["wire"] != WIRE
            or state["source_generation"] != source_generation()):
        raise Unsupported("same current bounded wire/source scope")
    old = {row["process_id"]: row["bytes"] for row in state["snapshots"]}
    existing_outputs = sum(row["bytes"] or 0 for row in state["outbox"])
    fixed = envelope("controller").serialized_bytes + envelope("decision").serialized_bytes
    initial_total = sum(old.values()) + existing_outputs
    after_plan = fixed + old["image"] + old["video"] + existing_outputs
    results = []
    for plan in _plans():
        mode, count = plan["image_mode"], plan["video"]
        rows = [{"stage": "anchor-pending-plan", "retained_upper": initial_total,
                 "existing_outbox_bytes": existing_outputs, "future_emission_upper": 0},
                {"stage": "committed-plan", "retained_upper": after_plan,
                 "existing_outbox_bytes": existing_outputs, "future_emission_upper": 0}]
        for step in stage_envelopes(mode, count):
            final = step["stage"] in ("cleanup", "close")
            image = (step["image"].serialized_bytes
                     if step["image_index"] or final else old["image"])
            video = (step["video"].serialized_bytes
                     if step["video_index"] or final else old["video"])
            outputs = (step["image_outputs"] * envelope("emission_image").serialized_bytes
                       + step["video_outputs"] * envelope("emission_video").serialized_bytes)
            rows.append({"stage": step["stage"], "retained_upper": fixed + image + video +
                         existing_outputs + outputs, "snapshot_upper": fixed + image + video,
                         "existing_outbox_bytes": existing_outputs, "future_emission_upper": outputs,
                         "image_tensor_bytes": step["image"].tensor_bytes,
                         "video_tensor_bytes": step["video"].tensor_bytes})
        maximum = max(row["retained_upper"] for row in rows)
        if maximum > state["maximum_retained_bytes"]:
            raise Unsupported("actual storage budget cannot cover every prefix")
        results.append({"key": plan["key"], "plan_sha256": digest(plan), "stages": rows,
                        "maximum_retained_upper": maximum,
                        "physical_cost": plan["physical_cost"],
                        "owner_operations_total": 3 + plan["generation_owner_operations"] +
                            plan["cleanup_owner_operations"] + plan["close_owner_operations"]})
    return {"schema": "hepta.copy15-retained-bounds.v1", "authority": AUTHORITY,
        "scope_sha256": scope.identity(), "profile": PROFILE, "wire": WIRE,
        "plans": results, "all_prefixes_bound": max(p["maximum_retained_upper"] for p in results),
        "maximum_retained_bytes": MAX_RETAINED,
        "meaning": "storage and fixed resource feasibility only; no reward or NDU optimality claim",
        "no_acknowledgement_credit": True}

def compact_record(scope, table):
    if table["scope_sha256"] != scope.identity():
        raise Unsupported("table belongs to the same real observation")
    record = {"schema": "hepta.copy15-storage-proof-record.v1", "authority": AUTHORITY,
        "scope": scope.record(), "plan_bounds": [
            {"key": p["key"], "plan_sha256": p["plan_sha256"],
             "maximum_retained_upper": p["maximum_retained_upper"]} for p in table["plans"]],
        "all_prefixes_bound": table["all_prefixes_bound"],
        "full_table_sha256": digest(table), "proof_is_not_an_owner_ticket": True}
    raw = canonical(record)
    if len(raw) > MAX_PROOF_JSON:
        raise Unsupported("one bounded persisted proof; never store it off-ledger as a prerequisite")
    return raw.decode("utf-8")

def prove_for_joint(joint):
    scope = capture_joint(joint)
    table = _table(scope)
    text = compact_record(scope, table)
    current = assert_current_joint(scope, joint)
    return {"authority": AUTHORITY, "scope": current, "table": table,
            "storage_proof_json": text}

def prove_for_owner(owner, run_id, batch_id, tickets, binding_scope, local_frontiers):
    """Qualification only: a real owner with literal schema fixtures, no producer claim."""
    scope = capture_pending(owner, run_id, batch_id, tickets, binding_scope, local_frontiers)
    table = _table(scope)
    text = compact_record(scope, table)
    assert_current(scope, owner, run_id, batch_id, tickets, binding_scope, local_frontiers)
    return {"authority": AUTHORITY, "scope": scope, "table": table, "storage_proof_json": text,
            "scope_limit": "literal schema fixtures; actual producer and pruned selector unqualified"}
