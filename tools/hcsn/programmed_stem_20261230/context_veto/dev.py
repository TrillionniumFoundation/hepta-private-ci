"""Development partition of the same Google source. No other URL is accepted."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha1,sha256
from pathlib import Path
from urllib.request import Request,build_opener
import json,gzip,time,sys
from http.client import IncompleteRead
from context_transfer import source as S
from context_transfer.model import need,key,predict,params
from context_transfer.run import encoded

HERE=Path(__file__).resolve().parent


def manifest():
    src=json.loads((HERE/'DEV.json').read_bytes())
    need(src['origin']==S.ORIGIN and src['commit']==S.REV)
    expected=['dev/dialogues_%03d.json'%i for i in range(1,21)]+['dev/schema.json']
    need([x[0] for x in src['manifest']]==expected)
    return src['manifest']


def read(item):
    need(item in manifest())
    path,n,blob=item
    for attempt in range(4):
        try:
            req=Request(S.ROOT+path,headers={'Accept-Encoding':'gzip'})
            with build_opener(S.Static).open(req,timeout=75) as f:
                need(f.status==200)
                encoding=f.headers.get('Content-Encoding','identity')
                if encoding=='gzip':
                    with gzip.GzipFile(fileobj=f) as z:
                        raw=z.read(n+1)
                else:
                    need(encoding=='identity')
                    raw=f.read(n+1)
                if len(raw)!=n:
                    raise OSError('incomplete transport')
            need(sha1(b'blob %d\0'%len(raw)+raw).hexdigest()==blob)
            return path,sha256(raw).hexdigest(),json.loads(raw)
        except (OSError,IncompleteRead,EOFError):
            if attempt==3:
                raise
            time.sleep(attempt+1)


def panel(exclude,parents):
    items=manifest()
    path,h,defs=read(items[-1])
    valid={s['service_name']+'.'+i['name'] for s in defs for i in s['intents']}
    digest=sha256(encoded([path,h]))
    out=[]
    prior=0
    seen=set()
    duplicate=0
    total=0
    inactive=0
    with ThreadPoolExecutor(max_workers=3) as pool:
        def chunks():
            for j in range(0,20,3):
                yield from pool.map(read,items[j:min(20,j+3)])
        for path,h,rows in chunks():
            digest.update(encoded([path,h]))
            for d in rows:
                total+=1
                t=next((x for x in d['turns'] if x['speaker']=='USER'),None)
                if not t or len(t['frames'])!=1 or t['frames'][0]['state']['active_intent']=='NONE':
                    inactive+=1
                    continue
                f=t['frames'][0]
                s=t['utterance']
                need(f['service']+'.'+f['state']['active_intent'] in valid)
                k=key(s)
                if not k or k in exclude:
                    prior+=1
                    continue
                if k in seen:
                    duplicate+=1
                    continue
                seen.add(k)
                p=predict(s,parents)
                outputs={j:params(j,s) for j in sorted(set(p)) if j>=0}
                out.append((s,f,p,outputs))
    need(total==prior+duplicate+inactive+len(out))
    return out,dict(inputs=digest.hexdigest(),total=total,filtered=prior,duplicates=duplicate,
                    inactive=inactive,n=len(out))
