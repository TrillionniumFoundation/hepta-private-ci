"""Attainable policy sets with exact remaining exponential-moment promises.

The reference keeps every bounded deterministic policy. No floating-point
dominance pruning, adaptive validation, or unregistered action mixture occurs.
External moments use exact rationals; the original NDU uses binary64.
"""

from dataclasses import dataclass
from fractions import Fraction
from itertools import product

from frozen_driver import driver
from risk_contracts import Continue, MAX_RECORDS, Stop, Tree, rational


@dataclass(frozen=True)
class Decision:
    node_id: str
    action_id: str
    moment: Fraction
    utility: float
    max_work: int
    children: tuple
    probabilities: tuple
    cost_factors: tuple
    local_work: int

    @property
    def plan(self):
        return (self.action_id, tuple(None if c is None else c.plan for c in self.children))


@dataclass(frozen=True)
class CompiledTree:
    tree: Tree
    hard_work_cap: int
    decisions: tuple
    records_considered: int
    implicit_backup_calls: int
    terminal_records: int

    def select(self, moment_budget):
        """Select at one declared root promise; None means no feasible policy."""
        moment_budget = rational(moment_budget, "remaining moment budget")
        feasible = [r for r in self.decisions if r.moment <= moment_budget]
        if not feasible:
            return None
        # Enumeration preserves declared action and minus/plus child order.
        return max(feasible, key=lambda r: r.utility)


def compile_tree(tree, hard_work_cap):
    """Build finite attainable sets by backward induction, preserving witnesses.

All probabilities, moments and fee factors must be supplied from one declared
conditional physical law. Identity strings are provenance, not authentication.
The root cap is a bound on every possible deployed path, not expected work.
"""
    if type(tree) is not Tree:
        raise ValueError("a checked finite visible-history Tree is required")
    if type(hard_work_cap) is not int or not 1 <= hard_work_cap <= 16:
        raise ValueError("a hard path-work cap in 1..16 is required")
    nodes = {n.node_id: n for n in tree.nodes}
    ledger = {"records": 0, "backups": 0, "stops": 0}

    def count():
        ledger["records"] += 1
        if ledger["records"] > MAX_RECORDS:
            raise RuntimeError("finite attainable-set resource limit exceeded")

    def solve(node_id, remaining):
        result = []
        for action in nodes[node_id].actions:
            if action.work > remaining:
                continue
            if type(action) is Stop:
                count()
                ledger["stops"] += 1
                result.append(Decision(node_id, action.action_id, action.moment,
                                       action.utility, action.work, (), (), (), action.work))
                continue
            if type(action) is not Continue:
                raise ValueError("unsupported checked action")
            choices = [((None,) if child is None else solve(child, remaining-action.work))
                       for child in action.children]
            if any(not c for c in choices):
                continue
            coefficient = driver.coefficients_from_features(action.features)
            for children in product(*choices):
                count()
                moment = rational(sum(
                    (p*c*child.moment for p, c, child in
                     zip(action.probabilities, action.cost_factors, children) if child is not None),
                    Fraction(0)), "composed moment", positive=True)
                values = tuple(None if child is None else child.utility for child in children)
                ledger["backups"] += 1
                step = driver.implicit_bernoulli(values, action.probabilities[1],
                                                 coefficient, driver.REFERENCE_BOX)
                utility = driver.subtract_current_fee(step, action.current_ndu_fee)
                work = action.work+max(child.max_work for child in children if child is not None)
                result.append(Decision(node_id, action.action_id, moment, utility, work,
                                       children, action.probabilities, action.cost_factors, action.work))
        return tuple(result)

    result = solve(tree.root, hard_work_cap)
    return CompiledTree(tree, hard_work_cap, result, ledger["records"],
                        ledger["backups"], ledger["stops"])


def follow_visible(decision, observation):
    """Carry the selected child's promise; never optimize a new unconstrained policy."""
    if type(decision) is not Decision or not decision.children:
        raise ValueError("a selected continuation decision is required")
    if type(observation) is not int or observation not in (0, 1):
        raise ValueError("only the observed visible bit is accepted")
    child = decision.children[observation]
    if child is None:
        raise ValueError("the observation has zero probability under this declared law")
    return child


def decision_record(decision):
    """Serialize every branch promise and deployed-work witness without targets."""
    if decision is None:
        return None
    return {"node_id": decision.node_id, "action_id": decision.action_id,
            "moment": str(decision.moment), "utility": decision.utility,
            "max_work": decision.max_work, "local_work": decision.local_work,
            "branch_probabilities": [str(p) for p in decision.probabilities],
            "branch_cost_factors": [str(c) for c in decision.cost_factors],
            "child_promises": [None if c is None else str(c.moment) for c in decision.children],
            "children": [decision_record(c) for c in decision.children]}
