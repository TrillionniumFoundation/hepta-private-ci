"""Bounded read-only capacity probe for two configured Linux operator aliases.
No model, compiler, subprocess, account refresh, network call or filesystem write.
A completed observation is not workload admission or a resource reservation.
"""
import hashlib
import json
import os
import re
import stat
import sys
import time

START = time.monotonic()
LIMITS = dict(work_seconds=20, final_seconds=25, opens=128, reads=512,
              requested_bytes=4194304, returned_bytes=1048576,
              stats=256, capacity_paths=6, cgroup_levels=8, stdout_bytes=131072)
IO = dict(opens=0, closes=0, reads=0, requested_bytes=0, returned_bytes=0,
          stats=0, statvfs=0, close_errors=[])
HOSTS = {"ai395": "ai395", "desktop": "qian-qi"}
QUAL_ROOT = "/home/qian-qi/.cache/ndu-mm384-282018-v2"
DEPLOY = "/home/qian-qi/.cache/ndu-minilm-english-runtime-282018167c22-v2"
OBS_ROOT = "/home/qian-qi/.cache/ndu-minilm-runtime-observation-282018167c22-v4"
RUST = "/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu"
FIXED_PATHS = (
    "/usr/bin/python3", "/usr/bin/python3.14", "/usr/bin/git",
    "/usr/bin/x86_64-linux-gnu-gcc-13", "/usr/bin/x86_64-linux-gnu-ld.bfd",
    "/usr/libexec/gcc/x86_64-linux-gnu/13/cc1",
    RUST, RUST + "/bin/rustc", RUST + "/bin/cargo",
    QUAL_ROOT, QUAL_ROOT + "/source_v1", QUAL_ROOT + "/checkout_v1",
    QUAL_ROOT + "/cargo_home", DEPLOY, DEPLOY + "/venv_v1",
    DEPLOY + "/venv_v1/bin/python", DEPLOY + "/venv_v1/lib/python3.14/site-packages",
    DEPLOY + "/model_v2", OBS_ROOT,
    OBS_ROOT + "/run_v1/numeric/NUMERIC_BINDING.candidate.json",
)
CG_FILES = ("memory.max", "memory.high", "memory.current", "memory.swap.max",
            "memory.swap.current", "memory.events", "pids.max", "pids.current",
            "cpu.max", "cgroup.controllers")


def need(ok, why):
    if not ok:
        raise ValueError(why)


def clock():
    need(time.monotonic() - START < LIMITS["work_seconds"], "probe_work_deadline")


def error(exc):
    return {"type": type(exc).__name__, "message": str(exc)[:240]}


def metadata(s):
    return {"dev": s.st_dev, "ino": s.st_ino, "mode": s.st_mode,
            "uid": s.st_uid, "gid": s.st_gid, "nlink": s.st_nlink,
            "bytes": s.st_size, "mtime_ns": s.st_mtime_ns, "ctime_ns": s.st_ctime_ns}


def lstat(path):
    clock()
    need(IO["stats"] < LIMITS["stats"], "stat_cap")
    IO["stats"] += 1
    return os.lstat(path)


def read_small(path, cap):
    clock()
    need(IO["opens"] < LIMITS["opens"] and 0 < cap <= 131072, "read_open_cap")
    IO["opens"] += 1
    fd, primary, parts, total = None, None, [], 0
    try:
        fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
        need(stat.S_ISREG(os.fstat(fd).st_mode), "regular_proc_or_cgroup_file")
        while True:
            clock()
            n = min(4096, cap + 1 - total)
            need(0 < n and IO["reads"] < LIMITS["reads"]
                 and IO["requested_bytes"] + n <= LIMITS["requested_bytes"], "read_caps")
            IO["reads"] += 1
            IO["requested_bytes"] += n
            raw = os.read(fd, n)
            total += len(raw)
            IO["returned_bytes"] += len(raw)
            need(total <= cap and IO["returned_bytes"] <= LIMITS["returned_bytes"], "whole_small_read_cap")
            if not raw:
                break
            parts.append(raw)
    except BaseException as exc:
        primary = exc
    finally:
        if fd is not None:
            try:
                os.close(fd)
                IO["closes"] += 1
            except BaseException as exc:
                IO["close_errors"].append(error(exc))
                if primary is None:
                    primary = exc
    if primary is not None:
        raise primary
    raw = b"".join(parts)
    return raw.decode("utf-8", errors="strict"), {"bytes": total, "sha256": hashlib.sha256(raw).hexdigest()}


def observe_read(path, cap):
    try:
        text, pin = read_small(path, cap)
        return {"path": path, "text": text, "pin": pin, "error": None}
    except BaseException as exc:
        return {"path": path, "text": None, "pin": None, "error": error(exc)}


