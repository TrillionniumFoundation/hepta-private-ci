"""Future metadata only: source/runtime bytes and Python AST; no SDK or cases."""
import time
START_NS=time.monotonic_ns()
import argparse,ast,json,os,resource,signal,sys,traceback
from pathlib import Path

def main():
    def stop(*_):raise TimeoutError("fixed NDU metadata wall/CPU")
    signal.signal(signal.SIGALRM,stop);signal.signal(signal.SIGXCPU,stop);signal.signal(signal.SIGTERM,stop)
    deadline=START_NS+45_000_000_000
    signal.setitimer(signal.ITIMER_REAL,max(.001,(deadline-time.monotonic_ns())/1e9))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    resource.setrlimit(resource.RLIMIT_CPU,(30,31))
    resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456))
    resource.setrlimit(resource.RLIMIT_FSIZE,(8*1024**2,8*1024**2))
    os.umask(0o077)
    a=argparse.ArgumentParser();a.add_argument("--source-freeze-sha256",required=True)
    a.add_argument("--generation-binding-sha256",required=True)
    args=a.parse_args()
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    from qualification_common import ROOT,CF,SUPPLEMENT,RUNTIME,LD,Inputs,need,create,wire,sha
    out=ROOT/"metadata_once"
    need(not out.exists(),"FRESH_METADATA_NAMESPACE")
    out.mkdir(mode=0o700)
    create(out/"INTENT.json",wire({"schema":"hepta.original379-real3.metadata-intent.v1",
      "source_freeze_sha256":args.source_freeze_sha256,
      "scope":"source byte/runtime identity and Python AST only",
      "HIA_module_imports":0,"Core_JSON_metadata_parse_planned":2,"HIA_verifier_compiler_VM_native":0,"case_reference_calls":0,"automatic_retry":False}))
    binding=None;error=None;status=1;ast_records=[]
    try:
        binding=Inputs(args.source_freeze_sha256,deadline,args.generation_binding_sha256)
        for path,desc in sorted(binding.frozen.items()):
            if Path(path).is_relative_to(ROOT/"source") and path.endswith(".py"):
                raw=binding.bytes(path)
                ast.parse(raw,filename=path)
                ast_records.append({"path":path,"bytes":desc["bytes"],"sha256":desc["sha256"]})
        need(not any(n=="hepta" or n.startswith("hepta.") or n in
             ("reference_original379","real_fields","parameter_clone","real_owner_controller",
              "qualification_phase","raw_runner_custody","runner_custody","native_owner_integration")
             for n in sys.modules),"NO_SDK_OR_CASE_MODULE_IMPORTED")
        binding.due()
        result={"schema":"hepta.original379-real3.actual-metadata.v1","metadata_pass":True,
          "source_freeze_sha256":args.source_freeze_sha256,
          "environment":binding.environment,"generation_binding":binding.generation_binding,
          "generated_core":binding.core_descriptor,"compiler_freeze":CF,"resource_supplement":SUPPLEMENT,
          "runtime_basis":RUNTIME,"linker":LD,"verified_inputs":binding.frozen,
          "real_private_inputs":binding.input_bindings,"real_private_input_count":5,
          "parameter_SQL_connections":0,"private_parameter_clone_created":False,
          "verified_input_count":len(binding.frozen),
          "verified_input_bytes":sum(d["bytes"] for d in binding.frozen.values()),
          "Python_AST_only":ast_records,"Python_AST_count":len(ast_records),
          "explicit_bound_IO":dict(binding.counts),
          "HIA_module_imports":0,"Core_JSON_metadata_parses":2,"HIA_parse_verify_compile":0,"SDK_constructors":0,
          "case_constructions":0,"independent_integer_reference_calls":0,"VM_calls":0,"native_calls":0,
          "models":0,"sampling":0,"gradients":0,"scientific_execution_admitted":False,
          "elapsed_before_result_fsync_seconds":(time.monotonic_ns()-START_NS)/1e9,
          "CPU_prefix_since_process_start_seconds":resource.getrusage(resource.RUSAGE_SELF).ru_utime+
             resource.getrusage(resource.RUSAGE_SELF).ru_stime,
          "cost_prefixes_not_additive":True,"actual_outer_exit_required":True}
        create(out/"RESULT.json",wire(result));binding.due();status=0
    except BaseException as exc:
        error={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}
        create(out/"FAILURE.json",wire({"error":error,"completed_AST":ast_records,
          "explicit_bound_IO":getattr(binding,"counts",{}),"retry_performed":False}))
    terminal={"schema":"hepta.original379-real3.metadata-terminal.v1","exit_code_planned":status,
      "error":error,"elapsed_before_terminal_fsync_seconds":(time.monotonic_ns()-START_NS)/1e9,
      "source_freeze_sha256":args.source_freeze_sha256,"actual_outer_exit_required":True}
    create(out/"TERMINAL.json",wire(terminal))
    need(time.monotonic_ns()<deadline,"METADATA_FSYNC_WITHIN_ORIGINAL_DEADLINE")
    print(json.dumps({"metadata_pass":status==0,"terminal_path":str(out/"TERMINAL.json")},sort_keys=True))
    return status

if __name__=="__main__":raise SystemExit(main())
