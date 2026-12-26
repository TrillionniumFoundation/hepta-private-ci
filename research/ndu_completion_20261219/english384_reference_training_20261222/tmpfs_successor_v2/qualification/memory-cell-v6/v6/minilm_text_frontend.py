"""Explicit English MiniLM -> full 384-word Q24 packet; no model download or projection.

The caller admits source files and the numerical runtime before constructing this
frontend. A packet is an execution record, not a source-use grant or remote proof.
Failed calls retain the caller's trace and are never retried here.
"""
import hashlib
import math
import struct
import time

from .encoder import MiniLMEncoder, canonical

SOURCE_SHA = "ab195e4569a99b0c8b0c6764e09f8abbe657acd0516159055b8e15fad0cdace9"
ENCODER_SHA = "8c9ab4a8c2402315d9720099f7e72559da6af12ea1440b030029ef3cd9ab75d2"
MODEL_SHA = "b941bf19f1f1283680f449fa6a7336bb5600bdcd5f84d10ddc5cd72218a0fd21"
TOKENIZER_SHA = "be50c3628f2bf5bb5e3a7f17b1f74611b2561a3a27eeab05e5aa30f411572037"
DIMENSION = 384
PACKET_CAP = 131072
SELECTION_FIELDS = ("encoder_impl_sha256", "frontend_impl_sha256", "runtime_sha256")
SCOPE_FIELDS = ("request_id", "principal_id", "purpose_id", "scope_id",
                "generation", "authority_epoch", "expires_at_ms")
PROFILE = {"source_sha256": SOURCE_SHA, "dimension": DIMENSION,
           "pooling": "masked-mean-l2", "native_batch": 1, "max_tokens": 128}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def digest_bytes(value):
    if (type(value) is not str or len(value) != 64
            or any(c not in "0123456789abcdef" for c in value)
            or value == "0" * 64):
        raise ValueError("nonzero lowercase SHA256 required")
    return bytes.fromhex(value)


def q24_rne(value):
    """Exact binary64 -> Q24, nearest integer with ties to even; no saturation."""
    value = float(value)
    if not math.isfinite(value) or not -8.0 <= value <= 8.0:
        raise ValueError("finite Q24 source outside [-8,8]")
    numerator, denominator = value.as_integer_ratio()
    magnitude, remainder = divmod(abs(numerator) << 24, denominator)
    twice = remainder << 1
    if twice > denominator or (twice == denominator and magnitude & 1):
        magnitude += 1
    return -magnitude if numerator < 0 else magnitude


def invocation_digest(text, scope, selection):
    if type(scope) is not dict or set(scope) != set(SCOPE_FIELDS):
        raise ValueError("complete invocation scope required")
    if type(selection) is not dict or set(selection) != set(SELECTION_FIELDS):
        raise ValueError("complete admitted execution selection required")
    if type(text) is not str or not text.strip() or not 1 <= len(text) <= 4096:
        raise ValueError("text must contain 1..4096 characters")
    raw = text.encode("utf-8", errors="strict")
    if len(raw) > 16384:
        raise ValueError("raw UTF8 cap")
    payload = bytearray(b"hepta.minilm-text.invocation.v1\0")
    for name in SCOPE_FIELDS[:4]:
        item = scope[name]
        if type(item) is not str or not item:
            raise ValueError("nonempty stable scope ID required")
        encoded = item.encode("utf-8", errors="strict")
        if len(encoded) > 128:
            raise ValueError("scope ID byte cap")
        payload += struct.pack(">I", len(encoded)) + encoded
    for name in SCOPE_FIELDS[4:]:
        value = scope[name]
        if type(value) is not int or not 1 <= value < 1 << 64:
            raise ValueError("positive u64 scope value required")
        payload += struct.pack(">Q", value)
    payload += hashlib.sha256(raw).digest()
    for name in SELECTION_FIELDS:
        payload += digest_bytes(selection[name])
    return sha(payload)


