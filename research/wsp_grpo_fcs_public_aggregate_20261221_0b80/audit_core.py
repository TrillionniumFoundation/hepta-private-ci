"""Exact marginal reconstruction and identified bounds, never paired-data fabrication."""
from decimal import Decimal
from fractions import Fraction as F
import json
import re

METHODS = ('base', 'GRPO', 'WSP')
CLASSES = ('S_parsed_correct', 'P_parsed_wrong', 'U_unparsed_lenient_correct', 'V_unparsed_wrong')


def need(ok, message):
    if not ok:
        raise ValueError(message)


def parse_public_data(raw):
    need(type(raw) is bytes and len(raw) == 8439, 'fixed public source size')
    text = raw.decode('utf-8')
    lines = [line for line in text.splitlines() if not line.lstrip().startswith('//')]
    text = '\n'.join(lines).strip()
    need(text.startswith('window.WSP_DATA = {') and text.endswith('};'), 'fixed data assignment envelope')
    body = text[len('window.WSP_DATA = '):-1]
    body = re.sub(r'(?m)^(\s*)(n|benchmarks|models|settings):', r'\1"\2":', body)
    result = json.loads(body, parse_float=Decimal)
    need(set(result) == {'n', 'benchmarks', 'models', 'settings'} and len(result['settings']) == 20,
         'complete20 source rows')
    expected = {(m['id'], b) for m in result['models'] for b in result['benchmarks']}
    actual = [(s['model'], s['bench']) for s in result['settings']]
    need(len(set(actual)) == 20 and set(actual) == expected, 'full5 by4 axes without duplicates')
    return result


