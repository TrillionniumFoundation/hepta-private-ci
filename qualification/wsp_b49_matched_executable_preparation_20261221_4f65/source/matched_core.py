"""Shared numerical core; the reviewed worker is the sole scientific entry.

Both arms
minimize the same frozen interval squared-distance loss on the same 2,271 rows.
The direct arm uses a conic numerical solver, with zero neural backpropagation;
it is not claimed to use zero derivative arithmetic inside that solver.
"""

from dataclasses import dataclass
from fractions import Fraction
import math


def require(condition, message):
    if not condition:
        raise ValueError(message)


def directed_float(value, *, upward):
    """One directed conversion of an exact finite rational to binary64."""
    value = Fraction(value)
    result = float(value)
    require(math.isfinite(result), "finite binary64 endpoint required")
    actual = Fraction.from_float(result)
    if (actual < value) if upward else (actual > value):
        result = math.nextafter(result, math.inf if upward else -math.inf)
    actual = Fraction.from_float(result)
    require(actual >= value if upward else actual <= value, "directed endpoint")
    return result


@dataclass(frozen=True)
class Problem:
    """All arrays are immutable, separately pinned F64 input artifacts.

    H: 2271 x 49; lower/upper: 2271; start/center/box_lo/box_hi: 49.
    radius is a single frozen F64 value, shared by both continuous algorithms.
    The final original full196/R4 and exact F32 box checks are separate gates.
    """

    H: object
    lower: object
    upper: object
    start: object
    center: object
    box_lo: object
    box_hi: object
    radius: float


def validate(problem, np):
    require(problem.H.ndim == 2, "matrix")
    n, d = problem.H.shape
    require(n > 0 and d > 0, "nonempty numerical problem")
    require(problem.lower.shape == problem.upper.shape == (n,), "row bounds")
    for value in (problem.start, problem.center, problem.box_lo, problem.box_hi):
        require(value.shape == (d,), "complete coordinate vector")
    for value in (problem.H, problem.lower, problem.upper, problem.start,
                  problem.center, problem.box_lo, problem.box_hi):
        require(value.dtype == np.dtype("<f8"), "frozen little-endian F64")
        require(value.flags.c_contiguous and not value.flags.writeable,
                "immutable contiguous shared inputs")
        require(bool(np.isfinite(value).all()), "finite shared input")
    require(bool((problem.lower <= problem.upper).all()), "nonempty old intervals")
    require(bool((problem.box_lo <= problem.box_hi).all()), "nonempty stored box")
    require(math.isfinite(problem.radius) and problem.radius >= 0, "shared radius")
    require(bool((problem.start >= problem.box_lo).all()) and
            bool((problem.start <= problem.box_hi).all()), "same original BP4 start")


def numpy_loss(problem, parameters, np):
    """A scalar surrogate evaluation, never an actual original-policy head."""
    z = problem.H @ parameters
    low = np.maximum(problem.lower - z, 0.0)
    high = np.maximum(z - problem.upper, 0.0)
    return float((low @ low + high @ high) / (2 * len(z)))


def exact_stored_loss(H_rows, lower, upper, stored_b49):
    """One exact same-objective evaluation on saved, already-created endpoints.

    Inputs must be exact Fractions decoded from the pinned common F64 arrays
    and saved F32 words. This function neither selects nor repairs a candidate.
    """
    require(len(H_rows) == len(lower) == len(upper) == 2271, "full frozen support")
    require(len(stored_b49) == 49, "complete B49 endpoint")
    total = Fraction(0)
    for row, lo, hi in zip(H_rows, lower, upper, strict=True):
        require(len(row) == 49 and lo <= hi, "exact row identity/interval")
        z = sum((a * b for a, b in zip(row, stored_b49, strict=True)), Fraction(0))
        total += max(Fraction(0), lo - z) ** 2 + max(Fraction(0), z - hi) ** 2
    return total / (2 * 2271)


def compile_conic(problem, np, sparse, clarabel):
    """Literal epigraph QP+SOC for the identical interval-loss objective.

    x=(b,u,v); u >= lower-Hb, v >= Hb-upper, u/v >=0.
    Solver raw objective is (||u||^2+||v||^2)/2 = N*common_loss.
    This exact positive scaling avoids rounding 1/N into a new coefficient;
    it changes no minimizer. No extra regularizer or tie objective is added.
    """
    validate(problem, np)
    n, d = problem.H.shape
    H = sparse.csc_matrix(problem.H)
    I = sparse.eye(n, format="csc")
    J = sparse.eye(d, format="csc")
    Znn = sparse.csc_matrix((n, n))
    Znd = sparse.csc_matrix((n, d))
    Zdn = sparse.csc_matrix((d, n))
    blocks = [
        sparse.hstack((-H, -I, Znn)),
        sparse.hstack((H, Znn, -I)),
        sparse.hstack((Znd, -I, Znn)),
        sparse.hstack((Znd, Znn, -I)),
        sparse.hstack((J, Zdn, Zdn)),
        sparse.hstack((-J, Zdn, Zdn)),
    ]
    rhs = np.concatenate((-problem.lower, problem.upper, np.zeros(2 * n),
                          problem.box_hi, -problem.box_lo))
    # Clarabel A*x+s=rhs: SOC slack is [radius, b-center].
    soc = sparse.vstack((sparse.csc_matrix((1, d + 2 * n)),
                         sparse.hstack((-J, Zdn, Zdn))), format="csc")
    A = sparse.vstack((*blocks, soc), format="csc")
    rhs = np.concatenate((rhs, [problem.radius], -problem.center))
    P = sparse.diags(np.r_[np.zeros(d), np.ones(2 * n)], format="csc")
    q = np.zeros(d + 2 * n)
    cones = [clarabel.NonnegativeConeT(4 * n + 2 * d),
             clarabel.SecondOrderConeT(d + 1)]
    return P, q, A, rhs, cones


