"""Two fixed real MiniLM comparisons. Called by the existing admitted Owner.

Exactly four attempted ORT calls on the successful path: legacy and observed for
each text. No download, dependency installation, retry, sampling or learned head.
The caller retains this record even on failure, plus each successful packet.
"""
import json
import struct
import time

from .encoder import canonical
from .minilm_text_frontend import MiniLmTextFrontendV1, invocation_digest, sha

TEXTS = (
    "The agent will report the result on 2026-12-22.",
    "alpha " * 160,
)


def run_real_checks(frontend, scopes, record, accept_packet):
    if type(frontend) is not MiniLmTextFrontendV1:
        raise ValueError("original real MiniLM frontend required")
    if type(scopes) is not list or len(scopes) != 2:
        raise ValueError("two fixed admitted invocation scopes required")
    if type(record) is not dict or record:
        raise ValueError("fresh caller-owned evidence record required")
    if frontend.encoder.calls != 0:
        raise ValueError("fresh admitted frontend required")
    began = time.perf_counter()
    record.update(schema="hepta.minilm-text.real-checks.v1", cases=[],
                  legacy_encode_attempts=0, legacy_encode_returns=0, observed_encode_attempts=0,
                  observed_encode_returns=0, returned_encode_calls=0,
                  first_error=None, passed=False,
                  model_load_seconds=frontend.encoder.load_seconds,
                  model_source_bytes=frontend.encoder.base_bytes,
                  full_model_mac=None, physical_energy=None, billing=None)
    try:
        for index, text in enumerate(TEXTS):
            scope = scopes[index]
            invocation_digest(text, scope, frontend.selection)
            if (scope["request_id"] != f"text-emit-{index}" or scope["principal_id"] != "subject"
                    or scope["purpose_id"] != "reader" or scope["scope_id"] != "scope"
                    or scope["generation"] != 1 or scope["authority_epoch"] != 1
                    or scope["expires_at_ms"] <= time.time_ns() // 1000000):
                raise ValueError("fixed fresh protocol scope required before any forward")
        record["scope_preflight_complete"] = True
        for index, text in enumerate(TEXTS):
            row = {"index": index, "text_sha256": sha(text.encode("utf-8")),
                   "legacy_complete": False, "legacy_forward_attempts": None,
                   "legacy_forward_returns": None, "legacy_forward_upper_bound": 1,
                   "observed": {}, "word_equal": None,
                   "packet_saved": False}
            record["cases"].append(row)
            record["legacy_encode_attempts"] += 1
            before = frontend.encoder.calls
            legacy = frontend.encoder.encode([text])
            record["legacy_encode_returns"] += 1
            row["legacy_complete"] = True
            # The unobserved legacy path exposes no exact failed-forward counter.
            # A returned encode establishes one successful forward; failure stays null.
            row["legacy_forward_attempts"] = row["legacy_forward_returns"] = 1
            record["returned_encode_calls"] += 1
            if legacy.shape != (1, 384) or str(legacy.dtype) != "float64":
                raise ValueError("legacy output profile")
            if frontend.encoder.calls != before + 1:
                raise ValueError("legacy actual call count")
            words = [struct.pack(">d", float(x)).hex() for x in legacy[0]]
            row["legacy_f64_be"] = words
            record["observed_encode_attempts"] += 1
            packet = frontend.encode_packet(text, scopes[index], row["observed"])
            record["observed_encode_returns"] += 1
            record["returned_encode_calls"] += 1
            decoded = json.loads(packet)
            row["word_equal"] = decoded["embedding_f64_be"] == words
            if not row["word_equal"]:
                raise ValueError("observed path changed original MiniLM word output")
            if index == 0 and decoded["normalized_text"] != "the agent will report the result on date.":
                raise ValueError("original normalization contract")
            if index == 1 and len(decoded["token_ids"]) != 128:
                raise ValueError("original max128 truncation not observed")
            invocation = canonical({"text": text, "scope": scopes[index],
                                    "selection": dict(frontend.selection)})
            # Existing outer writer owns create-only/readback/fsync/total budget.
            # This callback is invoked once per completed fixed case; never retried.
            saved = accept_packet(index, packet, invocation)
            expected = {"packet_bytes": len(packet), "packet_sha256": sha(packet),
                        "invocation_bytes": len(invocation), "invocation_sha256": sha(invocation)}
            if saved != expected:
                raise ValueError("original writer did not return full exact packet pins")
            row["saved"] = expected
            row["packet_saved"] = True
        if (record["legacy_encode_attempts"], record["legacy_encode_returns"],
                record["observed_encode_attempts"], record["observed_encode_returns"]) != (2, 2, 2, 2):
            raise ValueError("fixed real-call count")
        if record["returned_encode_calls"] != 4 or frontend.encoder.calls != 4:
            raise ValueError("fixed completed forward count")
        record["passed"] = True
    except Exception as error:
        record["first_error"] = {"type": type(error).__name__, "message": str(error)}
        raise
    finally:
        # Uninstrumented legacy failures have a bounded but unknown 0..1
        # forward prefix. The observed path retains exact per-call counters.
        uncertain = sum(1 for row in record["cases"] if row["legacy_forward_attempts"] is None)
        known_attempts = sum((row["legacy_forward_attempts"] or 0)
            + row["observed"].get("encoder", {}).get("forward_attempts", 0)
            for row in record["cases"])
        known_returns = sum((row["legacy_forward_returns"] or 0)
            + row["observed"].get("encoder", {}).get("forward_returns", 0)
            for row in record["cases"])
        record["actual_forward_attempts"] = known_attempts if uncertain == 0 else None
        record["actual_forward_returns"] = known_returns if uncertain == 0 else None
        record["actual_forward_attempt_bounds"] = [known_attempts, known_attempts + uncertain]
        record["actual_forward_return_bounds"] = [known_returns, known_returns + uncertain]
        record["elapsed_seconds"] = time.perf_counter() - began
    return record
