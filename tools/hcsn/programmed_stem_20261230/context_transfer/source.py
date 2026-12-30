"""Read only frozen public shards. No redirects, output file or HTTP cache."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha1,sha256
import json
from pathlib import Path
import re
import time
from urllib.request import build_opener, HTTPRedirectHandler

ORIGIN='google-research-datasets/dstc8-schema-guided-dialogue'
REV='e852981ae34990f4358979625854259302feaa78'
ROOT='https://raw.githubusercontent.com/'+ORIGIN+'/'+REV+'/'
MANIFEST=Path(__file__).resolve().with_name('SOURCE.json')


class Static(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        raise ValueError('redirect refused')


def manifest():
    src=json.loads(MANIFEST.read_bytes())
    if src['origin']!=ORIGIN or src['commit']!=REV:
        raise ValueError('source mismatch')
    names={}
    for part,count in [('test',34),('train',127)]:
        names[part]=[part+'/schema.json']+[part+'/dialogues_%03d.json'%i for i in range(1,count+1)]
    v={p:(n,oid) for p,oid,n in src['sources']}
    if len(v)!=len(src['sources']) or sorted(v)!=sorted(names['test']+names['train']):
        raise ValueError('source coverage')
    return {k:[(p,*v[p]) for p in group] for k,group in names.items()}


def load(item):
    path,size,oid=item
    if not re.fullmatch(r'(test|train)/(schema|dialogues_[0-9]{3})\.json',path):
        raise ValueError('unexpected resource')
    last=None
    for attempt in range(4):
        try:
            with build_opener(Static).open(ROOT+path,timeout=35) as f:
                raw=f.read(size+1)
            if len(raw)!=size or sha1(b'blob %d\0'%len(raw)+raw).hexdigest()!=oid:
                raise ValueError('blob mismatch')
            return sha256(raw).hexdigest(),json.loads(raw)
        except OSError as e:
            last=e
            if attempt<3:
                time.sleep(1+attempt)
    raise RuntimeError(path+' failed to load') from last


def first(item):
    digest,rows=load(item)
    keys=set()
    kept=[]
    omitted={}
    for i,d in enumerate(rows):
        if d['dialogue_id'] in keys:
            raise ValueError('duplicate dialogue within shard')
        keys.add(d['dialogue_id'])
        t=next((u for u in d['turns'] if u['speaker']=='USER'),None)
        if not t or len(t['frames'])!=1:
            why='no_user' if not t else 'not_one_frame'
        elif t['frames'][0]['state']['active_intent']=='NONE':
            why='no_active'
        else:
            f=t['frames'][0]
            kept.append((i,d['dialogue_id'],t['utterance'],f))
            continue
        omitted[why]=omitted.get(why,0)+1
    return item[0],digest,keys,kept,omitted


def batches(group):
    with ThreadPoolExecutor(max_workers=3) as pool:
        for k in range(0,len(group),6):
            yield from pool.map(first,group[k:k+6])
