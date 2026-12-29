"""Publish the exact sealed archival frame in private research storage. No journal append or effects."""
GAP='b1ed10a14641ee6c9c04f9d0ab79f6860708c6460492df83f4e688d16e1c7990'
from hashlib import sha256
import json
import os
import fcntl
import importlib.util
from pathlib import Path
import signal
import sys
import time


def checked(ok):
    if not ok:
        raise ValueError('unconfirmed state')


def exposure(module):
    raw=module.read_bytes()
    checked(sha256(raw).hexdigest()==GAP)
    ns={}
    exec(compile(raw,'<archive reader>','exec'),ns)
    return ns['classify']


def fsync_folder(folder):
    fd=os.open(folder,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def freeze(label,stop):
    if label==stop:
        print('barrier '+label,flush=True)
        if sys.stdin.readline()!='continue\n':
            raise ValueError('stopped by harness')


def promote(folder,name,payload,kind,stop):
    temporary=folder/('.prepare-'+os.urandom(10).hex())
    with temporary.open('xb',buffering=0) as f:
        head=len(payload)//2
        checked(f.write(payload[:head])==head)
        freeze(kind+'-partial',stop)
        checked(f.write(payload[head:])==len(payload)-head)
        os.fsync(f.fileno())
    freeze(kind+'-synced',stop)
    os.link(temporary,folder/name)
    freeze(kind+'-linked',stop)
    temporary.unlink()
    fsync_folder(folder)
    freeze(kind+'-published',stop)


def finish(root,classify,stop):
    trusted=root/'trusted'
    store=root/'actual'
    with (trusted/'writer.lock').open('r+b') as guard:
        if stop=='race':
            freeze('race','race')
        try:
            fcntl.flock(guard,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            print('busy',flush=True)
            return 75
        if stop=='race':
            freeze('winner','winner')
        freeze('acquired',stop)
        state=(trusted/'pending').read_bytes()
        ext=json.loads(state)
        status=classify(store,ext)
        completed=trusted/'closed'
        if status['action']=='pending_without_commit':
            checked(not os.path.lexists(completed))
            print('repeat-required',flush=True)
            return 76
        image=(store/'9.intent').read_bytes()[608:]
        checked(sha256(image).hexdigest()==status['expected_witness'])
        content=b'OWNER-PROBE-V1'+sha256(state).digest()+b''.join(bytes.fromhex(status[k]) for k
                     in ('expected_witness','expected_segment','expected_checkpoint'))
        if os.path.lexists(completed):
            checked(status['action']=='exact_existing_link' and not completed.is_symlink()
                    and completed.read_bytes()==content)
            fsync_folder(trusted)
            print('finished-before',flush=True)
            return 0
        restored=status['action']=='exact_pending_link'
        if restored:
            promote(store,'9.frame',image,'frame',stop)
        # A link can have survived a process crash before the directory sync.
        # Sync an already existing exact link before publishing any external confirmation.
        fsync_folder(store)
        checked(classify(store,ext)['action']=='exact_existing_link')
        checked((trusted/'pending').read_bytes()==state)
        promote(trusted,'closed',content,'close',stop)
        checked(completed.read_bytes()==content)
        print('linked' if restored else 'confirmed',flush=True)
        return 0


if __name__=='__main__':
    try:
        sys.exit(finish(Path(sys.argv[1]),exposure(Path(sys.argv[2])),sys.argv[3]))
    except (OSError,KeyError,ValueError,TypeError):
        print('unconfirmed',flush=True)
        sys.exit(3)
