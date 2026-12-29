"""Serialize reviewed source and four exact normal byte streams for installation."""
from pathlib import Path
import ast
import base64
import hashlib
import json
import os
import zlib

BASE = Path('/workspace/scratch/29c21622cfa1')
SRC = BASE / 'ndu_four_modal_actuator_v2r2_recovery'
OUT = Path(__file__).resolve().parent
OLD = BASE / 'repo_audit_modal4_B_failure_readonly_v1/private'
REMOTE = '/home/qian-qi/work/ndu-four-modal-generation-training-29c21622-20261226-v2r2'


def identity(data):
    return {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}


def serialize(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()


def save(name, data):
    path = OUT / name
    with path.open('xb') as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    assert path.read_bytes() == data
    return {'path': str(path), **identity(data)}


def main():
    delivery = json.loads((SRC / 'DELIVERY_MANIFEST.json').read_bytes())['files']
    files = {}
    for name, expected in sorted(delivery.items()):
        raw = (SRC / name).read_bytes()
        assert identity(raw) == expected
        files[name] = {**expected, 'data_base64': base64.b64encode(raw).decode('ascii')}
    for name in ('HANDOFF.json', 'DELIVERY_MANIFEST.json'):
        raw = (SRC / name).read_bytes()
        files[name] = {**identity(raw), 'data_base64': base64.b64encode(raw).decode('ascii')}
    contract = json.loads((SRC / 'source/bindings/RECOVERY_CONTRACT.json').read_bytes())
    names = {'request': 'NORMAL_REQUEST.actual.json', 'start': 'START.original.tool.json',
             'status': 'STATUS.latest.tool.json', 'logs': 'LOGS.latest.tool.json'}
    for key, old_name in names.items():
        raw = (OLD / old_name).read_bytes()
        expected = contract['failed_B_normal'][key]
        assert identity(raw) == {k: expected[k] for k in ('bytes', 'sha256')}
        name = str(Path(expected['path']).relative_to(REMOTE))
        files[name] = {**identity(raw), 'data_base64': base64.b64encode(raw).decode('ascii')}
    assert len(files) == 107
    source_sha = identity((SRC / 'source/SOURCE_MANIFEST.json').read_bytes())['sha256']
    exec_sha = identity((SRC / 'execution/EXECUTOR_MANIFEST.json').read_bytes())['sha256']
    preparation = (OUT / 'PREPARE_SOURCE_ONLY.py').read_bytes()
    ast.parse(preparation.decode(), filename='PREPARE_SOURCE_ONLY.py')
    compile(ast.parse(preparation.decode()), 'PREPARE_SOURCE_ONLY.py', 'exec', dont_inherit=True)
    plan = {'schema': 'modal4.B-recovery.source-only-normal-plan.v2r2', 'host': 'rog',
        'remote_root': REMOTE, 'preparation_output': REMOTE + '/source_preparation_v1',
        'source_manifest_sha256': source_sha, 'executor_manifest_sha256': exec_sha,
        'source_members': 80, 'executor_members': 6, 'Python_AST_compile_only': 68,
        'installed_originals': 107, 'failed_normal_originals_copied_as_bytes': 4,
        'no_parse_or_reserialize_inner_normal_text': True,
        'work_seconds': 120, 'normal_seconds': 180, 'cpu_soft_hard_seconds': [120, 150],
        'memory_bytes': 512 << 20, 'cpu_quota_percent': 100, 'nice': 15,
        'original_and_archive_bytes_cap': 8 << 20, 'file_size_cap': 32 << 20,
        'archive_members_cap': 256, 'science_START': 0, 'candidate_imports': 0,
        'ELF_execution': 0, 'rustc': 0, 'new_target_source_reads': 0,
        'old_source_output_mutations': 0, 'Git_writes': 0,
        'actual_science_authorization': False,
        'authority': 'Parent root explicitly authorized source-only create-only preparation and four failed normal originals'}
    install_manifest = {name: {k: item[k] for k in ('bytes', 'sha256')} for name, item in files.items()}
    package = {'schema': 'modal4.B-recovery.source-installation.v2r2', 'remote_root': REMOTE,
        'source_manifest_sha256': source_sha, 'executor_manifest_sha256': exec_sha,
        'files': files, 'plan': plan, 'preparation_source': preparation.decode()}
    body = serialize(package)
    compressed = zlib.compress(body, 9)
    envelope = serialize({'schema': 'modal4.source-transport.zlib.v1', 'original_identity': identity(body),
        'compressed_identity': identity(compressed), 'compressed_base64': base64.b64encode(compressed).decode('ascii')})
    assert len(envelope) <= 1 << 20
    request = {'host': 'rog', 'executable': '/usr/bin/python3.14',
        'args': ['-I', '-B', '-c', preparation.decode()], 'cwd': '/home/qian-qi/work',
        'env': {'PYTHONDONTWRITEBYTECODE': '1', 'OPENBLAS_NUM_THREADS': '1',
                'OMP_NUM_THREADS': '1', 'MKL_NUM_THREADS': '1', 'NUMEXPR_NUM_THREADS': '1'},
        'stdin': envelope.decode(), 'idempotency_key': 'ndu-modal4-b-recovery-sourceprep-first-29c21622-20261226-v2r2',
        'timeout_seconds': 180, 'cpu_quota_percent': 100, 'memory_max_bytes': 512 << 20, 'nice': 15}
    result = {'schema': 'modal4.source-preparation-local-freeze.v2r2',
        'preparation_source': {'path': str(OUT / 'PREPARE_SOURCE_ONLY.py'), **identity(preparation)},
        'plan': save('PLAN.json', serialize(plan)),
        'installation_manifest': save('INSTALL_MANIFEST.json', serialize(install_manifest)),
        'transport': save('INPUT.transport.original.json', envelope),
        'normal_request': save('OPERATOR_REQUEST.original.json', serialize(request)),
        'package_original_identity': identity(body), 'package_compressed_identity': identity(compressed),
        'all_107_originals_verified_before_transport': True, 'no_candidate_imports': True,
        'no_remote_launch_yet': True}
    print(json.dumps(save('PREPARATION_FREEZE.json', serialize(result)), sort_keys=True))


if __name__ == '__main__':
    main()
