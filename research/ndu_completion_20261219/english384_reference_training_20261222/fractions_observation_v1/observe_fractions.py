"""One read-only fractions closure observation in the accepted MiniLM interpreter.
No candidate module, Fraction arithmetic, model, fitting, install or file write.
Only stdout is written; Root H0 and full durable output are required for acceptance.
"""
import hashlib
import json
import os
import stat
import sys
import time
import types

PYTHON = "/home/qian-qi/.cache/ndu-minilm-english-runtime-282018167c22-v2/venv_v1/bin/python"
BINDING_PIN = {"bytes":47926,"sha256":"10ad19597036d648b8cfca414bda258329c6842c55dfd26fb2f6ef91d1e3d47c"}
READ_CAP, CALL_CAP, OPEN_CAP = 512 << 20, 8192, 2048
FILE_CAP, FILE_COUNT, MODULE_CAP = 64 << 20, 256, 512
STDIN_CAP, MAP_CAP, STDOUT_CAP = 65536, 1 << 20, 2 << 20
START = time.monotonic()
WORK, FINAL = START + 45, START + 55
IO = {"requested": 0, "returned": 0, "read_calls": 0, "opens": 0, "closes": 0}
CLEANUP = []
R = {"schema": "hepta.english384.fractions-closure-observation.v1",
     "complete": False, "passed": False, "first_error": None, "errors": [],
     "baseline": None, "after_import": None, "final": None,
     "import_attempts": 0, "import_returns": 0, "Fraction_arithmetic_calls": 0,
     "models": 0, "teacher": 0, "fits": 0, "network": 0, "subprocesses": 0,
     "non_stdio_writes": 0, "old_catalog_changed": False,
     "extension_automatically_approved": False, "new_numeric_epoch_qualified": False,
     "all182_files_read": False, "loaded_files_only_hashed": True}


def need(ok, rule):
    if not ok:
        raise ValueError(rule)


def tick(deadline):
    need(time.monotonic() < deadline, "absolute_observer_deadline")


def failure(exc):
    row = {"type": type(exc).__name__, "message": str(exc)[:2000]}
    if R["first_error"] is None:
        R["first_error"] = row
    if len(R["errors"]) < 32:
        R["errors"].append(row)


def unique(pairs):
    out = {}
    for k, v in pairs:
        need(k not in out, "duplicate_JSON_key")
        out[k] = v
    return out


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def stamp(st):
    return [str(x) for x in (st.st_dev, st.st_ino, st.st_mode, st.st_uid, st.st_gid,
                             st.st_nlink, st.st_size, st.st_mtime_ns, st.st_ctime_ns)]


def read_call(fd, n, deadline):
    tick(deadline)
    need(0 < n <= 1 << 20 and IO["read_calls"] < CALL_CAP
         and IO["requested"] + n <= READ_CAP, "reserved_read_cap")
    IO["read_calls"] += 1
    IO["requested"] += n
    raw = os.read(fd, n)
    IO["returned"] += len(raw)
    return raw


def close(fd, primary):
    try:
        os.close(fd)
        IO["closes"] += 1
    except BaseException as exc:
        CLEANUP.append({"type": type(exc).__name__, "message": str(exc)[:1000]})
        if primary is None:
            primary = exc
    return primary


def read_fd_path(path, cap, deadline, regular=True):
    tick(deadline)
    before = os.lstat(path)
    if regular:
        need(stat.S_ISREG(before.st_mode) and 0 < before.st_size <= cap,
             "bounded_regular_observed_file")
    need(IO["opens"] < OPEN_CAP, "explicit_open_cap")
    IO["opens"] += 1
    fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
    primary, chunks, total, digest = None, [], 0, hashlib.sha256()
    try:
        if regular:
            need(stamp(os.fstat(fd)) == stamp(before), "opened_file_identity")
        while True:
            request = min(65536, (before.st_size if regular else cap) - total + 1)
            need(request > 0, "bounded_complete_read")
            raw = read_call(fd, request, deadline)
            total += len(raw)
            need(total <= (before.st_size if regular else cap), "no_growing_or_oversized_file")
            if not raw:
                break
            if regular:
                digest.update(raw)
            else:
                chunks.append(raw)
        if regular:
            need(total == before.st_size and stamp(os.fstat(fd)) == stamp(before)
                 and stamp(os.lstat(path)) == stamp(before), "stable_complete_regular_file")
    except BaseException as exc:
        primary = exc
    primary = close(fd, primary)
    if primary is not None:
        raise primary
    return b"".join(chunks), {"metadata": stamp(before) if regular else None,
        "pin": {"bytes": total, "sha256": digest.hexdigest()} if regular else None}


def permitted(path):
    roots = ("/usr/lib", "/usr/bin", os.path.dirname(os.path.dirname(PYTHON)))
    return any(path == root or path.startswith(root + "/") for root in roots)


