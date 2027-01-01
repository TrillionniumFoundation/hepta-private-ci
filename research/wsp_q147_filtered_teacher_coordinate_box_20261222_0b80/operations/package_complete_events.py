"""Archive completed source/control/output bytes only; no model/data reconstruction."""
from pathlib import Path
import hashlib
import json
import os
import resource
import stat
import zipfile

ROOTS=[('synthetic_failed_v1',Path('/home/qian-qi/wsp0b80-q147-filtered-teacher-box-lp-v1')),
    ('teacher_box_v2',Path('/home/qian-qi/wsp0b80-q147-filtered-teacher-box-lp-v2')),
    ('threads1_v3',Path('/home/qian-qi/wsp0b80-q147-filtered-teacher-box-lp-v3'))]
OUTPUT=Path('/home/qian-qi/Hepta_Q147_Teacher_Box_Complete_Events_20261222_0b80.private.zip')
RECEIPT=Path('/home/qian-qi/Hepta_Q147_Teacher_Box_Complete_Events_20261222_0b80.RECEIPT.json')
def need(x,m):
    if not x:raise ValueError(m)
def pin(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def jb(x):return (json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'))+'\n').encode()
def read(path):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
    try:
        a=os.fstat(fd);need(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and a.st_size<=4<<20,'bounded owned regular file')
        parts=[];left=a.st_size
        while left:
            b=os.read(fd,min(left,65536));need(b,'complete original bytes');parts.append(b);left-=len(b)
        z=os.fstat(fd)
        need(all(getattr(a,k)==getattr(z,k) for k in ('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns')),'stable original descriptor')
    finally:os.close(fd)
    return b''.join(parts)
def enumerate_owned(root):
    paths=[]
    for p in sorted(root.iterdir()):
        s=p.lstat()
        if stat.S_ISREG(s.st_mode):paths.append(p)
        else:
            need(stat.S_ISDIR(s.st_mode) and p.name in ('synthetic_once','real_once'),'only fixed owned event directories')
            if p.name=='synthetic_once':
                for child in sorted(p.iterdir()):need(stat.S_ISREG(child.lstat().st_mode),'no nested synthetic directory');paths.append(child)
            else:
                for phase in sorted(p.iterdir()):
                    need(phase.name in ('parent','prepare','solve','qualify') and stat.S_ISDIR(phase.lstat().st_mode),'fixed phase only')
                    for child in sorted(phase.iterdir()):need(stat.S_ISREG(child.lstat().st_mode),'direct phase regular file only');paths.append(child)
    return paths
def entry(name):
    info=zipfile.ZipInfo(name,date_time=(1980,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED
    info.external_attr=0o600<<16;return info
def main():
    resource.setrlimit(resource.RLIMIT_CPU,(6,7));resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20))
    resource.setrlimit(resource.RLIMIT_FSIZE,(16<<20,16<<20));resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0));os.umask(0o077)
    members=[];total=0
    with zipfile.ZipFile(OUTPUT,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6,allowZip64=False) as archive:
        for label,root in ROOTS:
            need(root.is_dir() and not root.is_symlink(),'fixed original source root')
            for path in enumerate_owned(root):
                need(len(members)<512,'bounded full owned file count');raw=read(path);total+=len(raw)
                need(total<=32<<20,'bounded original evidence bytes')
                name=label+'/'+str(path.relative_to(root));archive.writestr(entry(name),raw)
                members.append(dict(name=name,original_path=str(path),**pin(raw)))
        manifest=jb(dict(complete=True,scope='all files in the three fixed owned roots at packaging; original 889 external world/feature inputs are referenced by manifest pins, not copied',
            original_synthetic_failed=True,original_synthetic_v2_succeeded=True,original_actual_LP_failed=True,threads1_synthetic_succeeded=True,threads1_actual_completed_status2=True,
            threads1_actual_qualify_unreleased=True,exact_infeasibility_proven=False,
            new_LP=0,new_model_calls=0,new_DP=0,members=members,total_original_bytes=total))
        archive.writestr(entry('BUNDLE_MANIFEST.json'),manifest)
    with zipfile.ZipFile(OUTPUT,'r') as archive:
        need(set(archive.namelist())=={r['name'] for r in members}|{'BUNDLE_MANIFEST.json'},'whole closed archive member set')
        need(archive.testzip() is None and archive.read('BUNDLE_MANIFEST.json')==manifest,'whole ZIP CRC and manifest')
        for row in members:need(pin(archive.read(row['name']))=={k:row[k] for k in ('bytes','sha256')},'all complete archived original bytes')
    fd=os.open(OUTPUT,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        os.fsync(fd);h=hashlib.sha256();size=0
        while True:
            b=os.read(fd,65536)
            if not b:break
            h.update(b);size+=len(b);need(size<=16<<20,'closed ZIP byte cap')
    finally:os.close(fd)
    result=dict(complete=True,path=str(OUTPUT),bytes=size,sha256=h.hexdigest(),members=len(members)+1,
        raw_bytes=total,manifest=pin(manifest),all_members_full_SHA_and_CRC_verified=True,
        target_imports=0,new_LP=0,new_model_calls=0,new_DP=0)
    raw=jb(result);fd=os.open(RECEIPT,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:need(os.write(fd,raw)==len(raw),'entire archive receipt');os.fsync(fd)
    finally:os.close(fd)
    fd=os.open(OUTPUT.parent,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:os.fsync(fd)
    finally:os.close(fd)
    print(raw.decode(),end='',flush=True)
if __name__=='__main__':main()
