"""One new numerical-profile diagnostic on an authenticated old world."""
from fractions import Fraction
import os
from pathlib import Path
import struct
import time
import numpy as np
import seen_inputs as I
import world_journal as J
import frame_groups as G
from paired_retention import Prefix

ARMS=I.ARMS


def word_comparison(old,new):
    old,new=np.asarray(old),np.asarray(new)
    if old.shape!=new.shape or old.dtype!=new.dtype:
        return dict(equal=False,shape_or_dtype_mismatch=True,old_shape=list(old.shape),
            new_shape=list(new.shape),old_dtype=old.dtype.str,new_dtype=new.dtype.str)
    a,b=old.tobytes(),new.tobytes();width=old.dtype.itemsize
    different=[i for i in range(old.size) if a[i*width:(i+1)*width]!=b[i*width:(i+1)*width]]
    result=dict(equal=not different,shape=list(old.shape),dtype=old.dtype.str,
        words=old.size,different_words=len(different),old_sha256=I.digest(a),new_sha256=I.digest(b),
        first8=[dict(flat_index=i,old_le_hex=a[i*width:(i+1)*width].hex(),
            new_le_hex=b[i*width:(i+1)*width].hex()) for i in different[:8]])
    if old.dtype==np.dtype("<f8"):
        def key(raw):
            u=int.from_bytes(raw,"little")
            return (~u&((1<<64)-1)) if u>>63 else u|(1<<63)
        finite=bool(np.isfinite(old).all() and np.isfinite(new).all())
        result["both_finite"]=finite
        if finite:
            result["maximum_ulp_distance"]=max((abs(key(a[i*8:i*8+8])-key(b[i*8:i*8+8]))
                for i in different),default=0)
            absolute=max((abs(float(x)-float(y)) for x,y in zip(old.flat,new.flat)),default=0.)
            result["maximum_absolute_difference"]=absolute if np.isfinite(absolute) else None
            result["numerically_equal_but_word_different"]=sum(float(old.flat[i])==float(new.flat[i]) for i in different)
    return result


def saved(path,raw,work,budget):
    budget();work["output_files_attempted"]=work.get("output_files_attempted",0)+1
    if len(raw)>32<<20: raise ValueError("complete diagnostic file cap")
    with Path(path).open("xb") as f:
        if f.write(raw)!=len(raw): raise OSError("complete diagnostic write")
        f.flush();os.fsync(f.fileno())
    J.sync_directory(Path(path).parent)
    work["output_bytes_written"]=work.get("output_bytes_written",0)+len(raw)
    work["output_files_completed"]=work.get("output_files_completed",0)+1
    result=I.pin(raw);budget();return result


