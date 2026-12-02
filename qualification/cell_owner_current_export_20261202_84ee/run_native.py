"""Record a native gate for the owner-bound Cell evidence API."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time

BASE = 'b934ffe19ac3b58b17f65055a6530ccb2f0ff0e7'
INPUTS = ['codex-rs/hepta-neuron', 'codex-rs/hepta-types', 'codex-rs/hepta-infer-core',
          'codex-rs/Cargo.toml', 'codex-rs/Cargo.lock', 'codex-rs/rust-toolchain.toml',
          'codex-rs/.cargo', 'codex-rs/.config/nextest.toml', 'justfile',
          'scripts/run-nextest.py', 'scripts/just-shell.py']


def main(args):
    root = Path('/home/qian-qi/cell-current-export-84ee')
    cwd = root / 'codex-rs'
    target = Path('/home/qian-qi/cell-current-export-84ee-target')
    evidence = root / 'qualification/cell_owner_current_export_20261202_84ee' / args.run
    evidence.mkdir(parents=True, exist_ok=False)
    env = dict(os.environ, CARGO_TARGET_DIR=str(target))

    def git(*command):
        return subprocess.check_output(['git', *command], cwd=root, text=True).strip()

    def write(name, value):
        (evidence / name).write_text(json.dumps(value, indent=2) + '\n')

    def hashes():
        names = subprocess.check_output(['git', 'ls-files', '-z', '--', *INPUTS], cwd=root)
        return {n: hashlib.sha256((root / n).read_bytes()).hexdigest()
                for n in names.decode().split('\0') if n}

    def load():
        return {'unix_seconds': time.time(), 'readings': {
            name: Path(name).read_text() for name in
            ['/proc/pressure/io', '/proc/pressure/cpu', '/proc/pressure/memory',
             '/proc/meminfo', '/proc/loadavg'] if Path(name).is_file()}}

    subprocess.run(['git', 'merge-base', '--is-ancestor', BASE, 'HEAD'], cwd=root, check=True)
    subprocess.run(['git', 'diff', '--exit-code', '--', 'codex-rs'], cwd=root, check=True)
    subprocess.run(['git', 'diff', '--cached', '--exit-code', '--', 'codex-rs'], cwd=root, check=True)
    versions = []
    for command in [['rustc', '-Vv'], ['cargo', '-V'], ['just', '--version'], ['cargo', 'nextest', '--version']]:
        x = subprocess.run(command, cwd=cwd, env=env, text=True, capture_output=True)
        versions.append({'command': command, 'cwd': str(cwd), 'exit_code': x.returncode,
                         'stdout': x.stdout, 'stderr': x.stderr})
    before = hashes()
    write('source_before.json', before)
    profile = root / 'codex-rs/.config/nextest.toml'
    metadata = {'base': BASE, 'tested_head': git('rev-parse', 'HEAD'), 'cwd': str(cwd),
                'target': str(target), 'versions': versions, 'recorded_inputs': len(before),
                'runner_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                'nextest_profile_text': profile.read_text(),
                'nextest_profile_sha256': hashlib.sha256(profile.read_bytes()).hexdigest(),
                'inherited_environment': {k: os.environ.get(k) for k in
                    ['TMPDIR', 'TMP', 'TEMP', 'CARGO_BUILD_JOBS', 'NEXTEST_PROFILE', 'RUST_MIN_STACK']},
                'classification': 'New API behavior verification; absence of an API is not a baseline vulnerability counterexample.'}
    write('environment.json', metadata)
    write('load_before.json', load())
    command = ['just', 'test', '-p', 'codex-hepta-neuron', '--offline', '--test-threads', '4']
    if args.focused:
        command += ['-E', 'test(cell_journal::tests::export::)']
    print(json.dumps({'phase': 'started', 'command': command, 'tested_head': metadata['tested_head']}), flush=True)
    start = time.monotonic()
    with (evidence / 'test.stdout.log').open('w') as out, (evidence / 'test.stderr.log').open('w') as err:
        result = subprocess.run(command, cwd=cwd, env=env, stdout=out, stderr=err)
    seconds = time.monotonic() - start
    after = hashes()
    write('source_after.json', after)
    write('load_after.json', load())
    compiler = target / '.rustc_info.json'
    write('target_compiler.json', {'path': str(compiler), 'contents': json.loads(compiler.read_text()) if compiler.exists() else None})
    receipt = {'command': command, 'cwd': str(cwd), 'tested_head': metadata['tested_head'],
               'seconds': seconds, 'exit_code': result.returncode, 'recorded_inputs': len(before),
               'source_hashes_unchanged': before == after,
               'logs': {p.name: {'bytes': p.stat().st_size, 'sha256': hashlib.sha256(p.read_bytes()).hexdigest()}
                        for p in evidence.glob('*.log')}}
    write('receipt.json', receipt)
    print(json.dumps(receipt), flush=True)
    assert before == after, 'Source inputs changed during test'
    raise SystemExit(result.returncode)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--run', required=True)
    parser.add_argument('--focused', action='store_true')
    main(parser.parse_args())
