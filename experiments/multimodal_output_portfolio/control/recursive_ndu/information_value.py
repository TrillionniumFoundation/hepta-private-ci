#!/usr/bin/env python3
"""Finite information-value references for a fixed terminal payoff table.

A signal changes the belief, not the actions or the payoff function. Generation
that changes the payoff-relevant state needs that state in the hidden variable.
These float64 calculations are not outward-rounded certificates. Calibration,
query cost, and the cost of evaluating this reference are external assumptions.
"""
import math

from belief_robustness import certainty_equivalent as ce, sensitivity_bound


def _probability(values):
    p = tuple(float(x) for x in values)
    if not p or len(p) > 4096 or any(not math.isfinite(x) or x < 0 for x in p):
        raise ValueError("invalid probability vector")
    total = math.fsum(p)
    if abs(total-1.) > 2e-12:
        raise ValueError("probability mass differs from one")
    return tuple(x/total for x in p)


def _nonnegative(x, name):
    x = float(x)
    if not math.isfinite(x) or x < 0:
        raise ValueError("invalid "+name)
    return x


def _phi(x):
    """(1+x)log(1+x)-x, with stable nonnegative small-deviation series."""
    if x == -1:
        return 1.
    if abs(x) <= 1e-4:
        return math.fsum((-1.)**n*x**n/(n*(n-1)) for n in range(2, 10))
    return (1+x)*math.log1p(x)-x


def signal_statistics(prior, kernel):
    """Kernel[h][z] is a known population signal law, not an estimated posterior."""
    p = _probability(prior)
    k = tuple(_probability(row) for row in kernel)
    if len(k) != len(p) or len({len(row) for row in k}) != 1:
        raise ValueError("signal kernel shape mismatch")
    if any(p[h] > 0 and k[h][z] > 0 and p[h]*k[h][z] == 0
           for h in range(len(p)) for z in range(len(k[0]))):
        raise ValueError("positive joint mass underflows the numeric profile")
    active, mass, posterior = [], [], []
    for z in range(len(k[0])):
        m = math.fsum(p[h]*k[h][z] for h in range(len(p)))
        if m == 0:
            continue
        active.append(z)
        mass.append(m)
        posterior.append(_probability(p[h]*k[h][z]/m for h in range(len(p))))
    mass = _probability(mass)
    delta = tuple(.5*math.fsum(abs(a-b) for a, b in zip(row, p)) for row in posterior)
    # KL(P_HZ || P_H x P_Z) via the nonnegative f-divergence form.
    terms = []
    for h, weight in enumerate(p):
        if weight == 0:
            continue
        for z, mz in zip(active, mass):
            khz = k[h][z]
            if khz == 0:
                term = weight*mz
            elif abs(khz-mz) <= 1e-4*mz:
                term = weight*mz*_phi((khz-mz)/mz)
            else:
                joint = weight*khz
                term = joint*(math.log(khz)-math.log(mz))-joint+weight*mz
            terms.append(max(0., term))
    information = max(0., math.fsum(terms))
    return dict(prior=p, kernel=k, active_signals=tuple(active), signal_probability=mass,
                posterior=tuple(posterior), posterior_tv=delta,
                mean_posterior_tv=math.fsum(w*d for w, d in zip(mass, delta)),
                mutual_information_nats=information)


def _payoffs(utilities, p):
    u = tuple(tuple(float(x) for x in row) for row in utilities)
    if not u or len(u) > 128 or any(len(row) != len(p) for row in u):
        raise ValueError("invalid action/hidden-state payoff shape")
    if any(not math.isfinite(x) for row in u for x in row):
        raise ValueError("nonfinite payoff")
    return u


def _conditional(u, stats, eta):
    return tuple(tuple(ce(row, belief, eta) for row in u) for belief in stats["posterior"])


def _tilt(mass, baseline, eta):
    anchor = min(baseline)
    weight = [p*math.exp(-eta*(v-anchor)) for p, v in zip(mass, baseline)]
    total = math.fsum(weight)
    return tuple(x/total for x in weight)


