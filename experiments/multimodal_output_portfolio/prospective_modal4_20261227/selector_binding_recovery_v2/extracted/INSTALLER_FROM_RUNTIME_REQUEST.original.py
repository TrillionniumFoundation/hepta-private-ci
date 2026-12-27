"""Install this byte-only receiver and exact controls from one original stdin."""
import base64
import hashlib
import json
import os
from pathlib import Path
import resource
import runpy
import sys


ROOT = Path('/home/qian-qi/HeptaRuntimeTasks/ndu-modal4-prospective-windows-29c21622-20261226-v2/root_checkpoint_transport_destination_v1')
STAGED = ROOT.parent / 'checkpoint_export_original'
ALLOWED = {
    ROOT / 'source/receive_checkpoint.py', ROOT / 'source/INSTALL_AND_RUN.py',
    ROOT / 'PLAN.json', Path(str(STAGED) + '.RECEIPT.json'),
    *(ROOT / ('normal_export/' + name + '.original.json')
      for name in ('REQUEST', 'START', 'STATUS', 'LOGS'))}


def need(value, message):
    if not value:
        raise ValueError(message)


def sync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def dirs(path):
    need(path.is_absolute() and all(not p.is_symlink() for p in (path, *path.parents)),
         'Absolute nonsymlink exact source path')
    missing = []
    p = path
    while not p.exists():
        missing.append(p)
        p = p.parent
    need(p.is_dir(), 'Existing directory parent')
    for p in reversed(missing):
        p.mkdir(mode=0o700, exist_ok=False)
        sync_dir(p.parent)
        sync_dir(p)


resource.setrlimit(resource.RLIMIT_CPU, (90, 120))
resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
resource.setrlimit(resource.RLIMIT_FSIZE, (64 << 20, 64 << 20))
need(len(sys.argv) == 4, 'Frozen stdin/source/plan identities')
raw = sys.stdin.buffer.read((128 << 10) + 1)
need(len(raw) <= 128 << 10 and hashlib.sha256(raw).hexdigest() == sys.argv[1],
     'Exact entire original installation stdin')
packet = json.loads(raw)
need(packet['schema'] == 'ndu.modal4.checkpoint-destination-install.v1'
     and len(packet['files']) == len(ALLOWED)
     and {Path(r['path']) for r in packet['files']} == ALLOWED,
     'Only eight fixed source/plan/original controls')
for row in packet['files']:
    p = Path(row['path'])
    data = base64.b64decode(row['base64'], validate=True)
    need(len(data) == row['bytes'] and hashlib.sha256(data).hexdigest() == row['sha256'],
         'Original member complete identity')
    dirs(p.parent)
    fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        view = memoryview(data)
        while view:
            n = os.write(fd, view)
            need(0 < n <= len(view), 'Progressing create-only control write')
            view = view[n:]
        os.fsync(fd)
    finally:
        os.close(fd)
    sync_dir(p.parent)
    need(p.read_bytes() == data and p.stat().st_nlink == 1, 'Whole installed original readback')
source = ROOT / 'source/receive_checkpoint.py'
plan = ROOT / 'PLAN.json'
need(hashlib.sha256(source.read_bytes()).hexdigest() == sys.argv[2]
     and hashlib.sha256(plan.read_bytes()).hexdigest() == sys.argv[3], 'Fixed receiver entry and plan')
sys.argv = [str(source), '--plan', str(plan), '--plan-sha256', sys.argv[3],
            '--source-sha256', sys.argv[2]]
runpy.run_path(str(source), run_name='__main__')
