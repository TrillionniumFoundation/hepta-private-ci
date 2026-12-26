"""One fixed desktop dependency observation; no compiler, model, import of
third-party packages, filesystem mutation, transfer, directory scan or network.
Content matches and new-host metadata are separate observations, not admission.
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
LIMITS = dict(work_seconds=100, final_seconds=115, stdin_bytes=196608,
              returned_bytes=1073741824, requested_bytes=1073741824,
              read_calls=16384, open_attempts=16384, metadata_calls=32768,
              max_depth=20, stdout_bytes=524288, per_file_extra=1048576)
IO = dict(open_attempts=0, close_calls=0, read_calls=0, requested_bytes=0,
          returned_bytes=0, metadata_calls=0, readlink_calls=0, statvfs_calls=0,
          close_errors=[])
RESULT = dict(schema="hepta.minilm13.desktop-dependency-inventory.v1",
              observation_complete=False, qualification_ready=None,
              first_error=None, hash_files={}, metadata_only={}, root_presence={},
              application_file_writes=0, directory_enumerations=0,
              compiler_invocations=0, model_invocations=0,
              third_party_imports=0, application_network_requests=0)
FINAL_STAMPS = {}


class Fatal(Exception):
    pass


def need(ok, text):
    if not ok:
        raise Fatal(text)


def clock():
    need(time.monotonic()-START < LIMITS["work_seconds"], "observation_work_deadline")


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
    need(len(sys.argv) == 3 and sys.argv[1].isdigit() and len(sys.argv[2]) == 64,
         "fixed_input_length_and_SHA")
    need(sys.flags.isolated == sys.flags.no_site == sys.flags.dont_write_bytecode == 1,
         "isolated_observer")
    n = int(sys.argv[1])
    need(n <= LIMITS["stdin_bytes"], "stdin_cap")
    raw = sys.stdin.buffer.read(n + 1)
    need(len(raw) == n and hashlib.sha256(raw).hexdigest() == sys.argv[2], "Root_fixed_stdin")
    spec = decode(raw)
    need(spec["schema"] == "hepta.minilm13.desktop-dependency-inventory-input.v1"
         and spec["selected_host"] == "desktop" and spec["no_science_or_transfer"] is True,
         "fixed_desktop_scope")
    u = os.uname()
    need(u.nodename == spec["expected_hostname"] and u.machine == spec["expected_machine"]
         and list(sys.version_info[:2]) == spec["expected_python_minor"], "observed_host_and_interpreter")
    RESULT["identity"] = dict(host_alias="desktop", hostname=u.nodename, kernel=u.release,
        machine=u.machine, uid=os.getuid(), gid=os.getgid(), python_executable=sys.executable,
        python_version=sys.version, at_unix_ms=time.time_ns()//1000000)
    RESULT["input_pin"] = dict(bytes=n, sha256=sys.argv[2])
    profile, tool = pinned_document(spec["original_compiler_profile"]), pinned_document(spec["original_tool_plan"])
    expected = {p: dict(v["pin"]) for p, v in profile["objects"].items()}
    need(len(expected) == 97 and profile["bytes"] == 637943421
         and sum(v["bytes"] for v in expected.values()) == 637943421,
         "original_complete_97_profile")
    for row in tool["manifests"]+tool["fixed"]:
        p, pin = row["path"], row["pin"]
        need(p not in expected or expected[p] == pin, "one_expected_tool_identity")
        expected[p] = dict(pin)
    need(len(expected) == 104, "97_plus_five_manifests_plus_two_tools")
    for row in spec["additional_fixed_hash_files"]:
        need(row["path"] not in expected, "unique_fixed_sample_path")
        expected[row["path"]] = dict(row["expected"])
    need(len(expected) == 116 and sum(v["bytes"] for v in expected.values()) == 653517966,
         "fixed_116_read_set")
    for p, pin in expected.items():
        parts(p)
        pin_ok(pin)
    need(len(spec["expected_runtime_metadata_only"]) == 182
         and len(spec["expected_model_metadata_only"]) == 7
         and len(spec["known_roots"]) == 15
         and spec["packages_to_inspect"] == ["numpy", "onnxruntime", "tokenizers"],
         "fixed_metadata_only_scope")
    RESULT["capacity_before"] = capacity()
    text, pin = small_proc("/proc/meminfo", 16384)
    RESULT["meminfo_before"] = dict(raw=text, pin=pin)
    for row in spec["known_roots"]:
        RESULT["root_presence"][row["path"]] = presence(row["path"], role=row["role"])
    for path, pin in sorted(expected.items()):
        hash_file(path, pin)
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
    RESULT["final_metadata"] = dict(checked=0, changed=[])
    for path, old in sorted(FINAL_STAMPS.items()):
        try:
            now = observed_metadata(path)
            RESULT["final_metadata"]["checked"] += 1
            same = now == old
            if old["kind"] == now["kind"] == "directory":
                same = (now["metadata"][:5] == old["metadata"][:5]
                        and now["parent_identity"] == old["parent_identity"])
            if not same:
                RESULT["final_metadata"]["changed"].append(dict(path=path, before=old, after=now))
        except Fatal:
            raise
        except BaseException as exc:
            RESULT["final_metadata"]["changed"].append(dict(path=path, error=err(exc)))
    RESULT["capacity_after"] = capacity()
    text, pin = small_proc("/proc/meminfo", 16384)
    RESULT["meminfo_after"] = dict(raw=text, pin=pin)
    statuses = {}
    for row in RESULT["hash_files"].values():
        statuses[row["status"]] = statuses.get(row["status"], 0)+1
    RESULT["content_summary"] = dict(statuses=statuses,
        expected_bytes=sum(x["bytes"] for x in expected.values()),
        exact_matches=sum(x["matches"] is True for x in RESULT["hash_files"].values()),
        original_required_bytes_for_nonmatching_or_unknown=sum(
            expected[p]["bytes"] for p, x in RESULT["hash_files"].items() if x["matches"] is not True),
        meaning="Original required bytes at these paths; not minimal cross-host transfer bytes or a migration choice")
    RESULT["source_and_cache_samples_are_complete_inventory"] = False
    RESULT["directory_child_contents_frozen"] = False
    RESULT["negative_path_observations_are_time_local"] = True
    RESULT["numeric_epoch_accepted"] = False
    RESULT["metadata_equivalence_to_ROG_required"] = False
    RESULT["atomic_snapshot"] = False
    RESULT["resource_reservation"] = False
    need(not RESULT["final_metadata"]["changed"] and not IO["close_errors"],
         "stable_observation_paths_and_explicit_close")
    clock()
    RESULT["observation_complete"] = True


try:
    run()
except BaseException as exc:
    RESULT["first_error"] = err(exc)
finally:
    RESULT["limits"] = LIMITS
    RESULT["IO"] = IO
    RESULT["elapsed_seconds"] = time.monotonic()-START
    if RESULT["elapsed_seconds"] >= LIMITS["final_seconds"] or IO["close_errors"]:
        RESULT["observation_complete"] = False
        if RESULT["first_error"] is None:
            RESULT["first_error"] = {"type": "Finalization", "message": "deadline_or_close_failure"}
    out = (json.dumps(RESULT, sort_keys=True, ensure_ascii=True, separators=(",", ":"),
                      allow_nan=False)+"\n").encode("ascii")
    if len(out) > LIMITS["stdout_bytes"]:
        out = (json.dumps(dict(schema=RESULT["schema"], observation_complete=False,
            qualification_ready=None, first_error="stdout_cap", IO=IO,
            input_pin=RESULT.get("input_pin")), sort_keys=True, separators=(",", ":"))+"\n").encode("ascii")
        RESULT["observation_complete"] = False
    sys.stdout.buffer.write(out)
    sys.stdout.buffer.flush()
raise SystemExit(0 if RESULT["observation_complete"] and RESULT["first_error"] is None else 1)
