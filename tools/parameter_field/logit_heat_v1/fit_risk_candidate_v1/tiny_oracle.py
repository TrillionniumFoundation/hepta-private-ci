"""Synthetic-only independent dense full-vocabulary reference."""
from decimal import Decimal, localcontext
import itertools
import math
import numpy as np


def scalar_kernel(x, z, variance):
    return math.exp(-math.fsum((float(a) - float(b))**2
                              for a, b in zip(x, z)) / (2 * variance))


def scalar_gram(x, z, variance):
    return np.asarray([[scalar_kernel(a, b, variance) for b in z] for a in x])


def dense_lse(row):
    with localcontext() as context:
        context.prec = 100
        values = [Decimal.from_float(float(v)) for v in row]
        maximum = max(values)
        return maximum + sum((v - maximum).exp() for v in values).ln()


def compressed_arrays(protected, edits, fit, variance, parent, edit_parent,
                      columns, labels, targets, initial_d):
    vocabulary = parent.shape[1]
    outside = sorted(set(range(vocabulary)) - set(map(int, columns)))
    centers = np.concatenate([protected, edits])
    gram = scalar_gram(centers, centers, variance)
    rivals, ids = [], []
    for row, target in zip(edit_parent, targets):
        candidates = [j for j in outside if j != int(target)]
        best = min(candidates, key=lambda j: (-float(row[j]), j))
        ids.append(best)
        rivals.append(row[best])
    return {
        "active_columns": np.asarray(columns, dtype="<i8"),
        "protected_hidden": np.asarray(protected, dtype="<f8"),
        "edit_hidden": np.asarray(edits, dtype="<f8"),
        "fit_hidden": np.asarray(fit, dtype="<f8"),
        "anchor_gram": gram, "variance": np.asarray([variance], dtype="<f8"),
        "fit_labels": np.asarray(labels, dtype="<i8"),
        "fit_article_index": np.repeat(np.arange(len(fit) // 2), 2),
        "fit_source_article_index": np.arange(len(fit) // 2) + 100,
        "fit_parent_active_logits": parent[:, columns].copy(),
        "fit_parent_logsumexp_outside": np.asarray(
            [float(dense_lse(row[outside])) for row in parent]),
        "fit_parent_logsumexp_all": np.asarray([float(dense_lse(row)) for row in parent]),
        "fit_parent_label_logits": parent[np.arange(len(fit)), labels].copy(),
        "edit_parent_active_logits": edit_parent[:, columns].copy(),
        "edit_target_ids": np.asarray(targets, dtype="<i8"),
        "edit_parent_target_logits": edit_parent[np.arange(len(edits)), targets].copy(),
        "edit_outside_rival_max": np.asarray(rivals),
        "edit_outside_rival_id": np.asarray(ids, dtype="<i8"),
        "initial_D": np.asarray(initial_d, dtype="<f8"),
    }


def fixture():
    rng = np.random.Generator(np.random.PCG64(2027010217))
    p = np.asarray([[-1.5, 0.0], [0.0, -1.5]])
    e = np.asarray([[1.0, 0.5], [-0.2, 1.2]])
    f = rng.normal(size=(16, 2))
    parent, target = rng.normal(size=(16, 7)), rng.normal(size=(2, 7))
    columns, labels, targets = np.asarray([1, 4]), np.arange(16) % 7, np.asarray([1, 6])
    arrays = compressed_arrays(p, e, f, 0.8, parent, target, columns,
                               labels, targets, np.asarray([[0.2, -0.3], [0.5, 0.1]]))
    return arrays, parent, target


def analytic_solver_fixture():
    p, e = np.asarray([[-1.0]]), np.asarray([[1.0]])
    f = np.ones((8, 1))
    return compressed_arrays(p, e, f, 1.0, np.zeros((8, 3)), np.zeros((1, 3)),
                             np.asarray([0, 1]), np.zeros(8, dtype=int),
                             np.zeros(1, dtype=int), np.asarray([[1.5, 0.0]]))


def dense_evaluate(arrays, parent, edit_parent, u, lower):
    """Independent full-Gram solve + scalar kernels + 100-digit dense softmax."""
    np_ = len(arrays["protected_hidden"])
    rhs = np.concatenate([np.zeros((np_, u.shape[1])), lower @ u])
    coefficients = np.linalg.solve(arrays["anchor_gram"], rhs)
    centers = np.concatenate([arrays["protected_hidden"], arrays["edit_hidden"]])
    variance = float(arrays["variance"][0])
    delta = scalar_gram(arrays["fit_hidden"], centers, variance) @ coefficients
    edit_delta = scalar_gram(arrays["edit_hidden"], centers, variance) @ coefficients
    dense_delta = np.zeros_like(parent)
    dense_delta[:, arrays["active_columns"]] = delta
    rows, kls, moments = [], [], []
    with localcontext() as context:
        context.prec = 100
        for row, change, label in zip(parent, dense_delta, arrays["fit_labels"]):
            old = [Decimal.from_float(float(x)) for x in row]
            d = [Decimal.from_float(float(x)) for x in change]
            m0, m1 = max(old), max(a + b for a, b in zip(old, d))
            z0 = m0 + sum((a - m0).exp() for a in old).ln()
            z1 = m1 + sum((a + b - m1).exp() for a, b in zip(old, d)).ln()
            expectation = sum((a - z0).exp() * b for a, b in zip(old, d))
            rows.append(z1 - z0 - d[int(label)])
            kls.append(z1 - z0 - expectation)
            moments.append(expectation - d[int(label)])
    endpoint = edit_parent.copy()
    endpoint[:, arrays["active_columns"]] += edit_delta
    margins = []
    for row, label in zip(endpoint, arrays["edit_target_ids"]):
        margins.append(float(row[int(label)] - max(
            v for j, v in enumerate(row) if j != int(label))))
    return {"rows": rows, "kls": kls, "moments": moments,
            "articles": np.asarray([float((rows[2*i] + rows[2*i+1]) / 2)
                                    for i in range(len(rows)//2)]),
            "margins": margins, "coefficients": coefficients,
            "rkhs_squared": float(np.sum(coefficients * (arrays["anchor_gram"] @ coefficients)))}


def exhaustive_cvar(values, k):
    return max(math.fsum(float(values[i]) for i in subset) / k
               for subset in itertools.combinations(range(len(values)), k))
