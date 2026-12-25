"""Check only the Python/stdlib runtime used by saved-CE postanalysis; no scientific imports."""
import os
from pathlib import Path
import stat
import sys

STDLIB = Path("/usr/lib/python3.14")
SITE = Path("/home/qian-qi/hepta-ndu-coupled-282018167c22/runtime_v2/venv/lib/python3.14/site-packages")
RANDOM = ("bit_generator", "_bounded_integers", "_common", "_generator", "_mt19937",
          "_pcg64", "_philox", "_sfc64", "mtrand")


def need(ok, name):
    if not ok:
        raise ValueError(name)


def links(row):
    path = Path(row["path"])
    need(path.is_absolute() and str(path.resolve(strict=True)) == row["resolved"], "runtime_resolved_path")
    for item in row.get("links", []):
        need(os.readlink(item["path"]) == item["target"], "runtime_alias_target")
    return Path(row["resolved"])


def actual_files(extra):
    need(STDLIB.resolve(strict=True) == STDLIB and SITE.resolve(strict=True) == SITE, "fixed_runtime_roots")
    names = []
    for path in STDLIB.rglob("*"):
        need(not (path.is_symlink() and path.is_dir()), "no_implicit_stdlib_directory_link")
        if path.is_file() and path.suffix in (".py", ".so"):
            names.append(str(path))
            need(len(names) <= 1024, "runtime_inventory_count_cap")
    names += [str(SITE / "numpy/random" / (n + ".cpython-314-x86_64-linux-gnu.so")) for n in RANDOM]
    names += [str(SITE / "numpy/random" / n) for n in ("__init__.py", "_pickle.py")]
    need(len(names) == len(set(names)) and set(names) == set(extra["files"])
         and not Path("/usr/lib/python314.zip").exists() and not Path("/usr/lib/python314.zip").is_symlink(),
         "complete_existing_stdlib_rng_inventory")


def check(io, source_root, source_files, approved_source_paths):
    need(__debug__ and sys.flags.optimize == 0 and sys.flags.isolated == sys.flags.no_site == 1
         and sys.flags.dont_write_bytecode == 1, "fixed_postanalysis_python_flags")
    runtime = io.json(dict(path=str(source_root / "execution/RUNTIME.json"), **source_files["execution/RUNTIME.json"]))
    extra = io.json(dict(path=str(source_root / "execution/RUNTIME_EXTRA.json"), **source_files["execution/RUNTIME_EXTRA.json"]))
    need(sys.version == runtime["python_version"] and sys.executable == runtime["executable"]
         and extra["schema"] == "hepta.selected-qplus-path.runtime-extra.v1"
         and 50 < len(extra["files"]) <= 1024 and list(sys.path) == extra["startup_sys_path"]
         and "sitecustomize" not in sys.modules and "usercustomize" not in sys.modules, "same_fixed_stdlib_runtime")
    for row in runtime["link_chain"]:
        need(os.readlink(row["path"]) == row["target"], "same_python_alias")
    actual_files(extra)
    basic = [runtime[k] for k in ("python_binary", "venv_config", "libpython")]
    rows = [(r, 1) for r in basic] + [(r, r["nlink"]) for r in extra["files"].values()]
    need(sum(r["bytes"] for r, _ in rows) <= 96 << 20, "bounded_runtime_pass_bytes")
    observed = {}
    for row, nlink in rows:
        io.check()
        need(type(nlink) is int and nlink >= 1, "saved_runtime_link_count")
        path = links(row)
        before = path.stat()
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == nlink, "exact_runtime_nlink")
        raw = io.read(dict(path=str(path), bytes=row["bytes"], sha256=row["sha256"]),
                      runtime=True, track=False)
        after = path.stat()
        need(links(row) == path and after.st_nlink == nlink
             and all(getattr(before, k) == getattr(after, k) for k in
                     ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns")),
             "stable_pinned_runtime")
        observed[row["path"]] = dict(bytes=len(raw), sha256=row["sha256"], nlink=nlink, resolved=str(path))
    permitted = {str(Path(r["resolved"])) for r, _ in rows} | set(approved_source_paths)
    for name, module in tuple(sys.modules.items()):
        path = getattr(module, "__file__", None)
        if path is not None:
            need(str(Path(path).resolve(strict=True)) in permitted, "loaded_module_in_pinned_postanalysis_closure:" + name)
    need(not any(n == "torch" or n.startswith("torch.") or n == "numpy" or n.startswith("numpy.")
                 for n in sys.modules), "no_model_or_array_package_import")
    actual_files(extra)
    for row in runtime["link_chain"]:
        need(os.readlink(row["path"]) == row["target"], "same_final_python_alias")
    return dict(files=observed, file_count=len(rows), bytes=sum(r["bytes"] for r, _ in rows),
                startup_sys_path=list(sys.path),
                scope="Python/libpython/config and saved stdlib plus eleven RNG files; no Torch import or full package dependency claim.")
