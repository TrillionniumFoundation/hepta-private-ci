"""Fixed read-only continuation of the retained failed desktop observation.
85 earlier complete hashes are attached only through exact current file stamps;
31 fixed incomplete/unvisited/missing paths may be hashed in this new window.
No compiler, model, third-party import, file write, transfer, scan or network.
The original H1 and time-local evidence remain unchanged, not a new old H0.
"""
import contextlib
import hashlib
import json
import os
import stat
import sys
import sysconfig
import time

START = time.monotonic()
LIMITS = dict(work_seconds=240, final_seconds=285, stdin_bytes=262144,
              returned_bytes=134217728, requested_bytes=134217728,
              read_calls=4096, open_attempts=16384, metadata_calls=32768,
              max_depth=20, stdout_bytes=2097152, per_file_extra=1048576)
PHASE = "work"
IO = dict(open_attempts=0, close_calls=0, read_calls=0, requested_bytes=0,
          returned_bytes=0, metadata_calls=0, readlink_calls=0, statvfs_calls=0,
          close_errors=[])
RESULT = dict(schema="hepta.minilm13.desktop-dependency-continuation.v1",
              observation_complete=False, qualification_ready=None,
              first_error=None, hash_files={}, metadata_only={}, root_presence={},
              application_file_writes=0, directory_enumerations=0,
              compiler_invocations=0, model_invocations=0,
              third_party_imports=0, application_network_requests=0)
FINAL_STAMPS = {}
NEGATIVE_PATHS = set()
WORK_COMPLETE = False
OBSERVATION_STARTED = False


class Fatal(Exception):
    pass


def need(ok, text):
    if not ok:
        raise Fatal(text)


def clock():
    limit = LIMITS["work_seconds"] if PHASE == "work" else LIMITS["final_seconds"]
    need(time.monotonic()-START < limit, "observation_" + PHASE + "_deadline")


def err(exc):
    return dict(type=type(exc).__name__, message=str(exc)[:240])


def stamp(s):
    return [s.st_dev, s.st_ino, s.st_mode, s.st_uid, s.st_gid, s.st_nlink,
            s.st_size, s.st_mtime_ns, s.st_ctime_ns]


def dir_identity(s):
    return [s.st_dev, s.st_ino, s.st_mode, s.st_uid, s.st_gid]


def close_fd(fd):
    if fd is None:
        return
    IO["close_calls"] += 1
    try:
        os.close(fd)
    except BaseException as exc:
        if len(IO["close_errors"]) < 16:
            IO["close_errors"].append(err(exc))
        raise


def open_fd(path, flags, parent=None):
    clock()
    need(IO["open_attempts"] < LIMITS["open_attempts"], "open_attempt_cap")
    IO["open_attempts"] += 1
    return os.open(path, flags, dir_fd=parent)


def fstat(fd):
    clock()
    need(IO["metadata_calls"] < LIMITS["metadata_calls"], "metadata_cap")
    IO["metadata_calls"] += 1
    return os.fstat(fd)


def lstat_at(name, parent):
    clock()
    need(IO["metadata_calls"] < LIMITS["metadata_calls"], "metadata_cap")
    IO["metadata_calls"] += 1
    return os.stat(name, dir_fd=parent, follow_symlinks=False)


def parts(path):
    need(type(path) is str and path.startswith("/") and len(path) <= 768,
         "bounded_absolute_inventory_path")
    a = path[1:].split("/")
    need(0 < len(a) <= LIMITS["max_depth"]
         and all(x and x not in (".", "..") and "\x00" not in x for x in a),
         "fixed_safe_components")
    return a


@contextlib.contextmanager
def parent_of(path):
    a = parts(path)
    with contextlib.ExitStack() as stack:
        fd = open_fd("/", os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC | os.O_NOFOLLOW)
        stack.callback(close_fd, fd)
        first = fstat(fd)
        need(stat.S_ISDIR(first.st_mode), "root_directory")
        chain = [dir_identity(first)]
        for component in a[:-1]:
            fd = open_fd(component, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC
                         | os.O_NOFOLLOW, fd)
            stack.callback(close_fd, fd)
            s = fstat(fd)
            need(stat.S_ISDIR(s.st_mode), "no_symlink_parent_directory")
            chain.append(dir_identity(s))
        yield fd, a[-1], chain


