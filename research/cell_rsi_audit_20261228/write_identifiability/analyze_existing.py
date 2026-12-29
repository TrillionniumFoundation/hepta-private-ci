"""Exact posthoc inference from existing replay bytes; no RNG, training or native calls."""

import argparse
from collections import defaultdict
from datetime import datetime, timezone
from decimal import Decimal, localcontext
from fractions import Fraction
import hashlib
import itertools
import json
import math
from pathlib import Path
import platform
import resource
import struct
import sys
import time


BASE = Path(__file__).resolve().parent
PROFILE = 'fresh_marker_corruption_negative_control'
EXPECTED = {
    'streams.py.txt': '8ca9c5d27493aae31af166fb6e1c14a0a251428454ff662083056e031110f610',
    'models.py.txt': '1abb25ec1c91c942671e1ba30a3220ea14c312d368ecf199d4e2f1cf4b6bfda6',
    'CONTRACT.md': '2a59649d654e0cf55311bd5dd206f261ad379428c0e8aeb50ab085dab261089f',
    'PLAN.json': '377b35984d8eb9551bf8b53f35787e29770e4baacfe9730b7de5e7de22316699',
    'replay.py.txt': 'aa05b30145c7aed84c9d8c92fa0014fd075cf6ae4ee566a0ca7e973a23582ba0',
    'EPISODE_LAYOUT.json': 'd40762bbc879fda83357f14b76f1fb16604020e73cb185619d129c0ac19c360c',
    'GATE_BOX_BOUNDS.json': 'b3334de66f15118191d3138773592fb9dcbd95362eef746cf1326b2a189b182f',
    'corrupt_replay.bin': 'bf808b3e20422a81d063ad40d12d15fa55960be9478d618279c04f46011dff96',
}


def need(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2,
                                    sort_keys=True, allow_nan=False) + '\n')


def exact(value):
    value = Fraction(value)
    return {'numerator': str(value.numerator), 'denominator': str(value.denominator),
            'decimal_approximation': float(value)}


def unexact(value):
    return Fraction(int(value['numerator']), int(value['denominator']))


def extract_observations(reference, prefix):
    """No target/kind/corruption-mask field is copied into the observation object."""
    layout = json.loads((reference / 'EPISODE_LAYOUT.json').read_text())
    profile = next(p for p in layout['profiles'] if p['profile'] == PROFILE)
    raw = (reference / 'corrupt_replay.bin').read_bytes()
    need(len(raw) == 338400 and len(raw) % 40 == 0, 'raw replay length')
    records = list(struct.iter_unpack('<QQQqQ', raw))
    need(len(records) == profile['records'] == 8460, 'record count')
    need([e['base_episode'] for e in profile['episodes']] == [0, 1, 2, 3], 'episode set')
    result, carry, total_writes = [], 0, 0
    for entry in profile['episodes']:
        start, end = entry['reset_record_index'], entry['record_end_exclusive']
        need(records[start] == (carry, 2, 0, 0, 0), 'explicit reset boundary')
        need(entry['first_event_record_index'] == start + 1, 'first event boundary')
        need(entry['last_event_record_index'] == end - 1, 'last event boundary')
        carry, observed = 0, []
        for t, record in enumerate(records[start + 1:end]):
            prior, op, address, payload, after = record
            need(prior == carry and op in (0, 1), 'record lineage or operation')
            if op == 1:
                need(address in (0, 1) and -4096 <= payload <= 4096, 'payload/address')
                shift = 16 * address
                expected = ((carry & ~(65535 << shift)) | ((payload & 65535) << shift)
                            | (1 << (32 + address)))
                observed.append({'event_index': t, 'address': address, 'payload_q12': payload})
                total_writes += 1
            else:
                need(address == 0 and payload == 0, 'HOLD replay codec')
                expected = carry
            need(after == expected, 'saved return differs from exact encoded state rule')
            carry = after
        query_address = entry['query_address']
        need(query_address in (0, 1), 'query address')
        result.append({'episode': entry['base_episode'], 'events': end - start - 1,
                       'prefix_length': prefix, 'query_address': query_address,
                       'observed_writes': observed})
    need(total_writes == 44, 'saved observed write count')
    return {'schema': 'hepta.write-identifiability.allowed-observations.v1',
            'source_record_sha256': EXPECTED['corrupt_replay.bin'],
            'target_fields_included': False, 'episodes': result}


