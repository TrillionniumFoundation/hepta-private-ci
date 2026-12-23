"""Closed five-word source admission for one recursive-profile qualification."""
import hashlib
import json
import os
from pathlib import Path
import stat

NEW_SHA = "8067c40a1bf180d9a1403c0ca4fd13e7be21441e3d902416d508d680b98e1d3b"
STAMP = ('st_dev','st_ino','st_mode','st_nlink','st_size','st_mtime_ns','st_ctime_ns')

def need(value,message):
    if not value:
        raise ValueError(message)


def identity(raw):
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def canonical(value):
    return (json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False)+'\n').encode()


def parse(raw):
    def pairs(rows):
        result = {}
        for key,value in rows:
            need(key not in result,'Unique metadata field')
            result[key] = value
        return result
    def nonfinite(_value):
        raise ValueError('Nonfinite control metadata')
    return json.loads(raw,object_pairs_hook=pairs,parse_float=nonfinite,parse_constant=nonfinite)


def read(path,cap=262144):
    path = Path(path).absolute()
    need(path.resolve()==path,'Canonical source/original path')
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and 0<=before.st_size<=cap,
         'Bounded single-link regular original')
    stamp = tuple(getattr(before,key) for key in STAMP)
    fd = os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,'rb') as stream:
        need(tuple(getattr(os.fstat(stream.fileno()),key) for key in STAMP)==stamp,'Opened inode')
        raw = stream.read(cap+1)
        need(tuple(getattr(os.fstat(stream.fileno()),key) for key in STAMP)==stamp,'Unchanged opened source')
    need(len(raw)==before.st_size and tuple(getattr(path.lstat(),key) for key in STAMP)==stamp,
         'Complete source unchanged during read')
    return raw,dict(**identity(raw),stat=list(stamp))


def put(root,name,raw):
    need(type(raw) is bytes and type(name) is str and not name.startswith('/')
         and '\\' not in name and all(p not in ('','.','..') for p in name.split('/')),
         'Create-only bounded relative retained name')
    path = root/name
    path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    need(path.parent.resolve()==path.parent,'No output symlink parent')
    fd = os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'wb') as stream:
        need(stream.write(raw)==len(raw),'Complete original write')
        stream.flush();os.fsync(stream.fileno())
    need(read(path,max(len(raw),1))[0]==raw,'Retained original readback')
    return dict(name=name,**identity(raw))



def recheck(research,words,before,root):
    after,errors = {},[]
    for name,old in words.items():
        try:
            raw,after[name] = read(research/name)
            if raw!=old:
                put(root,'changed_original_sources/'+name,raw)
            need(raw==old and after[name]==before[name],'Original source words and inode observation unchanged')
        except BaseException as error:
            errors.append(error)
    try:
        put(root,'ORIGINAL_SOURCE_IDENTITIES_AFTER.json',canonical(after))
    except BaseException as error:
        errors.append(error)
    if errors:
        raise BaseExceptionGroup('All original source postcheck failures',errors)
    return after


def source_plan(root):
    root = Path(root).absolute()
    need(root.resolve()==root and root.is_dir(),"Canonical candidate source directory")
    raw,row=read(root/"SOURCE_MANIFEST.json")
    need(identity(raw)["sha256"]==NEW_SHA,"Exact published recursive-profile source")
    manifest=parse(raw)
    names={"recursive_profile.py","qualify_recursive_profile.py","PROTOCOL.json","DESIGN_ZH.md"}
    need(manifest["schema"]=="recursive-NDU-profile-source-v1" and set(manifest["files"])==names,
         "Exactly four declared source words")
    words={"SOURCE_MANIFEST.json":raw};observed={"SOURCE_MANIFEST.json":row}
    for name,pin in manifest["files"].items():
        word,item=read(root/name)
        need(identity(word)==pin,"Exact declared candidate word")
        words[name],observed[name]=word,item
    need(len(words)==5 and sum(map(len,words.values()))==44325,"All five original source words")
    need({p.name for p in root.iterdir()}==set(words),"Exact original source namespace")
    return words,observed
