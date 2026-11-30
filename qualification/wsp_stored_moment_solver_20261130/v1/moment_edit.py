"""Weight-only moment recovery and rank-constrained output-error compression.

No input examples, network executions, labels, hidden data, or neural gradients.
Population moments are inferred solely from the supplied normalization constants.
"""
import math
import numpy as np
from scipy.special import ndtr

NODES, WEIGHTS = np.polynomial.legendre.leggauss(96)
INV_SQRT_2PI = 1.0 / math.sqrt(2.0 * math.pi)


def phi(x):
    return INV_SQRT_2PI * np.exp(-0.5 * np.square(x))


def bivariate_cdf(a, b, rho):
    """Deterministic Plackett integral after rho=sin(theta).

This integrates a distribution identity, never a network on an input point.
The exact +/-1 limits are handled separately from the interior quadrature.
"""
    a, b, rho = np.broadcast_arrays(np.asarray(a, dtype=np.float64),
                                    np.asarray(b, dtype=np.float64),
                                    np.asarray(rho, dtype=np.float64))
    if not (np.isfinite(a).all() and np.isfinite(b).all()
            and np.isfinite(rho).all() and np.max(np.abs(rho)) <= 1 + 2e-10):
        raise ArithmeticError("invalid Gaussian correlation")
    rho = np.clip(rho, -1.0, 1.0)
    theta = np.arcsin(rho)[..., None]
    t = 0.5 * theta * (NODES + 1)
    sn = np.sin(t); cs2 = np.cos(t) ** 2
    exponent = -(a[..., None] ** 2 + b[..., None] ** 2
                 - 2 * a[..., None] * b[..., None] * sn) / (2 * cs2)
    ans = ndtr(a) * ndtr(b) + (0.5 * theta[..., 0]
        * np.sum(WEIGHTS * np.exp(np.minimum(exponent, 0)), axis=-1) / (2 * math.pi))
    ans = np.where(rho >= 1 - 1e-13, ndtr(np.minimum(a, b)), ans)
    ans = np.where(rho <= -1 + 1e-13, np.maximum(ndtr(a) - ndtr(-b), 0), ans)
    if not np.isfinite(ans).all():
        raise ArithmeticError("nonfinite bivariate probability")
    return np.clip(ans, 0, 1)


def rectified_pair(a, b, rho):
    """E[(Z+a)+ (Y+b)+] and P(Z>-a,Y>-b) for unit Gaussians."""
    a, b, rho = np.broadcast_arrays(np.asarray(a, dtype=np.float64),
                                    np.asarray(b, dtype=np.float64),
                                    np.asarray(rho, dtype=np.float64))
    rho = np.clip(rho, -1, 1)
    cdf = bivariate_cdf(a, b, rho)
    s2 = np.maximum(1 - rho * rho, 1e-30); s = np.sqrt(s2)
    density = np.exp(-(a*a+b*b-2*rho*a*b)/(2*s2))/(2*math.pi*s)
    value = ((rho+a*b)*cdf + a*phi(b)*ndtr((a-rho*b)/s)
             + b*phi(a)*ndtr((b-rho*a)/s) + s2*density)
    lower = np.maximum(-a, -b)
    pplus = ndtr(-lower)
    plus = (1+a*b)*pplus + (lower+a+b)*phi(lower)
    lo, hi = -a, b
    pminus = np.maximum(ndtr(hi)-ndtr(lo), 0)
    minus = ((a*b-1)*pminus - lo*phi(lo) + hi*phi(hi)
             + (b-a)*(phi(lo)-phi(hi)))
    minus = np.where(lo < hi, minus, 0)
    value = np.where(rho >= 1-1e-13, plus, value)
    value = np.where(rho <= -1+1e-13, minus, value)
    return value, cdf


