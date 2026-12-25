"""SOURCE ONLY: exact provider startup-role observation, never model admission."""
import sys
import time
START = time.monotonic()
def module_row(module):
    if module is None:
        return {"present": False}
    d = vars(module)
    spec = d.get("__spec__")
    return {"present": True, "file": d.get("__file__"), "cached": d.get("__cached__"),
            "spec_origin": getattr(spec, "origin", None),
            "loader_type": type(d.get("__loader__")).__module__ + "." +
                           type(d.get("__loader__")).__qualname__}


ENTRY = {name: module_row(sys.modules.get(name)) for name in ("site", "sitecustomize")}
import base64
import hashlib
import json
import os
from pathlib import Path
import stat

ROOT_NAME = "ndu_startup_role_probe_v3"
PYTHON_SHA = "dc9c6efba6e3583b8a2570140928b5278d8d39858dfcfe3792ca39daba7e045f"
TARGET = "/etc/python3.13/sitecustomize.py"
ORIGIN = "/usr/lib/python3.13/sitecustomize.py"
PACKAGES = ("libpython3.13-minimal", "libpython3.13-stdlib",
            "python3.13-minimal", "python3.13")
BASE_PATHS = {ORIGIN, TARGET, "/usr/lib/python3.13/site.py", "/etc/os-release",
              "/usr/lib/os-release", "/usr/bin/python3", "/usr/bin/python3.13",
              "/var/lib/dpkg/status", "/etc/alternatives/python3",
              "/var/lib/dpkg/alternatives/python3"}
INFO_PATHS = {"/var/lib/dpkg/info/" + name + arch + "." + suffix
              for name in PACKAGES for arch in ("", ":amd64")
              for suffix in ("list", "md5sums", "conffiles")}
ALLOWED = BASE_PATHS | INFO_PATHS
MAX_READ, MAX_OUTPUT = 24 << 20, 2 << 20
DEADLINE = START + 35.0
READ_BYTES = 0
NODE_ROWS = []


class InitiallyMissing(FileNotFoundError):
    pass


def require(ok, rule):
    if not ok:
        raise ValueError(rule)


def tick():
    require(time.monotonic() < DEADLINE, "startup_observation_deadline")


def stat_row(s):
    return {name: getattr(s, "st_" + name) for name in
            ("dev", "ino", "mode", "uid", "gid", "nlink", "size", "mtime_ns", "ctime_ns")}


