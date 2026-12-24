"""Read only explicitly selected Python package bytes; no HIA/Z3 import or solve."""
import time
START = time.monotonic_ns()
DEADLINE = time.monotonic() + 60
from hashlib import sha256
from pathlib import Path
import importlib.metadata
import json
import os
import platform
import sys
import sysconfig

SOURCE = Path(__file__).resolve().parent
EXPECTED_SOURCE = {"FLOW.template.json", "entry_common.py", "flowlib.py", "run_once.py",
                   "runtime_probe.py", "store_observation.py", "worker_entry.py"}
if {p.name for p in SOURCE.iterdir()} != EXPECTED_SOURCE or any(p.is_symlink() for p in SOURCE.iterdir()):
    raise SystemExit("unexpected isolated workflow source/cache member")
sys.path.insert(0, str(SOURCE))
from entry_common import ROOT, PYTHON, need, start, source_after, dependency_files

OUTPUT = ROOT / "dependency_probe_v1"


def main():
    need(len(sys.argv) == 3, "expected_source_binding_and_selection_SHA256")
    binding, parent = start(sys.argv[1], DEADLINE)
    from byte_inputs import file_identity, write_json, check_time
    OUTPUT.mkdir(mode=0o700)
    selection_pin = None
    result = {"schema": "ndu.hia.isolated-dependencies.v1", "passed": False,
              "first_error": None, "HIA_calls": 0, "Native_calls": 0, "solver_calls": 0}
    try:
        selection_path = ROOT / "RUNTIME_SELECTION.json"
        selection_pin = file_identity(selection_path, DEADLINE, 65536)
        raw = selection_path.read_bytes()
        need(sha256(raw).hexdigest() == sys.argv[2] == selection_pin["sha256"]
             and len(raw) == selection_pin["bytes"], "runtime_selection_identity")
        selection = json.loads(raw)
        need(set(selection) == {"extra_site_root"}, "finite_selection_fields")
        candidates = sorted({sysconfig.get_path(k) for k in ("purelib", "platlib")})
        result["default_site_candidates"] = [{"path": p, "exists": Path(p).is_dir()} for p in candidates]
        sites = {str(Path(p).resolve(strict=True)) for p in candidates if Path(p).is_dir()}
        extra = selection["extra_site_root"]
        if extra is not None:
            p = Path(extra)
            need(p.is_absolute() and p.resolve(strict=True) == p and p.is_dir(), "explicit_known_site")
            sites.add(str(p))
        result["searched_site_roots"] = sorted(sites)
        found = []
        for dist in importlib.metadata.distributions(path=sorted(sites)):
            check_time(DEADLINE)
            name = str(dist.metadata.get("Name", "")).lower().replace("_", "-")
            if name == "z3-solver":
                site = Path(dist.locate_file("")).resolve(strict=True)
                found.append((str(site), dist))
        result["observed_distributions"] = [{"site": p, "version": d.version} for p, d in found]
        need(len(found) == 1, "one_exact_existing_z3_distribution")
        site, dist = found[0]
        need(dist.version == "4.15.4.0", "fixed_z3_distribution_version")
        package = Path(site) / "z3"
        need(package.is_dir() and package.resolve(strict=True) == package, "canonical_z3_package")
        metadata_paths = {Path(site) / str(p).split("/")[0]
                          for p in dist.files or () if str(p).split("/")[0].endswith(".dist-info")}
        need(len(metadata_paths) == 1 and all(p.is_dir() and p.resolve(strict=True) == p
             for p in metadata_paths), "one_canonical_selected_distribution_metadata")
        roots = [str(package), *sorted(map(str, metadata_paths))]
        files, total = {}, 0
        for root in roots:
            for directory, dirs, names in os.walk(root, followlinks=False):
                check_time(DEADLINE)
                need(not any((Path(directory) / x).is_symlink() for x in dirs), "dependency_dir_symlink")
                for name in sorted(names):
                    p = Path(directory) / name
                    pin = file_identity(p, DEADLINE, 128 * 1024 ** 2)
                    files[str(p)] = pin
                    total += pin["bytes"]
                    need(len(files) <= 4096 and total <= 256 * 1024 ** 2, "dependency_inventory_bound")
        need(str(package / "__init__.py") in files, "z3_python_entry")
        libraries = [p for p in files if p.endswith("/libz3.so")]
        need(len(libraries) == 1, "one_existing_solver_library")
        linker = Path("/usr/bin/ld").resolve(strict=True)
        files[str(linker)] = file_identity(linker, DEADLINE, 128 * 1024 ** 2)
        files[str(PYTHON)] = file_identity(PYTHON, DEADLINE)
        py_hash = sha256()
        for p in sorted(package.glob("*.py")):
            py_hash.update(p.name.encode() + b"\0" + p.read_bytes() + b"\0")
        need(platform.system() == "Linux" and platform.machine().lower() in ("x86_64", "amd64")
             and sys.byteorder == "little", "declared_native_host")
        result.update(distribution_version=dist.version, z3_site=site, inventory_roots=roots,
            files=files, solver_library_path=libraries[0], solver_binding_sha256=py_hash.hexdigest(),
            solver_library_sha256=files[libraries[0]]["sha256"],
            linker_lookup="/usr/bin/ld", linker_path=str(linker),
            python={"path": str(PYTHON), "version": list(sys.version_info[:3])},
            source_binding_sha256=sys.argv[1], selection_sha256=sys.argv[2],
            provenance_scope="actual existing package and tool byte pins; not an official-wheel attestation",
            solver_native_version_observed=False, linker_version_observed=False,
            runtime_boundary="Python startup/stdlib, Linux kernel, ELF loader and libc remain host assumptions",
            passed=True)
        dependency_files(result, DEADLINE)
    except BaseException as exc:
        result["passed"] = False
        result["first_error"] = {"type": type(exc).__name__, "message": str(exc)}
    finally:
        try:
            source_after(binding, parent, DEADLINE)
            need(selection_pin is not None and file_identity(ROOT / "RUNTIME_SELECTION.json", DEADLINE, 65536)
                 == selection_pin, "selection_unchanged")
        except BaseException as exc:
            error = {"type": type(exc).__name__, "message": str(exc)}
            result["first_error"] = result["first_error"] or error
            result["source_final_error"] = error
            result["passed"] = False
    result["elapsed_ns_before_result"] = time.monotonic_ns() - START
    write_json(OUTPUT / "RESULT.json", result)
    print(json.dumps({"passed": result["passed"], "result": str(OUTPUT / "RESULT.json")}), flush=True)
    check_time(DEADLINE)
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
