"""Publish an explicit scalar/source allowlist and preserve the private closure."""
from pathlib import Path
import hashlib
import json
import os
import zipfile

ROOT = Path(__file__).resolve().parent
OLD = ROOT.parent / 'schur_box_pair_bound_v1'
BASE = ROOT.parents[1]


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def put(name, raw):
    with (ROOT / name).open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def data(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()


def main():
    assert json.loads((ROOT / 'COLLECTION_AUDIT.json').read_bytes())['passed'] is True
    assert not (OLD / 'RUN_INTENT.json').exists() and not (OLD / 'run').exists()
    reviews = {
        'ROOT_SOURCE_REVIEW.json': BASE / 'root/source_reviews_1548/SCHUR_BOX_PAIR_V2_ROOT_REVIEW.json',
        'INDEPENDENT_SOURCE_REVIEW.json': BASE / 'runtime/schur_box_pair_review_v2/REVIEW.json'}
    for name, path in reviews.items():
        put(name, path.read_bytes())
    assert pin((ROOT / 'INDEPENDENT_SOURCE_REVIEW.json').read_bytes())['sha256'] == 'a548ce24cbba658e4c913400438b2bd9df632fc1314a7daaf217b06d7a77b8b5'
    fixed = list(json.loads((ROOT / 'SOURCE_FREEZE.json').read_bytes())['files'])
    names = [n for n in fixed if n != 'INPUT.private.zip'] + [
        'SOURCE_FREEZE.json', 'BUILD_RECEIPT.json', 'ROOT_SOURCE_REVIEW.json', 'INDEPENDENT_SOURCE_REVIEW.json',
        'PRE_DISPATCH_REFUSAL.json', 'RUN_INTENT.json', 'PROCESS_STARTED.json', 'EXECUTION_RECEIPT.json',
        'stdout.log', 'stderr.log', 'run/RESULT.json', 'run/SUMMARY.json', 'run/QUALIFICATION.json',
        'collect.py', 'archive.py', 'RESULTS.zh.md', 'AGGREGATE.json', 'COLLECTION_AUDIT.json', 'EVENT_MANIFEST.json']
    names += ['run/arms/' + p.name for p in sorted((ROOT / 'run/arms').glob('*.json'))]
    assert len(names) == len(set(names))
    destination = 'research/wsp_weight_space_20261225_7b12/neuron/schur_box_pair_bound_v2/'
    files = [{'source': str(ROOT / n), 'file': n, 'destination': destination + n,
              **pin((ROOT / n).read_bytes())} for n in names]
    old_names = list(json.loads((OLD / 'SOURCE_FREEZE.json').read_bytes())['files'])
    old_names = [n for n in old_names if n != 'INPUT.private.zip'] + ['SOURCE_FREEZE.json', 'BUILD_RECEIPT.json']
    for name in old_names:
        files.append({'source': str(OLD / name), 'file': 'v1_unexecuted/' + name,
                      'destination': destination + 'v1_unexecuted/' + name,
                      **pin((OLD / name).read_bytes())})
    manifest = {'schema': 'hepta-publication-allowlist-v2', 'files': files,
                'file_count': len(files), 'total_bytes': sum(x['bytes'] for x in files),
                'previous_label_error_preserved_as_unexecuted_history': True,
                'actual_bounded_audit_attempts': 1, 'pre_dispatch_scratch_refusals': 1,
                'private_weights_and_input_archives_excluded': True,
                'all_210_exact_pair_records_included': True,
                'new_Actor_DP_gradient_world_calls': [0] * 4,
                'real_state_preservation_or_NDU_gain_claim': False}
    put('PUBLICATION_MANIFEST.json', data(manifest))
    contents = {}
    for label, directory in [('v1_unexecuted', OLD), ('v2', ROOT)]:
        for path in sorted(directory.rglob('*')):
            if path.is_file() and '__pycache__' not in path.parts:
                contents[label + '/' + path.relative_to(directory).as_posix()] = path.read_bytes()
    metadata = {name: pin(raw) for name, raw in contents.items()}
    archive_name = 'Hepta_Schur_Box_Pair_Bound_Complete_v2_20261225_7b12.private.zip'
    with (ROOT / archive_name).open('xb') as stream:
        with zipfile.ZipFile(stream, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
            for name, raw in contents.items():
                archive.writestr(name, raw)
            archive.writestr('COMPLETE_CONTENTS.json', data(metadata))
        stream.flush()
        os.fsync(stream.fileno())
    with zipfile.ZipFile(ROOT / archive_name) as archive:
        assert len(archive.namelist()) == len(contents) + 1
        for name, raw in contents.items():
            assert archive.read(name) == raw
    receipt = {'schema': 'hepta-Schur-box-pair-complete-archive-v2',
               'file': archive_name, **pin((ROOT / archive_name).read_bytes()),
               'internal_original_files': len(contents), 'all_roundtrip_bytes_match': True,
               'publication_manifest': pin((ROOT / 'PUBLICATION_MANIFEST.json').read_bytes()),
               'public_file_count': len(files), 'public_total_bytes': manifest['total_bytes'],
               'new_model_DP_gradient_or_audit_runs': 0}
    put('COMPLETE_ARCHIVE_RECEIPT.json', data(receipt))
    fd = os.open(ROOT, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    print(json.dumps(receipt, sort_keys=True))


if __name__ == '__main__':
    main()
