"""Pareto lower bounds with fixed v8, using one tangent and matrix curvature by class."""
from calibrated import Path, load, norm, np, require, expit, face, dump, brentq



def curvature(panel, c):
    # For j, log(q_j) has Hessian = rho_j(1-rho_j) (x_j-mu)(x_j-mu)' - rho_j Cov.
    x, p, E = panel.x, panel.p0, panel.E[:, None]
    residual = x - np.einsum("ij,ijk->ik", p, x)[:, None, :]
    rho = panel.alpha*p / (panel.beta + panel.alpha*p)
    width = panel.r*norm(residual, axis=2)
    ceilings = np.exp(width)
    floors = np.exp(-width-.125*(panel.r*panel.diam[:,None])**2)
    lo, hi = rho*floors, np.minimum(1., rho*ceilings)
    # Lower bound c times the Hessian of log(q_j) using upper/lower matrices.
    # rho*(1-rho) <= hi*(1-lo), >= lo*(1-hi).
    eps = np.sqrt((p*np.maximum(ceilings-1., 1.-floors)**2).sum(1,keepdims=True))
    acoef = np.where(c >= 0, c*lo*(1-hi), c*hi*(1-lo))
    ccoef = np.where(c >= 0, -c*hi*E, -c*lo/E)
    d = np.where(c >= 0, 1-eps, 1+eps)
    f = np.where(c >= 0, eps**2-eps, eps**2+eps)
    # (mu-mu0)(mu-mu0)' <= eps^2 Cov0 by reweighting and Cauchy-Schwarz.
    coeff = acoef*d + p * (ccoef + acoef*f).sum(1, keepdims=True)
    A = residual.reshape(-1, 768)
    B = A.T @ (coeff.reshape(-1, 1)*A)
    return (B+B.T)/2


def dual(panel, v, mu):
    p, q, rho = panel.fixed(v)
    m = panel.pairs.margin(np.log(q))
    c = -panel.yone/panel.n + mu*panel.pairs.transpose(-panel.pairs.weights*expit(-m))
    B = curvature(panel, c)
    s, U = np.linalg.eigh(B)
    f, g = panel.fixed_value(v, "nll")
    h, k = panel.fixed_value(v, "pair")
    b = g + mu*k - B@v
    d = U.T@b
    # Dual for a quadratic over norm <= r, evaluated at any lambda with B+lambda I positive.
    low = max(0., -s[0])+1e-12
    high = low + norm(b)/panel.r
    for _ in range(60):
        lam = (low+high)/2
        if norm(d/(s+lam)) > panel.r:
            low = lam
        else:
            high = lam
    val = f + mu*(h-panel.fixed_value(panel.v0, "pair")[0])
    lower = val - b@v - .5*v@B@v - .5*(high*panel.r**2 + (d**2/(s+high)).sum())
    return lower, -U@(d/(s+high)), high, s[0]


def solve(panel):
    f0 = panel.fixed_value(panel.v0, "nll")[0]
    p0 = panel.fixed_value(panel.v0, "pair")[0]

    def witness(mu):
        v = panel.v0
        for _ in range(60):
            g = panel.fixed_value(v,"nll")[1] + mu*panel.fixed_value(v,"pair")[1]
            u = face(g, panel.r*(1.-1.e-10))
            if norm(u-v) < 1.e-15:
                break
            v = u
        return v, panel.fixed_value(v,"pair")[0] - p0, norm(g)/panel.r

    mu = brentq(lambda t: witness(t)[1]+1.e-12, 6., 8., xtol=1.e-11)
    v, change, multiplier = witness(mu)
    lb, _, lam, eig = dual(panel, v, mu)
    gain = f0 - panel.fixed_value(v, "nll")[0]
    require(change <= 0 and norm(v) <= panel.r and mu >= 0, "infeasible witness")
    require(eig+lam > 0 and gain <= f0-lb+1e-11, "dual bound")
    return dict(source_nll=f0, source_pair=p0, trade_mu=mu, eigen_min=eig,
                stationarity=multiplier, dual_lambda=lam,
                witness_pair_change=change, feasible_gain=gain, gain_upper=f0-lb+1e-11)


if __name__ == "__main__":
    import sys
    _, _, panels = load(Path(sys.argv[1]))
    result = solve(panels["test"])
    dump(Path(sys.argv[2])/"calibrated_tradeoff.csv", [result])
    print(result)
