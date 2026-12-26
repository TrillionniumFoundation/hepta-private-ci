"""Finite stable-tree differential fixture; no runtime owner or model calls."""
import argparse
import builtins
import hashlib
import io
import json
import os
import pathlib
import stat
import sys
import time
import traceback
import types

ROOT = pathlib.Path(__file__).absolute().parent.parent
LIMIT_NS = 120 * 10**9
MAX_OUTPUT = 4 * 1048576


def require(ok, message):
    if not ok:
        raise ValueError(message)


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def put(path, raw):
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return {"path": str(path), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def checked(path):
    path = pathlib.Path(path)
    require(path.is_absolute() and ".." not in path.parts, "absolute normalized path")
    require(all(not part.is_symlink() for part in (path, *path.parents)), "unaliasable control path")
    return path


def read_source(path, expected_bytes=None, expected_sha256=None):
    path = checked(path)
    initial = path.lstat()
    require(stat.S_ISREG(initial.st_mode) and initial.st_nlink == 1 and initial.st_size <= 65536,
            "regular source before any control-file open")
    with path.open("rb") as stream:
        before = os.fstat(stream.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= 65536,
                "bounded independent original source")
        raw = stream.read(65537)
        after = os.fstat(stream.fileno())
    stamp = lambda value: (value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns, value.st_ctime_ns)
    require(stamp(initial) == stamp(before) == stamp(after) and len(raw) == before.st_size, "stable original source")
    if expected_bytes is not None:
        require(len(raw) == expected_bytes, "exact source byte count")
    if expected_sha256 is not None:
        require(hashlib.sha256(raw).hexdigest() == expected_sha256, "exact source digest")
    return raw


def source_guard(expected_manifest_sha256):
    raw = read_source(ROOT / "SOURCE_MANIFEST.json", expected_sha256=expected_manifest_sha256)
    manifest = json.loads(raw)
    require(manifest["schema"] == "hepta.retained-single-stat.source.v1"
            and manifest["source_file_count"] == 5, "entire finite source closure")
    files = {}
    for entry in manifest["files"]:
        path = pathlib.PurePosixPath(entry["path"])
        require(not path.is_absolute() and ".." not in path.parts and str(path) not in files,
                "unique relative source member")
        files[str(path)] = read_source(ROOT / path, entry["bytes"], entry["sha256"])
    require(set(files) == {"original/runtime_measure.py", "candidate/runtime_measure.py",
            "reference/bindings.py", "reference/runtime_owner.py", "qualification/retained_stat_fixture.py"},
            "only the reviewed five sources")
    return manifest, files


def load_modules(files):
    modules = {}
    for name, relative in (("bindings", "reference/bindings.py"),
                           ("runtime_owner", "reference/runtime_owner.py"),
                           ("retained_original_v1", "original/runtime_measure.py"),
                           ("retained_candidate_v1", "candidate/runtime_measure.py")):
        require(name not in sys.modules, "fresh interpreter; no preloaded source substitution")
        module = types.ModuleType(name)
        module.__file__ = str(ROOT / relative)
        sys.modules[name] = module
        # Execute the pinned bytes directly: never create a source __pycache__.
        exec(compile(files[relative], module.__file__, "exec"), module.__dict__)
        modules[name] = module
    return modules["retained_original_v1"], modules["retained_candidate_v1"]


def tree_nodes(root):
    nodes = []
    for directory, dirs, files in os.walk(root, followlinks=False):
        paths = [pathlib.Path(directory)] if pathlib.Path(directory) == root else []
        paths += [pathlib.Path(directory) / name for name in dirs + files]
        for path in paths:
            info = path.lstat()
            nodes.append({"path": str(path.relative_to(root)), "mode": info.st_mode,
                          "device": info.st_dev, "inode": info.st_ino, "links": info.st_nlink,
                          "bytes": info.st_size, "mtime_ns": info.st_mtime_ns, "ctime_ns": info.st_ctime_ns,
                          "symlink_target": os.readlink(path) if stat.S_ISLNK(info.st_mode) else None})
    return sorted(nodes, key=lambda node: node["path"])


def build_cases(fixtures):
    fixtures.mkdir()
    anchors = fixtures / "anchors"
    anchors.mkdir()
    ordinary = anchors / "ordinary.bin"
    put(ordinary, b"outside-leaf")
    directory = anchors / "directory"
    directory.mkdir()
    (directory / "nested").mkdir()
    cases = []

    def case(name, payloads=(), expected=None):
        root = fixtures / name
        root.mkdir()
        entries = []
        for relative, raw in payloads:
            path = root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            put(path, raw)
            entries.append(str(path))
        value = {"name": name, "root": str(root), "entries": entries,
                 "expected": {"status": "ACCEPT", "bytes": sum(len(raw) for _, raw in payloads)}
                 if expected is None else expected}
        cases.append(value)
        return root, value

    reject_file = {"status": "REJECT", "type": "ValueError", "message": "independent retained regular files"}
    reject_dir = {"status": "REJECT", "type": "ValueError", "message": "no output directory alias"}
    reject_root = {"status": "REJECT", "type": "ValueError", "message": "artifact has no symlink component"}
    case("empty")
    case("zero_length", [("zero.bin", b"")])
    case("nested", [("zero.bin", b""), ("one/a.bin", b"a"),
                    ("one/two/b.bin", b"seven!!"), ("one/two/c.bin", b"z" * 4097)])
    _, partial = case("partial_prefix", [("partial.bin", b"prefix!")])
    partial["explicit_fixture_intended_size_bytes"] = 16384
    root, sparse = case("sparse")
    leaf = root / "sparse.bin"
    with leaf.open("xb") as stream:
        stream.seek(65535)
        stream.write(b"x")
        stream.flush()
        os.fsync(stream.fileno())
    sparse.update(entries=[str(leaf)], expected={"status": "ACCEPT", "bytes": 65536})
    case("bulk_regular", [(f"leaf.{index:03}.bin", index.to_bytes(8, "big")) for index in range(64)])
    for name, target in (("file_symlink", ordinary), ("dangling_file_symlink", anchors / "absent")):
        root, value = case(name, expected=reject_file)
        leaf = root / "alias"
        leaf.symlink_to(target)
        value["entries"] = [str(leaf)]
    root, _ = case("directory_symlink", expected=reject_dir)
    (root / "alias").symlink_to(directory, target_is_directory=True)
    root_alias = fixtures / "root_symlink"
    root_alias.symlink_to(directory, target_is_directory=True)
    cases.append({"name": "root_symlink", "root": str(root_alias), "entries": [], "expected": reject_root})
    ancestor_alias = fixtures / "ancestor_symlink"
    ancestor_alias.symlink_to(directory, target_is_directory=True)
    cases.append({"name": "ancestor_symlink", "root": str(ancestor_alias / "nested"),
                  "entries": [], "expected": reject_root})
    root, value = case("hardlink_internal", [("first.bin", b"linked")], expected=reject_file)
    os.link(root / "first.bin", root / "second.bin")
    value["entries"].append(str(root / "second.bin"))
    root, value = case("hardlink_external", expected=reject_file)
    os.link(ordinary, root / "linked.bin")
    value["entries"] = [str(root / "linked.bin")]
    root, value = case("fifo", expected=reject_file)
    os.mkfifo(root / "fifo", mode=0o600)
    value["entries"] = [str(root / "fifo")]
    # Preserve existing os.walk behavior; this slice does not strengthen root admission.
    cases.append({"name": "missing_root", "root": str(fixtures / "absent_root"), "entries": [],
                  "expected": {"status": "ACCEPT", "bytes": 0}, "baseline_behavior_only": True})
    cases.append({"name": "regular_root", "root": str(ordinary), "entries": [],
                  "expected": {"status": "ACCEPT", "bytes": 0}, "baseline_behavior_only": True})
    require(len(cases) == 16, "fixed sixteen-case roster")
    return cases


def observed_call(function, case):
    saved = os.stat, os.lstat, builtins.open, io.open, os.open
    count = {"all_python_stat_calls": 0, "entry_metadata_calls": 0,
             "entry_following_calls": 0, "entry_nonfollowing_calls": 0, "payload_open_attempts": 0}
    entries = set(case["entries"])

    def probe(original, follows):
        def call(path, *args, **kwargs):
            count["all_python_stat_calls"] += 1
            key = os.fsdecode(os.fspath(path)) if not isinstance(path, int) else None
            if key in entries:
                count["entry_metadata_calls"] += 1
                field = "entry_following_calls" if kwargs.get("follow_symlinks", follows) else "entry_nonfollowing_calls"
                count[field] += 1
            return original(path, *args, **kwargs)
        return call

    def forbidden_open(*args, **kwargs):
        count["payload_open_attempts"] += 1
        raise AssertionError("retained() must not open any payload, including FIFO")

    began = time.monotonic_ns()
    unexpected_error = None
    try:
        os.stat, os.lstat = probe(saved[0], True), probe(saved[1], False)
        builtins.open = io.open = os.open = forbidden_open
        try:
            result = {"status": "ACCEPT", "bytes": function(case["root"])}
        except (ValueError, OSError) as error:
            result = {"status": "REJECT", "type": type(error).__name__, "message": str(error)}
        except Exception as error:
            unexpected_error = error
            result = {"status": "UNEXPECTED_FAILURE", "type": type(error).__name__,
                      "message": str(error)}
    finally:
        os.stat, os.lstat, builtins.open, io.open, os.open = saved
    if unexpected_error is not None:
        result["traceback"] = "".join(traceback.format_exception(unexpected_error))
    return {"outcome": result, "probes": count,
            "wall_ns_with_probe_overhead": time.monotonic_ns() - began}


def execute(output, expected_manifest_sha256):
    began, cpu_began = time.monotonic_ns(), time.process_time_ns()
    require(sys.platform == "linux" and hasattr(os, "mkfifo"), "explicit Linux metadata fixture")
    output = checked(output)
    require(not output.exists() and output.parent.is_dir(), "fresh create-only output")
    output.mkdir(mode=0o700)
    rows = []
    put(output / "BEGIN.json", encoded({"source_manifest_sha256": expected_manifest_sha256,
        "maximum_cases": 16, "internal_limit_ns": LIMIT_NS, "automatic_retries": 0,
        "actual_runtime_owner_qualified": False}))
    try:
        manifest, files = source_guard(expected_manifest_sha256)
        original, candidate = load_modules(files)
        cases = build_cases(output / "fixtures")
        before = tree_nodes(output / "fixtures")
        put(output / "FIXTURE_NODES_BEFORE.json", encoded(before))
        for index, case in enumerate(cases):
            require(time.monotonic_ns() - began < LIMIT_NS, "finite original fixture deadline")
            order = (("original", original), ("candidate", candidate)) if index % 2 == 0 else (
                ("candidate", candidate), ("original", original))
            pair = {}
            row = {"case": case, "order": [label for label, _ in order], "observations": pair}
            rows.append(row)
            for label, module in order:
                pair[label] = observed_call(module.retained, case)
                require(pair[label]["outcome"]["status"] != "UNEXPECTED_FAILURE", "unexpected scan failure retained")
            require(pair["original"]["outcome"] == pair["candidate"]["outcome"] == case["expected"],
                    "same original accepted/refused outcome and exact logical bytes")
            require(all(value["probes"]["payload_open_attempts"] == 0 for value in pair.values()),
                    "no FIFO or other payload opened")
            if case["expected"]["status"] == "ACCEPT" and case["entries"]:
                measured = pair["candidate"]["probes"]
                require(measured["entry_metadata_calls"] == len(case["entries"])
                        and measured["entry_following_calls"] == 0, "one nonfollowing metadata query per file")
        after = tree_nodes(output / "fixtures")
        require(before == after, "fixture tree remained stable across every original/candidate call")
        put(output / "FIXTURE_NODES_AFTER.json", encoded(after))
        put(output / "DIFFERENTIAL_CASES.json", encoded(rows))
        source_guard(expected_manifest_sha256)
        require(sum(node["bytes"] for node in after if stat.S_ISREG(node["mode"])) < MAX_OUTPUT // 2,
                "bounded generated fixture storage, not production retained-output admission")
        ended, cpu_ended = time.monotonic_ns(), time.process_time_ns()
        require(ended - began < LIMIT_NS, "finite total metadata deadline")
        value = {"schema": "hepta.retained-single-stat.result.v1", "status": "STABLE_TREE_EQUIVALENT_ONLY",
                 "source_manifest_sha256": expected_manifest_sha256, "source_files": manifest["source_file_count"],
                 "cases": len(rows), "accepted": sum(row["observations"]["original"]["outcome"]["status"] == "ACCEPT" for row in rows),
                 "rejected": sum(row["observations"]["original"]["outcome"]["status"] == "REJECT" for row in rows),
                 "logical_bytes_and_refusals_equal": True, "fixture_tree_unchanged": True,
                 "whole_observed_wall_ns": ended - began, "controller_process_cpu_ns": cpu_ended - cpu_began,
                 "whole_cgroup_cpu_ns": None, "physical_write_bytes": None, "rss_bytes": None,
                 "timings_include_probe_overhead": True, "production_speedup_measured": False,
                 "concurrent_mutation_equivalence_established": False, "atomic_snapshot_established": False,
                 "cross_phase_cache_implemented": False, "runtime_owner_snapshot_calls": 0,
                 "reader_native_model_calls": 0, "formal_payload_reads": 0, "automatic_retries": 0,
                 "formal_1200s_budget_qualification_established": False,
                 "startup_final_result_write_and_exit_require_original_external_receipts": True,
                 "special_fixture_nodes_must_not_be_opened_by_artifact_collection": True,
                 "python_version": sys.version}
        return put(output / "RESULT.json", encoded(value))
    except BaseException:
        put(output / "FAILURE.json", encoded({"error": traceback.format_exc(), "original_observations": rows,
            "observed_wall_ns_before_failure_record": time.monotonic_ns() - began,
            "controller_cpu_ns_before_failure_record": time.process_time_ns() - cpu_began,
            "whole_cgroup_cpu_ns": None, "physical_write_bytes": None,
            "automatic_retries": 0, "unknown_cost_is_not_zero": True, "qualification_established": False,
            "final_failure_record_write_and_exit_require_original_external_receipts": True}))
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    parser.add_argument("--manifest-sha256", required=True)
    args = parser.parse_args()
    print(json.dumps(execute(args.output, args.manifest_sha256), sort_keys=True))
