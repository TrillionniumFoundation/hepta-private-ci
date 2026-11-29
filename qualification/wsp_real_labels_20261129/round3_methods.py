"""Two distinct direction repairs: statistics-only and one-gradient Fisher."""
import numpy as np
import core


def svd_basis(delta):
    u, values, vt = np.linalg.svd(delta, full_matrices=False)
    return np.einsum('ir,rj->rij', u[:, :16], vt[:16]), values


def shared_lda_basis(x, text, labels, parent):
    """Balanced two-modality class scatter, shared metric, nearest factor."""
    counts = np.bincount(labels, minlength=72)
    if np.any(counts == 0):
        raise ValueError('missing training class')
    means = np.stack([x[labels == c].mean(axis=0) for c in range(72)])
    residual = x-means[labels]
    av_cov = residual.T @ (residual/counts[labels, None])/72
    gap = means-text
    within = .5*av_cov + .25*(gap.T@gap)/72
    centers = .5*(means+text)
    centered = centers-centers.mean(axis=0)
    between = centered.T@centered/72
    ridge = .001*np.trace(within)/within.shape[0]
    ev, vectors = np.linalg.eigh(within+ridge*np.eye(96))
    white = vectors/np.sqrt(ev)
    values, vectors = np.linalg.eigh(white.T@between@white)
    factor = white@vectors[:, -16:]
    factor *= np.linalg.norm(parent)/np.linalg.norm(factor)
    left, _, right = np.linalg.svd(factor.T@parent, full_matrices=False)
    target = factor@(left@right)
    q, spectrum = svd_basis(target-parent)
    return q, {'within_ridge': float(ridge),
               'generalized_eigenvalues': values.tolist(),
               'target_delta_singular_values': spectrum.tolist(),
               'metric_rank': 16, 'old_true_labels_used': True,
               'method_class': 'supervised statistics and spectral solve; no task derivatives'}


def gradient_basis(x, text, labels, parent, probabilities):
    _, gradient = core.objective_gradient(x, text, labels, parent, parent, probabilities)
    q, spectrum = svd_basis(gradient)
    return q, gradient, {'gradient_singular_values': spectrum.tolist(),
                        'gradient_energy_retained': float(np.sum(spectrum[:16]**2)/np.sum(spectrum**2)),
                        'analytic_head_gradient_evaluations': 1,
                        'method_class': 'one analytic task gradient plus secant Fisher local quadratic; not gradient-free'}


def fisher_matrix(j, probabilities):
    expected_j = np.einsum('nc,nck->nk', probabilities, j)
    first = np.einsum('nck,ncl->kl', probabilities[:, :, None]*j, j)
    result = (first-expected_j.T@expected_j)/len(j)
    return .5*(result+result.T)


def constrained_quadratic(hessian, gradient, old_fisher, radius, kl_cap):
    """Solve an SPD quadratic on a ball intersected with a KL ellipsoid.

    The ball multiplier is solved inside each fixed old-KL penalty. The
    resulting old quadratic is monotone in that penalty. Both multipliers
    are explicit; this is not a certificate for the nonlinear network.
    """
    identity = np.eye(len(gradient))
    solves = 0

    def ball_solution(penalty):
        nonlocal solves
        base = hessian+penalty*old_fisher

        def solve(multiplier):
            nonlocal solves
            solves += 1
            return np.linalg.solve(base+multiplier*identity, -gradient)

        alpha = solve(0.)
        if np.linalg.norm(alpha) <= radius:
            return alpha, 0.
        lo, hi = 0., 1.
        while np.linalg.norm(solve(hi)) > radius:
            hi *= 2
            if hi > 2.**60:
                raise ValueError('ball multiplier failed to bracket')
        for _ in range(56):
            mid = .5*(lo+hi)
            if np.linalg.norm(solve(mid)) > radius:
                lo = mid
            else:
                hi = mid
        return solve(hi), hi

    alpha, ball = ball_solution(0.)
    old = float(.5*alpha@old_fisher@alpha)
    penalty = 0.
    if old > kl_cap:
        lo, hi = 0., 1.
        while True:
            alpha, ball = ball_solution(hi)
            if .5*alpha@old_fisher@alpha <= kl_cap:
                break
            hi *= 2
            if hi > 2.**60:
                raise ValueError('old-KL multiplier failed to bracket')
        for _ in range(56):
            mid = .5*(lo+hi)
            alpha, ball = ball_solution(mid)
            if .5*alpha@old_fisher@alpha > kl_cap:
                lo = mid
            else:
                hi = mid
        penalty = hi
        alpha, ball = ball_solution(penalty)
    old = float(.5*alpha@old_fisher@alpha)
    stationarity = (hessian+ball*identity+penalty*old_fisher)@alpha+gradient
    return alpha, {'old_kl_quadratic': old, 'old_kl_cap': kl_cap,
                   'norm': float(np.linalg.norm(alpha)), 'radius': radius,
                   'old_multiplier': penalty, 'radius_multiplier': ball,
                   'linear_solves': solves,
                   'stationarity_max_abs': float(np.max(np.abs(stationarity))),
                   'complementarity': [float(ball*(alpha@alpha-radius**2)),
                                       float(penalty*(old-kl_cap))]}


def fisher_delta(j, parent_scores, labels, q, parent, exact_gradient):
    new = labels < 36
    probabilities = core.softmax(parent_scores)
    residual = probabilities[new]-np.eye(72)[labels[new]]
    gradient = np.einsum('nck,nc->k', j[new], residual)/new.sum()
    exact_projected = np.einsum('rij,ij->r', q, exact_gradient)
    relative_error = np.linalg.norm(gradient-exact_projected)/np.linalg.norm(exact_projected)
    if relative_error > .01:
        raise ValueError('secant loss-gradient relative error exceeds fixed .01 gate')
    new_fisher = fisher_matrix(j[new], probabilities[new])
    old_fisher = fisher_matrix(j[~new], probabilities[~new])
    hessian = new_fisher+.002*np.eye(len(q))
    alpha, record = constrained_quadratic(hessian, gradient, old_fisher,
                                         .20*np.linalg.norm(parent), .01)
    record.update({'secant_gradient_relative_error': float(relative_error),
                   'new_fisher_eigenvalues': np.linalg.eigvalsh(new_fisher).tolist(),
                   'old_fisher_eigenvalues': np.linalg.eigvalsh(old_fisher).tolist(),
                   'predicted_target_nll_delta': float(gradient@alpha+.5*alpha@new_fisher@alpha),
                   'weight_penalty': .001})
    return np.einsum('r,rij->ij', alpha, q), record


def numerical():
    h, g, old = np.eye(2), np.array([-2., -2.]), np.diag([1., 4.])
    alpha, record = constrained_quadratic(h, g, old, 1., .9)
    expected = np.sqrt([11/15, 4/15])
    error = float(np.max(np.abs(alpha-expected)))
    if error > 1e-10 or min(record['old_multiplier'], record['radius_multiplier']) <= 0:
        raise ValueError('two-active-constraint analytic solution mismatch')
    return {'both_active_analytic_error': error, 'two_multiplier_evidence': record}
