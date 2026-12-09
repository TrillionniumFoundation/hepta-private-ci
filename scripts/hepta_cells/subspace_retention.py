"""Measured learned-prior transfer, with no true subspace available to the learner."""

import copy
import hashlib
import math

import numpy as np

from .plastic_bank import PlasticBank
from .retention import RetentionBank
from .semantic import _frozen


def product(left, right, budget, *, kind="training"):
    left, right = np.asarray(left), np.asarray(right)
    if left.ndim != 2 or right.ndim != 2 or left.shape[1] != right.shape[0]:
        raise ValueError("explicit compatible matrix product required")
    budget.charge(kind, int(left.shape[0] * left.shape[1] * right.shape[1]))
    return left @ right


def solve_spd(matrix, targets, budget):
    """Explicit Cholesky and triangular solves; every inner dot is counted.

    Scalar additions, divisions and square roots are separately counted. The
    caller's actual CPU/wall timing includes Python loops and all allocations.
    There is no library solver with unreported factorization work or retry ridge.
    """
    matrix, targets = _frozen(matrix), _frozen(targets)
    n = len(matrix)
    if matrix.shape != (n, n) or targets.shape != (n, 1) or not 1 <= n <= 128:
        raise ValueError("bounded symmetric system and scalar target required")
    lower = np.zeros((n, n))
    scalar_operations, square_roots = 0, 0
    before = budget.used
    for i in range(n):
        for j in range(i + 1):
            dot = product(lower[i : i + 1, :j], lower[j : j + 1, :j].T, budget)[0, 0]
            value = matrix[i, j] - dot
            scalar_operations += 1
            if i == j:
                if value <= 0:
                    raise ValueError(
                        "nonpositive observed Gram pivot; no implicit regularization"
                    )
                lower[i, j] = np.sqrt(value)
                square_roots += 1
            else:
                lower[i, j] = value / lower[j, j]
                scalar_operations += 1
    intermediate, answer = np.zeros((n, 1)), np.zeros((n, 1))
    for i in range(n):
        dot = product(lower[i : i + 1, :i], intermediate[:i], budget)[0, 0]
        intermediate[i, 0] = (targets[i, 0] - dot) / lower[i, i]
        scalar_operations += 2
    for i in range(n - 1, -1, -1):
        dot = product(lower[i + 1 :, i : i + 1].T, answer[i + 1 :], budget)[0, 0]
        answer[i, 0] = (intermediate[i, 0] - dot) / lower[i, i]
        scalar_operations += 2
    return answer, dict(
        dimension=n,
        dense_mac=budget.used - before,
        scalar_arithmetic=scalar_operations,
        square_roots=square_roots,
    )


def ridge_strength(value):
    """Validate per-observation L2 strength before spending a fit budget."""
    if type(value) not in (int, float):
        raise ValueError("ridge strength must be a finite nonnegative number")
    try:
        value = float(value)
    except OverflowError as error:
        raise ValueError("unrepresentable ridge strength") from error
    if not math.isfinite(value) or value < 0:
        raise ValueError("ridge strength must be a finite nonnegative number")
    return value


def least_squares(features, targets, budget, *, ridge=0.0):
    """Fit mean squared residual with optional L2 penalty on all coefficients."""
    ridge = ridge_strength(ridge)
    x, y = _frozen(features), _frozen(targets)
    if (
        x.ndim != 2
        or y.shape != (len(x), 1)
        or not 1 <= x.shape[1] <= 128
        or not 1 <= len(x) <= 4096
    ):
        raise ValueError("bounded scalar regression observations required")
    shift = len(x) * ridge
    if not math.isfinite(shift):
        raise ValueError("unrepresentable ridge diagonal shift")
    dual = len(x) < x.shape[1]
    if dual:
        gram = product(x, x.T, budget)
        rhs = y
    else:
        gram = product(x.T, x, budget)
        rhs = product(x.T, y, budget)
    if ridge:
        gram.flat[:: len(gram) + 1] += shift
    solution, solve = solve_spd(gram, rhs, budget)
    weights = product(x.T, solution, budget) if dual else solution
    kind = "minimum_norm_dual" if dual else "primal_ols"
    receipt = dict(kind=kind, solve=solve)
    if ridge:
        receipt.update(
            kind="dual_ridge" if dual else "primal_ridge",
            regularization=dict(
                per_observation=ridge,
                diagonal_shift=shift,
                scalar_multiplies=1,
                diagonal_additions=len(gram),
                penalized_coefficients=x.shape[1],
            ),
        )
    return weights, receipt


