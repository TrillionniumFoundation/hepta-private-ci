"""a16 proposal occupancy LP typed port; equations unchanged; no optimizer execution."""
from dataclasses import dataclass
from fractions import Fraction as F

from a16_solver import coefficient_intervals, project, tables
from a16_model_types import ACTIONS, Constraints, CountPolicy, digest, need


@dataclass(frozen=True)
class ProposalOccupationLP:
    model_identity: str
    constraints: Constraints
    variables: tuple
    row_names: tuple
    matrix: tuple
    rhs: tuple
    objective_lower: tuple
    objective_upper: tuple
    coefficient_intervals: tuple

    def __post_init__(self):
        need(digest(self.model_identity) and type(self.constraints) is Constraints
             and type(self.variables) is tuple and 1 <= len(self.variables) <= 725
             and all(type(v) is str for v in self.variables) and len(set(self.variables)) == len(self.variables),
             'Bounded immutable variable namespace')
        n = len(self.variables)
        need(type(self.row_names) is tuple and 1 <= len(self.row_names) <= 437
             and all(type(v) is str for v in self.row_names) and len(set(self.row_names)) == len(self.row_names)
             and type(self.matrix) is tuple and type(self.rhs) is tuple
             and len(self.matrix) == len(self.rhs) == len(self.row_names)
             and all(type(v) is F for v in self.rhs), 'Exact standard-form rows Bv=b, v>=0')
        for row in self.matrix:
            need(type(row) is tuple and all(type(v) is tuple and len(v) == 2
                 and type(v[0]) is int and 0 <= v[0] < n and type(v[1]) is F and v[1] != 0 for v in row)
                 and tuple(sorted(row)) == row and len({v[0] for v in row}) == len(row),
                 'Canonical sparse row without duplicate columns')
        need(type(self.objective_lower) is tuple and type(self.objective_upper) is tuple
             and len(self.objective_lower) == len(self.objective_upper) == n
             and all(type(a) is F and type(b) is F and 0 <= a <= b
                     for a, b in zip(self.objective_lower, self.objective_upper)),
             'Fixed lower and upper rational exponential objectives')
        need(type(self.coefficient_intervals) is tuple
             and all(type(row) is tuple and len(row) == 3 and type(row[0]) is str
                     and type(row[1]) is F and type(row[2]) is F
                     and F(1, 8) <= row[1] <= row[2] <= 1 for row in self.coefficient_intervals),
             'Complete terminal coefficient evidence')


def occupation_lp(model, constraints, coefficients):
    need(type(constraints) is Constraints, 'Explicit frozen constraint contract')
    nodes, kernels, terminal = tables(model)
    need(type(coefficients) is tuple and len(coefficients) == len(terminal)
         and {row[0] for row in coefficients} == set(terminal), 'Every terminal coefficient appears once')
    coeff = {key: (lo, hi) for key, lo, hi in coefficients}
    for low, high in coeff.values():
        need(type(low) is F and type(high) is F and F(1, 8) <= low <= high <= 1,
             'Exact bounded exponential coefficient enclosure')
    states = tuple(sorted(nodes))
    actions = tuple((sid, action) for sid in states for action in ACTIONS)
    columns = {pair: i for i, pair in enumerate(actions)}
    variables = ['x:'+sid+':'+action for sid, action in actions]
    rows, names, rhs, low, high = [], [], [], [], []
    for pair in actions:
        row = kernels[pair]
        low.append(sum((atom.mass*coeff[atom.terminal][0] for atom in row.atoms
                        if atom.terminal is not None), F(0)))
        high.append(sum((atom.mass*coeff[atom.terminal][1] for atom in row.atoms
                         if atom.terminal is not None), F(0)))

    def add(name, row, target, slack_sign=None):
        if slack_sign is not None:
            column = len(variables)
            variables.append('slack:'+name)
            row[column] = F(slack_sign)
            low.append(F(0)); high.append(F(0))
        names.append(name)
        rows.append(tuple(sorted((key, value) for key, value in row.items() if value != 0)))
        rhs.append(target)

    roots = dict(model.roots)
    for sid in states:
        row = {columns[sid, action]: F(1) for action in ACTIONS}
        for pair in actions:
            probability = sum((atom.mass for atom in kernels[pair].atoms if atom.successor == sid), F(0))
            if probability:
                column = columns[pair]
                row[column] = row.get(column, F(0))-probability
        add('flow:'+sid, row, roots.get(sid, F(0)))
    for sid, action in actions:
        row = {columns[sid, other]: -F(1, 16) for other in ACTIONS}
        row[columns[sid, action]] += 1
        add('floor:'+sid+':'+action, row, F(0), -1)

    def expectation(values):
        return {columns[pair]: sum((atom.mass*values[atom.terminal] for atom in kernels[pair].atoms
                                   if atom.terminal is not None), F(0)) for pair in actions}

    if constraints.failure_budget is not None:
        add('failure_upper', expectation({key: F(int(not value.completed)) for key, value in terminal.items()}),
            constraints.failure_budget, 1)
    for mode, lower in enumerate(constraints.modal_lower):
        if lower is not None:
            add('modal_lower:'+ACTIONS[mode],
                expectation({key: value.quality[mode] for key, value in terminal.items()}), lower, -1)
    return ProposalOccupationLP(model.identity, constraints, tuple(variables), tuple(names), tuple(rows), tuple(rhs),
                        tuple(low), tuple(high), coefficients)


