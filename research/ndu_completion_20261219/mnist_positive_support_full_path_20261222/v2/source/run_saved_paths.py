"""One bounded, posthoc full-tree Pstar/qplus score over saved MNIST forwards."""
import argparse
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import stat
import sys
import time
import traceback

FILES=("run_saved_paths.py","path_law.py","path_score.py","path_gate.py","profile_tables.py",
       "PROTOCOL_ZH.md","INPUT_BINDINGS.json","references/positive_midpoint.py",
       "references/score_math.py","references/eval_evidence.py","references/local_io.py")
PLAN={"schema":"hepta.mnist.positive-full-path.plan.v2",
 "seeds":[7103,8207,9301],"edits":[-10,-8,-8],"baseline":0,"inputs":10000,"batch_size":32,
 "batches":939,"tail_per_seed":16,"grid_size":4503599627370496,
 "laws":["Pstar","qplus"],"leaf_order":["S","T","TI","I","IT"],"leaf_widths":[10,100,100,10,100],
 "leaf_depths":[2,4,4,3,4],"common_denominator_power":4,
 "cache":"One input only, key=(Q,entire original F64 vector bytes); no presumed arm equality.",
 "expected_work":{"logical_node_requests":7830000,"exact_path_pairs":19200000,
  "arm_input_laws":120000,"independent_path_layout_comparisons":120000,"metric_rows":120000,
  "batches_fully_scored":939,"path_audit_rows":60000,"leaf_quality_values":9600000,
  "export_npz_decodes":939,"target_npz_decodes":1,"Pstar_node_visits":7830000,
  "Pstar_completed_inputs":30000,"Pstar_batches_scored":939,"Pstar_persisted_batches":939,
  "Pstar_score_rows_persisted":60000,"exact_Pstar_leaf_values":19200000,
  "qplus_attempted_inputs":30000,"qplus_completed_nodes":7830000,"qplus_failure_events":0},
 "required_Pstar_work":{"export_npz_decodes":939,"target_npz_decodes":1,"Pstar_node_visits":7830000,
  "Pstar_completed_inputs":30000,"Pstar_batches_scored":939,"Pstar_persisted_batches":939,
  "Pstar_score_rows_persisted":60000,"exact_Pstar_leaf_values":19200000,
  "path_audit_rows":60000,"leaf_quality_values":9600000},
 "qplus_failure_contract":"Persist each batch Pstar first; latch first qplus error, no further qplus attempts, continue fixed Pstar under same deadline.",
 "uncached_compiler_slot_ceiling":27900000,"cooperative_seconds":1800,
 "minimum_start_free_bytes":1073741824,"minimum_keep_free_bytes":67108864,
 "model_forward_calls":0,"old_compiler_calls":0,"rng_calls":0,"optimizer_updates":0,
 "route_MACs":[6080,9568,14496,11296,14496],"fee":5e-6,"gamma":5}


def fixed(path):
    a=path.lstat()
    if not stat.S_ISREG(a.st_mode) or a.st_nlink!=1:raise ValueError("ordinary_source_or_request")
    raw=path.read_bytes();b=path.lstat()
    keys=("st_dev","st_ino","st_mode","st_nlink","st_size","st_mtime_ns","st_ctime_ns")
    if any(getattr(a,k)!=getattr(b,k) for k in keys):raise ValueError("changed_during_read")
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()},raw


def source_gate(root,expected):
    fid,data=fixed(root/"SOURCE_FREEZE.json")
    if fid["sha256"]!=expected:raise ValueError("source_freeze_pin")
    freeze=json.loads(data)
    if freeze["schema"]!="hepta.mnist.positive-full-path.freeze.v2" or freeze["plan"]!=PLAN or set(freeze["files"])!=set(FILES):
        raise ValueError("source_freeze_schema")
    observed={}
    for p in root.rglob("*"):
        if p.is_symlink():raise ValueError("source_symlink")
        if p.is_dir():
            if p!=root/"references":raise ValueError("extra_source_directory")
        else:observed[str(p.relative_to(root))]=fixed(p)[0]
    if observed!=freeze["files"]|{"SOURCE_FREEZE.json":fid}:raise ValueError("closed_source_tree")
    return freeze,fid,observed


