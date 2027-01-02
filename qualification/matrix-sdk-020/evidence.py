#!/usr/bin/env python3
"""Bind Matrix qualification results to their exact staged source and real test."""

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import tomllib
import xml.etree.ElementTree as ET


REGISTRY_SOURCE = 'registry+https://github.com/rust-lang/crates.io-index'
MATRIX_REGISTRY_PACKAGES = {
    'matrix-sdk': '8add8c4b01e59af741ae931d31831f16f1bcadcde120b6b268b06a25de184902',
    'matrix-sdk-base': 'fa5d62245c268260e959f9d3024e635f084c98955d52273772cf2260be317850',
    'matrix-sdk-common': 'd9cd76b65f3ae88de30008fd543a9666624fa360959fba3459539cac8ca140c3',
    'matrix-sdk-crypto': '483296628813b33f61493e73ff80d9b8ea163fc1da04533b66d46664d16ae8de',
    'matrix-sdk-indexeddb': '5b19df4b0be959d8ff0e53868d0e2c8072a68cb1f49cd34d3f82e0ff85389887',
    'matrix-sdk-store-encryption': '4f231d4128b0a3ff66650851d95d3e40ad59732293c910e31d5f0e7f9d48c003',
}
SQLITE_PATCH_PATH = 'third_party/matrix-sdk-sqlite-0.20.1'
SQLITE_PATCH_TREE = '7ffdf66375596726075d09b7ff11c3e0429e1089'


def matrix_family(root, git, index_tree):
    packages = tomllib.loads((root / 'codex-rs/Cargo.lock').read_text())['package']
    family = [item for item in packages if item['name'].startswith('matrix-sdk')]
    expected_names = set(MATRIX_REGISTRY_PACKAGES) | {'matrix-sdk-sqlite'}
    if len(family) != len(expected_names) or {item['name'] for item in family} != expected_names:
        raise RuntimeError('consumer must use the complete reviewed Matrix SDK 0.20.1 family')
    for item in family:
        if item['version'] != '0.20.1':
            raise RuntimeError('consumer Matrix SDK version differs from 0.20.1')
        if item['name'] == 'matrix-sdk-sqlite':
            if 'source' in item or 'checksum' in item:
                raise RuntimeError('Matrix SQLite must use the reviewed local integration')
        elif (item.get('source') != REGISTRY_SOURCE
              or item.get('checksum') != MATRIX_REGISTRY_PACKAGES[item['name']]):
            raise RuntimeError('Matrix SDK registry package identity differs from the reviewed release')

    workspace = root / 'codex-rs/Cargo.toml'
    patch = tomllib.loads(workspace.read_text()).get('patch', {}).get('crates-io', {}).get('matrix-sdk-sqlite')
    if patch != {'path': SQLITE_PATCH_PATH}:
        raise RuntimeError('Matrix SQLite patch path differs from the reviewed local integration')
    vendor = root / 'codex-rs' / SQLITE_PATCH_PATH
    package = tomllib.loads((vendor / 'Cargo.toml').read_text())['package']
    if package.get('name') != 'matrix-sdk-sqlite' or package.get('version') != '0.20.1':
        raise RuntimeError('Matrix SQLite local package identity differs from 0.20.1')
    vendor_tree = git('rev-parse', f'{index_tree}:codex-rs/{SQLITE_PATCH_PATH}')
    if vendor_tree != SQLITE_PATCH_TREE:
        raise RuntimeError('Matrix SQLite local source differs from the reviewed tree')
    return family, {
        'path': f'codex-rs/{SQLITE_PATCH_PATH}',
        'git_tree': vendor_tree,
        'manifest_sha256': sha256(vendor / 'Cargo.toml'),
        'workspace_manifest_sha256': sha256(workspace),
    }


