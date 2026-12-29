"""Project already retained experiment records. No remote access, writes or test execution."""
import base64
import hashlib
import json
import lzma
from pathlib import Path
import re

SEALS={'disc137':'22f7a66cb98c1e5af70470cd85a8886e0bfcc5dbd765436b494763086a960998',
       'journalproof181':'713ff0bc4e09c655a50cecaee2001ed2e755bef2ed2dc0a5e22a568b6c58f2d8'}
COPIES={'disc137':['rog-d137matA-succeeded.json','rog-d137replay-succeeded.json','probe.c','schema.h','publication.json'],
        'journalproof181':['announcements.csv','queries.csv','results.json','tests.csv','sizes.csv','receipts.json','experiment.patch']}


def sha(b):
    return hashlib.sha256(b).hexdigest()


def need(test, reason):
    if not test:
        raise ValueError(reason)


def parse_manifest(name,text):
    need(sha(text.encode())==SEALS[name], 'prior manifest')
    files={}
    for line in text.splitlines():
        h,fn=line.split('  ')
        fn=fn.removeprefix('./')
        need(re.fullmatch('[0-9a-f]{64}',h) and Path(fn).name==fn and fn not in files,'prior member')
        files[fn]=h
    return files


def historical(stage,device):
    job=device+'-s124disprogress'
    raw=(stage/'logs'/(job+'-succeeded.json')).read_bytes()
    source=(stage/'runs'/(job+'.py')).read_bytes()
    status=json.loads(raw)
    need(status['host']==device and status['state']=='succeeded' and status['exit']==0,'historical device')
    need(status['job_id']==(stage/'runs'/(job+'.job')).read_text().strip(),'device job')
    lines=[l for l in source.decode().splitlines()if l.startswith(('w=base/',"print('fs',"))]
    [result]=re.findall(r'^fs (\w+ \d+:\d+)$',status['output'],re.M)
    return dict(log_sha256=sha(raw),script_sha256=sha(source),source_lines=lines,result=result)


def placement(stage,device):
    job=device+'-s192stores'
    raw=(stage/'logs'/(job+'-succeeded.json')).read_bytes()
    script=(stage/'runs'/(job+'.py')).read_text()
    receipt=json.loads(raw)
    need(receipt['job_id']==(stage/'runs'/(job+'.job')).read_text().strip(),'mount job')
    need(receipt['host']==device and receipt['state']=='succeeded' and receipt['exit']==0,'direct placement')
    return dict(receipt_sha256=sha(raw),output=receipt['output'],script_sha256=sha(script.encode()),
                inspection=script[script.index('import stat'):])



def capture(stage):
    source={}
    for name in SEALS:
        here=stage/name
        text=(here/'SHA256SUMS').read_text()
        paths=parse_manifest(name,text)
        for fn,digest in paths.items():
            p=here/fn
            need(not p.is_symlink() and sha(p.read_bytes())==digest,'prior input '+fn)
        source[name]={'SHA256SUMS':text,**{fn:(here/fn).read_text()for fn in COPIES[name]}}
    source['mount124']={d:historical(stage,d)for d in ('rog','desktop')}
    source['stores192']={d:placement(stage,d)for d in ('rog','desktop','ai395')}
    source['launch']={d:(stage/'journal181'/(d+'.py')).read_text()for d in ('rog','desktop')}
    return source


def encode(data):
    return base64.b64encode(lzma.compress(json.dumps(data,sort_keys=True,separators=(',',':')).encode()))+b'\n'
