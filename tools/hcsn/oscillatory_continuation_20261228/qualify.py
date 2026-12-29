"""The single predeclared numerical study; no frozen experiment is rerun."""
from collections import Counter
from dataclasses import replace
import inspect
import json
from pathlib import Path
import platform
import time
import traceback
import numpy as np
import scipy
import orbit
from orbit import Orbit, Settings, sha256

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OLD = ROOT/'tools/hcsn/fixed_upper_phase_pulse_20261222/PROBE.json'
DEST = ROOT/'research/hcsn_continuation_20261228/oscillation/results'
FROZEN = {
    'tools/hcsn/fixed_upper_cost_20261222/fixed_upper.py':
        '7c8abb00d3866557b075c53c71d35490f0c39e2d1873ba71246d4d9b87749cb3',
    'tools/hcsn/fixed_upper_phase_20261222/phase.py':
        '7d275ca50c91f4e42291e4e054ec260c218c1afb223a1efe756faf95c3e0dc00',
    str(OLD.relative_to(ROOT)):
        '77f85f2d8981d2200b26547143d2cbef81325aa5d780dacfd20f3f865f9f1350'}


def encode(value):
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, np.generic):
        return value.item()
    raise TypeError(type(value).__name__)


def write(path, value):
    path.write_text(json.dumps(value, default=encode, indent=2, allow_nan=False)+'\n')


def error(value, reference):
    return float(np.max(np.abs(np.asarray(value)-reference)/np.maximum(1., np.abs(reference))))


def small(record):
    return {k: v for k, v in record.items() if k not in ('augmented_path', 'times')}


class Meter:
    """Independent entry wrappers; no extra physical evaluation or solve."""
    def __init__(self):
        self.counts = Counter()
        self.field, self.ivp = Orbit.field, orbit.solve_ivp

    def __enter__(self):
        def field(instance, *a, **k):
            self.counts['field_bundle_attempts'] += 1
            self.counts['shape_bundle_attempts'] += int(k.get('partials', False))
            return self.field(instance, *a, **k)
        def ivp(*a, **k):
            self.counts['ivp_attempts'] += 1
            result = self.ivp(*a, **k)
            self.counts['completed_ivp_reported_nfev'] += result.nfev
            return result
        Orbit.field, orbit.solve_ivp = field, ivp
        return self

    def __exit__(self, *_):
        Orbit.field, orbit.solve_ivp = self.field, self.ivp


