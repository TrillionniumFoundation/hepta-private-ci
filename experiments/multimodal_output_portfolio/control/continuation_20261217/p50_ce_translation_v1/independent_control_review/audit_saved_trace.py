"""Check four saved log traces with integer inequalities; no new log evaluation."""
from fractions import Fraction as F
from pathlib import Path
import hashlib
import json
import re
import stat

BASE = Path('/workspace/scratch/722d298732ac/.audit_tmp/p50_ce_translation_v1')
OUT = Path(__file__).resolve().parent
PRIOR = Path('/workspace/scratch/722d298732ac/.audit_tmp/p50_actual_control_v1')
Q = 1 << 192
CHECKS, READS = [], {}


def check(label, ok):
    CHECKS.append({'label': label, 'passed': bool(ok)})
    if not ok:
        raise AssertionError(label)


def identity(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest(),
            'git_blob': hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()}


def unique_object(pairs):
    out = {}
    for k, v in pairs:
        if k in out:
            raise ValueError('duplicate JSON key: ' + k)
        out[k] = v
    return out


def read(path, cap=131072):
    before = path.lstat()
    check(str(path) + ':regular-nonsymlink', stat.S_ISREG(before.st_mode))
    check(str(path) + ':bounded', before.st_size <= cap)
    raw = path.read_bytes()
    after = path.lstat()
    fields = ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns')
    check(str(path) + ':stable-stat', all(getattr(before, k) == getattr(after, k) for k in fields))
    check(str(path) + ':complete-read', len(raw) == before.st_size)
    READS[str(path)] = identity(raw)
    return raw


def parse(raw):
    return json.loads(raw, object_pairs_hook=unique_object,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))


def integer(value):
    if type(value) is int:
        return value
    if type(value) is not str or re.fullmatch(r'0|-?[1-9][0-9]*', value) is None:
        raise ValueError('noncanonical integer')
    return int(value)


def rational(pair):
    if type(pair) is not list or len(pair) != 2:
        raise ValueError('rational pair')
    n, d = map(integer, pair)
    if d <= 0:
        raise ValueError('nonpositive denominator')
    value = F(n, d)
    if (value.numerator, value.denominator) != (n, d):
        raise ValueError('unreduced rational')
    return value


def pair(value):
    return [str(value.numerator), str(value.denominator)]


def floor_relation(a, b, q):
    return b > 0 and q * b <= a < (q + 1) * b


def ceil_relation(a, b, q):
    return b > 0 and (q - 1) * b < a <= q * b


def decimal_check(label, text, value, upper):
    check(label + ':format', re.fullmatch(r'-?[0-9]+\.[0-9]{18}', text) is not None)
    seen, unit = F(text), F(1, 10**18)
    check(label + ':direction', seen - unit < value <= seen if upper else seen <= value < seen + unit)


