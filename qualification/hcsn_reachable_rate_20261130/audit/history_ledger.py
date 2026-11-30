"""Audit all ancestors of a fixed reference advertisement, including obsolete file versions.

A non-shallow mirror with at least the tree and commit objects of the snapshot
is required. Reuse of pinned historical and tip blob rows is optional.
"""
import argparse
from collections import Counter
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import zipfile

from refresh_ledger import git, git_hash, read_refs, tree_objects


def checked_digest(raw, expected):
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError('pinned input checksum mismatch')


def batch_read(repo, oids, out, callback):
    """Pipe git objects serially from one process. Keep only one payload in memory."""
    with out.open('wb') as f:
        for oid in oids:
            f.write(oid+b'\n')
    with out.open('rb') as source:
        proc=subprocess.Popen(['git','-C',str(repo),'cat-file','--batch'],stdin=source,stdout=subprocess.PIPE,env={**os.environ,'GIT_NO_LAZY_FETCH':'1'})
        try:
            for oid in oids:
                row=proc.stdout.readline().split()
                if len(row)!=3 or row[0]!=oid:
                    raise ValueError(('missing object',oid,row))
                kind=row[1];raw=proc.stdout.read(int(row[2]))
                if proc.stdout.read(1)!=b'\n' or git_hash(kind.decode(),raw)!=oid.decode():
                    raise ValueError(('object identity',oid))
                callback(oid,kind,raw)
        finally:
            proc.stdout.close()
            if proc.wait()!=0:
                raise RuntimeError('Git object stream failed')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo',type=Path,required=True)
    p.add_argument('--advertisement',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--payload-repo',type=Path,help='Optional separate partial clone for incremental blob retrieval')
    p.add_argument('--old-history-zip',type=Path)
    p.add_argument('--current-tip-ledger',type=Path)
    args=p.parse_args();repo=args.repo;out=args.out
    out.mkdir(parents=True,exist_ok=True)
    refs=read_refs(args.advertisement)
    if git(repo,'rev-parse','--is-shallow-repository').strip()!=b'false':
        raise ValueError('shallow repository')
    seeds=sorted({s.encode() for s in refs.values()})
    ids=git(repo,'rev-list','--no-object-names','--objects','--filter=blob:none','--stdin',input=b'\n'.join(seeds)+b'\n').splitlines()
    if len(ids)!=len(set(ids)):
        raise ValueError('duplicate metadata traversal output')
    counts=Counter();meta_bytes=Counter();leaves=set();links=set();metadata=[]
    def add_meta(oid,kind,raw):
        k=kind.decode(); counts[k]+=1;meta_bytes[k]+=len(raw)
        metadata.append(oid+b'\t'+kind+b'\t'+str(len(raw)).encode()+b'\t'+hashlib.sha256(raw).hexdigest().encode()+b'\n')
        if kind==b'tree':
            for mode,child in tree_objects(raw):
                if mode==b'160000':
                    links.add(child)
                elif mode!=b'40000':
                    leaves.add(child.encode())
        elif kind not in (b'commit',b'tag'):
            raise ValueError(kind)
    print('hashed metadata begins',len(ids),flush=True)
    batch_read(repo,ids,out/'metadata-oids.txt',add_meta)
    print('metadata complete',counts,len(leaves),flush=True)
    meta=b''.join(sorted(metadata))
    (out/'metadata-identity.tsv.gz').write_bytes(gzip.compress(meta,compresslevel=1,mtime=0))
    all_prior={};raw_old=b''
    if args.old_history_zip:
        with zipfile.ZipFile(args.old_history_zip) as z:
            raw_old=z.read('audit_frontier/whole-history/blobs.tsv.gz')
        checked_digest(raw_old,'521dcfa86d2f027ba6d86fdc834398a71e42d675b8463e1ecba79de14772a7fd')
        for row in gzip.decompress(raw_old).splitlines():
            parts=row.split(b'\t')
            if len(parts)!=6:
                raise ValueError('invalid baseline row')
            all_prior[parts[0]]=b'\t'.join(parts[:5])+b'\n'
    rows={k:all_prior[k] for k in leaves&all_prior.keys()}
    reused_history=len(rows)
    if args.current_tip_ledger:
        data=gzip.decompress(args.current_tip_ledger.read_bytes())
        checked_digest(data,'b1d60eabc037a5b9616b752e89cfa8fde7ff1b52f6896ea21885a3a16de243d4')
        for row in data.splitlines(keepends=True):
            oid=row[:40]
            if oid in leaves:
                if oid in rows and row!=rows[oid]:
                    raise ValueError('inconsistent prior hash rows')
                rows[oid]=row
    uncovered=sorted(leaves-rows.keys());print('new reachable blob bytes to read:',len(uncovered),'objects',flush=True)
    payload_repo=args.payload_repo or repo
    (out/'new-history-oids.txt').write_bytes(b'\n'.join(uncovered)+b'\n')
    is_partial=subprocess.run(['git','-C',str(payload_repo),'config','--bool','--get','remote.origin.promisor'],capture_output=True).stdout.strip()==b'true'
    if uncovered and is_partial:
        for start in range(0,len(uncovered),512):
            git(payload_repo,'-c','maintenance.auto=false','-c','gc.auto=0','fetch','--no-write-fetch-head','--no-tags','--recurse-submodules=no','--stdin','origin',input=b'\n'.join(uncovered[start:start+512])+b'\n')
    marker=re.compile(rb'hcsn|hepta continuous spiking|he[-_ ]xiong|continuous[-_ ]free[-_ ]boundary|rollover risk and credit risk',re.I)
    def add_blob(oid,kind,raw):
        if kind!=b'blob':
            raise ValueError(oid)
        text=b'\0' not in raw
        rows[oid]=b'\t'.join((oid,str(len(raw)).encode(),hashlib.sha256(raw).hexdigest().encode(),str(int(text)).encode(),str(int(text and bool(marker.search(raw)))).encode()))+b'\n'
    batch_read(payload_repo,uncovered,out/'new-history-oids.txt',add_blob)
    ledger=b''.join(rows[oid] for oid in sorted(rows))
    (out/'history-blobs.tsv.gz').write_bytes(gzip.compress(ledger,compresslevel=1,mtime=0))
    (out/'extra-historical-blob-rows.tsv').write_bytes(b''.join(rows[oid] for oid in uncovered))
    stats={'scope':'all ancestors and trees from all rows in fixed advertisement','ref_records':len(refs),'advertisement_sha256':hashlib.sha256(args.advertisement.read_bytes()).hexdigest(),'metadata_objects':dict(counts),'raw_metadata_bytes':dict(meta_bytes),'metadata_rehashed':len(ids),'metadata_ledger_sha256':hashlib.sha256(meta).hexdigest(),'distinct_blobs':len(leaves),'distinct_blob_bytes':sum(int(r.split(b'\t')[1]) for r in rows.values()),'prior_history_reused':reused_history,'additional_from_current_tip_ledger':len(rows)-reused_history-len(uncovered),'fresh_history_only_blob_rehashes':len(uncovered),'fresh_history_only_rehashed_bytes':sum(int(rows[oid].split(b'\t')[1]) for oid in uncovered),'old_history_no_longer_reachable':len(all_prior.keys()-leaves),'gitlinks':len(links),'nul_free':sum(int(r.split(b'\t')[3]) for r in rows.values()),'hcsn_text_matches':sum(int(r.split(b'\t')[4]) for r in rows.values()),'history_blob_ledger_sha256':hashlib.sha256(ledger).hexdigest()}
    (out/'history_counts.json').write_text(json.dumps(stats,indent=2)+'\n')
    print(json.dumps(stats,indent=2),flush=True)


if __name__=='__main__':
    main()
