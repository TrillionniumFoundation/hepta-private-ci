"""Independent scalar finite differences and frozen original-mean checks."""

import copy
import numpy as np
from scipy.special import logsumexp

from legacy_objective import ConvexField


def breakpoint_projection(values, cap):
    points = np.unique(np.concatenate((values - cap, values)))
    for left, right in zip(points[:-1], points[1:]):
        mid = (left + right) / 2.0
        upper = values - mid >= cap
        free = (values - mid > 0.0) & ~upper
        count = int(free.sum())
        if count:
            tau = float((values[free].sum() + cap * upper.sum() - 1.0) / count)
            if left - 1e-13 <= tau <= right + 1e-13:
                candidate = np.clip(values - tau, 0.0, cap)
                if abs(candidate.sum() - 1.0) <= 1e-11:
                    return candidate
        elif abs(float(cap * upper.sum()) - 1.0) <= 1e-14:
            return cap * upper.astype(np.float64)
    raise ArithmeticError('independent breakpoint projection found no feasible interval')


class ScalarReference:
    def __init__(self, data, protocol, ledger):
        self.data, self.protocol, self.ledger = data, protocol, ledger
        self.ids = np.unique(data['train']['task'])
        self.mask = [data['train']['task'] == task for task in self.ids]
        call = ledger.begin('prepare_shared_independent', 'parent_reference')
        try:
            z = data['train']['z'].astype(np.float64)
            lp = z - logsumexp(z, axis=1, keepdims=True)
            ledger.rows(call, len(z))
            ce = -lp[np.arange(len(z)), data['train']['y']]
            self.parent_ce = np.array([ce[mask].mean() for mask in self.mask])
            z0 = data['protection']['z'].astype(np.float64)
            self.parent_lp = z0 - logsumexp(z0, axis=1, keepdims=True)
            ledger.rows(call, len(z0))
            self.parent_p = np.exp(self.parent_lp)
            tasks = data['protection']['task']
            ids = np.unique(tasks)
            self.protection_weight = np.array([1.0 / (len(ids) * np.count_nonzero(tasks == task)) for task in tasks])
            ledger.end(call, {'parent_mean_ce': float(self.parent_ce.mean())})
        except Exception as error:
            ledger.fail(call, error)
            raise

    def scalar(self, matrix, purpose):
        call = self.ledger.begin(purpose, 'independent_scalar_only')
        try:
            train, protection = self.data['train'], self.data['protection']
            columns = matrix.shape[1]
            z = train['z'].astype(np.float64) + train['phi'][:, :columns] @ matrix.T
            lp = z - logsumexp(z, axis=1, keepdims=True)
            self.ledger.rows(call, len(z))
            ce = -lp[np.arange(len(z)), train['y']]
            delta = np.array([ce[mask].mean() for mask in self.mask]) - self.parent_ce
            q0 = np.full(32, 1.0 / 32)
            q = breakpoint_projection(q0 + delta / self.protocol['eta'], 1.0 / 8)
            z = protection['z'].astype(np.float64) + protection['phi'][:, :columns] @ matrix.T
            lp = z - logsumexp(z, axis=1, keepdims=True)
            self.ledger.rows(call, len(z))
            kl = float(self.protection_weight @ np.sum(self.parent_p * (self.parent_lp - lp), axis=1))
            regularizer = float(self.protocol['mu'] * np.sum(matrix ** 2) / 2)
            smooth = regularizer + self.protocol['gamma'] * kl + float(q @ delta)
            smooth -= float(self.protocol['eta'] * np.sum((q - q0) ** 2) / 2)
            self.ledger.end(call, {'smooth_objective': smooth, 'q': q.tolist(), 'd': delta.tolist(),
                                  'protection_kl': kl, 'regularizer': regularizer})
            return smooth, q, delta
        except Exception as error:
            self.ledger.fail(call, error)
            raise


def prepare_legacy(data, protocol, ledger):
    call = ledger.begin('prepare_shared_legacy', 'frozen_original_parent_reference')
    try:
        full = ConvexField(data['train'], data['protection'], protocol['mu'], protocol['gamma'])
        ledger.rows(call, 32)
        # The frozen constructor's bias_only switch changes only columns.
        # A shallow copy shares immutable parent KL arrays; no repeated preparation.
        bias = copy.copy(full)
        bias.columns = 1
        ledger.end(call, {'frozen_source_used': True, 'parent_KL_arrays_shared_between_families': True})
        return {'full': full, 'bias': bias}
    except Exception as error:
        ledger.fail(call, error, partial_rows_unknown=True)
        raise


