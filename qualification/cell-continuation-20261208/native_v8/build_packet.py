"""Local Git-only packet preparation. No remote call, build, test, or task execution."""
import argparse
import ast
import base64
from pathlib import Path
import re
import subprocess
import zlib

from phase_io import BASE, V7_POSTFIX_SHA, decode, encode, pinned, require, safe_name, save, sha

SCRIPTS = ['phase_io.py', 'source_bazel.py', 'catalog.py', 'run_gate.py', 'postfix.py']
ROOT_INPUTS = {'justfile', 'MODULE.bazel', 'MODULE.bazel.lock', 'BUILD.bazel', '.bazelrc', '.bazelignore',
               '.bazelversion', 'defs.bzl', 'rbe.bzl', 'repositories.bzl', '.gitattributes',
               'rust-toolchain.toml', 'rustfmt.toml'}
PREFIX_INPUTS = ('bazel/', 'patches/', 'third_party/v8/', 'tools/argument-comment-lint/')
SCRIPT_INPUTS = {'scripts/just-shell.py', 'scripts/run-nextest.py', 'scripts/format.py',
                 '.github/format-frozen-artifacts.json', 'scripts/FORMAT_FROZEN_ARTIFACTS.md'}


def git(repo, *args):
    return subprocess.check_output(['git', '-C', str(repo), *args])


def tree(repo, commit):
    result = {}
    for entry in git(repo, 'ls-tree', '-rz', '--full-tree', commit).split(b'\0'):
        if not entry:
            continue
        header, name = entry.split(b'\t', 1)
        mode, kind, blob = header.decode().split()
        if kind == 'blob':
            result[safe_name(name.decode())] = (mode, blob)
    return result


def inputs(name):
    return name in ROOT_INPUTS | SCRIPT_INPUTS or name.startswith(PREFIX_INPUTS)


def native(name):
    return name.startswith(('codex-rs/', 'scripts/')) or inputs(name)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--repository', type=Path, required=True)
    parser.add_argument('--source', required=True)
    parser.add_argument('--v7-postfix', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    require(re.fullmatch('[0-9a-f]{40}', args.source), 'full frozen Git source commit')
    require(args.output.is_absolute() and not args.output.exists(), 'new absolute preparation output')
    postfix_raw = pinned(args.v7_postfix, V7_POSTFIX_SHA)
    postfix = decode(postfix_raw)
    require(postfix['compiled_source_commit'] == BASE and postfix['tests_after_fix_or_fmt'] == 0,
            'original V7 post-test source epoch')
    changes = {row['path']: row for row in postfix['source_changes']}
    require(len(changes) == len(postfix['source_changes']) == 13, 'all thirteen actual V7 changes')
    before, after = tree(args.repository, BASE), tree(args.repository, args.source)
    names = {name for name in before.keys() | after.keys()
             if native(name) and before.get(name) != after.get(name)}
    names.update(name for name in after if inputs(name))
    rows = []
    for name in sorted(names):
        require(name in after, 'deletion requires separate explicit review: ' + name)
        mode, blob = after[name]
        require(mode in {'100644', '100755'}, 'regular source blob only: ' + name)
        raw = git(args.repository, 'cat-file', 'blob', blob)
        previous = git(args.repository, 'cat-file', 'blob', before[name][1]) if name in before else None
        prior_sha = sha(previous) if previous is not None else None
        if name in changes:
            require(prior_sha == changes[name]['before'], 'V7 Git/pre-format byte agreement: ' + name)
            prior_sha = changes[name]['after']
        rows.append({'path': name, 'bytes': len(raw), 'sha256': sha(raw), 'mode': int(mode[-3:], 8),
                     'previous_sha256': prior_sha, 'git_blob': blob,
                     'kind': 'required-build-input' if inputs(name) else 'changed-native-source',
                     'data_base64': base64.b64encode(raw).decode()})
    # Minimal existing Bazel input closure: local MODULE labels and root .bzl
    # plus the small checked-in Bazel/patch/V8 rule and lint manifests.
    module = git(args.repository, 'show', args.source + ':MODULE.bazel').decode()
    local_files = set()
    for package, target in re.findall(r'"//([^":]*):([^"\n]+)"', module):
        path = package + '/' + target if package else target
        if path in after:
            local_files.add(path)
    require(local_files <= {row['path'] for row in rows} | {n for n in before if native(n)},
            'MODULE local file inputs covered by packet or preserved source graph')
    scripts = []
    for name in SCRIPTS:
        raw = Path(__file__).with_name(name).read_bytes()
        ast.parse(raw, filename=name)
        scripts.append({'path': name, 'bytes': len(raw), 'sha256': sha(raw),
                        'data_base64': base64.b64encode(raw).decode()})
    packet = {'schema': 'hepta.native-v8-source-packet.v1', 'base_source': BASE,
              'source_commit': args.source, 'source_tree': git(args.repository, 'rev-parse', args.source + '^{tree}').decode().strip(),
              'v7_postfix_sha256': V7_POSTFIX_SHA, 'files': rows, 'phase_scripts': scripts,
              'test_execution_authorized_by_packet': False,
              'scope': 'exact native delta plus existing local Bazel inputs; preserve verified host-profile remainder'}
    raw = encode(packet)
    packed = zlib.compress(raw, 9)
    args.output.mkdir(mode=0o700)
    save(args.output / 'source.json.zlib', packed)
    for row in scripts:
        save(args.output / row['path'], base64.b64decode(row['data_base64'], validate=True))
    summary = {'schema': packet['schema'], 'source_commit': args.source, 'source_tree': packet['source_tree'],
               'base_source': BASE, 'files': len(rows), 'file_bytes': sum(row['bytes'] for row in rows),
               'packet_bytes': len(packed), 'packet_sha256': sha(packed), 'raw_bytes': len(raw), 'raw_sha256': sha(raw),
               'changed_files': [{k: v for k, v in row.items() if k != 'data_base64'} for row in rows],
               'scripts': [{k: v for k, v in row.items() if k != 'data_base64'} for row in scripts],
               'native_commands_executed': 0, 'science_tasks_executed': 0}
    save(args.output / 'SOURCE-PACKET-META.json', encode(summary))
    print(encode({k: v for k, v in summary.items() if k not in {'changed_files', 'scripts'}}).decode())


if __name__ == '__main__':
    main()
