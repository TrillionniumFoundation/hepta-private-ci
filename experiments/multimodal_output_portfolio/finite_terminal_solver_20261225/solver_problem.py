"""Admitted finite free-terminal problems; no model or target estimation."""
from dataclasses import asdict, dataclass, field
from fractions import Fraction
import hashlib
import json
import re
import numpy as np

ETA = 4.0
PROFILE = "hepta.finite-terminal.fixed-iteration.eta4.unit-box.v1"


def readonly(value, dtype=np.float64):
    out = np.array(value, dtype=dtype, order="C", copy=True)
    out.flags.writeable = False
    return out


def digest_arrays(arrays, metadata):
    h = hashlib.sha256(json.dumps(metadata, sort_keys=True, separators=(",", ":")).encode())
    for array in arrays:
        h.update(str(array.dtype).encode())
        h.update(json.dumps(array.shape).encode())
        h.update(array.tobytes(order="C"))
    return h.hexdigest()


def integer(value, name, minimum=0, maximum=100_000_000):
    if type(value) is not int or not minimum <= value <= maximum:
        raise ValueError(f"Invalid {name}")


def upward_float(value):
    rounded = float(value)
    if Fraction.from_float(rounded) < value:
        rounded = float(np.nextafter(rounded, np.inf))
    return rounded


@dataclass(frozen=True)
class TerminalProblem:
    probabilities: np.ndarray
    support: np.ndarray
    coefficients: np.ndarray
    weights: np.ndarray
    candidate_ids: tuple
    input_digest: str
    law_source_id: str
    content_digest: str = field(init=False)

    def __post_init__(self):
        for name in ("probabilities", "support", "coefficients", "weights"):
            object.__setattr__(self, name, readonly(getattr(self, name)))
        self._validate_arrays()
        object.__setattr__(self, "content_digest", self._digest())

    @property
    def shape(self):
        n, c, k = self.coefficients.shape
        return n, c, k, self.support.shape[2]

    def _validate_arrays(self):
        p, support, a, w = self.probabilities, self.support, self.coefficients, self.weights
        if p.ndim != 2 or support.ndim != 3 or a.ndim != 3 or w.ndim != 1:
            raise ValueError("Expected probabilities NK, support NKD, coefficients NCK, weights D")
        n, k = p.shape
        if not (1 <= n <= 8 and 1 <= k <= 16 and 1 <= a.shape[1] <= 10 and 1 <= w.size <= 64):
            raise ValueError("Problem exceeds the declared finite profile")
        if support.shape != (n, k, w.size) or a.shape[0] != n or a.shape[2] != k:
            raise ValueError("Incompatible problem shapes")
        if any(not np.all(np.isfinite(x)) for x in (p, support, a, w)):
            raise ValueError("Nonfinite problem data")
        if np.any(p <= 0) or np.any(abs(p.sum(axis=1)-1) > 2e-14):
            raise ValueError("Strictly positive normalized joint probabilities are required")
        if np.any(support < 0) or np.any(support > 1) or np.any(abs(a) > 2):
            raise ValueError("Support or coefficient outside the declared box")
        if np.any(w <= 0) or np.any(w > 1):
            raise ValueError("Weights must belong to (0, 1]")
        if type(self.candidate_ids) is not tuple or len(self.candidate_ids) != a.shape[1]:
            raise ValueError("Candidate identities must be an ordered tuple")
        if any(type(x) is not str or not x or len(x) > 80 for x in self.candidate_ids):
            raise ValueError("Invalid candidate identity")
        if len(set(self.candidate_ids)) != len(self.candidate_ids):
            raise ValueError("Duplicate candidate identity")
        if any(type(x) is not str or not re.fullmatch("[0-9a-f]{64}", x)
               for x in (self.input_digest, self.law_source_id)):
            raise ValueError("Input and law source must have SHA256 identities")

    def _digest(self):
        return digest_arrays((self.probabilities, self.support, self.coefficients, self.weights),
            (PROFILE, self.candidate_ids, self.input_digest, self.law_source_id))

    def validate(self):
        self._validate_arrays()
        if self._digest() != self.content_digest:
            raise ValueError("Problem content changed after admission")


@dataclass(frozen=True)
class WorkPlan:
    steps: int
    max_units_per_context: int
    render_units: tuple
    price_per_unit: float = 1e-6
    external_units: int = 0
    setup_units_per_candidate: int = 1
    comparison_units_per_candidate: int = 1
    update_units_per_coordinate: int = 1
    residual_units_per_coordinate: int = 1
    mode: str = "damped"

    def digest(self):
        return hashlib.sha256(json.dumps(asdict(self), sort_keys=True, separators=(",", ":")).encode()).hexdigest()

    def admit(self, problem):
        problem.validate()
        n, c, k, d = problem.shape
        integer(self.steps, "steps", maximum=64)
        integer(self.max_units_per_context, "budget", minimum=1)
        for name in ("external_units", "setup_units_per_candidate", "comparison_units_per_candidate",
                     "update_units_per_coordinate", "residual_units_per_coordinate"):
            integer(getattr(self, name), name)
        if type(self.render_units) is not tuple or len(self.render_units) != c:
            raise ValueError("A render tariff is required for every candidate")
        for value in self.render_units:
            integer(value, "render tariff")
        if not np.isfinite(self.price_per_unit) or not 0 <= self.price_per_unit <= 1:
            raise ValueError("Invalid work price")
        if self.mode not in ("plain", "damped"):
            raise ValueError("Invalid iteration mode")
        common = (self.external_units + c*(self.setup_units_per_candidate+self.comparison_units_per_candidate)
                  + c*k*(self.steps+1)
                  + c*d*(self.steps*self.update_units_per_coordinate+self.residual_units_per_coordinate))
        if common+max(self.render_units) > self.max_units_per_context:
            raise ValueError("The complete fixed candidate workload exceeds the budget")
        exact_lipschitz = 2*sum((Fraction.from_float(float(w)) for w in problem.weights), Fraction(0))
        lipschitz = upward_float(exact_lipschitz)
        if self.mode == "plain" and exact_lipschitz >= 1:
            raise ValueError("Plain iteration is admitted only for a contraction bound below one")
        alpha = 1.0 if self.mode == "plain" else float(2/(2+exact_lipschitz))
        exact_alpha = Fraction.from_float(alpha)
        contraction = upward_float(max(abs(1-exact_alpha), abs(1-exact_alpha*(1+exact_lipschitz))))
        if contraction >= 1:
            raise ValueError("No strictly contractive real-parameter bound is representable for this plan")
        return {"profile": PROFILE, "contexts": n, "candidates": c, "support_size": k,
                "coordinates": d, "common_units_per_context": common,
                "upper_units_per_context": common+max(self.render_units),
                "lipschitz_real_bound": lipschitz, "alpha": alpha,
                "contraction_real_bound": contraction,
                "real_parameter_bounds_rounded_outward_from_exact_F64_words": True,
                "bounds_are_real_arithmetic_not_complete_IEEE_certificates": True}
