"""One common Q147 compilation; no optimizer, training or candidate."""
import gzip,hashlib,json,os,ctypes,platform,resource,struct,sys,time,traceback
from io import BytesIO
from pathlib import Path
from fractions import Fraction as F
import compile_same_q147_rows as common
import shared_q147_codec as codec
import runtime_guard
KEY="wsp601614-q147-same939b-common-20261220-v1"
CPU0=time.process_time()
WALL0=time.monotonic()
COUNTS={"training_calls_started":0,"training_updates":0,"solver_calls":0,
 "Actor_calls":0,"body_H_recomputations":0,"new_labels":0,
 "belief_clip_sigmoid_calls":0,"DP_calls":0,"witness_selection_calls":0,
 "candidate_checkpoints_created":0,"numerical_matrix_dot_products":0}
LAST={"stage":"module_loaded","ordinal":0}
OUTPUT=None
STAGES={}
def budget(stage,ordinal):
 LAST.update(stage=stage,ordinal=ordinal)
 if time.process_time()>=40 or time.monotonic()-WALL0>=55:
  raise TimeoutError("fixed whole-process CPU40/entry-wall55 budget")
def need(ok, why):
    common.need(ok, why)

def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def write_bytes(path, raw):
    need(len(raw) <= 4 << 20, "per-file official process limit")
    with Path(path).open("xb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    return dict(path=Path(path).name, **pin(raw))

def save(name, value, compressed=False):
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":"),
                      allow_nan=False) + "\n").encode()
    return write_bytes(OUTPUT / name, gzip.compress(raw, mtime=0) if compressed else raw)

def begin():
    return time.process_time(), time.monotonic()

def end(name, start):
    STAGES[name] = {"CPU_seconds": time.process_time() - start[0],
                    "wall_seconds": time.monotonic() - start[1],
                    "completed_block": True}

def check_input_pins(root, protocol):
    names = set()
    for item in protocol["data_inputs"]:
        name = item["name"]
        need(Path(name).name == name and name not in names, "unique private input leaf")
        names.add(name)
        path = root / name
        need(path.is_file() and not path.is_symlink(), "regular pinned input")
        raw = path.read_bytes()
        need(pin(raw) == {"bytes": item["bytes"], "sha256": item["sha256"]},
             "complete immutable input " + name)
    need(len(names) == 11, "same eleven original-data inputs")

def profile(np):
    import threadpoolctl
    pools = threadpoolctl.threadpool_info()
    need(pools and all(p["num_threads"] == 1 for p in pools), "actual one-thread BLAS pools")
    need(len(list(Path("/proc/self/task").iterdir())) == 1, "actual one process thread")
    libm = ctypes.CDLL("libm.so.6")
    libm.fegetround.argtypes = []
    libm.fegetround.restype = ctypes.c_int
    result = libm.fegetround()
    common.add(COUNTS, "fegetround_observations")
    need(result == 0, "actual FE_TONEAREST")
    core = np._core if hasattr(np, "_core") else np.core
    paths = {str(Path(sys.executable).resolve()), str(Path(np.__file__).resolve()),
             str(Path(core._multiarray_umath.__file__).resolve())}
    paths.update(str(Path(p["filepath"]).resolve()) for p in pools)
    library_pins = []
    for name in sorted(paths):
        raw = Path(name).read_bytes()
        library_pins.append(dict(path=name, **pin(raw)))
    return {"Python": sys.version, "NumPy": np.__version__, "platform": platform.platform(),
            "actual_runtime_file_pins": library_pins,
            "byteorder": sys.byteorder, "float64_bytes": struct.calcsize("<d"),
            "threadpools": pools, "process_threads": 1, "fegetround": result,
            "old_LP_numerical_platform_equivalence_claimed": False,
            "actual_Actor_or_NumPy_exp_uniform_error_bound_claimed": False}

def save_shared_matrix(np, compiled):
    A, rhs, ids = compiled["A"], compiled["rhs"], compiled["identities"]
    pins = []
    for k in range(7):
        budget("retain_shared_matrix", k)
        lo, hi = 2048*k, min(2048*(k+1), 13165)
        buf = BytesIO()
        np.savez_compressed(buf, A=A[lo:hi], rhs=rhs[lo:hi],
                            identities=np.asarray(ids[lo:hi], dtype="<i4"))
        p = write_bytes(OUTPUT / ("MATRIX_%d.npz" % k), buf.getvalue())
        p.update(first_row=lo, end_row=hi, A=common.array_pin(A[lo:hi]),
                 rhs=common.array_pin(rhs[lo:hi]))
        pins.append(p)
        common.add(COUNTS, "complete_common_matrix_blocks_retained")
    save("COMMON_COMPILE_RESULT.json", compiled["report"])
    save("COMMON_MATRIX_BLOCKS.json", {"complete": True, "blocks": pins,
                                      "row_count": 13165, "same_rows_for_future_native": True})

def verify_sources(protocol):
    directory = Path(__file__).resolve().parent
    for item in protocol["source_files"]:
        p = directory / item["name"]
        need(Path(item["name"]).name == item["name"] and p.is_file() and not p.is_symlink(),
             "pinned source leaf")
        need(pin(p.read_bytes()) == {"bytes": item["bytes"], "sha256": item["sha256"]},
             "original reviewed source " + item["name"])

