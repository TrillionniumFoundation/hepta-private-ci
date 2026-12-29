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
TREES = ('ab87d5f02570dba8c1ce3901ff7e3648a93699dc', 'e839e9ec93434fce26f6dbddacd36e6d195d34c8')
REGISTRY = 'be10ee569a0a12c94631e0d5f25e5ee627b337369e8bccf5b75f236c98d444a5'
TEST = 'codex-rs/hepta-agentd/src/objective_canonical_input_tests.rs'
ORIGINAL = 'cbc5a404742e916e656708b0fc0dc54933b99a88ec8e1420fcdcffa71242f947'
APPEND = '2ef20b35af3af245233ae4a54ed87bfb829858231d72d8ec3ab8d2d5ab87e4fd'
PATCHED = 'e0131d3e1eda0091399d4710fee78da95715275b31b635388052a7d01b25eb93'
PREFIX = 'authbus_dispatch::tests::objective_input_tests::canonical_input::canonical_objective_handoff_'
RESTART = 'reopened_host_waits_for_exact_signed_retry'
NAMES = [RESTART, 'keeps_half_configuration_and_production_closed',
         'rejects_provider_returned_substitution_before_runner',
         'uses_real_publication_and_exact_retry_stays_unready']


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
    patch = (HERE / 'restart.patch').read_text()
    lines = patch.splitlines(True)
    require(lines[:3] == ['--- a/' + TEST + '\n', '+++ b/' + TEST + '\n',
                          '@@ -394,3 +394,195 @@\n'], 'single target')
    require(lines[3:6] == ['         task.await.unwrap().unwrap();\n', '     }\n', ' }\n'],
            'append context')
    require(len(lines) == 198 and all(line.startswith('+') for line in lines[6:]), 'append only')
    addition = ''.join(line[1:] for line in lines[6:]).encode()
    require(sha(addition) == APPEND, 'test body')
    data = json.loads((HERE / 'TEST.json').read_bytes())
    require(data['robust_commit'] == COMMIT and data['trees'] == list(TREES), 'base and delta')
    require(data['patch_sha256'] == sha(patch.encode()) and len(data['runs']) == 4, 'receipt')
    for i, run in enumerate(data['runs']):
        want = NAMES if i == 0 else [RESTART]
        suffix = ['canonical_objective_handoff_', '--'] if i == 0 else [PREFIX + RESTART, '--', '--exact']
        expected = ['test', '--offline', '--locked', '-p', 'codex-hepta-agentd', '--lib']
        require(run['args'] == expected + suffix + ['--test-threads=1'], 'command')
        require(run['status'] == 0 and run['success'] is True, 'exit')
        require(run['rustc'].startswith('rustc 1.96.0 ') and run['cargo'].startswith('cargo 1.96.0 '),
                'toolchain')
        raw = run['stdout']
        require(sha(raw.encode()) == run['stdout_sha256'], 'output')
        found = [s for s in raw.splitlines() if s.startswith('test ') and not s.startswith('test result:')]
        require(sorted(found) == sorted('test ' + PREFIX + n + ' ... ok' for n in want), 'test names')
        n = len(want)
        require(f'test result: ok. {n} passed; 0 failed; 0 ignored; 0 measured; {399-n} filtered out;'
                in raw, 'summary')
        require(re.fullmatch('[0-9a-f]{64}', run['stderr_sha256']), 'diagnostic digest')
    print('checked reported outputs for 4 tests and 3 separate repeats')
    for path in args.tree:
        check_sources(path, patch, addition)


if __name__ == '__main__':
    main()
