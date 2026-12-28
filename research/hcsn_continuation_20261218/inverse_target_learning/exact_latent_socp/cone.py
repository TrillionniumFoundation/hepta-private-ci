"""Canonical SOCP in column-major latent increments and a common margin."""

import numpy as np
from scipy import sparse


class InputRejected(ValueError):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


def maximum_abs(array):
    return float(np.max(np.abs(array))) if np.size(array) else 0.0


def prepare(case, chart, protocol, ledger):
    fields = ("A", "reference", "X", "Q", "L", "B", "bias")
    data = {name: np.asarray(case[name], dtype=np.float64) for name in fields}
    A, reference, X, Q, L, B, bias = (data[name] for name in fields)
    labels_raw = np.asarray(case["labels"])
    if labels_raw.dtype.kind not in ("i", "u"):
        raise InputRejected("integer_labels_required")
    labels = labels_raw.astype(np.int64)
    if A.ndim != 2 or X.ndim != 2 or min(A.shape + X.shape) <= 0:
        raise InputRejected("invalid_A_or_X_shape")
    m, d = A.shape
    n = X.shape[1]
    if (reference.shape != A.shape or X.shape[0] != d or Q.ndim != 2
            or Q.shape[0] != d or L.ndim != 2 or L.shape[0] != d or L.shape[1] < 1
            or B.ndim != 2 or B.shape[1] != m or B.shape[0] < 2
            or bias.shape != (B.shape[0],) or labels.shape != (n,)
            or chart.dimension != m):
        raise InputRejected("shape_mismatch")
    if not all(np.isfinite(value).all() for value in data.values()):
        raise InputRejected("nonfinite_input")
    if np.any(labels < 0) or np.any(labels >= B.shape[0]):
        raise InputRejected("label_out_of_range")
    rho = float(case["rho"])
    floor = float(case.get("gamma_floor", 0.0))
    if not np.isfinite(rho) or rho <= 0 or not np.isfinite(floor) or floor < 0:
        raise InputRejected("invalid_budget_or_gamma_floor")
    tolerance = protocol["checks"]["absolute_tolerance"]
    if maximum_abs(Q.T @ Q - np.eye(Q.shape[1])) > tolerance:
        raise InputRejected("nonorthonormal_Q")
    current_norm = float(np.linalg.norm((A - reference) @ L))
    if current_norm > rho + tolerance:
        raise InputRejected("current_outside_budget")
    with ledger.measure("initial_chart"):
        state = chart.state(A @ X)
        jacobians = chart.jacobians(state)
        ledger.count("chart_forward_evaluations")
        ledger.count("analytic_jacobian_evaluations", X.shape[1])
    with ledger.measure("projected_svd"):
        S = X - Q @ (Q.T @ X)
        left, singular, right = np.linalg.svd(S, full_matrices=True)
        cutoff = protocol["geometry"]["relative_rank_threshold"] * (singular[0] if singular.size else 0)
        retained = singular > cutoff
        rank = int(np.sum(retained))
        reciprocal = np.zeros_like(singular)
        reciprocal[retained] = 1 / singular[retained]
        K = (right[:singular.size].T * reciprocal) @ left[:, :singular.size].T
        null = right[rank:].T
        ledger.count("projected_svd_calls")
    p = state["probability"]
    lower = np.log1p(-p) - np.log(2 - p)
    upper = np.log1p(p) - np.log(p)
    if not np.isfinite(lower).all() or not np.isfinite(upper).all():
        raise InputRejected("nonfinite_exact_latent_box")
    data.update({"labels": labels, "rho": rho, "gamma_floor": floor, "S": S, "K": K,
                 "null": null, "singular": singular, "rank": rank,
                 "rank_cutoff": float(cutoff), "current_norm": current_norm,
                 "lower": lower, "upper": upper, "state": state,
                 "jacobians": jacobians})
    return data


def assemble(data, ledger):
    A, X, B = data["A"], data["X"], data["B"]
    m, n = A.shape[0], X.shape[1]
    variables = m * n + 1
    rows, columns, values, pairs = [], [], [], []
    directional_rows = []
    row = 0
    for sample, truth in enumerate(data["labels"]):
        for other in range(B.shape[0]):
            if other == truth:
                continue
            derivative = (B[truth] - B[other]) @ data["jacobians"][sample]
            directional_rows.append(derivative)
            pairs.append((sample, other))
            rows.extend([row] * (m + 1))
            columns.extend(list(range(sample * m, (sample + 1) * m)) + [variables - 1])
            values.extend((-derivative).tolist() + [1.0])
            row += 1
    margin_matrix = sparse.csc_matrix((values, (rows, columns)), shape=(row, variables))
    identity = sparse.eye(m * n, format="csc")
    gamma_zero = sparse.csc_matrix((m * n, 1))
    positive_box = sparse.hstack((identity, gamma_zero), format="csc")
    negative_box = sparse.hstack((-identity, gamma_zero), format="csc")
    gamma_row = sparse.csc_matrix(([-1.0], ([0], [variables - 1])), shape=(1, variables))
    inequality = sparse.vstack((margin_matrix, positive_box, negative_box, gamma_row), format="csc")
    inequality_b = np.concatenate((np.zeros(row), data["upper"].ravel(order="F"),
                                   -data["lower"].ravel(order="F"), [-data["gamma_floor"]]))
    blocks, right_hand, cones = [], [], []
    if data["null"].shape[1]:
        equality_core = sparse.kron(data["null"].T, sparse.eye(m), format="csc")
        equality = sparse.hstack((equality_core, sparse.csc_matrix((equality_core.shape[0], 1))), format="csc")
        blocks.append(equality)
        right_hand.append(np.zeros(equality.shape[0]))
        cones.append({"kind": "zero", "dimension": equality.shape[0]})
    blocks.append(inequality)
    right_hand.append(inequality_b)
    cones.append({"kind": "nonnegative", "dimension": inequality.shape[0]})
    metric_map = sparse.kron((data["K"] @ data["L"]).T, sparse.eye(m), format="csc")
    soc_tail = sparse.hstack((-metric_map, sparse.csc_matrix((metric_map.shape[0], 1))), format="csc")
    soc = sparse.vstack((sparse.csc_matrix((1, variables)), soc_tail), format="csc")
    soc_b = np.concatenate(([data["rho"]], ((data["A"] - data["reference"]) @ data["L"]).ravel(order="F")))
    blocks.append(soc)
    right_hand.append(soc_b)
    cones.append({"kind": "soc", "dimension": soc.shape[0]})
    matrix = sparse.vstack(blocks, format="csc")
    q = np.zeros(variables)
    q[-1] = -1.0
    ledger.count("socp_assemblies")
    return {"matrix": matrix, "b": np.concatenate(right_hand), "q": q, "cones": cones,
            "pairs": np.asarray(pairs, dtype=np.int64),
            "directional_rows": np.asarray(directional_rows), "variables": variables}


def problem_arrays(problem):
    matrix = problem["matrix"]
    return {"cone_matrix_data": matrix.data, "cone_matrix_indices": matrix.indices,
            "cone_matrix_indptr": matrix.indptr,
            "cone_matrix_shape": np.asarray(matrix.shape, dtype=np.int64),
            "cone_b": problem["b"], "cone_q": problem["q"],
            "margin_pairs": problem["pairs"],
            "margin_directional_rows": problem["directional_rows"]}
