"""Source-only exact T4/C593 separation posteriors; no solver/model imports."""
from fractions import Fraction as F
import struct

ROWS, DIM = 597, 86
TARGETS = (330, 333, 336, 339)


def need(ok, message):
    if not ok:
        raise ValueError(message)


class Budget:
    def __init__(self, deadline_check):
        self.deadline_check = deadline_check
        self.operations = self.events = 0
        self.counts = {}
        self.max_num_bits = self.max_den_bits = 0

    def tick(self, name, amount=1):
        before = self.events
        self.events += amount
        self.counts[name] = self.counts.get(name, 0) + amount
        if before // 128 != self.events // 128:
            self.deadline_check()

    def bounded(self, x):
        need(type(x) is F, "normalized exact Fraction")
        n, d = abs(x.numerator).bit_length(), x.denominator.bit_length()
        self.max_num_bits = max(self.max_num_bits, n)
        self.max_den_bits = max(self.max_den_bits, d)
        need(n <= 8192 and d <= 8192, "8192-bit normalized rational cap")
        return x

    def op(self, name, a, b):
        self.operations += 1
        need(self.operations <= 2000000, "two-million exact arithmetic cap")
        self.tick(name)
        if name == "add":
            x = a + b
        elif name == "sub":
            x = a - b
        elif name == "mul":
            x = a * b
        elif name == "div":
            need(b != 0, "nonzero exact denominator")
            x = a / b
        else:
            raise ValueError("undeclared exact arithmetic")
        return self.bounded(x)

    def snapshot(self):
        return {"operations": self.operations, "counts": dict(self.counts),
                "max_numerator_bits": self.max_num_bits, "max_denominator_bits": self.max_den_bits,
                "operation_cap": 2000000, "bit_cap": 8192,
                "ledger_is_not_bit_complexity_or_all_interpreter_work": True}


def decode_f64(word, budget):
    need(type(word) is int and 0 <= word < 1 << 64, "literal u64")
    e, f = (word >> 52) & 2047, word & ((1 << 52) - 1)
    need(e != 2047, "finite binary64 word")
    m, p = (f, -1074) if e == 0 else ((1 << 52) | f, e - 1075)
    sign = -1 if word >> 63 else 1
    value = F(sign * (m << p)) if p >= 0 else F(sign * m, 1 << -p)
    budget.tick("f64_words_decoded")
    return budget.bounded(value)


def decode_signed_rows(raw, budget):
    need(type(raw) is bytes and len(raw) == ROWS * DIM * 8, "complete597x86 saved XBAR")
    words = struct.unpack("<51342Q", raw)
    rows = []
    for i in range(ROWS):
        block = words[i * DIM:(i + 1) * DIM]
        need(block[-1] == 0x3FF0000000000000, "literal +1 augmented coordinate")
        row = tuple(decode_f64(w, budget) for w in block)
        if i not in TARGETS:
            row = tuple(-x for x in row)
            budget.tick("protected_coefficient_sign_changes", DIM)
        rows.append(row)
    return tuple(rows)


def dot(a, b, budget):
    need(len(a) == len(b), "exact dot dimensions")
    value = F(0)
    for x, y in zip(a, b):
        value = budget.op("add", value, budget.op("mul", x, y))
    return value


def text(x):
    return str(x.numerator) + "/" + str(x.denominator)


def primal_posterior(rows, x87_raw, budget, row_sink):
    need(len(rows) == ROWS and all(len(r) == DIM for r in rows), "full signed input axis")
    need(type(x87_raw) is bytes and len(x87_raw) == 696, "unique LP x87 full raw vector")
    words = struct.unpack("<87Q", x87_raw)
    u = tuple(decode_f64(w, budget) for w in words[:DIM])
    r = decode_f64(words[-1], budget)
    margins = []
    for i, row in enumerate(rows):
        margins.append(dot(row, u, budget))
        budget.tick("primal_margin_rows_completed")
        row_sink("raw", i, text(margins[-1]))
    minimum = min(margins)
    bad = [i for i, x in enumerate(margins) if x <= 0]
    budget.tick("margin_order_comparisons", ROWS - 1)
    budget.tick("strict_margin_sign_comparisons", ROWS)
    report = {"status": "EXACT_PRIMAL_NOT_STRICT", "proved": False,
              "original_x87_u64_words": [format(w, "016x") for w in words],
              "phase_I_r_observed_only": text(r),
              "coefficients86": [text(x) for x in u],
              "all597_signed_margins": [text(x) for x in margins],
              "minimum_signed_margin": text(minimum), "nonpositive_rows": bad,
              "F32_norm_Actor_or_NDU_qualification": False}
    if minimum <= 0:
        return report
    normalized_u = tuple(budget.op("div", x, minimum) for x in u)
    normalized_margins = []
    for i, x in enumerate(margins):
        normalized_margins.append(budget.op("div", x, minimum))
        row_sink("normalized", i, text(normalized_margins[-1]))
    normalized_margins = tuple(normalized_margins)
    need(all(x >= 1 for x in normalized_margins), "exact unit-margin scaling")
    budget.tick("normalized_margin_checks", ROWS)
    report.update(status="REAL_AFFINE_SEPARATOR_PROVED", proved=True,
                  normalized86=[text(x) for x in normalized_u],
                  normalized597_margins=[text(x) for x in normalized_margins],
                  normalization_by_exact_linearity_not_another_solver=True)
    return report


