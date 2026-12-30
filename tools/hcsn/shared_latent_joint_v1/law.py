"""A finite shared-latent controlled joint law, with full parameter jets."""
from dataclasses import dataclass
from itertools import product as tuples
from math import prod
from jet import F, Jet, product, square_pair


@dataclass(frozen=True)
class Law:
    w: tuple
    p: tuple

    def __post_init__(self):
        if not 1 <= len(self.w) <= 4 or len(self.p) != len(self.w):
            raise ValueError("latent shape")
        if not self.w or not isinstance(self.w[0], Jet):
            raise ValueError("gate jets required")
        n = self.w[0].n
        m = len(self.p[0])
        if not 1 <= m <= 8:
            raise ValueError("modality count")
        shape = tuple(len(row) for row in self.p[0])
        if any(not 2 <= k <= 4 for k in shape) or prod(shape) > 256:
            raise ValueError("finite support budget")
        if any(len(branch) != m for branch in self.p):
            raise ValueError("conditional branch shape")
        for branch in self.p:
            if tuple(len(row) for row in branch) != shape:
                raise ValueError("common fixed support required")
        one = Jet.const(1, n)
        for row in self.factor_rows():
            if any(not isinstance(a, Jet) or a.n != n or a.v <= 0 for a in row):
                raise ValueError("positive compatible probability jets required")
            if sum(row, Jet.const(0, n)) != one:
                raise ValueError("factor jet not normalized through second order")

    @property
    def n(self):
        return self.w[0].n

    @property
    def K(self):
        return len(self.w)

    @property
    def M(self):
        return len(self.p[0])

    @property
    def shape(self):
        return tuple(len(row) for row in self.p[0])

    def factor_rows(self):
        return (self.w,) + tuple(row for branch in self.p for row in branch)

    def outcomes(self):
        return tuples(*(range(k) for k in self.shape))

    def atom(self, y):
        if len(y) != self.M or any(not 0 <= a < k for a, k in zip(y, self.shape)):
            raise ValueError("outcome outside common support")
        components = []
        component_s = []
        component_t = []
        for h in range(self.K):
            factors = (self.w[h],) + tuple(self.p[h][m][y[m]]
                                          for m in range(self.M))
            components.append(product(factors, self.n))
            logs = tuple(f.log_differentials() for f in factors)
            component_s.append(tuple(sum(log[0][i] for log in logs)
                                     for i in range(self.n)))
            component_t.append(tuple(tuple(sum(log[1][i][j] for log in logs)
                                             for j in range(self.n))
                                       for i in range(self.n)))
        q = sum(components, Jet.const(0, self.n))
        posterior = tuple(c / q for c in components)
        s = tuple(sum(posterior[h].v * component_s[h][i]
                      for h in range(self.K)) for i in range(self.n))
        mean_t = tuple(tuple(sum(posterior[h].v * component_t[h][i][j]
                                 for h in range(self.K))
                             for j in range(self.n)) for i in range(self.n))
        covariance = tuple(tuple(sum(posterior[h].v
                                     * (component_s[h][i] - s[i])
                                     * (component_s[h][j] - s[j])
                                     for h in range(self.K))
                                 for j in range(self.n)) for i in range(self.n))
        t = tuple(tuple(mean_t[i][j] + covariance[i][j] for j in range(self.n))
                  for i in range(self.n))
        density_second = tuple(tuple(t[i][j] + s[i] * s[j]
                                     for j in range(self.n)) for i in range(self.n))
        return {"y": tuple(y), "q": q, "components": tuple(components),
                "posterior": posterior, "component_s": tuple(component_s),
                "component_t": tuple(component_t), "s": s, "t": t,
                "mean_component_t": mean_t, "posterior_score_covariance": covariance,
                "density_second": density_second}


def ten_head(raw):
    """New semantics for the ten scalars; no native forward is called here."""
    if len(raw) != 10 or any(not isinstance(a, Jet) for a in raw):
        raise ValueError("ten complete scalar parameter jets required")
    w = square_pair(raw[0], raw[1])
    p = ((square_pair(raw[2], raw[3]), square_pair(raw[4], raw[5])),
         (square_pair(raw[6], raw[7]), square_pair(raw[8], raw[9])))
    return Law(w, p)


def scalar_quality_moments(law, qualities):
    """Each qualities[m][y_m] depends on its own output, not other outputs/H."""
    if len(qualities) != law.M or any(len(q) != c for q, c in zip(qualities, law.shape)):
        raise ValueError("quality support")
    n, M = law.n, law.M
    z = Jet.const(0, n)
    conditional_means = []
    conditional_variances = []
    for h in range(law.K):
        means = tuple(sum((law.p[h][m][j] * qualities[m][j]
                           for j in range(law.shape[m])), z) for m in range(M))
        variances = tuple(sum((law.p[h][m][j] * qualities[m][j]**2
                               for j in range(law.shape[m])), z) - means[m]**2
                          for m in range(M))
        conditional_means.append(means)
        conditional_variances.append(variances)
    mean = tuple(sum((law.w[h] * conditional_means[h][m]
                      for h in range(law.K)), z) for m in range(M))
    diagonal = tuple(sum((law.w[h] * conditional_variances[h][m]
                          for h in range(law.K)), z) for m in range(M))
    between = tuple(tuple(sum((law.w[h] * (conditional_means[h][m] - mean[m])
                               * (conditional_means[h][k] - mean[k])
                               for h in range(law.K)), z)
                          for k in range(M)) for m in range(M))
    covariance = tuple(tuple(between[m][k] + (diagonal[m] if m == k else z)
                             for k in range(M)) for m in range(M))
    return {"conditional_means": tuple(conditional_means),
            "conditional_variances": tuple(conditional_variances),
            "mean": mean, "diagonal": diagonal, "between": between,
            "covariance": covariance}


def expectation_by_score(atoms, payoffs):
    if not atoms or len(atoms) != len(payoffs):
        raise ValueError("complete common support required")
    n = atoms[0]["q"].n
    if any(f.n != n or a["q"].n != n for a, f in zip(atoms, payoffs)):
        raise ValueError("expectation jet dimensions")
    value = sum(a["q"].v * f.v for a, f in zip(atoms, payoffs))
    gradient = tuple(sum(a["q"].v * (f.g[i] + f.v * a["s"][i])
                         for a, f in zip(atoms, payoffs)) for i in range(n))
    hessian = tuple(tuple(sum(a["q"].v * (f.h[i][j]
                           + f.g[i] * a["s"][j] + f.g[j] * a["s"][i]
                           + f.v * a["density_second"][i][j])
                           for a, f in zip(atoms, payoffs))
                           for j in range(n)) for i in range(n))
    return Jet(value, gradient, hessian)


def marginalization_contract(*, persistent_h, transition_depends_h, payoff_depends_h):
    if persistent_h or transition_depends_h or payoff_depends_h:
        raise ValueError("retain H/belief and the complete event law")
    return "fresh latent marginalization is permitted under the declared contract"
