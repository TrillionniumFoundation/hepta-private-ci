"""Bounded create-only host execution and complete original-file retention."""
import ast
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import signal
import time
import zipfile
from finite_io import pairs,reject

ROOT=Path('/home/qian-qi/HeptaRuntimeTasks/ndu-bellman-gap-finite-29c21622-v1')
MAX_FILE=4<<20
MAX_TOTAL=32<<20


def pin(raw):
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


def plain(value):
    return (json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False)+'\n').encode()


class Budget:
    def __init__(self):
        self.start=time.monotonic();self.work=self.start+120;self.final=self.start+180;self.closing=False
        self.cpu_start=time.process_time()
        for which,value in ((resource.RLIMIT_AS,(256<<20,256<<20)),
                (resource.RLIMIT_CPU,(90,120)),(resource.RLIMIT_FSIZE,(MAX_FILE,MAX_FILE)),
                (resource.RLIMIT_NOFILE,(64,64)),(resource.RLIMIT_CORE,(0,0))):
            resource.setrlimit(which,value)
        allowed=os.sched_getaffinity(0);os.sched_setaffinity(0,{min(allowed)})
        if os.nice(0)<15:
            os.nice(15-os.nice(0))
        def expire(signum,frame):
            if self.closing:
                os._exit(124)
            raise TimeoutError('Finite Bellman work deadline')
        signal.signal(signal.SIGALRM,expire);signal.signal(signal.SIGXCPU,expire)
        signal.setitimer(signal.ITIMER_REAL,120)

    def check(self):
        if time.monotonic()>=(self.final if self.closing else self.work):
            raise TimeoutError('Finite bounded phase expired')

    def close(self):
        if not self.closing:
            self.closing=True
            signal.setitimer(signal.ITIMER_REAL,max(.001,min(60,self.final-time.monotonic())))

    def record(self):
        return {'wall_seconds':time.monotonic()-self.start,'cpu_seconds':time.process_time()-self.cpu_start,
                'CPU_limit':[90,120],'AS_limit':256<<20,'FSIZE_limit':MAX_FILE,'NOFILE_limit':64,
                'CORE_limit':0,'total_write_limit':MAX_TOTAL,'archive_limit':MAX_FILE,'close_seconds':60,
                'affinity':sorted(os.sched_getaffinity(0)),'nice':os.nice(0),'work_seconds':120,
                'absolute_seconds':180,'closing':self.closing,'actual_runtime_host':'rog',
                'cloud_runtime_attestation':None}


def source_check(package,expected):
    raw=(package/'SOURCE_MANIFEST.json').read_bytes()
    if len(raw)>MAX_FILE or type(expected) is not str or hashlib.sha256(raw).hexdigest()!=expected:
        raise ValueError('Frozen source manifest identity')
    manifest=json.loads(raw,object_pairs_hook=pairs,parse_float=reject,parse_constant=reject);files=manifest['files']
    if type(files) is not dict or not 1<=len(files)<=32:
        raise ValueError('Finite source payload set')
    for name,want in files.items():
        if (type(name) is not str or name.startswith('/') or '\\' in name or
                any(p in ('','.','..') for p in name.split('/')) or len(name.encode())>192 or
                len(name.split('/'))>6 or type(want) is not dict or set(want)!={'bytes','sha256'} or
                type(want['bytes']) is not int or not 0<=want['bytes']<=MAX_FILE or
                type(want['sha256']) is not str or len(want['sha256'])!=64 or
                any(c not in '0123456789abcdef' for c in want['sha256'])):
            raise ValueError('Exact source member name and byte pin')
    if sum(v['bytes'] for v in files.values())+len(raw)>MAX_FILE:
        raise ValueError('Complete expanded source cap')
    for path in package.rglob('*'):
        if path.is_symlink() or not (path.is_file() or path.is_dir()):
            raise ValueError('No symbolic or special source tree entries')
    actual={str(p.relative_to(package)) for p in package.rglob('*') if p.is_file()}
    if actual!=set(files)|{'SOURCE_MANIFEST.json'}:
        raise ValueError('Complete source file set')
    complete=dict(files);complete['SOURCE_MANIFEST.json']=pin(raw)
    for name,want in complete.items():
        path=package/name
        st=path.stat()
        if path.is_symlink() or not path.is_file() or st.st_nlink!=1 or st.st_uid!=os.geteuid() or pin(path.read_bytes())!=want:
            raise ValueError('Full source pin '+name)
        if name.endswith('.py'):
            ast.parse(path.read_bytes(),filename=name)
    return {'manifest':pin(raw),'files':files,'complete':True}