def qualify(destination=DEST):
    destination = Path(destination)
    if destination.exists():
        raise FileExistsError(destination)
    sources = {path: sha256(ROOT/path) for path in FROZEN}
    if sources != FROZEN:
        raise ValueError('frozen scientific source identity mismatch')
    for name in ('orbit.py', 'qualify.py', 'THEORY.md', 'README.md', 'PROTOCOL.md'):
        sources[str((HERE/name).relative_to(ROOT))] = sha256(HERE/name)
    actual = Path(inspect.getfile(orbit.PhaseCell)).resolve()
    if actual != (ROOT/'tools/hcsn/fixed_upper_phase_20261222/phase.py').resolve():
        raise ValueError('PhaseCell import came from a different source')
    model_source = Path(inspect.getfile(orbit.PhaseCell.__dataclass_fields__['model'].default_factory)).resolve()
    if model_source != (ROOT/'tools/hcsn/fixed_upper_cost_20261222/fixed_upper.py').resolve():
        raise ValueError('FixedUpperModel import came from a different source')
    parent = json.loads(OLD.read_text())['cases'][1]
    physical = np.array([parent['drive'], parent['risk_weight'], -.5])
    radius = parent['cycles'][0]['section']['radius']
    seed = np.array([-.2+radius, -.2+.1*radius])
    work, journal, arrays, checks = Counter(), [], {}, {}
    report = dict(schema='hepta.hcsn.autonomous-orbit-continuation.v1',
        source_identities=sources, actual_phase_source=str(actual.relative_to(ROOT)),
        actual_scalar_source=str(model_source.relative_to(ROOT)),
        source_case=1, parameters=physical, parameter_order=['u', 'B', 'b'], seed=seed,
        environment=dict(python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__),
        scope=dict(real_data_rows=0, training_updates=0, held_boundary=True, hard_reset=False,
                   numerical_evidence_is_existence_proof=False, adaptive_solver_is_differentiated=False))
    started = time.perf_counter()
    meter = Meter()
    def operator(p=physical, settings=Settings()):
        return Orbit(p, settings=settings, work=work, journal=journal)
    destination.mkdir(parents=True, exist_ok=False)
    try:
        with meter:
            first = operator()
            guess = first.first_up(seed)
            cycles, operators = [], []
            report['refinements'] = []
            for i, (rtol, atol) in enumerate(((3e-11, 1e-12), (3e-12, 1e-13), (3e-13, 1e-14))):
                op = first if i == 0 else operator(settings=Settings(rtol=rtol, atol=atol))
                cycle = op.cycle(guess)
                guess = cycle['q']
                cycles.append(cycle)
                operators.append(op)
                arrays[f'cycle_{i}_times'] = cycle['times']
                arrays[f'cycle_{i}_augmented'] = cycle['augmented_path']
                report['refinements'].append(small(cycle))
            op, c = operators[-1], cycles[-1]
            keys = ('q', 'period', 'P_q', 'q_p', 'period_p')
            report['refinement_errors'] = [{k: error(r[k], c[k]) for k in keys} for r in cycles[:-1]]
            checks['three_tolerances_agree'] = all(v < 2e-5 for r in report['refinement_errors'] for v in r.values())
            checks['closed_crossing_attracting_cycle'] = (abs(c['residual']) <= 1e-10 and
                0 < c['P_q'] < 1 and c['augmented_path'][:, 0].min() < physical[2] <
                c['augmented_path'][:, 0].max())
            checks['old_period_reproduced'] = abs(c['period']-parent['cycles'][0]['section']['period']) < 2e-7
            work['diagnostic_determinant_calls'] += 1
            checks['floquet_identities'] = max(abs(c['P_q']-np.linalg.det(c['M'])),
                abs(c['P_q']-np.exp(c['divergence']))) < 2e-5
            local, continued = [], []
            report.update(local_finite_differences=local, continued_finite_differences=continued)
            for step in (1e-4, 5e-5):
                row = dict(step=step)
                local.append(row)
                plus = op.return_map(c['q']+step)
                row['plus'] = small(plus)
                minus = op.return_map(c['q']-step)
                row['minus'] = small(minus)
                fd = np.array([plus['returned_q']-minus['returned_q'], plus['period']-minus['period']])/(2*step)
                row.update(fd=fd, analytic=[c['P_q'], c['T_q']],
                    error=error(fd, np.array([c['P_q'], c['T_q']])))
                for axis in range(3):
                    shifted = []
                    row = dict(step=step, parameter=['u', 'B', 'b'][axis])
                    continued.append(row)
                    for sign in (1., -1.):
                        p = physical.copy()
                        p[axis] += sign*step
                        shifted.append(operator(p, op.settings).cycle(c['q']+sign*step*c['q_p'][axis]))
                        row['plus' if sign > 0 else 'minus'] = small(shifted[-1])
                    fd = np.array([shifted[0]['q']-shifted[1]['q'],
                                   shifted[0]['period']-shifted[1]['period']])/(2*step)
                    ref = np.array([c['q_p'][axis], c['period_p'][axis]])
                    row.update(fd=fd, analytic=ref, error=error(fd, ref))
            checks['local_event_derivatives'] = all(r['error'] < 2e-4 for r in local)
            checks['independent_control_orbit_derivatives'] = all(r['error'] < 2e-4 for r in continued)
            naive_error = abs(c['M'][1, 1]-local[-1]['fd'][0])
            correct_error = abs(c['P_q']-local[-1]['fd'][0])
            report['omitted_event_time_control'] = dict(naive_P_q=float(c['M'][1, 1]),
                naive_absolute_error=float(naive_error), corrected_absolute_error=float(correct_error))
            checks['omitted_event_correction_discriminated'] = naive_error > 100*max(correct_error, 1e-8)
            phase = op.phase(c)
            arrays['adjoint_path'] = phase.pop('path')
            report['phase'] = phase
            checks['adjoint_period_derivative'] = error(phase['integral_period_p'], c['period_p']) < 2e-5
            for key in ('border_residual', 'periodicity_error', 'normalization_error', 'flow_tangent_error'):
                checks[key] = phase[key] < 2e-5
            checks['border_lagrange_near_zero'] = abs(phase['lagrange']) < 2e-5
            covectors = np.array([phase['Z0']+c['P_q']**k*(phase['event_covector0']-phase['Z0'])
                                 for k in range(1, 9)])
            work['diagnostic_matrix_power_calls'] += 8
            matrix_covectors = np.array([np.linalg.matrix_power(c['M'], k).T@phase['event_covector0']
                                        for k in range(1, 9)])
            checks['finite_k_matrix_identity'] = error(covectors, matrix_covectors) < 2e-5
            arrays['event_covectors'] = covectors
            kicks = []
            report['finite_k_kicks'] = kicks
            for i, delta in enumerate((1e-5, 5e-6)):
                plus = op.event_times(c['q']+delta)
                arrays[f'kick_{i}_plus'] = plus
                minus = op.event_times(c['q']-delta)
                arrays[f'kick_{i}_minus'] = minus
                fd = (plus-minus)/(2*delta)
                selected = np.array([0, 3, 7])
                kicks.append(dict(delta=delta, fd=fd, analytic=-covectors[:, 1],
                    selected_error=error(fd[selected], -covectors[selected, 1])))
            checks['physical_kick_event_derivatives'] = all(r['selected_error'] < 2e-4 for r in kicks)
            report['conditioning'] = dict(upward_speed=float(c['F_end'][0]),
                event_gain=float(1/c['F_end'][0]), return_gap=float(1-c['P_q']),
                fixed_point_gain=float(1/(1-c['P_q'])), asymptotic_transient_factor=float(c['P_q']**8))
            rejected = {}
            nullcline = op.field([physical[2], 0.])[0][0]
            actions = {'grazing': lambda: op.return_map(nullcline),
                'no_full_return': lambda: operator(settings=replace(op.settings, horizon=1.)).return_map(c['q']),
                'nonfinite': lambda: operator([np.nan, physical[1], physical[2]])}
            for name, action in actions.items():
                try:
                    action()
                    rejected[name] = dict(rejected=False)
                except (ValueError, ArithmeticError) as failure:
                    rejected[name] = dict(rejected=True, reason=str(failure))
                checks[name+'_refused'] = rejected[name]['rejected']
            report['negative_controls'] = rejected
        checks['independent_call_accounting'] = all(work[k] == v for k, v in meter.counts.items())
        checks['rhs_and_completed_solver_counts_match'] = (sum(work[k+'_rhs_attempts']
            for k in ('physical', 'variational', 'adjoint')) == work['completed_ivp_reported_nfev'])
        report['source_identities_after'] = {path: sha256(ROOT/path) for path in sources}
        checks['source_identities_unchanged'] = report['source_identities_after'] == sources
        report.update(checks={k: bool(v) for k, v in checks.items()}, passed=bool(all(checks.values())),
            work=dict(work), independent_entry_counts=dict(meter.counts), root_journal=journal,
            elapsed_seconds=time.perf_counter()-started,
            work_scope='Attempted API bundles/callbacks/solves, including negative controls; not scalar operations or private event-root iterations.')
        np.savez_compressed(destination/'TRAJECTORIES.npz', **arrays)
        report['trajectory_sha256'] = sha256(destination/'TRAJECTORIES.npz')
        write(destination/'QUALIFICATION.json', report)
        return report
    except Exception as failure:
        np.savez_compressed(destination/'ABORTED_ARRAYS.npz', **arrays)
        after = {}
        for path in sources:
            try:
                after[path] = sha256(ROOT/path)
            except OSError as source_failure:
                after[path] = dict(unavailable=str(source_failure))
        write(destination/'ABORTED_WORK.json', dict(error=str(failure), error_type=type(failure).__name__,
            traceback=traceback.format_exc(), work=dict(work), source_identities_after=after,
            source_identities_unchanged=(after == sources), partial_checks={k: bool(v) for k, v in checks.items()},
            independent_entry_counts=dict(meter.counts), root_journal=journal,
            partial=report, partial_array_sha256=sha256(destination/'ABORTED_ARRAYS.npz'),
            partial_array_names=sorted(arrays), elapsed_seconds=time.perf_counter()-started))
        raise


if __name__ == '__main__':
    result = qualify()
    print(json.dumps(dict(passed=result['passed'], checks=result['checks'],
        conditioning=result['conditioning'], work=result['work'], elapsed_seconds=result['elapsed_seconds']), indent=2))
    raise SystemExit(0 if result['passed'] else 1)
