"""Lossless tabular projection of saved JSON statistics; no numerical/model imports."""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path

PINS = {
    'class_summary.json': '4cabb9d77e3b295101480eeee41f72eafde6eb8fae48fe617144ade699cb82c7',
    'paired_classes.json': 'd937dbc3e6fd017eb74d486f5035ab72758a36575bfc212218c835fdf03ddeb7',
    'paired_summary.json': '03c92baef3de38d849555e36fdcc0970c35b70863c5831faf3d7500b3aedfc58',
    'policy_summary.json': '14d8a0e4b0c6269cac39ed1a2eb03fa8a4ecb025445355c7b92c97b440abf606',
    'retained_class_summary.json': '9b83170475498367db2966e95ed881ea7faa4ba4b31617b60d2de09d28fcd548',
    'retained_policy_summary.json': 'b846918595673541d2fcb28cea0f15a5740e6a0305e2d02881a1a5800a9c9e1a',
    'train_validation_gap.json': '648ca8ddd3d3cb2ef37ea7df64b5d490964fbfcbcf7fbc1f0c77f043b6da4f93',
    'training_context.json': 'b74e3cbad2de5ab17efcf923daccb0351a0d6cb5a6ccfc06730d3d50eebd299b',
}
META = ('seed', 'policy', 'mode', 'comparator', 'comparator_mode',
        'comparator_source', 'per_input_file', 'sign_rule')
METRICS = ('foreground_mse', 'macs', 'quality', 'text_accuracy', 'utility')
STATS = ('higher_is_better', 'maximum', 'mean', 'minimum', 'n', 'negative', 'positive', 'zero')


def identity(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def write_json(path, data):
    with path.open('x', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)
        f.write('\n')


def project_csv(path, rows, classes):
    meta = META + (('digit',) if classes else ())
    fields = list(meta) + [m + '.' + s for m in METRICS for s in STATS]
    flattened = []
    for row in rows:
        assert set(row) == set(meta) | {'metrics'}
        assert set(row['metrics']) == set(METRICS)
        result = {key: row[key] for key in meta}
        for metric in METRICS:
            assert set(row['metrics'][metric]) == set(STATS)
            for key, value in row['metrics'][metric].items():
                assert type(value) in (bool, int, float)
                assert not isinstance(value, float) or math.isfinite(value)
                result[metric + '.' + key] = value
        flattened.append(result)
    with path.open('x', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fields, lineterminator='\n')
        writer.writeheader()
        writer.writerows(flattened)
    with path.open(newline='', encoding='utf-8') as f:
        restored = list(csv.DictReader(f))
    assert len(restored) == len(flattened)
    for original, saved in zip(flattened, restored, strict=True):
        for key, value in original.items():
            if type(value) is bool:
                assert saved[key] == str(value)
            elif type(value) is float:
                assert float(saved[key]).hex() == value.hex()
            elif type(value) is int:
                assert int(saved[key]) == value
            else:
                assert saved[key] == value
    return dict(rows=len(rows), fields=fields, all_saved_numeric_bits_roundtrip=True,
                negative_mean_utility=sum(r['metrics']['utility']['mean'] < 0 for r in rows),
                positive_mean_utility=sum(r['metrics']['utility']['mean'] > 0 for r in rows),
                zero_mean_utility=sum(r['metrics']['utility']['mean'] == 0 for r in rows))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tables', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    payload = {name: (args.tables / name).read_bytes() for name in PINS}
    inputs = {name: identity(raw) for name, raw in payload.items()}
    assert all(inputs[name]['sha256'] == sha for name, sha in PINS.items())
    args.output.mkdir()
    rows = json.loads(payload['paired_summary.json'])
    classes = json.loads(payload['paired_classes.json'])
    assert len(rows) == 216 and len(classes) == 2160
    assert {str(r['seed']) for r in classes} == {'1103', '2207', '3301', 'pooled'}
    checks = {'paired_summary.csv': project_csv(args.output / 'paired_summary.csv', rows, False)}
    for seed in (1103, 2207, 3301, 'pooled'):
        selected = [row for row in classes if row['seed'] == seed]
        assert len(selected) == 540
        name = 'paired_classes_' + str(seed) + '.csv'
        checks[name] = project_csv(args.output / name, selected, True)
    for name, raw in payload.items():
        if name not in ('paired_summary.json', 'paired_classes.json'):
            with (args.output / name).open('xb') as f:
                f.write(raw)
    assert checks['paired_summary.csv']['negative_mean_utility'] == 93
    assert sum(v['negative_mean_utility'] for k, v in checks.items() if k.startswith('paired_classes_')) == 971
    assert all((args.tables / name).read_bytes() == raw for name, raw in payload.items())
    write_json(args.output / 'PROJECTION.json', dict(
        schema='hepta.selected-evaluation.saved-table-projection.v1',
        input_tables=inputs, output_checks=checks, source=identity(Path(__file__).read_bytes()),
        model_or_scorer_executed=False, arrays_decoded=False, rows_dropped=0,
        statistics_recomputed=False, source_unchanged=True,
        numeric_encoding='Python shortest round-trip float64; each value checked by float.hex',
        boolean_encoding='True or False',
        note='Per-input arrays remain in original scientific output; CSV carries all original paired summary fields'))
    print(json.dumps(dict(passed=True, paired_rows=216, paired_class_rows=2160,
                         negative_mean_utility_pairs=93, negative_mean_utility_classes=971)))


if __name__ == '__main__':
    main()
