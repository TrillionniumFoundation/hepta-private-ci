"""Independent exact moment/certificate audit; does not import the constructor."""
import hashlib
import json
import math
import re
import time
from fractions import Fraction

MAX_BITS = 262144
MAX_BYTES = 8 * 1024 ** 2
MOMENT_LIMIT = Fraction(1, 1 << 40)
PROJECT_LIMIT = Fraction(1, 1 << 48)


class Audit:
    def __init__(self, deadline=None):
        if deadline is not None and (type(deadline) not in (int, float) or not math.isfinite(deadline)):
            raise ValueError("finite mathematical watchdog deadline required")
        self.deadline = min(time.monotonic() + 90.0, math.inf if deadline is None else deadline)
        self.results = self.max_bits = 0

    def q(self, value):
        value = Fraction(value)
        self.results += 1
        self.max_bits = max(self.max_bits, abs(value.numerator).bit_length(),
                            value.denominator.bit_length())
        if self.max_bits > MAX_BITS or self.results > 2000000:
            raise ValueError("audit exact resource cap")
        if self.results % 128 == 0 and time.monotonic() >= self.deadline:
            raise TimeoutError("audit mathematical watchdog")
        return value


def reject_constant(_):
    raise ValueError("nonfinite JSON number")


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def rational(value, audit):
    if type(value) is not list or len(value) != 2 or any(type(s) is not str for s in value):
        raise ValueError("hex rational pair required")
    if any(len(s) > MAX_BITS // 4 + 1 for s in value):
        raise ValueError("hex rational input budget")
    if not re.fullmatch(r"-?(0|[1-9a-f][0-9a-f]*)", value[0]):
        raise ValueError("canonical numerator")
    if not re.fullmatch(r"[1-9a-f][0-9a-f]*", value[1]):
        raise ValueError("canonical positive denominator")
    a, b = (int(s, 16) for s in value)
    q = audit.q(Fraction(a, b))
    if q.numerator != a or q.denominator != b or format(a, "x") != value[0]:
        raise ValueError("reduced canonical rational required")
    return q


def integral(alpha, beta, power, domain, audit):
    lower, upper = domain
    total = Fraction()
    for j in range(beta):
        term = audit.q(Fraction((-1) ** j * math.comb(beta - 1, j), alpha + power + j) *
                       (upper ** (alpha + power + j) - lower ** (alpha + power + j)))
        total = audit.q(total + term)
    return total


def evaluate(poly, x, audit):
    answer = Fraction()
    for c in reversed(poly):
        answer = audit.q(answer * x + c)
    return answer


def root_count(polys, x, audit):
    signs = [1 if value > 0 else -1 for value in
             (evaluate(poly, x, audit) for poly in polys) if value]
    return len(polys) - 1 - sum(a != b for a, b in zip(signs, signs[1:]))


def interval(poly, lower, upper, audit):
    lo = hi = Fraction()
    for k, c in enumerate(poly):
        a, b = audit.q(c * lower ** k), audit.q(c * upper ** k)
        lo, hi = audit.q(lo + min(a, b)), audit.q(hi + max(a, b))
    return lo, hi


def hexfraction(q):
    return [format(q.numerator, "x"), format(q.denominator, "x")]


def legendre_monic(n, domain, audit):
    """Rodrigues coefficients after affine change; no Stieltjes recurrence."""
    a, b = domain
    length = b - a
    answer = [Fraction() for _ in range(n + 1)]
    for k in range(n + 1):
        coefficient = Fraction((-1) ** (n + k) * math.comb(n, k) *
                               math.comb(n + k, k), math.comb(2 * n, n))
        for j in range(k + 1):
            answer[j] = audit.q(answer[j] + coefficient * length ** (n - k) *
                                math.comb(k, j) * (-a) ** (k - j))
    return tuple(answer)


def audit_record(raw, *, outer_deadline=None):
    if type(raw) is not bytes or len(raw) > MAX_BYTES:
        raise ValueError("bounded exact certificate bytes required")
    audit = Audit(outer_deadline)
    r = json.loads(raw, object_pairs_hook=unique_object, parse_constant=reject_constant)
    keys = {"schema", "config", "problem_identity", "moments", "monic_polynomials",
            "norms", "jacobi_alpha", "jacobi_beta", "nodes", "cost",
            "authority_granted", "f64_filter_qualified", "float_weights_renormalized"}
    if type(r) is not dict or set(r) != keys:
        raise ValueError("complete certificate fields")
    if (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() != raw:
        raise ValueError("canonical certificate encoding")
    if r["schema"] != "hepta.truncated-beta-gaussian.interval-candidate.r0":
        raise ValueError("certificate schema")
    if any(r[k] is not False for k in
           ("authority_granted", "f64_filter_qualified", "float_weights_renormalized")):
        raise ValueError("unsupported authority or filter claim")
    cfg = r["config"]
    if type(cfg) is not dict or set(cfg) != {"alpha", "beta", "side", "nodes", "root_bits"}:
        raise ValueError("complete configuration")
    alpha, beta, n, side = (cfg[k] for k in ("alpha", "beta", "nodes", "side"))
    if any(type(x) is not int or not 1 <= x <= 8 for x in (alpha, beta)):
        raise ValueError("bounded shape")
    if (type(n) is not int or not 1 <= n <= 33 or
            type(cfg["root_bits"]) is not int or cfg["root_bits"] != 256):
        raise ValueError("bounded node/isolation configuration")
    if type(side) is not str or side not in ("upper", "lower"):
        raise ValueError("truncated side")
    domain = (Fraction(0), Fraction(1, 2)) if side == "lower" else (Fraction(1, 2), Fraction(1))
    identity = hashlib.sha256(json.dumps(cfg, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    if r["problem_identity"] != identity:
        raise ValueError("mathematical configuration identity")
    for name, size in (("moments", 2*n), ("monic_polynomials", n+1),
                       ("norms", n), ("jacobi_alpha", n), ("jacobi_beta", n), ("nodes", n)):
        if type(r[name]) is not list or len(r[name]) != size:
            raise ValueError("complete bounded arrays")
    for k, row in enumerate(r["monic_polynomials"]):
        if type(row) is not list or len(row) != k+1:
            raise ValueError("monic polynomial dimensions")
    values = tuple(rational(x, audit) for x in r["moments"])
    polynomials = tuple(tuple(rational(x, audit) for x in row) for row in r["monic_polynomials"])
    norms = tuple(rational(x, audit) for x in r["norms"])
    aa = tuple(rational(x, audit) for x in r["jacobi_alpha"])
    bb = tuple(rational(x, audit) for x in r["jacobi_beta"])
    scale = integral(alpha, beta, 0, domain, audit)
    independent = tuple(audit.q(integral(alpha, beta, k, domain, audit) / scale)
                        for k in range(2*n))
    if values != independent or values[0] != 1:
        raise ValueError("independent polynomial-integral moments differ")
    orthogonal_checks = uniform_checks = 0
    for k, poly in enumerate(polynomials):
        if poly[-1] != 1:
            raise ValueError("nonmonic polynomial")
        for j in range(k):
            value = Fraction()
            for i, coefficient in enumerate(poly):
                value = audit.q(value + audit.q(coefficient * independent[i+j]))
            if value:
                raise ValueError("exact monomial orthogonality")
            orthogonal_checks += 1
        if alpha == beta == 1:
            if poly != legendre_monic(k, domain, audit):
                raise ValueError("independent uniform Rodrigues coefficients")
            uniform_checks += 1

    def dot(poly, extra):
        value = Fraction()
        for i, a in enumerate(poly):
            for j, b in enumerate(poly):
                value = audit.q(value + audit.q(a*b*independent[i+j+extra]))
        return value

    for k in range(n):
        norm = dot(polynomials[k], 0)
        if norm <= 0 or norms[k] != norm:
            raise ValueError("exact norm")
        if aa[k] != audit.q(dot(polynomials[k], 1) / norm):
            raise ValueError("Jacobi diagonal")
        expected_beta = Fraction() if k == 0 else audit.q(norm / norms[k-1])
        if bb[k] != expected_beta:
            raise ValueError("Jacobi subdiagonal norm ratio")
    if root_count(polynomials, domain[0], audit) != 0 or root_count(polynomials, domain[1], audit) != n:
        raise ValueError("full-domain root count")
    derivative = tuple(audit.q(k*polynomials[n][k]) for k in range(1, n+1))
    literals, intervals = [], []
    last_upper = domain[0]
    last_float = domain[0]
    for ordinal, node in enumerate(r["nodes"], 1):
        if type(node) is not dict or set(node) != {
                "ordinal", "root", "weight", "f64_node_hex", "f64_weight_hex",
                "node_error_bound", "weight_error_bound"}:
            raise ValueError("complete node fields")
        if type(node["ordinal"]) is not int or node["ordinal"] != ordinal:
            raise ValueError("node ordinal")
        if any(type(node[k]) is not list or len(node[k]) != 2 for k in ("root", "weight")):
            raise ValueError("two endpoints per interval")
        lower, upper = (rational(x, audit) for x in node["root"])
        wlo, whi = (rational(x, audit) for x in node["weight"])
        if not domain[0] < lower <= upper < domain[1] or not last_upper < lower:
            raise ValueError("disjoint interior root intervals")
        if any(q.denominator & (q.denominator-1) or q.denominator.bit_length() > 257
               for q in (lower, upper)):
            raise ValueError("bounded dyadic isolation endpoints")
        last_upper = upper
        if upper-lower > Fraction(1, 1 << 256):
            raise ValueError("root interval width")
        if lower == upper:
            if evaluate(polynomials[n], lower, audit) or root_count(polynomials, lower, audit) != ordinal:
                raise ValueError("exact point root identity")
        elif (root_count(polynomials, lower, audit), root_count(polynomials, upper, audit)) != (ordinal-1, ordinal):
            raise ValueError("independent polynomial root count")
        a = interval(derivative, lower, upper, audit)
        b = interval(polynomials[n-1], lower, upper, audit)
        products = [audit.q(x*y) for x in a for y in b]
        dlo, dhi = min(products), max(products)
        if dlo <= 0 or (wlo, whi) != (audit.q(norms[n-1]/dhi), audit.q(norms[n-1]/dlo)):
            raise ValueError("exact positive weight certificate")
        if not 0 < wlo <= whi or audit.q(whi-wlo) > Fraction(1, 1 << 128):
            raise ValueError("weight interval width")
        pair = []
        for key in ("f64_node_hex", "f64_weight_hex"):
            value = node[key]
            if type(value) is not str or len(value) > 32:
                raise ValueError("bounded F64 hex")
            number = float.fromhex(value)
            if not math.isfinite(number) or number.hex() != value:
                raise ValueError("canonical finite F64 hex")
            pair.append(Fraction.from_float(number))
        x, w = pair
        if not last_float < x < domain[1] or w <= 0:
            raise ValueError("positive ordered projected rule")
        last_float = x
        if float((lower+upper)/2).hex() != node["f64_node_hex"] or float((wlo+whi)/2).hex() != node["f64_weight_hex"]:
            raise ValueError("deterministic midpoint projection")
        dx = max(abs(audit.q(x-lower)), abs(audit.q(x-upper)))
        dw = max(abs(audit.q(w-wlo)), abs(audit.q(w-whi)))
        if (rational(node["node_error_bound"], audit), rational(node["weight_error_bound"], audit)) != (dx, dw):
            raise ValueError("projection error certificate")
        if max(dx, dw) > PROJECT_LIMIT:
            raise ValueError("projection error cap")
        literals.append((x, w))
        intervals.append((lower, upper, wlo, whi))
    errors = []
    for degree, exact in enumerate(independent):
        projected = Fraction()
        certified_lower = certified_upper = Fraction()
        for (x, w), (lo, hi, wl, wu) in zip(literals, intervals):
            projected = audit.q(projected + audit.q(w*x**degree))
            lower_term, upper_term = audit.q(wl*lo**degree), audit.q(wu*hi**degree)
            scale = 1 << 192
            lower_grid = Fraction(lower_term.numerator*scale // lower_term.denominator, scale)
            upper_grid = Fraction(-((-upper_term.numerator*scale) // upper_term.denominator), scale)
            certified_lower = audit.q(certified_lower + lower_grid)
            certified_upper = audit.q(certified_upper + upper_grid)
        if not certified_lower <= exact <= certified_upper:
            raise ValueError("independent exact moment outside certificate")
        error = abs(audit.q(projected-exact))
        if error > MOMENT_LIMIT:
            raise ValueError("projected-literal exact moment gate")
        errors.append(error)
    cost = r["cost"]
    if type(cost) is not dict or set(cost) != {
            "guarded_fraction_results", "maximum_retained_fraction_bits",
            "elapsed_before_encoding_seconds"}:
        raise ValueError("bounded cost metadata")
    for name, bound in (("guarded_fraction_results", 2000000),
                        ("maximum_retained_fraction_bits", MAX_BITS)):
        if type(cost[name]) is not int or not 0 < cost[name] <= bound:
            raise ValueError("cost metadata cap")
    elapsed = cost["elapsed_before_encoding_seconds"]
    if type(elapsed) is not float or not math.isfinite(elapsed) or not 0 <= elapsed < 90:
        raise ValueError("mathematical watchdog metadata")
    if time.monotonic() >= audit.deadline:
        raise TimeoutError("final audit watchdog")
    return dict(schema="hepta.truncated-beta-gaussian.independent-audit.r0",
                config=cfg, accepted=True, independent_moments_checked=2*n,
                orthogonality_checks=orthogonal_checks, norm_checks=n,
                jacobi_scalar_checks=2*n, positive_beta_ratios=n-1,
                uniform_rodrigues_checks=uniform_checks, isolated_roots=n,
                positive_weight_intervals=n, literal_projection_checks=2*n,
                exact_moment_enclosures_checked=2*n, moment_enclosure_rounding_bits=192,
                projected_literal_moments_checked=2*n,
                projected_literal_moment_errors=[hexfraction(q) for q in errors],
                maximum_projected_literal_moment_error=hexfraction(max(errors)),
                moment_gate=hexfraction(MOMENT_LIMIT),
                audit_guarded_fraction_results=audit.results,
                maximum_audit_retained_fraction_bits=audit.max_bits,
                exact_arithmetic_for_moments_of_F64_literals=True,
                F64_filter_execution_qualified=False, execution_cost_authenticated=False,
                owner_authorization_proved=False)
