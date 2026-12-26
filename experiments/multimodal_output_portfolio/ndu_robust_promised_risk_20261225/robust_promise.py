"""Complete deterministic witnesses; robust feasibility and nominal NDU ranking."""
from dataclasses import dataclass
from frozen_reference import contracts, driver
from moment_kernel import upper_backup
from robust_contracts import Continue, Stop, Tree, rational

MAX_RECORDS = contracts.MAX_RECORDS


@dataclass(frozen=True)
class Decision:
    node_id: str
    action_id: str
    upper_moment: object
    nominal_utility: float
    max_work: int
    local_work: int
    children: tuple
    probability: object
    cost_factors: tuple
    worst_probability_plus: object
    endpoint_moments: tuple
    terminal_interval: object

    @property
    def plan(self):
        return (self.action_id, tuple(None if c is None else c.plan for c in self.children))


@dataclass(frozen=True)
class CompiledTree:
    tree: Tree
    hard_work_cap: int
    decisions: tuple
    counts: dict

    def select(self, moment_budget):
        budget = rational(moment_budget, "robust remaining moment budget")
        feasible = [r for r in self.decisions if r.upper_moment <= budget]
        return max(feasible, key=lambda r: r.nominal_utility) if feasible else None


def compile_tree(tree, hard_work_cap):
    if type(tree) is not Tree:
        raise ValueError("A checked rectangular visible tree is required")
    if type(hard_work_cap) is not int or not 1 <= hard_work_cap <= 16:
        raise ValueError("Integer hard path-work cap in 1..16 required")
    nodes = {n.node_id: n for n in tree.nodes}
    counts = {"records": 0, "nominal_backups": 0, "terminal_records": 0, "risk_endpoints": 0}

    def count():
        counts["records"] += 1
        if counts["records"] > MAX_RECORDS:
            raise RuntimeError("Robust attainable-set resource limit exceeded")

    def solve(name, remaining):
        from itertools import product
        result = []
        for action in nodes[name].actions:
            if action.work > remaining:
                continue
            if type(action) is Stop:
                count()
                counts["terminal_records"] += 1
                result.append(Decision(name, action.action_id, action.moments.upper,
                    action.nominal_utility, action.work, action.work, (), None, (), None, (), action.moments))
                continue
            choices = [((None,) if child is None else solve(child, remaining-action.work))
                       for child in action.children]
            if any(not option for option in choices):
                continue
            coefficient = driver.coefficients_from_features(action.features)
            for children in product(*choices):
                count()
                values = tuple(None if child is None else factor*child.upper_moment
                               for factor, child in zip(action.cost_factors, children))
                bound = upper_backup(action.probability, values)
                counts["risk_endpoints"] += len(bound.endpoint_moments)
                nominal = (1-action.probability.nominal, action.probability.nominal)
                # Keep the risk/work child, but omit exactly nominal-zero values
                # only from the original kernel's nominal probability interface.
                utilities = tuple(None if p == 0 else child.nominal_utility
                                  for p, child in zip(nominal, children))
                counts["nominal_backups"] += 1
                step = driver.implicit_bernoulli(utilities, action.probability.nominal,
                                                 coefficient, driver.REFERENCE_BOX)
                utility = driver.subtract_current_fee(step, action.current_ndu_fee)
                work = action.work+max(child.max_work for child in children if child is not None)
                result.append(Decision(name, action.action_id, bound.moment, utility, work,
                    action.work, children, action.probability, action.cost_factors,
                    bound.worst_probability_plus, bound.endpoint_moments, None))
        return tuple(result)

    result = solve(tree.root, hard_work_cap)
    return CompiledTree(tree, hard_work_cap, result, dict(counts))


def follow_visible(decision, observation):
    if type(decision) is not Decision or not decision.children:
        raise ValueError("A selected complete continuation witness is required")
    if type(observation) is not int or observation not in (0, 1):
        raise ValueError("The actual visible bit must be 0 or 1")
    child = decision.children[observation]
    if child is None:
        raise ValueError("This event is impossible under every declared law")
    return child


def decision_record(value):
    if value is None:
        return None
    band = value.probability
    return {"node_id": value.node_id, "action_id": value.action_id,
            "upper_moment": str(value.upper_moment), "nominal_utility": value.nominal_utility,
            "max_work": value.max_work, "local_work": value.local_work,
            "probability": None if band is None else {"nominal": str(band.nominal),
                "lower": str(band.lower), "upper": str(band.upper), "possible": list(band.possible)},
            "cost_factors": [str(x) for x in value.cost_factors],
            "worst_probability_plus": None if band is None else str(value.worst_probability_plus),
            "endpoint_moments": [[str(p), str(m)] for p, m in value.endpoint_moments],
            "terminal_interval": None if value.terminal_interval is None else
                [str(value.terminal_interval.lower), str(value.terminal_interval.upper)],
            "children": [decision_record(c) for c in value.children]}
