"""Package already certified public-data heads/witnesses without evaluation or training."""
import hashlib
import io
import json
import os
from pathlib import Path
import zipfile
import numpy as np

MAIN = Path('/home/qian-qi/.local/state/hcsn-wsp-ce-dual-certificate-20261204-v1')
ROOT = Path('/home/qian-qi/wsp-public-20261204/ce_dual_publication_v1')
PINS = {
    'PLAN.json': 'bda0bd982213e8cfe369f71561a6a8f09c0ed2ab2718f02f29687b3f1f15e4ec',
    'WITNESSES.json': 'ea4750422343f4cebbcd3bb4e6842e4b5cff10396d4950c5b9cbfd09703f5587',
    'CERTIFIED_GAPS.json': '8d20bac15da76e08be6af8c55e8842d85b1a7ff597956e109fbf93b27a1bca71',
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read(pin):
    data = Path(pin['path']).read_bytes()
    assert digest(data) == pin['sha256']
    assert 'bytes' not in pin or len(data) == pin['bytes']
    return data


def load(pin):
    return json.loads(read(pin))


def tensor(value):
    return {'shape': list(value.shape), 'dtype_str': value.dtype.str,
            'bytes': value.nbytes, 'sha256': digest(value.tobytes(order='C'))}


def put(path, raw):
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'wb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return {'path': str(path), 'bytes': len(raw), 'sha256': digest(raw)}


def run():
    documents = {name: load({'path': str(MAIN / name), 'sha256': value}) for name, value in PINS.items()}
    plan = documents['PLAN.json']
    v2_seal = load(plan['prior_v2_selection_seal'])
    v2_fit = load(v2_seal['fit_report'])
    fit_inputs = load(v2_seal['fit_inputs'])
    v1_pin = {'path': '/home/qian-qi/wsp-public-20261204/frozen_readout_comparison_v1/SELECTION_SEAL.json',
              'bytes': 83948, 'sha256': '945a88c397dea983c15c3581f2a0520431b38e9fb188e4719ad81571812ad116'}
    v1_seal = load(v1_pin)
    v1_fit = load(v1_seal['fit_report'])
    v1_rows = {row['key']: row for row in v1_fit['rows']}
    v2_rows = {row['key']: row for row in v2_fit['rows']}
    input_rows = {row['key']: row for row in fit_inputs['rows']}
    v1_selected = {(row['key'], row['method']): row for row in v1_seal['selected']}
    v2_selected = {row['key']: row for row in v2_seal['selected'] if row['role'] == 'primary'}
    index = {'schema': 'ce_frozen_binary_evidence_archive_v1', 'source_documents': PINS,
             'source_v1_seal': v1_pin, 'source_v1_fit': v1_seal['fit_report'],
             'source_v2_seal': plan['prior_v2_selection_seal'], 'source_v2_fit': v2_seal['fit_report'],
             'source_fit_inputs': v2_seal['fit_inputs'], 'feature_arrays_included': False,
             'validation_or_test_arrays_read': 0, 'optimization_calls': 0,
             'models_modified': 0, 'Q_modified': 0, 'entries': [], 'heads': []}
    zipped = io.BytesIO()
    with zipfile.ZipFile(zipped, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for witness in documents['WITNESSES.json']['witnesses']:
            key, cid = witness['key'], witness['candidate_id']
            old = next(row for row in v1_rows[key]['candidates'] if row['id'] == cid)
            current = next(row for row in v2_rows[key]['candidates'] if row['id'] == cid)
            assert old['parameter'] == current['parameter']
            assert cid == v1_selected[key, 'ce']['candidate_id'] == v2_selected[key]['candidate_id']
            assert witness['saved_model'] == v2_selected[key]['candidate_arrays'] == v2_rows[key]['candidate_arrays']
            assert witness['features'] == input_rows[key]['fit_features']
            assert witness['labels'] == input_rows[key]['fit_labels']
            tensors = {}
            for kind, pin in [('witness_arrays', witness['witness']), ('frozen_v2_models', witness['saved_model'])]:
                raw = read(pin)
                relative = kind + '/' + Path(pin['path']).name
                info = zipfile.ZipInfo(relative, date_time=(2026, 12, 4, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                info.external_attr = 0o600 << 16
                archive.writestr(info, raw, compresslevel=9)
                index['entries'].append({'archive_path': relative, 'original': pin})
                with np.load(io.BytesIO(raw), allow_pickle=False) as saved:
                    if kind == 'witness_arrays':
                        assert saved.files == ['Q']
                        tensors['Q'] = tensor(saved['Q'])
                    else:
                        tensors['W'] = tensor(saved[cid + '_W'])
                        tensors['b'] = tensor(saved[cid + '_b'])
            index['heads'].append({'key': key, 'candidate_id': cid,
                'penalty_dyadic': witness['penalty_dyadic'], 'selected_payloads': tensors,
                'v1_selected': v1_selected[key, 'ce'], 'v1_candidate': old,
                'v2_selected': v2_selected[key], 'v2_candidate': current,
                'fit_features': witness['features'], 'fit_labels': witness['labels'],
                'fit_ids': input_rows[key]['fit_ids'], 'original_encoder_head': input_rows[key]['original_head']})
    assert len(index['entries']) == 24 and len(index['heads']) == 12
    ROOT.mkdir(mode=0o700, exist_ok=False)
    archive_pin = put(ROOT / 'FROZEN_HEADS_AND_Q.zip', zipped.getvalue())
    index['archive'] = archive_pin
    manifest_pin = put(ROOT / 'FROZEN_BINARY_INDEX.json', (json.dumps(index, sort_keys=True, indent=2) + '\n').encode())
    print(json.dumps({'archive': archive_pin, 'index': manifest_pin, 'head_count': 12, 'archived_files': 24,
                      'feature_arrays_read': 0, 'validation_or_test_arrays_read': 0, 'training_calls': 0}))


if __name__ == '__main__':
    run()
