"""Collect retained metadata only. Never import or execute candidate source."""
import gzip
import hashlib
import io
import json
import os
import pathlib
import stat
import sys
import tarfile

FILE_LIMIT = 1048576
TOTAL_LIMIT = 16 * 1048576
ARCHIVE_LIMIT = 4 * 1048576

def require(ok, message):
    if not ok:
        raise ValueError(message)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def stamp(s):
    return [s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size,
            s.st_mtime_ns, s.st_ctime_ns]

def read(path, expected=None):
    p = pathlib.Path(path)
    require(p.is_absolute() and ".." not in p.parts, "absolute source path")
    require(all(not q.is_symlink() for q in (p, *p.parents)), "no source symlink")
    with p.open("rb") as f:
        a = os.fstat(f.fileno())
        require(stat.S_ISREG(a.st_mode) and a.st_nlink == 1
                and 0 <= a.st_size <= FILE_LIMIT, "bounded independent regular source")
        raw = f.read(FILE_LIMIT + 1)
        b = os.fstat(f.fileno())
    require(stamp(a) == stamp(b) and len(raw) == a.st_size, "stable original read")
    pin = {"path": str(p), "bytes": len(raw), "sha256": sha(raw)}
    if expected is not None:
        require(pin == expected, "exact frozen original pin: " + str(p))
    return raw, pin, stamp(a)

def tree(root):
    root = pathlib.Path(root)
    require(root.is_dir() and not root.is_symlink(), "original directory")
    names = []
    for base, dirs, files in os.walk(root, followlinks=False):
        for name in dirs:
            s = (pathlib.Path(base) / name).lstat()
            require(stat.S_ISDIR(s.st_mode) and not stat.S_ISLNK(s.st_mode), "no linked source directory")
        for name in files:
            p = pathlib.Path(base) / name
            s = p.lstat()
            require(stat.S_ISREG(s.st_mode) and s.st_nlink == 1, "no special or linked source file")
            rel = p.relative_to(root).as_posix()
            require(len(pathlib.PurePosixPath(rel).parts) <= 8, "bounded source depth")
            names.append(rel)
        require(len(names) <= 256, "bounded original file count")
    return sorted(names)

