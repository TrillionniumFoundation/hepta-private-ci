"""Pure research-schema checks. No production wire codec, I/O or authority.

All accepted owner/lease/Outcome records remain unauthenticated projections.
Do not use a successful return as permission to dispatch, mutate or publish.
"""
import hashlib
import json
import re

MAX_BYTES = 65536
MAX_NODES = 4096
MAX_DEPTH = 16
MAX_UINT = (1 << 64) - 1
ROLES = ("model", "body", "parent_head", "tokenizer", "preprocessor",
         "gate_rules", "gate_body", "patch", "router", "head_kernel",
         "software", "source_freeze")
FIXED = (
    ("gate_rules", 2391,
     "4d408add4bf6764dd6daeea5272c6fe1ca68f3900f3ee6f39b815ea152acad01"),
    ("gate_body", 7776,
     "61ae99a3bbdfcab023833442ab3c9e2effd0cde38b4841c145db41a2661b8744"),
    ("patch", 1536,
     "3b02be7c8a3504e9b51f84e45128973757061883c976f5b83a06f52c9b62d4a7"),
)


class SchemaError(ValueError):
    pass


def require(condition, code):
    if not condition:
        raise SchemaError(code)


def fields(value, names, code):
    require(type(value) is dict and set(value) == set(names.split()), code)


def uint(value, code, positive=False):
    require(type(value) is int and 0 <= value <= MAX_UINT, code)
    require(not positive or value != 0, code)
    return value


def ident(value, code):
    require(type(value) is str
            and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,95}", value), code)


def digest(value, code):
    require(type(value) is str and re.fullmatch(r"[0-9a-f]{64}", value)
            and value != "0" * 64, code)


def pin(value, code):
    fields(value, "bytes sha256", code)
    uint(value["bytes"], code, positive=True)
    digest(value["sha256"], code)


def _pairs(pairs):
    require(len(pairs) <= 64, "OBJECT_CAP")
    out = {}
    for key, value in pairs:
        require(key not in out, "DUPLICATE_KEY")
        out[key] = value
    return out


def _integer(text):
    require(len(text) <= 20 and text.isdigit(), "JSON_INTEGER")
    return uint(int(text), "JSON_INTEGER")


def _number(_):
    raise SchemaError("FLOAT_OR_NONFINITE")


def _load(raw):
    require(type(raw) is bytes and 0 < len(raw) <= MAX_BYTES, "RAW_BYTES")
    try:
        obj = json.loads(raw.decode("ascii"), object_pairs_hook=_pairs,
                         parse_int=_integer, parse_float=_number,
                         parse_constant=_number)
    except (UnicodeError, json.JSONDecodeError, RecursionError) as exc:
        raise SchemaError("JSON_PARSE") from exc
    stack, count = [(obj, 0)], 0
    while stack:
        value, depth = stack.pop()
        count += 1
        require(count <= MAX_NODES and depth <= MAX_DEPTH, "JSON_WORK_CAP")
        if type(value) is dict:
            for key, child in value.items():
                require(len(key) <= 96 and key.isascii()
                        and all(32 <= ord(c) < 127 for c in key), "JSON_KEY")
                stack.append((child, depth + 1))
        elif type(value) is list:
            require(len(value) <= 64, "ARRAY_CAP")
            stack.extend((child, depth + 1) for child in value)
        elif type(value) is str:
            require(len(value) <= 512 and value.isascii()
                    and all(32 <= ord(c) < 127 for c in value), "JSON_STRING")
        else:
            require(value is None or type(value) in (int, bool), "JSON_TYPE")
    return obj


def _binding(domain, obj):
    raw = json.dumps(obj, sort_keys=True, ensure_ascii=True, allow_nan=False,
                     separators=(",", ":")).encode("ascii")
    require(len(raw) <= MAX_BYTES, "CANONICAL_CAP")
    return hashlib.sha256(("pft.research-field." + domain + ".v1").encode("ascii")
                          + b"\0" + raw).hexdigest()


def _result(kind, **details):
    return {
        "schema": "pft.research-field-schema-result.v1",
        "kind": kind, "structural_consistency": True,
        "payload_bytes_verified": False, "authority_verified": False,
        "durability_verified": False, "native_output_verified": False,
        "dispatch_authorized": False, "publication_authorized": False,
        "production_adoption": False, **details,
    }


