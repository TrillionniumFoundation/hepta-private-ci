"""Existing SciPy/HiGHS identity; no install or alternate provider."""
import importlib
from pathlib import Path
import sys
from natural400_runtime import file_record, record_paths, mapped_libraries

def locked(lock):
    actual = {path:file_record(path) for path in lock["critical_files"]}
    return {"critical_files": actual, "scipy_preloaded": "scipy" in sys.modules}

def admit(lock, observed):
    if observed["critical_files"] != lock["critical_files"]:
        raise ValueError("Existing solver critical file identity differs")

def scipy_files():
    return record_paths(getattr(m, "__file__") for n,m in sys.modules.copy().items()
                        if (n == "scipy" or n.startswith("scipy.")) and getattr(m, "__file__", None))

def load(lock, retain):
    before = locked(lock); retain({"operation":"solver_before_import","return":before})
    admit(lock,before)
    if before["scipy_preloaded"]:
        raise ValueError("Fresh isolated solver import required")
    scipy = importlib.import_module("scipy")
    optimize = importlib.import_module("scipy.optimize")
    native = importlib.import_module("scipy.optimize._highspy._core")
    options = importlib.import_module("scipy.optimize._highspy._highs_options")
    result = {"version":scipy.__version__, "origin":str(Path(scipy.__file__).resolve()),
        "loader":type(scipy.__spec__.loader).__module__+"."+type(scipy.__spec__.loader).__name__,
        "linprog_module":optimize.linprog.__module__,
        "critical_files":locked(lock)["critical_files"],
        "imported_scipy_files":scipy_files(), "mapped_native_libraries":mapped_libraries(),
        "native_core":file_record(native.__file__), "native_options":file_record(options.__file__),
        "embedded_version_constants":{n:getattr(native,n) for n in
            ("HIGHS_VERSION_MAJOR","HIGHS_VERSION_MINOR","HIGHS_VERSION_PATCH") if hasattr(native,n)},
        "runtime_version_missing_is_not_fabricated":True, "installation_or_environment_changes":0}
    retain({"operation":"solver_import_returned","return":result})
    if (result["version"] != lock["scipy_version"] or result["origin"] != lock["scipy_origin"]
            or result["loader"] != lock["loader"] or result["linprog_module"] != "scipy.optimize._linprog"):
        raise ValueError("Actual SciPy/linprog origin differs")
    admit(lock,result)
    if any(result[n] != lock["critical_files"][result[n]["path"]]
           for n in ("native_core","native_options")):
        raise ValueError("Actual loaded embedded HiGHS identity differs")
    return optimize.linprog, result

def after(lock, prior):
    observed=locked(lock); admit(lock,observed)
    for group in ("imported_scipy_files","mapped_native_libraries"):
        for row in prior[group].values():
            if file_record(row["path"]) != row:
                raise ValueError("A previously loaded solver dependency changed")
    return {"critical_files":observed["critical_files"],"imported_scipy_files":scipy_files(),
            "mapped_native_libraries":mapped_libraries(),"all_before_files_unchanged":True}