def direct_once(problem, np, sparse, clarabel, ledger, settings_values, state):
    """One solve. Persist call intents, retain in-memory progress, never retry."""
    args = compile_conic(problem, np, sparse, clarabel)
    settings = clarabel.DefaultSettings()
    for name, value in settings_values.items():
        setattr(settings, name, value)
    state["settings_repr"] = str(settings)
    require(state.get("expected_settings_repr") == str(settings), "all solver settings admitted before construction")
    ledger("conic_construction_started", {"maximum_constructions": 1})
    solver = clarabel.DefaultSolver(*args, settings)
    ledger("conic_construction_completed", {})
    ledger("conic_solve_started", {"maximum_solves": 1})
    solution = solver.solve()
    state["solution"] = solution
    ledger("conic_solve_completed", {"status": str(solution.status),
                                      "iterations": solution.iterations})
    # Save the entire solution/status even when there is no accepted endpoint.
    if str(solution.status) != "Solved":
        return None, solution
    parameters = np.array(solution.x[:problem.H.shape[1]], dtype="<f8")
    require(bool(np.isfinite(parameters).all()), "finite sole conic endpoint")
    return parameters, solution


def project_common_domain(proposal, problem, np, ledger):
    """Fixed 64-step numeric projection; not an exact trajectory certificate."""
    ledger("projection_started", {})
    lo, hi, center = problem.box_lo, problem.box_hi, problem.center
    nearest = np.clip(center, lo, hi)
    radius2 = problem.radius * problem.radius
    def feasible(point):
        delta = point - center
        ledger("projection_norm_started", {})
        value = float(delta @ delta)
        ledger("projection_norm_completed", {})
        require(math.isfinite(value), "finite projection norm")
        return value <= radius2
    require(feasible(nearest), "numeric center-to-box feasibility")
    result = np.clip(proposal, lo, hi)
    if not feasible(result):
        result, left, right = nearest, 0.0, 1.0
        direction = proposal - center
        for _ in range(64):
            middle = (left + right) / 2.0
            point = np.clip(center + middle * direction, lo, hi)
            if feasible(point):
                result, left = point, middle
            else:
                right = middle
    ledger("projection_completed", {})
    return result


def torch_interval_loss(H, lower, upper, b, torch):
    """The exact same formula used by training and synthetic derivative checks."""
    z = H @ b
    return (torch.relu(lower-z).square().sum() + torch.relu(z-upper).square().sum()) / (2*len(lower))


def bp_once(problem, np, torch, ledger, state, *, steps=1000):
    """One CPU autograd trajectory; scientific wrapper freezes 1000 updates.

    Synthetic functional qualification can use a separately frozen tiny shape
    and step count. This core never reads scientific inputs or saves candidates.
    """
    validate(problem, np)
    require(torch.get_num_threads() == 1, "frozen single-thread Torch")
    H, lower, upper = (torch.tensor(x.copy(), dtype=torch.float64, device="cpu")
                       for x in (problem.H, problem.lower, problem.upper))
    b = torch.tensor(problem.start.copy(), dtype=torch.float64, requires_grad=True)
    optimizer = torch.optim.Adam([b], lr=0.001, betas=(0.9, 0.999), eps=1e-8,
                                 weight_decay=0, foreach=False, fused=False)
    trace = []
    state.update(parameters=b, optimizer=optimizer, trace=trace)
    for step in range(1, steps + 1):
        ledger("bp_step_started", {"step": step})
        optimizer.zero_grad(set_to_none=True)
        ledger("surrogate_forward_started", {"step": step})
        loss = torch_interval_loss(H, lower, upper, b, torch)
        require(bool(torch.isfinite(loss)), "finite shared interval loss")
        trace.append({"step": step, "loss_before_update": float(loss.detach())})
        ledger("surrogate_forward_completed", {"step": step})
        ledger("neural_backward_started", {"step": step})
        loss.backward()
        ledger("neural_backward_completed", {"step": step})
        require(bool(torch.isfinite(b.grad).all()), "finite shared-loss gradient")
        ledger("adam_update_started", {"step": step})
        optimizer.step()
        ledger("adam_update_completed", {"step": step})
        proposal = b.detach().numpy().copy()
        projected = project_common_domain(proposal, problem, np, ledger)
        with torch.no_grad():
            b.copy_(torch.from_numpy(projected))
        ledger("bp_step_completed", {"step": step})
    # No best-iterate selection, no continuation, no gradient resumption.
    parameters = b.detach().numpy().astype("<f8", copy=True)
    ledger("surrogate_forward_started", {"final_iterate": steps})
    with torch.no_grad():
        final_loss = torch_interval_loss(H, lower, upper, b, torch)
    require(bool(torch.isfinite(final_loss)), "finite final shared loss")
    ledger("surrogate_forward_completed", {"final_iterate": steps})
    trace.append({"final_iterate": steps, "loss": float(final_loss)})
    return parameters, trace


if __name__ == "__main__":
    raise SystemExit("No direct entry: use a reviewed, frozen one-shot protocol")