def learned_prior(training, seed, budget):
    """Learn two old task weights, then orthogonalize their observed estimates."""
    if tuple(training) != ("A0", "A1"):
        raise ValueError("two explicit old task routes required")
    fitted, receipts = [], []
    for task, (x, y) in training.items():
        weight, receipt = least_squares(x, y, budget)
        fitted.append(weight)
        receipts.append(dict(task=task, **receipt))
    basis = np.zeros((len(fitted[0]), 2))
    for index, weight in enumerate(fitted):
        value = weight.copy()
        for previous in range(index):
            column = basis[:, previous : previous + 1]
            coefficient = product(column.T, value, budget)
            value -= product(column, coefficient, budget)
        norm = np.sqrt(product(value.T, value, budget)[0, 0])
        if norm <= 1e-12:
            raise ValueError("observed old tasks do not identify two prior directions")
        basis[:, index] = value[:, 0] / norm
    coefficients = product(basis.T, np.column_stack(fitted), budget)
    bank = RetentionBank(len(basis), 2, tuple(training), seed)
    group = bank.groups[0]
    group.first = basis[None]
    group.second = coefficients.T[:, :, None]
    group.bias = np.zeros((2, 1))
    group.steps = np.ones(2, dtype=np.int64)
    return bank, dict(
        solves=receipts,
        basis_sha256=hashlib.sha256(basis.tobytes()).hexdigest(),
        orthogonalization_scalar_divisions=2 * len(basis),
        orthogonalization_scalar_subtractions=len(basis),
        orthogonalization_square_roots=2,
        source="old-task TRAIN observations only; no true weights or new-task observations",
    )


def fit_new_context(
    parent, task, features, targets, budget, *, organization, ridge=0.0
):
    """Fit a shared readout or a new private function; old functions are frozen."""
    if organization not in ("shared", "private") or task in parent.tasks:
        raise ValueError("new public context and explicit organization required")
    x, y = _frozen(features), _frozen(targets)
    ridge = ridge_strength(ridge)
    source = parent.groups[parent._group("A0")]
    if organization == "shared":
        basis = source.first[0]
        projected = product(x, basis, budget)
        weights, receipt = least_squares(projected, y, budget, ridge=ridge)
        candidate = parent.register_task(task, owner_task="A0")
        group = candidate.groups[candidate._group(task)]
        index = group.config["task_ids"].index(task)
        group.second[index] = weights
        group.steps[index] = 1
    else:
        weights, receipt = least_squares(x, y, budget, ridge=ridge)
        group = PlasticBank(
            "shared_plastic", x.shape[1], 1, (task,), source.config["seed"]
        )
        group.first, group.second = weights[None], np.ones((1, 1, 1))
        group.bias, group.steps = np.zeros((1, 1)), np.ones(1, dtype=np.int64)
        group.objective = source.objective
        candidate = copy.copy(parent)
        candidate.tasks = parent.tasks + (task,)
        candidate.groups = parent.groups + [group]
    return candidate, dict(
        organization=organization,
        solve=receipt,
        model_digest=candidate.digest,
        parameter_count=candidate.parameters,
        committed_new_group_payload_bytes=sum(
            a.nbytes for a in (group.first, group.second, group.bias, group.steps)
        ),
        optimizer=(
            "observed ridge regression with declared diagonal shift"
            if ridge
            else "closed-form observed least squares; complete fitted arrays and solver plan are checkpointed"
        ),
    )


def synthetic_curriculum(
    seed,
    condition,
    *,
    width=64,
    old_rows=128,
    new_rows=16,
    development_rows=128,
    confirmation_rows=256,
    noise=0.05,
    splits=("train", "development"),
):
    """Predeclared synthetic population; true laws are evaluator-only diagnostics."""
    if condition not in ("shared", "conflict", "mixed") or not 4 <= width <= 128:
        raise ValueError("known source family and at least four dimensions required")
    if not splits or any(
        s not in ("train", "development", "confirmation") for s in splits
    ):
        raise ValueError("explicit data roles required")
    rng = np.random.default_rng(np.random.SeedSequence([seed, 98591]))
    axes, _ = np.linalg.qr(rng.normal(size=(width, 4)))
    laws = dict(A0=axes[:, :1], A1=axes[:, 1:2])
    for task, index in (("B", 2), ("C", 3)):
        outside = condition == "conflict" or (condition == "mixed" and task == "C")
        laws[task] = (
            axes[:, index : index + 1]
            if outside
            else (axes[:, :1] + (1 if task == "B" else -1) * axes[:, 1:2])
            / np.sqrt(2.0)
        )
    data = {}
    for task, law in laws.items():
        for split, count in (
            ("train", old_rows if task.startswith("A") else new_rows),
            ("development", development_rows),
            ("confirmation", confirmation_rows),
        ):
            if split not in splits:
                continue
            identity = f"subspace-v1:{seed}:{condition}:{task}:{split}"
            draw = np.random.default_rng(
                int.from_bytes(hashlib.sha256(identity.encode()).digest()[:8], "big")
            )
            x = draw.normal(size=(count, width))
            clean = x @ law
            y = clean + draw.normal(0, noise, (count, 1))
            data[(task, split)] = dict(
                features=x, targets=y, clean_targets=clean, source_group=identity
            )
    return data, dict(
        laws=laws, observation_noise_variance=noise**2, true_basis=axes[:, :2]
    )
