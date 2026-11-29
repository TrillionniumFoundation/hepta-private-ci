"""One derivative-assisted local solve for the actual BP objective."""
import numpy as np
import core
from round3_methods import svd_basis, fisher_matrix


def solve_ball(hessian, gradient, radius):
    values, vectors = np.linalg.eigh(hessian)
    if values.min() <= 0:
        raise ValueError('local objective is not positive definite')
    transformed = vectors.T@gradient
    def alpha(multiplier):
        return -vectors@(transformed/(values+multiplier))
    result = alpha(0.); multiplier = 0.
    if np.linalg.norm(result) > radius:
        lo, hi = 0., 1.
        while np.linalg.norm(alpha(hi)) > radius:
            hi *= 2
            if hi > 2.**60:
                raise ValueError('radius dual bracket')
        for _ in range(56):
            mid = .5*(lo+hi)
            if np.linalg.norm(alpha(mid)) > radius:
                lo = mid
            else:
                hi = mid
        multiplier = hi; result = alpha(multiplier)
    return result, {'radius_multiplier':multiplier,
        'stationarity_max_abs':float(np.max(np.abs(hessian@result+gradient+multiplier*result))),
        'norm':float(np.linalg.norm(result)), 'radius':radius,
        'complementarity':float(multiplier*(result@result-radius**2)),
        'local_hessian_eigenvalues':values.tolist()}


def compile_head(x, text, labels, parent):
    z,(u,v,an,bn) = core.scores(x,text,parent,cache=True)
    p = core.softmax(z); new = labels < 36
    _, full_gradient = core.objective_gradient(x,text,labels,parent,parent,p)
    q, singular = svd_basis(full_gradient); responses = []
    for direction in q:
        da,db = x@direction,text@direction
        du = (da-u*np.sum(da*u,axis=1,keepdims=True))/an
        dv = (db-v*np.sum(db*v,axis=1,keepdims=True))/bn
        response = 12*(du@v.T+u@dv.T)
        response -= response.mean(axis=1,keepdims=True); responses.append(response)
    j = np.stack(responses,axis=-1)
    gradient = np.einsum('rij,ij->r',q,full_gradient)
    contracted = np.einsum('nck,nc->k',j[new],p[new]-np.eye(72)[labels[new]])/new.sum()
    error = np.linalg.norm(contracted-gradient)/np.linalg.norm(gradient)
    if error > .01:
        raise ValueError('unchanged analytic derivative consistency gate')
    new_fisher,old_fisher = fisher_matrix(j[new],p[new]),fisher_matrix(j[~new],p[~new])
    hessian = new_fisher+old_fisher+.002*np.eye(len(q))
    alpha, evidence = solve_ball(hessian,gradient,.20*np.linalg.norm(parent))
    evidence.update({'objective':'target CE + 1.0 old KL + .001 weight delta squared',
        'extra_hard_kl_constraint':False,'gradient_jvp_relative_error':float(error),
        'gradient_energy_retained':float(np.sum(singular[:16]**2)/np.sum(singular**2)),
        'predicted_target_nll_delta':float(gradient@alpha+.5*alpha@new_fisher@alpha),
        'predicted_retained_kl':float(.5*alpha@old_fisher@alpha),
        'predicted_source_objective_delta':float(gradient@alpha+.5*alpha@hessian@alpha),
        'analytic_head_gradients':1,'analytic_jvps':16,'finite_training_probes':0,
        'optimizer_updates':0,'method_class':'one gradient and exact-JVP local objective compilation; derivative-assisted'})
    return np.einsum('r,rij->ij',alpha,q),evidence


def numerical():
    alpha,record = solve_ball(np.eye(2),np.array([-2.,-2.]),1.)
    error = float(np.max(np.abs(alpha-np.sqrt(.5))))
    if error > 1e-10:
        raise ValueError('independent ball solution')
    return {'analytic_ball_solution_error':error,'evidence':record}
