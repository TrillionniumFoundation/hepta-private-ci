"""Portable path adaptation of the executed launcher; no model replay was performed with this adaptation."""

import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import time

import argparse
_parser = argparse.ArgumentParser(description=__doc__)
_parser.add_argument('--upstream', type=Path, required=True)
_parser.add_argument('--out', type=Path, required=True)
_parser.add_argument('--evidence', type=Path, required=True)
_parser.add_argument('--identity', required=True)
_args = _parser.parse_args()
ROOT = _args.evidence.resolve()
ROOT.mkdir(parents=True, exist_ok=True)
WORK = _args.upstream.resolve()
OUT = _args.out.resolve()
PYTHON = WORK / '.venv/bin/python'
IDENTITY = _args.identity


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + '\n')


def main():
    prereg_path = ROOT / 'replay_preregistration.json'
    receipt_path = ROOT / 'replay_receipt.json'
    if prereg_path.exists() or receipt_path.exists() or (OUT / 'runs').exists():
        raise RuntimeError('One-run identity already exists; inspect it, do not silently rerun')
    commit = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=WORK, text=True).strip()
    dirty = subprocess.check_output(['git', 'status', '--porcelain', '--untracked-files=no'], cwd=WORK, text=True)
    assert commit == '297c24db4b63c09a78d3552ac5f90865eaf95c9a' and not dirty
    program = OUT / 'downloads/hf/records/sessions/s9be29c2c302e4daa/final/centroid_meanrow_floor.py'
    program_sha = hashlib.sha256(program.read_bytes()).hexdigest()
    assert program_sha == 'b003c6b9e7a03a3d367633b600cb2ca8cac11cde428ea12b55bdc60362fc5320'
    snapshot = subprocess.check_output([str(PYTHON), '-c',
        "import sys, numpy as np, json, platform; "
        "print(json.dumps({'python':sys.version,'executable':sys.executable,"
        "'numpy':np.__version__,'platform':platform.platform(),"
        "'numpy_config':np.show_config(mode='dicts')}))"], cwd=WORK, text=True)
    environment = json.loads(snapshot)
    assert environment['numpy'] == '2.5.4'
    command = [str(PYTHON), '-u', '-c',
               'from weightcode.application.cli import main; raise SystemExit(main())',
               '--threads', '4', 'reproduce', 'scan', '--out', str(OUT)]
    prereg = {
        'identity': IDENTITY, 'created_unix': time.time(),
        'question': 'Does one execution of the public fixed SCAN weight program reproduce its published parameter hash and complete held-out scores?',
        'classification': 'official program replay; not new agent synthesis, method discovery, or Hepta checkpoint evidence',
        'candidate_attempts_budget': 1, 'llm_api_calls': 0, 'gradient_steps': 0,
        'forward_calls': 'required; counted separately from source-derived execution structure after run',
        'source_commit': commit, 'source_tracked_dirty': bool(dirty),
        'hf_revision': '4c27541829737b8a4c438634d12792043409706d',
        'scan_source_commit': 'c4b756cbc010d75c912f16c42c8f15dc6b7e6c8f',
        'instance_id': 'ncc5c260f', 'session_id': 's9be29c2c302e4daa',
        'program_sha256': program_sha,
        'expected_child_sha256': '6c9bc3bdaf347dfb6c868a71f17506bea58ab51f82707f236692604dc34198a0',
        'expected_test_sha256': '32f4aea890601a2193db6b704c3475fe3408812b391f79a455f1e9a15d6c393a',
        'full_test_new_rows': 2568, 'full_test_old_rows': 1000,
        'evaluation_batch_size': 1024, 'blas_threads': 4,
        'program_wall_limit_seconds': 300, 'outer_wall_limit_seconds': 900,
        'official_runner': 'UnisolatedRunner with published hash checked; not bubblewrap',
        'environment': environment,
        'python_deviation': 'See environment snapshot for actual interpreter; upstream .python-version suggests 3.14 while pyproject permits >=3.12. NumPy is locked to 2.5.4.',
        'command': command, 'cwd': str(WORK), 'out': str(OUT),
        'data_download_cost_receipt': str(ROOT / 'prefetch_receipt.json'),
        'environment_cost_receipt': str(ROOT / 'environment_setup_receipt.json'),
        'test_exposure': 'Published official example and expected full-test outcome known before replay; no claim of fresh sealed scientific validation.',
    }
    write_json(prereg_path, prereg)
    start = time.time()
    mono = time.monotonic()
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    timed_out = False
    env = os.environ.copy()
    env['PYTHONDONTWRITEBYTECODE'] = '1'
    with (ROOT / 'official_replay.log').open('w') as stream:
        process = subprocess.Popen(command, cwd=WORK, env=env, stdout=stream,
                                   stderr=subprocess.STDOUT, start_new_session=True)
        write_json(ROOT / 'replay_running.json', {'identity': IDENTITY, 'pid': process.pid,
                                                 'start_unix': start, 'command': command})
        try:
            code = process.wait(timeout=900)
        except subprocess.TimeoutExpired:
            timed_out = True
            os.killpg(process.pid, signal.SIGTERM)
            try:
                code = process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                code = process.wait()
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    result_paths = sorted(str(p) for p in (OUT / 'runs').glob('*/result.json'))
    receipt = {
        'identity': IDENTITY, 'start_unix': start, 'end_unix': time.time(),
        'wall_seconds': time.monotonic() - mono,
        'user_cpu_seconds': after.ru_utime - before.ru_utime,
        'system_cpu_seconds': after.ru_stime - before.ru_stime,
        'maxrss_kib': after.ru_maxrss, 'returncode': code, 'timed_out': timed_out,
        'candidate_attempts': 1, 'llm_api_calls': 0, 'gradient_steps': 0,
        'result_paths': result_paths,
        'tracked_source_dirty_after': bool(subprocess.check_output(
            ['git', 'status', '--porcelain', '--untracked-files=no'], cwd=WORK, text=True)),
        'result_claim_pending_inspection': True,
    }
    write_json(receipt_path, receipt)
    print((ROOT / 'official_replay.log').read_text(), end='')
    print(json.dumps(receipt, indent=2))
    return code


if __name__ == '__main__':
    raise SystemExit(main())