def baseline_moment_bound(lower, upper, baseline_value, eta, mean_tv):
    """A tighter information bound using the known best constant-action value."""
    lower, upper, baseline_value = float(lower), float(upper), float(baseline_value)
    eta = _nonnegative(eta, "eta")
    mean_tv = float(mean_tv)
    if (not all(math.isfinite(x) for x in (lower, upper, baseline_value, mean_tv))
            or upper < lower or not 0 <= mean_tv <= 1
            or baseline_value < lower-2e-12 or baseline_value > upper+2e-12):
        raise ValueError("invalid moment-bound inputs")
    span = upper-lower
    cap = max(0., upper-baseline_value)
    if eta == 0:
        return min(cap, span*mean_tv)
    if not math.isfinite(eta*span):
        raise ValueError("scaled payoff range outside the numeric profile")
    if mean_tv == 0 or span == 0:
        return 0.
    m0 = math.exp(-eta*(baseline_value-lower))
    decrement = -math.expm1(-eta*span)*mean_tv
    if m0 == 0 or decrement >= m0:
        return cap
    return min(cap, -math.log1p(-decrement/m0)/eta)


def known_signal_value(utilities, prior, kernel, eta, query_cost=0., numeric_guard=2e-12):
    """Common-eta exact finite decision model and sufficient rejection bounds.

    All actions remain available after the signal. For a paid query that also
    shrinks its feasible set, this relaxed model is still an optimistic bound.
    The guard is a declared numerical allowance, not a proven rounding bound.
    """
    eta = _nonnegative(eta, "eta")
    fee = _nonnegative(query_cost, "query cost")
    guard = _nonnegative(numeric_guard, "numeric guard")
    stats = signal_statistics(prior, kernel)
    u = _payoffs(utilities, stats["prior"])
    p, mass = stats["prior"], stats["signal_probability"]
    if len(u)*len(p)*len(mass) > 1000000:
        raise ValueError("finite reference problem too large")
    prior_values = tuple(ce(row, p, eta) for row in u)
    baseline_action = max(range(len(u)), key=lambda a: prior_values[a])
    baseline = prior_values[baseline_action]
    conditional = _conditional(u, stats, eta)
    actions = tuple(max(range(len(u)), key=lambda a: row[a]) for row in conditional)
    best = tuple(row[a] for row, a in zip(conditional, actions))
    base_by_signal = tuple(row[baseline_action] for row in conditional)
    observed = ce(best, mass, eta)
    ignored = ce(base_by_signal, mass, eta)
    gains = tuple(a-b for a, b in zip(best, base_by_signal))
    tilted_mass = _tilt(mass, base_by_signal, eta)
    gain_via_tilt = ce(gains, tilted_mass, eta)
    lower, upper = min(min(row) for row in u), max(max(row) for row in u)
    span = upper-lower
    perfect = ce(tuple(max(row[h] for row in u) for h in range(len(p))), p, eta)
    perfect_bound = max(0., perfect-baseline)
    dbar = min(1., stats["mean_posterior_tv"])
    joint_tv_bound = sensitivity_bound(span, eta, dbar)
    moment_bound = baseline_moment_bound(lower, upper, baseline, eta, dbar)
    mi_radius = min(1., math.sqrt(stats["mutual_information_nats"]/2))
    mi_bound = sensitivity_bound(span, eta, mi_radius)
    # A conditional action margin bound; random baseline uses the tilted law.
    margins = tuple(baseline-v for v in prior_values)
    advantage_caps = tuple(max(u[a][h]-u[baseline_action][h] for h in range(len(p)))
                           for a in range(len(u)))
    conditional_caps = []
    for delta in stats["posterior_tv"]:
        change = 2*sensitivity_bound(span, eta, min(1., delta))
        cap = max(0., max(min(change-margins[a], advantage_caps[a])
                         for a in range(len(u))))
        conditional_caps.append(cap)
    margin_bound = max(0., ce(conditional_caps, tilted_mass, eta))
    # Exponential-loss pair margins: a stronger sufficient no-action-change check.
    losses = tuple(tuple(-x if eta == 0 else math.exp(-eta*(x-lower)) for x in row)
                   for row in u)
    loss_margins, loss_ranges = [], []
    for a in range(len(u)):
        differences = tuple(losses[a][h]-losses[baseline_action][h] for h in range(len(p)))
        loss_margins.append(math.fsum(w*d for w, d in zip(p, differences)))
        loss_ranges.append(max(differences)-min(differences))
    dominance = tuple(all(u[baseline_action][h] >= u[a][h] for h in range(len(p)))
                      for a in range(len(u)))
    strict_margin_sufficient = tuple(all(
        dominance[a] or loss_margins[a]-loss_ranges[a]*delta > guard
        for a in range(len(u)) if a != baseline_action)
        for delta in stats["posterior_tv"])
    bound = min(perfect_bound, joint_tv_bound, moment_bound, mi_bound, margin_bound)
    flat_u, flat_p = [], []
    for row, action, mz in zip(stats["posterior"], actions, mass):
        flat_u.extend(u[action])
        flat_p.extend(mz*x for x in row)
    return dict(
        eta=eta, query_cost=fee, prior_values=prior_values,
        baseline_action=baseline_action, baseline_value=baseline,
        signal_value=observed, ignore_signal_value=ignored,
        information_value=observed-baseline, net_information_value=observed-baseline-fee,
        signal_actions=actions, conditional_values=conditional,
        conditional_improvements=gains, tilted_signal_probability=tilted_mass,
        gain_via_tilted_identity=gain_via_tilt,
        flat_selected_policy_value=ce(flat_u, flat_p, eta),
        conditional_margin_caps=tuple(conditional_caps),
        prior_loss_margins=tuple(loss_margins), paired_loss_ranges=tuple(loss_ranges),
        strict_margin_sufficient_by_signal=strict_margin_sufficient,
        bounds=dict(perfect_information=perfect_bound, joint_tv=joint_tv_bound,
                    baseline_moment=moment_bound, mutual_information=mi_bound,
                    tilted_action_margin=margin_bound),
        gain_upper_bound=bound,
        reject_under_known_model_and_numeric_allowance=bound+guard <= fee,
        numerical_allowance=guard,
        belief_error_calibrated=False,
        **stats)


