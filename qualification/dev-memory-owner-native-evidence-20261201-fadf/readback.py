"""Read one fixed native archive; never import or execute archived code."""
import hashlib, io, json, os, re, stat, sys, tempfile, zipfile
import xml.etree.ElementTree as ET
from pathlib import Path, PurePosixPath

ARTIFACT = 15494426978
SOURCE = "f69cb2edb2cee6145dd4f6c99dd5ec8a4ba2d5fa"
TREE = "c84a19f555bb3a66704b10cd0de09ed657e629a9"
PRODUCT = "f641cc8c7e154c2298b2229da0c6a55d79d2e752"
BASE = "a468dec1a7b91e39c82b82f989c292853ce87294"
PREFIX = "qualification/dev-memory-owner-native-20261201-fadf/"
PACKAGE = "codex-hepta-agentd"
REQUIRED = [
    "dev_owner_cli_private_state_is_create_only_locked_and_secret_free",
    "dev_owner_cli_refuses_authority_drift_and_unresolved_publication",
    "dev_owner_cli_refuses_same_uid_public_key_file_and_linked_root",
]
ROLLBACK = (PACKAGE + "::kernel_evidence_product",
            "signed_recovery_frontier_rejects_valid_older_database_image")

def require(condition, message):
    if not condition:
        raise ValueError(message)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()

def identity(raw):
    return dict(bytes=len(raw), sha256=sha(raw), git_blob=blob(raw))

def parse(raw):
    def unique(pairs):
        value = {}
        for key, item in pairs:
            require(key not in value, "duplicate JSON key")
            value[key] = item
        return value
    def reject(value):
        raise ValueError("nonfinite JSON token")
    return json.loads(raw, object_pairs_hook=unique, parse_constant=reject)

def save(path, raw):
    with path.open("xb") as stream:
        stream.write(raw)

def json_bytes(value):
    return (json.dumps(value, indent=2, allow_nan=False) + "\n").encode()

