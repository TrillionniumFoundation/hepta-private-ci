"""Only complete, bounded published sources; no numerical import."""
from hashlib import sha256
import json
from pathlib import Path
import re
from outer_support import checked_manifest,record

REPOSITORY="TrillionniumFoundation/hepta-private-ci"

def hex_id(value,n):
    if type(value) is not str or re.fullmatch("[0-9a-f]{"+str(n)+"}",value) is None:
        raise ValueError("Complete immutable identity required")

def sources(root,filename,expected,*,allow_execution=False):
    root=Path(root).resolve(strict=True);hex_id(expected,64)
    raw=(root/filename).read_bytes()
    if len(raw)>65536 or sha256(raw).hexdigest()!=expected:
        raise ValueError("Frozen manifest bytes differ")
    declaration=json.loads(raw)
    files=declaration.get("files")
    if type(files) is not dict or not 1<=len(files)<=64:
        raise ValueError("Bounded exact source member map")
    for name,row in files.items():
        if (type(name) is not str or re.fullmatch("[A-Za-z0-9_]+[.][A-Za-z0-9_]+",name) is None
                or name==filename or type(row) is not dict or set(row)!={"bytes","sha256"}
                or type(row["bytes"]) is not int or not 0<=row["bytes"]<=262144):
            raise ValueError("Frozen flat source row invalid")
        hex_id(row["sha256"],64)
    if sum(row["bytes"] for row in files.values())>1048576:
        raise ValueError("Fixed one MiB complete source cap")
    actual=set()
    for path in root.iterdir():
        if allow_execution and path.name=="execution" and path.is_dir() and not path.is_symlink():
            continue
        if path.is_symlink() or not path.is_file():
            raise ValueError("Unexpected source directory/link")
        actual.add(path.name)
    if actual!=set(files)|{filename}:
        raise ValueError("Actual complete source membership differs")
    if checked_manifest(root,filename,expected)!=files:
        raise ValueError("Member identity differs")
    return files

def publication(path,commit,source_sha,executor_sha,source,executor,sf,ef):
    hex_id(commit,40);hex_id(source_sha,64);hex_id(executor_sha,64)
    raw=Path(path).read_bytes()
    if len(raw)>262144:raise ValueError("Bounded actual publication receipt")
    value=json.loads(raw)
    wanted_source={**sf,"SOURCE_MANIFEST.json":record(source/"SOURCE_MANIFEST.json")}
    wanted_executor={**ef,"EXECUTOR_MANIFEST.json":record(executor/"EXECUTOR_MANIFEST.json")}
    if (value.get("repository")!=REPOSITORY or value.get("commit")!=commit
            or value.get("publication_verified") is not True
            or value.get("science")!={"manifest_sha256":source_sha,"files":wanted_source}
            or value.get("executor")!={"manifest_sha256":executor_sha,"files":wanted_executor}):
        raise ValueError("Actual full immutable publication binding differs")
    return record(path)
