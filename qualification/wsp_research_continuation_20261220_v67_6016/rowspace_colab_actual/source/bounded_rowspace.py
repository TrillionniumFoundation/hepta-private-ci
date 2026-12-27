"""Fixed exact 32 x 19 rowspace problem; no computation at import.

Only saved H and saved F32-lift D enter the mathematical problem. Every
elimination division is exact; no tolerance, numerical pivot, or fallback.
"""
import struct
import time

ROWS, COLS, HIDDEN, BIT_CAP = 32, 19, 18, 32768

def need(ok, message):
    if not ok:
        raise ArithmeticError(message)

def integer_record(x):
    need(type(x) is int and abs(x).bit_length() <= BIT_CAP, "bounded integer output")
    return {"negative": x < 0, "magnitude_hex": format(abs(x), "x")}

def packed_matrix(rows):
    return [[integer_record(x) for x in row] for row in rows]

class Arithmetic:
    def __init__(self, counts, checkpoint):
        self.c, self.checkpoint = counts, checkpoint
        self.stage, self.started_cpu = "decode", time.process_time()
        self.max_bits, self.by_stage = 0, {}
    def at(self, stage):
        self.stage = stage
        self.check()
    def check(self):
        self.checkpoint()
        need(time.process_time() - self.started_cpu <= 12.0, "exact integer CPU cap 12 seconds")
    def count(self, operation):
        key = "integer_" + operation
        self.c[key] = self.c.get(key, 0) + 1
        s = self.by_stage.setdefault(self.stage, {})
        s[operation] = s.get(operation, 0) + 1
    def value(self, x):
        need(type(x) is int, "ordinary Python integer")
        n = abs(x).bit_length()
        self.c["integer_bit_checks"] = self.c.get("integer_bit_checks", 0) + 1
        self.max_bits = max(self.max_bits, n)
        need(n <= BIT_CAP, "32768-bit integer cap")
        return x
    def add(self, x, y):
        self.count("adds")
        return self.value(x + y)
    def sub(self, x, y):
        self.count("subtracts")
        return self.value(x - y)
    def mul(self, x, y):
        self.count("multiplies")
        return self.value(x * y)
    def shift(self, x, n):
        need(type(n) is int and 0 <= n <= BIT_CAP, "bounded nonnegative shift")
        self.count("left_shifts")
        return self.value(x << n)
    def div(self, x, d):
        need(d != 0, "nonzero exact divisor")
        self.count("exact_divmods")
        q, r = divmod(x, d)
        self.value(q); self.value(r)
        need(r == 0, "fraction-free division was not exact")
        return q
    def report(self):
        return {"integer_bit_cap": BIT_CAP, "maximum_integer_bits_seen": self.max_bits,
                "operations_by_stage": self.by_stage,
                "cpu_since_integer_stage_start": time.process_time() - self.started_cpu}

def dyadic64(word, op):
    """Reduced signed numerator and power-of-two denominator exponent."""
    need(type(word) is int and 0 <= word < 1 << 64, "one original F64 word")
    exponent, fraction = (word >> 52) & 2047, word & ((1 << 52) - 1)
    need(exponent != 2047, "finite binary64 input")
    op.c["original_F64_words_integer_decoded"] = op.c.get("original_F64_words_integer_decoded", 0) + 1
    n, shift = (fraction, -1074) if exponent == 0 else ((1 << 52) | fraction, exponent - 1075)
    if n == 0:
        return 0, 0
    if shift >= 0:
        n, denominator = op.shift(n, shift), 0
    else:
        denominator = -shift
        take = min((n & -n).bit_length() - 1, denominator)
        n >>= take
        denominator -= take
        op.c["dyadic_reductions"] = op.c.get("dyadic_reductions", 0) + 1
    return op.value(-n if word >> 63 else n), denominator

def f32_lift_word(word):
    need(type(word) is int and 0 <= word < 1 << 32, "one stored F32 word")
    sign, exponent, fraction = (word & 0x80000000) << 32, (word >> 23) & 255, word & 0x7fffff
    need(exponent != 255, "finite F32 word")
    if exponent:
        return sign | ((exponent + 896) << 52) | (fraction << 29)
    if not fraction:
        return sign
    lead = fraction.bit_length() - 1
    return sign | ((lead + 874) << 52) | ((fraction - (1 << lead)) << (52 - lead))

