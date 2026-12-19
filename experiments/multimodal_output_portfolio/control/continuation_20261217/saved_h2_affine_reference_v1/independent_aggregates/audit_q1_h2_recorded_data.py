"""Audit saved H2 reference records only; no actor, codec or reference rerun."""
from pathlib import Path
from fractions import Fraction
import collections
import hashlib
import json
import zipfile

BASE = Path('/tmp/hepta_ndu_20261217')
RAW = BASE / 'Q1_H2_AFFINE_REFERENCE_RECEIVED.jsonl'
ZIP = BASE / 'q1_generator_originals_120.received.zip'
OUT = BASE / 'Q1_H2_RECORDED_DATA_INDEPENDENT_AUDIT.json'
CHECKS = []

def check(name, condition):
    CHECKS.append({'name': name, 'passed': bool(condition)})
    if not condition:
        raise ValueError(name)

def unique(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError('duplicate JSON key')
        out[key] = value
    return out

def q(pair):
    if not isinstance(pair, list) or len(pair) != 2 or any(type(x) is not str for x in pair):
        raise ValueError('recorded rational pair')
    n, d = map(int, pair)
    if str(n) != pair[0] or str(d) != pair[1] or d <= 0:
        raise ValueError('canonical positive-denominator rational')
    return Fraction(n, d)

def encoded(value):
    return [str(value.numerator), str(value.denominator)]

raw = RAW.read_bytes()
check('complete JSONL identity', len(raw) == 2120332 and hashlib.sha256(raw).hexdigest() ==
      'ae213454191cee12d9c08eca8e479303328e03729c2318a947ac530e8cb2c225')
rows = [json.loads(line, object_pairs_hook=unique) for line in raw.splitlines()]
counts = collections.Counter(row['kind'] for row in rows)
check('exact 4790 record-kind counts', dict(counts) == {'header': 1, 'tree_input': 32,
      'generation_step': 4608, 'tree_profile': 128, 'cohort_mean': 16,
      'train_difference_only': 4, 'final': 1})
header, final = rows[0], rows[-1]
check('header and final positions', header['kind'] == 'header' and final['kind'] == 'final')
check('frozen ZIP and parent manifest identities', header['zip_sha256'] ==
      'd6dc671ca67b6043283f03094c516bbfcbba010c9933e5856b242b2f25b95c87' and
      header['outer_sha256'] == 'c94587908cbfb8714233b185589e0bb9df6120c1d9247196cbbc7ef9e5fdf4e3')
check('original four profile definitions', header['profiles'] == [
      {'beta': 0, 'kappa': ['0', '1']}, {'beta': 0, 'kappa': ['1', '4']},
      {'beta': 1, 'kappa': ['0', '1']}, {'beta': 1, 'kappa': ['1', '4']}])
cohorts = ('train_initial', 'round_01/actual', 'eval_initial', 'eval_final')
trees = {(r['cohort'], r['tree_index']): r for r in rows if r['kind'] == 'tree_input'}
profiles = {(r['cohort'], r['tree_index'], r['profile']): r for r in rows if r['kind'] == 'tree_profile'}
means = {(r['cohort'], r['profile']): r for r in rows if r['kind'] == 'cohort_mean'}
diffs = {r['profile']: r for r in rows if r['kind'] == 'train_difference_only'}
check('32 unique saved-tree identities', set(trees) == {(c, i) for c in cohorts for i in range(8)})
check('128 unique tree profiles', set(profiles) == {(c, i, p) for c in cohorts for i in range(8) for p in range(4)})
check('16 unique means and four differences', set(means) == {(c, p) for c in cohorts for p in range(4)} and set(diffs) == set(range(4)))
steps = [r for r in rows if r['kind'] == 'generation_step']
step_keys = {(r['cohort'], r['tree_index'], r['profile'], r['node'], r['action']) for r in steps}
check('4608 unique saved step identifiers', step_keys == {(c, i, p, n, a) for c in cohorts
      for i in range(8) for p in range(4) for n in range(9) for a in range(4)})
zip_raw = ZIP.read_bytes()
check('complete source ZIP identity', len(zip_raw) == 22907415 and hashlib.sha256(zip_raw).hexdigest() == header['zip_sha256'])
with zipfile.ZipFile(ZIP) as z:
    for key, item in trees.items():
        body = z.read(item['name'])
        check('tree raw pin ' + str(key), len(body) == item['bytes'] and hashlib.sha256(body).hexdigest() == item['sha256'])
        doc = json.loads(body, object_pairs_hook=unique)
        check('tree video identity ' + str(key), doc['video_id'] == item['video_id'])
for key, item in profiles.items():
    value = q(item['value'])
    lo, hi = map(int, item['value_q32'])
    check('recorded tree interval containment ' + str(key), Fraction(lo, 1 << 32) <= value <= Fraction(hi, 1 << 32))
    check('profile video identity ' + str(key), item['video_id'] == trees[key[:2]]['video_id'])
for (cohort, profile), item in means.items():
    mean = sum((q(profiles[(cohort, i, profile)]['value']) for i in range(8)), Fraction()) / 8
    check('mean of recorded values ' + str((cohort, profile)), item['contexts'] == 8 and mean == q(item['value']))
    lo, hi = map(int, item['value_q32'])
    check('recorded mean interval containment ' + str((cohort, profile)), Fraction(lo, 1 << 32) <= mean <= Fraction(hi, 1 << 32))
differences = []
for profile in range(4):
    item = diffs[profile]
    value = q(means[('round_01/actual', profile)]['value']) - q(means[('train_initial', profile)]['value'])
    check('recorded train subtraction ' + str(profile), value == q(item['value']) and value < 0)
    lo, hi = map(int, item['value_q32'])
    check('strictly negative recorded Q32 bracket ' + str(profile), Fraction(lo, 1 << 32) <= value <= Fraction(hi, 1 << 32) < 0)
    check('no old acceptance change ' + str(profile), item['changes_old_acceptance'] is False)
    for i in range(8):
        a, b = profiles[('eval_initial', i, profile)], profiles[('eval_final', i, profile)]
        check('held-out saved value and enclosure equal ' + str((i, profile)), a['value'] == b['value'] and a['value_q32'] == b['value_q32'])
    differences.append({'profile': profile, **header['profiles'][profile], 'exact_saved_difference': encoded(value),
                        'decimal_display_only': float(value), 'recorded_q32_bracket': item['value_q32']})
check('final byte prefix count', final['output_bytes_before_final'] == len(raw) - len(raw.splitlines(keepends=True)[-1]))
check('final success and unchanged acceptance flags', final['passed'] is True and final['same_checkpoint_eval_equal'] is True and final['new_acceptance_decision'] is None)
report = {'schema': 'hepta.q1.h2.recorded-data.independent-audit.v1', 'input_path': str(RAW),
          'input_bytes': len(raw), 'input_sha256': hashlib.sha256(raw).hexdigest(), 'source_sha256_from_header': header['source_sha256'],
          'record_counts': dict(counts), 'checks_count': len(CHECKS), 'checks': CHECKS, 'failures': 0,
          'train_differences': differences, 'same_checkpoint_eval_records_equal': True,
          'scope': 'Only saved identities, indices, recorded rational aggregation/subtraction and enclosure containment. No reference recurrence, actor, model, codec, interval enclosure or scoring rerun.',
          'not_certified_here': ['native Rust execution', 'continuous-model or critic error', 'independent per-step reference algebra', 'new NDU acceptance', 'natural-population benefit'],
          'producer_reported_counts_not_reexecuted': final['counts_before_final_write']}
out = (json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()
with OUT.open('xb') as f:
    f.write(out)
print(json.dumps({'output': str(OUT), 'bytes': len(out), 'sha256': hashlib.sha256(out).hexdigest(),
                  'checks': len(CHECKS), 'differences': differences}, ensure_ascii=False))
