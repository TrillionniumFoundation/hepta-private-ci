"""Original TRAIN numerics, with explicit per-candidate PCG failure receipts."""
import numpy as np
from fit import ALPHAS, compressed, irls

PCG_FAILURE = 'IRLS conjugate-gradient solve did not converge'

def pcg_diagnostics(error):
    frame = None
    trace = error.__traceback__
    while trace is not None:
        if trace.tb_frame.f_code.co_name == 'irls':
            frame = trace.tb_frame
        trace = trace.tb_next
    if frame is None or 'residual' not in frame.f_locals:
        return {'original_solver_frame_available': False}
    v = frame.f_locals
    a, curvature, reg = v['a'], v['curvature'], v['reg']
    gradient, step = v['gradient'], v['step']
    residual = gradient - (a.T @ (curvature * (a @ step)) + reg * step)
    result = dict(original_solver_frame_available=True, alpha=float(v['alpha']),
        irls_iteration=int(v['iterations']), cg_iterations=int(v['cg']) + 1,
        cg_limit=min(500, 2 * len(gradient) + 20), dimension=len(gradient),
        recursive_residual_norm=float(np.linalg.norm(v['residual'])),
        true_linear_residual_norm=float(np.linalg.norm(residual)),
        tolerance=float(v['tolerance']), acceptance_limit=max(float(v['tolerance']) * 10, 1e-9),
        gradient_norm=float(np.linalg.norm(gradient)), curvature_min=float(curvature.min()),
        last_direction_curvature=float(v['denom']), diagnostic_step_used_for_training=False)
    if len(gradient) <= 2048:
        hessian = a.T @ (curvature[:, None] * a) + np.diag(reg)
        eigenvalues = np.linalg.eigvalsh(hessian)
        direct = np.linalg.solve(hessian, gradient)
        result.update(hessian_eigenvalue_min=float(eigenvalues[0]), hessian_eigenvalue_max=float(eigenvalues[-1]),
            hessian_condition_2=float(eigenvalues[-1] / eigenvalues[0]),
            direct_solve_residual_norm=float(np.linalg.norm(hessian @ direct - gradient)),
            direct_solve_is_diagnostic_only=True)
    return result

def candidate_heads_solver_safe(data, hidden=None, *, fold_name, phase):
    x, inv, count, sumy, pos = compressed(data, hidden)
    n, d = count.sum(), x.shape[1]
    mx = np.average(x, axis=0, weights=count)
    scale = np.maximum(np.sqrt(np.average((x - mx) ** 2, axis=0, weights=count)), 1e-6)
    z = (x - mx) / scale
    weighted = z * np.sqrt(count / n)[:, None]
    u, s, vt = np.linalg.svd(weighted, full_matrices=False)
    threshold = np.finfo(np.float64).eps * max(weighted.shape) * (s[0] if len(s) else 0.)
    active = s > threshold
    u, s, vt = u[:, active], s[active], vt[active]
    mean, rate = float(sumy.sum() / n), float(pos.sum() / n)
    logit = float(np.log(rate / (1 - rate)))
    zero = np.zeros(d)
    cost, failure = {'constant': (zero, mean)}, {'constant': (zero, logit)}
    solvers, rejected = {}, {}
    target = (sumy / count - mean) * np.sqrt(count / n)
    projected, reduced = u.T @ target, z @ vt.T
    for alpha in ALPHAS:
        key = 'ridge:' + format(alpha, '.12g')
        w = vt.T @ (s / (s * s + alpha) * projected) / scale
        cost[key] = (w, mean - mx @ w)
        try:
            beta, b, receipt = irls(reduced, count, pos, alpha)
        except ValueError as error:
            if str(error) != PCG_FAILURE:
                raise
            rejected[key] = dict(fold=fold_name, partition=phase, alpha=float(alpha),
                reason=PCG_FAILURE, excluded_from_all_folds=True, training_physical_executions=int(n),
                training_unique_inputs=len(x), numerical_rank=len(s), diagnostic=pcg_diagnostics(error))
            solvers[key] = dict(converged=False, rejection='unchanged PCG residual gate')
            continue
        fw = (vt.T @ beta) / scale
        failure[key] = (fw, b - mx @ fw)
        solvers[key] = receipt
    if hidden is None:
        cw, fw = np.zeros(d), np.zeros(d)
        for cls in range(8):
            take = x[:, cls] == 1
            cn = count[take].sum()
            cm = (sumy[take].sum() + 20 * mean) / (cn + 20)
            cp = (pos[take].sum() + 20 * rate) / (cn + 20)
            cw[cls], fw[cls] = cm, np.log(cp / (1 - cp))
        cost['exe_shrink20'], failure['exe_shrink20'] = (cw, 0.), (fw, 0.)
    stats = dict(physical_executions=int(n), unique_input_rows=len(x), width=d, numerical_rank=len(s),
        solver='weighted centered economy SVD ridge; reduced-span FP64 Newton IRLS with diagonal-PCG; unit physical execution weights',
        svd_matrix_shape=list(weighted.shape), svd_small_dimension=min(weighted.shape),
        rank_threshold=float(threshold), irls=solvers, solver_failures=rejected)
    return cost, failure, stats, x, inv

def require_selected_heads(selected, cost, failure):
    if selected['cost'] not in cost or selected['failure'] not in failure:
        raise ValueError('selected full-training candidate failed; no fallback or reselection allowed')
