"""Controlled abstraction with exact budgets and immutable hidden input bits."""
import math

import numpy as np

from ..moment_ndu_risk_20261229.moment_risk import Driver, from_moments

COSTS = (0, 1, 1, 2, 3)
MAX_BUDGET = 3


def backup(values, probabilities, reward, driver):
    values, probabilities = np.asarray(values), np.asarray(probabilities)
    if (values.shape != probabilities.shape or values.ndim != 1
            or not np.isfinite(values).all() or not np.isfinite(probabilities).all()
            or probabilities.min() < 0 or abs(probabilities.sum()-1) > 1e-12):
        raise ValueError("finite utilities and normalized nonnegative law required")
    mean = float(probabilities @ values)
    variance = float(probabilities @ (values-mean)**2)
    return from_moments(mean, variance, driver, reward)


def monotone_coupling(p, q):
    """Quantile coupling on an ordered four-point metric, including zero atoms."""
    p, q = np.asarray(p, dtype=float), np.asarray(q, dtype=float)
    if (p.shape != (4,) or q.shape != (4,) or not np.isfinite(p).all() or not np.isfinite(q).all()
            or min(p.min(), q.min()) < 0 or max(abs(p.sum()-1), abs(q.sum()-1)) > 1e-12):
        raise ValueError("two four-point probability laws required")
    left, right = p.copy(), q.copy()
    plan = np.zeros((4, 4)); i = j = 0
    while i < 4 and j < 4:
        mass = min(left[i], right[j]); plan[i, j] += mass
        left[i] -= mass; right[j] -= mass
        if left[i] == 0:
            i += 1
        if right[j] == 0:
            j += 1
    distance = np.arange(4)[:, None]-np.arange(4)[None, :]
    error = max(abs(plan.sum(1)-p).max(), abs(plan.sum(0)-q).max())
    if error > 2e-12:
        raise ArithmeticError("transport marginal mismatch")
    return math.sqrt(float(np.sum(plan*distance**2))), plan, float(error)


def make_models(horizon, perturbation, seed):
    """Full state=(observed progress, immutable input bit, exact remaining budget)."""
    if horizon not in (1, 2, 4) or perturbation not in (0., .01, .05, .15):
        raise ValueError("predeclared finite qualification model required")
    rng = np.random.default_rng(seed)
    transitions = np.zeros((horizon, 8, 5, 8)); rewards = np.zeros((horizon, 8, 5))
    logits = rng.normal(0, .5, (horizon, 4, 5, 4))
    direction = rng.normal(0, .5, (horizon, 4, 5, 4))
    for time in range(horizon):
        for state in range(8):
            group, bit = divmod(state, 2); sign = 2*bit-1
            for action, cost in enumerate(COSTS):
                score = logits[time, group, action]+sign*perturbation*direction[time, group, action]
                probability = np.exp(score-score.max()); probability /= probability.sum()
                transitions[time, state, action, bit::2] = probability
                rewards[time, state, action] = (-.01*cost-.015*(action == 0)
                    -.02*perturbation*(1+sign*math.cos(group+action+time)))
    terminal = np.array([[-.4+.2*math.cos(math.pi*(s//2)/2)-.03*(MAX_BUDGET-b)
                         +(2*(s % 2)-1)*perturbation for b in range(4)] for s in range(8)])
    compressed_p = transitions.reshape(horizon, 4, 2, 5, 4, 2).sum(-1).mean(2)
    compressed_r = rewards.reshape(horizon, 4, 2, 5).mean(2)
    compressed_g = terminal.reshape(4, 2, 4).mean(1)
    return ((transitions, rewards, terminal), (compressed_p, compressed_r, compressed_g))


def solve(model, driver, fixed_policy=None):
    transitions, rewards, terminal = model
    horizon, states, actions, _ = transitions.shape
    values = np.empty((horizon+1, states, 4)); values[-1] = terminal
    policy = np.zeros((horizon, states, 4), dtype=int)
    residual = 0.
    for time in reversed(range(horizon)):
        for state in range(states):
            for budget in range(4):
                allowed = [a for a, cost in enumerate(COSTS) if cost <= budget]
                if fixed_policy is not None:
                    action = int(fixed_policy[time, state, budget])
                    if action not in allowed:
                        raise ValueError("compressed policy violated exact resource mask")
                    allowed = [action]
                scores = []
                for action in allowed:
                    row = backup(values[time+1, :, budget-COSTS[action]],
                                 transitions[time, state, action], rewards[time, state, action], driver)
                    scores.append(row["value"]); residual = max(residual, row["implicit_residual"])
                winner = int(np.argmax(scores))
                policy[time, state, budget], values[time, state, budget] = allowed[winner], scores[winner]
    return values, policy, residual


def state_lipschitz(values):
    """Exact finite constant for |progress difference|+|budget difference|."""
    points = [(s, b) for s in range(4) for b in range(4)]
    return max(abs(values[s, b]-values[t, c])/(abs(s-t)+abs(b-c))
               for s, b in points for t, c in points if (s, b) != (t, c))


def propagation_bound(full, compressed, abstract_values, driver):
    p, r, terminal = full; q, reward, final = compressed
    horizon = len(p); errors = np.zeros(horizon+1)
    errors[-1] = float(abs(terminal-final.repeat(2, axis=0)).max())
    records = []
    for time in reversed(range(horizon)):
        kernel = max(monotone_coupling(p[time, s, a].reshape(4, 2).sum(1), q[time, s//2, a])[0]
                     for s in range(8) for a in range(5))
        reward_error = float(abs(r[time]-reward[time].repeat(2, axis=0)).max())
        lipschitz = state_lipschitz(abstract_values[time+1])
        local = driver.dt*reward_error+(1+driver.beta*math.sqrt(driver.dt))*lipschitz*kernel
        errors[time] = driver.inverse_lipschitz*(errors[time+1]+local)
        records.append(dict(time=time, successor_lipschitz=lipschitz, kernel_wasserstein2=kernel,
                            reward_error=reward_error, propagated_value_error=float(errors[time])))
    return errors, sorted(records, key=lambda row: row["time"])


def range_admission(driver, bound=2., reward_cost_bound=.1):
    if driver.beta*bound > 1:
        raise ValueError("bounded-range monotonicity not admitted")
    lower_rhs = -bound-driver.dt*reward_cost_bound-driver.beta*driver.dt*(math.sqrt(1+bound**2/(4*driver.dt))-1)
    if driver.h(-bound) > lower_rhs:
        raise ValueError("utility range invariance not admitted")
    return dict(range=[-bound, 0.], beta_times_range=driver.beta*bound,
                h_at_lower=float(driver.h(-bound)), lower_rhs_bound=lower_rhs,
                reward_range=[-reward_cost_bound, 0.], inverse_lipschitz=driver.inverse_lipschitz)
