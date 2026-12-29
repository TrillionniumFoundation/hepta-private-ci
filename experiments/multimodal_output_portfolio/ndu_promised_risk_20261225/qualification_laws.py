"""Predeclared finite laws and a separate full-atom policy oracle."""
from dataclasses import dataclass
from fractions import Fraction as F
from itertools import product
from frozen_driver import driver
from risk_contracts import Continue, Node, Stop, Tree

TERMINAL_CORRECT_FACTOR = F(1, 2**50)
QUERY_FEE, QUERY_FACTOR = .02, F(2)


@dataclass(frozen=True)
class Case:
    name: str
    prior: F
    plus_zero: F
    plus_one: F
    evolve: bool


CASES = (
    Case("balanced", F(1, 2), F(1, 5), F(4, 5), False),
    Case("asymmetric", F(1, 3), F(1, 7), F(5, 6), True),
    Case("uninformative", F(3, 5), F(2, 7), F(2, 7), True),
    Case("perfect", F(1, 2), F(0), F(1), True),
    Case("absent_minus", F(1, 2), F(1), F(1), False),
    Case("absent_plus", F(1, 2), F(0), F(0), False),
    Case("rare_plus", F(1, 2), F(1, 2**80), F(1, 2**79), True),
    Case("rare_minus", F(1, 2), 1-F(1, 2**80), 1-F(1, 2**79), True),
    Case("known_zero", F(0), F(2, 5), F(4, 5), True),
    Case("known_one", F(1), F(2, 5), F(4, 5), True),
)


def history_id(history):
    return "root"+"".join(str(bit) for bit in history)


def build_tree(case):
    nodes = []
    signal = driver.SignalLaw(case.plus_zero, case.plus_one)

    def build(prior, history, remaining):
        actions = []
        for output in (0, 1):
            correct = prior if output else 1-prior
            moment = 1-correct+correct*TERMINAL_CORRECT_FACTOR
            actions.append(Stop("stop"+str(output), moment,
                                driver.terminal_unknown_target(prior, output)))
        if remaining > 1:
            children, weights = [None, None], [F(0), F(0)]
            for branch in driver.visible_branches(prior, signal):
                bit = branch.observation
                children[bit] = history_id(history+(bit,))
                weights[bit] = branch.probability
                build(branch.posterior_one, history+(bit,), remaining-1)
            features = driver.visible_features(prior, history, remaining, case.evolve)
            actions.append(Continue("query", tuple(children), tuple(weights),
                                    (QUERY_FACTOR, QUERY_FACTOR), features, QUERY_FEE))
        nodes.append(Node(history_id(history), tuple(actions)))

    build(case.prior, (), 3)
    return Tree(tuple(nodes), "root", "declared-static-target:"+case.name,
                "same_static_target_complete_net_return")


def target_weights(case, history):
    weights = []
    for target in (0, 1):
        value = case.prior if target else 1-case.prior
        plus = case.plus_one if target else case.plus_zero
        for bit in history:
            value *= plus if bit else 1-plus
        weights.append(value)
    return tuple(weights)


def independent_plans(case, history=(), remaining=3):
    """Enumerate syntax from raw joint masses, without production Tree records."""
    plans = [("stop0", ()), ("stop1", ())]
    if remaining > 1:
        options = []
        for bit in (0, 1):
            if sum(target_weights(case, history+(bit,))) == 0:
                options.append((None,))
            else:
                options.append(independent_plans(case, history+(bit,), remaining-1))
        plans.extend(("query", tuple(children)) for children in product(*options))
    return tuple(plans)


def physical_oracle(case, plan):
    """One static Y, two potential signals; unused signals are marginalized."""
    moment, total_mass, max_work = F(0), F(0), 0
    for target, first, second in product((0, 1), repeat=3):
        mass = case.prior if target else 1-case.prior
        plus = case.plus_one if target else case.plus_zero
        for bit in (first, second):
            mass *= plus if bit else 1-plus
        if mass == 0:
            continue
        action, children = plan
        queries = 0
        while action == "query":
            bit = (first, second)[queries]
            queries += 1
            action, children = children[bit]
        output = int(action[-1])
        terminal = TERMINAL_CORRECT_FACTOR if output == target else F(1)
        moment += mass*(QUERY_FACTOR**queries)*terminal
        total_mass += mass
        max_work = max(max_work, queries+1)
    assert total_mass == 1
    return moment, max_work


def ndu_oracle(case, plan, history=(), remaining=3):
    """Independent recursion uses only the previously frozen scalar NDU kernel."""
    target = target_weights(case, history)
    prior = target[1]/sum(target)
    action, children = plan
    if action != "query":
        return driver.terminal_unknown_target(prior, int(action[-1]))
    weights = tuple(sum(target_weights(case, history+(bit,)))/sum(target) for bit in (0, 1))
    values = tuple(None if child is None else ndu_oracle(case, child, history+(bit,), remaining-1)
                   for bit, child in enumerate(children))
    if case.evolve:
        last = 0. if not history else float(2*history[-1]-1)
        features = (float(2*prior-1), last, len(history)/2, remaining/3, 0., 0., 0., 0.)
    else:
        features = (0.,)*8
    step = driver.implicit_bernoulli(values, weights[1], driver.coefficients_from_features(features),
                                     driver.REFERENCE_BOX)
    return step.value-QUERY_FEE
