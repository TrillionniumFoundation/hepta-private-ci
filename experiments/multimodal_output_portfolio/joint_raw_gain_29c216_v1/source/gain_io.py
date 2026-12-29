"""Bounded, create-only files and complete archives; stdlib only."""
import hashlib,json,os,stat,zipfile
from pathlib import Path,PurePosixPath

def sha(data):return hashlib.sha256(data).hexdigest()
def pin(data):return {'bytes':len(data),'sha256':sha(data)}

def relative(name):
    if type(name) is not str or not name or '\\' in name:raise ValueError('POSIX relative path')
    p=PurePosixPath(name)
    if p.is_absolute() or str(p)!=name or any(v in ('','..','.') for v in p.parts):
        raise ValueError('Canonical relative path')
    return name

def digest(value):
    if type(value) is not str or len(value)!=64 or any(c not in '0123456789abcdef' for c in value):
        raise ValueError('Complete SHA256')
    return value

def json_bytes(value):
    return (json.dumps(value,ensure_ascii=True,sort_keys=True,indent=2,allow_nan=False)+'\n').encode('ascii')

def sync_directory(path):
    fd=os.open(str(path),os.O_RDONLY|os.O_DIRECTORY|os.O_CLOEXEC|os.O_NOFOLLOW)
    try:os.fsync(fd)
    finally:os.close(fd)

def directory(path,*,exclusive=False):
    path=Path(path)
    if path.exists() or path.is_symlink():
        if exclusive or path.is_symlink() or not path.is_dir():raise FileExistsError(str(path))
        return path
    if not path.parent.exists():directory(path.parent)
    os.mkdir(path,0o700);sync_directory(path);sync_directory(path.parent)
    return path

def read_file(path,maximum,expected=None):
    path=Path(path);fd=os.open(path,os.O_RDONLY|os.O_CLOEXEC|os.O_NOFOLLOW)
    try:
        before=os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or not 0<=before.st_size<=maximum:
            raise ValueError('Regular bounded file: '+str(path))
        data=bytearray()
        while len(data)<=maximum:
            part=os.read(fd,min(1024**2,maximum+1-len(data)))
            if not part:break
            data.extend(part)
        after=os.fstat(fd)
        if (len(data)!=before.st_size or len(data)>maximum or
            (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns)!=
            (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns)):
            raise ValueError('Changed, truncated, or oversized file: '+str(path))
    finally:os.close(fd)
    result=bytes(data)
    if expected is not None and pin(result)!={'bytes':expected['bytes'],'sha256':expected['sha256']}:
        raise ValueError('Full original identity mismatch: '+str(path))
    return result

def read_json(path,maximum,expected=None):
    data=read_file(path,maximum,expected)
    def pairs(items):
        result={}
        for key,value in items:
            if key in result:raise ValueError('Duplicate JSON key')
            result[key]=value
        return result
    def reject(value):raise ValueError('Nonfinite JSON '+value)
    return json.loads(data,object_pairs_hook=pairs,parse_constant=reject)

def write_file(path,data,maximum):
    if type(data) is not bytes or len(data)>maximum:raise ValueError('Bounded exact bytes')
    path=Path(path);directory(path.parent)
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_CLOEXEC|os.O_NOFOLLOW,0o600)
    try:
        view=memoryview(data)
        while view:
            done=os.write(fd,view)
            if done<=0:raise OSError('Short write')
            view=view[done:]
        os.fsync(fd)
    finally:os.close(fd)
    sync_directory(path.parent)
    if read_file(path,maximum)!=data:raise ValueError('Complete create-only readback')
    return pin(data)

def inventory(root,*,file_cap,count_cap,total_cap):
    root=Path(root);result={};total=0
    for path in sorted(root.rglob('*')):
        if path.is_symlink():raise ValueError('No symlink in immutable output tree')
        if path.is_dir():continue
        if len(result)>=count_cap:raise ValueError('Output file-count cap')
        name=relative(path.relative_to(root).as_posix());data=read_file(path,file_cap);total+=len(data)
        if total>total_cap:raise ValueError('Output byte cap')
        result[name]=pin(data)
    return result

