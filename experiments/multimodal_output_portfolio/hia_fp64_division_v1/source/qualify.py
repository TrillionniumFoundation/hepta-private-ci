"""One finite private division qualification; no old three-leaf replay."""
import os, sys, json, hashlib, mmap
from pathlib import Path
from evidence_io import Evidence
from runtime_bindings import pinned_inputs, source_guard, loaded_snapshot, preserve_loaded
from build_leaves import ApiCounts, leaves
from fixed_cases import fixed_cases, wire_case, reciprocal_difference
from run_menu import run_fixed_menu
from native_calls import Native

def parent_runtime(e,binding):
    if (binding.get("schema")!="ndu.hia-fp64-division.parent-runtime-binding.v1"
            or binding.get("complete") is not True or binding.get("first_error") is not None
            or binding["source_files"]!=65 or binding["preflight_files"]!=129
            or len(binding["files"])!=31
            or len({x["path"] for x in binding["files"]})!=31):
        raise ValueError("exact successful parent runtime binding")
    observed=[]
    for row in binding["files"]:
        _,actual=e.read(row["path"],row)
        observed.append(actual)
    return observed

def run(root,freeze,created,bootstrap,begin):
    root=Path(root)
    e=Evidence(root,begin)
    e.read_bytes=bootstrap["read_bytes"]
    e.write_bytes=bootstrap["write_bytes"]
    result={"schema":"ndu.hia-fp64-division.qualification-actual.v1","complete":False,
            "source_parent":"a2ccc57f41a53bab74a9f4563e4787dc967ffad0",
            "owner_parent":"ea794dd234b96a14f9db7d1bd914de3ef8167559",
            "parent_result_blob":"82aa7ae34af2c329589ace46f9eeb1c58fa37048",
            "preflight_stdout_blob":"13d6c2af51199300f94f3d2ac3308e26f8a2fcff",
            "compiler_source_files":52,"cases":[],"contract_cases":[],
            "compiler_contract":None,"reference":None,"build_receipts":[],
            "model_calls":0,"full_solver_calls":0,"old_three_leaf_calls":0,
            "same_forward_model_tapes_created":0,"issued_catalog_mutations":0,
            "fallbacks":0,"retries":0,"source_before":[],"source_after":[],
            "preflight_before":[],"preflight_after":[],"parent_runtime_before":[],
            "parent_runtime_after":[],"runtime_before":None,"runtime_after":None,"counts":{},
            "scope":{"native":"118 frozen raw/checked division calls; conditional RNE word semantics",
                     "owner":"fixture and ABI contract only; no live EpisodeCounter",
                     "witness":"actual H-prime and numerator provenance remain upstream",
                     "official_refinement":"UNSUPPORTED/OPEN; this run cannot promote it"}}
    native=None;api=None;preflight=None;config=None;binding=None
    profile_active=False
    try:
        e.event("qualification_started",{"root":str(root),"bootstrap":bootstrap,"freeze":freeze})
        for name in ("BOOTSTRAP.py","BOOTSTRAP.json","REQUEST_STDIN.json","SOURCE_FREEZE.json"):
            _,row=e.read(root/name,maximum=2*1024*1024)
            e.outputs.append(row)
        raw,_=e.read(root/"CONFIG.json",maximum=32768)
        config=json.loads(raw)
        raw,_=e.read(root/"authority/PREFLIGHT.stdout.json",maximum=65536)
        if (len(raw)!=53505 or hashlib.sha256(raw).hexdigest()!=
                "fc7ca84a4b6fa8e2ae12af16e643fcbbfee6c4539d9fda7dbbee7c1f3e777ce3"):
            raise ValueError("original preflight stdout identity")
        preflight=json.loads(raw)
        raw,_=e.read(root/"authority/PARENT_RUNTIME.json",config["parent_runtime_binding"],maximum=65536)
        binding=json.loads(raw)
        if binding["authority"]!=config["parent_result"]:
            raise ValueError("parent original result identity")
        result["preflight_original_H"]=config["preflight_original_H"]
        result["parent_original_H"]=binding["parent_H"]
        if mmap.PAGESIZE!=4096:raise ValueError("predeclared 4096-byte caller pages")
        result["source_before"]=source_guard(e,root,freeze,created)
        result["preflight_before"]=pinned_inputs(e,preflight,config["selectors"])
        result["parent_runtime_before"]=parent_runtime(e,binding)
        sys.path.insert(0,str(root/"compiler"))
        from hepta import hia_agent_assembly, hia_program_native
        if (Path(hia_agent_assembly.__file__).resolve()!=root/"compiler/hepta/hia_agent_assembly.py"
                or Path(hia_program_native.__file__).resolve()!=root/"compiler/hepta/hia_program_native.py"):
            raise ValueError("private compiler module origin")
        exclude={x["path"] for x in preflight["files"]}
        result["runtime_before"]=loaded_snapshot(e,root,exclude)
        e.json("BEFORE.json",{key:result[key] for key in
               ("source_before","preflight_before","parent_runtime_before","runtime_before")})
        api=ApiCounts(root/"compiler")
        if sys.getprofile() is not None:raise ValueError("unexpected existing Python profiler")
        sys.setprofile(api.trace);profile_active=True
        try:
            images,receipts,contract=leaves(e,root,preflight,api)
            result["build_receipts"]=receipts
            result["compiler_contract"]=contract
        finally:
            sys.setprofile(None);profile_active=False
        e.json("BUILT_IMAGES.json",images)
        raw,_=e.read(root/"reference/FIXED_CASES.json",maximum=32768)
        menu=json.loads(raw)
        reference=run_fixed_menu(menu,e.event)
        result["reference"]=reference
        e.json("REFERENCE_RESULT.json",reference)
        if not reference["complete"]:
            raise ValueError("exact reference refused; complete original error/row retained in REFERENCE_RESULT.json")
        if (reference["counts"]["operations"]>config["limits"]["reference_operations"]
                or reference["counts"]["max_integer_bits"]>config["limits"]["reference_integer_bits"]):
            raise ValueError("unchanged owner reference operation/bit cap")
        cases=fixed_cases(menu,reference)
        e.json("DECLARED_NATIVE_CASES.json",[wire_case(row) for row in cases])
        native=Native(e)
        native.prepare(root,images)
        for row in cases:
            actual=native.run(row)
            result["cases"].append(actual)
        checked=[int(x["return_decimal"]) for x in result["cases"] if x["kernel"]=="checked"]
        if {x>>32 for x in checked}!={0,1,2,3,4}:
            raise AssertionError("all full u64 ABI statuses must be observed")
        if {x&0xffffffff for x in checked if x>>32==0}!={0,1,2,3,4}:
            raise AssertionError("all ordinary Core status paths must be observed")
        e.check()
        difference=reciprocal_difference(reference,result["cases"])
        result["contract_cases"].append(difference)
        e.json("DIRECT_VS_RECIPROCAL.json",difference)
        if len(result["cases"])!=118 or reference["counts"]["oracle_calls"]!=76:
            raise AssertionError("frozen 118 native / 76 exact-reference inventory")
        result["contract_cases"].append({"passed":True,"full_u64_observed":True,
               "abi_high32":[0,1,2,3,4],"core_low32":[0,1,2,3,4],
               "scope":"Raw scalar return is not interpreted as packed ABI status"})
        e.json("NATIVE_ROWS.json",result["cases"])
        e.json("COVERAGE.json",{"raw_pairs":48,"checked_pairs":48,"abi_cases":12,
               "mxcsr_additional":10,"native_rows":118,"oracle_calls":76,
               "identity_audits":1,"contract_cases":result["contract_cases"],"scope":result["scope"]})
        result["complete"]=True
    except BaseException as error:
        e.fail("qualification",error)
        result["complete"]=False
    finally:
        e.finalization()
        if profile_active:e.cleanup("profiler-reset",lambda:sys.setprofile(None))
        if native is not None:
            native.close()
            result["counts"]["native"]=native.counts
            if result["complete"] and native.counts!={
                    "image_load_attempts":3,"image_loads":3,"native_intents":118,"native_returns":118,
                    "shim_get":474,"shim_set":237,"shim_mask":1,"mprotect":128,
                    "by_kernel":{"raw":53,"checked":65}}:
                e.fail("native-counts",AssertionError("actual call inventory differs"))
        result["counts"]["compiler"]={} if api is None else api.counts
        result["counts"]["build"]={} if api is None else api.work
        result["counts"]["exact_reference"]=({} if result["reference"] is None
                                               else result["reference"]["counts"])
        result["counts"]["reciprocal_identity_audits"]=sum(
                x.get("identity_audits",0) for x in result["contract_cases"])
        def after_source():
            result["source_after"]=source_guard(e,root,freeze,created)
        e.cleanup("source-after",after_source)
        if preflight is not None and config is not None:
            def after_preflight():
                result["preflight_after"]=pinned_inputs(e,preflight,config["selectors"])
            e.cleanup("preflight-after",after_preflight)
            def after_runtime():
                result["runtime_after"]=loaded_snapshot(e,root,{x["path"] for x in preflight["files"]})
                if result["runtime_before"] is not None:
                    preserve_loaded(result["runtime_before"],result["runtime_after"])
            e.cleanup("runtime-after",after_runtime)
        if binding is not None:
            def after_parent_runtime():
                result["parent_runtime_after"]=parent_runtime(e,binding)
            e.cleanup("parent-runtime-after",after_parent_runtime)
        e.cleanup("after-retention",lambda:e.json("AFTER.json",{key:result[key] for key in
                  ("source_after","preflight_after","parent_runtime_after","runtime_after")}))
        e.cleanup("count-retention",lambda:e.json("ACTUAL_COUNTS.json",result["counts"]))
    try:
        return e.finish(result)
    except BaseException as error:
        e.fail("final-result-retention",error)
        print(json.dumps({"schema":"ndu.hia-fp64-division.finalization-prefix.v1",
              "complete":False,"first_error":e.first_error,"late_errors":e.late_errors,
              "outputs":e.outputs,"read_records":e.read_records,"counts":result["counts"]},
              sort_keys=True,separators=(",",":"),allow_nan=False),flush=True)
        return 1
