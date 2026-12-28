"""Unexecuted exact safe-state elimination for an already bound fixed policy."""
from fractions import Fraction


def need(condition, message):
    if not condition:
        raise ValueError(message)


def reduce_gap_states(advantages, selected_edges, distinguished):
    """Reconstruct all V-f values from a smaller triangular gap system.

    advantages[s] is the original exact row backup on f, minus f[s].
    selected_edges[s] contains (normalized_probability, child) pairs from the
    same original row. Terminal rows are empty. Provenance, action membership,
    normalized original-law identity and resource limits are external binding
    obligations. This helper does not parse or normalize a transition law.
    """
    need(type(advantages) in (tuple, list) and
         type(selected_edges) in (tuple, list) and
         0 < len(advantages) == len(selected_edges) <= 319,
         "bounded complete state axis")
    n = len(advantages)
    need(type(distinguished) in (tuple, list) and
         0 < len(distinguished) <= 3 and
         all(type(s) is int and 0 <= s < n for s in distinguished) and
         list(distinguished) == sorted(set(distinguished)),
         "ordered distinct bounded distinguished states")
    index = {s: j for j, s in enumerate(distinguished)}
    m = len(index)
    for state, (advantage, edges) in enumerate(zip(advantages, selected_edges)):
        need(type(advantage) is Fraction and
             (state in index or advantage >= 0),
             "exact advantage, nonnegative outside distinguished states")
        need(type(edges) in (tuple, list) and len(edges) <= 64,
             "complete bounded original row")
        for edge in edges:
            need(type(edge) in (tuple, list) and len(edge) == 2,
                 "normalized probability and child")
            probability, child = edge
            need(type(probability) is Fraction and probability >= 0 and
                 type(child) is int and state < child < n,
                 "nonnegative strict DAG edge")
        need(not edges or sum((p for p, _ in edges), Fraction(0)) == 1,
             "terminal or completely normalized continuation row")

    alpha = [Fraction(0) for _ in range(n)]
    beta = [[Fraction(0) for _ in range(m)] for _ in range(n)]
    for state in range(n - 1, -1, -1):
        if state in index:
            beta[state][index[state]] = Fraction(1)
            continue
        alpha[state] = advantages[state]
        for probability, child in selected_edges[state]:
            alpha[state] += probability * alpha[child]
            for j in range(m):
                beta[state][j] += probability * beta[child][j]
        need(alpha[state] >= 0 and all(b >= 0 for b in beta[state]),
             "nonnegative eliminated safe-state coefficients")

    d, matrix = [], []
    for row_index, state in enumerate(distinguished):
        offset = advantages[state]
        row = [Fraction(0) for _ in range(m)]
        for probability, child in selected_edges[state]:
            offset += probability * alpha[child]
            for j in range(m):
                row[j] += probability * beta[child][j]
        need(all(row[j] == 0 for j in range(row_index + 1)) and
             all(x >= 0 for x in row), "strictly upper triangular gap system")
        d.append(offset)
        matrix.append(row)

    gap = [Fraction(0) for _ in range(m)]
    for j in range(m - 1, -1, -1):
        gap[j] = d[j] + sum((matrix[j][k] * gap[k]
                            for k in range(j + 1, m)), Fraction(0))
    differences = []
    for state in range(n):
        differences.append(alpha[state] + sum((beta[state][j] * gap[j]
                                               for j in range(m)), Fraction(0)))
    for state in range(n):
        residual_value = advantages[state] + sum(
            (p * differences[child] for p, child in selected_edges[state]),
            Fraction(0))
        need(differences[state] == residual_value,
             "full original advantage-recurrence residual is exactly zero")
    gap_feasible = all(v >= 0 for v in gap)
    need(gap_feasible == all(v >= 0 for v in differences),
         "distinguished signs equivalent to complete statewise floors")
    return {"distinguished": tuple(distinguished), "gap_differences": tuple(gap),
            "offset": tuple(d), "matrix": tuple(tuple(r) for r in matrix),
            "alpha": tuple(alpha), "beta": tuple(tuple(r) for r in beta),
            "all_differences": tuple(differences), "feasible": gap_feasible,
            "complete_recurrence_residual_rows": n,
            "original_law_binding_requires_external_validation": True}
