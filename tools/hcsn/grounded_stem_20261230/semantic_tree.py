"""Observation-only view of the frozen desktop shortlist for functional proposals."""
from collections import defaultdict
from hashlib import sha256,sha1
from pathlib import Path
import gzip
import json
import tarfile
import urllib.request
from desktop_measure import NEW as SECOND,source,tree,checked,need,digest

FIRST=source.EVAL
FRESH='20261118T050703-0006'
FRESH_PIN={FRESH+'.a11y.tar':(15042560,'sha256','d9a2d80edda63feaba33bd1dd8da0755c22167215666453cfa0ed415c8c47624'),
           FRESH+'.jsonl':(8259228,'git_blob','c96e2fab631256d556d668a01bbc2048b15437c6')}


def read(root,name,download=False):
    if name not in FRESH_PIN:
        return checked(root,name,download)
    size,method,pin=FRESH_PIN[name]
    def validate(raw):
        actual=sha256(raw).hexdigest() if method=='sha256' else sha1(
            b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
        need(len(raw)==size and actual==pin,'source does not match public metadata')
    path=root/name
    if download and not path.exists():
        root.mkdir(exist_ok=True,parents=True)
        with urllib.request.urlopen(source.URL+name,timeout=120) as stream:
            payload=stream.read(size+1)
        validate(payload)
        with path.open('xb') as f:
            f.write(payload)
    validate(path.read_bytes())
    return path


def selection(root,shard,download=False):
    order=(source.DEV,FIRST,SECOND,FRESH)
    need(shard in order[1:],'unknown evaluation source')
    seen=set()
    for old in order[:order.index(shard)]:
        with read(root,old+'.jsonl',download).open('rb') as f:
            seen.update(json.loads(line)['meta']['dhash'] for line in f)
    records=read(root,shard+'.jsonl',download)
    archive=read(root,shard+'.a11y.tar',download)
    selected,eligible=source.index(records,seen)
    return records,archive,selected,eligible


def aligned(ui,w,h,q,scale):
    """Reassociate role and display title with the exact immutable centres, even after truncation."""
    obs=tree.prepare(ui,w,h,q,scale)
    old,popup=tree.selectable(ui,w,h,q,scale)
    base=[old[(*n['xy'],source.text(n['text']))] for n in obs['obs']['nodes']]
    keys={c['identity'] for c in base}
    valid=lambda c: 0<=c['xy'][0]<w and 0<=c['xy'][1]<h
    tail=[c for c in [*old.values(),*popup.values()] if c['identity'] not in keys and valid(c)]
    tail.sort(key=lambda c:(c['rank'],c['popup']),reverse=True)
    order={}
    for c in [*base,*tail]:
        if valid(c):
            order.setdefault(c['identity'],c)
    controls=list(order.values())[:64]
    need([list(c['xy']) for c in controls]==obs['all_xy'][:64] and
         [tree.features(c,q,w,h) for c in controls]==obs['bits'],'frozen candidate mismatch')
    return dict(q=q,nodes=[(c['label'],c['role'],list(c['xy']),bits)
                            for c,bits in zip(controls,obs['bits'],strict=True)])


def observations(root,shard,download=False):
    data,archive,selected,eligible=selection(root,shard,download)
    positions=dict(selected)
    out={}
    with data.open('rb') as f,tarfile.open(archive,'r:') as a:
        for i,line in enumerate(f):
            if i not in positions:
                continue
            r=json.loads(line)
            width,height,ref=source.columns(r)
            part,member=ref.split(':',1)
            need(part==archive.name,'wrong archive')
            with a.extractfile(member) as raw:
                ui=json.loads(gzip.decompress(raw.read()))
            q=r['questions'][positions[i]]['text']
            out[i]=aligned(ui,width,height,q,r['meta']['scale'])
    return [out[i] for i,_ in selected],selected,eligible


def direct(root,shards,download=False):
    """Exact dictionary baseline. Never use future rows or unselected old examples."""
    need(tuple(shards) in ((FIRST,),(SECOND,),(FIRST,SECOND)),'invalid dictionary sources')
    pairs=defaultdict(set)
    rows=0
    for shard in shards:
        data,archive,selected,_=selection(root,shard,download)
        positions=dict(selected)
        with data.open('rb') as f,tarfile.open(archive,'r:') as a:
            for i,line in enumerate(f):
                if i not in positions:
                    continue
                r=json.loads(line)
                q=r['questions'][positions[i]]
                if q['kind']!='function' or not q['present']:
                    continue
                part,member=r['a11y'].split(':',1)
                need(part==archive.name,'wrong archive')
                with a.extractfile(member) as raw:
                    ui=json.loads(gzip.decompress(raw.read()))
                node=next(k for k in ui['nodes'] if k['i']==q['meta']['el'])
                pairs[tree.title(q['text'])].add((tree.title(node['name']),node['role']))
                rows+=1
    kept={q:next(iter(values)) for q,values in pairs.items() if len(values)==1}
    return kept,dict(sources=list(shards),examples=rows,entries=len(kept),ambiguous=len(pairs)-len(kept),
                     table_digest=digest(kept))


def references(root,shard,selected):
    """Called only after all predictions are sealed."""
    positions=dict(selected)
    labels={}
    with read(root,shard+'.jsonl').open('rb') as f:
        for i,line in enumerate(f):
            if i in positions:
                q=json.loads(line)['questions'][positions[i]]
                need(type(q['present']) is bool and q['present']==(q['box'] is not None),'annotation')
                labels[i]=(q['kind'],q['box'])
    return [labels[i] for i,j in selected]
