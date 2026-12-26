"""Recover only the two pinned native libraries to an empty private directory."""
import argparse
import base64
import hashlib
import os
from pathlib import Path
import zipfile

LOCK = [
    ('numpy-2.4.6','numpy.libs/libgfortran-040039e1-0352e75f.so.5.0.0',
     2833617,'xgkASOzMdjUiwS7wFvgdprYnyzoET1XPBHmoOcQcCYA'),
    ('pillow-13.0.0','pillow.libs/libXau-154567c4.so.6.0.0',
     2100545,'i1qTRpgF01UEcXZmltR1XwW8bKBYfyLAMDfKfRJUXIs')]


def recover(src,dest):
    os.umask(0o077)
    dest.mkdir(mode=0o700)
    for prefix,member,expected,sha in LOCK:
        wheel,=src.glob(prefix+'-cp312-cp312*manylinux*x86_64.whl')
        with zipfile.ZipFile(wheel) as bundle:
            if bundle.getinfo(member).file_size!=expected:
                raise ValueError("size")
            raw=bundle.read(member)
        if base64.urlsafe_b64encode(hashlib.sha256(raw).digest()).rstrip(b'=').decode()!=sha:
            raise ValueError("digest")
        out=dest/Path(member).name
        with out.open("xb") as f:
            f.write(raw)
        if out.read_bytes()!=raw:
            raise ValueError("readback")
        print(out.name,len(raw),hashlib.sha256(raw).hexdigest())


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('src',type=Path)
    p.add_argument('dest',type=Path)
    a=p.parse_args()
    recover(a.src,a.dest)