def parent_fd(path):
    require(path in ALLOWED and path.startswith("/"), "exact_declared_read_path")
    parts = Path(path).parts
    fd = os.open("/", os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    chain = []
    try:
        root_stat = os.fstat(fd)
        require(root_stat.st_uid == 0 and not root_stat.st_mode & 0o022, "readonly_root_parent")
        chain.append({"path": "/", "stat": stat_row(root_stat)})
        for i, part in enumerate(parts[1:-1], 1):
            tick()
            child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            st = os.fstat(child)
            if not (stat.S_ISDIR(st.st_mode) and st.st_uid == 0 and not st.st_mode & 0o022):
                os.close(child)
                raise ValueError("readonly_root_owned_parent")
            os.close(fd)
            fd = child
            chain.append({"path": "/" + "/".join(parts[1:i + 1]), "stat": stat_row(st)})
        return fd, parts[-1], chain
    except BaseException:
        os.close(fd)
        raise


def inspect_node(path, cap):
    global READ_BYTES
    tick()
    fd, leaf, parents = parent_fd(path)
    try:
        try:
            before = os.stat(leaf, dir_fd=fd, follow_symlinks=False)
        except FileNotFoundError as exc:
            raise InitiallyMissing(str(exc)) from exc
        row = {"path": path, "parents": parents, "stat": stat_row(before)}
        NODE_ROWS.append(row)
        require(before.st_uid == 0, "root_owned_node")
        if stat.S_ISLNK(before.st_mode):
            row["kind"] = "symlink"
            row["link_text"] = os.readlink(leaf, dir_fd=fd)
            after = os.stat(leaf, dir_fd=fd, follow_symlinks=False)
            require(stat_row(before) == stat_row(after), "link_unchanged_during_read")
            tick()
            return row, None
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, "ordinary_single_link_file")
        require(not before.st_mode & 0o022, "readonly_provider_file")
        require(before.st_size <= cap, "declared_file_size_cap")
        require(READ_BYTES + before.st_size <= MAX_READ, "total_read_cap")
        handle = os.open(leaf, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
        try:
            require(stat_row(os.fstat(handle)) == stat_row(before), "file_descriptor_identity")
            chunks, size = [], 0
            while size < before.st_size:
                tick()
                block = os.read(handle, min(65536, before.st_size - size))
                if not block:
                    break
                size += len(block)
                READ_BYTES += len(block)
                require(size <= cap and READ_BYTES <= MAX_READ, "total_read_cap")
                chunks.append(block)
            require(stat_row(os.fstat(handle)) == stat_row(before), "open_file_unchanged")
        finally:
            os.close(handle)
        require(stat_row(os.stat(leaf, dir_fd=fd, follow_symlinks=False)) == stat_row(before),
                "path_unchanged_during_read")
        raw = b"".join(chunks)
        require(len(raw) == before.st_size, "complete_file_bytes")
        row.update(kind="file", bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
        tick()
        return row, raw
    finally:
        os.close(fd)


def exact_role(origin, nodes, cap, retain):
    current, visited, rows = origin, set(), []
    for _ in range(len(nodes)):
        require(current in nodes and current not in visited, "bounded_declared_link_chain")
        visited.add(current)
        row, raw = inspect_node(current, cap)
        rows.append(row)
        if raw is not None:
            rechecked = []
            for prior in rows[:-1]:
                after, no_bytes = inspect_node(prior["path"], 0)
                require(no_bytes is None and after == prior, "link_chain_unchanged_through_target")
                rechecked.append(after)
            result = {"origin": origin, "resolved": current, "nodes": rows,
                      "link_recheck_after_target": rechecked}
            if retain:
                result["content_base64"] = base64.b64encode(raw).decode("ascii")
            return result
        text = row["link_text"]
        current = os.path.normpath(text if text.startswith("/") else
                                   os.path.join(os.path.dirname(current), text))
    raise ValueError("link_chain_not_resolved")


def optional_file(path, cap):
    try:
        row, raw = inspect_node(path, cap)
        require(raw is not None, "metadata_file_no_link")
        return row, raw
    except InitiallyMissing as exc:
        return {"path": path, "missing": True, "error": str(exc)[:512]}, None


def write_new(path, value):
    raw = (json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False,
                      separators=(",", ":")) + "\n").encode()
    require(len(raw) <= MAX_OUTPUT, "bounded_result_json")
    with path.open("xb") as f:
        require(f.write(raw) == len(raw), "complete_result_write")
        f.flush()
        os.fsync(f.fileno())
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def collect(result):
    role_plan = ["sitecustomize", "site", "os_release", "package_status"]
    role_plan += sorted(INFO_PATHS)
    role_plan += ["alternatives_db", "python"]
    result.update({"entry_modules": ENTRY, "python": sys.version, "executable": sys.executable,
                   "prefix": sys.prefix, "base_prefix": sys.base_prefix, "sys_path": list(sys.path),
                   "flags": {k: getattr(sys.flags, k) for k in
                             ("isolated", "no_site", "no_user_site", "dont_write_bytecode", "optimize")},
                   "uname": list(os.uname()), "roles": {}, "metadata": {}, "read_bytes": 0,
                   "declared_role_plan": role_plan, "role_observations": [],
                   "official_target_provenance_verified": False, "startup_admission_granted": False})
    require(len(role_plan) == 30 and len(set(role_plan)) == 30, "thirty_unique_role_slots")
    require(sys.version_info[:3] == (3, 13, 18) and sys.implementation.name == "cpython",
            "same_python_version")
    require(sys.flags.isolated and sys.flags.dont_write_bytecode and not sys.flags.no_site,
            "same_isolated_site_enabled_startup")
    require(sys.executable == "/usr/bin/python3", "fixed_interpreter_spelling")
    first_error = None

    def attempt(name, callback):
        nonlocal first_error
        begin_node, begin_bytes = len(NODE_ROWS), READ_BYTES
        row = {"role": name, "status": "failed", "node_start": begin_node}
        result["role_observations"].append(row)
        try:
            tick()
            missing = callback()
            tick()
            row["status"] = "missing" if missing else "observed"
        except Exception as exc:
            row["error"] = {"type": type(exc).__name__, "message": str(exc)[:4096]}
            if first_error is None:
                first_error = exc
                result["first_role_failure"] = {"role": name, **row["error"]}
            if isinstance(exc, ValueError) and str(exc) in ("startup_observation_deadline", "total_read_cap"):
                raise
        finally:
            row.update(node_end=len(NODE_ROWS), body_bytes=READ_BYTES - begin_bytes)
            result["read_bytes"] = READ_BYTES

    def required_role(name, origin, nodes, cap, retain):
        item = exact_role(origin, nodes, cap, retain)
        result["roles"][name] = item
        if name == "sitecustomize":
            require(item["resolved"] == TARGET, "same_target_path")
        elif name == "python":
            require(item["nodes"][-1]["bytes"] == 6536120 and
                    item["nodes"][-1]["sha256"] == PYTHON_SHA, "same_provider_binary")
        return False

    def package_status():
        row, raw = optional_file("/var/lib/dpkg/status", 8 << 20)
        item = {"observation": row, "selected": []}
        result["metadata"]["status"] = item
        if raw is not None:
            for paragraph in raw.decode("utf-8", errors="strict").split("\n\n"):
                fields = dict(line.split(": ", 1) for line in paragraph.splitlines()
                              if line and not line[0].isspace() and ": " in line)
                if fields.get("Package") in PACKAGES:
                    item["selected"].append({"package": fields["Package"], "raw_paragraph": paragraph})
            require(len(item["selected"]) <= 8, "bounded_python_package_status")
        return raw is None

    matches = {ORIGIN, TARGET, "/usr/lib/python3.13/site.py", "/usr/bin/python3.13"}

    def package_info(path):
        row, raw = optional_file(path, 1 << 20)
        result["metadata"][path] = row
        if raw is not None:
            lines = raw.decode("utf-8", errors="strict").splitlines()
            selected = [line for line in lines
                        if any(word.lstrip("/") in {m.lstrip("/") for m in matches}
                               for word in line.split())]
            row["matching_line_count"] = len(selected)
            require(len(selected) <= 16, "bounded_exact_owner_lines")
            row["matching_lines"] = selected
        return raw is None

    def alternatives_db():
        path = "/var/lib/dpkg/alternatives/python3"
        row, raw = optional_file(path, 65536)
        result["metadata"][path] = row
        if raw is not None:
            row["content_base64"] = base64.b64encode(raw).decode("ascii")
        return raw is None

    attempt("sitecustomize", lambda: required_role("sitecustomize", ORIGIN, {ORIGIN, TARGET}, 65536, True))
    attempt("site", lambda: required_role("site", "/usr/lib/python3.13/site.py",
                                         {"/usr/lib/python3.13/site.py"}, 131072, True))
    attempt("os_release", lambda: required_role("os_release", "/etc/os-release",
                                               {"/etc/os-release", "/usr/lib/os-release"}, 16384, True))
    attempt("package_status", package_status)
    for path in sorted(INFO_PATHS):
        attempt(path, lambda path=path: package_info(path))
    attempt("alternatives_db", alternatives_db)
    attempt("python", lambda: required_role("python", "/usr/bin/python3",
                    {"/usr/bin/python3", "/etc/alternatives/python3", "/usr/bin/python3.13"}, 16 << 20, False))
    tick()
    if first_error is not None:
        raise first_error
    return result


def main():
    global DEADLINE
    child = len(sys.argv) == 3 and sys.argv[1] == "--startup-child"
    if not child:
        require(len(sys.argv) == 1, "fixed_bootstrap_arguments")
        root = Path.cwd() / ROOT_NAME
        root.mkdir(mode=0o700, exist_ok=False)
        cache = root / "pycache"
        cache.mkdir(mode=0o700, exist_ok=False)
        os.execv("/usr/bin/python3", ["/usr/bin/python3", "-I", "-B", "-X",
                 "pycache_prefix=" + str(cache), str(Path(__file__).resolve()),
                 "--startup-child", repr(START)])
    provider_start = float(sys.argv[2])
    require(0 <= START - provider_start < 35.0, "shared_provider_start_clock")
    DEADLINE = provider_start + 35.0
    root = Path.cwd() / ROOT_NAME
    result = {"schema": "hepta.omni.startup-role.observation.v1", "collection_complete": False,
              "provenance_verified": False, "production_admission": False, "science_executed": False}
    exit_code = 1
    try:
        result["observations"] = {}
        collect(result["observations"])
        require(not list((root / "pycache").rglob("*")), "fresh_pycache_remains_empty")
        tick()
        result["collection_complete"] = True
        exit_code = 0
    except BaseException as exc:
        result["failure"] = {"type": type(exc).__name__, "message": str(exc)[:4096]}
    observations = result.get("observations", {})
    observations["read_bytes"] = READ_BYTES
    rows = observations.get("role_observations", [])
    plan = observations.get("declared_role_plan", [])
    observations["role_counts"] = {state: sum(row["status"] == state for row in rows)
                                   for state in ("observed", "missing", "failed")}
    observations["not_attempted_roles"] = [name for name in plan if name not in {row["role"] for row in rows}]
    observations["all_declared_roles_attempted"] = len(rows) == 30 and not observations["not_attempted_roles"]
    result["node_observations"] = NODE_ROWS
    result["read_bytes"] = READ_BYTES
    result["startup_side_effects_fully_measured"] = False
    result["elapsed_seconds"] = time.monotonic() - provider_start
    try:
        info = write_new(Path.cwd() / "startup_roles.json", result)
        tick()
        summary = {"schema": "hepta.omni.startup-role.summary.v1", "exit_code": exit_code,
                   "collection_complete": result["collection_complete"], "artifact": info,
                   "provenance_verified": False, "candidate_model_calls": 0, "dependency_installs": 0,
                   "candidate_network_calls": 0, "startup_side_effects_fully_measured": False, "provider_package_files_written": 0,
                   "actual_OS_exit_requires_provider_terminal": True}
        write_new(Path.cwd() / "startup_summary.json", summary)
        tick()
        print(json.dumps(summary, sort_keys=True, separators=(",", ":")), flush=True)
    except BaseException as exc:
        exit_code = 1
        print(json.dumps({"collection_complete": False, "artifact_failure":
                          type(exc).__name__ + ":" + str(exc)[:2048]}), file=sys.stderr, flush=True)
    raise SystemExit(exit_code)


if __name__ == "__main__":
    main()
