"""Value and full same-point gradient enclosures on a finite fixed conditional DAG."""
from dataclasses import dataclass
from fractions import Fraction
from finite_census_interval_v2 import interval_fixed as f
from .contract import LogLeaf, weights_on_face
from .interval_math import BOX, GRADIENT_BOX


@dataclass(frozen=True)
class Evaluation:
    task_id: str
    law_id: str
    fee_catalog_id: str
    mask: int
    weights: tuple
    value: f.Interval
    gradient: tuple
    node_values: tuple
    node_gradients: tuple

    def record(self):
        ratio = lambda x: [str(x.numerator), str(x.denominator)]
        return dict(task_id=self.task_id, law_id=self.law_id,
            fee_catalog_id=self.fee_catalog_id, mask=self.mask,
            weights=[ratio(x) for x in self.weights], value=self.value.record(),
            gradient=[x.record() for x in self.gradient],
            node_values=[x.record() for x in self.node_values],
            node_gradients=[[x.record() for x in row] for row in self.node_gradients])


def _moments(values, probabilities, arithmetic):
    a = arithmetic
    mean, second = f.ZERO, f.ZERO
    for y, p in zip(values, probabilities):
        pi = a.exact(p)
        mean = a.call("add", mean, a.call("mul", pi, y))
        second = a.call("add", second, a.call("mul", pi, a.call("square", y)))
    mean = a.call("intersect", mean,
                  a.interval(min(x.lo for x in values), max(x.hi for x in values)))
    variance = a.call("intersect", a.call("sub", second, a.call("square", mean)),
                      f.Interval(0, 4 * f.SCALE))
    return mean, variance


def _phi_point(units, probabilities, arithmetic):
    a = arithmetic
    points = tuple(a.call("point", x) for x in units)
    mean, variance = _moments(points, probabilities, a)
    s = a.call("sqrt_bounds", a.call("add", f.ONE, variance))
    result = a.call("sub", mean, a.call("mul", f.BETA, a.call("sub", s, f.ONE)))
    return a.call("intersect", result, BOX)


def enclose(problem, support, weights, k, arithmetic):
    """Private prepared-input entry; the public optimizer validates the entire Problem."""
    a, work = arithmetic, arithmetic.work
    work.take("evaluation_attempt")
    weights_on_face(weights, k, support.mask, work)
    values, derivatives = [], []
    for index, node in enumerate(problem.nodes):
        work.check()
        if type(node) is LogLeaf:
            table = problem.predictions[node.context]
            q = Fraction(0)
            for model, weight in zip(table, weights):
                work.take("exact_leaf_product")
                q += weight * model[node.outcome]
            value = a.log_probability(q)
            denominator = a.exact(q)
            gradient = tuple(a.call("intersect",
                a.call("div", a.exact(model[node.outcome]), denominator), GRADIENT_BOX)
                for model in table)
        else:
            child = tuple(values[c] for c in node.children)
            lower = _phi_point(tuple(v.lo for v in child), node.probabilities, a)
            upper = _phi_point(tuple(v.hi for v in child), node.probabilities, a)
            fee = a.exact(support.fees[index])
            value = a.inverse(a.interval(lower.lo - fee.hi, upper.hi - fee.lo))
            mean, variance = _moments(child, node.probabilities, a)
            s = a.call("sqrt_bounds", a.call("add", f.ONE, variance))
            slope = a.slope(value)
            coefficients = []
            for y, p in zip(child, node.probabilities):
                factor = a.call("sub", f.ONE, a.call("mul", f.BETA,
                    a.call("div", a.call("sub", y, mean), s)))
                factor = a.call("intersect", factor, f.Interval(0, 2 * f.SCALE))
                coefficients.append(a.call("div", a.call("mul", a.exact(p), factor), slope))
            gradient = []
            for model in range(k):
                total = f.ZERO
                for c, coefficient in zip(node.children, coefficients):
                    total = a.call("add", total,
                                   a.call("mul", coefficient, derivatives[c][model]))
                gradient.append(a.call("intersect", total, GRADIENT_BOX))
            gradient = tuple(gradient)
        values.append(value)
        derivatives.append(gradient)
    work.check()
    return Evaluation(problem.task_id, problem.law_id, problem.fee_catalog_id,
        support.mask, weights, values[-1], derivatives[-1], tuple(values), tuple(derivatives))
