"""Exact, model-free admission accounting for a frozen local field class."""
import base64
from fractions import Fraction
import hashlib
import json
import math
import re
import struct

BINDING_KEYS = (
    "backbone_sha256", "feature_contract_sha256", "field_class_sha256",
    "support_kernel_sha256", "distribution_sha256", "risk_functional_sha256",
)
GAMMA = Fraction(130, (1 << 53) - 130)
MAX_CELLS, MAX_BATCH, MAX_BYTES, MAX_PAYLOAD = 256, 16, 1048576, 65536


class ContractError(ValueError):
    pass


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def exact(value):
    if not isinstance(value, str) or len(value) > 1300:
        raise ContractError("RATIONAL_STRING_REQUIRED")
    if not re.fullmatch(r"-?(0|[1-9][0-9]*)/[1-9][0-9]*", value):
        raise ContractError("RATIONAL_SYNTAX")
    n, d = map(int, value.split("/"))
    if max(abs(n).bit_length(), d.bit_length()) > 2048:
        raise ContractError("RATIONAL_TOO_LARGE")
    return Fraction(n, d)


def rational(value):
    if max(abs(value.numerator).bit_length(), value.denominator.bit_length()) > 2048:
        raise ContractError("RATIONAL_TOO_LARGE")
    result = f"{value.numerator}/{value.denominator}"
    if len(result) > 1300:
        raise ContractError("RATIONAL_TOO_LARGE")
    return result


def sha(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value):
        raise ContractError("SHA256_REQUIRED")
    if value == "0" * 64:
        raise ContractError("ZERO_IDENTITY")
    return value


def stable_id(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,128}", value):
        raise ContractError("STABLE_ID_REQUIRED")
    return value


def keys(value, wanted):
    if not isinstance(value, dict) or set(value) != set(wanted):
        raise ContractError("UNEXPECTED_FIELDS")


def binding(value):
    keys(value, BINDING_KEYS)
    return {k: sha(value[k]) for k in BINDING_KEYS}


def binary_value(value, bits):
    x = exact(value)
    try:
        f = float(x)
        if bits == 32:
            f = struct.unpack("!f", struct.pack("!f", f))[0]
    except (OverflowError, struct.error):
        raise ContractError("NONFINITE_BINARY_VALUE") from None
    if not math.isfinite(f) or Fraction.from_float(f) != x:
        raise ContractError("EXACT_BINARY_VALUE_REQUIRED")
    return rational(x)


def normalize_plan(value, dimension):
    if len(canonical(value).encode()) > MAX_BYTES:
        raise ContractError("PLAN_TOO_LARGE")
    keys(value, ("operation_id", "binding", "expected",
                 "assessment_protocol_sha256", "cells"))
    expected = value["expected"]
    keys(expected, ("revision", "bank_sha256", "support_sha256"))
    if type(expected["revision"]) is not int or expected["revision"] < 0:
        raise ContractError("REVISION_REQUIRED")
    cells = value["cells"]
    if not isinstance(cells, list) or not 1 <= len(cells) <= MAX_BATCH:
        raise ContractError("BATCH_SIZE")
    clean = []
    for c in cells:
        keys(c, ("cell_id", "owner_id", "center", "radius2",
                 "coefficients_sha256", "risk_bound", "eta"))
        if not isinstance(c["center"], list) or len(c["center"]) != dimension:
            raise ContractError("DIMENSION")
        risk, eta = exact(c["risk_bound"]), exact(c["eta"])
        if risk < 0 or eta < 0 or eta >= 1:
            raise ContractError("NONNEGATIVE_BUDGET_REQUIRED")
        r2 = binary_value(c["radius2"], 64)
        if exact(r2) <= 0:
            raise ContractError("POSITIVE_RADIUS_REQUIRED")
        clean.append({
            "cell_id": stable_id(c["cell_id"]), "owner_id": stable_id(c["owner_id"]),
            "center": [binary_value(x, 32) for x in c["center"]],
            "radius2": r2, "coefficients_sha256": sha(c["coefficients_sha256"]),
            "risk_bound": rational(risk), "eta": rational(eta),
        })
    if len({c["cell_id"] for c in clean}) != len(clean):
        raise ContractError("DUPLICATE_BATCH_CELL")
    return {
        "operation_id": stable_id(value["operation_id"]),
        "binding": binding(value["binding"]),
        "expected": {"revision": expected["revision"],
                     "bank_sha256": sha(expected["bank_sha256"]),
                     "support_sha256": sha(expected["support_sha256"])},
        "assessment_protocol_sha256": sha(value["assessment_protocol_sha256"]),
        "cells": sorted(clean, key=lambda c: c["cell_id"]),
    }


