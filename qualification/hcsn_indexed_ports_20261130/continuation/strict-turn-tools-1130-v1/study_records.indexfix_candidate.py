"""Validation and packaging of the original HCSN investigator's accepted rows."""
from datetime import datetime, timezone
from decimal import Decimal
import copy
import hashlib
import json
from pathlib import Path
import shutil
import tempfile
import zipfile

BASE_ROWS = 33
BASE_PREFIX_SHA = "bf1a4253f55d1c4fa5607926391ec24babecf91f554a7cef9cc24c8e148ed02d"
BASE_MS = 27_314_013
ORIGINAL_MS = 72_900_000
NEW_MS = 72_900_000
FINAL_MS = BASE_MS + NEW_MS
SUPERVISOR_SHA = "924366d2a341f9577baec0fb97d62a1ad4143e0cf130c000d111488262d3da17"
CHUNK = 448 * 1024
REPOSITORY_BLOB_LIMIT = 512_000

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def wire_json(value):
    return (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False) + "\n").encode()

def utc():
    return datetime.now(timezone.utc).isoformat()

def milliseconds(row):
    if not row["accepted"]:
        return 0
    value = Decimal(str(row["elapsed_seconds"])) * 1000
    if value != value.to_integral_value() or value <= 0 or row["exit_code"] != 0:
        raise ValueError("invalid accepted research time")
    return int(value)

def read_journal(root, base_rows=BASE_ROWS, base_sha=BASE_PREFIX_SHA, base_ms=BASE_MS):
    raw = (root / "session-index.jsonl").read_bytes()
    complete = raw[:raw.rfind(b"\n") + 1]
    lines = complete.splitlines(keepends=True)
    if len(lines) < base_rows or sha(b"".join(lines[:base_rows])) != base_sha:
        raise ValueError("initial journal prefix does not match the historical receipt")
    rows = [json.loads(line) for line in lines]
    if [r["round"] for r in rows] != list(range(1, len(rows)+1)):
        raise ValueError("journal sequence has a gap or duplicate")
    if sum(map(milliseconds, rows[:base_rows])) != base_ms:
        raise ValueError("historical accepted duration changed")
    return lines, rows

def evidence(root, row):
    if not row["accepted"] or row["exit_code"] != 0 or len(row["evidence"]) < 2:
        raise ValueError("round did not pass original acceptance")
    directory = root / "rounds" / str(row["round"]).zfill(4)
    conclusion = (directory / "conclusion.md").read_bytes()
    if len(conclusion) <= 80 or sha(conclusion) != row["summary_sha256"]:
        raise ValueError("incorrect conclusion")
    yield "conclusion.md", conclusion
    work = (directory / "work").resolve(strict=True)
    for name, expected in sorted(row["evidence"].items()):
        relative = Path(name)
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("unsafe evidence pathname")
        path = (work / relative).resolve(strict=True)
        if work not in path.parents or not path.is_file():
            raise ValueError("evidence outside original work")
        body = path.read_bytes()
        if sha(body) != expected:
            raise ValueError("changed evidence: " + name)
        yield "work/" + name, body

def first_crossing(rows, budget_ms):
    elapsed = 0
    for i, row in enumerate(rows, start=1):
        elapsed += milliseconds(row)
        if elapsed >= budget_ms:
            return i, elapsed
    return None

def verified_gate(root, lines, rows, budget_ms):
    crossed = first_crossing(rows, budget_ms)
    if crossed is None:
        return None
    index, elapsed = crossed
    total_files = total_bytes = nrounds = 0
    for row in rows[:index]:
        if row["accepted"]:
            nrounds += 1
            for name, body in evidence(root, row):
                if name != "conclusion.md":
                    total_files += 1
                    total_bytes += len(body)
    return dict(gate_ms=budget_ms, baseline_accepted_ms=BASE_MS,
                accepted_ms=elapsed, new_accepted_ms=elapsed-BASE_MS,
                crossing_round=index, previous_row_accepted_ms=elapsed-milliseconds(rows[index-1]),
                accepted_rounds=nrounds, verified_evidence_files=total_files,
                verified_evidence_bytes=total_bytes, supervisor_sha256=SUPERVISOR_SHA,
                index_prefix_sha256=sha(b"".join(lines[:index])))

def verify_archived_members(path, expected):
    """Read each closed ZIP through its central directory before accepting the snapshot."""
    with zipfile.ZipFile(path) as archive:
        entries = archive.infolist()
        if [item.filename for item in entries] != [item["path"] for item in expected]:
            raise ValueError("incorrect archived member identities: " + str(path))
        for info, record in zip(entries, expected):
            digest = hashlib.sha256()
            size = 0
            with archive.open(info) as stream:
                for block in iter(lambda: stream.read(CHUNK), b""):
                    size += len(block)
                    digest.update(block)
            if size != record["bytes"] or digest.hexdigest() != record["sha256"]:
                raise ValueError("archived member differs from evidence: " + info.filename)

