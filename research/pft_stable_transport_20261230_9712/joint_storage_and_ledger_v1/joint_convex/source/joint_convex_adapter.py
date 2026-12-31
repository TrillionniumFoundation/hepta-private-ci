"""One full feasible-kappa scalar solve from two selectively decoded bound archives."""
from fractions import Fraction as F
from pathlib import Path
import sys
import time
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent/"solver_source"))
import convex_joint as core
import uniform_evidence as evidence
import uniform_exact as exact
import uniform_io as io

CORE_SHA="c6b4f0ec1d439e7569255a30e8c5eaf7ffb93f93c67378361684274bd8b76657"
CORE_BYTES=6385
ARCHIVES=("analytic","coefficients")


def geometry(arrays,metadata,dimensions,trace):
    work=trace["work"]
    d,m,n=(dimensions[k] for k in ("feature","selected","constraints"))
    if any(type(x) is not int for x in (d,m,n)) or not 5<=d<=768 or m!=d-4 or not 0<=n<=43:
        raise ValueError("fixed coefficient dimensions outside protocol")
    analytic,coeff=arrays["analytic"],arrays["coefficients"]
    shapes={"analytic":{"C":(n,m),"D":(n,m),"original_selected_head":(m,)},
            "coefficients":{"a0":(d,),"a1":(d,),"v":(d,),"w":(m,)}}
    for role,names in shapes.items():
        for name,shape in names.items():
            array=arrays[role][name]
            if array.dtype!=np.dtype("<f8") or array.shape!=shape or not np.isfinite(array).all():
                raise ValueError("used array finite F64 layout differs")
    rows=np.arange(4,d,dtype="<i8");work["derived_row_index_arrays"]+=1
    if io.array_record(rows)!=metadata["candidate_manifest"]["candidate_arrays"]["selected_rows"]:
        raise ValueError("fixed selected row identity differs")
    if io.array_record(coeff["w"])!=io.array_record(analytic["original_selected_head"]) or np.any(coeff["w"]==0):
        raise ValueError("physical w direction differs or includes an unselected zero")
    arithmetic=trace["exact_geometry_trace"];exact.init_trace(arithmetic)
    try:
        gram,c=exact.gram_and_w(coeff,arithmetic)
        if gram!=metadata["gram"] or c!=metadata["c"]:
            raise ValueError("full exact Gram or c differs from the bound solver witness")
        w=[]
        for value in coeff["w"]:
            work["head_values_converted_attempted"]+=1
            w.append(exact.checked(F(float(value)),arithmetic))
            work["head_values_converted_completed"]+=1
        C,D=exact.matrix(analytic["C"],arithmetic),exact.matrix(analytic["D"],arithmetic)
        columns=[]
        for j in range(m):
            column=[]
            for i in range(n):
                work["floor_lines_assembled_attempted"]+=1
                work["floor_arithmetic_attempted"]+=1
                alpha=exact.checked(F(6)-C[i][j],arithmetic)
                work["floor_arithmetic_completed"]+=1
                work["floor_arithmetic_attempted"]+=1
                beta=exact.checked(-D[i][j],arithmetic)
                work["floor_arithmetic_completed"]+=1
                column.append((alpha,beta));work["floor_lines_assembled_completed"]+=1
            columns.append(column)
        arithmetic.update(status="completed",completed=True)
        return gram,w,columns,c
    except BaseException as exc:
        arithmetic.update(status="failed",completed=False,error_type=type(exc).__name__)
        raise