def replay(data,out,ctx,vg,exact,dc,work,budget=lambda:None):
    started=time.process_time();wall=time.monotonic();before=dict(vg.WORK)
    graph,base,heads,pins=(data[k] for k in ("graph","base","heads","head_pins"))
    n=len(graph["states"]);base_sha=I.digest(I.canonical(base));graph_sha=I.digest(I.canonical(graph))
    original=dc.head(base);radius={};phase={};comparison={};prefix={};journal=None;retained=None
    def count(name):work[name]=work.get(name,0)+1
    def observe(stage):
        journal.register("observation_"+stage,dict(work=dict(work),
            original_work_delta={k:vg.WORK[k]-before[k] for k in before},
            original_arithmetic_audit=dict(ctx.arithmetic_audit)))
        journal.checkpoint(stage,None)
    def mark(name,clock):phase[name]=dict(cpu_seconds=time.process_time()-clock)
    if original.tobytes()!=heads["KEEP"].tobytes(): raise ValueError("original parent KEEP bytes")
    for arm in ARMS:
        if (heads[arm].shape!=(4,49) or heads[arm].dtype!=np.dtype("<f8")
                or not np.isfinite(heads[arm]).all() or I.digest(heads[arm].tobytes())!=pins[arm]
                or heads[arm][3].tobytes()!=original[3].tobytes()):
            raise ValueError("original head/B49 bytes")
        count("exact_radius_checks_attempted");budget()
        radius[arm]=dc.exact_radius(original,heads[arm]);count("exact_radius_checks_completed")
        if not radius[arm]["within_shared_ball"]: raise ValueError("original shared parameter ball")
    count("old_graph_validations_attempted");budget()
    exact.validate(graph,data["old"]["raw"]["KEEP"]["actions"].tolist(),
        data["old"]["raw"]["KEEP"]["actions"].tolist())
    count("old_graph_validations_completed")
    try:
        journal=J.Journal(Path(out)/"CURRENT_WORLD.bin",0,graph["public"],work,budget)
        journal.register("schedule",dict(fit=11,original_world=62,original_gen_index=0,
            scope="NEW_NUMPY213_SEEN_NUMERICAL_DIAGNOSTIC_NO_ENTROPY",public=graph["public"]))
        observe("GRAPH_REUSE_STARTED")
        journal.register("original_build_return",data["original_build_return"]);observe("GRAPH_RETURNED")
        journal.register("graph",graph);observe("GRAPH_COMPLETED")
        count("model_context_attempted");budget();clock=time.process_time()
        policy=ctx.NumpyPolicy(base);count("model_context_completed");mark("model_context",clock)
        count("semantic_inputs_attempted");observe("FEATURES_STARTED");clock=time.process_time()
        X,features=vg.semantic_inputs(ctx,graph["public"],policy,graph["states"],budget)
        count("semantic_inputs_completed");mark("semantic_inputs",clock)
        journal.register("features",X);journal.register("feature_report",features)
        comparison["features"]=word_comparison(data["cached_features"],X);observe("FEATURES_COMPLETED")
        count("hidden_calls_attempted");observe("HIDDEN_STARTED");clock=time.process_time()
        H=vg.strict_hidden(base,X);count("hidden_calls_completed");mark("hidden",clock)
        journal.register("hidden",H)
        comparison["hidden"]=word_comparison(data["cached_hidden"],H);observe("HIDDEN_COMPLETED")
        retained=Prefix(prefix,journal,graph,H,pins,work,vg);retained.emit("WORLD_STARTED")
        for arm in ARMS:
            count("head_calls_attempted");retained.emit("HEAD_STARTED",arm);budget();clock=time.process_time()
            scores,belief,logits=vg.strict_scores(heads[arm],H)
            count("head_calls_completed");work["head_rows_completed"]=work.get("head_rows_completed",0)+n
            mark(arm+"/head",clock)
            prefix["raw"][arm]=dict(scores=scores,belief=belief,logits=logits)
            retained.emit("HEAD_COMPLETED",arm)
            count("policy_DPs_attempted");retained.emit("POLICY_STARTED",arm);budget();clock=time.process_time()
            occupancy=None if arm=="KEEP" else prefix["raw"]["KEEP"]["occupancy"]
            report,arrays=vg.evaluate(graph,scores,occupancy)
            count("policy_DPs_completed");mark(arm+"/ordered_F64_DP",clock)
            prefix["raw"][arm].update(arrays);prefix["reports"][arm]=report
            retained.emit("POLICY_COMPLETED",arm)
            comparison[arm]={key:word_comparison(old,prefix["raw"][arm][key])
                for key,old in data["old"]["raw"][arm].items()}
            comparison[arm]["utility"]=word_comparison(
                np.array([data["old"]["reports"][arm]["utility"]],dtype="<f8"),
                np.array([report["utility"]],dtype="<f8"))
            if arm!="KEEP":
                count("exact_certificates_attempted");retained.emit("CERTIFICATE_STARTED",arm)
                work["exact_policy_DPs_started_upper"]=work.get("exact_policy_DPs_started_upper",0)+2
                count("exact_occupancy_started_upper");budget();clock=time.process_time()
                certificate=exact.certify(graph,prefix["raw"]["KEEP"]["actions"].tolist(),arrays["actions"].tolist())
                count("exact_certificates_completed")
                work["exact_policy_DPs_completed"]=work.get("exact_policy_DPs_completed",0)+2
                count("exact_occupancy_completed");mark(arm+"/exact_certificate",clock)
                prefix["exact_certificates"][arm]=certificate;retained.emit("CERTIFICATE_COMPLETED",arm)
                delta=report["utility"]-prefix["reports"]["KEEP"]["utility"]
                prefix["differences"][arm]=dict(value=delta,f64_le_hex=struct.pack("<d",delta).hex(),
                    exact_initial_delta=certificate["initial_delta"])
                old=data["old"]["exact_certificates"][arm]
                comparison[arm]["exact_certificate_except_cpu_equal"]=(
                    {k:v for k,v in old.items() if k!="cpu_seconds"}==
                    {k:v for k,v in certificate.items() if k!="cpu_seconds"})
            retained.emit("ARM_COMPLETED",arm)
        delta={k:vg.WORK[k]-before[k] for k in before}
        expected=dict(own_graphs=0,own_optimal_DPs=0,semantic_complete_rows=n,
            hidden_forward_calls=1,hidden_forward_rows=n,readout_forward_calls=3,
            readout_forward_rows=3*n,complete_policy_DPs=3)
        if (any(delta[k]!=value for k,value in expected.items()) or
                I.digest(I.canonical(base))!=base_sha or I.digest(I.canonical(graph))!=graph_sha or
                any(I.digest(heads[a].tobytes())!=pins[a] for a in ARMS)):
            raise ArithmeticError("predeclared calls or immutable inputs changed")
        equal=comparison["features"]["equal"] and comparison["hidden"]["equal"] and all(
            comparison[a][key]["equal"] for a in ARMS for key in (*data["old"]["raw"][a],"utility"))
        result=dict(schema="hepta-seen437-numpy213-replay-v1",status="COMPLETE",
            original_states=n,old_cached_parity=bool(equal),comparisons=comparison,
            reports=prefix["reports"],differences=prefix["differences"],
            exact_certificates=prefix["exact_certificates"],radius=radius,head_sha256=pins,
            original_work_delta=delta,phase_costs=phase,
            original_arithmetic_audit=dict(ctx.arithmetic_audit),
            numeric_profile_authority_checked_by_outer=False,original_numeric_profile_requalified=False,
            graph_rebuilt=False,original_optimal_DP_recomputed=False,new_candidates=0,
            fresh_worlds=0,entropy_draws=0,production_adoption=False)
        prefix["result"]=result;retained.emit("WORLD_COMPLETED")
        journal.close();journal=None
        current=(Path(out)/"CURRENT_WORLD.bin").read_bytes()
        work["new_current_bytes_read"]=len(current)
        recovered=J.recover(current,work,budget)
        if recovered["tail"]!="COMPLETE" or recovered["checkpoint"]["stage"]!="WORLD_COMPLETED":
            raise ValueError("new complete diagnostic CURRENT roundtrip")
        frame=G.encode(0,current,work,budget)
        index,roundtrip=G.decode(frame,work,budget)
        if index!=0 or roundtrip!=current: raise ValueError("whole new diagnostic frame roundtrip")
        physical=saved(Path(out)/"GROUP_00.frames",G.MAGIC+frame,work,budget)
        result["retention"]=dict(current=I.pin(current),whole_frame=I.pin(frame),group=physical,
            complete_worlds=1,batch_complete=False,four_arm64_capacity_proven=False)
        result["work"]=dict(work);result["body_cpu_seconds"]=time.process_time()-started
        result["body_wall_seconds"]=time.monotonic()-wall
        return result
    except BaseException as error:
        if retained is not None:retained.failed(error)
        elif journal is not None and not journal.failed:
            try:
                journal.register("failure",dict(type=type(error).__name__,message=str(error)[:1024],work=dict(work)))
                journal.checkpoint("REPLAY_FAILED",None)
            except BaseException:count("failure_checkpoint_unknown")
        raise
    finally:
        if journal is not None:journal.close()
