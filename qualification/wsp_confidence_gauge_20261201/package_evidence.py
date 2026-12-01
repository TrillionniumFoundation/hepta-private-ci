"""Preserve complete four-arm gauge outputs and source identities; no new evaluation."""
from pathlib import Path
import gzip,hashlib,json,os,stat,sys,zipfile

def sha(b):return hashlib.sha256(b).hexdigest()
def enc(x):return (json.dumps(x,indent=2,allow_nan=False)+"\n").encode()
def main(root,evidence,payload):
    out=evidence/"bundle_v1";out.mkdir(exist_ok=False)
    result=root/"result";manifest=json.loads((result/"MANIFEST.json").read_text())
    members={str(p.relative_to(result)) for p in result.rglob("*") if p.is_file() and p.name!="MANIFEST.json"}
    assert members==set(manifest)
    files={}
    for name,pin in manifest.items():
        p=result/name;assert p.is_file() and not p.is_symlink()
        raw=p.read_bytes();assert len(raw)==pin["bytes"] and sha(raw)==pin["sha256"]
        files["experiment/result/"+name]=raw
    files["experiment/result/MANIFEST.json"]=(result/"MANIFEST.json").read_bytes()
    for name in ("study.py","PROTOCOL.json","PROOF.md","SOURCE_SEAL.json"):
        files["experiment/"+name]=(root/name).read_bytes()
    for name in ("RESULT.safe.json","RESULTS_ZH.md","SOURCE_SEAL.json"):
        files["report/"+name]=(evidence/name).read_bytes()
    files["FORMULA_REVIEW.private.json"]=enc(payload["formula_review"])
    for kind in ("read","status"):
        obj=payload[kind];assert obj is not None and not obj.get("isError",False)
        files["original_tool_receipts/science."+kind+".json"]=enc(obj)
    rd=json.loads(next(c["text"] for c in payload["read"]["content"] if c["type"]=="text"))
    st=json.loads(next(c["text"] for c in payload["status"]["content"] if c["type"]=="text"))
    assert rd["job_id"]==st["job_id"]==payload["job_id"] and st["state"]=="succeeded" and st["exit_code"]==0
    for stream in ("stdout","stderr"):
        r=rd[stream];assert r["offset"]==0 and r["eof"]
        b=bytes.fromhex(r["bytes_hex"]);assert len(b)==r["size"]==r["next_offset"] and b.decode()==r["text"]
        files["original_logs/science."+stream]=b
    proto=json.loads((root/"PROTOCOL.json").read_text());pins=proto["inputs"]
    for name,key in (("normalized_replay.py","normalized_replay_path"),("normalized_delta","normalized_binary_path")):
        path=Path(pins[key]);raw=path.read_bytes()
        digest=pins["normalized_replay_sha256" if key=="normalized_replay_path" else "normalized_binary_sha256"]
        assert sha(raw)==digest
        files["normalized_kernel/"+name]=raw
    parent=root.parent;source=json.loads((parent/"INPUT_PROVENANCE.private.json").read_text())
    archive_path=Path(source["archive_path"])
    with archive_path.open("rb") as f:assert hashlib.file_digest(f,"sha256").hexdigest()==pins["old128_archive_sha256"]
    with zipfile.ZipFile(archive_path) as archive:
        old=archive.read("repair/candidates/KEEP.MODEL.json.gz");assert sha(old)==pins["KEEP_gzip_sha256"]
        files["checkpoint_sources/KEEP.MODEL.json.gz"]=old
    new=(parent/"result/ALL_CORRECT_TERMINAL/PROPOSED_B49.MODEL.json.gz").read_bytes()
    assert sha(new)==pins["all_correct_B49_gzip_sha256"]
    files["checkpoint_sources/ALL_CORRECT_B49.MODEL.json.gz"]=new
    files["INPUT_DEPENDENCIES.private.json"]=enc({
        "old128_archive_path":str(archive_path),"old128_archive_bytes":pins["old128_archive_bytes"],
        "old128_archive_sha256":pins["old128_archive_sha256"],
        "old128_archive_duplicated_in_this_bundle":False,
        "scope":"Full newly generated composition outputs, raw Fraction vectors and native input/output are included. Old graph/state/hidden archive remains separately hash-pinned."})
    files["PACKAGING_SOURCE.py"]=Path(__file__).read_bytes()
    index={k:{"bytes":len(v),"sha256":sha(v)} for k,v in sorted(files.items())}
    files["FILES.sha256.json"]=enc(index)
    path=out/"Hepta_Confidence_Gauge_Four_Arm_Actual_Words_20261201.zip"
    with zipfile.ZipFile(path,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for name,data in sorted(files.items()):z.writestr(name,data)
    os.chmod(path,0o600)
    with path.open("rb") as f:os.fsync(f.fileno())
    with zipfile.ZipFile(path) as z:
        assert set(z.namelist())==set(files) and z.testzip() is None
        for name,data in files.items():assert z.read(name)==data
    receipt={"status":"COMPLETE_GAUGE_RAW_BUNDLE_FULL_READBACK_PASS","path":str(path),"bytes":path.stat().st_size,
        "sha256":sha(path.read_bytes()),"members":len(files),"uncompressed_bytes":sum(map(len,files.values())),
        "includes":"All384 world composition/value/comparison files, exact program artifacts, native input/output/source/binary, checkpoint sources, manifests, original job logs/status and review.",
        "old128_archive_included":False,"official_library_upload":"PENDING_EXECUTOR_RECOVERY"}
    (out/"PACKAGE_RECEIPT.private.json").write_bytes(enc(receipt));print(json.dumps(receipt),flush=True)
if __name__=="__main__":main(Path(sys.argv[1]),Path(sys.argv[2]),json.load(sys.stdin))
