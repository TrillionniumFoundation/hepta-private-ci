"""Create a source/evidence delivery without claiming a Rust validation pass."""
from pathlib import Path
import gzip
import hashlib
import io
import json
import tarfile

ROOT = Path('/tmp/hepta-objective-recovery-222d-architecture')
DEST = Path('/workspace/scratch/222d543d0b06/objective-candidate-delivery')
BASE = '9f1ae4287ce04762858634d5551618aa94c6cfb4'
PATCH = '3bbfb27ed2617242f9e89b468f1a9a12e11c1aeaa1c533067aa2117dd9e0781c'


def identity(data):
    return {
        'bytes': len(data),
        'sha256': hashlib.sha256(data).hexdigest(),
        'git_blob_sha': hashlib.sha1(
            b'blob ' + str(len(data)).encode() + b'\0' + data
        ).hexdigest(),
    }


def write_new(path, data):
    with path.open('xb') as stream:
        stream.write(data)


def json_bytes(value):
    return (json.dumps(value, indent=2, sort_keys=True) + '\n').encode()


def archive_new(path, members):
    with path.open('xb') as output:
        with gzip.GzipFile(filename='', mode='wb', fileobj=output, mtime=0) as zipped:
            with tarfile.open(mode='w', fileobj=zipped, format=tarfile.PAX_FORMAT) as tar:
                for name, data in sorted(members.items()):
                    item = tarfile.TarInfo(name)
                    item.size = len(data)
                    item.mode = 0o644
                    item.mtime = 0
                    item.uid = item.gid = 0
                    item.uname = item.gname = ''
                    tar.addfile(item, io.BytesIO(data))


def main():
    DEST.mkdir()
    names = [
        'README.md', 'GITHUB_GATE_GUIDANCE.md',
        'patch-runtimefix-3bbfb27ed261.patch', 'expired-admission-fixture-v1.patch',
        'RUNTIMEFIX_SOURCE_IDENTITY.json', 'C8_SOURCE_RECOVERY_IDENTITY.json',
        'PINNED_BASELINE_BLOBS.json', 'RECOVERY_PREPARED.json',
        'SOURCE_TEST_BINDING.json', 'THIRD_GATE_OBSERVATIONS.json',
        'C8_OBSERVED_FAILURE_CAPTURE.json', 'RETAINED_H_TOOL_RESPONSES.json',
        'H_OFFLINE_LIFECYCLE.json', 'remote_validate_v1.py',
        'remote_validate_runtime_resume_v1.py', 'prepare_runtimefix_v2.py',
        'recover_exact_source_v1.py', 'assemble_delivery_v1.py',
        'bd3-original-failure.tar.gz', 'recovered-bd3bdb55d504.patch',
        'recovered-c8f88207ae0a.patch',
    ]
    for name in names:
        original = ROOT / name
        assert not original.is_symlink() and original.is_file(), name
        write_new(DEST / name, original.read_bytes())
    assert identity((DEST / names[2]).read_bytes())['sha256'] == PATCH
    candidate = json.loads((DEST / 'RUNTIMEFIX_SOURCE_IDENTITY.json').read_text())
    assert candidate['base_commit'] == BASE and candidate['patch_sha256'] == PATCH
    members = {}
    for name, expected in candidate['files'].items():
        source = ROOT / 'minimal-source' / name
        assert not source.is_symlink() and source.is_file(), name
        data = source.read_bytes()
        assert identity(data) == expected, name
        members[name] = data
    assert len(members) == 17
    source_archive = DEST / 'candidate-source-3bbfb27ed261.tar.gz'
    archive_new(source_archive, members)
    files = {p.name: identity(p.read_bytes()) for p in sorted(DEST.iterdir())}
    manifest = {
        'schema': 'hepta-objective-candidate-delivery-v1',
        'base_commit': BASE, 'candidate_patch_sha256': PATCH,
        'status': 'reviewable_candidate_not_Rust_revalidated_not_production_activated',
        'files': files,
        'manifest_excludes_itself_to_avoid_self_reference': True,
        'candidate_source_archive': source_archive.name,
        'candidate_source_files': candidate['files'],
        'source_archive_is_complete_for_17_changed_files_only': True,
        'original_dependency_manifests_and_full_workspace_required': True,
        'third_gate_raw_archives_and_JUnit_available_locally': False,
        'third_gate_remote_artifact_identities_file': 'THIRD_GATE_OBSERVATIONS.json',
        'prior_local_paths_in_preserved_receipts': str(ROOT),
        'delivery_paths_relocate_unchanged_bytes_only': True,
        'new_fixture_Rust_gate_runs': 0,
        'new_wrapper_Rust_gate_runs': 0,
        'source_review_is_not_a_test_pass': True,
    }
    manifest_path = DEST / 'MANIFEST.json'
    write_new(manifest_path, json_bytes(manifest))
    bundle = DEST.parent / 'objective-candidate-delivery.tar.gz'
    archive_new(bundle, {
        'objective-candidate-delivery/' + p.name: p.read_bytes()
        for p in sorted(DEST.iterdir())
    })
    receipt = {
        'schema': 'hepta-objective-candidate-delivery-receipt-v1',
        'directory': str(DEST), 'candidate_patch_sha256': PATCH,
        'status': manifest['status'], 'files_in_directory': len(files) + 1,
        'manifest': {'path': str(manifest_path), **identity(manifest_path.read_bytes())},
        'source_archive': {'path': str(source_archive), **identity(source_archive.read_bytes())},
        'complete_delivery_bundle': {'path': str(bundle), **identity(bundle.read_bytes())},
        'new_Rust_test_executions': 0,
    }
    receipt_path = DEST.parent / 'objective-candidate-delivery.receipt.json'
    write_new(receipt_path, json_bytes(receipt))
    print(json.dumps(receipt, sort_keys=True))


if __name__ == '__main__':
    main()