def _owner(value):
    fields(value, "owner_id cell_id principal_digest lease_authority_id "
           "publication_authority_id witness_owner_id ledger_owner_id",
           "OWNER_FIELDS")
    for key in ("owner_id", "cell_id", "lease_authority_id",
                "publication_authority_id", "witness_owner_id", "ledger_owner_id"):
        ident(value[key], "OWNER_ID")
    digest(value["principal_digest"], "PRINCIPAL")
    require(value["witness_owner_id"] != value["owner_id"],
            "SEPARATE_WITNESS_OWNER")


def _bundle(raw):
    obj = _load(raw)
    fields(obj, "schema generation owner routing_mode semantics artifacts",
           "BUNDLE_FIELDS")
    require(obj["schema"] == "pft.research-field-bundle.v1", "BUNDLE_SCHEMA")
    uint(obj["generation"], "GENERATION", positive=True)
    _owner(obj["owner"])
    require(obj["routing_mode"] in ("frozen_gate", "parent_only"), "ROUTING")
    expected = {
        "hidden_dtype": "f32le", "hidden_width": 128, "vocabulary": 50304,
        "head": "untied_linear_no_bias", "output_dtype": "f32le",
        "editable_rows": [0, 2502, 4797], "gate_scale": 65536,
        "gate_domain_abs": 256, "gate_centers": 12, "ball_boundary": "closed",
        "hit_action": "same_absolute_patch_once", "invalid_query": "parent",
        "feature_scope": "last_position", "body_calls_per_request": 1,
    }
    require(_binding("semantics", obj["semantics"])
            == _binding("semantics", expected), "F32_VOCAB_CONTRACT")
    require(type(obj["artifacts"]) is dict
            and set(obj["artifacts"]) == set(ROLES), "ARTIFACT_ROLES")
    for role in ROLES:
        pin(obj["artifacts"][role], "ARTIFACT_PIN")
    for role, size, sha in FIXED:
        require(obj["artifacts"][role] == {"bytes": size, "sha256": sha},
                "FROZEN_GATE_OR_PATCH")
    return obj, _binding("bundle", obj)


def validate_bundle(raw):
    """Check bounded declarations only; do not read or authenticate payloads."""
    bundle, bid = _bundle(raw)
    return _result("bundle", bundle_id=bid, generation=bundle["generation"],
                   routing_mode=bundle["routing_mode"])


def _clock(value):
    fields(value, "epoch micros", "CLOCK_FIELDS")
    ident(value["epoch"], "CLOCK_EPOCH")
    uint(value["micros"], "CLOCK_TIME")


def _scope(value, bundle):
    fields(value, "agent_id cell_id run_id principal_digest", "SCOPE_FIELDS")
    for key in ("agent_id", "cell_id", "run_id"):
        ident(value[key], "SCOPE_ID")
    digest(value["principal_digest"], "SCOPE_PRINCIPAL")
    require(value["cell_id"] == bundle["owner"]["cell_id"]
            and value["principal_digest"] == bundle["owner"]["principal_digest"],
            "SCOPE_OWNER")
    return _binding("scope", value)


def _snapshot(value, bundle, bid):
    fields(value, "bundle_id generation definition_digest source_frontier "
           "writer_epoch revision checkpoint_digest pending_request",
           "SNAPSHOT_FIELDS")
    require(value["bundle_id"] == bid
            and type(value["generation"]) is int
            and value["generation"] == bundle["generation"], "SNAPSHOT_BUNDLE")
    for key in ("definition_digest", "source_frontier"):
        digest(value[key], "SNAPSHOT_DIGEST")
    uint(value["writer_epoch"], "WRITER_EPOCH", positive=True)
    uint(value["revision"], "REVISION")
    if value["checkpoint_digest"] is not None:
        digest(value["checkpoint_digest"], "CHECKPOINT")
    if value["pending_request"] is not None:
        ident(value["pending_request"], "PENDING_ID")
    # Pending is separately checked; all original snapshot coordinates bind.
    return _binding("snapshot", {k: v for k, v in value.items()
                                  if k != "pending_request"})


