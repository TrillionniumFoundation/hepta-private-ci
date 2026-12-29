"""Bounded stdlib source/original preservation and one absolute closing clock."""
from pathlib import Path, PurePosixPath
import hashlib
import io
import json
import os
import signal
import stat
import time
import zipfile
import contract as R
from rational import require, projected


def pin(raw): return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def encoded(value):
    return json.dumps(projected(value),sort_keys=True,separators=(',',':'),ensure_ascii=True,
                      allow_nan=False).encode('ascii')+b'\n'
def decode(raw):
    def pairs(rows):
        out={}
        for k,v in rows:
            require(k not in out,'No duplicate JSON key'); out[k]=v
        return out
    return json.loads(raw,object_pairs_hook=pairs,
        parse_constant=lambda s:(_ for _ in ()).throw(ValueError('Nonfinite JSON '+s)))
def safe(name):
    require(type(name) is str and 0<len(name)<=512,'Finite source/output name')
    p=PurePosixPath(name)
    require(not p.is_absolute() and p.as_posix()==name and '..' not in p.parts
            and '\\' not in name and '\x00' not in name,'Canonical relative name')
    return p
def sync(path):
    fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:os.fsync(fd)
    finally:os.close(fd)
def directory(path):
    path.mkdir(mode=0o700,parents=False,exist_ok=False); sync(path.parent)
def signature(s):return (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns,s.st_mode,s.st_nlink)


class Budget:
    def __init__(self,start):
        self.start=start; self.end=None; self.expired=False; self.cancelled=False
        signal.signal(signal.SIGALRM,self.work_expired)
        signal.signal(signal.SIGXCPU,self.work_expired)
        signal.signal(signal.SIGINT,self.cancel); signal.signal(signal.SIGTERM,self.cancel)
        remaining=start+R.WORK-time.monotonic()
        if remaining<=0:self.work_expired()
        signal.setitimer(signal.ITIMER_REAL,remaining)
    def hard(self,*ignored):os._exit(124)
    def close(self):
        if self.end is None:self.end=min(self.start+R.TOTAL,time.monotonic()+R.CLOSE)
        signal.signal(signal.SIGALRM,self.hard)
        left=self.end-time.monotonic()
        if left<=0:self.hard()
        signal.setitimer(signal.ITIMER_REAL,left)
        return self.end
    def work_expired(self,*ignored):
        self.expired=True; self.close()
        raise TimeoutError('Fixed work deadline; noncatchable absolute close armed first')
    def cancel(self,*ignored):
        self.cancelled=True; self.close()
        raise InterruptedError('Requested cancellation; bounded preservation only')
    def guard(self):
        if self.end is not None:
            if time.monotonic()>=self.end:self.hard()
        elif time.monotonic()>=self.start+R.WORK:self.work_expired()


def read(path,cap,guard):
    guard(); require(path.is_absolute() and path.resolve(strict=True)==path,'Canonical non-symlink source file')
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        a=os.fstat(fd); require(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and a.st_size<=cap,
                              'Bounded single-link regular file')
        pieces=[]; size=0
        while True:
            guard(); piece=os.read(fd,min(65536,cap+1-size))
            if not piece:break
            pieces.append(piece);size+=len(piece);require(size<=cap,'Complete file byte cap')
        z=os.fstat(fd)
    finally:os.close(fd)
    raw=b''.join(pieces)
    require(signature(a)==signature(z) and len(raw)==a.st_size,'Full stable original EOF')
    return raw


def source(root,expected,guard):
    require(root.is_absolute() and root.resolve(strict=True)==root,'Canonical complete source root')
    mfraw=read(root/'SOURCE_MANIFEST.json',R.SOURCE_FILE_BYTES,guard)
    require(pin(mfraw)['sha256']==expected,'Exact root-selected frozen manifest')
    mf=decode(mfraw); require(type(mf) is dict and type(mf.get('files')) is dict
                           and len(mf['files'])+1<=R.SOURCE_FILES,'Fixed finite source namespace')
    actual=set()
    def visit(path):
        guard()
        with os.scandir(path) as entries:items=sorted(entries,key=lambda e:e.name)
        for entry in items:
            guard(); rel=Path(entry.path).relative_to(root).as_posix();safe(rel)
            info=entry.stat(follow_symlinks=False)
            if stat.S_ISDIR(info.st_mode):visit(Path(entry.path))
            else:
                require(stat.S_ISREG(info.st_mode) and info.st_nlink==1,'Only complete regular source payloads')
                actual.add(rel);require(len(actual)<=R.SOURCE_FILES,'Source file cap')
    visit(root)
    require(actual==set(mf['files'])|{'SOURCE_MANIFEST.json'},'All and only frozen source files')
    bodies={'SOURCE_MANIFEST.json':mfraw};total=len(mfraw)
    for name,expected_pin in sorted(mf['files'].items()):
        safe(name);raw=read(root/name,R.SOURCE_FILE_BYTES,guard)
        require(pin(raw)==expected_pin,'Complete source identity '+name)
        total+=len(raw);require(total<=R.SOURCE_BYTES,'Expanded source cap');bodies[name]=raw
    return bodies,{'manifest':pin(mfraw),'files':{k:pin(v) for k,v in bodies.items()},'bytes':total}