def run(root,protocol,output,entry_wall0):
 global OUTPUT,WALL0
 OUTPUT,WALL0=Path(output),entry_wall0;root=Path(root)
 need(protocol["scientific_key"]==KEY and protocol["mode"]=="common_compile_only"
      and protocol["maximum_common_compilations"]==1
      and protocol["maximum_training_updates"]==0 and protocol["maximum_candidates"]==0
      and protocol["solver_calls"]==0 and protocol["Actor_calls"]==0 and protocol["DP_calls"]==0
      and protocol["all_venues_combined_scientific_executions"]==1
      and protocol["automatic_retry"] is False,"frozen common-only scope")
 need(OUTPUT.is_dir() and not any(OUTPUT.iterdir()),"fresh scientific output directory")
 save("INTENT.json",{"key":KEY,"protocol_sha256":protocol["_original_sha256"],
      "maximum_common_compilations":1,"training_solver_candidate_Actor_DP":0})
 result={"key":KEY,"scientific_completed":False,"training_started":False,
         "candidate_created":False,"next_private_input_with_reserve_fits":False}
 code,denials=2,[]
 try:
  started=begin();limits_before=runtime_guard.limits()
  guard,denials=runtime_guard.runtime_denials_and_inventory()
  save("RUNTIME_GUARD.json",guard)
  check_input_pins(root,protocol);verify_sources(protocol)
  budget("before_numpy_import",0)
  import numpy as np
  before=profile(np);save("ACTUAL_NUMERIC_PROFILE_BEFORE.json",before)
  end("input_source_runtime_validation",started)
  started=begin()
  compiled=common.compile_same_rows(np,root,budget,COUNTS)
  end("unique_complete_common_compilation",started)
  started=begin()
  save_shared_matrix(np,compiled)
  account=codec.emit(np,compiled,root,OUTPUT,protocol,COUNTS,budget,save,write_bytes)
  end("full_dense_and_lossless_compact_retention",started)
  check_input_pins(root,protocol);verify_sources(protocol)
  need(runtime_guard.limits()==limits_before,"unchanged scientific resource envelope")
  after=profile(np);save("ACTUAL_NUMERIC_PROFILE_AFTER.json",after)
  need(before==after,"same actual numerical libraries/threads/fenv")
  need(COUNTS["common_compile_started"]==COUNTS["common_compile_completed"]==1
       and COUNTS["old_comparison_rows_compiled"]==19959
       and COUNTS["new_comparison_rows_bound"]==10322
       and COUNTS["fixed_belief_trust_checks"]==16404
       and COUNTS["old_exact_constant_comparisons"]==11094
       and COUNTS["new_exact_constant_comparisons"]==6022
       and COUNTS["coefficient_codec_roundtrip_rows"]==13165
       and COUNTS["rational_codec_values_roundtripped"]==38483,
       "all original gates and word-codec counts complete")
  for name in ("training_calls_started","training_updates","solver_calls","Actor_calls",
               "body_H_recomputations","new_labels","belief_clip_sigmoid_calls","DP_calls",
               "witness_selection_calls","candidate_checkpoints_created","numerical_matrix_dot_products"):
   need(COUNTS[name]==0,"zero forbidden work "+name)
  budget("scientific_complete",13165)
  result.update(scientific_completed=True,status="COMMON_PROBLEM_AND_LOSSLESS_CODEC_VERIFIED",
   common_report=compiled["report"],input_source_pins_unchanged=True,
   next_private_input_with_reserve_fits=account["fits_standard_private_input_with_reserve"],
   downstream_data_bytes=account["data_bytes"],downstream_reserved_total_bytes=account["reserved_total_bytes"])
  code=0
 except BaseException as exc:
  result.update(status="FAILED_WITH_RETAINED_PREFIX",error_type=type(exc).__name__,
                error=str(exc),traceback=traceback.format_exc())

 result.update(exit_code=code,counts=dict(COUNTS),completed_stage_costs=STAGES,
  last_observed_stage=dict(LAST),process_CPU_seconds=time.process_time(),
  worker_increment_CPU_seconds=time.process_time()-CPU0,wall_seconds=time.monotonic()-WALL0,
  maxrss_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,Python_denial_attempts=denials,
  actual_Actor_quality_qualified=False,NDU_or_root_value_qualified=False,OOS_qualified=False,
  training_or_native_proposer_execution_authorized=False,deployment_eligible=False,
  unknown_jobs_touched=False,automatic_retry=False,
  cost_scope="whole-process snapshot through RESULT; completed stage sums exclude partial failures; entry/official after receipt covers closing costs")
 result["retained_outputs"]=[{"path":p.name,**pin(p.read_bytes())}
                             for p in sorted(OUTPUT.iterdir()) if p.is_file()]
 saved=save("RESULT.json",result)
 print(json.dumps({"key":KEY,"scientific_completed":result["scientific_completed"],
  "status":result["status"],"exit_code":code,"counts":COUNTS,"RESULT":saved},sort_keys=True),flush=True)
 return code
