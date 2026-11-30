"""Refresh all reachable object counts and independently hash added/removed payloads.

Pass a blobless Git mirror of the origin, the two immutable ref advertisements,
the previous full-cold receipt and an output directory.
No changes are made to the upstream. Missing payloads are fetched in batches.
"""
import argparse
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
from refresh import MARKER, advertisement, digest

def readraw(path):
    return gzip.decompress(path.read_bytes()) if path.suffix == '.gz' else path.read_bytes()
def lines(rows):
    return b''.join(r+b'\n' for r in sorted(rows))
def git(repo, *cmd, data=None):
    return subprocess.check_output(['git','--no-lazy-fetch','-C',str(repo),*cmd],input=data)
def backed(repo, ids):
    if not ids:return
    results=git(repo,'cat-file','--batch-check=%(objectname) %(objecttype)',data=lines(ids)).splitlines()
    missing=[row.split()[0] for row in results if row.endswith(b' missing')]
    for i in range(0,len(missing),150):
        subprocess.run(['git','-C',str(repo),'-c','gc.auto=0','fetch','--quiet','--no-tags','--no-auto-maintenance','--no-write-fetch-head','--filter=blob:none','--stdin','origin'],input=lines(missing[i:i+150]),check=True)
def graph(repo,roots,meta=False):
    opts=['--filter=blob:none'] if meta else ['--missing=print']
    out=git(repo,'rev-list','--objects','--no-object-names',*opts,'--stdin',data=lines(roots))
    return {r.removeprefix(b'?') for r in out.splitlines()}
def inventory(repo,ad):
    roots={v.encode() for v in advertisement(ad).values()}
    backed(repo,roots)
    meta=graph(repo,roots,True)
    allobjs=graph(repo,roots)
    trees=set(git(repo,'cat-file','--batch-check=%(objectname)',data=lines({r+b'^{tree}' for r in roots})).splitlines())
    if not trees<=meta:raise ValueError('unresolved advertised tree')
    tips=graph(repo,trees)-meta
    blobs=allobjs-meta
    if not tips<=blobs:raise ValueError('tip membership')
    return dict(meta=meta,blobs=blobs,tips=tips),len(trees)
def objects(repo, ids):
    with tempfile.TemporaryFile() as req:
        req.write(lines(ids))
        req.seek(0)
        with subprocess.Popen(['git','--no-lazy-fetch','-C',str(repo),'cat-file','--batch'],stdin=req,stdout=subprocess.PIPE) as p:
            for oid in sorted(ids):
                actual,kind,n=p.stdout.readline().split()
                if oid != actual: raise ValueError((oid,actual))
                raw=p.stdout.read(int(n))
                if len(raw) != int(n) or p.stdout.read(1)!=b'\n':raise ValueError('short Git object')
                if hashlib.sha1(kind+b' '+n+b'\0'+raw).hexdigest().encode()!=oid:raise ValueError('Git object identity mismatch')
                yield oid,kind,raw
        if p.returncode:raise ValueError('git cat-file failed')
def main():
    ap=argparse.ArgumentParser()
    for name in ('mirror','previous','current','prior_receipt','output'):ap.add_argument(name,type=Path)
    args=ap.parse_args()
    source=json.loads(args.prior_receipt.read_text()); old_ad=readraw(args.previous); cur_ad=readraw(args.current)
    assert digest(old_ad)==source['advertisement_sha256']
    old,old_trees=inventory(args.mirror,old_ad);cur,cur_trees=inventory(args.mirror,cur_ad)
    assert old_trees==source['root_trees']
    assert len(old['meta'])==sum(source['metadata_by_type'].values())
    assert len(old['blobs'])==source['history']['distinct']
    assert len(old['tips'])==source['tip']['distinct']
    delta_keys={k:(cur[k]-old[k],old[k]-cur[k]) for k in cur}
    payloads=set.union(*(s for k in ('tips','blobs') for s in delta_keys[k]))
    backed(args.mirror,payloads)
    rows={}
    for oid,typ,raw in objects(args.mirror,payloads):
        assert typ==b'blob'
        text=b'\0' not in raw
        rows[oid]=[len(raw),digest(raw),int(text),int(text and MARKER.search(raw) is not None)]
    meta_hash=hashlib.sha256();prior_meta_hash=hashlib.sha256();meta_types=Counter();updated_meta={}
    for oid,typ,raw in objects(args.mirror,cur['meta']|delta_keys['meta'][1]):
        salt=b'\t'.join([oid,typ,str(len(raw)).encode(),digest(raw).encode()])+b'\n'
        if oid in old['meta']:
            prior_meta_hash.update(salt)
        if oid in cur['meta']:
            meta_hash.update(salt);meta_types[typ.decode()]+=1
        if oid in delta_keys['meta'][0] or oid in delta_keys['meta'][1]: updated_meta[oid.decode()]=salt.decode().strip().split('\t')[1:]
    if prior_meta_hash.hexdigest()!=source['metadata_row_sha256']:
        raise ValueError('previous full metadata digest mismatch')
    out=dict(prior_full_metadata_row_sha256=prior_meta_hash.hexdigest(),prior_advertisement_sha256=digest(old_ad),current_advertisement_sha256=digest(cur_ad),advertised_root_trees=cur_trees,metadata_types=dict(meta_types),full_metadata_row_sha256=meta_hash.hexdigest(),scopes={})
    for k,prev_name in [('blobs','history'),('tips','tip')]:
        plus,minus=delta_keys[k];before=source[prev_name]
        def stats(ids):
            return dict(distinct=len(ids),bytes=sum(rows[o][0] for o in ids),hcsn_marker_objects=sum(rows[o][3] for o in ids))
        add=stats(plus);removed=stats(minus)
        actual={s:before[s]+add[s]-removed[s] for s in add}
        assert actual['distinct']==len(cur[k])
        out['scopes'][prev_name]=dict(added=add,removed=removed,current=actual,sorted_id_sha256=digest(lines(cur[k])),unchanged=actual['distinct']-add['distinct'])
    changes={k:{'added':[o.decode() for o in sorted(plus)],'removed':[o.decode() for o in sorted(minus)]} for k,(plus,minus) in delta_keys.items()}
    args.output.mkdir(exist_ok=True,parents=True)
    for filename,v in [('history-refresh.json',out),('delta-objects.json',changes),('delta-metadata.json',updated_meta),('delta-blobs.json',{o.decode():v for o,v in rows.items()})]:
        (args.output/filename).write_text(json.dumps(v,sort_keys=True,indent=2)+'\n')
    print(json.dumps(out,sort_keys=True))
if __name__=='__main__':main()
