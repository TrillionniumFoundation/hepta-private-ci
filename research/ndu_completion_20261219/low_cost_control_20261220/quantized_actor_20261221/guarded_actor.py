"""Integration candidate for a qualified HIA dot backend; no compiler or loader.

Native certificates concern exact-real logits. F64 fallback does not convert
them into a universal equivalence theorem for legacy rounded-softmax actions.
"""
import hashlib
import json
from pathlib import Path
import struct
from time import perf_counter_ns

import numpy as np

from quantization import SCHEMA, certify_integer_action, quantize_input, visible_input

BASE_MACS, TEXT_MACS, IMAGE_MACS = 5792, 3200, 4928
DOT_MACS, DECISION_RESERVE, FEATURE_UNIT = 288, 576, 18000


def liability_menu(used, spent, budget):
    if (len(used) != 2 or any(type(v) is not bool for v in used) or all(used)
            or type(spent) is not int or type(budget) is not int or spent < 0 or budget < 0):
        raise ValueError("Invalid pre-decision physical state")
    if spent + DECISION_RESERVE > budget:
        raise ValueError("Cannot reserve the full current decision before execution")
    return [True,
            not used[0] and spent + DECISION_RESERVE + TEXT_MACS
            + (0 if used[1] else DECISION_RESERVE) <= budget,
            not used[1] and spent + DECISION_RESERVE + IMAGE_MACS
            + (0 if used[0] else DECISION_RESERVE) <= budget]


def admit_request(budget):
    return type(budget) is int and budget >= BASE_MACS + DECISION_RESERVE


def legacy_f64_reference(features, weight, bias, legal):
    """Parent batch=1 sequence: F64 dot, mask, shifted exp/sum, first argmax."""
    logits = features.reshape(1, 96) @ weight + bias
    if not np.isfinite(logits).all():
        raise FloatingPointError("Nonfinite legacy F64 logits")
    masked = np.where(legal, logits, -np.inf)
    exp = np.exp(masked - np.max(masked, axis=-1, keepdims=True))
    probability = exp / exp.sum(axis=-1, keepdims=True)
    if not np.isfinite(probability).all():
        raise FloatingPointError("Nonfinite legacy F64 probability")
    return int(np.argmax(probability[0])), logits[0], probability[0]


class ActorExecutionError(RuntimeError):
    def __init__(self, message, record):
        super().__init__(message)
        self.record = record


class GuardedActor:
    """The caller supplies a separately qualified, profile-bound native backend.

    backend(input_bytes) returns (u32_status, output_bytes). A successful native
    call must really execute the frozen 96x3 integer kernel; no Python substitute
    is provided here. backend_identity is checked by the later loader protocol.
    """

    def __init__(self, profile_path, expected_sha256, backend, backend_identity):
        raw = Path(profile_path).read_bytes()
        if hashlib.sha256(raw).hexdigest() != expected_sha256:
            raise ValueError("Profile identity mismatch")
        self.profile = json.loads(raw)
        if self.profile["schema"] != SCHEMA or self.profile["certification_target"] != "exact-real-linear-argmax-only":
            raise ValueError("Unexpected profile contract")
        if backend_identity.get("profile_sha256") != expected_sha256:
            raise ValueError("Native artifact is not bound to this profile")
        for key in ("native_artifact_sha256", "abi_qualification_sha256", "kernel_source_sha256"):
            digest = backend_identity.get(key, "")
            if len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
                raise ValueError("Missing native identity: " + key)
        self.weight = np.asarray([[float.fromhex(v) for v in row]
                                  for row in self.profile["raw_weight_hex"]], dtype=np.float64)
        self.bias = np.asarray([float.fromhex(v) for v in self.profile["raw_bias_hex"]], dtype=np.float64)
        self.backend, self.backend_identity = backend, dict(backend_identity)
        self.profile_sha256 = expected_sha256

    def choose(self, features, used, spent, budget, coordinate):
        start = perf_counter_ns()
        legal = liability_menu(used, spent, budget)
        x = np.asarray(features)
        if x.shape != (96,) or x.dtype != np.float64:
            raise ValueError("Require the already constructed raw F64 feature vector")
        visible_input(x, self.profile["arm"])
        if coordinate not in ("physical", "virtual18k"):
            raise ValueError("Unknown frozen-feature coordinate rule")
        numerator = budget - spent if coordinate == "physical" else FEATURE_UNIT - spent
        if x[92] != numerator / FEATURE_UNIT or list(x[90:92]) != list(used):
            raise ValueError("Features disagree with the declared physical ledger")
        phase = perf_counter_ns()
        integers = quantize_input(x, self.profile)
        timing = {"quantization_ns": perf_counter_ns() - phase}
        record = dict(legal=legal, used_before=list(used), spent_before=spent, budget=budget,
                      coordinate=coordinate, feature_remaining=float(x[92]),
                      decision_reserve=DECISION_RESERVE, profile_sha256=self.profile_sha256,
                      native_identity=dict(self.backend_identity), timing=timing,
                      native_linear_macs=0, f64_linear_macs=0, legacy_global_equivalence=False)
        certified, scores = False, None
        if integers is not None:
            phase = perf_counter_ns()
            try:
                status, output = self.backend(struct.pack("<96q", *integers))
                if type(status) is not int or status != 0 or type(output) is not bytes or len(output) != 24:
                    raise ValueError("Native status or output extent is invalid")
                scores = list(struct.unpack("<3q", output))
            except Exception as exc:
                record.update(native_attempted_macs=DOT_MACS, native_completion_unknown=True,
                              failure=str(exc), total_wall_ns=perf_counter_ns() - start)
                raise ActorExecutionError("Native failure; no fallback or retry", record) from exc
            timing["native_call_ns"] = perf_counter_ns() - phase
            record["native_linear_macs"] = DOT_MACS
            phase = perf_counter_ns()
            try:
                action, certified = certify_integer_action(scores, legal, self.profile)
            except Exception as exc:
                record.update(failure=str(exc), integer_scores=scores,
                              total_wall_ns=perf_counter_ns() - start)
                raise ActorExecutionError("Native output validation failed", record) from exc
            timing["certificate_ns"] = perf_counter_ns() - phase
        if not certified:
            phase = perf_counter_ns()
            try:
                action, logits, probability = legacy_f64_reference(x, self.weight, self.bias, legal)
            except Exception as exc:
                record.update(f64_attempted_macs=DOT_MACS, f64_completion_unknown=True,
                              failure=str(exc), total_wall_ns=perf_counter_ns() - start)
                raise ActorExecutionError("F64 fallback failed; no retry", record) from exc
            timing["f64_fallback_ns"] = perf_counter_ns() - phase
            record.update(f64_linear_macs=DOT_MACS, f64_logits=logits.tolist(),
                          f64_probabilities=probability.tolist())
        charged = record["native_linear_macs"] + record["f64_linear_macs"]
        if charged not in (288, 576) or spent + charged > budget or not legal[action]:
            raise ArithmeticError("Decision violated its admitted resource contract")
        record.update(action=action, integer_scores=scores, real_linear_action_certified=certified,
                      mode=("native_real_certificate" if certified else
                            "direct_f64_outside_r_domain" if integers is None else "f64_ambiguous_margin"),
                      actual_linear_macs=charged, spent_after=spent + charged,
                      total_wall_ns=perf_counter_ns() - start)
        return record
