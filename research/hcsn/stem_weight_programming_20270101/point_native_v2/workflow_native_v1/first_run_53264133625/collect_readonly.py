"""Read original Workflow artifact bytes; never import models or execute kernels."""
import base64
import gzip
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import struct
import tarfile
import zipfile

ROOT = Path("/tmp/rsi_workflow_first_run_26aed_v1/run_53264133625")
HEAD = "f4b0be763390e7db7b066b75e85a13afbf5b29df"
TREE = "6e39afef568c79c3a9080fcf83169181331de333"
RUN = 53264133625
JOB = 164949611771
ZIP_NAME = "native-workflow-53264133625-1.zip"
SHA = lambda data: hashlib.sha256(data).hexdigest()
META = lambda data: {"bytes": len(data), "sha256": SHA(data)}
LOAD = lambda path: json.loads(path.read_bytes())
errors = []

def check(ok, label):
    if not ok:
        errors.append(label)

originals = LOAD(ROOT / "ORIGINAL_INPUTS.json")
for name, expected in originals.items():
    check(META((ROOT / name).read_bytes()) == expected, "original bytes: " + name)
run = LOAD(ROOT / "github_records/GITHUB_RUN.json")
jobs = LOAD(ROOT / "github_records/GITHUB_ATTEMPT1_JOBS.json")
artifacts = LOAD(ROOT / "github_records/GITHUB_ARTIFACTS.json")
check(run["id"] == RUN and run["run_attempt"] == 1 and run["head_sha"] == HEAD, "run identity")
check(run["status"] == "completed", "run terminal")
check(len(jobs["jobs"]) == 1 and jobs["jobs"][0]["id"] == JOB, "single job identity")
check(len(artifacts["artifacts"]) == 1, "single artifact")
raw_zip = (ROOT / ZIP_NAME).read_bytes()
artifact = artifacts["artifacts"][0]
check(artifact["size_in_bytes"] == len(raw_zip), "artifact length")
if artifact.get("digest"):
    check(artifact["digest"] == "sha256:" + SHA(raw_zip), "GitHub artifact digest")
members = {}
with zipfile.ZipFile(io.BytesIO(raw_zip)) as archive:
    check(len(archive.infolist()) == len(set(x.filename for x in archive.infolist())), "unique zip paths")
    for item in archive.infolist():
        name = PurePosixPath(item.filename)
        if name.is_absolute() or ".." in name.parts or item.file_size > 10_000_000:
            raise ValueError("unsafe or unexpectedly large artifact member")
        if not item.is_dir():
            members[item.filename] = archive.read(item)
check(sum(map(len, members.values())) < 20_000_000, "expanded artifact bound")
for name, data in members.items():
    target = ROOT / "extracted" / name
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("xb") as stream:
        stream.write(data)
E = ROOT / "extracted/native-workflow-hosted-attempt1"
lock_raw = (ROOT / "trusted/WORKFLOW_SOURCE_LOCK.json").read_bytes()
old_raw = (ROOT / "trusted/SOURCE_LOCK.json").read_bytes()
admission_raw = (ROOT / "trusted/ROOT_ADMISSION.json").read_bytes()
check(SHA(lock_raw) == "872e387783723794c8f1c552c62425985b68d123432a60558b1128fa2a480775", "frozen new lock")
check(SHA(old_raw) == "aa47fc2d14e3ab1cb65c7a52a10714bdcca96c23c617c85f8742d7a5c2104a00", "frozen old lock")
check(SHA(admission_raw) == "1018174b19b2067314ef2da28cab594584bc31669c33a7004b5d0546cf8f945d", "external root admission")
lock, old, admission = json.loads(lock_raw), json.loads(old_raw), json.loads(admission_raw)
manifest = LOAD(E / "ARTIFACTS.json")
for name, expected in manifest["files"].items():
    check(META((E / name).read_bytes()) == expected, "artifact manifest: " + name)
