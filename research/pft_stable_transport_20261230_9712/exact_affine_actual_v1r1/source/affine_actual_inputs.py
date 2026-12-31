"""Strict lineage and exact dyadic preparation; never imports the lift core."""
import base64
import hashlib
import json
import re
from fractions import Fraction
import affine_actual_spec as spec

PREP_WORK_CAP = 60000
PREP_BITS = 2048
HASH_CAP = 16 * 1024 * 1024


def need(value, code):
    if not value:
        raise ValueError(code)


def pairs(items):
    out = {}
    for key, value in items:
        need(type(key) is str and key not in out, "JSON_DUPLICATE_OR_NONSTRING_KEY")
        out[key] = value
    return out


def strict_json(raw):
    def reject(unused):
        raise ValueError("JSON_NONFINITE")
    return json.loads(raw, object_pairs_hook=pairs, parse_float=str, parse_constant=reject)


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")


def same(left, right):
    return canonical(left) == canonical(right)


def sha_shape(value):
    return (type(value) is str and len(value) == 64 and
            all(c in "0123456789abcdef" for c in value))


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def tick(t, key, amount=1):
    t[key] = t.get(key, 0) + amount


def check(t, value, code):
    tick(t, "checks_attempted")
    need(value, code)
    tick(t, "checks_completed")


def hashed(raw, t):
    tick(t, "hashes_attempted")
    check(t, t.get("hash_bytes", 0) + len(raw) <= HASH_CAP, "PREPARATION_HASH_CAP")
    tick(t, "hash_bytes", len(raw))
    value = hashlib.sha256(raw).hexdigest()
    tick(t, "hashes_returned")
    return value


def checked_identity(raw, expected, t, code):
    observed = {"bytes": len(raw), "sha256": hashed(raw, t)}
    check(t, same(observed, expected), code)
    return observed


