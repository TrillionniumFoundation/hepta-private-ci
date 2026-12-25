"""Post-event saved-scalar and witness verification; do not import the target audit."""
from pathlib import Path
from decimal import Decimal
from fractions import Fraction as F
import hashlib
import json
import re
import resource
import time

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT.parent / 'grpo_fcs_reproduction_v1'


def digest(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def main():
    wall = time.monotonic()
    resource.setrlimit(resource.RLIMIT_CPU, (5, 6))
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
    data_raw = (SOURCE / 'vendor/docs/static/js/data.js').read_bytes()
    result_raw = (SOURCE / 'audit_once/RESULT.json').read_bytes()
    assert digest(data_raw) == dict(bytes=8439, sha256='33aa9491adb32ce8e8a53b917a85ad16042060b6405215951ea6ae00f976a8a6')
    assert digest(result_raw) == dict(bytes=39104, sha256='3fc409a36b295e7b4a56669a79c0058b3d75e1b0b1d2bc73b5ee618351f3aa52')
    text = '\n'.join(x for x in data_raw.decode().splitlines() if not x.lstrip().startswith('//')).strip()
    assert text.startswith('window.WSP_DATA = {') and text.endswith('};')
    body = text.removeprefix('window.WSP_DATA = ')[:-1]
    body = re.sub(r'(?m)^(\s*)(n|benchmarks|models|settings):', r'\1"\2":', body)
    data = json.loads(body, parse_float=Decimal)
    result = json.loads(result_raw)
    assert result['complete'] is True and result['model_forwards'] == result['BP_steps'] == 0
    assert len(data['settings']) == len(result['settings']) == 20 and len(result['comparisons']) == 40
    public = {(s['model'], s['bench']): s for s in data['settings']}
    saved = {(s['model'], s['bench']): s for s in result['settings']}
    assert len(public) == len(saved) == 20 and public.keys() == saved.keys()
    methods = ('base', 'GRPO', 'WSP')
    marginal_checks = 0
    for key, row in saved.items():
        p = public[key]
        n = data['n'][p['bench']]
        assert row['n'] == n and 0 < n <= 5000
        for metric in ('strict', 'lenient', 'parse'):
            for count, shown in zip(row['counts'][metric], p[metric]):
                assert type(count) is int and 0 <= count <= n
                assert abs(F(100 * count, n) - F(shown)) <= F(1, 200)
                marginal_checks += 1
        for i, method in enumerate(methods):
            strict, length, parsed = (row['counts'][x][i] for x in ('strict', 'lenient', 'parse'))
            assert row['categories'][method] == [strict, parsed-strict, length-strict, n-parsed-length+strict]
    assert marginal_checks == 180
    witnesses, comparisons = 0, {}
    for comp in result['comparisons']:
        key = (comp['model'], comp['bench'])
        row, p = saved[key], public[key]
        method = comp['method']
        assert method in ('GRPO', 'WSP')
        method_index = methods.index(method)
        base, edited = row['categories']['base'], row['categories'][method]
        b, k = comp['base_parsed_edited_correct'], comp['base_unparsed_to_strict_correct']
        lo, hi = comp['actual_U_to_S_identified_bounds']
        assert k == edited[0]-b and lo == max(0, k-base[3]) and hi == min(base[2], k)
        assert F(comp['lenient_gain_pp']) == F(100 * (row['counts']['lenient'][method_index]-row['counts']['lenient'][0]), row['n'])
        for name, endpoint in (('lower_synthetic_flow_witness', lo), ('upper_synthetic_flow_witness', hi)):
            matrix = comp[name]
            assert len(matrix) == 4 and all(len(r) == 4 for r in matrix)
            assert all(type(x) is int and x >= 0 for r in matrix for x in r)
            assert [sum(r) for r in matrix] == base
            assert [sum(matrix[i][j] for i in range(4)) for j in range(4)] == edited
            assert matrix[0][0]+matrix[1][0] == b and matrix[2][0] == endpoint
            witnesses += 1
        for label, shown in [('strict', p['p'][method_index-1]),
                             ('lenient', p['plen'][method_index-1]),
                             ('parsed', p['sub']['p'][method_index-1])]:
            assert F(comp['published_p'][label]) == F(shown)
        comparisons[(key, method)] = comp
    assert len(comparisons) == 40 and witnesses == 80
    mismatches = []
    for item in result['derived_display_mismatches']:
        assert item['field'] == 'len'
        key, method = (item['model'], item['bench']), item['method']
        comp, p = comparisons[(key, method)], public[key]
        offset = methods.index(method)-1
        exact, shown = F(item['exact']), F(item['shown'])
        assert exact == F(comp['lenient_gain_pp']) and shown == F(p['len'][offset])
        difference = shown-exact
        assert F(1, 20000) < abs(difference) < F(1, 10000)
        mismatches.append(dict(model=key[0], benchmark=key[1], method=method,
            exact_lenient_pp=str(exact), displayed_lenient_pp=str(p['len'][offset]),
            displayed_minus_exact_pp=str(difference), approximate_difference_pp=float(difference),
            displayed_gain_minus_recovered_equals_displayed_lenient=
                F(p['gain'][offset])-F(p['rec'][offset]) == shown))
    assert len(mismatches) == 7
    holm = []
    for family in result['multiple_comparison_sensitivity']:
        assert len(family['directions']) == len(family['holm_reject']) == 20
        count = dict(positive=sum(r and d > 0 for r, d in zip(family['holm_reject'], family['directions'])),
                     negative=sum(r and d < 0 for r, d in zip(family['holm_reject'], family['directions'])))
        assert count == family['holm'] and family['paired_p_recomputed'] is False
        holm.append(dict(metric=family['metric'], comparison=family['comparison'],
                         saved_rejection_counts=count,
                         saved_rounding_stability=family['decisions_stable_over_p_rounding_interval']))
    assert len(holm) == 8
    # Original input bytes must remain unchanged after all read-only checks.
    assert (SOURCE / 'audit_once/RESULT.json').read_bytes() == result_raw
    assert (SOURCE / 'vendor/docs/static/js/data.js').read_bytes() == data_raw
    out = dict(complete=True, source_public_data=digest(data_raw), saved_result=digest(result_raw),
        marginal_saved_count_display_checks=marginal_checks, saved_transport_witnesses=witnesses,
        comparisons=40, settings=20, published_p_identity_checks=120,
        seven_display_differences=mismatches, saved_holm_counts=holm,
        target_modules_imported=0, target_qualifications_rerun=0, model_forwards=0,
        BP_steps=0, paired_predictions_read=0, paired_p_recomputed=False, Holm_recomputed=False,
        CPU_before_serialization=time.process_time(), wall_before_serialization=time.monotonic()-wall)
    raw = (json.dumps(out, ensure_ascii=False, sort_keys=True, indent=2)+'\n').encode()
    with (ROOT/'SAVED_RESULT_REVIEW_EVIDENCE.json').open('xb') as f:
        f.write(raw)
    print(json.dumps(dict(result=digest(raw), mismatches=mismatches, saved_holm_counts=holm), ensure_ascii=False))


if __name__ == '__main__':
    main()