class Writer:
    def __init__(self,directory,budget):
        self.root=directory;self.budget=budget;self.total=0;self.files={}
        directory.mkdir(mode=0o700,parents=False,exist_ok=False)
        self.sync(directory.parent)

    @staticmethod
    def sync(path):
        fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(fd)
        finally:os.close(fd)

    def raw(self,name,raw):
        self.budget.check()
        if type(raw) is not bytes or len(raw)>MAX_FILE or self.total+len(raw)>MAX_TOTAL:
            raise ValueError('Complete artifact capacity')
        if '/' in name or name in self.files or not name or name.startswith('.'):
            raise ValueError('Unique flat output name')
        self.total+=len(raw)
        path=self.root/name;fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        try:
            pending=memoryview(raw)
            while pending:
                count=os.write(fd,pending)
                if count<=0:raise OSError('Zero-length durable write')
                pending=pending[count:]
            os.fsync(fd)
        finally:os.close(fd)
        self.sync(self.root)
        if path.read_bytes()!=raw:
            raise ValueError('Full durable write/readback mismatch')
        self.files[name]=pin(raw)
        return self.files[name]

    def archive(self):
        self.budget.check()
        index=plain({'schema':'ndu.finite-bellman.file-index.v1','files':dict(self.files)})
        self.raw('FILE_INDEX.json',index)
        data=io.BytesIO()
        with zipfile.ZipFile(data,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=1) as z:
            for name,want in self.files.items():
                self.budget.check();raw=(self.root/name).read_bytes()
                if pin(raw)!=want:raise ValueError('Archive source changed')
                z.writestr(name,raw)
        raw=data.getvalue()
        if len(raw)>MAX_FILE:raise ValueError('Complete archive exceeds one file cap')
        return self.raw('ORIGINALS.zip',raw)


def archive_read(path,expected):
    raw=path.read_bytes()
    if len(raw)>MAX_FILE or hashlib.sha256(raw).hexdigest()!=expected:
        raise ValueError('Complete archive identity')
    files={}
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        if len(z.namelist())!=len(set(z.namelist())) or not 1<=len(z.namelist())<=96:
            raise ValueError('Exact finite archive membership')
        if sum(x.file_size for x in z.infolist())>MAX_TOTAL:
            raise ValueError('Expanded archive capacity')
        for info in z.infolist():
            if '/' in info.filename or info.file_size>MAX_FILE or info.is_dir():
                raise ValueError('Flat bounded regular artifact')
            files[info.filename]=z.read(info)
        if z.testzip() is not None:raise ValueError('Whole archive CRC')
    index=json.loads(files['FILE_INDEX.json'],object_pairs_hook=pairs,parse_float=reject,parse_constant=reject)
    if type(index) is not dict or set(index)!={'schema','files'} or type(index['files']) is not dict or index['schema']!='ndu.finite-bellman.file-index.v1' or set(index['files'])!=set(files)-{'FILE_INDEX.json'}:
        raise ValueError('Complete output index')
    for name,want in index['files'].items():
        if type(want) is not dict or set(want)!={'bytes','sha256'} or type(want['bytes']) is not int or type(want['sha256']) is not str or pin(files[name])!=want:
            raise ValueError('Every complete archived original with strict byte-pin types')
    return files
