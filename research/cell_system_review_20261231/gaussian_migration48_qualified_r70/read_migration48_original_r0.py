"""Read only the fixed migration48 R1 original artifact; never load candidate code."""
import collections
import difflib
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import resource
import signal
import stat
import struct
import sys
import time
import traceback
import xml.etree.ElementTree as ET
import zipfile

RUN = 53312152658
JOB = 165101523880
ARTIFACT = 18472237350
HEAD = "6b310df5e36154146468d0ee2351ad34fa7842e6"
FIXED = "dcf5832b31b24b0d8463a5d5b29901f5515d0f44"
KEY = "a77714-gaussian-migration-featureless48-github-r1"
PREFIX = f"gaussian-migration-featureless48-{RUN}-1/evidence/"
BOOTSTRAP = f"gaussian-migration-featureless48-bootstrap-{RUN}-1/"
WORKFLOW = "gaussian-migration-featureless48-gate-r1.yml"
RAW_BYTES = 28738558
RAW_SHA = "9e528381f312e18de950ce6843a3f07349dd031d4405c19d53bcb10594f6d53c"
ORDER = ("rustc_version", "cargo_version", "just_version", "nextest_version",
         "fmt_initial", "metadata", "scoped_fix", "fmt_final", "fmt_check",
         "scoped_clippy", "build_library", "list_selected", "selected_tests")
PHASES = ("fmt_initial", "scoped_fix", "fmt_final")
GUARDS = ("PRE", "METADATA", "FORMATTED", "CLIPPY", "LIBRARY_BUILD",
          "LISTING", "BEFORE_TEST_CUSTODY", "FINAL", "CUSTODY")
ROW_KEYS = ("path", "mode", "bytes", "sha256", "git_blob")
MIB = 1024 ** 2
START = time.monotonic()
CHECKS = 0
JSON_KEYS = 0
OUT = None


