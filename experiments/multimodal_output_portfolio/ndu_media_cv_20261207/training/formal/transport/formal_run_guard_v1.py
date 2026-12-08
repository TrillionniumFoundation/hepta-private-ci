"""At-most-once full-run launch for an immutable media-CV assignment."""
import argparse
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import subprocess
import sys
import tarfile
import time
import traceback

ROOT = Path('/home/qian-qi/HeptaRuntimeTasks/ndu-output-portfolio-456586c72ec9/sampled-media-cv-training-v1')
PYTHON = '/home/qian-qi/HeptaRuntimeTasks/ndu-portfolio-closure-20261207-65a7539481f0/observer-native-v3-venv/bin/python'
SOURCE = 'd78d883473beba7f40c20aaf62cef3aadf545094df0f68c4d4344a3a9cac4f09'
QUAL = '32ddcbfdeb6d391d27eb2c7d383b86740eb08dbc3d254e02dce61bb9f089543f'
PROTOCOL = '5aa0b2973f22db715c646c8c86bd1017fa6c8ff6f9d8fc4e34a12d32bb8914e4'

def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for b in iter(lambda: f.read(1048576), b''):
            h.update(b)
    return h.hexdigest()

def sync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)

def write(path, value):
    with Path(path).open('x') as f:
        json.dump(value, f, indent=2, sort_keys=True, allow_nan=False)
        f.write('\n'); f.flush(); os.fsync(f.fileno())
    sync_dir(Path(path).parent)

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--index', type=int, required=True); ap.add_argument('--assignment-sha256', required=True); a = ap.parse_args()
    assignment_path = ROOT / 'FORMAL_ASSIGNMENT.json'
    if sha(assignment_path) != a.assignment_sha256:
        raise ValueError('Immutable assignment pin differs')
    assignment = json.loads(assignment_path.read_bytes())
    if assignment['source_sha256'] != SOURCE or assignment['qualification_sha256'] != QUAL or assignment['protocol_sha256'] != PROTOCOL or assignment['host'] != 'rog' or assignment['total_runs'] != 8:
        raise ValueError('Unregistered formal assignment')
    if not 0 <= a.index < 8:
        raise ValueError('Index outside full eight-run population')
    row = assignment['runs'][a.index]
    if row['index'] != a.index or row['updates'] != 32 or row['requests'] != 160:
        raise ValueError('Changed complete-run allocation')
    canonical = {'role': 'TRAIN', 'source_sha256': SOURCE, 'protocol_sha256': PROTOCOL, 'qualification_sha256': QUAL,
        'assignment_sha256': a.assignment_sha256, 'run': row, 'runtime': assignment['runtime'],
        'prior_cv_analysis_sha256': '37ca117114a7be04fc648554fb7b65f1829a2baf0a834c78657e785948ad2a5c'}
    identity = hashlib.sha256(json.dumps(canonical, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()
    claims = ROOT / 'TRAIN_CLAIMS'; claims.mkdir(exist_ok=True); sync_dir(ROOT)
    claim = claims / (f'run-{a.index:02d}-' + identity)
    try:
        claim.mkdir()
    except FileExistsError:
        print(json.dumps({'status': 'existing_immutable_claim', 'canonical_sha256': identity, 'scientific_completion_not_inferred': True})); return 75
    sync_dir(claims)
    write(claim / 'CLAIM.json', {'canonical': canonical, 'canonical_sha256': identity,
        'semantics': 'at-most-once child launch per immutable claim directory; a crash may consume a claim without launching'})
    parent = ROOT / 'TRAIN'; parent.mkdir(exist_ok=True)
    folder = parent / f'run-{a.index:02d}'; folder.mkdir()
    started = time.perf_counter()
    report = {'schema': 'hepta.media-cv-formal-run-envelope.v1', 'canonical_sha256': identity, 'assigned_run_id': row['run_id'],
        'source_sha256': SOURCE, 'qualification_sha256': QUAL, 'host': 'rog', 'platform': platform.platform(),
        'start_utc': dt.datetime.now(dt.timezone.utc).isoformat(), 'science_launched': False, 'scientific_success': False}
    child = None
    try:
        cgroup = next(x.split(':', 2)[2] for x in Path('/proc/self/cgroup').read_text().splitlines() if x.startswith('0::'))
        cg = Path('/sys/fs/cgroup') / cgroup.lstrip('/'); cpu_max = (cg / 'cpu.max').read_text().split(); memory = (cg / 'memory.max').read_text().strip()
        if cpu_max[0] == 'max' or int(cpu_max[0]) / int(cpu_max[1]) > 1 or memory == 'max' or int(memory) > 4294967296:
            raise ValueError('Actual resource limits exceed admission')
        report['actual_limits'] = {'cgroup': cgroup, 'cpu_max': cpu_max, 'memory_max': memory, 'nice': os.getpriority(os.PRIO_PROCESS, 0)}
        verified = json.loads((ROOT / 'qualification-cpu-v1-independent-retention/VERIFIED.json').read_bytes())
        if verified['success'] is not True or verified['qualification_sha256'] != QUAL or verified['actual_requests'] != 274:
            raise ValueError('Complete independently retained qualification missing')
        q = ROOT / 'qualification-cpu-v1/scientific_result/QUALIFIED.json'
        if sha(q) != QUAL or sha(ROOT / 'source/SOURCE_MANIFEST.json') != SOURCE:
            raise ValueError('Qualification or source pin differs')
        source = json.loads((ROOT / 'source/SOURCE_MANIFEST.json').read_bytes())
        for path, pin in source['files'].items():
            if sha(ROOT / 'source' / path) != pin:
                raise ValueError('Scientific file differs: ' + path)
        inputs = ROOT / 'qualification-cpu-v1/inputs'
        cmd = [PYTHON, '-B', '-m', 'experiments.multimodal_output_portfolio.joint_hepta_20261029.sampled_media_cv_training_entry_v5', 'train',
            '--source-manifest', str(ROOT / 'source/SOURCE_MANIFEST.json'), '--source-sha256', SOURCE,
            '--checkpoint-manifest', str(inputs / 'ancestors/CHECKPOINTS.json'), '--prior-cv-analysis', str(inputs / 'CV_ANALYSIS.json'),
            '--qualification', str(q), '--qualification-sha256', QUAL, '--run-id', row['run_id'], '--output', str(folder / 'scientific_result')]
        report['command'] = cmd; write(claim / 'ADMISSION.json', report)
        env = dict(os.environ, OMP_NUM_THREADS='1', MKL_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1', PYTHONDONTWRITEBYTECODE='1', PYTHONUNBUFFERED='1', PYTHONPATH=str(ROOT / 'source'))
        with (folder / 'STDOUT.log').open('xb') as stdout, (folder / 'STDERR.log').open('xb') as stderr:
            child = subprocess.Popen(cmd, cwd=ROOT / 'source', env=env, stdout=stdout, stderr=stderr)
            report['science_launched'] = True; report['child_pid'] = child.pid
            report['returncode'] = child.wait(timeout=1200)
        result_path = folder / 'scientific_result/RESULTS.json'
        if result_path.exists():
            result = json.loads(result_path.read_bytes()); report['scientific_result_sha256'] = sha(result_path)
            report['scientific_result'] = result
            report['scientific_success'] = report['returncode'] == 0 and result['assigned_run_ids'] == [row['run_id']] and result['completed_runs'] == 1 and all(r['status'] == 'complete' and r['completed_updates'] == 32 and r['returned_requests'] == 160 and r['frozen_critics_unchanged'] is True for r in result['runs'])
    except BaseException as exc:
        report['failure'] = {'exception': type(exc).__name__, 'message': str(exc), 'traceback': traceback.format_exc()}
        if child is not None and child.poll() is None:
            child.terminate()
            try:
                child.wait(timeout=5)
            except subprocess.TimeoutExpired:
                child.kill(); child.wait()
    report['stop_utc'] = dt.datetime.now(dt.timezone.utc).isoformat(); report['wall_seconds'] = time.perf_counter() - started
    usage = resource.getrusage(resource.RUSAGE_CHILDREN); report['child_peak_rss_kib'] = usage.ru_maxrss; report['child_cpu_seconds'] = usage.ru_utime + usage.ru_stime
    write(folder / 'ENVELOPE.json', report)
    files = []
    for p in sorted(folder.rglob('*')):
        if p.is_symlink():
            raise ValueError('Unexpected output symlink')
        if p.is_file():
            files.append({'path': p.relative_to(folder).as_posix(), 'bytes': p.stat().st_size, 'sha256': sha(p)})
    write(folder / 'ALL_FILES.json', {'schema': 'hepta.complete-retained-file-inventory.v1', 'files': files})
    archive = parent / f'run-{a.index:02d}.tar.gz'
    with tarfile.open(archive, 'x:gz', compresslevel=1) as tf:
        tf.add(folder, arcname='run'); tf.add(claim, arcname='claim')
    receipt = {'schema': 'hepta.media-cv-formal-run-retention.v1', 'index': a.index, 'run_id': row['run_id'],
        'scientific_success': report['scientific_success'], 'archive': str(archive), 'archive_bytes': archive.stat().st_size, 'archive_sha256': sha(archive),
        'inventoried_files': len(files), 'scientific_result_sha256': report.get('scientific_result_sha256'), 'source_sha256': SOURCE,
        'qualification_sha256': QUAL, 'wall_seconds': report['wall_seconds'], 'child_peak_rss_kib': report['child_peak_rss_kib'], 'independent_archive_readback_pending': True}
    write(parent / f'run-{a.index:02d}.RETENTION.json', receipt); print(json.dumps(receipt), flush=True)
    return 0 if report['scientific_success'] else 1

if __name__ == '__main__':
    sys.exit(main())
