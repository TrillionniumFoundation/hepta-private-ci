"""Independent profile/event-path integration for an unknown noise family."""
from dataclasses import replace
from fractions import Fraction as F
from functools import lru_cache
from itertools import product
import json
from pathlib import Path
import resource
import time
import unittest

from mixture_filter import declared_hypotheses, initial_mixture, mixture_update

COUNTS = {'profile_event_paths': 0, 'integrated_paths': 0, 'quadrature_nodes': 0}
CASES = []


@lru_cache(maxsize=40)
def quadrature(degree):
    # Independent Lagrange basis integration on [0,1].
    nodes = tuple(F(i, degree) for i in range(degree + 1)) if degree else (F(1, 2),)
    weights = []
    for i, xi in enumerate(nodes):
        coefficients, denominator = [F(1)], F(1)
        for j, xj in enumerate(nodes):
            if i == j:
                continue
            output = [F(0)] * (len(coefficients) + 1)
            for k, coefficient in enumerate(coefficients):
                output[k] -= xj * coefficient
                output[k + 1] += coefficient
            coefficients = output
            denominator *= xi - xj
        weights.append(sum((v / (k + 1) for k, v in enumerate(coefficients)), F(0)) / denominator)
    return nodes, tuple(weights)


@lru_cache(maxsize=10000)
def integrated_likelihood(model, observations, events):
    COUNTS['integrated_paths'] += 1
    cuts = {-model.nuisance_half_width, model.nuisance_half_width}
    for observation, event in zip(observations, events):
        for code, mean, sign in zip(observation, model.means[event], model.direction):
            for half_bin in (-F(1, 2), F(1, 2)):
                for endpoint in (-model.sensor_half_width, model.sensor_half_width):
                    z = ((code + half_bin) / model.quantum - mean - endpoint) / sign
                    if -model.nuisance_half_width < z < model.nuisance_half_width:
                        cuts.add(z)
    cuts = sorted(cuts)
    nodes, weights = quadrature(len(model.direction) * len(events))
    total = F(0)
    for lo, hi in zip(cuts, cuts[1:]):
        for node, weight in zip(nodes, weights):
            COUNTS['quadrature_nodes'] += 1
            z = lo + node * (hi - lo)
            likelihood = 1 / (2 * model.nuisance_half_width)
            for observation, event in zip(observations, events):
                for code, mean, direction in zip(observation, model.means[event], model.direction):
                    low = max(mean + direction * z - model.sensor_half_width, (code - F(1, 2)) / model.quantum)
                    high = min(mean + direction * z + model.sensor_half_width, (code + F(1, 2)) / model.quantum)
                    likelihood *= max(F(0), high - low) / (2 * model.sensor_half_width)
            total += (hi - lo) * weight * likelihood
    return total


def oracle(hypotheses, initial_weights, observations, payloads):
    profile_mass, event_mass = [F(0)] * len(hypotheses), [F(0)] * 3
    moments = [[F(0)] * 3 for _ in range(2)]
    for index, (hypothesis, outer_prior) in enumerate(zip(hypotheses, initial_weights)):
        for events in product(range(3), repeat=len(observations)):
            COUNTS['profile_event_paths'] += 1
            event_weight = F(1)
            first = latest = None
            for t, (event, payload) in enumerate(zip(events, payloads)):
                event_weight *= (F(int(event == 0)) if hypothesis.event_law == 'hold_suffix' and t else hypothesis.model.event_prior[event])
                if event == 2:
                    first = latest = None
                elif event == 1:
                    if first is None:
                        first = payload
                    latest = payload
            if not event_weight:
                continue
            if hypothesis.noise_mode == 'shared':
                likelihood = integrated_likelihood(hypothesis.model, tuple(observations), events)
            else:
                likelihood = F(1)
                for observation, event in zip(observations, events):
                    likelihood *= integrated_likelihood(hypothesis.model, (observation,), (event,))
            probability = outer_prior * event_weight * likelihood
            profile_mass[index] += probability
            event_mass[events[-1]] += probability
            for j, value in enumerate((first, latest)):
                if value is not None:
                    for k, statistic in enumerate((F(1), value, value ** 2)):
                        moments[j][k] += probability * statistic
    evidence = sum(profile_mass)
    return {'joint_evidence': evidence, 'profile_probability': tuple(p / evidence for p in profile_mass),
            'event_probability': tuple(p / evidence for p in event_mass),
            'moments': tuple(tuple(v / evidence for v in row) for row in moments)}


