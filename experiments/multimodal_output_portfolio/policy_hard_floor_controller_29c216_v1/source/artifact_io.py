"""Complete bounded source and archive identities; no candidate mathematics."""
from pathlib import Path,PurePosixPath
import hashlib
import json
import os
import stat
import zipfile
import contract as C
from records import json_bytes,sync_dir,write_new

def pin(path,guard=lambda:None):
    path=Path(path);fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    before=os.fstat(fd)
    if not stat.S_ISREG(before.st_mode) or before.st_nlink!=1:
        os.close(fd);raise ValueError('Single-link regular original')
    h=hashlib.sha256();count=0
    with os.fdopen(fd,'rb') as f:
        while True:
            guard();b=f.read(1024**2)
            if not b:break
            count+=len(b);h.update(b)
        after=os.fstat(f.fileno())
    if (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)!=(
        after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns) or count!=before.st_size:
        raise OSError('Original file changed while reading')
    return {'path':str(path),'bytes':count,'sha256':h.hexdigest()}

def inventory(package,manifest_sha,guard=lambda:None):
    package=Path(package)
    mp=pin(package/'SOURCE_MANIFEST.json',guard)
    if mp['sha256']!=manifest_sha or mp['bytes']>C.META_CAP:
        raise ValueError('Frozen full source manifest identity')
    mf=json.loads((package/'SOURCE_MANIFEST.json').read_bytes())
    seen=set();members=[];total=0
    for item in mf['members']:
        name=item['name'];pp=PurePosixPath(name)
        if (not name or pp.is_absolute() or '..' in pp.parts or '\\' in name or
            pp.as_posix()!=name or name in seen or len(name.encode())>192):
            raise ValueError('Frozen relative source namespace')
        seen.add(name);p=package/name
        for parent in p.parents:
            if parent==package.parent:break
            if parent.is_symlink():raise ValueError('Source ancestor symlink')
        actual=pin(p,guard)
        if actual['bytes']!=item['bytes'] or actual['sha256']!=item['sha256']:
            raise ValueError('Original source member differs: '+name)
        total+=actual['bytes'];members.append({'name':name,**actual})
    if total>C.SOURCE_CAP:
        raise ValueError('Complete source payload bound')
    actual_py={p.relative_to(package).as_posix() for p in (package/'source').rglob('*') if p.is_file()}
    expected_py={x for x in seen if x.startswith('source/')}
    if actual_py!=expected_py:
        raise ValueError('Exact executable source namespace')
    by_name={r['name']:r for r in members}
    for name,h in C.INHERITED.items():
        if by_name['source/'+name]['sha256']!=h:
            raise ValueError('Original model/protocol/normalizer/typed helper changed')
    return {'manifest':mp,'members':members,'total_bytes':total,'source_identity_verified':True}

def archive(root,path,guard):
    root,path=Path(root),Path(path)
    rows=[]
    for p in sorted(root.rglob('*')):
        guard()
        if p.is_symlink():raise ValueError('Evidence symlink forbidden')
        if p.is_file():
            name=p.relative_to(root).as_posix()
            if len(name.encode())>192:raise ValueError('Archive name bound')
            rows.append({'name':name,**pin(p,guard)})
    if len(rows)>C.MEMBER_CAP or sum(x['bytes'] for x in rows)>C.EVIDENCE_CAP:
        raise ValueError('Complete evidence member/byte cap')
    bound=sum(x['bytes']+512+2*len(x['name'].encode()) for x in rows)+65536
    if bound>C.ARCHIVE_CAP:raise ValueError('Stored ZIP predeclared upper bound')
    with zipfile.ZipFile(path,'x',compression=zipfile.ZIP_STORED,allowZip64=False) as z:
        for row in rows:
            guard();z.write(root/row['name'],arcname=row['name']);guard()
    with path.open('rb') as f:os.fsync(f.fileno())
    sync_dir(path.parent);guard()
    actual=pin(path,guard)
    if actual['bytes']>C.ARCHIVE_CAP:raise ValueError('Actual complete archive size')
    checked=[]
    with zipfile.ZipFile(path,'r') as z:
        infos=z.infolist()
        if [i.filename for i in infos]!=[r['name'] for r in rows]:
            raise ValueError('Complete archive namespace mismatch')
        for info,row in zip(infos,rows):
            guard();h=hashlib.sha256();size=0
            if info.is_dir() or info.flag_bits&1 or info.compress_type!=zipfile.ZIP_STORED:
                raise ValueError('Unexpected archive member kind')
            with z.open(info) as f:
                while True:
                    guard();b=f.read(1024**2)
                    if not b:break
                    size+=len(b);h.update(b)
            if size!=row['bytes'] or info.file_size!=size or h.hexdigest()!=row['sha256']:
                raise ValueError('Full archive member SHA/CRC/EOF mismatch')
            checked.append({'name':row['name'],'bytes':size,'sha256':h.hexdigest(),'CRC_EOF':True})
    return {'archive':actual,'members':checked,'member_count':len(checked),
            'complete_SHA_CRC_EOF':True,'stored_archive_upper_bound':bound}
