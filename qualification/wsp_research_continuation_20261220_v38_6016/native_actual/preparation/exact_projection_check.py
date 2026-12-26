"""Exact saved-point certificate for the fixed F64 linear projection domain.
No import-time work, native calls, floating arithmetic, model code, or file I/O.
The caller separately binds the complete problem and fixed-parameter gates.
"""
import hashlib
import struct
GRID_EXPONENT = 1074
MAGNITUDE = (1 << 63) - 1
FRACTION = (1 << 52) - 1
ONE_WORD = 0x3ff0000000000000
SIGN = 1 << 63
MAX_ROWS = 36364
DIMENSIONS = (49, 147)
SLACK_RECORD_BYTES = 400
OBJECTIVE_DENOMINATOR_EXPONENT = 4 * GRID_EXPONENT + 1

def require(ok, why):
    if not ok:
        raise ValueError(why)

def finite_word_grid(word):
    """Exact signed integer value / 2^-1074, including both signed zeros."""
    require(type(word) is int and 0 <= word < (1 << 64), "u64 word")
    exponent = (word >> 52) & 0x7ff
    fraction = word & FRACTION
    require(exponent != 0x7ff, "finite F64 word")
    integer = fraction if exponent == 0 else ((1 << 52) | fraction) << (exponent - 1)
    return -integer if word & SIGN else integer

def decode_vector(raw, words, label):
    require(type(raw) is bytes and len(raw) == 8 * words, label + " exact bytes")
    return [finite_word_grid(t[0]) for t in struct.iter_unpack("<Q", raw)]

def exact_number(numerator, denominator_exponent):
    """Unreduced exact dyadic; no decimal or floating conversion."""
    signed = ("-" if numerator < 0 else "") + format(abs(numerator), "x")
    return {"signed_numerator_hex": signed,
            "denominator_power_of_two": denominator_exponent}

