"""Verify the fixed upstream tree and every original blob in any complete local Git clone."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time

REVISION = "494689d10dde0883f9140b9ed6c42f1c97833fac"
TREE = "33e293f02f9cceb339ffeb8aea77832d1cd924f5"

def add_entry(digest, name, mode, oid, size, sha256):
    digest.update(name+b"\0"+mode+b"\0"+bytes.fromhex(oid.decode())+size.to_bytes(8, 'big')+sha256)

def verify(repository):
    git=["git","-C",str(repository)]
    env={**os.environ,"GIT_NO_LAZY_FETCH":"1","GIT_TERMINAL_PROMPT":"0"}
    clock=time.monotonic_ns()
    tree=subprocess.check_output(git+["rev-parse",REVISION+"^{tree}"],env=env).decode().strip()
    if tree!=TREE:raise ValueError("source tree does not match the audited commit")
    raw=subprocess.check_output(git+["ls-tree","-rz",REVISION],env=env)
    rows=[]
    for rec in filter(None,raw.split(b"\0")):
        meta,name=rec.split(b"\t",1);mode,kind,oid=meta.split()
        if kind!=b"blob":raise ValueError("unexpected Git entry type")
        rows.append((name,mode,oid))
    process=subprocess.Popen(git+["cat-file","--batch"],env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE)
    observed={};total=0;state=hashlib.sha256()
    try:
        for name,mode,oid in sorted(rows):
            if oid not in observed:
                process.stdin.write(oid+b"\n");process.stdin.flush();header=process.stdout.readline().split()
                if len(header)!=3 or header[:2]!=[oid,b"blob"]:raise ValueError("missing original Git blob "+oid.decode())
                size=int(header[2]);body=process.stdout.read(size)
                if len(body)!=size or process.stdout.read(1)!=b"\n":raise ValueError("short read")
                oid_bytes=hashlib.sha1(b"blob "+str(size).encode()+b"\0"+body).hexdigest().encode()
                if oid_bytes!=oid:raise ValueError("blob identity differs")
                observed[oid]=size,hashlib.sha256(body).digest()
            size,hashed=observed[oid];add_entry(state,name,mode,oid,size,hashed);total+=size
    finally:
        process.stdin.close();process.stdout.close();rc=process.wait()
    if rc!=0:raise RuntimeError("Git content reader failed")
    return dict(commit=REVISION,tree=TREE,paths=len(rows),unique_blobs=len(observed),bytes=total,content_root=state.hexdigest(),wall_ns=time.monotonic_ns()-clock)

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("repository",type=Path)
    parser.add_argument("--expected-content-root",required=True)
    args=parser.parse_args();answer=verify(args.repository)
    if answer['content_root']!=args.expected_content_root:raise ValueError("complete SHA-256 content root differs")
    print(json.dumps(answer,sort_keys=True))
