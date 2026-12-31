"""Q128 outward interval ledger. No graph, control, model or runtime imports."""
from fractions import Fraction
from math import isqrt

BITS = 128
SCALE = 1 << BITS
MAX_ABS_NUMERATOR = SCALE << 128
MAX_OPERATIONS = 8192


class OracleBoundError(ValueError):
    pass


def _ceil_div(n, d):
    if type(n) is not int or type(d) is not int or d <= 0:
        raise OracleBoundError("integer ceiling domain")
    return -((-n) // d)


def fraction_pair(value):
    if type(value) is not Fraction:
        raise TypeError("Fraction required")
    return [str(value.numerator), str(value.denominator)]


class Ledger:
    def __init__(self):
        self.records = []
        self.values = []
        self.literal_cache = {}
        self.sqrt_rows = 0
        self.isqrt_calls = 0

    def _put(self, op, args, out, **extra):
        if len(self.records) >= MAX_OPERATIONS:
            raise OracleBoundError("registered operation cap")
        if (type(out) is not tuple or len(out) != 2
                or any(type(x) is not int for x in out)
                or out[0] > out[1]
                or max(abs(out[0]), abs(out[1])) > MAX_ABS_NUMERATOR):
            raise OracleBoundError("interval ordering or magnitude cap")
        if any(type(i) is not int or not 0 <= i < len(self.values) for i in args):
            raise OracleBoundError("prior operand identity")
        seq = len(self.records)
        record = {"seq": seq, "op": op, "args": list(args),
                  "out": [str(out[0]), str(out[1])]}
        record.update(extra)
        self.records.append(record)
        self.values.append(out)
        return seq

    def literal(self, numerator, denominator=1):
        if type(numerator) is not int or type(denominator) is not int or denominator <= 0:
            raise OracleBoundError("literal type/domain")
        q = Fraction(numerator, denominator)
        if max(abs(q.numerator).bit_length(), q.denominator.bit_length()) > 32:
            raise OracleBoundError("literal word cap")
        key = (q.numerator, q.denominator)
        if key not in self.literal_cache:
            n, d = key
            self.literal_cache[key] = self._put(
                "literal", (), (n * SCALE // d, _ceil_div(n * SCALE, d)),
                value=fraction_pair(q))
        return self.literal_cache[key]

    def parameter(self, name, lower, upper):
        if name not in ("theta1", "theta2", "theta3"):
            raise OracleBoundError("parameter name")
        if type(lower) is not Fraction or type(upper) is not Fraction:
            raise OracleBoundError("parameter Fraction type")
        if not -1 <= lower <= upper <= 1:
            raise OracleBoundError("parameter interval box")
        if any(max(abs(x.numerator).bit_length(), x.denominator.bit_length()) > 32
               for x in (lower, upper)):
            raise OracleBoundError("parameter word cap")
        lo = lower.numerator * SCALE // lower.denominator
        hi = _ceil_div(upper.numerator * SCALE, upper.denominator)
        return self._put("parameter", (), (lo, hi), name=name,
                         lower=fraction_pair(lower), upper=fraction_pair(upper))

    def add(self, a, b):
        x, y = self.values[a], self.values[b]
        return self._put("add", (a, b), (x[0] + y[0], x[1] + y[1]))

    def sub(self, a, b):
        x, y = self.values[a], self.values[b]
        return self._put("sub", (a, b), (x[0] - y[1], x[1] - y[0]))

    def mul(self, a, b):
        x, y = self.values[a], self.values[b]
        products = (x[0] * y[0], x[0] * y[1], x[1] * y[0], x[1] * y[1])
        return self._put("mul", (a, b),
                         (min(products) // SCALE, _ceil_div(max(products), SCALE)))

    def square(self, a):
        x = self.values[a]
        low = 0 if x[0] <= 0 <= x[1] else min(x[0] * x[0], x[1] * x[1])
        high = max(x[0] * x[0], x[1] * x[1])
        return self._put("square", (a,), (low // SCALE, _ceil_div(high, SCALE)))

    def div(self, a, b):
        x, y = self.values[a], self.values[b]
        if y[0] <= 0 <= y[1]:
            raise OracleBoundError("division interval contains zero")
        quotients = [Fraction(u * SCALE, v) for u in x for v in y]
        lower, upper = min(quotients), max(quotients)
        return self._put("div", (a, b),
                         (lower.numerator // lower.denominator,
                          _ceil_div(upper.numerator, upper.denominator)))

    def meet(self, a, b):
        x, y = self.values[a], self.values[b]
        lo, hi = max(x[0], y[0]), min(x[1], y[1])
        if lo > hi:
            raise OracleBoundError("equivalent formula enclosures do not intersect")
        return self._put("meet", (a, b), (lo, hi))

    def sqrt(self, a):
        x = self.values[a]
        if x[0] < SCALE:
            raise OracleBoundError("registered risk radicand lower must be >=1")
        witnesses = []
        rounded = []
        for value in x:
            radicand = value * SCALE
            floor = isqrt(radicand)
            self.isqrt_calls += 1
            square = floor * floor
            next_square = (floor + 1) * (floor + 1)
            if not square <= radicand < next_square:
                raise OracleBoundError("integer square-root witness")
            exact = square == radicand
            witnesses.append({"operand_scaled": str(value),
                              "radicand_scaled": str(radicand),
                              "floor": str(floor), "square": str(square),
                              "next_square": str(next_square), "exact": exact})
            rounded.append(floor if exact else floor + 1)
        self.sqrt_rows += 1
        lo = int(witnesses[0]["floor"])
        hi = rounded[1]
        return self._put("sqrt", (a,), (lo, hi),
                         operand=[str(x[0]), str(x[1])], witnesses=witnesses)

    def interval(self, node):
        lo, hi = self.values[node]
        return {"lo": fraction_pair(Fraction(lo, SCALE)),
                "hi": fraction_pair(Fraction(hi, SCALE))}


class Jets:
    """Four Taylor coefficients: derivative divided by factorial."""
    def __init__(self, ledger):
        self.l = ledger
        self.zero = ledger.literal(0)
        self.one = ledger.literal(1)
        self.two = ledger.literal(2)

    def c(self, numerator, denominator=1):
        return (self.l.literal(numerator, denominator), self.zero, self.zero, self.zero)

    def parameter(self, name, bounds, active):
        if type(active) is not bool:
            raise TypeError("direction seed is a strict bool")
        a0 = self.l.parameter(name, bounds[0], bounds[1])
        return (a0, self.one if active else self.zero, self.zero, self.zero)

    def add(self, a, b):
        return tuple(self.l.add(a[i], b[i]) for i in range(4))

    def sub(self, a, b):
        return tuple(self.l.sub(a[i], b[i]) for i in range(4))

    def mul(self, a, b):
        result = []
        for degree in range(4):
            terms = [self.l.mul(a[j], b[degree - j]) for j in range(degree + 1)]
            total = terms[0]
            for term in terms[1:]:
                total = self.l.add(total, term)
            result.append(total)
        return tuple(result)

    def square(self, a):
        l = self.l
        b0 = l.square(a[0])
        b1 = l.mul(self.two, l.mul(a[0], a[1]))
        b2 = l.add(l.square(a[1]), l.mul(self.two, l.mul(a[0], a[2])))
        b3 = l.mul(self.two, l.add(l.mul(a[0], a[3]), l.mul(a[1], a[2])))
        return (b0, b1, b2, b3)

    def scale(self, a, numerator, denominator=1):
        node = self.l.literal(numerator, denominator)
        return tuple(self.l.mul(x, node) for x in a)

    def total(self, jets):
        if not jets:
            raise OracleBoundError("empty jet sum")
        result = jets[0]
        for item in jets[1:]:
            result = self.add(result, item)
        return result

    def meet(self, a, b):
        return tuple(self.l.meet(a[i], b[i]) for i in range(4))

    def sqrt(self, a):
        l = self.l
        b0 = l.sqrt(a[0])
        denominator = l.mul(self.two, b0)
        b1 = l.div(a[1], denominator)
        b2 = l.div(l.sub(a[2], l.square(b1)), denominator)
        b3 = l.div(l.sub(a[3], l.mul(self.two, l.mul(b1, b2))), denominator)
        return (b0, b1, b2, b3)
