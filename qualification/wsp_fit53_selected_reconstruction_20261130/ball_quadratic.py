"""Numerical block least squares in one represented Q147 ball.

The eigensystem and KKT residuals are numerical diagnostics, not exact optimality
certificates. Exact Fraction checks concern only the represented parameter ball.
Input provenance, task quality and persistence belong to the enclosing study.
"""
from fractions import Fraction
import hashlib
import math

import numpy as np

DIMENSION = 49
STEPS = 128
MAX_STATES = 200000
EIGEN_TOLERANCE = 1e-10
MAX_BISECTIONS = 96
MAX_BRACKET_DOUBLINGS = 32
CONTRACTION = 1.0 - 2.0**-40
MAX_REPRESENTATION_REPAIRS = 4


def words(array):
    return hashlib.sha256(np.ascontiguousarray(array, dtype="<f8").tobytes()).hexdigest()


def fraction_pair(value):
    return dict(numerator=str(value.numerator), denominator=str(value.denominator))


def call(work, budget, name, function):
    work[name + "_attempted"] = work.get(name + "_attempted", 0) + 1
    budget()
    result = function()
    work[name + "_completed"] = work.get(name + "_completed", 0) + 1
    budget()
    return result


def finite(array, shape):
    if (not isinstance(array, np.ndarray) or array.dtype != np.dtype("<f8")
            or array.shape != shape or not np.isfinite(array).all()):
        raise ValueError("complete finite binary64 array required")


def radius_squared(parent):
    return sum((Fraction.from_float(float(x))**2 for x in parent.flat), Fraction(0)) / 4


def displacement_squared(parent, candidate):
    return sum(((Fraction.from_float(float(x)) - Fraction.from_float(float(y)))**2
                for x, y in zip(candidate.flat, parent.flat)), Fraction(0))


def represented(problem, step, work, budget):
    """Project globally, then check the actual returned F64 words exactly."""
    finite(step, (3, DIMENSION))
    original, radius, radius2 = problem["parent"], problem["radius"], problem["radius2"]
    if radius2 == 0:
        return original.copy(), dict(contractions=0, projected=True, squared=fraction_pair(Fraction(0)))
    norm = call(work, budget, "projection_norm", lambda: math.hypot(*step.flat))
    if not math.isfinite(norm):
        raise ArithmeticError("finite projection norm required")
    projected = norm > radius
    step = step.copy() if not projected else step * (radius / norm)
    for repair in range(MAX_REPRESENTATION_REPAIRS + 1):
        with np.errstate(over="raise", invalid="raise"):
            candidate = np.where(step == 0, original, original + step)
        squared = call(work, budget, "represented_radius", lambda: displacement_squared(original, candidate))
        if squared <= radius2:
            return candidate, dict(contractions=repair, projected=projected, squared=fraction_pair(squared))
        if repair < MAX_REPRESENTATION_REPAIRS:
            work["representation_contractions_completed"] = work.get("representation_contractions_completed", 0) + 1
            step *= CONTRACTION
    raise ArithmeticError("represented ball failed after fixed bounded inward repair")


