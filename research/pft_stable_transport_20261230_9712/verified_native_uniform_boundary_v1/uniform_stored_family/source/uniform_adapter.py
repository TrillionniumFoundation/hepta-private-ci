"""One uniform-family bound from three frozen archives and existing proofs."""
from pathlib import Path
import sys
import time
import numpy as np
import uniform_bounds as core
import uniform_evidence as evidence
import uniform_exact as exact
import uniform_io as io

CORE_SHA="9bcc4428b6159c719c839bbdaabd5bf8d284f434f2fee6149aba0c92e34694dd"
CORE_BYTES=10534


def geometry(arrays,metadata,dimensions,trace):
    work=trace["work"]
    d,m,n=(dimensions[k] for k in ("feature","selected","constraints"))
    if (any(type(x) is not int for x in (d,m,n)) or not 5<=d<=768 or m!=d-4 or not 0<=n<=43):
        raise ValueError("fixed row family/dimensions outside protocol")
    data,analytic,coeff=(arrays[k] for k in ("input","analytic","coefficients"))
    shape={"input":{"base_w1":(d,d),"base_w3":(d,),"head":(d,)},
           "analytic":{"C":(n,m),"D":(n,m),"original_selected_head":(m,)},
           "coefficients":{"a0":(d,),"a1":(d,),"v":(d,),"w":(m,)}}
    for role,names in shape.items():
        for name,expected in names.items():
            if arrays[role][name].dtype!=np.dtype("<f8") or arrays[role][name].shape!=expected:
                raise ValueError("used array F64 physical layout mismatch")
    rows=np.arange(4,d,dtype="<i8")
    work["derived_row_index_arrays"]+=1
    cm=metadata["candidate_manifest"]
    if io.array_record(rows)!=cm["candidate_arrays"]["selected_rows"]:
        raise ValueError("fixed selected rows differ from candidate manifest")
    if (io.array_record(coeff["w"])!=io.array_record(analytic["original_selected_head"])
            or io.array_record(coeff["w"])!=io.array_record(data["head"][rows])):
        raise ValueError("fixed stored physical-head direction mapping differs")
    parent={}
    for name in ("base_w1","base_w3"):
        work["original_F32_casts_attempted"]+=1
        with np.errstate(over="raise",invalid="raise"):
            parent[name]=np.array(data[name],dtype="<f4",copy=True,order="C")
        if not np.isfinite(parent[name]).all() or io.array_record(parent[name])!=cm["original_fields"][name]:
            raise ValueError("restored original base field differs from strict parent")
        work["original_F32_casts_completed"]+=1
    arithmetic=trace["exact_geometry_trace"]
    exact.init_trace(arithmetic)
    try:
        gram,w_sq=exact.gram_and_w(coeff,arithmetic)
        if gram!=metadata["gram"] or w_sq!=metadata["c"]:
            raise ValueError("exact fixed-coefficient Gram/head norm differs from solver witness")
        squares={"a0":gram[0][0],"a1":gram[1][1],"v":gram[2][2],"w":w_sq,
            "parent_body":exact.squared_norm(parent["base_w1"][rows],arithmetic),
            "parent_head":exact.squared_norm(parent["base_w3"][rows],arithmetic)}
        C,D=exact.matrix(analytic["C"],arithmetic),exact.matrix(analytic["D"],arithmetic)
        arithmetic.update(status="completed",completed=True)
        return squares,C,D
    except BaseException as exc:
        arithmetic.update(status="failed",completed=False,error_type=type(exc).__name__)
        raise