def metadata(input_raw, freeze, t):
    check(t, freeze["schema"] == "pft.exact-affine.actual-freeze.v1", "FREEZE_SCHEMA")
    for name, expected in (("core_caps", spec.CORE_CAPS), ("limits", spec.LIMITS),
                           ("problem", spec.PROBLEM)):
        check(t, same(freeze[name], expected), "FROZEN_" + name)
    check(t, set(freeze["inputs"]) == set(spec.DATA_FILES) and
          same(freeze["inputs"]["AFFINE_INPUT_V1.json"], spec.INPUT_PIN), "DATA_ROSTER")
    checked_identity(input_raw, spec.INPUT_PIN, t, "AFFINE_INPUT_PIN")
    tick(t, "input_json_attempted")
    v = strict_json(input_raw)
    tick(t, "input_json_returned")
    check(t, v["schema"] == "pft.exact-affine.actual-reuse-input.v1" and
          v["source_audit_accepted"] is True, "REUSE_SCHEMA_AND_AUDIT_ACCEPTED")
    science_pin = dict(spec.RESULTS_PIN, git_commit=spec.RESULTS_COMMIT,
        path="research/pft_stable_transport_20261230_9712/kl_actual_compare_v1/RESULTS.json")
    check(t, same(v["source_science_result"], science_pin) and
          same(v["source_audit_stdout"], spec.AUDIT_STDOUT_PIN) and
          v["source_audit_code_sha256"] == spec.AUDIT_SOURCE_SHA, "SOURCE_LINEAGE")
    check(t, same(v["parent_checkpoint_metadata"],
                 {"bytes": 28143920, "sha256": spec.CHECKPOINT_SHA}) and
          same(v["parent_head_metadata"], {"bytes": 25755648, "dtype": "float32",
               "shape": [50304, 128], "sha256": spec.PARENT_HEAD_SHA}), "PARENT_METADATA")
    check(t, same(v["head_row_ids"], spec.ROW_IDS) and
          same(v["dimensions"], {"d": 128, "m": 44, "k": 3, "protected": 32, "targets": 12}),
          "DIMENSIONS")
    check(t, same(v["wanted_delta_f64"], spec.WANTED_HEX) and
          same(v["construction_for_next_core"], spec.EXPECTED_CONSTRUCTION), "FIXED_PROBLEM")
    check(t, same(v["original_npz_reads_in_extraction"], 0) and
          same(v["model_calls"], 0), "EXTRACTION_SCOPE")
    capsule = v["capsule"]
    check(t, capsule["schema"] == "pft.kl.exact-lift-reuse-capsule.v1" and
          same(capsule["source_archive"], spec.ARCHIVE_PIN) and
          same(capsule["source_results"], spec.RESULTS_PIN), "CAPSULE_SOURCE")
    check(t, same(capsule["data_identity"], spec.CAPSULE_PIN) and
          same(freeze["capsule_identity"], spec.CAPSULE_PIN), "CAPSULE_PIN_FIELDS")
    check(t, same(capsule["teacher_call_ids"], list(range(65, 77))) and
          same(capsule["protect_call_ids"], list(range(77, 109))) and
          same(capsule["parent_new32_call_ids"], list(range(1, 33))) and
          same(capsule["row_ids"], spec.ROW_IDS), "CAPSULE_ORDER")
    check(t, capsule["f64_desired_rhs_reference"] ==
          "pinned RESULTS.json /construction/wanted_delta_f64", "TARGET_REFERENCE")
    check(t, type(capsule["data_base64"]) is str and len(capsule["data_base64"]) == 56012,
          "CAPSULE_BASE64_EXTENT")
    tick(t, "capsule_base64_decodes_attempted")
    data = base64.b64decode(capsule["data_base64"], validate=True)
    tick(t, "capsule_base64_decodes_returned")
    tick(t, "capsule_raw_bytes_returned", len(data))
    checked_identity(data, spec.CAPSULE_PIN, t, "CAPSULE_FULL_RAW_IDENTITY")
    tick(t, "capsule_base64_reencodes_attempted")
    encoded = base64.b64encode(data).decode("ascii")
    tick(t, "capsule_base64_reencodes_returned")
    check(t, encoded == capsule["data_base64"], "CAPSULE_CANONICAL_BASE64")
    check(t, type(capsule["segments"]) is list and len(capsule["segments"]) == 6,
          "CAPSULE_ROSTER")
    payloads, bound = {}, []
    for number, (entry, frozen) in enumerate(zip(capsule["segments"], spec.SEGMENTS)):
        name, offset, size, shape, dtype, npz, npy, digest = frozen
        check(t, set(entry) == {"name", "offset", "bytes", "array", "npz", "npy",
                               "npy_file_identity", "row_payload_sha256"}, "SEGMENT_FIELDS")
        array = {"bytes": size, "shape": shape, "dtype": dtype, "sha256": digest}
        for key, value in (("name", name), ("offset", offset), ("bytes", size),
                           ("array", array), ("npz", npz), ("npy", npy)):
            check(t, same(entry[key], value), "SEGMENT_" + name + "_" + key)
        nrec = entry["npy_file_identity"]
        check(t, set(nrec) == {"bytes", "sha256"} and type(nrec["bytes"]) is int and
              size < nrec["bytes"] <= size + 4108 and sha_shape(nrec["sha256"]), "NPY_ID_RECORD")
        row_count = shape[0] if len(shape) == 2 else 1
        rows = entry["row_payload_sha256"]
        check(t, type(rows) is list and len(rows) == row_count and
              all(sha_shape(x) for x in rows), "ROW_DIGEST_ROSTER")
        if number < 5:
            part = data[offset:offset + size]
            checked_identity(part, {"bytes": size, "sha256": digest}, t, "SEGMENT_RAW_PIN")
            width = size // row_count
            for index in range(row_count):
                observed = hashed(part[index * width:(index + 1) * width], t)
                check(t, observed == rows[index], "ROW_RAW_PIN")
                tick(t, "consumed_segment_rows_hashed")
            payloads[name] = part
            tick(t, "consumed_segments")
        bound.append(dict(entry))
    order = v["constraint_order"]
    check(t, type(order) is list and len(order) == 44, "ORDER_LENGTH")
    for column, item in enumerate(order):
        protected = column < 32
        index = column if protected else column - 32
        segment = bound[1 if protected else 0]
        expected_role = "kl_protect" if protected else "kl_teacher"
        expected_call = (77 if protected else 65) + index
        check(t, set(item) == {"role", "index_within_role", "call_id", "label",
                              "input_ids", "hidden_sha256"}, "ORDER_FIELDS")
        check(t, same(item["role"], expected_role) and same(item["index_within_role"], index) and
              same(item["call_id"], expected_call) and
              item["hidden_sha256"] == segment["row_payload_sha256"][index], "ORDER_BINDING")
        check(t, type(item["label"]) is str and 1 <= len(item["label"]) <= 64 and
              type(item["input_ids"]) is list and 1 <= len(item["input_ids"]) <= 256 and
              all(type(x) is int and 0 <= x < 50304 for x in item["input_ids"]), "ORDER_INPUTS")
        tick(t, "constraint_records_validated")
    check(t, t["consumed_segments"] == 5 and t["consumed_segment_rows_hashed"] == 51,
          "CAPSULE_CONSUMPTION_COUNTS")
    t["unused_segment_numeric_words"] = 0
    return v, payloads, bound


