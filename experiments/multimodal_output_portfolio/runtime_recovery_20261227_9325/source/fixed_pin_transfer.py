"""Fixed-pin desktop-to-ROG transfer using the pre-existing strict SSH alias.

No discovery, authentication changes, retries, model calls, or remote deletion.
The caller supplies only exact previously recorded path/size/SHA descriptors.
"""
import hashlib
import json
import os
from pathlib import Path
import shlex
import stat
import subprocess
import sys
import time


SENDER = r'''
import hashlib,json,os,stat,sys
from pathlib import Path
records=json.load(sys.stdin)
allowed=(Path('/home/qian-qi/HeptaRuntimeTasks/ndu-modal4-prospective-windows-29c21622-20261226-v2'),Path('/home/qian-qi/HeptaRuntimeTasks/ndu-prospective-cpu28-encoder-29c21622-v1'),Path('/home/qian-qi/HeptaRuntimeTasks/ndu-prospective-cpu28-recovery-93254713-v1'))
def ident(s):return (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
def open_regular(path):
 p=Path(path)
 assert p.is_absolute() and '..' not in p.parts and any(p.is_relative_to(root) for root in allowed)
 fd=os.open('/',os.O_RDONLY|os.O_DIRECTORY)
 try:
  for part in p.parts[1:-1]:
   nxt=os.open(part,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=fd);os.close(fd);fd=nxt
  f=os.open(p.name,os.O_RDONLY|os.O_NOFOLLOW,dir_fd=fd)
  return fd,f,p.name
 except BaseException:os.close(fd);raise
assert 1<=len(records)<=128 and sum(r['bytes'] for r in records)<=4<<30
for r in records:
 assert set(r)=={'path','bytes','sha256'} and type(r['bytes']) is int and 0<=r['bytes']<=3<<30
 directory,fd,name=open_regular(r['path'])
 try:
  before=os.fstat(fd)
  assert stat.S_ISREG(before.st_mode) and before.st_nlink==1 and before.st_size==r['bytes']
  assert ident(os.stat(name,dir_fd=directory,follow_symlinks=False))==ident(before)
  for send in (False,True):
   os.lseek(fd,0,os.SEEK_SET);h=hashlib.sha256();count=0
   while True:
    b=os.read(fd,1<<20)
    if not b:break
    count+=len(b);assert count<=r['bytes'];h.update(b)
    if send:sys.stdout.buffer.write(b)
   assert count==r['bytes'] and h.hexdigest()==r['sha256']
   assert ident(os.fstat(fd))==ident(before)==ident(os.stat(name,dir_fd=directory,follow_symlinks=False))
  sys.stdout.buffer.flush()
 finally:os.close(fd);os.close(directory)
'''


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def write_new(path, raw):
    with Path(path).open('xb') as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())


def main():
    spec = json.load(sys.stdin)
    root = Path(spec['destination_root'])
    allowed = Path('/home/qian-qi/work/ndu-modal4-prospective-evaluator-93254713-recovery-v1')
    assert root.is_relative_to(allowed) and root != allowed
    assert root.is_absolute() and root.resolve() == root
    assert all(not p.is_symlink() for p in (root, *root.parents))
    records = spec['files']
    assert 1 <= len(records) <= 128 and len({r['name'] for r in records}) == len(records)
    assert sum(r['source']['bytes'] for r in records) <= 4 << 30
    for r in records:
        name = Path(r['name'])
        assert not name.is_absolute() and '..' not in name.parts and name.parts
        assert set(r) == {'name', 'source'}
    root.mkdir(mode=0o700, exist_ok=False)
    write_new(root / 'TRANSFER_REQUEST.original.json', canonical(spec))
    command = ['/usr/bin/ssh', '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes',
               '-o', 'ConnectTimeout=5', 'desktop-ts',
               shlex.join(['/usr/bin/python3', '-I', '-B', '-c', SENDER])]
    started = time.monotonic()
    completed = []
    with (root / 'SSH_STDERR.original').open('xb') as err:
        child = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=err)
        try:
            child.stdin.write(canonical([r['source'] for r in records]))
            child.stdin.close()
            for item in records:
                destination = root / item['name']
                destination.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                partial = destination.with_name(destination.name + '.PARTIAL')
                remaining = item['source']['bytes']
                h = hashlib.sha256()
                with partial.open('xb') as out:
                    while remaining:
                        b = child.stdout.read(min(1 << 20, remaining))
                        if not b:
                            raise ValueError('Premature EOF; retained transferred prefix')
                        out.write(b)
                        h.update(b)
                        remaining -= len(b)
                    out.flush()
                    os.fsync(out.fileno())
                assert h.hexdigest() == item['source']['sha256'], 'Complete transferred SHA identity'
                completed.append((partial, destination, item))
            assert child.stdout.read(1) == b'', 'No undeclared trailing bytes'
            code = child.wait(timeout=30)
            assert code == 0, 'Sender must validate final path identity and exit successfully'
            assert os.fstat(err.fileno()).st_size <= 1 << 20
            # link() creates only a previously absent final name; unlink restores
            # the required single-link identity before any consumer can run.
            accepted = []
            for partial, destination, item in completed:
                os.link(partial, destination, follow_symlinks=False)
                partial.unlink()
                st = destination.lstat()
                assert stat.S_ISREG(st.st_mode) and st.st_nlink == 1
                h = hashlib.sha256()
                with destination.open('rb') as f:
                    while True:
                        b = f.read(1 << 20)
                        if not b:
                            break
                        h.update(b)
                assert st.st_size == item['source']['bytes'] and h.hexdigest() == item['source']['sha256']
                accepted.append({'name': item['name'], 'source': item['source'],
                                 'destination': {'path': str(destination), 'bytes': st.st_size,
                                                 'sha256': h.hexdigest()}})
            result = {'schema': 'ndu.fixed-pin.desktop-rog-transfer.v1', 'passed': True,
                      'source_host': 'desktop', 'destination_host': 'rog',
                      'ssh_hostkey_policy': 'pre-existing StrictHostKeyChecking=yes',
                      'files': accepted, 'bytes': sum(x['source']['bytes'] for x in records),
                      'scientific_calls': 0, 'automatic_retry': False,
                      'classification': spec['classification'],
                      'normal_job': os.environ.get('HEPTA_RUNTIME_JOB_ID'),
                      'wall_seconds': time.monotonic() - started}
            write_new(root / 'TRANSFER_RESULT.json', canonical(result))
            print(json.dumps(result, sort_keys=True, separators=(',', ':')))
        finally:
            if child.poll() is None:
                child.kill()
                child.wait(timeout=10)
            err.flush()
            os.fsync(err.fileno())


if __name__ == '__main__':
    main()