class Files:
    def __init__(self,root,guard):
        self.root=root;self.guard=guard;self.rows={};self.total=0;self.records=[]
        directory(root);directory(root/'records')
    def raw(self,name,raw):
        self.guard();safe(name);require(type(raw) is bytes and len(raw)<=R.RECORD_BYTES,'Full output member cap')
        require(name not in self.rows and len(self.rows)<R.OUTPUT_FILES,'New finite output file')
        self.total+=len(raw);require(self.total<=R.OUTPUT_BYTES,'Aggregate output byte cap')
        path=self.root/name;require(path.parent.is_dir() and path.parent.resolve()==path.parent,'Existing canonical output parent')
        fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        try:
            with os.fdopen(fd,'wb',closefd=False) as stream:
                require(stream.write(raw)==len(raw),'Complete original write');stream.flush();os.fsync(fd)
        finally:os.close(fd)
        self.guard();sync(path.parent)
        require(read(path,R.RECORD_BYTES,self.guard)==raw,'Every original full-byte durable readback')
        result={'name':name,**pin(raw)};self.rows[name]=result;return result
    def json(self,name,value):return self.raw(name,encoded(value))
    def keep(self,label,value):
        require(type(label) is str and len(label)<=160,'Finite original label')
        number=len(self.records)+1
        ack=self.json('records/%03d.original.json'%number,
                      {'sequence':number,'label':label,'value':value})
        row={'sequence':number,'label':label,**ack,'durable':True};self.records.append(row)
        return row
    def source_archive(self,bodies):
        out=io.BytesIO()
        with zipfile.ZipFile(out,'w',compression=zipfile.ZIP_STORED) as z:
            for name,raw in sorted(bodies.items()):
                self.guard();info=zipfile.ZipInfo(name,(2026,12,25,0,0,0));info.external_attr=0o100600<<16
                z.writestr(info,raw)
        return self.raw('SOURCE_ORIGINALS.zip',out.getvalue())


def archive(files,path,guard):
    guard();require(not path.exists(),'New complete archive only')
    members={};total=0
    actual={p.relative_to(files.root).as_posix() for p in files.root.rglob('*') if p.is_file()}
    require(actual==set(files.rows),'All output files fully read back before final archive')
    with path.open('xb') as f:
        with zipfile.ZipFile(f,'w',compression=zipfile.ZIP_STORED,allowZip64=False) as z:
            for name,wanted in sorted(files.rows.items()):
                guard();raw=read(files.root/name,R.RECORD_BYTES,guard)
                require(pin(raw)=={k:wanted[k] for k in ('bytes','sha256')},'Unchanged complete output member')
                total+=len(raw);require(total<=R.OUTPUT_BYTES,'Archive expanded cap')
                info=zipfile.ZipInfo(name,(2026,12,25,0,0,0));info.external_attr=0o100600<<16
                z.writestr(info,raw);members[name]=pin(raw)
                require(f.tell()<=R.ARCHIVE_BYTES,'Bounded stored archive')
        f.flush();os.fsync(f.fileno())
    guard();sync(path.parent);raw=read(path,R.ARCHIVE_BYTES,guard)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        require(not z.comment and len(z.infolist())==len(members)
                and set(z.namelist())==set(members),'Complete bounded archive namespace')
        for info in z.infolist():
            guard();body=z.read(info)
            require(pin(body)==members[info.filename],'Archive whole member SHA/CRC/EOF')
    return {'path':str(path),**pin(raw),'member_count':len(members),'expanded_bytes':total,
            'members':members,'passed':True}


def outside(path,value,guard):
    guard();raw=encoded(value);require(len(raw)<=R.RECORD_BYTES,'Bounded closing metadata')
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        with os.fdopen(fd,'wb',closefd=False) as f:
            require(f.write(raw)==len(raw),'Whole closing metadata');f.flush();os.fsync(fd)
    finally:os.close(fd)
    guard();sync(path.parent);require(read(path,R.RECORD_BYTES,guard)==raw,'Closing metadata full readback')
    return {'path':str(path),**pin(raw)}
