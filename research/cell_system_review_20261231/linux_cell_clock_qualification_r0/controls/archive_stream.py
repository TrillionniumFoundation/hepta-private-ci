"""Large original artifact custody with bounded streaming memory and exact EOF."""
import hashlib
import os
from pathlib import Path
import stat
import time
import zipfile
import custody as C

CHUNK=1<<20
RAW_CAP=2<<30
ZIP_CAP=(2<<30)+(16<<20)
EVIDENCE_CAP=(3<<30)+(16<<20)
ELF_CAP=1<<30

def identity(st):
    return tuple(getattr(st,'st_'+k) for k in ('dev','ino','mode','nlink','size','mtime_ns','ctime_ns'))

def free_guard(root):
    s=os.statvfs(root)
    C.need(s.f_bavail*s.f_frsize>=8*(1<<30),'actual remaining8GiB before every custody phase')

def deadline(end):
    C.need(type(end) in (float,int) and time.monotonic()<end,'original bounded custody deadline')

def stream_pin(path,cap,end,fsync=False):
    deadline(end);path=Path(path);before=path.lstat()
    C.need(stat.S_ISREG(before.st_mode) and 0<=before.st_size<=cap,'bounded ordinary original artifact')
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC);sha=hashlib.sha256();total=0
    with os.fdopen(fd,'rb') as f:
        C.need(identity(os.fstat(f.fileno()))==identity(before),'held original artifact')
        while True:
            deadline(end);b=f.read(CHUNK)
            if not b:break
            total+=len(b);C.need(total<=before.st_size<=cap,'no artifact growth/overflow');sha.update(b)
        C.need(total==before.st_size and identity(os.fstat(f.fileno()))==identity(before),'complete stable artifact EOF')
        if fsync:os.fsync(f.fileno())
    C.need(identity(path.lstat())==identity(before),'same named artifact after full read')
    return {'bytes':total,'sha256':sha.hexdigest()}

def member_pin(stream,wanted,end):
    sha=hashlib.sha256();total=0
    while True:
        deadline(end);raw=stream.read(CHUNK)
        if not raw:break
        total+=len(raw);C.need(total<=wanted['bytes'],'member exact length limit');sha.update(raw)
    got={'bytes':total,'sha256':sha.hexdigest()}
    C.need(got==wanted,'full uncompressed original member SHA and EOF')
    return got

def read_small_member(z,name,cap,end):
    info=z.getinfo(name);C.need(info.file_size<=cap,'bounded metadata member before allocation')
    out=bytearray()
    with z.open(info) as f:
        while True:
            deadline(end);b=f.read(min(CHUNK,cap+1-len(out)))
            if not b:break
            out.extend(b);C.need(len(out)<=cap,'metadata cap')
    C.need(len(out)==info.file_size,'full metadata EOF')
    return bytes(out)

