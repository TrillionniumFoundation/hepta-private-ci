"""Independent small-case forward-mode Decimal oracle; never imports the candidate."""
from decimal import Decimal, localcontext
from fractions import Fraction
import math


class Dual:
    def __init__(self, value, gradient):
        self.v, self.g = value, tuple(gradient)

    def coerce(self, other):
        return other if type(other) is Dual else Dual(Decimal(other), (Decimal(0),) * len(self.g))

    def __add__(self, other):
        b = self.coerce(other)
        return Dual(self.v + b.v, [x + y for x, y in zip(self.g, b.g)])

    __radd__ = __add__

    def __neg__(self):
        return Dual(-self.v, [-x for x in self.g])

    def __sub__(self, other):
        return self + (-self.coerce(other))

    def __rsub__(self, other):
        return self.coerce(other) - self

    def __mul__(self, other):
        b = self.coerce(other)
        return Dual(self.v * b.v, [x * b.v + self.v * y for x, y in zip(self.g, b.g)])

    __rmul__ = __mul__

    def __truediv__(self, other):
        b = self.coerce(other)
        if b.v == 0:
            raise ZeroDivisionError("reference denominator")
        return Dual(self.v / b.v,
                    [(x * b.v - self.v * y) / (b.v * b.v) for x, y in zip(self.g, b.g)])


def logarithm(x):
    if x.v <= 0:
        raise ValueError("reference log domain")
    return Dual(x.v.ln(), [g / x.v for g in x.g])


def exponential(x):
    value = x.v.exp()
    return Dual(value, [value * g for g in x.g])


def square_root(x):
    if x.v <= 0:
        raise ValueError("positive reference sqrt required")
    value = x.v.sqrt()
    return Dual(value, [g / (2 * value) for g in x.g])


def f64(text):
    if type(text) is not str or len(text) > 32:
        raise TypeError("bounded float.hex original required")
    value = float.fromhex(text)
    if not math.isfinite(value) or value.hex() != text:
        raise ValueError("finite reference input required")
    return Decimal.from_float(value)


def fraction(pair):
    if type(pair) is not list or len(pair) != 2:
        raise TypeError("reference rational pair required")
    if any(type(x) is not str or len(x) > 12 for x in pair):
        raise TypeError("canonical bounded decimal integer strings required")
    a, b = (int(x) for x in pair)
    if str(a) != pair[0] or str(b) != pair[1] or b <= 0 or abs(a).bit_length() > 32 or b.bit_length() > 32:
        raise ValueError("bounded reference rational required")
    return Decimal(a) / Decimal(b)


def reference_small(record, *, checkpoint, partial_work, anchor_state=None):
    """Caller owns the shared deadline and complete partial work, including failures."""
    if not callable(checkpoint) or type(partial_work) is not dict or partial_work:
        raise TypeError("callable shared checkpoint and fresh caller-owned partial dict required")
    partial_work.update(reference_attempts=1, reference_returns=0,
        prediction_context_attempts=0, prediction_context_returns=0,
        node_attempts=0, node_returns=0, inverse_attempts=0, inverse_calls=0,
        inverse_iterations_completed=0, h_evaluations=0,
        current_node=None, completed_node_values=[], derivative_coordinates=None)
    try:
        checkpoint()
        with localcontext() as context:
            context.prec = 100
            result = _reference(record, anchor_state, checkpoint, partial_work)
        checkpoint()
        partial_work["reference_returns"] += 1
        result["counters"] = dict(partial_work)
        return result
    except BaseException as error:
        try:
            error.ndu_reference_partial_work = partial_work
        except BaseException:
            pass
        raise


