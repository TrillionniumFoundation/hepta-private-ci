# Copyright 2026 Muvon Un Limited
# Copyright 2026 TrillionniumFoundation
# SPDX-License-Identifier: Apache-2.0
"""Read-only fixed72 ACT capture, complete adapter and source/profile bindings."""
from __future__ import annotations

import base64
from dataclasses import dataclass
import gzip
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import re
import struct
import sys

from act_numeric import NumericError, sha, words

SCHEMA = "wsp.fixed72.action-diagnostic-inputs.v1"
MAX_INPUT = 16 * 1024 * 1024
MAX_ADAPTER = 1024 * 1024
HASH = re.compile(r"[0-9a-f]{64}\Z")


class ContractError(ValueError):
    pass


def require_sha(digest, name="SHA256"):
    if not isinstance(digest, str) or HASH.fullmatch(digest) is None:
        raise ContractError(name)
    return digest


def unique_json(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ContractError("DUPLICATE_JSON_KEY:" + key)
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda x: (_ for _ in ()).throw(ContractError("NONFINITE_JSON")))


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def read_pinned(path, expected, *, cap=MAX_INPUT):
    require_sha(expected)
    path = Path(path)
    with path.open("rb") as stream:
        raw = stream.read(cap + 1)
    if len(raw) > cap or sha(raw) != expected:
        raise ContractError("FILE_SIZE_OR_SHA:" + path.name)
    return raw


def decode(raw, *, count=None):
    if not isinstance(raw, str) or len(raw) > 4 * MAX_INPUT // 3 + 4:
        raise ContractError("BASE64_EXTENT")
    try:
        result = base64.b64decode(raw, validate=True)
    except (ValueError, TypeError) as error:
        raise ContractError("BASE64_ENCODING") from error
    words(result, count)
    return result


@dataclass(frozen=True)
class Tensor:
    name: str
    shape: tuple[int, ...]
    start: int
    end: int
    raw: bytes


@dataclass(frozen=True)
class Adapter:
    raw: bytes
    tensors: dict[str, Tensor]
    header_bytes: int

    @classmethod
    def parse(cls, raw):
        if not isinstance(raw, bytes) or not 10 <= len(raw) <= MAX_ADAPTER:
            raise ContractError("ADAPTER_EXTENT")
        size = struct.unpack_from("<Q", raw)[0]
        if size > 65536 or 8 + size > len(raw):
            raise ContractError("SAFETENSORS_HEADER_EXTENT")
        document = unique_json(raw[8:8 + size])
        if not isinstance(document, dict):
            raise ContractError("SAFETENSORS_HEADER_TYPE")
        result = {}
        for name, descriptor in document.items():
            if name == "__metadata__":
                if not isinstance(descriptor, dict) or any(not isinstance(k, str) or not isinstance(v, str)
                                                          for k, v in descriptor.items()):
                    raise ContractError("SAFETENSORS_METADATA")
                continue
            if not isinstance(descriptor, dict) or set(descriptor) != {"dtype", "shape", "data_offsets"}:
                raise ContractError("SAFETENSORS_DESCRIPTOR")
            shape, offsets = descriptor["shape"], descriptor["data_offsets"]
            if descriptor["dtype"] != "F32" or not isinstance(shape, list) or any(
                    type(x) is not int or x <= 0 for x in shape):
                raise ContractError("ADAPTER_REQUIRES_FINITE_F32_TENSORS")
            if not isinstance(offsets, list) or len(offsets) != 2 or any(type(x) is not int for x in offsets):
                raise ContractError("TENSOR_OFFSET_TYPE")
            start, end = offsets
            if not 0 <= start <= end <= len(raw) - size - 8 or end - start != 4 * math.prod(shape):
                raise ContractError("TENSOR_EXTENT")
            body = raw[8 + size + start:8 + size + end]
            words(body, math.prod(shape))
            result[name] = Tensor(name, tuple(shape), 8 + size + start, 8 + size + end, body)
        spans = sorted((x.start, x.end) for x in result.values())
        position = 8 + size
        for start, end in spans:
            if start != position:
                raise ContractError("SAFETENSORS_OVERLAP_OR_GAP")
            position = end
        if not result or position != len(raw):
            raise ContractError("SAFETENSORS_TRAILING_OR_EMPTY_DATA")
        return cls(raw, result, 8 + size)

    def action_names(self, a_name=None, b_name=None):
        def choose(explicit, shape):
            names = ([explicit] if explicit is not None else
                     [name for name, tensor in self.tensors.items()
                      if "act" in name.lower() and tensor.shape == shape])
            if len(names) != 1 or names[0] not in self.tensors or self.tensors[names[0]].shape != shape:
                raise ContractError("ACT_FACTOR_NAME_OR_SHAPE")
            return names[0]
        return choose(a_name, (1, 64)), choose(b_name, (2, 1))

    def changes(self, candidate, names):
        if self.header_bytes != candidate.header_bytes or self.raw[:self.header_bytes] != candidate.raw[:candidate.header_bytes]:
            raise ContractError("CANDIDATE_HEADER_CHANGED")
        allowed = set(names)
        changes = []
        for name, tensor in self.tensors.items():
            other = candidate.tensors[name]
            if name not in allowed and tensor.raw != other.raw:
                raise ContractError("NON_ACT_TENSOR_CHANGED:" + name)
            edits = [{"index": i // 4, "expected_hex": tensor.raw[i:i + 4].hex(),
                      "replacement_hex": other.raw[i:i + 4].hex()}
                     for i in range(0, len(tensor.raw), 4) if tensor.raw[i:i + 4] != other.raw[i:i + 4]]
            if edits:
                changes.append({"tensor_name": name, "edits": edits})
        return changes


