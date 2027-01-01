"""SOURCE_ONLY independent fixed16 reference: positive cosh and log series.

No import of candidate, Grid, HEngine, NegativeHEngine, math, Decimal, or Torch.
Every numeric endpoint is an exact Fraction or a directed integer dyadic.
"""
from dataclasses import dataclass
from fractions import Fraction

BITS = 240
COSHS = 128
LOGS = 160
ROOT_BITS = 160
ROOT_MIDDLES = 192
POINT_LIMIT = 1174


class ReferenceFailure(Exception):
    pass


class ReferenceInconclusive(ReferenceFailure):
    pass


def require(condition, message):
    if not condition:
        raise ReferenceFailure(message)


def rational(value, limit=4096):
    require(type(value) is Fraction, "reference requires exact Fraction")
    require(max(abs(value.numerator).bit_length(),
                value.denominator.bit_length()) <= limit,
            "reference rational bit cap")
    return value


def decode_word(word):
    require(type(word) is str and len(word) == 16 and
            all(c in "0123456789abcdef" for c in word), "reference binary64 word")
    raw = int(word, 16)
    sign = -1 if raw & (1 << 63) else 1
    exponent, trailing = (raw >> 52) & 2047, raw & ((1 << 52) - 1)
    require(exponent != 2047, "reference finite binary64 word")
    if exponent:
        integer, power = (1 << 52) + trailing, exponent - 1075
    else:
        integer, power = trailing, -1074
    return (Fraction(sign * integer * (1 << power)) if power >= 0 else
            Fraction(sign * integer, 1 << (-power)))


def original_coefficients(target):
    delta = decode_word("3ff0000000000000")
    rho = decode_word("3f947ae147ae147b")
    lam = decode_word("3f747ae147ae147b")
    if target == "SOURCE_COEFFICIENT_REAL_LIFT":
        return decode_word("3ff051eb851eb852"), lam
    if target == "PROFILE_PARAMETER_REAL_LIFT":
        return 1 + delta * rho, delta * lam
    raise ReferenceFailure("reference original target name")


@dataclass(frozen=True)
class _Pair:
    low: int
    high: int