def read_fd(fd, n):
    clock()
    need(0 < n <= 65536 and IO["read_calls"] < LIMITS["read_calls"]
         and IO["requested_bytes"] + n <= LIMITS["requested_bytes"], "read_cap")
    IO["read_calls"] += 1
    IO["requested_bytes"] += n
    raw = os.read(fd, n)
    IO["returned_bytes"] += len(raw)
    need(IO["returned_bytes"] <= LIMITS["returned_bytes"], "returned_byte_cap")
    return raw


def observed_metadata(path):
    with parent_of(path) as (parent, name, chain):
        s = lstat_at(name, parent)
        row = dict(metadata=stamp(s), parent_identity=chain,
                   kind="regular" if stat.S_ISREG(s.st_mode) else
                        "directory" if stat.S_ISDIR(s.st_mode) else
                        "symlink" if stat.S_ISLNK(s.st_mode) else "other")
        if stat.S_ISLNK(s.st_mode):
            IO["readlink_calls"] += 1
            target = os.readlink(name, dir_fd=parent)
            need(len(target.encode("utf-8")) <= 1024, "symlink_text_cap")
            row["link_target"] = target
        need(stamp(lstat_at(name, parent)) == row["metadata"], "metadata_during_observation")
        return row


def presence(path, expected=None, role=None):
    row = dict(path=path, expected=expected, role=role, content_verified=False)
    try:
        detail = observed_metadata(path)
        row.update(exists=True, **detail)
        FINAL_STAMPS.setdefault(path, detail)
        if expected is not None:
            row["expected_length_matches"] = detail["metadata"][6] == expected["bytes"]
    except FileNotFoundError:
        row.update(exists=False, status="missing_at_this_fixed_path_or_parent")
        NEGATIVE_PATHS.add(path)
    except Fatal:
        raise
    except BaseException as exc:
        row.update(exists=None, error=err(exc))
    return row


def hash_file(path, expected):
    row = dict(path=path, expected=expected, status="started", actual=None, matches=None)
    RESULT["hash_files"][path] = row
    try:
        with parent_of(path) as (parent, name, chain):
            before = lstat_at(name, parent)
            row["before_metadata"] = stamp(before)
            if not stat.S_ISREG(before.st_mode):
                row["status"] = "nonregular_no_content_read"
                row["matches"] = False
                return
            size = before.st_size
            cap = expected["bytes"] + LIMITS["per_file_extra"]
            if not 0 <= size <= cap:
                row.update(status="size_outside_fixed_observation_cap",
                           matches=False, content_cap=cap)
                return
            fd = open_fd(name, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW | os.O_NONBLOCK, parent)
            with contextlib.ExitStack() as stack:
                stack.callback(close_fd, fd)
                need(stamp(fstat(fd)) == stamp(before), "opened_regular_identity")
                sha = hashlib.sha256()
                git = hashlib.sha1(b"blob "+str(size).encode("ascii")+b"\0")
                total = 0
                while True:
                    raw = read_fd(fd, min(65536, size + 1 - total))
                    if not raw:
                        break
                    total += len(raw)
                    need(total <= size, "file_grew_while_hashing")
                    sha.update(raw)
                    git.update(raw)
                actual = dict(bytes=total, sha256=sha.hexdigest(), blob_sha=git.hexdigest())
                row["actual"] = actual
                need(total == size and stamp(fstat(fd)) == stamp(before), "whole_file_after_hash")
            need(stamp(lstat_at(name, parent)) == stamp(before), "same_opened_parent_entry")
        after = observed_metadata(path)
        need(after["metadata"] == stamp(before) and after["parent_identity"] == chain,
             "same_fixed_path_after_hash")
        FINAL_STAMPS[path] = after
        row["matches"] = actual["bytes"] == expected["bytes"] and all(
            actual[k] == expected[k] for k in ("sha256", "blob_sha") if k in expected)
        row["status"] = "complete_match" if row["matches"] else "complete_byte_difference"
        row["before_after_same"] = True
        row["original_metadata_required_equal"] = False
    except FileNotFoundError as exc:
        if "before_metadata" in row:
            row.update(status="disappeared_during_observation", matches=None, error=err(exc))
        else:
            row.update(status="missing_at_this_fixed_path_or_parent", matches=False)
    except Fatal:
        raise
    except BaseException as exc:
        row.update(status="unreadable_or_changed", error=err(exc), matches=None)


