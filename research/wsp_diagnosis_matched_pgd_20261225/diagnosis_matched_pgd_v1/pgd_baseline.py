"""Fixed-step closed-ball projected GD for the existing matched quadratic."""
from fractions import Fraction
import time
import math
import numpy as np
import matched_core as core

STEPS = 1024

def norm2(value):
    return sum(core.fq(v) ** 2 for v in np.asarray(value).flat)

def setup(stats, rows, R):
    G = stats['G']; N = stats['N'][list(rows)]
    assert G.dtype == N.dtype == np.float64 and np.array_equal(G, G.T)
    if not R:
        return {'lr': 0., 'L_upper': 0., 'zero_radius': True}
    rounded_g2 = norm2(G)
    upper = core.sqrt_out(max(stats['g2'], rounded_g2), True)
    assert upper > 0
    rate = core.outward(1 / core.fq(upper), False)
    assert rate > 0 and core.fq(rate) * core.fq(upper) <= 1
    assert core.fq(upper) ** 2 >= rounded_g2 and core.fq(upper) ** 2 >= stats['g2']
    return {'lr': rate, 'L_upper': upper, 'zero_radius': False,
            'exact_Gram_g2': core.rr(stats['g2']), 'rounded_G_g2': core.rr(rounded_g2),
            'rate_rule': 'downward reciprocal of upward max Frobenius bound'}

def project_ball(proposal, R):
    """Interior identity; outside gets the frozen numerical inward guard."""
    value = np.asarray(proposal, dtype=np.float64)
    assert np.isfinite(value).all()
    before = norm2(value); radius2 = core.fq(R) ** 2
    if before <= radius2:
        return value.copy(), {'outside': False, 'norm2': before}
    upper = core.sqrt_out(before, True)
    scale = core.outward(core.fq(R) * (1 - Fraction(1, 1 << 40)) / core.fq(upper), False)
    result = value * scale
    after = norm2(result)
    assert (core.fq(R) * (1 - core.NORM_TOL)) ** 2 <= after <= radius2
    return result, {'outside': True, 'norm2': after}

def loss_numpy(D, G, N, C):
    return .5 * float(np.sum(D * (D @ G))) - float(np.sum(D * N)) + C

def numpy_reference(stats, rows, R, steps=STEPS):
    N = stats['N'][list(rows)]; G = stats['G']; C = float(stats['C_exact'])
    if not R:
        return np.zeros_like(N), {'updates': 0}
    settings = setup(stats, rows, R); D = core.project_sphere(N, R)
    trace = []; radius2 = core.fq(R) ** 2
    for step in range(1, steps + 1):
        proposal = D - settings['lr'] * (D @ G - N)
        # Independent NumPy normalization reference, not the exact projector.
        if sum(Fraction.from_float(float(x)) ** 2 for x in proposal.flat) > radius2:
            D = proposal * ((R * (1 - 2 ** -40)) / np.linalg.norm(proposal))
        else:
            D = proposal.copy()
        trace.append(loss_numpy(D, G, N, C))
    return D, {'updates': steps, 'losses': trace}

