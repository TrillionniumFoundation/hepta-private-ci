"""Independent fixed-case Decimal diagnostics; no candidate, P256 or FD imports."""
from decimal import Decimal, FloatOperation, localcontext
from fractions import Fraction

WORDS = ("3f947ae147ae147b", "3f747ae147ae147b", "3fb999999999999a")
ROOT_STEPS, PRECISION = 280, 110


def _recorded(word):
    raw = int(word, 16)
    exponent, fraction = (raw >> 52) & 2047, raw & ((1 << 52) - 1)
    numerator = ((1 << 52) + fraction) * (-1 if raw >> 63 else 1)
    power = exponent - 1075
    return Fraction(numerator << power) if power >= 0 else Fraction(numerator, 1 << -power)


def _decimal(value):
    return Decimal(value.numerator) / Decimal(value.denominator)


def _h(value, rho, lam):
    return (1 + rho) * value + lam * (((value.exp() + (-value).exp()) / 2).ln())


def _inverse(target, rho, lam, work, checkpoint):
    if not -9 * (1 + rho - lam) <= target <= 0:
        raise ValueError("FIXED_REFERENCE_IMAGE_SCOPE")
    work["root_attempts"] += 1
    lower, upper = Decimal(-9), Decimal(0)
    for _ in range(ROOT_STEPS):
        checkpoint()
        middle = (lower + upper) / 2
        work["h_evaluations"] += 1
        if _h(middle, rho, lam) < target:
            lower = middle
        else:
            upper = middle
    work["roots"] += 1
    return (lower + upper) / 2


def evaluate(problem, mask, weights, checkpoint):
    work = dict(root_attempts=0, roots=0, h_evaluations=0, leaf_nodes=0,
        leaf_terms=0, leaf_log_attempts=0, leaf_logs=0, mixture_products=0,
        mean_terms=0, variance_pairs=0, directional_mean_terms=0,
        directional_variance_pairs=0)
    values, gradients, leaves = [], [], []
    try:
        if (not 1 <= len(weights) <= 2 or not 1 <= len(problem.modalities) <= 4
                or not 1 <= len(problem.nodes) <= 3
                or sum(not hasattr(n, "scenario_id") for n in problem.nodes) > 1):
            raise ValueError("FIXED_REFERENCE_STRUCTURE")
        support = next(s for s in problem.supports if s.mask == mask)
        with localcontext() as context:
            context.prec = PRECISION
            context.traps[FloatOperation] = True
            rho, lam, beta = (_decimal(_recorded(word)) for word in WORDS)
            w = tuple(_decimal(v) for v in weights)
            for index, node in enumerate(problem.nodes):
                checkpoint()
                if hasattr(node, "scenario_id"):
                    value = Decimal(0)
                    gradient = [Decimal(0) for _ in w]
                    trace = []
                    work["leaf_nodes"] += 1
                    for m, eta in enumerate(problem.eta):
                        checkpoint()
                        work["leaf_terms"] += 1
                        if eta == 0:
                            trace.append(dict(modality=m, eta="0", skipped_numeric=True))
                            continue
                        table = problem.modalities[m].predictions[node.contexts[m]]
                        predictions = tuple(_decimal(row[node.outcomes[m]]) for row in table)
                        q = Decimal(0)
                        for weight, prediction in zip(w, predictions):
                            work["mixture_products"] += 1
                            q += weight * prediction
                        work["leaf_log_attempts"] += 1
                        logarithm = q.ln()
                        work["leaf_logs"] += 1
                        utility = _decimal(eta)
                        value += utility * logarithm
                        for i, prediction in enumerate(predictions):
                            gradient[i] += utility * prediction / q
                        trace.append(dict(modality=m, eta=str(utility), mixture=str(q),
                            log_mixture=str(logarithm), skipped_numeric=False))
                    gradient = tuple(gradient)
                    leaves.append(dict(node=index, terms=trace))
                else:
                    p = tuple(_decimal(z) for z in node.probabilities)
                    child = tuple(values[c] for c in node.children)
                    if not 1 <= len(child) <= 2:
                        raise ValueError("FIXED_REFERENCE_CHILDREN")
                    mean = Decimal(0)
                    for probability, y in zip(p, child):
                        work["mean_terms"] += 1
                        mean += probability * y
                    # Pairwise covariance differs from the candidate second-minus-mean-square.
                    variance = Decimal(0)
                    for i, yi in enumerate(child):
                        for j, yj in enumerate(child):
                            checkpoint()
                            work["variance_pairs"] += 1
                            variance += p[i] * p[j] * (yi - yj) ** 2 / 2
                    scale = (1 + variance).sqrt()
                    target = mean - beta * (scale - 1) - _decimal(support.fees[index])
                    value = _inverse(target, rho, lam, work, checkpoint)
                    positive, negative = value.exp(), (-value).exp()
                    slope = 1 + rho + lam * (positive - negative) / (positive + negative)
                    gradient = []
                    for model in range(len(w)):
                        dy = tuple(gradients[c][model] for c in node.children)
                        dmean, dvariance = Decimal(0), Decimal(0)
                        for probability, z in zip(p, dy):
                            work["directional_mean_terms"] += 1
                            dmean += probability * z
                        for i, yi in enumerate(child):
                            for j, yj in enumerate(child):
                                checkpoint()
                                work["directional_variance_pairs"] += 1
                                dvariance += p[i] * p[j] * (yi - yj) * (dy[i] - dy[j])
                        gradient.append((dmean - beta * dvariance / (2 * scale)) / slope)
                    gradient = tuple(gradient)
                values.append(value)
                gradients.append(gradient)
            checkpoint()
            return dict(value=str(values[-1]), gradient=[str(z) for z in gradients[-1]],
                node_values=[str(z) for z in values],
                node_gradients=[[str(z) for z in row] for row in gradients],
                leaf_mixtures=leaves, work=dict(work))
    except BaseException as error:
        try:
            error.reference_work = dict(work)
            error.reference_partial = dict(node_values=[str(z) for z in values],
                node_gradients=[[str(z) for z in row] for row in gradients],
                leaf_mixtures=leaves)
        except BaseException:
            pass
        raise
