"""One supporting plane for each possible stopping date on each full calendar history."""
import numpy as np
from bounded_risk import PRIMARY, ce, curve
from dates_opt import FEES
from debit import PRICES
from filtered_data import opening, probability, history, estimates, PHYS
from rebalance_price import ROUTES, probability as mix
from resource_opt import require

PREFIX = np.tri(4)
WEIGHT = np.tril(np.ones((4, 4)), -1)+np.diag(np.arange(4, 0, -1))
SCENARIO = mix(ROUTES)


def root(x, mean, kind):
    if kind == "mean":
        return -x
    return ce(x, mean, PRIMARY if kind == "risk" else None)


class Market:
    def __init__(self, panel, q, v, design, prior):
        x = panel["x"]
        self.groups = panel["ids"]
        self.w = panel["w"]
        self.scales = np.array(design["scales"])
        h = history(x, design["cuts"])
        self.leaf = h[:, -1]
        require(np.array_equal(ROUTES[self.leaf], h), "tree")
        self.p = mix(h)
        self.mean = float(self.w @ self.p.mean(1))
        self.members = [np.flatnonzero(self.leaf == j) for j in range(16)]
        self.base, self.tilt = probability(q, panel["colors"], panel["target"])
        start = opening(x, prior)
        # Only three short quadratic forms enter the optimizer. Targets stay in the evaluator.
        fixed, cross, gram = [], [], []
        for k, (a, b) in enumerate(PHYS):
            offset = start[:, a:b]-panel["y"][:, a:b]
            u = v[..., a:b]-start[:, None, None, a:b]
            scale = (b-a)*self.scales[1+k]
            fixed.append((offset**2).sum(1)/scale)
            cross.append(np.einsum("ni,nsti->nst", offset, u)/scale)
            gram.append((u @ u.swapaxes(-2, -1))/scale)
        self.fixed = np.stack(fixed, 1)
        self.cross = np.stack(cross, 2)
        self.gram = np.stack(gram, 2)

    def losses(self, orders):
        # [record, trade time, asset] for a complete contingent plan. Evaluate each paid prefix.
        p = self.base[:, None]+np.einsum("nstj,nj->nst", self.tilt, orders[:, :, 0])
        require(p.min() > 0., "text probability")
        position = orders[:, None, None, :, 1:].transpose(0, 1, 4, 2, 3)*PREFIX
        direction = np.einsum("nsmij,nsmtj->nsmti", self.gram, position)
        cross = self.cross[..., None, :]
        error = self.fixed[:, None, :, None]+((2.*cross+direction)*position).sum(-1)
        loss = np.concatenate(((-np.log(p)/self.scales[0])[..., None], error.swapaxes(2, 3)), -1)
        fee = (np.cumsum(orders @ PRICES, 1)/16.+FEES)/256.
        peak = loss.max(-1)
        y = 1.-loss.sum(-1)/8.-peak/2.-fee[:, None]
        # One subgradient at ties.
        at = loss == peak[..., None]
        marginal = .125+.5*at/at.sum(-1, keepdims=True)
        jac = np.empty((*loss.shape[:3], 4, 4))
        jac[..., 0] = -self.tilt/(p[..., None]*self.scales[0])
        jac[..., 1:] = 2.*(direction+cross).transpose(0, 1, 3, 4, 2)*PREFIX[..., None]
        jac *= marginal[..., None, :]
        jac += PREFIX[..., None]*np.array(PRICES)/4096.
        require(np.isfinite(jac).all() and np.isfinite(y).all(), "returns")
        return loss, fee, y, jac

    def planes(self, table, kind):
        """For each leaf and each voluntary stopping date, integrate expiry with common pricing."""
        loss, fee, y, jac = self.losses(table[self.leaf, :, :4])
        n, seeds, dates = y.shape
        require(kind in ("risk", "mean", "exp"), "risk coordinate")
        value = np.zeros((16, 4))
        derivative = np.zeros((16, 4, 4, 6))
        for high in range(1 if kind == "mean" else 2):
            if kind == "mean":
                m, slope = -y, 1.
            else:
                m, slope, _ = curve(y, float(high), PRIMARY if kind == "risk" else None)
            weighted = (self.w[:, None, None]/seeds)*slope
            cost = m.mean(1)*self.w[:, None]
            grad = np.einsum("nst,nstjk->ntjk", weighted, jac)
            for leaf, rows in enumerate(self.members):
                if not len(rows):
                    continue
                if kind == "mean":
                    matrix = WEIGHT/4.
                else:
                    weights = SCENARIO[leaf] if high else 1.-SCENARIO[leaf]
                    matrix = np.tril(np.broadcast_to(weights, (4, 4)), -1)
                    matrix += np.diag(weights[::-1].cumsum()[::-1])
                    matrix /= 4.
                value[leaf] += matrix @ cost[rows].sum(0)
                derivative[leaf, :, :, :4] += np.einsum("ij,jtu->itu", matrix, grad[rows].sum(0))
        require(np.isfinite(value).all() and np.isfinite(derivative).all(), "supports")
        return value, derivative


def market(root, panel, body, fit, design):
    q, v = estimates(root, panel, body, fit)
    return Market(panel, q, v, design, fit["stats"]["prior"])