groups = {}
for group in ("REPOSITORY", "NEW_SOURCE", "LEGACY_INPUTS", "POINT", "LEGACY_RUNTIME", "RUNTIME", "AUTHORITY"):
    before, after = (E / (group + "_BEFORE.json")).read_bytes(), (E / (group + "_AFTER.json")).read_bytes()
    groups[group] = {"byte_equal": before == after, "before": META(before), "after": META(after)}
    check(before == after, "before/after: " + group)
expectations = {
    "NEW_SOURCE": lock["repository_files"], "LEGACY_INPUTS": old["files"],
    "POINT": admission["files"], "RUNTIME": lock["runtime_files"],
    "LEGACY_RUNTIME": {k.removeprefix("runtime/"): v for k, v in old["files"].items() if k.startswith("runtime/")},
}
for group, expected in expectations.items():
    observed = LOAD(E / (group + "_BEFORE.json"))
    check(not observed["errors"] and observed["files"] == expected, "admitted identities: " + group)
    if "actual_files" in observed:
        check(observed["actual_files"] == sorted(expected), "exact file set: " + group)
repo = LOAD(E / "REPOSITORY_BEFORE.json")
check(repo["head"] == HEAD and repo["tree"] == TREE and not repo["dirty"], "actual source checkout")
check(repo["manifest"] == META(lock_raw), "checkout manifest")
check(repo["manifest_blob"] == hashlib.sha1(b"blob " + str(len(lock_raw)).encode() + b"\0" + lock_raw).hexdigest(), "committed manifest blob")
authority = LOAD(E / "AUTHORITY_BEFORE.json")
check(authority == {"legacy_source_lock": META(old_raw), "root_admission": META(admission_raw), "workflow_manifest": META(lock_raw)}, "authority independence")
materialization = LOAD(ROOT / "extracted/native-workflow-inputs/MATERIALIZATION.json")
check(materialization["source_head"] == HEAD and materialization["source_tree"] == TREE, "materialization source")
check(materialization["source_files"] == 23 and materialization["point_files"] == 22, "original input file counts")
check(materialization["builds"] == materialization["native_calls"] == 0, "materialization executes no model")
result = LOAD(E / "qualification/RESULT.json")
outer = LOAD(E / "RUN_RESULT.json")
process = LOAD(E / "PROCESS.json")
check(outer["status"] == "passed" and not outer["errors"], "runner passed")
check(outer["qualification"] == result and outer["qualification_result"] == META((E / "qualification/RESULT.json").read_bytes()), "result binding")
check(outer["source_head"] == HEAD and outer["workflow_manifest_sha256"] == SHA(lock_raw), "runner source binding")
check(outer["legacy_source_lock_sha256"] == SHA(old_raw) and outer["root_admission_sha256"] == SHA(admission_raw), "runner authority binding")
check(outer["automatic_retries"] == outer["device_calls"] == outer["new_compilations"] == 0 and not outer["gpu_used"], "no retries/devices/compilation")
check(outer["numpy"] == "2.3.5", "NumPy version")
check(process["status"] == "completed" and process["exit_code"] == 0 and not process["timed_out"], "single cold process exit")
check(result["success"] and result["tests"] == 9 and not result["errors"] and not result["failures"] and not result["skipped"], "nine cases passed")
check(result["counts"] == result["expected_counts"] == lock["expected_counts"] and result["counts_match"], "counts match frozen contract")
check(result["workflow_integration"] and result["workflow_owner_python"] and not result["whole_foundation_hia_native"] and not result["cross_process_recovery"], "scope flags")
trace = [json.loads(line) for line in (E / "qualification/TRACE.jsonl").read_text().splitlines()]
ends = [r for r in trace if r["kind"] == "case_end"]
begins = [r for r in trace if r["kind"] == "case_begin"]
check(len(ends) == len(begins) == 9, "nine trace case boundaries")
check([r["test"].split(".")[-1] for r in ends] == result["case_names"], "case catalog")
summed = {key: sum(row["delta"][key] for row in ends) for key in lock["expected_counts"]}
check(summed == result["counts"], "per-case sums")
expected_pairs = [(6,4),(8,6),(3,2),(0,0),(4,2),(4,4),(2,0),(2,2),(8,4)]
for row, pair in zip(ends, expected_pairs):
    check((row["delta"]["program_transport_calls"], row["delta"]["point_transport_calls"]) == pair, "case transport count: " + row["test"])
