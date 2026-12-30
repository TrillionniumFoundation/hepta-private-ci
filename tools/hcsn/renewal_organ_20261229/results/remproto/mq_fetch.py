"""Fetch official HF data into a new private temp directory, never execute it."""
from pathlib import Path
from tempfile import mkdtemp
from hashlib import sha256
import sys,os,urllib.request
sys.path.insert(0,str(Path(__file__).resolve().parent))
from mq_pq import ROOT,PINS,filename,need,footer
def download(name):
    f=filename(name)
    n,h=PINS[name]
    request=urllib.request.Request(ROOT+f,headers={'User-Agent':'Hepta-public-protocol/1.0'})
    with urllib.request.urlopen(request,timeout=100)as res:
        need(res.status==200)
        raw=res.read(n+1)
    need(len(raw)==n and sha256(raw).hexdigest()==h)
    return raw
if __name__=='__main__':
    os.umask(0o077)
    need(len(sys.argv)==2 and sys.argv[1]in (*PINS,'all'))
    base=Path(mkdtemp(prefix='mquake-public-',dir='/tmp'))
    for key in (PINS if sys.argv[1]=='all'else[sys.argv[1]]):
        data=download(key)
        with (base/filename(key)).open('xb')as f:f.write(data)
        footer(base,key)
    print(base)