def small_proc(path, cap):
    with parent_of(path) as (parent, name, chain):
        fd = open_fd(name, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW | os.O_NONBLOCK, parent)
        with contextlib.ExitStack() as stack:
            stack.callback(close_fd, fd)
            need(stat.S_ISREG(fstat(fd).st_mode), "proc_regular_file")
            chunks, total = [], 0
            while True:
                raw = read_fd(fd, min(4096, cap + 1 - total))
                if not raw:
                    break
                total += len(raw)
                need(total <= cap, "bounded_proc_file")
                chunks.append(raw)
    raw = b"".join(chunks)
    return raw.decode("utf-8"), dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def capacity():
    path = "/home/qian-qi/.cache"
    with parent_of(path) as (parent, name, chain):
        fd = open_fd(name, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC | os.O_NOFOLLOW, parent)
        with contextlib.ExitStack() as stack:
            stack.callback(close_fd, fd)
            IO["statvfs_calls"] += 1
            v = os.fstatvfs(fd)
            return dict(path=path, available_bytes=v.f_bavail*v.f_frsize,
                        available_inodes=v.f_favail, metadata=stamp(fstat(fd)),
                        original_floor_bytes=12884901888, resource_reservation=False)


def duplicate_safe(pairs):
    d = {}
    for key, value in pairs:
        need(key not in d, "duplicate_JSON_key")
        d[key] = value
    return d


def decode(raw):
    return json.loads(raw, object_pairs_hook=duplicate_safe,
        parse_constant=lambda s: (_ for _ in ()).throw(Fatal("nonfinite_JSON")))


def pinned_document(row):
    raw = row["raw"].encode("utf-8")
    need(len(raw) == row["bytes"] and hashlib.sha256(raw).hexdigest() == row["sha256"],
         "exact_embedded_original_document")
    return decode(raw)


def pin_ok(pin):
    need(type(pin) is dict and type(pin.get("bytes")) is int and 0 <= pin["bytes"] <= 268435456
         and any(k in pin for k in ("sha256", "blob_sha")), "expected_pin_shape")
    for key, width in (("sha256", 64), ("blob_sha", 40)):
        if key in pin:
            need(type(pin[key]) is str and len(pin[key]) == width
                 and all(c in "0123456789abcdef" for c in pin[key]), "expected_digest")


