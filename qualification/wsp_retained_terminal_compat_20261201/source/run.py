"""New terminal-only compatibility identity; whole body includes waited Rust CPU."""
import time
START_CPU,START_WALL=time.process_time(),time.monotonic()
import hashlib
import importlib
import json
import os
from pathlib import Path
import resource
import sys
import traceback

def pin(raw):return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())

def main():
    protocol_path,protocol_sha,config_path,output,assets,cache_root,native_executable=sys.argv[1:]
    raw=Path(protocol_path).read_bytes()
    if pin(raw)["sha256"]!=protocol_sha:raise ValueError("numeric protocol whole pin")
    p=json.loads(raw)
    if p["status"]!="FROZEN_FOR_ONE_LEGACY_TERMINAL_COMPAT_QUALIFICATION":
        raise ValueError("DRAFT numeric source is not authorized to read inputs")
    if p["input_manifest"] is None:raise ValueError("exact private input paths must be frozen")
    source=Path(__file__).resolve().parent
    if not sys.flags.isolated or not sys.flags.no_site or not sys.dont_write_bytecode:
        raise ValueError("isolated -I -B -S child")
    if p["body_budget"]!=dict(cpu_seconds=300,wall_seconds=360):
        raise ValueError("fixed new numeric budget including setup")
    if (p["entry_cpu_rlimit"]!=[310,315] or p["entry_address_space_bytes"]!=2<<30
            or p["entry_file_size_bytes"]!=32<<20):
        raise ValueError("literal child CPU/address-space/file-size contract")
    resource.setrlimit(resource.RLIMIT_CPU,(310,315))
    resource.setrlimit(resource.RLIMIT_AS,(2<<30,2<<30))
    resource.setrlimit(resource.RLIMIT_FSIZE,(32<<20,32<<20))
    for name,expected in p["source_files"].items():
        path=source/name
        if path.is_symlink() or not path.is_file() or pin(path.read_bytes())!=expected:
            raise ValueError("whole numeric source closure")
    names=("qualification_io","public_setup","retained_inputs","numeric_capsule","product_layout",
        "qualify","binary64_literal49","own_context","cohort_contract","value_graph","data_contract",
        "cached_prefix","terminal_bridge","native_once")
    if any(n in sys.modules for n in names):raise ValueError("no preloaded scientific module")
    sys.path.insert(0,str(source))
    from qualification_io import Store,read,parsed
    store=Store(output)
    work={};progress={"phase":"whole_input_byte_authentication","private_arrays_decoded":0}
    modules={};ctx=None;before=None;error=None;result=None;F=None;reader=None;site=None;wheel=None
    def waited_cpu():
        children=resource.getrusage(resource.RUSAGE_CHILDREN)
        return children.ru_utime+children.ru_stime
    def body_cpu():
        own=resource.getrusage(resource.RUSAGE_SELF)
        return own.ru_utime+own.ru_stime+waited_cpu()
    def budget():
        if body_cpu()>300 or time.monotonic()-START_WALL>360:
            raise TimeoutError("complete qualification body300 inclusiveCPU/360wall including setup and waited native leaves")
    try:
        config_raw=read(config_path,p["input_manifest"],65536);config=parsed(config_raw)
        if set(config)!=set(p["whole_inputs"]) or len(config)!=6:
            raise ValueError("exact six original private Dataset files")
        store.put("INPUT_MANIFEST.original.json",config_raw)
        raw_inputs={n:read(config[n],expected,32<<20) for n,expected in p["whole_inputs"].items()}
        store.json("SIX_INPUT_FILES_AUTHENTICATED.json",dict(files=p["whole_inputs"],
            private_arrays_decoded=0,provider_authority_from_external_frozen_receipt=True))
        budget()
        import cached_prefix as C
        if Path(C.__file__).resolve()!=source/"cached_prefix.py":raise ValueError("cache admission source origin")
        cached_members=C.bytes_only(cache_root,p,store,work)
        native_raw=read(native_executable,p["native_terminal"]["elf"],1<<20)
        if (native_raw[:6]!=b"\x7fELF\x02\x01" or int.from_bytes(native_raw[18:20],"little")!=62):
            raise ValueError("fixed existing x86-64 ELF")
        if not os.access(native_executable,os.X_OK):raise ValueError("pre-staged native executable permission")
        store.json("NATIVE_ELF_BEFORE_PRIVATE.json",dict(elf=p["native_terminal"]["elf"],
            source=p["native_terminal"]["source"],executed=False))
        import public_setup as S
        if Path(S.__file__).resolve()!=source/"public_setup.py":raise ValueError("public setup origin")
        p["_actual_protocol_sha256"]=protocol_sha
        progress["phase"]="public_setup"
        setup_cpu,setup_wall=time.process_time(),time.monotonic()
        F,before,reader,site,wheel,seal=S.prepare(raw_inputs,p,assets,store,budget,progress)
        import terminal_bridge as T
        if Path(T.__file__).resolve()!=source/"terminal_bridge.py":raise ValueError("terminal source origin")
        native_public=T.public_capsule(before,p,store)
        C.profile_gate(cached_members,before,store)
        budget()
        if time.process_time()-setup_cpu>15 or time.monotonic()-setup_wall>20:
            raise TimeoutError("whole public setup including native metadata15CPU/20wall")
        store.json("COMPAT_PUBLIC_SETUP_SEAL.json",dict(public_numpy_seal=seal,
            native_public_capsule=native_public,
            cache_numeric_comparison=store.files["CACHE_NUMERIC_PROFILE_COMPARISON.json"],
            private_arrays_decoded=0,ELF_executed=False,complete=True,
            cpu_seconds=time.process_time()-setup_cpu,wall_seconds=time.monotonic()-setup_wall))
        progress.update(phase="retained_byte_containers",public_profile_seal=seal)
        # Only after the raw public profile and accepted seal are durable may
        # scientific imports, graph JSON, parameter arrays or original NPY decode.
        for name in names:
            module=importlib.import_module(name);modules[name]=module
            if Path(module.__file__).resolve()!=source/(name+".py"):
                raise ValueError("complete source import origin")
        I=modules["retained_inputs"]
        admitted=I.bytes_only(raw_inputs,p,work)
        store.put("OLD_RUNTIME_PROFILE.original.json",admitted["old_runtime_raw"])
        store.json("ALL_INPUT_BYTES_AUTHENTICATED.json",dict(whole_inputs=p["whole_inputs"],
            original_leaf_locations=admitted["locations"],work=dict(work),
            public_profile_seal=seal))
        progress.update(phase="private_array_decode",private_array_decode_started=True,
            private_array_decode_complete=False)
        progress.pop("private_arrays_decoded",None)
        base,heads,worlds=I.decode(admitted,p,work,store)
        progress["private_array_decode_complete"]=True
        semantic={name:dict(spec,path=str(source/spec["path"])) for name,spec in p["semantic_sources"].items()}
        ctx=modules["own_context"].load(semantic)
        progress.update(phase="cached_prefix_decode",cached_decode_started=True,cached_decode_complete=False)
        cache=C.decode(cached_members,worlds,heads,store,work)
        progress["cached_decode_complete"]=True
        terminal=modules["terminal_bridge"].Terminal(native_executable,Path(output).parent/"native_leafs",p,
            store,work,progress,budget,lambda:360-(time.monotonic()-START_WALL))
        result=modules["qualify"].run(worlds,base,heads,ctx,store,work,budget,progress,cache,terminal)
        terminal.authenticate_elf()
        after=F.capture(reader,p["retained_references"]["numeric_reader"],site,wheel)
        store.json("NUMERIC_AFTER.json",after)
        if F.comparable(after)!=F.comparable(before):raise ValueError("numeric identity changed")
        budget()
    except BaseException as exc:
        error=exc;result=dict(status="FAILED",error=dict(type=type(exc).__name__,message=str(exc)[:2048]),automatic_retry=False)
        try:
            store.json("FAILED_RETURNED_PREFIX.json",dict(progress=progress,work=work,
                original_work=None if "value_graph" not in modules else dict(modules["value_graph"].WORK),
                arithmetic=None if ctx is None else dict(ctx.arithmetic_audit)))
            store.put("TRACEBACK.txt",traceback.format_exc().encode())
        except BaseException as retention:
            result["prefix_retention_error"]=dict(type=type(retention).__name__,message=str(retention)[:512])
    finally:
        if result is None:result=dict(status="FAILED")
        try:store.finalize_journals()
        except BaseException as exc:
            result["status"]="FAILED";result["journal_finalization_error"]=dict(type=type(exc).__name__,message=str(exc)[:512])
        result.update(schema="hepta-fresh5-retained-legacy-terminal-compat-result-v1",
            prior_numeric235_status="FAILED_UNCHANGED",
            body_waited_children_cpu_before_final=waited_cpu(),
            body_inclusive_cpu_before_final=body_cpu(),
            body_cpu_scope="Self plus already waited native children; outer wait4 is the complete total, not an additional charge.",
            protocol_sha256=protocol_sha,work=work,progress=progress,
            original_work=None if "value_graph" not in modules else dict(modules["value_graph"].WORK),
            arithmetic_audit=None if ctx is None else dict(ctx.arithmetic_audit),
            artifacts=dict(store.files),self_cpu_before_final=time.process_time(),
            wall_before_final=time.monotonic()-START_WALL,whole_owner_required=True,
            final_write_and_interpreter_tail_in_external_wait4=True,
            new_entropy=0,new_models_trained=0,new_DP=0,new_reference_heads=0,
            no_cross_host_or_arbitrary_new_state_proof=True,production_adoption=False)
        store.json("RESULT.json",result)
    if error is not None:raise error
    if result["status"]!="COMPLETE":raise RuntimeError("numeric qualification incomplete")

if __name__=="__main__":main()