def _reference(record, anchor_state, checkpoint, counters):
    mods, nodes = record["modalities"], record["nodes"]
    theta_raw, weights_raw = record["theta"], record["weights"]
    k = len(weights_raw)
    if not 1 <= k <= 4 or not 1 <= len(mods) <= 4 or not 1 <= len(nodes) <= 16:
        raise ValueError("small reference dimension cap")
    if len(theta_raw) != len(mods) or len(record["eta"]) != len(mods):
        raise ValueError("complete reference modality axis")
    shapes, parameter_ids = [], []
    for m, (mod, heads) in enumerate(zip(mods, theta_raw)):
        if len(mod["features"]) != k or len(mod["baseline_mass"]) != k or len(heads) != k:
            raise ValueError("reference model axis")
        c = len(mod["features"][0]); d = len(mod["features"][0][0])
        labels = len(mod["baseline_mass"][0][0])
        if not 1 <= c <= 4 or not 1 <= d <= 2 or not 2 <= labels <= 4:
            raise ValueError("small context/feature/label cap")
        shapes.append((k, c, labels, d))
        for i in range(k):
            if (len(mod["features"][i]) != c or len(mod["baseline_mass"][i]) != c
                    or any(len(row) != d for row in mod["features"][i])
                    or any(len(row) != labels for row in mod["baseline_mass"][i])
                    or len(heads[i]) != labels or any(len(row) != d for row in heads[i])):
                raise ValueError("complete rectangular reference arrays")
            parameter_ids.extend(("theta", m, i, y, j) for y in range(labels) for j in range(d))
    parameter_ids.extend(("weight", i) for i in range(k))
    if len(parameter_ids) > 64:
        raise ValueError("at most 64 ambient reference derivatives")
    n = len(parameter_ids)
    counters["derivative_coordinates"] = n
    checkpoint()
    indices = {key: i for i, key in enumerate(parameter_ids)}
    zero = (Decimal(0),) * n

    def constant(value):
        return Dual(value, zero)

    def variable(value, key):
        gradient = list(zero); gradient[indices[key]] = Decimal(1)
        return Dual(value, gradient)

    def predictions(head_values, weight_values, variables):
        if len(head_values) != len(mods) or len(weight_values) != k:
            raise ValueError("complete reference state axes")
        for head, (_, c, labels, d) in zip(head_values, shapes):
            if len(head) != k or any(len(model) != labels or any(len(row) != d for row in model) for model in head):
                raise ValueError("complete reference head state")
        heads, q = [], []
        weights = [variable(f64(value), ("weight", i)) if variables else constant(f64(value))
                   for i, value in enumerate(weight_values)]
        for m, (mod, shape) in enumerate(zip(mods, shapes)):
            _, c, labels, d = shape
            head = [[[variable(f64(head_values[m][i][y][j]), ("theta", m, i, y, j))
                       if variables else constant(f64(head_values[m][i][y][j]))
                       for j in range(d)] for y in range(labels)] for i in range(k)]
            model_rows = []
            for i in range(k):
                context_rows = []
                for cx in range(c):
                    counters["prediction_context_attempts"] += 1
                    checkpoint()
                    raw_feature = [f64(x) for x in mod["features"][i][cx]]
                    norm = sum(x * x for x in raw_feature).sqrt()
                    phi = [x / max(Decimal(1), norm) for x in raw_feature]
                    mass = [f64(x) for x in mod["baseline_mass"][i][cx]]
                    total = sum(mass)
                    if total <= 0 or any(x < 0 or x > 1 for x in mass):
                        raise ValueError("valid baseline mass needed by reference")
                    unnormalized = []
                    for y in range(labels):
                        baseline = Decimal(15) * mass[y] / (Decimal(16) * total) + Decimal(1) / (16 * labels)
                        logit = sum((head[i][y][j] * phi[j] for j in range(d)), constant(Decimal(0)))
                        unnormalized.append(exponential(logit) * baseline)
                    normalizer = sum(unnormalized, constant(Decimal(0)))
                    context_rows.append([x / normalizer for x in unnormalized])
                    counters["prediction_context_returns"] += 1
                model_rows.append(context_rows)
            heads.append(head); q.append(model_rows)
        return heads, weights, q

    heads, weights, q = predictions(theta_raw, weights_raw, True)
    anchor_predictions = None if anchor_state is None else predictions(
        anchor_state["theta"], anchor_state["weights"], False)
    eta = [fraction(x) for x in record["eta"]]
    exact_eta = [Fraction(int(a), int(b)) for a, b in record["eta"]]
    if any(x < 0 or x > 1 for x in exact_eta) or sum(exact_eta, Fraction(0)) > 1:
        raise ValueError("normalized nonnegative reference utilities")
    rho, lam, beta = map(Decimal.from_float, (0.02, 0.005, 0.1))

    def h(u):
        counters["h_evaluations"] += 1
        return (1 + rho) * u + lam * ((u.exp() + (-u).exp()) / 2).ln()

    def inverse(rhs):
        counters["inverse_attempts"] += 1
        checkpoint()
        lo, hi = Decimal(-9), Decimal(0)
        if not h(lo) <= rhs.v <= 0:
            raise ValueError("reference inverse domain")
        for unused in range(280):
            checkpoint()
            mid = (lo + hi) / 2
            if h(mid) < rhs.v:
                lo = mid
            else:
                hi = mid
            counters["inverse_iterations_completed"] += 1
        value = (lo + hi) / 2
        pos, neg = value.exp(), (-value).exp()
        slope = 1 + rho + lam * (pos - neg) / (pos + neg)
        counters["inverse_calls"] += 1
        return Dual(value, [g / slope for g in rhs.g])

    values = []
    for index, node in enumerate(nodes):
        counters["current_node"] = index
        counters["node_attempts"] += 1
        checkpoint()
        if node["kind"] == "leaf":
            if len(node["contexts"]) != len(mods) or len(node["outcomes"]) != len(mods):
                raise ValueError("complete paired reference leaf")
            value = constant(Decimal(0))
            for m, coefficient in enumerate(eta):
                cx, y = node["contexts"][m], node["outcomes"][m]
                mixture = sum((weights[i] * q[m][i][cx][y] for i in range(k)), constant(Decimal(0)))
                if anchor_predictions is None:
                    score = logarithm(mixture)
                else:
                    _, anchor_w, anchor_q = anchor_predictions
                    total = sum((anchor_w[i] * anchor_q[m][i][cx][y] for i in range(k)),
                                constant(Decimal(0)))
                    score = constant(Decimal(0))
                    for i in range(k):
                        responsibility = (anchor_w[i] * anchor_q[m][i][cx][y] / total).v
                        score += responsibility * (logarithm(weights[i]) + logarithm(q[m][i][cx][y])
                                                    - constant(responsibility.ln()))
                value += coefficient * score
            if not -9 <= value.v <= 0:
                raise ValueError("reference leaf domain")
        elif node["kind"] == "chance":
            children = node["children"]
            if not 1 <= len(children) <= 4 or any(type(i) is not int or not 0 <= i < index for i in children):
                raise ValueError("small ordered reference child axis")
            probabilities = [fraction(x) for x in node["probabilities"]]
            exact_law = [Fraction(int(a), int(b)) for a, b in node["probabilities"]]
            if (len(probabilities) != len(children) or len(set(children)) != len(children)
                    or any(p < 0 or p > 1 for p in exact_law)
                    or sum(exact_law, Fraction(0)) != 1):
                raise ValueError("complete normalized exact reference law")
            child = [values[i] for i in children]
            mean = sum((p * value for p, value in zip(probabilities, child)), constant(Decimal(0)))
            # Pairwise identity gives a distinct, forward-mode variance computation.
            variance = constant(Decimal(0))
            for i in range(len(child)):
                for j in range(i):
                    delta = child[i] - child[j]
                    variance += probabilities[i] * probabilities[j] * delta * delta
            fee = constant(fraction(record["fees"][index]))
            if index == len(nodes) - 1:
                norm_squared = sum((entry * entry for mod in heads for model in mod
                                    for row in model for entry in row), constant(Decimal(0)))
                fee += fraction(record["root_edit_rate"]) * norm_squared / 2
            value = inverse(mean - beta * (square_root(1 + variance) - 1) - fee)
        else:
            raise ValueError("reference node kind")
        values.append(value)
        counters["completed_node_values"].append(str(value.v))
        counters["node_returns"] += 1
    checkpoint()
    return dict(value=str(values[-1].v), gradient=[str(x) for x in values[-1].g],
        parameter_ids=parameter_ids, node_values=[str(x.v) for x in values],
        decimal_precision=100, inverse_bisections=280, counters=counters,
        numerical_crosscheck_only=True, outward_roundoff_proof=False,
        candidate_imports=0, mode="TRUE" if anchor_state is None else "SURROGATE")