def posterior_one(observation, prior):
    """This function accepts only observed writes/query and the explicit phase prior."""
    prefix = prior['prefix_length']
    lo, hi = prior['writes_min'], prior['writes_max']
    p = Fraction(1, 500)
    candidates = [e for e in observation['observed_writes'] if e['event_index'] < prefix]
    query = observation['query_address']
    count = len(candidates)
    need(count >= lo, 'reference law has no compatible true subset')
    normalizer = Fraction(0)
    target_mass, count_mass = defaultdict(Fraction), defaultdict(Fraction)
    event_mass = [Fraction(0) for _ in candidates]
    enumerated, admissible, counts = 0, 0, {}
    for n in range(lo, min(hi, count) + 1):
        # The common code, payload, nuisance, address and (1-p)^(prefix-count)
        # factors cancel. The first-two-address factor is the indicator below.
        weight = Fraction(1, (hi - lo + 1) * math.comb(prefix, n)) * p ** (count - n)
        per_n = 0
        for indices in itertools.combinations(range(count), n):
            enumerated += 1
            if candidates[indices[0]]['address'] == candidates[indices[1]]['address']:
                continue
            selected = [candidates[i] for i in indices if candidates[i]['address'] == query]
            need(bool(selected), 'first two writes should initialize both addresses')
            target = selected[-1]['payload_q12']
            normalizer += weight
            target_mass[target] += weight
            count_mass[n] += weight
            for i in indices:
                event_mass[i] += weight
            admissible += 1
            per_n += 1
        counts[str(n)] = per_n
    need(normalizer > 0, 'zero posterior normalizer')
    pmf = {value: mass / normalizer for value, mass in target_mass.items()}
    need(sum(pmf.values()) == 1, 'posterior normalization')
    mean = sum((prob * value for value, prob in pmf.items()), Fraction(0))
    variance_q12 = sum((prob * (value - mean) ** 2 for value, prob in pmf.items()), Fraction(0))
    prefix_selected = [e for e in candidates if e['address'] == query]
    need(bool(prefix_selected), 'observed prefix lacks query slot')
    prefix_last = prefix_selected[-1]['payload_q12']
    all_selected = [e for e in observation['observed_writes'] if e['address'] == query]
    raw_last = all_selected[-1]['payload_q12']
    phase_last_risk = sum((prob * (value - prefix_last) ** 2 for value, prob in pmf.items()), Fraction(0))
    map_probability = max(pmf.values())
    modes = sorted(value for value, prob in pmf.items() if prob == map_probability)
    return {
        'episode': observation['episode'], 'query_address': query,
        'observed_prefix_writes': count,
        'observed_suffix_writes': len(observation['observed_writes']) - count,
        'observed_suffix_writes_to_query_address': sum(
            e['event_index'] >= prefix and e['address'] == query for e in observation['observed_writes']),
        'enumerated_subsets': enumerated, 'admissible_subsets': admissible,
        'admissible_subsets_by_n': counts,
        'posterior_n': [{'n': n, 'probability': exact(m / normalizer)} for n, m in sorted(count_mass.items())],
        'event_legitimacy': [dict(e, probability=exact(m / normalizer)) for e, m in zip(candidates, event_mass)],
        'query_target_pmf_q12': [{'payload_q12': value, 'probability': exact(prob)}
                                for value, prob in sorted(pmf.items())],
        'query_posterior_mean_q12': exact(mean),
        'query_bayes_mse_normalized': exact(variance_q12 / 4096 ** 2),
        'query_bayes_exact_payload_error': exact(1 - map_probability),
        'query_map_payloads_q12': modes,
        'phase_last_payload_q12': prefix_last,
        'phase_last_conditional_mse_normalized': exact(phase_last_risk / 4096 ** 2),
        'raw_hard_memory_payload_q12': raw_last,
        'target_identifiable_under_reference_law': len(pmf) == 1,
    }