def source_inventory(root,expected_sha,maximum):
    root=Path(root).resolve(strict=True);raw=read_file(root/'SOURCE_MANIFEST.json',maximum)
    if sha(raw)!=digest(expected_sha):raise ValueError('Frozen source manifest')
    manifest=read_json(root/'SOURCE_MANIFEST.json',maximum);files=manifest['files']
    if type(files) is not dict or not files or len(files)>512:raise ValueError('Finite source map')
    total=len(raw)
    for name,identity in sorted(files.items()):
        relative(name);data=read_file(root/name,maximum,identity);total+=len(data)
        if total>maximum:raise ValueError('Whole source packet cap')
    actual={p.relative_to(root).as_posix() for d in ('source','executor') for p in (root/d).rglob('*.py')}
    if actual-{name for name in files if name.endswith('.py')}:
        raise ValueError('Unmanifested executable source')
    return {'manifest_sha256':sha(raw),'members':len(files),'bytes':total,'files':files}

class Writer:
    def __init__(self,root,*,file_cap,count_cap,total_cap):
        self.root=directory(root);self.file_cap=file_cap;self.count_cap=count_cap
        self.total_cap=total_cap;self.bytes=0;self.files={}
    def reserve_file(self,maximum):
        if type(maximum) is not int or not 0<=maximum<=self.file_cap or self.bytes+maximum>self.total_cap:
            raise ValueError('Pre-write bounded helper metadata reservation')
    def raw(self,name,data):
        relative(name)
        if name in self.files or len(self.files)>=self.count_cap:raise ValueError('Unique bounded side file')
        self.reserve_file(len(data))
        value=write_file(self.root/name,data,self.file_cap);self.files[name]=value;self.bytes+=len(data)
        return {'path':str(self.root/name),**value}
    def json(self,name,value):return self.raw(name,json_bytes(value))
    def adopt(self,name):
        relative(name)
        if name in self.files or len(self.files)>=self.count_cap:raise ValueError('Unique bounded side file')
        data=read_file(self.root/name,self.file_cap);self.reserve_file(len(data));sync_directory((self.root/name).parent)
        self.files[name]=pin(data);self.bytes+=len(data);return {'path':str(self.root/name),**pin(data)}

def make_archive(root,destination,*,file_cap,count_cap,total_cap,archive_cap):
    root=Path(root);destination=Path(destination)
    members=inventory(root,file_cap=file_cap,count_cap=count_cap,total_cap=total_cap)
    directory(destination.parent)
    with destination.open('xb') as output:
        with zipfile.ZipFile(output,'w',compression=zipfile.ZIP_STORED,allowZip64=True) as archive:
            for name,identity in members.items():
                info=zipfile.ZipInfo(name,date_time=(2026,1,1,0,0,0));info.compress_type=zipfile.ZIP_STORED
                with archive.open(info,'w',force_zip64=True) as target:
                    fd=os.open(root/name,os.O_RDONLY|os.O_CLOEXEC|os.O_NOFOLLOW)
                    try:
                        h=hashlib.sha256();size=0
                        while True:
                            block=os.read(fd,1024**2)
                            if not block:break
                            h.update(block);size+=len(block);target.write(block)
                    finally:os.close(fd)
                    if {'bytes':size,'sha256':h.hexdigest()}!=identity:raise ValueError('Changed archive input')
                if output.tell()>archive_cap:raise ValueError('Archive cap')
        output.flush();os.fsync(output.fileno())
        if output.tell()>archive_cap:raise ValueError('Final archive cap')
    sync_directory(destination.parent)
    full=hashlib.sha256();size=0
    with destination.open('rb') as source:
        while True:
            block=source.read(1024**2)
            if not block:break
            full.update(block);size+=len(block)
    with zipfile.ZipFile(destination,'r') as archive:
        if archive.namelist()!=list(members) or len(set(archive.namelist()))!=len(members):
            raise ValueError('Whole archive member order/identity')
        for name,identity in members.items():
            h=hashlib.sha256();n=0
            with archive.open(name) as source:
                while True:
                    block=source.read(1024**2)
                    if not block:break
                    n+=len(block);h.update(block)
                    if n>file_cap:raise ValueError('Archive member cap')
            if {'bytes':n,'sha256':h.hexdigest()}!=identity:raise ValueError('Archive EOF/CRC/SHA readback')
    return {'path':str(destination),'bytes':size,'sha256':full.hexdigest(),'members':members,
        'member_count':len(members),'full_member_sha_and_eof_crc_checked':True,
        'compression':'ZIP_STORED','passed':True}