class _Directed:
    def __init__(self):
        self.unit = 1 << BITS
        self.operations = 0
        self.maximum_integer_bits = 0

    def account(self, *integers):
        self.operations += 1
        require(self.operations <= 8000000, "reference operation cap")
        for value in integers:
            require(type(value) is int, "reference internal integer")
            size = abs(value).bit_length()
            self.maximum_integer_bits = max(self.maximum_integer_bits, size)
            require(size <= 8192, "reference integer bit cap")

    def pair(self, low, high):
        self.account(low, high)
        require(low <= high, "reference reversed interval")
        return _Pair(low, high)

    def divided(self, low, high, denominator):
        self.account(low, high, denominator)
        require(denominator > 0, "reference positive denominator")
        return self.pair(low // denominator, -((-high) // denominator))

    def point(self, x):
        rational(x)
        integer = x.numerator * self.unit
        return self.divided(integer, integer, x.denominator)

    def add(self, x, y):
        return self.pair(x.low + y.low, x.high + y.high)

    def multiply(self, x, y):
        products = (x.low*y.low, x.low*y.high, x.high*y.low, x.high*y.high)
        return self.divided(min(products), max(products), self.unit)

    def scale(self, x, q):
        rational(q)
        values = (x.low*q.numerator, x.high*q.numerator)
        return self.divided(min(values), max(values), q.denominator)

    def endpoints(self, x):
        return Fraction(x.low, self.unit), Fraction(x.high, self.unit)

    def record(self):
        return dict(bits=BITS, operations=self.operations, operation_limit=8000000,
                    maximum_integer_bits=self.maximum_integer_bits,
                    integer_bit_limit=8192)


class PositiveReference:
    def __init__(self, journal):
        require(type(journal) is dict and not journal, "fresh reference journal")
        self.journal = journal
        self.grid = _Directed()
        self.log2 = None
        journal.update(schema="hepta.r381.positive-series-reference.v1",
                       status="STARTED", points=[], roots=[], log2=None,
                       point_entries=0, point_returns=0, root_entries=0,
                       root_returns=0, cosh_terms_started=0, cosh_terms_completed=0,
                       log_terms_started=0, log_terms_completed=0, first_error=None)


    def _series_log(self, z, row):
        require(Fraction(0) <= z <= Fraction(1, 3), "reference atanh argument")
        g = self.grid
        row.update(status="STARTED", z=z, terms=LOGS, terms_started=0,
                   terms_completed=0, partial=None, power_after=None, tail=None)
        z_box = g.point(z)
        square = g.multiply(z_box, z_box)
        power, total = z_box, g.pair(0, 0)
        row["z_interval"], row["z_squared_interval"] = g.endpoints(z_box), g.endpoints(square)
        for index in range(LOGS):
            row["terms_started"] = index + 1
            self.journal["log_terms_started"] += 1
            term = g.scale(power, Fraction(2, 2*index + 1))
            total = g.add(total, term)
            power = g.multiply(power, square)
            row.update(terms_completed=index + 1, partial=g.endpoints(total),
                       power_after=g.endpoints(power))
            self.journal["log_terms_completed"] += 1
        tail = 2 * Fraction(power.high, g.unit) / ((2*LOGS+1) * (1-z*z))
        row["tail"] = tail
        tail_band = g.point(tail)
        result = g.pair(total.low, total.high + tail_band.high)
        row.update(status="ENCLOSED", interval=g.endpoints(result))
        return result

    def _log_two(self):
        if self.log2 is None:
            row = {}
            self.journal["log2"] = row
            self.log2 = self._series_log(Fraction(1, 3), row)
        return self.log2

    def _log_positive(self, y, row):
        rational(y)
        require(1 <= y <= 64, "reference positive log domain")
        original, power = y, 0
        while y >= 2:
            y /= 2
            power += 1
        row.update(status="STARTED", argument=original, normalized=y,
                   power_of_two=power, series={})
        z = (y-1)/(y+1)
        value = self._series_log(z, row["series"])
        if power:
            value = self.grid.add(
                self.grid.scale(self._log_two(), Fraction(power)), value)
        row.update(status="ENCLOSED", interval=self.grid.endpoints(value))
        return value

    def _cosh(self, x, row):
        g = self.grid
        row.update(status="STARTED", x=x, terms=COSHS, terms_started=0,
                   terms_completed=0, partial=None, omitted_term=None)
        x_box = g.point(abs(x))
        square = g.multiply(x_box, x_box)
        term, total = g.pair(g.unit, g.unit), g.pair(0, 0)
        row["x_squared_interval"] = g.endpoints(square)
        for index in range(COSHS):
            row["terms_started"] = index + 1
            self.journal["cosh_terms_started"] += 1
            total = g.add(total, term)
            term = g.scale(g.multiply(term, square),
                           Fraction(1, (2*index+1)*(2*index+2)))
            row.update(terms_completed=index + 1, partial=g.endpoints(total),
                       omitted_term=g.endpoints(term))
            self.journal["cosh_terms_completed"] += 1
        ratio = Fraction(16, (2*COSHS+1)*(2*COSHS+2))
        tail = Fraction(term.high, g.unit)/(1-ratio)
        row.update(ratio_bound=ratio, tail=tail)
        tail_box = g.point(tail)
        result = g.pair(max(total.low, g.unit), total.high + tail_box.high)
        require(result.high <= 64*g.unit, "reference cosh bounded-domain budget")
        row.update(status="ENCLOSED", interval=g.endpoints(result))
        return result


    def _failure(self, row, error):
        try:
            record = dict(type=type(error).__name__, message=str(error))
            status = "INCONCLUSIVE" if isinstance(error, ReferenceInconclusive) else "FAILED"
            row.update(status=status, first_error=record)
            if self.journal["first_error"] is None:
                self.journal["first_error"] = record
            self.journal["status"] = status
        except BaseException as retention_error:
            try:
                error.add_note("reference prefix also failed: " +
                               type(retention_error).__name__)
            except BaseException:
                pass

    def _finish(self, row, primary):
        try:
            self.journal["work"] = self.grid.record()
        except BaseException as error:
            try:
                self.journal["final_retention_error"] = dict(
                    type=type(error).__name__, message=str(error))
            except BaseException:
                pass
            if primary is None:
                self._failure(row, error)
                raise
            try:
                primary.add_note("reference metadata also failed: " + type(error).__name__)
            except BaseException:
                pass

    def point(self, a, b, x, role):
        row = dict(index=len(self.journal["points"]), status="STARTED",
                   role=role, coefficients=(a, b), x=x, cosh=None,
                   logs=[], interval=None, first_error=None)
        self.journal["points"].append(row)
        self.journal["point_entries"] += 1
        primary = None
        try:
            require(self.journal["point_entries"] <= POINT_LIMIT, "reference H-point cap")
            rational(a, 256)
            rational(b, 256)
            rational(x)
            require(a > abs(b) and abs(a) <= 4 and abs(b) <= 1,
                    "reference coefficient domain")
            require(-4 <= x <= 4, "reference H point outside [-4,4]")
            g = self.grid
            if x == 0:
                value = g.pair(0, 0)
            else:
                row["cosh"] = {}
                cosh_band = self._cosh(x, row["cosh"])
                cosh_low, cosh_high = g.endpoints(cosh_band)
                lower_row, upper_row = {}, {}
                row["logs"].append(lower_row)
                lower = self._log_positive(cosh_low, lower_row)
                row["logs"].append(upper_row)
                upper = self._log_positive(cosh_high, upper_row)
                logarithm = g.pair(lower.low, upper.high)
                value = g.add(g.point(a*x), g.scale(logarithm, b))
            interval = g.endpoints(value)
            row["interval"] = interval
            row["width"] = interval[1] - interval[0]
            if row["width"] > Fraction(1, 1 << 200):
                raise ReferenceInconclusive("independent H width not certified")
            row["status"] = "ENCLOSED"
        except BaseException as error:
            primary = error
            self._failure(row, error)
            raise
        finally:
            self._finish(row, primary)
        self.journal["point_returns"] += 1
        return interval

    def inverse(self, a, b, rhs, domain, role):
        row = dict(index=len(self.journal["roots"]), status="STARTED", role=role,
                   coefficients=(a, b), rhs=rhs, domain=domain,
                   domain_point_indices=[], domain_intervals=[],
                   steps=[], interval=None, first_error=None)
        self.journal["roots"].append(row)
        self.journal["root_entries"] += 1
        primary = None
        try:
            require(self.journal["root_entries"] <= 6, "reference root cap")
            rational(a, 256)
            rational(b, 256)
            rational(rhs, 512)
            require(type(domain) is tuple and len(domain) == 2, "reference root domain")
            low, high = domain
            rational(low, 512)
            rational(high, 512)
            m, M = a-abs(b), a+abs(b)
            require(Fraction(1, 2) <= m <= M <= 4, "reference root slope domain")
            require(-4 <= low < high <= 4, "reference root bounded domain")
            for boundary, suffix in ((low, "LOW"), (high, "HIGH")):
                row["domain_point_indices"].append(len(self.journal["points"]))
                band = self.point(a, b, boundary, role + "_DOMAIN_" + suffix)
                row["domain_intervals"].append(band)
            if not (row["domain_intervals"][0][1] <= rhs <=
                    row["domain_intervals"][1][0]):
                raise ReferenceInconclusive("independent root domain not certified")
            tolerance = Fraction(1, 1 << ROOT_BITS)
            for index in range(ROOT_MIDDLES):
                if high-low <= tolerance:
                    break
                middle = (low+high)/2
                step = dict(index=index, status="STARTED", before=(low, high),
                            middle=middle, point_index=len(self.journal["points"]),
                            h_interval=None, after=None)
                row["steps"].append(step)
                h_low, h_high = self.point(a, b, middle, role + "_MIDDLE")
                step["h_interval"] = (h_low, h_high)
                if h_high < rhs:
                    branch, proposed = "RIGHT", (middle, high)
                elif h_low > rhs:
                    branch, proposed = "LEFT", (low, middle)
                else:
                    branch = "OVERLAP_RESIDUAL"
                    proposed = (max(low, middle+(rhs-h_high)/m),
                                min(high, middle+(rhs-h_low)/m))
                require(low <= proposed[0] <= proposed[1] <= high,
                        "independent reference nesting")
                low, high = proposed
                step.update(status="ENCLOSED", branch=branch, after=proposed)
            if high-low > tolerance:
                raise ReferenceInconclusive("independent root cap without enclosure")
            row.update(status="ENCLOSED", interval=(low, high),
                       width=high-low, tolerance=tolerance)
        except BaseException as error:
            primary = error
            self._failure(row, error)
            raise
        finally:
            self._finish(row, primary)
        self.journal["root_returns"] += 1
        return low, high

    def metadata(self):
        return dict(self.grid.record(), cosh_terms=COSHS, log_terms=LOGS,
                    root_bits=ROOT_BITS, root_middle_cap=ROOT_MIDDLES,
                    point_cap=POINT_LIMIT, old_candidate_modules_imported=False,
                    sqrt_calls=0, isqrt_calls=0, float_calls=0,
                    model_calls=0, provider_calls=0)
