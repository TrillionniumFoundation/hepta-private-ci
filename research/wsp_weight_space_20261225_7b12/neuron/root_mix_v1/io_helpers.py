"""Durable bounded outputs for the one-dimensional mixture study."""
import json
import os
from pathlib import Path
import codec

def persist(path,value,binary=False):
    path=Path(path)
    raw=value if binary else (json.dumps(value,sort_keys=True,separators=(',',':'))+'\n').encode()
    assert len(raw)<4*1024**2
    temp=path.with_suffix(path.suffix+'.tmp')
    with temp.open('xb') as stream:
        stream.write(raw);stream.flush();os.fsync(stream.fileno())
    os.replace(temp,path)
    fd=os.open(path.parent,os.O_RDONLY)
    try:os.fsync(fd)
    finally:os.close(fd)
    return {'file':path.name,'bytes':len(raw),'sha256':codec.sha(raw)}
