"""Explicit-gradient training; no autograd or neural-network backward pass.

This is a separately frozen execution revision, not the unexecuted Torch arm.
Checks are frozen at powers of two; only the first proved or maximum-step state is a candidate.
"""
import math
import time
import numpy as np
import matched_core as core
from pgd_baseline import setup, project_ball, norm2, loss_numpy

STEPS = 1024


def gradient(D, G, N):
    return D @ G - N


def adaptive_projected_gd(stats, rows, R, check, progress=None, steps=STEPS):
    start = time.process_time()
    wall = time.perf_counter()
    N = stats['N'][list(rows)]
    if not R:
        return np.zeros_like(N), {
            'actual_updates': 0, 'zero_radius': True,
            'CPU_seconds': time.process_time() - start,
            'wall_seconds': time.perf_counter() - wall,
        }
    assert steps > 0
    settings = setup(stats, rows, R)
    D = core.project_sphere(N, R)
    G = stats['G']
    C = float(stats['C_exact'])
    tolerance = 2 ** -40 * max(1., C)
    initial_norm2 = norm2(D)
    assert (core.fq(R) * (1 - core.NORM_TOL)) ** 2 <= initial_norm2 <= core.fq(R) ** 2
    updates = outside = raw_changes = projected_changes = positive_increases = 0
    callback_CPU = callback_wall = projection_CPU = projection_wall = 0.
    gradient_CPU = gradient_wall = 0.
    max_increase = 0.
    checks = []
    stop_proved = False
    check_CPU = check_wall = 0.
    trace = []
    min_loss = min_step = min_norm2 = max_norm2 = None
    initial_loss = loss_numpy(D, G, N, C)
    previous_loss = initial_loss

    def notify(event):
        nonlocal callback_CPU, callback_wall
        if progress is not None:
            c = time.process_time()
            w = time.perf_counter()
            progress(event)
            callback_CPU += time.process_time() - c
            callback_wall += time.perf_counter() - w

    for step in range(1, steps + 1):
        notify({'phase': 'numpy_update_intent', 'step': step,
                'actual_updates_completed': updates})
        c = time.process_time()
        w = time.perf_counter()
        old_bytes = D.tobytes()
        grad = gradient(D, G, N)
        assert np.isfinite(grad).all()
        proposal = D - settings['lr'] * grad
        updates += 1
        raw_changes += int(proposal.tobytes() != old_bytes)
        gradient_CPU += time.process_time() - c
        gradient_wall += time.perf_counter() - w
        notify({'phase': 'numpy_raw_update_complete', 'step': step,
                'actual_updates_completed': updates})
        c = time.process_time()
        w = time.perf_counter()
        D, info = project_ball(proposal, R)
        projection_CPU += time.process_time() - c
        projection_wall += time.perf_counter() - w
        projected_changes += int(D.tobytes() != old_bytes)
        outside += int(info['outside'])
        min_norm2 = info['norm2'] if min_norm2 is None else min(min_norm2, info['norm2'])
        max_norm2 = info['norm2'] if max_norm2 is None else max(max_norm2, info['norm2'])
        current_loss = loss_numpy(D, G, N, C)
        increase = current_loss - previous_loss
        if increase > 0:
            positive_increases += 1
            max_increase = max(max_increase, increase)
        assert math.isfinite(current_loss) and increase <= tolerance, 'PGD_NUMERICAL_DESCENT_FAILED'
        if min_loss is None or current_loss < min_loss:
            min_loss = current_loss
            min_step = step
        if step & (step - 1) == 0 or step == steps:
            trace.append({'step': step, 'loss': current_loss,
                          'norm': math.sqrt(float(info['norm2']))})
        previous_loss = current_loss
        notify({'phase': 'numpy_projection_complete', 'step': step,
                'actual_updates_completed': updates})
        if step & (step - 1) == 0 or step == steps:
            before_check = D.tobytes()
            c = time.process_time()
            w = time.perf_counter()
            evidence = check(step, D.copy(), settings)
            check_CPU += time.process_time() - c
            check_wall += time.perf_counter() - w
            assert D.tobytes() == before_check, 'STOP_CHECK_MUTATED_ITERATE'
            checks.append(evidence)
            if evidence['stop_proved']:
                stop_proved = True
                break

    final_norm2 = norm2(D)
    assert (core.fq(R) * (1 - core.NORM_TOL)) ** 2 <= final_norm2 <= core.fq(R) ** 2, 'FINAL_MATCHED_RADIUS'
    return D.copy(), {
        'actual_updates': updates, 'zero_radius': False, **settings,
        'fixed_maximum_updates': steps,
        'checked_steps': [x['step'] for x in checks],
        'check_records': checks,
        'stop_proved': stop_proved,
        'stop_reason': 'STRICT_F32_CELL_PROVED' if stop_proved else 'MAXIMUM_UPDATES_REACHED_WITHOUT_PROOF',
        'check_compute_and_IO_CPU_seconds_included': check_CPU,
        'check_compute_and_IO_wall_seconds_included': check_wall,
        'optimizer': 'NumPy explicit Euclidean closed-ball projected gradient',
        'explicit_gradient': 'D @ G - N', 'model_BP': 0, 'Torch_updates': 0,
        'parameter_domain': 'D only',
        'projection_outside_count': outside,
        'projection_inside_count': steps - outside,
        'raw_update_byte_change_count': raw_changes,
        'post_projection_byte_change_count': projected_changes,
        'initial_loss': initial_loss, 'final_loss': previous_loss,
        'minimum_all_step_training_loss': min_loss,
        'minimum_all_step_training_loss_step': min_step,
        'minimum_is_diagnostic_not_selectable': True,
        'trace_not_selectable': trace,
        'positive_F64_loss_increase_count': positive_increases,
        'maximum_positive_F64_loss_increase': max_increase,
        'numerical_descent_tolerance': tolerance,
        'initial_norm2_exact': core.rr(initial_norm2),
        'min_norm2_exact': core.rr(min_norm2),
        'max_norm2_exact': core.rr(max_norm2),
        'no_final_sphere_normalization': True,
        'CPU_seconds': time.process_time() - start,
        'wall_seconds': time.perf_counter() - wall,
        'progress_callback_CPU_seconds_included': callback_CPU,
        'progress_callback_wall_seconds_included': callback_wall,
        'explicit_gradient_update_CPU_seconds_included': gradient_CPU,
        'explicit_gradient_update_wall_seconds_included': gradient_wall,
        'projection_CPU_seconds_included': projection_CPU,
        'projection_wall_seconds_included': projection_wall,
    }
