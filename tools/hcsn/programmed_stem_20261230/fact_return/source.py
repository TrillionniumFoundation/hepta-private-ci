"""Read only pinned bAbI v1.2 English tasks. Never extract archive paths."""
from pathlib import Path
import hashlib,io,tarfile
from urllib.request import urlopen
PIN='84f5296ab9a1ad0dc9464e08c491d65cd08830fca3acae9ab86f75e0fb81573c'
URLS=('https://s3.amazonaws.com/text-datasets/babi_tasks_1-20_v1-2.tar.gz',)
TASKS=(1,2,3,5,6,7,8,9,11,12,13,14)


def need(ok,k):
    if not ok:
        raise ValueError(k)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def obtain(source):
    if str(source)!='fetch':
        raw=Path(source).read_bytes()
        need(sha(raw)==PIN,'archive pin')
        return raw
    for i,url in enumerate(URLS):
        try:
            with urlopen(url,timeout=180) as f:
                raw=f.read(30000001)
            need(sha(raw)==PIN,'archive pin')
            return raw
        except Exception as e:
            print('public mirror unavailable',i,type(e).__name__,flush=True)
    raise ValueError('no verified source')


def members(raw,split):
    need(sha(raw)==PIN and split in ('train','test'),'archive')
    with tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz') as tar:
        names=tar.getnames()
        for i in TASKS:
            wanted=[k for k in names if k.startswith('tasks_1-20_v1-2/en/qa'+str(i)+'_')
                    and k.endswith('_'+split+'.txt')]
            need(len(wanted)==1,'task identity')
            f=tar.getmember(wanted[0])
            need(f.isfile() and f.size<12_000_000,'bounded task')
            yield i,f.name,tar.extractfile(f).read()