def information_tree_value(utilities, prior, kernel, eta_signal, eta_terminal, query_cost=0.):
    """Separate action adaptation from information-resolution preference effects."""
    es = _nonnegative(eta_signal, "signal eta")
    et = _nonnegative(eta_terminal, "terminal eta")
    fee = _nonnegative(query_cost, "query cost")
    stats = signal_statistics(prior, kernel)
    u = _payoffs(utilities, stats["prior"])
    conditional = _conditional(u, stats, et)
    no_signal = max(ce(row, stats["prior"], et) for row in u)
    ignore_each = tuple(ce(tuple(row[a] for row in conditional),
                           stats["signal_probability"], es) for a in range(len(u)))
    ignore = max(ignore_each)
    adapt = ce(tuple(max(row) for row in conditional), stats["signal_probability"], es)
    return dict(no_signal_value=no_signal, ignore_revealed_signal_value=ignore,
                adapt_to_signal_value=adapt, action_adaptation_value=adapt-ignore,
                information_tree_revaluation=ignore-no_signal,
                total_information_value=adapt-no_signal, paid_gain=adapt-no_signal-fee,
                eta_signal=es, eta_terminal=et, query_cost=fee)


def rejection_with_external_errors(nominal_gain_upper, observe_error_upper,
                                    baseline_error_upper, query_cost, numeric_guard=2e-12):
    """Logical implication only; this function does not calibrate supplied errors."""
    values = tuple(_nonnegative(x, name) for x, name in zip(
        (nominal_gain_upper, observe_error_upper, baseline_error_upper, query_cost, numeric_guard),
        ("nominal bound", "observe error", "baseline error", "query fee", "numeric guard")))
    nominal, observe_error, base_error, fee, guard = values
    net_upper = nominal+observe_error+base_error-fee
    return dict(net_gain_upper_bound=net_upper,
                reject_under_supplied_assumptions=net_upper+guard <= 0,
                error_bounds_require_external_population_validation=True,
                numeric_allowance_is_not_a_rounding_proof=True)

