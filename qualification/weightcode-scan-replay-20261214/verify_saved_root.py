"""Read saved artifacts only: no model forward, optimization, or program replay."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import zipfile

import numpy as np


def sha(b):
    return hashlib.sha256(b).hexdigest()


def canonical(arrays):
    h = hashlib.sha256()
    for name in sorted(arrays):
        a = arrays[name]
        for part in (name.encode(), a.dtype.str.encode(),
                     ','.join(str(n) for n in a.shape).encode()):
            h.update(part)
            h.update(b'\0')
        h.update(a.tobytes(order='C'))
    return h.hexdigest()


def read_npz(raw):
    with np.load(io.BytesIO(raw), allow_pickle=False) as f:
        return {k: f[k] for k in f.files}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--parent', type=Path, required=True)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parent)
    args = parser.parse_args()
    root = args.root
    delivery = json.loads((root / 'DELIVERY_MANIFEST.json').read_text())
    for f in delivery['files']:
        b = (root / f['path']).read_bytes()
        assert len(b) == f['bytes'] and sha(b) == f['sha256'], f['path']
    evidence = root / 'evidence/local-v1'
    raw = (evidence / 'science_artifacts.zip').read_bytes()
    assert sha(raw) == '9635e5977cf97196c5f509c500f67afc90102d1c45f96bcb56e4716238356574'
    git_sha = hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()
    assert git_sha == 'dd22f3fd393f456abc768ac2f4709811019a174d'
    z = zipfile.ZipFile(io.BytesIO(raw))
    manifest = json.loads((evidence / 'artifact_manifest.json').read_text())
    members = {f['path']: f for f in manifest['files'] if f['path'] != 'science_artifacts.zip'}
    assert set(members) == set(z.namelist())
    for name, f in members.items():
        b = z.read(name)
        assert len(b) == f['bytes'] and sha(b) == f['sha256'], name
    result = json.loads(z.read('reproduction_result.json'))
    parent = read_npz(args.parent.read_bytes())
    assert canonical(parent) == result['actual']['base_canonical_sha256']
    preds = read_npz(z.read('science/paired_predictions.npz'))
    counts, identities = {}, {}
    for label, model_file, prediction_file in [
        ('full', 'child_model.npz', None),
        ('embedding_only', 'embedding_only_model.npz', 'embedding_only_predictions.npz'),
        ('output_only', 'output_only_model.npz', 'output_only_predictions.npz'),
    ]:
        model = read_npz(z.read('science/' + model_file))
        assert set(model) == set(parent)
        assert all(model[k].shape == parent[k].shape and model[k].dtype == parent[k].dtype for k in parent)
        differences = {k: int(np.count_nonzero(model[k] != parent[k])) for k in parent}
        n_changed = sum(differences.values())
        expected = result['actual'] if label == 'full' else result['ablations'][label]
        expected_hash = expected['child_canonical_sha256'] if label == 'full' else expected['canonical_sha256']
        assert canonical(model) == expected_hash
        assert n_changed == expected['changed_scalar_count']
        identities[label] = {'canonical_sha256': expected_hash, 'changed_scalars': n_changed,
                             'changed_by_tensor': {k: v for k, v in differences.items() if v}}
        a = preds if prediction_file is None else read_npz(z.read('science/' + prediction_file))
        counts[label] = {}
        for split in ['new', 'old']:
            y = preds[split + '__y']
            base = ((preds[split + '__base_prediction'] == y) | (y < 0)).all(axis=1)
            k = split + ('__child_prediction' if label == 'full' else '__prediction')
            child = ((a[k] == y) | (y < 0)).all(axis=1)
            assert np.array_equal(base, preds[split + '__base_correct'])
            assert np.array_equal(child, a[split + ('__child_correct' if label == 'full' else '__correct')])
            c = {'n': len(y), 'base_correct': int(base.sum()), 'child_correct': int(child.sum()),
                 'fixed': int((~base & child).sum()), 'broken': int((base & ~child).sum())}
            assert c == expected['counts'][split]
            counts[label][split] = c
    report = {'schema': 'weightcode-saved-artifact-root-verification-v1',
              'zip_sha256': sha(raw), 'zip_git_blob_sha': git_sha,
              'zip_member_count': len(members), 'delivery_files_checked': len(delivery['files']),
              'all_file_hashes_match': True, 'all_saved_predictions_recounted': True,
              'numpy_for_saved_bytes_and_integer_counts_only': np.__version__,
              'model_forward_calls': 0, 'program_replay_calls': 0,
              'parent_canonical_sha256': canonical(parent), 'identities': identities, 'counts': counts,
              'scope': 'Checks recorded bytes and outcomes; not a second model execution or independent implementation of attention.'}
    (evidence / 'root_verification.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
