"""Update a full Git reachability ledger and independently re-read every main blob."""
import argparse
import collections
import datetime
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

MARKER=re.compile(rb"hcsn|hepta continuous spiking|he[-_ ]xiong|continuous[-_ ]free[-_ ]boundary|rollover risk and credit risk",re.I)
BASE_HASHES={"metadata":"d98462cebcd0224af873347f0c785f40dd126b40b85b2db6e6966bb2c4d34b11",
             "history":"67c275a5ac68937bbbb59f5931dfce98457b1f6625ea799c197e31dd0e80455f",
             "tips":"fea04069f830ab0e5e8cfc0d9dde035fa126fdf04e08ba910f11acd1eef5a0f2"}
def git(repo,*args,stdin=None):
    return subprocess.check_output(["git","-C",str(repo),*args],input=stdin,env={**os.environ,"GIT_NO_LAZY_FETCH":"1"})
def join(ids): return b"".join(i+b"\n" for i in sorted(ids))
def loadrows(base,name):
    raw=gzip.decompress((base/(name+".tsv.gz")).read_bytes())
    if hashlib.sha256(raw).hexdigest()!=BASE_HASHES[name]: raise ValueError("baseline "+name)
    return {r[:40]:r for r in raw.splitlines(keepends=True)}
def read_objects(repo,ids,visit):
    with tempfile.TemporaryFile() as req:
        for oid in sorted(ids): req.write(oid+b"\n")
        req.seek(0)
        proc=subprocess.Popen(["git","-C",str(repo),"cat-file","--batch"],stdin=req,stdout=subprocess.PIPE,env={**os.environ,"GIT_NO_LAZY_FETCH":"1"})
        try:
            for oid in sorted(ids):
                row=proc.stdout.readline().split()
                if len(row)!=3 or row[0]!=oid: raise ValueError(("missing object",oid,row))
                _,kind,size=row;raw=proc.stdout.read(int(size))
                assert proc.stdout.read(1)==b"\n" and hashlib.sha1(kind+b" "+size+b"\0"+raw).hexdigest().encode()==oid
                visit(oid,kind,raw)
        finally:
            proc.stdout.close()
            if proc.wait(): raise RuntimeError("object reader failed")
def digest(rows,ids):
    h=hashlib.sha256()
    for oid in sorted(ids): h.update(rows[oid])
    return h.hexdigest()
def read_refs(path):
    return {k.decode():v for v,k in (row.split(b"\t") for row in path.read_bytes().splitlines())}
