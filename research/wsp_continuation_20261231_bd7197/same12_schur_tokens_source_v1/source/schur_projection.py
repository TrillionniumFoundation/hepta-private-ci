"""One exact identity-QP working-face LDL cache, not a target/dual cache.
Only the BP projection branch opts in. A changed working set discards the factor.
No function is called at import. This is in-process provenance, not authorization.
"""
from collections import namedtuple
from .rational import Q, N, INPUT_BITS, need, digest, wire
from . import schur_factor_check as V

MAX_DIRECTIONS = 128 * 64
MAX_ALL_LINEAR_CALLS = 129 * 64
ROW_COUNT = 379
Factor = namedtuple("Factor", "working selected gram lower diagonal raw generation")

def numeric_domain(rows, a):
    need(type(rows) is tuple and len(rows) == ROW_COUNT, "SCHUR_ALL379_ROWS")
    result = []
    for row in rows:
        a.due()
        need(type(row) is dict
             and set(row) == {"name", "constant", "coefficients", "origin"},
             "SCHUR_ROW_SCHEMA")
        need(type(row["name"]) is str and type(row["coefficients"]) is tuple
             and len(row["coefficients"]) == N, "SCHUR_ROW_WIDTH")
        a.check(row["constant"], INPUT_BITS)
        for value in row["coefficients"]:
            a.check(value, INPUT_BITS)
        result.append((row["name"], row["constant"], row["coefficients"]))
    return tuple(result)

def factor_payload(domain_sha256, working, selected, gram, lower, diagonal):
    return {"domain_sha256": domain_sha256, "working": working, "selected_rows": selected,
            "gram": gram, "unit_lower": lower, "positive_diagonal": diagonal}

def build_ldl(selected, a):
    """No pivoting is needed for the positive definite Gram of independent rows."""
    k = len(selected)
    gram = [[Q() for _ in range(k)] for _ in range(k)]
    for i in range(k):
        for j in range(i+1):
            value = a.dot(selected[i], selected[j])
            gram[i][j] = gram[j][i] = value
    lower = [[Q(int(i == j)) for j in range(k)] for i in range(k)]
    diagonal = [Q() for _ in range(k)]
    for j in range(k):
        a.due()
        subtotal = Q()
        for h in range(j):
            subtotal = a.add(subtotal, a.mul(a.mul(lower[j][h], diagonal[h]),
                                           lower[j][h]))
        diagonal[j] = a.sub(gram[j][j], subtotal)
        need(diagonal[j] > 0, "SCHUR_GRAM_NOT_POSITIVE_DEFINITE")
        for i in range(j+1, k):
            subtotal = Q()
            for h in range(j):
                subtotal = a.add(subtotal, a.mul(a.mul(lower[i][h], diagonal[h]),
                                               lower[j][h]))
            lower[i][j] = a.div(a.sub(gram[i][j], subtotal), diagonal[j])
    return tuple(map(tuple, gram)), tuple(map(tuple, lower)), tuple(diagonal)