def prepare(parent, hidden, legal, raw, aligned, work, budget):
    """Three Grams/eigensystems, shared by both target families and methods."""
    finite(parent, (3, DIMENSION))
    n = len(hidden)
    finite(hidden, (n, DIMENSION))
    finite(raw, (n, 3)); finite(aligned, (n, 3))
    if (not 0 < n <= MAX_STATES or not isinstance(legal, np.ndarray)
            or legal.dtype != np.dtype("bool") or legal.shape != (n, 3)
            or not np.all(hidden[:, -1] == 1) or np.any(np.abs(hidden) > 1)
            or np.any(raw[~legal] != 0) or np.any(aligned[~legal] != 0)):
        raise ValueError("bounded H49, bias and explicit legal-row mask required")
    count = int(np.count_nonzero(legal))
    if not count:
        raise ValueError("no legal continuation training rows; objective undefined")
    radius2 = call(work, budget, "original_radius", lambda: radius_squared(parent))
    radius = math.sqrt(float(radius2))
    if not math.isfinite(radius) or (radius2 > 0 and radius == 0):
        raise ArithmeticError("unsupported radius range for numerical optimizer")
    if Fraction.from_float(radius)**2 > radius2:
        radius = math.nextafter(radius, 0.0)
    if Fraction.from_float(radius)**2 > radius2:
        raise ArithmeticError("inward numerical radius construction")
    problem = dict(parent=parent.copy(), radius=radius, radius2=radius2, rows=count,
                   blocks=[], L=0.0, hidden=hidden, legal=legal, targets=(raw, aligned))
    for action in range(3):
        budget()
        a = hidden[legal[:, action]]
        target = np.column_stack((raw[legal[:, action], action], aligned[legal[:, action], action]))
        anchor = call(work, budget, "fit_anchor_affine", lambda: a @ parent[action])
        work["fit_anchor_rows_completed"] = work.get("fit_anchor_rows_completed", 0) + len(a)
        residual = target - anchor[:, None]
        gram = call(work, budget, "gram", lambda: (a.T @ a) / count)
        cross = call(work, budget, "target_cross", lambda: (a.T @ residual) / count)
        finite(gram, (DIMENSION, DIMENSION)); finite(cross, (DIMENSION, 2))
        symmetry = float(np.max(np.abs(gram - gram.T)))
        gram = (gram + gram.T) * 0.5
        values, vectors = call(work, budget, "eigh", lambda: np.linalg.eigh(gram))
        finite(values, (DIMENSION,)); finite(vectors, (DIMENSION, DIMENSION))
        scale = max(1.0, float(np.max(np.abs(gram))))
        residual_eigen = float(np.max(np.abs(gram @ vectors - vectors * values[None, :])))
        orthogonality = float(np.max(np.abs(vectors.T @ vectors - np.eye(DIMENSION))))
        if (float(values[0]) < -EIGEN_TOLERANCE * scale
                or max(symmetry, residual_eigen) > EIGEN_TOLERANCE * scale
                or orthogonality > EIGEN_TOLERANCE):
            raise ArithmeticError("Gram/eigensystem numerical gate")
        clipped = int(np.count_nonzero(values < 0))
        values = np.maximum(values, 0.0)
        coordinates = call(work, budget, "target_eigen_coordinates", lambda: vectors.T @ cross)
        finite(coordinates, (DIMENSION, 2))
        problem["blocks"].append(dict(gram=gram, cross=cross, eigenvalues=values,
            eigenvectors=vectors, coordinates=coordinates, rows=len(a), clipped=clipped,
            eigen_residual=residual_eigen, orthogonality=orthogonality, symmetry=symmetry))
        problem["L"] = max(problem["L"], float(values[-1]))
    if problem["L"] <= 0 or not math.isfinite(problem["L"]):
        raise ArithmeticError("nonzero finite shared Lipschitz bound required")
    return problem


