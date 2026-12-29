"""One finite private qualification. Imported only after source byte admission."""
import os, sys, json, hashlib, mmap
from pathlib import Path
from evidence_io import Evidence
from runtime_bindings import pinned_inputs, source_guard, loaded_snapshot, preserve_loaded
from build_leaves import ApiCounts, leaves
from fixed_cases import fixed_cases, ALL_GROUPS, wire_case
from fp64_reference import COUNTS as ORACLE_COUNTS
from native_calls import Native

def digest_words(words):
    return hashlib.sha256(b"".join(x.to_bytes(8,"little") for x in words)).hexdigest()

def fixture_authority(expected,submitted,words):
    if submitted!=expected or submitted["words_sha256"]!=digest_words(words):
        raise ValueError("fixture identity binding refused")

def contract_guards(e,cases,native):
    """A caller-side fixture guard, not a claim of real model/owner authority."""
    r=cases[0]
    base={"profile":"fixed-fixture-v1","source":"frozen-96-cases",
          "forward":"fixture-forward-0","row":"residual-first",
          "words_sha256":digest_words(r["words"])}
    counts=dict(native.counts)
    wrong=list(r["words"]);wrong[3]=0x3ff0000000000000
    try:fixture_authority(base,dict(base),wrong)
    except ValueError as error:
        r08={"id":"R08","passed":True,"native_calls":0,"error":str(error),
             "expected":base,"submitted_words_hex":[f"{x:016x}" for x in wrong],
             "scope":"fixture identity only; logcosh truth and real model authority remain open"}
    else:raise AssertionError("changed finite witness accepted")
    v=next(x for x in cases if x["group"]=="V01")
    saved=dict(base,row="seven-fields",words_sha256=digest_words(v["words"]))
    attempts=[]
    for field in ("profile","source","forward","row"):
        submitted=dict(saved);submitted[field]+="-other"
        try:fixture_authority(saved,submitted,v["words"])
        except ValueError as error:attempts.append({"changed":field,"error":str(error)})
        else:raise AssertionError("mismatched saved-partial fixture accepted")
    if native.counts!=counts:raise AssertionError("identity guard invoked native")
    v04={"id":"V04","passed":True,"native_calls":0,"attempts":attempts,
         "scope":"same fixture-row identity; no genuine same-forward model tape is constructed"}
    e.json("CONTRACT_GUARDS.json",[r08,v04])
    return [r08,v04]