def _lease(value, bundle, bid, snapshot, scope_id, clock):
    fields(value, "lease_id issuer_id scope_binding bundle_id generation "
           "writer_epoch source_frontier clock_epoch issued_us expires_us "
           "receipt", "LEASE_FIELDS")
    ident(value["lease_id"], "LEASE_ID")
    ident(value["issuer_id"], "LEASE_ISSUER")
    require(value["issuer_id"] == bundle["owner"]["lease_authority_id"], "LEASE_OWNER")
    require(value["scope_binding"] == scope_id and value["bundle_id"] == bid
            and type(value["generation"]) is int
            and value["generation"] == bundle["generation"], "LEASE_BINDING")
    require(type(value["writer_epoch"]) is int
            and value["writer_epoch"] == snapshot["writer_epoch"]
            and value["source_frontier"] == snapshot["source_frontier"],
            "LEASE_FENCE")
    require(value["clock_epoch"] == clock["epoch"], "LEASE_CLOCK")
    uint(value["issued_us"], "LEASE_ISSUED")
    uint(value["expires_us"], "LEASE_EXPIRES")
    require(value["issued_us"] < value["expires_us"], "LEASE_INTERVAL")
    pin(value["receipt"], "LEASE_RECEIPT")
    return _binding("lease", value)


def validate_inference(bundle_raw, plan_raw, clock):
    """Validate a proposed dispatch or read-only recovery, without doing either."""
    _clock(clock)
    bundle, bid = _bundle(bundle_raw)
    plan = _load(plan_raw)
    fields(plan, "schema mode scope owner_view request lease durable_intent "
           "observation", "INFERENCE_FIELDS")
    require(plan["schema"] == "pft.research-field-inference-plan.v1",
            "INFERENCE_SCHEMA")
    require(plan["mode"] in ("prepare_dispatch", "readback"), "INFERENCE_MODE")
    sid = _scope(plan["scope"], bundle)
    view = plan["owner_view"]
    vid = _snapshot(view, bundle, bid)
    lid = _lease(plan["lease"], bundle, bid, view, sid, clock)
    req = plan["request"]
    fields(req, "request_id bundle_id scope_binding input clock_epoch "
           "issued_us deadline_us output_contract", "REQUEST_FIELDS")
    ident(req["request_id"], "REQUEST_ID")
    require(req["bundle_id"] == bid and req["scope_binding"] == sid,
            "REQUEST_BINDING")
    pin(req["input"], "INPUT_PIN")
    require(req["clock_epoch"] == clock["epoch"], "REQUEST_CLOCK")
    require(req["output_contract"] == "last-position-full-vocabulary-f32le",
            "REQUEST_OUTPUT")
    for key in ("issued_us", "deadline_us"):
        uint(req[key], "REQUEST_TIME")
    require(plan["lease"]["issued_us"] <= req["issued_us"]
            < req["deadline_us"] <= plan["lease"]["expires_us"], "TIME_ORDER")
    rid = _binding("inference-request", req)
    intent = plan["durable_intent"]
    fields(intent, "operation_id request_binding snapshot_binding "
           "lease_binding clock_epoch recorded_us receipt", "INTENT_FIELDS")
    require(intent["operation_id"] == req["request_id"]
            and intent["request_binding"] == rid
            and intent["snapshot_binding"] == vid
            and intent["lease_binding"] == lid, "INTENT_BINDING")
    require(intent["clock_epoch"] == clock["epoch"], "INTENT_CLOCK")
    uint(intent["recorded_us"], "INTENT_TIME")
    require(req["issued_us"] <= intent["recorded_us"] < req["deadline_us"]
            and intent["recorded_us"] <= clock["micros"], "INTENT_TIME_ORDER")
    pin(intent["receipt"], "INTENT_RECEIPT")
    late = clock["micros"] >= req["deadline_us"]
    if plan["mode"] == "prepare_dispatch":
        require(view["pending_request"] is None, "PENDING_BLOCKS_DISPATCH")
        require(plan["observation"] is None, "OBSERVED_REQUEST_NO_REDISPATCH")
        require(not late and clock["micros"] < plan["lease"]["expires_us"],
                "DISPATCH_EXPIRED")
        return _result("dispatch_plan", bundle_id=bid, request_binding=rid,
                       recommendation="owner_must_authenticate_and_recheck_live",
                       durable_before_dispatch_required=True, executed=False)
    require(view["pending_request"] == req["request_id"], "ORIGINAL_PENDING")
    observation = plan["observation"]
    status = "unavailable"
    if observation is not None:
        fields(observation, "request_binding bundle_id scope_binding "
               "lease_binding status observed_us receipt output cost "
               "complete_cost_observed", "OBSERVATION_FIELDS")
        require(observation["request_binding"] == rid
                and observation["bundle_id"] == bid
                and observation["scope_binding"] == sid
                and observation["lease_binding"] == lid, "OBSERVATION_BINDING")
        status = observation["status"]
        require(status in ("pending", "unknown", "succeeded", "failed",
                           "cancelled"), "OBSERVATION_STATUS")
        uint(observation["observed_us"], "OBSERVATION_TIME")
        require(intent["recorded_us"] <= observation["observed_us"]
                <= clock["micros"], "OBSERVATION_TIME_ORDER")
        pin(observation["receipt"], "OBSERVATION_RECEIPT")
        if observation["output"] is not None:
            pin(observation["output"], "OBSERVATION_OUTPUT")
        require(status != "succeeded" or observation["output"] is not None,
                "SUCCESS_REQUIRES_OUTPUT")
        cost = observation["cost"]
        fields(cost, "cpu_us wall_us peak_rss_bytes", "COST_FIELDS")
        for value in cost.values():
            if value is not None:
                uint(value, "OBSERVED_COST")
        require(type(observation["complete_cost_observed"]) is bool,
                "COST_COMPLETENESS")
        if observation["complete_cost_observed"]:
            require(status in ("succeeded", "failed", "cancelled")
                    and all(value is not None for value in cost.values()),
                    "COMPLETE_COST")
    unresolved = status in ("unavailable", "pending", "unknown")
    return _result("readback_plan", bundle_id=bid, request_binding=rid,
                   original_request_only=True, may_redispatch=False,
                   unresolved=unresolved, observed_status=status,
                   expired_for_decision=late,
                   recommendation=("retain_pending_and_read_only_original"
                                   if unresolved else
                                   "owner_verify_then_abstain_if_expired"),
                   executed=False)


