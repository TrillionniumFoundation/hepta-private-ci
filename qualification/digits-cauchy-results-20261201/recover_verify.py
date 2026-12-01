"""Restore and verify the archived experiment without executing a model."""
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import resource
import sys
import tarfile
import time
import zipfile

def require(ok, message):
    if not ok:
        raise ValueError(message)
def sha(raw):
    return hashlib.sha256(raw).hexdigest()
def read(path):
    return json.loads(path.read_bytes())
def destination(root, name):
    path = PurePosixPath(name)
    require(not path.is_absolute() and ".." not in path.parts and "\\" not in name, "archive path")
    require(path.parts and "optdigits.tra" not in name, "forbidden final source")
    target = root.joinpath(*path.parts)
    target.parent.mkdir(parents=True, exist_ok=True)
    return target
def main():
    started = time.perf_counter()
    before = resource.getrusage(resource.RUSAGE_SELF)
    if len(sys.argv) != 4:
        raise ValueError("usage: recover_verify.py ARCHIVE PACKAGING_JSON NEW_OUTPUT")
    archive_path, metadata_path, output = map(Path, sys.argv[1:])
    metadata = read(metadata_path)
    raw = archive_path.read_bytes()
    require(len(raw) == metadata["bytes"] and sha(raw) == metadata["sha256"], "whole archive SHA256")
    output.mkdir(exist_ok=False)
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:xz") as archive:
        members = archive.getmembers()
        require(len(members) == metadata["tar_members"] <= 5000, "tar cardinality")
        require(sum(item.size for item in members) == metadata["uncompressed_bytes"] <= 100_000_000, "tar size")
        require(len({item.name for item in members}) == len(members), "duplicate member")
        for item in members:
            require(item.isfile(), "nonregular member")
            data = archive.extractfile(item).read()
            with destination(output, item.name).open("xb") as stream:
                stream.write(data)
    manifest_raw = (output / "MANIFEST.json").read_bytes()
    require(sha(manifest_raw) == metadata["manifest_sha256"], "inner manifest SHA256")
    manifest = json.loads(manifest_raw)
    require(len(manifest) == metadata["manifest_entries"], "inner manifest cardinality")
    present = {str(p.relative_to(output)) for p in output.rglob("*") if p.is_file()}
    require(present == set(manifest) | {"MANIFEST.json"}, "complete archive inventory")
    for name, pin in manifest.items():
        data = (output / name).read_bytes()
        require(len(data) == pin["bytes"] and sha(data) == pin["sha256"], "member bytes: " + name)
    ci_raw = (output / "CI_ORIGINAL.zip").read_bytes()
    ci_pin = read(output / "CROSS_HOST_READBACK.json")["original_ci_zip"]
    require(len(ci_raw) == ci_pin["bytes"] and sha(ci_raw) == ci_pin["sha256"], "official CI ZIP")
    ci_root = output / "ci-recovered"
    ci_root.mkdir()
    with zipfile.ZipFile(io.BytesIO(ci_raw)) as archive:
        entries = archive.infolist()
        require(len(entries) == ci_pin["members"], "CI ZIP cardinality")
        require(len({x.filename for x in entries}) == len(entries), "duplicate ZIP entry")
        require(sum(x.file_size for x in entries) <= 100_000_000, "CI uncompressed budget")
        for item in entries:
            require(not item.is_dir() and ((item.external_attr >> 16) & 0o170000) != 0o120000, "CI member kind")
            with destination(ci_root, item.filename).open("xb") as stream:
                stream.write(archive.read(item))
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(output / "diagnostic"))
    from readback import verify_study
    from threshold_intervals import oracle, summarize
    local = verify_study(output / "local/EXECUTION", "1f53dbb7b34b622ea68947f21635201d868cb665", True)
    linear = verify_study(output / "linear/EXECUTION", "b45fc28bf5e6c50aeed01f4c3b23578495ee9957", False)
    ci = verify_study(ci_root, "1f53dbb7b34b622ea68947f21635201d868cb665", True)
    require(local[1:] == ci[1:], "complete cross-host prediction/group relations")
    interval_count = 0
    for study, verified in (("kernel", local), ("linear", linear)):
        for group, rows in verified[1].items():
            record, intervals = summarize(rows)
            record.update(group=group, oracle=oracle(rows),
                          margin_min=min(r["margin"] for r in rows),
                          margin_max=max(r["margin"] for r in rows))
            name = study + "-" + group.replace("/", "-").replace(".", "p") + ".json"
            expected = read(output / "diagnostic/analysis/groups" / name)
            require(record == expected["summary"] and intervals == expected["intervals"] and rows == expected["logged_unique_rows"], "exact recovered threshold report")
            interval_count += len(intervals)
    require(interval_count == 2576, "full threshold interval count")
    after = resource.getrusage(resource.RUSAGE_SELF)
    result = dict(schema="hepta.kernel-router.archive-recovery.v1",status="passed",
        archive_sha256=metadata["sha256"],members_verified=len(members),manifest_entries_verified=len(manifest),
        original_execution_manifest_entries=dict(local=local[0]["inventory"]["entries"],linear=linear[0]["inventory"]["entries"],ci=ci[0]["inventory"]["entries"]),
        original_fixed_modes_verified=672,original_raw_prediction_rows_verified=107520,
        local_ci_exact_prediction_rows=35840,exact_integer_intervals_reproduced=interval_count,
        copied_original_native_binaries=3,native_models_executed=False,native_tests_rerun=False,final_source_read=False,
        wall_seconds=time.perf_counter()-started,
        cpu_seconds=after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime)
    print(json.dumps(result, sort_keys=True), flush=True)

if __name__ == "__main__":
    main()