class MiniLmTextFrontendV1:
    def __init__(self, directory, selection):
        # These identities must be checked by the caller's existing byte/epoch
        # admission. They are not derived from an unverified environment label.
        if type(selection) is not dict or set(selection) != set(SELECTION_FIELDS):
            raise ValueError("explicit source/runtime selection required")
        for value in selection.values():
            digest_bytes(value)
        self.selection = dict(selection)
        self.encoder = MiniLMEncoder(directory, threads=1)
        if self.encoder.identity != PROFILE or self.encoder.digest != ENCODER_SHA:
            raise ValueError("only pinned English L6/384 profile is admitted")

    def encode_packet(self, text, scope, trace):
        if type(trace) is not dict or trace:
            raise ValueError("fresh caller-owned partial trace required")
        started = time.perf_counter()
        trace.update(schema="hepta.minilm-text.partial.v1", encoder={}, quantized_words=0,
                     packet_complete=False, first_error=None, elapsed_seconds=None)
        try:
            invocation = invocation_digest(text, scope, self.selection)
            if self.encoder.identity != PROFILE or self.encoder.digest != ENCODER_SHA:
                raise ValueError("encoder identity changed")
            before = self.encoder.calls
            result = self.encoder.encode([text], trace=trace["encoder"])
            observed = trace["encoder"]
            if (result.shape != (1, DIMENSION) or str(result.dtype) != "float64"
                    or observed.get("token_output_dtype") != "float32"
                    or observed.get("pooled_dtype") != "float64"
                    or self.encoder.calls != before + 1):
                raise ValueError("actual MiniLM numerical profile mismatch")
            for name in ("normalization_returns", "tokenizer_attempts", "tokenizer_returns",
                         "forward_attempts", "forward_returns", "pooled_returns"):
                if observed.get(name) != 1:
                    raise ValueError("single physical call receipt incomplete")
            ids = observed["token_ids"]
            mask = observed["attention_mask"]
            types = observed["token_type_ids"]
            if (not 1 <= len(ids) <= 128 or len(mask) != len(ids) or len(types) != len(ids)
                    or any(type(x) is not int or not 0 <= x <= 0xFFFFFFFF for x in ids + types)
                    or any(type(x) is not int or x != 1 for x in mask)
                    or any(x != 0 for x in types)):
                raise ValueError("un-padded single-sequence token profile mismatch")
            words = []
            quantized = []
            for value in result[0]:
                value = float(value)
                words.append(struct.pack(">d", value).hex())
                quantized.append(q24_rne(value))
                trace["quantized_words"] += 1
            normalized = observed["normalized_text"]
            packet = {
                "schema": "hepta.minilm-text.packet.v1",
                "invocation_sha256": invocation,
                "raw_input_sha256": sha(text.encode("utf-8")),
                "normalized_text": normalized,
                "normalized_sha256": sha(normalized.encode("utf-8")),
                "source_sha256": SOURCE_SHA, "encoder_sha256": ENCODER_SHA,
                "model_sha256": MODEL_SHA, "tokenizer_sha256": TOKENIZER_SHA,
                "selection": dict(self.selection),
                "token_ids": ids, "attention_mask": mask, "token_type_ids": types,
                "embedding_f64_be": words, "feature_q24": quantized,
                "work": {"native_batch": 1, "tokenizer_attempts": 1, "tokenizer_returns": 1,
                         "forward_attempts": 1, "forward_returns": 1, "pooled_returns": 1,
                         "quantized_words": DIMENSION},
            }
            raw = canonical(packet)
            if len(raw) > PACKET_CAP:
                raise ValueError("packet byte cap")
            trace["packet_sha256"] = sha(raw)
            trace["packet_bytes"] = len(raw)
            trace["packet_complete"] = True
            return raw
        except Exception as error:
            trace["first_error"] = {"type": type(error).__name__, "message": str(error)}
            raise
        finally:
            trace["elapsed_seconds"] = time.perf_counter() - started