def audit(request,*,trace=None):
    if trace is not None and (type(trace) is not dict or trace):
        raise ValueError("trace must be None or an empty ordinary dict")
    target={} if trace is None else trace
    target.update(schema="hepta.uniform-storage.file-audit.v1",status="running",completed=False,phase="validation",
        file_read_ledger=[],npz_load_ledger=[],exact_geometry_trace={},uniform_trace={},
        work=dict.fromkeys(("metadata_bindings_attempted","metadata_bindings_completed",
            "original_F32_casts_attempted","original_F32_casts_completed","derived_row_index_arrays",
            "geometry_calls_attempted","geometry_calls_completed","uniform_calls_attempted","uniform_calls_completed",
            "used_array_post_identity_checks"),0),
        candidate_constructions=0,candidate_npz_reads=0,model_forwards=0,optimizer_calls=0,packet_decodes=0,
        logical_io_bytes=None,physical_io_bytes=None,post_binding_attempted=False,post_binding_completed=False)
    started,cpu=time.perf_counter(),time.process_time();post_refs={};work=target["work"]
    try:
        if (sys.byteorder!="little" or sys.float_info.radix!=2 or sys.float_info.mant_dig!=53
                or sys.float_info.max_exp!=1024 or type(request) is not dict
                or set(request)!={"schema","source_roots","artifacts","dimensions"}
                or request["schema"]!="hepta.uniform-storage.request.v1"
                or type(request["source_roots"]) is not dict or set(request["source_roots"])!=set(io.PINS)
                or type(request["artifacts"]) is not dict or set(request["artifacts"])!=evidence.ARTIFACTS
                or type(request["dimensions"]) is not dict or set(request["dimensions"])!={"feature","selected","constraints"}):
            raise ValueError("request/host schema mismatch")
        core_ref={"path":str(Path(core.__file__).resolve()),"bytes":CORE_BYTES,"sha256":CORE_SHA}
        io.read_ref(core_ref,"uniform_core",target,4*1024**2);post_refs["uniform_core"]=core_ref
        target["phase"]="source_bundles";bundles={}
        for role in ("original","global","strict"):
            bundles[role]=io.source_gate(role,request["source_roots"][role],target)
            post_refs.update(bundles[role]["refs"])
        refs=request["artifacts"];target["artifact_sha256"]={k:v["sha256"] for k,v in refs.items()}
        target["phase"]="metadata";documents={}
        for role in sorted(evidence.ARTIFACTS-set(io.WANTED)):
            documents[role]=io.decode_json(io.read_ref(refs[role],role,target,4*1024**2))
            post_refs[role]=refs[role]
        work["metadata_bindings_attempted"]+=1
        metadata=evidence.bind(request,documents,bundles,target)
        work["metadata_bindings_completed"]+=1
        arrays={};before={}
        for role in ("input","analytic","coefficients"):
            target["phase"]="decode_"+role
            arrays[role]=io.load_selected(refs[role],role,metadata["array_manifests"][role],target)
            before[role]=io.records(arrays[role]);post_refs[role]=refs[role]
        target["phase"]="exact_bound_geometry";work["geometry_calls_attempted"]+=1
        squares,C,D=geometry(arrays,metadata,request["dimensions"],target)
        work["geometry_calls_completed"]+=1
        target["phase"]="uniform_family_bound";work["uniform_calls_attempted"]+=1
        answer=core.bound_family(request["dimensions"]["feature"],request["dimensions"]["selected"],
            squares,C,D,metadata["L"],metadata["U"],metadata["u"],trace=target["uniform_trace"])
        work["uniform_calls_completed"]+=1
        private_endpoint=answer.pop("endpoint_maxima_private")
        target["endpoint_summary"]={"count":len(private_endpoint),
            "sha256":io.sha(io.canonical(exact.serializable(private_endpoint))),"values_persisted_here":False}
        for role in ("input","analytic","coefficients"):
            for name,array in arrays[role].items():
                work["used_array_post_identity_checks"]+=1
                if io.array_record(array)!=before[role][name]: raise ValueError("used arrays changed during bound evaluation")
        target.update(completed=True,output=exact.serializable(answer),used_arrays_unchanged=True,
            original_base_selected_norms_not_effective_head=True,
            unneeded_members_bound_by_archive_hash_and_roster_not_decoded=True,
            rounding_contract="Finite binary64/binary32 nearest-even pipeline, gradual underflow, separate multiply/add, as fixed by the bound source.",
            ideal_lower_inherited_from_bound_solver=True,stored_candidate_energy_inherited_from_bound_strict_witness=True,
            all_F32_parameter_optimality_claimed=False)
        return target
    except BaseException as exc:
        target["error_type"]=type(exc).__name__
        raise
    finally:
        target["phase_at_exit"]=target["phase"]
        if post_refs:
            target["post_binding_attempted"]=True
            try:
                for label,ref in sorted(post_refs.items()): io.read_ref(ref,"post:"+label,target)
                target["post_binding_completed"]=True
            except BaseException as exc:
                target.update(completed=False,post_binding_error_type=type(exc).__name__)
                raise
            finally:
                target["status"]="completed" if target["completed"] else "failed"
                target["internal_cost"]={"wall_seconds":time.perf_counter()-started,"cpu_seconds":time.process_time()-cpu}
        else:
            target["status"]="failed"
            target["internal_cost"]={"wall_seconds":time.perf_counter()-started,"cpu_seconds":time.process_time()-cpu}
