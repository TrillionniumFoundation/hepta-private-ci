"""Publish complete projected common-source Rust receipts, preserving failed attempts."""
from pathlib import Path
import argparse
import gzip
import hashlib
import io
import json
import tarfile

PREFIX="research/cell_rsi_audit_20261228/validation/common_rust_gate"
ATTEMPTS=("009-common-rust-prepare","010-common-rust-local-recovery","011-common-rust-gate","014-common-rust-receipt-recovery","015-common-cli-and-capture-gate")
EXTRA=("CARGO_LOCK_DETAIL_READONLY.json","CARGO_LOCK_READONLY.json","CLI_CAPTURE_CONSUMERS.txt","CLI_DEPENDENCY_READBACK.json","JUNIT_LOCATION_READBACK.json","POST_FAILED_FETCH_LOCAL_OBJECTS.json","COMMON_RUST_RUNTIME_OBSERVATIONS.json")

def identity(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def encoded(value):
    return (json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2)+"\n").encode()

def tar_bytes(files):
    output=io.BytesIO()
    with tarfile.open(fileobj=output,mode="w",format=tarfile.USTAR_FORMAT) as archive:
        for name,raw in sorted(files.items()):
            item=tarfile.TarInfo(name); item.size=len(raw); item.mode=0o644; item.mtime=0
            archive.addfile(item,io.BytesIO(raw))
    return output.getvalue()

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--task-root",type=Path,required=True)
    ap.add_argument("--output",type=Path,required=True)
    ap.add_argument("--readme",type=Path,required=True)
    ap.add_argument("--verifier",type=Path,required=True)
    args=ap.parse_args()
    root=args.task_root.resolve(); out=args.output/PREFIX
    if out.exists(): raise ValueError("publication destination exists")
    out.mkdir(parents=True)
    operator_home=root.parents[1]
    old=root.parent/"hepta-cell-rsi-6b832395c6d8"
    replacements=[(str(root),"<TASK_ROOT>"),(str(old),"<BUILD_CACHE_CHECKOUT>"),(str(operator_home),"<OPERATOR_HOME>"),("rog-ts","<CONFIGURED_OPERATOR_ENDPOINT>"),(operator_home.name,"<OPERATOR_ACCOUNT>")]
    def project_text(text):
        for old,new in replacements: text=text.replace(old,new)
        return text
    def project_object(obj):
        if isinstance(obj,str): return project_text(obj)
        if isinstance(obj,list): return [project_object(x) for x in obj]
        if isinstance(obj,dict):
            if "bytes_hex" in obj and "text" in obj:
                raw=bytes.fromhex(obj["bytes_hex"])
                if raw.decode()!=obj["text"]: raise ValueError("connector text/hex mismatch")
                text=project_text(obj["text"])
                value={k:project_object(v) for k,v in obj.items() if k not in ("bytes_hex","text")}
                value.update({"original_stream":identity(raw),"projected_text":text,"projected_bytes_hex":text.encode().hex(),"stream_projection":"original offsets/sizes retained; text and hex contain projected bytes"})
                return value
            return {project_text(k):project_object(v) for k,v in obj.items()}
        return obj
    raw_files={}
    for attempt in ATTEMPTS:
        folder=root/"attempts"/attempt
        for path in sorted(folder.rglob("*")):
            if path.is_file():
                raw_files[path.relative_to(root).as_posix()]=path.read_bytes()
    for name in EXTRA: raw_files[name]=(root/name).read_bytes()
    raw_tar=tar_bytes(raw_files); raw_gz=gzip.compress(raw_tar,compresslevel=9,mtime=0)
    raw_archive=root/"COMMON_RUST_RAW.tar.gz"
    with raw_archive.open("xb") as stream: stream.write(raw_gz)
    public={}; rows=[]
    for name,raw in sorted(raw_files.items()):
        if name=="COMMON_RUST_RUNTIME_OBSERVATIONS.json":
            projected=encoded(project_object(json.loads(raw)))
        else:
            projected=project_text(raw.decode()).encode()
        if str(operator_home).encode() in projected or operator_home.name.encode() in projected: raise ValueError("private account projection incomplete")
        public[name]=projected
        rows.append({"logical_path":name,"original":identity(raw),"public":identity(projected),"projection": "operator locations and endpoint labels" if raw!=projected else "identity"})
    body=tar_bytes(public); packed=gzip.compress(body,compresslevel=9,mtime=0)
    parts=[]
    for i,start in enumerate(range(0,len(packed),480000)):
        name=f"logs/COMPLETE.tar.gz.part{i:03d}"
        part=packed[start:start+480000]
        path=out/name; path.parent.mkdir(parents=True,exist_ok=True); path.write_bytes(part)
        parts.append({"path":PREFIX+"/"+name,**identity(part)})
    archive={"schema":"hepta.common-rust-gate.evidence-archive.v1","members":rows,"compressed_identity":identity(packed),"tar_identity":identity(body),"parts":parts,"raw_archive":{"private_locator":"<TASK_ROOT>/COMMON_RUST_RAW.tar.gz",**identity(raw_gz)},"projection":"Account paths and operational endpoint labels only; source bytes, outcomes and error text apart from those locations are retained. Private preimages are not reconstructed by public verification."}
    (out/"ARCHIVE.json").write_bytes(encoded(archive))
    aliases={
        "STANDARD_SOURCE_FREEZE.json":"attempts/011-common-rust-gate/SOURCE_FREEZE.json",
        "STANDARD_SOURCE_UNCHANGED.json":"attempts/011-common-rust-gate/SOURCE_UNCHANGED.json",
        "ORIGINAL_COLLECTOR_RESULT.json":"attempts/011-common-rust-gate/RESULT.json",
        "RECEIPT_RECOVERY.json":"attempts/014-common-rust-receipt-recovery/RESULT.json",
        "COMMON_555.junit.xml":"attempts/014-common-rust-receipt-recovery/junit.xml",
        "CLI_SOURCE_FREEZE.json":"attempts/015-common-cli-and-capture-gate/SOURCE_FREEZE.json",
        "CURRENT_CLI_BINDING.json":"attempts/015-common-cli-and-capture-gate/CURRENT_CLI_BINDING.json",
        "CAPTURE_SOURCE_FREEZE.json":"attempts/015-common-cli-and-capture-gate/CAPTURE_SOURCE_FREEZE.json",
        "CURRENT_CLI_RESULT.json":"attempts/015-common-cli-and-capture-gate/RESULT.json",
        "CURRENT_CLI_3.junit.xml":"attempts/015-common-cli-and-capture-gate/junit.xml",
        "CLI_DEPENDENCY_READBACK.json":"CLI_DEPENDENCY_READBACK.json",
        "RUNTIME_OBSERVATIONS.json":"COMMON_RUST_RUNTIME_OBSERVATIONS.json",
        "JUNIT_LOCATION_READBACK.json":"JUNIT_LOCATION_READBACK.json",
    }
    for name,logical in aliases.items(): (out/name).write_bytes(public[logical])
    original=json.loads(public["attempts/011-common-rust-gate/RESULT.json"])
    recovered=json.loads(public["attempts/014-common-rust-receipt-recovery/RESULT.json"])
    current=json.loads(public["attempts/015-common-cli-and-capture-gate/RESULT.json"])
    gates={"schema":"hepta.common-rust-gate.results.v1","head":original["head"],"tree":original["tree"],"standard_test_command":original["process"],"original_collector_exit_code":1,"original_collector_failure_preserved":True,"receipt_recovery":recovered,"cli_build":json.loads(public["attempts/015-common-cli-and-capture-gate/cli_build.process.json"]),"current_cli_tests":json.loads(public["attempts/015-common-cli-and-capture-gate/capture_test.process.json"]),"current_cli_result":current,"distinct_tests_executed":555,"current_cli_rechecks":3,"total_test_case_executions":558,"unchanged_profile_skips":6,"all_executed_tests_passed":True,"later_rust_changes_certified":False,"final_document_gate_run":False}
    (out/"GATES.json").write_bytes(encoded(gates))
    (out/"README.md").write_bytes(args.readme.read_bytes())
    (out/"verify.py").write_bytes(args.verifier.read_bytes())
    (out/"publish.py").write_bytes(Path(__file__).read_bytes())
    rows=[]
    for path in sorted(out.rglob("*")):
        if path.is_file():
            raw=path.read_bytes()
            if len(raw)>512000: raise ValueError("oversized public file")
            rows.append({"path":path.relative_to(args.output).as_posix(),**identity(raw)})
    paths=[r["path"] for r in rows]+[PREFIX+"/PUBLIC_FILES.json"]
    manifest={"schema":"hepta.common-rust-gate.public-files.v1","files":rows,"publish_paths":sorted(paths),"manifest_excludes_itself":True,"maximum_blob_bytes":max(r["bytes"] for r in rows),"aliases_to_archive_members":aliases,"raw_archive":archive["raw_archive"]}
    (out/"PUBLIC_FILES.json").write_bytes(encoded(manifest))
    print(json.dumps({"passed":True,"output":str(out),"files":len(paths),"manifest":identity((out/"PUBLIC_FILES.json").read_bytes()),"archive_members":len(public),"parts":len(parts),"raw_archive":identity(raw_gz),"maximum_blob_bytes":manifest["maximum_blob_bytes"]},sort_keys=True))

if __name__=="__main__":
    main()
