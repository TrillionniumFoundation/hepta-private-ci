import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import time
import traceback
import zipfile


PARENT = Path('/run/user/1000/pft-native-congruence-20261214-v1')
BASE = PARENT / 'attempt1'
REPO = PARENT / 'repo'
CWD = REPO / 'codex-rs'
COMMIT = 'a06881fde377c0fd875db6b84f28ab9e2830dd12'
FORMAT_BASE = '331ec2959cdca50a78e6abac70f7a48448565e0d'
JUST = '/home/qian-qi/.cargo/bin/just'
CARGO = '/home/qian-qi/.cargo/bin/cargo'


def metadata(data):
    return {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}


def save(path, value):
    path.write_text(json.dumps(value, indent=2) + '\n')


def main():
    BASE.mkdir(mode=0o700, exist_ok=False)
    started = time.time_ns()
    assert subprocess.check_output(['/usr/bin/git', 'rev-parse', 'HEAD'], cwd=REPO).decode().strip() == COMMIT
    assert subprocess.check_output(['/usr/bin/git', 'status', '--porcelain', '--untracked-files=no'], cwd=REPO) == b''
    assert (REPO / 'scripts/just-shell.py').is_file()
    manifest_path = REPO / 'research/pft_boundary_solver_20261214/congruence_import/NATIVE_SOURCE_MANIFEST.json'
    native = json.loads(manifest_path.read_bytes())
    shutil.copyfile(PARENT / 'SOURCE_MANIFEST.json', BASE / 'SOURCE_MANIFEST.json')
    shutil.copyfile(manifest_path, BASE / 'NATIVE_SOURCE_MANIFEST.json')
    before, after = BASE / 'pre-format-sources', BASE / 'post-format-sources'
    before.mkdir()
    after.mkdir()
    for name, expected in native['files'].items():
        data = (REPO / name).read_bytes()
        assert metadata(data) == expected
        (before / (name.replace('/', '__') + '.txt')).write_bytes(data)
    stages = []
    failure = None

    def run(stage, args):
        print(json.dumps({'phase': 'start', 'stage': stage, 'argv': args, 'cwd': str(CWD)}), flush=True)
        begin = time.monotonic()
        # Rust waits are left to the actual command; no PID or lock manipulation.
        process = subprocess.run(args, cwd=CWD, capture_output=True)
        (BASE / (stage + '.stdout.txt')).write_bytes(process.stdout)
        (BASE / (stage + '.stderr.txt')).write_bytes(process.stderr)
        record = {'stage': stage, 'argv': args, 'cwd': str(CWD), 'returncode': process.returncode,
                  'elapsed_seconds': time.monotonic() - begin,
                  'stdout': metadata(process.stdout), 'stderr': metadata(process.stderr)}
        if stage == 'test':
            text = (process.stdout + b'\n' + process.stderr).decode('utf-8', 'replace')
            record['actual_summary_lines'] = [line for line in text.splitlines()
                                              if 'Summary [' in line or 'tests run:' in line]
        stages.append(record)
        save(BASE / (stage + '.observation.json'), record)
        print(json.dumps(record), flush=True)
        if process.returncode:
            print(json.dumps({'stage': stage, 'failed_output_tail': (
                process.stdout + b'\n' + process.stderr).decode('utf-8', 'replace')[-16000:]}), flush=True)
            raise RuntimeError('Command failed: ' + stage)

    try:
        toolchain = {}
        for name, args in [
            ('rustc', ['/home/qian-qi/.cargo/bin/rustc', '--version']),
            ('cargo', [CARGO, '--version']), ('nextest', [CARGO, 'nextest', '--version']),
            ('just', [JUST, '--version']),
        ]:
            value = subprocess.run(args, cwd=CWD, capture_output=True, timeout=60)
            toolchain[name] = {'argv': args, 'returncode': value.returncode,
                               'stdout': value.stdout.decode(), 'stderr': value.stderr.decode()}
            if value.returncode:
                raise RuntimeError('Toolchain query failed: ' + name)
        save(BASE / 'TOOLCHAIN.json', toolchain)
        run('test', [JUST, 'test', '-p', 'codex-hepta-neuron'])
        assert subprocess.check_output(['/usr/bin/git', 'status', '--porcelain', '--untracked-files=no'], cwd=REPO) == b''
        run('fix', [JUST, 'fix', '-p', 'codex-hepta-neuron'])
        run('fmt', [JUST, 'fmt', '--base', FORMAT_BASE])
    except BaseException as error:
        failure = {'type': type(error).__name__, 'message': str(error), 'traceback': traceback.format_exc()}
    finally:
        patch = subprocess.check_output(['/usr/bin/git', 'diff', '--binary'], cwd=REPO)
        (BASE / 'fix-fmt.patch').write_bytes(patch)
        changed = subprocess.check_output(['/usr/bin/git', 'diff', '--name-only'], cwd=REPO).decode().splitlines()
        source_stages = []
        for name, expected in native['files'].items():
            data = (REPO / name).read_bytes()
            (after / (name.replace('/', '__') + '.txt')).write_bytes(data)
            source_stages.append({'path': name, 'pre': expected, 'post': metadata(data)})
        for name in changed:
            encoded_name = name.replace('/', '__') + '.txt'
            if not (before / encoded_name).exists():
                (before / encoded_name).write_bytes(subprocess.check_output(
                    ['/usr/bin/git', 'show', COMMIT + ':' + name], cwd=REPO))
            (after / encoded_name).write_bytes((REPO / name).read_bytes())
        save(BASE / 'SOURCE_STAGE_ATTESTATION.json', {'commit': COMMIT, 'sources': source_stages,
             'changed_paths': changed, 'tests_repeated_after_fix_fmt': False})
        result = {
            'schema': 'hepta.congruence.native-validation.v1', 'commit': COMMIT,
            'format_base': FORMAT_BASE, 'host': 'rog', 'repo': str(REPO),
            'started_unix_ns': started, 'completed_unix_ns': time.time_ns(),
            'stages': stages, 'failure': failure,
            'all_required_stages_exit_zero': failure is None and len(stages) == 3,
            'test_counts_inferred_or_prefilled': False,
            'fix_fmt_patch': metadata(patch), 'changed_paths': changed,
            'tests_repeated_after_fix_fmt': False, 'rust_locks_or_other_processes_modified': False,
        }
        save(BASE / 'RUN_MANIFEST.json', result)
        files = sorted(path for path in BASE.rglob('*') if path.is_file())
        entries = [{'path': str(path.relative_to(BASE)), **metadata(path.read_bytes())} for path in files]
        archive = BASE / 'validation_bundle.zip'
        with zipfile.ZipFile(archive, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as target:
            for path in files:
                target.write(path, str(path.relative_to(BASE)))
        bundle = {'files': entries, 'archive': {'path': str(archive), **metadata(archive.read_bytes())}, 'run': result}
        destination = BASE / 'validation_bundle_manifest.json'
        save(destination, bundle)
        print(json.dumps({'phase': 'final', 'run': result, 'archive': bundle['archive'],
                          'manifest': {'path': str(destination), **metadata(destination.read_bytes())}}), flush=True)
    return 0 if failure is None else 1


if __name__ == '__main__':
    raise SystemExit(main())