class MomentSystem:
    def __init__(self, w):
        self.w = w
        if set(w) != {"W1","b1","m1","v1","g1","be1","W2","b2",
                      "m2","v2","g2","be2","rank","gate"}:
            raise ValueError("original array names")
        if any(v.dtype != np.float64 or not np.isfinite(v).all() for v in w.values()):
            raise ValueError("finite original float64 arrays")
        if w["W1"].shape != (48,12) or w["W2"].shape != (96,48):
            raise ValueError("fixed original task dimensions")
        if np.any(w["v1"] <= 0) or np.any(w["v2"] <= 0) or np.any(w["g1"] <= 0):
            raise ValueError("positive scales required by this implementation")
        self.pairs = np.triu_indices(48, 1)
        a = w["W1"]
        upper = np.triu_indices(12)
        basis = np.zeros((78,12,12))
        for k,(i,j) in enumerate(zip(*upper)):
            basis[k,i,j] = basis[k,j,i] = 1
        design = np.einsum("ij,kjl,il->ik", a, basis, a)
        seen = np.any(design != 0, axis=0)
        observed = design[:,seen]
        values, _, rank, _ = np.linalg.lstsq(observed, w["v1"], rcond=1e-12)
        if rank != int(seen.sum()):
            raise ArithmeticError("observed covariance coordinates not identified")
        self.base_cov = np.einsum("k,kij->ij", values, basis[seen])
        self.free_basis = basis[~seen]
        self.design_rank = int(rank)
        self.mu = np.linalg.lstsq(a, w["m1"]-w["b1"], rcond=1e-12)[0]
        if np.max(np.abs(a@self.mu+w["b1"]-w["m1"])) > 1e-8:
            raise ArithmeticError("mean equations inconsistent")
        residual = observed@values-w["v1"]
        if np.max(np.abs(residual)/np.maximum(w["v1"],1e-12)) > 1e-8:
            raise ArithmeticError("variance equations inconsistent")
        if np.linalg.eigvalsh(self.base_cov)[0] <= 1e-10:
            raise ArithmeticError("declared zero-completion is not positive definite")
        self.normalized_first = a / np.sqrt(w["v1"])[:,None]
        self.rho_base = self.normalized_first @ self.base_cov @ self.normalized_first.T
        k = np.einsum("ij,kjl,ml->kim", self.normalized_first,
                      self.free_basis,self.normalized_first)
        self.rho_derivative = k[:,self.pairs[0],self.pairs[1]].T
        self.alpha = w["be1"]/w["g1"]
        self.mean = w["g1"]*phi(self.alpha)+w["be1"]*ndtr(self.alpha)
        second = (w["g1"]**2+w["be1"]**2)*ndtr(self.alpha)
        second += w["be1"]*w["g1"]*phi(self.alpha)
        self.diagonal = second-self.mean**2
        self.scales = w["g1"][self.pairs[0]]*w["g1"][self.pairs[1]]
        self.output_pair_products = 2*w["W2"][:,self.pairs[0]]*w["W2"][:,self.pairs[1]]
        if np.max(np.abs(w["W2"]@self.mean+w["b2"]-w["m2"])) > 1e-8:
            raise ArithmeticError("second-layer means inconsistent")
        self.moment_evaluations = 0

    def input_covariance(self, point):
        return self.base_cov + np.einsum("k,kij->ij",point,self.free_basis)

    def moments(self, point, jacobian=False):
        self.moment_evaluations += 1
        rho = self.rho_base[self.pairs] + self.rho_derivative@point
        if np.max(np.abs(rho)) > 1+2e-10:
            raise ArithmeticError("infeasible input covariance correlations")
        value, probability = rectified_pair(self.alpha[self.pairs[0]],
                                           self.alpha[self.pairs[1]],rho)
        c = self.scales*value-self.mean[self.pairs[0]]*self.mean[self.pairs[1]]
        cov = np.diag(self.diagonal)
        cov[self.pairs] = c; cov[self.pairs[1],self.pairs[0]] = c
        predicted = np.einsum("ij,jk,ik->i",self.w["W2"],cov,self.w["W2"])
        residual = (predicted-self.w["v2"])/self.w["v2"]
        jac = None
        if jacobian:
            derivative = (self.scales*probability)[:,None]*self.rho_derivative
            jac = (self.output_pair_products@derivative)/self.w["v2"][:,None]
        if not np.isfinite(cov).all() or not np.isfinite(residual).all():
            raise ArithmeticError("nonfinite stored-moment equation")
        return cov,residual,jac

    def recover(self, max_iterations=40):
        point = np.zeros(len(self.free_basis)); history=[]
        for iteration in range(max_iterations+1):
            cov,residual,jac = self.moments(point,True)
            loss = float(residual@residual)
            row={"iteration":iteration,"squared_relative_moment_residual":loss,
                 "maximum_relative_moment_residual":float(np.max(np.abs(residual))),
                 "input_covariance_minimum_eigenvalue":float(np.linalg.eigvalsh(self.input_covariance(point))[0])}
            history.append(row)
            if row["maximum_relative_moment_residual"] <= 1e-8:
                return point,cov,{"status":"STORED_MOMENTS_RECONCILED","iterations":iteration,
                    "moment_evaluations":self.moment_evaluations,"history":history,
                    "population_law_uniqueness_proven":False}
            if iteration == max_iterations:break
            delta = np.linalg.lstsq(jac,-residual,rcond=1e-12)[0]
            accepted=False
            for backtrack in range(26):
                scale=2.0**(-backtrack);candidate=point+scale*delta
                if np.linalg.eigvalsh(self.input_covariance(candidate))[0] <= 1e-10:continue
                _,new_residual,_=self.moments(candidate)
                if float(new_residual@new_residual) < loss:
                    row["step_scale"]=scale;point=candidate;accepted=True;break
            if not accepted:
                return point,cov,{"status":"ABSTAIN_NO_FEASIBLE_DESCENT","iterations":iteration,
                    "moment_evaluations":self.moment_evaluations,"history":history,
                    "population_law_uniqueness_proven":False}
        return point,cov,{"status":"ABSTAIN_MOMENT_RESIDUAL","iterations":max_iterations,
            "moment_evaluations":self.moment_evaluations,"history":history,
            "population_law_uniqueness_proven":False}


