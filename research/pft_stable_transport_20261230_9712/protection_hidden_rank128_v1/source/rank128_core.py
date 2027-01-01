"""Fixed ML hidden rank audit. SOURCE_ONLY until Root dispatch."""
import base64
import hashlib
import json
P = 65521
N = 128
INPUT_BLOB = "3d916451c98da3081167ab2b1752b79292b9cf62"
INPUT_BYTES = 95559
INPUT_SHA = "04756c8354112a3c43253864760d30a3c1b3a204e5f4739f62f8f20e866add04"
MATRIX_BYTES = 65536
MATRIX_SHA = "1db117d13202d56df5c1f2e3f8acab5aee292ffd62f8ddd7c5caa71775c7957e"
MAJOR_CAP = 20000000
OUTPUT_CAP = 262144
ROW_ORDER = ["old KL_PROTECT 32 rows", "old PARENT_NEW32 32 rows",
             "new retention64 parent 64 rows"]

class RankAuditError(ValueError):
    pass

def require(ok, code):
    if not ok:
        raise RankAuditError(code)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def canonical(obj):
    return (json.dumps(obj, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")

def no_duplicates(pairs):
    out = {}
    for key, value in pairs:
        require(key not in out, "DUPLICATE_JSON_KEY")
        out[key] = value
    return out

def reject_float(text):
    raise RankAuditError("NONINTEGER_JSON_NUMBER")

def bounded_int(text):
    require(len(text) <= 20, "JSON_INTEGER_TOKEN_CAP")
    return int(text)

class Work:
    """Counts the listed integer arithmetic, not all machine operations."""
    def __init__(self, trace, checkpoint):
        self.trace = trace
        self.checkpoint = checkpoint
        trace["arithmetic"] = {"attempted": 0, "admitted": 0,
                               "returned": 0, "validated": 0,
                               "cap": MAJOR_CAP, "calls_by_kind": {}}

    def enter(self, name, count):
        a = self.trace["arithmetic"]
        a["attempted"] += count
        require(a["attempted"] <= MAJOR_CAP, "ARITHMETIC_CAP")
        a["admitted"] += count
        a["calls_by_kind"][name] = a["calls_by_kind"].get(name, 0) + 1

    def finish(self, count, result, kind):
        a = self.trace["arithmetic"]
        a["returned"] += count
        require(type(result) is int, "ARITHMETIC_RESULT_TYPE")
        if kind == "residue":
            require(0 <= result < P, "RESIDUE_RANGE")
        elif kind == "accumulator":
            require(0 <= result < (1 << 39), "DOT_ACCUMULATOR_RANGE")
        a["validated"] += count
        return result

    def remainder(self, x):
        self.enter("integer_remainder", 1)
        return self.finish(1, x % P, "residue")

    def mulmod(self, x, y):
        self.enter("multiply_then_remainder", 2)
        require(0 <= x < P and 0 <= y < P, "MULMOD_ARGUMENT")
        return self.finish(2, (x * y) % P, "residue")

    def eliminate(self, x, factor, pivot):
        self.enter("multiply_subtract_remainder", 3)
        require(all(type(v) is int and 0 <= v < P
                    for v in (x, factor, pivot)), "ELIMINATE_ARGUMENT")
        return self.finish(3, (x - factor * pivot) % P, "residue")

    def accumulate(self, old, x, y):
        self.enter("exact_product_accumulate", 2)
        require(0 <= old < (1 << 39) and 0 <= x < P and 0 <= y < P,
                "ACCUMULATE_ARGUMENT")
        return self.finish(2, old + x * y, "accumulator")

    def inverse(self, x):
        require(type(x) is int and 0 < x < P, "ZERO_OR_INVALID_PIVOT")
        result = 1
        # Sixteen fixed exponent bits; 15 one bits: 31 mulmod calls.
        for bit in range(15, -1, -1):
            result = self.mulmod(result, result)
            if ((P - 2) >> bit) & 1:
                result = self.mulmod(result, x)
        require(self.mulmod(result, x) == 1, "INVERSE_VERIFICATION")
        self.trace["inverse_checks"] += 1
        return result

def identity(raw):
    return {"bytes": len(raw), "sha256": sha(raw)}

def matrix_u16_identity(matrix):
    raw = bytearray()
    for row in matrix:
        for value in row:
            require(type(value) is int and 0 <= value < P, "MATRIX_SERIALIZE")
            raw.extend(value.to_bytes(2, "little"))
    return identity(bytes(raw))

def parse_input(raw, trace):
    require(type(raw) is bytes and len(raw) == INPUT_BYTES, "INPUT_LENGTH_TYPE")
    require(sha(raw) == INPUT_SHA, "INPUT_SHA")
    trace["input_identity"] = identity(raw)
    obj = json.loads(raw, object_pairs_hook=no_duplicates,
                     parse_float=reject_float, parse_int=bounded_int,
                     parse_constant=reject_float)
    require(type(obj) is dict and set(obj) == {
        "schema", "status", "shape", "dtype", "row_order",
        "matrix", "sources", "scope"}, "INPUT_SCHEMA_KEYS")
    require(obj["schema"] == "pft.protected-hidden-rank128.input.v1" and
            obj["status"] == "PREPARED_BYTES_ONLY_NOT_NUMERICALLY_DECODED",
            "INPUT_SCHEMA_STATUS")
    require(type(obj["shape"]) is list and len(obj["shape"]) == 2 and
            all(type(x) is int and x == N for x in obj["shape"]) and
            obj["dtype"] == "f32_le" and obj["row_order"] == ROW_ORDER,
            "INPUT_SHAPE_ORDER")
    m = obj["matrix"]
    require(type(m) is dict and set(m) == {"bytes", "sha256", "base64"} and
            type(m["bytes"]) is int and m["bytes"] == MATRIX_BYTES and
            m["sha256"] == MATRIX_SHA and type(m["base64"]) is str and
            len(m["base64"]) == 87384, "MATRIX_DESCRIPTOR")
    decoded = base64.b64decode(m["base64"].encode("ascii"), validate=True)
    require(base64.b64encode(decoded).decode("ascii") == m["base64"],
            "MATRIX_BASE64_CANONICAL")
    require(len(decoded) == MATRIX_BYTES and sha(decoded) == MATRIX_SHA,
            "MATRIX_IDENTITY")

    bindings = obj["sources"]["old_segment_bindings"]
    require(type(bindings) is list and len(bindings) == 2, "OLD_SEGMENT_COUNT")
    wanted_names = ("protect_hidden", "parent_new32_hidden")
    trace["segment_checks"] = []
    for segment, binding in enumerate(bindings):
        start = segment * 16384
        block = decoded[start:start + 16384]
        require(binding["name"] == wanted_names[segment] and
                binding["array"]["shape"] == [32, 128] and
                binding["array"]["dtype"] == "float32" and
                binding["array"]["bytes"] == 16384 and
                sha(block) == binding["array"]["sha256"], "OLD_SEGMENT_BINDING")
        hashes = binding["row_payload_sha256"]
        require(type(hashes) is list and len(hashes) == 32, "OLD_ROW_HASH_COUNT")
        for row in range(32):
            require(sha(block[row * 512:(row + 1) * 512]) == hashes[row],
                    "OLD_ROW_BINDING")
            trace["old_row_hashes_validated"] += 1
        trace["segment_checks"].append({"name": wanted_names[segment],
                                        **identity(block)})
    new_block = decoded[32768:]
    require(identity(new_block) == obj["sources"]["new_capsule"]["parent_hidden_identity"],
            "NEW_SEGMENT_BINDING")
    trace["segment_checks"].append({"name": "new_retention64_parent_hidden",
                                    **identity(new_block)})
    require(obj["scope"]["all_inputs_previously_exposed"] is True,
            "EXPOSED_INPUT_SCOPE")
    trace["matrix_identity"] = identity(decoded)
    return decoded

def decode_two_ways(raw, work, trace):
    powers = [1]
    for _ in range(253):
        powers.append(work.mulmod(powers[-1], 2))
    one, two = [], []
    for index in range(N * N):
        if index % N == 0:
            work.checkpoint()
        word_bytes = raw[index * 4:(index + 1) * 4]
        trace["f32_words_attempted"] += 1
        # A: reconstruct the complete signed integer h * 2**149.
        word = int.from_bytes(word_bytes, "little")
        exponent = (word >> 23) & 255
        fraction = word & 0x7fffff
        require(exponent != 255, "NONFINITE_F32")
        integer = fraction if exponent == 0 else (0x800000 + fraction) << (exponent - 1)
        if word & 0x80000000:
            integer = -integer
        bits = abs(integer).bit_length()
        require(bits <= 277, "F32_INTEGER_BIT_BOUND")
        trace["max_decoded_integer_bits"] = max(trace["max_decoded_integer_bits"], bits)
        residue_a = work.remainder(integer)
        trace["method_a_returned"] += 1
        # B: byte fields and a separate modular powers-of-two table.
        b0, b1, b2, b3 = word_bytes
        e = ((b3 & 127) << 1) | (b2 >> 7)
        require(e != 255, "NONFINITE_F32_METHOD_B")
        mantissa = ((b2 & 127) << 16) | (b1 << 8) | b0
        if e != 0:
            mantissa += 8388608
        coefficient = powers[e - 1] if e != 0 else 1
        residue_b = work.mulmod(work.remainder(mantissa), coefficient)
        if b3 & 128:
            residue_b = work.remainder(-residue_b)
        trace["method_b_returned"] += 1
        require(residue_a == residue_b, "INDEPENDENT_F32_MOD_MISMATCH")
        trace["f32_words_validated"] += 1
        one.append(residue_a)
        two.append(residue_b)
    a = [one[row * N:(row + 1) * N] for row in range(N)]
    independent = [two[row * N:(row + 1) * N] for row in range(N)]
    trace["matrix_mod_identity"] = matrix_u16_identity(a)
    require(matrix_u16_identity(independent) == trace["matrix_mod_identity"],
            "INDEPENDENT_MATRIX_IDENTITY")
    return a, independent

def reduce_matrix(matrix, work, trace, label):
    trace["reductions_attempted"] += 1
    size = len(matrix)
    require(size in (2, N) and all(type(row) is list and len(row) == size
            for row in matrix), "REDUCTION_SHAPE")
    require(all(type(x) is int and 0 <= x < P for row in matrix for x in row),
            "REDUCTION_RESIDUES")
    rref = [row[:] for row in matrix]
    transform = [[int(i == j) for j in range(size)] for i in range(size)]
    pivots = []
    trace["active_reduction"] = {"label": label, "size": size,
                                 "pivot_columns": pivots,
                                 "RREF": rref, "E": transform}
    row_index = 0
    for column in range(size):
        work.checkpoint()
        selected = None
        for candidate in range(row_index, size):
            trace["pivot_candidates_checked"] += 1
            if rref[candidate][column] != 0:
                selected = candidate
                break
        if selected is None:
            continue
        if selected != row_index:
            rref[row_index], rref[selected] = rref[selected], rref[row_index]
            transform[row_index], transform[selected] = transform[selected], transform[row_index]
            trace["row_swaps"] += 1
        inverse = work.inverse(rref[row_index][column])
        for j in range(size):
            rref[row_index][j] = work.mulmod(rref[row_index][j], inverse)
            transform[row_index][j] = work.mulmod(transform[row_index][j], inverse)
        for i in range(size):
            if i == row_index:
                continue
            work.checkpoint()
            factor = rref[i][column]
            trace["elimination_rows_examined"] += 1
            if factor == 0:
                continue
            for j in range(size):
                rref[i][j] = work.eliminate(rref[i][j], factor, rref[row_index][j])
                transform[i][j] = work.eliminate(transform[i][j], factor, transform[row_index][j])
        pivots.append(column)
        row_index += 1
        if row_index == size:
            break
    trace["reductions_returned"] += 1
    return {"size": size, "rank": row_index, "pivot_columns": pivots,
            "RREF": rref, "E": transform}


def verify_witness(independent_matrix, result, work, trace):
    """Independent dense integer multiplication, not a row-operation replay."""
    trace["witness_verifications_attempted"] += 1
    size = len(independent_matrix)
    e, rref = result["E"], result["RREF"]
    require(result["size"] == size and len(e) == size and len(rref) == size and
            all(type(row) is list and len(row) == size for row in e + rref),
            "WITNESS_SHAPE")
    require(all(type(x) is int and 0 <= x < P for row in e + rref for x in row),
            "WITNESS_RANGE")
    derived_pivots = []
    zero_seen = False
    for i in range(size):
        work.checkpoint()
        leading = next((j for j in range(size) if rref[i][j] != 0), None)
        if leading is None:
            zero_seen = True
        else:
            require(not zero_seen and (not derived_pivots or
                    leading > derived_pivots[-1]) and rref[i][leading] == 1,
                    "RREF_LEADING_STRUCTURE")
            require(all(rref[k][leading] == int(k == i) for k in range(size)),
                    "RREF_PIVOT_COLUMN")
            derived_pivots.append(leading)
        for j in range(size):
            accumulator = 0
            for k in range(size):
                accumulator = work.accumulate(accumulator, e[i][k],
                                              independent_matrix[k][j])
            actual = work.remainder(accumulator)
            require(actual == rref[i][j], "EA_RREF_MISMATCH")
            trace["matrix_product_entries_verified"] += 1
    require(derived_pivots == result["pivot_columns"] and
            len(derived_pivots) == result["rank"], "WITNESS_RANK")
    if result["rank"] == size:
        require(all(rref[i][j] == int(i == j)
                    for i in range(size) for j in range(size)), "FULL_RANK_NOT_IDENTITY")
    trace["witness_verifications_returned"] += 1
    trace["witness_verifications_validated"] += 1
    result["E_identity_u16le"] = matrix_u16_identity(e)
    result["RREF_identity_u16le"] = matrix_u16_identity(rref)
    result["EA_equals_RREF_modulus"] = True
    result["EA_equals_identity_modulus"] = result["rank"] == size
    trace.pop("active_reduction", None)

def literal_controls(work, trace):
    # Four fixed 2x2 examples. Expected RREF/E are literal, not production outputs.
    fixtures = [
        ("row_swap_full", [[0, 1], [1, 0]], 2,
         [[1, 0], [0, 1]], [[0, 1], [1, 0]], "real_rank_2_by_determinant_minus_1"),
        ("dependent_rows", [[1, 2], [2, 4]], 1,
         [[1, 2], [0, 0]], [[1, 0], [65519, 1]], "real_rank_1_by_literal_dependence"),
        ("zero", [[0, 0], [0, 0]], 0,
         [[0, 0], [0, 0]], [[1, 0], [0, 1]], "real_rank_0_by_literal_zero"),
        ("modular_blind_spot", [[1, 0], [0, 65521]], 1,
         [[1, 0], [0, 0]], [[1, 0], [0, 1]], "real_rank_2_despite_modular_rank_1"),
    ]
    trace["literal_controls"] = []
    for label, original, rank, expected_rref, expected_e, interpretation in fixtures:
        work.checkpoint()
        trace["literal_controls_attempted"] += 1
        major_before = trace["arithmetic"]["attempted"]
        matrix = [[work.remainder(x) for x in row] for row in original]
        result = reduce_matrix(matrix, work, trace, label)
        verify_witness(matrix, result, work, trace)
        require(result["rank"] == rank and result["RREF"] == expected_rref and
                result["E"] == expected_e, "LITERAL_CONTROL_MISMATCH:" + label)
        trace["literal_controls_validated"] += 1
        trace["literal_controls"].append({"name": label, "input": original,
            "expected_rank": rank, "expected_RREF": expected_rref, "expected_E": expected_e,
            "interpretation": interpretation, "actual": result, "passed": True,
            "major_attempted": trace["arithmetic"]["attempted"] - major_before})


def audit(input_bytes, trace, checkpoint=lambda: None):
    require(type(trace) is dict and not trace, "TRACE_MUST_BE_EMPTY_DICT")
    trace.update(schema="pft.protected-hidden-rank128.trace.v1",
        status="entered", attempted=1, returned=0, validated=0,
        f32_words_attempted=0, f32_words_validated=0, method_a_returned=0,
        method_b_returned=0, max_decoded_integer_bits=0, inverse_checks=0,
        old_row_hashes_validated=0, reductions_attempted=0, reductions_returned=0,
        row_swaps=0, pivot_candidates_checked=0, elimination_rows_examined=0,
        witness_verifications_attempted=0, witness_verifications_returned=0,
        witness_verifications_validated=0, matrix_product_entries_verified=0,
        literal_controls_attempted=0, literal_controls_validated=0,
        actual_rank_attempted=0, actual_rank_returned=0, actual_rank_validated=0)
    work = Work(trace, checkpoint)
    try:
        checkpoint()
        raw = parse_input(input_bytes, trace)
        literal_controls(work, trace)
        trace["status"] = "decoding_fixed_matrix"
        first, independent = decode_two_ways(raw, work, trace)
        trace["status"] = "reducing_fixed_matrix"
        trace["actual_rank_attempted"] = 1
        result = reduce_matrix(first, work, trace, "fixed_128_by_128")
        trace["actual_rank_returned"] = 1
        trace["status"] = "verifying_fixed_witness"
        verify_witness(independent, result, work, trace)
        trace["actual_rank_validated"] = 1
        require(trace["literal_controls_validated"] == 4 and
                trace["f32_words_validated"] == 16384 and
                trace["matrix_product_entries_verified"] == 16400 and
                trace["reductions_attempted"] == 5 and
                trace["witness_verifications_validated"] == 5, "FIXED_COUNTS")
        require(identity(input_bytes) == trace["input_identity"], "INPUT_CHANGED")
        full = result["rank"] == N
        response = {"schema": "pft.protected-hidden-rank128.result.v1",
            "completed": True,
            "status": "full_real_rank_established" if full else "real_rank_lower_bound_only",
            "input_blob": INPUT_BLOB, "input_identity": trace["input_identity"],
            "matrix_identity": trace["matrix_identity"], "modulus": P,
            "shape": [N, N], "row_order": ROW_ORDER, "integer_scale_power_two": 149,
            "modular_rank": result["rank"], "real_rank_lower_bound": result["rank"],
            "full_real_rank_established": full,
            "real_rank_deficiency_established": False,
            "additional_moduli_tried": 0, "witness": result,
            "scope": {"all_inputs_previously_exposed": True,
                "fixed_same_hidden_ideal_common_head_only": True,
                "native_bitwise_impossibility_established": False,
                "tolerance_1_over_5000_impossibility_established": False,
                "model_calls": 0, "NPZ_reads": 0, "gate_queries": 0,
                "RNE_calls": 0, "candidate_constructions": 0},
            "trace": trace}
        trace["status"] = "returned"
        trace["returned"] = trace["validated"] = 1
        require(len(canonical(response)) <= OUTPUT_CAP, "CORE_OUTPUT_CAP")
        return response
    except BaseException as exc:
        trace["status"] = "failed"
        trace["returned"] = trace["validated"] = 0
        trace["error"] = {"type": type(exc).__name__, "message": str(exc)[:384]}
        raise