def analytical_bounds(prior):
    p, prefix = Fraction(1, 500), prior['prefix_length']
    en = Fraction(prior['writes_min'] + prior['writes_max'], 2)
    items = []
    for gap in prior['gaps']:
        total = prefix + gap
        expected_false = p * (total - en)
        q = en / (en + expected_false)
        items.append({'gap': gap, 'nonquery_events': total,
                      'legitimate_given_write_marker': exact(q),
                      'bayes_error_given_write_marker': exact(min(q, 1 - q)),
                      'bayes_error_per_nonquery_event': exact(min(en, expected_false) / total)})
    prefix_q = en / (en + p * (prefix - en))
    lo, hi = prior['payload_abs_q12_min'], prior['payload_abs_q12_max']
    support = 2 * (hi - lo + 1)
    variance = Fraction(sum(k * k for k in range(lo, hi + 1)), (hi - lo + 1) * 4096 ** 2)
    suffix = []
    with localcontext() as ctx:
        ctx.prec = 60
        pd = Decimal(p.numerator) / Decimal(p.denominator)
        vd = Decimal(variance.numerator) / Decimal(variance.denominator)
        for gap in prior['gaps']:
            overwrite = 1 - (1 - pd / 2) ** gap
            suffix.append({'gap': gap, 'query_slot_overwrite_probability_exact': f'1-(999/1000)^{gap}',
                           'query_slot_overwrite_probability_decimal': str(overwrite),
                           'different_payload_probability_decimal': str(overwrite * (1 - Decimal(1) / support)),
                           'normalized_mse_decimal': str(2 * vd * overwrite)})
    return {'reference_population_law': 'independent ideal draws with p=1/500; not a finite-seed claim',
            'marker_only_event_bounds': items,
            'prefix_only_legitimate_given_write_marker': exact(prefix_q),
            'signed_payload_support_size': support, 'payload_variance': exact(variance),
            'suffix_law_assumptions': [
                'At prefix end the selected memory is the correct target.',
                'Every later false write marker is accepted; no legitimate writes occur in the suffix.',
                'False marker, address and payload draws are independent across suffix events.',
                'Address is uniform on two slots; future payload is uniform on the signed Q12 support.',
                'For the MSE line, the initially correct target has that same payload distribution, independently of the suffix.'
            ], 'suffix_only_error_formula': suffix}


