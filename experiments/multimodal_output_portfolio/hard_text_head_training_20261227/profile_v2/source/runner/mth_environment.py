"""Frozen metadata discovery plus complete actual scientific imports.

This is an execution-environment gate, not a new numerical qualification.
All original discovery files are checked before scientific operations. Late
imports are explicitly recorded and never labelled as previously prehashed.
"""
import importlib
import json
import os
from pathlib import Path
import sys
from actor72_io import read, save, identity
import natural400_runtime as runtime

DISCOVERY_SHA="5eb73a19054aed08ccc23776c65108ea8f8065cf5a699e33314ed573dcc0806b"
THREADS=("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS")


def _loaded():
    rows={}
    for name,module in sorted(sys.modules.copy().items()):
        if name in ("numpy","scipy") or name.startswith(("numpy.","scipy.")):
            path=getattr(module,"__file__",None)
            if path:
                rows[name]=runtime.file_record(path)
    if len(rows)>1024:
        raise ValueError("Bounded scientific module inventory")
    unique={r["path"]:r for r in rows.values()}
    if sum(r["bytes"] for r in unique.values())>256<<20:
        raise ValueError("Bounded scientific import bytes")
    return rows


def before(source,output):
    raw=read(source/"bindings/SCIPY_ENVIRONMENT_DISCOVERY.original.json",2<<20)
    if identity(raw)["sha256"]!=DISCOVERY_SHA:
        raise ValueError("Original successful metadata-only discovery")
    discovery=json.loads(raw)
    legacy=json.loads(read(source/"legacy/bindings/ENVIRONMENT_LOCK.json",65536))
    save(output/"ENVIRONMENT_PREFLIGHT_RETURN.json",runtime.preflight(legacy))
    observed={}
    by_path={r["path"]:r for r in discovery["loaded_scientific_module_files"].values()}
    by_path.update((r["path"],r) for r in discovery["loaded_blas_support"])
    by_path[discovery["python_executable"]["path"]]=discovery["python_executable"]
    for path in sorted(by_path):
        observed[path]=runtime.file_record(path)
    save(output/"DISCOVERY_FILES_RETURN_BEFORE_ASSERT.json",observed)
    if (discovery["passed"] is not True or discovery["new_LP_model_codec_target_qualification_calls"]!=0
            or observed!=dict(sorted(by_path.items())) or sys.version!=discovery["python_version"]):
        raise ValueError("Exact discovered Python/NumPy/SciPy/HiGHS file identities")
    packages={}
    for name in ("numpy","scipy","scipy.optimize","scipy.optimize._linprog","scipy.optimize._linprog_highs"):
        m=importlib.import_module(name)
        packages[name]={"version":getattr(m,"__version__",None),"origin":getattr(m,"__file__",None)}
    imported=_loaded()
    libs=runtime.mapped_libraries()
    before_numpy=runtime.before(legacy,sys.modules["numpy"])
    returned={"packages":packages,"loaded_scientific_module_files":imported,
        "mapped_native_libraries":libs,"original_numpy_contract":before_numpy,
        "discovery_files_unchanged":True,"thread_environment":{k:os.environ.get(k) for k in THREADS},
        "scipy_discovery_identity":identity(raw),"not_a_whole_OS_prehash":True}
    save(output/"ENVIRONMENT_BEFORE_RETURN.json",returned)
    if packages!=discovery["packages"]:
        raise ValueError("Actual package version/origin differs from the fixed metadata job")
    for name,pin in imported.items():
        original=discovery["loaded_scientific_module_files"].get(name)
        if original is not None and pin!=original:
            raise ValueError("Loaded discovered scientific module changed")
        if not pin["path"].startswith(("/usr/lib/python3/dist-packages/numpy/","/usr/lib/python3/dist-packages/scipy/")):
            raise ValueError("Only the installed discovered numerical packages")
    if any(os.environ.get(k)!="1" for k in THREADS):
        raise ValueError("Frozen thread environment")
    return {"discovery":discovery,"legacy":legacy,"files":observed,"returned":returned}


def after(state,output):
    observed={path:runtime.file_record(path) for path in state["files"]}
    loaded=_loaded(); libs=runtime.mapped_libraries()
    result={"discovery_files_after":observed,"loaded_scientific_module_files":loaded,
        "mapped_native_libraries":libs,
        "original_numpy_contract":runtime.after(state["legacy"],state["returned"]["original_numpy_contract"]),
        "late_module_names":sorted(set(loaded)-set(state["returned"]["loaded_scientific_module_files"])),
        "late_imports_recorded_not_claimed_prehashed":True}
    save(output/"ENVIRONMENT_AFTER_RETURN_BEFORE_ASSERT.json",result)
    if observed!=state["files"]:
        raise ValueError("A discovered dependency changed during execution")
    for group in ("loaded_scientific_module_files","mapped_native_libraries"):
        for name,pin in state["returned"][group].items():
            if runtime.file_record(pin["path"])!=pin:
                raise ValueError("An actually loaded dependency changed")
    return result


def imported_source_files(source,files):
    result={}
    for name,module in sorted(sys.modules.copy().items()):
        path=getattr(module,"__file__",None)
        if path is None: continue
        p=Path(path).resolve()
        if p.is_relative_to(source):
            rel=p.relative_to(source).as_posix()
            from actor72_io import record
            if rel not in files or record(p,1<<20)!=files[rel]:
                raise ValueError("Every actual project import must be source-manifest bound")
            result[name]={"relative":rel,**files[rel]}
    if any(name=="torch" or name.startswith("transformers") for name in sys.modules):
        raise ValueError("No new foundation encoder is present")
    return result
