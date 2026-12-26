"""One bounded NumPy-only discovery. No model, solve, exp, Cargo or scientific qualification."""
from pathlib import Path
from hashlib import sha256
import importlib
import json
import os
import stat
import sys
import time

ROOT=Path("/home/qian-qi/.cache/ndu-pen-pair-task-critic-282018167c22-v1")
SOURCE=ROOT/"source_numpy_v1"
OUTPUT=ROOT/"numpy_epoch_v1"
AUTH=ROOT/"AUTH_numpy_probe_v1.json"
START=time.monotonic()
LIMITS=dict(H_seconds=120,work_seconds=90,final_seconds=110,memory_bytes=536870912,cpu_percent=100)
BYTE_PIN=dict(bytes=9535,sha256="f7ff52c473a76eec30cf4257b710239d45bb812e130544c3ecc0606e4583e757")
DISCOVERY_PIN=dict(bytes=4081,sha256="5df9223b9f7828590652bce4611fb954122008677ebdecf9c13428c5a48fa8d2")
ROOT_PUBLICATION="220ff8a65faca589fe43caea34f1e124fee76f52"
BOOT=dict(reads=0,returned_bytes=0)
LAST={}
WRITES=[]

def need(ok,why):
    if not ok: raise ValueError(why)
def pin(raw): return dict(bytes=len(raw),sha256=sha256(raw).hexdigest())
def stamp(s): return [s.st_dev,s.st_ino,s.st_mode,s.st_uid,s.st_gid,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns]
def boot(path,cap):
    need(time.monotonic()<START+20 and BOOT["reads"]<3,"probe_bootstrap_deadline_count")
    before=path.lstat()
    need(path.resolve(strict=True)==path and stat.S_ISREG(before.st_mode) and
         before.st_nlink==1 and 0<=before.st_size<=cap,"probe_bootstrap_ordinary_input")
    BOOT["reads"]+=1
    with os.fdopen(os.open(path,os.O_RDONLY|os.O_NOFOLLOW),"rb") as stream:
        need(stamp(os.fstat(stream.fileno()))==stamp(before),"probe_same_open")
        raw=stream.read(before.st_size+1);BOOT["returned_bytes"]+=len(raw)
        need(len(raw)==before.st_size and stamp(os.fstat(stream.fileno()))==stamp(before)==stamp(path.lstat()),
             "probe_whole_bootstrap_input")
    return raw
