"""Fixed private-Xvfb launcher. Never attach to an existing DISPLAY."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import traceback

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parents[4]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_locks():
    lock = json.loads((HERE/'SOURCE_LOCK.json').read_bytes())
    for relative, expected in lock.items():
        if sha(SOURCE/relative) != expected:
            raise ValueError('source changed: ' + relative)
    dependencies = json.loads((HERE/'DEPENDENCY_LOCK.json').read_bytes())
    for path, expected in dependencies.items():
        if sha(Path(path)) != expected:
            raise ValueError('installed dependency changed: ' + path)
    return dict(source_lock_sha256=sha(HERE/'SOURCE_LOCK.json'),
                dependency_lock_sha256=sha(HERE/'DEPENDENCY_LOCK.json'),
                protocol_sha256=sha(HERE/'PROTOCOL.json'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--parent-native', type=Path, required=True)
    parser.add_argument('--child-native', type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    if output.exists():
        raise FileExistsError('qualification output must be new')
    output.mkdir(parents=True)
    try:
        locks = check_locks()
        (output/'INPUT_IDENTITIES.json').write_text(json.dumps(locks, sort_keys=True, indent=2)+'\n')
        for name in ('PROTOCOL.json', 'SOURCE_LOCK.json', 'DEPENDENCY_LOCK.json'):
            (output/name).write_bytes((HERE/name).read_bytes())
        # Same child-only private environment as the retained legacy launcher.
        # No parent environment, session bus, external DISPLAY, or user Xauthority
        # is passed into this temporary application. The parent process is untouched.
        with tempfile.TemporaryDirectory(prefix='live-', dir=HERE/'vendor') as temporary:
            env = dict(PATH='/usr/bin:/bin', LANG='C.UTF-8', HOME=temporary, TMPDIR=temporary,
                XDG_CONFIG_HOME=temporary, XDG_CACHE_HOME=temporary, XDG_RUNTIME_DIR=temporary,
                XDG_DATA_HOME=temporary, LIVE_XCALC='lab-only-v1', OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1')
            command = ['/usr/bin/xvfb-run', '-a', '-s', '-screen 0 960x760x24 -nolisten tcp',
                '/usr/bin/python3', '-I', '-B', str(HERE/'worker.py'), '--output', str(output),
                '--parent-native', str(args.parent_native.resolve(strict=True)),
                '--child-native', str(args.child_native.resolve(strict=True))]
            with (output/'worker.stdout').open('wb') as out, (output/'worker.stderr').open('wb') as err:
                result = subprocess.run(command, env=env, cwd=temporary, stdin=subprocess.DEVNULL,
                                        stdout=out, stderr=err, timeout=180)
        if result.returncode:
            raise RuntimeError(f'private worker exited {result.returncode}; original logs retained')
        if check_locks() != locks:
            raise ValueError('source or dependency identities changed during execution')
        grader = subprocess.run(['/usr/bin/python3', '-I', '-B', str(HERE/'grade.py'), str(output)],
                                 stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30)
        (output/'grade.stdout').write_bytes(grader.stdout)
        (output/'grade.stderr').write_bytes(grader.stderr)
        if grader.returncode:
            raise RuntimeError('independent finite-contract grading failed; original logs retained')
        print(grader.stdout.decode().strip())
    except Exception as exc:
        (output/'LAUNCH_FAILURE.json').write_text(json.dumps(dict(type=type(exc).__name__, message=str(exc),
            traceback=traceback.format_exc(), automatic_retry=False), sort_keys=True, indent=2)+'\n')
        raise


if __name__ == '__main__':
    main()