def unique_count(shown, n, *, signed=False):
    need(type(n) is int and 1 <= n <= 5000, 'bounded sample size')
    center, half = F(shown), F(1, 200)
    lower, upper = (center-half)*n/100, (center+half)*n/100
    first = -((-lower.numerator)//lower.denominator)
    last = upper.numerator//upper.denominator
    first, last = max(-n if signed else 0, first), min(n, last)
    need(first == last, 'displayed percentage does not identify one integer')
    return first


def displayed_matches(value, shown, places):
    return abs(F(value)-F(shown)) <= F(1, 2*10**places)


def categories(strict, lenient, parsed, n):
    result = (strict, parsed-strict, lenient-strict, n-parsed-lenient+strict)
    need(all(type(v) is int and v >= 0 for v in result) and sum(result) == n, 'consistent four-state marginals')
    return result


def flow_bounds(base, edited, base_parsed_edited_correct):
    need(len(base) == len(edited) == 4 and sum(base) == sum(edited) and
         all(type(v) is int and v >= 0 for v in (*base, *edited)), 'nonnegative matching marginals')
    b = base_parsed_edited_correct
    need(type(b) is int and 0 <= b <= sum(base[:2]) and b <= edited[0], 'valid parsed-subset correct')
    k = edited[0]-b
    need(0 <= k <= sum(base[2:]), 'valid unparsed-subset correct')
    lo, hi = max(0, k-base[3]), min(base[2], k)
    need(lo <= hi, 'nonempty identified flow interval')
    return lo, hi, k


def flow_witness(base, edited, b, recovered):
    lo, hi, k = flow_bounds(base, edited, b)
    need(type(recovered) is int and lo <= recovered <= hi, 'feasible recovered flow')
    matrix = [[0]*4 for _ in range(4)]
    matrix[2][0], matrix[3][0] = recovered, k-recovered
    matrix[0][0] = min(base[0], b)
    matrix[1][0] = b-matrix[0][0]
    rows = [base[i]-matrix[i][0] for i in range(4)]
    columns = [0, *edited[1:]]
    for i in range(4):
        for j in range(1, 4):
            amount = min(rows[i], columns[j])
            matrix[i][j] = amount
            rows[i] -= amount
            columns[j] -= amount
    need(not any(rows) and not any(columns), 'complete transportation witness')
    need(tuple(map(sum, matrix)) == tuple(base) and
         tuple(sum(matrix[i][j] for i in range(4)) for j in range(4)) == tuple(edited), 'witness exact margins')
    need(matrix[0][0]+matrix[1][0] == b, 'witness parsed-subset constraint')
    return matrix


def reconstruct(data):
    rows, comparisons, mismatches = [], [], []
    checked = 0
    for s in data['settings']:
        n = data['n'][s['bench']]
        counts = {name: [unique_count(x, n) for x in s[name]] for name in ('strict', 'lenient', 'parse')}
        checked += 9
        cats = [categories(counts['strict'][i], counts['lenient'][i], counts['parse'][i], n) for i in range(3)]
        sub = s['sub']
        need(sub['n'] == counts['parse'][0], 'base parsed subset count')
        need(unique_count(sub['base'], sub['n']) == counts['strict'][0], 'base strict within parsed subset')
        if not displayed_matches(F(100*cats[0][2], n), s['u0'], 2):
            mismatches.append(dict(model=s['model'], bench=s['bench'], field='u0'))
        setting = dict(model=s['model'], bench=s['bench'], n=n, counts=counts,
                       categories=dict(zip(METHODS, cats)), empty_edit=s['empty'])
        rows.append(setting)
        for i, method in enumerate(METHODS[1:], 1):
            delta = counts['strict'][i]-counts['strict'][0]
            lenient = counts['lenient'][i]-counts['lenient'][0]
            recovered = cats[0][2]-cats[i][2]
            need(delta == lenient+recovered, 'exact FCS identity')
            for key, value in (('gain', delta), ('len', lenient), ('rec', recovered)):
                if not displayed_matches(F(100*value, n), s[key][i-1], 4):
                    mismatches.append(dict(model=s['model'], bench=s['bench'], method=method,
                        field=key, exact=str(F(100*value, n)), shown=str(s[key][i-1])))
            sub_delta = unique_count(sub['d'][i-1], sub['n'], signed=True)
            b = counts['strict'][0]+sub_delta
            lo, hi, k = flow_bounds(cats[0], cats[i], b)
            comparisons.append(dict(model=s['model'], bench=s['bench'], method=method, n=n,
                strict_delta_count=delta, lenient_delta_count=lenient, recovered_net_count=recovered,
                strict_gain_pp=str(F(100*delta, n)), lenient_gain_pp=str(F(100*lenient, n)),
                recovered_net_pp=str(F(100*recovered, n)),
                base_parsed_n=sub['n'], base_parsed_delta_count=sub_delta,
                base_parsed_edited_correct=b, base_unparsed_to_strict_correct=k,
                actual_U_to_S_identified_bounds=[lo, hi],
                lower_synthetic_flow_witness=flow_witness(cats[0], cats[i], b, lo),
                upper_synthetic_flow_witness=flow_witness(cats[0], cats[i], b, hi),
                published_p=dict(strict=str(s['p'][i-1]), lenient=str(s['plen'][i-1]), parsed=str(sub['p'][i-1]))))
    return dict(settings=rows, comparisons=comparisons, marginal_counts_checked=checked,
                derived_display_mismatches=mismatches, original_paired_predictions_reconstructed=False)


def holm(values):
    need(len(values) == 20 and all(F(0) <= x <= F(1) for x in values), 'one20-test probability family')
    ordered = sorted(range(20), key=lambda i: (values[i], i))
    decisions = [False]*20
    adjusted = [F(1)]*20
    maximum = F(0)
    for rank, index in enumerate(ordered):
        maximum = max(maximum, (20-rank)*values[index])
        adjusted[index] = min(F(1), maximum)
        decisions[index] = adjusted[index] <= F(1, 20)
    return decisions, adjusted


def rounded_p_interval(value):
    number = value if isinstance(value, Decimal) else Decimal(value)
    unit = F(Decimal(1).scaleb(number.as_tuple().exponent))/2
    return max(F(0), F(number)-unit), min(F(1), F(number)+unit)


def multiplicity(data, reconstructed):
    families = []
    for metric, key in (('strict', 'p'), ('lenient', 'plen'), ('base_parsed_subset', None)):
        for i, label in enumerate(('GRPO_vs_base', 'WSP_vs_base', 'WSP_vs_GRPO') if key else ('GRPO_vs_base', 'WSP_vs_base')):
            values, directions = [], []
            for s, row in zip(data['settings'], reconstructed['settings']):
                value = s[key][i] if key else s['sub']['p'][i]
                values.append(value)
                if key:
                    counts = row['counts'][metric]
                    delta = counts[i+1]-counts[0] if i < 2 else counts[2]-counts[1]
                else:
                    delta = unique_count(s['sub']['d'][i], s['sub']['n'], signed=True)
                directions.append((delta > 0)-(delta < 0))
            low, high = zip(*(rounded_p_interval(v) for v in values))
            reject, adjusted = holm(list(map(F, values)))
            low_reject, _ = holm(low)
            high_reject, _ = holm(high)
            naive = [F(v) <= F(1, 20) for v in values]
            def totals(decisions):
                return dict(positive=sum(d and s > 0 for d,s in zip(decisions,directions)),
                            negative=sum(d and s < 0 for d,s in zip(decisions,directions)))
            families.append(dict(metric=metric, comparison=label, published_p_input=True,
                paired_p_recomputed=False, unadjusted=totals(naive), holm=totals(reject),
                holm_reject=reject, holm_adjusted_p=[str(v) for v in adjusted],
                directions=directions, rounded_p_lower_holm=totals(low_reject),
                rounded_p_upper_holm=totals(high_reject),
                decisions_stable_over_p_rounding_interval=low_reject == high_reject))
    return families