def sha256(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        while block := stream.read(1024 * 1024):
            digest.update(block)
    return digest.hexdigest()


def source(root):
    def git(*args):
        return subprocess.check_output(['git', '-C', str(root), *args], text=True).strip()

    if git('diff', '--name-only') or git('ls-files', '--others', '--exclude-standard'):
        raise RuntimeError('qualification requires a fully staged, unchanged source tree')
    lock = root / 'codex-rs/Cargo.lock'
    head_tree = git('rev-parse', 'HEAD^{tree}')
    index_tree = git('write-tree')
    family, local_sqlite = matrix_family(root, git, index_tree)
    return {'head': git('rev-parse', 'HEAD'), 'head_tree': head_tree, 'index_tree': index_tree,
            'source_is_committed': head_tree == index_tree, 'cargo_lock_sha256': sha256(lock),
            'matrix_packages': [{'name': item['name'], 'version': item['version'],
                                 'source': item.get('source'), 'checksum': item.get('checksum')} for item in family],
            'matrix_sqlite_local_integration': local_sqlite}


def write(path, value):
    with path.open('x') as stream:
        json.dump(value, stream, indent=2)
        stream.write('\n')


def main():
    mode, root_arg, artifacts_arg, *arguments = sys.argv[1:]
    root = Path(root_arg).resolve(strict=True)
    artifacts = Path(artifacts_arg).resolve()
    if mode == 'prepare':
        artifacts.mkdir(mode=0o700, parents=True, exist_ok=False)
        tools = {}
        for name, command in {'rustc': ['rustc', '--version'], 'cargo': ['cargo', '--version'],
                              'just': ['just', '--version'], 'nextest': ['cargo', 'nextest', '--version']}.items():
            tools[name] = subprocess.check_output(command, cwd=root / 'codex-rs', text=True).strip()
        write(artifacts / 'source.json', {'source': source(root), 'started_epoch': time.time(),
                                        'tools': tools, 'cargo_target_dir': os.environ.get('CARGO_TARGET_DIR')})
    elif mode == 'finish':
        expected_test, status_arg = arguments
        status = int(status_arg)
        initial = json.loads((artifacts / 'source.json').read_text())
        result = {'source': initial['source'], 'process_exit_code': status, 'qualified': False}
        try:
            if source(root) != initial['source']:
                raise RuntimeError('source changed while qualification ran')
            target = Path(os.environ.get('CARGO_TARGET_DIR', root / 'codex-rs/target')).resolve()
            choices = [root / 'codex-rs/target/nextest/local/junit.xml', target / 'nextest/local/junit.xml']
            junit = next((path for path in choices if path.is_file() and path.stat().st_mtime >= initial['started_epoch'] - 1), None)
            if junit is None:
                raise RuntimeError('fresh Nextest JUnit evidence missing')
            retained = artifacts / 'nextest.junit.xml'
            shutil.copyfile(junit, retained)
            cases = list(ET.parse(retained).getroot().iter('testcase'))
            result['testcases'] = [dict(case.attrib) for case in cases]
            result['junit_sha256'] = sha256(retained)
            bad = [case for case in cases if any(case.find(tag) is not None for tag in ('failure', 'error', 'skipped'))]
            if status or len(cases) != 1 or cases[0].get('name') != expected_test or bad:
                raise RuntimeError('the exact original test must execute and pass without skips')
            stem = 'crypto_store_upgrade' if expected_test.startswith('real_018_') else 'synapse_sdk_upgrade'
            binaries = [path for path in (target / 'debug/deps').glob(stem + '-*') if path.is_file() and not path.suffix and os.access(path, os.X_OK)]
            result['post_nextest_artifacts'] = [{'path': str(path), 'sha256': sha256(path),
                                               'bytes': path.stat().st_size, 'mtime_ns': path.stat().st_mtime_ns} for path in sorted(binaries)]
            if len(binaries) != 1:
                raise RuntimeError('qualification requires one unambiguous test artifact in its dedicated target')
            result['qualified'] = True
        except (OSError, ValueError, RuntimeError, ET.ParseError, subprocess.CalledProcessError) as error:
            result['error'] = str(error)
        result['finished_epoch'] = time.time()
        write(artifacts / 'result.json', result)
        print(json.dumps(result, indent=2))
        sys.exit(0 if result['qualified'] else status or 1)
    else:
        raise RuntimeError('expected prepare or finish')


if __name__ == '__main__':
    main()
