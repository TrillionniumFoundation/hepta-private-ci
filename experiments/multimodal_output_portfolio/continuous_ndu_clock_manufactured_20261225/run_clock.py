"""Source-admitted single first run of the independent clock study."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import sys
import time
import traceback
ENTERED=time.monotonic()


def pin(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}


def source_admission(here, expected):
    raw=(here/"SOURCE_MANIFEST.json").read_bytes()
    if hashlib.sha256(raw).hexdigest()!=expected:
        raise ValueError("Expected complete source manifest differs")
    manifest=json.loads(raw)
    allowed=set(manifest["files"])|{"SOURCE_MANIFEST.json"}
    if {p.name for p in here.iterdir()}!=allowed:
        raise ValueError("Unexpected or missing source directory member")
    for name,row in manifest["files"].items():
        rel=Path(name)
        if rel.is_absolute() or ".." in rel.parts:
            raise ValueError("Unsafe source member")
        file=here/rel
        if not file.is_file() or file.is_symlink() or pin(file.read_bytes())!=row:
            raise ValueError("Source closure differs: "+name)
    return manifest


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--manifest",required=True)
    parser.add_argument("--commit",required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    if len(args.commit)!=40 or any(c not in "0123456789abcdef" for c in args.commit):
        raise ValueError("Actual published commit required")
    here=Path(__file__).resolve().parent
    manifest=source_admission(here,args.manifest)
    if sys.implementation.name!="cpython" or sys.version_info<(3,10):
        raise ValueError("CPython 3.10 or newer required")
    os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_CPU,(100,105))
    resource.setrlimit(resource.RLIMIT_AS,(768<<20,768<<20))
    resource.setrlimit(resource.RLIMIT_FSIZE,(16<<20,16<<20))
    # -I excludes the working directory; admit this exact directory before import.
    sys.path.insert(0,str(here))
    from clock_storage import Store
    from clock_kernel import Work
    import clock_qualification as qualification
    import clock_grid as grid
    import math
    store=Store(args.output,ENTERED);work=Work()
    passed=False;failure=None
    try:
        executable=Path(sys.executable).resolve()
        store.write_json("ADMISSION.json",{
            "source_commit":args.commit,"source_manifest":args.manifest,
            "source_members":len(manifest["files"]),
            "environment":{"python":sys.version,"executable":str(executable),
                "executable_identity":pin(executable.read_bytes()),
                "math_extension":getattr(math,"__file__",None),
                "math_extension_identity":pin(Path(math.__file__).read_bytes()) if getattr(math,"__file__",None) else None,
                "platform":platform.platform(),"libc":platform.libc_ver()},
            "external_dependencies":0,"legacy_H1_calls":0,"full400_calls":0,
            "training_updates":0,"data_reads":0})
        scalars=qualification.run_scalar_checks(store,work)
        local=qualification.run_local_consistency(store,work)
        grids=grid.run_grids(store,work)
        result={"completed":True,"passed":grids["empirical_checks_passed"],
            "source_commit":args.commit,"source_manifest":args.manifest,
            "scalar":scalars,"local_consistency_rows":len(local),
            "grid_summary":grids,"work":work.snapshot(),
            "formula_entered":store.formula_entered,"formula_returned":store.formula_returned,
            "expected_successful_cubic_roots":898652,
            "expected_formula_calls":299652,
            "scientific_wall_seconds":time.monotonic()-ENTERED,
            "new_scientific_profile":"independent continuous-clock manufactured scheme",
            "legacy_H1_or_full400_or_model_calls":0}
        store.write_json("RESULT_BEFORE_FINAL_ASSERT.json",result)
        if (work.entered!=898652 or work.completed!=898652
                or store.formula_entered!=299652 or store.formula_returned!=299652):
            raise AssertionError("Complete planned work count differs")
        if not grids["empirical_checks_passed"]:
            raise AssertionError("Preregistered empirical convergence/control check failed")
        passed=True
        store.write_json("RESULT.json",result)
    except BaseException as error:
        failure={"type":type(error).__name__,"message":str(error),"traceback":traceback.format_exc(),
            "work":work.snapshot(),"formula_entered":store.formula_entered,
            "formula_returned":store.formula_returned,"pending":store.pending,
            "last_durable_layer":store.last_layer,"numerical_evidence":getattr(error,"evidence",None)}
        try:store.write_json("FAILURE.json",failure)
        except BaseException:traceback.print_exc()
        traceback.print_exc()
    finally:
        try:
            store.write_json("PROCESS.json",{"passed":passed,"failure":failure,
                "wall_seconds":time.monotonic()-ENTERED,
                "work":work.snapshot(),"usage":list(resource.getrusage(resource.RUSAGE_SELF)),
                "retry_count":0})
        finally:store.close()
    return 0 if passed else 1


if __name__=="__main__":
    raise SystemExit(main())
