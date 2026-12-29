"""Offline consistency checks only. No patch application or Rust code execution."""
import argparse
import difflib
import hashlib
import json
import os
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
COMMIT = 'f564ad396e3142fa306b6a40305c6c24b33f539d'
TREES = ('ab87d5f02570dba8c1ce3901ff7e3648a93699dc', '290226af9684d634300bed580cadb8cd2edf9a22')
REGISTRY = 'be10ee569a0a12c94631e0d5f25e5ee627b337369e8bccf5b75f236c98d444a5'
TEST = 'codex-rs/hepta-agentd/src/objective_canonical_input_tests.rs'
ORIGINAL = 'cbc5a404742e916e656708b0fc0dc54933b99a88ec8e1420fcdcffa71242f947'
APPEND = '29358efd79d42299fd27ef797397d86e62a9eb62196d9336df28d6d578b6b5f6'
PATCHED = 'c753601667c14411716fdc38ba05dd9bc0dab1e96e1c4ac9ede603f5f98c3f7e'
LAUNCHER = '5434f1da018b57f387d6ee61d201d311cbcd2d2d5e8e022d21e29da2dae75aab'
BINARY = '02fd7fab384a797313a5182dbc39521e0b3cd2c74b8fc4dabe676f7453f5b8e7'
CONTROLLER = 'authbus_dispatch::tests::objective_input_tests::canonical_input::cold::controller'
MARKERS = [
    'COLD_FIRST fresh=1 captured=1 denied=1 run=0 exited=1',
    'COLD_SECOND distinct_process=1 empty_ready=1 rejected=2 replay=1 denied=1 run=0 unchanged=1 exited=1',
    'COLD_CLEAN fixture_absent=1',
]


def require(test, detail):
    if not test:
        raise ValueError(detail)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def oid(kind, data):
    return hashlib.sha1(kind + b' %d\0' % len(data) + data).digest()


def tree(directory):
    items, count = [], 0
    for file in directory.iterdir():
        name = os.fsencode(file.name)
        if file.is_symlink():
            mode, digest = b'120000', oid(b'blob', os.fsencode(os.readlink(file)))
        elif file.is_dir():
            mode = b'40000'
            digest, n = tree(file)
            count += n
        else:
            require(file.is_file(), file)
            mode = b'100755' if file.stat().st_mode & 0o111 else b'100644'
            digest = oid(b'blob', file.read_bytes())
        count += int(mode != b'40000')
        key = name + (b'/' if mode == b'40000' else b'')
        items.append((key, mode + b' ' + name + b'\0' + digest))
    return oid(b'tree', b''.join(entry for _, entry in sorted(items))), count


def check_sources(repo, patch, addition):
    raw = (repo / TEST).read_bytes()
    patched = sha(raw) == PATCHED
    base = raw.removesuffix(addition) if patched else raw
    require(sha(base) == ORIGINAL and sha(base + addition) == PATCHED, 'file pair')
    regenerated = ''.join(difflib.unified_diff(
        base.decode().splitlines(True), (base + addition).decode().splitlines(True),
        'a/' + TEST, 'b/' + TEST))
    require(regenerated == patch, 'patch context')
    require(sha((repo / 'docs/modules/MODULES.json').read_bytes()) == REGISTRY, 'registry')
    digest, count = tree(repo / 'codex-rs')
    require(count == 10633 and digest.hex() == TREES[int(patched)], 'codex-rs identity')
    print('verified', digest.hex(), count, 'patched' if patched else 'pristine')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tree', type=Path, action='append', default=[])
    args = parser.parse_args()
    patch = (HERE / 'cold.patch').read_text()
    lines = patch.splitlines(True)
    require(lines[:3] == ['--- a/' + TEST + '\n', '+++ b/' + TEST + '\n',
                          '@@ -394,3 +394,351 @@\n'], 'single target')
    require(lines[3:6] == ['         task.await.unwrap().unwrap();\n', '     }\n', ' }\n'],
            'append context')
    require(len(lines) == 354 and all(line.startswith('+') for line in lines[6:]), 'append only')
    addition = ''.join(line[1:] for line in lines[6:]).encode()
    require(sha(addition) == APPEND, 'test body')
    data = json.loads((HERE / 'TEST.json').read_bytes())
    require(data['robust_commit'] == COMMIT and data['trees'] == list(TREES), 'base and delta')
    require(data['patch_sha256'] == sha(patch.encode()) and len(data['runs']) == 3, 'receipt')
    require(sha((HERE / 'run.py').read_bytes()) == LAUNCHER, 'launcher')
    build = data['build']
    require(build['build_args'] == [
        'test', '--offline', '--locked', '-p', 'codex-hepta-agentd', '--lib',
        '--no-run', '--message-format=json-render-diagnostics'], 'build command')
    require(build['rustc'].startswith('rustc 1.96.0 ') and build['cargo'].startswith('cargo 1.96.0 '),
            'toolchain')
    require(build['status'] == 0 and build['binary_sha256'] == BINARY
            and build['source_sha256'] == PATCHED, 'tested binary')
    for run in data['runs']:
        require(run['binary_sha256'] == BINARY and run['status'] == 0, 'run status')
        require(run['args'] == ['--exact', CONTROLLER, '--ignored', '--test-threads=1', '--nocapture'],
                'only the outer controller')
        require(run['markers'] == MARKERS, 'reported outcomes')
        require(run['fixture_empty'] is True and run['tmpfs_removed'] is True, 'cleanup')
        require(run['inherited_env'] is False and run['core_files'] is False, 'isolation')
        require(run['stderr_sha256'] == sha(b'') and
                re.fullmatch('[0-9a-f]{64}', run['stdout_sha256']), 'diagnostics')
    print('consistent receipts for three isolated process pairs')
    for path in args.tree:
        check_sources(path, patch, addition)


if __name__ == '__main__':
    main()
