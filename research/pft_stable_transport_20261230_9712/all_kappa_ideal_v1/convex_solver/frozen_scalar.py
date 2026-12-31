"""Exact-rational value bounds for a fixed piecewise rank-2 family; no model I/O."""
from fractions import Fraction

ZERO, ONE, TWO = Fraction(0), Fraction(1), Fraction(2)
MAX_COLUMNS, MAX_LINES, MAX_BREAKPOINTS, MAX_BITS = 768, 43, 4096, 8192
BISECTIONS = 64


def _new_counts():
    keys = ("fraction_checks_attempted", "fraction_values_checked",
            "maximum_fraction_bits", "maximum_fraction_bits_observed",
            "fraction_arithmetic_calls", "fraction_arithmetic_completed",
            "principal_minors_checked", "input_columns", "input_explicit_lines",
            "hull_intersections_attempted", "hull_intersections", "hull_pops",
            "hull_lines_retained", "distinct_breakpoints", "breakpoint_events",
            "event_updates_attempted", "event_updates", "segments", "segments_completed",
            "degenerate_segments", "boundary_minima", "interior_segments",
            "exact_stationary_points", "bisection_iterations_attempted",
            "bisection_iterations", "objective_evaluations", "objective_evaluations_completed",
            "derivative_evaluations", "derivative_evaluations_completed")
    return dict.fromkeys(keys, 0)


def _tracked_call(api, trace, callback):
    if trace is not None and (type(trace) is not dict or trace):
        raise ValueError("trace must be None or an empty ordinary dict")
    target = {} if trace is None else trace
    counts = _new_counts()
    target.update(api=api, status="running", completed=False, error_type=None,
                  error=None, work=counts)
    try:
        result = callback(counts)
        target["completed"] = True
        return result
    except BaseException as exc:
        target["error_type"], target["error"] = type(exc).__name__, str(exc)
        raise
    finally:
        target["status"] = "completed" if target["completed"] else "failed"


class LimitError(ValueError):
    """A fixed resource/representation cap was exceeded; no automatic expansion."""


def _seq(value, name, size=None, limit=None):
    if not isinstance(value, (list, tuple)):
        raise ValueError(name + " must be a list or tuple")
    if size is not None and len(value) != size:
        raise ValueError(name + " has the wrong length")
    if limit is not None and len(value) > limit:
        raise LimitError(name + " exceeds its fixed count cap")
    return value


class _Arithmetic:
    def __init__(self, counts):
        self.counts = counts

    def check(self, x):
        self.counts["fraction_checks_attempted"] += 1
        if type(x) is not Fraction:
            raise ValueError("all numerical inputs must be exact Fraction objects")
        bits = max(abs(x.numerator).bit_length(), x.denominator.bit_length())
        self.counts["maximum_fraction_bits_observed"] = max(
            self.counts["maximum_fraction_bits_observed"], bits)
        if bits > MAX_BITS:
            raise LimitError("Fraction numerator/denominator exceeds 8192 bits")
        self.counts["fraction_values_checked"] += 1
        self.counts["maximum_fraction_bits"] = max(
            self.counts["maximum_fraction_bits"], bits)
        return x

    def result(self, x):
        out = self.check(x)
        self.counts["fraction_arithmetic_completed"] += 1
        return out

    def add(self, x, y):
        self.counts["fraction_arithmetic_calls"] += 1
        return self.result(x + y)

    def sub(self, x, y):
        self.counts["fraction_arithmetic_calls"] += 1
        return self.result(x - y)

    def mul(self, x, y):
        self.counts["fraction_arithmetic_calls"] += 1
        return self.result(x * y)

    def div(self, x, y):
        self.counts["fraction_arithmetic_calls"] += 1
        if y == ZERO:
            raise ValueError("exact division by zero")
        return self.result(x / y)

    def total(self, terms):
        out = ZERO
        for term in terms:
            out = self.add(out, term)
        return out