class IdentityFactorCache:
    def __init__(self, rows, a, emit):
        need(all(type(v) is int and v == 0 for k, v in a.counts.items()
                 if k.startswith("schur_")), "SCHUR_FRESH_COUNTERS")
        a.mark("schur_projection_paths_started", cap=1)
        self.arithmetic = a
        self.domain = numeric_domain(rows, a)
        self.domain_sha256 = digest(self.domain)
        self.factor = None
        self.generation = 0
        emit("SCHUR_PATH_INTENT", {"domain_sha256": self.domain_sha256,
             "row_count": ROW_COUNT, "dimension": N, "factor_cache_slots": 1,
             "full_independent_KKT_after_each_projection": True,
             "previous_target_or_gradient_or_rhs_or_dual_reused": False})

    def direction(self, matrix, gradient, rows, working, a, emit, label):
        a.mark("linear_system_calls_attempted", cap=MAX_ALL_LINEAR_CALLS)
        a.mark("schur_direction_calls_attempted", cap=MAX_DIRECTIONS)
        need(a is self.arithmetic, "SCHUR_SAME_ARITHMETIC_OWNER")
        need(type(label) is str and label.startswith("BP_PROJECTION_"),
             "SCHUR_ONLY_BP_PROJECTION_LABEL")
        need(type(matrix) is tuple and len(matrix) == N
             and all(type(row) is tuple and len(row) == N for row in matrix),
             "SCHUR_MATRIX_SHAPE")
        for i in range(N):
            for j in range(N):
                a.check(matrix[i][j])
                need(matrix[i][j] == Q(int(i == j)), "SCHUR_EXACT_IDENTITY_ONLY")
                a.mark("schur_identity_entries_checked", cap=MAX_DIRECTIONS*N*N)
        need(numeric_domain(rows, a) == self.domain, "SCHUR_FROZEN_NUMERIC_DOMAIN")
        a.mark("schur_domain_rows_compared", ROW_COUNT, cap=MAX_DIRECTIONS*ROW_COUNT)
        need(type(working) is tuple and len(working) <= N
             and all(type(i) is int and 0 <= i < ROW_COUNT for i in working)
             and tuple(sorted(working)) == working and len(set(working)) == len(working),
             "SCHUR_SORTED_UNIQUE_WORKING_ROWS")
        need(type(gradient) is tuple and len(gradient) == N, "SCHUR_GRADIENT_SHAPE")
        for value in gradient:
            a.check(value)
        selected = tuple(rows[i]["coefficients"] for i in working)
        emit("SCHUR_DIRECTION_INTENT", {"label": label, "working": working,
             "attempt": a.counts["schur_direction_calls_attempted"],
             "current_gradient": gradient})
        reused = self.factor is not None and self.factor.working == working
        if not reused:
            self.factor = None
            a.mark("schur_factor_builds_attempted", cap=MAX_DIRECTIONS)
            gram, lower, diagonal = build_ldl(selected, a)
            need(V.verify_factor(selected, gram, lower, diagonal, a) is True,
                 "SCHUR_INDEPENDENT_FACTOR_CHECK")
            payload = factor_payload(self.domain_sha256, working, selected, gram,
                                     lower, diagonal)
            raw = wire(payload)
            self.generation += 1
            factor = Factor(working, selected, gram, lower, diagonal, raw, self.generation)
            # Successful emit fsyncs the full logical factor before any reuse.
            emit("SCHUR_FACTOR_RETURN", {"generation": factor.generation, "factor": payload,
                 "factor_sha256": digest(payload), "factor_bytes": len(raw),
                 "all_gram_and_LDL_entries_independently_checked": True})
            self.factor = factor
            a.mark("schur_factor_builds_completed")
        factor = self.factor
        need(type(factor) is Factor and factor.selected == selected
             and factor.working == working, "SCHUR_SAME_CACHED_WORKING_ROWS")
        payload = factor_payload(self.domain_sha256, working, selected, factor.gram,
                                 factor.lower, factor.diagonal)
        need(wire(payload) == factor.raw, "SCHUR_CACHED_FACTOR_EXACT_BYTES")
        a.mark("schur_factor_byte_identity_checks", cap=MAX_DIRECTIONS)
        if reused:
            a.mark("schur_factor_reuses_completed", cap=MAX_DIRECTIONS)
        k = len(working)
        # Everything below depends on this invocation's gradient; none is cached.
        rhs = tuple(a.dot(row, gradient) for row in selected)
        forward = [Q() for _ in range(k)]
        for i in range(k):
            subtotal = a.total(a.mul(factor.lower[i][j], forward[j]) for j in range(i))
            forward[i] = a.sub(rhs[i], subtotal)
        scaled = tuple(a.div(forward[i], factor.diagonal[i]) for i in range(k))
        multipliers = [Q() for _ in range(k)]
        for i in range(k-1, -1, -1):
            subtotal = a.total(a.mul(factor.lower[j][i], multipliers[j])
                               for j in range(i+1, k))
            multipliers[i] = a.sub(scaled[i], subtotal)
        multipliers = tuple(multipliers)
        direction = tuple(a.sub(
            a.total(a.mul(selected[h][j], multipliers[h]) for h in range(k)),
            gradient[j]) for j in range(N))
        need(V.verify_direction(selected, gradient, direction, multipliers, a) is True,
             "SCHUR_INDEPENDENT_DIRECTION_CHECK")
        emit("SCHUR_DIRECTION_RETURN", {"label": label, "working": working,
             "generation": factor.generation, "factor_sha256": digest(payload),
             "same_factor_bytes_verified": True, "factor_reused": reused,
             "current_rhs": rhs, "current_multipliers": multipliers,
             "current_direction": direction,
             "exact_tangency_and_stationarity_checked": True})
        a.mark("schur_direction_calls_completed")
        a.mark("linear_system_calls_completed")
        return direction, multipliers
