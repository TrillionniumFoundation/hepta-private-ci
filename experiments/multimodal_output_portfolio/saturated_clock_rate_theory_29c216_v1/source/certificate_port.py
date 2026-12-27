"""SOURCE-ONLY conditional certificates for independent clock saturation.

No transcendental function, search, solver execution, model, or file I/O.
The caller supplies genuine strict risk enclosures and original QP witnesses.
This module checks the rational composition, not the truth/provenance of the
supplied transcendental enclosures.  A SHA string alone proves no enclosure.
"""
from dataclasses import dataclass
from fractions import Fraction as F
from vendor.allocator import Problem as QuadraticProblem, check_kkt


SCHEMA = "ndu.independent-clock-saturation.certificate.v1"
RISK_VERSION = "independent-clock-radial-saturation.v1"
MAX_GRID_NODES = 4097
MAX_SUPPLIED_BITS = 4096


def _fraction(value, bits=MAX_SUPPLIED_BITS):
    if type(value) is not F:
        raise TypeError("Exact Fraction required; floats are not accepted")
    if max(abs(value.numerator).bit_length(), value.denominator.bit_length()) > bits:
        raise ValueError("Supplied rational word limit")
    return value


def _vector(value, n, bits=MAX_SUPPLIED_BITS):
    if type(value) is not tuple or len(value) != n:
        raise TypeError("Complete exact tuple required")
    for item in value:
        _fraction(item, bits)
    return value


def _sha(value):
    if type(value) is not str or len(value) != 64 or any(c not in "0123456789abcdef" for c in value):
        raise ValueError("A complete lowercase SHA256 identifier is required")
    return value


def _dot(a, b):
    return sum((x * y for x, y in zip(a, b)), F(0))


@dataclass(frozen=True)
class Interval:
    lo: F
    hi: F

    def validate(self):
        _fraction(self.lo)
        _fraction(self.hi)
        if self.lo > self.hi:
            raise ValueError("Reversed interval")


@dataclass(frozen=True)
class ClockProblem:
    marginal: tuple
    curvature: tuple
    resource: tuple
    upper: tuple
    energy: tuple
    budget: F
    risk_scale: F
    startup_fee: F

    def validate(self):
        n = len(self.marginal)
        if not 1 <= n <= 4:
            raise ValueError("Original diagonal QP supports one through four rates")
        for value in (self.marginal, self.curvature, self.resource, self.upper, self.energy):
            _vector(value, n, 256)
        for value in (self.budget, self.risk_scale, self.startup_fee):
            _fraction(value, 256)
        if any(x <= 0 for row in (self.curvature, self.resource) for x in row):
            raise ValueError("Strictly positive diagonal curvature and resource")
        if any(x < 0 for row in (self.upper, self.energy) for x in row):
            raise ValueError("Nonnegative box and energy coefficients")
        if min(self.budget, self.risk_scale, self.startup_fee) < 0:
            raise ValueError("Nonnegative budget, radial preference and avoidable startup")


@dataclass(frozen=True)
class RiskEnclosure:
    energy: F
    value: Interval
    derivative: Interval
    primitive_source_sha256: str
    retained_return_sha256: str

    def validate(self):
        _fraction(self.energy)
        if self.energy < 0 or type(self.value) is not Interval or type(self.derivative) is not Interval:
            raise ValueError("Nonnegative energy and two interval objects")
        self.value.validate()
        self.derivative.validate()
        _sha(self.primitive_source_sha256)
        _sha(self.retained_return_sha256)


@dataclass(frozen=True)
class QPWitness:
    rates: tuple
    budget_multiplier: F


def energy_upper_bound(problem):
    """Covers every feasible v dot r, before any optimizer is consulted."""
    problem.validate()
    active = tuple(i for i, u in enumerate(problem.upper) if u > 0)
    if not active:
        return F(0)
    by_box = _dot(problem.energy, problem.upper)
    by_budget = problem.budget * max(problem.energy[i] / problem.resource[i] for i in active)
    return min(by_box, by_budget)


def _narrow(problem, supplied):
    """Intersect with proved analytic bounds; does not validate true coverage."""
    if type(supplied) is not RiskEnclosure:
        raise TypeError("Explicit risk-enclosure record required")
    supplied.validate()
    s = supplied.energy
    scale = problem.risk_scale
    m = F(4, 3) * scale
    phi_lower = max(F(0), s - F(2, 3) * s * s)
    phi_upper = min(s, F(1))
    g = Interval(max(supplied.value.lo, -scale * phi_upper),
                 min(supplied.value.hi, -scale * phi_lower))
    gp = Interval(max(supplied.derivative.lo, -scale),
                  min(supplied.derivative.hi, F(0), -scale + m * s))
    g.validate()
    gp.validate()
    return RiskEnclosure(s, g, gp, supplied.primitive_source_sha256,
                         supplied.retained_return_sha256)


