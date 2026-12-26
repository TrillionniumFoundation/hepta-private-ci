"""Fixed synthetic-only qualifications before any real-checkpoint update."""
from fractions import Fraction
import time
import numpy as np
import matched_core as core
from numpy_pgd import projected_gd, gradient
from pgd_baseline import project_ball

FIXTURES = [
    ([[1, 0], [0, 1]], [[2.1, .5], [4.8, 1.25]]),
    ([[1, 0, 0], [0, 1, 0], [1, 1, 0], [-1, .5, 0]],
     [[1, 2], [3, 1], [1, 3], [2, 4]]),
    ([[1, 0, 0], [0, 2**-10, 0], [.5, 2**-12, 0], [-1, 0, 0]],
     [[1, 2], [2, 3], [3, 1], [1, 4]]),
    ([[1, 2, 0], [0, 1, 3], [2, -1, 1]], [[1, 2], [3, 4], [2, 1]]),
]


def run(progress=None):
    start = time.process_time()
    wall = time.perf_counter()
    output = []
    total = 0
    finite_epsilon = 2**-12
    gradient_tolerance = 2**-40
    finite_tolerance = 2**-24
    for fixture_index, (h, t) in enumerate(FIXTURES):
        H = np.array(h, dtype=np.float64)
        T = np.array(t, dtype=np.float64)
        W = np.full((2, H.shape[1]), .125, dtype=np.float32)
        stats = core.exact_statistics(H, T)
        info = core.shared_radius(W, stats, 1)
        R = info['radius']
        for domain, rows in [('full', (0, 1)), ('row', (1,))]:
            D = core.project_sphere(stats['N'][list(rows)], R)
            expanded = np.zeros_like(W, dtype=np.float64)
            expanded[list(rows)] = D
            explicit = gradient(D, stats['G'], stats['N'][list(rows)])
            raw_gradient = ((H @ expanded.T - T).T @ H / len(H))[list(rows)]
            difference = float(np.max(np.abs(explicit - raw_gradient)))
            scale = max(1., float(np.max(np.abs(raw_gradient))))
            assert difference <= gradient_tolerance * scale, 'RAW_RESIDUAL_GRADIENT'

            def raw_loss(candidate):
                full = np.zeros_like(expanded)
                full[list(rows)] = candidate
                residual = H @ full.T - T
                return float(np.sum(residual * residual) / (2 * len(H)))

            worst_fd = 0.
            for index in np.ndindex(D.shape):
                plus = D.copy()
                minus = D.copy()
                plus[index] += finite_epsilon
                minus[index] -= finite_epsilon
                fd = (raw_loss(plus) - raw_loss(minus)) / (2 * finite_epsilon)
                err = abs(fd - float(explicit[index]))
                worst_fd = max(worst_fd, err)
                assert err <= finite_tolerance * max(1., abs(fd)), 'RAW_LOSS_FINITE_DIFFERENCE'
            interior = D * .5
            interior_projected, inside = project_ball(interior, R)
            assert not inside['outside'] and interior_projected.tobytes() == interior.tobytes()
            exterior, outside = project_ball(D * 2., R)
            assert outside['outside'] and core.norm2(exterior) <= core.fq(R)**2
            before = total
            def callback(event):
                if progress is not None:
                    progress({'fixture': fixture_index, 'domain': domain,
                              'qualification_updates_completed': before + event['actual_updates_completed'],
                              **event})
            final, audit = projected_gd(stats, rows, R, progress=callback, steps=16)
            total += audit['actual_updates']
            edited, serialization = core.serialize_candidate(W, final, rows, info)
            if domain == 'row':
                assert edited[0].tobytes() == W[0].tobytes()
            exact_final = core.objective_exact(stats, final, rows)
            exact_initial = core.objective_exact(stats, D, rows)
            assert exact_final <= exact_initial + core.fq(audit['numerical_descent_tolerance'])
            output.append({'fixture': fixture_index, 'domain': domain,
                           'raw_gradient_max_absolute_error': difference,
                           'finite_difference_max_absolute_error': worst_fd,
                           'actual_updates': audit['actual_updates'],
                           'exact_initial_loss': exact_initial, 'exact_final_loss': exact_final,
                           'projector_interior_byte_identity': True,
                           'projector_exterior_exact_ball': True,
                           'serialization': serialization, 'audit': audit})
    zero_stats = core.exact_statistics(np.zeros((2, 2)), np.zeros((2, 2)))
    final, zero = projected_gd(zero_stats, (0, 1), 0.)
    assert not np.any(final) and zero['actual_updates'] == 0
    assert total == 128
    return {'passed': True, 'cases': output, 'zero_radius': zero,
            'synthetic_updates': total, 'real_checkpoint_updates': 0,
            'model_calls': 0, 'Torch_calls': 0, 'direct_solves': 0,
            'finite_difference_epsilon': finite_epsilon,
            'raw_gradient_relative_scaled_tolerance': gradient_tolerance,
            'finite_difference_relative_scaled_tolerance': finite_tolerance,
            'CPU_seconds': time.process_time() - start,
            'wall_seconds': time.perf_counter() - wall}