def qualify(name, hypotheses, observations, payloads):
    weights = (F(1, len(hypotheses)),) * len(hypotheses)
    belief, cumulative, rows = initial_mixture(hypotheses, weights), F(1), []
    old_moments, collapsed_errors = ((F(0),) * 3,) * 2, []
    for length, (observation, payload) in enumerate(zip(observations, payloads), 1):
        belief, report = mixture_update(belief, observation, payload)
        cumulative *= report['evidence']
        expected = oracle(hypotheses, weights, observations[:length], payloads[:length])
        assert cumulative == expected['joint_evidence']
        for key in ('profile_probability', 'event_probability', 'moments'):
            assert report[key] == expected[key], (name, length, key)
        h, w, _ = report['event_probability']
        vf, mf, sf = old_moments[0]
        vl, ml, sl = old_moments[1]
        collapsed = ((h * vf + w, (h + w) * mf + w * (1 - vf) * payload,
                      (h + w) * sf + w * (1 - vf) * payload ** 2),
                     (h * vl + w, h * ml + w * payload, h * sl + w * payload ** 2))
        collapsed_errors.append(collapsed != report['moments'])
        old_moments = report['moments']
        rows.append({'prefix': length, 'profiles': list(map(str, report['profile_probability'])),
                     'event': list(map(str, report['event_probability'])),
                     'moments': [[str(v) for v in slot] for slot in report['moments']],
                     'pieces': report['total_pieces'], 'degree': report['maximum_degree'],
                     'collapsed_target_update_differs': collapsed_errors[-1]})
    CASES.append({'case': name, 'observations': observations, 'payloads': list(map(str, payloads)), 'prefixes': rows})
    return belief, collapsed_errors


class MixtureTests(unittest.TestCase):
    def test_all_eight_profiles_without_family_input(self):
        hypotheses = tuple(replace(h, model=replace(h.model,
            means=((F(-1, 4),), (F(1, 4),), (F(3, 4),)), direction=(1,)))
            for h in declared_hypotheses(quantum=8))
        _, differences = qualify('unknown_profile_one_coordinate', hypotheses,
                                  [(0,), (3,), (2,)], [F(1), F(-1), F(0)])
        self.assertTrue(any(differences[1:]))

    def test_actual_q24_unknown_profile_boundary(self):
        hypotheses = declared_hypotheses()
        model = hypotheses[-1].model
        observed = tuple(int((mu + direction * F(7, 8)) * model.quantum)
                         for mu, direction in zip(model.means[0], model.direction))
        qualify('unknown_profile_actual_Q24', hypotheses, [observed, observed], [F(1), F(-1)])

    def test_all_impossible_evidence_preserves_mixture(self):
        hypotheses = declared_hypotheses()
        prior = initial_mixture(hypotheses, (F(1, 8),) * 8)
        with self.assertRaisesRegex(ValueError, 'outside every declared hypothesis'):
            mixture_update(prior, ((1 << 31) - 1,) * 4, F(0))
        self.assertEqual(prior, initial_mixture(hypotheses, (F(1, 8),) * 8))


if __name__ == '__main__':
    output = Path(__file__).with_name('qualification_result.json')
    if output.exists():
        raise FileExistsError('retain the original result before another run')
    start, cpu = time.perf_counter(), time.process_time()
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(MixtureTests))
    report = {'schema': 'hepta.quantized-uniform-mixture.v2', 'status': 'passed' if result.wasSuccessful() else 'failed',
              'tests': result.testsRun, 'failures': len(result.failures), 'errors': len(result.errors),
              'counts': COUNTS, 'cases': CASES, 'wall_seconds': time.perf_counter() - start,
              'cpu_seconds': time.process_time() - cpu, 'max_rss_kib': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
              'evaluator_family_input': False, 'declared_model_prior': True, 'learned_from_T': False,
              'scientific_E_runs': 0, 'TCS_runs': 0, 'native_calls': 0, 'production_runtime': False}
    output.write_text(json.dumps(report, sort_keys=True, indent=2) + '\n')
    print(json.dumps({key: value for key, value in report.items() if key != 'cases'}, sort_keys=True))
    raise SystemExit(0 if result.wasSuccessful() else 1)