def _grid(problem, supplied):
    problem.validate()
    if type(supplied) is not tuple or not 1 <= len(supplied) <= MAX_GRID_NODES:
        raise ValueError("Predeclared bounded grid tuple")
    records = tuple(_narrow(problem, record) for record in supplied)
    bound = energy_upper_bound(problem)
    energies = tuple(record.energy for record in records)
    if bound == 0:
        if energies != (F(0),):
            raise ValueError("Zero-energy domain uses exactly one zero node")
        radius = F(0)
    else:
        if len(records) < 2 or energies[0] != 0 or energies[-1] != bound:
            raise ValueError("Grid must include both proved energy-domain endpoints")
        gaps = tuple(b - a for a, b in zip(energies, energies[1:]))
        if any(x <= 0 for x in gaps):
            raise ValueError("Strictly increasing complete grid")
        radius = max(gaps) / 2
    if len({record.primitive_source_sha256 for record in records}) != 1:
        raise ValueError("One separately admitted strict risk primitive per certificate")
    return records, bound, radius


def _qp(problem, record):
    shifted = tuple(a + record.derivative.hi * v
                    for a, v in zip(problem.marginal, problem.energy))
    qp = QuadraticProblem(shifted, problem.curvature, problem.resource,
                          problem.upper, problem.budget, F(0))
    # The inherited 256-bit input gate is unchanged.  No silent rounding.
    qp.validate()
    return qp


def qp_requests(problem, risk_grid):
    """Caller may pass each returned Problem to the ORIGINAL allocator.solve.

    This function does not call solve.  Its inner activation fee is exactly 0.
    The full original solver return must be retained separately by a runner.
    """
    records, bound, radius = _grid(problem, risk_grid)
    return tuple({"anchor": record.energy, "problem": _qp(problem, record),
                  "narrowed_risk": record, "domain_upper": bound,
                  "covering_radius": radius} for record in records)


def _checked_qp(problem, record, witness):
    if type(witness) is not QPWitness:
        raise TypeError("Original QP rates and multiplier must be explicit")
    n = len(problem.marginal)
    _vector(witness.rates, n)
    _fraction(witness.budget_multiplier)
    qp = _qp(problem, record)
    kkt = check_kkt(qp, witness.rates, witness.budget_multiplier)
    primal = _dot(qp.marginal, witness.rates) - sum(
        (d * r * r / 2 for d, r in zip(qp.curvature, witness.rates)), F(0))
    mu = witness.budget_multiplier
    dual_coordinates = tuple(min(u, max(F(0), (b - mu * k) / d))
                             for b, d, k, u in zip(qp.marginal, qp.curvature,
                                                  qp.resource, qp.upper))
    dual = mu * qp.budget + sum(
        ((b - mu * k) * x - d * x * x / 2
         for b, d, k, x in zip(qp.marginal, qp.curvature, qp.resource, dual_coordinates)), F(0))
    if primal != dual:
        raise ArithmeticError("Original exact KKT witness must close its dual gap")
    energy = _dot(problem.energy, witness.rates)
    if not 0 <= energy <= energy_upper_bound(problem):
        raise ArithmeticError("Feasible-candidate energy outside prior domain proof")
    return {"kkt": kkt, "primal": primal, "dual_upper": dual,
            "dual_coordinates": dual_coordinates, "energy": energy}


def candidate_energy_requests(problem, risk_grid, witnesses):
    """Request genuine g at candidate energies, not tangent substitutions."""
    records, _, _ = _grid(problem, risk_grid)
    if type(witnesses) is not tuple or len(witnesses) != len(records):
        raise ValueError("One retained original QP witness per grid node")
    return tuple(_checked_qp(problem, r, w)["energy"] for r, w in zip(records, witnesses))


