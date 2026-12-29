"""Install explicit official CPU packages only in this task's private venv.

No model downloads. No system package modification. Save exact wheels and hashes.
"""

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import zipfile

root = Path(sys.argv[1]).resolve()
venv = Path(sys.executable).absolute().parent.parent
if venv != Path('/tmp/cell-rsi-torch-6b832395'):
    raise ValueError('task-private interpreter required')
if shutil.disk_usage(root).free < 25 * 1024**3:
    raise RuntimeError('DISK_RESERVE_REJECTED')
wheels = root / 'official_cpu_wheels'
wheels.mkdir(mode=0o700, exist_ok=False)
started = time.monotonic()
cmd = [sys.executable, '-m', 'pip', '--disable-pip-version-check', 'download',
       '--no-cache-dir', '--only-binary=:all:', '--timeout', '20', '--retries', '0',
       '--dest', str(wheels), '--index-url', 'https://pypi.org/simple',
       '--extra-index-url', 'https://download.pytorch.org/whl/cpu',
       'torch==2.5.1+cpu', 'numpy==2.1.3']
with (root / 'install_download.stdout.txt').open('xb') as out, \
        (root / 'install_download.stderr.txt').open('xb') as err:
    proc = subprocess.Popen(cmd, stdout=out, stderr=err)
    while proc.poll() is None:
        # Only this installer child may be stopped; never touches other jobs.
        if (time.monotonic() - started > 240 or
                sum(p.stat().st_size for p in wheels.iterdir() if p.is_file()) > 600 * 1024**2):
            proc.kill()
            proc.wait()
            raise RuntimeError('BOUNDED_DOWNLOAD_REJECTED')
        time.sleep(.25)
    if proc.returncode:
        raise RuntimeError('OFFICIAL_WHEEL_DOWNLOAD_FAILED')
manifest = {}
for path in sorted(wheels.iterdir()):
    if path.suffix != '.whl':
        raise ValueError('non-wheel download')
    with zipfile.ZipFile(path) as archive:
        expanded = sum(item.file_size for item in archive.infolist())
    manifest[path.name] = dict(bytes=path.stat().st_size, expanded_bytes=expanded,
                              sha256=hashlib.sha256(path.read_bytes()).hexdigest())
total = sum(row['bytes'] + row['expanded_bytes'] for row in manifest.values())
if total >= 2 * 1024**3 or shutil.disk_usage(root).free - total < 25 * 1024**3:
    raise RuntimeError('EXPANSION_BUDGET_REJECTED')
torch_rows = [(name, row) for name, row in manifest.items() if name.startswith('torch-')]
if len(torch_rows) != 1 or torch_rows[0][1]['sha256'] != '07d7c9e069123d5af08b0cf0013d74f680b2d8be7d9e2cf561a52c90c55d9409':
    raise ValueError('official CPU Torch wheel identity mismatch')
with (root / 'install_apply.stdout.txt').open('xb') as out, \
        (root / 'install_apply.stderr.txt').open('xb') as err:
    subprocess.run([sys.executable, '-m', 'pip', '--disable-pip-version-check', 'install',
                    '--no-index', '--no-cache-dir', '--no-compile', '--find-links', str(wheels),
                    'torch==2.5.1+cpu', 'numpy==2.1.3'], stdout=out, stderr=err,
                   check=True, timeout=180)
import numpy
import torch
report = dict(schema='hepta.stem-aliasing.private-cpu-install.v1',
    python=sys.version, torch=torch.__version__, numpy=numpy.__version__,
    cuda=torch.version.cuda, device='cpu', model_downloads=0,
    system_packages_modified=False, elapsed_seconds=time.monotonic() - started,
    downloaded_bytes=sum(r['bytes'] for r in manifest.values()),
    expanded_bytes=sum(r['expanded_bytes'] for r in manifest.values()),
    combined_budget_bytes=2 * 1024**3, free_disk_after_bytes=shutil.disk_usage(root).free,
    minimum_free_disk_bytes=25 * 1024**3, wheels=manifest)
if torch.version.cuda is not None:
    raise RuntimeError('CPU_BUILD_REQUIRED')
(root / 'official_cpu_install_receipt.json').write_text(json.dumps(report, indent=2, sort_keys=True) + '\n')
print(json.dumps(report, sort_keys=True))
