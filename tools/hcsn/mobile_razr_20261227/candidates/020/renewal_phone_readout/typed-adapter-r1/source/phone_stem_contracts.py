"""HOST-only typed phone-stem event codec. It cannot authorize or execute an action.

Public inputs are tokens minted by the pinned historical corpus verifier, never
serialized booleans supplied by a model. Python module privacy is a trusted-code
boundary, not a sandbox against arbitrary code executing in this interpreter.
"""
from dataclasses import dataclass, field
from enum import Enum
import hashlib
import json
import math
import struct
import threading

FEATURE_ABI = "hepta.phone-stem.candidate32-effect-events.v1"
KERNEL_INPUT_ABI = "explicit-numeric32-box-v1"
OUTPUT_ABI = "UNADAPTED:typed-receipt-memory-v1;other-six-families-numeric-v1"
MODEL_SHA = "101fee84aec8868f4c41004f77f78ed385d3bb5a3ed3991c1ca101bc38107fc6"
CORE_PAYLOAD_SHA = "58271c3b2e804d9e6724a97ed5aea2a0c21459144a26b5c234e58169ae4d8b09"
OLD_MODEL_SHA = "cf801d92029d8d346abf6cd53b22356f80ce48cff913738292f02db0a2a1aced"
_SEAL = object()

class Refused(ValueError):
    def __init__(self, code):
        self.code = code
        super().__init__(code)

def need(condition, code):
    if not condition:
        raise Refused(code)

def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False).encode()).hexdigest()

def float_hash(value):
    return hashlib.sha256(struct.pack("<"+"f"*len(value), *value)).hexdigest()

def original_features(value):
    need(type(value) in (list, tuple) and len(value) == 32, "OLD_FEATURE_SHAPE")
    need(all(type(x) in (int, float) and math.isfinite(x) and 0 <= x <= 1 for x in value),
         "OLD_FEATURE_DOMAIN")
    need(value[0] == 1 and value[31] == 1, "ORIGINAL_INTENT_AND_BIAS_CONTRACT")
    try:
        stored = struct.unpack("<32f", struct.pack("<32f", *value))
    except (OverflowError, struct.error):
        raise Refused("OLD_FEATURE_F32_STORAGE")
    need(all(a == b for a, b in zip(value, stored)), "OLD_FEATURE_F32_STORAGE")
    return tuple(float(x) for x in value)

class Outcome(Enum):
    VERIFIED_SUCCESS = "VERIFIED_SUCCESS"
    VERIFIED_FAILURE = "VERIFIED_FAILURE"
    UNKNOWN = "UNKNOWN"
    RETIRED_UNCLAIMED = "RETIRED_UNCLAIMED"

@dataclass(frozen=True)
class Binding:
    episode_id: str
    task_id: str
    owner_sha256: str
    generation: str
    runtime_generation: str
    target_sha256: str
    original_deadline_ms: int

@dataclass(frozen=True, init=False)
class VerifiedEvent:
    binding: Binding
    ordinal: int
    kind: str
    elapsed_ms: int
    event_id: str
    rows: tuple
    outcome: object
    semantic_role: str
    evidence_sha256: tuple
    supervision: tuple
    _issuer: object = field(repr=False)
    def __init__(self, seal, issuer, binding, ordinal, kind, elapsed_ms, event_id,
                 rows=(), outcome=None, semantic_role="", evidence_sha256=(),
                 supervision=()):
        need(seal is _SEAL, "VERIFIED_EVENT_CONSTRUCTOR_PRIVATE")
        for key, value in locals().copy().items():
            if key not in ("self", "seal"):
                object.__setattr__(self, "_issuer" if key == "issuer" else key, value)

class VerifiedCorpus:
    """Only historical_sources issues this object after its exact source checks."""
    def __init__(self, seal, source_pins):
        need(seal is _SEAL, "VERIFIED_CORPUS_CONSTRUCTOR_PRIVATE")
        self._issuer = object()
        self._events = {}
        self._bindings = {}
        self._complete_success = {}
        self._source_pins_json = json.dumps(source_pins, sort_keys=True, allow_nan=False)
    @property
    def source_pins(self):
        return json.loads(self._source_pins_json)
    def _add(self, seal, binding, events, complete_success):
        need(seal is _SEAL and binding.episode_id not in self._events, "CORPUS_ISSUANCE")
        made = []
        for ordinal, event in enumerate(events):
            need(event["kind"] in ("candidate_batch", "effect", "terminal", "retired", "unknown"),
                 "EVENT_KIND")
            labels = []
            for label in event.get("supervision", ()):
                need(type(label) is dict and set(label) == {"label_kind", "legacy_head_index", "role", "source_fact_sha256"}, "SUPERVISION_FIELDS")
                need(type(label["legacy_head_index"]) is int and 0 <= label["legacy_head_index"] < 28, "SUPERVISION_HEAD")
                need(event.get("outcome") is Outcome.VERIFIED_SUCCESS and label["label_kind"] == "verified_environment_effect"
                     and label["source_fact_sha256"] in event["evidence_sha256"], "SUPERVISION_ORIGINAL_FACT")
                labels.append(tuple(label[k] for k in ("label_kind", "legacy_head_index", "role", "source_fact_sha256")))
            made.append(VerifiedEvent(_SEAL, self._issuer, binding, ordinal,
                event["kind"], event["elapsed_ms"], event["event_id"],
                tuple(event.get("rows", ())), event.get("outcome"),
                event.get("semantic_role", ""), tuple(event["evidence_sha256"]),
                tuple(labels)))
        self._events[binding.episode_id] = tuple(made)
        self._bindings[binding.episode_id] = binding
        self._complete_success[binding.episode_id] = bool(complete_success)
    def episodes(self):
        return tuple(sorted(self._events))
    def events(self, episode_id):
        need(episode_id in self._events, "UNVERIFIED_EPISODE")
        return self._events[episode_id]
    def successful_episodes(self):
        return tuple(x for x in self.episodes() if self._complete_success[x])
    def ledger(self, episode_id, *, historical_only):
        need(historical_only is True, "LIVE_ADAPTER_NOT_IMPLEMENTED")
        need(episode_id in self._bindings, "UNVERIFIED_EPISODE")
        return HistoricalLedger(self, self._bindings[episode_id])