def fraction_checked(value, t):
    bits = max(value.numerator.bit_length(), value.denominator.bit_length())
    t["max_preparation_fraction_bits"] = max(t.get("max_preparation_fraction_bits", 0), bits)
    check(t, bits <= PREP_BITS, "PREPARATION_INPUT_BITS")
    return value


def f32_matrix(raw, rows, columns, t):
    check(t, len(raw) == rows * columns * 4, "F32_EXTENT")
    values, cursor = [], 0
    for unused in range(rows):
        row = []
        for unused_column in range(columns):
            tick(t, "f32_words_attempted")
            word = int.from_bytes(raw[cursor:cursor + 4], "little")
            cursor += 4
            tick(t, "f32_words_returned")
            e, m = (word >> 23) & 255, word & 0x7fffff
            check(t, e != 255, "NONFINITE_F32")
            units = m if e == 0 else (0x800000 | m) << (e - 1)
            units = -units if word >> 31 else units
            value = fraction_checked(Fraction(units, 1 << 149), t)
            row.append(value)
            tick(t, "f32_words_validated")
            if word == 0x80000000:
                tick(t, "negative_zero_words")
        values.append(tuple(row))
    return tuple(values)


def dyadic(text, t):
    tick(t, "target_dyadics_attempted")
    match = re.fullmatch(r"(-?)0x1\.([0-9a-f]{13})p([+-][0-9]+)", text)
    check(t, match is not None, "FROZEN_TARGET_HEX_GRAMMAR")
    exponent = int(match[3]) - 52
    check(t, -56 <= exponent <= -49, "FROZEN_TARGET_EXPONENT")
    mantissa = int("1" + match[2], 16) * (-1 if match[1] else 1)
    value = Fraction(mantissa, 1 << -exponent)
    tick(t, "target_dyadics_returned")
    fraction_checked(value, t)
    tick(t, "target_dyadics_validated")
    return value


def arithmetic(op, a, b, t):
    name = "prep_" + op
    tick(t, name + "_attempted")
    tick(t, "prep_work_attempted")
    check(t, t["prep_work_attempted"] <= PREP_WORK_CAP, "PREPARATION_WORK_CAP")
    value = a * b if op == "mul" else a + b
    tick(t, name + "_returned")
    fraction_checked(value, t)
    tick(t, name + "_validated")
    tick(t, "prep_work_validated")
    return value


def problem_sha(K, P, B, Y, t):
    h = hashlib.sha256()
    tick(t, "problem_hash_attempted")
    t["problem_hash_bytes"] = 0
    def feed(raw):
        check(t, t["problem_hash_bytes"] + len(raw) <= spec.CORE_CAPS["input_hash_byte_cap"],
              "PROBLEM_HASH_CAP")
        h.update(raw)
        tick(t, "problem_hash_bytes", len(raw))
    feed(b"pft.exact-affine.problem.v1\n")
    for name, matrix in (("K", K), ("P", P), ("B", B), ("Y", Y)):
        feed((name + ":" + str(len(matrix)) + ":" + str(len(matrix[0])) + "\n").encode("ascii"))
        for row in matrix:
            for value in row:
                feed((format(value.numerator, "x") + "/" +
                      format(value.denominator, "x") + "\n").encode("ascii"))
                tick(t, "problem_hash_scalars")
    feed(b"dual:none\n")
    tick(t, "problem_hash_returned")
    return h.hexdigest()


