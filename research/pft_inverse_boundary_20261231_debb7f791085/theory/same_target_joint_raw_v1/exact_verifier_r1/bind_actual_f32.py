"""Independent F32 binding for the single frozen 12/64 feature capsule.

This module never consumes a producer's A, B, T, N or objective value.
Its functions are not run at import time.
"""
import base64
import binascii
import hashlib
import json
import struct

INPUT_BYTES = 64865
INPUT_SHA256 = "72f9c02af86a475055e34025f993fbc1145aac04396d433923d771f08cf50e6b"
CAPSULE_BYTES = 42008
CAPSULE_SHA256 = "77123e39b9c719feade371e0182c0c6e18ced7ede7f1312236c71673b7aeb8d8"
ROW_IDS = [0, 2502, 4797]
TEACHER_IDS = list(range(65, 77))
PROTECTION_IDS = list(range(77, 109))
EXPOSED_IDS = list(range(1, 33))
SWEEPS = [0, 8, 32, 128, 512, 2048]
EXPECTED_N = ("655086278669748542289", "1180591620717411303424")
SEGMENTS = [
    ("teacher_hidden", 0, 12, 6144, "float32", [12, 128],
     "5c4183279a4df4f13f449d1e202399f5cbff43d64f18139329504d93ebacb4b0"),
    ("protect_hidden", 6144, 32, 16384, "float32", [32, 128],
     "669d88a76032fd23471b7ea5ed0054ca3cb741ec128b9808a25c91acb9916f5b"),
    ("original_rows", 22528, 3, 1536, "float32", [3, 128],
     "c0fcabdea987c63fa53b1dff8e15dce557ce64e607e2990ab5b46c26324f30ab"),
    ("rows", 24064, 3, 1536, "float32", [3, 128],
     "ec4d3bcfa142c962a25308b1be9b8300083116e91c099b88a556a1d6aeba978e"),
    ("row_ids", 25600, 1, 24, "int64", [3],
     "63590eff9d42e916dfa709c74533bffac52436044056dafcb230a98096266da4"),
    ("parent_new32_hidden", 25624, 32, 16384, "float32", [32, 128],
     "24f1ffcdce6daf99d3c94b57573291faffe6754e0b139f2f74e17e0838ed85a9"),
]

def require(ok, core, code):
    if not ok:
        raise core.Rejected(code)

def strict_original_json(raw, core):
    require(type(raw) is bytes and len(raw) == INPUT_BYTES, core, "ACTUAL_INPUT_SIZE")
    require(hashlib.sha256(raw).hexdigest() == INPUT_SHA256, core, "ACTUAL_INPUT_SHA")
    count = 0
    def pairs(items):
        nonlocal count
        count += 1
        require(count <= 1000, core, "CAPSULE_JSON_OBJECT_LIMIT")
        result = {}
        for key, value in items:
            require(key not in result, core, "CAPSULE_DUPLICATE_KEY")
            result[key] = value
        return result
    def bounded_int(text):
        require(len(text) <= 16, core, "CAPSULE_INTEGER_LENGTH")
        return int(text)
    def ignored_float(text):
        # Only metadata contains F64 reference tokens; no binary float is made.
        require(len(text) <= 128, core, "CAPSULE_METADATA_FLOAT_LENGTH")
        return {"ignored_float_token": text}
    def bad_constant(_):
        raise core.Rejected("CAPSULE_NONFINITE_JSON")
    try:
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=pairs,
                           parse_int=bounded_int, parse_float=ignored_float,
                           parse_constant=bad_constant)
    except (UnicodeError, json.JSONDecodeError, RecursionError) as error:
        raise core.Rejected("CAPSULE_JSON_INVALID") from error
    core.exact_keys(value, {"source_commit", "source_stdout_blob", "capsule"},
                    "CAPSULE_OUTER_FIELDS")
    return value

def f32_fixed149(word, core, budget):
    require(type(word) is int and 0 <= word < (1 << 32), core, "F32_WORD_RANGE")
    exponent = (word >> 23) & 255
    mantissa = word & ((1 << 23) - 1)
    require(exponent != 255, core, "F32_NONFINITE")
    shift = 0 if exponent == 0 else exponent - 1
    significand = mantissa if exponent == 0 else (1 << 23) | mantissa
    budget.charge(integer_operations=1, charged_bit_work=24 + shift)
    magnitude = budget.temporary(significand << shift)
    require(magnitude.bit_length() <= 277, core, "F32_FIXED149_BOUND")
    return -magnitude if word >> 31 else magnitude