def score_after_posterior(posterior, layout):
    """Hidden saved targets enter only here, after posterior predictions are sealed."""
    profile = next(p for p in layout['profiles'] if p['profile'] == PROFILE)
    truth = {e['base_episode']: e for e in profile['episodes']}
    output, totals = [], defaultdict(Fraction)
    for row in posterior['episodes']:
        target = truth[row['episode']]['legitimate_target_q12']
        need(row['raw_hard_memory_payload_q12'] == truth[row['episode']]['final_selected_payload_q12'],
             'actual raw-memory payload binding')
        predictions = {'raw_hard_memory_identity_read': Fraction(row['raw_hard_memory_payload_q12']),
                       'known_phase_last_write_identity_read': Fraction(row['phase_last_payload_q12']),
                       'known_generator_posterior_mean': unexact(row['query_posterior_mean_q12'])}
        methods = {}
        for name, prediction in predictions.items():
            error = (prediction - target) / 4096
            totals[name] += error ** 2
            methods[name] = {'prediction_normalized': exact(prediction / 4096),
                             'squared_error': exact(error ** 2), 'exact_target': prediction == target}
        output.append({'episode': row['episode'], 'saved_target_q12': target, 'methods': methods})
    return {'schema': 'hepta.write-identifiability.already-seen-four-episode-score.v1',
            'interpretation': 'Posthoc diagnostic with extra known generator prior; not a blind or matched-prior comparison.',
            'gate_training_steps': 0, 'new_episodes': 0, 'native_calls': 0,
            'method_scope': 'Raw payload / identity query only; no replacement of the frozen learned affine readout.',
            'episodes': output, 'four_episode_mse': {name: exact(value / len(output)) for name, value in totals.items()}}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    started, cpu = time.perf_counter(), time.process_time()
    args.output.mkdir(parents=True, exist_ok=False)
    reference = BASE / 'reference'
    for name, expected in EXPECTED.items():
        need(sha(reference / name) == expected, 'reference digest ' + name)
    freeze = json.loads((BASE / 'ANALYSIS_FREEZE.json').read_text())
    for item in freeze['files']:
        need(sha(BASE / item['path']) == item['sha256'], 'analysis freeze ' + item['path'])
    old_plan = json.loads((reference / 'PLAN.json').read_text())
    prior = next(p for p in old_plan['tests'] if p['name'] == PROFILE)
    need(prior['prefix_length'] == 64 and prior['gaps'] == [257, 2049], 'fixed task prior')
    observations = extract_observations(reference, prior['prefix_length'])
    write(args.output / 'OBSERVATIONS.json', observations)
    posterior = {'schema': 'hepta.write-identifiability.exact-prefix-posterior.v1',
                 'observations_sha256': sha(args.output / 'OBSERVATIONS.json'),
                 'additional_posthoc_generator_prior': True,
                 'targets_consumed': False,
                 'episodes': [posterior_one(o, prior) for o in observations['episodes']]}
    write(args.output / 'POSTERIOR.json', posterior)
    posterior_sha = sha(args.output / 'POSTERIOR.json')
    write(args.output / 'ANALYTIC_BOUNDS.json', analytical_bounds(prior))
    score = score_after_posterior(posterior, json.loads((reference / 'EPISODE_LAYOUT.json').read_text()))
    score['posterior_sha256_before_scoring'] = posterior_sha
    write(args.output / 'SCORE.json', score)
    need(sha(args.output / 'POSTERIOR.json') == posterior_sha, 'posterior changed during scoring')
    result = {'schema': 'hepta.write-identifiability.execution.v1',
              'actual_utc': datetime.now(timezone.utc).isoformat(),
              'source_sha256': sha(__file__), 'analysis_freeze_sha256': sha(BASE / 'ANALYSIS_FREEZE.json'),
              'python': sys.version, 'platform': platform.platform(),
              'elapsed_seconds': time.perf_counter() - started, 'cpu_seconds': time.process_time() - cpu,
              'maximum_rss_platform_units': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
              'maximum_rss_units': 'KiB on Linux; bytes on macOS',
              'existing_episodes': 4, 'existing_records': 8460,
              'new_training_steps': 0, 'new_test_samples': 0, 'native_calls': 0,
              'rng_calls': 0, 'proof_scope': 'exact rational calculations under the stated reference law, not a theorem-prover check',
              'outputs': [{'name': p.name, 'sha256': sha(p), 'bytes': p.stat().st_size}
                          for p in sorted(args.output.iterdir()) if p.is_file()]}
    write(args.output / 'RESULT.json', result)
    print(json.dumps({'ok': True, 'episodes': 4, 'records': 8460, 'posterior_sha256': posterior_sha,
                      'elapsed_seconds': result['elapsed_seconds'], 'new_test_samples': 0,
                      'native_calls': 0}, sort_keys=True))


if __name__ == '__main__':
    main()
