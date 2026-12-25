"""One bounded after-only exact PMF diagnostic; no model, DP or optimizer."""
import resource
import signal
resource.setrlimit(resource.RLIMIT_CPU, (20, 21))
resource.setrlimit(resource.RLIMIT_AS, (384 * 1024**2, 384 * 1024**2))
resource.setrlimit(resource.RLIMIT_FSIZE, (2 * 1024**2, 2 * 1024**2))
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
signal.alarm(30)
import hashlib
import json
import os
from pathlib import Path
from fractions import Fraction as F
import stat
import sys
import time
import zlib

START_CPU, START_WALL = time.process_time(), time.monotonic()
sys.set_int_max_str_digits(200000)
os.umask(0o077)
ROOT = Path(__file__).resolve().parent
INPUT = ROOT.parents[1] / 'root_wsp_v92_quantization/complete_originals/evaluation'
OUT = ROOT / 'actual_v1'
ARMS = ('target012_quantization_guard_RN32', 'adam_anchor_occupancy_r0.0001_lr0.001_s1000_a0.25')
LAWS = ('learned', 'independent')
WEIGHTS = (F(1, 4), F(1, 2), F(3, 4))
ALPHA, TAIL = F(19, 20), F(1, 20)
COUNTS = {'input_files': 0, 'input_compressed_bytes': 0, 'input_decoded_bytes': 0,
          'retained_world_endpoint_PMFs_checked': 0, 'retained_atoms_parsed': 0,
          'pooled_endpoint_metrics_checked': 0, 'fixed_mixtures': 0,
          'new_Actor': 0, 'new_DP': 0, 'new_solver': 0, 'new_gradient_steps': 0,
          'new_parameter_candidates': 0, 'new_worlds': 0, 'new_random_draws': 0}


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def budget():
    assert time.process_time() - START_CPU < 18 and time.monotonic() - START_WALL < 27


