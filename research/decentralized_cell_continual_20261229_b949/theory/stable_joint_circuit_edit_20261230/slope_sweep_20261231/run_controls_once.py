"""One bounded exact-arithmetic control run with original logs and input pins."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import signal
import subprocess
import sys
import time


def identity(path):
    raw = path.read_bytes()
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),
            'git_blob':hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--source-commit', required=True)
    parser.add_argument('--output-dir', type=Path, required=True)
    args = parser.parse_args()
    if not re.fullmatch('[0-9a-f]{40}', args.source_commit):
        raise ValueError('Fixed Git source commit required')
    root = Path(__file__).resolve().parent.parent
    manifest = json.loads((root / 'slope_sweep_20261231/SOURCE_MANIFEST.json').read_text())
    before = {name:identity(root / name) for name in manifest['files']}
    if before != manifest['files']:
        raise ValueError('Frozen input mismatch before any test')
    out = args.output_dir.resolve()
    out.mkdir(parents=True, exist_ok=False)
    command = [sys.executable, '-B', '-m', 'unittest', 'test_stable_joint_circuit_edit', 'test_slope_sweep', '-v']
    intent = {'source_commit':args.source_commit,'command':command,'cwd':str(root),
        'maximum_seconds':60,'maximum_output_bytes':262144,'expected_tests':12,'source_before':before,
        'models':0,'fits':0,'HIA':0,'owner_admissions':0,'timing_widths':[64,128,256,512]}
    (out / 'INTENT.json').write_text(json.dumps(intent,indent=2)+'\n')
    began = time.perf_counter()
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1')
    with (out / 'stdout.txt').open('wb') as stdout, (out / 'stderr.txt').open('wb') as stderr:
        child = subprocess.Popen(command,cwd=root,env=env,stdout=stdout,stderr=stderr,start_new_session=True)
        timed_out = False
        try:
            code = child.wait(timeout=60)
        except subprocess.TimeoutExpired:
            timed_out = True
            os.killpg(child.pid,signal.SIGKILL)
            code = child.wait(timeout=5)
    elapsed = time.perf_counter() - began
    after = {name:identity(root / name) for name in manifest['files']}
    stdout, stderr = (out / 'stdout.txt').read_bytes(), (out / 'stderr.txt').read_bytes()
    passed = len(re.findall(rb'^test_[^\n]* \.\.\. ok$',stderr,re.M))
    output_overflow = len(stdout) + len(stderr) > 262144
    admitted = code == 0 and not timed_out and not output_overflow and before == after and passed == 12 and b'Ran 12 tests in ' in stderr and stderr.endswith(b'\nOK\n')
    result = {'status':'passed' if admitted else 'failed_or_incomplete','source_commit':args.source_commit,
        'returncode':code,'timed_out':timed_out,'output_limit_exceeded':output_overflow,'elapsed_seconds':elapsed,
        'observed_top_level_passes':passed,'source_before':before,'source_after':after,
        'runtime':{'executable':sys.executable,'python':platform.python_version(),'platform':platform.platform(),'executable_identity':identity(Path(sys.executable).resolve())},
        'stdout':identity(out / 'stdout.txt'),'stderr':identity(out / 'stderr.txt'),
        'new_model_calls':0,'new_fit_calls':0,'new_HIA_calls':0,'new_owner_admissions':0,
        'scope':'Six new slope-sweep controls and six existing mathematical controls on this new source. Timing has one sample per method and fixed width; no training claim.'}
    (out / 'RESULT.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result))
    return 0 if admitted else 1


if __name__ == '__main__':
    raise SystemExit(main())