def main():
    started=time.perf_counter_ns(),time.process_time_ns()
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--request",type=Path,required=True);parser.add_argument("--request-sha256",required=True)
    args=parser.parse_args();request_id,raw=fixed(args.request)
    if request_id["sha256"]!=args.request_sha256:raise ValueError("request_sha")
    req=json.loads(raw);root=Path(__file__).resolve().parent
    freeze,fid,source_before=source_gate(root,req["source_freeze_sha256"])
    if not (sys.flags.isolated==1 and sys.flags.dont_write_bytecode==1 and sys.flags.no_site==0
            and sys.flags.optimize==0 and __debug__ and sys.byteorder=="little"):
        raise ValueError("fixed_flags")
    if {"numpy","torch","positive_midpoint","path_law","path_score","path_gate","score_math","local_io"}&set(sys.modules):
        raise ValueError("unexpected_preimport")
    sys.path[:0]=[str(root),str(root/"references")]
    from local_io import Ledger,identity,need,write_json
    from eval_evidence import inventory,read_pinned,save_arrays
    from path_gate import upstream,after
    ledger=Ledger(started,(time.perf_counter_ns()-started[0],time.process_time_ns()-started[1]))
    ledger.failures=[];ledger.qplus_failure=None;ledger.q_active_node=None
    for k in (*PLAN["expected_work"],"cache_hits","cache_misses","compile_attempts","compile_returns",
              "fresh_node_named_checks","compiler_ratio_conversions","compiler_integer_divisions","compiler_integer_boundary_count",
              "Pstar_normalization_cache_hits","Pstar_normalization_cache_misses","Pstar_ratio_conversions"):
        ledger.count(k,0)
    bindings=json.loads((root/"INPUT_BINDINGS.json").read_bytes())
    need(req["schema"]=="hepta.mnist.positive-full-path.request.v2" and req["plan"]==PLAN,"fixed_request_plan")
    output,cache=Path(req["output"]),Path(req["cache"])
    protected=[root,args.request.resolve(),Path(req["publication_receipt"]["path"]),
               Path(bindings["export_root"]),Path(bindings["data_root"]),Path(bindings["original_score_request"]["path"])]
    protected += [Path(p["path"]) for p in bindings["qualification"].values()]
    for p in (output,cache):
        need(p.is_absolute() and p.resolve(strict=False)==p and not p.exists(),"fresh_output_cache")
        need(all(p!=x and p not in x.parents and x not in p.parents for x in protected),"output_input_overlap")
    need(output!=cache and output not in cache.parents and cache not in output.parents
         and sys._xoptions.get("pycache_prefix")==str(cache),"cache_contract")
    free=os.statvfs(output.parent);need(free.f_bavail*free.f_frsize>=PLAN["minimum_start_free_bytes"],"initial_space")
    output.mkdir();cache.mkdir()
    body=closure=runtime_before=runtime_after=source_after=publication_before=None
    stream=compressed=binary=None;errors=[];upstream_after_verified=False
    def record_error(phase,error):
        row=dict(phase=phase,type=type(error).__name__,message=str(error),traceback=traceback.format_exc())
        errors.append(row);ledger.failures.append(row)
    def dump(path,value):
        write_json(path,value,lambda x:x,ledger)
    def arrays(path,value):
        try:return save_arrays(path,value)
        except BaseException as error:
            ledger.io_failures.append(dict(phase="save_arrays",path=path.name,type=type(error).__name__,message=str(error)))
            raise
    def emit(value):
        try:stream.write(json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n")
        except BaseException as error:
            ledger.io_failures.append(dict(phase="audit_log",type=type(error).__name__,message=str(error)))
            raise
    def checkpoint():
        need(time.perf_counter_ns()-started[0]<PLAN["cooperative_seconds"]*1000000000,"cooperative_deadline")
        free=os.statvfs(output)
        need(free.f_bavail*free.f_frsize>=PLAN["minimum_keep_free_bytes"],"remaining_space")
        need(not ledger.io_failures,"earlier_io_failure")
    def publication():
        with ledger.phase("publication_receipt"):
            obj=read_pinned(req["publication_receipt"])
            need(obj["schema"]=="hepta.mnist.positive-full-path.publication.v2" and obj["commit"]==req["publication"]
                 and obj["source_freeze_sha256"]==fid["sha256"] and obj["files"]==source_before
                 and obj["all_content_and_blob_equal"] is True
                 and obj["actual_ref"]=={"exit_code":0,"observed_commit":req["publication"]},"actual_source_publication")
            return obj
    def runtime():
        exe=Path(sys.executable).resolve()
        need(list(sys.version_info[:3])==[3,14,4] and np.__version__=="2.3.5","runtime_versions")
        observed={"python":identity(exe,True)[0],"numpy_entry":identity(Path(np.__file__).resolve(),True)[0],
                  "fractions":identity(Path(fractions.__file__).resolve(),True)[0]}
        need(observed==bindings["runtime"]["identities"] and "torch" not in sys.modules,"runtime_entry_pins")
        return observed
    try:
        with ledger.phase("initial_output"):
            dump(output/"START.json",dict(request=req,request_identity=request_id,source_identity=source_before))
        publication_before=publication()
        with ledger.phase("runtime_import"):
            need(identity(Path(sys.executable).resolve(),True)[0]==bindings["runtime"]["identities"]["python"],"python_before_import")
            import numpy as np
            import fractions
            runtime_before=runtime()
        closure=upstream(bindings,source_before,ledger)
        with ledger.phase("scientific_source_import"):
            import path_score
            import path_law
        with ledger.phase("audit_open"):
            binary=(output/"PATH_AUDIT.jsonl.gz").open("xb")
            compressed=gzip.GzipFile(fileobj=binary,mode="wb",mtime=0)
            stream=io.TextIOWrapper(compressed,encoding="utf-8",newline="\n")
        checkpoint()
        body=path_score.run(bindings,closure,output,emit,dump,arrays,ledger,checkpoint)
        checkpoint()
        need(body["Pstar_complete"] is True
             and all(ledger.counts[k]==v for k,v in PLAN["required_Pstar_work"].items()),"complete_Pstar_work_plan")
        c=ledger.counts
        need(c["Pstar_normalization_cache_hits"]+c["Pstar_normalization_cache_misses"]==c["Pstar_node_visits"]
             and c["Pstar_ratio_conversions"]<=PLAN["uncached_compiler_slot_ceiling"],"Pstar_actual_work")
        if body["qplus_complete"]:
            need(all(c[k]==v for k,v in PLAN["expected_work"].items()),"complete_qplus_work_plan")
            need(c["cache_hits"]+c["cache_misses"]==c["logical_node_requests"]
                 and c["cache_misses"]==c["compile_attempts"]==c["compile_returns"]
                 and c["fresh_node_named_checks"]==4*c["compile_returns"]
                 and c["compiler_ratio_conversions"]==c["compiler_integer_divisions"]==c["compiler_integer_boundary_count"]
                 and c["compiler_ratio_conversions"]<=PLAN["uncached_compiler_slot_ceiling"],"cache_actual_work")
        else:
            need(ledger.qplus_failure is not None and c["qplus_failure_events"]==1,"single_qplus_failure_retained")
    except BaseException as error:record_error("gates_or_saved_profile",error)
    finally:
        with ledger.phase("audit_close"):
            for obj in (stream,compressed):
                if obj is not None:
                    try:obj.close()
                    except BaseException as error:
                        row=dict(phase="audit_close",type=type(error).__name__,message=str(error))
                        ledger.io_failures.append(row);ledger.failures.append(row)
            if binary is not None:
                try:binary.flush();os.fsync(binary.fileno());binary.close()
                except BaseException as error:
                    row=dict(phase="audit_file_close",type=type(error).__name__,message=str(error))
                    ledger.io_failures.append(row);ledger.failures.append(row)
        try:
            if closure is not None:upstream_after_verified=after(bindings,closure,source_before,ledger)
            with ledger.phase("source_runtime_final"):
                source_after=source_gate(root,req["source_freeze_sha256"])[2];runtime_after=runtime()
                need(source_after==source_before and runtime_after==runtime_before
                     and fixed(args.request)[0]==request_id and not any(cache.iterdir()),"final_source_runtime_request")
                for name,path in [("path_law",root/"path_law.py"),("path_score",root/"path_score.py"),
                        ("score_math",root/"references/score_math.py"),("positive_midpoint",root/"references/positive_midpoint.py")]:
                    need(Path(sys.modules[name].__file__).resolve()==path,"module_origin:"+name)
            need(publication()==publication_before,"publication_unchanged")
            checkpoint()
        except BaseException as error:record_error("final_identity",error)
    passed=(body is not None and body.get("complete") is True and upstream_after_verified
            and not errors and not ledger.failures and not ledger.io_failures)
    with ledger.phase("result_and_manifest_seal"):
        dump(output/"IDENTITIES.json",dict(source_before=source_before,source_after=source_after,
             runtime_before=runtime_before,runtime_after=runtime_after,
             export_before=None if closure is None else closure["export_files"],upstream_after_verified=upstream_after_verified))
        if not passed:
            first=(ledger.failures or ledger.io_failures or [dict(phase="final_result",message="incomplete_without_record")])[0]
            dump(output/"FIRST_FAILURE.json",dict(first=first,
                 failures=ledger.failures,io_failures=ledger.io_failures))
        dump(output/"RESULT.json",dict(schema="hepta.mnist.positive-full-path.result.v2",passed=passed,
            plan=PLAN,science=body,errors=errors,failures=ledger.failures,io_failures=ledger.io_failures,
            cost_at_result_snapshot=ledger.snapshot(),max_rss_kib_linux=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            scope="New posthoc independent conditional Pstar/qplus; no model execution or old-q mask repair."))
        dump(output/"MANIFEST.json",dict(complete=passed,excludes=["MANIFEST.json"],members=inventory(output)))
    checkpoint()
    print(json.dumps(dict(passed=passed,work=ledger.counts,cost_through_seal=ledger.snapshot(),
          cost_scope_excludes="Final stdout/teardown and H scheduling/transfer; retain actual H exit and full streams."),
          sort_keys=True,separators=(",",":")))
    return 0 if passed else 1


if __name__=="__main__":
    raise SystemExit(main())