def memory():
    row = observe_read("/proc/meminfo", 16384)
    selected = {}
    if row["text"] is not None:
        for line in row["text"].splitlines():
            key, _, rest = line.partition(":")
            if key in ("MemTotal", "MemFree", "MemAvailable", "Buffers", "Cached",
                       "SReclaimable", "Shmem", "SwapTotal", "SwapFree"):
                fields = rest.split()
                need(len(fields) == 2 and fields[0].isdigit() and fields[1] == "kB",
                     "memory_kib_unit")
                selected[key] = int(fields[0]) * 1024
    return {"path": row["path"], "raw_pin": row["pin"], "values_bytes": selected, "error": row["error"]}


def unescape_mount(value):
    return re.sub(r"\\([0-7]{3})", lambda m: chr(int(m.group(1), 8)), value)


def mount_table():
    row = observe_read("/proc/self/mountinfo", 131072)
    out = []
    if row["text"] is not None:
        lines = row["text"].splitlines()
        need(len(lines) <= 512, "mount_record_cap")
        for line in lines:
            before, sep, after = line.partition(" - ")
            a, b = before.split(), after.split()
            need(sep and len(a) >= 6 and len(b) >= 3, "mountinfo_shape")
            flags = sorted(set(a[5].split(",")) & {"ro", "rw", "noexec", "nosuid", "nodev", "relatime"})
            out.append({"mount_id": int(a[0]), "parent_id": int(a[1]), "device": a[2],
                        "root": unescape_mount(a[3]), "mountpoint": unescape_mount(a[4]),
                        "flags": flags, "fstype": b[0]})
    return out, {"path": row["path"], "raw_pin": row["pin"], "error": row["error"],
                 "source_and_super_options_not_exported": True}


def presence(path):
    try:
        st = lstat(path)
        return {"path": path, "exists": True, "metadata": metadata(st),
                "kind": "directory" if stat.S_ISDIR(st.st_mode) else
                        "regular" if stat.S_ISREG(st.st_mode) else
                        "symlink" if stat.S_ISLNK(st.st_mode) else "other",
                "full_pin_verified": False}
    except FileNotFoundError:
        return {"path": path, "exists": False, "full_pin_verified": False}
    except BaseException as exc:
        return {"path": path, "exists": None, "error": error(exc), "full_pin_verified": False}


def capacity(path, mounts):
    fd = None
    row = {"path": path, "observed": False}
    try:
        clock()
        st = lstat(path)
        need(stat.S_ISDIR(st.st_mode), "capacity_ordinary_directory")
        need(IO["opens"] < LIMITS["opens"], "capacity_open_cap")
        IO["opens"] += 1
        fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_DIRECTORY | os.O_NOFOLLOW)
        held = os.fstat(fd)
        need((st.st_dev, st.st_ino) == (held.st_dev, held.st_ino), "capacity_directory_identity")
        IO["statvfs"] += 1
        v = os.fstatvfs(fd)
        selected = [m for m in mounts if path == m["mountpoint"] or
                    path.startswith(m["mountpoint"].rstrip("/") + "/")]
        selected.sort(key=lambda m: len(m["mountpoint"]), reverse=True)
        row.update(observed=True, metadata=metadata(held), available_bytes=v.f_bavail*v.f_frsize,
                   free_bytes=v.f_bfree*v.f_frsize, total_bytes=v.f_blocks*v.f_frsize,
                   available_inodes=v.f_favail, free_inodes=v.f_ffree, flags=v.f_flag,
                   selected_mount=selected[0] if selected else None,
                   at_least_original_12GiB_floor=v.f_bavail*v.f_frsize >= 12884901888,
                   at_least_prep_initial_floor_and_512MiB=v.f_bavail*v.f_frsize >= 13421772800,
                   at_least_12GiB_root_plus_12GiB_floor=v.f_bavail*v.f_frsize >= 25769803776)
    except BaseException as exc:
        row["error"] = error(exc)
    finally:
        if fd is not None:
            try:
                os.close(fd)
                IO["closes"] += 1
            except BaseException as exc:
                IO["close_errors"].append(error(exc))
                row["error"] = error(exc)
                row["observed"] = False
    return row


