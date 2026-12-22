#!/usr/bin/env python3
"""One existing-ELF forward observation on the frozen exposed32 panel."""
from pathlib import Path
import hashlib,json,stat,time,traceback,types
COMMON_SHA="35c0d8f63e391a4d74f52ee3db38e1f4f8d7483d711fc6d722fd2aee5e9c0fc9"
common_path=Path(__file__).with_name("runner_common_v1.py")
raw=common_path.read_bytes()
if hashlib.sha256(raw).hexdigest()!=COMMON_SHA:raise RuntimeError("runner helper identity")
C=types.ModuleType("native_ce_runner_common")
exec(compile(raw,str(common_path),"exec"),C.__dict__)
PREP=C.ROOT/"native-ce-preparation-v1"
RUN=C.ROOT/"native-ce-execution-v1"
MANIFEST_SHA="ed1ba85185de63d165112f268ff49cc172cbd9ab95c859df6e8fdc497c356f7f"
ELF_RUNTIME_SHA="e04425a6fb7247eda16d5ea018ddbe235dd775fb20e22de2e648afae15d3a253"
PYTHON_PIN=C.ROOT/"native-ce-runtime-v1/PYTHON_RUNTIME_PIN_V1.json"
PYTHON_SHA="cd8d39c60b96547b92b1c04d0545bbb27410891943824d1b034f702c2c0da1cf"
CHECKER_SHA="3e7d2a28f587ce070d24124dbd634ef283f359bc4d4c6ecc1bd69fe9d2628f1e"
MODEL_SHA="83827eb6735e8557986bd5089bfe25ef4586f04583bdc225057a4749c8fb3701"
QR_RESULT=C.ROOT/"qualification-v1/RESULT.json"
QR_PIN=dict(bytes=23092,sha256="7a12e73141f129cfc189c17c87e9cdacdb37071241e8155d5f2d27a4c212345a")
TOTAL=32*1024*1024
QUALITY_MARGIN=1e-10

def check_preparation(budget):
    p=PREP/"INPUT_MANIFEST_V1.json";raw=p.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=MANIFEST_SHA:raise RuntimeError("input manifest")
    manifest=json.loads(raw);names=set()
    for row in manifest["files"]:
        rel=Path(row["path"])
        if rel.is_absolute() or ".." in rel.parts or str(rel)!=row["path"] or row["path"] in names:raise RuntimeError("input path")
        names.add(row["path"]);path=PREP/rel
        if not stat.S_ISREG(path.lstat().st_mode):raise RuntimeError("input type")
        C.require_pin(path,row,budget)
        if oct(stat.S_IMODE(path.stat().st_mode))!=row["mode"]:raise RuntimeError("input mode")
    actual={p.relative_to(PREP).as_posix() for p in PREP.rglob("*") if p.is_file()}
    if actual!=names|{"INPUT_MANIFEST_V1.json"}:raise RuntimeError("complete input set")
    C.require_pin(QR_RESULT,QR_PIN,budget)
    parent=C.json_read(QR_RESULT)
    if parent["status"]!="SUCCEEDED" or not parent["source_and_runtime_postcheck"]:raise RuntimeError("QR parent qualification")
    rows=parent["exact_checker_result"]["summary"]["cells"]
    if [r["cell"] for r in rows]!=[4,5,6,7] or [r["selected_mask"] for r in rows]!=[3,3,2,3]:raise RuntimeError("parent selected faces")
    for row in rows:
        p=C.ROOT/f'qualification-v1/native/cell_{row["cell"]}/mask_{row["selected_mask"]}.f64le'
        expected=dict(bytes=184,sha256=row["selected_coefficient_sha256"])
        C.require_pin(p,expected,budget)
        C.require_pin(PREP/f'source/inputs/selected/cell_{row["cell"]}.f64le',expected,budget)
    if hashlib.sha256(common_path.read_bytes()).hexdigest()!=COMMON_SHA:raise RuntimeError("helper changed")
    return dict(manifest_sha256=MANIFEST_SHA,files=len(actual),selected_masks=[3,3,2,3],parent_result_sha256=QR_PIN["sha256"])

def read_saved_output(budget,result):
    checker=PREP/"check_outputs_v1.py";raw=checker.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=CHECKER_SHA:raise RuntimeError("readback helper")
    m=types.ModuleType("unchanged_native226_readback")
    exec(compile(raw,str(checker),"exec"),m.__dict__)
    cpu=time.process_time();wall=time.monotonic()
    checked=m.check_outputs_v1(PREP/"source",RUN/"native",budget.check)
    result["readback_cpu_seconds"]=time.process_time()-cpu
    result["readback_wall_seconds"]=time.monotonic()-wall
    C.json_new(RUN/"READBACK.json",checked)
    result["readback_summary"]=checked["summary"]
    result["readback_source_sha256"]=CHECKER_SHA
    result["readback_new_forward_solver_calls"]=0
    return checked

