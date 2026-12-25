"""Join two already collected metadata archives; never execute archived code."""
import gzip
import hashlib
import io
import json
import os
import pathlib
import stat
import sys
import tarfile

def require(ok, text):
    if not ok:
        raise ValueError(text)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def pin(path, raw):
    return {"path": str(path), "bytes": len(raw), "sha256": sha(raw)}

def signature(st):
    return (st.st_dev, st.st_ino, st.st_mode, st.st_nlink, st.st_size, st.st_mtime_ns, st.st_ctime_ns)

def read(record):
    path = pathlib.Path(record["path"])
    require(path.is_absolute() and all(not x.is_symlink() for x in (path, *path.parents)), "regular original path")
    with path.open("rb") as f:
        before = os.fstat(f.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= 4 * 1048576,
                "bounded independent regular file")
        raw = f.read(4 * 1048576 + 1)
        after = os.fstat(f.fileno())
    require(signature(before) == signature(after) and pin(path, raw) == record, "exact immutable input")
    return raw, signature(before)

def encode(value, compact=False):
    options = {"sort_keys": True, "allow_nan": False}
    options.update({"separators": (",", ":")} if compact else {"indent": 2})
    return (json.dumps(value, **options) + "\n").encode()

def put(path, raw):
    with pathlib.Path(path).open("xb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())

def main():
    require(__debug__ and len(sys.argv) == 3 and sys.argv[1] == "--plan", "exact merge argv")
    plan_path = pathlib.Path(sys.argv[2])
    with plan_path.open("rb") as f:
        plan_raw = f.read(65537)
    require(len(plan_raw) <= 65536, "bounded merge plan")
    plan = json.loads(plan_raw)
    out = pathlib.Path(plan["output"])
    out.mkdir()
    raw_inputs, stamps, payloads, stage_records, all_cases = {}, {}, {}, [], []
    def add(name, raw):
        require(name not in payloads and not name.startswith("/")
                and ".." not in pathlib.PurePosixPath(name).parts, "unique safe member")
        payloads[name] = raw
        require(len(payloads) <= 512 and sum(map(len, payloads.values())) <= 16 * 1048576, "bounded metadata payload")
    for stage in plan["stages"]:
        raw, identity = read(stage["archive"])
        raw_inputs[stage["archive"]["path"]] = (stage["archive"], raw)
        stamps[stage["archive"]["path"]] = identity
        contents = {}
        with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as archive:
            entries = archive.getmembers()
            require(len(entries) <= 256 and sum(x.size for x in entries) <= 4 * 1048576, "bounded prior stage archive")
            for entry in entries:
                rel = pathlib.PurePosixPath(entry.name)
                require(entry.isfile() and not rel.is_absolute() and ".." not in rel.parts
                        and entry.name not in contents and entry.size <= 1048576, "regular unique retained member")
                contents[entry.name] = archive.extractfile(entry).read()
        manifest_raw = contents["MANIFEST.json"]
        require(len(manifest_raw) == stage["manifest"]["bytes"]
                and sha(manifest_raw) == stage["manifest"]["sha256"], "original stage manifest")
        manifest = json.loads(manifest_raw)
        require(manifest["host"] == stage["host"] and manifest["new_scientific_executions"] == 0
                and manifest["original_mutations"] == 0, "original collection scope")
        require(set(contents) == {"MANIFEST.json"} | {r["member"] for r in manifest["files"]},
                "all and only original stage members")
        for row in manifest["files"]:
            raw_file = contents[row["member"]]
            require(len(raw_file) == row["original"]["bytes"]
                    and sha(raw_file) == row["original"]["sha256"], "every stage byte matches original pin")
        for name, raw_file in contents.items():
            add(stage["host"] + "/" + name, raw_file)
        all_cases.extend(manifest["observed_original_cases"])
        stage_records.append({"host": stage["host"], "archive": stage["archive"],
            "original_manifest": stage["manifest"], "members": len(contents),
            "observed_cases": manifest["observed_original_cases"],
            "observed_outcomes": manifest["observed_original_outcomes"]})
    require(len(all_cases) == len(set(all_cases)) == 8, "one original eight-case scope")
    for record in plan["controls"]:
        raw, identity = read(record)
        raw_inputs[record["path"]] = (record, raw)
        stamps[record["path"]] = identity
        add("delivery/" + pathlib.Path(record["path"]).name, raw)
    controls = json.loads(payloads["delivery/COLLECTION_CONTROLS_V1.json"])
    for row in controls["original_files"]:
        raw = row["raw_utf8"].encode("utf-8")
        require(pin(row["original_pin"]["path"], raw) == row["original_pin"], "embedded original control bytes")
        origin = pathlib.PurePosixPath(row["original_pin"]["path"])
        add("collection-originals/" + row["host"] + "/" + origin.parent.name + "/" + origin.name, raw)
    own_raw = pathlib.Path(__file__).read_bytes()
    add("delivery/MERGE_METADATA_V1.py", own_raw)
    add("delivery/MERGE_PLAN_V1.json", plan_raw)
    manifest = {"schema": "hepta.research.b2-v3r2-complete-metadata-delivery.v1",
        "stages": stage_records, "original_case_count": 8,
        "original_top_level_metadata_returns": 5, "original_expected_exceptions": 7,
        "source88_bundle": {"member": "rog/source-identity/SOURCE_BUNDLE_V3.tar.gz",
            "bytes": 194517, "sha256": "a7a1a928e318bc962592b31e5eb5d2553336a6801d7dc34e51a29f796c936532"},
        "scope": "All two-stage metadata files, declared original metadata, four original jobs, collector controls and reviews. The source88 bundle is reused as original bytes. No old ELF, official data payload or full capacity-science archive is included.",
        "new_candidate_imports": 0, "new_metadata_cases": 0, "new_Reader": 0, "new_native": 0,
        "new_formal_data_reads": 0, "git_refs_changed": False,
        "files": [{"member": name, "bytes": len(raw), "sha256": sha(raw)} for name, raw in sorted(payloads.items())]}
    manifest_raw = encode(manifest, compact=True)
    add("DELIVERY_MANIFEST_V1.json", manifest_raw)
    buffer = io.BytesIO()
    with gzip.GzipFile(fileobj=buffer, mode="wb", mtime=0) as gz:
        with tarfile.open(fileobj=gz, mode="w", format=tarfile.PAX_FORMAT) as archive:
            for name, raw in sorted(payloads.items()):
                entry = tarfile.TarInfo(name)
                entry.size, entry.mode, entry.mtime = len(raw), 0o600, 0
                archive.addfile(entry, io.BytesIO(raw))
    packed = buffer.getvalue()
    require(len(packed) <= 4 * 1048576, "four-MiB complete archive limit")
    path = out / "METADATA_COMPLETE_RAW_V1.tar.gz"
    put(path, packed)
    put(out / "DELIVERY_MANIFEST_V1.json", manifest_raw)
    with tarfile.open(path, "r:gz") as archive:
        entries = archive.getmembers()
        require(len(entries) == len(payloads) and len({x.name for x in entries}) == len(entries), "full unique delivery")
        for entry in entries:
            require(entry.isfile() and archive.extractfile(entry).read() == payloads[entry.name], "reopened byte equality")
    for original, (record, old_raw) in raw_inputs.items():
        current, current_stamp = read(record)
        require(current == old_raw and current_stamp == stamps[original], "original input remains unchanged")
    require(pathlib.Path(__file__).read_bytes() == own_raw and plan_path.read_bytes() == plan_raw, "collector source stable")
    parts = []
    for i, offset in enumerate(range(0, len(packed), 480000)):
        raw = packed[offset:offset + 480000]
        part_path = out / ("METADATA_COMPLETE_RAW_V1.part" + str(i).zfill(3))
        put(part_path, raw)
        require(part_path.read_bytes() == raw, "literal part readback")
        parts.append({**pin(part_path, raw), "offset": offset,
            "git_blob_oid": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()})
    require(b"".join(pathlib.Path(x["path"]).read_bytes() for x in parts) == packed, "all parts reconstruct original delivery")
    result = {"schema": "hepta.research.b2-v3r2-complete-metadata-collection-result.v1",
        "status": "PASS_READ_ONLY", "archive": pin(path, packed),
        "manifest": pin(out / "DELIVERY_MANIFEST_V1.json", manifest_raw),
        "members": len(payloads), "uncompressed_bytes": sum(map(len, payloads.values())),
        "parts": parts, "original_cases": 8, "metadata_returns": 5, "expected_exceptions": 7,
        "new_candidate_imports": 0, "new_cases": 0, "new_Reader": 0, "new_native": 0,
        "new_formal_data_reads": 0, "all_members_reopened_equal": True,
        "all_input_bytes_and_stats_unchanged": True, "git_refs_changed": False}
    put(out / "COLLECTION_RESULT_V1.json", encode(result))
    print(json.dumps(result, sort_keys=True))

if __name__ == "__main__":
    main()
