"""Read the original HMI source-ingress archive in place, without extraction."""
from hashlib import sha256
from pathlib import Path,PurePosixPath
import gzip
import json
import sys
import tarfile

ARCHIVE="aa6bbd616a1372a4bfe8da5d08d89bdeafdd3fa5d47701074568574c464b3198"
MANIFEST="2dc196e2362629d1d16a820fa2aaefd1a2832a8355e9f5ed65ac1569276f2b2e"
BINARIES={
    "5c41284f8bda1c22c7b4a6a44c37f1b7dbe884f1edcb2b68722368ac8b933cd9",
    "655f5dde9d54cf1010174e9929f05151134d6adc6cfad62dcda17f2cc62bcc6f",
    "df2d9b367469e4196e0233507a45e7f2fdddda5d7bb4e02e5ff9911a3bb9f381",
    "32d44e532403da5249f965c1633c7dd24d7984eaa7449ca2e42e45ffe660aef8",
}


def need(check,reason):
    if not check:
        raise ValueError(reason)


def checksum(f,n):
    left=n
    h=sha256()
    while left>0:
        block=f.read(min(left,1048576))
        need(block,"premature end")
        left-=len(block)
        h.update(block)
    need(not f.read(1),"length")
    return h.hexdigest()


def audit(directory):
    a=directory/"OBSERVED_SOURCE_INGRESS_FULL_V1.tar.gz"
    m=directory/"FULL_MEMBER_MANIFEST.jsonl"
    need(a.is_file() and m.is_file() and not a.is_symlink() and not m.is_symlink(),"original files")
    need(m.stat().st_size==10022104 and a.stat().st_size==481217385,"file sizes")
    original=m.read_bytes()
    need(sha256(original).hexdigest()==MANIFEST,"manifest")
    items={}
    for line in original.splitlines():
        e=json.loads(line)
        p=e["archive_path"]
        need(not PurePosixPath(p).is_absolute() and ".." not in PurePosixPath(p).parts and
             str(PurePosixPath(p))==p and p not in items and 0<=e["bytes"]<=609984584,"path")
        items[p]=e
    need(len(items)==25625 and sum(e["bytes"] for e in items.values())==1882623876,"inventory")
    out=dict(members=0,original_bytes=0,binary_matches=0,embedded=0,mode_diff=0)
    binaries=set()
    with a.open("rb") as f:
        need(checksum(f,481217385)==ARCHIVE,"compressed digest")
        f.seek(0)
        with gzip.GzipFile(fileobj=f,mode="rb") as stream:
            with tarfile.open(fileobj=stream,mode="r|") as t:
                for member in t:
                    need(member.isfile(),"regular file")
                    if member.name not in items:
                        need(member.name=="PACKAGE_MEMBER_MANIFEST.jsonl" and not out["embedded"] and
                             member.size==len(original) and t.extractfile(member).read()==original,"embedded")
                        out["embedded"]+=1
                        continue
                    row=items.pop(member.name)
                    need(member.size==row["bytes"],"member length")
                    h=checksum(t.extractfile(member),member.size)
                    need(h==row["sha256"],"member digest")
                    if h in BINARIES:
                        binaries.add(h)
                        out["binary_matches"]+=1
                    out["members"]+=1
                    out["original_bytes"]+=member.size
                    out["mode_diff"]+=int((member.mode&0o777)!=row["mode"])
            while True:
                block=stream.read(1048576)
                if not block:
                    break
                need(not any(block),"trailing bytes")
    need(not items and out["embedded"]==1 and binaries==BINARIES,"coverage")
    return dict(archive=ARCHIVE,manifest=MANIFEST,distinct_original_binaries=len(binaries),
                archive_and_gzip_read=True,original_filesystem_tree_compared=False,
                payloads_executed=False,**out)


if __name__=="__main__":
    print(json.dumps(audit(Path(sys.argv[1])),sort_keys=True,indent=2))