def bind_actual(input_raw, core, budget, progress=None):
    if progress is None:
        progress = lambda _: None
    original = strict_original_json(input_raw, core)
    capsule = original["capsule"]
    core.exact_keys(capsule, {
        "data_base64", "data_identity", "f64_desired_rhs_reference",
        "parent_new32_call_ids", "parent_new32_role", "protect_call_ids",
        "row_ids", "schema", "scope", "segments", "source_archive",
        "source_results", "teacher_call_ids"}, "CAPSULE_FIELDS")
    require(capsule["schema"] == "pft.kl.exact-lift-reuse-capsule.v1",
            core, "CAPSULE_SCHEMA")
    rosters = {"row_ids": ROW_IDS, "teacher_call_ids": TEACHER_IDS,
               "protect_call_ids": PROTECTION_IDS,
               "parent_new32_call_ids": EXPOSED_IDS}
    for key, expected in rosters.items():
        value = capsule[key]
        require(type(value) is list and all(type(x) is int for x in value)
                and value == expected, core, "CAPSULE_ORDER_" + key)
    encoded = capsule["data_base64"]
    require(type(encoded) is str and len(encoded) == 56012,
            core, "CAPSULE_BASE64_LENGTH")
    try:
        raw = base64.b64decode(encoded, validate=True)
    except (ValueError, binascii.Error) as error:
        raise core.Rejected("CAPSULE_BASE64_INVALID") from error
    require(base64.b64encode(raw).decode("ascii") == encoded,
            core, "CAPSULE_BASE64_CANONICAL")
    identity = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
    require(identity == {"bytes": CAPSULE_BYTES, "sha256": CAPSULE_SHA256}
            and capsule["data_identity"] == identity, core, "CAPSULE_BYTES_OR_SHA")
    segments = capsule["segments"]
    require(type(segments) is list and len(segments) == 6, core, "CAPSULE_SEGMENT_COUNT")
    data, row_hashes, word_count, cursor = {}, 0, 0, 0
    for segment, expected in zip(segments, SEGMENTS, strict=True):
        core.exact_keys(segment, {"array", "bytes", "name", "npy",
                                 "npy_file_identity", "npz", "offset",
                                 "row_payload_sha256"}, "SEGMENT_FIELDS")
        name, offset, rows, size, dtype, shape, segment_sha = expected
        require(type(segment["offset"]) is int and type(segment["bytes"]) is int
                and segment["name"] == name and segment["offset"] == offset == cursor
                and segment["bytes"] == size, core, "SEGMENT_EXTENT")
        array = segment["array"]
        core.exact_keys(array, {"bytes", "dtype", "sha256", "shape"}, "ARRAY_FIELDS")
        require(type(array["bytes"]) is int and array["bytes"] == size
                and array["dtype"] == dtype and array["shape"] == shape
                and type(array["shape"]) is list
                and all(type(x) is int for x in array["shape"])
                and array["sha256"] == segment_sha, core, "ARRAY_DESCRIPTOR")
        piece = raw[offset:offset + size]
        require(len(piece) == size and hashlib.sha256(piece).hexdigest() == segment_sha,
                core, "SEGMENT_PAYLOAD_SHA")
        hashes = segment["row_payload_sha256"]
        require(type(hashes) is list and len(hashes) == rows, core, "ROW_HASH_COUNT")
        stride = 24 if name == "row_ids" else 512
        for row in range(rows):
            actual = hashlib.sha256(piece[row * stride:(row + 1) * stride]).hexdigest()
            require(actual == hashes[row], core, "ROW_PAYLOAD_SHA")
            row_hashes += 1
        if name == "row_ids":
            require(list(struct.unpack("<3q", piece)) == ROW_IDS, core, "I64_ROW_IDS")
        else:
            values = [f32_fixed149(item[0], core, budget)
                      for item in struct.iter_unpack("<I", piece)]
            require(len(values) == rows * 128, core, "F32_COUNT")
            data[name] = [values[i * 128:(i + 1) * 128] for i in range(rows)]
            word_count += len(values)
        cursor += size
    require(cursor == CAPSULE_BYTES and row_hashes == 83 and word_count == 10496,
            core, "CAPSULE_COVERAGE")
    progress("original_f32_capsule_83_row_hashes_bound")

    scale = 1 << 149
    square_scale = 1 << 298
    def exported(numerator, denominator):
        q = budget.canonical(numerator, denominator)
        require(max(abs(q.n).bit_length(), q.d.bit_length())
                <= core.LIMITS["problem_integer_bits"], core, "EXPORTED_PROBLEM_BITS")
        return core.rational_json(q)
    delta = []
    for i in range(3):
        row = []
        for k in range(128):
            value = budget.add_int(data["rows"][i][k], -data["original_rows"][i][k])
            require(abs(value).bit_length() <= 278, core, "EXACT_F32_DIFFERENCE_BITS")
            row.append(value)
        delta.append(row)
    # This target construction uses a common fixed149 integer scale, independently
    # of the generic verifier's canonical-rational right_features implementation.
    target = []
    for i in range(3):
        row = []
        for teacher in data["teacher_hidden"]:
            total = 0
            for k in range(128):
                total = budget.add_int(total, budget.mul_int(delta[i][k], teacher[k]))
            row.append(exported(total, square_scale))
        target.append(row)
    norm_numerator = 0
    for row in delta:
        for value in row:
            norm_numerator = budget.add_int(norm_numerator, budget.mul_int(value, value))
    norm = budget.canonical(norm_numerator, square_scale)
    require(budget.equal(norm, core.Q(int(EXPECTED_N[0]), int(EXPECTED_N[1]))),
            core, "ORIGINAL_EXACT_NORM_MISMATCH")
    protected = data["protect_hidden"] + data["parent_new32_hidden"]
    problem = {
        "schema": "pft.same-target-rational-problem.v1",
        "problem_id": "pft-same-target-raw-real-12-64-v1",
        "source_scope": "PROVIDED_RATIONAL_MATRICES",
        "dimensions": {"d": 128, "r": 3, "m": 12, "n": 64},
        "A": [[exported(data["teacher_hidden"][j][k], scale)
               for j in range(12)] for k in range(128)],
        "B": [[exported(protected[j][k], scale)
               for j in range(64)] for k in range(128)],
        "reference_update": [[exported(v, scale) for v in row] for row in delta],
        "T": target, "epsilon": {"n": "1", "d": "5000"},
        "norm_budget_squared": core.rational_json(norm),
    }
    problem_raw = (json.dumps(problem, sort_keys=True, separators=(",", ":"),
                              ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")
    require(len(problem_raw) <= core.LIMITS["problem_bytes"], core, "DERIVED_PROBLEM_BYTES")
    receipt = {
        "schema": "pft.same-target-actual-f32-binding.v1",
        "source_input": {"bytes": len(input_raw), "sha256": INPUT_SHA256},
        "capsule": identity, "segments_verified": 6,
        "row_payload_sha_checks": row_hashes, "finite_f32_words": word_count,
        "little_endian_i64_row_ids_checked": 3,
        **rosters,
        "teacher_order": "teacher_hidden rows in original call order",
        "protection_order": "protect_hidden then parent_new32_hidden",
        "exact_difference_terms": 384, "independent_integer_teacher_dots": 36,
        "independent_integer_norm_terms": 384,
        "norm_budget_squared": core.rational_json(norm),
        "derived_problem": {"bytes": len(problem_raw),
                            "sha256": hashlib.sha256(problem_raw).hexdigest()},
        "f64_desired_rhs_reference_consumed": False,
        "producer_A_B_T_N_consumed": False,
        "original_npz_or_model_read": False,
        "fresh_holdout_claim": False,
        "arithmetic": budget.snapshot(),
    }
    progress("actual_T_N_independently_recomputed_from_fixed149_integers")
    return problem_raw, receipt

def read_candidate_bundle(raw, core):
    value = core.parse_json(raw, 2 * 1024 * 1024)
    core.exact_keys(value, {
        "schema", "source_input_sha256", "capsule_sha256", "row_ids",
        "teacher_call_ids", "protect_call_ids", "parent_new32_call_ids",
        "candidates"}, "CANDIDATE_BUNDLE_FIELDS")
    require(value["schema"] == "pft.same-target-raw-dual-candidates.v1",
            core, "CANDIDATE_BUNDLE_SCHEMA")
    require(value["source_input_sha256"] == INPUT_SHA256
            and value["capsule_sha256"] == CAPSULE_SHA256, core, "CANDIDATE_SOURCE_BINDING")
    for key, expected in (("row_ids", ROW_IDS), ("teacher_call_ids", TEACHER_IDS),
                          ("protect_call_ids", PROTECTION_IDS),
                          ("parent_new32_call_ids", EXPOSED_IDS)):
        require(type(value[key]) is list and all(type(x) is int for x in value[key])
                and value[key] == expected, core, "CANDIDATE_ORDER_" + key)
    candidates = value["candidates"]
    require(type(candidates) is list and len(candidates) == 6, core, "CANDIDATE_COUNT")
    for candidate, expected_sweep in zip(candidates, SWEEPS, strict=True):
        core.exact_keys(candidate, {"sweeps", "kind", "Lambda", "Z"},
                        "CANDIDATE_FIELDS")
        require(type(candidate["sweeps"]) is int
                and candidate["sweeps"] == expected_sweep
                and candidate["kind"] == "DUAL_LOWER", core, "CANDIDATE_IDENTITY")
    return candidates

def generic_witness(candidate, problem_sha256, core, budget):
    parsed = {
        "Lambda": core.matrix(candidate["Lambda"], 3, 12, budget,
                              core.LIMITS["witness_integer_bits"]),
        "Z": core.matrix(candidate["Z"], 3, 64, budget,
                         core.LIMITS["witness_integer_bits"]),
    }
    for matrix in parsed.values():
        for row in matrix:
            for q in row:
                budget.charge(integer_operations=2, charged_bit_work=
                              2 * max(49, abs(q.n).bit_length(), q.d.bit_length()))
                require(q.d <= (1 << 48) and abs(q.n).bit_length() <= 89,
                        core, "CANDIDATE_GRID_PREBOUND")
                budget.charge(integer_operations=1,
                              charged_bit_work=49 * q.d.bit_length())
                require((1 << 48) % q.d == 0
                        and abs(q.n) <= budget.mul_int(1 << 40, q.d),
                        core, "CANDIDATE_NOT_BOUNDED_FIXED_2_MINUS_48")
    value = {
        "schema": "pft.same-target-raw-witness.v1",
        "problem_sha256": problem_sha256, "kind": "DUAL_LOWER",
        "matrices": {key: [[core.rational_json(q) for q in row] for row in matrix]
                     for key, matrix in parsed.items()},
    }
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")
