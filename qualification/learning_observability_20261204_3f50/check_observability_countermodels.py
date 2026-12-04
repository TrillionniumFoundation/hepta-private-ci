"""Exact finite countermodels; no teacher, optimizer, native code or rewards."""

from fractions import Fraction as F
import hashlib
import itertools
import json
from pathlib import Path
import time


def evidence_path(outcomes, predictable=False):
    capital = F(1)
    peak = capital
    previous_sum = 0
    for outcome in outcomes:
        # The choice uses only earlier outcomes, never the current observation.
        stake = F(1, 4) if predictable and previous_sum >= 0 else F(1, 2)
        capital *= 1 + stake * outcome
        peak = max(peak, capital)
        previous_sum += outcome
    return capital, peak


def main():
    started = time.perf_counter()
    cpu_started = time.process_time()
    outcomes = {}

    # Two complete environments induce exactly the same historical observations.
    def reward(context, action, unseen_reward):
        return F(0) if context == action else unseen_reward

    logs = [
        [(x, x, str(reward(x, x, unseen))) for x in (0, 1)]
        for unseen in (F(-1), F(1))
    ]
    assert logs[0] == logs[1]
    values = [sum(reward(x, 1 - x, unseen) for x in (0, 1)) / 2 for unseen in (F(-1), F(1))]
    assert values == [F(-1), F(1)]
    outcomes['unsupported_counterfactual'] = {
        'same_observed_log': logs[0],
        'candidate_values_in_indistinguishable_worlds': list(map(str, values)),
        'logged_policy_probability_of_candidate_action': '0',
    }

    # An exact ridge optimum, not a failed optimizer: extra conflicting rows can
    # worsen an unchanged, predeclared deployment distribution.
    ridge = []
    for duplicates in (0, 1, 3, 9):
        weight = F(1 - duplicates, 2 + duplicates)
        loss = (weight - 1) ** 2
        assert (1 + duplicates + 1) * weight == 1 - duplicates
        ridge.append({'additional_negative_rows': duplicates, 'exact_weight': str(weight),
                      'fixed_positive_deployment_squared_loss': str(loss)})
    assert all(F(a['fixed_positive_deployment_squared_loss']) < F(b['fixed_positive_deployment_squared_loss'])
               for a, b in zip(ridge, ridge[1:]))
    outcomes['more_rows_not_monotone_utility'] = ridge

    # These one-step checks do not replace the general conditional proof.
    checked_pairs = 0
    for positive_probability in (F(0), F(1, 4), F(1, 2)):
        for stake in (F(0), F(1, 4), F(1, 2), F(3, 4)):
            expectation = positive_probability * (1 + stake) + (1 - positive_probability) * (1 - stake)
            assert 0 <= expectation <= 1
            checked_pairs += 1
    outcomes['one_step_conditional_null_checks'] = checked_pairs

    horizon = 12
    threshold = F(20)
    independent = []
    for predictable in (False, True):
        final_sum = F(0)
        crossed = 0
        for path in itertools.product((-1, 1), repeat=horizon):
            terminal, peak = evidence_path(path, predictable)
            final_sum += terminal
            crossed += peak >= threshold
        probability = F(crossed, 2**horizon)
        expected_terminal = final_sum / 2**horizon
        assert expected_terminal == 1
        assert probability <= F(1, 20)
        independent.append({'strategy': 'past-only-stake' if predictable else 'fixed-half-stake',
                            'enumerated_paths': 2**horizon,
                            'crossing_probability': str(probability),
                            'terminal_expectation': str(expected_terminal)})
    outcomes['independent_fair_signs'] = independent

    repeated = [evidence_path((sign,) * horizon)[1] for sign in (-1, 1)]
    invalid_probability = F(sum(peak >= threshold for peak in repeated), 2)
    assert invalid_probability == F(1, 2)
    assert invalid_probability > F(1, 20)
    outcomes['repeated_single_observation'] = {
        'independent_observations': 1, 'copied_rows': horizon,
        'incorrect_crossing_probability_if_copies_are_new_evidence': str(invalid_probability),
        'claimed_level': '1/20',
        'why_invalid': 'After the first positive sign, conditional expectation of every copy is +1, not <=0.',
    }
    allocation = sum(F(1, j * (j + 1)) for j in range(1, 1001))
    assert allocation == F(1000, 1001)
    outcomes['telescoping_candidate_error_budget'] = {'first_1000_fraction_of_total': str(allocation),
                                                      'remaining_fraction': '1/1001'}
    result = {
        'schema': 'observability-and-anytime-finite-countermodels-v1',
        'source_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'status': 'EXACT_FINITE_COUNTERMODELS_CHECKED',
        'wall_seconds': time.perf_counter() - started,
        'cpu_seconds': time.process_time() - cpu_started,
        'teacher_calls': 0, 'native_compilations': 0, 'model_training_claim': False,
        'reward_or_adoption_performed': False, 'results': outcomes,
        'limitations': ['No real trajectory evaluation, model training, speedup or cryptographic utility proof.',
                        'Finite checks illustrate conditions; the accompanying mathematical derivation is separate.'],
    }
    output = Path(__file__).with_name('COUNTERMODEL_RESULTS.json')
    with output.open('x', encoding='utf-8') as handle:
        handle.write(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
