"""Build immutable-commit Kaggle tasks; no credentials or mutable source refs."""
import argparse
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
NEW = ROOT / 'qualification/hcsn_continuation_20261207'
PRIOR = ROOT / 'qualification/hcsn_rollover_audit_20261206'

TEMPLATE = r'''"""HeptaRuntime scientific task: sealed sources, separate phase processes."""
import concurrent.futures
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tarfile
import time
import traceback
import urllib.request

CONFIG = __CONFIG__
for key in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    os.environ[key] = '1'
BASE = Path('/kaggle/working') if Path('/kaggle/working').exists() else Path.cwd()
ROOT = BASE / CONFIG['task']
SOURCE = ROOT / 'source'
RESULTS = ROOT / 'results'
RESULTS.mkdir(parents=True, exist_ok=False)
started = time.perf_counter()
report = {'commit': CONFIG['commit'], 'task': CONFIG['task'], 'source_files': CONFIG['files'],
          'python': sys.version, 'platform': platform.platform(), 'phases': [],
          'cloud_provider_requested': 'kaggle', 'phases_change_source_or_select_test': False}

def write_report():
    (RESULTS/'RUN_MANIFEST.json').write_text(json.dumps(report, indent=2, allow_nan=False)+'\n')

def download(item):
    name, expected = item
    url = ('https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/'
           +CONFIG['commit']+'/'+name)
    req = urllib.request.Request(url, headers={'User-Agent': 'HeptaRuntime-frozen-research/1'})
    with urllib.request.urlopen(req, timeout=90) as response:
        data = response.read()
    if hashlib.sha256(data).hexdigest() != expected:
        raise ArithmeticError('download hash mismatch: '+name)
    path = SOURCE/name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return len(data)

def phase(label, args):
    began = time.perf_counter()
    command = [sys.executable]+[str(SOURCE/a[7:]) if a.startswith('source:') else
                              str(RESULTS/a[7:]) if a.startswith('result:') else a for a in args]
    print(json.dumps({'phase_start':label, 'command':command}), flush=True)
    with (RESULTS/(label+'.log')).open('w') as log:
        proc = subprocess.Popen(command, cwd=SOURCE, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True, bufsize=1)
        for line in proc.stdout:
            log.write(line)
            log.flush()
            print(line, end='', flush=True)
        code = proc.wait()
    record = {'label':label, 'command':command, 'exit_code':code,
              'seconds_including_process_start':time.perf_counter()-began}
    report['phases'].append(record)
    write_report()
    return code == 0

try:
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        report['downloaded_bytes'] = sum(pool.map(download, CONFIG['files'].items()))
    write_report()
    for item in CONFIG['phases']:
        needed = item.get('requires')
        if needed and not any(p['label']==needed and p['exit_code']==0 for p in report['phases']):
            report['phases'].append({'label':item['label'], 'skipped':True,
                                     'reason':'required phase failed: '+needed})
            write_report()
            continue
        phase(item['label'], item['args'])
except Exception:
    report['exception'] = traceback.format_exc()
    print(report['exception'], flush=True)
finally:
    report['wall_seconds'] = time.perf_counter()-started
    report['completed_all_phases'] = len(report['phases'])==len(CONFIG['phases']) and all(
        p.get('exit_code')==0 for p in report['phases'])
    report['result_files'] = {str(p.relative_to(RESULTS)):hashlib.sha256(p.read_bytes()).hexdigest()
                              for p in sorted(RESULTS.rglob('*'))
                              if p.is_file() and p.name!='RUN_MANIFEST.json'}
    write_report()
    artifact = BASE/CONFIG['artifact']
    with tarfile.open(artifact, 'w:gz') as archive:
        archive.add(RESULTS, arcname='results')
    print(json.dumps({'artifact':str(artifact), 'bytes':artifact.stat().st_size,
                      'sha256':hashlib.sha256(artifact.read_bytes()).hexdigest(),
                      'completed_all_phases':report['completed_all_phases']}), flush=True)
if not report['completed_all_phases']:
    raise SystemExit(1)
'''


def manifest(paths):
    return {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(set(paths))}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--commit', required=True)
    args = parser.parse_args()
    if len(args.commit) != 40 or any(c not in '0123456789abcdef' for c in args.commit):
        raise ValueError('an immutable lowercase commit SHA is required')
    paths = [ROOT/p for p in json.loads((PRIOR/'robustness_results/SOURCE_SEAL.json').read_text())['sha256']]
    paths += [PRIOR/'robustness_results/candidates.npz']
    paths += [PRIOR/'theory'/n for n in ('finite_flow_grad.py', 'finite_renewal.py', 'reset_operator.py')]
    paths += list((NEW/'renewal_accelerator').glob('*.py'))+[NEW/'renewal_accelerator/PROTOCOL.md']
    paths += [NEW/n for n in ('evaluate_raw_norm.py', 'EVALUATION_PROTOCOL.md', 'frozen_tables.npz', 'TABLES.json')]
    artifacts = NEW/'raw_norm_repair/artifacts'
    paths += [artifacts/n for n in json.loads((artifacts/'CANDIDATES_SEAL.json').read_text())['sha256']]
    paths += [artifacts/'CANDIDATES_SEAL.json', NEW/'raw_norm_repair/fit_raw_norm.py']
    prefix = 'source:qualification/hcsn_continuation_20261207/'
    jobs = [dict(task='hcsn37ba_norm_and_cuda_v1', artifact='hcsn37ba_norm_and_cuda_v1.tar.gz',
                 commit=args.commit, files=manifest(paths), phases=[
        dict(label='renewal_cuda', args=[prefix+'renewal_accelerator/qualify.py',
            '--reference-root', 'source:qualification/hcsn_rollover_audit_20261206/theory',
            '--output-dir', 'result:renewal_cuda', '--require-cuda']),
        dict(label='raw_norm_evaluation', args=[prefix+'evaluate_raw_norm.py', 'evaluate',
            '--output', 'result:raw_norm_evaluation'])])]
    moving = [p for p in (NEW/'moving_boundary_task').iterdir() if p.is_file()]
    phases = [dict(label='moving_'+p, args=[prefix+'moving_boundary_task/experiment.py',
               '--phase', p, '--output', 'result:moving_boundary'],
               **({'requires':'moving_'+prev} if prev else {}))
              for p, prev in (('qualify', None), ('fit', 'qualify'), ('evaluate', 'fit'))]
    phases.append(dict(label='moving_verify', requires='moving_evaluate',
                       args=[prefix+'moving_boundary_task/verify.py', '--output',
                             'result:moving_boundary', '--report', 'result:moving_boundary/VERIFICATION.json']))
    jobs.append(dict(task='hcsn37ba_moving_boundary_v1', artifact='hcsn37ba_moving_boundary_v1.tar.gz',
                     commit=args.commit, files=manifest(moving), phases=phases))
    for job in jobs:
        source = TEMPLATE.replace('__CONFIG__', repr(job))
        path = HERE/(job['task']+'.py')
        path.write_text(source)
        info = {**job, 'launcher_sha256':hashlib.sha256(source.encode()).hexdigest()}
        (HERE/(job['task']+'.json')).write_text(json.dumps(info, indent=2)+'\n')
        print(json.dumps({'task':job['task'], 'files':len(job['files']),
                          'launcher':str(path), 'sha256':info['launcher_sha256']}))


if __name__ == '__main__':
    main()