class HistoricalLedger:
    """One-pass export ledger. It does not execute the numerical stem or commit it."""
    def __init__(self, corpus, binding):
        self._corpus, self.binding = corpus, binding
        self._owner = threading.get_ident()
        self._next, self._last_time, self._receipt = 0, -1, 0
        self._used = set()
        self._closed = False
    def encode(self, event):
        need(threading.get_ident() == self._owner, "ORIGINAL_EXPORT_THREAD_REQUIRED")
        need(not self._closed, "EXPORT_EPISODE_CLOSED")
        need(type(event) is VerifiedEvent and event._issuer is self._corpus._issuer,
             "VERIFIED_EVENT_CAPABILITY_REQUIRED")
        need(event.binding == self.binding and any(event is v for v in self._corpus.events(self.binding.episode_id)),
             "ORIGINAL_EVENT_OBJECT_REQUIRED")
        need(event.ordinal == self._next and event.event_id not in self._used,
             "EVENT_REPLAY_OR_ORDER")
        need(type(event.elapsed_ms) is int and self._last_time <= event.elapsed_ms < self.binding.original_deadline_ms,
             "ORIGINAL_EVENT_CLOCK_OR_DEADLINE")
        before, after = self._receipt, self._receipt
        result = {
            "schema": "hepta.phone-stem.historical-typed-event.v1",
            "episode_id": self.binding.episode_id, "ordinal": event.ordinal,
            "event_id": event.event_id, "kind": event.kind,
            "original_elapsed_ms": event.elapsed_ms,
            "original_deadline_ms": self.binding.original_deadline_ms,
            "feature_abi": FEATURE_ABI, "kernel_input_abi": KERNEL_INPUT_ABI,
            "model_payload_sha256": MODEL_SHA, "portable_core_payload_sha256": CORE_PAYLOAD_SHA,
            "output_abi": OUTPUT_ABI, "source_evidence_sha256": list(event.evidence_sha256),
            "historical_only": True, "grants_action_authority": False,
            "numeric_state_commit_allowed": False, "kernel_execution_performed": False,
            "new_runtime_core_id": None,
        }
        if event.kind == "candidate_batch":
            need(event.outcome is None and event.rows, "CANDIDATE_IS_NOT_A_RECEIPT")
            rows = []
            for row in event.rows:
                need(type(row) is tuple and len(row) == 6, "SEALED_CANDIDATE_ROW")
                features, role, selected, source_sha, parent_sha, source_graph_sha = row
                old = original_features(features)
                x = (0.0,) + old[1:]
                rows.append({
                    "features32": list(x), "legacy_features_sha256": float_hash(old),
                    "new_features_sha256": float_hash(x), "legacy_role": role,
                    "legacy_selected": selected, "source_numeric_sha256": source_sha,
                    "legacy_parent_state_sha256": parent_sha, "source_graph_sha256": source_graph_sha,
                    "legacy_selection_is_ground_truth": False,
                    "candidate_branch_only": True,
                })
            result.update(candidate_rows=rows, receipt_input=0,
                reason="Candidate intent, previous-effect flags and model scores cannot issue a receipt.",
                sibling_rows_share_one_event=True)
        else:
            need(type(event.outcome) is Outcome, "EXPLICIT_OUTCOME_REQUIRED")
            sign = {Outcome.VERIFIED_SUCCESS: 1, Outcome.VERIFIED_FAILURE: -1,
                    Outcome.UNKNOWN: 0, Outcome.RETIRED_UNCLAIMED: 0}[event.outcome]
            if event.kind == "retired":
                need(event.outcome is Outcome.RETIRED_UNCLAIMED, "RETIREMENT_IS_NOT_FAILURE")
            if event.kind == "unknown":
                need(event.outcome is Outcome.UNKNOWN, "UNKNOWN_IS_NOT_FAILURE")
            if event.kind in ("effect", "terminal"):
                need(event.outcome in (Outcome.VERIFIED_SUCCESS, Outcome.VERIFIED_FAILURE), "VERIFIED_FACT_KIND_REQUIRED")
            if sign:
                need(event.kind in ("effect", "terminal"), "VERIFIED_EFFECT_OR_TERMINAL_REQUIRED")
                after = sign
                result["receipt_features32"] = [float(sign)] + [0.0]*31
            else:
                result["receipt_features32"] = None
            result.update(outcome=event.outcome.value, receipt_input=sign,
                semantic_role=event.semantic_role,
                receipt_event_may_drive_future_shadow_step=bool(sign),
                unknown_or_retired_advances_numeric_state=False,
                supervision=[dict(zip(("label_kind", "legacy_head_index", "role", "source_fact_sha256"), v)) for v in event.supervision])
        result.update(last_verified_receipt_before=before, last_verified_receipt_after=after)
        # Only after the complete event has been checked and encoded.
        self._used.add(event.event_id)
        self._next += 1
        self._last_time = event.elapsed_ms
        self._receipt = after
        if event.kind in ("terminal", "unknown"):
            self._closed = True
        return result
    def authorize_dispatch(self, *args, **kwargs):
        raise Refused("NO_LIVE_DISPATCH_AUTHORITY")

