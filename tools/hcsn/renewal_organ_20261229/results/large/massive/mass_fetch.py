"""Obtain only the two intended languages. Private working copy, no extraction to member paths."""
from pathlib import Path
import urllib.request as req
import tarfile,json,hashlib,collections
URL='https://amazon-massive-nlu-dataset.s3.amazonaws.com/amazon-massive-dataset-1.0.tar.gz'
LOCALES=('en-US','zh-CN')
def need(b,msg):
    if not b:raise ValueError(msg)
def sha(b):return hashlib.sha256(b).hexdigest()
class Source:
    def __init__(self,f):self.f=f;self.h=hashlib.sha256();self.n=0
    def read(self,n):
        x=self.f.read(n)
        self.n+=len(x)
        need(self.n<=39500415,'size')
        self.h.update(x)
        return x
def obtain(d):
    names={}
    with req.urlopen(URL,timeout=45)as f:
        need(f.geturl()==URL,'url')
        g=Source(f)
        with tarfile.open(fileobj=g,mode='r|gz')as archive:
            for item in archive:
                tag=item.name.split('/')[-1]
                if tag not in {s+'.jsonl'for s in LOCALES}:continue
                need(item.isfile()and 0<item.size<=20000000 and tag not in names,'member')
                b=archive.extractfile(item).read()
                need(len(b)==item.size,'length')
                names[tag]=[item.name,sha(b),len(b)]
                (d/tag).open('xb').write(b)
        while g.read(65536):pass
    need(g.n==39500415 and len(names)==2,'archive')
    return dict(url=URL,size=g.n,sha256=g.h.hexdigest(),members=names)
def meta(d):
    for loc in LOCALES:
        cnt=collections.Counter();labs=collections.defaultdict(set)
        for line in (d/(loc+'.jsonl')).read_bytes().splitlines():
            row=json.loads(line)
            need(row['locale']==loc,'locale')
            cnt[row['partition']]+=1
            if row['partition']=='train':labs[row['scenario']].add(row['intent'])
        print(loc,dict(cnt),sorted(row))
        if loc==LOCALES[0]:print(sorted((k,sorted(v))for k,v in labs.items()))
