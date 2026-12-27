"""Current-process standard-library observation for this one pure-oracle run.
It is an observation, not reuse of the incomplete MiniLM numerical catalog.
"""
from __main__ import Path,sys,os,stat,IO,CALL_LIMIT,READ_LIMIT,SOURCE,PYTHON,need,clock,opened,closed,read_file,pin

MAX_FILES, MAX_FILE_BYTES, MAX_TOTAL_BYTES = 256, 32 << 20, 128 << 20


def maps_raw(deadline):
    fd, primary, pieces, total = None, None, [], 0
    try:
        fd = opened("/proc/self/maps", os.O_RDONLY)
        while True:
            clock(deadline)
            amount = min(65536, (1 << 20) - total + 1)
            need(amount > 0 and IO["read_calls"] < CALL_LIMIT and
                 IO["read_requested_bytes"] + amount <= READ_LIMIT, "maps read budget")
            IO["read_calls"] += 1
            IO["read_requested_bytes"] += amount
            piece = os.read(fd, amount)
            IO["read_returned_bytes"] += len(piece)
            total += len(piece)
            need(total <= 1 << 20, "full maps byte cap")
            if not piece:
                break
            pieces.append(piece)
    except BaseException as exc:
        primary = exc
    primary = closed(fd, primary)
    if primary is not None:
        raise primary
    return b"".join(pieces)


def allowed(path):
    return str(path).startswith(("/usr/lib/", "/usr/bin/", str(SOURCE) + "/"))


def snapshot(deadline, out):
    need(type(out) is dict and not out, "fresh runtime observation record")
    out.update(schema="hepta.fit64.risk-run-runtime-observation.v1",
               complete=False, stage="loaded_modules", files={}, modules={})
    clock(deadline)
    need(not any(n == "numpy" or n.startswith("numpy.") or n == "onnxruntime"
         or n.startswith("onnxruntime.") or n == "tokenizers" or n.startswith("tokenizers.")
         for n in sys.modules), "no numerical/model module imported")
    files, modules, cached, total = set(), out["modules"], {}, 0
    out["existing_cached"] = cached
    modules_at = list(sys.modules.items())
    need(len(modules_at) <= 512, "bounded current-process module set")
    executable = Path(PYTHON)
    need(executable.resolve(strict=True) == executable, "canonical installed interpreter")
    files.add(str(executable))
    for name, module in modules_at:
        if module is None:
            modules[name] = {"origin": None, "file": None}
            continue
        spec = getattr(module, "__spec__", None)
        origin, filename = getattr(spec, "origin", None), getattr(module, "__file__", None)
        need(origin is None or type(origin) is str, "bounded module origin type")
        if filename is not None:
            need(type(filename) is str and len(filename) <= 4096, "bounded module filename")
            path = Path(filename)
            need(path.is_absolute(), "absolute loaded module file")
            actual = path.resolve(strict=True)
            need(allowed(actual) and actual.is_file(), "only current admitted source/stdlib files")
            files.add(str(actual))
        modules[name] = {"origin": origin, "file": filename}
        item = getattr(module, "__cached__", None)
        if item is not None:
            need(type(item) is str and len(item) <= 4096, "bounded cached filename")
            path = Path(item)
            need(path.is_absolute(), "absolute declared cached filename")
            if path.exists():
                actual = path.resolve(strict=True)
                need(allowed(actual) and actual.is_file(), "only existing stdlib cached files")
                files.add(str(actual))
                cached[name] = str(actual)
    out["stage"] = "maps"
    raw = maps_raw(deadline)
    mapped = set()
    for line in raw.decode("utf-8", errors="strict").splitlines():
        row = line.split(maxsplit=5)
        need(5 <= len(row) <= 6, "maps record shape")
        if len(row) == 6 and row[5].startswith("/"):
            need(not row[5].endswith(" (deleted)"), "no deleted loaded file")
            path = Path(row[5]).resolve(strict=True)
            need(allowed(path) and path.is_file(), "bounded loaded file origin")
            mapped.add(str(path))
    files.update(mapped)
    need(len(files) <= MAX_FILES, "runtime file count cap")
    out["mapped_files"] = sorted(mapped)
    out["declared_files"] = sorted(files)
    observed = out["files"]
    for name in sorted(files):
        clock(deadline)
        out["stage"], out["current_file"] = "full_file_read", name
        remaining = MAX_TOTAL_BYTES - total
        need(remaining >= 0, "runtime whole-file read sum cap")
        _, observed[name] = read_file(Path(name), deadline,
                                     min(MAX_FILE_BYTES, remaining), keep=False)
        total += observed[name]["pin"]["bytes"]
        out["file_bytes"] = total
    need(set(sys.modules) == {name for name, _ in modules_at},
         "snapshot did not discover new imports during its own observation")
    out.update({"schema": "hepta.fit64.risk-run-runtime-observation.v1",
        "complete": True, "stage": "complete", "current_file": None, "executable": PYTHON, "version": sys.version,
        "byteorder": sys.byteorder, "nice": os.getpriority(os.PRIO_PROCESS, 0),
        "isolated": sys.flags.isolated, "no_site": sys.flags.no_site,
        "dont_write_bytecode": sys.flags.dont_write_bytecode,
        "path": list(sys.path), "modules": modules, "existing_cached": cached,
        "mapped_files": sorted(mapped), "files": observed,
        "file_bytes": total, "maps_raw_pin": pin(raw),
        "raw_maps_range_changes_are_not_a_file_change": True,
        "preexisting_runtime_catalog_qualification": False})
    return out


def same(before, after):
    fields = ("executable", "version", "byteorder", "nice", "isolated", "no_site",
              "dont_write_bytecode", "path", "modules", "existing_cached",
              "mapped_files", "files", "file_bytes")
    need(before.get("complete") is True and after.get("complete") is True and
         all(before[name] == after[name] for name in fields),
         "same source/stdlib/modules/mapped-file content and metadata")
    return True