request = parse(sys.stdin.read())
require(request["artifact"] == ARTIFACT, "wrong fixed artifact input")
directory = Path(tempfile.mkdtemp(prefix="hepta-owner-native-15494426978-fadf-r2-")).resolve()
os.chmod(directory, 0o700)
save(directory / "READER.py", request["reader_source"].encode())
save(directory / "SOURCE_GIT_INPUT.json", json_bytes(request["git_input"]))
save(directory / "ORIGINAL_JOBS.json", request["jobs_raw"].encode())
print(json.dumps(dict(status="started", output=str(directory))), flush=True)
try:
    # Read the already downloaded fixed archive. No HTTP request or native execution.
    with Path(request["archive_path"]).open("rb") as stream:
        raw = stream.read(1074474)
    require(len(raw) == 1074473 and sha(raw) ==
            "5b8d9837bd0d26a29486fda08beaed729b043871eb1aa5fcf82c70038dce57b7",
            "original archive byte identity differs")
    save(directory / "ORIGINAL.zip", raw)
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        infos = archive.infolist()
        require(len({x.filename for x in infos}) == len(infos), "duplicate ZIP member")
        require(sum(x.file_size for x in infos) <= 32 * 1024 * 1024,
                "expanded archive exceeds bound")
        for info in infos:
            path = PurePosixPath(info.filename)
            require(not path.is_absolute() and "\\" not in info.filename and
                    path.as_posix() == info.filename.rstrip("/") and
                    not any(p in {"", ".", ".."} for p in path.parts) and
                    stat.S_IFMT(info.external_attr >> 16) in {0, stat.S_IFREG, stat.S_IFDIR},
                    "unsafe archive member")
            require(info.is_dir() or stat.S_IFMT(info.external_attr >> 16) != stat.S_IFDIR,
                    "archive entry type differs")
        files = {x.filename: archive.read(x) for x in infos if not x.is_dir()}
    roots = [p for p in ["", "dev-memory-owner-native/"] if p + "MANIFEST.json" in files]
    require(len(roots) == 1, "ambiguous native manifest root")
    root = roots[0]
    members = {p[len(root):]: v for p, v in files.items() if p.startswith(root)}
    outside = {p: v for p, v in files.items() if not p.startswith(root)}
    require(not outside or set(outside) == {"owner-tmp-controls.log"},
            "unexpected file outside native manifest")
    manifest = parse(members["MANIFEST.json"])
    require(set(manifest) == set(members) - {"MANIFEST.json"},
            "original manifest does not cover every native file")
    for name, item in manifest.items():
        require(len(members[name]) == item["bytes"] and sha(members[name]) == item["sha256"],
                "original manifest byte mismatch: " + name)
    source = parse(members["SOURCE.json"])
    require(source["commit"] == SOURCE and source["tree"] == TREE and
            source["product_source"] == PRODUCT and source["format_base"] == BASE,
            "original source epoch differs")
    require(source["packages"] == {PACKAGE: "codex-rs/hepta-agentd"} and
            source["retries"] == 0 and source["test_threads"] == 2 and
            source["original_command_timeout_seconds"] == 2700,
            "original package scope or budget differs")
    supplied = request["git_input"]
    require(supplied["commit"] == SOURCE and supplied["tree"] == TREE and
            supplied["truncated"] is False and supplied["full_tree_entries"] == 12732,
            "pinned complete Git tree metadata differs")
    git = {row["path"]: row for row in supplied["selected"]}
    require(len(git) == len(supplied["selected"]) == len(source["files"]) == 155 and
            set(git) == set(source["files"]), "selected source set differs")
    require({p for p in members if p.startswith("SOURCE_BEFORE/")} ==
            {"SOURCE_BEFORE/" + p for p in git}, "raw source snapshot coverage differs")
    compared = []
    for path, expected in source["files"].items():
        data = members["SOURCE_BEFORE/" + path]
        require(len(data) == git[path]["size"] and sha(data) == expected and
                blob(data) == git[path]["sha"] and git[path]["mode"] == "100644",
                "raw source differs from original SHA or actual Git blob: " + path)
        compared.append(dict(path=path, **identity(data)))
    pins = parse(members["SOURCE_BEFORE/" + PREFIX + "SOURCE_PINS.json"])
    require(pins == source["source_pins"] and pins["product_source"] == PRODUCT and
            pins["format_base"] == BASE and len(pins["files"]) == 22,
            "original source pin header or scope differs")
    for path, expected in pins["files"].items():
        require(identity(members["SOURCE_BEFORE/" + path]) == expected,
                "frozen source pin differs: " + path)
    jobs = parse(request["jobs_raw"])
    require(jobs["total_count"] == len(jobs["jobs"]) == 2, "original jobs metadata incomplete")
    by_id = {j["id"]: j for j in jobs["jobs"]}
    require(all(j["head_sha"] == SOURCE and j["run_id"] == 46657091599
                for j in by_id.values()), "jobs source/run differs")
    require(by_id[142676365396]["conclusion"] == "success" and
            by_id[142676364922]["conclusion"] == "cancelled" and
            by_id[142676364922]["runner_id"] == 0 and not by_id[142676364922]["steps"],
            "original Linux success or unexecuted ARM state differs")
    inventory = parse(members["NEXTEST_INVENTORY.json"])
    expected_cases = {}
    for binary_id, suite in inventory["rust-suites"].items():
        require(suite["package-name"] == PACKAGE and suite["binary-id"] == binary_id and
                suite["status"] == "listed", "suite was filtered or belongs to another package")
        for name, case in suite["testcases"].items():
            require(case["kind"] == "test" and type(case["ignored"]) is bool,
                    "unexpected test case kind")
            match = (dict(status="mismatch", reason="ignored") if case["ignored"]
                     else dict(status="matches"))
            require(case["filter-match"] == match, "nonoriginal test filter")
            key = (binary_id, name)
            require(key not in expected_cases, "duplicate test identity")
            expected_cases[key] = case["ignored"]
    require(len(expected_cases) == inventory["test-count"] == 283 and
            sum(expected_cases.values()) == 6, "complete inventory denominator differs")
    active = {key for key, ignored in expected_cases.items() if not ignored}
    require(len(active) == 277, "active test denominator differs")
    require(b"<!DOCTYPE" not in members["ORIGINAL.junit.xml"] and
            b"<!ENTITY" not in members["ORIGINAL.junit.xml"], "unexpected XML declarations")
    cases = {}
    for case in ET.fromstring(members["ORIGINAL.junit.xml"]).iter("testcase"):
        key = (case.attrib.get("classname"), case.attrib.get("name"))
        require(key in expected_cases and key not in cases, "unexpected or duplicate JUnit identity")
        require(case.find("failure") is None and case.find("error") is None and
                not any("rerun" in child.tag.lower() or "flaky" in child.tag.lower()
                        for child in case), "JUnit failure or retry")
        skipped = case.find("skipped") is not None
        require(skipped == expected_cases[key], "JUnit skip identity differs")
        cases[key] = dict(status="skipped" if skipped else "passed", seconds=case.attrib.get("time"))
    require({k for k, row in cases.items() if row["status"] == "passed"} == active,
            "not every original active case ran and passed once")
    required = [(PACKAGE + "::dev_memory_current_owner", name) for name in REQUIRED]
    require(all(k in active and cases[k]["status"] == "passed" for k in required + [ROLLBACK]),
            "required CLI or original rollback case missing")
    log = re.sub(r"\x1b\[[0-9;]*m", "", members["logs/complete-original-agentd.log"].decode())
    summaries = re.findall(r"(?m)^\s*Summary\s+\[[^\]]+\]\s+(\d+)\s+tests?\s+run:\s*(.+)$", log)
    require(len(summaries) == 1 and int(summaries[0][0]) == 277,
            "original native summary denominator differs")
    counts = {key: int(value) for value, key in re.findall(
        r"(\d+)\s+(passed|failed|skipped)\b", summaries[0][1])}
    counts.setdefault("failed", 0)
    counts.setdefault("skipped", 0)
    require(counts == dict(passed=277, failed=0, skipped=6) and
            not re.search(r"flaky|retried|cancelled|timed out", summaries[0][1], re.I),
            "original native summary outcome differs")
    archived = parse(members["ORIGINAL_TEST_RESULT.json"])
    actual_rows = [dict(binary_id=k[0], name=k[1], **row) for k, row in sorted(cases.items())]
    ignored = [list(k) for k, value in sorted(expected_cases.items()) if value]
    require(archived["cases"] == actual_rows and archived["ignored_inventory"] == ignored and
            archived["counts"] == counts and archived["inventory_count"] == 283 and
            archived["required"] == [list(k) for k in required] and
            archived["no_test_filters"] is True and archived["retries"] == 0,
            "archived report differs from independent inventory and JUnit")
    execution = parse(members["EXECUTION.json"])
    names = ["preflight-format", "fixture-binaries", "cargo-metadata",
             "complete-test-inventory", "complete-original-agentd", "scoped-fix",
             "final-format", "diff-check"]
    require(execution["status"] == "completed" and execution["original_exception"] is None and
            not execution["preservation_errors"] and
            [c["name"] for c in execution["commands"]] == names,
            "original execution incomplete or ordered gates differ")
    commands = {c["name"]: c for c in execution["commands"]}
    for name, result in commands.items():
        intent = parse(members["logs/" + name + ".intent.json"])
        require(result["exit_code"] == 0 and parse(members["logs/" + name + ".json"]) == result and
                intent["argv"] == result["argv"] and intent["name"] == name and
                intent["environment_overrides"] == result["environment_overrides"],
                "original command intent or completion differs")
        require("logs/" + name + ".log" in members, "missing original complete command log")
    require(commands["complete-original-agentd"]["argv"] == [
        "just", "test", "--locked", "-p", PACKAGE, "--test-threads", "2", "--retries", "0"],
        "original complete package command differs")
    require(commands["scoped-fix"]["argv"] == ["just", "fix", "-p", PACKAGE] and
            commands["final-format"]["argv"] == ["just", "fmt", "--base", BASE] and
            commands["preflight-format"]["argv"] == ["just", "fmt", "--check", "--base", BASE] and
            commands["diff-check"]["argv"] == ["git", "diff", "--check"], "original tool gates differ")
    phase_names = ["INITIAL_FIXTURE_BINARIES", "FIXTURE_BINARIES",
                   "AFTER_NATIVE_TESTS", "AFTER_SCOPED_FIX", "AFTER_FINAL_FORMAT"]
    phases = {name: parse(members[name + ".json"]) for name in phase_names}
    binary_names = {"codex", "codex-hepta-agentd", "hepta-agentd-browser", "hepta-dev-memory-owner"}
    for phase in phases.values():
        require(set(phase) == binary_names and all(
            type(row["bytes"]) is int and row["bytes"] > 0 and
            re.fullmatch("[0-9a-f]{64}", row["sha256"]) for row in phase.values()),
            "incomplete fixture binary identity snapshot")
    frozen = phases["FIXTURE_BINARIES"]
    require(all(phases[name] == frozen for name in phase_names[2:]),
            "a production fixture binary changed after the complete-inventory freeze")
    metadata = parse(members["CARGO_METADATA.json"])
    target = PurePosixPath(metadata["target_directory"])
    require(inventory["rust-build-meta"]["target-directory"] == str(target),
            "inventory and Cargo target directories differ")
    ids = [p["id"] for p in metadata["packages"] if p["name"] == PACKAGE]
    require(len(ids) == 1, "Agentd package ID is ambiguous")
    bindings = parse(members["NEXTEST_OWNER_BINDINGS.json"])
    require(bindings["package_id"] == ids[0] and
            bindings["binary_metadata_sha256"] == sha(members["NEXTEST_INVENTORY.json"]),
            "nextest owner binding metadata differs")
    bound = {}
    for name in sorted(binary_names - {"codex"}):
        rows = [r for r in inventory["rust-build-meta"]["non-test-binaries"].get(ids[0], [])
                if r["name"] == name and r["kind"] == "bin-exe"]
        require(len(rows) == 1 and ".." not in PurePosixPath(rows[0]["path"]).parts and
                str(target / rows[0]["path"]) == frozen[name]["path"],
                "actual nextest non-test production binary binding differs")
        bound[name] = rows[0]
    require(bindings["entries"] == bound and
            all(row["path"] == str(target / "debug" / name) for name, row in frozen.items()),
            "recorded production binary paths differ")
    require(members["FINAL_DIFF.patch"] == members["INDEX_DIFF.patch"] == b"" and
            parse(members["CHANGED_PATHS.json"]) == [], "post-tool source changed")
    tooling = parse(members["TOOLING_SOURCE.json"])
    require(tooling["changed_paths"] == [] and tooling["files"] == {} and
            tooling["source_unchanged"] is True and tooling["tests_after_fix_or_format"] is False,
            "source tooling seal differs")
    temp = parse(members["TEMP_ROOT.json"])
    created = temp["created"]
    require(type(created) is dict and created["mode"] == "0o700" and
            type(created["uid"]) is int and created["uid"] >= 0 and
            type(created["device"]) is int and type(created["inode"]) is int and
            created["inode"] > 0 and created["path_bytes"] == len(created["path"].encode()) and
            str(PurePosixPath(created["path"]).parent) == temp["parent"]["path"] and
            temp["parent"]["canonical"] is True and temp["cleaned"] is True and
            temp["root_exists"] is False and temp["cleanup_error"] is None,
            "owned temporary root identity or cleanup incomplete")
    controls = members["TEMP_CONTROLS.log"]
    require(b"Ran 8 tests" in controls and controls.rstrip().endswith(b"OK") and
            (not outside or outside["owner-tmp-controls.log"] == controls),
            "owned temporary controls differ or did not complete")
    require(sha(members["short_tmp.py"]) ==
            "4433971929bad54a6961bc064fc8914d21e2e3a12ee8d0242bc8b333c5307845" and
            sha(members["test_short_tmp.py"]) ==
            "fc1a9c7b8d36bb708cde15378d64c6944bb76a6aefae7028c8110415b45908a3",
            "original qualified temporary helper bytes differ")
    qualification = parse(members["QUALIFICATION.json"])
    require(qualification["status"] == "passed" and qualification["counts"] == counts and
            qualification["complete_packages"] == [PACKAGE] and
            qualification["required_native_cases"] == [list(k) for k in required] and
            qualification["authority"] == "DENY_ALL", "qualification result differs")
    for flag in ["tests_after_fix_or_fmt", "memory_rpc", "memory_mutation", "cross_uid_process_test",
                 "semantic_encoder_adapter", "teacher_correctness", "training", "cold_rehydrate",
                 "adoption", "reward"]:
        require(qualification[flag] is False, "original authority or execution scope widened")
    for name in ["EXECUTION.json", "QUALIFICATION.json", "ORIGINAL_TEST_RESULT.json"]:
        save(directory / name, members[name])
    report = dict(
        status="verified", run=46657091599, job=142676365396, artifact=ARTIFACT,
        original_zip=identity(raw), archive_members=len(infos), archive_files=len(files),
        manifest_files=len(manifest), manifest_root=root,
        outside_manifest={p: identity(v) for p, v in outside.items()},
        original_source=SOURCE, original_tree=TREE, product_source=PRODUCT,
        compared_sources=compared, source_pins=len(pins["files"]),
        complete_git_tree_entries=supplied["full_tree_entries"], tree_truncated=False,
        normalized_git_tree_metadata_sha256=supplied["tree_metadata_sha256"],
        inventory_count=283, counts=counts, ignored_inventory=ignored,
        junit_ignored_present=sum(r["status"] == "skipped" for r in cases.values()),
        required_cases=[dict(binary_id=k[0], name=k[1], **cases[k]) for k in required],
        original_rollback_case=dict(binary_id=ROLLBACK[0], name=ROLLBACK[1], **cases[ROLLBACK]),
        commands=execution["commands"], fixture_binary_phases=phases,
        actual_nextest_bindings=bindings, source_unchanged=True, temporary_cleanup=temp,
        original_scope=qualification, original_jobs=jobs,
        arm_scope="Cancelled before a runner or test step. Cause is UNKNOWN; no retry performed.",
        reader=identity(request["reader_source"].encode()),
        original_native_execution_historical=True,
        readback_native_or_model_or_archive_code_execution=False,
        source_scope="155 retained raw source files match exact Git blobs in the nontruncated 12732-entry tree; selected scope, not all repository source.",
        binary_scope="Complete identities retained; executable payload bytes are not in the original ZIP.",
        cost_scope=execution["scope"],
        rollback_scope="GNU PASS does not erase the earlier independent musl failure.")
    encoded = json_bytes(report)
    save(directory / "READBACK.json", encoded)
    print(json.dumps(dict(status="verified", output=str(directory), zip=identity(raw),
        readback=identity(encoded), sources=len(compared), manifest=len(manifest),
        counts=counts, rollback=cases[ROLLBACK], files=len(files))), flush=True)
except BaseException as error:
    save(directory / "FAILURE.json", json_bytes(dict(
        status="failed", type=type(error).__name__, message=str(error))))
    print(json.dumps(dict(status="failed", type=type(error).__name__,
                         output=str(directory))), flush=True)
    raise
