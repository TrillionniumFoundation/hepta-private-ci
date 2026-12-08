"""Mechanical report projection; does not change thresholds, models or outcomes."""
import base64
import collections
import csv
from fractions import Fraction
import gzip
import hashlib
import io
import json
from pathlib import Path

ROOT = Path('/home/qian-qi/wsp-public-20261204/native_contrast_projection_v1')
PINS = {'RESULT.json': 'd82d7f3f45765a4eab323fedc0a24a58041c93a8ae863b395f99c887df0ee513',
        'INDEPENDENT_REPLAY.json': '237f0082a6bc95ec008cdd239ef5c6ada2d7d109c2706e12504ef441847d90e4',
        'EXECUTION_RECEIPT.json': '2b55958a6961d8ebaf932705af2114c3538e45bdd7e540e088e69a4df1f857c4'}
original, manifest = {}, []
for name, digest in PINS.items():
    raw = (ROOT / name).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == digest
    original[name] = json.loads(raw)
    manifest.append({'name': name, 'path': str(ROOT / name), 'bytes': len(raw), 'sha256': digest})
d = original['RESULT.json']
frac = lambda v: Fraction(int(v['numerator']), int(v['denominator']))
rat = lambda v: {'numerator': str(v.numerator), 'denominator': str(v.denominator)}
groups = collections.defaultdict(list)
comparison_rows, tensor_rows, models, heads, preserved_counterexamples = [], [], [], [], []
for head in d['rows']:
    identity = {k: head[k] for k in ('key', 'seed', 'arm', 'dimension', 'method', 'candidate_id')}
    models.append({**identity, 'compiled_archive': head['compiled_archive'], 'source_archive': head['source_archive']})
    failures = flips = inconclusive = 0
    for split in head['splits']:
        for kind in ('scores', 'probabilities'):
            for path, pin in split[kind].items():
                tensor_rows.append([head['key'], head['method'], split['split'], path, kind,
                    pin['dtype_str'], *pin['shape'], pin['bytes'], pin['sha256']])
        for c in split['comparisons']:
            groups[c['candidate'], c['baseline']].append(c)
            failures += not c['passed']
            flips += c['argmax_disagreements']
            inconclusive += c['margin_inconclusive_rows']
            ratio = c['maximum_row_normalized_error']
            comparison_rows.append([head['key'], head['method'], split['split'], c['candidate'], c['baseline'],
                c['rows'], c['passed'], c['argmax_disagreements'], c['margin_certified_rows'],
                c['margin_inconclusive_rows'], c['baseline_tied_rows'], c['centered_logit_threshold_failed_rows'],
                c['probability_threshold_failed_rows'], c['failed_rows'], ratio['numerator'], ratio['denominator'],
                c['maximum_probability_absolute_error'], len(c['counterexamples']), c['counterexamples_truncated']])
            for row in c['counterexamples']:
                if row['baseline_class'] != row['candidate_class']:
                    preserved_counterexamples.append({**identity, 'split': split['split'],
                        'candidate': c['candidate'], 'baseline': c['baseline'], **row})
    heads.append({**identity, 'failed_comparisons': failures, 'comparison_argmax_disagreements': flips,
                  'comparison_margin_inconclusive_rows': inconclusive})
summary = {k: v for k, v in d.items() if k not in ('rows', 'read_files')}
summary['grouped_comparisons'] = []
for (candidate, baseline), comparisons in groups.items():
    row = {'candidate': candidate, 'baseline': baseline, 'comparison_endpoints': len(comparisons),
           'maximum_row_normalized_error': rat(max(frac(c['maximum_row_normalized_error']) for c in comparisons)),
           'maximum_probability_absolute_error': max(c['maximum_probability_absolute_error'] for c in comparisons),
           'failed_comparisons': sum(not c['passed'] for c in comparisons)}
    for key in ('rows', 'argmax_disagreements', 'margin_certified_rows', 'margin_inconclusive_rows',
                'centered_logit_threshold_failed_rows', 'probability_threshold_failed_rows'):
        row[key] = sum(c[key] for c in comparisons)
    summary['grouped_comparisons'].append(row)
summary['per_head'] = heads
summary['failing_head_count'] = sum(h['failed_comparisons'] > 0 for h in heads)
summary['comparison_counts_are_correlated_not_unique_examples'] = True


def csv_text(header, rows):
    out = io.StringIO(newline='')
    writer = csv.writer(out, lineterminator='\n')
    writer.writerow(header)
    writer.writerows(rows)
    return out.getvalue()


bundle = {'schema': 'native_contrast_public_projection_v1', 'original_file_manifest': manifest,
    'summary': summary, 'independent_replay': original['INDEPENDENT_REPLAY.json'],
    'execution_receipt': original['EXECUTION_RECEIPT.json'], 'compiled_model_manifest': models,
    'preserved_class_change_counterexamples': preserved_counterexamples,
    'counterexample_limitation': 'Only the producer first128 affected rows per comparison were retained; class changes beyond that prefix may not be listed here. Complete counts and all trace hashes were independently replayed.',
    'comparisons_csv': csv_text(['key','method','split','candidate','baseline','rows','passed','argmax_disagreements',
        'margin_certified_rows','margin_inconclusive_rows','baseline_tied_rows','logit_threshold_failed_rows',
        'probability_threshold_failed_rows','failed_rows','max_normalized_error_num','max_normalized_error_den',
        'max_probability_absolute_error','stored_counterexamples','counterexamples_truncated'], comparison_rows),
    'tensor_manifest_csv': csv_text(['key','method','split','path','kind','dtype','n','classes','bytes','sha256'], tensor_rows),
    'projection_source_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
raw = json.dumps(bundle, separators=(',', ':'), sort_keys=True, allow_nan=False).encode()
print(json.dumps({'schema': bundle['schema'], 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest(),
                  'gzip_base64': base64.b64encode(gzip.compress(raw, mtime=0)).decode()}, separators=(',', ':')))