class _Problem:
    def __init__(self, gram, w, columns, c, counts):
        self.counts = counts
        a = self.arith = _Arithmetic(self.counts)
        self.g = tuple(tuple(a.check(x) for x in _seq(row, "Gram row", 3))
                       for row in _seq(gram, "Gram", 3))
        g = self.g
        if any(g[i][j] != g[j][i] for i in range(3) for j in range(3)):
            raise ValueError("Gram must be exactly symmetric")
        minors = [g[i][i] for i in range(3)]
        self.counts["principal_minors_checked"] = 3
        for i, j in ((0, 1), (0, 2), (1, 2)):
            minors.append(a.sub(a.mul(g[i][i], g[j][j]), a.mul(g[i][j], g[i][j])))
            self.counts["principal_minors_checked"] += 1
        det = a.add(a.sub(
            a.mul(g[0][0], minors[5]),
            a.mul(g[0][1], a.sub(a.mul(g[0][1], g[2][2]),
                                 a.mul(g[1][2], g[0][2])))),
            a.mul(g[0][2], a.sub(a.mul(g[0][1], g[1][2]),
                                 a.mul(g[1][1], g[0][2]))))
        minors.append(det)
        self.counts["principal_minors_checked"] = 7
        if any(x < ZERO for x in minors):
            raise ValueError("Gram is not positive semidefinite")
        self.w = tuple(a.check(x) for x in _seq(w, "w", limit=MAX_COLUMNS))
        self.counts["input_columns"] = len(self.w)
        if not self.w:
            raise ValueError("at least one column is required because c > 0")
        self.c = a.total(a.mul(x, x) for x in self.w)
        if self.c <= ZERO:
            raise ValueError("sum(w_j**2) must be positive")
        if c is not None and a.check(c) != self.c:
            raise ValueError("c must equal exact sum(w_j**2)")
        parsed = []
        for lines in _seq(columns, "columns", len(self.w)):
            column = []
            for line in _seq(lines, "explicit lines", limit=MAX_LINES):
                column.append(tuple(a.check(x) for x in _seq(line, "affine line", 2)))
                self.counts["input_explicit_lines"] += 1
            parsed.append(tuple(column))
        self.columns = tuple(parsed)

    def head(self, u):
        a = self.arith
        t = a.sub(a.div(ONE, u), ONE)
        return a.mul(self.c, a.mul(t, t))

    def direct_value(self, u):
        a, g = self.arith, self.g
        self.counts["objective_evaluations"] += 1
        k = [max([ZERO] + [a.add(x, a.mul(y, u)) for x, y in lines])
             for lines in self.columns]
        wk = a.total(a.mul(w, x) for w, x in zip(self.w, k))
        kk = a.total(a.mul(x, x) for x in k)
        q = a.total((g[0][0], a.mul(a.mul(TWO, u), g[0][1]),
                     a.mul(a.mul(u, u), g[1][1])))
        cross = a.add(g[0][2], a.mul(u, g[1][2]))
        out = a.total((a.mul(self.c, q), a.mul(a.mul(TWO, cross), wk),
                       a.mul(g[2][2], kk), self.head(u)))
        if out < ZERO:
            raise ValueError("negative norm square violates the PSD invariant")
        self.counts["objective_evaluations_completed"] += 1
        return out

    def hull(self, lines):
        a, best = self.arith, {ZERO: ZERO}
        for intercept, slope in lines:
            if slope not in best or intercept > best[slope]:
                best[slope] = intercept
        hull, starts = [], []
        for slope, intercept in sorted(best.items()):
            start = None
            while hull:
                self.counts["hull_intersections_attempted"] += 1
                start = a.div(a.sub(hull[-1][0], intercept),
                              a.sub(slope, hull[-1][1]))
                self.counts["hull_intersections"] += 1
                if len(hull) == 1 or start > starts[-1]:
                    break
                hull.pop()
                starts.pop()
                self.counts["hull_pops"] += 1
            if not hull:
                start = None
            hull.append((intercept, slope))
            starts.append(start)
        self.counts["hull_lines_retained"] += len(hull)
        return hull, starts

    def pieces(self, umin):
        active, events = [], {}
        for j, lines in enumerate(self.columns):
            hull, starts = self.hull(lines)
            index = 0
            for k, start in enumerate(starts[1:], 1):
                if start <= umin:
                    index = k
                elif start < ONE:
                    events.setdefault(start, []).append((j, hull[k - 1], hull[k]))
                    self.counts["breakpoint_events"] += 1
                    self.counts["distinct_breakpoints"] = len(events)
                    if len(events) > MAX_BREAKPOINTS:
                        raise LimitError("more than 4096 distinct interior breakpoints")
            active.append(hull[index])
        self.counts["distinct_breakpoints"] = len(events)
        return active, events

    def terms(self, w, line):
        a, (x, y) = self.arith, line
        return (a.mul(x, x), a.mul(x, y), a.mul(y, y),
                a.mul(w, x), a.mul(w, y))

    def coefficients(self, sums):
        a, g, c = self.arith, self.g, self.c
        saa, sab, sbb, swa, swb = sums
        A = a.total((a.mul(c, g[1][1]), a.mul(a.mul(TWO, g[1][2]), swb),
                     a.mul(g[2][2], sbb)))
        B = a.total((a.mul(a.mul(TWO, c), g[0][1]),
                     a.mul(a.mul(TWO, g[0][2]), swb),
                     a.mul(a.mul(TWO, g[1][2]), swa),
                     a.mul(a.mul(TWO, g[2][2]), sab)))
        C = a.total((a.mul(c, g[0][0]), a.mul(a.mul(TWO, g[0][2]), swa),
                     a.mul(g[2][2], saa)))
        if A < ZERO or C < ZERO:
            raise ValueError("negative piece norm square violates the PSD invariant")
        return A, B, C

    def value(self, abc, u):
        a, (A, B, C) = self.arith, abc
        self.counts["objective_evaluations"] += 1
        out = a.total((a.mul(A, a.mul(u, u)), a.mul(B, u), C, self.head(u)))
        if out < ZERO:
            raise ValueError("negative objective violates the PSD invariant")
        self.counts["objective_evaluations_completed"] += 1
        return out

    def derivative(self, abc, u):
        a, (A, B, _) = self.arith, abc
        self.counts["derivative_evaluations"] += 1
        tail = a.div(a.mul(a.mul(TWO, self.c), a.sub(u, ONE)),
                     a.mul(a.mul(u, u), u))
        out = a.total((a.mul(a.mul(TWO, A), u), B, tail))
        self.counts["derivative_evaluations_completed"] += 1
        return out

    def segment(self, abc, left, right):
        a, counts = self.arith, self.counts
        counts["segments"] += 1
        fl = self.value(abc, left)
        if left == right:
            counts["degenerate_segments"] += 1
            return fl, fl, left, (left, left)
        fr = self.value(abc, right)
        dl, dr = self.derivative(abc, left), self.derivative(abc, right)
        if dl >= ZERO:
            counts["boundary_minima"] += 1
            return fl, fl, left, (left, left)
        if dr <= ZERO:
            counts["boundary_minima"] += 1
            return fr, fr, right, (right, right)
        counts["interior_segments"] += 1
        lo, hi = left, right
        for _ in range(BISECTIONS):
            counts["bisection_iterations_attempted"] += 1
            mid = a.div(a.add(lo, hi), TWO)
            dm = self.derivative(abc, mid)
            counts["bisection_iterations"] += 1
            if dm == ZERO:
                counts["exact_stationary_points"] += 1
                fm = self.value(abc, mid)
                return fm, fm, mid, (mid, mid)
            if dm < ZERO:
                lo, dl = mid, dm
            else:
                hi, dr = mid, dm
        mid = a.div(a.add(lo, hi), TWO)
        fm = self.value(abc, mid)
        radius = a.div(a.sub(hi, lo), TWO)
        slope_bound = max(a.sub(ZERO, dl), dr)
        lower = max(ZERO, a.sub(fm, a.mul(slope_bound, radius)))
        upper, candidate = min((fl, left), (fr, right), (fm, mid))
        if lower > upper:
            raise ValueError("piece value-bound invariant failed")
        return lower, upper, candidate, (lo, hi)


