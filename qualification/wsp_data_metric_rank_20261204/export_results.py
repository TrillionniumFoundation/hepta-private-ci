"""Publish every fixed candidate from pinned completed reports; no model calls."""
import base64
import csv
import hashlib
import io
import json
from pathlib import Path
import zipfile

ROOT = Path('/home/qian-qi/.local/state/hcsn-wsp-rank-compiler-20261204-v1')
PINS = {
    'FIT_RESULT.json': '7d6cb1605a336770ded3fd41b908ec17b9436144f7aff6edce9da46f3689b941',
    'TEST_RESULT.json': 'c19a02816672724d7e80f89b1e75b27c09bf69a38cc101b478256e4478bbfca6',
    'CANDIDATE_SEAL.json': '69b061ea6d6e4c87e2e203724dd8e193f3385853fff1cba0775a707ccb2246f2',
}


def read(name):
    raw = (ROOT / name).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == PINS[name]
    return json.loads(raw)


def csv_bytes(rows):
    fields = list(dict.fromkeys(key for row in rows for key in row))
    output = io.StringIO(newline='')
    writer = csv.DictWriter(output, fieldnames=fields, lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue().encode()


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':')) + '\n').encode()


def main():
    fit, test, seal = (read(name) for name in PINS)
    assert fit['passed'] and test['passed'] and test['candidate_count'] == 720
    metrics, class_metrics, diagnostics, arrays = [], [], [], []
    fitted = {row['key']: row for row in fit['rows']}
    for row in test['rows']:
        base = {key: row[key] for key in ('key', 'seed', 'arm', 'dimension', 'penalty')}
        for item in row['evaluated']:
            flat = {**base, **{key: value for key, value in item.items()
                              if isinstance(value, (str, int, float, bool))}}
            for split in ('training', 'validation', 'test'):
                for key, value in item[split].items():
                    if isinstance(value, (str, int, float, bool)):
                        flat[split + '_' + key] = value
                class_metrics.append({'key': row['key'], 'id': item['id'], 'split': split,
                                      'confusion': item[split]['confusion'],
                                      'class_f1': item[split]['class_f1']})
            metrics.append(flat)
            diagnostics.append({'key': row['key'], 'id': item['id'],
                                **{key: value for key, value in item.items()
                                   if key not in ('training', 'validation', 'test')}})
        arrays.append({'key': row['key'],
                       'candidate_arrays': fitted[row['key']]['candidate_arrays'],
                       'score_arrays': row['score_arrays']})
    assert len(metrics) == 828 and len(class_metrics) == 2484 and len(arrays) == 36
    files = {
        'ALL_MODELS.csv': csv_bytes(metrics),
        'PAIRED_CLASSIFICATION.csv': csv_bytes(test['classification_pairs']),
        'THREE_SEED_GROUPS.csv': csv_bytes(test['summary']),
        'CLASS_METRICS.json': encoded(class_metrics),
        'NUMERICAL_DIAGNOSTICS.json': encoded(diagnostics),
        'ARRAY_MANIFEST.json': encoded({'rows': arrays,
            'fit_inputs': fit['source_inputs'], 'fit_array_reads': fit['array_reads'],
            'test_array_reads': test['array_reads']}),
        'CANDIDATE_SEAL.json': (ROOT / 'CANDIDATE_SEAL.json').read_bytes(),
        'FIT_METADATA.json': encoded({key: value for key, value in fit.items()
                                      if key not in ('rows', 'array_reads')}),
        'TEST_METADATA.json': encoded({key: value for key, value in test.items()
                                       if key not in ('rows', 'array_reads', 'summary', 'classification_pairs')}),
        'ORIGINAL_REPORT_PINS.json': encoded({name: {
            'sha256': digest, 'bytes': (ROOT / name).stat().st_size,
            'path': str(ROOT / name)} for name, digest in PINS.items()}),
    }
    manifest = {name: {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
                for name, raw in files.items()}
    files['EXPORT_MANIFEST.json'] = encoded(manifest)
    out = ROOT / 'publication_projection_v1'
    out.mkdir(mode=0o700)
    for name, raw in files.items():
        with (out / name).open('xb') as stream:
            stream.write(raw)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name, raw in sorted(files.items()):
            info = zipfile.ZipInfo(name, date_time=(2026, 12, 4, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, raw, compresslevel=9)
    raw = buf.getvalue()
    with (out / 'publication_projection.zip').open('xb') as stream:
        stream.write(raw)
    b64 = base64.b64encode(raw).decode('ascii')
    chunks = []
    for index, offset in enumerate(range(0, len(b64), 60000)):
        name = f'transfer_{index:03d}.txt'
        piece = b64[offset:offset+60000]
        with (out / name).open('x') as stream:
            stream.write(piece)
        chunks.append({'path': str(out/name), 'bytes': len(piece),
                       'sha256': hashlib.sha256(piece.encode()).hexdigest()})
    print(json.dumps({'passed': True, 'model_or_optimizer_calls': 0,
        'files': manifest, 'zip': {'path': str(out/'publication_projection.zip'),
        'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}, 'chunks': chunks}))


if __name__ == '__main__':
    main()