def need(value, message):
    global CHECKS
    CHECKS += 1
    if not value:
        raise RuntimeError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def object_id(kind, raw):
    return hashlib.sha1(kind + b" " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


def blob(raw):
    return object_id(b"blob", raw)


def pairs(items):
    global JSON_KEYS
    result = {}
    for key, value in items:
        JSON_KEYS += 1
        if key in result:
            raise ValueError("duplicate JSON key: " + key)
        result[key] = value
    return result


def parse(raw):
    return json.loads(raw, object_pairs_hook=pairs)


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()


def save(name, value):
    raw = value if isinstance(value, bytes) else encoded(value)
    need(len(raw) <= 64 * MIB, "bounded reader output")
    path = OUT / name
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def signature(path):
    s = path.lstat()
    need(stat.S_ISREG(s.st_mode), "regular saved input: " + path.name)
    return [s.st_dev, s.st_ino, s.st_mode, s.st_size, s.st_mtime_ns]


def bounded_read(path, maximum):
    before = signature(path)
    need(before[3] <= maximum, "saved input size cap: " + path.name)
    raw = path.read_bytes()
    need(signature(path) == before and len(raw) == before[3], "saved input unchanged while read")
    return raw


def pin(path, maximum=64 * MIB):
    raw = bounded_read(path, maximum)
    return {"bytes": len(raw), "sha256": sha(raw), "git_blob": blob(raw)}, signature(path)


def row_identity(row):
    return {key: row[key] for key in ROW_KEYS}


def rows(items):
    need(type(items) is list and 0 < len(items) <= 250000, "bounded complete source rows")
    result = {}
    for row in items:
        path = row["path"]
        parsed = PurePosixPath(path)
        need(type(path) is str and path == parsed.as_posix() and not parsed.is_absolute()
             and not any(p in (".", "..", ".git") for p in parsed.parts)
             and "\0" not in path and path not in result, "unique confined source path")
        need(row["mode"] in ("100644", "100755", "120000")
             and type(row["bytes"]) is int and 0 <= row["bytes"] <= 64 * MIB
             and re.fullmatch("[0-9a-f]{64}", row["sha256"])
             and re.fullmatch("[0-9a-f]{40}", row["git_blob"]), "complete source row identity")
        result[path] = row
    need(list(result) == sorted(result), "original complete inventory canonical order")
    return result


def body(row):
    need(type(row["content"]) is str, "explicit complete UTF-8 source body")
    raw = row["content"].encode()
    need(len(raw) == row["bytes"] and sha(raw) == row["sha256"]
         and blob(raw) == row["git_blob"], "full source bytes/SHA/Git blob")
    return raw


def git_trees(source):
    # This independently binds the complete path/mode/blob inventory to the
    # fixed Git trees; it does not claim to reread omitted baseline file bodies.
    root = {}
    for path, row in source.items():
        node = root
        parts = path.split("/")
        for part in parts[:-1]:
            node = node.setdefault(part, {})
            need(type(node) is dict, "no file-directory source collision")
        need(parts[-1] not in node, "unique tree basename")
        node[parts[-1]] = (row["mode"], row["git_blob"])
    identities = {}

    def visit(node, prefix):
        entries = []
        for name, value in node.items():
            if type(value) is dict:
                oid = visit(value, prefix + name + "/")
                mode, order = "40000", name.encode() + b"/"
            else:
                mode, oid = value
                order = name.encode()
            entries.append((order, mode.encode() + b" " + name.encode() + b"\0" + bytes.fromhex(oid)))
        raw = b"".join(entry for _, entry in sorted(entries))
        oid = object_id(b"tree", raw)
        identities[prefix.rstrip("/")] = oid
        return oid

    visit(root, "")
    return identities


def exact_patch(before, after, paths):
    return "".join("".join(difflib.unified_diff(
        before.get(path, b"").decode().splitlines(True), after[path].decode().splitlines(True),
        fromfile="a/" + path, tofile="b/" + path))
        for path in sorted(paths) if before.get(path, b"") != after[path]).encode()


def alarm(number, frame):
    raise TimeoutError("saved reader ninety-second wall limit")


def main():
    global OUT
    need(len(sys.argv) == 3, "binding and create-only result directory required")
    binding_path = Path(sys.argv[1]).resolve(strict=True)
    OUT = Path(sys.argv[2])
    need(not OUT.exists(), "reader results are create-only")
    OUT.mkdir(mode=0o700)
    old_mask = signal.pthread_sigmask(signal.SIG_UNBLOCK, {signal.SIGALRM, signal.SIGXCPU})
    old_xcpu = signal.getsignal(signal.SIGXCPU)
    signal.signal(signal.SIGXCPU, signal.SIG_DFL)
    signal.signal(signal.SIGALRM, alarm)
    actual_mask = signal.pthread_sigmask(signal.SIG_BLOCK, set())
    need(not ({signal.SIGALRM, signal.SIGXCPU} & actual_mask), "actual deadline signals unblocked")
    resource.setrlimit(resource.RLIMIT_CPU, (60, 65))
    resource.setrlimit(resource.RLIMIT_AS, (1536 * MIB, 1536 * MIB))
    resource.setrlimit(resource.RLIMIT_FSIZE, (512 * MIB, 512 * MIB))
    signal.alarm(90)
    binding_raw = bounded_read(binding_path, MIB)
    binding = parse(binding_raw)
    need(binding["schema"] == "hepta.migration48.original-reader-binding.r0"
         and binding["run_id"] == RUN and binding["job_id"] == JOB
         and binding["artifact_id"] == ARTIFACT and binding["head_sha"] == HEAD,
         "exact original reader binding")
    self_raw = bounded_read(Path(__file__).resolve(strict=True), MIB)
    need(binding["reader"] == {"bytes": len(self_raw), "sha256": sha(self_raw), "git_blob": blob(self_raw)},
         "frozen reader source identity")
    save("INTENT.private.json", {"schema": "hepta.migration48.saved-read-intent.r0",
         "binding_sha256": sha(binding_raw), "reader": binding["reader"],
         "run_id": RUN, "job_id": JOB, "artifact_id": ARTIFACT,
         "original_signal_mask": sorted(int(x) for x in old_mask),
         "actual_signal_mask": sorted(int(x) for x in actual_mask),
         "previous_SIGXCPU_disposition": str(old_xcpu), "actual_SIGXCPU_disposition": "SIG_DFL",
         "CPU_soft_hard": list(resource.getrlimit(resource.RLIMIT_CPU)),
         "AS_soft_hard": list(resource.getrlimit(resource.RLIMIT_AS)),
         "FSIZE_soft_hard": list(resource.getrlimit(resource.RLIMIT_FSIZE)),
         "wall_seconds": 90, "candidate_imports_builds_tests_native_calls": 0})
    input_snapshots = {}
    files = {}
    for item in binding["inputs"]:
        need(item["name"] not in files, "unique saved input name")
        path = Path(item["path"]).resolve(strict=True)
        actual, stamp = pin(path, 64 * MIB)
        need(actual == {key: item[key] for key in ("bytes", "sha256", "git_blob")}, "frozen saved input bytes")
        files[item["name"]] = path
        input_snapshots[item["name"]] = {"identity": actual, "signature": stamp}
    need(len(files) == 18, "raw/API/log/workflow plus fourteen fixed control files")
    raw = bounded_read(files["raw"], 64 * MIB)
    need(len(raw) == RAW_BYTES and sha(raw) == RAW_SHA, "exact API original artifact")
    api = parse(bounded_read(files["api"], 2 * MIB))
    run = parse(api["run"]["structuredContent"]["content"])
    need(run["id"] == RUN and run["run_attempt"] == 1 and run["head_sha"] == HEAD
         and run["status"] == "completed" and run["conclusion"] == "success"
         and run["event"] == "push" and run["path"] == ".github/workflows/" + WORKFLOW,
         "original first successful workflow authority")
    jobs = api["jobs"]["structuredContent"]["jobs"]
    need(len(jobs) == 1 and jobs[0]["id"] == JOB and jobs[0]["run_id"] == RUN
         and jobs[0]["status"] == "completed" and jobs[0]["conclusion"] == "success",
         "original job authority")
    steps = jobs[0]["steps"]
    need(len(steps) == 17 and all(s["status"] == "completed" and s["conclusion"] == "success" for s in steps)
         and any("upload" in s["name"].lower() for s in steps), "all original steps and custody succeeded")
    artifacts = api["artifacts"]["structuredContent"]["artifacts"]
    need(len(artifacts) == 1 and artifacts[0]["id"] == ARTIFACT
         and artifacts[0]["size_in_bytes"] == len(raw)
         and artifacts[0]["digest"] == "sha256:" + sha(raw)
         and artifacts[0]["expired"] is False
         and artifacts[0]["workflow_run"]["id"] == RUN
         and artifacts[0]["workflow_run"]["head_sha"] == HEAD, "complete original artifact authority")
    need(api["job_detail_unavailable"]["isError"] is True, "preserve denied direct job-detail query")
    archive = zipfile.ZipFile(io.BytesIO(raw))
    names = archive.namelist()
    infos = archive.infolist()
    need(len(names) == len(set(names)) == 125
         and sum(i.file_size for i in infos) == 108358219, "exact complete original archive namespace")
    member_index = []
    for info in infos:
        path = PurePosixPath(info.filename)
        mode = info.external_attr >> 16
        need(not path.is_absolute() and path.as_posix() == info.filename
             and not any(p in (".", "..") for p in path.parts) and not info.is_dir()
             and not stat.S_ISLNK(mode) and info.file_size <= 64 * MIB
             and (info.filename.startswith(PREFIX) or info.filename.startswith(BOOTSTRAP)),
             "bounded original archive member")
        h, count = hashlib.sha256(), 0
        with archive.open(info) as stream:
            while block := stream.read(MIB):
                count += len(block)
                need(count <= 64 * MIB, "actual archive expansion cap")
                h.update(block)
        need(count == info.file_size, "full member read and CRC")
        member_index.append({"path": info.filename, "bytes": count, "sha256": h.hexdigest(), "crc32": info.CRC})
    need(not any(PurePosixPath(n).name in {"FAILURE.json", "CUSTODY_FAILURE.json", "PREPARE_FAILURE.json"}
                 for n in names), "no original gate or custody failure")

    def read(name):
        return archive.read(PREFIX + name)

    def data(name):
        return parse(read(name))

    for original, fixed in (("PROTOCOL.json", "PROTOCOL.json"),
                            ("INPUT_SOURCE_CAPSULE.json", "SOURCE_CAPSULE.json"),
                            ("DELIVERY_MANIFEST.json", "DELIVERY_MANIFEST.json"),
                            ("EXECUTED_WORKFLOW.yml", WORKFLOW)):
        need(read(original) == bounded_read(files["control/" + fixed], 8 * MIB), "exact executed frozen control " + fixed)
    need(read("EXECUTED_WORKFLOW.yml") == bounded_read(files["workflow"], MIB), "actual workflow equals fixed commit file")
    delivery = data("DELIVERY_MANIFEST.json")
    need(len(delivery["files"]) == 13 and len({r["name"] for r in delivery["files"]}) == 13,
         "thirteen unique complete fixed control payloads")
    for row in delivery["files"]:
        b = bounded_read(files["control/" + row["name"]], 8 * MIB)
        need(len(b) == row["bytes"] and sha(b) == row["sha256"] and blob(b) == row["git_blob"],
             "fixed control complete bytes/SHA/Git")
    plan = data("PROTOCOL.json")
    need(plan["fixed_source_commit"] == FIXED and plan["qualification_key"] == KEY
         and plan["required_selected_count"] == 52 and plan["initial_overlay_count"] == 48,
         "frozen source and finite required scope")
    intent = data("gate/INTENT.json")
    need(intent["attempt"] == "1" and intent["commit"] == HEAD and intent["run_id"] == str(RUN)
         and intent["source"] == FIXED and intent["qualification_key"] == KEY
         and intent["protocol_sha256"] == sha(read("PROTOCOL.json"))
         and intent["runner_sha256"] == sha(bounded_read(files["control/qualify_ci.py"], MIB)),
         "original qualification intent")
    bootstrap = parse(archive.read(BOOTSTRAP + "JOB_STATUS.json"))
    need(bootstrap["status_before_upload"] == "success" and bootstrap["workflow_commit"] == HEAD
         and bootstrap["attempt"] == "1", "pre-upload original terminal")
    need(data("PREPARE_RESULT.json") == {"Cargo": 0, "HIA_compile_VM_native": 0, "status": "prepared", "tests": 0},
         "original source-only preparation")
    environment = data("QUALIFICATION_ENVIRONMENT.json")
    need(environment["CARGO_NET_OFFLINE"] == "true" and environment["CARGO_NET_RETRY"] == "0"
         and environment["CARGO_BUILD_JOBS"] == "2" and environment["CARGO_INCREMENTAL"] == "0"
         and environment["GITHUB_RUN_ATTEMPT"] == "1" and environment["GITHUB_RUN_ID"] == str(RUN)
         and environment["EXPECTED_CONTROL_SHA"] == environment["GITHUB_SHA"] == HEAD
         and environment["QUALIFICATION_KEY"] == KEY and environment["RUSTUP_TOOLCHAIN"] == "1.96.0",
         "original isolated offline execution environment")
    tools = data("TOOL_PATH_BINDINGS.json")
    need(tools["qualified_path"] == environment["PATH"]
         and environment["PATH"].startswith(environment["CARGO_HOME"] + "/bin:"), "isolated installed tool PATH")
    need([r["name"] for r in tools["tools"]] == ["just", "cargo-nextest", "cargo", "rustc"], "four original selected tools")
    need([r["name"] for r in data("ADDITIONAL_TOOL_BINDINGS.json")] == ["python3", "ld", "ar", "cc", "dotslash"],
         "five original auxiliary tools")
    outer_intent = data("OUTER_INTENT.json")
    unit = f"hepta-gaussian-migration-featureless48-{RUN}-1"
    args = outer_intent["argv"]
    need(outer_intent["unit"] == unit and outer_intent["retry"] == 0
         and outer_intent["wall_trigger_seconds"] == 7200 and outer_intent["outer_wait_seconds"] == 7240,
         "same original outer identity and deadlines")
    for flag in ("--unit=" + unit, "--property=MemoryMax=12884901888", "--property=MemorySwapMax=0",
                 "--property=CPUQuota=200%", "--property=TasksMax=4096", "--property=RuntimeMaxSec=7200",
                 "--property=TimeoutStopSec=15", "--property=KillMode=control-group", "--property=OOMPolicy=stop"):
        need(args.count(flag) == 1, "original finite cgroup property " + flag)
    env_at = args.index("/usr/bin/env")
    need(args[env_at + 1] == "-i" and args[env_at + 2:-2] == [k + "=" + v for k, v in sorted(environment.items())],
         "exact original env-i handoff")
    outer = data("OUTER_RESULT.json")
    properties = dict(line.split("=", 1) for line in read("UNIT.stdout").decode().splitlines() if "=" in line)
    need(outer["accepted"] is True and outer["returncode"] == 0 and outer["failure"] is None
         and outer["unit_query_returncode"] == 0 and outer["cgroup_closed"] is True
         and outer["cgroup_observed_empty"] is True and outer["unit_properties"] == properties,
         "actual original successful closed outer")
    need(properties["ActiveState"] == "inactive" and properties["SubState"] == "dead"
         and properties["Result"] == "success" and properties["ExecMainStatus"] == "0"
         and properties["ControlGroup"] == "", "original empty closed unit state")
    need(outer["elapsed_before_publication_seconds"] < plan["resources"]["outer_wait_seconds"], "original outer time bound")

    capsule = data("INPUT_SOURCE_CAPSULE.json")
    allowed = set(plan["allowed_overlay_paths"])
    mutable = set(plan["source_mutations"]["allowed"])
    immutable = set(plan["immutable_context_paths"])
    need(len(allowed) == 48 and len(mutable) == 37 and len(immutable) == 11
         and mutable.isdisjoint(immutable) and mutable | immutable == allowed,
         "exact thirty-seven mutable and eleven immutable paths")
    need(capsule["base_revision"] == FIXED and len(capsule["files"]) == 48
         and len(capsule["before_files"]) == 26 and capsule["increment_paths"] == sorted(mutable)
         and capsule["unchanged_context_paths"] == sorted(immutable), "complete input source and parent scopes")
    original_bodies = {r["path"]: body(r) for r in capsule["files"]}
    before_bodies = {r["path"]: body(r) for r in capsule["before_files"]}
    need(len(original_bodies) == 48 and len(before_bodies) == 26 and set(original_bodies) == allowed
         and immutable <= set(before_bodies), "unique full source/parent bodies")
    baseline_list = data("SOURCE_BASELINE.json")
    baseline = rows(baseline_list)
    expected_list = data("SOURCE_EXPECTED.json")
    expected = rows(expected_list)
    capacity = plan["fixed_tree_capacity"]
    need(len(baseline) == capacity["complete_file_count"] == 58632
         and len(expected) == capacity["overlay_file_count"] == 58654
         and set(expected) == set(baseline) | allowed and len(allowed - set(baseline)) == 22,
         "complete baseline and exact twenty-two additions")
    need(sum(r["bytes"] for r in baseline.values()) == capacity["total_blob_bytes"]
         and sum(r["bytes"] for r in expected.values()) == capacity["overlay_total_blob_bytes"],
         "complete original source byte counts")
    tree_ids = git_trees(baseline)
    need(tree_ids[""] == plan["fixed_production_root_tree"] == capacity["root_tree"]
         and tree_ids["codex-rs"] == plan["fixed_codex_tree"] == capsule["fixed_codex_tree"],
         "complete baseline path/mode/blob Git root and Rust tree")
    mode_counts = dict(collections.Counter(r["mode"] for r in baseline.values()))
    need(mode_counts == capacity["mode_counts"], "complete source modes including links")
    links = [r for r in baseline.values() if r["mode"] == "120000"]
    target = b"COPYING"
    need(links == [{"path": "codex-rs/vendor/bubblewrap/LICENSE", "mode": "120000",
                    "bytes": len(target), "sha256": sha(target), "git_blob": blob(target)}],
         "link itself retained as exact bytes; no follow or omission")
    for row in capsule["before_files"]:
        need(baseline[row["path"]] == row_identity(row), "complete original parent including mode")
    for path, row in baseline.items():
        if path not in allowed:
            need(expected[path] == row, "every unlisted baseline entry unchanged")
    for row in capsule["files"]:
        need(expected[row["path"]] == row_identity(row), "input body equals full inventory row")
        if row["path"] in immutable:
            need(original_bodies[row["path"]] == before_bodies[row["path"]], "immutable context exact baseline body")
    binding_original = data("SOURCE_BINDING.json")
    need(binding_original["source_file_count"] == len(expected)
         and binding_original["source_bytes"] == sum(r["bytes"] for r in expected.values())
         and binding_original["capsule_sha256"] == sha(read("INPUT_SOURCE_CAPSULE.json"))
         and binding_original["all_unlisted_tracked_paths_preserved"] is True, "original complete source binding")
    initial_digest = sha(json.dumps(expected_list, sort_keys=True).encode())
    bodies, phases = original_bodies.copy(), []
    for phase in PHASES:
        observed_list = data("gate/" + phase + ".complete-source.json")
        observed = rows(observed_list)
        need(set(observed) == set(expected), "complete phase source namespace preserved")
        capraw = read("gate/" + phase + ".source-capsule.json")
        state = parse(capraw)
        report = data("gate/" + phase + ".mutation.json")
        need(state["stage"] == phase and state["fixed_source_commit"] == FIXED
             and state["input_capsule_sha256"] == sha(read("INPUT_SOURCE_CAPSULE.json"))
             and state["original_twenty_six_before_files"] == capsule["before_files"]
             and state["immutable_context_paths"] == sorted(immutable), "complete phase capsule origin")
        after = {r["path"]: body(r) for r in state["files"]}
        need(len(state["files"]) == len(after) == 48 and set(after) == allowed, "forty-eight complete actual phase bodies")
        for path in expected:
            need(observed[path]["mode"] == expected[path]["mode"], "source mode stable across formatter")
            if path not in mutable:
                need(observed[path] == expected[path], "all context and out-of-scope source rows unchanged")
        for row in state["files"]:
            need(observed[row["path"]] == row_identity(row), "actual phase body equals complete inventory")
        for path in immutable:
            need(after[path] == original_bodies[path], "eleven actual immutable context bodies")
        changed = [p for p in sorted(expected) if expected[p] != observed[p]]
        deltas = [{"path": p, "before": expected[p], "after": observed[p]} for p in changed]
        need(set(changed) <= mutable and state["changed_paths_this_phase"] == report["changed_paths"] == deltas,
             "all and only permitted original mutations")
        patch = exact_patch(bodies, after, allowed)
        need(patch == read("gate/" + phase + ".source.patch"), "full phase patch independently reconstructed")
        need(report["allowed_mutation_paths"] == sorted(mutable)
             and report["immutable_context_paths"] == sorted(immutable)
             and report["final_overlay_paths"] == sorted(allowed)
             and report["source_file_count"] == len(observed)
             and report["capsule_bytes"] == len(capraw) and report["capsule_sha256"] == sha(capraw)
             and report["patch_bytes"] == len(patch) and report["patch_sha256"] == sha(patch), "complete phase report pins")
        phases.append({"phase": phase, "changed_paths": changed, "capsule_bytes": len(capraw),
                       "capsule_sha256": sha(capraw), "capsule_git_blob": blob(capraw),
                       "patch_bytes": len(patch), "patch_sha256": sha(patch)})
        save("actual/" + phase + ".source.patch", patch)
        expected, expected_list, bodies = observed, observed_list, after
    need(phases[0]["changed_paths"] == phases[2]["changed_paths"] == []
         and phases[1]["changed_paths"] == ["codex-rs/hepta-neuron/src/cell_gaussian_lineage_tests.rs"],
         "actual single test clone-removal mutation")
    final_digest = sha(json.dumps(expected_list, sort_keys=True).encode())
    checkpoint_names = sorted(n[len(PREFIX + "gate/"):-len(".source.json")] for n in names
                              if n.startswith(PREFIX + "gate/") and n.endswith(".source.json"))
    need(checkpoint_names == sorted(GUARDS), "enumerate all nine original source checkpoints")
    for label in checkpoint_names:
        record = data("gate/" + label + ".source.json")
        need(record == {"files": len(expected), "all_source_bytes_checked": True,
                        "sha256": initial_digest if label in ("PRE", "METADATA") else final_digest},
             "actual source checkpoint matches complete retained rows")
    locked_paths = [p for p in baseline if p.endswith(("Cargo.toml", "Cargo.lock", "MODULE.bazel.lock", "toolchain.json"))]
    need(all(expected[p] == baseline[p] for p in locked_paths), "all original manifest/lock/toolchain identities unchanged")

    calls = data("gate/CALLS.json")
    need([r["label"] for r in calls] == list(ORDER) and set(ORDER) == set(plan["commands"]), "thirteen exact sequential commands")
    command_summaries = []
    for record in calls:
        label = record["label"]
        need(record == data("gate/" + label + ".receipt.private.json"), "complete original command receipt")
        original_intent = data("gate/" + label + ".intent.private.json")
        need(all(record[k] == v for k, v in original_intent.items()), "intent preserved in original receipt")
        command = plan["commands"][label]
        need(record["argv"] == [x.replace("@EVIDENCE@", environment["GAUSSIAN_MIGRATION_EVIDENCE"] + "/gate") for x in command["argv"]]
             and record["timeout_seconds"] == command["timeout_seconds"]
             and record["cwd"] == environment["GAUSSIAN_MIGRATION_BASE"] + "/codex-rs", "exact original argv/cwd/timeout")
        need(record["returncode"] == 0 and record["failure"] is None and record["cleanup"] is None
             and record["reaped"] is True and record["complete_original_group_closed"] is True
             and record["automatic_retries"] == 0 and record["held_original_leader"] is True
             and record["start_new_session"] is True and record["descendant_escape_isolation_qualified"] is False,
             "actual command success and bounded original-group scope")
        child = record["child"]
        need(child == data("gate/" + label + ".child.private.json")
             and child["pid"] == child["pgid"] == child["sid"], "original held child identity")
        observations = record["group_observations"]
        need(len(observations) == record["scans"] and 3 <= len(observations) <= 4096
             and sum(r["stat_bytes"] for r in observations) == record["stat_bytes"], "complete bounded group observations")
        for observation in observations:
            leaders = [r for r in observation["members"] if r["pid"] == child["pid"]]
            need(len(leaders) == 1 and leaders[0]["start_ticks"] == child["start_ticks"]
                 and all(r["pgid"] == r["sid"] == child["pid"] for r in observation["members"]),
                 "every saved observation bound to original held group")
        for observation in observations[-2:]:
            members = observation["members"]
            need(len(members) == 1 and members[0]["pid"] == child["pid"]
                 and members[0]["start_ticks"] == child["start_ticks"] and members[0]["state"] == "Z",
                 "two original held-zombie/empty-group observations before reap")
        for suffix in ("stdout", "stderr"):
            stream = read("gate/" + label + "." + suffix)
            need(len(stream) <= plan["resources"]["original_stream_max_bytes"]
                 and record[suffix] == {"bytes": len(stream), "sha256": sha(stream)}, "complete original stream hash")
        command_summaries.append({"label": label, "returncode": 0, "elapsed_seconds": record["elapsed_seconds"],
                                  "stdout": record["stdout"], "stderr": record["stderr"],
                                  "held_original_leader": True, "reaped": True, "original_group_closed": True})
    for label, version in (("rustc_version", "rustc 1.96.0"), ("cargo_version", "cargo 1.96.0"),
                           ("just_version", "just 1.58.0"), ("nextest_version", "cargo-nextest 0.9.143")):
        need(version in read("gate/" + label + ".stdout").decode(), "actual tool version")
    metadata = data("gate/metadata.stdout")
    need(metadata["resolve"] is not None and metadata["workspace_root"] == environment["GAUSSIAN_MIGRATION_BASE"] + "/codex-rs",
         "complete original locked metadata, not no-deps")
    library = data("gate/LIBRARY_ARTIFACT_BINDING.json")
    build = [parse(line) for line in read("gate/build_library.stdout").splitlines() if line]
    need(build[-1]["reason"] == "build-finished" and build[-1]["success"] is True, "same-source ordinary library build terminal")
    library_records = [r for r in build if r.get("reason") == "compiler-artifact"
                       and r.get("target", {}).get("name") == "codex_hepta_neuron"
                       and "lib" in r["target"]["kind"]]
    need(library_records == [library["record"]] and library["record"]["features"] == []
         and library["record"]["profile"]["test"] is False
         and library["record"]["target"]["src_path"] == environment["GAUSSIAN_MIGRATION_BASE"] + "/codex-rs/hepta-neuron/src/lib.rs",
         "exact original featureless library artifact record")
    need(not any(r.get("reason") == "compiler-artifact" and r.get("target", {}).get("name") == "codex_utils_hia_native" for r in build),
         "no HIA native library compilation in the structural profile")
    need([r["path"] for r in library["products"]] == library["record"]["filenames"]
         and all(r["bytes"] == r["signature"]["bytes"] and r["path"].startswith(environment["CARGO_TARGET_DIR"] + "/") for r in library["products"]),
         "original rlib/rmeta stage identities, without claiming their bodies archived")

    listing_raw = read("gate/list_selected.stdout")
    listing = parse(listing_raw)
    need(set(listing["rust-suites"]) == {"codex-hepta-neuron"}, "one actual Neuron library suite")
    suite = listing["rust-suites"]["codex-hepta-neuron"]
    need(suite["binary-id"] == "codex-hepta-neuron" and suite["kind"] == "lib" and suite["status"] == "listed",
         "actual listed test target")
    cases, ignored, excluded = [], [], []
    for name, row in suite["testcases"].items():
        need(type(row["ignored"]) is bool and row["filter-match"]["status"] in ("matches", "mismatch"), "explicit test filter/ignored state")
        item = {"binary_id": "codex-hepta-neuron", "name": name}
        (ignored if row["ignored"] else cases if row["filter-match"]["status"] == "matches" else excluded).append(item)
    test_key = lambda row: (row["binary_id"], row["name"])
    cases.sort(key=test_key)
    required = sorted(test_key(r) for r in plan["required_tests"])
    expected_tests = parse(bounded_read(files["control/EXPECTED_TESTS.json"], MIB))
    need(expected_tests == plan["required_tests"] and len(required) == len(set(required)) == 52
         and sorted(test_key(r) for r in cases) == required, "fifty-two exact required and actual selected identities")
    groups = dict(collections.Counter(r["group"] for r in expected_tests))
    need(groups == {"new_structural": 27, "retained_compatibility": 25}, "new versus retained structural test counts")
    for test in expected_tests:
        if test["group"] == "new_structural":
            source = bodies[test["source_path"]].decode()
            need(re.search(r"\bfn\s+" + re.escape(test["name"].split("::")[-1]) + r"\s*\(", source) is not None,
                 "new authored test remains in actual final source")
    need(listing["test-count"] == len(suite["testcases"]) == len(cases) + len(ignored) + len(excluded),
         "complete original test inventory accounting")
    inventory = data("gate/list_selected.inventory.private.json")
    need(inventory["listing_sha256"] == sha(listing_raw) and inventory["listing_bytes"] == len(listing_raw)
         and inventory["cases"] == cases and inventory["ignored_by_nextest"] == ignored
         and inventory["excluded_by_expression"] == excluded
         and inventory["complete_inventory_count"] == listing["test-count"]
         and inventory["selected_count"] == 52
         and inventory["summary_skipped_count"] == len(ignored) + len(excluded)
         and inventory["not_test_execution"] is True, "full recorded listing and every excluded/ignored identity")
    junit_raw = read("gate/selected_tests.junit.xml")
    xml = ET.fromstring(junit_raw)
    xml_cases = list(xml.iter("testcase"))
    need(xml.attrib["tests"] == "52" and all(xml.attrib[k] == "0" for k in ("skipped", "failures", "errors"))
         and len(xml_cases) == 52 and sorted((r.attrib["classname"], r.attrib["name"]) for r in xml_cases) == required
         and not any(list(r) for r in xml_cases), "all exact JUnit identities passed once without selected skip")
    logs = (read("gate/selected_tests.stdout") + b"\n" + read("gate/selected_tests.stderr")).decode()
    logs = re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", logs)
    passes = re.findall(r"^\s*PASS\s+\[[^\]]+\]\s+\(\s*\d+/52\)\s+(\S+)\s+(\S+)\s*$", logs, re.M)
    need(len(passes) == 52 and sorted(passes) == required, "fifty-two exact original PASS lines")
    skipped = len(ignored) + len(excluded)
    summaries = re.findall(r"^\s*Summary\s+\[[^\]]+\]\s+52 tests run: 52 passed, " + str(skipped) + r" skipped\s*$", logs, re.M)
    need(len(summaries) == 1, "actual selected summary and full inventory agree")
    verification = data("gate/selected_tests.verification.private.json")
    need(verification["accepted"] is True and verification["command_exit"] == 0
         and verification["passed_case_count"] == verification["junit_case_count"] == verification["log_PASS_lines"] == 52
         and verification["failures"] == [] and verification["retry_option"] == 0
         and verification["actual_case_identities"] == [list(x) for x in required]
         and verification["junit"]["sha256"] == sha(junit_raw) and verification["junit"]["bytes"] == len(junit_raw),
         "original test verifier bound to complete JUnit and PASS identities")
    need(data("gate/ACTUAL_TEST_RESULTS_selected_tests.private.json") == [verification], "complete original test-result record")
    closed_raw = read("gate/CLOSED_TEST_PRODUCT.zip")
    closed = data("gate/CLOSED_TEST_PRODUCT.json")
    need(closed["all_members_readback_and_crc"] is True and closed["member_count"] == 2 and closed["payload_members"] == 1
         and closed["archive"]["bytes"] == len(closed_raw) == 6008039
         and closed["archive"]["sha256"] == sha(closed_raw) == "3c3e013765c9cb212c283b5cc2cf66981fb2c6b0da5c9798464ee0c291f04070",
         "complete original pre-test ELF archive identity")
    with zipfile.ZipFile(io.BytesIO(closed_raw)) as inner:
        need(len(inner.namelist()) == 2 and set(inner.namelist()) == {"MANIFEST.json", "test/neuron-lib"}, "exact original ELF archive namespace")
        need(sum(r.file_size for r in inner.infolist()) <= 64 * MIB, "bounded full archived ELF expansion")
        manifest = parse(inner.read("MANIFEST.json"))
        executable = inner.read("test/neuron-lib")
        product = manifest["members"]["test/neuron-lib"]
        need(len(executable) == product["bytes"] and sha(executable) == product["sha256"]
             and executable[:6] == b"\x7fELF\x02\x01" and struct.unpack_from("<H", executable, 18)[0] == 62,
             "complete original x86-64 test ELF and CRC")
        need(inventory["products"] == data("gate/PRODUCTS_BEFORE_TESTS.json") == [product]
             and product["path"] == suite["binary-path"]
             and product["path"].startswith(environment["CARGO_TARGET_DIR"] + "/")
             and manifest["new_HIA_native_calls"] == 0, "same exact listed/custodied/consumed test ELF")
    result = data("gate/RESULT.json")
    need(result["status"] == "passed" and result["fixed_source_commit"] == FIXED
         and result["actual_selected_passes"] == result["required_selected_tests"] == 52
         and result["actual_complete_library_inventory"] == listing["test-count"]
         and result["initial_overlay_count"] == 48 and result["mutable_increment_count"] == 37
         and result["immutable_context_count"] == 11 and result["tests"] == [verification], "original final finite result")
    need(all(result[k] == 0 for k in ("new_HIA_compile_calls", "new_HIA_VM_calls", "new_HIA_native_calls",
                                     "worker_dispatches", "gaussian_writable_target_activations"))
         and result["old_result_reused"] is False and result["main_modified"] is False
         and result["structural_unissued_genesis_fixtures_in_scope"] is True, "no transfer to numeric or writable adoption scope")
    need(result["test_product_archive"] == closed["archive"] and result["final_source_and_products_unchanged"] is True
         and result["ordinary_library_build_stage_products"] == library["products"]
         and result["formatted_states"] == [data("gate/" + phase + ".mutation.json") for phase in PHASES],
         "complete final source/product and stage records agree")
    final_cap = read("gate/fmt_final.source-capsule.json")
    save("MIGRATION48_ACTUAL_FINAL_SOURCE_CAPSULE.json", final_cap)
    save("MIGRATION48_ACTUAL_INPUT_TO_FINAL.patch", exact_patch(original_bodies, bodies, allowed))
    save("MIGRATION48_ACTUAL_PRODUCTION_DELTA.patch", exact_patch(before_bodies, bodies, allowed))
    production = []
    for path in sorted(allowed):
        save("qualified_sources/" + path, bodies[path])
        production.append({**expected[path], "classification": "immutable_context" if path in immutable else "new" if path not in baseline else "modified",
                           "before": baseline.get(path)})
    save("MIGRATION48_ACTUAL_SOURCE_INDEX.json", {"schema": "hepta.migration48.actual-source-index.r0",
         "base_revision": FIXED, "base_root_tree": tree_ids[""], "actual_final_capsule_sha256": sha(final_cap),
         "actual_final_capsule_git_blob": blob(final_cap), "files": production})
    save("ORIGINAL_MEMBER_INDEX.private.json", member_index)
    save("ORIGINAL_COMMAND_SUMMARY.private.json", command_summaries)
    save("ACTUAL_52_TEST_RESULTS.json", [{**r, "status": "passed"} for r in expected_tests])
    save("ACTUAL_FULL_TEST_INVENTORY.json", {"complete_count": listing["test-count"], "selected": cases, "filtered": excluded, "ignored": ignored})
    for name in ("OUTER_RESULT.json", "OUTER_INTENT.json", "gate/RESULT.json", "gate/INTENT.json",
                 "gate/CALLS.json", "gate/selected_tests.junit.xml", "gate/selected_tests.verification.private.json",
                 "gate/CLOSED_TEST_PRODUCT.json", "gate/PRODUCTS_BEFORE_TESTS.json", "gate/LIBRARY_ARTIFACT_BINDING.json"):
        save("original_records/" + name, read(name))
    for name, path in files.items():
        actual, stamp = pin(path, 64 * MIB)
        need(actual == input_snapshots[name]["identity"] and stamp == input_snapshots[name]["signature"], "original input full post-read guard")
    need(bounded_read(binding_path, MIB) == binding_raw and bounded_read(Path(__file__).resolve(), MIB) == self_raw,
         "binding and reader source unchanged")
    save("INPUT_GUARDS.private.json", input_snapshots)
    summary = {"schema": "hepta.migration48.original-success-reader.r0", "status": "accepted",
         "original_run_id": RUN, "original_job_id": JOB, "original_artifact_id": ARTIFACT,
         "original_head_sha": HEAD, "fixed_source_commit": FIXED,
         "original_archive": {"bytes": len(raw), "sha256": sha(raw), "members": len(names), "expanded_bytes": 108358219},
         "all_original_members_full_sha_and_crc": True, "all_original_steps_success": len(steps),
         "full_source_inventory": {"baseline_files": len(baseline), "candidate_files": len(expected),
             "baseline_root_tree_reconstructed": tree_ids[""], "codex_tree_reconstructed": tree_ids["codex-rs"],
             "original_checkout_body_guard_records_verified": len(GUARDS), "mode_counts": mode_counts,
             "source_symlink_identity_preserved": links, "initial_digest": initial_digest, "final_digest": final_digest,
             "full_bodies_independently_rehashed": {"candidate_each_phase": 48, "original_parents": 26},
             "outside_overlay_uses_original_full_checkout_guards_not_a_second_checkout_read": True},
         "source_scope": {"overlay": 48, "mutable": 37, "immutable_context": 11, "parents": 26, "new": 22},
         "phases": phases, "locks_manifests_toolchain_unchanged": True, "original_commands_passed": 13,
         "original_test_counts": {"selected_passed": 52, "selected_failed": 0, "selected_skipped": 0,
             "complete_inventory": listing["test-count"], "filtered": len(excluded), "ignored": len(ignored), "summary_skipped": skipped,
             "new_authored_structural": 27, "retained_compatibility": 25},
         "original_full_test_elf": {"bytes": len(executable), "sha256": sha(executable)},
         "original_test_archive": {"bytes": len(closed_raw), "sha256": sha(closed_raw)},
         "actual_final_source_capsule": {"bytes": len(final_cap), "sha256": sha(final_cap), "git_blob": blob(final_cap)},
         "original_times_seconds": {"outer": outer["elapsed_before_publication_seconds"], "qualifier": result["elapsed_before_publication_seconds"], "JUnit": float(xml.attrib["time"])},
         "original_terminal_scope": {"all_thirteen_original_leaders_reaped": True, "original_groups_observed_empty_before_reap": True,
             "outer_cgroup_closed_empty": True, "arbitrary_descendant_escape_isolation": False,
             "unit_MemoryPeak": properties.get("MemoryPeak"), "unit_CPUUsageNSec": properties.get("CPUUsageNSec"),
             "aggregate_cpu_or_rss_measurement_established": False},
         "independent_reader_new_candidate_imports_builds_tests_HIA_native_worker_calls": 0,
         "limits": {"CPU_soft_hard": [60, 65], "AS_bytes": 1536 * MIB, "wall_seconds": 90},
         "scope": "Featureless Rust structural and Unissued File/witness fixtures only; no numerical migration, business adoption, writable target, new HIA or worker dispatch.",
         "checks_not_new_tests": CHECKS, "strict_json_keys_checked": JSON_KEYS,
         "reader_elapsed_seconds": time.monotonic() - START}
    save("RESULT.json", summary)
    output_index = []
    for path in sorted(OUT.rglob("*")):
        if path.is_file():
            b = bounded_read(path, 64 * MIB)
            output_index.append({"path": path.relative_to(OUT).as_posix(), "bytes": len(b), "sha256": sha(b)})
    save("CLOSED.json", {"schema": "hepta.migration48.saved-reader-closed.r0", "files": output_index,
                          "result_sha256": sha((OUT / "RESULT.json").read_bytes())})
    signal.alarm(0)
    print(json.dumps({"status": "accepted", "run_id": RUN, "selected_passed": 52,
                      "reader_elapsed_seconds": summary["reader_elapsed_seconds"], "result_sha256": sha((OUT / "RESULT.json").read_bytes())}))


if __name__ == "__main__":
    try:
        main()
    except BaseException as error:
        if OUT is not None and OUT.is_dir() and not (OUT / "FAILURE.json").exists():
            save("FAILURE.json", {"schema": "hepta.migration48.saved-reader-failure.r0", "status": "failed",
                 "type": type(error).__name__, "error": str(error), "traceback": traceback.format_exc(),
                 "checks": CHECKS, "reader_elapsed_seconds": time.monotonic() - START,
                 "candidate_imports_builds_tests_native_calls": 0})
        raise
