"""Evaluation only. Index, split and labels never enter the image recognizer."""
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile
import numpy as np
from front import HERE,check

URL='https://archive.ics.uci.edu/static/public/72/multiple+features.zip'
PACK=HERE/'.scratch'/'multiple+features.zip'
TAG=b'joint_external-v1/'


def split():
    # Assign slots by public index alone, then shuffle each across all classes.
    def key(tag):
        return lambda i:sha256(TAG+tag+i.to_bytes(2,'big')).digest()
    first,rest=[],[]
    for k in range(10):
        group=sorted(range(200*k,200*(k+1)),key=key(b'split/'))
        first.extend(group[:50])
        rest.extend(group[50:])
    return sorted(first,key=key(b'order/')),sorted(rest,key=key(b'order/'))


def raw():
    check(PACK.is_file() and not PACK.is_symlink() and PACK.stat().st_size<10000000)
    with ZipFile(PACK) as z:
        info,=[t for t in z.infolist() if t.filename in ('mfeat-pix','mfeat/mfeat-pix')]
        check(1000000<info.file_size<2000000)
        buf=z.read(info)
    return buf


def pin():
    return dict(archive=sha256(PACK.read_bytes()).hexdigest(),pixel=sha256(raw()).hexdigest())


def subset(tag):
    check(tag in ('dev','held'))
    rows=raw().splitlines()
    check(len(rows)==2000)
    selected=split()[int(tag=='held')]
    images=[]
    for i in selected:
        a=rows[i].split()
        check(len(a)==240 and all(t in (b'0',b'1',b'2',b'3',b'4',b'5',b'6') for t in a))
        images.append(np.asarray(a,'u1').reshape(16,15))
    return images,np.asarray(selected)//200
