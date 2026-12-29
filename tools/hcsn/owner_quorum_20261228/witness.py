"""Private per-session test witness. No user credential, socket, service or actuator."""
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
import fcntl
import json
import os
import re
import stat


def raw(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()


def tag(value):
    return sha256(raw(value)).hexdigest()


def need(x,why):
    if not x:
        raise ValueError(why)


def code(x):
    return type(x) is str and bool(re.fullmatch('[0-9a-f]{64}',x))


def record(p,session,ticket=None):
    need(code(session),'session')
    floor=dict(domain='power-deno-owner-v1',session=session,stream=p['stream'],seq=8,
               version=1,history=p['old'])
    if ticket is None:
        return floor
    need(code(ticket),'operation')
    return dict(domain=floor['domain'],session=session,stream=p['stream'],seq=9,version=2,
                predecessor=tag(floor),ticket=ticket,authorization=False,next=p['new'])


def request(p,session,ticket,challenge):
    return dict(candidate=record(p,session,ticket),challenge=challenge)


@contextmanager
def exclusive(path):
    fd=os.open(path,os.O_DIRECTORY|os.O_NOFOLLOW|os.O_RDONLY)
    try:
        st=os.fstat(fd)
        need(st.st_uid==os.geteuid() and stat.S_IMODE(st.st_mode)==0o700,'private directory')
        fcntl.flock(fd,fcntl.LOCK_EX)
        need(path.stat().st_ino==st.st_ino,'same directory')
        yield fd
    finally:
        os.close(fd)


def publish(folder,name,payload,fd,cut):
    tmp=folder/('.private-'+os.urandom(12).hex())
    b=raw(payload)
    with tmp.open('xb',buffering=0) as w:
        need(w.write(b[:len(b)//2])==len(b)//2,'first half')
        cut('partial')
        need(w.write(b[len(b)//2:])==len(b)-len(b)//2,'last half')
        os.fsync(w.fileno())
    cut('synced')
    os.link(tmp,folder/name)
    cut('linked')
    tmp.unlink()
    os.fsync(fd)
    cut('durable')


def enroll(folder,p,session):
    # Called only by a one-time research setup. Ordinary recovery has no enrollment path.
    folder.mkdir(mode=0o700)
    with exclusive(folder) as fd:
        publish(folder,'8.json',record(p,session),fd,lambda _:None)
    parent=os.open(folder.parent,os.O_RDONLY|os.O_DIRECTORY)
    try:
        os.fsync(parent)
    finally:
        os.close(parent)


def load(path):
    info=path.lstat()
    need(stat.S_ISREG(info.st_mode) and info.st_size<=8192,'regular record')
    blob=path.read_bytes()
    r=json.loads(blob)
    need(raw(r)==blob and isinstance(r,dict),'canonical')
    return r


def latest(folder,p,session,fd):
    floor=record(p,session)
    need(raw(load(folder/'8.json'))==raw(floor),'root')
    if not os.path.lexists(folder/'9.json'):
        return floor
    found=load(folder/'9.json')
    need(raw(record(p,session,found['ticket']))==raw(found),'invalid link')
    # The previous process may have exited after linking and before directory sync.
    os.fsync(fd)
    return found


def compare(folder,p,session,q,cut=lambda _:None):
    item=q['candidate']
    need(set(q)=={'candidate','challenge'} and code(q['challenge']),'request')
    need(raw(item)==raw(record(p,session,item['ticket'])),'wrong slot or target')
    with exclusive(folder) as fd:
        prior=latest(folder,p,session,fd)
        cut('locked')
        if prior['seq']==8:
            need(item['predecessor']==tag(prior),'predecessor')
            publish(folder,'9.json',item,fd,cut)
            result='stored'
        else:
            result='already' if raw(item)==raw(prior) else 'conflict'
        now=latest(folder,p,session,fd)
        need(raw(now)==raw(prior if result=='conflict' else item),'reread')
        return dict(status=result,session=session,challenge=q['challenge'],query=tag(q),
                    seq=now['seq'],tip=tag(now),ticket=now['ticket'],stream=p['stream'])


def erase_private(folder,p,session,tip):
    with exclusive(folder) as fd:
        need(tag(latest(folder,p,session,fd))==tip,'wrong session endpoint')
        need(set(os.listdir(folder))=={'8.json','9.json'},'unexpected files')
        for name in ('9.json','8.json'):
            (folder/name).unlink()
        os.fsync(fd)
        folder.rmdir()
    need(not folder.exists(),'directory not empty')
