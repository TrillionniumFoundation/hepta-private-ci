"""Prepare either immutable stem version in an empty, independent import tree."""
from hashlib import sha256,sha1
from pathlib import Path
import json
import subprocess
import argparse

HERE=Path(__file__).resolve().parent
STEM="direct_stem_20261227/"
LEGACY="rsi_stem_20261227/"
OLD_MODEL="ae37b71c544e7159ed83d7cf728e53e60badd4c351184ad3b82fc3fbbe52cb26"
NEW_MODEL="3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3"
OLD_SCHEMA="hepta.hcsn.direct-orthonormal-programmed-stem.v1"
NEW_SCHEMA="hepta.hcsn.direct-orthonormal-programmed-stem.v2"
CURRENT="b8c176b2e2f75cfa544f44a2737b80c6f6e78340"

def check(flag,reason):
    if not flag:
        raise ValueError(reason)

def digest(raw):
    return sha256(raw).hexdigest()

def once(source,old,new):
    check(source.count(old)==1,"source shape")
    return source.replace(old,new)

def stage(source,target,version,legacy=None):
    check(version in ('v1','v2','mismatch'),'profile')
    raw=(HERE/'version_sources.json').read_bytes()
    check(digest(raw)=='293d1b831a490427ef230049c2ff46b50a20fef44a2b150e322300c887562a84','source index')
    pins=json.loads(raw)
    source=Path(source).resolve()
    target=Path(target)
    check(not target.exists() and not target.is_symlink(),'expected a new directory')
    files={}
    for n,r in pins.items():
        if n.startswith(LEGACY) and version!='v1':
            continue
        if n.startswith(LEGACY) and legacy is None:
            b=subprocess.check_output(['git','cat-file','blob',r['oid']],cwd=source)
        else:
            path=(Path(legacy) if n.startswith(LEGACY) else source)/'tools/hcsn'/n
            check(not path.is_symlink(),'unexpected symlink')
            b=path.read_bytes()
        check(digest(b)==r['sha256'] and sha1(b'blob %d\0'%len(b)+b).hexdigest()==r['oid'],n)
        files[n]=b
    prefix=STEM+'upstream/'
    check(digest(files[prefix+'model.py'])==NEW_MODEL,'current pin')
    if version=='v1':
        check(files.pop(LEGACY+'config.py')==files[prefix+'config.py'],'prior config')
        b=once(files.pop(LEGACY+'model.py'),b'from __future__ import annotations\n',b'')
        check(digest(b)==OLD_MODEL,'prior source normalization')
        files[prefix+'model.py']=b
    elif version=='v2':
        key=STEM+'program.py'
        source_text=once(files[key].decode(),OLD_SCHEMA,NEW_SCHEMA)
        first=source_text.index('UPSTREAM = {')
        end=source_text.index('INTERPRETATION = ',first)
        info=dict(repository="TrillionniumFoundation/hepta-private-ci",branch="main",
           commit=CURRENT,source_directory="tools/hcsn/direct_stem_20261227/upstream",
           original_git_blobs={k:pins[prefix+k]["oid"] for k in ('config.py','model.py')},
           normalized_sha256={k:pins[prefix+k]["sha256"] for k in ('config.py','model.py')},
           normalization="byte-identical to committed source")
        files[key]=(source_text[:first]+"UPSTREAM = "+json.dumps(info,indent=4,sort_keys=True)
                    +"\n"+source_text[end:]).encode()
        key=STEM+'hia_renewal/native_renewal.py'
        files[key]=once(files[key],OLD_MODEL.encode(),NEW_MODEL.encode())
    target.mkdir(parents=True,mode=0o700)
    for name,data in files.items():
        p=target/'tools/hcsn'/name
        p.parent.mkdir(parents=True,exist_ok=True)
        with p.open('xb') as handle:
            handle.write(data)
    for sub in ('tools','tools/hcsn','tools/hcsn/'+STEM,'tools/hcsn/'+STEM+'upstream',
                'tools/hcsn/'+STEM+'hia_renewal','tools/hcsn/foundation_20261227'):
        (target/sub/'__init__.py').touch(exist_ok=False)
    return {k:digest(v) for k,v in sorted(files.items())}

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('source',type=Path)
    p.add_argument('target',type=Path)
    p.add_argument('version',choices=['v1','v2','mismatch'])
    p.add_argument('--legacy',type=Path)
    args=p.parse_args()
    print(json.dumps(stage(**vars(args)),sort_keys=True,indent=2))
