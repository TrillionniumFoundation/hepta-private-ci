"""Admission proves a finite invariant box; no square roots or model calls."""
from variance_history_types import (
    Action, Band, History, MAX_ACTIONS, MAX_DEPTH, MAX_NODES, MAX_OUTCOMES,
    ONE, Outcome, Problem, Profile, Setup, ZERO, band, event_payoff,
    exact, ident, require, wire,
)


def inside(inner, outer):
    return outer.lo <= inner.lo <= inner.hi <= outer.hi


def admit(problem, arithmetic, journal):
    require(type(problem) is Problem, "Problem required")
    for name in ("objective_id", "epoch_id", "clock_id", "tariff_id", "root"):
        ident(getattr(problem, name), name)
    require(type(problem.information) is str
            and problem.information == "FULL_OBSERVABLE_HISTORY",
            "full observable history declaration required")
    require(type(problem.horizon) is int and 0 <= problem.horizon <= MAX_DEPTH,
            "bounded integer horizon")
    profile = problem.profile
    require(type(profile) is Profile, "Profile required")
    for name in ("beta", "delta", "slope"):
        exact(getattr(profile, name), "profile." + name)
    require(profile.beta >= ZERO, "beta must be nonnegative")
    require(profile.delta > ZERO, "delta must be positive")
    require(profile.slope > ZERO, "affine H slope must be positive")
    band(profile.payoff, "profile.payoff")
    require(type(profile.sqrt_bits) is int and 0 <= profile.sqrt_bits <= 128,
            "integer square-root precision in 0..128")
    span = arithmetic.sub(profile.payoff.hi, profile.payoff.lo)
    require(arithmetic.mul(profile.beta, span) <= ONE,
            "global monotone payoff span exceeded")
    journal["profile"] = {
        "family": "VARIANCE_F_DELTA_AFFINE_H_SUBCLASS",
        "beta": wire(profile.beta), "delta": wire(profile.delta),
        "H_slope": wire(profile.slope), "payoff": wire(profile.payoff),
        "span": wire(span), "sqrt_bits": profile.sqrt_bits}
    require(type(problem.histories) is dict
            and 0 < len(problem.histories) <= MAX_NODES,
            "bounded history dictionary")
    require(problem.root in problem.histories, "root history missing")
    for key, node in problem.histories.items():
        journal["current_history"] = key if type(key) is str else None
        ident(key, "history key")
        require(type(node) is History, "History required")
        require(type(node.prefix) is tuple and len(node.prefix) <= problem.horizon,
                "bounded history prefix")
        for pair in node.prefix:
            require(type(pair) is tuple and len(pair) == 2,
                    "action-observation prefix pair")
            ident(pair[0], "prefix action")
            ident(pair[1], "prefix observation")
        require(type(node.budget) is int and 0 <= node.budget <= 1000000,
                "bounded nonnegative budget")
        band(node.domain, "history domain")
        require(type(node.actions) is tuple and len(node.actions) <= MAX_ACTIONS,
                "bounded action tuple")
        if node.terminal is not None:
            band(node.terminal, "terminal")
            require(inside(node.terminal, node.domain), "terminal outside domain")
            require(node.actions == () and node.baseline is None,
                    "terminal has actions or baseline")
        else:
            require(len(node.actions) > 0, "nonterminal needs actions")
            ident(node.baseline, "baseline")
    require(problem.histories[problem.root].prefix == (), "root prefix is not empty")
    incoming = {key: 0 for key in problem.histories}
    journal["admission_rows"] = []
    for key, node in problem.histories.items():
        journal["current_history"] = key
        labels = set()
        for index, action in enumerate(node.actions):
            row = {"history": key, "action_index": index, "status": "STARTED"}
            journal["admission_rows"].append(row)
            require(type(action) is Action, "Action required")
            ident(action.label, "action label")
            row["action"] = action.label
            require(action.label not in labels, "duplicate action label")
            labels.add(action.label)
            require(type(action.reservation) is int
                    and 0 <= action.reservation <= node.budget,
                    "action reservation outside budget")
            require(type(action.outcomes) is tuple
                    and len(action.outcomes) <= MAX_OUTCOMES,
                    "bounded outcome tuple")
            band(action.rate, "action rate")
            if action.stop is not None:
                band(action.stop, "direct STOP")
                require(action.outcomes == () and action.reservation == 0
                        and action.rate == Band(ZERO, ZERO),
                        "STOP must be a direct zero-clock operator")
                require(inside(action.stop, node.domain), "STOP outside domain")
                row.update({"kind": "STOP", "status": "COMPLETE"})
                continue
            require(len(action.outcomes) > 0, "continue needs outcomes")
            require(len(node.prefix) < problem.horizon, "continue past horizon")
            events, probabilities, payoffs = set(), [], []
            row["outcomes"] = []
            for ordinal, outcome in enumerate(action.outcomes):
                item = {"ordinal": ordinal, "status": "STARTED"}
                row["outcomes"].append(item)
                require(type(outcome) is Outcome, "Outcome required")
                ident(outcome.label, "observation label")
                ident(outcome.child, "child identity")
                item.update({"label": outcome.label, "child": outcome.child})
                require(outcome.label not in events, "duplicate observation")
                events.add(outcome.label)
                require(outcome.child in problem.histories, "child history missing")
                child = problem.histories[outcome.child]
                require(child.prefix == node.prefix + ((action.label, outcome.label),),
                        "full history child identity mismatch")
                require(type(outcome.spent) is int
                        and 0 <= outcome.spent <= action.reservation,
                        "event spending outside reservation")
                require(child.budget == node.budget - outcome.spent,
                        "child budget mismatch")
                for name in ("probability", "discount", "cost"):
                    band(getattr(outcome, name), "event " + name)
                require(ZERO <= outcome.probability.lo
                        <= outcome.probability.hi <= ONE, "probability outside 0..1")
                require(ZERO <= outcome.discount.lo <= outcome.discount.hi <= ONE,
                        "discount outside 0..1")
                require(outcome.cost.lo >= ZERO, "event cost must be nonnegative")
                payoff = event_payoff(outcome, child.domain, arithmetic)
                item["whole_domain_payoff"] = wire(payoff)
                require(inside(payoff, profile.payoff),
                        "declared continuation payoff outside global box")
                incoming[outcome.child] += 1
                payoffs.append(payoff)
                probabilities.append(outcome.probability)
                item.update({"whole_domain_payoff": wire(payoff), "status": "COMPLETE"})
            require(arithmetic.total(p.lo for p in probabilities) <= ONE
                    <= arithmetic.total(p.hi for p in probabilities),
                    "probability box has no unit-mass law")
            lower = arithmetic.add(min(x.lo for x in payoffs),
                                   arithmetic.mul(profile.delta, action.rate.lo))
            upper = arithmetic.add(max(x.hi for x in payoffs),
                                   arithmetic.mul(profile.delta, action.rate.hi))
            image = Band(arithmetic.div(lower, profile.slope),
                         arithmetic.div(upper, profile.slope))
            row["coarse_image"] = wire(image)
            require(inside(image, node.domain), "action image outside declared domain")
            row.update({"coarse_image": wire(image), "kind": "CONTINUE",
                        "status": "COMPLETE"})
        if node.terminal is None:
            require(node.baseline in labels, "baseline action missing")
    require(incoming[problem.root] == 0, "root has a parent")
    require(all(count == 1 for key, count in incoming.items()
                if key != problem.root), "history has missing or multiple parents")
    if problem.setup is not None:
        setup = problem.setup
        require(type(setup) is Setup, "Setup required")
        require(type(setup.stage) is str
                and setup.stage == "BEFORE_COMMON_AFFINE_SETUP_H",
                "unsupported setup payment stage")
        band(setup.common_cost, "common setup cost")
        band(setup.incremental_candidate_cost, "incremental candidate setup cost")
        require(setup.common_cost.lo >= ZERO
                and setup.incremental_candidate_cost.lo >= ZERO,
                "setup costs must be nonnegative")
    order = sorted(problem.histories,
                   key=lambda key: (len(problem.histories[key].prefix), key),
                   reverse=True)
    journal["whole_domain_admitted"] = True
    journal["history_order"] = order
    journal["current_history"] = None
    return order, span