def run():
    global WORK_COMPLETE, OBSERVATION_STARTED
    need(len(sys.argv) == 3 and sys.argv[1].isdigit() and len(sys.argv[2]) == 64,
         "fixed_input_length_and_SHA")
    need(sys.flags.isolated == sys.flags.no_site == sys.flags.dont_write_bytecode == 1,
         "isolated_observer")
    n = int(sys.argv[1])
    need(n <= LIMITS["stdin_bytes"], "stdin_cap")
    raw = sys.stdin.buffer.read(n + 1)
    need(len(raw) == n and hashlib.sha256(raw).hexdigest() == sys.argv[2], "Root_fixed_stdin")
    cfg = decode(raw)
    need(cfg["schema"] == "hepta.minilm13.desktop-dependency-continuation-input.v1"
         and cfg["selected_host"] == "desktop" and cfg["no_science_or_transfer"] is True,
         "fixed_continuation_scope")
    expected_docs = {
        "original_inputs": (130288, "3efc890d6967a6fd6a904a668b5f77191d76e0a2b7f875983e00cf20c6e3e06b"),
        "original_failed_observation": (75853, "17cc2c387fb2c3507c62f0aae5ab0490fd0e6c46ddabfb653289d590b37810aa"),
        "original_H_status": (561, "42f4298b31528129a894dd9422285f672553cac3dd8cc8f9342ea79f13b70365"),
        "original_Root_review": (878, "7d88ae02c9c0e1d7cbb3745a93167052f6001a7e6638c7982136e6527862c3fa"),
    }
    docs = {}
    for key, wanted in expected_docs.items():
        need((cfg[key]["bytes"], cfg[key]["sha256"]) == wanted, "frozen_document_pin:" + key)
        docs[key] = pinned_document(cfg[key])
    spec, prior = docs["original_inputs"], docs["original_failed_observation"]
    old_h, review = docs["original_H_status"], docs["original_Root_review"]
    job = cfg["original_request"]
    need(job == {"host": "desktop", "job_id": "1a2b4979036-d253-35c88",
         "request_digest": "168f098fab72bdd734648002af0ca9a797801294d328483b44c9039d8f22bc54"}
         and cfg["parent_actual_publication"] == "ecda94fb8f327e015d98066335b48ee166db4230"
         and cfg["parent_source_blob"] == "f335a91ffdde0eeb4073246799363dde2838e712",
         "one_original_failed_request")
    need(old_h["job_id"] == job["job_id"] and old_h["exit_code"] == 1
         and old_h["state"] == "failed" and old_h["output_complete"] is True
         and old_h["output_durable"] is True and old_h["terminal_publication_confirmed"] is True
         and old_h["timed_out"] is False and old_h["cancelled"] is False
         and old_h["log_bytes"] == {"stdout": {"seen": 75853, "stored": 75853},
                                    "stderr": {"seen": 0, "stored": 0}}
         and old_h["log_errors"] == {"stdout": None, "stderr": None}
         and old_h["log_synced"] == {"stdout": True, "stderr": True}
         and old_h["log_truncated"] == {"stdout": False, "stderr": False},
         "retain_original_H1_closed_not_replayed")
    need(review["H"] == {"host": "desktop", "id": job["job_id"],
         "request_digest": job["request_digest"]}
         and review["original_closed_complete"] is True and review["exit_code"] == 1
         and review["full_final_metadata_pass"] is False
         and review["original13_executed"] is False
         and review["numeric_epoch_accepted"] is False
         and prior["schema"] == "hepta.minilm13.desktop-dependency-inventory.v1"
         and prior["observation_complete"] is False and prior["qualification_ready"] is None
         and prior["first_error"] == {"type": "Fatal", "message": "observation_work_deadline"}
         and prior["IO"]["close_errors"] == []
         and prior["input_pin"] == {k: cfg["original_inputs"][k] for k in ("bytes", "sha256")},
         "original_failure_and_prefix_scope")
    need(spec["schema"] == "hepta.minilm13.desktop-dependency-inventory-input.v1"
         and spec["selected_host"] == "desktop" and spec["no_science_or_transfer"] is True,
         "fixed_original_scope")
    u = os.uname()
    need(u.nodename == cfg["expected_hostname"] == spec["expected_hostname"]
         and u.machine == cfg["expected_machine"] == spec["expected_machine"]
         and list(sys.version_info[:2]) == cfg["expected_python_minor"] == spec["expected_python_minor"]
         and u.nodename == prior["identity"]["hostname"]
         and u.machine == prior["identity"]["machine"]
         and u.release == prior["identity"]["kernel"]
         and os.getuid() == prior["identity"]["uid"] and os.getgid() == prior["identity"]["gid"]
         and sys.executable == prior["identity"]["python_executable"]
         and sys.version == prior["identity"]["python_version"],
         "same_declared_host_interpreter_not_an_identity_for_another_host")
    RESULT["identity"] = dict(host_alias="desktop", hostname=u.nodename, kernel=u.release,
        machine=u.machine, uid=os.getuid(), gid=os.getgid(), python_executable=sys.executable,
        python_version=sys.version, at_unix_ms=time.time_ns()//1000000)
    RESULT["input_pin"] = dict(bytes=n, sha256=sys.argv[2])
    RESULT["original_failed_observation"] = dict(publication=cfg["parent_actual_publication"],
        request=job, pin={k: cfg["original_failed_observation"][k] for k in ("bytes", "sha256")},
        original_exit_code=1, original_observation_complete=False,
        original_final_metadata_pass=False, original_close_errors=[],
        original_at_unix_ms=prior["identity"]["at_unix_ms"],
        original_elapsed_seconds=prior["elapsed_seconds"])
    profile, tool = pinned_document(spec["original_compiler_profile"]), pinned_document(spec["original_tool_plan"])
    expected = {p: dict(v["pin"]) for p, v in profile["objects"].items()}
    need(len(expected) == 97 and profile["bytes"] == 637943421
         and sum(v["bytes"] for v in expected.values()) == 637943421, "original_complete_97_profile")
    for row in tool["manifests"]+tool["fixed"]:
        p, pin = row["path"], row["pin"]
        need(p not in expected or expected[p] == pin, "one_expected_tool_identity")
        expected[p] = dict(pin)
    need(len(expected) == 104, "97_plus_five_manifests_plus_two_tools")
    for row in spec["additional_fixed_hash_files"]:
        need(row["path"] not in expected, "unique_fixed_sample_path")
        expected[row["path"]] = dict(row["expected"])
    need(len(expected) == 116 and sum(v["bytes"] for v in expected.values()) == 653517966,
         "unchanged_fixed_116_read_set")
    for p, pin in expected.items():
        parts(p)
        pin_ok(pin)
    complete = sorted(p for p, r in prior["hash_files"].items()
                      if r["status"] in ("complete_match", "complete_byte_difference"))
    missing = sorted(p for p, r in prior["hash_files"].items()
                     if r["status"] == "missing_at_this_fixed_path_or_parent")
    residual = sorted(set(expected)-set(complete)-set(missing))
    fresh = sorted(set(missing)|set(residual))
    need(len(prior["hash_files"]) == 99 and len(complete) == 85 and len(missing) == 13
         and len(residual) == 18 and len(fresh) == 31
         and complete == cfg["reuse_full_hash_paths"]
         and missing == cfg["original_missing_paths"]
         and residual == cfg["original_partial_or_unvisited_paths"]
         and fresh == cfg["new_full_hash_paths"]
         and all(p in expected for p in prior["hash_files"])
         and sum(expected[p]["bytes"]+LIMITS["per_file_extra"] for p in fresh)
             == cfg["whole_hash_file_cap_bytes"] == 83963605,
         "exact_fixed_prefix_partition_and_new_read_cap")
    need(sum(prior["hash_files"][p]["status"] == "complete_match" for p in complete) == 78
         and sum(prior["hash_files"][p]["actual"]["bytes"] for p in complete) == 600962050
         and [p for p, r in prior["hash_files"].items() if r["status"] == "started"]
             == ["/usr/lib/gcc/x86_64-linux-gnu/13/crtbegin.o"],
         "exact_original_full_prefix_and_partial_member")
    need(len(spec["expected_runtime_metadata_only"]) == 182
         and len(spec["expected_model_metadata_only"]) == 7 and len(spec["known_roots"]) == 15
         and spec["packages_to_inspect"] == ["numpy", "onnxruntime", "tokenizers"],
         "unchanged_metadata_only_scope")
    RESULT["scope"] = dict(reused_historical_complete_hashes=85,
        original_missing_reobserved=13, partial_or_unvisited_full_hash_paths=18,
        fresh_full_hash_path_limit=31, fresh_full_hash_paths=fresh,
        historical_complete_file_bytes=600962050, new_file_byte_upper=83963605,
        no_historical_parent_chain_in_original_output=True,
        current_compiler_snapshot_still_required=True)
    OBSERVATION_STARTED = True
    RESULT["capacity_before"] = capacity()
    text, pin = small_proc("/proc/meminfo", 16384)
    RESULT["meminfo_before"] = dict(raw=text, pin=pin)
    for row in spec["known_roots"]:
        RESULT["root_presence"][row["path"]] = presence(row["path"], role=row["role"])
    for path in complete:
        old = prior["hash_files"][path]
        row = dict(old)
        row.update(content_read_this_run=False, content_observation_job_id=job["job_id"],
                   current_attachment=None, current_attachment_complete=False)
        RESULT["hash_files"][path] = row
        need(old["path"] == path and old["expected"] == expected[path]
             and old["before_after_same"] is True and type(old["before_metadata"]) is list
             and len(old["before_metadata"]) == 9 and type(old["actual"]) is dict,
             "retained_full_content_row")
        actual = old["actual"]
        pin_ok(actual)
        need(actual["bytes"] == old["before_metadata"][6]
             and type(actual.get("blob_sha")) is str and len(actual["blob_sha"]) == 40
             and type(actual.get("sha256")) is str and len(actual["sha256"]) == 64
             and old["matches"] == (actual["bytes"] == expected[path]["bytes"] and all(
                 actual[k] == expected[path][k] for k in ("sha256", "blob_sha") if k in expected[path])),
             "retained_full_hash_identity_and_comparison")
        now = observed_metadata(path)
        row["current_attachment"] = now
        need(now["kind"] == "regular" and now["metadata"] == old["before_metadata"],
             "historical_hash_full_stamp_drift_no_automatic_rehash")
        if path in FINAL_STAMPS:
            need(FINAL_STAMPS[path] == now, "same_repeated_current_path")
        FINAL_STAMPS[path] = now
        row["current_attachment_complete"] = True
    for path in fresh:
        hash_file(path, expected[path])
        row = RESULT["hash_files"][path]
        row["content_read_this_run"] = row["status"] in ("complete_match", "complete_byte_difference")
        row["prior_status"] = prior["hash_files"].get(path, {}).get("status", "unvisited")
        item = presence(path, role="new_hash_path_final_tracking")
        row["current_attachment"] = item
        if row["status"] in ("complete_match", "complete_byte_difference"):
            need(item["exists"] is True and item["kind"] == "regular"
                 and item["metadata"] == row["before_metadata"], "new_hash_metadata_reattachment")
        elif row["status"] == "missing_at_this_fixed_path_or_parent":
            need(item["exists"] is False, "new_missing_path_still_missing")
        else:
            need(row["status"] in ("nonregular_no_content_read", "size_outside_fixed_observation_cap")
                 and item["exists"] is True, "fresh_path_has_complete_bounded_observation")
    need(set(RESULT["hash_files"]) == set(expected), "all_116_paths_accounted")
    for path, original in sorted(profile["rows"].items()):
        if original["link_target"] is not None:
            row = presence(path, role="original_compiler_named_alias")
            row["original_link_target"] = original["link_target"]
            row["link_text_matches"] = row.get("link_target") == original["link_target"]
            RESULT.setdefault("original_aliases", {})[path] = row
    for group in ("expected_runtime_metadata_only", "expected_model_metadata_only"):
        selected = {}
        for path, pin in sorted(spec[group].items()):
            parts(path)
            pin_ok(pin)
            if path in RESULT["hash_files"]:
                actual = RESULT["hash_files"][path]["actual"]
                selected[path] = {"whole_hash_observation_ref": path, "expected": pin,
                    "content_matches_this_runtime_pin": (actual["bytes"] == pin["bytes"]
                        and actual["sha256"] == pin["sha256"]) if actual is not None else None}
            else:
                selected[path] = presence(path, expected=pin, role=group)
        RESULT["metadata_only"][group] = selected
    scheme = {k: sysconfig.get_path(k) for k in ("stdlib", "platstdlib", "purelib", "platlib")}
    need(all(type(p) is str and p.startswith("/") for p in scheme.values()), "reported_python_scheme")
    RESULT["python_scheme"] = dict(paths=scheme, SOABI=sysconfig.get_config_var("SOABI"),
        EXT_SUFFIX=sysconfig.get_config_var("EXT_SUFFIX"), platform=sysconfig.get_platform(),
        package_imports=0, coverage="Only reported purelib/platlib; other venvs and user sites remain unsearched")
    packages = {}
    for base in sorted(set(scheme[k] for k in ("purelib", "platlib"))):
        for name in spec["packages_to_inspect"]:
            for suffix in (name, name+"/__init__.py"):
                path = base.rstrip("/")+"/"+suffix
                packages[path] = presence(path, role="reported_scheme_known_package_path")
    RESULT["reported_package_presence"] = packages
    text, pin = small_proc("/proc/cpuinfo", 262144)
    flags = [set(line.partition(":")[2].split()) for line in text.splitlines()
             if line.partition(":")[0].strip() == "flags"]
    need(0 < len(flags) <= 256, "bounded_visible_CPU_flags")
    RESULT["cpu_flags"] = dict(source_pin=pin, records=len(flags), common=sorted(set.intersection(*flags)),
        avx2_on_every_visible_record=all("avx2" in x for x in flags),
        inference_execution_or_numeric_parity=False)

    statuses = {}
    for row in RESULT["hash_files"].values():
        statuses[row["status"]] = statuses.get(row["status"], 0)+1
    RESULT["content_summary"] = dict(statuses=statuses,
        expected_bytes=sum(x["bytes"] for x in expected.values()),
        exact_matches=sum(x["matches"] is True for x in RESULT["hash_files"].values()),
        original_required_bytes_for_nonmatching_or_unknown=sum(
            expected[p]["bytes"] for p, x in RESULT["hash_files"].items() if x["matches"] is not True),
        meaning="Composite content evidence with explicit old/new time windows, not a fresh whole-hash snapshot")
    RESULT["source_and_cache_samples_are_complete_inventory"] = False
    RESULT["directory_child_contents_frozen"] = False
    RESULT["negative_path_observations_are_time_local"] = True
    RESULT["numeric_epoch_accepted"] = False
    RESULT["metadata_equivalence_to_ROG_required"] = False
    RESULT["atomic_snapshot"] = False
    RESULT["resource_reservation"] = False
    RESULT["old_H1_reclassified"] = False
    clock()
    WORK_COMPLETE = True


def final_metadata():
    check = dict(positive_expected=len(FINAL_STAMPS), negative_expected=len(NEGATIVE_PATHS),
                 checked_positive=0, checked_negative=0, changed=[], complete=False)
    RESULT["final_metadata"] = check
    need(not (set(FINAL_STAMPS) & NEGATIVE_PATHS), "no_positive_negative_path_conflict")
    for path, old in sorted(FINAL_STAMPS.items()):
        clock()
        try:
            now = observed_metadata(path)
            check["checked_positive"] += 1
            same = now == old
            if old["kind"] == now["kind"] == "directory":
                same = (now["metadata"][:5] == old["metadata"][:5]
                        and now["parent_identity"] == old["parent_identity"])
            if not same:
                check["changed"].append(dict(path=path, before=old, after=now))
        except BaseException as exc:
            check["changed"].append(dict(path=path, error=err(exc)))
    for path in sorted(NEGATIVE_PATHS):
        clock()
        try:
            now = observed_metadata(path)
            check["checked_negative"] += 1
            check["changed"].append(dict(path=path, unexpectedly_present=now))
        except FileNotFoundError:
            check["checked_negative"] += 1
        except BaseException as exc:
            check["changed"].append(dict(path=path, error=err(exc)))
    need(check["checked_positive"] == check["positive_expected"]
         and check["checked_negative"] == check["negative_expected"]
         and not check["changed"], "all_current_metadata_and_missing_paths_final_check")
    check["complete"] = True


try:
    run()
except BaseException as exc:
    RESULT["first_error"] = err(exc)
finally:
    PHASE = "final"
    RESULT["work_complete"] = WORK_COMPLETE
    RESULT["final_errors"] = []
    for check in ((final_metadata,) if OBSERVATION_STARTED else ()):
        try:
            check()
        except BaseException as exc:
            RESULT["final_errors"].append(err(exc))
            if RESULT["first_error"] is None:
                RESULT["first_error"] = err(exc)
    if OBSERVATION_STARTED:
        try:
            RESULT["capacity_after"] = capacity()
            text, pin = small_proc("/proc/meminfo", 16384)
            RESULT["meminfo_after"] = dict(raw=text, pin=pin)
        except BaseException as exc:
            RESULT["final_errors"].append(err(exc))
            if RESULT["first_error"] is None:
                RESULT["first_error"] = err(exc)
    RESULT["limits"] = LIMITS
    RESULT["IO"] = IO
    RESULT["elapsed_seconds"] = time.monotonic()-START
    RESULT["observation_complete"] = bool(
        WORK_COMPLETE and RESULT["first_error"] is None
        and RESULT.get("final_metadata", {}).get("complete") is True
        and not RESULT["final_errors"] and not IO["close_errors"]
        and RESULT["elapsed_seconds"] < LIMITS["final_seconds"])
    if RESULT["elapsed_seconds"] >= LIMITS["final_seconds"] or IO["close_errors"]:
        if RESULT["first_error"] is None:
            RESULT["first_error"] = {"type": "Finalization", "message": "deadline_or_close_failure"}
    out = (json.dumps(RESULT, sort_keys=True, ensure_ascii=True, separators=(",", ":"),
                      allow_nan=False)+"\n").encode("ascii")
    if len(out) > LIMITS["stdout_bytes"]:
        out = (json.dumps(dict(schema=RESULT["schema"], observation_complete=False,
            qualification_ready=None, first_error="stdout_cap", IO=IO,
            input_pin=RESULT.get("input_pin")), sort_keys=True, separators=(",", ":"))+"\n").encode("ascii")
        RESULT["observation_complete"] = False
    if sys.stdout.buffer.write(out) != len(out):
        RESULT["observation_complete"] = False
        RESULT["first_error"] = dict(type="Output", message="short_stdout_write")
    sys.stdout.buffer.flush()
raise SystemExit(0 if RESULT["observation_complete"] and RESULT["first_error"] is None else 1)
