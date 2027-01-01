"""SOURCE_ONLY strict dyadic primitives for saved-source residual certificates.

This evaluates mathematical enclosures, not Torch or a provider. A future
execution must count this as new interval-source arithmetic, never as a replay
of the old model's observed outputs. No H/risk or filesystem access.
"""
from fractions import Fraction as Q
import math


class EnclosureRefusal(ValueError):
    pass


def need(ok, message):
    if not ok:
        raise EnclosureRefusal(message)


class Grid:
    def __init__(self, journal, bits=160, operations=30000000):
        need(type(journal) is dict and not journal, "fresh retained interval journal")
        need(type(bits) is int and 128 <= bits <= 192, "interval bits in[128,192]")
        need(type(operations) is int and 1 <= operations <= 30000000, "interval operation budget")
        self.journal, self.bits, self.scale = journal, bits, 1 << bits
        self.limit, self.operations, self.maximum_bits = operations, 0, 0
        self.isqrts = self.isqrt_attempts = self.exp_points = self.phi_points = 0
        self.affine_rows_started = self.affine_rows_completed = 0
        self.affine_products_attempted = self.affine_products_completed = 0
        self.affine_coordinates_completed = 0
        journal.update(status="STARTED", primitives=[], bits=bits,
                       semantic_scope="new real-source interval arithmetic; no Torch/H/risk",
                       operations_limit=operations, primitive_limit=250000, affine_progress=None)

    def retain_primitive(self, row):
        need(len(self.journal["primitives"]) < 250000, "retained primitive count limit")
        self.journal["primitives"].append(row)

    def q(self, x):
        need(type(x) is Q, "exact Fraction interval value")
        self.operations += 1
        size = max(x.numerator.bit_length(), x.denominator.bit_length())
        self.maximum_bits = max(self.maximum_bits, size)
        need(self.operations <= self.limit, "interval operation budget exceeded")
        need(size <= 16384, "interval rational size exceeded")
        return x

    def point(self, x):
        self.q(x)
        return (x, x)

    def out(self, lo, hi):
        self.q(lo); self.q(hi)
        need(lo <= hi, "nonempty interval")
        a, b = lo * self.scale, hi * self.scale
        self.q(a); self.q(b)
        return (Q(a.numerator // a.denominator, self.scale),
                Q(-((-b.numerator) // b.denominator), self.scale))

    def plus(self, a, b):
        return self.out(a[0] + b[0], a[1] + b[1])

    def neg(self, a):
        return (-a[1], -a[0])

    def minus(self, a, b):
        return self.plus(a, self.neg(b))

    def times(self, a, b):
        values = [self.q(x*y) for x in a for y in b]
        return self.out(min(values), max(values))

    def scale_by(self, a, q):
        return self.times(a, self.point(q))

    def over(self, a, b):
        need(b[0] > 0 or b[1] < 0, "division interval excludes zero")
        reciprocal = self.out(Q(1)/b[1], Q(1)/b[0])
        return self.times(a, reciprocal)

    def clamp(self, a, lo, hi):
        need(type(lo) is Q and type(hi) is Q and lo <= hi, "clamp endpoints")
        return (min(hi, max(lo, a[0])), min(hi, max(lo, a[1])))

    def intersect(self, a, lo, hi):
        lower, upper = max(lo, a[0]), min(hi, a[1])
        need(lower <= upper, "known-domain intersection must be nonempty")
        return (lower, upper)

    def hull(self, rows):
        need(type(rows) is list and rows, "nonempty interval union")
        return (min(x[0] for x in rows), max(x[1] for x in rows))

    def _exp_minus_point(self, y):
        self.q(y)
        need(y >= 0, "negative-exp nonnegative magnitude")
        row = dict(kind="EXP_MINUS_POINT", status="STARTED", magnitude=y)
        self.retain_primitive(row)
        self.exp_points += 1
        if y >= self.bits:
            # e>2 and y>=bits: exp(-y)<=2^-bits.
            result = (Q(0), Q(1, self.scale))
            row.update(status="COMPLETE", mode="ANALYTIC_TAIL", result=result)
            return result
        scale, z = 0, y
        while z > Q(1, 2):
            z /= 2
            scale += 1
        need(scale <= 9, "fixed range reduction")
        term, total, odd = Q(1), Q(1), None
        for k in range(1, 33):
            term = self.q(-term*z/k)
            total = self.q(total+term)
            row["terms_completed"] = k
            if k == 31:
                odd = total
        # Alternating terms decrease for 0<=z<=1/2.
        result = self.intersect(self.out(odd, total), Q(0), Q(1))
        row.update(mode="ALTERNATING_31_32", reduced=z,
                   halvings=scale, polynomial_enclosure=result,
                   squarings_completed=0, current_interval=result)
        for _ in range(scale):
            result = self.intersect(self.times(result, result), Q(0), Q(1))
            row["squarings_completed"] += 1
            row["current_interval"] = result
        row.update(status="COMPLETE", result=result)
        return result

    def exp_minus(self, magnitude):
        need(magnitude[0] >= 0, "negative-exp interval domain")
        a = self.out(*magnitude)
        lower = self._exp_minus_point(a[1])
        upper = lower if a[0] == a[1] else self._exp_minus_point(a[0])
        return (lower[0], upper[1])

    def sigmoid(self, x):
        def one(v):
            if v >= 0:
                e = self.exp_minus(self.point(v))
                return self.over(self.point(Q(1)), self.plus(self.point(Q(1)), e))
            e = self.exp_minus(self.point(-v))
            # e/(1+e) is monotone; avoid dependency inflation.
            return self.out(e[0]/(1+e[0]), e[1]/(1+e[1]))
        a = one(x[0])
        b = a if x[0] == x[1] else one(x[1])
        return self.intersect((a[0], b[1]), Q(0), Q(1))

    def tanh(self, x):
        return self.intersect(self.minus(self.scale_by(self.sigmoid(self.scale_by(x, Q(2))), Q(2)),
                                         self.point(Q(1))), Q(-1), Q(1))

    def inverse_sqrt(self, x):
        self.q(x[0]); self.q(x[1])
        need(0 < x[0] <= x[1], "positive inverse-root interval")
        row = dict(kind="INVERSE_SQRT", status="STARTED", argument=x, endpoints=[])
        self.retain_primitive(row)
        results = []
        endpoints = (x[1],) if x[0] == x[1] else (x[1], x[0])
        for value in endpoints:
            integer_n = (value.denominator << (2*self.bits)) // value.numerator
            self.isqrt_attempts += 1
            root = math.isqrt(integer_n)
            self.isqrts += 1
            target = value.denominator << (2*self.bits)
            need(root*root*value.numerator <= target <
                 (root+1)*(root+1)*value.numerator, "inverse-root exact square witness")
            result = (Q(root, self.scale), Q(root+1, self.scale))
            row["endpoints"].append(dict(value=value, integer_n=integer_n,
                                          root=root, result=result))
            results.append(result)
        result = (results[0][0], results[-1][1])
        row.update(status="COMPLETE", result=result)
        return result

    def _phi_point(self, z):
        self.q(z)
        need(Q(-1) <= z <= Q(1), "phi source interval in[-1,1]")
        row = dict(kind="PHI_POINT", status="STARTED", argument=z)
        self.retain_primitive(row)
        self.phi_points += 1
        term, total = Q(1), Q(1)
        for k in range(1, 33):
            term = self.q(-term*z/(k+1))
            total = self.q(total+term)
            row["terms_completed"] = k
        # phi(z)=integral_0^1 exp(-u*z)du; Taylor tail <=e/34!<3/34!; width is not claimed to be 2^-bits.
        tail = Q(3, math.factorial(34))
        result = self.out(total-tail, total+tail)
        row.update(status="COMPLETE", degree=32,
                   absolute_tail=tail, result=result)
        return result

    def phi(self, x):
        a = self.out(*x)
        need(Q(-1) <= a[0] <= a[1] <= Q(1), "phi interval domain")
        lower = self._phi_point(a[1])
        upper = lower if a[0] == a[1] else self._phi_point(a[0])
        # d/dz phi(z)=-integral u*exp(-u*z)du<0.
        return (lower[0], upper[1])

    def affine(self, weights, bias, values):
        need(type(weights) is tuple and type(values) is tuple and len(weights) == len(values),
             "frozen affine row dimensions")
        self.affine_rows_started += 1
        row = dict(row_index=self.affine_rows_started-1, status="STARTED",
                   coordinates_completed=0, current_coordinate=None)
        self.journal["affine_progress"] = row
        lo = hi = self.q(bias)
        for index, (weight, value) in enumerate(zip(weights, values)):
            row["current_coordinate"] = index
            self.q(weight)
            lower, upper = value if weight >= 0 else (value[1], value[0])
            self.affine_products_attempted += 1
            term = self.q(weight*lower)
            self.affine_products_completed += 1
            lo = self.q(lo+term)
            row["partial_lower"] = lo
            self.affine_products_attempted += 1
            term = self.q(weight*upper)
            self.affine_products_completed += 1
            hi = self.q(hi+term)
            row.update(partial_upper=hi, coordinates_completed=index+1)
            self.affine_coordinates_completed += 1
        result = self.out(lo, hi)
        self.affine_rows_completed += 1
        row.update(status="COMPLETE", result=result)
        return result

    def metadata(self):
        return dict(bits=self.bits, monitored_operations=self.operations,
                    operation_limit=self.limit, maximum_monitored_fraction_bits=self.maximum_bits,
                    integer_sqrt_attempts=self.isqrt_attempts, integer_sqrt_calls=self.isqrts,
                    affine_rows_started=self.affine_rows_started,
                    affine_rows_completed=self.affine_rows_completed,
                    affine_weight_coordinates_completed=self.affine_coordinates_completed,
                    affine_endpoint_products_attempted=self.affine_products_attempted,
                    affine_endpoint_products_completed=self.affine_products_completed,
                    exponential_point_enclosures=self.exp_points,
                    phi_point_enclosures=self.phi_points,
                    integer_root_not_a_model_call=True,
                    new_mathematical_source_evaluation=True,
                    Torch_model_forward_calls=0, H_calls=0, risk_calls=0,
                    accounting_scope="monitored rational algebra and named primitive calls")

    def finish(self):
        self.journal.update(status="COMPLETE", work=self.metadata())
        return self.metadata()


def largest_point_residual(bands, saved_values):
    need(type(bands) is tuple and type(saved_values) is tuple and
         len(bands) == len(saved_values) and len(bands) > 0, "residual dimensions")
    need(all(type(q) is Q for q in saved_values), "exact saved real lifts")
    return max(max(abs(lo-q), abs(hi-q)) for (lo, hi), q in zip(bands, saved_values))
