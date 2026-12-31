"""Validate and extract public evidence without importing a model or rerunning it."""
import hashlib
import json
from pathlib import Path, PurePosixPath
import stat
import zipfile


def sha(data):
    return hashlib.sha256(data).hexdigest()


def identity(path):
    data = path.read_bytes()
    return {'bytes': len(data), 'sha256': sha(data)}


def main():
    stage = Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/execution/video_state_actual_rog_v1')
    frozen = json.loads((stage / 'SOURCE_FREEZE.json').read_bytes())
    receipt = json.loads((stage / 'bundle_receipt.json').read_bytes())
    outer = json.loads((stage / 'ROG_RUN_RECEIPT.json').read_bytes())
    assert identity(stage / 'source.py') == frozen['source_py']
    assert receipt['source_identities'] == frozen['source_identities']
    assert receipt['private_subset_identity'] == frozen['private_subset_identity']
    assert receipt['bundle_sha256'] == frozen['source_py']['sha256']
    assert outer['source_py_sha256'] == frozen['source_py']['sha256']
    assert outer['resource_limits']['address_space_soft_hard_bytes'] == [2147483648, 2147483648]
    artifacts = receipt['artifacts']
    for name, record in artifacts.items():
        assert Path(name).name == name and not (stage / name).is_symlink()
        assert identity(stage / name) == {k: record[k] for k in ('bytes', 'sha256')}
        assert record['bytes'] <= 4 * 1024 * 1024
        assert record['is_private'] == (name != 'video_state_public_results.zip')
    assert sum(record['bytes'] for record in artifacts.values()) <= 96 * 1024 * 1024
    for name, record in receipt['private_packaging'].items():
        assert Path(name).name == name and record['original_retained_private'] is True
        original = identity(stage / name)
        assert original == {'bytes': record['original_bytes'], 'sha256': record['original_sha256']}
        joined = hashlib.sha256(); total = 0
        for part in record['ordered_private_parts']:
            assert artifacts[part]['is_private'] is True and artifacts[part]['bytes'] <= 2 * 1024 * 1024
            data = (stage / part).read_bytes(); total += len(data); joined.update(data)
        assert total == original['bytes'] and joined.hexdigest() == original['sha256']
    sources = {'source/' + name: record for name, record in frozen['source_identities'].items()}
    allowed = set(sources) | {'RUN_RECEIPT.json'}
    allowed.update('logs/' + phase + '.' + stream + '.log'
        for phase in ('train', 'qualify_hcsn_state', 'qualify_mlp') for stream in ('stdout', 'stderr'))
    allowed.update('results/' + name for name in ('AGGREGATE.json', 'AGGREGATE.partial.json',
        'hcsn_state.config.json', 'mlp.config.json', 'hcsn_state.qualification.json', 'mlp.qualification.json'))
    public = {}
    with zipfile.ZipFile(stage / 'video_state_public_results.zip') as archive:
        assert archive.testzip() is None
        infos = archive.infolist()
        assert len({info.filename for info in infos}) == len(infos)
        assert sum(info.file_size for info in infos) <= 16 * 1024 * 1024
        for info in infos:
            path = PurePosixPath(info.filename)
            assert not path.is_absolute() and '..' not in path.parts and not info.is_dir()
            assert stat.S_IFMT(info.external_attr >> 16) != stat.S_IFLNK
            assert info.filename in allowed and info.file_size <= 4 * 1024 * 1024
            data = archive.read(info); data.decode('utf-8'); public[info.filename] = data
    assert set(sources) <= set(public)
    for name, record in sources.items():
        assert len(public[name]) == record['bytes'] and sha(public[name]) == record['sha256']
    initial = json.loads(public['RUN_RECEIPT.json'])
    assert initial == {key: value for key, value in receipt.items() if key not in ('artifacts', 'private_packaging')}
    private_names = {
        'video_private_data.zip': {'data/video_subset.zip'},
        'video_private_weights_refs.zip': {'results/' + kind + suffix
            for kind in ('hcsn_state', 'mlp') for suffix in ('.pt', '.reload_reference.pt')},
        'video_private_predictions.zip': {'results/' + kind + '.test_outputs.pt' for kind in ('hcsn_state', 'mlp')}}
    private_checks = {}
    for name, permitted in private_names.items():
        with zipfile.ZipFile(stage / name) as archive:
            assert archive.testzip() is None
            members = archive.namelist()
            assert len(members) == len(set(members)) and set(members) <= permitted
            if receipt['execution_passed']: assert set(members) == permitted
            if name == 'video_private_data.zip':
                data = archive.read('data/video_subset.zip')
                assert len(data) == frozen['private_subset_identity']['bytes']
                assert sha(data) == frozen['private_subset_identity']['sha256']
            private_checks[name] = {'identity': identity(stage / name), 'crc_passed': True,
                'allowed_member_paths_checked': True, 'members': members, 'private': True}
    if receipt['execution_passed']:
        assert outer['exit_code'] == 0
        assert all(receipt['phase_results'][phase]['exit_code'] == 0 for phase in ('train', 'qualify_hcsn_state', 'qualify_mlp'))
        aggregate = json.loads(public['results/AGGREGATE.json'])
        assert aggregate['completed'] is True
        assert [row['kind'] for row in aggregate['runs']] == ['hcsn_state', 'mlp']
        assert len({row['training_batch_index_sha256'] for row in aggregate['runs']}) == 1
        for row in aggregate['runs']:
            kind = row['kind']; q = json.loads(public['results/' + kind + '.qualification.json'])
            assert q['passed'] is True and q['kind'] == kind
            assert q['subset_sha256'] == frozen['private_subset_identity']['sha256']
            assert q['configuration_sha256'] == sha(public['results/' + kind + '.config.json']) == row['config']['sha256']
            assert q['checkpoint_sha256'] == row['checkpoint']['sha256']
            assert q['reference_sha256'] == row['reload_reference']['sha256']
    destination = stage / 'public_review'
    assert not destination.exists(), 'new extraction directory required'
    destination.mkdir(); members = {}
    for name, data in public.items():
        path = destination / name; path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(data)
        assert sha(path.read_bytes()) == sha(data)
        members[name] = {'bytes': len(data), 'sha256': sha(data)}
    report = {'schema': 'hepta.video-artifact-review.v1', 'passed': True,
        'original_execution_passed': receipt['execution_passed'], 'original_outer_exit_code': outer['exit_code'],
        'scientific_elapsed_seconds': receipt['scientific_elapsed_seconds'],
        'source_count': len(sources), 'all_frozen_source_bytes_exact': True,
        'public_archive_identity': identity(stage / 'video_state_public_results.zip'),
        'bundle_receipt_identity': identity(stage / 'bundle_receipt.json'),
        'outer_receipt_identity': identity(stage / 'ROG_RUN_RECEIPT.json'),
        'source_freeze_identity': identity(stage / 'SOURCE_FREEZE.json'),
        'artifacts': artifacts, 'public_members': members, 'private_archive_checks': private_checks,
        'model_imported': False, 'scientific_reruns': 0, 'private_contents_exported': False,
        'review_source_sha256': sha(Path(__file__).read_bytes())}
    target = stage / 'ARTIFACT_REVIEW.json'; assert not target.exists()
    target.write_text(json.dumps(report, sort_keys=True, indent=2, allow_nan=False) + '\n')
    print(json.dumps({'review_path': str(target), 'review_identity': identity(target),
        'public_review_path': str(destination), 'public_members': len(members), 'source_count': len(sources),
        'execution_passed': receipt['execution_passed'], 'scientific_elapsed_seconds': receipt['scientific_elapsed_seconds'],
        'private_contents_exported': False}), flush=True)


if __name__ == '__main__':
    main()