def resolve(path):
    need(type(path) is str and path.startswith("/") and len(path) <= 1024
         and "\x00" not in path and not path.endswith(" (deleted)"), "absolute_public_runtime_path")
    real = os.path.realpath(path, strict=True)
    need(permitted(path) and permitted(real), "only_stdlib_and_current_interpreter_runtime")
    links = []
    current = "/"
    for part in path.split("/")[1:]:
        current = os.path.join(current, part)
        st = os.lstat(current)
        if stat.S_ISLNK(st.st_mode):
            target = os.readlink(current)
            need(len(links) < 16 and len(target) <= 1024, "bounded_observed_alias")
            links.append({"path": current, "target": target, "metadata": stamp(st)})
    return real, links


def modules():
    table, out = dict(sys.modules), {}
    need(len(table) <= MODULE_CAP, "bounded_module_table")
    for name, value in sorted(table.items()):
        need(type(name) is str and len(name) <= 256, "module_name")
        need(not (name == "numpy" or name.startswith("numpy.") or name == "onnxruntime"
                  or name.startswith("onnxruntime.") or name == "tokenizers"
                  or name.startswith("tokenizers.") or name == "torch" or name.startswith("torch.")),
             "no_model_or_numerical_package_import")
        if value is None:
            out[name] = {"kind": "none"}
            continue
        need(type(value) is types.ModuleType, "ordinary_stdlib_module")
        attrs = vars(value)
        filename = attrs.get("__file__")
        spec = attrs.get("__spec__")
        origin = None if spec is None else vars(spec).get("origin")
        need(origin is None or type(origin) is str, "plain_origin")
        if filename is None:
            out[name] = {"kind": "non_file", "origin": origin}
        else:
            real, links = resolve(filename)
            out[name] = {"kind": "file", "logical": filename, "file": real,
                         "links": links, "origin": origin}
    return out


def maps(deadline):
    raw, _ = read_fd_path("/proc/self/maps", MAP_CAP, deadline, False)
    text = raw.decode("utf-8", errors="strict")
    lines, files = [], {}
    for line in text.splitlines():
        fields = line.split(maxsplit=5)
        need(len(fields) in (5, 6) and len(lines) < 8192, "bounded_maps_line")
        address, perms, offset, dev, ino = fields[:5]
        row = {"address": address, "permissions": perms, "offset": offset,
               "device": dev, "inode": ino, "logical": None}
        if len(fields) == 6:
            path = fields[5]
            if path.startswith("/"):
                real, links = resolve(path)
                st = os.stat(real, follow_symlinks=False)
                major, minor = (int(x, 16) for x in dev.split(":"))
                need(stat.S_ISREG(st.st_mode) and st.st_ino == int(ino)
                     and os.major(st.st_dev) == major and os.minor(st.st_dev) == minor,
                     "mapped_file_device_inode")
                row.update(logical=path, file=real)
                files.setdefault(real, []).append({"logical": path, "links": links,
                    "permissions": perms, "offset": offset, "device": dev, "inode": ino})
            else:
                need(path.startswith("[") and path.endswith("]"), "known_anonymous_map_kind")
                row["logical"] = path
        lines.append(row)
    return {"pin": pin(raw), "raw_utf8": text, "rows": lines, "files": files}


def snapshot(label, base, deadline):
    need(label not in R or R[label] is None, "one_snapshot_per_phase")
    row = {"complete": False, "modules": {}, "maps": None, "files": {},
           "executable": None, "extra_over_old_catalog": []}
    R[label] = row
    row["modules"] = modules()
    row["maps"] = maps(deadline)
    exe, aliases = resolve(PYTHON)
    row["executable"] = {"logical": PYTHON, "resolved": exe, "links": aliases}
    paths = {v["file"] for v in row["modules"].values() if v["kind"] == "file"}
    paths.update(row["maps"]["files"])
    paths.add(exe)
    need(1 <= len(paths) <= FILE_COUNT, "bounded_observed_runtime_file_union")
    for path in sorted(paths):
        _, obs = read_fd_path(path, FILE_CAP, deadline)
        if path in base:
            need(obs["pin"] == base[path], "unchanged_original_runtime_file_pin")
        else:
            row["extra_over_old_catalog"].append(path)
        row["files"][path] = obs
    need(exe in base and row["files"][exe]["pin"] == base[exe],
         "same_observed_interpreter_full_bytes")
    need(row["modules"] == modules(), "module_table_stable_during_snapshot")
    need(row["maps"]["files"] == maps(deadline)["files"], "mapped_file_set_stable_during_snapshot")
    row["complete"] = True
    return row


