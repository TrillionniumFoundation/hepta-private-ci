"""Four bounded directed-grid logarithm evaluations; no LP/model/exp calls."""
from fractions import Fraction as F
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time

ROOT = Path(__file__).resolve().parent
Q, N = 1 << 192, 96
CAPS = {'source.original.py': 16384, 'input.original.json': 8192,
        'TRACE.json': 262144, 'RESULT.json': 32768,
        'RECEIPT.json': 8192, 'ARTIFACT_MANIFEST.json': 8192}

def need(ok, why):
    if not ok:
        raise ValueError(why)

def sha(b):
    return hashlib.sha256(b).hexdigest()

def identity(b):
    return {'bytes': len(b), 'sha256': sha(b),
            'git_blob': hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()}

def frac(x):
    return F(int(x[0]), int(x[1]))

def pair(x):
    return [str(x.numerator), str(x.denominator)]

def ceil_div(a, b):
    return -((-a)//b)

def display(x, upper):
    k = ceil_div(x.numerator*10**18, x.denominator) if upper else x.numerator*10**18//x.denominator
    sign = '-' if k < 0 else ''
    k = abs(k)
    return sign+str(k//10**18)+'.'+str(k % 10**18).zfill(18)

def negative_log(c, label, traces):
    need(F(1, 2) <= c <= 1, 'fixed log domain')
    z = (1-c)/(1+c)
    lo, hi = z.numerator*Q//z.denominator, ceil_div(z.numerator*Q, z.denominator)
    square_lo, square_hi = lo*lo//Q, ceil_div(hi*hi, Q)
    power_lo, power_hi, sum_lo, sum_hi = lo, hi, 0, 0
    rows = []
    for k in range(N):
        d = 2*k+1
        term_lo, term_hi = power_lo//d, ceil_div(power_hi, d)
        rows.append([k, str(power_lo), str(power_hi), str(term_lo), str(term_hi)])
        sum_lo += term_lo
        sum_hi += term_hi
        power_lo = power_lo*square_lo//Q
        power_hi = ceil_div(power_hi*square_hi, Q)
    tail = ceil_div(9*Q, 4*(2*N+1)*3**(2*N+1))
    need(tail == 1, 'uniform positive tail bound')
    bounds = [F(2*sum_lo, Q), F(2*sum_hi+tail, Q)]
    traces.append({'label': label, 'cost': pair(c), 'z': pair(z), 'z_grid': [str(lo), str(hi)],
                   'square_grid': [str(square_lo), str(square_hi)], 'terms': rows,
                   'tail_grid_upper': tail, 'negative_log_interval': [pair(x) for x in bounds]})
    return bounds

def main():
    start_wall, start_cpu = time.monotonic(), time.process_time()
    resource.setrlimit(resource.RLIMIT_AS, (128 << 20, 128 << 20))
    resource.setrlimit(resource.RLIMIT_CPU, (5, 6))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1 << 20, 1 << 20))
    resource.setrlimit(resource.RLIMIT_NOFILE, (32, 32))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    os.setpriority(os.PRIO_PROCESS, 0, max(15, os.getpriority(os.PRIO_PROCESS, 0)))
    signal.signal(signal.SIGALRM, lambda *_: os._exit(124))
    signal.alarm(15)
    need(sys.version_info[:3] == (3, 12, 16) and len(sys.argv) == 3, 'fixed interpreter and args')
    source, inp = Path(__file__).read_bytes(), (ROOT/'INPUT.json').read_bytes()
    need(sha(source) == sys.argv[1] and sha(inp) == sys.argv[2], 'frozen source and INPUT')
    spec = json.loads(inp)
    need(spec['grid_bits'] == 192 and spec['terms_per_log'] == 96 and spec['log_calls'] == 4, 'fixed work')
    data = {}
    for name, pin in spec['files'].items():
        need(pin['bytes'] <= 131072, 'input size')
        with Path(pin['path']).open('rb') as f:
            b = f.read(pin['bytes']+1)
        need(identity(b) == {k: pin[k] for k in ('bytes', 'sha256', 'git_blob')}, 'pinned '+name)
        data[name] = json.loads(b)
    result, cache, baseline, manifest = (data[n] for n in
        ['RESULT.json', 'EXP_CACHE.original.json', 'BASELINE_INTERVAL.original.json', 'ARTIFACT_MANIFEST.json'])
    need(result['status'] == 'EXACT_ALL_ROOTS_CLOSED' and result['all_roots_exact'] is True
         and result['new_exp'] == 0 and result['new_log'] == 0, 'original LP status/work')
    need(manifest['complete_publication'] is True and manifest['status'] == result['status'], 'original manifest')
    rows = {x['name']: x for x in manifest['files']}
    need(rows['SOURCE.original.py']['computed_git_object'] == spec['source_git'], 'original solver identity')
    for name in ['RESULT.json', 'EXP_CACHE.original.json', 'BASELINE_INTERVAL.original.json']:
        need(rows[name]['sha256'] == spec['files'][name]['sha256'], 'manifest binding '+name)
    need(cache['grid_bits'] == 192 and cache['center_q32_raw'] == 2662452046, 'fixed cache center')
    center = F(cache['center_q32_raw'], 1 << 32)
    need(center == F(int(baseline['center']['numerator']), int(baseline['center']['denominator']))
         and baseline['eta_exact'] == {'numerator': '1', 'denominator': '1'}, 'same center/eta')
    old_lower = F(int(baseline['ce_interval']['lower']['numerator']),
                  int(baseline['ce_interval']['lower']['denominator']))
    traces, domains = [], {}
    for domain in ['public_history', 'actor_feature']:
        r = result['global_cost_bounds'][domain]
        need(r['all_eight_roots_closed'] is True and r['original_quality_floors'] == 32, 'eight roots/floors')
        lower, upper = map(frac, r['cost_interval'])
        need(lower <= upper, 'cost order')
        nu = negative_log(upper, domain+'/upper_cost', traces)
        nl = negative_log(lower, domain+'/lower_cost', traces)
        ce = [center+nu[0], center+nl[1]]
        gain = ce[1]-old_lower
        domains[domain] = {'cost_interval': r['cost_interval'], 'CE_interval': [pair(x) for x in ce],
            'CE_outward_decimal18': [display(ce[0], False), display(ce[1], True)],
            'width': pair(ce[1]-ce[0]), 'actor_quantized_gain_upper': pair(gain),
            'actor_quantized_gain_upper_decimal18': display(gain, True),
            'unquantized_gain_upper_under_original_common_Q32_error_contract': pair(gain+F(1, 1 << 32)),
            'unquantized_gain_upper_decimal18': display(gain+F(1, 1 << 32), True)}
    need(len(traces) == 4 and sum(len(t['terms']) for t in traces) == 384, 'exact new work')
    out = ROOT/'actual'
    out.mkdir(mode=0o700, exist_ok=False)
    written = {}
    def save(name, raw):
        need(name in CAPS and len(raw) <= CAPS[name] and name not in written, 'output cap/name')
        with (out/name).open('xb') as f:
            f.write(raw)
        written[name] = identity(raw)
    def encode(x):
        return (json.dumps(x, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()
    save('source.original.py', source)
    save('input.original.json', inp)
    save('TRACE.json', encode(traces))
    report = {'schema': 'hepta.p50.ce-translation.v1.result', 'status': 'COMPLETE',
              'grid_bits': 192, 'new_log_calls': 4, 'new_log_terms': 384,
              'new_exp_LP_model_calls': 0, 'original_LP_new_log_stays_zero': True,
              'baseline_CE_lower': pair(old_lower), 'center': pair(center), 'domains': domains,
              'NN_realization_or_adoption': False, 'depends_on_full_P50_matrix_review': True}
    save('RESULT.json', encode(report))
    save('RECEIPT.json', encode({'schema': 'hepta.p50.ce-translation.v1.receipt',
        'cpu_seconds_before_publication': time.process_time()-start_cpu,
        'wall_seconds_before_publication': time.monotonic()-start_wall,
        'source': identity(source), 'input': identity(inp), 'single_process': True,
        'CPU_soft_hard_seconds': [5, 6], 'AS_bytes': 128 << 20, 'alarm_seconds': 15,
        'prefix_is_not_complete': True, 'complete_before_receipt': dict(written)}))
    save('ARTIFACT_MANIFEST.json', encode({'schema': 'hepta.p50.ce-translation.v1.artifacts',
        'complete': True, 'manifest_excludes_itself': True,
        'files': [{'name': k, **v} for k, v in sorted(written.items())],
        'bytes_before_manifest': sum(x['bytes'] for x in written.values())}))
    print(json.dumps({'status': 'COMPLETE', 'new_log_calls': 4, 'new_log_terms': 384,
                      'domains': domains}, sort_keys=True))
    return 0

if __name__ == '__main__':
    raise SystemExit(main())
