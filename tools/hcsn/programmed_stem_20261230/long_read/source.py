"""Obtain only the specified public test artifact. No text is printed or serialized here."""
from pathlib import Path
import json,sys,hashlib,tempfile,os
from urllib.request import Request,urlopen
from urllib.parse import urlparse
REV='98d7416c24c778c2fee6e6f3006e7a073259d48f'
BASE='https://huggingface.co/datasets/xiaowu0162/longmemeval-cleaned/resolve/'+REV+'/'
FILES={'s':(277383467,'d6f21ea9d60a0d56f34a05b609c79c88a451d2ae03597821ea3d5a9678c3a442'),
       'm':(2737100077,'9d79e5524794a2e6900a3aa9cb7d9152c5a3e8319c9a87c25494ba1eacee495f')}
def check(v):
    if not v:raise ValueError('input or protocol mismatch')
def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for b in iter(lambda:f.read(1<<20),b''):h.update(b)
    return h.hexdigest()
def verify(k,p):
    n,h=FILES[k]
    check(not p.is_symlink() and p.is_file() and p.stat().st_size==n and digest(p)==h)
    return h
def download(k,p):
    n,h=FILES[k]
    if p.exists():return verify(k,p)
    url=BASE+'longmemeval_'+k+'_cleaned.json'
    with tempfile.TemporaryDirectory(dir=p.parent) as temp:
        temp=Path(temp)/'body'
        with urlopen(Request(url,headers={'Accept-Encoding':'identity'}),timeout=90) as f,temp.open('xb') as g:
            check(f.status==200 and urlparse(f.url).scheme=='https')
            for block in iter(lambda:f.read(1<<20),b''):
                check(g.tell()+len(block)<=n)
                g.write(block)
        verify(k,temp)
        os.link(temp,p)
    return verify(k,p)
def stream(k,p):
    verify(k,p)
    # Incremental UTF-8 array reader with at most one incomplete record.
    dec=json.JSONDecoder()
    buf=''
    state=0
    n=0
    with p.open(encoding='utf8') as f:
        while True:
            b=f.read(1<<20)
            buf=(buf+b).lstrip()
            while buf:
                if state==0:
                    check(buf[0]=='[')
                    state=1
                    buf=buf[1:].lstrip()
                elif state==1:
                    try:q,i=dec.raw_decode(buf)
                    except json.JSONDecodeError:break
                    check(type(q)==dict)
                    n+=1
                    yield q
                    buf=buf[i:].lstrip()
                    state=2
                elif state==2:
                    check(buf[0] in ',]')
                    state=1 if buf[0]==',' else 3
                    buf=buf[1:].lstrip()
                else:raise ValueError('trail')
            if not b:break
            check(len(buf)<50*(1<<20))
    check(not buf and state==3 and n==500)
if __name__=='__main__':print(download(sys.argv[1],Path(sys.argv[2])))