def run(root,freeze,created,bootstrap,begin):
    root=Path(root)
    e=Evidence(root,begin)
    e.read_bytes=bootstrap["read_bytes"]
    e.write_bytes=bootstrap["write_bytes"]
    result={"schema":"ndu.hia-fp64-leaves.qualification-actual.v1","complete":False,
            "source_parent":"403063d8892c787822b97875673c39fe97b943bd",
            "preflight_stdout_blob":"13d6c2af51199300f94f3d2ac3308e26f8a2fcff",
            "compiler_source_files":52,"cases":[],"contract_cases":[],
            "build_receipts":[],"model_calls":0,"full_solver_calls":0,
            "same_forward_model_tapes_created":0,"issued_catalog_mutations":0,
            "fallbacks":0,"retries":0,"source_before":[],"source_after":[],
            "preflight_before":[],"preflight_after":[],"runtime_before":None,
            "runtime_after":None,"counts":{},
            "scope":{"native":"96 frozen calls of three research leaves; conditional RNE word semantics",
                     "owner":"fixture refusal/order/prefix checks only, no live EpisodeCounter",
                     "witness":"ell/t and seven partials are caller inputs, not derived/validated here",
                     "official_refinement":"UNSUPPORTED/OPEN; this run does not invoke or promote it"}}
    native=None;api=None;preflight=None;config=None
    profile_active=False
    try:
        e.event("qualification_started",{"root":str(root),"bootstrap":bootstrap,
                                         "freeze":freeze})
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
        result["preflight_original_H"]=config["preflight_original_H"]
        if mmap.PAGESIZE!=4096:raise ValueError("predeclared 4096-byte caller pages")
        result["source_before"]=source_guard(e,root,freeze,created)
        result["preflight_before"]=pinned_inputs(e,preflight,config["selectors"])
        sys.path.insert(0,str(root/"compiler"))
        # These are the exact copied research compiler modules, never installed service modules.
        from hepta import hia_agent_assembly, hia_program_native
        if (Path(hia_agent_assembly.__file__).resolve()!=root/"compiler/hepta/hia_agent_assembly.py"
                or Path(hia_program_native.__file__).resolve()!=root/"compiler/hepta/hia_program_native.py"):
            raise ValueError("private compiler module origin")
        exclude={x["path"] for x in preflight["files"]}
        result["runtime_before"]=loaded_snapshot(e,root,exclude)
        e.json("BEFORE.json",{key:result[key] for key in
               ("source_before","preflight_before","runtime_before")})
        api=ApiCounts(root/"compiler")
        if sys.getprofile() is not None:raise ValueError("unexpected existing Python profiler")
        sys.setprofile(api.trace);profile_active=True
        try:
            images,receipts=leaves(e,root,preflight,api)
            result["build_receipts"]=receipts
        finally:
            sys.setprofile(None);profile_active=False
        e.json("BUILT_IMAGES.json",images)
        native=Native(e)
        native.prepare(root,images)
        cases=fixed_cases()
        e.json("DECLARED_NATIVE_CASES.json",[wire_case(row) for row in cases])
        result["contract_cases"].extend(contract_guards(e,cases,native))
        for index,row in enumerate(cases):
            before_slope=native.counts["by_kernel"]["slope"]
            actual=native.run(row)
            result["cases"].append(actual)
            if index==0:
                accepted=(actual["return_decimal"]=="0"
                          and actual["output_words_hex"][1]=="0000000000000000")
                if not accepted or native.counts["by_kernel"]["slope"]!=before_slope:
                    raise AssertionError("residual accepted branch performed slope")
                result["contract_cases"].append({"id":"S05","passed":True,
                    "actual_residual_row":row["id"],"slope_calls_in_branch":0,
                    "scope":"actual residual return drives fixture early acceptance; full nonlinear solver remains open"})
                e.event("residual_early_acceptance",result["contract_cases"][-1])
        returns=[int(x["return_decimal"]) for x in result["cases"]]
        if {x>>32 for x in returns}!={0,1,2,3,4}:
            raise AssertionError("all full u64 ABI statuses must be observed")
        if {x&0xffffffff for x in returns if x>>32==0}!={0,1,2,3,4}:
            raise AssertionError("all ordinary Core status paths must be observed")
        result["contract_cases"].extend([
            {"id":"A04","passed":True,"full_u64_observed":True,
             "abi_high32":[0,1,2,3,4],"core_low32":[0,1,2,3,4]},
            {"id":"P01","passed":True,"original_result":"P01_RESULT.json",
             "scope":"private-v9 rejection only; no official profile call"}])
        seen={x["group"] for x in result["cases"]}|{x["id"] for x in result["contract_cases"]}
        if seen!=set(ALL_GROUPS) or len(result["cases"])!=96:
            raise AssertionError("24-design/96-call coverage changed")
        if ORACLE_COUNTS["oracle_calls"]!=63:
            raise AssertionError("predeclared exact-oracle call count changed")
        e.json("NATIVE_ROWS.json",result["cases"])
        e.json("DESIGN_COVERAGE.json",{"groups":list(ALL_GROUPS),
               "native_rows":96,"contract_cases":result["contract_cases"],
               "scope":result["scope"]})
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
                    "image_load_attempts":4,"image_loads":4,"native_intents":96,"native_returns":96,
                    "shim_get":386,"shim_set":193,"shim_mask":1,"mprotect":186,
                    "by_kernel":{"residual":42,"slope":32,"scale7":22}}:
                e.fail("native-counts",AssertionError("actual call inventory differs"))
        result["counts"]["compiler"]={} if api is None else api.counts
        result["counts"]["build"]={} if api is None else api.work
        result["counts"]["exact_reference"]=dict(ORACLE_COUNTS)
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
        e.cleanup("after-retention",lambda:e.json("AFTER.json",{key:result[key] for key in
                  ("source_after","preflight_after","runtime_after")}))
        e.cleanup("count-retention",lambda:e.json("ACTUAL_COUNTS.json",result["counts"]))
    try:
        return e.finish(result)
    except BaseException as error:
        e.fail("final-result-retention",error)
        print(json.dumps({"schema":"ndu.hia-fp64-leaves.finalization-prefix.v1",
              "complete":False,"first_error":e.first_error,"late_errors":e.late_errors,
              "outputs":e.outputs,"read_records":e.read_records,"counts":result["counts"]},
              sort_keys=True,separators=(",",":"),allow_nan=False),flush=True)
        return 1