def direct(problem, target_index, work, budget):
    if target_index not in (0, 1):
        raise ValueError("fixed target index")
    if problem["radius2"] == 0:
        return problem["parent"].copy(), dict(status="ZERO_RADIUS_KEEP", iterations=0, multiplier=None)
    eigen = np.stack([b["eigenvalues"] for b in problem["blocks"]])
    coordinates = np.stack([b["coordinates"][:, target_index] for b in problem["blocks"]])

    def spectral(multiplier):
        def evaluate():
            denominator = eigen + multiplier
            if np.any((denominator == 0) & (coordinates != 0)):
                return None, math.inf
            answer = np.divide(coordinates, denominator, out=np.zeros_like(coordinates), where=denominator != 0)
            return answer, math.hypot(*answer.flat)
        return call(work, budget, "secular_vector", evaluate)

    solution, norm = spectral(0.0)
    iterations, bracket, multiplier = 0, 0, 0.0
    if norm > problem["radius"]:
        low, high = 0.0, max(1.0, problem["L"], math.hypot(*coordinates.flat) / problem["radius"])
        for bracket in range(MAX_BRACKET_DOUBLINGS + 1):
            if not math.isfinite(high):
                raise ArithmeticError("secular finite bracket")
            solution, norm = spectral(high)
            if norm <= problem["radius"]:
                break
            high *= 2.0
        else:
            raise ArithmeticError("secular bracket budget")
        for _ in range(MAX_BISECTIONS):
            midpoint = low + (high - low) * 0.5
            if midpoint == low or midpoint == high:
                break
            trial, trial_norm = spectral(midpoint)
            iterations += 1
            if trial_norm > problem["radius"]:
                low = midpoint
            else:
                high, solution, norm = midpoint, trial, trial_norm
        multiplier = high
    if solution is None or not np.isfinite(solution).all():
        raise ArithmeticError("finite secular solution")
    step = call(work, budget, "direct_inverse_basis", lambda: np.stack([
        b["eigenvectors"] @ solution[i] for i, b in enumerate(problem["blocks"])]))
    candidate, projection = represented(problem, step, work, budget)
    delta = candidate - problem["parent"]
    stationarity = np.stack([b["gram"] @ delta[i] - b["cross"][:, target_index] + multiplier * delta[i]
                             for i, b in enumerate(problem["blocks"])])
    scale = max(1.0, math.hypot(*coordinates.flat), problem["L"] * problem["radius"])
    residual = float(np.max(np.abs(stationarity))) / scale
    complementarity = abs(multiplier * (float(problem["radius2"]) - float(np.sum(delta * delta)))) / max(1.0, scale * problem["radius"])
    return candidate, dict(status="NUMERICAL_DIRECT_CANDIDATE", multiplier=multiplier,
        iterations=iterations, bracket_doublings=bracket, projection=projection,
        stationarity_relative=residual, complementarity_relative=complementarity,
        numerical_kkt_passed=max(residual, complementarity) <= 1e-8,
        exact_optimizer_certificate=False)


def projected_gd(problem, target_index, work, budget):
    if target_index not in (0, 1):
        raise ValueError("fixed target index")
    if problem["radius2"] == 0:
        return problem["parent"].copy(), dict(status="ZERO_RADIUS_KEEP", updates=0, step_size=1.0/problem["L"])
    candidate = problem["parent"].copy()
    step_size, repairs = 1.0 / problem["L"], 0
    for _ in range(STEPS):
        delta = candidate - problem["parent"]
        gradient = call(work, budget, "linear_fullbatch_gradient", lambda: np.stack([
            b["gram"] @ delta[i] - b["cross"][:, target_index] for i, b in enumerate(problem["blocks"])]))
        candidate, projection = represented(problem, delta - step_size * gradient, work, budget)
        repairs += projection["contractions"]
        work["projected_updates_completed"] = work.get("projected_updates_completed", 0) + 1
    return candidate, dict(status="FINAL_128_PGD_CANDIDATE", updates=STEPS,
        step_size=step_size, representation_contractions=repairs, best_step_selection=False,
        gradient_scope="Shared sufficient-statistic quadratic; no neural autograd/backpropagation")


def losses(problem, candidate, work, budget):
    squared = np.zeros(2, dtype="<f8")
    for action in range(3):
        selected = problem["legal"][:, action]
        prediction = call(work, budget, "fit_loss_affine", lambda: problem["hidden"][selected] @ candidate[action])
        work["fit_loss_rows_completed"] = work.get("fit_loss_rows_completed", 0) + int(np.count_nonzero(selected))
        for target in range(2):
            difference = prediction - problem["targets"][target][selected, action]
            squared[target] += float(np.dot(difference, difference))
    if not np.isfinite(squared).all():
        raise ArithmeticError("finite independent dense fitting loss")
    return dict(zip(("RAW", "ALIGNED"), map(float, squared / (2 * problem["rows"])) ))
