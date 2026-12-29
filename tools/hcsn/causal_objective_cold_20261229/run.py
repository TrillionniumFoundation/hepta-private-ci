"""Run only an explicitly selected and reviewed Linux test binary, offline."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import signal
import subprocess
import tempfile
import time

CONTROLLER = 'authbus_dispatch::tests::objective_input_tests::canonical_input::cold::controller'
ARGS = ['--exact', CONTROLLER, '--ignored', '--test-threads=1', '--nocapture']
MARKERS = [
    'COLD_FIRST fresh=1 captured=1 denied=1 run=0 exited=1',
    'COLD_SECOND distinct_process=1 empty_ready=1 rejected=2 replay=1 denied=1 run=0 unchanged=1 exited=1',
    'COLD_CLEAN fixture_absent=1',
]


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def launch(binary, expected_hash):
    binary = binary.resolve(strict=True)
    digest = hashlib.sha256(binary.read_bytes()).hexdigest()
    require(digest == expected_hash, 'unexpected executable')
    require(any(line.split()[1:3] == ['/dev/shm', 'tmpfs']
                for line in Path('/proc/mounts').read_text().splitlines()), 'need Linux tmpfs')
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    start = time.monotonic()
    with tempfile.TemporaryDirectory(prefix='hc-', dir='/dev/shm') as temp:
        root = Path(temp)
        require((root.stat().st_mode & 0o777) == 0o700, 'workspace permissions')
        process = subprocess.Popen([str(binary), *ARGS], env={'HOME': temp, 'TMPDIR': temp},
                                   stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE, cwd=root, start_new_session=True)
        try:
            out, err = process.communicate(timeout=150)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.communicate()
            raise
        clean = not any(root.iterdir())
    require(not root.exists(), 'tmpfs holder left')
    lines = out.decode(errors='replace').splitlines()
    if process.returncode:
        loc = re.findall(rb'objective_canonical_input_tests\.rs:(\d+):\d+', err)
        raise ValueError(('isolated controller failed', process.returncode, [int(i) for i in loc]))
    require(clean, 'tmpfs fixture left')
    require(all(sum(m in line for line in lines) == 1 for m in MARKERS), 'incomplete markers')
    require('test result: ok. 1 passed; 0 failed; 0 ignored;' in out.decode(), 'test summary')
    return dict(status=process.returncode, args=ARGS, markers=MARKERS, binary_sha256=digest,
                seconds=time.monotonic()-start, stdout_sha256=hashlib.sha256(out).hexdigest(),
                stderr_sha256=hashlib.sha256(err).hexdigest(), fixture_empty=clean,
                tmpfs_removed=True, core_files=False, inherited_env=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('binary', type=Path)
    parser.add_argument('--sha256', required=True)
    args = parser.parse_args()
    print(json.dumps(launch(args.binary, args.sha256), sort_keys=True))
