"""Read-only inspection of byte-pinned archives. Nothing is extracted or executed."""
from collections import Counter
from hashlib import sha256
from io import BytesIO
import json
from pathlib import PurePosixPath
import zipfile


def need(test, detail):
    if not test:
        raise ValueError(detail)


def unique(pairs):
    value = {}
    for k,v in pairs:
        need(k not in value,'duplicate key')
        value[k] = v
    return value


def parse(raw):
    return json.loads(raw,object_pairs_hook=unique)


def pin(raw, header):
    need(len(raw)==header['bytes'] and sha256(raw).hexdigest()==header['sha256'],'pinned bytes')
    return raw


def archive(raw, size, digest, count):
    pin(raw,{'bytes':size,'sha256':digest})
    with zipfile.ZipFile(BytesIO(raw)) as z:
        names = z.namelist()
        need(len(names)==len(set(names))==count,'member count')
        need(sum(i.file_size for i in z.infolist())<96000000,'size')
        for name in names:
            p=PurePosixPath(name)
            need(not p.is_absolute() and p.as_posix()==name and '..' not in p.parts and
                 chr(92) not in name,'non-canonical file')
        return {k:z.read(k) for k in names}


def inventory(files, rows, key, meta):
    names=[r[key] for r in rows]
    need(len(names)==len(set(names)) and set(names)==set(files)-set(meta),'member inventory')
    need(set(meta)<=set(files),'metadata')
    for row in rows:
        pin(files[row[key]],row)


def stream(raw):
    need(raw.endswith(b'\n'),'incomplete event')
    rows=[parse(x) for x in raw.splitlines()]
    need(rows and [r['sequence'] for r in rows]==list(range(len(rows))),'sequence')
    return rows


def emit(data):
    print(json.dumps(data,sort_keys=True,indent=2,allow_nan=False))
