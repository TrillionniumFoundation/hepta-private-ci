"""Independent finite count/phase CTMC; saturation does not stop phase jumps."""
import math
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import expm_multiply


def state_index(n0, n1, phase, cap):
    return ((n0 * (cap + 1) + n1) * 4) + phase


def count_generator(hazards, cap, *, freeze_at_cap=False):
    """Columns act on probability vectors. freeze_at_cap is a negative control."""
    hazards = np.asarray(hazards, dtype=np.float64)
    if (isinstance(cap, bool) or not isinstance(cap, int) or cap < 1
            or hazards.shape != (4, 2) or not np.isfinite(hazards).all()
            or np.any(hazards < 0) or np.any(hazards > 1)):
        raise ValueError("positive count cap and finite 4x2 hazard table required")
    size = 4 * (cap + 1) ** 2
    rows, cols, data = [], [], []
    for n0 in range(cap + 1):
        for n1 in range(cap + 1):
            counts = (n0, n1)
            for phase in range(4):
                source = state_index(n0, n1, phase, cap)
                total = 0.
                for cell in range(2):
                    if freeze_at_cap and counts[cell] == cap:
                        continue
                    ready = bool(phase & (1 << cell))
                    rate = float(hazards[phase, cell]) if ready else .5
                    if rate == 0.:
                        continue
                    target_counts = list(counts)
                    if ready:
                        target_counts[cell] = min(cap, counts[cell] + 1)
                    target_phase = phase ^ (1 << cell)
                    target = state_index(*target_counts, target_phase, cap)
                    rows.append(target); cols.append(source); data.append(rate)
                    total += rate
                rows.append(source); cols.append(source); data.append(-total)
    result = coo_matrix((data, (rows, cols)), shape=(size, size)).tocsr()
    if np.max(np.abs(np.asarray(result.sum(axis=0)).ravel())) > 1e-14:
        raise ArithmeticError("count reference does not conserve total mass")
    return result


def count_law(segments, initial, cap=8, *, freeze_at_cap=False):
    initial = np.asarray(initial, dtype=np.float64)
    if (initial.shape != (4,) or not np.isfinite(initial).all()
            or np.any(initial < 0) or abs(math.fsum(initial) - 1.) > 1e-14):
        raise ValueError("finite initial joint phase distribution required")
    probability = np.zeros(4 * (cap + 1) ** 2)
    probability[:4] = initial
    diagnostics = []
    for duration, hazards in segments:
        if not math.isfinite(duration) or duration < 0:
            raise ValueError("finite nonnegative segment duration required")
        generator = count_generator(hazards, cap, freeze_at_cap=freeze_at_cap)
        if duration:
            probability = expm_multiply(duration * generator, probability,
                                        traceA=duration * float(generator.diagonal().sum()))
        diagnostics.append(dict(duration=duration, mass=float(probability.sum()),
                                minimum_probability=float(probability.min())))
    if (not np.isfinite(probability).all() or probability.min() < -2e-12
            or abs(float(probability.sum()) - 1.) > 2e-12):
        raise FloatingPointError("count law outside stated numerical tolerances")
    counts = np.array([(i, j) for i in range(cap + 1) for j in range(cap + 1)
                       for phase in range(4)], dtype=np.int64)
    phases = np.tile(np.arange(4), (cap + 1) ** 2)
    return dict(probability=probability, counts=counts, phases=phases, cap=cap,
                diagnostics=diagnostics, freeze_at_cap=freeze_at_cap)


def payoff_moments(law, eta, weights):
    probability, counts = law["probability"], law["counts"]
    eta, weights = np.asarray(eta), np.asarray(weights)
    components = -np.expm1(-counts * eta)
    payoff = components @ weights
    mean = float(probability @ payoff)
    second = float(probability @ np.square(payoff))
    variance = max(0., second - mean * mean)
    tail = [float(probability[counts[:, i] == law["cap"]].sum()) for i in range(2)]
    epsilon = float(np.dot(weights * np.exp(-eta * law["cap"]), tail))
    return dict(mean=mean, second_moment=second, variance=variance,
                payoff_interval=[0., 1.], tail_probabilities=tail, tail_bound=epsilon,
                cap=law["cap"], mass=float(probability.sum()))