def main():
    status = 1
    base = None
    try:
        need(len(sys.argv) == 3 and sys.argv[1] == "--source-sha"
             and len(sys.orig_argv) == 8 and sys.orig_argv[1:5] == ["-I", "-S", "-B", "-c"],
             "fixed_inline_source_request")
        source = sys.orig_argv[5].encode("utf-8")
        need(len(source) <= 32768 and pin(source)["sha256"] == sys.argv[2], "source_full_pin")
        R["source"] = pin(source)
        need(sys.executable == PYTHON and sys.flags.isolated == 1 and sys.flags.no_site == 1
             and sys.flags.dont_write_bytecode == 1 and sys.flags.optimize == 0
             and sys.byteorder == "little", "same_isolated_accepted_interpreter")
        need(sys.path == ["/usr/lib/python314.zip", "/usr/lib/python3.14",
                          "/usr/lib/python3.14/lib-dynload"], "fixed_stdlib_only_import_path")
        pieces, total = [], 0
        while True:
            raw = read_call(0, min(65536, STDIN_CAP - total + 1), WORK)
            total += len(raw)
            need(total <= STDIN_CAP, "bounded_whole_binding_stdin")
            if not raw:
                break
            pieces.append(raw)
        raw = b"".join(pieces)
        need(pin(raw) == BINDING_PIN, "original182_binding_exact_bytes")
        binding = json.loads(raw, object_pairs_hook=unique,
            parse_constant=lambda x: (_ for _ in ()).throw(ValueError("nonfinite_JSON")))
        b = binding["runtime"]
        p = b["python"]
        need(binding["actual"] is True and b["actual"] is True and len(b["files"]) == 182
             and sys.version == p["version"] and sys.executable == p["executable"]
             and sys.prefix == p["prefix"] and sys.exec_prefix == p["exec_prefix"],
             "same_actual_base_binding")
        base = b["files"]
        R["base_binding"] = BINDING_PIN
        R["interpreter"] = dict(p)
        before = snapshot("baseline", base, WORK)
        need("fractions" not in before["modules"], "fresh_fractions_import")
        tick(WORK)
        R["import_attempts"] = 1
        import fractions
        R["import_returns"] = 1
        need(fractions.Fraction.__module__ == "fractions", "original_fraction_type_origin")
        after = snapshot("after_import", base, WORK)
        need(all(after["modules"].get(name) == row for name, row in before["modules"].items()),
             "preexisting_module_origins_unchanged")
        for path, observation in before["files"].items():
            need(after["files"].get(path) == observation, "baseline_file_identity_unchanged")
        R["module_delta"] = {name: row for name, row in after["modules"].items()
                             if name not in before["modules"]}
        R["mapped_file_delta"] = sorted(set(after["maps"]["files"]) -
                                       set(before["maps"]["files"]))
        R["observed_extension"] = {path: after["files"][path]["pin"]
                                  for path in after["extra_over_old_catalog"]}
        R["extension_before_import_identity"] = {
            path: before["files"].get(path) for path in after["extra_over_old_catalog"]}
        final = snapshot("final", base, FINAL)
        need(after["modules"] == final["modules"] and after["files"] == final["files"]
             and after["maps"]["files"] == final["maps"]["files"]
             and after["executable"] == final["executable"], "after_import_full_second_observation")
        need(not CLEANUP and IO["opens"] == IO["closes"], "all_read_descriptors_closed")
        R["complete"] = R["passed"] = True
        status = 0
    except BaseException as exc:
        failure(exc)
    R["io"] = dict(IO)
    R["cleanup_errors"] = list(CLEANUP)
    R["elapsed_seconds"] = time.monotonic() - START
    if CLEANUP or IO["opens"] != IO["closes"]:
        R["complete"] = R["passed"] = False
        status = 1
    try:
        tick(FINAL)
        raw = json.dumps(R, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                         allow_nan=False).encode("ascii") + b"\n"
        need(len(raw) <= STDOUT_CAP, "bounded_full_stdout_record")
        cursor = 0
        while cursor < len(raw):
            tick(FINAL)
            n = os.write(1, raw[cursor:cursor + 65536])
            need(0 < n <= min(65536, len(raw) - cursor), "stdout_write_progress")
            cursor += n
        sys.stdout.flush()
    except BaseException as exc:
        status = 1
        failure(exc)
        try:
            fallback = json.dumps({"schema": R["schema"], "passed": False,
                "complete": False, "first_error": R["first_error"],
                "output_error": {"type": type(exc).__name__, "message": str(exc)[:1000]},
                "import_attempts": R["import_attempts"], "import_returns": R["import_returns"],
                "io": dict(IO), "cleanup_errors": list(CLEANUP),
                "full_record_delivered": False}, sort_keys=True, separators=(",", ":")).encode("ascii") + b"\n"
            if len(fallback) <= 16384:
                os.write(1, fallback)
                sys.stdout.flush()
        except BaseException:
            pass
    return status


if __name__ == "__main__":
    raise SystemExit(main())