def audit(base,repo,advert,out):
    baseline=read_refs(base/"ls-remote.tsv");refs=read_refs(advert); seeds=set(refs.values())
    graph=lambda roots,flags:{x.removeprefix(b"?") for x in git(repo,"rev-list","--no-object-names","--objects",flags,"--stdin",stdin=join(roots)).splitlines()}
    meta=graph(seeds,"--filter=blob:none"); objects=graph(seeds,"--missing=print"); blobs=objects-meta
    roots=set(git(repo,"cat-file","--batch-check=%(objectname)",stdin=join([oid+b"^{tree}" for oid in seeds])).splitlines())
    assert roots<=meta
    heads=graph(roots,"--missing=print"); tip_blobs=heads-meta
    assert heads<=objects
    meta_rows=loadrows(base,"metadata"); blob_rows=loadrows(base,"history"); previous_tips=set(loadrows(base,"tips"))
    fresh_meta=meta-meta_rows.keys(); fresh_blobs=blobs-blob_rows.keys()
    removed_meta=meta_rows.keys()-meta; removed_blobs=blob_rows.keys()-blobs
    print("new",len(fresh_meta),"metadata",len(fresh_blobs),"file bodies",flush=True)
    def metadata(oid,kind,raw):
        meta_rows[oid]=b"\t".join((oid,kind,str(len(raw)).encode(),hashlib.sha256(raw).hexdigest().encode()))+b"\n"
    read_objects(repo,fresh_meta,metadata)
    def verify_blob(oid,kind,raw):
        assert kind==b"blob"
        text=b"\0" not in raw
        return b"\t".join((oid,str(len(raw)).encode(),hashlib.sha256(raw).hexdigest().encode(),str(int(text)).encode(),str(int(text and bool(MARKER.search(raw)))).encode()))+b"\n"
    def record(oid,kind,raw): blob_rows[oid]=verify_blob(oid,kind,raw)
    if fresh_blobs:
        ordered=sorted(fresh_blobs)
        for j in range(0,len(ordered),300):
            packet=ordered[j:j+300]
            existing=git(repo,"cat-file","--batch-check=%(objecttype)",stdin=join(packet)).splitlines()
            missing=[o for o,t in zip(packet,existing,strict=True) if t!=b'blob']
            if missing: git(repo,"fetch","--no-tags","--no-write-fetch-head","--no-auto-maintenance","--stdin","origin",stdin=join(missing))
        read_objects(repo,fresh_blobs,record)
    stats=lambda ids:{"distinct":len(ids),"bytes":sum(int(blob_rows[o].split(b"\t",2)[1]) for o in ids),
                      "hcsn_marker_objects":sum(blob_rows[o].endswith(b"\t1\n") for o in ids),"row_sha256":digest(blob_rows,ids)}
    files=collections.defaultdict(list)
    for rec in git(repo,"ls-tree","-rz",refs["HEAD"].decode()).rstrip(b"\0").split(b"\0"):
        entry,path=rec.split(b"\t",1);_,kind,oid=entry.split();assert kind==b"blob";files[oid].append(os.fsdecode(path))
    def checkmain(oid,kind,raw): assert verify_blob(oid,kind,raw)==blob_rows[oid]
    read_objects(repo,files,checkmain)
    new_hits={o for o in fresh_blobs if blob_rows[o].endswith(b"\t1\n")}
    paths=collections.defaultdict(set)
    new_commits={o for o in fresh_meta if meta_rows[o].split(b"\t")[1]==b"commit"}
    for oid in sorted(new_commits):
        for rec in git(repo,"ls-tree","-rz",oid.decode()).rstrip(b"\0").split(b"\0"):
            if rec:
                entry,path=rec.split(b"\t",1); obj=entry.split()[2]
                if obj in new_hits: paths[obj.decode()].add(os.fsdecode(path))
    categories=collections.Counter()
    for k in refs:
        family=("peeled" if k.endswith("^{}") else "branch" if k.startswith("refs/heads/") else "tag" if k.startswith("refs/tags/") else "pr_"+k.rsplit("/",1)[-1] if k.startswith("refs/pull/") else "other")
        categories[family]+=1
    # The ledger is reconstructible from verified baseline rows plus the listed differences.
    for name,rows,added in [("metadata",meta_rows,fresh_meta),("history",blob_rows,fresh_blobs)]:
        (out/(name+"-added.tsv")).write_bytes(b"".join(rows[o] for o in sorted(added)))
    for name,ids in [("metadata-removed",removed_meta),("history-removed",removed_blobs),("tips-removed",previous_tips-tip_blobs),("tips-added",tip_blobs-previous_tips)]:
        (out/(name+".txt")).write_bytes(join(ids))
    changes={k:[baseline.get(k,b"").decode(),refs.get(k,b"").decode()] for k in sorted(baseline.keys()|refs.keys()) if baseline.get(k)!=refs.get(k)}
    (out/"changes.json").write_text(json.dumps(changes,sort_keys=True,indent=2)+"\n")
    (out/"new_marker_paths.json").write_text(json.dumps({k:sorted(v) for k,v in paths.items()},sort_keys=True,indent=2)+"\n")
    report=dict(advertisement_file_time_utc=datetime.datetime.fromtimestamp(advert.stat().st_mtime,datetime.timezone.utc).isoformat(),
                main=refs["HEAD"].decode(),ref_lines=len(refs),ref_classes=categories,changed_refs=len(changes),root_trees=len(roots),
                prior_ledger_sha256=BASE_HASHES,advertisement_sha256=hashlib.sha256(advert.read_bytes()).hexdigest(),metadata_by_type=dict(collections.Counter(meta_rows[o].split(b"\t")[1].decode() for o in meta)),metadata_row_sha256=digest(meta_rows,meta),
                history=stats(blobs),tip=stats(tip_blobs),fresh_file_bodies=stats(fresh_blobs),fresh_metadata=len(fresh_meta),
                fresh_markers_mapped=len(paths),main_body_recheck={**stats(files),"paths":sum(map(len,files.values())),
                "matched_paths":sorted(p for oid,pathlist in files.items() if blob_rows[oid].endswith(b"\t1\n") for p in pathlist)})
    (out/"snapshot.json").write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
    print(json.dumps(report),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for name in ("baseline","repo","advertisement","out"):p.add_argument(name,type=Path)
    a=p.parse_args();a.out.mkdir(exist_ok=True,parents=True);audit(a.baseline,a.repo,a.advertisement,a.out)
