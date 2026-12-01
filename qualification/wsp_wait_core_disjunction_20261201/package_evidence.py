"""Package source-bound incremental WAIT8 evidence without modifying its originals."""
from pathlib import Path
import hashlib,json,os,stat,sys,zipfile

def sha(b):return hashlib.sha256(b).hexdigest()
def encode(o):return (json.dumps(o,indent=2,allow_nan=False)+"\n").encode()
def main(parent,evidence,payload):
    target=evidence/"bundle_v1";target.mkdir(exist_ok=False)
    files={}
    for name in ("wait50_actions_v1","wait50_disjunction_v1","wait50_child_certificates_v1","wait50_root_independent_v1"):
        folder=parent/name;manifest=json.loads((folder/"result/MANIFEST.json").read_text())
        members={str(p.relative_to(folder/"result")) for p in (folder/"result").rglob("*") if p.is_file() and p.name!="MANIFEST.json"}
        assert set(manifest)==members
        for rel,pin in manifest.items():
            raw=(folder/"result"/rel).read_bytes()
            assert sha(raw)==pin["sha256"] and len(raw)==pin["bytes"]
        for p in sorted(folder.rglob("*")):
            if p.is_dir():continue
            assert stat.S_ISREG(p.lstat().st_mode) and not p.is_symlink()
            assert p.suffix in (".py",".json",".npz")
            files[f"incremental/{name}/{p.relative_to(folder)}"]=p.read_bytes()
    for name in ("RESULT.safe.json","RESULTS_ZH.md","derive_feature_budget.py","DERIVED_FEATURE_BUDGET.private.json","SOURCE_SEAL.json"):
        files["report/"+name]=(evidence/name).read_bytes()
    for row in payload["process_receipts"]:
        label=row["label"];assert label.isidentifier()
        for kind in ("read","status"):
            obj=row[kind];assert obj is not None and not obj.get("isError",False)
            files[f"original_tool_receipts/{label}.{kind}.json"]=encode(obj)
        read=json.loads(next(b["text"] for b in row["read"]["content"] if b["type"]=="text"))
        status=json.loads(next(b["text"] for b in row["status"]["content"] if b["type"]=="text"))
        assert read["job_id"]==status["job_id"]==row["job_id"]
        assert status["state"]=="succeeded" and status["exit_code"]==0
        for stream in ("stdout","stderr"):
            rec=read[stream];assert rec["offset"]==0 and rec["eof"]
            raw=bytes.fromhex(rec["bytes_hex"]);assert len(raw)==rec["size"]==rec["next_offset"]
            assert raw.decode()==rec["text"]
            files[f"original_logs/{label}.{stream}"]=raw
    dependencies={
        "old128_archive":{"sha256":"5466a067bad6f75bbbf8e877461b56632fbcaffe6fa2af9dd3248842428e2dca","bytes":52410014,
            "path":json.loads((parent/"INPUT_PROVENANCE.private.json").read_text())["archive_path"],"included_in_this_incremental_zip":False},
        "prior_B_Q_evidence":{"sha256":"cb8b9f7dc858ae307c1b988df67fa7bf64b335defe4fa44fcaedbb5359f0f18a","bytes":19244028,
            "path":str(parent/"evidence_v1/Hepta_Belief_Sign_and_Continuation_Geometry_20261201.zip"),"included_in_this_incremental_zip":False},
        "input_provenance_sha256":sha((parent/"INPUT_PROVENANCE.private.json").read_bytes()),
        "scope":"Incremental raw files for original WAIT50 diagnosis, bounded eight-state search, its original numeric failures, both posthoc exact certificates, independent source-bound readback, and new-root feature/action diagnosis. Referenced previous inputs remain durable separate files."}
    for key in ("old128_archive","prior_B_Q_evidence"):
        d=dependencies[key];p=Path(d["path"]);assert p.stat().st_size==d["bytes"]
        with p.open("rb") as f:assert hashlib.file_digest(f,"sha256").hexdigest()==d["sha256"]
    files["INPUT_DEPENDENCIES.private.json"]=encode(dependencies)
    files["INPUT_PROVENANCE.private.json"]=(parent/"INPUT_PROVENANCE.private.json").read_bytes()
    files["PACKAGING_SOURCE.py"]=Path(__file__).read_bytes()
    files["PACKAGE_METADATA.json"]=encode({"schema":"hepta-private-incremental-evidence-v1",
        "report_source_commit":payload["report_source_commit"],"readback_commit":payload["readback_commit"],
        "candidate_adopted":False,"new_neural_forward_calls":0,"new_worlds":0,"new512_used":False,
        "original_science_job_ids":{r["label"]:r["job_id"] for r in payload["process_receipts"]},
        "packaging_does_not_rerun_any_science":True})
    manifest={k:{"bytes":len(b),"sha256":sha(b)} for k,b in sorted(files.items())}
    files["FILES.sha256.json"]=encode(manifest)
    package=target/"Hepta_WAIT8_Exact_Exclusion_and_Feature_Moments_20261201.zip"
    with zipfile.ZipFile(package,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for name,raw in sorted(files.items()):z.writestr(name,raw)
    os.chmod(package,0o600)
    with package.open("rb") as f:os.fsync(f.fileno())
    with zipfile.ZipFile(package) as z:
        assert set(z.namelist())==set(files)
        assert z.testzip() is None
        for name,raw in files.items():assert z.read(name)==raw
    receipt={"status":"INCREMENTAL_EVIDENCE_PACKAGE_COMPLETE_AND_FULL_READBACK_PASS",
        "path":str(package),"bytes":package.stat().st_size,"sha256":sha(package.read_bytes()),
        "members":len(files),"uncompressed_bytes":sum(map(len,files.values())),
        "included":"All new private sources/protocols/results/certificates/diagnostic rows plus original five job stdout/stderr and authoritative statuses.",
        "not_included":"The separate original52MB old128 input and prior19MB B/Q package are dependency-pinned, not duplicated.",
        "official_library_upload":"PENDING_EXECUTOR_RECOVERY; durable H original is not a Library download link."}
    (target/"PACKAGE_RECEIPT.private.json").write_bytes(encode(receipt))
    print(json.dumps(receipt),flush=True)
if __name__=="__main__":main(Path(sys.argv[1]),Path(sys.argv[2]),json.load(sys.stdin))
