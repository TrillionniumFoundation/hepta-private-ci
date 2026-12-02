"""Retain native source/input evidence for one prescribed Agentd gate."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import subprocess
import time

ROOT = Path('/home/qian-qi/agentd-cell-current-evidence-84ee')
QUALIFICATION = ROOT / 'qualification/agentd_cell_current_evidence_20261202_84ee'
TARGET = Path('/home/qian-qi/node-maint-v8-source-target-84ee')


def dump(path, value):
    path.write_text(json.dumps(value, indent=2) + '\n')


def source_hashes():
    names = subprocess.check_output([
        'git', 'ls-files', '-z', '--', 'codex-rs', 'scripts', 'bazel',
        'AGENTS.md', 'justfile', 'defs.bzl', '.bazelversion', '.bazelrc', 'MODULE.bazel',
        'MODULE.bazel.lock', '.config', '.rustfmt.toml',
    ], cwd=ROOT).decode().split('\0')
    result = {}
    for name in filter(None, names):
        path = ROOT / name
        data = os.readlink(path).encode() if path.is_symlink() else path.read_bytes()
        result[name] = hashlib.sha256(data).hexdigest()
    return result


def load():
    return {p: Path(p).read_text() for p in [
        '/proc/pressure/io', '/proc/pressure/cpu', '/proc/pressure/memory',
        '/proc/meminfo', '/proc/loadavg',
    ]}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('phase', choices=['build', 'focused', 'full'])
    parser.add_argument('attempt')
    parser.add_argument('expected_head')
    parser.add_argument('--build-attempt', default='1')
    args = parser.parse_args()
    actual = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT).decode().strip()
    assert actual == args.expected_head
    evidence = QUALIFICATION / (args.phase + '-' + args.attempt)
    evidence.mkdir(exist_ok=False)
    env = dict(os.environ, CARGO_TARGET_DIR=str(TARGET), CARGO_BUILD_JOBS='2',
               CARGO_INCREMENTAL='0', CARGO_PROFILE_DEV_DEBUG='0')
    v8env = json.loads((QUALIFICATION / 'preflight/v8_env.json').read_text())
    env.update(v8env)
    if args.phase != 'build':
        build_receipt = QUALIFICATION / ('build-' + args.build_attempt) / 'receipt.json'
        built = json.loads(build_receipt.read_text())
        assert built['exit_code'] == 0 and built['source_hashes_unchanged']
        assert built['tested_head'] == actual
        for name in ['codex', 'codex-code-mode-host']:
            binary = TARGET / 'debug' / name
            with binary.open('rb') as stream:
                digest = hashlib.file_digest(stream, 'sha256').hexdigest()
            assert digest == built['binaries'][name]['sha256']
            env['CARGO_BIN_EXE_' + name] = str(binary)
    commands = {
        'build': ['cargo', 'build', '--offline', '-p', 'codex-cli', '--bin', 'codex',
                  '-p', 'codex-code-mode-host', '--bin', 'codex-code-mode-host'],
        'focused': ['just', 'test', '-p', 'codex-hepta-agentd', '--offline',
                    '--test-threads', '4', '-E', 'test(runtime::tests::cell_evidence::)'],
        'full': ['just', 'test', '-p', 'codex-hepta-agentd', '--offline',
                 '--test-threads', '4'],
    }
    tools = {}
    for name in ['rustc', 'cargo', 'just', 'cargo-nextest']:
        result = subprocess.run([name, '--version'], cwd=ROOT / 'codex-rs', env=env,
                                capture_output=True, text=True)
        tools[name] = {'exit_code': result.returncode, 'stdout': result.stdout,
                       'stderr': result.stderr}
    keys = ['PATH', 'CARGO_BUILD_JOBS', 'CARGO_TARGET_DIR', 'CARGO_INCREMENTAL',
            'CARGO_PROFILE_DEV_DEBUG', 'RUSTFLAGS', 'RUSTY_V8_ARCHIVE',
            'RUSTY_V8_SRC_BINDING_PATH', 'V8_FROM_SOURCE', 'TMPDIR', 'TMP', 'TEMP',
            'CARGO_BIN_EXE_codex', 'CARGO_BIN_EXE_codex-code-mode-host']
    dump(evidence / 'environment.json', {'cwd': str(ROOT / 'codex-rs'), 'tools': tools,
         'environment': {k: env.get(k) for k in keys}, 'source_head': actual})
    before = source_hashes()
    dump(evidence / 'source_before.json', before)
    dump(evidence / 'load_before.json', load())
    command = commands[args.phase]
    print(json.dumps({'phase': args.phase, 'command': command, 'head': actual,
                      'recorded_inputs': len(before)}), flush=True)
    started = time.monotonic()
    with (evidence / 'stdout.log').open('w') as out, (evidence / 'stderr.log').open('w') as err:
        result = subprocess.run(command, cwd=ROOT / 'codex-rs', env=env,
                                stdout=out, stderr=err)
    seconds = time.monotonic() - started
    after = source_hashes()
    dump(evidence / 'source_after.json', after)
    dump(evidence / 'load_after.json', load())
    compiler = TARGET / '.rustc_info.json'
    if compiler.exists():
        (evidence / 'target_compiler.json').write_bytes(compiler.read_bytes())
    binaries = {}
    for name in ['codex', 'codex-code-mode-host']:
        path = TARGET / 'debug' / name
        if path.exists():
            with path.open('rb') as stream:
                digest = hashlib.file_digest(stream, 'sha256').hexdigest()
            binaries[name] = {'path': str(path), 'bytes': path.stat().st_size, 'sha256': digest}
    report = {'command': command, 'exit_code': result.returncode, 'seconds': seconds,
              'tested_head': actual, 'source_inputs': len(before),
              'binary_build_attempt': args.build_attempt if args.phase != 'build' else args.attempt,
              'source_hashes_unchanged': before == after,
              'changed_inputs': [p for p in before if before[p] != after.get(p)],
              'binaries': binaries,
              'logs': {p.name: {'bytes': p.stat().st_size,
                               'sha256': hashlib.sha256(p.read_bytes()).hexdigest()}
                       for p in evidence.glob('*.log')}}
    dump(evidence / 'receipt.json', report)
    print(json.dumps(report), flush=True)
    raise SystemExit(result.returncode or (0 if before == after else 125))


if __name__ == '__main__':
    main()