def cgroups(mounts):
    row = observe_read("/proc/self/cgroup", 16384)
    out = {"membership_raw_pin": row["pin"], "membership": row["text"], "error": row["error"],
           "scope": "this observation H process and visible ancestors; not a future scientific H",
           "v2_levels": [], "ancestor_chain_complete": False, "limiting_observed_headroom": None,
           "limiting_visible_ancestor_headroom_excluding_this_H": None}
    if row["text"] is None:
        return out
    unified = [s[3:] for s in row["text"].splitlines() if s.startswith("0::")]
    candidates = [m for m in mounts if m["fstype"] == "cgroup2" and m["mountpoint"] == "/sys/fs/cgroup"]
    if len(unified) != 1 or len(candidates) != 1:
        out["mapping_status"] = "no_unique_supported_cgroup2_mount"
        return out
    member, mount = unified[0], candidates[0]
    root = mount["root"]
    if not (member == root or member.startswith(root.rstrip("/") + "/")):
        out["mapping_status"] = "membership_not_mappable_to_visible_mount_root"
        return out
    relative = member[len(root):].lstrip("/")
    if any(p in (".", "..") or not p for p in relative.split("/")) and relative:
        out["mapping_status"] = "unsafe_membership_components"
        return out
    base = mount["mountpoint"]
    current = base + ("/" + relative if relative else "")
    remaining = []
    ancestor_remaining = []
    for level in range(LIMITS["cgroup_levels"]):
        fields = {}
        for name in CG_FILES:
            fields[name] = observe_read(current + "/" + name, 1024)
        item = {"path": current, "is_current_H_scope": level == 0, "files": fields,
                "memory_limit_minus_current": None}
        a, b = fields["memory.max"]["text"], fields["memory.current"]["text"]
        if a is not None and b is not None and a.strip().isdigit() and b.strip().isdigit():
            item["memory_limit_minus_current"] = max(0, int(a.strip())-int(b.strip()))
            remaining.append(item["memory_limit_minus_current"])
            if level > 0:
                ancestor_remaining.append(item["memory_limit_minus_current"])
        out["v2_levels"].append(item)
        if current == base:
            out["ancestor_chain_complete"] = True
            break
        current = current.rsplit("/", 1)[0]
        need(current == base or current.startswith(base + "/"), "cgroup_parent_confined")
    out["mapping_status"] = "observed"
    out["limiting_observed_headroom"] = min(remaining) if remaining else None
    out["limiting_visible_ancestor_headroom_excluding_this_H"] = (
        min(ancestor_remaining) if ancestor_remaining else None)
    return out


def main():
    result = {"schema": "hepta.minilm13.readonly-capacity.v1", "probe_complete": False,
              "qualification_ready": None, "first_error": None, "mutations": 0,
              "new_models": 0, "compilers": 0, "subprocesses": 0, "network_requests": 0,
              "directory_enumerations": 0, "file_content_pins_verified": False}
    try:
        need(len(sys.argv) == 2 and sys.argv[1] in HOSTS, "fixed_host_alias_argument")
        need(sys.flags.isolated == sys.flags.no_site == sys.flags.dont_write_bytecode == 1,
             "isolated_no_bytecode")
        alias = sys.argv[1]
        u = os.uname()
        result.update(host_alias=alias, at_unix_ms=time.time_ns()//1000000,
                      identity={"hostname": u.nodename, "machine": u.machine, "kernel": u.release,
                                "uid": os.getuid(), "gid": os.getgid(),
                                "python_executable": sys.executable, "python_version": sys.version})
        need(u.nodename == HOSTS[alias] and u.machine == "x86_64", "same_observed_alias_identity")
        result["memory_before"] = memory()
        mounts, record = mount_table()
        result["mountinfo"] = record
        result["shared_filesystem_mount_candidates"] = [
            m for m in mounts if m["fstype"] in ("nfs", "nfs4", "cifs", "9p", "virtiofs", "fuse.sshfs")]
        try:
            operator_home = os.environ.get("HOME")
            need(type(operator_home) is str and operator_home.startswith("/")
                 and len(operator_home) <= 512 and ".." not in operator_home.split("/"),
                 "bounded_operator_HOME_metadata")
            result["operator_home"] = operator_home
            result["operator_home_source"] = "Only HOME from this process environment; not an account database or credential read"
        except BaseException as exc:
            operator_home = None
            result["operator_home_error"] = error(exc)
        paths = ["/", "/tmp", "/dev/shm", "/home/qian-qi/.cache"]
        if operator_home is not None:
            paths += [operator_home, operator_home.rstrip("/") + "/.cache"]
        paths = list(dict.fromkeys(paths))
        need(len(paths) <= LIMITS["capacity_paths"], "fixed_capacity_path_count")
        result["capacity"] = [capacity(p, mounts) for p in paths]
        result["known_original_path_presence"] = [presence(p) for p in FIXED_PATHS]
        result["cgroup"] = cgroups(mounts)
        result["memory_after"] = memory()
        clock()
        result["probe_complete"] = True
    except BaseException as exc:
        result["first_error"] = error(exc)
    result["elapsed_seconds"] = time.monotonic()-START
    result["limits"] = LIMITS
    result["IO"] = IO
    result["resource_reservation"] = False
    result["atomic_snapshot"] = False
    good = result["probe_complete"] and result["first_error"] is None and not IO["close_errors"]
    if result["elapsed_seconds"] >= LIMITS["final_seconds"]:
        good = False
        if result["first_error"] is None:
            result["first_error"] = {"type": "Deadline", "message": "probe_final_deadline"}
    result["probe_complete"] = bool(good)
    raw = (json.dumps(result, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                      allow_nan=False)+"\n").encode("ascii")
    if len(raw) > LIMITS["stdout_bytes"]:
        raw = (json.dumps({"schema": result["schema"], "probe_complete": False,
            "qualification_ready": None, "first_error": "stdout_cap", "IO": IO},
            sort_keys=True, separators=(",", ":"))+"\n").encode("ascii")
        good = False
    sys.stdout.buffer.write(raw)
    sys.stdout.buffer.flush()
    return 0 if good else 1


raise SystemExit(main())
