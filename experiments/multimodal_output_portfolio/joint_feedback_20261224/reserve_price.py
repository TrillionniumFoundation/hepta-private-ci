"""Joint upper support for the worst actor, exposed heads and pathwise resource prices."""
import numpy as np
from scipy.optimize import linprog
from scipy import sparse
from resource_opt import require


def expose(p, x, radius):
    value, w, q, g, _, y, _ = p.value(x)
    lowest = q.argmin(1)
    alpha = np.eye(4)[lowest]
    gap = q-q.min(1, keepdims=True)
    if p.kind == "floor":
        ce, local = p.individual(y)
        values = ce-p.base
        group = np.repeat(p.person, 4)
        marginal = local.ravel()
    else:
        values = np.array([value])
        group = np.zeros(len(q), int)
        marginal = w
    n = len(values)
    costs, gradients = [], []
    for j in range(n):
        c = p.gradient(marginal*(group == j), g, alpha)
        costs.append(values[j]-value)
        gradients.append(c)
    keys, owners, cols, alternatives = {}, [], [], []
    # An alternative exposed coordinate contributes only its extra head gain and price slope.
    for t, m in zip(*np.nonzero((gap <= radius) & (alpha == 0.))):
        if t not in keys:
            keys[t] = len(keys)
            owners.append(group[t])
        mass = np.zeros_like(marginal)
        mass[t] = marginal[t]
        other = alpha.copy()
        other[t] = np.eye(4)[m]
        gradients.append(p.gradient(mass, g, other)-p.gradient(mass, g, alpha))
        costs.append(.5*marginal[t]*gap[t, m])
        cols.append(keys[t])
        alternatives.append((t, m))
    c = np.asarray(gradients)
    costs = np.asarray(costs)
    j = np.asarray(owners, dtype=int)
    a = len(alternatives)
    # z = [person mixture, joint mass on alternative heads]. Each exposed row pays at most its owner.
    budget = sparse.coo_matrix((np.r_[-np.ones(len(j)), np.ones(a)],
                                (np.r_[np.arange(len(j)), np.array(cols, int)],
                                 np.r_[j, np.arange(n, n+a)])), shape=(len(j), n+a)).tocsr()
    support = sparse.hstack((sparse.csr_matrix(c[:, p.free].T), -sparse.csr_matrix(p.A[:, p.free].T)))
    constraints = sparse.vstack((support, sparse.hstack((budget, sparse.csr_matrix((len(j), len(p.B)))))))
    objective = np.r_[costs-c @ x, p.B]
    equality = np.zeros((1, len(objective)))
    equality[0, :n] = 1.
    lp = linprog(objective, A_ub=constraints, b_ub=np.zeros(constraints.shape[0]), A_eq=equality,
                 b_eq=np.ones(1), bounds=(0., None), method="highs",
                 options=dict(primal_feasibility_tolerance=1.e-10, dual_feasibility_tolerance=1.e-10))
    require(lp.success, "support weights")
    # Project candidate masses back to nonnegative simplices and reprice independently.
    z = np.maximum(0., lp.x[:n+a])
    z[:n] /= z[:n].sum()
    if a:
        total = np.bincount(cols, z[n:], minlength=len(j))
        factor = np.minimum(1., z[j]/total.clip(1.e-30))
        z[n:] *= factor[cols]
    require(abs(z[:n].sum()-1.) < 1.e-12 and (not a or (budget @ z).max() < 1.e-12), "projection")
    price = z @ c
    hi, err = p.price(price)
    linear = float(hi-price @ x)
    person = float(z[:n] @ costs[:n])
    head = float(z[n:] @ costs[n:])
    # Rebuild the effective head weights and verify the derivative by direct contraction.
    derived = z[:n][group]
    weights = alpha*derived[:, None]
    for t, (i, m) in enumerate(alternatives):
        weights[i, lowest[i]] -= z[n+t]
        weights[i, m] += z[n+t]
    require(weights.min() > -1.e-12 and abs(weights.sum(1)-derived).max() < 1.e-12, "head prices")
    paired = np.divide(weights, derived[:, None], out=np.zeros_like(weights), where=derived[:, None] > 0.)
    drift = float(abs(p.gradient(marginal*derived, g, paired)-price).max())
    require(min(linear, head, person) > -1.e-10 and drift < 1.e-10 and abs(err) < 1.e-8, "repricing")
    return dict(value=float(value), gap=max(0., linear)+person+head, linear=max(0., linear),
                head=head, actor=person, cap=float(lp.fun), columns=a, radius=radius,
                touched=len(j), priced=int((z[:n] > 1.e-7).sum()), residual=float(err), drift=drift)