@dataclass(frozen=True)
class Capture:
    document: dict
    input_sha256: str
    json_sha256: str
    hidden: bytes
    logits: bytes
    base: bytes
    parent_effective: bytes
    bias: bytes
    adapter: Adapter
    a_name: str
    b_name: str

    @classmethod
    def from_bytes(cls, raw, expected_sha256, *, a_name=None, b_name=None):
        require_sha(expected_sha256)
        if len(raw) > MAX_INPUT or sha(raw) != expected_sha256:
            raise ContractError("CAPTURE_COMPLETE_SHA")
        if raw[:2] == b"\x1f\x8b":
            import io
            with gzip.GzipFile(fileobj=io.BytesIO(raw)) as stream:
                decoded = stream.read(MAX_INPUT + 1)
        else:
            decoded = raw
        if len(decoded) > MAX_INPUT:
            raise ContractError("CAPTURE_DECOMPRESSED_EXTENT")
        document = unique_json(decoded)
        if not isinstance(document, dict) or document.get("schema") != SCHEMA:
            raise ContractError("CAPTURE_SCHEMA")
        for key in ("capture_manifest_sha256", "head_manifest_sha256", "base_manifest_sha256",
                    "base_model_sha256", "latest_adapter_sha256", "parent_adapter_sha256"):
            require_sha(document.get(key), key)
        if (document.get("hidden_shape") != [72, 256]
                or document.get("editable_columns") != list(range(64))
                or document.get("per_layer_relative_limit") != 0.005
                or document.get("global_relative_limit") != 0.0025
                or document.get("new_labels") != 0 or document.get("new_model_forwards") != 0
                or document.get("price_labels_must_not_be_used") is not True):
            raise ContractError("FIXED72_SCOPE_OR_BUDGET")
        rows, proofs = document.get("rows"), document.get("source_record_hashes")
        if not isinstance(rows, list) or len(rows) != 72 or not isinstance(proofs, list) or len(proofs) != 72:
            raise ContractError("FIXED72_ROW_COUNT")
        counts = {"ACT": 0, "PRICE": 0}
        for index, (row, proof) in enumerate(zip(rows, proofs)):
            if not isinstance(row, dict) or type(row.get("index")) is not int or row["index"] != index:
                raise ContractError("CAPTURE_ROW_ORDER")
            kind = row.get("kind")
            if not isinstance(kind, str) or kind.upper() not in counts:
                raise ContractError("CAPTURE_ROW_KIND")
            counts[kind.upper()] += 1
            if not isinstance(proof, dict):
                raise ContractError("ROW_PROOF")
            for key in ("receipt_sha256", "hidden_sha256", "logits_sha256"):
                require_sha(proof.get(key), key)
            if kind.upper() == "ACT":
                if type(row.get("parent_correct")) is not bool or type(row.get("target_class")) is not int:
                    raise ContractError("ACT_LABEL_TYPE")
                # target_class is the original seven-class PRICE outcome even
                # for ACT rows. Only parent_correct supplies ACT supervision.
                if not 0 <= row["target_class"] < 7:
                    raise ContractError("SOURCE_PRICE_LABEL_RANGE")
        if counts != {"ACT": 40, "PRICE": 32}:
            raise ContractError("ACT_PRICE_ROW_PARTITION")
        hidden = decode(document["hidden_f32le_b64"], count=72 * 256)
        logits = decode(document["logits_f32le_b64"], count=72 * 2)
        for index, proof in enumerate(proofs):
            if sha(hidden[index * 1024:(index + 1) * 1024]) != proof["hidden_sha256"] or sha(
                    logits[index * 8:(index + 1) * 8]) != proof["logits_sha256"]:
                raise ContractError("ROW_TENSOR_SHA")
        try:
            adapter_raw = base64.b64decode(document["latest_adapter_safetensors_b64"], validate=True)
        except (ValueError, TypeError) as error:
            raise ContractError("ADAPTER_BASE64") from error
        if sha(adapter_raw) != document["latest_adapter_sha256"]:
            raise ContractError("COMPLETE_ADAPTER_SHA")
        adapter = Adapter.parse(adapter_raw)
        a_name, b_name = adapter.action_names(a_name, b_name)
        return cls(document, sha(raw), sha(decoded), hidden, logits,
                   decode(document["base_head_f32le_b64"], count=512),
                   decode(document["parent_head_f32le_b64"], count=512),
                   decode(document["head_bias_f32le_b64"], count=2), adapter, a_name, b_name)

    def identity(self):
        return {"input_sha256": self.input_sha256, "json_sha256": self.json_sha256,
                **{key: self.document[key] for key in (
                    "capture_manifest_sha256", "head_manifest_sha256", "base_model_sha256",
                    "base_manifest_sha256", "latest_adapter_sha256", "parent_adapter_sha256")},
                "hidden_sha256": sha(self.hidden), "logits_sha256": sha(self.logits),
                "base_head_sha256": sha(self.base), "parent_effective_head_sha256": sha(self.parent_effective),
                "bias_sha256": sha(self.bias), "a_tensor": self.a_name, "b_tensor": self.b_name,
                "row_order_sha256": sha(canonical(self.document["rows"])),
                "scope": "RETROSPECTIVE_EXPOSED_ACT40_WITH_PRICE32_PROTECTED_INPUTS"}

    def action_rows_and_labels(self):
        return [(row["index"], 0 if row["parent_correct"] else 1)
                for row in self.document["rows"] if row["kind"].upper() == "ACT"]


