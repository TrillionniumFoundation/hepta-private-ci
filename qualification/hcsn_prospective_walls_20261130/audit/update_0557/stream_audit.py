"""Audit a fixed advertised Git graph with external sorting and streaming ledger merges."""
import argparse
from collections import Counter,defaultdict
import datetime
import gzip
import hashlib
import heapq
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT))
from refresh import git,join,read_objects,read_refs,MARKER

def external_graph(repo,seeds,flag,path):
    if path.exists():return
    tmp=path.with_suffix('.tmp')
    with seeds.open('rb') as source,tmp.open('wb') as completed:
        rev=subprocess.Popen(['git','-C',str(repo),'rev-list','--no-object-names','--objects',flag,'--stdin'],stdin=source,stdout=subprocess.PIPE)
        strip=subprocess.Popen(['sed',r's/^?//'],stdin=rev.stdout,stdout=subprocess.PIPE)
        rev.stdout.close()
        sort=subprocess.Popen(['sort','-S','8M','-T',str(path.parent),'-u'],stdin=strip.stdout,stdout=completed)
        strip.stdout.close()
        if [sort.wait(),strip.wait(),rev.wait()]!=[0,0,0]:raise RuntimeError('git graph failed')
    tmp.replace(path)
    print('sorted',path.name,path.stat().st_size//41,flush=True)

def subtract(left,right,path):
    if path.exists():return
    tmp=path.with_suffix('.tmp')
    with tmp.open('wb') as out:subprocess.run(['comm','-23',str(left),str(right)],stdout=out,check=True)
    tmp.replace(path)

def compare(base,requested,wanted_hash):
    inserted=[];removed=[];digest=hashlib.sha256()
    with gzip.open(base,'rb') as old,requested.open('rb') as new:
        row=next(old,b'');need=next(new,b'')
        while row or need:
            if row and (not need or row[:40]<need[:40]):
                removed.append(row[:40]);digest.update(row);row=next(old,b'')
            elif need and (not row or need[:40]<row[:40]):
                inserted.append(need[:40]);need=next(new,b'')
            else:
                digest.update(row);row=next(old,b'');need=next(new,b'')
    if digest.hexdigest()!=wanted_hash:raise ValueError('incorrect baseline '+str(base))
    return inserted,removed

def fold(base,inserted,requested,meta=False,wanted=None):
    counts=Counter();n=0;size=0;hits=0;h=hashlib.sha256();selected={}
    with gzip.open(base,'rb') as compressed,requested.open('rb') as new:
        rows=heapq.merge(compressed,sorted(inserted.values()));row=next(rows,b'')
        for need in new:
            while row[:40]<need[:40] and row:row=next(rows,b'')
            if not row or row[:40]!=need[:40]:raise ValueError(('unavailable ledger row',need))
            h.update(row);cells=row.split(b'\t')
            if meta:counts[cells[1].decode()]+=1
            else:
                size+=int(cells[1]);hits+=int(cells[-1]);n+=1
            if wanted and row[:40] in wanted:selected[row[:40]]=row
            row=next(rows,b'')
    return (dict(counts),h.hexdigest()) if meta else (dict(distinct=n,bytes=size,hcsn_marker_objects=hits,row_sha256=h.hexdigest()),selected)

def blobrow(oid,kind,raw):
    assert kind==b'blob'
    plain=b'\0' not in raw
    return b'\t'.join((oid,str(len(raw)).encode(),hashlib.sha256(raw).hexdigest().encode(),str(int(plain)).encode(),str(int(plain and bool(MARKER.search(raw)))).encode()))+b'\n'

def run(args):
    base=args.baseline.resolve();ref=args.advert.resolve();repo=args.repo.resolve();out=args.out.resolve();cache=out/'working';cache.mkdir(parents=True,exist_ok=True)
    prior=json.loads(args.previous.read_text());hashes=dict(metadata=prior['metadata_row_sha256'],history=prior['history']['row_sha256'],tips=prior['tip']['row_sha256'])
    refs=read_refs(ref);seeds=set(refs.values());old=read_refs(base/'ls-remote.tsv');(cache/'seeds').write_bytes(join(seeds))
    roots=git(repo,'cat-file','--batch-check=%(objectname)',stdin=join([oid+b'^{tree}' for oid in seeds])).splitlines()
    assert all(len(oid)==40 for oid in roots);(cache/'roots').write_bytes(join(set(roots)))
    external_graph(repo,cache/'seeds','--filter=blob:none',cache/'meta')
    external_graph(repo,cache/'seeds','--missing=print',cache/'objects')
    external_graph(repo,cache/'roots','--missing=print',cache/'heads')
    subtract(cache/'objects',cache/'meta',cache/'history');subtract(cache/'heads',cache/'meta',cache/'tips')
    fresh={};removed={}
    for key,filename in [('metadata','meta'),('history','history'),('tips','tips')]:
        fresh[key],removed[key]=compare(base/(key+'.tsv.gz'),cache/filename,hashes[key])
        (out/(key+'-removed.txt')).write_bytes(join(removed[key]));print(key,'added',len(fresh[key]),'removed',len(removed[key]),flush=True)
    (out/'tips-added.txt').write_bytes(join(fresh['tips']))
    addedmeta={};addedblobs={}
    def putmeta(oid,kind,raw):addedmeta[oid]=b'\t'.join((oid,kind,str(len(raw)).encode(),hashlib.sha256(raw).hexdigest().encode()))+b'\n'
    def putblob(oid,kind,raw):addedblobs[oid]=blobrow(oid,kind,raw)
    read_objects(repo,fresh['metadata'],putmeta)
    for i in range(0,len(fresh['history']),300):
        ids=fresh['history'][i:i+300];types=git(repo,'cat-file','--batch-check=%(objecttype)',stdin=join(ids)).splitlines()
        miss=[oid for oid,x in zip(ids,types,strict=True) if x!=b'blob']
        if miss:git(repo,'fetch','--no-tags','--no-write-fetch-head','--no-auto-maintenance','--negotiation-tip='+old['HEAD'].decode(),'--stdin','origin',stdin=join(miss))
        read_objects(repo,ids,putblob);print('verified new payloads',i+len(ids),flush=True)
    for name,records in [('metadata',addedmeta),('history',addedblobs)]:
        (out/(name+'-added.tsv')).write_bytes(b''.join(records[o] for o in sorted(records)))
    meta_count,meta_hash=fold(base/'metadata.tsv.gz',addedmeta,cache/'meta',meta=True)
    files=defaultdict(list)
    for rec in git(repo,'ls-tree','-rz',refs['HEAD'].decode()).rstrip(b'\0').split(b'\0'):
        entry,p=rec.split(b'\t',1);_,kind,oid=entry.split();assert kind==b'blob';files[oid].append(os.fsdecode(p))
    history,_=fold(base/'history.tsv.gz',addedblobs,cache/'history')
    tips,mainrows=fold(base/'history.tsv.gz',addedblobs,cache/'tips',wanted=set(files))
    def cross(oid,t,raw):assert mainrows[oid]==blobrow(oid,t,raw)
    read_objects(repo,files,cross)
    def stats(rows):
        return dict(distinct=len(rows),bytes=sum(int(v.split(b'\t')[1]) for v in rows.values()),hcsn_marker_objects=sum(v.endswith(b'\t1\n') for v in rows.values()),row_sha256=hashlib.sha256(b''.join(rows[o] for o in sorted(rows))).hexdigest())
    markers={o for o,row in addedblobs.items() if row.endswith(b'\t1\n')};paths=defaultdict(set)
    commits=[o for o,row in addedmeta.items() if row.split(b'\t')[1]==b'commit']
    for j,oid in enumerate(sorted(commits)):
        for rec in git(repo,'ls-tree','-rz',oid.decode()).rstrip(b'\0').split(b'\0'):
            entry,p=rec.split(b'\t',1);o=entry.split()[2]
            if o in markers:paths[o.decode()].add(os.fsdecode(p))
        if (j+1)%40==0:print('mapped commit trees',j+1,'/',len(commits),flush=True)
    changes={k:[old.get(k,b'').decode(),refs.get(k,b'').decode()] for k in sorted(refs.keys()|old.keys()) if refs.get(k)!=old.get(k)}
    (out/'changes.json').write_text(json.dumps(changes,indent=2,sort_keys=True)+'\n')
    (out/'new_marker_paths.json').write_text(json.dumps({k:sorted(v) for k,v in paths.items()},sort_keys=True,indent=2)+'\n')
    categories=Counter('peeled' if k.endswith('^{}') else 'branch' if k.startswith('refs/heads/') else 'tag' if k.startswith('refs/tags/') else 'pr_'+k.rsplit('/',1)[-1] if k.startswith('refs/pull/') else 'other' for k in refs)
    report=dict(advertisement_file_time_utc=datetime.datetime.fromtimestamp(ref.stat().st_mtime,datetime.timezone.utc).isoformat(),main=refs['HEAD'].decode(),ref_lines=len(refs),ref_classes=categories,changed_refs=len(changes),root_trees=len(set(roots)),prior_ledger_sha256=hashes,advertisement_sha256=hashlib.sha256(ref.read_bytes()).hexdigest(),metadata_by_type=meta_count,metadata_row_sha256=meta_hash,history=history,tip=tips,fresh_file_bodies=stats(addedblobs),fresh_metadata=len(addedmeta),fresh_markers_mapped=len(paths),main_body_recheck={**stats(mainrows),'paths':sum(map(len,files.values())),'matched_paths':sorted(p for oid,ls in files.items() if mainrows[oid].endswith(b'\t1\n') for p in ls)})
    (out/'snapshot.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print(json.dumps(report),flush=True)
if __name__=='__main__':
    os.environ['LC_ALL']='C';os.environ['GIT_NO_LAZY_FETCH']='1'
    p=argparse.ArgumentParser()
    for n in ('baseline','previous','repo','advert','out'):p.add_argument(n,type=Path)
    run(p.parse_args())
