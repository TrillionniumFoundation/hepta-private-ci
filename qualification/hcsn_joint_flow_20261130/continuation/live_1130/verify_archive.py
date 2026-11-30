"""Verify an immutable HCSN archive from a Git object store without updating any ref."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import subprocess
import zipfile

PREFIX="qualification/hcsn_joint_flow_20261130/continuation/rounds"

def sha(data):
    return hashlib.sha256(data).hexdigest()

def require(flag,message):
    if not flag:
        raise ValueError(message)

def verify(repo,commit,number,local=None):
    key=f"{number:04d}"
    def read(name):
        return subprocess.check_output(["git","-C",str(repo),"show",f"{commit}:{PREFIX}/{key}/{name}"])
    manifest=read("manifest.json")
    m=json.loads(manifest)
    require(m["round"]==number,"round mismatch")
    require(sha(read("conclusion.md"))==m["summary_sha256"],"conclusion mismatch")
    chunks=[]
    for i,item in enumerate(m["capsule_parts"],1):
        require(item["path"]==f"reproduction.zip.part{i:03d}","part sequence mismatch")
        b=read(item["path"])
        require(len(b)==item["bytes"] and sha(b)==item["sha256"],"part mismatch")
        chunks.append(b)
    data=b"".join(chunks)
    require(sha(data)==m["capsule_sha256"],"joined zip mismatch")
    def member_check(buf,rows):
        index={r["path"]:r for r in rows}
        require(len(index)==len(rows),"duplicate manifest entry")
        with zipfile.ZipFile(io.BytesIO(buf)) as ar:
            require(len(ar.namelist())==len(rows) and set(ar.namelist())==set(index),"zip inventory mismatch")
            for name,info in index.items():
                member=ar.read(name)
                require(len(member)==info["bytes"] and sha(member)==info["sha256"],f"member mismatch: {name}")
    included=[r for r in m["files"] if r["in_repository_capsule"]]
    member_check(data,included)
    if local is not None:
        base=local/key
        require((base/"manifest.json").read_bytes()==manifest,"native/remote manifests differ")
        require((base/"reproduction.zip").read_bytes()==data,"native/remote capsule difference")
        full=(base/"evidence.zip").read_bytes()
        require(len(full)==m["full_package_bytes"] and sha(full)==m["full_package_sha256"],"native package hash mismatch")
        member_check(full,m["files"])
    return {"round":number,"commit":commit,"public_members":len(included),"manifest_members":len(m["files"]),
            "capsule_parts":len(chunks),"capsule_bytes":len(data),"capsule_sha256":m["capsule_sha256"],
            "full_archive_verified":local is not None}

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("repository",type=Path)
    parser.add_argument("commit")
    parser.add_argument("round",type=int)
    parser.add_argument("--local-archive",type=Path,help="Native continuation-state/rounds directory")
    a=parser.parse_args()
    print(json.dumps(verify(a.repository,a.commit,a.round,a.local_archive),indent=2))
