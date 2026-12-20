"""Read-only original fixed profile and checkpoint provenance comparison."""

import hashlib
import json
from pathlib import Path

BASE = Path('/workspace/scratch/1d6dbe589671')
ORIGINAL = BASE / 'calibrated_results_v1'
TREE = BASE / 'calibrated_frozen'
CURRENT = BASE / 'continuation_20261220/calibrated_owner/import-v1'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text())


def main():
    index = read(CURRENT / 'INDEX.json')
    spec = read(CURRENT / 'PROTOCOL.json')['import']
    candidate = read(ORIGINAL / 'CANDIDATE_SEAL.json')
    calibration = read(ORIGINAL / 'CALIBRATION_SEAL.json')
    assert sha(ORIGINAL / 'CANDIDATE_SEAL.json') == spec['candidate_seal_sha256']
    assert sha(ORIGINAL / 'CALIBRATION_SEAL.json') == spec['calibration_seal_sha256']
    assert candidate['source'] == calibration['source']
    for name, expected in candidate['source'].items():
        path = TREE / name if name.startswith('scripts/') else TREE / 'research/seven_cell_audit_20261219' / name
        assert path.resolve().is_relative_to(TREE.resolve()) and sha(path) == expected
    key = spec['seed'], spec['rho_index']
    raw = next(r for r in candidate['cases'] if (r['seed'], r['rho']) == key)['raw']
    cal = next(r for r in calibration['cases'] if (r['seed'], r['rho']) == key)
    model = next(r for r in raw['models'] if r['name'] == spec['arm'] + '-selected')
    assert index['source']['model'] == dict(model, name='source')
    assert index['composition']['source_identities'] == cal['model_identities'][spec['arm']]
    assert index['profiles']['candidate']['alpha'] == cal['parameters'][spec['arm']]['alpha']
    checkpoint_rows = []
    for kind in ('mem', 'pred'):
        old = ORIGINAL / 'raw' / f'{key[0]}-{key[1]}' / 'models' / f'{model["name"]}-{kind}.npz'
        new = CURRENT / 'models' / f'source-{kind}.npz'
        assert sha(old) == sha(new)
        checkpoint_rows.append(dict(kind=kind, sha256=sha(new), bytes=new.stat().st_size))
    result = dict(status='PASS', case=list(key), arm=spec['arm'], original_source_files=len(candidate['source']),
                  candidate_alpha=index['profiles']['candidate']['alpha'], checkpoint_bytes_exact=checkpoint_rows,
                  old_confirmation_opened=False, new_labels_generated=False, model_forward_executed=False,
                  checker_sha256=sha(Path(__file__)))
    target = Path(__file__).with_name('original-profile-review-v1.json')
    with target.open('x') as stream:
        json.dump(result, stream, sort_keys=True, indent=2)
    print(json.dumps(result, sort_keys=True))


if __name__ == '__main__':
    main()
