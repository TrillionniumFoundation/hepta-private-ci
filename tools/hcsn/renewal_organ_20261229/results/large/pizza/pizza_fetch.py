"""Download verified official public blobs only. No interpretation of data lines."""
from pathlib import Path
import json,urllib.request,hashlib,time,os
ROOT=Path(__file__).resolve().parent
SRC=ROOT/'corpus'
META=json.loads((ROOT/'pizza_blobs.json').read_bytes())


def sha(b):
    return hashlib.sha256(b).hexdigest()


def verify(b,obj,n):
    return len(b)==n and hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==obj


def get(rel):
    pin,n=next((g,s)for p,g,s in META['blobs']if p==rel)
    b=(SRC/rel).read_bytes()
    if not verify(b,pin,n):raise ValueError('blob '+rel)
    return b


def stage(*,test=False):
    os.umask(0o077)
    SRC.mkdir(exist_ok=True)
    for rel,pin,n in sorted(META['blobs'],key=lambda z:(z[0]!='data/PIZZA_dev.json',z[0].startswith('utils/catalogs/')is False)):
        if rel=='data/PIZZA_test.json'and not test:continue
        f=SRC/rel
        if not f.exists():
            url='https://raw.githubusercontent.com/'+META['repository']+'/'+META['commit']+'/'+rel
            with urllib.request.urlopen(url,timeout=40)as r:
                data=r.read(n+1)
            if not verify(data,pin,n):raise ValueError('download '+rel)
            f.parent.mkdir(exist_ok=True,parents=True)
            with f.open('xb')as h:h.write(data)
            time.sleep(.3)
        b=get(rel)
        print(rel,len(b),sha(b),flush=True)


if __name__=='__main__':
    import sys
    stage(test='--test'in sys.argv)
