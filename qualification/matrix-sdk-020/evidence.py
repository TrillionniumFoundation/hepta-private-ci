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
    packages = tomllib.loads(lock.read_text())['package']
    family = [item for item in packages if item['name'].startswith('matrix-sdk')]
    if not family or any(item['version'] != '0.20.1' or not item.get('source', '').startswith('registry+') for item in family):
        raise RuntimeError('consumer must use the locked registry Matrix SDK 0.20.1 family')
    head_tree = git('rev-parse', 'HEAD^{tree}')
    index_tree = git('write-tree')
    return {'head': git('rev-parse', 'HEAD'), 'head_tree': head_tree, 'index_tree': index_tree,
            'source_is_committed': head_tree == index_tree, 'cargo_lock_sha256': sha256(lock),
            'matrix_packages': [{'name': item['name'], 'version': item['version'], 'checksum': item.get('checksum')} for item in family]}


def write(path, value):
    with path.open('x') as stream:
        json.dump(value, stream, indent=2)
        stream.write('\n')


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
