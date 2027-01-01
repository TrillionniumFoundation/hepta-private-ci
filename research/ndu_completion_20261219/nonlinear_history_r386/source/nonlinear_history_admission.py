"""Independent nonlinear admission; never calls the affine admit() entry."""
from variance_history_types import (
    Action, Band, History, ONE, Outcome, ZERO, band, event_payoff,
    exact, ident, require, wire,
)
from nonlinear_history_types import (
    MAX_ACTIONS, MAX_DEPTH, MAX_HISTORIES, MAX_OUTCOMES,
    NonlinearProblem, NonlinearProfile, NonlinearSetup, inside, validate_h,
)


def admit(problem, arithmetic, h_access, journal):
    require(type(problem) is NonlinearProblem, "NonlinearProblem required")
    for name in ("objective_id", "epoch_id", "clock_id", "tariff_id", "root"):
        ident(getattr(problem, name), name)
    require(type(problem.information) is str
            and problem.information == "FULL_OBSERVABLE_HISTORY",
            "full observable history declaration required")
    require(type(problem.horizon) is int and 0 <= problem.horizon <= MAX_DEPTH,
            "nonlinear bounded integer horizon")
    p = problem.profile
    require(type(p) is NonlinearProfile, "NonlinearProfile required")
    exact(p.beta, "profile.beta")
    exact(p.delta, "profile.delta")
    require(p.beta >= ZERO, "beta must be nonnegative")
    require(p.delta > ZERO, "delta must be positive")
    band(p.payoff, "profile.payoff")
    validate_h(p.h)
    for name, low, high in (
            ("sqrt_bits", 0, 128), ("inverse_bits", 16, 128),
            ("rhs_grid_bits", 32, 256), ("domain_point_bits", 48, 160)):
        value = getattr(p, name)
        require(type(value) is int and low <= value <= high,
                name + ": bounded integer precision")
    span = arithmetic.sub(p.payoff.hi, p.payoff.lo)
    require(arithmetic.mul(p.beta, span) <= ONE,
            "global monotone payoff span exceeded")
    journal["profile"] = dict(
        family="VARIANCE_F_DELTA_DECLARED_LOGCOSH_H", beta=wire(p.beta),
        delta=wire(p.delta), payoff=wire(p.payoff), span=wire(span),
        h_target=p.h.target, h_a=wire(p.h.a), h_b=wire(p.h.b),
        global_H_domain=wire((p.h.domain_low, p.h.domain_high)),
        sqrt_bits=p.sqrt_bits, inverse_bits=p.inverse_bits,
        rhs_grid_bits=p.rhs_grid_bits, domain_point_bits=p.domain_point_bits)
    require(type(problem.histories) is dict
            and 0 < len(problem.histories) <= MAX_HISTORIES,
            "nonlinear bounded history dictionary")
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
                "nonlinear bounded action tuple")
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
    domains, action_rhs = {}, {}
    journal["admission_rows"] = []
    journal["domain_records"] = {}
    for key, node in problem.histories.items():
        journal["current_history"] = key
        labels = set()
        for index, action in enumerate(node.actions):
            row = dict(history=key, action_index=index, status="STARTED", outcomes=[])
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
                    "nonlinear bounded outcome tuple")
            band(action.rate, "action rate")
            if action.stop is not None:
                band(action.stop, "direct STOP")
                require(action.outcomes == () and action.reservation == 0
                        and action.rate == Band(ZERO, ZERO),
                        "STOP must be a direct zero-clock operator")
                require(inside(action.stop, node.domain), "STOP outside domain")
                row.update(kind="STOP", status="COMPLETE")
                continue
            require(len(action.outcomes) > 0, "continue needs outcomes")
            require(len(node.prefix) < problem.horizon, "continue past horizon")
            events, probabilities, payoffs = set(), [], []
            for ordinal, outcome in enumerate(action.outcomes):
                item = dict(ordinal=ordinal, status="STARTED")
                row["outcomes"].append(item)
                require(type(outcome) is Outcome, "Outcome required")
                ident(outcome.label, "observation label")
                ident(outcome.child, "child identity")
                item.update(label=outcome.label, child=outcome.child)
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
                require(ZERO <= outcome.probability.lo <= outcome.probability.hi <= ONE,
                        "probability outside 0..1")
                require(ZERO <= outcome.discount.lo <= outcome.discount.hi <= ONE,
                        "discount outside 0..1")
                require(outcome.cost.lo >= ZERO, "event cost must be nonnegative")
                payoff = event_payoff(outcome, child.domain, arithmetic)
                item["whole_domain_payoff"] = wire(payoff)
                require(inside(payoff, p.payoff),
                        "declared continuation payoff outside global box")
                incoming[outcome.child] += 1
                payoffs.append(payoff)
                probabilities.append(outcome.probability)
                item["status"] = "COMPLETE"
            require(arithmetic.total(q.lo for q in probabilities) <= ONE
                    <= arithmetic.total(q.hi for q in probabilities),
                    "probability box has no unit-mass law")
            rhs = Band(arithmetic.add(min(y.lo for y in payoffs),
                                      arithmetic.mul(p.delta, action.rate.lo)),
                       arithmetic.add(max(y.hi for y in payoffs),
                                      arithmetic.mul(p.delta, action.rate.hi)))
            row["coarse_exact_rhs"] = wire(rhs)
            if key not in domains:
                domains[key] = h_access.domain(node.domain, key + ".DOMAIN")
                d = domains[key]
                journal["domain_records"][key] = dict(
                    domain=wire(d["domain"]), lower_h=wire(d["lower_h"]),
                    upper_h=wire(d["upper_h"]), slopes=wire(d["slopes"]))
            compressed = h_access.certify_rhs(rhs, domains[key],
                                             key + "." + action.label)
            action_rhs[(key, action.label)] = compressed
            row.update(coarse_compressed_rhs=wire(compressed), kind="CONTINUE",
                       status="COMPLETE")
        if node.terminal is None:
            require(node.baseline in labels, "baseline action missing")
    require(incoming[problem.root] == 0, "root has a parent")
    require(all(count == 1 for key, count in incoming.items() if key != problem.root),
            "history has missing or multiple parents")
    setup_record = None
    if problem.setup is not None:
        setup = problem.setup
        require(type(setup) is NonlinearSetup, "NonlinearSetup required")
        require(type(setup.stage) is str
                and setup.stage == "BEFORE_COMMON_LOGCOSH_SETUP_H",
                "unsupported nonlinear setup payment stage")
        for name in ("common_cost", "incremental_candidate_cost", "common_rate", "domain"):
            band(getattr(setup, name), "setup." + name)
        require(setup.common_cost.lo >= ZERO
                and setup.incremental_candidate_cost.lo >= ZERO,
                "setup costs must be nonnegative")
        root = problem.histories[problem.root].domain
        low = arithmetic.add(arithmetic.sub(arithmetic.sub(
            root.lo, setup.common_cost.hi), setup.incremental_candidate_cost.hi),
            arithmetic.mul(p.delta, setup.common_rate.lo))
        high = arithmetic.add(arithmetic.sub(root.hi, setup.common_cost.lo),
                              arithmetic.mul(p.delta, setup.common_rate.hi))
        setup_record = h_access.domain(setup.domain, "SETUP.DOMAIN")
        setup_record["coarse"] = h_access.certify_rhs(
            Band(low, high), setup_record, "SETUP")
        journal["setup_admission"] = dict(
            coarse_exact_rhs=wire(Band(low, high)),
            coarse_compressed_rhs=wire(setup_record["coarse"]),
            domain=wire(setup.domain), slopes=wire(setup_record["slopes"]),
            lower_h=wire(setup_record["lower_h"]), upper_h=wire(setup_record["upper_h"]))
    order = sorted(problem.histories,
                   key=lambda key: (len(problem.histories[key].prefix), key),
                   reverse=True)
    journal.update(whole_domain_admitted=True, history_order=order, current_history=None)
    return order, span, domains, action_rhs, setup_record
