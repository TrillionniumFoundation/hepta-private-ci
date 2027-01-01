"""Bounded contracts for Cell factor codec V2. SOURCE_ONLY.
No file/network/model I/O. Digests bind bytes; they grant no authority.
"""
import base64
import hashlib
import json

DIM = 128
ROWS = (0, 2502, 4797)
MAX_CELLS = 64
RECORD_BYTES = 544
HEADER_BYTES = 192
MAX_CONTAINER_BYTES = 35008
PARENT_BYTES = 1536
CONTEXT_CAP = 65536
ROSTER_CAP = 32768
MAX_INPUT_BYTES = 134848
CODEC_RADIUS_CAP = 1 << 57
GATE_RADIUS_CAP = 1 << 55
FACTOR_MAGIC = bytes.fromhex("5046544643563200")
GATE_MAGIC = bytes.fromhex("5046544749563200")
U64_MAX = (1 << 64) - 1
MAJOR_CAP = 2000000
HASH_BYTES_CAP = 2097152
BIT_CAP = 8192
RESULT_CAP = 393216
JSON_DEPTH_CAP = 6
CONTEXT_SCHEMA = "pft.cell-factor.common-context.v2"
ROSTER_SCHEMA = "pft.cell-factor.roster.v2"
CONTEXT_KEYS = frozenset((
    "schema", "feature_dim", "vocab_size", "edited_row_ids",
    "head_semantics", "model_sha256", "body_sha256",
    "parent_full_head_sha256", "parent_rows_sha256", "tokenizer_sha256",
    "preprocess_contract_sha256", "q16_quantizer_contract_sha256",
    "factor_semantics_sha256", "geometry_contract_sha256", "gate_abi",
    "gate_source_sha256", "head_kernel_contract_sha256",
    "backend_contract_sha256", "software_lock_sha256",
    "algorithm_source_freeze_sha256"))
PIN_KEYS = frozenset((
    "container_sha256", "parent_rows_sha256", "context_json_sha256",
    "roster_json_sha256", "common_context_sha256", "roster_sha256",
    "generation"))
SCOPE = {
    "owner_authorized": False, "CAS_performed": False,
    "global_geometry_validated": False, "native_verified": False,
    "model_called": False, "gate_queried": False,
}


class CodecError(ValueError):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


def need(ok, code):
    if not ok:
        raise CodecError(code)


def exact_keys(obj, keys, code):
    need(type(obj) is dict and set(obj) == set(keys), code)


def hex_digest(value, code="SHA256_TEXT"):
    need(type(value) is str and len(value) == 64 and
         all(c in "0123456789abcdef" for c in value), code)
    return value


def decimal_u64(value, code="U64_TEXT"):
    need(type(value) is str and 1 <= len(value) <= 20 and
         all(c in "0123456789" for c in value) and
         (value == "0" or value[0] != "0"), code)
    result = int(value)
    need(result <= U64_MAX, code)
    return result


def byte_input(value, cap, code, exact=None):
    need(type(value) is bytes, code + "_TYPE")
    need(len(value) <= cap, code + "_CAP")
    if exact is not None:
        need(len(value) == exact, code + "_LENGTH")
    return value


def cell_id(value):
    alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789"
    need(type(value) is str and 1 <= len(value) <= 64 and
         value[0] in alphabet and
         all(c in alphabet + "_.:-" for c in value), "CELL_ID")
    return value


def canonical(obj):
    return (json.dumps(obj, ensure_ascii=True, allow_nan=False,
                       sort_keys=True, separators=(",", ":")) + "\n").encode("ascii")


def _json_int(text):
    need(len(text) <= 20, "JSON_INTEGER_LENGTH")
    return int(text)


def _no_number(text):
    raise CodecError("JSON_FLOAT_OR_NONFINITE")


def _unique_pairs(pairs):
    out = {}
    for key, value in pairs:
        need(key not in out, "JSON_DUPLICATE_KEY")
        out[key] = value
    return out


def _depth_scan(raw):
    depth, in_string, escaped = 0, False, False
    for ch in raw:
        if in_string:
            if escaped:
                escaped = False
            elif ch == 92:
                escaped = True
            elif ch == 34:
                in_string = False
        elif ch == 34:
            in_string = True
        elif ch in (91, 123):
            depth += 1
            need(depth <= JSON_DEPTH_CAP, "JSON_DEPTH_CAP")
        elif ch in (93, 125):
            depth -= 1
            need(depth >= 0, "JSON_NESTING")
    need(not in_string and depth == 0, "JSON_NESTING")


def strict_json(raw, cap, code):
    byte_input(raw, cap, code)
    need(raw.isascii(), code + "_ASCII")
    _depth_scan(raw)
    try:
        value = json.loads(raw, parse_int=_json_int, parse_float=_no_number,
                           parse_constant=_no_number, object_pairs_hook=_unique_pairs)
    except CodecError:
        raise
    except (ValueError, UnicodeError, RecursionError) as error:
        raise CodecError(code + "_PARSE") from error
    need(canonical(value) == raw, code + "_NONCANONICAL")
    return value