def audit(request,*,trace=None,private_output=None):
    if trace is not None and (type(trace) is not dict or trace):
        raise ValueError("trace must be None or an empty ordinary dict")
    target={} if trace is None else trace
    target.update(schema="hepta.joint-convex-readonly.file-audit.v1",status="running",completed=False,phase="validation",
        file_read_ledger=[],npz_load_ledger=[],exact_geometry_trace={},joint_solver_trace={},
        work=dict.fromkeys(("metadata_bindings_attempted","metadata_bindings_completed",
            "geometry_calls_attempted","geometry_calls_completed","derived_row_index_arrays",
            "head_values_converted_attempted","head_values_converted_completed",
            "floor_lines_assembled_attempted","floor_lines_assembled_completed",
            "floor_arithmetic_attempted","floor_arithmetic_completed",
            "joint_solver_calls_attempted","joint_solver_calls_completed","used_array_post_identity_checks"),0),
        candidate_constructions=0,candidate_npz_reads=0,input_archive_reads=0,
        model_forwards=0,actual_weight_training_calls=0,packet_decodes=0,old_scalar_reference_calls=0,
        logical_io_bytes=None,physical_io_bytes=None,post_binding_attempted=False,post_binding_completed=False,
        all_kappa_ideal_lower=None)
    started,cpu=time.perf_counter(),time.process_time();post_refs={};work=target["work"]
    try:
        if private_output is not None and (type(private_output) is not dict or private_output):
            raise ValueError("private_output must be None or an empty ordinary dict")
        private={} if private_output is None else private_output
        if (sys.byteorder!="little" or sys.float_info.radix!=2 or sys.float_info.mant_dig!=53
                or sys.float_info.max_exp!=1024 or type(request) is not dict
                or set(request)!={"schema","source_roots","artifacts","dimensions"}
                or request["schema"]!="hepta.joint-convex-readonly.request.v1"
                or type(request["source_roots"]) is not dict or set(request["source_roots"])!=set(io.PINS)
                or type(request["artifacts"]) is not dict or set(request["artifacts"])!=evidence.ARTIFACTS
                or type(request["dimensions"]) is not dict or set(request["dimensions"])!={"feature","selected","constraints"}):
            raise ValueError("request/host schema mismatch")
        core_ref={"path":str(Path(core.__file__).resolve()),"bytes":CORE_BYTES,"sha256":CORE_SHA}
        io.read_ref(core_ref,"convex_core",target,4*1024**2);post_refs["convex_core"]=core_ref
        target["phase"]="source_bundles";bundles={}
        for role in ("original","global","strict"):
            bundles[role]=io.source_gate(role,request["source_roots"][role],target)
            post_refs.update(bundles[role]["refs"])
        refs=request["artifacts"]
        for ref in refs.values():
            if (type(ref) is not dict or set(ref)!={"path","bytes","sha256"}
                    or type(ref["path"]) is not str or not Path(ref["path"]).is_absolute()
                    or type(ref["bytes"]) is not int or not 0<=ref["bytes"]<=io.MAX_FILE_BYTES):
                raise ValueError("artifact reference schema or bounded absolute path differs")
            io.digest(ref["sha256"])
        target["artifact_sha256"]={k:v["sha256"] for k,v in refs.items()}
        target["phase"]="metadata";documents={}
        for role in sorted(evidence.ARTIFACTS-set(io.WANTED)):
            documents[role]=io.decode_json(io.read_ref(refs[role],role,target,4*1024**2))
            post_refs[role]=refs[role]
        work["metadata_bindings_attempted"]+=1
        metadata=evidence.bind(request,documents,bundles,target)
        work["metadata_bindings_completed"]+=1
        arrays={};before={}
        for role in ARCHIVES:
            target["phase"]="decode_"+role
            arrays[role]=io.load_selected(refs[role],role,metadata["array_manifests"][role],target)
            before[role]=io.records(arrays[role]);post_refs[role]=refs[role]
        target["phase"]="exact_bound_geometry";work["geometry_calls_attempted"]+=1
        gram,w,columns,c=geometry(arrays,metadata,request["dimensions"],target)
        work["geometry_calls_completed"]+=1
        target["phase"]="complete_kappa_global_solve";work["joint_solver_calls_attempted"]+=1
        answer=core.solve(gram,w,columns,c=c,trace=target["joint_solver_trace"])
        work["joint_solver_calls_completed"]+=1
        if (answer["schema"]!="hepta.convex-joint-scalar.v1"
                or answer["domain"]["full_positive_domain_covered"] is not True
                or answer["all_feasible_kappa"] is not True
                or answer["stored_weight_global_optimality"] is not False):
            raise ArithmeticError("complete ideal-family/domain invariant failed")
        for role in ARCHIVES:
            for name,array in arrays[role].items():
                work["used_array_post_identity_checks"]+=1
                if io.array_record(array)!=before[role][name]:
                    raise ValueError("used array bytes changed during exact solve")
        private_answer=exact.serializable(answer);public_answer=dict(private_answer)
        selected=public_answer.pop("selected_piece")
        public_answer.update(selected_piece_index=selected["index"],selected_piece_interval=selected["interval"])
        target.update(completed=True,output=public_answer,used_arrays_unchanged=True,
            input_archive_identity_inherited_not_reread=True,
            physical_head_mapping_inherited_from_bound_construction_and_strict=True,
            unneeded_members_bound_by_archive_hash_and_roster_not_decoded=True,
            exact_cross_gram_and_head_square_recomputed=True,
            mathematical_scalar_points_returned=1,
            old_selector_ideal_lower_for_context=exact.serializable(metadata["L"]),
            all_kappa_ideal_lower=public_answer["global_lower"],
            all_F32_parameter_optimality_claimed=False,actual_new_weights_created=False,
            old_scalar_reference_calls=0,existing_candidate_recomputed=False)
        private.update(schema="hepta.joint-convex-readonly.private.v1",parent_id=target["parent_id"],
            artifact_sha256=target["artifact_sha256"],source_freezes={k:v["sha256"] for k,v in bundles.items()},
            exact_gram=exact.serializable(gram),c=exact.serializable(c),solver_answer=private_answer,
            old_selector_ideal_lower_for_context=target["old_selector_ideal_lower_for_context"])
        return target
    except BaseException as exc:
        target["error_type"]=type(exc).__name__
        raise
    finally:
        target["phase_at_exit"]=target["phase"]
        if post_refs:
            target["post_binding_attempted"]=True
            try:
                for label,ref in sorted(post_refs.items()):io.read_ref(ref,"post:"+label,target)
                target["post_binding_completed"]=True
            except BaseException as exc:
                target.update(completed=False,post_binding_error_type=type(exc).__name__,
                    all_kappa_ideal_lower=None)
                raise
            finally:
                target["status"]="completed" if target["completed"] else "failed"
                target["internal_cost"]={"wall_seconds":time.perf_counter()-started,"cpu_seconds":time.process_time()-cpu}
        else:
            target["status"]="failed"
            target["internal_cost"]={"wall_seconds":time.perf_counter()-started,"cpu_seconds":time.process_time()-cpu}