def main():
    actual = BASE / 'actual'
    names = {'source.original.py', 'input.original.json', 'TRACE.json', 'RESULT.json', 'RECEIPT.json', 'ARTIFACT_MANIFEST.json'}
    check('six-actual-names', {p.name for p in actual.iterdir()} == names)
    raw = {name: read(actual / name) for name in sorted(names)}
    source, inp, proof = (read(BASE / p) for p in ('translate.py', 'INPUT.json', 'PROOF_ZH.md'))
    check('source-fixed-git', identity(source)['git_blob'] == '78ef332847e4fb7ce9418f3cfd41a8e4b3d7aaea')
    check('input-fixed-git', identity(inp)['git_blob'] == '751abf05bbeceb256adf15237c51c084727fbadd')
    check('proof-fixed-git', identity(proof)['git_blob'] == 'eaa99f08eee45fcc241d7f93f4527ddab0ff6446')
    check('source-complete-copy', raw['source.original.py'] == source)
    check('input-complete-copy', raw['input.original.json'] == inp)
    spec = parse(inp)
    trace, result, receipt, manifest = (parse(raw[n]) for n in ('TRACE.json', 'RESULT.json', 'RECEIPT.json', 'ARTIFACT_MANIFEST.json'))
    check('manifest-schema', manifest['schema'] == 'hepta.p50.ce-translation.v1.artifacts')
    check('manifest-complete-scope', manifest['complete'] is True and manifest['manifest_excludes_itself'] is True)
    rows = manifest['files']
    check('manifest-five-unique', len(rows) == 5 and {r['name'] for r in rows} == names - {'ARTIFACT_MANIFEST.json'})
    for row in rows:
        check('manifest:' + row['name'], {k: row[k] for k in ('bytes', 'sha256', 'git_blob')} == identity(raw[row['name']]))
    check('manifest-size-sum', manifest['bytes_before_manifest'] == sum(len(raw[n]) for n in names - {'ARTIFACT_MANIFEST.json'}))
    check('receipt-source-input', receipt['source'] == identity(source) and receipt['input'] == identity(inp))
    check('receipt-four-preceding', set(receipt['complete_before_receipt']) == names - {'RECEIPT.json', 'ARTIFACT_MANIFEST.json'})
    for name, ident in receipt['complete_before_receipt'].items():
        check('receipt-copy:' + name, ident == identity(raw[name]))
    check('receipt-resources', receipt['AS_bytes'] == 128 << 20 and receipt['CPU_soft_hard_seconds'] == [5, 6]
          and receipt['alarm_seconds'] == 15 and receipt['single_process'] is True)
    check('receipt-prepublication-measures', 0 <= receipt['cpu_seconds_before_publication'] < 5
          and 0 <= receipt['wall_seconds_before_publication'] < 15 and receipt['prefix_is_not_complete'] is True)
    check('fixed-work', spec['grid_bits'] == result['grid_bits'] == 192 and spec['terms_per_log'] == 96
          and spec['log_calls'] == result['new_log_calls'] == 4 and result['new_log_terms'] == 384)
    check('separate-zero-science', spec['new_exp_LP_model_calls'] == result['new_exp_LP_model_calls'] == 0
          and result['original_LP_new_log_stays_zero'] is True and result['NN_realization_or_adoption'] is False)
    inputs = {}
    for name, pin in spec['files'].items():
        data = read(Path(pin['path']))
        check('input-pin:' + name, identity(data) == {k: pin[k] for k in ('bytes', 'sha256', 'git_blob')})
        inputs[name] = parse(data)
    lp, cache, baseline, lp_manifest = (inputs[n] for n in
        ('RESULT.json', 'EXP_CACHE.original.json', 'BASELINE_INTERVAL.original.json', 'ARTIFACT_MANIFEST.json'))
    check('old-lp-status-work', lp['status'] == 'EXACT_ALL_ROOTS_CLOSED' and lp['all_roots_exact'] is True
          and lp['new_log'] == lp['new_exp'] == 0 and lp_manifest['complete_publication'] is True)
    lp_rows = {r['name']: r for r in lp_manifest['files']}
    check('old-solver-source', lp_rows['SOURCE.original.py']['computed_git_object'] == spec['source_git'] == 'b380a46fa9b45a1baf5db4a183c8d9bcb2c85ccd')
    for name in ('RESULT.json', 'EXP_CACHE.original.json', 'BASELINE_INTERVAL.original.json'):
        check('old-manifest-pin:' + name, all(lp_rows[name][k] == spec['files'][name][k] for k in ('bytes', 'sha256')))
    prior_raw = read(PRIOR / 'REPORT.json')
    check('prior-independent-report', identity(prior_raw)['git_blob'] == '0eab27ef7d9483a080c0a8e4b3b7f5bebbca63d0')
    prior = parse(prior_raw)
    check('prior-independent-completion', prior['status'] == 'ALL_SAVED_CERTIFICATES_INDEPENDENTLY_VERIFIED' and prior['all_passed'] is True)
    center = F(cache['center_q32_raw'], 1 << 32)
    check('fixed-center-and-eta', cache['center_q32_raw'] == 2662452046 and cache['grid_bits'] == 192
          and center == rational(result['center'])
          and center == F(integer(baseline['center']['numerator']), integer(baseline['center']['denominator']))
          and baseline['eta_exact'] == {'numerator': '1', 'denominator': '1'})
    old_lower = F(integer(baseline['ce_interval']['lower']['numerator']), integer(baseline['ce_interval']['lower']['denominator']))
    check('baseline-lower-binding', rational(result['baseline_CE_lower']) == old_lower)
    labels = [d + '/' + side for d in ('public_history', 'actor_feature') for side in ('upper_cost', 'lower_cost')]
    check('four-trace-order', len(trace) == 4 and [t['label'] for t in trace] == labels)
    check('uniform-tail-one-grid', 0 < 9 * Q < 4 * 193 * 3**193)
    by_label, summaries = {}, []
    for t in trace:
        label = t['label']
        cost, z = rational(t['cost']), rational(t['z'])
        check(label + ':cost-domain', F(1, 2) <= cost <= 1)
        check(label + ':rational-transform', z * (1 + cost) == 1 - cost and 0 <= z <= F(1, 3))
        zl, zu = map(integer, t['z_grid'])
        sl, su = map(integer, t['square_grid'])
        check(label + ':z-floor', floor_relation(z.numerator * Q, z.denominator, zl))
        check(label + ':z-ceil', ceil_relation(z.numerator * Q, z.denominator, zu))
        check(label + ':square-floor', floor_relation(zl * zl, Q, sl))
        check(label + ':square-ceil', ceil_relation(zu * zu, Q, su))
        check(label + ':positive-squares', 0 <= sl <= su <= Q)
        terms = t['terms']
        check(label + ':96-terms', len(terms) == 96)
        sum_lo = sum_hi = 0
        previous = None
        for k, row in enumerate(terms):
            check(label + f':row{k}:shape-index', type(row) is list and len(row) == 5 and type(row[0]) is int and row[0] == k)
            pl, pu, tl, tu = map(integer, row[1:])
            check(label + f':row{k}:nonnegative-order', 0 <= pl <= pu and 0 <= tl <= tu)
            if previous is None:
                check(label + ':row0:initial-power', [pl, pu] == [zl, zu])
            else:
                check(label + f':row{k}:power-floor', floor_relation(previous[0] * sl, Q, pl))
                check(label + f':row{k}:power-ceil', ceil_relation(previous[1] * su, Q, pu))
            check(label + f':row{k}:term-floor', floor_relation(pl, 2 * k + 1, tl))
            check(label + f':row{k}:term-ceil', ceil_relation(pu, 2 * k + 1, tu))
            sum_lo += tl
            sum_hi += tu
            previous = pl, pu
        check(label + ':tail-grid', type(t['tail_grid_upper']) is int and t['tail_grid_upper'] == 1)
        bounds = list(map(rational, t['negative_log_interval']))
        check(label + ':saved-sum-bounds', bounds == [F(2 * sum_lo, Q), F(2 * sum_hi + 1, Q)])
        check(label + ':single-log-width', bounds[1] - bounds[0] == F(193, Q))
        by_label[label] = bounds
        summaries.append({'label': label, 'terms_verified': 96, 'cost': pair(cost),
                          'negative_log_interval': [pair(x) for x in bounds],
                          'width': pair(bounds[1] - bounds[0]), 'finite_sum_grid': [str(sum_lo), str(sum_hi)]})
    domains = {}
    for domain in ('public_history', 'actor_feature'):
        saved, old = result['domains'][domain], lp['global_cost_bounds'][domain]
        cost_lo, cost_hi = map(rational, old['cost_interval'])
        check(domain + ':same-cost-pair', saved['cost_interval'] == old['cost_interval']
              == [prior['global_cost_bounds'][domain]['lower_cost'], prior['global_cost_bounds'][domain]['same_primal_upper_cost']])
        check(domain + ':old-prior-once', old['global_context_prior'] == ['1', '8'] and old['original_quality_floors'] == 32
              and old['all_eight_roots_closed'] is True and cost_lo <= cost_hi)
        tt = {t['label']: t for t in trace}
        check(domain + ':opposite-cost-endpoints', rational(tt[domain + '/upper_cost']['cost']) == cost_hi
              and rational(tt[domain + '/lower_cost']['cost']) == cost_lo)
        ce = list(map(rational, saved['CE_interval']))
        expected = [center + by_label[domain + '/upper_cost'][0], center + by_label[domain + '/lower_cost'][1]]
        check(domain + ':CE-direction-and-center', ce == expected and ce[0] <= ce[1])
        check(domain + ':237-grid-width', rational(saved['width']) == ce[1] - ce[0] == F(237, Q))
        gain = rational(saved['actor_quantized_gain_upper'])
        check(domain + ':quantized-gain-upper', gain == ce[1] - old_lower)
        ungain = rational(saved['unquantized_gain_upper_under_original_common_Q32_error_contract'])
        check(domain + ':two-quantization-errors', ungain == gain + F(1, 1 << 32))
        decimal_check(domain + ':CE-display-lower', saved['CE_outward_decimal18'][0], ce[0], False)
        decimal_check(domain + ':CE-display-upper', saved['CE_outward_decimal18'][1], ce[1], True)
        decimal_check(domain + ':quantized-gain-display', saved['actor_quantized_gain_upper_decimal18'], gain, True)
        decimal_check(domain + ':unquantized-gain-display', saved['unquantized_gain_upper_decimal18'], ungain, True)
        domains[domain] = saved
    check('feature-CE-below-public', rational(domains['actor_feature']['CE_interval'][1]) < rational(domains['public_history']['CE_interval'][0]))
    report = {'schema': 'hepta.p50.ce-translation.independent-control.v1', 'status': 'PASSED',
              'all_passed': True, 'checks': len(CHECKS), 'saved_traces': 4, 'saved_terms_checked': 384,
              'new_log_exp_LP_DP_model_calls': 0, 'scientific_source_imports': 0,
              'originals': {name: identity(data) for name, data in raw.items()},
              'originals_bytes': sum(map(len, raw.values())), 'input_and_scope_bindings': READS,
              'traces': summaries, 'domains': domains, 'receipt': receipt,
              'original_LP_new_log': lp['new_log'], 'prior_matrix_peer': 'c55a11a0335908ca6de25a6e3dcb2aac906654b1',
              'normal_execution': {'session': 21025, 'terminal_chunk': 'f711a1', 'exit_code': 0,
                                   'provenance': 'ROOT message; no local normal-terminal artifact supplied'},
              'limitations': ['Only the saved four-log postprocessing of the fixed generator P50 domains is audited.',
                              'True exponential optimum is bracketed by the certified c-minus optimum and c-plus at its saved primal.',
                              'No claim that a D16 policy or the shared neural network attains that optimum.',
                              'The old unguarded F32 actor is not retroactively certified to lie in the P50 class.',
                              'The extra 2^-32 unquantized difference allowance requires the original common Q32 error contract.',
                              'Prepublication CPU/wall in the receipt are not a complete-process resource total.']}
    for name, value in [('REPORT.json', report), ('CHECKS.json', CHECKS)]:
        with (OUT / name).open('x', encoding='utf-8') as f:
            json.dump(value, f, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
            f.write('\n')
    print(json.dumps({'status': report['status'], 'checks': len(CHECKS), 'traces': 4, 'saved_terms': 384,
                      'new_log_exp_LP_DP_model_calls': 0}, sort_keys=True))


if __name__ == '__main__':
    main()