def integer_inputs(h_raw, incoming_raw, words, op):
    need(type(h_raw) is bytes and len(h_raw) == ROWS * HIDDEN * 8, "fixed 32 x 18 saved H")
    need(type(incoming_raw) is bytes and len(incoming_raw) == COLS * 8, "fixed nineteen saved D words")
    need(type(words) in (list, tuple) and len(words) == COLS, "nineteen stored F32 commitments")
    decoded_h, max_l = [], 0
    for word in struct.unpack("<576Q", h_raw):
        n, d = dyadic64(word, op)
        need(n >= 0 and d <= 256, "H nonnegative and reduced denominator <= 2^256")
        need(n < op.shift(1, 32 + d), "H strictly below 2^32")
        decoded_h.append((n, d)); max_l = max(max_l, d)
    matrix = []
    for i in range(ROWS):
        row = [op.shift(n, max_l - d) for n, d in decoded_h[i * HIDDEN:(i + 1) * HIDDEN]]
        row.append(op.shift(1, max_l))
        need(all(abs(x).bit_length() <= 288 for x in row), "scaled A element bound")
        matrix.append(row)
    decoded_u, max_u = [], 0
    for index, (word64, word32) in enumerate(zip(struct.unpack("<19Q", incoming_raw), words)):
        need(word64 == f32_lift_word(word32), "original D F32 lift identity at %d" % index)
        op.c["original_F32_lift_word_checks"] = op.c.get("original_F32_lift_word_checks", 0) + 1
        n, d = dyadic64(word64, op)
        need(d <= 149 and op.shift(abs(n), 6) < op.shift(1, d), "original |D incoming| < 1/64")
        decoded_u.append((n, d)); max_u = max(max_u, d)
    vector = [op.shift(n, max_u - d) for n, d in decoded_u]
    need(all(abs(x).bit_length() <= 143 for x in vector), "common D numerator bound")
    return matrix, vector, max_l, max_u

def rank_bareiss(original, op, sink):
    op.at("rank_bareiss")
    m, ids = [row[:] for row in original], list(range(ROWS))
    chosen, columns, history, previous, rank = [], [], [], 1, 0
    for column in range(COLS):
        op.check()
        candidates = []
        for i in range(rank, ROWS):
            op.c["rank_pivot_element_checks"] = op.c.get("rank_pivot_element_checks", 0) + 1
            if m[i][column] != 0:
                candidates.append(i)
        if not candidates:
            continue
        pick = min(candidates, key=lambda i: ids[i])
        m[rank], m[pick] = m[pick], m[rank]
        ids[rank], ids[pick] = ids[pick], ids[rank]
        pivot = m[rank][column]
        chosen.append(ids[rank]); columns.append(column)
        before = op.c.get("rank_element_updates", 0)
        for i in range(rank + 1, ROWS):
            aik = m[i][column]
            for j in range(column + 1, COLS):
                m[i][j] = op.div(op.sub(op.mul(pivot, m[i][j]), op.mul(aik, m[rank][j])), previous)
                op.c["rank_element_updates"] = op.c.get("rank_element_updates", 0) + 1
            m[i][column] = 0
        history.append({"step": rank, "column": column, "original_row": ids[rank],
                        "pivot": integer_record(pivot), "previous_divisor": integer_record(previous),
                        "element_updates": op.c.get("rank_element_updates", 0) - before})
        previous, rank = pivot, rank + 1
        sink("RANK_PROGRESS", {"completed_pivots": rank, "last": history[-1], "counts": dict(op.c)})
    need(1 <= rank <= COLS, "bias column gives nonzero exact rank")
    need(op.c.get("rank_pivot_element_checks", 0) <= 608 and op.c.get("rank_element_updates", 0) <= 4332,
         "rank operation bound")
    result = {"rank": rank, "selected_original_rows": chosen, "pivot_columns": columns,
              "final_row_order": ids, "pivots": history, "echelon": packed_matrix(m)}
    sink("EXACT_RANK", result)
    return rank, [original[i][:] for i in chosen], result

def dot(x, y, op):
    need(len(x) == len(y), "exact dot shape")
    value = 0
    for a, b in zip(x, y):
        value = op.add(value, op.mul(a, b))
    return value