def edit_admission(corpus, *, train, protect, holdout, target_source, feature71_materialized):
    """Validate data partitions; never execute an edit or certify a business model."""
    groups = (train, protect, holdout)
    need(all(type(g) in (list, tuple) for g in groups), "EXPLICIT_EPISODE_PARTITIONS")
    ids = [x for g in groups for x in g]
    need(all(type(x) is str and x in corpus.episodes() for x in ids), "UNVERIFIED_EPISODE")
    need(len(ids) == len(set(ids)), "EPISODE_LEAKAGE")
    need(target_source in ("verified_environment_effects", "unprovided"), "MODEL_OUTPUT_IS_NOT_ENVIRONMENT_TARGET")
    need(type(feature71_materialized) is bool, "FEATURE71_FLAG_TYPE")
    reasons = []
    successful = set(corpus.successful_episodes())
    if not train or not successful.intersection(train):
        reasons.append("NO_COMPLETE_SUCCESSFUL_TRAIN_EPISODE")
    if not successful.intersection(holdout):
        reasons.append("NO_INDEPENDENT_COMPLETE_SUCCESS_HELDOUT")
    if not protect:
        reasons.append("NO_PROTECTED_EPISODE")
    if target_source == "unprovided":
        reasons.append("NO_AUTHORED_FULL_PHONE_HEAD_TARGET_CONTRACT")
    # No new-core feature materializer is integrated with this historical codec.
    if feature71_materialized:
        raise Refused("UNTRUSTED_FEATURE71_MATERIALIZATION_CLAIM")
    reasons.append("NO_QUALIFIED_NEW_STEM_FEATURE71_REPLAY")
    reasons.append("PARTIAL_EFFECT_LABELS_DO_NOT_DEFINE_ALL_28_TARGET_COORDINATES")
    return {
        "schema": "hepta.phone-stem.readout-edit-admission.v1",
        "admitted": False, "blockers": reasons,
        "complete_successful_episodes": len(successful),
        "verified_negative_effect_samples": 0,
        "gradient_calls": 0, "optimizer_steps": 0, "weights_edited": False,
        "trained_accuracy_reported": False, "business_model_qualified": False,
    }

def validate_readout_matrix(features, targets, mask):
    """Pure shape/storage contract only; not evidence or edit admission."""
    need(type(features) in (list, tuple) and len(features) > 0, "FEATURE71_ROWS_REQUIRED")
    need(type(targets) in (list, tuple) and type(mask) in (list, tuple)
         and len(features) == len(targets) == len(mask), "TARGET_ROW_COUNT")
    for x, y, m in zip(features, targets, mask):
        need(type(x) in (list, tuple) and len(x) == 71 and
             all(type(v) in (int, float) and math.isfinite(v) for v in x), "FEATURE71_SHAPE_DOMAIN")
        need(type(y) in (list, tuple) and len(y) == 28 and
             all(type(v) in (int, float) and math.isfinite(v) for v in y), "HEAD28_TARGET_SHAPE_DOMAIN")
        need(type(m) in (list, tuple) and len(m) == 28 and all(type(v) is bool for v in m), "TARGET_MASK")
        need(all(m), "PARTIAL_TARGET_REQUIRES_EXPLICIT_MASKED_SOLVER")
        try:
            stored = struct.unpack("<28f", struct.pack("<28f", *y))
        except (OverflowError, struct.error):
            raise Refused("F32_TARGET_UNREPRESENTABLE")
        need(all(math.isfinite(v) for v in stored), "F32_TARGET_UNREPRESENTABLE")
    return {"shape_valid": True, "evidence_validated": False,
            "edit_admitted": False, "business_model_qualified": False}
