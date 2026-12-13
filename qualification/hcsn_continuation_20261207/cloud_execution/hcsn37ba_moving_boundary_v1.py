"""HeptaRuntime scientific task: sealed sources, separate phase processes."""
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

CONFIG = {'task': 'hcsn37ba_moving_boundary_v1', 'artifact': 'hcsn37ba_moving_boundary_v1.tar.gz', 'commit': 'a08686e0fe104df0f1007c0802e4932c4e32eca1', 'files': {'qualification/hcsn_continuation_20261207/moving_boundary_task/DEVELOPMENT.md': '0709ec6498791823ec336fd08f1177531c9141406dbb5ef58cf90cb47c955e19', 'qualification/hcsn_continuation_20261207/moving_boundary_task/GEOMETRY.json': '5e05fc0982b0cf34d9c0a443c6b0e2e51262c95ce9aac01eedac009bee1aa9b1', 'qualification/hcsn_continuation_20261207/moving_boundary_task/PROTOCOL.md': '4fcd4a89e5d196f9e0e788f0b6e35179d9d0a20e12a08be9c83eb6008add52d8', 'qualification/hcsn_continuation_20261207/moving_boundary_task/common.py': '936556d7e0b98339b7a4517a830e8e7691cfce3afce30daae7ae2fb681573747', 'qualification/hcsn_continuation_20261207/moving_boundary_task/experiment.py': '14e71789112127f9541430a2974becf7cb32ad28b3c4991fea507654c433b925', 'qualification/hcsn_continuation_20261207/moving_boundary_task/geometry.npz': 'ef269b1af65d381b9471a59d25712c07478d3bc70ab553ef46c34c8fbe0af1a7', 'qualification/hcsn_continuation_20261207/moving_boundary_task/model.py': 'b647e64307c545197bc5ce32c0d48fce6e2df900aacb5b7f23e296a1a3b0c353', 'qualification/hcsn_continuation_20261207/moving_boundary_task/qualify.py': 'db5fa386b4f03fe12bff2bfdb2f78f21571e2dc3e2c32e1f58c91bc879d82f78', 'qualification/hcsn_continuation_20261207/moving_boundary_task/verify.py': '9efc0e433af4d717e61e19dad11a432cbbf93e24dd65e8ae18ac655341e7b383'}, 'phases': [{'label': 'moving_qualify', 'args': ['source:qualification/hcsn_continuation_20261207/moving_boundary_task/experiment.py', '--phase', 'qualify', '--output', 'result:moving_boundary']}, {'label': 'moving_fit', 'args': ['source:qualification/hcsn_continuation_20261207/moving_boundary_task/experiment.py', '--phase', 'fit', '--output', 'result:moving_boundary'], 'requires': 'moving_qualify'}, {'label': 'moving_evaluate', 'args': ['source:qualification/hcsn_continuation_20261207/moving_boundary_task/experiment.py', '--phase', 'evaluate', '--output', 'result:moving_boundary'], 'requires': 'moving_fit'}, {'label': 'moving_verify', 'requires': 'moving_evaluate', 'args': ['source:qualification/hcsn_continuation_20261207/moving_boundary_task/verify.py', '--output', 'result:moving_boundary', '--report', 'result:moving_boundary/VERIFICATION.json']}]}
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