for row in trace:
    c = row["counts"]
    check(c["program_transport_calls"] == c["actual_program_ffi_returns"] + c["injected_program_returns"], "program decomposition")
    check(c["point_transport_calls"] == c["actual_point_ffi_returns"] + c["injected_point_returns"], "point decomposition")
    snapshot = row.get("snapshot")
    if snapshot:
        check(snapshot["used"] + snapshot["remaining"] == snapshot["total_budget"], "shared budget arithmetic")
        tickets = [x["proposal"] for x in snapshot["completed"]]
        if snapshot["pending"] is not None:
            tickets.append(snapshot["pending"])
        for ticket in tickets:
            p = ticket["proposal"]
            check(struct.pack("<2d", *p["point"]).hex() == p["point_f64_le"], "point byte representation")
faults = [r for r in trace if r["kind"] in ("second_axis_fault", "next_start_fault")]
check(len(faults) == 2, "two explicit fault probes")
check(faults[0]["calls"] == ["actual_native", "injected_return"], "second-axis real/injected distinction")
check(faults[1]["calls"] == [[0,0]] and faults[1]["durable_receipt"] is False, "future-start failure scope")
buffer = io.BytesIO()
with tarfile.open(fileobj=buffer, mode="w", format=tarfile.USTAR_FORMAT) as archive:
    for name in sorted(p.name for p in (ROOT / "github_records").iterdir()):
        data = (ROOT / "github_records" / name).read_bytes()
        entry = tarfile.TarInfo(name); entry.size=len(data); entry.mode=0o644
        entry.uid=entry.gid=entry.mtime=0; entry.uname=entry.gname=""
        archive.addfile(entry, io.BytesIO(data))
packed = io.BytesIO()
with gzip.GzipFile(fileobj=packed, mode="wb", filename="", mtime=0) as stream:
    stream.write(buffer.getvalue())
records_tar = packed.getvalue()
(ROOT / "GITHUB_RECORDS.tar.gz").write_bytes(records_tar)
review = {"schema":"hepta.native-workflow.original-readback.v1", "run_id":RUN, "job_id":JOB,
          "run_attempt":1, "source_head":HEAD, "source_tree":TREE, "status":"passed" if not errors else "review_failed",
          "errors":errors, "tests":result["tests"], "counts":result["counts"], "per_case":[{"test":r["test"],"delta":r["delta"]} for r in ends],
          "trace_records":len(trace), "manifest_files":len(manifest["files"]), "zip":META(raw_zip),
          "github_records":META(records_tar), "groups":groups, "process":process,
          "runner_elapsed_ns":outer["elapsed_ns"], "test_seconds":result["seconds"],
          "materialization":materialization, "result":META((E/"qualification/RESULT.json").read_bytes()),
          "scope":"9 finite frozen Workflow cases; existing images reused; 2 injected returns excluded from real FFI; Python owner; no device, recompile, cross-process recovery or general RSI claim"}
review_raw = json.dumps(review, indent=2, sort_keys=True)+"\n"
(ROOT/"READBACK_REVIEW.json").write_text(review_raw)
zip_manifest_raw = json.dumps({"zip":META(raw_zip),"members":{n:META(b) for n,b in sorted(members.items())}},indent=2,sort_keys=True)+"\n"
(ROOT/"ZIP_CONTENTS.json").write_text(zip_manifest_raw)
print(json.dumps({"zip_base64":base64.b64encode(raw_zip).decode(),"github_records_base64":base64.b64encode(records_tar).decode(),
                  "review_raw":review_raw,"zip_manifest_raw":zip_manifest_raw,
                  "members":{n:b.decode("utf-8") for n,b in members.items() if n.endswith((".json",".jsonl",".stdout",".stderr")) and "dependencies" not in n},
                  "zip":META(raw_zip),"github_records":META(records_tar)}, separators=(",",":")))
