"""Retrieve a fixed list of public inert source objects into a fresh folder.
On API rate limits, use existing local Git objects from a checkout of the pinned commit.
"""
import argparse,subprocess,hashlib,urllib.request,json,base64
from pathlib import Path
ROOT=Path(__file__).resolve().parent
def get(oid,size,cwd):
    if cwd is not None:return subprocess.check_output(['git','cat-file','blob',oid],cwd=cwd)
    url='https://api.github.com/repos/TrillionniumFoundation/HeptaTorch/git/blobs/'+oid
    with urllib.request.urlopen(url,timeout=60) as f:d=json.load(f)
    if d['sha']!=oid or d['encoding']!='base64':raise ValueError('encoding')
    return base64.b64decode(''.join(d['content'].split()),validate=True)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('data',type=Path)
    p.add_argument('--git',type=Path)
    x=p.parse_args()
    x.data.mkdir(exist_ok=True)
    n=b=0
    for l in (ROOT/'SOURCES.tsv').read_text().splitlines()[1:]:
        k,size,yes,name=l.split('\t')
        if yes!='1':continue
        path=x.data/k
        v=path.read_bytes() if path.exists() else get(k,size,x.git)
        if len(v)!=int(size) or hashlib.sha1(b'blob %d\0'%len(v)+v).hexdigest()!=k:raise ValueError(k)
        if not path.exists():
            with path.open('xb') as f:f.write(v)
        n+=1
        b+=len(v)
    print(n,b)