def load_pinned_module(path, expected_sha256, *, module_name):
    """Load an explicitly supplied original deployment source after full pinning.

    The caller supplies the real installed dependencies and calls the original
    API with its real signature. This loader does not fabricate those arguments
    or label a copied F.linear graph as execution of original deployment code.
    """
    raw = read_pinned(path, expected_sha256, cap=1024 * 1024)
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*", module_name):
        raise ContractError("ORACLE_MODULE_NAME")
    retained = sys.modules.get(module_name)
    if retained is not None:
        if getattr(retained, "__hepta_source_sha256__", None) != expected_sha256:
            raise ContractError("ORACLE_MODULE_IDENTITY_CONFLICT")
        return retained
    spec = importlib.util.spec_from_file_location(module_name, str(Path(path).resolve()))
    if spec is None or spec.loader is None:
        raise ContractError("ORACLE_MODULE_SPEC")
    module = importlib.util.module_from_spec(spec)
    # Execute the bytes just verified, rather than reopening a mutable path.
    sys.modules[module_name] = module
    try:
        exec(compile(raw, str(Path(path).resolve()), "exec"), module.__dict__)
    except BaseException:
        sys.modules.pop(module_name, None)
        raise
    module.__hepta_source_sha256__ = expected_sha256
    return module


def verify_bindings(capture, bindings):
    """Read-only sidecar; original capture bytes and all manifests stay immutable."""
    if bindings is None:
        return {"complete": False, "missing": ["deployment_sources", "actual_ACT_profile",
                                                "parent_effective_provenance", "global_effective_norm_context"]}
    if bindings.get("schema") != "hepta.laya-act.bindings.v1" or bindings.get("capture_sha256") != capture.input_sha256:
        raise ContractError("SIDECAR_CAPTURE_BINDING")
    checks = {}
    for name, item in bindings.get("sources", {}).items():
        raw = read_pinned(item["path"], item["sha256"], cap=1024 * 1024)
        checks[name] = {"sha256": sha(raw), "bytes": len(raw), "executed": False}
    profile = bindings.get("profile")
    if profile is not None:
        profile_raw = read_pinned(profile["path"], profile["sha256"], cap=1024 * 1024)
        unique_json(profile_raw)
        checks["profile"] = {"sha256": sha(profile_raw), "bytes": len(profile_raw), "original_function_executed": False}
    parent = bindings.get("parent_effective")
    if parent is not None and (parent.get("tensor_sha256") != sha(capture.parent_effective)
                               or parent.get("head_manifest_sha256") != capture.document["head_manifest_sha256"]):
        raise ContractError("PARENT_EFFECTIVE_CENTER_BINDING")
    missing = [name for name in ("resident_model", "model", "resident_action_v2_research") if name not in checks]
    if profile is None:
        missing.append("actual_ACT_profile")
    if parent is None:
        missing.append("parent_effective_provenance")
    if "global_norm" not in bindings:
        missing.append("global_effective_norm_context")
    return {"complete": not missing, "missing": missing, "source_and_profile_checks": checks,
            "binding_sha256": sha(canonical(bindings)), "source_execution_claimed": False}
