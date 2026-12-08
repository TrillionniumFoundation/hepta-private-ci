"""Preserve and independently join original bytes; no tools, children or model recomputation."""

import gzip
import hashlib
import io
import json
from pathlib import Path
import sqlite3
import tarfile
import time
import zipfile


ROOT = Path(__file__).resolve().parent
RAW = ROOT / "execution-v1"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)


def load(relative):
    return json.loads((RAW / relative).read_bytes())


def main():
    start, cpu = time.perf_counter(), time.process_time()
    paths = sorted(path for path in RAW.rglob("*") if path.is_file())
    if any(path.is_symlink() for path in paths):
        raise ValueError("original cannot be a link")
    originals = {path.relative_to(RAW).as_posix(): path.read_bytes() for path in paths}
    plan, result = load("PLAN.json"), load("RESULT.json")
    assert result["status"] == "BOUNDARY_PASS" and len(result["gates"]) == 21 and all(result["gates"].values())
    assert sha(originals["PLAN.json"]) == result["plan_sha256"]
    with zipfile.ZipFile(io.BytesIO(originals["FROZEN-SOURCES.zip"])) as archive:
        assert sha(originals["FROZEN-SOURCES.zip"]) == plan["frozen_sources"]["sha256"]
        assert set(archive.namelist()) == {r["path"] for r in plan["frozen_sources"]["files"]}
        for row in plan["frozen_sources"]["files"]:
            content = archive.read(row["path"])
            assert (len(content), sha(content)) == (row["bytes"], row["sha256"])
    public_entries, public_index = [], []
    db = sqlite3.connect((RAW / "world.sqlite").resolve().as_uri()+"?mode=ro", uri=True)
    try:
        rows = list(db.execute("SELECT sequence,request_id,raw_utf8,raw_sha256,response FROM exposures_v2 ORDER BY sequence"))
    finally:
        db.close()
    assert len(rows) == 14
    for i, request_id, raw_request, request_sha, response_text in rows:
        worker = 1 if i <= 4 else 2 if i <= 9 else 3
        attempt_name = f"worker-{worker:02}/ATTEMPT-{i:02}.json"
        attempt, returned, audit = load(attempt_name), load(f"worker-{worker:02}/TOOL-RETURN-{i:02}.json"), load(f"owner/ADMISSION-{i:02}.json")
        raw = originals[f"public/source-{i:02}.json"]
        value, private_request, response = json.loads(raw), json.loads(raw_request), json.loads(response_text)
        assert raw_request == attempt["raw_request_utf8"] and request_sha == attempt["raw_request_sha256"] == sha(raw_request.encode())
        assert canonical(response) == response_text and response == returned["response"] and returned["problem"] is None
        assert audit["journal_join"] == "exact_complete_record" and audit["public_body_sha256"] == sha(raw)
        assert audit["original_attempt_sha256"] == sha(originals[attempt_name]) and audit["problem"] is None
        assert value["request"] == {key: private_request[key] for key in ("profile", "request_id", "deployment_id", "revision", "operation", "arguments")}
        assert value["observation"] == dict(resolution=response["resolution"], outcome=response["receipt"]["outcome"])
        assert value["source_id"] == plan["calls"][i-1]["source_id"] and value["request"]["request_id"] == request_id
        assert plan["private_tool_info"]["environment_commitment"].encode() not in raw
        public_entries.append(dict(body_utf8=raw.decode(), body_sha256=sha(raw)))
        public_index.append(dict(path=f"public/source-{i:02}.json", bytes=len(raw), sha256=sha(raw),
            source_id=value["source_id"], context_id=value["context"]["context_id"], world_id=value["world_id"],
            episode_id=value["episode_id"], request_id=request_id, operation=value["request"]["operation"],
            resolution=value["observation"]["resolution"], outcome_status=value["observation"]["outcome"]["status"]))
    child_pids, parent_pids = [], []
    for name in sorted(originals):
        if name.endswith("/PROCESS.json"):
            record = json.loads(originals[name])
            folder = name.rsplit("/", 1)[0]
            assert record["response_status"] == "COMPLETED" and record["returncode"] == 0 and not record["timed_out"]
            for stream in ("stdout", "stderr"):
                assert sha(originals[folder+"/"+stream.upper()+".bin"]) == record[stream+"_sha256"]
            if "/child-" in name:
                child_pids.append(record["pid"])
                request = json.loads(originals[folder+"/STDIN.bin"])
                output = json.loads(originals[folder+"/STDOUT.bin"])
                assert sha(originals[folder+"/STDIN.bin"]) == output["request_sha256"]
                assert request["expected_identity"] == plan["identity"]["public_child_identity"]
            else:
                parent_pids.append(record["pid"])
    assert len(child_pids) == 14 and len(parent_pids) == 3 and len(set(child_pids+parent_pids)) == 17
    final = load("artifacts/ARTIFACT-14.json")
    assert set(final["checkpoint"]["sources"]) == {entry["body_utf8"] for entry in public_entries}
    assert sha(originals["artifacts/ARTIFACT-14.json"]) == load("worker-03/child-restore-14/STDOUT.bin")["artifact_sha256"]
    payload = io.BytesIO()
    with gzip.GzipFile(filename="", mode="wb", fileobj=payload, mtime=0) as zipped:
        with tarfile.open(fileobj=zipped, mode="w") as archive:
            for name, raw in originals.items():
                member = tarfile.TarInfo(name)
                member.size, member.mode, member.mtime = len(raw), 0o600, 0
                archive.addfile(member, io.BytesIO(raw))
    compressed = payload.getvalue()
    with tarfile.open(fileobj=io.BytesIO(compressed), mode="r:gz") as archive:
        assert set(archive.getnames()) == set(originals)
        for member in archive.getmembers():
            assert archive.extractfile(member).read() == originals[member.name]
    assert {p.relative_to(RAW).as_posix(): p.read_bytes() for p in paths} == originals
    with (ROOT / "execution-v1-full.tar.gz").open("xb") as stream:
        stream.write(compressed)
    public_capsule = dict(schema="hepta.external-public-tool-observation-originals.v2", entries=public_entries,
        origin="content-bound-external-unanchored", native_authority=False, independent_science_n=0,
        statement_scope="original historical executions; not fresh observations for a later task")
    public_raw = (canonical(public_capsule)+"\n").encode()
    with (ROOT / "PUBLIC-ORIGINALS-v2.json").open("xb") as stream:
        stream.write(public_raw)
    index = dict(schema="hepta.complete-stage-cas-loop-original-index.v2", raw_file_count=len(originals),
        raw_total_bytes=sum(len(raw) for raw in originals.values()),
        files=[dict(path=name, bytes=len(raw), sha256=sha(raw)) for name, raw in originals.items()],
        archive=dict(path="execution-v1-full.tar.gz", bytes=len(compressed), sha256=sha(compressed)),
        public_capsule=dict(path="PUBLIC-ORIGINALS-v2.json", bytes=len(public_raw), sha256=sha(public_raw)),
        public_entries=public_index, exact_archive_roundtrip=True, every_original_unchanged=True,
        actual_owner_pids=parent_pids, actual_public_child_pids=child_pids,
        additional_tool_calls=0, additional_child_processes=0, additional_model_recomputations=0,
        additional_neural_forwards=0, independent_science_n=0, native_authority=False, adoption_status="NO_ADOPTION",
        export_process_cpu_seconds=time.process_time()-cpu, export_wall_seconds=time.perf_counter()-start)
    with (ROOT / "COMPLETE-ORIGINAL-INDEX.json").open("x") as stream:
        stream.write(canonical(index)+"\n")
    print(canonical({key: value for key, value in index.items() if key not in ("files", "public_entries")}))


if __name__ == "__main__":
    main()