def amounts(cells):
    return (sum((exact(c["risk_bound"]) for c in cells), Fraction()),
            sum((exact(c["eta"]) for c in cells), Fraction()))


def disjoint(left, right):
    a, b = (exact(c["radius2"]) / (1 - GAMMA) for c in (left, right))
    d2 = sum(((exact(x) - exact(y)) ** 2
              for x, y in zip(left["center"], right["center"])), Fraction())
    gap = d2 - a - b
    return gap > 0 and gap * gap > 4 * a * b


def structural_reason(meta, current, plan):
    if plan["binding"] != meta["binding"]:
        return "STALE_BINDING"
    expected = plan["expected"]
    if expected["revision"] != current["revision"]:
        return "STALE_REVISION"
    if expected["bank_sha256"] != current["bank_sha256"]:
        return "STALE_BANK"
    if expected["support_sha256"] != current["support_sha256"]:
        return "STALE_SUPPORT"
    old = current["cells"]
    if len(old) + len(plan["cells"]) > MAX_CELLS:
        return "CAPACITY"
    if {c["cell_id"] for c in old}.intersection(c["cell_id"] for c in plan["cells"]):
        return "DUPLICATE_CELL"
    seen = list(old)
    for c in plan["cells"]:
        if any(not disjoint(c, other) for other in seen):
            return "SUPPORT_OVERLAP"
        seen.append(c)
    return None


def snapshot(meta, revision, predecessor, cells):
    cells = sorted(cells, key=lambda c: c["cell_id"])
    spent, committed_eta = amounts(cells)
    support = {
        "kernel": meta["binding"]["support_kernel_sha256"],
        "dimension": meta["dimension"],
        "geometry": [{k: c[k] for k in ("cell_id", "center", "radius2")} for c in cells],
    }
    result = {
        "revision": revision, "predecessor_sha256": predecessor,
        "binding": meta["binding"], "dimension": meta["dimension"],
        "total_budget": meta["total_budget"], "total_eta": meta["total_eta"],
        "spent": rational(spent), "committed_eta": rational(committed_eta),
        "support_sha256": digest(support), "cells": cells,
    }
    result["bank_sha256"] = digest(result)
    return result


def assessment(plan_sha256, evidence, payloads, plan):
    keys(evidence, ("plan_sha256", "assessment_sha256", "passed"))
    if evidence["plan_sha256"] != plan_sha256 or type(evidence["passed"]) is not bool:
        raise ContractError("ASSESSMENT_BINDING")
    sha(evidence["assessment_sha256"])
    if not isinstance(payloads, dict):
        raise ContractError("PAYLOAD_MAP_REQUIRED")
    needed = {c["coefficients_sha256"] for c in plan["cells"]} if evidence["passed"] else set()
    if set(payloads) != needed:
        raise ContractError("PAYLOAD_SET")
    decoded = {}
    for key, value in payloads.items():
        sha(key)
        if not isinstance(value, str) or len(value) > MAX_PAYLOAD * 2:
            raise ContractError("PAYLOAD_SIZE")
        try:
            raw = base64.b64decode(value, validate=True)
        except Exception:
            raise ContractError("PAYLOAD_ENCODING") from None
        if not raw or len(raw) > MAX_PAYLOAD or base64.b64encode(raw).decode() != value:
            raise ContractError("PAYLOAD_ENCODING")
        if hashlib.sha256(raw).hexdigest() != key:
            raise ContractError("PAYLOAD_IDENTITY")
        decoded[key] = raw
    if sum(map(len, decoded.values())) > MAX_BYTES:
        raise ContractError("PAYLOAD_TOTAL_SIZE")
    identity = digest({"action": "commit", "evidence": evidence,
                       "payload_hashes": sorted(decoded)})
    return identity, decoded