def solve_one_support(matrix, budget, progress, pivot_sink):
    need(len(matrix) == 87, "86 adjoint rows and normalization")
    n = len(matrix[0]) - 1
    need(1 <= n <= 87 and all(len(r) == n + 1 for r in matrix), "fixed bounded support")
    work = [list(r) for r in matrix]
    pivot_row, pivots = 0, []
    for col in range(n):
        budget.deadline_check()
        pivot = None
        for row in range(pivot_row, 87):
            budget.tick("pivot_zero_checks")
            if work[row][col] != 0:
                pivot = row
                break
        if pivot is None:
            continue
        work[pivot_row], work[pivot] = work[pivot], work[pivot_row]
        budget.tick("pivot_row_swaps_including_identity")
        scale = work[pivot_row][col]
        for k in range(col, n + 1):
            work[pivot_row][k] = budget.op("div", work[pivot_row][k], scale)
        for row in range(87):
            if row == pivot_row:
                continue
            factor = work[row][col]
            budget.tick("elimination_zero_checks")
            if factor == 0:
                continue
            for k in range(col, n + 1):
                work[row][k] = budget.op("sub", work[row][k],
                                       budget.op("mul", factor, work[pivot_row][k]))
        pivots.append((pivot_row, col))
        progress.append({"completed_pivot": len(pivots), "row": pivot_row, "col": col,
                         "swapped_from_row": pivot, "exact_operations": budget.operations})
        pivot_sink(progress[-1])
        pivot_row += 1
        if pivot_row == 87:
            break
    inconsistent = [i for i, row in enumerate(work)
                    if all(x == 0 for x in row[:-1]) and row[-1] != 0]
    if inconsistent:
        return None, {"reason": "FIXED_SUPPORT_INCONSISTENT", "rows": inconsistent, "pivots": pivots}
    result = [F(0) for _ in range(n)]
    for row, col in pivots:
        result[col] = work[row][-1]
    return tuple(result), {"pivots": pivots, "free_variables_fixed_to_zero": n - len(pivots)}


def overlap_posterior(rows, marginals_raw, budget, progress, row_sink, pivot_sink):
    need(len(rows) == ROWS and all(len(r) == DIM for r in rows), "full signed input axis")
    need(type(marginals_raw) is bytes and len(marginals_raw) == ROWS * 8, "full597 marginals")
    words = struct.unpack("<597Q", marginals_raw)
    proposed = tuple(-decode_f64(w, budget) for w in words)
    support = tuple(i for i, x in enumerate(proposed) if x > 0)
    report = {"status": "UNKNOWN", "proved": False, "positive_support": list(support),
              "negative_suggested_rows": [i for i, x in enumerate(proposed) if x < 0],
              "zero_suggested_rows": [i for i, x in enumerate(proposed) if x == 0],
              "support_rule": "all strictly positive -marginals; zero tolerance; original row order",
              "support_searches_or_second_LP": 0, "exactification_attempts": 0}
    budget.tick("suggested_multiplier_sign_checks", 3 * ROWS)
    if not 1 <= len(support) <= 87:
        report["reason"] = "EMPTY_OR_TOO_LARGE_FIXED_NUMERICAL_SUPPORT"
        return report
    matrix = [tuple(rows[i][j] for i in support) + (F(0),) for j in range(DIM)]
    matrix.append(tuple(F(1) for _ in support) + (F(1),))
    report["exactification_attempts"] = 1
    solution, info = solve_one_support(matrix, budget, progress, pivot_sink)
    report["rref"] = info
    if solution is None:
        report["reason"] = info["reason"]
        return report
    weights = [F(0) for _ in range(ROWS)]
    for i, x in zip(support, solution):
        weights[i] = x
    negative = [i for i, x in enumerate(weights) if x < 0]
    total, target = F(0), F(0)
    for i, x in enumerate(weights):
        row_sink("weight", i, text(x))
        total = budget.op("add", total, x)
        if i in TARGETS:
            target = budget.op("add", target, x)
    residual = []
    for j in range(DIM):
        residual.append(dot(tuple(rows[i][j] for i in support), solution, budget))
        budget.tick("original_adjoint_coordinates_completed")
        row_sink("adjoint", j, text(residual[-1]))
    report.update(all597_weights=[text(x) for x in weights], negative_weight_rows=negative,
                  total_weight=text(total), target_weight=text(target),
                  protected_weight=text(budget.op("sub", total, target)),
                  all86_original_adjoint_residuals=[text(x) for x in residual])
    budget.tick("exact_multiplier_nonnegativity_checks", ROWS)
    budget.tick("exact_adjoint_zero_checks", DIM)
    if negative or total != 1 or any(x != 0 for x in residual):
        report["reason"] = "EXACT_NONNEGATIVITY_NORMALIZATION_OR_ADJOINT_FAILED"
        return report
    need(target == F(1, 2), "affine coordinate gives one-half mass on both groups")
    report.update(status="NO_STRICT_AFFINE_GATE_PROVED", proved=True,
                  reason="exact nonnegative normalized convex overlap",
                  excludes_only_this_fixed_single_affine_gate=True,
                  numerical_status_is_not_used_as_proof=True)
    return report