def weighted_compress(w,cov,mean,rank=12,output_scale=True):
    values,vectors=np.linalg.eigh((cov+cov.T)/2)
    if values[0] < -1e-9*max(float(values[-1]),1):
        raise ArithmeticError("inferred feature covariance is not PSD")
    values=np.maximum(values,0)
    keep=values>max(float(values[-1])*1e-12,1e-15)
    root=(vectors*np.sqrt(values))@vectors.T
    inverse=(vectors[:,keep]/np.sqrt(values[keep]))@vectors[:,keep].T
    scale=w["g2"]/np.sqrt(w["v2"]) if output_scale else np.ones(96)
    u,s,vt=np.linalg.svd((scale[:,None]*w["W2"])@root,full_matrices=False)
    U=(u[:,:rank]*s[:rank])/scale[:,None]
    V=vt[:rank]@inverse
    b=w["b2"]+(w["W2"]-U@V)@mean
    return {"U":U,"V":V,"b":b},{"feature_covariance_rank":int(keep.sum()),
        "feature_covariance_min_eigenvalue_before_clip":float(np.linalg.eigvalsh(cov)[0]),
        "truncated_weighted_singular_energy":float(np.square(s[rank:]).sum()),
        "statistical_metric_includes_output_normalization":output_scale}


def naive_compress(w,mean,center=True,output_scale=False):
    scale=w["g2"]/np.sqrt(w["v2"]) if output_scale else np.ones(96)
    u,s,vt=np.linalg.svd(scale[:,None]*w["W2"],full_matrices=False)
    U=(u[:,:12]*s[:12])/scale[:,None];V=vt[:12]
    b=w["b2"]+(w["W2"]-U@V)@mean if center else w["b2"].copy()
    return {"U":U,"V":V,"b":b}


def check_candidate(candidate):
    if set(candidate)!={"U","V","b"}:raise ValueError("candidate keys")
    for k,shape in (("U",(96,12)),("V",(12,48)),("b",(96,))):
        a=candidate[k]
        if a.shape!=shape or a.dtype!=np.float64 or not np.isfinite(a).all() or np.max(np.abs(a))>1e6:
            raise ValueError("candidate format: "+k)


def population_error(w,candidate,cov,mean):
    scale=w["g2"]/np.sqrt(w["v2"])
    delta=candidate["U"]@candidate["V"]-w["W2"]
    bias=delta@mean+candidate["b"]-w["b2"]
    weighted=scale[:,None]*delta
    numerator=float(np.sum((weighted@cov)*weighted)+np.square(scale*bias).sum())
    reference=scale[:,None]*w["W2"]
    denominator=float(np.sum((reference@cov)*reference))
    return numerator/denominator