class Work:
    """Explicit bounded operations, not CPython/GCD/SHA internals."""
    def __init__(self, trace, name):
        need(type(trace) is dict and not trace, "TRACE_NOT_EMPTY_DICT")
        self.t = trace
        trace.update(schema="pft.cell-factor.v2.trace", operation=name,
                     attempted=1, returned=0, validated=0, status="entered",
                     major_attempted=0, major_admitted=0, major_returned=0,
                     major_validated=0, major_cap=MAJOR_CAP, operations={},
                     explicit_integer_checks=0, maximum_checked_integer_bits=0,
                     hash_calls_attempted=0, hash_calls_returned=0,
                     hash_calls_validated=0, hash_bytes_returned=0,
                     hash_bytes_cap=HASH_BYTES_CAP, result_json_bytes=None,
                     error_code=None, error_type=None)

    def bound(self, value):
        values = value if type(value) is tuple else (value,)
        for number in values:
            if type(number) is int:
                width = abs(number).bit_length()
                self.t["explicit_integer_checks"] += 1
                self.t["maximum_checked_integer_bits"] = max(
                    self.t["maximum_checked_integer_bits"], width)
                need(width <= BIT_CAP, "INTEGER_CHECKPOINT_BIT_CAP")
        return value

    def op(self, name, fn):
        t = self.t
        t["major_attempted"] += 1
        row = t["operations"].setdefault(
            name, {"attempted": 0, "admitted": 0, "returned": 0, "validated": 0})
        row["attempted"] += 1
        need(t["major_attempted"] <= MAJOR_CAP, "MAJOR_OPERATION_CAP")
        t["major_admitted"] += 1
        row["admitted"] += 1
        value = fn()
        t["major_returned"] += 1
        row["returned"] += 1
        self.bound(value)
        t["major_validated"] += 1
        row["validated"] += 1
        return value

    def sha(self, raw):
        need(type(raw) is bytes, "HASH_BYTES_TYPE")
        t = self.t
        t["hash_calls_attempted"] += 1
        need(t["hash_bytes_returned"] + len(raw) <= HASH_BYTES_CAP, "HASH_BYTES_CAP")
        value = hashlib.sha256(raw).hexdigest()
        t["hash_calls_returned"] += 1
        t["hash_bytes_returned"] += len(raw)
        hex_digest(value)
        t["hash_calls_validated"] += 1
        return value


def public_call(name, trace, function, *args):
    work = Work(trace, name)
    try:
        result = function(work, *args)
        encoded = canonical(result)
        trace["result_json_bytes"] = len(encoded)
        need(len(encoded) <= RESULT_CAP, "RESULT_JSON_CAP")
        trace["returned"] = 1
        trace["validated"] = 1
        trace["status"] = "completed"
        return result
    except Exception as error:
        trace["status"] = "rejected" if isinstance(error, CodecError) else "failed"
        trace["error_type"] = type(error).__name__
        trace["error_code"] = error.code if isinstance(error, CodecError) else None
        raise


def context_parse(work, raw, parent_hash):
    obj = strict_json(raw, CONTEXT_CAP, "CONTEXT")
    exact_keys(obj, CONTEXT_KEYS, "CONTEXT_FIELDS")
    need(obj["schema"] == CONTEXT_SCHEMA, "CONTEXT_SCHEMA")
    need(type(obj["feature_dim"]) is int and obj["feature_dim"] == DIM,
         "CONTEXT_DIMENSION")
    need(type(obj["vocab_size"]) is int and obj["vocab_size"] == 50304,
         "CONTEXT_VOCAB")
    need(type(obj["edited_row_ids"]) is list and
         all(type(x) is int for x in obj["edited_row_ids"]) and
         obj["edited_row_ids"] == list(ROWS), "CONTEXT_ROWS")
    need(obj["head_semantics"] == "untied_bias_free_full_vocab_f32",
         "CONTEXT_HEAD_SEMANTICS")
    need(obj["gate_abi"] == "q16_cell_index_bounded_v2", "CONTEXT_GATE_ABI")
    for key in CONTEXT_KEYS:
        if key.endswith("_sha256"):
            hex_digest(obj[key], "CONTEXT_DIGEST")
    need(obj["parent_rows_sha256"] == parent_hash, "CONTEXT_PARENT")
    digest = work.sha(CONTEXT_SCHEMA.encode("ascii") + b"\0" + raw)
    return obj, digest


def encoded_bytes(raw):
    return base64.b64encode(raw).decode("ascii")


def identity(work, raw):
    return {"bytes": len(raw), "sha256": work.sha(raw)}
