"""Opt-in request identity and actual decoded-text projection; no model or owner."""
import hashlib
import json
from audio_input import need

SCHEMA = "hepta.omni.audio-text.owner-binding.v1"
INPUT_CONTRACT_SHA256 = "73b5e5762c8b2c1553e99c142ffbd6aa57c6c8ab5fdd8c511242e9c31b0b0569"
MEDIA_TYPE = "text/plain; charset=utf-8"
INTEGER_FIELDS = {"session_id", "decision_version", "predecessor_version", "state",
    "remaining_refinements", "remaining_units", "value_bits", "modeled_cost_units",
    "worker_generation", "maximum_tokens", "deadline_ms"}
DIGEST_FIELDS = {"observation_digest", "task_digest", "validator_digest", "model_digest",
    "model_manifest_digest", "payload_digest"}
FIELDS = INTEGER_FIELDS | DIGEST_FIELDS | {"schema", "action", "request_id",
    "reservation_id", "requested_media_type"}


def freeze_binding(value):
    need(type(value) is dict and set(value) == FIELDS, "audio_owner_binding_fields")
    for name in INTEGER_FIELDS:
        need(type(value[name]) is int and 0 <= value[name] < 1 << 64,
             "audio_owner_binding_integer")
    for name in DIGEST_FIELDS:
        text = value[name]
        need(type(text) is str and len(text) == 64 and
             all(c in "0123456789abcdef" for c in text) and text != "0" * 64,
             "audio_owner_binding_digest")
    for name in ("request_id", "reservation_id"):
        text = value[name]
        need(type(text) is str and 0 < len(text) <= 128 and text.isascii() and
             all(c.isalnum() or c in "-_." for c in text), "audio_owner_binding_identity")
    need(value["schema"] == SCHEMA and value["action"] == "emit" and
         value["requested_media_type"] == MEDIA_TYPE and
         value["payload_digest"] == INPUT_CONTRACT_SHA256 and
         value["maximum_tokens"] == 32 and value["session_id"] > 0 and
         value["worker_generation"] > 0 and value["deadline_ms"] > 0 and
         value["decision_version"] == value["predecessor_version"] + 1 and
         value["modeled_cost_units"] <= value["remaining_units"],
         "audio_owner_fixed_emit_request")
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    need(len(raw.encode("utf-8")) <= 4096, "audio_owner_binding_bytes")
    return json.loads(raw)


def actual_text_payload(report):
    # This call occurs only after the original inference and observer cleanup.
    # It projects their retained return values; callers cannot supply completion.
    need(report["passed"] is True and not report["cleanup_errors"] and
         "error_type" not in report and "cleanup_traceback" not in report,
         "audio_owner_actual_success_before_projection")
    text = report["decoded_text"]
    ids, strings = report["generated_token_ids"], report["generated_token_strings"]
    need(type(text) is str and bool(text.strip()) and len(ids) == len(strings) == 32 and
         all(type(i) is int and 0 <= i < 176264 and i != 151666 for i in ids) and
         report["remaining_masks"] == 0 and not report["nontext_media_positions"],
         "audio_owner_actual_text_payload")
    raw = text.encode("utf-8")
    need(0 < len(raw) <= 16384, "audio_owner_text_bytes")
    return {"media_type": MEDIA_TYPE, "encoding": "utf-8", "bytes": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest(),
            "semantic_accuracy_evaluated": False, "full_physical_mac": None}
