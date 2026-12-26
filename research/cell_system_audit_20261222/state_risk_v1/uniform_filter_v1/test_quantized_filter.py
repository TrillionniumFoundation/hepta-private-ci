"""Independent rational integration and event-path checks for the filter."""
from fractions import Fraction as F
from functools import lru_cache
from itertools import product
import json
from pathlib import Path
import resource
import time
import unittest

from quantized_filter import UniformModel, declared_shift_model, initial_belief, update

COUNTS = {'event_paths': 0, 'quadrature_nodes': 0, 'scalar_emissions': 0}
CASES = []


@lru_cache(maxsize=40)
def exact_quadrature(degree):
    # Solve moment equations, independently of the filter's polynomial algebra.
    nodes = tuple(F(i, degree) for i in range(degree + 1)) if degree else (F(1, 2),)
    matrix = [[node ** power for node in nodes] + [F(1, power + 1)] for power in range(degree + 1)]
    for column in range(degree + 1):
        pivot = next(row for row in range(column, degree + 1) if matrix[row][column])
        matrix[column], matrix[pivot] = matrix[pivot], matrix[column]
        divisor = matrix[column][column]
        matrix[column] = [v / divisor for v in matrix[column]]
        for row in range(degree + 1):
            if row == column:
                continue
            multiple = matrix[row][column]
            matrix[row] = [a - multiple * b for a, b in zip(matrix[row], matrix[column])]
    return nodes, tuple(row[-1] for row in matrix)


def scalar_emission(model, measured, label, nuisance):
    COUNTS['scalar_emissions'] += 1
    answer = F(1)
    for j, code in enumerate(measured):
        physical_center = model.means[label][j] + model.direction[j] * nuisance
        sensor_low, sensor_high = physical_center - model.sensor_half_width, physical_center + model.sensor_half_width
        bin_low, bin_high = F(code, model.quantum) - F(1, 2 * model.quantum), F(code, model.quantum) + F(1, 2 * model.quantum)
        width = max(F(0), min(sensor_high, bin_high) - max(sensor_low, bin_low))
        answer *= width / (2 * model.sensor_half_width)
        if not answer:
            break
    return answer


def independent_world_oracle(model, observations, payloads):
    # Full latent-event paths; the nuisance is integrated by exact quadrature.
    boundaries = {-model.nuisance_half_width, model.nuisance_half_width}
    for measured in observations:
        for means in model.means:
            for j in range(len(measured)):
                for side in (-1, 1):
                    edge = F(measured[j], model.quantum) + F(side, 2 * model.quantum)
                    for sensor_sign in (-1, 1):
                        value = (edge - means[j] - sensor_sign * model.sensor_half_width) * model.direction[j]
                        if -model.nuisance_half_width < value < model.nuisance_half_width:
                            boundaries.add(value)
    boundaries = sorted(boundaries)
    nodes, weights = exact_quadrature(len(model.direction) * len(observations))
    target = [[F(0)] * 3 for _ in range(2)]
    event_mass, total = [F(0)] * 3, F(0)
    for path in product(range(3), repeat=len(observations)):
        COUNTS['event_paths'] += 1
        probability = F(0)
        for lo, hi in zip(boundaries, boundaries[1:]):
            for node, weight in zip(nodes, weights):
                COUNTS['quadrature_nodes'] += 1
                z = lo + node * (hi - lo)
                likelihood = F(1, 1) / (2 * model.nuisance_half_width)
                for observed, event in zip(observations, path):
                    likelihood *= model.event_prior[event] * scalar_emission(model, observed, event, z)
                    if not likelihood:
                        break
                probability += (hi - lo) * weight * likelihood
        if probability < 0:
            raise AssertionError('independent quadrature found negative path mass')
        first = latest = None
        for event, payload in zip(path, payloads):
            if event == 2:
                first = latest = None
            elif event == 1:
                if first is None:
                    first = payload
                latest = payload
        total += probability
        event_mass[path[-1]] += probability
        for j, value in enumerate((first, latest)):
            if value is not None:
                target[j][0] += probability
                target[j][1] += probability * value
                target[j][2] += probability * value ** 2
    return {'joint_evidence': total, 'event_probability': tuple(v / total for v in event_mass),
            'moments': tuple(tuple(v / total for v in row) for row in target)}


