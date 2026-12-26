"""Prepare an isolated source installation, without importing or running Hepta.

The original Git tree is immutable. A fresh destination contains the exact
qualified-310 source subset, this frozen overlay, and a source-only receipt.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path


HERE = Path(__file__).resolve().parent
ORIGINAL = Path('/workspace/scratch/3b67c274e91c/hepta_compiler_original_4c1b7b8')
RECOVERY_SHA = '3515786e53bdba0082bc9a0f95d448f049145f2a8a85d79bd091205a0da8ade7'
OMISSION = 'hepta/hia_episode_root_coin.py'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pinned(path, row):
    raw = path.read_bytes()
    if len(raw) != row['bytes'] or sha(raw) != row['sha256']:
        raise ValueError('source pin mismatch: ' + str(path))
    return raw


def create_file(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with path.open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    path.chmod(0o600)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--destination', required=True)
    args = parser.parse_args()
    supplied = Path(args.destination)
    if not supplied.is_absolute() or supplied.exists() or supplied.is_symlink():
        raise ValueError('destination must be a fresh absolute path')
    parent = supplied.parent.resolve(strict=True)
    if parent != supplied.parent or parent.stat().st_uid != os.geteuid():
        raise ValueError('destination parent must be canonical and owned')
    destination = parent / supplied.name
    freeze_raw = (HERE / 'FREEZE.json').read_bytes()
    freeze = json.loads(freeze_raw)
    if freeze['status'] != 'frozen_source_preparation_no_execution':
        raise ValueError('unexpected source freeze status')
    for name, row in freeze['files'].items():
        if Path(name).is_absolute() or '..' in Path(name).parts:
            raise ValueError('unsafe frozen relative path')
        pinned(HERE / name, row)
    recovery_raw = (ORIGINAL / 'RECOVERY_RESULT.json').read_bytes()
    if sha(recovery_raw) != RECOVERY_SHA:
        raise ValueError('original recovery receipt differs')
    recovery = json.loads(recovery_raw)
    if (recovery['commit'] != '4c1b7b8775acbbf4d68b36a42a313bb3a362e7a3'
            or recovery['problems'] != [] or recovery['files'] != 514
            or recovery['single_file_omissions_matching_old'] != [OMISSION]
            or recovery['old_package_sha256'] !=
                'b704385a7c3808646848a6006db5e82633e319ff12dba7618204a0e1eb236d54'):
        raise ValueError('qualified source-subset binding differs')
    original = recovery['observed']
    for name, row in original.items():
        if Path(name).is_absolute() or '..' in Path(name).parts:
            raise ValueError('unsafe recovered path')
        pinned(ORIGINAL / name, row)
    expected = {name: dict(row) for name, row in original.items() if name != OMISSION}
    overlays = {name[len('overlay/'):]: row for name, row in freeze['files'].items()
                if name.startswith('overlay/')}
    if set(overlays) != {
            'hepta/hia_agent_service.py', 'hepta/hia_agent_runner.py',
            'hepta/hia_agent_buffers.py', 'hepta/hia_program_runtime.py',
            'hepta/hia_opcodes.py', 'hepta/hia_core_step_budget.py',
            'docs/HIA_AGENT_NATIVE_TOOL_CATALOG.json', 'docs/HIA_MCP_SCHEMA_PROJECTION.json'}:
        raise ValueError('overlay inventory differs')
    destination.mkdir(mode=0o700)
    # After this point a preparation failure intentionally leaves its prefix.
    # The next attempt must inspect it, not overwrite or delete its evidence.
    create_file(destination / 'STAGE_INTENT.json', (json.dumps({
        'schema': 'hepta.wsp.core-budget-stage-intent.v1',
        'freeze_sha256': sha(freeze_raw), 'recovery_sha256': RECOVERY_SHA,
        'original_omitted_from_copy_only': OMISSION,
        'no_original_files_modified': True, 'hepta_execution_authorized': False,
    }, sort_keys=True, indent=2) + '\n').encode())
    for name in sorted(expected):
        row = overlays.get(name, original[name])
        source = (HERE / 'overlay' / name) if name in overlays else (ORIGINAL / name)
        raw = pinned(source, row)
        create_file(destination / name, raw)
        expected[name] = {'bytes': len(raw), 'sha256': sha(raw)}
    for name in sorted(set(overlays) - set(expected)):
        raw = pinned(HERE / 'overlay' / name, overlays[name])
        create_file(destination / name, raw)
        expected[name] = {'bytes': len(raw), 'sha256': sha(raw)}
    for name, row in expected.items():
        pinned(destination / name, row)
    for name, row in original.items():
        pinned(ORIGINAL / name, row)
    for name, row in freeze['files'].items():
        pinned(HERE / name, row)
    py_names = [n for n in expected if n.startswith('hepta/') and n.endswith('.py')]
    if len(py_names) != 311:
        raise ValueError('new research package Python inventory differs')
    result = {'schema': 'hepta.wsp.core-budget-stage-result.v1',
        'status': 'source_staged_not_executed', 'destination': str(destination),
        'freeze_sha256': sha(freeze_raw), 'original_recovery_sha256': RECOVERY_SHA,
        'original_qualified_py_count': 310, 'research_py_count': 311,
        'files': expected, 'all_originals_and_overlay_after_match': True,
        'hepta_imports': 0, 'tests': 0, 'core': 0, 'native': 0, 'model': 0}
    raw = (json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()
    create_file(destination / 'STAGE_RESULT.json', raw)
    print(json.dumps({'status': result['status'], 'bytes': len(raw), 'sha256': sha(raw)}))


if __name__ == '__main__':
    main()