def prepare(input_raw, freeze, t):
    need(type(t) is dict and not t, "EMPTY_PREPARATION_TRACE")
    t.update(status="entered", stage="metadata", attempted=1, completed=0,
             numeric_npz_decodes=0, model_calls=0, checkpoint_reads=0,
             preparation_work_cap=PREP_WORK_CAP, new_f32_casts=0)
    try:
        v, raw, segments = metadata(input_raw, freeze, t)
        t["stage"] = "exact_storage_decode"
        teacher = f32_matrix(raw["teacher_hidden"], 12, 128, t)
        protect = f32_matrix(raw["protect_hidden"], 32, 128, t)
        P = f32_matrix(raw["original_rows"], 3, 128, t)
        Y = f32_matrix(raw["rows"], 3, 128, t)
        rows = []
        for offset in range(0, 24, 8):
            tick(t, "i64_words_attempted")
            rows.append(int.from_bytes(raw["row_ids"][offset:offset + 8], "little", signed=True))
            tick(t, "i64_words_returned")
        check(t, same(rows, spec.ROW_IDS), "ACTUAL_HEAD_ROW_IDS")
        t["i64_words_validated"] = 3
        D = tuple(tuple(dyadic(x, t) for x in row) for row in v["wanted_delta_f64"])
        K = tuple(tuple(row[column] for row in protect + teacher) for column in range(128))
        t["stage"] = "exact_absolute_rhs"
        B = []
        for row_index in range(3):
            output = []
            for column in range(44):
                value = Fraction(0)
                for coordinate in range(128):
                    product = arithmetic("mul", P[row_index][coordinate], K[coordinate][column], t)
                    value = arithmetic("add", value, product, t)
                if column >= 32:
                    value = arithmetic("add", value, D[column - 32][row_index], t)
                output.append(value)
            B.append(tuple(output))
        B = tuple(B)
        t["stage"] = "semantic_and_problem_binding"
        lineage = {"schema": "pft.exact-affine.actual-lineage.v1",
                   "input": spec.INPUT_PIN, "audit_stdout": spec.AUDIT_STDOUT_PIN,
                   "audit_source_sha256": spec.AUDIT_SOURCE_SHA,
                   "archive": spec.ARCHIVE_PIN, "producer_results": spec.RESULTS_PIN,
                   "producer_freeze_sha256": spec.SCIENCE_FREEZE_SHA,
                   "checkpoint_sha256": spec.CHECKPOINT_SHA, "parent_head_sha256": spec.PARENT_HEAD_SHA,
                   "capsule_identity": spec.CAPSULE_PIN, "segments": segments,
                   "used_segment_names": [x[0] for x in spec.SEGMENTS[:5]],
                   "unused_segment_numeric_words": 0, "order": v["constraint_order"]}
        features = {"K_layout": "[protect32;teacher12].T", "segments": [segments[1], segments[0]],
                    "parent_head_sha256": spec.PARENT_HEAD_SHA}
        objective = {"metric": "euclidean_mu1", "absolute_rows": rows,
                     "fixed_D_hex": spec.WANTED_HEX, "source_results": spec.RESULTS_PIN,
                     "B": "P K + [zeros(3,32), D.T]", "probability_reoptimized": False}
        binding = {"schema": "pft.exact-affine.context.v1", "version": "exact-affine-lift-v1",
                   "axis": "physical_parameter_coordinates", "metric": "euclidean_mu1",
                   "input_role": "provided_exact_values", "parent_sha256": spec.PARENT_HEAD_SHA,
                   "features_sha256": hashed(canonical(features), t),
                   "protection_sha256": spec.SEGMENTS[1][-1],
                   "objective_sha256": hashed(canonical(objective), t),
                   "constraint_order_sha256": hashed(canonical(v["constraint_order"]), t),
                   "problem_sha256": problem_sha(K, P, B, Y, t), "head_row_ids": rows,
                   "protected_count": 32, "target_count": 12, "physical_blocks": spec.BLOCKS,
                   "stored_f32_sha256": spec.SEGMENTS[3][-1],
                   "stored_lineage_sha256": hashed(canonical(lineage), t)}
        check(t, (t["f32_words_validated"], t["target_dyadics_validated"],
                  t["prep_mul_validated"], t["prep_add_validated"], t["problem_hash_scalars"]) ==
              (6400, 36, 16896, 16932, 6532), "PREPARATION_FINAL_COUNTS")
        t.update(status="completed", completed=1, stage="returned")
        return K, P, B, Y, binding, raw["rows"], lineage
    except BaseException as error:
        t.update(status="failed", completed=0, error_type=type(error).__name__,
                 error_code=str(error)[:240])
        raise