def snapshot_for_round(root, row, parent, elapsed, prefix_sha):
    """Lossless local package. The repository receives the written findings and reproducible evidence."""
    key = str(row["round"]).zfill(4)
    out = parent / key
    if out.exists():
        m = json.loads((out / "manifest.json").read_text())
        if m["index_prefix_sha256"] != prefix_sha or m["summary_sha256"] != row["summary_sha256"]:
            raise ValueError("different previously archived row")
        return out
    parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(dir=parent, prefix=".pending-"+key+"-"))
    files = []
    try:
        with zipfile.ZipFile(tmp / "evidence.zip", "w", compression=zipfile.ZIP_DEFLATED, compresslevel=4) as full, \
             zipfile.ZipFile(tmp / "reproduction.zip", "w", compression=zipfile.ZIP_DEFLATED, compresslevel=4) as share:
            for name, body in evidence(root,row):
                info = zipfile.ZipInfo(name, (2000,1,1,0,0,0))
                info.compress_type = zipfile.ZIP_DEFLATED
                info.external_attr = 0o100644 << 16
                full.writestr(info, body)
                # Published capsule carries authored methods, calculations and scientific results.
                # Third-party raw corpora, recordings, model weights, binaries and nested archives
                # stay in the owner's hash-bound full package. Every file still has a manifest entry.
                suffix = Path(name).suffix.lower()
                included = suffix in {".md",".py",".r",".rs",".cpp",".cc",".c",".h",".hpp",".jl",
                                      ".m",".sh",".toml",".yaml",".yml",".json",".csv",".tsv",".txt",
                                      ".svg",".png",".npz",".npy"} and len(body) <= 2_000_000
                included = included or name == "conclusion.md"
                if included:
                    share.writestr(copy.copy(info), body)
                if name == "conclusion.md":
                    (tmp / "conclusion.md").write_bytes(body)
                files.append(dict(path=name, bytes=len(body), sha256=sha(body),
                                  in_repository_capsule=included))
        fullpath = tmp / "evidence.zip"
        public = tmp / "reproduction.zip"
        verify_archived_members(fullpath, files)
        verify_archived_members(public, [record for record in files if record["in_repository_capsule"]])
        full_sha=sha(fullpath.read_bytes())
        parts = []
        with public.open("rb") as stream:
            while True:
                part=stream.read(CHUNK)
                if not part:
                    break
                partname="reproduction.zip.part"+str(len(parts)+1).zfill(3)
                (tmp/partname).write_bytes(part)
                parts.append(dict(path=partname, bytes=len(part), sha256=sha(part)))
        out_manifest=dict(round=row["round"], accepted_utc=row["when"],
                          round_ms=milliseconds(row), accepted_ms_including_history=elapsed,
                          new_accepted_ms=elapsed-BASE_MS, summary_sha256=row["summary_sha256"],
                          index_prefix_sha256=prefix_sha, files=files, capsule_parts=parts,
                          capsule_sha256=sha(public.read_bytes()),full_package_sha256=full_sha,
                          full_package_bytes=fullpath.stat().st_size,
                          full_package_relative_to_study="continuation-state/rounds/"+key+"/evidence.zip")
        (tmp/"manifest.json").write_bytes(wire_json(out_manifest))
        tmp.rename(out)
        return out
    finally:
        if tmp.exists():
            shutil.rmtree(tmp)

def repository_payload(bundle):
    manifest_body=(bundle/"manifest.json").read_bytes()
    manifest=json.loads(manifest_body)
    conclusion=(bundle/"conclusion.md").read_bytes()
    if sha(conclusion)!=manifest["summary_sha256"]:
        raise ValueError("changed cached conclusion")
    data={"manifest.json":manifest_body,"conclusion.md":conclusion}
    overall=hashlib.sha256()
    for part in manifest["capsule_parts"]:
        key=part["path"]
        if key!="reproduction.zip.part"+str(len(data)-1).zfill(3):
            raise ValueError("invalid part sequence")
        body=(bundle/key).read_bytes()
        if sha(body)!=part["sha256"] or len(body)!=part["bytes"]:
            raise ValueError("changed capsule part")
        overall.update(body);data[key]=body
    if overall.hexdigest()!=manifest["capsule_sha256"]:
        raise ValueError("changed publication capsule")
    if len(conclusion)>REPOSITORY_BLOB_LIMIT:
        head=conclusion[:4096].decode("utf-8",errors="replace")
        data["conclusion.md"]=(head+"\n\nComplete original conclusion and its SHA-256 are in the reproduction capsule and manifest.\n").encode()
    if len(manifest_body)>REPOSITORY_BLOB_LIMIT:
        chunks=[]
        for i,offset in enumerate(range(0,len(manifest_body),CHUNK),start=1):
            name="manifest.json.part"+str(i).zfill(3)
            part=manifest_body[offset:offset+CHUNK]
            data[name]=part;chunks.append(dict(path=name,bytes=len(part),sha256=sha(part)))
        data["manifest.json"]=wire_json(dict(round=manifest["round"],index_prefix_sha256=manifest["index_prefix_sha256"],
            full_manifest_sha256=sha(manifest_body),full_manifest_bytes=len(manifest_body),manifest_parts=chunks))
    if any(len(body)>REPOSITORY_BLOB_LIMIT for body in data.values()):
        raise ValueError("research archive payload exceeds the repository blob budget")
    return data
