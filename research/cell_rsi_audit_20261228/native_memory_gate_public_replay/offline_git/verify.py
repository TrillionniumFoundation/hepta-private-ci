"""Read-only verification of the offline-entry increment and preserved original package."""
from pathlib import Path
import hashlib
import json

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
PREFIX="research/cell_rsi_audit_20261228/native_memory_gate_public_replay"

def need(ok,label):
    if not ok: raise ValueError(label)

def pin(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def git_blob(raw):
    return hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()

def read(path):
    return (ROOT/path).read_bytes()

def doc(path):
    return json.loads(read(path))

def main():
    manifest=doc(PREFIX+"/PUBLIC_FILES.json")
    rows=manifest["files"]
    need(len({r["path"] for r in rows})==len(rows),"unique current paths")
    for row in rows:
        raw=read(row["path"])
        need(pin(raw)=={k:row[k] for k in ("bytes","sha256")} and git_blob(raw)==row["git_blob_sha1"],"current identity: "+row["path"])
        need(len(raw)<=512000,"blob ceiling")
    history=PREFIX+"/offline_git/history/"
    oldraw=read(history+"PUBLIC_FILES.original.json")
    need(git_blob(oldraw)=="5a4e302a87bb1baaacce4a62828ba599d27882c2","original manifest identity")
    old=json.loads(oldraw)
    need(len(old["files"])==38,"original inventory")
    for row in old["files"]:
        path=history+"README.original.md" if row["path"]==PREFIX+"/README.md" else row["path"]
        raw=read(path)
        need(pin(raw)=={k:row[k] for k in ("bytes","sha256")} and git_blob(raw)==row["git_blob_sha1"],"historical original identity")
    tools="tools/cells/native_memory_gate_public_replay_20261228/"
    lock=doc(tools+"SOURCE_LOCK.json")
    base=PREFIX+"/offline_git/"
    freeze=doc(base+"run_1/PREEXECUTION_FREEZE.json")
    for name,expected in freeze["sources"].items():
        need(pin(read(tools+name))==expected,"frozen implementation: "+name)
    result=doc(base+"run_1/RESULT.json")
    need(result["passed"] is True and result["check_count"]==9 and len(result["checks"])==9 and all(c["passed"] for c in result["checks"]),"nine checks")
    material=doc(base+"run_1/MATERIALIZATION_RECEIPT.json")
    need(material["passed"] is True and len(material["files"])==102 and len(material["git_commands"])==204,"102 real files and 204 reads")
    expected=[{k:r[k] for k in ("path","commit","bytes","sha256","git_blob_sha1")} for r in lock["files"]]
    need(material["files"]==expected,"unchanged source-lock file identities")
    need(material["git_transport_policy"]=={"GIT_ALLOW_PROTOCOL":"","GIT_NO_LAZY_FETCH":"1","GIT_TERMINAL_PROMPT":"0","protocol.allow":"never","replace_objects":False},"exact transport policy")
    need(material["network_activity_measured"] is False and "network_fetches" not in material,"no fabricated network measurement")
    missing=doc(base+"run_1/MISSING_RECEIPT.json")
    need(missing["passed"] is False and missing["files"]==[] and missing["git_commands"][0]["returncode"]!=0,"actual missing-source failure")
    projection=doc(base+"PROJECTION.json")
    by_path={r["public_path"]:r for r in projection["files"]}
    for row in projection["files"]:
        need(pin(read(row["public_path"]))==row["public"],"projected bytes")
    check_by_name={c["name"]:c for c in result["checks"]}
    for case,receipt in (("actual_fixed_source_lock_materializes_102","MATERIALIZATION_RECEIPT.json"),("actual_cli_missing_commit_fails_closed","MISSING_RECEIPT.json")):
        need(check_by_name[case]["observed"]["receipt"]==by_path[base+"run_1/"+receipt]["original"],"raw reference remains a raw reference")
    prep=doc(base+"source_preparation/EXPLICIT_GITHUB_OBJECT_RECOVERY.json")
    need(prep["passed"] is True and len(prep["new_objects"])==5 and len(prep["checks"])==102,"explicit preparation, not implicit fetch")
    need(result["new_native_calls"]==material["new_native_calls"]==0 and result["new_training_steps"]==material["new_training_steps"]==0,"non-native scope")
    print(json.dumps({"passed":True,"current_files_excluding_manifest":len(rows),"original_files_verified":38,"offline_checks":9,"materialized_fixed_files":102,"new_native_calls":0,"new_training_steps":0},sort_keys=True))

if __name__=="__main__":
    main()
