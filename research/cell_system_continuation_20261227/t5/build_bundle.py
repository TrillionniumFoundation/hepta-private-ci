"""Build once, then verify the same source lock before any execution."""
import base64
import datetime
import gzip
import hashlib
import io
import json
from pathlib import Path
import tarfile

ROOT = Path(__file__).resolve().parent
INPUTS = ["PROTOCOL.json", "NDU_LEARNING_DERIVATION.md", "ndu_model.py",
          "native_updates.py", "native_journal.py", "step_contract_checks.py", "run_ndu_t5.py", "STEP_CONTRACT_CHECKS.json", "STEP_CONTROL.md", "optimizer_control.py", "native_reference/prepare.py",
          "native_reference/qualify_native.py", "native_reference/program.elf",
          "cloud_template.py.in", "build_bundle.py", "README.md"]

def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()

def main():
    contents = {name:(ROOT / name).read_bytes() for name in INPUTS}
    records = {name:{"bytes":len(data), "sha256":hashlib.sha256(data).hexdigest()} for name,data in contents.items()}
    lock_path = ROOT / "SOURCE_LOCK.json"
    if lock_path.exists():
        lock = json.loads(lock_path.read_bytes())
        if lock["files"] != records:
            raise ValueError("Source changed after freeze; keep old protocol and results")
    else:
        lock = {"schema":"hepta.cell.T5.source-lock.v1",
                "frozen_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),
                "training_or_assessment_run_before_freeze":False,
                "mathematical_exact_checks_run_before_freeze":True,
                "preparatory_native_calls_before_freeze":20, "files":records}
        with lock_path.open("xb") as out:
            out.write(encoded(lock))
    contents["SOURCE_LOCK.json"] = lock_path.read_bytes()
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode="w:") as archive:
        for name,data in sorted(contents.items()):
            item=tarfile.TarInfo(name); item.size=len(data); item.mtime=0; item.mode=0o644
            archive.addfile(item,io.BytesIO(data))
    payload=gzip.compress(stream.getvalue(),mtime=0)
    payload_hash=hashlib.sha256(payload).hexdigest()
    lock_hash=hashlib.sha256(contents["SOURCE_LOCK.json"]).hexdigest()
    source=contents["cloud_template.py.in"].decode().replace("__PAYLOAD_BASE64__",base64.b64encode(payload).decode()).replace("__PAYLOAD_SHA256__",payload_hash).replace("__LOCK_SHA256__",lock_hash).encode()
    if len(source)>262144:
        raise ValueError("Cloud source exceeds resource profile")
    (ROOT/"cloud_entry_t5.py").write_bytes(source)
    receipt={"schema":"hepta.cell.T5.bundle.v1","source_bytes":len(source),
             "source_sha256":hashlib.sha256(source).hexdigest(),"payload_sha256":payload_hash,
             "source_lock_sha256":lock_hash,"input_files":len(contents)}
    (ROOT/"CLOUD_BUNDLE.json").write_bytes(encoded(receipt))
    print(json.dumps(receipt,sort_keys=True))

if __name__=="__main__":
    main()
