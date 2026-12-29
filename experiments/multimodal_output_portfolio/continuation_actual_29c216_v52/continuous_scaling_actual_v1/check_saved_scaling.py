"""Exact saved-data instances of mass and stopping-clock scaling conditions."""
from fractions import Fraction as F
from pathlib import Path
import hashlib
import json
import os
import resource
import signal
import sys
import time

ROOT = Path(__file__).resolve().parent


def need(ok, label):
    if not ok:
        raise ValueError(label)


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def q(value):
    need(type(value) is list and len(value) == 2, 'One saved rational pair')
    v = F(int(value[0]), int(value[1]))
    need(max(abs(v.numerator).bit_length(), v.denominator.bit_length()) <= 4096,
         'Finite saved-data rational bit bound')
    return v


def enc(value):
    return [str(value.numerator), str(value.denominator)]


def canonical(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n').encode('ascii')


def main():
    started, cpu = time.perf_counter(), time.process_time()
    resource.setrlimit(resource.RLIMIT_CPU, (1, 2))
    resource.setrlimit(resource.RLIMIT_AS, (128 << 20, 128 << 20))
    signal.alarm(5)
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    need(len(sys.argv) == 2, 'Explicit new source manifest identity')
    mraw = (ROOT / 'SOURCE_MANIFEST.json').read_bytes()
    need(pin(mraw)['sha256'] == sys.argv[1], 'New frozen source manifest')
    mf = json.loads(mraw)
    def source_check():
        for name, expected in mf['files'].items():
            need(pin((ROOT / name).read_bytes()) == expected, 'All new frozen source bytes: ' + name)
    source_check()
    mass_raw = (ROOT / 'inputs/MASS_RESULT.original.json').read_bytes()
    before_raw = (ROOT / 'inputs/BEFORE.original.json').read_bytes()
    old_mraw = (ROOT / 'inputs/MASS_SOURCE_MANIFEST.original.json').read_bytes()
    need(pin(mass_raw) == {'bytes': 95249, 'sha256': '9788affae2095d7a2255ad98ccee7374b0cfd0d117508e6bf771a4ed0dd30beb'},
         'Exact prior actual mass result')
    need(pin(before_raw) == {'bytes': 22143, 'sha256': '2f71388b73f5705b2bd9c851a42c01499158b78288323803bcdb7940290c5ede'},
         'Exact prior original BEFORE')
    need(pin(old_mraw)['sha256'] == 'd6063d4bceea1337796cb5278eccebff06d264b0d23e824438c5c6b67ae32c70',
         'Original qualified source-manifest identity')
    mass, before = json.loads(mass_raw), json.loads(before_raw)
    execution = json.loads((ROOT / 'inputs/MASS_EXECUTION.original.json').read_bytes())
    terminal = json.loads(execution['output'])
    need(execution['exit_code'] == 0 and terminal['passed'] is True and terminal['result'] == pin(mass_raw),
         'Prior actual successful complete result identity')
    need(mass['passed'] is True and mass['source_manifest'] == pin(old_mraw)
         and mass['original_before'] == pin(before_raw) and len(mass['rows']) == 3,
         'Same complete prior qualification')
    rows = []
    for i, row in enumerate(mass['rows']):
        m = row['mass']
        expected = before['rows'][i]['policy_log_f64_le'] if i < 2 else before['context_log_f64_le']
        need(m['log_words'] == expected and [x['word'] for x in m['word_exponential_enclosures']] == expected,
             'Same complete source log-word row')
        lo = sum((q(x['lower']) for x in m['word_exponential_enclosures']), F(0))
        hi = sum((q(x['upper']) for x in m['word_exponential_enclosures']), F(0))
        eta = q(m['eta'])
        need(0 < lo <= hi and lo == q(m['mass_lower']) and hi == q(m['mass_upper']) and eta == 4,
             'Exact whole-row sums and original eta')
        zlo, zhi = -(hi - 1) / eta, -(lo - 1) / (eta * lo)
        need(zlo <= zhi and (zlo > 0 or zhi < 0), 'Strict nonzero signed mass offset')
        item = {'name': row['name'], 'zero_lower': enc(zlo), 'zero_upper': enc(zhi),
                'strict_sign': 'positive' if zlo > 0 else 'negative',
                'zero_display': [float(zlo), float(zhi)]}
        if i < 2:
            first = m['word_exponential_enclosures'][0]
            pl, ph = q(first['lower']) / hi, q(first['upper']) / lo
            need(0 < pl <= ph < 1, 'Complete action law Stop probability interval')
            item['stop_probability_lower'], item['stop_probability_upper'] = enc(pl), enc(ph)
            item['stop_probability_display'] = [float(pl), float(ph)]
        rows.append(item)
    zlo, zhi = q(rows[0]['zero_lower']), q(rows[0]['zero_upper'])
    pl, ph = q(rows[0]['stop_probability_lower']), q(rows[0]['stop_probability_upper'])
    need(zlo > 0, 'Use actual action_0 positive offset only in the repeated-step instance')
    examples = []
    for k in (0, 8, 16, 24, 32, 40, 48, 52):
        n = 1 << k
        h = F(1, n)
        gain_lo, gain_hi = F(n + 1, 2), F(2 * (n + 1), 3)
        wl, wh = zlo * gain_lo, zhi * gain_hi
        tl, th = h / ph, h / pl
        need(0 < wl <= wh and 0 < tl <= th, 'Positive ordered exact scaling bounds')
        examples.append({'grid_power': k, 'hypothetical_steps': n, 'h': enc(h),
            'linear_recurrence_value_lower': enc(wl), 'linear_recurrence_value_upper': enc(wh),
            'linear_recurrence_display': [float(wl), float(wh)],
            'constant_stop_mean_time_lower': enc(tl), 'constant_stop_mean_time_upper': enc(th),
            'constant_stop_mean_time_display': [float(tl), float(th)],
            'Hepta_steps_actually_executed': 0})
    source_check()
    result = {'schema': 'ndu.continuous-scaling.saved-instance.v1', 'passed': True,
        'source_manifest': pin(mraw), 'original_mass_result': pin(mass_raw), 'rows': rows,
        'exact_linear_recurrence_and_constant_stop_instances': examples,
        'new_exp_log_series_evaluations': 0, 'new_model_native_codec_J_evaluations': 0,
        'new_continuous_limit_model_execution': False, 'all_source_bytes_before_after_equal': True,
        'hypothetical_recurrence_is_original_paid_C0': False,
        'context_repeated_as_action_step': False,
        'cpu_seconds': time.process_time() - cpu, 'wall_seconds': time.perf_counter() - started}
    output = ROOT / 'actual_v1'
    output.mkdir()
    body = canonical(result)
    with (output / 'RESULT.json').open('xb') as f:
        f.write(body)
        f.flush()
        os.fsync(f.fileno())
    need((output / 'RESULT.json').read_bytes() == body, 'Complete saved scaling result readback')
    print(json.dumps({'passed': True, 'result': pin(body), 'signed_log_rows': len(rows),
        'exact_scaling_cases': len(examples), 'new_exp_log_series_evaluations': 0,
        'new_model_native_codec_J_evaluations': 0, 'cpu_seconds': result['cpu_seconds'],
        'wall_seconds': result['wall_seconds']}, sort_keys=True))


if __name__ == '__main__':
    main()