def canonical(value):
    return (json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def put(bio,name,value,cap,deadline):
    need(name in ("RUNTIME_PROFILE.json","PROBE_RESULT.json","MANIFEST.json") and
         not any(row["name"]==name for row in WRITES),"three_fixed_create_only_outputs")
    bio.check_time(deadline)
    raw=canonical(value)
    need(len(raw)<=cap and sum(row["pin"]["bytes"] for row in WRITES)+len(raw)<=16*1024**2,
         "bounded_probe_output_bytes")
    row=dict(name=name,pin=pin(raw),complete=False);WRITES.append(row)
    bio.write_new(OUTPUT/name,raw)
    actual,again,metadata=bio.read_file(OUTPUT/name,deadline,cap,keep=True)
    need(actual==row["pin"] and again==raw and not bio.CLEANUP,"whole_probe_output_readback")
    row.update(complete=True,metadata=metadata)
    return row["pin"]
def root_metadata_matches(old,path,row):
    current=old.metadata(path)
    need(row["size"]==current["bytes"],
         "Root_observed_current_byte_size")
    fields=[int(value) for value in row["version"].split(":")]
    need(len(fields)==5 and fields==[current["device"],current["inode"],current["bytes"],
         current["mtime_ns"],current["ctime_ns"]] and
         current["mode"]==row["metadata"]["mode"] and current["uid"]==row["metadata"]["uid"]
         and current["gid"]==row["metadata"]["gid"] and current["nlink"]==row["metadata"]["link_count"],
         "current_preimport_identity_equals_Root_observation")
    return current
def pin_fields(row): return dict(bytes=row["size"],sha256=row["sha256"])

def main():
    global LAST
    need(len(sys.argv)==5 and sys.argv[1]=="--source-freeze-sha256"
         and sys.argv[3]=="--authority-sha256","fixed_probe_arguments")
    work,final=START+90,START+110
    need(__debug__ and sys.flags.isolated==sys.flags.no_site==sys.flags.dont_write_bytecode==1
         and sys.executable=="/usr/bin/python3.14" and Path(__file__).resolve()==SOURCE/"run_numpy_probe.py"
         and ROOT.resolve(strict=True)==ROOT and not os.path.lexists(OUTPUT)
         and sys.pycache_prefix==str(OUTPUT/"pycache"),"isolated_new_probe_root")
    os.umask(0o077)
    fr,ar=boot(SOURCE/"SOURCE_FREEZE.json",65536),boot(AUTH,262144)
    need(pin(fr)["sha256"]==sys.argv[2] and pin(ar)["sha256"]==sys.argv[4],"fixed_probe_AUTH_and_source")
    freeze,auth=json.loads(fr),json.loads(ar)
    need(freeze["schema"]=="hepta.pen-pair.execution-freeze.v1" and
         freeze["source_root"]==str(SOURCE) and type(freeze["files"]) is dict and
         1<=len(freeze["files"])<=40 and
         all(type(n) is str and "/" not in n and "\\" not in n and n not in (".","..","SOURCE_FREEZE.json")
             for n in freeze["files"]) and
         {p.name for p in SOURCE.iterdir()}==set(freeze["files"])|{"SOURCE_FREEZE.json"},
         "full_flat_frozen_probe_source")
    need(type(auth) is dict and set(auth)=={"schema","approved","source_freeze","source_root","output_root",
         "limits","source_publication","Root_discovery_publication"} and
         auth["schema"]=="hepta.pen-pair.numpy-probe-authority.v1" and auth["approved"] is True and
         auth["source_freeze"]==pin(fr) and auth["source_root"]==str(SOURCE) and
         auth["output_root"]==str(OUTPUT) and auth["limits"]==LIMITS and
         type(auth["source_publication"]) is str and len(auth["source_publication"])==40 and
         set(auth["source_publication"])<=set("0123456789abcdef") and
         auth["Root_discovery_publication"]==ROOT_PUBLICATION,"Root_only_probe_authority")
    need(freeze["files"]["byte_inputs.py"]==BYTE_PIN and
         pin(boot(SOURCE/"byte_inputs.py",65536))==BYTE_PIN,"original_bounded_reader")
    sys.path.insert(0,str(SOURCE));bio=importlib.import_module("byte_inputs")
    # Tighten only the inherited local I/O limits; runtime Reader has its separate global budget.
    bio.READ_CAP=32*1024**2;bio.READ_CALL_CAP=1024;bio.WRITE_CAP=16*1024**2
    before={};raws={}
    for name,expected in freeze["files"].items():
        actual,raw,metadata=bio.read_file(SOURCE/name,work,1048576,keep=True)
        need(actual==expected,"probe_frozen_source:"+name);raws[name]=raw
        before[str(SOURCE/name)]=dict(pin=actual,metadata=metadata)
    for path,raw in ((SOURCE/"SOURCE_FREEZE.json",fr),(AUTH,ar)):
        actual,again,metadata=bio.read_file(path,work,len(raw),keep=True)
        need(again==raw,"probe_bootstrap_full_join");before[str(path)]=dict(pin=actual,metadata=metadata)
    need(pin(raws["SYSTEM_NUMPY_DISCOVERY.json"])==DISCOVERY_PIN,"Root_original_discovery_bytes")
    from pen_numpy_epoch import NumpyEpoch, THREAD_ENV, MODULE_ROLES
    import recovered_runtime as old
    result=dict(schema="hepta.pen-pair.numpy-probe-result.v1",passed=False,first_error=None,cleanup_errors=[],
        source_freeze=pin(fr),authority=pin(ar),source_publication=auth["source_publication"],
        Root_discovery_publication=ROOT_PUBLICATION,Root_discovery_pin=DISCOVERY_PIN,
        source_before=before,source_after={},bootstrap_IO=BOOT,numerical_epoch=None,
        thread_discovery=[],science_thread_gate_ready=False,model_calls=0,AD=0,ridge_solves=0,
        ordinary_fit_exp_calls=0,certified_reward_exp_calls=0,qualification_cases=0,automatic_replay=False,
        zero_counter_scope="Explicit PEN/model/fit/scoring APIs only; import and library initialization are not claimed to have zero physical or numerical work.",
        outputs=WRITES)
    LAST=result;epoch=None;profile=None
    OUTPUT.mkdir(mode=0o700)
    try:
        parent_fd=os.open(ROOT,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
        parent_primary=None
        try: os.fsync(parent_fd)
        except BaseException as exc:
            parent_primary=exc
            raise
        finally:
            try: os.close(parent_fd)
            except BaseException as exc:
                bio.CLEANUP.append(dict(type=type(exc).__name__,message=str(exc)))
                if parent_primary is None: raise
        need(all(os.environ.get(k)==v for k,v in THREAD_ENV.items()) and
             not any(n=="numpy" or n.startswith("numpy.") or n=="torch" or n.startswith("torch.")
                     for n in sys.modules),"configured_before_NumPy_import")
        discovery=json.loads(raws["SYSTEM_NUMPY_DISCOVERY.json"])
        need(discovery["schema"]=="hepta.root.numpy-only-runtime.discovery.v1"
             and discovery["site_directory"]=="/usr/lib/python3/dist-packages" and
             discovery["numpy_version"]=="2.3.5","fixed_system_NumPy_seed")
        known={discovery["python"]["path"]:discovery["python"],**discovery["initial_files"]}
        need(len(known)==6,"six_complete_Root_file_observations")
        files={}
        for name,row in known.items():
            path=Path(name);natural=root_metadata_matches(old,path,row)
            need(path.resolve(strict=True)==path,"canonical_Root_preimport_file")
            files[name]=dict(path=name,resolved=name,links=[],**pin_fields(row),natural=natural)
        version=discovery["numpy_version_source"];name=version["path"];path=Path(name)
        need(pin(version["content"].encode())==version["pin"] and path.resolve(strict=True)==path,
             "Root_version_source_full_UTF8")
        files[name]=dict(path=name,resolved=name,links=[],**version["pin"],natural=old.metadata(path))
        site=discovery["site_directory"]
        profile=dict(schema="hepta.pen-pair.numpy-runtime-profile.v1",actual=True,numpy_version="2.3.5",
            executable=sys.executable,prefix=sys.prefix,exec_prefix=sys.exec_prefix,python_version=sys.version,
            site_packages=site,boot_paths=["/usr/lib/python314.zip","/usr/lib/python3.14","/usr/lib/python3.14/lib-dynload"],
            allowed_roots=["/usr/bin","/usr/lib"],files=files,
            module_files=dict(zip(MODULE_ROLES,[site+"/numpy/__init__.py",
                site+"/numpy/_core/_multiarray_umath.cpython-314-x86_64-linux-gnu.so",
                site+"/numpy/linalg/_umath_linalg.cpython-314-x86_64-linux-gnu.so"])),
            blas_libraries=[],thread_queries=[])
        epoch=NumpyEpoch(SOURCE,OUTPUT,profile,work,final,discovery=True)
        result["numerical_epoch"]=epoch.obs;epoch.preflight()
        sys.path[:]=[str(SOURCE),site]+profile["boot_paths"]
        # Import the exact science closure, but call none of its tests/model/fit/scoring functions.
        import numpy as np
        import encodings.cp437
        import pen_pair_build
        import pen_pair_science
        import pen_checks
        need(np.__version__=="2.3.5","actual_system_NumPy_version")
        epoch.snapshot("before")
        first=epoch.obs["snapshots"]["before"]
        result["BLAS_LAPACK_named_mappings"]=[dict(path=name,pin=first["files"][name]["pin"])
            for name in sorted(first["maps"]["files"])
            if any(word in Path(name).name.lower() for word in ("blas","lapack","mkl"))]
        libraries=sorted(path for path in first["maps"]["files"] if "openblas" in Path(path).name.lower())
        need(len(libraries)<=4,"at_most_four_observed_OpenBLAS_objects")
        import ctypes
        for name in libraries:
            row=dict(path=name,pin=first["files"][name]["pin"],
                     query_symbol="openblas_get_num_threads",supported=False,error=None,handle_attempted=False,handle_returned=False,symbol_lookup_attempted=False)
            result["thread_discovery"].append(row)
            row["handle_attempted"]=True
            handle=ctypes.CDLL(name,mode=os.RTLD_LOCAL|os.RTLD_NOW|os.RTLD_NOLOAD)
            row["handle_returned"]=True;row["symbol_lookup_attempted"]=True
            try: getattr(handle,"openblas_get_num_threads")
            except AttributeError:
                row["error"]="query_symbol_not_exported"
                continue
            row["supported"]=True
            epoch.logical[name]=name;epoch.expected[name]=row["pin"]
            profile["blas_libraries"].append(name)
            profile["thread_queries"].append(dict(library=name,symbol="openblas_get_num_threads",
                                                  abi="int(void)",expected=1))
        epoch.settings("before",np)
        epoch.snapshot("after")
        epoch.settings("after",np)
        last=epoch.obs["snapshots"]["after"]
        for name in sorted(last["maps"]["files"]):
            item=last["files"][name]
            profile["files"].setdefault(name,dict(path=name,resolved=name,links=[],
                **item["pin"],natural=item["after"]))
        need(len(profile["files"])<=128,"complete_exported_native_profile_bound")
        result["science_thread_gate_ready"]=bool(libraries) and len(profile["thread_queries"])==len(libraries)
        result["thread_gate_scope"]="Only the declared OpenBLAS int(void) queries; Root must inspect all named BLAS/LAPACK/native maps before science admission. Missing queries are unsupported, not an observed thread count of one."
        result["actual_NumPy_version"]=np.__version__
        result["actual_NumPy_git_revision"]=vars(sys.modules["numpy.version"]).get("git_revision")
        result["profile"]=put(bio,"RUNTIME_PROFILE.json",profile,262144,final)
        result["scope"]="Root-pinned seven preimport files; complete loaded closure hashed twice after import. No scientific computation."
        result["all_fixed_work_returned"]=True
    except BaseException as exc:
        result["first_error"]=dict(type=type(exc).__name__,message=str(exc)[:2000])
    finally:
        # A failed query must still close an already completed before epoch; never retry an attempted snapshot/query.
        if epoch is not None and epoch.obs["snapshots"].get("before",{}).get("complete") is True:
            if "after" not in epoch.obs["snapshots"]:
                try: epoch.snapshot("after")
                except BaseException as exc:
                    result["cleanup_errors"].append(dict(stage="epoch_after",type=type(exc).__name__,message=str(exc)[:2000]))
            if (epoch.obs["snapshots"].get("after",{}).get("complete") is True and
                epoch.obs["settings"].get("before",{}).get("complete") is True and
                "after" not in epoch.obs["settings"]):
                try: epoch.settings("after",np)
                except BaseException as exc:
                    result["cleanup_errors"].append(dict(stage="settings_after",type=type(exc).__name__,message=str(exc)[:2000]))
    for path,item in before.items():
        try:
            actual,_,metadata=bio.read_file(Path(path),final,max(1,item["pin"]["bytes"]))
            observed=dict(pin=actual,metadata=metadata);result["source_after"][path]=observed
            need(observed==item,"full_probe_source_after")
        except BaseException as exc:
            result["cleanup_errors"].append(dict(path=path,type=type(exc).__name__,message=str(exc)[:2000]))
    result["byte_IO"]=dict(bio.IO);result["byte_cleanup"]=list(bio.CLEANUP)
    result["passed"]=result.get("all_fixed_work_returned") is True and result["first_error"] is None and not result["cleanup_errors"] and not bio.CLEANUP
    result["elapsed_before_result_seconds"]=time.monotonic()-START
    rp=put(bio,"PROBE_RESULT.json",result,8*1024**2,final)
    mf=dict(schema="hepta.pen-pair.numpy-probe-manifest.v1",passed=result["passed"],
        science_thread_gate_ready=result["science_thread_gate_ready"],
        files={row["name"]:row["pin"] for row in WRITES if row["complete"]})
    put(bio,"MANIFEST.json",mf,65536,final)
    need(not bio.CLEANUP,"probe_late_IO_cleanup")
    summary=json.dumps(dict(passed=result["passed"],RESULT=rp,profile=result.get("profile"),
        science_thread_gate_ready=result["science_thread_gate_ready"],first_error=result["first_error"],
        final_byte_IO=dict(bio.IO),automatic_replay=False),sort_keys=True)
    need(len(summary.encode())<=131072,"probe_summary_cap")
    print(summary,flush=True)
    return 0 if result["passed"] else 1

if __name__=="__main__":
    try: raise SystemExit(main())
    except Exception as exc:
        print(json.dumps(dict(passed=False,late_error=dict(type=type(exc).__name__,message=str(exc)[:2000]),
            first_error=LAST.get("first_error"),outputs=WRITES,
            byte_cleanup=list(vars(sys.modules["byte_inputs"]).get("CLEANUP",[])) if "byte_inputs" in sys.modules else [],
            automatic_replay=False),sort_keys=True),flush=True)
        raise SystemExit(1)
