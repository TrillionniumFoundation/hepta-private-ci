"""One supplied partition through the original graph/head/DP and durable writer.

No entropy, head selection, resampling, retry, cross-job budget borrowing or
provider impersonation. The official terminal and complete collection remain
independent requirements, even when this process returns normally.
"""
import base64
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import sys
import time
import traceback

ROOT=Path(__file__).resolve().parent


def cpu():
    a,b=resource.getrusage(resource.RUSAGE_SELF),resource.getrusage(resource.RUSAGE_CHILDREN)
    return a.ru_utime+a.ru_stime+b.ru_utime+b.ru_stime


def main(job,input_root,origin,source_root=ROOT,output_root=Path("retained"),dependency_preparation=None):
    root=Path(source_root).resolve();output_root=Path(output_root)
    raw=(root/"CLOUD_PROTOCOL.json").read_bytes()
    if len(raw)>65536 or hashlib.sha256(raw).hexdigest()!=job["protocol_sha256"]:
        raise ValueError("complete frozen public protocol")
    pre=json.loads(raw)
    if pre["status"]!="FROZEN_FOR_ONE_STUDY" or pre["cohort"] is None or pre["resource_admission"] is None:
        raise ValueError("four-job scientific glue remains DRAFT")
    if pre.get("dependencies_required") and dependency_preparation is None:
        raise ValueError("owned NumPy preparation is required before research import")
    helper=root/"cloud_source.py";expected=pre["files"]["cloud_source.py"]
    data=helper.read_bytes()
    if (helper.is_symlink() or len(data)!=expected["bytes"]
            or hashlib.sha256(data).hexdigest()!=expected["sha256"] or "cloud_source" in sys.modules):
        raise ValueError("source helper identity before import")
    spec=importlib.util.spec_from_file_location("cloud_source",helper)
    authority=importlib.util.module_from_spec(spec);sys.modules["cloud_source"]=authority;spec.loader.exec_module(authority)
    authority.origin_check(origin,cpu)
    if (not sys.dont_write_bytecode or sys.byteorder!="little"
            or resource.getrlimit(resource.RLIMIT_CPU)!=(480,485)
            or resource.getrlimit(resource.RLIMIT_AS)!=(2147483648,2147483648)
            or resource.getrlimit(resource.RLIMIT_FSIZE)!=(134217728,134217728)):
        raise ValueError("fixed formal cloud process limits")
    mode=lambda:None
    outer_work,batch_work={},{}
    def budget():
        mode()
        if cpu()>480 or time.monotonic()-origin["monotonic"]>540:
            raise TimeoutError("whole job480CPU/540wall; no continuation or replacement")
    budget();protocol,modules=authority.authenticate(root,job,raw);budget()
    N,F,R,dc,vg=map(modules.__getitem__,("cloud_numeric","frame_groups","run_batch","data_contract","value_graph"))
    if any(vg.WORK.values()):raise ValueError("fresh numerical module counters")
    if protocol.get("dependencies_required"):
        outer_work["dependency_verifications_attempted"]=1
        modules["cloud_dependencies"].verify(dependency_preparation,protocol,origin)
        outer_work["dependency_verifications_completed"]=1;budget()
    setup=dict(schema="hepta-upper-cloud-execution-v1",stage="SOURCE_AUTHENTICATED",
        protocol_sha256=job["protocol_sha256"],job_header=job,origin=origin,
        compilation=None,numeric_before=None,numeric_after=None,source_imports_complete=True,
        dependency_preparation=dependency_preparation,
        formal_provider_authentication=False,scientific_qualification=False,
        entropy_draws=0,new_candidates=0,parameter_writes=0,production_adoptions=0)
    class Scope(F.Groups):
        def finish(self,record):
            nonlocal mode
            setup["stage"]="FINAL_NUMERIC_SOURCE_GATE"
            capsule,newmode=N.observe(reader,compiled["binary"],outer_work);mode=newmode
            if not N.same(before,capsule):raise ValueError("same-job numerical capsule changed")
            for name,item in protocol["files"].items():authority.read(authority.path(root,name),item)
            setup["numeric_after"]=capsule
            setup["work_prefix_before_final_retention"]=dict(outer_work)
            setup["cost_prefix_before_final_retention"]=dict(cpu_seconds=cpu(),wall_seconds=time.monotonic()-origin["monotonic"])
            setup["stage"]="ALL512_SCIENTIFIC_CALLS_COMPLETED"
            setup_bytes=F.J.canonical(setup)
            record["cloud_setup"]=dict(manifest_field="cloud_setup",bytes=len(setup_bytes),
                sha256=authority.digest(setup_bytes))
            self.manifest["cloud_setup"]=setup
            return super().finish(record)
    groups=Scope(output_root,batch_work,budget)
    reader=output_root.parent/"numeric"/"reader.so";reader.parent.mkdir(mode=0o700,exist_ok=False)
    compiled,before=None,None
    def compiler_outputs():
        result={}
        for suffix in (".so",".stdout",".stderr",".json"):
            path=reader if suffix==".so" else reader.with_suffix(suffix)
            if not path.exists():continue
            if path.is_symlink():raise ValueError("owned compiler evidence")
            with path.open("rb") as stream:raw_output=stream.read(65537)
            if len(raw_output)>65536:raise ValueError("bounded compiler evidence")
            result[suffix]=dict(bytes=len(raw_output),sha256=authority.digest(raw_output),
                base64=base64.b64encode(raw_output).decode("ascii"))
        return result
    def retained_setup():
        setup["outer_work_prefix"]=dict(outer_work)
        setup["cost_prefix"]=dict(cpu_seconds=cpu(),wall_seconds=time.monotonic()-origin["monotonic"])
        groups.manifest["cloud_setup"]=setup
        groups._manifest()
    try:
        setup["stage"]="PUBLIC_READER_COMPILATION_STARTED";retained_setup()
        compiled=N.compile_reader(root/"mxcsr_reader.c",protocol["files"]["mxcsr_reader.c"]["sha256"],
            reader,outer_work,budget)
        setup["compilation"]=compiled
        setup["compiler_outputs"]=compiler_outputs()
        before,mode=N.observe(reader,compiled["binary"],outer_work)
        if dependency_preparation is not None and before["numpy_extension_sha256"]!=dependency_preparation["record"]["numpy_extension"]["sha256"]:
            raise ValueError("numerical capsule did not observe the prepared wheel")
        setup["numeric_before"]=before;setup["stage"]="NUMERIC_PROFILE_OBSERVED";retained_setup()
        import numpy as np
        base,heads,head_pins,seeds,pins=authority.inputs(input_root,job,protocol,np,dc)
        setup["input_pins"]=pins;setup["stage"]="FIXED_INPUTS_AUTHENTICATED"
        outer_work["private_input_bytes_authenticated"]=sum(p["bytes"] for p in pins.values())
        retained_setup();budget()
        semantic={name:dict(path=str(authority.path(root,item["path"])),bytes=item["bytes"],sha256=item["sha256"])
            for name,item in protocol["semantic"].items()}
        outer_work["semantic_context_loads_attempted"]=1
        ctx=modules["own_context"].load(semantic)
        outer_work["semantic_context_loads_completed"]=1;budget()
        def retention_factory(path,work,callback):
            if Path(path).resolve()!=groups.root.resolve() or work is not batch_work or callback is not budget:
                raise ValueError("single already-owned retention instance")
            return groups
        result=R.run_batch(groups.root,seeds,job["partition"],protocol["schedule_fields"],base,heads,head_pins,
            protocol["original_world_state_cap"],ctx,vg,modules["exact_dag_certificate"],dc,batch_work,
            budget,retention_factory=retention_factory)
        budget()
        return dict(schema="hepta-upper-cloud-body-result-v1",body_completed=True,fit=job["fit"],domain=job["domain"],
            complete_worlds=result["complete_worlds"],complete_states=result["complete_states"],
            retention=result["retention"],original_work=dict(vg.WORK),batch_work=batch_work,
            outer_work_prefix=dict(outer_work),cpu_prefix_seconds=cpu(),wall_prefix_seconds=time.monotonic()-origin["monotonic"],
            official_terminal_and_full_collection_required=True,statistical_qualification=False)
    except BaseException:
        setup["stage"]="FAILED_OR_UNKNOWN";setup["error"]=traceback.format_exc()[-8192:]
        try:setup["compiler_outputs_observed_after_failure"]=compiler_outputs()
        except BaseException:setup["compiler_output_capture_error"]=traceback.format_exc()[-1024:]
        setup["original_work_prefix"]=dict(vg.WORK);setup["batch_work_prefix"]=dict(batch_work)
        if not groups.failed and not groups.finished:
            try:retained_setup()
            except BaseException:outer_work["failure_metadata_ack_unknown"]=1
        raise


if __name__=="__main__":
    result=main(SEALED_JOB,SEALED_INPUTS,SCIENTIFIC_ORIGIN,dependency_preparation=DEPENDENCY_PREPARATION)
    print(json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False))