def projected_gd(stats, rows, R, progress=None, steps=STEPS):
    import torch
    start = time.process_time(); wall = time.perf_counter()
    N = stats['N'][list(rows)]
    if not R:
        return np.zeros_like(N), {'actual_updates': 0, 'zero_radius': True,
                                 'CPU_seconds': time.process_time() - start,
                                 'wall_seconds': time.perf_counter() - wall}
    assert torch.get_num_threads() == 1 and steps > 0
    settings = setup(stats, rows, R)
    D = torch.nn.Parameter(torch.from_numpy(core.project_sphere(N, R).copy()))
    G = torch.from_numpy(stats['G'].copy()); n = torch.from_numpy(N.copy())
    C = float(stats['C_exact']); tol = 2 ** -40 * max(1., C)
    optimizer = torch.optim.SGD([D], lr=settings['lr'], momentum=0., weight_decay=0., foreach=False)
    updates = 0; outside = 0; trace = []; min_loss = None; min_step = None
    callback_CPU = callback_wall = projection_CPU = projection_wall = 0.
    gradient_update_CPU = gradient_update_wall = 0.
    maximum_positive_increase = 0.; positive_increases = 0; min_norm2 = None; max_norm2 = None
    initial_loss = loss_numpy(D.detach().numpy(), stats['G'], N, C)
    previous_loss = initial_loss
    def notify(event):
        nonlocal callback_CPU, callback_wall
        if progress is not None:
            c = time.process_time(); w = time.perf_counter(); progress(event)
            callback_CPU += time.process_time() - c; callback_wall += time.perf_counter() - w
    for step in range(1, steps + 1):
        notify({'phase': 'pgd_update_intent', 'step': step, 'actual_updates_completed': updates})
        gradient_start = time.process_time(); gradient_wall = time.perf_counter()
        optimizer.zero_grad(set_to_none=True)
        objective = .5 * (D * (D @ G)).sum() - (D * n).sum() + C
        assert bool(torch.isfinite(objective)); objective.backward()
        assert G.grad is None and n.grad is None and bool(torch.isfinite(D.grad).all())
        optimizer.step(); updates += 1
        gradient_update_CPU += time.process_time() - gradient_start
        gradient_update_wall += time.perf_counter() - gradient_wall
        notify({'phase': 'pgd_raw_update_complete', 'step': step, 'actual_updates_completed': updates})
        c = time.process_time(); w = time.perf_counter()
        projected, info = project_ball(D.detach().numpy(), R)
        with torch.no_grad():
            D.copy_(torch.from_numpy(projected))
        projection_CPU += time.process_time() - c; projection_wall += time.perf_counter() - w
        outside += int(info['outside'])
        min_norm2 = info['norm2'] if min_norm2 is None else min(min_norm2, info['norm2'])
        max_norm2 = info['norm2'] if max_norm2 is None else max(max_norm2, info['norm2'])
        current_loss = loss_numpy(projected, stats['G'], N, C)
        increase = current_loss - previous_loss
        if increase > 0:
            positive_increases += 1; maximum_positive_increase = max(maximum_positive_increase, increase)
        assert math.isfinite(current_loss) and increase <= tol, 'PGD_NUMERICAL_DESCENT_FAILED'
        if min_loss is None or current_loss < min_loss:
            min_loss = current_loss; min_step = step
        if step & (step - 1) == 0 or step == steps:
            trace.append({'step': step, 'loss': current_loss, 'norm': math.sqrt(float(info['norm2']))})
        previous_loss = current_loss
        notify({'phase': 'pgd_projection_complete', 'step': step, 'actual_updates_completed': updates})
    final = D.detach().numpy().copy(); value = norm2(final)
    assert (core.fq(R) * (1 - core.NORM_TOL)) ** 2 <= value <= core.fq(R) ** 2, 'FINAL_MATCHED_RADIUS'
    return final, {'actual_updates': updates, 'zero_radius': False, **settings,
                   'optimizer': 'torch.optim.SGD', 'momentum': 0., 'parameter_domain': 'D only',
                   'projection_outside_count': outside, 'projection_inside_count': steps - outside,
                   'initial_loss': initial_loss, 'final_loss': previous_loss,
                   'minimum_all_step_training_loss': min_loss, 'minimum_all_step_training_loss_step': min_step,
                   'minimum_is_diagnostic_not_selectable': True, 'trace_not_selectable': trace,
                   'positive_F64_loss_increase_count': positive_increases,
                   'maximum_positive_F64_loss_increase': maximum_positive_increase,
                   'numerical_descent_tolerance': tol, 'min_norm2_exact': core.rr(min_norm2),
                   'max_norm2_exact': core.rr(max_norm2), 'no_final_sphere_normalization': True,
                   'CPU_seconds': time.process_time() - start, 'wall_seconds': time.perf_counter() - wall,
                   'progress_callback_CPU_seconds_included': callback_CPU,
                   'progress_callback_wall_seconds_included': callback_wall,
                   'autograd_update_CPU_seconds_included': gradient_update_CPU,
                   'autograd_update_wall_seconds_included': gradient_update_wall,
                   'projection_CPU_seconds_included': projection_CPU,
                   'projection_wall_seconds_included': projection_wall}
