"""Reuse fixed ROG numerical bytes; no package installation or runtime mutation."""
from pathlib import Path
import hashlib
import os
import stat
import sys

import numeric_profile

READ_BYTES = 0
MAP_BYTES = 0


def need(ok, message):
    if not ok:
        raise ValueError(message)


def token(value):
    return tuple(getattr(value,key) for key in
                 ("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns","st_mode"))


def hash_file(path, identity):
    global READ_BYTES
    path = Path(path)
    before = path.lstat()
    need(path.is_absolute() and stat.S_ISREG(before.st_mode)
         and before.st_size == identity["bytes"] <= 64*1024**2,
         "fixed bounded regular runtime object")
    need(READ_BYTES+before.st_size+1 <= 512*1024**2,
         "two runtime observations total read cap including EOF probes")
    digest = hashlib.sha256()
    with os.fdopen(os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC),"rb") as stream:
        need(token(os.fstat(stream.fileno())) == token(before), "runtime fd identity")
        remaining = before.st_size
        while remaining:
            data = stream.read(min(remaining,1048576))
            READ_BYTES += len(data)
            need(data, "complete runtime object stream")
            digest.update(data)
            remaining -= len(data)
        probe = stream.read(1)
        READ_BYTES += len(probe)
        need(not probe and token(os.fstat(stream.fileno())) == token(before),
             "stable runtime extent with EOF probe")
    need(token(path.lstat()) == token(before)
         and digest.hexdigest() == identity["sha256"], "runtime complete fixed bytes")
    return dict(path=str(path),bytes=before.st_size,sha256=digest.hexdigest(),token=list(token(before)))


def observe(np, scipy, expected, root, task_sources, checkpoint):
    global MAP_BYTES
    need(np.__version__ == "2.3.5" and scipy.__version__ == "1.16.3"
         and sys.version == expected["numeric_profile"]["python"], "original numerical versions")
    profile = numeric_profile.profile(np)
    need(profile == expected["numeric_profile"], "unchanged original NumPy/BLAS/fenv profile")
    admitted = {item["path"]:item for item in expected["runtime_files"]}
    for name,identity in task_sources.items():
        path = str(root/name)
        need(path not in admitted, "task namespace distinct from installed runtime")
        admitted[path] = dict(path=path,**identity)
    origins = {}
    for name,module in tuple(sys.modules.items()):
        origin = getattr(module,"__file__",None)
        if origin is None:
            continue
        path = str(Path(origin).resolve())
        need(path in admitted, "observed module outside admitted source set: "+name)
        origins[name] = path
    with Path('/proc/self/maps').open('rb') as stream:
        maps = stream.read((1<<20)+1)
    MAP_BYTES += len(maps)
    need(len(maps) <= 1<<20 and MAP_BYTES <= 2*(1<<20), "bounded actual mapped-name observations")
    mapped = set()
    for line in maps.decode().splitlines():
        parts = line.split(None,5)
        if len(parts) != 6 or not parts[5].startswith('/'):
            continue
        need(not parts[5].endswith(' (deleted)'), "deleted mapped object refused")
        path = str(Path(parts[5]).resolve())
        need(path in admitted, "observed mapped pathname outside admitted runtime")
        mapped.add(path)
    files = []
    for path in sorted(set(origins.values())|mapped|{str(Path(sys.executable).resolve())}):
        checkpoint("exact")
        files.append(hash_file(path,admitted[path]))
    return dict(schema="fixed-ROG-Q147-projection-runtime-v1",numeric_profile=profile,
                source_inventory=expected["original_runtime_inventory"],
                module_origins=origins,mapped_paths=sorted(mapped),files=files,
                cumulative_runtime_file_bytes=READ_BYTES,cumulative_maps_bytes=MAP_BYTES,
                kernel_FD_to_named_file_identity_claim=False,
                scope="stable pinned runtime files and actual module/mapped names; no selected owner attestation")
