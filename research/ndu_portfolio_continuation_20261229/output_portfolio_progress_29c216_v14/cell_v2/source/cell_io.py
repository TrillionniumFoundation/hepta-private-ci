"""Bounded exact bytes only; no candidate imports or arithmetic evaluation."""
from pathlib import Path,PurePosixPath
import hashlib,io,json,os,re,stat,zipfile
import cell_contract as K


def need(ok,message):
    if ok is not True:raise ValueError(message)


def encode(x):
    return (json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False)+"\n").encode("ascii")


def same(a,b):
    if type(a) is not type(b):return False
    if type(a) is dict:return set(a)==set(b) and all(same(a[k],b[k]) for k in a)
    if type(a) is list:return len(a)==len(b) and all(same(x,y) for x,y in zip(a,b))
    return type(a) in (str,int,bool,type(None)) and a==b


def relative(name):
    need(type(name) is str and 1<=len(name)<=240 and
         re.fullmatch(r"[A-Za-z0-9_./-]+",name) is not None,"Safe artifact name")
    p=PurePosixPath(name)
    need(not p.is_absolute() and all(x not in ('','.','..') for x in p.parts) and str(p)==name,"Canonical artifact path")
    return name


def token(st):
    return [st.st_dev,st.st_ino,st.st_mode,st.st_size,st.st_mtime_ns,st.st_ctime_ns,st.st_nlink]


def read(path,cap):
    path=Path(path)
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        before=os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and 0<=before.st_size<=cap,"Bounded regular original")
        chunks=[];used=0
        while True:
            block=os.read(fd,min(1<<20,cap+1-used))
            if not block:break
            chunks.append(block);used+=len(block)
            need(used<=cap,"Complete input exceeds cap")
        raw=b''.join(chunks);after=os.fstat(fd)
        need(token(before)==token(after) and len(raw)==before.st_size,"Stable complete input and EOF")
    finally:os.close(fd)
    need(token(path.lstat())==token(before),"Original pathname still refers to read inode")
    return raw,{"path":str(path),"pin":K.pin(raw),"token":token(before),"cap":cap}


def disjoint(a,b):
    a=Path(a).resolve();b=Path(b).resolve()
    need(a!=b and a not in b.parents and b not in a.parents,"Distinct source/output/parent namespaces")


def inventory(root):
    root=Path(root);files=[];dirs=[]
    need(root.is_dir() and not root.is_symlink(),"Owned regular directory")
    for base,dnames,fnames in os.walk(root,followlinks=False):
        for name in dnames+fnames:
            path=Path(base)/name;st=path.lstat()
            need(not stat.S_ISLNK(st.st_mode),"No symlink original")
            rel=str(path.relative_to(root));relative(rel)
            if stat.S_ISDIR(st.st_mode):dirs.append(rel)
            else:
                need(stat.S_ISREG(st.st_mode),"Only regular artifact files")
                files.append(rel)
    return sorted(files),sorted(dirs)


def source_snapshot(root,expected_sha):
    raw,mrec=read(Path(root)/'SOURCE_MANIFEST.json',1<<20)
    need(K.pin(raw)['sha256']==expected_sha,"Frozen source manifest")
    mf=K.strict_json(raw,1<<20);need(type(mf.get('files')) is dict,"Full source inventory")
    expected={'SOURCE_MANIFEST.json':K.pin(raw),**mf['files']}
    files,dirs=inventory(root);need(files==sorted(expected),"Complete source namespace")
    want_dirs=set()
    for name in expected:
        relative(name)
        for p in PurePosixPath(name).parents:
            if str(p)!='.':want_dirs.add(str(p))
    need(dirs==sorted(want_dirs),"No unregistered source directories or bytecode cache")
    records={};total=0
    for name in files:
        body,record=read(Path(root)/name,4<<20);total+=len(body)
        need(total<=4<<20 and same(record['pin'],expected[name]),"All exact source members and total cap")
        records[name]=record
    return {'schema':'ndu.q4.cell-source-snapshot.v1','source_manifest_sha256':expected_sha,
            'files':records,'total_bytes':total}


def source_zip(root,snapshot):
    target=io.BytesIO()
    with zipfile.ZipFile(target,'w',compression=zipfile.ZIP_STORED) as ar:
        for name,record in sorted(snapshot['files'].items()):
            raw,again=read(Path(root)/name,4<<20)
            need(same(record,again),"Source stable before archive")
            info=zipfile.ZipInfo(name,(2026,12,25,0,0,0));info.compress_type=zipfile.ZIP_STORED
            ar.writestr(info,raw)
    raw=target.getvalue();need(len(raw)<=5<<20,"Whole source archive cap")
    return raw
