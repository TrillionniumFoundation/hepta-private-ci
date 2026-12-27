"""Observe this CPU600 Python process; no reuse of a desktop runtime qualification."""
import os
from pathlib import Path
import sys
from task_cpu600_frames import need, pin

MAX_FILES = 256
MAX_FILE_BYTES = 32 << 20
MAX_TOTAL_BYTES = 128 << 20


def allowed(path, source, script):
    return (path == script or path == source or source in path.parents
            or str(path).startswith(("/usr/","/lib/","/lib64/"))
            or path == Path(sys.base_prefix).resolve()
            or Path(sys.base_prefix).resolve() in path.parents)


def maps_raw(budget):
    fd = budget.open("/proc/self/maps",os.O_RDONLY)
    chunks, total = [], 0
    try:
        while True:
            budget.tick()
            size = min(65536,(1<<20)-total+1)
            need(size > 0, "bounded current memory-map observation")
            budget.bump("read_attempts",1,8192)
            budget.bump("read_requested_bytes",size,512<<20)
            part = os.read(fd,size)
            total += len(part)
            budget.work["read_returned_bytes"] = budget.work.get("read_returned_bytes",0)+len(part)
            need(total <= 1<<20, "full maps cap")
            if not part:
                break
            chunks.append(part)
    finally:
        budget.close(fd)
    return b"".join(chunks)


def snapshot(budget, source, script, out):
    need(type(out) is dict and not out, "fresh CPU600 runtime observation")
    out.update(schema="hepta.FIT64.task-cpu600-runtime.v1",complete=False,
               files={},modules={},cached={})
    forbidden = ("numpy","onnxruntime","tokenizers","torch","tensorflow")
    need(not any(name == item or name.startswith(item+".")
                 for name in sys.modules for item in forbidden),
         "no model or array package imported in this stdlib child")
    modules_at = list(sys.modules.items())
    need(len(modules_at) <= 512, "bounded loaded module count")
    source, script = Path(source).resolve(strict=True), Path(script).resolve(strict=True)
    executable = Path(sys.executable).resolve(strict=True)
    files = {str(executable)}
    for name,module in modules_at:
        budget.tick()
        if module is None:
            out["modules"][name] = {"origin":None,"file":None}
            continue
        spec = getattr(module,"__spec__",None)
        origin, filename = getattr(spec,"origin",None), getattr(module,"__file__",None)
        need(origin is None or type(origin) is str, "module origin type")
        if filename is not None:
            need(type(filename) is str and len(filename) <= 4096
                 and Path(filename).is_absolute(), "bounded absolute module path")
            actual = Path(filename).resolve(strict=True)
            need(allowed(actual,source,script) and actual.is_file(), "loaded source origin")
            files.add(str(actual))
        out["modules"][name] = {"origin":origin,"file":filename}
        cached = getattr(module,"__cached__",None)
        if cached is not None:
            need(type(cached) is str and len(cached) <= 4096
                 and Path(cached).is_absolute(), "bounded cache path")
            if Path(cached).exists():
                actual = Path(cached).resolve(strict=True)
                need(allowed(actual,source,script) and actual.is_file(), "loaded existing cache origin")
                files.add(str(actual))
                out["cached"][name] = str(actual)
    raw = maps_raw(budget)
    mapped = set()
    for line in raw.decode("utf-8").splitlines():
        row = line.split(maxsplit=5)
        need(5 <= len(row) <= 6, "maps record shape")
        if len(row) == 6 and row[5].startswith("/"):
            need(not row[5].endswith(" (deleted)"), "stable loaded-file mapping")
            actual = Path(row[5]).resolve(strict=True)
            need(allowed(actual,source,script) and actual.is_file(), "mapped source origin")
            mapped.add(str(actual))
    files.update(mapped)
    need(len(files) <= MAX_FILES, "bounded loaded files")
    total = 0
    for path in sorted(files):
        budget.tick()
        _, observed = budget.read(Path(path),min(MAX_FILE_BYTES,MAX_TOTAL_BYTES-total),keep=False)
        out["files"][path] = observed
        total += observed["pin"]["bytes"]
        out["file_bytes"] = total
    need(set(sys.modules) == {name for name,_ in modules_at},
         "runtime observation itself added no new module")
    out.update(complete=True,executable=sys.executable,resolved_executable=str(executable),
        version=sys.version,byteorder=sys.byteorder,nice=os.getpriority(os.PRIO_PROCESS,0),
        affinity=sorted(os.sched_getaffinity(0)),isolated=sys.flags.isolated,
        no_site=sys.flags.no_site,flag_dont_write_bytecode=sys.flags.dont_write_bytecode,
        effective_dont_write_bytecode=sys.dont_write_bytecode,path=list(sys.path),
        mapped_files=sorted(mapped),file_bytes=total,maps_raw_pin=pin(raw),
        desktop_runtime_admitted=False,provider_identity_not_inferred_from_version=True)
    return out


def same(before, after):
    fields = ("executable","resolved_executable","version","byteorder","nice","affinity",
              "isolated","no_site","flag_dont_write_bytecode","effective_dont_write_bytecode",
              "path","modules","cached","mapped_files","files","file_bytes")
    need(before.get("complete") is True and after.get("complete") is True
         and all(before[name] == after[name] for name in fields),
         "same actual source/stdlib/modules and mapped-file content before and after")
    return True
