"""Retrieve only the intended members from the pinned Dr.Spider research archive."""
from pathlib import Path
import urllib.request,hashlib,gzip,tarfile,json,os,tempfile
SOURCE='https://media.githubusercontent.com/media/awslabs/diagnostic-robustness-text-to-sql/c64694a4a278ab0faff08ce7a3501d46f458b431/data.tar.gz'
SIZE=168450638
DIGEST='d0f47e4d2c9202f4fd2d956a34e9dd1ff8180c1c9e58cf5b530c13fefaaa3ba9'
def need(ok,msg):
    if not ok:raise ValueError(msg)
def sha(b):return hashlib.sha256(b).hexdigest()
class Archive:
    def __init__(self,f):self.f=f;self.h=hashlib.sha256();self.n=0
    def read(self,n):
        data=self.f.read(n);self.n+=len(data);self.h.update(data)
        need(self.n<=SIZE,'archive size')
        return data
def fetch(folder):
    folder.mkdir(mode=0o700)
    meta={};members={};total=0
    with urllib.request.urlopen(SOURCE,timeout=90)as f:
        need(f.status==200,'status')
        stream=Archive(f)
        with tarfile.open(fileobj=stream,mode='r|gz',bufsize=262144)as obj:
            for z in obj:
                if not z.isfile():continue
                name=z.name.removeprefix('./')
                parts=name.split('/')
                category=parts[0]
                meta[category]=meta.get(category,0)+z.size
                if any(p.startswith('.')for p in parts):continue
                if not (name.endswith('.json') and len(parts)<=2 or category.lower() in ('spider-dev','spider_dev','spider')and name.endswith('.sqlite')):continue
                total+=z.size
                need(0<z.size<67108864 and total<=170000000 and name not in members,'member')
                b=obj.extractfile(z).read()
                need(len(b)==z.size,'short read')
                key=sha(b)
                out=folder/(key+'.gz')
                if not out.exists():out.open('xb').write(gzip.compress(b,compresslevel=2,mtime=0))
                members[name]=[key,len(b)]
        while stream.read(262144):pass
    need(stream.n==SIZE and stream.h.hexdigest()==DIGEST,'source')
    rec=dict(source=SOURCE,bytes=SIZE,sha256=DIGEST,category_sizes=meta,members=members)
    (folder/'manifest.json').open('x').write(json.dumps(rec,sort_keys=True,indent=1)+'\n')
    return rec