def project_once(h_raw, incoming_raw, words, counts, checkpoint, sink):
    """One fixed problem and at most one exact projected parameter point."""
    op = Arithmetic(counts, checkpoint)
    counts["exact_rowspace_call_intents"] = counts.get("exact_rowspace_call_intents", 0) + 1
    try:
        A, W, L, U = integer_inputs(h_raw, incoming_raw, words, op)
        sink("INTEGER_INPUTS", {"A": packed_matrix(A), "W": [integer_record(x) for x in W],
                                "H_denominator_power": L, "D_denominator_power": U,
                                "shape": [ROWS, COLS], "mathematical_inputs_exclude_labels": True})
        rank, B, rank_report = rank_bareiss(A, op, sink)
        common = {"rank": rank, "selected_original_rows": rank_report["selected_original_rows"],
                  "H_denominator_power": L, "D_denominator_power": U,
                  "original_D_incoming_words": ["%08x" % w for w in words]}
        if rank == COLS:
            counts["exact_rowspace_call_returns"] = counts.get("exact_rowspace_call_returns", 0) + 1
            return {**common, "status": "FULL_COLUMN_RANK_REPRESENTATIVE_IS_D", "projection": None,
                    "arithmetic": op.report()}
        op.at("gram_and_rhs")
        G = [[0] * rank for _ in range(rank)]
        for i in range(rank):
            op.check()
            for j in range(i, rank):
                G[i][j] = G[j][i] = dot(B[i], B[j], op)
        b = [dot(row, W, op) for row in B]
        sink("GRAM_SYSTEM", {"basis": packed_matrix(B), "G": packed_matrix(G),
                              "b": [integer_record(x) for x in b]})
        op.at("gram_fraction_free_jordan")
        m, previous = [G[i][:] + [b[i]] for i in range(rank)], 1
        history = []
        for k in range(rank):
            op.check()
            pivot = m[k][k]
            need(pivot > 0, "positive leading Gram minor")
            pivot_row, pivot_column = m[k][:], [m[i][k] for i in range(rank)]
            for i in range(rank):
                if i == k:
                    continue
                for j in range(rank + 1):
                    if j == k:
                        continue
                    m[i][j] = op.div(op.sub(op.mul(pivot, m[i][j]),
                                           op.mul(pivot_column[i], pivot_row[j])), previous)
                    counts["jordan_element_updates"] = counts.get("jordan_element_updates", 0) + 1
                m[i][k] = 0
            history.append({"step": k, "pivot": integer_record(pivot),
                            "previous_divisor": integer_record(previous)})
            previous = pivot
            sink("JORDAN_PROGRESS", {"completed_pivots": k + 1, "last": history[-1], "counts": dict(counts)})
        need(counts.get("jordan_element_updates", 0) <= 6498, "Jordan update bound")
        determinant = m[0][0]
        need(determinant > 0 and all(m[i][i] == determinant for i in range(rank)) and
             all(m[i][j] == 0 for i in range(rank) for j in range(rank) if i != j),
             "fraction-free final determinant diagonal")
        n = [m[i][-1] for i in range(rank)]
        sink("EXACT_GRAM_SOLUTION", {"determinant": integer_record(determinant),
                                     "adjugate_rhs": [integer_record(x) for x in n], "pivots": history})
        op.at("exact_projection")
        V = [dot([B[i][j] for i in range(rank)], n, op) for j in range(COLS)]
        counts["exact_projected_parameter_hypotheses"] = 1
        denominator = op.shift(determinant, U)
        detW = [op.mul(determinant, x) for x in W]
        residual = [op.sub(v, w) for v, w in zip(V, detW)]
        op.at("complete_exact_checks")
        for i in range(rank):
            need(dot(G[i], n, op) == op.mul(determinant, b[i]), "complete G*n = det*b")
            counts["gram_exact_equations_checked"] = counts.get("gram_exact_equations_checked", 0) + 1
        for row in A:
            op.check()
            need(dot(row, residual, op) == 0, "complete32 exact same-preactivation constraint")
            counts["full_training_exact_equations_checked"] = counts.get("full_training_exact_equations_checked", 0) + 1
        norms = [dot(x, x, op) for x in (detW, V, residual)]
        need(norms[0] == op.add(norms[1], norms[2]), "exact orthogonal norm decomposition")
        need(all(abs(x) < op.shift(denominator, 2) for x in V), "real projected coordinates in original +/-4 box")
        need(counts.get("integer_exact_divmods", 0) <= 10830, "fraction-free exact division budget")
        same = all(x == 0 for x in residual)
        proof = {"numerators": [integer_record(x) for x in V], "denominator": integer_record(denominator),
                 "det_times_D_numerators": [integer_record(x) for x in detW],
                 "kernel_difference_numerators": [integer_record(x) for x in residual],
                 "common_norm_denominator": integer_record(op.mul(denominator, denominator)),
                 "D_squared_norm_numerator": integer_record(norms[0]),
                 "projected_squared_norm_numerator": integer_record(norms[1]),
                 "removed_squared_norm_numerator": integer_record(norms[2]),
                 "full32_equalities": True, "orthogonal_norm_identity": True, "real_box_passed": True,
                 "original_negative_LP_reserve_not_repaired_or_recomputed": True}
        sink("EXACT_PROJECTED_POINT", proof)
        counts["exact_rowspace_call_returns"] = counts.get("exact_rowspace_call_returns", 0) + 1
        return {**common, "status": "ALREADY_MINIMUM_L2_REPRESENTATIVE_IS_D" if same else "EXACT_DISTINCT_MINIMUM_L2_POINT",
                "projection": None if same else (V, denominator), "proof": proof, "arithmetic": op.report()}
    finally:
        counts["integer_phase_cpu_elapsed"] = time.process_time() - op.started_cpu
        counts["maximum_integer_bits_seen"] = op.max_bits