def run_checks(protocol, field, candidate, ledger, family, reference, legacy):
    directions = []
    for seed in protocol['checks']['direction_seeds']:
        rng = np.random.Generator(np.random.PCG64(seed))
        direction = rng.integers(0, 2, size=field.shape, dtype=np.int8).astype(np.float64) * 2 - 1
        direction /= np.sqrt(direction.size)
        directions.append(direction)
    records, gradients, diagnostics = [], {}, {}
    for label, matrix in (('candidate', candidate), ('zero', np.zeros_like(candidate))):
        prefix = family + '_' + label
        value, gradient, diagnostic = field.value_gradient(matrix.ravel(), 'check_' + prefix)
        scalar, q_reference, d_reference = reference.scalar(matrix, 'reference_center_' + prefix)
        q, delta = np.array(diagnostic['q']), np.array(diagnostic['d'])
        p = diagnostic['projection']
        projection_ok = (p['mass_error'] <= 1e-12 and p['box_violation'] <= 1e-12
                         and p['stationarity_residual'] <= 1e-12
                         and -1e-12 <= p['inner_linearization_gap'] <= 1e-12
                         and diagnostic['zeta'] >= -1e-12)
        center_errors = {'scalar_abs': abs(value - scalar),
                         'q_max_abs': float(np.max(np.abs(q - q_reference))),
                         'd_max_abs': float(np.max(np.abs(delta - d_reference)))}
        center_ok = all(v <= 1e-10 for v in center_errors.values())
        fd = []
        for number, direction in enumerate(directions):
            step = protocol['checks']['finite_difference_step']
            plus = reference.scalar(matrix + step * direction, 'fd_' + prefix + '_' + str(number) + '_plus')[0]
            minus = reference.scalar(matrix - step * direction, 'fd_' + prefix + '_' + str(number) + '_minus')[0]
            numerical = (plus - minus) / (2 * step)
            analytic = float(gradient @ direction.ravel())
            error = abs(numerical - analytic)
            limit = protocol['checks']['fd_abs_tolerance'] + protocol['checks']['fd_relative_tolerance'] * max(abs(numerical), abs(analytic))
            fd.append({'direction': number, 'step': step, 'analytic': analytic,
                       'independent_centered_difference': numerical, 'abs_error': error,
                       'limit': limit, 'passed': bool(error <= limit)})
        call = ledger.begin('legacy_' + prefix, 'frozen_original_value_and_gradient')
        try:
            legacy_value, legacy_gradient = legacy.value_gradient(matrix.ravel())
            ledger.rows(call, 96)
            expected_mean = diagnostic['regularizer'] + diagnostic['gamma_protection_kl']
            expected_mean += diagnostic['mean_delta'] + diagnostic['parent_mean_ce']
            legacy_error = abs(legacy_value - expected_mean)
            legacy_record = {'value': legacy_value, 'identity_from_tail_components': expected_mean,
                             'abs_difference': legacy_error, 'full_gradient_norm': float(np.linalg.norm(legacy_gradient)),
                             'passed': bool(legacy_error <= 1e-10)}
            ledger.end(call, legacy_record)
        except Exception as error:
            ledger.fail(call, error, partial_rows_unknown=True)
            raise
        zero_ok = label != 'zero' or (abs(diagnostic['smooth_objective']) <= 1e-12
                                     and abs(diagnostic['original_objective']) <= 1e-12
                                     and np.max(np.abs(q - 1.0 / 32)) <= 1e-12
                                     and np.max(np.abs(delta)) <= 1e-12)
        records.append({'point': label, 'projection_kkt_passed': bool(projection_ok),
                        'independent_center_errors': center_errors, 'center_passed': bool(center_ok),
                        'directional_checks': fd, 'legacy_mean_objective': legacy_record,
                        'zero_boundary_passed': bool(zero_ok),
                        'passed': bool(projection_ok and center_ok and all(x['passed'] for x in fd)
                                       and legacy_record['passed'] and zero_ok)})
        gradients[label] = gradient.reshape(field.shape)
        diagnostics[label] = diagnostic
    return {'passed': all(r['passed'] for r in records), 'records': records}, gradients, diagnostics, directions
