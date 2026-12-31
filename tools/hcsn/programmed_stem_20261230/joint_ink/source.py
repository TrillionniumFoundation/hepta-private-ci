"""Read only the two explicitly selected compressed trajectory members. Never execute includes."""
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile
import subprocess
import numpy as np

ARCHIVE='1e02bea023613c2b11c9492f6f34caf975420455934f3527d270cee9a1f03b64'
MEMBER='pendigits-orig.{}.Z'
URL='https://archive.ics.uci.edu/static/public/81/pen+based+recognition+of+handwritten+digits.zip'
HERE=Path(__file__).resolve().parent


def need(x):
    if not x:
        raise ValueError('unexpected format or invariant')


def digest(b):
    return sha256(b).hexdigest()


def collect(archive,extension,blind=False):
    need(extension in ('tra','tes') and digest(Path(archive).read_bytes())==ARCHIVE)
    name=MEMBER.format(extension)
    with ZipFile(archive) as z:
        part=z.getinfo(name)
        need(0<part.file_size<1200000)
        packed=z.read(part)
    text=subprocess.run(['gzip','-dc'],input=packed,capture_output=True,check=True,timeout=20).stdout
    paths,targets,groups=[],[],[]
    mapping={}
    points=None
    for line in text.decode('ascii').splitlines():
        f=line.split()
        if not f:continue
        key=f[0]
        if key=='.SEGMENT':
            need(points is None)
            paths.append([])
            if not blind:targets.append(int(f[-1].strip('"')))
        elif key=='.COMMENT' and not blind:
            need(len(f)==4 and len(groups)+1==len(targets) and int(f[1])==targets[-1])
            groups.append(mapping.setdefault(f[2],len(mapping)))
        elif key=='.PEN_DOWN':
            need(points is None)
            points=[]
            paths[-1].append(points)
        elif key=='.PEN_UP':
            need(points)
            points=None
        elif not key.startswith('.'):
            need(len(f)==2 and points is not None)
            x,y=map(int,f)
            points.append([x,-y])
    n,m=(7494,30) if extension=='tra' else (3498,14)
    need(len(paths)==n and points is None and all(paths))
    if not blind:
        need(len(groups)==len(targets)==n and len(mapping)==m and set(targets)==set(range(10)))
    info=dict(archive=ARCHIVE,member=name,compressed=digest(packed),plain=digest(text),
              n=n,groups=None if blind else m,strokes=sum(map(len,paths)),points=sum(len(p) for g in paths for p in g))
    return paths,np.asarray(groups),np.asarray(targets),info
