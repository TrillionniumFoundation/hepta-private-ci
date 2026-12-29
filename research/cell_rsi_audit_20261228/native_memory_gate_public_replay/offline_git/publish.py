"""Publish the offline-entry increment while retaining historical originals."""
from pathlib import Path
import argparse
import gzip
import hashlib
import io
import json
import tarfile

PREFIX="research/cell_rsi_audit_20261228/native_memory_gate_public_replay"
TOOLS="tools/cells/native_memory_gate_public_replay_20261228"

def pin(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def blob(raw):
    return hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()

def encoded(obj):
    return (json.dumps(obj,ensure_ascii=False,sort_keys=True,indent=2)+"\n").encode()

def tar_bytes(items):
    stream=io.BytesIO()
    with tarfile.open(fileobj=stream,mode="w",format=tarfile.USTAR_FORMAT) as archive:
        for name,raw in sorted(items.items()):
            member=tarfile.TarInfo(name);member.size=len(raw);member.mode=0o644;member.mtime=0
            archive.addfile(member,io.BytesIO(raw))
    return stream.getvalue()

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--work",type=Path,required=True)
    parser.add_argument("--original-repo",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    work=args.work.resolve();candidate=work/"repo";out=args.output
    if out.exists(): raise ValueError("publication destination exists")
    out.mkdir(parents=True)
    original_raw=(args.original_repo/PREFIX/"PUBLIC_FILES.json").read_bytes()
    if blob(original_raw)!="5a4e302a87bb1baaacce4a62828ba599d27882c2": raise ValueError("original publication manifest")
    original=json.loads(original_raw)
    def put(name,raw):
        path=out/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(raw)
    for row in original["files"]:
        raw=(args.original_repo/row["path"]).read_bytes()
        if pin(raw)!={k:row[k] for k in ("bytes","sha256")} or blob(raw)!=row["git_blob_sha1"]: raise ValueError("original bytes")
        put(row["path"],raw)
    put(PREFIX+"/offline_git/history/PUBLIC_FILES.original.json",original_raw)
    put(PREFIX+"/offline_git/history/README.original.md",(args.original_repo/PREFIX/"README.md").read_bytes())
    put(PREFIX+"/README.md",(candidate/PREFIX/"README.md").read_bytes())
    for name in ("materialize_git_offline.py","test_materialize_git_offline.py"):
        put(TOOLS+"/"+name,(candidate/TOOLS/name).read_bytes())
    put(PREFIX+"/offline_git/README.md",(work/"OFFLINE_README_INPUT.md").read_bytes())
    put(PREFIX+"/offline_git/verify.py",(work/"OFFLINE_VERIFY_INPUT.py").read_bytes())
    put(PREFIX+"/offline_git/publish.py",Path(__file__).read_bytes())
    pairs={}
    run=candidate/PREFIX/"offline_git/run_1"
    for path in sorted(run.iterdir()):
        if path.is_file():
            pairs["run_1/"+path.name]=path.read_bytes()
    for name in ("ORIGINAL_COPY_AND_GIT_PROBES.json","EXPLICIT_GITHUB_OBJECT_RECOVERY.json"):
        pairs["source_preparation/"+name]=(work/name).read_bytes()
    for name in ("REGRESSION.process.json","REGRESSION.stdout.txt","REGRESSION.stderr.txt","REGRESSION_RUNTIME_OBSERVATIONS.json"):
        pairs["execution/"+name]=(work/name).read_bytes()
    raw_archive_items=dict(pairs)
    raw_input=(work/"EXPLICIT_GITHUB_OBJECT_INPUTS.json").read_bytes()
    raw_archive_items["source_preparation/EXPLICIT_GITHUB_OBJECT_INPUTS.private.json"]=raw_input
    raw_archive=gzip.compress(tar_bytes(raw_archive_items),compresslevel=9,mtime=0)
    with (work/"OFFLINE_RAW.tar.gz").open("xb") as stream:stream.write(raw_archive)
    account_home=work.parents[2]
    replacements=[(str(work),"<OFFLINE_TASK_ROOT>"),(str(work.parent),"<TASK_ROOT>"),(str(account_home),"<OPERATOR_HOME>"),("rog-ts","<CONFIGURED_OPERATOR_ENDPOINT>"),(account_home.name,"<OPERATOR_ACCOUNT>")]
    def project_text(text):
        for original,replacement in replacements:text=text.replace(original,replacement)
        return text
    def project_object(value):
        if isinstance(value,str):return project_text(value)
        if isinstance(value,list):return [project_object(v) for v in value]
        if isinstance(value,dict):
            if "text" in value and "bytes_hex" in value:
                raw=bytes.fromhex(value["bytes_hex"])
                if raw.decode()!=value["text"]:raise ValueError("runtime stream identity")
                projected=project_text(value["text"])
                result={k:project_object(v) for k,v in value.items() if k not in ("text","bytes_hex")}
                result.update(original_stream=pin(raw),projected_text=projected,projected_bytes_hex=projected.encode().hex(),projection="original offsets retained; stream fields are projected")
                return result
            return {project_text(k):project_object(v) for k,v in value.items()}
        return value
    mapping=[]
    for name,raw in sorted(pairs.items()):
        projected=encoded(project_object(json.loads(raw))) if name.endswith("REGRESSION_RUNTIME_OBSERVATIONS.json") else project_text(raw.decode()).encode()
        if str(account_home).encode() in projected or account_home.name.encode() in projected: raise ValueError("account projection incomplete")
        dest=PREFIX+"/offline_git/"+name
        put(dest,projected)
        mapping.append({"logical_path":name,"public_path":dest,"original":pin(raw),"public":pin(projected),"projection":"operator location/endpoint projection" if raw!=projected else "identity"})
    projection={"schema":"hepta.offline-git-regression.projection.v1","files":mapping,"private_raw_archive":{"locator":"<OFFLINE_TASK_ROOT>/OFFLINE_RAW.tar.gz",**pin(raw_archive)},"private_explicit_github_response_bundle":pin(raw_input),"private_preimages_reconstructed_by_public_verifier":False,"scope":"New process/source-preparation observations only. Historical scientific files and original run_1 are unchanged."}
    put(PREFIX+"/offline_git/PROJECTION.json",encoded(projection))
    rows=[]
    for path in sorted(out.rglob("*")):
        if path.is_file():
            raw=path.read_bytes()
            if len(raw)>512000:raise ValueError("blob ceiling")
            rows.append({"path":path.relative_to(out).as_posix(),**pin(raw),"git_blob_sha1":blob(raw)})
    manifest={"schema":"hepta.native-memory-gate-public-replay.public-files.v2","files":rows,"file_count_excluding_manifest":len(rows),"manifest_excludes_itself":True,"total_bytes_excluding_manifest":sum(r["bytes"] for r in rows),"maximum_blob_bytes":max(r["bytes"] for r in rows),"historical_manifest":{"path":PREFIX+"/offline_git/history/PUBLIC_FILES.original.json",**pin(original_raw),"git_blob_sha1":blob(original_raw)},"history_resolution":{"original_readme_path":PREFIX+"/README.md","preserved_original_path":PREFIX+"/offline_git/history/README.original.md","all_other_original_listed_paths_unchanged":True},"input_cache_and_full_negative_copies_excluded":True,"offline_fixture_and_materialized_cache_excluded":True}
    put(PREFIX+"/PUBLIC_FILES.json",encoded(manifest))
    original_by_path={r["path"]:r for r in original["files"]}
    delta=[]
    for path in sorted(out.rglob("*")):
        if not path.is_file():continue
        name=path.relative_to(out).as_posix();raw=path.read_bytes()
        if name in original_by_path and pin(raw)=={k:original_by_path[name][k] for k in ("bytes","sha256")}:continue
        delta.append({"path":name,"mode":"100644",**pin(raw),"git_blob_sha1":blob(raw)})
    handoff={"schema":"hepta.offline-git-regression.increment.v1","publish_paths":[r["path"] for r in delta],"files":delta,"original_package_git_blob":"5a4e302a87bb1baaacce4a62828ba599d27882c2","new_files":sum(r["path"] not in original_by_path and r["path"]!=PREFIX+"/PUBLIC_FILES.json" for r in delta),"modified_paths":[PREFIX+"/README.md",PREFIX+"/PUBLIC_FILES.json"],"deleted_paths":[]}
    (work/"OFFLINE_DELTA.json").write_bytes(encoded(handoff))
    print(json.dumps({"passed":True,"delta_files":len(delta),"current_files":len(rows)+1,"delta_identity":pin((work/"OFFLINE_DELTA.json").read_bytes()),"manifest_identity":pin((out/PREFIX/"PUBLIC_FILES.json").read_bytes()),"maximum_blob_bytes":manifest["maximum_blob_bytes"]},sort_keys=True))

if __name__=="__main__":
    main()
