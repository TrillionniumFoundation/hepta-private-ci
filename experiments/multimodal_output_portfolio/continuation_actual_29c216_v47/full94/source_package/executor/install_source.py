"""Create-only small source installation; no candidate import or execution."""
from pathlib import Path
import ast
import base64
import hashlib
import io
import json
import os
import resource
import signal
import stat
import sys
import time
import zipfile

PARENT='0610c433831d16eb128b581d38ae58d8b969263bfae036583caecc84393f4c0f'


def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def sync(p):
    fd=os.open(p,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:os.fsync(fd)
    finally:os.close(fd)

def read(p,cap):
    if not p.is_absolute() or p.resolve()!=p or p.is_symlink():raise ValueError('Canonical original path')
    fd=os.open(p,os.O_RDONLY|os.O_CLOEXEC|os.O_NOFOLLOW)
    try:
        a=os.fstat(fd)
        if not stat.S_ISREG(a.st_mode) or a.st_nlink!=1 or not 0<=a.st_size<=cap:raise ValueError('Bounded single-link source')
        b=bytearray()
        while len(b)<=cap:
            c=os.read(fd,min(1<<20,cap+1-len(b)))
            if not c:break
            b.extend(c)
        z=os.fstat(fd)
    finally:os.close(fd)
    identity=lambda x:(x.st_dev,x.st_ino,x.st_size,x.st_mode,x.st_mtime_ns,x.st_ctime_ns)
    if identity(a)!=identity(z) or len(b)!=a.st_size:raise ValueError('Stable complete source through EOF')
    return bytes(b),identity(a)

def relative(n):
    p=Path(n)
    if not n or p.is_absolute() or '..' in p.parts or p.as_posix()!=n:raise ValueError('Exact relative source path')
    return p

def parent(root):
    raw,_=read(root/'SOURCE_MANIFEST.json',4<<20)
    if pin(raw)['sha256']!=PARENT:raise ValueError('Complete exact B R1 source manifest')
    files=json.loads(raw)['files'];saved={}
    if len(files)!=607:raise ValueError('All607 original B R1 source payloads')
    for n,w in files.items():
        raw,ident=read(root/relative(n),16<<20)
        if pin(raw)!=w:raise ValueError('Complete parent source identity: '+n)
        saved[n]={'pin':w,'stat':ident}
    return saved


def main():
    begun=time.monotonic();deadline=begun+240
    def stop(*unused):os._exit(124)
    signal.signal(signal.SIGALRM,stop);signal.signal(signal.SIGXCPU,stop)
    signal.setitimer(signal.ITIMER_REAL,max(.000001,deadline-time.monotonic()))
    resource.setrlimit(resource.RLIMIT_CPU,(200,220));resource.setrlimit(resource.RLIMIT_AS,(512<<20,512<<20))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    raw=sys.stdin.buffer.read((1<<20)+1)
    if len(raw)>1<<20:raise ValueError('Formal stdin complete packet <=1MiB')
    request=json.loads(raw)
    if set(request)!={'schema','target','parent_root','manifest_sha256','zip_pin','zip_base64'} or request['schema']!='ndu.ascii94.small-source-install.v1':
        raise ValueError('Exact fixed installation request')
    root=Path(request['target']);pr=Path(request['parent_root'])
    if not root.is_absolute() or root.resolve()!=root or root.exists() or root.name!='source':
        raise ValueError('New canonical source target')
    if not root.parent.exists():
        if not root.parent.parent.is_dir():raise ValueError('Authorized task directory has an existing parent')
        root.parent.mkdir(mode=0o700);sync(root.parent);sync(root.parent.parent)
    if root.parent.is_symlink() or not root.parent.is_dir():raise ValueError('Canonical task parent')
    before=parent(pr)
    archive=base64.b64decode(request['zip_base64'],validate=True)
    if len(archive)>768<<10 or pin(archive)!=request['zip_pin']:raise ValueError('Complete bounded source ZIP')
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        infos=z.infolist();names=[x.filename for x in infos]
        if (len(names)!=len(set(names)) or len(names)>769 or any(x.is_dir() or x.flag_bits&1
                or stat.S_ISLNK(x.external_attr>>16) or x.file_size>4<<20 for x in infos)
                or sum(x.file_size for x in infos)>8<<20):raise ValueError('Bounded regular full source ZIP')
        for n in names:relative(n)
        mf=z.read('SOURCE_MANIFEST.json')
        if pin(mf)['sha256']!=request['manifest_sha256']:raise ValueError('Whole frozen new manifest')
        files=json.loads(mf)['files']
        if set(names)!=set(files)|{'SOURCE_MANIFEST.json'}:raise ValueError('Full and only frozen source members')
        root.mkdir(mode=0o700);sync(root);sync(root.parent);ast_count=0
        for n in names:
            body=z.read(n);p=root/relative(n)
            wanted=pin(mf) if n=='SOURCE_MANIFEST.json' else files[n]
            if pin(body)!=wanted:raise ValueError('Original whole member through SHA/CRC/EOF: '+n)
            chain=[];d=p.parent
            while d!=root and not d.exists():chain.append(d);d=d.parent
            for d in reversed(chain):d.mkdir(mode=0o700);sync(d);sync(d.parent)
            with p.open('xb') as f:
                f.write(body);os.fchmod(f.fileno(),0o400);f.flush();os.fsync(f.fileno())
            sync(p.parent)
            again,_=read(p,4<<20)
            if again!=body:raise ValueError('Actual full installed source readback')
            if n.endswith('.py'):
                tree=ast.parse(body,filename=n);compile(tree,n,'exec',dont_inherit=True);ast_count+=1
    if {p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file()}!=set(names):
        raise ValueError('Complete final new namespace')
    if parent(pr)!=before:raise ValueError('Every original parent source word/stat unchanged')
    result={'passed':True,'source_manifest_sha256':request['manifest_sha256'],'installed_payloads':len(files),
        'complete_ZIP_members':len(names),'AST_only':ast_count,'parent_payloads_verified_before_after':607,
        'target':str(root),'parent_root':str(pr),'candidate_calls':0,'parent_sources_modified':False,
        'wall_seconds':time.monotonic()-begun}
    if time.monotonic()>=deadline:stop()
    print(json.dumps(result,sort_keys=True),flush=True)
    if time.monotonic()>=deadline:stop()
    os._exit(0)


if __name__=='__main__':main()