def encoded(value):
    return (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()

def put(path, raw):
    with pathlib.Path(path).open("xb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())

def main():
    require(__debug__ and len(sys.argv) == 3 and sys.argv[1] == "--plan", "exact collector argv")
    plan_raw, plan_pin, _ = read(sys.argv[2])
    plan = json.loads(plan_raw)
    out = pathlib.Path(plan["output"])
    out.mkdir()
    put(out / "BEGIN.json", encoded({"plan": plan_pin, "candidate_imports": 0,
                                    "scientific_executions": 0, "original_mutations": 0}))
    members, records, path_bytes, observed_trees = {}, [], {}, []
    def add(name, path, expected=None):
        require(name not in members and not name.startswith("/")
                and ".." not in pathlib.PurePosixPath(name).parts, "unique safe archive member")
        raw, pin, identity = read(path, expected)
        require(sum(len(v) for v in members.values()) + len(raw) <= TOTAL_LIMIT, "total metadata bound")
        members[name] = raw
        records.append({"member": name, "original": pin, "stat_before": identity})
        path_bytes[str(path)] = raw
        return raw
    actual_names = tree(plan["stage_root"])
    require(actual_names == plan["stage_files"], "complete fixed stage directory frontier")
    observed_trees.append((plan["stage_root"], actual_names))
    for rel in actual_names:
        add("stage/" + rel, str(pathlib.Path(plan["stage_root"]) / rel))
    for row in plan["old_control_files"]:
        add("old-unexecuted-v3/" + pathlib.Path(row["path"]).name, row["path"], row)
    for job in plan["jobs"]:
        names = tree(job["runtime_dir"])
        require(names == job["files"], "complete original runtime directory")
        observed_trees.append((job["runtime_dir"], names))
        for rel in names:
            add("runtime/" + job["job_id"] + "/" + rel,
                str(pathlib.Path(job["runtime_dir"]) / rel))
        raw = add("runtime/" + job["job_id"] + "/AUTHORITATIVE_TOOL_STATUS.json",
                  job["status_file"]["path"], job["status_file"])
        response = json.loads(raw)
        require(response["isError"] is False, "original status tool succeeded")
        value = response.get("structuredContent")
        if value is None:
            value = json.loads("".join(x["text"] for x in response["content"] if x["type"] == "text"))
        require(value["job_id"] == job["job_id"] and value["state"] == "succeeded"
                and value["exit_code"] == 0 and value["output_complete"] is True
                and value["output_durable"] is True and value["terminal_publication_confirmed"] is True
                and value["cancelled"] is False and value["timed_out"] is False
                and value["automatic_retry"] is False, "actual original authoritative success")
    inputs = json.loads(members["stage/METADATA_INPUTS_V3.json"])
    for i, row in enumerate(inputs["original_metadata_guards"]):
        add("declared-metadata/" + str(i).zfill(3) + "/" + pathlib.Path(row["path"]).name, row["path"], row)
    add("source-identity/SOURCE_MANIFEST_B2_V3.json", inputs["source_manifest"]["path"],
        inputs["source_manifest"])
    require(inputs["source_archive"]["bytes"] == 194517 and inputs["source_archive"]["sha256"]
            == "a7a1a928e318bc962592b31e5eb5d2553336a6801d7dc34e51a29f796c936532",
            "same already frozen eighty-eight-source bundle identity")
    if plan["include_source_bundle"]:
        add("source-identity/SOURCE_BUNDLE_V3.tar.gz", inputs["source_archive"]["path"],
            inputs["source_archive"])
    for row in plan["peer_files"]:
        add("peer/" + pathlib.Path(row["path"]).name, row["path"], row)
    add("collection/COLLECT_STAGE_V1.py", __file__)
    add("collection/COLLECTION_PLAN_V1.json", sys.argv[2], plan_pin)
    for row in plan["collection_inputs"]:
        add("collection/" + pathlib.Path(row["path"]).name, row["path"], row)
    result = json.loads(members["stage/qualification-once-v3r2/RESULT.json"])
    terminal = json.loads(members["stage/qualification-once-v3r2/TERMINAL.json"])
    observed = json.loads(members["stage/qualification-once-v3r2/OBSERVED.json"])
    require(all(x["status"] == "PASS" for x in (result, terminal, observed)),
            "all three original metadata gates are PASS")
    require(result["case_count"] == len(inputs["case_ids"])
            and [x["case"] for x in result["completed_cases"]] == inputs["case_ids"],
            "all and only original fixed cases")
    require(result["source_before"] == result["source_after"], "original source guard equality")
    require(all(result[k] == 0 for k in ("new_Reader_calls", "new_native_calls",
                "official_feature_label_payload_reads"))
            and result["old_qualifications_reexecuted"] is False
            and result["artificial_profile_relabelled"] is False, "unchanged original zero-execution scope")
    outcomes = {"RETURN": 0, "EXCEPTION": 0}
    def retained(pin):
        require(pin["path"] in path_bytes, "all referenced result metadata retained")
        raw = path_bytes[pin["path"]]
        require(len(raw) == pin["bytes"] and sha(raw) == pin["sha256"], "retained exact original result pin")
        return json.loads(raw)
    for case in result["completed_cases"]:
        require(retained(case["result"])["status"] == "PASS", "original case result")
    for event in result["actual_top_level_calls"]:
        value = retained(event["outcome"])
        require(value["kind"] in outcomes, "actual outcome kind")
        outcomes[value["kind"]] += 1
    require(outcomes == plan["expected_outcomes"], "same declared metadata call roster")
    require(retained(terminal["result"]) == result and retained(observed["result"]) == result
            and retained(observed["terminal"]) == terminal, "three gates reference the same original bytes")
    require(observed["actual_end_ns"] < observed["original_deadline_ns"]
            and observed["original_deadline_ns"] - observed["original_started_ns"] == 60000000000,
            "same original sixty-second observation interval")
    require("qualification-once-v3r2/AFTER_OBSERVED_DEADLINE_FAIL.json" not in actual_names,
            "no original post-observation deadline failure")
    manifest = {"schema": "hepta.research.b2-v3r2-metadata-stage-archive.v1",
        "host": plan["host"], "plan": plan_pin, "files": records,
        "source_bundle": inputs["source_archive"], "source_bundle_payload_included": plan["include_source_bundle"],
        "observed_original_cases": inputs["case_ids"], "observed_original_outcomes": outcomes,
        "excluded_payloads": ["Python executable", "old/current A2 executable", "sparse padding",
                              "official dataset archive and T/G/V/E feature/label files"],
        "declared_metadata_only": True, "new_scientific_executions": 0, "original_mutations": 0,
        "scope": "All fixed stage files, declared metadata originals, original runtime controls and selected reviews; not the entire source filesystem."}
    manifest_raw = encoded(manifest)
    require(len(manifest_raw) <= 1048576, "bounded manifest")
    members["MANIFEST.json"] = manifest_raw
    buffer = io.BytesIO()
    with gzip.GzipFile(fileobj=buffer, mode="wb", mtime=0) as gz:
        with tarfile.open(fileobj=gz, mode="w", format=tarfile.PAX_FORMAT) as archive:
            for name, raw in sorted(members.items()):
                info = tarfile.TarInfo(name)
                info.size, info.mode, info.mtime = len(raw), 0o600, 0
                archive.addfile(info, io.BytesIO(raw))
    packed = buffer.getvalue()
    require(len(packed) <= ARCHIVE_LIMIT, "four-MiB compressed archive bound")
    put(out / "STAGE_METADATA_RAW_V1.tar.gz", packed)
    put(out / "MANIFEST.json", manifest_raw)
    with tarfile.open(out / "STAGE_METADATA_RAW_V1.tar.gz", mode="r:gz") as archive:
        found = archive.getmembers()
        require(len(found) == len(members) and len({x.name for x in found}) == len(found), "complete unique archive members")
        for item in found:
            require(item.isfile() and item.name in members
                    and archive.extractfile(item).read() == members[item.name], "every member byte-identical")
    for row in records:
        raw, _, identity = read(row["original"]["path"], row["original"])
        require(identity == row["stat_before"] and raw == members[row["member"]], "post-collection original unchanged")
    for root, names in observed_trees:
        require(tree(root) == names, "source directory frontier unchanged")
    summary = {"schema": "hepta.research.b2-v3r2-metadata-stage-collection.v1", "status": "PASS_READ_ONLY",
        "host": plan["host"], "members": len(members), "uncompressed_bytes": sum(map(len, members.values())),
        "archive": {"path": str(out / "STAGE_METADATA_RAW_V1.tar.gz"), "bytes": len(packed), "sha256": sha(packed)},
        "manifest": {"path": str(out / "MANIFEST.json"), "bytes": len(manifest_raw), "sha256": sha(manifest_raw)},
        "original_case_count": result["case_count"], "original_outcomes": outcomes,
        "all_member_bytes_reopened_equal": True, "all_original_pins_and_stats_unchanged": True,
        "candidate_imports": 0, "new_cases": 0, "new_Reader": 0, "new_native": 0,
        "official_payload_reads": 0, "git_refs_changed": False}
    put(out / "COLLECTION_RESULT_V1.json", encoded(summary))
    print(json.dumps(summary, sort_keys=True))

if __name__ == "__main__":
    main()
