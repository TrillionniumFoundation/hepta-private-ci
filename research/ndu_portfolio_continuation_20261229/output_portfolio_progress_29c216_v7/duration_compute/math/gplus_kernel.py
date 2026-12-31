"""Finite-row probability-constrained G+ adapter.

SOURCE ONLY until the new package is independently reviewed and executed.
The four vendored arithmetic modules retain their original bytes. This file
does not call the parent's fixed twenty-case producer or inherit its result.
"""
from fractions import Fraction
import re

from as2_exact import Arithmetic, BudgetExceeded, interval, require, wire
from as2_support import prefixes

SCHEMA = "ndu.gplus.finite-control.row.v1"
PARENT_PRODUCER_MF = "8c4330d478ee12b92df96cbb09ea15d7a66b6106b2ac7c6bfaf6e17c3538d418"
MAX_ATOMS = 16
MAX_ROWS = 4096


class KernelBudget(Arithmetic):
    """New explicit primitive budget; the old registered budget is unchanged."""
    def __init__(self, row_limit):
        require(type(row_limit) is int and 1 <= row_limit <= MAX_ROWS,
                "New finite row limit, never bool")
        super().__init__()
        self.caps = {
            "cases_started": row_limit, "cases_completed": row_limit,
            "prefix_candidates": 16 * row_limit,
            "coordinate_checks": 256 * row_limit,
            "root_constructions": row_limit,
            "fraction_operations": 16384 * row_limit,
            "comparisons": 2048 * row_limit,
        }

    def bump(self, name):
        if name not in self.caps:
            raise BudgetExceeded("Unregistered arithmetic primitive: " + str(name))
        value = self.counts[name] + 1
        if value > self.caps[name]:
            raise BudgetExceeded("New finite kernel budget exhausted: " + name)
        self.counts[name] = value

    def record(self):
        return {
            "counts": dict(self.counts), "caps": dict(self.caps),
            "high_water": dict(self.high_water),
            "counter_scope": "Explicit inherited arithmetic calls only; not Python internals",
            "fraction_bits": 8192, "root_intermediate_bits": 32768,
            "new_parent_actual_inherited": False,
        }


def _operands(p, values, h, beta, budget, row_id):
    require(type(budget) is KernelBudget, "The new exact finite budget")
    require(type(row_id) is str and
            re.fullmatch(r"[A-Za-z0-9_.:/-]{1,160}", row_id) is not None,
            "Finite explicit row identifier")
    require(type(p) in (tuple, list) and type(values) in (tuple, list) and
            1 <= len(p) == len(values) <= MAX_ATOMS, "One complete finite row")
    pp, vv = tuple(p), tuple(values)
    require(all(type(x) is Fraction for x in pp + vv + (h, beta)),
            "Exact Fraction operands; no float or bool coercion")
    for x in pp + vv + (h, beta):
        budget.checked(x)
    require(all(x >= 0 for x in pp) and budget.sum(pp) == 1,
            "All nominal probabilities, including zeros, sum exactly to one")
    require(h > 0 and beta >= 0, "Finite positive risk h and nonnegative beta")
    positive = [i for i, x in enumerate(pp) if x > 0]
    zeros = [i for i, x in enumerate(pp) if x == 0]
    require(positive, "At least one positive nominal coordinate")
    return pp, vv, positive, zeros


def point(p, values, h, beta, budget, *, row_id):
    """Certified point value using actual G+, not the unqualified signed G0.

    All zero nominal coordinates are retained in the original input and removed
    without renormalization only for the strictly-positive parent kernel.
    The caller must retain the full returned record and its own input identity.
    """
    require(type(budget) is KernelBudget, "New bounded arithmetic before any method call")
    budget.bump("cases_started")
    pp, vv, positive, zeros = _operands(p, values, h, beta, budget, row_id)
    reduced_p = [pp[i] for i in positive]
    reduced_v = [vv[i] for i in positive]
    certificate = {}
    _, stats = prefixes(reduced_p, reduced_v, h, beta, budget, certificate)
    if beta == 0:
        root = None
        lo = hi = stats["m"]
        branch = "BETA_ZERO"
    else:
        require(stats["M"] > 0 and stats["H"] > 0,
                "Positive selected active-prefix tau squared")
        root, zlo, zhi = budget.sqrt_q96(stats["Z"])
        shift = budget.add(stats["m"], budget.mul(h, beta))
        lo, hi = budget.sub(shift, zhi), budget.sub(shift, zlo)
        branch = "POSITIVE_BETA"
    require(0 <= budget.sub(hi, lo) <= Fraction(1, 1 << 96),
            "Direct optimum enclosure, at most one Q96 tick")
    result = {
        "schema": SCHEMA, "row_id": row_id,
        "parent_producer_manifest": PARENT_PRODUCER_MF,
        "input": {"p": [wire(x) for x in pp], "v": [wire(x) for x in vv],
                  "h": wire(h), "beta": wire(beta)},
        "positive_indices": positive, "zero_indices": zeros,
        "reduced": {"p": [wire(x) for x in reduced_p],
                    "v": [wire(x) for x in reduced_v]},
        "branch": branch, "certificate": certificate,
        "value_root": root, "value": interval(lo, hi),
    }
    budget.bump("cases_completed")
    return result


def enclose(p, boxes, h, beta, budget, *, row_id):
    """Monotone extension to irrational recursive children via rational boxes.

    Two point calls are made even for identical endpoints; both full witnesses
    are retained. The returned value encloses every coordinatewise input choice.
    """
    require(type(boxes) in (tuple, list) and 1 <= len(boxes) <= MAX_ATOMS,
            "Complete ordered input interval row")
    lower, upper = [], []
    for cell in boxes:
        require(type(cell) in (tuple, list) and len(cell) == 2 and
                all(type(x) is Fraction for x in cell) and cell[0] <= cell[1],
                "Exact nonempty rational child interval")
        lower.append(cell[0])
        upper.append(cell[1])
    require(type(row_id) is str and len(row_id) <= 154, "Endpoint identifier cap")
    left = point(p, lower, h, beta, budget, row_id=row_id + "/lower")
    right = point(p, upper, h, beta, budget, row_id=row_id + "/upper")
    lo = Fraction(*map(int, left["value"]["lower"]))
    hi = Fraction(*map(int, right["value"]["upper"]))
    require(lo <= hi, "Monotone G+ endpoint enclosure")
    return {
        "schema": "ndu.gplus.finite-control.interval.v1", "row_id": row_id,
        "p": [wire(x) for x in p], "h": wire(h), "beta": wire(beta),
        "boxes": [interval(a, b) for a, b in zip(lower, upper)],
        "lower_point": left, "upper_point": right, "value": interval(lo, hi),
    }