def main():
    created=False;budget=None;readback_done=False
    result=dict(schema="hepta.p15.f64-qr.native226-observation-once.v1",status="FAILED",
      native_process_calls_attempted=0,automatic_retry=False,source_runtime_postcheck=False,
      new_solver_calls=0,new_target_calls=0,new_training_steps=0,
      scope="same exposed32; actual QR-selected226 coefficients; unchanged original forward and saved-output checker",
      native_embedded_experiment_id_is_historical_driver_label=True)
    try:
        RUN.mkdir(exist_ok=False);created=True
        budget=C.Budget(RUN,C.SCIENCE_FILE,TOTAL)
        result["inputs_before"]=check_preparation(budget)
        result["python_before"]=C.check_runtime(PYTHON_PIN,PYTHON_SHA,budget)
        result["elf_before"]=C.check_runtime(PREP/"ELF_RUNTIME_PIN_V1.json",ELF_RUNTIME_SHA,budget)
        expected=PREP/"source/inputs/EXPECTED_EDITED226.f64le"
        C.require_pin(expected,dict(bytes=1808,sha256=MODEL_SHA),budget)
        argv=[str(PREP/"bin/native226"),"--execute-frozen-forward-once",str(PREP/"source/inputs"),str(RUN/"native")]
        C.json_new(RUN/"START.json",dict(schema="hepta.p15.f64-qr.native226-start.v1",
          input_manifest_sha256=MANIFEST_SHA,expected_model_sha256=MODEL_SHA,argv=argv,
          planned_forward_calls=dict(original166=32,zero_extension226=32,actual_new226=32,total=96),
          planned_steps_per_sample=80,expected_profile="hepta.hcsn.reflected-network.p15.226parameter.upper-effective-gain.research.v1",
          resources=dict(CPU=1,affinity=[0],nice=19,CPU_seconds_total=60,wall_seconds_total=90,
            address_space_bytes=C.AS,MemoryMax_bytes=C.AS,file_bytes=C.SCIENCE_FILE,retained_output_bytes=TOTAL),
          quality_rule=dict(all32_required=True,mean_ce_at_most_original_direct_plus=QUALITY_MARGIN,accuracy_at_least_original_direct=True),
          no_model_calls_in_preparation=True))
        result["native_process_calls_attempted"]=1
        budget.run_stage("native-forward",argv,env_extra={"LANG":"C.UTF-8","LC_ALL":"C.UTF-8","TZ":"UTC"})
        readback_done=True;checked=read_saved_output(budget,result)
        if checked["summary"]["status"]!="passed" or not checked["checks"] or not all(x["ok"] for x in checked["checks"]):
            raise RuntimeError("saved output qualification")
        C.require_pin(RUN/"native/EDITED226.f64le",dict(bytes=1808,sha256=MODEL_SHA),budget)
        if (RUN/"native/EDITED226.f64le").read_bytes()!=expected.read_bytes():raise RuntimeError("exact frozen full226")
        summary=checked["summary"];old=C.json_read(PREP/"provenance/ORIGINAL_DIRECT_NATIVE_RESULT.json")
        full=summary["edited_completed"]==32 and summary["edited_failures"]==0
        original_mean=old["edited_mean_ce"];actual=summary["edited_mean_ce"]
        comparison=dict(scope="recorded native CE on same exposed32; no new fitting/target/holdout",
          original_exact_direct_mean_ce=original_mean,actual_qr_mean_ce=actual,
          actual_minus_original_exact_direct_mean_ce=(actual-original_mean if full else None),
          frozen_quality_margin=QUALITY_MARGIN,all32_completed=full,
          at_least_original_direct_accuracy=(summary["edited_correct"]>=old["edited_correct"] if full else False),
          meets_frozen_original_direct_quality=(full and actual<=original_mean+QUALITY_MARGIN and summary["edited_correct"]>=old["edited_correct"]),
          baseline_positive_observation=summary["predeclared_positive_observation"],
          quality_rejection_is_retained_and_does_not_trigger_retry=True)
        C.json_new(RUN/"CE_COMPARISON.json",comparison)
        result["comparison"]=comparison
        result["actual_work"]=summary["actual_work"]
        result["inputs_after"]=check_preparation(budget)
        result["python_after"]=C.check_runtime(PYTHON_PIN,PYTHON_SHA,budget)
        result["elf_after"]=C.check_runtime(PREP/"ELF_RUNTIME_PIN_V1.json",ELF_RUNTIME_SHA,budget)
        result["source_runtime_postcheck"]=True
        budget.check();result["status"]="SUCCEEDED"
    except BaseException as exc:
        if not created:
            print("refused before new output; existing directory unchanged: "+str(exc),file=C.sys.stderr)
            return 2
        result["failure"]=dict(type=type(exc).__name__,message=str(exc),traceback=traceback.format_exc())
        if budget is not None:
            if not readback_done and (RUN/"native").is_dir():
                try:
                    readback_done=True;read_saved_output(budget,result)
                except BaseException as post:result["readback_error"]=type(post).__name__+": "+str(post)
            try:
                result["inputs_after"]=check_preparation(budget)
                result["python_after"]=C.check_runtime(PYTHON_PIN,PYTHON_SHA,budget)
                result["elf_after"]=C.check_runtime(PREP/"ELF_RUNTIME_PIN_V1.json",ELF_RUNTIME_SHA,budget)
                result["source_runtime_postcheck"]=True
            except BaseException as post:result["postcheck_error"]=type(post).__name__+": "+str(post)
    native=RUN/"native/RESULT.json"
    if native.is_file():
        try:
            result["native_result_pin"]=C.file_pin(native)
            result["native_saved_result"]=C.json_read(native)
        except BaseException as post:
            result["native_result_parse_error"]=type(post).__name__+": "+str(post)
            result["status"]="FAILED"
    # A failure retains actual output files and observations, never planned success counts.
    return C.finish(RUN,budget,result,C.SCIENCE_FILE,TOTAL)

if __name__=="__main__":raise SystemExit(main())
