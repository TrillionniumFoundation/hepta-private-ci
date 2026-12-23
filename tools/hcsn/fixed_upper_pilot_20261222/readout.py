"""General fixed-feature regularized CE/Newton and quadratic readout solvers."""
import math
import time
import numpy as np
from prepare import ensure


def classification(logits, labels):
    ensure(logits.ndim == 2 and logits.shape[0] == len(labels) and np.isfinite(logits).all(), "invalid logits")
    shifted = logits-logits.max(axis=1, keepdims=True)
    exponentials = np.exp(shifted)
    sums = exponentials.sum(axis=1, keepdims=True)
    losses = np.log(sums[:, 0])-shifted[np.arange(len(labels)), labels]
    probabilities = exponentials/sums
    return dict(mean_ce=float(losses.mean()), sum_ce=float(losses.sum()),
                correct=int(np.sum(logits.argmax(axis=1) == labels)), rows=len(labels),
                accuracy=float(np.mean(logits.argmax(axis=1) == labels))), probabilities


class Head:
    def __init__(self, x, labels, prior, strength=1.0):
        self.x, self.labels, self.prior = np.array(x, copy=True), np.array(labels, copy=True), np.array(prior, copy=True)
        self.strength = strength
        ensure(self.x.ndim == 2 and self.prior.ndim == 2 and self.x.shape[1] == self.prior.shape[0], "head dimensions differ")
        ensure(self.labels.shape == (len(self.x),) and np.issubdtype(self.labels.dtype, np.integer), "invalid labels")
        ensure(len(self.x) > 0 and np.isfinite(self.x).all() and np.isfinite(self.prior).all(), "nonfinite head input")
        ensure(np.all((self.labels >= 0) & (self.labels < self.prior.shape[1])) and strength > 0 and math.isfinite(strength), "invalid head target or penalty")
        self.target = np.eye(self.prior.shape[1])[self.labels]
        self.counts = dict(objective=0, gradient=0, hessian=0, spd_solve=0, lstsq=0)

    def value(self, weights):
        self.counts['objective'] += 1
        ensure(weights.shape == self.prior.shape and np.isfinite(weights).all(), "invalid head weights")
        logits = self.x@weights
        metrics, probability = classification(logits, self.labels)
        penalty = self.strength*np.sum((weights-self.prior)**2)/2
        objective = metrics['sum_ce']+float(penalty)
        ensure(math.isfinite(objective), "nonfinite head objective")
        return {**metrics, 'prior_penalty': float(penalty), 'objective': objective}, probability

    def gradient(self, weights, probability):
        self.counts['gradient'] += 1
        gradient = self.x.T@(probability-self.target)+self.strength*(weights-self.prior)
        ensure(np.isfinite(gradient).all(), "nonfinite head gradient")
        return gradient

    def hessian(self, probability):
        self.counts['hessian'] += 1
        classes, size = self.prior.shape[1], self.prior.size
        covariance = probability[:, :, None]*np.eye(classes)-probability[:, :, None]*probability[:, None, :]
        result = np.einsum('ni,nj,nab->iajb', self.x, self.x, covariance, optimize=True).reshape(size, size)
        result += self.strength*np.eye(size)
        ensure(np.isfinite(result).all(), "nonfinite head Hessian")
        return result


def newton(head, settings, trace, check=lambda: None):
    """Mutable trace retains every accepted state and attempted candidate."""
    start, cpu = time.perf_counter(), time.process_time()
    weights = head.prior.copy()
    trace.update(status='running', states=[], trials=[], solves=[])
    try:
        check()
        value, probability = head.value(weights)
        for iteration in range(settings['max_iterations']+1):
            check()
            gradient = head.gradient(weights, probability)
            norm = float(np.max(np.abs(gradient)))
            if iteration == 0:
                trace['threshold'] = settings['stationarity_relative']*(1+norm)
            trace['states'].append(dict(iteration=iteration, weights=weights.tolist(),
                                        gradient=gradient.tolist(), gradient_inf=norm, **value))
            if norm <= trace['threshold']:
                trace['status'] = 'stationary'
                break
            if iteration == settings['max_iterations']:
                trace['status'] = 'iteration_limit'
                break
            hessian = head.hessian(probability)
            factor = np.linalg.cholesky(hessian)
            direction = np.linalg.solve(factor.T, np.linalg.solve(factor, -gradient.ravel())).reshape(weights.shape)
            head.counts['spd_solve'] += 1
            solve_residual = float(np.max(np.abs(hessian@direction.ravel()+gradient.ravel()))/(1+norm))
            ensure(np.isfinite(direction).all() and solve_residual < 1e-10, "head Newton solve failed")
            slope = float(np.sum(gradient*direction))
            ensure(slope < 0, "head Newton direction is not descent")
            trace['solves'].append(dict(iteration=iteration, direction=direction.tolist(), scaled_residual=solve_residual))
            accepted = False
            for backtracks in range(settings['max_backtracks']+1):
                check()
                alpha = settings['shrink']**backtracks
                proposed = weights+alpha*direction
                finite = bool(np.isfinite(proposed).all())
                entry = dict(iteration=iteration, alpha=alpha, weights=proposed.tolist() if finite else None,
                             finite=finite, accepted=False)
                trace['trials'].append(entry)
                ensure(finite, 'nonfinite Newton candidate; reconstruct from retained direction and alpha')
                candidate, candidate_p = head.value(proposed)
                armijo = value['objective']+settings['armijo_c']*alpha*slope
                accepted = candidate['objective'] <= armijo
                entry.update(objective=candidate['objective'], armijo_bound=armijo, accepted=accepted)
                if accepted:
                    weights, value, probability = proposed, candidate, candidate_p
                    break
            if not accepted:
                trace['status'] = 'line_search_failed'
                break
        return weights
    except Exception as error:
        trace.update(status='failed', error=dict(type=type(error).__name__, message=str(error)))
        raise
    finally:
        trace['timing'] = dict(wall_seconds=time.perf_counter()-start, cpu_seconds=time.process_time()-cpu)
        trace['counts'] = head.counts.copy()


def ridge(head, trace, check=lambda: None):
    start, cpu = time.perf_counter(), time.process_time()
    check()
    x = np.vstack((head.x, math.sqrt(head.strength)*np.eye(head.x.shape[1])))
    y = np.vstack((head.target, math.sqrt(head.strength)*head.prior))
    weights, _, rank, singular = np.linalg.lstsq(x, y, rcond=None)
    head.counts['lstsq'] += 1
    normal = head.x.T@(head.x@weights-head.target)+head.strength*(weights-head.prior)
    residual = float(np.max(np.abs(normal))/(1+np.max(np.abs(head.x.T@head.target+head.strength*head.prior))))
    ensure(np.isfinite(weights).all() and residual < 1e-10, "ridge solve failed")
    trace.update(status='solved', weights=weights.tolist(), rank=int(rank), singular_values=singular.tolist(),
        normal_scaled_residual=residual,
        squared_objective=float(np.sum((head.x@weights-head.target)**2)+head.strength*np.sum((weights-head.prior)**2)),
        timing=dict(wall_seconds=time.perf_counter()-start, cpu_seconds=time.process_time()-cpu), counts=head.counts.copy())
    return weights
