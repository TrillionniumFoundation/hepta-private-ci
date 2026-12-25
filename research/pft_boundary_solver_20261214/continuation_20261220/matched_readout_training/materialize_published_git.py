"""Materialize selected exact published Git objects for frozen-source git-show checks.

This creates an isolated sparse object store, not a complete clone.
Unrelated trees, history and working files are deliberately not materialized.
"""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import subprocess

def oid(kind, data):
    return hashlib.sha1(kind.encode() + b" " + str(len(data)).encode() + b"\0" + data).hexdigest()

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--metadata",type=Path,required=True)
    parser.add_argument("--repo",type=Path,required=True)
    parser.add_argument("--source-relative",required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    metadata=json.loads(args.metadata.read_text())
    repo=args.repo.resolve()
    if not (repo/".git").exists():
        subprocess.run(["git","init","-q",str(repo)],check=True)
    def write(kind, data, expected):
        if oid(kind,data)!=expected:
            raise ValueError("Git object bytes differ from published identity: "+kind+" "+expected)
        observed=subprocess.run(["git","-C",str(repo),"hash-object","-w","-t",kind,"--stdin"],
            input=data,capture_output=True,check=True).stdout.decode().strip()
        if observed!=expected:
            raise ValueError("Git object write mismatch")
    commits=metadata["commit"]
    raw_commit = base64.b64decode(metadata["raw_commit_base64"], validate=True)
    write("commit", raw_commit, commits["sha"])
    for tree in metadata["trees"]:
        raw=b"".join(entry["mode"].lstrip("0").encode()+b" "+entry["path"].encode()+b"\0"+
            bytes.fromhex(entry["sha"]) for entry in tree["tree"])
        write("tree",raw,tree["sha"])
    source=repo/args.source_relative
    freeze=json.loads((source/"SOURCE_FREEZE.json").read_text())
    leaf={entry["path"]:entry for entry in metadata["trees"][-1]["tree"]}
    blobs=[]
    for name in list(freeze["files"])+["SOURCE_FREEZE.json"]:
        data=(source/name).read_bytes()
        if name in freeze["files"] and hashlib.sha256(data).hexdigest()!=freeze["files"][name]:
            raise ValueError("Frozen source bytes changed: "+name)
        entry=leaf[name]
        if entry["type"]!="blob":
            raise ValueError("Source must be a blob")
        write("blob",data,entry["sha"])
        blobs.append({"name":name,"blob":entry["sha"]})
    subprocess.run(["git","-C",str(repo),"update-ref","refs/heads/published-source",commits["sha"]],check=True)
    subprocess.run(["git","-C",str(repo),"symbolic-ref","HEAD","refs/heads/published-source"],check=True)
    checks=[]
    for entry in blobs:
        expected=(source/entry["name"]).read_bytes()
        data=subprocess.run(["git","-C",str(repo),"show",commits["sha"]+":"+
            args.source_relative+"/"+entry["name"]],check=True,capture_output=True).stdout
        if data!=expected:
            raise ValueError("Git show differs from local source")
        checks.append(entry["name"])
    report={"schema":"pft.selected-published-git-materialization.v1","commit":commits["sha"],
        "trees":[t["sha"] for t in metadata["trees"]],"blobs":blobs,
        "all_git_show_byte_comparisons_passed":True,"source_files_checked":checks,
        "complete_clone":False,"history_materialized":False,"remote_ref_modified":False,
        "metadata_sha256":hashlib.sha256(args.metadata.read_bytes()).hexdigest()}
    args.output.write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps({"commit":commits["sha"],"trees":len(metadata["trees"]),
        "git_show_checks":len(checks),"complete_clone":False}))
if __name__=="__main__":
    main()