def verify_zip(path,wanted,end,raw_cap=RAW_CAP,zip_cap=ZIP_CAP,required=None,member_cap=ELF_CAP):
    """Hash, parse and re-hash the same held fd; never allocate the full ZIP/ELF."""
    path=Path(path);free_guard(path.parent);deadline(end);before=path.lstat()
    C.need(stat.S_ISREG(before.st_mode) and before.st_size==wanted['bytes']<=zip_cap,'bounded same original ZIP')
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
    with os.fdopen(fd,'rb') as f:
        C.need(identity(os.fstat(f.fileno()))==identity(before),'held ZIP inode')
        member_pin(f,wanted,end);f.seek(0)
        with zipfile.ZipFile(f) as z:
            infos=z.infolist();names=[i.filename for i in infos]
            C.need(len(names)==len(set(names))<=200000 and 'MANIFEST.json' in names,'unique bounded complete ZIP')
            for i in infos:
                C.relative(i.filename)
                C.need(not i.is_dir() and not i.flag_bits&1 and not stat.S_ISLNK(i.external_attr>>16),'ordinary unencrypted ZIP member')
            raw_manifest=read_small_member(z,'MANIFEST.json',32<<20,end)
            manifest=C.strict(raw_manifest);rows=manifest['files']
            C.need(type(rows) is list and len(rows)==len({r['path'] for r in rows})==len(names)-1,'unique manifest namespace')
            C.need(set(names)=={r['path'] for r in rows}|{'MANIFEST.json'},'closed manifest namespace')
            total=0
            for row in rows:
                C.relative(row['path'])
                C.need(type(row['bytes']) is int and 0<=row['bytes']<=member_cap,'bounded individual raw member')
                C.need(z.getinfo(row['path']).file_size==row['bytes'],'manifest/member original length')
                total+=row['bytes'];C.need(total+len(raw_manifest)<=raw_cap,'complete raw including manifest cap')
                with z.open(row['path']) as stream:member_pin(stream,{k:row[k] for k in ('bytes','sha256')},end)
            C.need(total==manifest['bytes'],'exact original raw aggregate')
            if required is not None:C.need(set(required)<=set(names),'all explicitly required original files')
        f.seek(0);member_pin(f,wanted,end)
        C.need(identity(os.fstat(f.fileno()))==identity(before),'unchanged held ZIP through CRC/full reads')
    C.need(identity(path.lstat())==identity(before),'same original named ZIP after all checks')
    deadline(end)
    return {'archive':wanted,'members':len(names),'payloads':len(rows),'raw_bytes':total,
        'raw_including_manifest_bytes':total+len(raw_manifest),'manifest_sha256':C.pin(raw_manifest)['sha256'],
        'all_member_SHA_and_CRC_checked':True,'stream_chunk_bytes':CHUNK}

def seal_tree(root,path,end,raw_cap=RAW_CAP,zip_cap=ZIP_CAP,member_cap=ELF_CAP):
    root=Path(root);path=Path(path);deadline(end);free_guard(path.parent)
    C.need(not path.exists() and root not in path.parents,'new archive outside exact captured tree')
    files,dirs=C.namespace(root);C.need('MANIFEST.json' not in files and len(files)<=200000,'new manifest and bounded source set')
    rows=[];total=0
    for name in sorted(files):
        got=stream_pin(root/name,member_cap,end,fsync=True);total+=got['bytes']
        C.need(total<=raw_cap,'all original raw bytes before compression');rows.append({'path':name,**got})
    raw_manifest=C.encode({'schema':'hepta.clock4.original-stream-manifest.r0','files':rows,'bytes':total})
    C.need(total+len(raw_manifest)<=raw_cap,'raw total plus full manifest')
    with zipfile.ZipFile(path,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6,allowZip64=True) as z:
        for row in rows:
            deadline(end);free_guard(path.parent);p=root/row['path'];before=p.lstat()
            fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
            with os.fdopen(fd,'rb') as f,z.open(row['path'],'w',force_zip64=True) as member:
                C.need(identity(os.fstat(f.fileno()))==identity(before),'same original member opened')
                digest=hashlib.sha256();n=0
                while True:
                    deadline(end);b=f.read(CHUNK)
                    if not b:break
                    n+=len(b);C.need(n<=row['bytes'],'no growing original while archiving');digest.update(b);member.write(b)
                    C.need(path.stat().st_size<=zip_cap,'independent archive cap during writing')
                C.need({'bytes':n,'sha256':digest.hexdigest()}=={k:row[k] for k in ('bytes','sha256')},'same full bytes while archiving')
                C.need(identity(os.fstat(f.fileno()))==identity(before)==identity(p.lstat()),'same file throughout archive copy')
        z.writestr('MANIFEST.json',raw_manifest)
    with path.open('rb') as f:os.fsync(f.fileno())
    actual=stream_pin(path,zip_cap,end)
    result=verify_zip(path,actual,end,raw_cap,zip_cap,member_cap=member_cap)
    for row in rows:C.need(stream_pin(root/row['path'],member_cap,end)=={k:row[k] for k in ('bytes','sha256')},'post-seal original source bytes')
    C.need(C.namespace(root)[0]==files,'same captured namespace after archive')
    for d in sorted(dirs,key=lambda n:len(Path(n).parts),reverse=True):C.fsync_dir(root/d)
    C.fsync_dir(root);C.fsync_dir(path.parent);deadline(end);free_guard(path.parent)
    return result