def validate_transition(current_raw, next_raw, plan_raw, clock,
                        retained_raw=None):
    """Check a research CAS plan. Never write a journal, witness, grant or ref."""
    _clock(clock)
    current, cid = _bundle(current_raw)
    candidate, nid = _bundle(next_raw)
    require(candidate["owner"] == current["owner"], "TRANSITION_OWNER")
    require(candidate["generation"] == current["generation"] + 1,
            "FRESH_GENERATION")
    plan = _load(plan_raw)
    fields(plan, "schema mode scope owner_view lease expected_snapshot_binding "
           "successor permit witness outcome retained_receipt",
           "TRANSITION_FIELDS")
    require(plan["schema"] == "pft.research-field-publication-plan.v1",
            "TRANSITION_SCHEMA")
    require(plan["mode"] in ("publish", "rollback"), "TRANSITION_MODE")
    sid = _scope(plan["scope"], current)
    view = plan["owner_view"]
    vid = _snapshot(view, current, cid)
    require(view["pending_request"] is None, "PENDING_BLOCKS_PUBLICATION")
    require(plan["expected_snapshot_binding"] == vid, "EXPECTED_CAS")
    lid = _lease(plan["lease"], current, cid, view, sid, clock)
    require(plan["lease"]["issued_us"] <= clock["micros"]
            < plan["lease"]["expires_us"], "PUBLICATION_LEASE_EXPIRED")
    successor = plan["successor"]
    fields(successor, "bundle_id generation revision writer_epoch "
           "source_frontier generation_record", "SUCCESSOR_FIELDS")
    require(successor["bundle_id"] == nid
            and type(successor["generation"]) is int
            and successor["generation"] == candidate["generation"],
            "SUCCESSOR_BUNDLE")
    uint(successor["revision"], "SUCCESSOR_REVISION")
    uint(successor["writer_epoch"], "SUCCESSOR_EPOCH")
    require(successor["revision"] == view["revision"] + 1
            and successor["writer_epoch"] == view["writer_epoch"] + 1,
            "SUCCESSOR_FRESH_FENCE")
    digest(successor["source_frontier"], "SUCCESSOR_FRONTIER")
    require(successor["source_frontier"] != view["source_frontier"],
            "SUCCESSOR_FRONTIER_UNCHANGED")
    pin(successor["generation_record"], "GENERATION_RECORD")
    next_view_id = _binding("successor", successor)
    evidence_bundle, evidence_id = candidate, nid
    if plan["mode"] == "rollback":
        require(retained_raw is not None, "RETAINED_BUNDLE_REQUIRED")
        retained, retained_id = _bundle(retained_raw)
        require(retained["owner"] == current["owner"]
                and retained["generation"] < current["generation"],
                "RETAINED_GENERATION")
        require(candidate["routing_mode"] == retained["routing_mode"]
                and candidate["semantics"] == retained["semantics"]
                and candidate["artifacts"] == retained["artifacts"],
                "ROLLBACK_PAYLOAD_MISMATCH")
        pin(plan["retained_receipt"], "RETAINED_RECEIPT")
        evidence_bundle, evidence_id = retained, retained_id
    else:
        require(retained_raw is None and plan["retained_receipt"] is None,
                "UNEXPECTED_RETAINED")
    permit = plan["permit"]
    fields(permit, "issuer_id principal_digest operation_id purpose "
           "expected_snapshot_binding current_bundle_id next_bundle_id "
           "successor_binding lease_binding receipt", "PERMIT_FIELDS")
    ident(permit["operation_id"], "PERMIT_OPERATION")
    require(permit["issuer_id"] == current["owner"]["publication_authority_id"]
            and permit["principal_digest"] == current["owner"]["principal_digest"],
            "PERMIT_OWNER")
    require(permit["purpose"] == plan["mode"]
            and permit["expected_snapshot_binding"] == vid
            and permit["current_bundle_id"] == cid
            and permit["next_bundle_id"] == nid
            and permit["successor_binding"] == next_view_id
            and permit["lease_binding"] == lid, "PERMIT_BINDING")
    pin(permit["receipt"], "PERMIT_REFERENCE")
    witness = plan["witness"]
    fields(witness, "witness_owner_id expected_snapshot_binding "
           "current_bundle_id next_bundle_id successor_binding receipt",
           "WITNESS_FIELDS")
    ident(witness["witness_owner_id"], "WITNESS_OWNER")
    require(witness["witness_owner_id"] == current["owner"]["witness_owner_id"],
            "WITNESS_AUTHORITY")
    require(witness["expected_snapshot_binding"] == vid
            and witness["current_bundle_id"] == cid
            and witness["next_bundle_id"] == nid
            and witness["successor_binding"] == next_view_id, "WITNESS_BINDING")
    pin(witness["receipt"], "WITNESS_REFERENCE")
    outcome = plan["outcome"]
    fields(outcome, "ledger_owner_id run_id episode_id decision_id "
           "objective_digest subject_bundle_id subject_generation "
           "evaluation_scope scope_binding input decision_receipt "
           "native_receipt outcome_receipt ledger_head terminality",
           "OUTCOME_REFERENCE_FIELDS")
    for key in ("ledger_owner_id", "run_id", "episode_id", "decision_id"):
        ident(outcome[key], "OUTCOME_ID")
    require(outcome["ledger_owner_id"] == current["owner"]["ledger_owner_id"],
            "OUTCOME_LEDGER_OWNER")
    for key in ("objective_digest", "ledger_head"):
        digest(outcome[key], "OUTCOME_DIGEST")
    evidence_scope = _scope(outcome["evaluation_scope"], evidence_bundle)
    require(outcome["scope_binding"] == evidence_scope
            and outcome["run_id"] == outcome["evaluation_scope"]["run_id"],
            "OUTCOME_RUN_SCOPE")
    require(outcome["subject_bundle_id"] == evidence_id
            and type(outcome["subject_generation"]) is int
            and outcome["subject_generation"] == evidence_bundle["generation"],
            "OUTCOME_SUBJECT")
    require(outcome["terminality"] == "terminal", "OUTCOME_TERMINALITY")
    for key in ("input", "decision_receipt", "native_receipt", "outcome_receipt"):
        pin(outcome[key], "OUTCOME_REFERENCE_PIN")
    return _result("publication_plan", current_bundle_id=cid,
                   next_bundle_id=nid, expected_snapshot_binding=vid,
                   proposed_successor_binding=next_view_id,
                   evidence_bundle_id=evidence_id, mode=plan["mode"],
                   preserve_prior_journals=True, mutation_performed=False,
                   recommendation="authoritative_owners_must_verify_and_CAS")