def qualify_prefixes(case, model, observations, payloads):
    belief, evidence, rows = initial_belief(model), F(1), []
    for length, (observation, payload) in enumerate(zip(observations, payloads), start=1):
        belief, result = update(belief, observation, payload)
        evidence *= result['evidence']
        oracle = independent_world_oracle(model, observations[:length], payloads[:length])
        if evidence != oracle['joint_evidence'] or result['moments'] != oracle['moments'] or result['event_probability'] != oracle['event_probability']:
            raise AssertionError((case, length, result, oracle))
        rows.append({'prefix': length, 'pieces': result['pieces'], 'degree': result['maximum_degree'],
                     'coefficients': result['coefficient_count'],
                     'event_probability': list(map(str, result['event_probability'])),
                     'moments': [[str(v) for v in slot] for slot in result['moments']]})
    CASES.append({'case': case, 'quantum': model.quantum, 'observations': observations,
                  'payloads': list(map(str, payloads)), 'prefixes': rows})
    return belief, result


class QuantizedUniformTests(unittest.TestCase):
    def test_ambiguous_one_coordinate_shared_posterior(self):
        model = UniformModel(((F(-1, 4),), (F(1, 4),), (F(3, 4),)), (1,), F(1), F(3, 4),
                             (F(7, 10), F(1, 4), F(1, 20)), quantum=8)
        qualify_prefixes('one_coordinate_three_steps', model, [(0,), (3,), (2,)], [F(1), F(-1), F(0)])

    def test_two_coordinate_signed_nuisance(self):
        model = UniformModel(((F(-1, 4), F(-1, 2)), (F(1, 4), F(-1, 2)), (F(-1, 4), F(1, 2))),
                             (1, -1), F(1), F(3, 4), (F(7, 10), F(1, 4), F(1, 20)), quantum=8)
        qualify_prefixes('two_coordinate_three_steps', model, [(0, -4), (3, -3), (1, 2)], [F(-1), F(1, 2), F(0)])

    def test_actual_q24_four_coordinate_boundary_overlap(self):
        model = declared_shift_model()
        # All four sensor boundaries meet at z=1/8; the likelihood has a true
        # quartic ramp on the half-LSB interval. Repetition raises its degree.
        observation = tuple(int((mu + sign * F(7, 8)) * model.quantum)
                            for mu, sign in zip(model.means[0], model.direction))
        _, result = qualify_prefixes('actual_Q24_repeated_boundary', model,
                                    [observation, observation], [F(1), F(-1)])
        self.assertGreaterEqual(result['maximum_degree'], 8)

    def test_quantization_changes_class_posterior(self):
        model = UniformModel(((F(0),), (F(1, 4),), (F(3, 4),)), (1,), F(1, 2), F(3, 4),
                             (F(1, 3),) * 3, quantum=4)
        _, result = qualify_prefixes('quantization_posterior_counterexample', model, [(0,)], [F(1)])
        self.assertEqual(result['event_probability'], (F(32, 79), F(31, 79), F(16, 79)))
        self.assertNotEqual(result['event_probability'], (F(2, 5), F(2, 5), F(1, 5)))

    def test_impossible_evidence_preserves_prior(self):
        prior = initial_belief(declared_shift_model())
        before = prior
        with self.assertRaisesRegex(ValueError, 'zero probability'):
            update(prior, ((1 << 31) - 1,) * 4, F(1))
        self.assertEqual(prior, before)

    def test_declared_step_budget_is_enforced(self):
        model = declared_shift_model(max_steps=1)
        observation = tuple(int(mu * model.quantum) for mu in model.means[0])
        posterior, _ = update(initial_belief(model), observation, F(0))
        before = posterior
        with self.assertRaisesRegex(ValueError, 'step budget'):
            update(posterior, observation, F(0))
        self.assertEqual(posterior, before)


if __name__ == '__main__':
    start, cpu = time.perf_counter(), time.process_time()
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(QuantizedUniformTests))
    report = {'schema': 'hepta.quantized-uniform-reference.v1', 'status': 'passed' if result.wasSuccessful() else 'failed',
              'tests': result.testsRun, 'failures': len(result.failures), 'errors': len(result.errors),
              'counts': COUNTS, 'cases': CASES, 'wall_seconds': time.perf_counter() - start,
              'cpu_seconds': time.process_time() - cpu, 'max_rss_kib': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
              'scientific_E_runs': 0, 'TCS_runs': 0, 'native_calls': 0,
              'declared_generator_prior': True, 'learned_from_T': False, 'production_runtime': False}
    output = Path(__file__).with_name('qualification_result.json')
    if output.exists():
        raise FileExistsError('retain the original qualification before another run')
    output.write_text(json.dumps(report, sort_keys=True, indent=2) + '\n')
    print(json.dumps({key: value for key, value in report.items() if key != 'cases'}, sort_keys=True))
    raise SystemExit(0 if result.wasSuccessful() else 1)
