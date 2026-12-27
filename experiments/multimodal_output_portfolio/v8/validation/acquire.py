"""Acquire only the frozen MPEGs. No ASR or target scoring in this program."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import re
import struct
import sys
import time
import urllib.error
import zlib
from grid_ranges_v2 import GridArchive, index

SPEAKERS=tuple(f's{s}' for s in range(22,35))
SALT='hepta-8c8834e-grid-fresh-v1'


def digest(b):
    return hashlib.sha256(b).hexdigest()


def freeze(f,content):
    if f.exists():
        if f.read_bytes()!=content:
            raise ValueError('immutable artifact changed')
    else:
        with f.open('xb') as out:
            out.write(content)


def render(x):
    return (json.dumps(x,sort_keys=True,separators=(',',':'))+'\n').encode()


def download(func):
    for attempt in range(6):
        try:
            return func()
        except (OSError,EOFError,TimeoutError) as exc:
            if attempt==5:
                raise
            delay=min(2**attempt,30)
            if isinstance(exc,urllib.error.HTTPError):
                if exc.code not in (408,429,500,502,503,504):
                    raise
                r=exc.headers.get('Retry-After','')
                if r.isdigit():
                    delay=max(delay,int(r))
            time.sleep(delay)


def fetch_member(folder,archive,row):
    speaker=Path(archive['name']).stem
    name=row['name']
    dst=folder/'originals'/name
    dst.parent.mkdir(exist_ok=True,parents=True)
    if dst.exists():
        data=dst.read_bytes()
    else:
        src=object.__new__(GridArchive)
        src.name=archive['name']
        src.url='https://zenodo.org/records/3625687/files/'+src.name+'?download=1'
        src.bytes_read=src.requests=0
        a=row['header_offset']
        b=min(archive['length']-1,a+row['compressed']+4125)
        payload,size=download(lambda:src.fetch(a,b))
        fields=struct.unpack_from('<IHHHHHIIIHH',payload)
        k,h=fields[-2:]
        assert size==archive['length'] and payload[:4]==b'PK\x03\x04'
        assert fields[3] in (0,8) and payload[30:30+k].decode()==name
        body=payload[30+k+h:30+k+h+row['compressed']]
        assert len(body)==row['compressed']
        data=zlib.decompress(body,-15) if fields[3]==8 else body
    assert len(data)==row['size'] and f'{zlib.crc32(data):08x}'==row['crc32']
    freeze(dst,data)
    return dict(speaker=speaker,stem=Path(name).stem,original_video_sha256=digest(data))


def select(speaker,archive):
    members={Path(r['name']).stem:r for r in archive['members']
             if re.fullmatch(speaker+r'/[blps][bgrw][abiw][a-z][z1-9][anps]\.mpg',r['name'])}
    assert len(members)>=32
    out=[]
    for c in 'bgrw':
        for p in 'abiw':
            group=[k for k in members if k[1:3]==c+p]
            assert len(group)>=2
            chosen=sorted(group,key=lambda k:(digest(f'{SALT}|{speaker}|{k}'.encode()),k))[:2]
            out.extend(members[k] for k in chosen)
    return out


def get_speaker(folder,speaker):
    path=folder/(speaker+'.index.json')
    if not path.exists():
        freeze(path,render(download(lambda:index(speaker+'.zip'))))
    archive=json.loads(path.read_bytes())
    selected=select(speaker,archive)
    freeze(folder/(speaker+'.selected.json'),render(selected))
    rows=[fetch_member(folder,archive,r) for r in selected]
    freeze(folder/(speaker+'.done.json'),render(rows))
    print(speaker,len(rows),digest(render(rows)),flush=True)
    return rows


def main(folder):
    if not __debug__:
        raise SystemExit('assertions required')
    folder.mkdir(exist_ok=True,parents=True)
    with ThreadPoolExecutor(3) as executor:
        jobs=[executor.submit(get_speaker,folder,s) for s in SPEAKERS]
        speakers=[f.result() for f in jobs]
    rows=sum(speakers,[])
    assert len(rows)==len({x['original_video_sha256'] for x in rows})==416
    freeze(folder/'cohort.json',render(rows))
    print(json.dumps(dict(clips=len(rows),cohort_sha256=digest(render(rows)),
                          index_hashes=[digest((folder/(s+'.index.json')).read_bytes()) for s in SPEAKERS])))


if __name__=='__main__':
    main(Path(sys.argv[1]))
