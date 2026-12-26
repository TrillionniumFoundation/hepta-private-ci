"""Finite terminal-entropic control over genuinely visible observations.

Integrates a fixed joint target/payoff table, rather than estimating a posterior.
Hidden simulator innovations are not observations. Each payoff describes the
complete required output, with fees charged once on each actual path. General
recursive NDU requires a different Bellman operator.
"""
from dataclasses import dataclass
from math import exp, fsum, isfinite, log


def probability_vector(values, *, name="probabilities"):
    values = tuple(float(x) for x in values)
    if (not values or any(not isfinite(x) or x < 0 for x in values)
            or abs(fsum(values) - 1.0) > 2e-14):
        raise ValueError(name + " must be a finite normalized probability vector")
    return values


def log_sum_exp(terms):
    terms = tuple(terms)
    if not terms or not all(isfinite(x) for x in terms):
        raise ValueError("positive finite supported terms required")
    top = max(terms)
    return top + log(fsum(exp(x - top) for x in terms))


@dataclass(frozen=True)
class ObservationChannel:
    """Rows are P(visible observation | target); duplicate atoms are summed."""
    name: str
    observations: tuple
    likelihood: tuple
    fee: float
    resource_units: int

    def __post_init__(self):
        observations = tuple(self.observations)
        if (not isinstance(self.name, str) or not self.name
                or not observations or any(not isinstance(x, str) or not x for x in observations)
                or len(set(observations)) != len(observations)):
            raise ValueError("nonempty unique visible observation names required")
        rows = tuple(probability_vector(row, name="channel row") for row in self.likelihood)
        if not rows or any(len(row) != len(observations) for row in rows):
            raise ValueError("one complete observation row per target required")
        if (not isfinite(self.fee) or self.fee < 0
                or type(self.resource_units) is not int or self.resource_units < 1):
            raise ValueError("finite nonnegative fee and positive integer resource cost required")
        object.__setattr__(self, "observations", observations)
        object.__setattr__(self, "likelihood", rows)

    @classmethod
    def from_atoms(cls, name, rows, *, fee, resource_units):
        """Group hidden atoms by the caller's physically visible payload class."""
        rows = tuple(tuple(row) for row in rows)
        names = []
        for row in rows:
            for visible, mass in row:
                if not isinstance(visible, str) or not visible or not isfinite(mass) or mass < 0:
                    raise ValueError("valid visible class and nonnegative finite atom mass required")
                if visible not in names:
                    names.append(visible)
        likelihood = tuple(tuple(fsum(mass for visible, mass in row if visible == label)
                                 for label in names) for row in rows)
        return cls(name, tuple(names), likelihood, fee, resource_units)

    def outcomes(self, prior):
        """Return positive-probability visible classes and their posteriors."""
        prior = probability_vector(prior, name="prior")
        if len(prior) != len(self.likelihood):
            raise ValueError("prior and target-state dimensions differ")
        result = []
        for j, observation in enumerate(self.observations):
            joint = tuple(prior[y] * self.likelihood[y][j] for y in range(len(prior)))
            mass = fsum(joint)
            if mass > 0:
                posterior = probability_vector((x / mass for x in joint), name="posterior")
                result.append((observation, mass, posterior))
        if abs(fsum(x[1] for x in result) - 1.0) > 4e-14:
            raise ArithmeticError("visible joint law lost probability mass")
        return tuple(result)

    def condition(self, prior, observation):
        for visible, mass, posterior in self.outcomes(prior):
            if visible == observation:
                return mass, posterior
        raise ValueError("observation impossible or absent from declared visible law")


@dataclass(frozen=True)
class TerminalProfile:
    """Externally fixed complete-output rewards, one row per decision."""
    decisions: tuple
    rewards: tuple
    eta: float
    decoder_fee: float
    decoder_units: int

    def __post_init__(self):
        decisions = tuple(self.decisions)
        rewards = tuple(tuple(float(x) for x in row) for row in self.rewards)
        if (not decisions or any(not isinstance(x, str) or not x for x in decisions)
                or len(set(decisions)) != len(decisions) or len(rewards) != len(decisions)
                or not rewards[0] or any(len(row) != len(rewards[0]) for row in rewards)
                or not all(isfinite(x) for row in rewards for x in row)):
            raise ValueError("unique decisions and complete finite payoff table required")
        if (not isfinite(self.eta) or self.eta <= 0 or not isfinite(self.decoder_fee)
                or self.decoder_fee < 0 or type(self.decoder_units) is not int or self.decoder_units < 1):
            raise ValueError("positive risk sensitivity and valid decoder costs required")
        object.__setattr__(self, "decisions", decisions)
        object.__setattr__(self, "rewards", rewards)


@dataclass(frozen=True)
class Plan:
    action: str
    log_moment: float
    belief: tuple
    children: tuple = ()

    def to_dict(self, eta):
        return {"action": self.action, "certainty_equivalent": -self.log_moment / eta,
                "belief": list(self.belief),
                "children": [{"observation": visible, "probability": mass,
                              "plan": child.to_dict(eta)} for visible, mass, child in self.children]}


def solve(prior, terminal, channels, *, horizon, budget, max_nodes=100000):
    """Backward induction with decoder reserve and a hard search-node limit.

    Exhaustion raises rather than returning a partial optimum. This is a
    floating-point reference, not a rounding/model-error bound. STOP wins an
    exact tie. Observation fees are known, not unseen-target-dependent.
    """
    prior, channels = probability_vector(prior, name="prior"), tuple(channels)
    if (type(horizon) is not int or not 0 <= horizon <= 8
            or type(budget) is not int or budget < terminal.decoder_units
            or type(max_nodes) is not int or max_nodes < 1):
        raise ValueError("bounded integer horizon, sufficient budget, positive node limit required")
    if (len(prior) != len(terminal.rewards[0]) or len({c.name for c in channels}) != len(channels)
            or any(len(c.likelihood) != len(prior) for c in channels)):
        raise ValueError("consistent target space and unique channel names required")
    nodes = 0

    def visit(belief, depth, remaining):
        nonlocal nodes
        nodes += 1
        if nodes > max_nodes:
            raise RuntimeError("finite control node budget exhausted")
        choices = []
        for name, rewards in zip(terminal.decisions, terminal.rewards):
            value = log_sum_exp(log(b) - terminal.eta * (reward - terminal.decoder_fee)
                                for b, reward in zip(belief, rewards) if b > 0)
            choices.append(Plan("emit:" + name, value, belief))
        best = min(choices, key=lambda p: p.log_moment)
        if depth:
            for channel in channels:
                if remaining - channel.resource_units < terminal.decoder_units:
                    continue
                children = tuple((visible, mass, visit(posterior, depth - 1, remaining - channel.resource_units))
                                 for visible, mass, posterior in channel.outcomes(belief))
                value = terminal.eta * channel.fee + log_sum_exp(
                    log(mass) + child.log_moment for _, mass, child in children)
                if value < best.log_moment:
                    best = Plan("observe:" + channel.name, value, belief, children)
        return best

    plan = visit(prior, horizon, budget)
    return plan, {"visited_belief_nodes": nodes, "full_tree_completed": True,
                  "horizon": horizon, "budget": budget, "eta": terminal.eta}
