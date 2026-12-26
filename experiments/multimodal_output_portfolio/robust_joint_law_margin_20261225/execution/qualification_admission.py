"""Admit a completed qualification prefix, never a standalone passed RESULT."""
import hashlib
import json
from pathlib import Path

EXPECTED = {"ADMISSION.json","PROCESS.json","LAST_JOURNAL_EVENT.json",
            "data/RESULT.json","data/JOURNAL_CLOSE.json","data/journal.jsonl"}

def admit_qualification(root, manifest_sha256, source_commit, source_manifest):
    root = Path(root).resolve(strict=True)
    raw = (root/"FILE_MANIFEST.json").read_bytes()
    if len(raw)>65536 or hashlib.sha256(raw).hexdigest()!=manifest_sha256:
        raise ValueError("complete qualification manifest identity")
    manifest = json.loads(raw)
    files = manifest.get("files",{})
    if manifest.get("finalization_errors") != [] or set(files)!=EXPECTED:
        raise ValueError("complete successful qualification inventory required")
    observed = set()
    for path in root.rglob("*"):
        if path.is_symlink():
            raise ValueError("qualification snapshot symlink")
        if path.is_file():
            observed.add(path.relative_to(root).as_posix())
    if observed != EXPECTED|{"FILE_MANIFEST.json"}:
        raise ValueError("qualification failure, extra or missing artifact")
    data = {}
    for name,wanted in files.items():
        path = root/name
        if path.stat().st_size>4<<20:
            raise ValueError("bounded qualification member")
        value = path.read_bytes()
        identity = {"bytes":len(value),"sha256":hashlib.sha256(value).hexdigest()}
        if identity != wanted:
            raise ValueError("qualification complete member identity: "+name)
        data[name]=value
    result = json.loads(data["data/RESULT.json"])
    admission = json.loads(data["ADMISSION.json"])
    process = json.loads(data["PROCESS.json"])
    close = json.loads(data["data/JOURNAL_CLOSE.json"])
    if (result.get("passed") is not True or result.get("role")!="qualify"
            or result.get("source_commit")!=source_commit
            or result.get("source_manifest")!=source_manifest
            or result.get("case_counts")!={"exp":15,"log":10,"arithmetic":10,"refusal":12}
            or len(result.get("cases",[]))!=47
            or any(x.get("passed") is not True for x in result["cases"])):
        raise ValueError("complete 47-case matching successful qualification")
    if (admission.get("role")!="qualify" or admission.get("source_commit")!=source_commit
            or admission.get("source_manifest")!=source_manifest
            or admission.get("numpy_or_torch_imported") is not False
            or admission.get("actual_limits")!=admission.get("requested_limits")
            or len(admission.get("affinity",[]))!=1 or admission.get("nice")!=15):
        raise ValueError("qualification admission/source/resource binding")
    if (process.get("role")!="qualify" or process.get("status")!="PASSED"
            or process.get("error") is not None or process.get("finalization_errors")!=[]):
        raise ValueError("qualification process/finalization success required")
    journal = data["data/journal.jsonl"]
    lines = journal.splitlines()
    if (close.get("exact_complete_prefix") is not True
            or close.get("actual_bytes")!=len(journal) or close.get("complete_bytes")!=len(journal)
            or close.get("records_complete")!=len(lines) or not journal.endswith(b"\n")):
        raise ValueError("qualification journal complete prefix")
    events = [json.loads(line) for line in lines]
    if (any(event.get("index")!=index for index,event in enumerate(events))
            or not events or events[-1].get("kind")!="qualification_complete"
            or events[-1].get("value",{}).get("passed") is not True
            or events[-1].get("value",{}).get("cases")!=47
            or json.loads(data["LAST_JOURNAL_EVENT.json"])!=events[-1]):
        raise ValueError("qualification retained final event")
    return {"files":files,"manifest":{"bytes":len(raw),"sha256":manifest_sha256},
            "result":result,
            "boundary":"Root separately verifies authoritative h exit0, full logs and whole archive before diagnostic authorization"}