def certify(problem, risk_grid, witnesses, candidate_risk):
    """Conditional all-energy global bound; never a model/quality certificate.

    The exact rational composition is checked.  Genuine coverage of every
    supplied value/derivative interval is an external mathematical premise.
    """
    records, bound, radius = _grid(problem, risk_grid)
    ngrid = len(records)
    if type(witnesses) is not tuple or type(candidate_risk) is not tuple:
        raise TypeError("Explicit complete tuples")
    if len(witnesses) != ngrid or len(candidate_risk) != ngrid:
        raise ValueError("All grid witnesses and candidate risk returns required")
    source_sha = records[0].primitive_source_sha256
    rows = []
    lower = F(0)
    chosen_index = None
    chosen_rates = tuple(F(0) for _ in problem.marginal)
    for index, (record, witness, supplied) in enumerate(zip(records, witnesses, candidate_risk)):
        checked = _checked_qp(problem, record, witness)
        actual = _narrow(problem, supplied)
        if actual.energy != checked["energy"] or actual.primitive_source_sha256 != source_sha:
            raise ValueError("Candidate-energy or primitive-source substitution")
        base = _dot(problem.marginal, witness.rates) - sum(
            (d * r * r / 2 for d, r in zip(problem.curvature, witness.rates)), F(0))
        true_value = Interval(base + actual.value.lo, base + actual.value.hi)
        c_upper = record.value.hi - record.energy * record.derivative.lo
        node_upper = c_upper + checked["dual_upper"]
        if true_value.lo > lower:
            lower, chosen_index, chosen_rates = true_value.lo, index, witness.rates
        rows.append({"index": index, "anchor": record.energy,
                     "grid_risk": record, "qp_witness": witness, "qp_check": checked,
                     "candidate_risk": actual, "true_candidate_value": true_value,
                     "c_upper": c_upper, "node_upper": node_upper})
    m = F(4, 3) * problem.risk_scale
    grid_remainder = m * radius * radius / 2
    grid_upper = max(row["node_upper"] for row in rows) + grid_remainder
    if ngrid == 1:
        cell_bounds = (rows[0]["node_upper"],)
    else:
        cell_bounds = tuple(left["c_upper"] + right["qp_check"]["dual_upper"]
                            for left, right in zip(rows, rows[1:]))
    cell_upper = max(cell_bounds)
    upper = min(grid_upper, cell_upper)
    if upper < lower:
        raise ArithmeticError("Conditional bounds contradict each other")
    gap = upper - lower
    chi = F(1) - m * sum((v * v / d for v, d in zip(problem.energy, problem.curvature)), F(0))
    fee = problem.startup_fee
    decision = ("certified_idle" if upper <= fee else
                "certified_positive_candidate" if lower > fee else "unresolved")
    return {
        "schema": SCHEMA, "risk_version": RISK_VERSION,
        "conditional_on_supplied_risk_enclosures": True,
        "risk_enclosure_truth_verified_here": False,
        "primitive_source_sha256": source_sha,
        "problem": problem, "energy_domain": Interval(F(0), bound),
        "covering_radius": radius, "risk_curvature_upper": m,
        "rows": tuple(rows), "zero_candidate_exact_value": F(0),
        "grid_remainder": grid_remainder, "grid_upper": grid_upper,
        "cell_upper_bounds": cell_bounds, "cell_upper": cell_upper,
        "conditional_optimum_interval": Interval(lower, upper), "global_gap": gap,
        "best_lower_candidate_index": chosen_index, "best_lower_candidate_rates": chosen_rates,
        "strict_curvature_chi": chi, "strict_curvature_sufficient": chi > 0,
        "squared_D_distance_bound": 2 * gap / chi if chi > 0 else None,
        "startup_fee": fee, "startup_decision": decision,
        "conditional_net_optimum_interval": Interval(max(F(0), lower - fee), max(F(0), upper - fee)),
        "tie_rule": "idle", "original_QP_solve_calls_by_this_module": 0,
        "classical_rate_gradient_claimed": False,
        "hard_output_or_global_network_training_claimed": False,
    }


def exact_projection(value):
    """Explicit typed JSON projection; never silently convert Fraction/tuple."""
    if type(value) is F:
        return {"type": "Fraction", "numerator": str(value.numerator), "denominator": str(value.denominator)}
    if type(value) is tuple:
        return {"type": "tuple", "items": [exact_projection(v) for v in value]}
    if type(value) is list:
        return {"type": "list", "items": [exact_projection(v) for v in value]}
    if type(value) is dict:
        if any(type(k) is not str for k in value):
            raise TypeError("String JSON object keys only")
        return {k: exact_projection(v) for k, v in value.items()}
    if type(value) in (Interval, ClockProblem, RiskEnclosure, QPWitness, QuadraticProblem):
        return {"type": type(value).__name__, "fields": {
            name: exact_projection(getattr(value, name)) for name in value.__dataclass_fields__}}
    if value is None or type(value) in (str, int, bool):
        return value
    raise TypeError("Unsupported type; no implicit numeric projection")
