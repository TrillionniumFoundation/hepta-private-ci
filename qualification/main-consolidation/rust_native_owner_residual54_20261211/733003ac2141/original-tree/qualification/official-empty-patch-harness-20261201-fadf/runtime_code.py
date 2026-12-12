"""Observe loaded host files; the outer owner later retains and rechecks bytes."""
import hashlib
from pathlib import Path
import sys

from host_commands import require, save_json


def observe(directory):
    directory = Path(directory)
    directory.mkdir(mode=0o700)
    files = {}
    modules = {}

    def add(value):
        path = Path(value).resolve()
        require(path.is_file(), "observed loaded file is still available")
        key = str(path)
        if key not in files:
            with path.open("rb") as handle:
                raw = handle.read(256 * 1024**2 + 1)
            require(len(raw) <= 256 * 1024**2 and len(files) < 4096, "loaded-file observation bounds")
            files[key] = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
        return key

    for name, module in sorted(list(sys.modules.items())):
        item = {"origin": str(getattr(getattr(module, "__spec__", None), "origin", None))}
        value = getattr(module, "__file__", None)
        if value:
            item["file"] = add(value)
        cached = getattr(module, "__cached__", None)
        if cached and Path(cached).is_file():
            item["observed_cache_file"] = add(cached)
        modules[name] = item
    raw_maps = Path("/proc/self/maps").read_bytes()
    require(len(raw_maps) <= 1024**2, "bounded actual process maps")
    with (directory / "PROC_MAPS.txt").open("xb") as handle:
        handle.write(raw_maps)
    mapped = []
    for line in raw_maps.decode().splitlines():
        fields = line.split(None, 5)
        if len(fields) == 6 and fields[5].startswith("/"):
            require(not fields[5].endswith(" (deleted)"), "mapped file unavailable after unlink")
            mapped.append(add(fields[5]))
    report = {"modules": modules, "files": files, "mapped_files": sorted(set(mapped)),
              "executable": add(sys.executable), "python": sys.version,
              "scope": "Observed module, cache and file-backed map bytes; not kernel or Docker daemon attestation"}
    save_json(directory / "FILES.json", report)
    return {"modules": len(modules), "distinct_files": len(files), "maps": len(set(mapped))}