def export_occupation_lp(model, constraints, modules):
    return occupation_lp(model, constraints, coefficient_intervals(model, modules))


def vector(values, length, nonnegative):
    need(type(values) is tuple and len(values) == length
         and all(type(v) is F and (not nonnegative or v >= 0) for v in values),
         'Complete exact rational certificate vector')


def dot(row, values):
    return sum((coefficient*values[column] for column, coefficient in row), F(0))


def verify_primal(lp, values):
    need(type(lp) is ProposalOccupationLP, 'Typed LP required')
    vector(values, len(lp.variables), True)
    need(all(dot(row, values) == target for row, target in zip(lp.matrix, lp.rhs)),
         'Every exact flow/floor/global constraint equation holds')
    return dict(primal_feasible=True,
        objective_lower=sum((x*c for x, c in zip(values, lp.objective_lower)), F(0)),
        objective_upper=sum((x*c for x, c in zip(values, lp.objective_upper)), F(0)),
        original_count16_integrality_not_implied=True)


def transpose_product(lp, dual):
    vector(dual, len(lp.matrix), False)
    products = [F(0) for _ in lp.variables]
    for multiplier, row in zip(dual, lp.matrix):
        for column, coefficient in row:
            products[column] += multiplier*coefficient
    return tuple(products)


def verify_dual_lower(lp, dual):
    need(type(lp) is ProposalOccupationLP, 'Typed LP required')
    product = transpose_product(lp, dual)
    need(all(lhs <= rhs for lhs, rhs in zip(product, lp.objective_lower)),
         'Exact lower-objective dual B^T y <= c_lower')
    return dict(dual_feasible=True, shifted_moment_lower=sum((b*y for b, y in zip(lp.rhs, dual)), F(0)),
                lower_bound_is_not_an_optimality_claim=True)


def verify_farkas(lp, dual):
    need(type(lp) is ProposalOccupationLP, 'Typed LP required')
    product = transpose_product(lp, dual)
    value = sum((b*y for b, y in zip(lp.rhs, dual)), F(0))
    need(all(v >= 0 for v in product) and value < 0, 'Exact Farkas B^T y>=0, b^T y<0')
    return dict(infeasible=True, contradiction=value, excludes_floor_and_count16=True,
                no_exponential_comparison_used=True)


def policy_primal(model, lp, policy):
    need(lp.model_identity == model.identity, 'LP and policy refer to the exact same model')
    need(occupation_lp(model, lp.constraints, lp.coefficient_intervals) == lp,
         'All LP rows/columns equal the independently reconstructed model equations')
    projection = project(model, policy)
    occupation = {(sid, action): mass for sid, action, mass in projection['occupancy']}
    values = [occupation[sid, action] for sid in sorted(v.state_id for v in model.nodes) for action in ACTIONS]
    values += [F(0) for _ in range(len(lp.variables)-len(values))]
    for name, row, target in zip(lp.row_names, lp.matrix, lp.rhs):
        slack = [i for i, _c in row if lp.variables[i] == 'slack:'+name]
        if slack:
            need(len(slack) == 1, 'Exactly one explicit slack column')
            index = slack[0]
            coefficient = dict(row)[index]
            values[index] = (target-dot(row, values))/coefficient
    result = tuple(values)
    verify_primal(lp, result)
    return result


def count_policy_from_primal(model, lp, values):
    need(lp.model_identity == model.identity, 'LP belongs to this exact model')
    need(occupation_lp(model, lp.constraints, lp.coefficient_intervals) == lp,
         'Complete source model to LP matrix binding before policy extraction')
    verify_primal(lp, values)
    rows = []
    for index, sid in enumerate(sorted(v.state_id for v in model.nodes)):
        mass = values[5*index:5*index+5]
        total = sum(mass)
        need(total > 0, 'All finite natural histories reachable under positive floor')
        units = tuple(16*x/total for x in mass)
        need(all(v.denominator == 1 for v in units), 'Continuous LP solution is not automatically on the count16 grid')
        rows.append((sid, tuple(v.numerator for v in units)))
    policy = CountPolicy(model.identity, tuple(rows))
    rebuilt = policy_primal(model, lp, policy)
    need(rebuilt == values, 'Exact conditional ratio and all flow/slack values reconstructed')
    return policy