def certify_projection_point(matrix, dimension, row_count, v_words, x_words, lambda_words):
    """All rows a*x<=b, exact weak-dual bound and drift-aware gap.
    Rows contain d coefficient words and one RHS word. Every row must have
    |a_j|<=1 and an exact +/-1 coefficient. No zero/constant rows are omitted
    here: they must already belong to the caller's separately bound fixed gate.
    Return (report, complete fixed-width signed slack bytes).
    """
    require(type(dimension) is int and dimension in DIMENSIONS, "qualified dimension")
    require(type(row_count) is int and 1 <= row_count <= MAX_ROWS, "qualified row count")
    require(type(matrix) is bytes and len(matrix) == row_count * (dimension + 1) * 8,
            "complete ordered rows and RHS")
    v = decode_vector(v_words, dimension, "v")
    x = decode_vector(x_words, dimension, "x")
    multipliers = decode_vector(lambda_words, row_count, "lambda")
    require(all(t >= 0 for t in multipliers), "all finite lambda numerically nonnegative")

    at_lambda = [0] * dimension
    complementarity_grid = 0
    lambda_v_slack_grid = 0
    negative_rows = []
    minimum_slack = None
    minimum_rows = []
    slack_bytes = bytearray(row_count * SLACK_RECORD_BYTES)
    counts = {
        "decoded_F64_words": 2 * dimension + row_count,
        "complete_rows": 0, "coefficient_products_x": 0,
        "coefficient_products_v": 0, "coefficient_multiplier_products": 0,
        "nonzero_multiplier_rows": 0, "nonzero_coefficients": 0,
        "exact_slack_records": 0, "native_model_solver_optimizer_calls": 0,
        "new_weight_artifacts": 0,
    }
    row_struct = struct.Struct("<" + "Q" * (dimension + 1))
    for index in range(row_count):
        words = row_struct.unpack_from(matrix, index * row_struct.size)
        unit = False
        ax = 0
        av = 0
        lam = multipliers[index]
        for j, word in enumerate(words[:-1]):
            a = finite_word_grid(word)
            counts["decoded_F64_words"] += 1
            magnitude = word & MAGNITUDE
            require(magnitude <= ONE_WORD, "matrix coefficient outside [-1,1]")
            unit |= magnitude == ONE_WORD
            if a:
                counts["nonzero_coefficients"] += 1
                ax += a * x[j]
                av += a * v[j]
                counts["coefficient_products_x"] += 1
                counts["coefficient_products_v"] += 1
                if lam:
                    at_lambda[j] += a * lam
                    counts["coefficient_multiplier_products"] += 1
        require(unit, "complete variable row lacks an exact unit coefficient")
        b = finite_word_grid(words[-1])
        counts["decoded_F64_words"] += 1
        sx = (b << GRID_EXPONENT) - ax
        sv = (b << GRID_EXPONENT) - av
        if sx < 0:
            negative_rows.append(index)
        if minimum_slack is None or sx < minimum_slack:
            minimum_slack, minimum_rows = sx, [index]
        elif sx == minimum_slack:
            minimum_rows.append(index)
        # Finite x/b, |a|<=1, d<=147 imply |sx|<2^3180.
        # Signed 3200 bits suffice; to_bytes rejects unexpected overflow.
        offset = index * SLACK_RECORD_BYTES
        slack_bytes[offset:offset + SLACK_RECORD_BYTES] = sx.to_bytes(
            SLACK_RECORD_BYTES, "little", signed=True)
        if lam:
            complementarity_grid += lam * sx
            lambda_v_slack_grid += lam * sv
            counts["nonzero_multiplier_rows"] += 1
        counts["complete_rows"] += 1
        counts["exact_slack_records"] += 1

    delta = [a - b for a, b in zip(x, v)]
    residual = [(d << GRID_EXPONENT) + z for d, z in zip(delta, at_lambda)]
    objective_numerator = sum(d * d for d in delta) << (2 * GRID_EXPONENT)
    dual_numerator = -(lambda_v_slack_grid << (GRID_EXPONENT + 1))
    dual_numerator -= sum(z * z for z in at_lambda)
    residual_squared = sum(t * t for t in residual)
    algebraic_gap_numerator = residual_squared + (complementarity_grid << (GRID_EXPONENT + 1))
    require(objective_numerator - dual_numerator == algebraic_gap_numerator,
            "exact weak-dual/gap identity; no native stationarity assumption")
    primal = not negative_rows
    if primal:
        require(complementarity_grid >= 0 and algebraic_gap_numerator >= 0,
                "nonnegative feasible gap")
    require(counts["complete_rows"] == counts["exact_slack_records"] == row_count,
            "every ordered variable/box row checked")
    require(counts["decoded_F64_words"] ==
            2 * dimension + row_count + row_count * (dimension + 1),
            "complete word extent")
    complete_slacks = bytes(slack_bytes)

    report = {
        "schema": "hepta.fixed-linear-projection.exact-saved-point.v1",
        "dimension": dimension, "row_count": row_count,
        "matrix_sha256": hashlib.sha256(matrix).hexdigest(),
        "objective_v_sha256": hashlib.sha256(v_words).hexdigest(),
        "point_x_sha256": hashlib.sha256(x_words).hexdigest(),
        "nonnegative_lambda_sha256": hashlib.sha256(lambda_words).hexdigest(),
        "all_rows_exactly_feasible": primal,
        "negative_row_indices": negative_rows,
        "minimum_slack_rows": minimum_rows,
        "minimum_slack_exact": exact_number(minimum_slack, 2 * GRID_EXPONENT),
        "objective_exact": exact_number(objective_numerator, OBJECTIVE_DENOMINATOR_EXPONENT),
        "dual_lower_bound_exact": exact_number(dual_numerator, OBJECTIVE_DENOMINATOR_EXPONENT),
        "algebraic_gap_exact": exact_number(algebraic_gap_numerator, OBJECTIVE_DENOMINATOR_EXPONENT),
        "feasible_objective_gap_upper_exact":
            exact_number(algebraic_gap_numerator, OBJECTIVE_DENOMINATOR_EXPONENT) if primal else None,
        "stationarity_residual_squared_exact": exact_number(residual_squared, 4 * GRID_EXPONENT),
        "complementarity_exact": exact_number(complementarity_grid, 3 * GRID_EXPONENT),
        "exact_gap_identity_verified": True,
        "native_exact_stationarity_assumed": False,
        "exact_KKT": primal and residual_squared == 0 and complementarity_grid == 0,
        "weak_dual_lower_bound_valid_for_given_complete_linear_domain": True,
        "prior_domain_nonemptiness_assumed": False,
        "domain_nonempty_proved_by_this_point": primal,
        "original_fixed_constant_or_Belief_gates_checked_here": False,
        "original_Linf_objective_or_global_NDU_optimality_claimed": False,
        "model_quality_or_production_admission": False,
        "slack_encoding": {
            "record_count": row_count, "record_bytes": SLACK_RECORD_BYTES,
            "signed": True, "byte_order": "little",
            "denominator_power_of_two": 2 * GRID_EXPONENT,
            "bytes": len(complete_slacks), "sha256": hashlib.sha256(complete_slacks).hexdigest(),
        },
        "counts": counts,
    }
    return report, complete_slacks