def _evaluate(gram, w, columns, u, c, counts):
    p = _Problem(gram, w, columns, c, counts)
    u = p.arith.check(u)
    if not ZERO < u <= ONE:
        raise ValueError("evaluation requires 0 < u <= 1")
    return p.direct_value(u)


def _truncate_domain(gram, w, columns, c, counts):
    p = _Problem(gram, w, columns, c, counts)
    a, f1 = p.arith, p.direct_value(ONE)
    q = a.div(f1, p.c)
    n = 1 + (-(-q.numerator // q.denominator))
    nf = a.check(Fraction(n))
    umin = a.div(ONE, a.add(ONE, nf))
    outside = a.mul(p.c, a.mul(nf, nf))
    if outside <= f1:
        raise ValueError("domain truncation invariant failed")
    return {"u_min": umin, "u_max": ONE, "f_at_1": f1, "n": n,
            "c": p.c, "outside_head_lower_at_u_min": outside,
            "full_positive_domain_covered": True, "work": dict(p.counts)}


def _solve(gram, w, columns, umin, c, counts):
    p = _Problem(gram, w, columns, c, counts)
    a = p.arith
    umin = a.check(umin)
    if not ZERO < umin <= ONE:
        raise ValueError("the explicit domain must satisfy 0 < umin <= 1")
    f1, outside = p.direct_value(ONE), p.head(umin)
    active, events = p.pieces(umin)
    sums = [ZERO] * 5
    for wj, line in zip(p.w, active):
        sums = [a.add(x, y) for x, y in zip(sums, p.terms(wj, line))]
    left, global_lower, selected = umin, None, None
    for index, right in enumerate(sorted(events) + [ONE]):
        abc = p.coefficients(sums)
        low, upper, u, bracket = p.segment(abc, left, right)
        p.counts["segments_completed"] += 1
        global_lower = low if global_lower is None else min(global_lower, low)
        if selected is None or (upper, u) < (selected["value"], selected["u"]):
            selected = {"value": upper, "u": u, "piece_index": index,
                        "piece_interval": (left, right), "root_bracket": bracket,
                        "coefficients_ABC": abc}
        for j, old, new in events.get(right, ()):
            p.counts["event_updates_attempted"] += 1
            old_terms, new_terms = p.terms(p.w[j], old), p.terms(p.w[j], new)
            sums = [a.add(x, a.sub(n, o))
                    for x, o, n in zip(sums, old_terms, new_terms)]
            p.counts["event_updates"] += 1
        left = right
    gap = a.sub(selected["value"], global_lower)
    return {"status": "rational_candidate_with_global_value_bounds",
            "global_lower": global_lower, "global_upper": selected["value"],
            "gap": gap, "u": selected["u"], "selected_piece": selected,
            "domain": {"u_min": umin, "u_max": ONE,
                       "full_positive_domain_covered": outside >= f1,
                       "outside_head_lower_at_u_min": outside},
            "f_at_1": f1, "c": p.c, "work": dict(p.counts),
            "caps": {"columns": MAX_COLUMNS, "explicit_lines_per_column": MAX_LINES,
                     "interior_breakpoints": MAX_BREAKPOINTS, "fraction_bits": MAX_BITS,
                     "bisections_per_interior_segment": BISECTIONS}}


def evaluate(gram, w, columns, u, *, c=None, trace=None):
    """Evaluate exact F(u) from raw maxima, retaining optional failure work."""
    return _tracked_call("evaluate", trace,
                         lambda counts: _evaluate(gram, w, columns, u, c, counts))


def truncate_domain(gram, w, columns, *, c=None, trace=None):
    """Prove a finite lower endpoint covering every minimizer on (0, 1]."""
    return _tracked_call("truncate_domain", trace,
                         lambda counts: _truncate_domain(gram, w, columns, c, counts))


def solve(gram, w, columns, umin, *, c=None, trace=None):
    """Return a rational candidate and global value bounds on [umin, 1]."""
    return _tracked_call("solve", trace,
                         lambda counts: _solve(gram, w, columns, umin, c, counts))