def stable_read(path, cap):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, 'rb') as stream:
        before = os.fstat(stream.fileno())
        assert stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= cap
        raw = stream.read(cap + 1)
        after = os.fstat(stream.fileno())
    assert len(raw) == before.st_size
    assert all(getattr(before, k) == getattr(after, k) for k in
               ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns'))
    return raw


def scalar(value):
    return {'exact': str(value), 'display': float(value)}


def write(name, value):
    budget()
    raw = (json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()
    assert len(raw) <= 2 * 1024**2 and Path(name).name == name
    with (OUT / name).open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    assert stable_read(OUT / name, 2 * 1024**2) == raw
    budget()
    return pin(raw)


def decode(name, manifest):
    budget()
    expected = manifest[name]
    raw = stable_read(INPUT / name, 1024**2)
    assert pin(raw) == expected
    COUNTS['input_files'] += 1
    COUNTS['input_compressed_bytes'] += len(raw)
    assert COUNTS['input_compressed_bytes'] <= 1024**2
    dec = zlib.decompressobj(31)
    body = dec.decompress(raw, 2 * 1024**2 + 1)
    assert dec.eof and not dec.unused_data and not dec.unconsumed_tail and len(body) <= 2 * 1024**2
    COUNTS['input_decoded_bytes'] += len(body)
    assert COUNTS['input_decoded_bytes'] <= 16 * 1024**2
    return json.loads(body)


def mean(pmf):
    return sum((reward * mass for reward, mass in pmf.items()), F(0))


def cvar(pmf):
    remaining, total = TAIL, F(0)
    for reward in sorted(pmf):
        amount = min(remaining, pmf[reward])
        total += (-reward) * amount
        remaining -= amount
        if remaining == 0:
            break
    assert remaining == 0
    return total / TAIL


def eta_interval(pmf):
    losses = sorted((-reward, mass) for reward, mass in pmf.items() if mass > 0)
    cumulative = F(0)
    for i, (loss, mass) in enumerate(losses):
        cumulative += mass
        if cumulative >= ALPHA:
            if cumulative == ALPHA:
                assert i + 1 < len(losses)
                return loss, losses[i + 1][0]
            return loss, loss
    raise AssertionError('missing quantile')


def threshold_objective(pmf, eta):
    return eta + sum((mass * max(F(0), -reward - eta)
                     for reward, mass in pmf.items()), F(0)) / TAIL


def qualified_pooled(pmf):
    assert sum(pmf.values(), F(0)) == 1 and all(v > 0 for v in pmf.values())
    risk = cvar(pmf)
    low, high = eta_interval(pmf)
    assert low <= high and threshold_objective(pmf, low) == risk
    assert threshold_objective(pmf, high) == risk
    return risk, (low, high)


def main():
    freeze_raw = stable_read(ROOT / 'FREEZE.json', 1024**2)
    freeze = json.loads(freeze_raw)
    assert pin(stable_read(Path(__file__), 65536)) == freeze['source']
    assert pin(stable_read(ROOT / 'PROOF_ZH.md', 65536)) == freeze['proof']
    manifest = freeze['inputs']
    names = ['worlds/development_%03d.json.gz' % i for i in range(177)]
    assert set(manifest) == set(names + ['ALL_COMPARISONS.json.gz'])
    assert freeze['arms'] == list(ARMS) and freeze['laws'] == list(LAWS)
    assert freeze['weights'] == [str(x) for x in WEIGHTS] and freeze['alpha'] == str(ALPHA)
    assert freeze['original_aggregate'] == {'bytes': 68656, 'sha256': '4c689c1b791449cfc9ff98e810bb8ba4c63b57d7a9792665c023ea343d453063'}
    assert manifest['ALL_COMPARISONS.json.gz'] == freeze['original_aggregate']
    OUT.mkdir(mode=0o700, exist_ok=False)
    write('INTENT.json', {'source': freeze['source'], 'freeze': pin(freeze_raw),
                         'after_only': True, 'independent_confirmation': False,
                         'weights': freeze['weights'], 'new_model_or_DP_or_optimizer_calls': 0})
    pooled = {(law, arm): {} for law in LAWS for arm in ARMS}
    call_sums = {(law, arm): F(0) for law in LAWS for arm in ARMS}
    for i, name in enumerate(names):
        row = decode(name, manifest)
        assert row['name'] == 'development_%03d' % i and set(row['laws']) == set(LAWS)
        for law in LAWS:
            for arm in ARMS:
                saved = row['laws'][law][arm]
                pmf = {F(a['payoff']): F(a['mass']) for a in saved['pmf']}
                assert len(pmf) == len(saved['pmf'])
                assert sum(pmf.values(), F(0)) == 1 and all(v >= 0 for v in pmf.values())
                assert mean(pmf) == F(saved['value']) and cvar(pmf) == F(saved['cvar95'])
                COUNTS['retained_world_endpoint_PMFs_checked'] += 1
                COUNTS['retained_atoms_parsed'] += len(pmf)
                dest = pooled[(law, arm)]
                for reward, mass in pmf.items():
                    if mass:
                        dest[reward] = dest.get(reward, F(0)) + mass / 177
                call_sums[(law, arm)] += F(saved['calls']) / 177
    aggregate = decode('ALL_COMPARISONS.json.gz', manifest)
    endpoint_results, mixed_results = {}, []
    for law in LAWS:
        metrics = {}
        for arm in ARMS:
            pmf = pooled[(law, arm)]
            risk, interval = qualified_pooled(pmf)
            values = {'mean': mean(pmf), 'pooled_CVaR95_loss': risk, 'calls': call_sums[(law, arm)]}
            for key, value in values.items():
                assert value == F(aggregate[law]['endpoints'][arm][key]['exact'])
                COUNTS['pooled_endpoint_metrics_checked'] += 1
            metrics[arm] = dict(values, interval=interval)
            endpoint_results.setdefault(law, {})[arm] = {
                **{k: scalar(v) for k, v in values.items()},
                'atoms': len(pmf), 'optimal_eta_interval': [scalar(x) for x in interval]}
        first, second = (metrics[arm] for arm in ARMS)
        common_low = max(first['interval'][0], second['interval'][0])
        common_high = min(first['interval'][1], second['interval'][1])
        common = common_low <= common_high
        for weight in WEIGHTS:
            budget()
            mixed = {}
            for arm, factor in zip(ARMS, (weight, 1 - weight)):
                for reward, mass in pooled[(law, arm)].items():
                    mixed[reward] = mixed.get(reward, F(0)) + factor * mass
            risk, interval = qualified_pooled(mixed)
            avg_risk = weight * first['pooled_CVaR95_loss'] + (1 - weight) * second['pooled_CVaR95_loss']
            mix_mean = mean(mixed)
            mix_calls = weight * first['calls'] + (1 - weight) * second['calls']
            assert mix_mean == weight * first['mean'] + (1 - weight) * second['mean']
            gap = risk - avg_risk
            assert gap >= 0 and (gap == 0) == common
            deltas = {}
            for arm in ARMS:
                reference = metrics[arm]
                deltas[arm] = {
                    'constant': scalar(mix_mean - reference['mean']),
                    'kappa_coefficient': scalar(reference['pooled_CVaR95_loss'] - risk),
                    'call_cost_coefficient': scalar(reference['calls'] - mix_calls)}
            mixed_results.append({'law': law, 'first_arm_probability': str(weight),
                'mean': scalar(mix_mean), 'calls': scalar(mix_calls),
                'pooled_CVaR95_loss': scalar(risk), 'weighted_endpoint_CVaR95': scalar(avg_risk),
                'risk_concavity_gap': scalar(gap),
                'NDU_minus_weighted_endpoint_NDU_kappa_coefficient': scalar(-gap),
                'optimal_eta_interval': [scalar(x) for x in interval],
                'endpoint_eta_intersection_nonempty': common,
                'zero_gap_iff_common_eta_verified': True,
                'NDU_difference_polynomials_by_endpoint': deltas})
            COUNTS['fixed_mixtures'] += 1
    assert COUNTS['input_files'] == 178 and COUNTS['retained_world_endpoint_PMFs_checked'] == 708
    assert COUNTS['pooled_endpoint_metrics_checked'] == 12 and COUNTS['fixed_mixtures'] == 6
    details = write('EXACT_RESULTS.json', {'endpoint_metrics': endpoint_results, 'mixtures': mixed_results})
    result = {'schema': 'root-v94-whole-policy-law-mixture-diagnostic-v1', 'completed': True,
        'source': freeze['source'], 'freeze': pin(freeze_raw), 'details': details,
        'counts': dict(COUNTS),
        'summary': [{'law': x['law'], 'first_arm_probability': x['first_arm_probability'],
                     'risk_gap_display': x['risk_concavity_gap']['display'],
                     'risk_gap_exact_zero': x['risk_concavity_gap']['exact'] == '0',
                     'shared_eta': x['endpoint_eta_intersection_nonempty']} for x in mixed_results],
        'all_six_nonnegative_gaps': True,
        'fixed_law_unconstrained_root_mixture_cannot_exceed_best_given_endpoint': True,
        'all_nonnegative_kappa_and_call_cost_scope_from_algebra_not_grid_search': True,
        'hard_constraints_or_robust_multi_law_or_conditional_selection_covered': False,
        'weight_interpolation_or_coupled_CallPut_portfolio_covered': False,
        'independent_confirmation': False, 'production_changes': 0,
        'cpu_seconds_before_RESULT': time.process_time() - START_CPU,
        'wall_seconds_before_RESULT': time.monotonic() - START_WALL,
        'max_rss_KiB': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    result_pin = write('RESULT.json', result)
    print(json.dumps({'completed': True, 'result': result_pin, 'details': details,
        'counts': COUNTS, 'cpu_seconds_through_readback': time.process_time() - START_CPU,
        'wall_seconds_through_readback': time.monotonic() - START_WALL,
        'summary': result['summary']}, sort_keys=True))


if __name__ == '__main__':
    main()
