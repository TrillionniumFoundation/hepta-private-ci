"""Independent sign enumeration for the portfolio quality floor."""
from itertools import product
import json
import numpy as np
from scipy.optimize import linprog
from mixture import portfolio


def check(seed=47501461):
    d = np.array([[1.,0.,-1.],[0.,1.,-1.]])
    c = np.array([[.8,.4],[.4,.8],[.5,.5]])
    z = np.array([.8,.2])
    x, u = portfolio(d,c,z,.01)
    assert np.max(abs(x-[.7,.3])) < 1.e-6 and abs(u-.62)<1.e-12
    rng = np.random.default_rng(seed)
    gaps = []
    nonzero = 0
    for _ in range(100):
        d = rng.dirichlet(np.ones(4),5)-rng.dirichlet(np.ones(4))
        c = rng.random((4,3))
        z = rng.random(5)-.3
        eps = .01
        pick,bound = portfolio(d,c,z,eps)
        # Explicitly include every extreme signed error for every possible truth.
        errors = np.array(list(product((-eps,eps),repeat=4)))
        perturbed = (c.T[:,None,:]+errors[None]).reshape(-1,4)
        a = np.vstack([np.ones(5),-perturbed@d.T])
        b = np.zeros(len(a))
        b[0] = 1.
        ref = linprog(-z,A_ub=a,b_ub=b,options={"primal_feasibility_tolerance":1.e-10,
                                                "dual_feasibility_tolerance":1.e-10})
        assert ref.success
        assert min(pick)>=0. and np.max(a@pick-b)<1.e-12
        assert z@pick <= -ref.fun+1.e-9 <= bound+2.e-9
        gaps.append([bound+ref.fun,-ref.fun-z@pick])
        nonzero += int(z@pick>1.e-10)
    return dict(seed=seed, trials=len(gaps), positive=nonzero,
                analytic_weights=x.tolist(),analytic_upper=u,
                max_upper_excess=max(row[0] for row in gaps),
                max_interior_loss=max(row[1] for row in gaps))


if __name__=="__main__":
    print(json.dumps(check(),indent=2,allow_nan=False))
