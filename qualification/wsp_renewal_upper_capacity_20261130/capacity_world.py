"""One already seen world through the real retention layout, with explicit costs."""
import json
import time
import zlib
import numpy as np
import world_journal as J
import frame_groups as F
import paired_world as P


def measure(root,graph,cached_hidden,base,heads,head_pins,domain,ctx,vg,dc,exact,work,budget=lambda:None,*,seen_public_sha256=None):
    """No graph builder/sampler/optimizer. One source feature and hidden replay."""
    started=time.process_time();wall=time.monotonic();before=dict(vg.WORK)
    n=len(graph["states"]);original=dc.head(base)
    if len(P.canonical(graph))>396118:raise ValueError("frozen original graph JSON upper extent")
    if n!=437 or cached_hidden.shape!=(n,49) or cached_hidden.dtype!=np.dtype("<f8"):
        raise ValueError("the one frozen original437-row cache")
    if set(heads)!=set(P.ARMS) or set(head_pins)!=set(P.ARMS):
        raise ValueError("three original sealed heads")
    for arm in P.ARMS:
        h=np.asarray(heads[arm])
        if (h.dtype!=np.dtype("<f8") or h.shape!=(4,49) or P.array_hash(h)!=head_pins[arm]
                or h[3].tobytes()!=original[3].tobytes()):
            raise ValueError("original complete head and protected Belief words")
        work["capacity_radius_attempted"]=work.get("capacity_radius_attempted",0)+1;budget()
        if not dc.exact_radius(original,h)["within_shared_ball"]:raise ValueError("original ball")
        work["capacity_radius_completed"]=work.get("capacity_radius_completed",0)+1
    if heads["KEEP"].tobytes()!=original.tobytes():raise ValueError("actual original KEEP")
    frames=[];phase={}
    class Measured(J.Journal):
        section="CONSTRUCTION"
        def _frame(self,kind,raw):
            start=self.stream.tell();super()._frame(kind,raw)
            frames.append(dict(section=self.section,kind=kind.decode(),start=start,end=self.stream.tell()))
        def register(self,name,value):
            old=self.section;self.section="construction/"+name
            try:return super().register(name,value)
            finally:self.section=old
        def __call__(self,prefix):
            self.section="paired/"+prefix["checkpoint"]["stage"]
            return super().__call__(prefix)
    groups=F.Groups(root,work,budget);journal=None;prefix={}
    def observation(stage):
        journal.register("observation_"+stage,dict(work=dict(work),
            original_work_delta={k:vg.WORK[k]-before[k] for k in before},
            original_arithmetic_audit=dict(ctx.arithmetic_audit)))
        journal.section="checkpoint/"+stage;journal.checkpoint(stage,None)
    def mark(name,start,counter):
        phase[name]=dict(cpu_seconds=time.process_time()-start,original_work_delta={
            k:vg.WORK[k]-counter[k] for k in before});budget()
    try:
        groups._event("MODEL_CONTEXT_STARTED",head_sha256=head_pins)
        start=time.process_time();counter=dict(vg.WORK)
        policy=ctx.NumpyPolicy(base);mark("model_context",start,counter)
        groups._event("MODEL_CONTEXT_COMPLETED")
        journal=Measured(groups.root/"CURRENT_WORLD.bin",0,graph["public"],work,budget)
        journal.register("schedule",dict(fit=11,original_gen_index=0,original_world=62,
            public=graph["public"],scope="SEEN_WORLD_CAPACITY_ONLY_NO_ENTROPY"))
        observation("GRAPH_REUSE_STARTED")
        built=dict(graph)
        for key in ("masks","posterior","terminal","qstar","optimal_values"):
            built[key]=np.asarray(graph[key],dtype=bool if key=="masks" else np.float64)
        built["edges"]=[[list(map(tuple,outgoing)) for outgoing in row] for row in graph["edges"]]
        if dc.canonical(dc.serializable(built)).encode()!=P.canonical(graph):
            raise ValueError("source build-return format reconstruction changed original graph")
        journal.register("original_build_return",built);observation("GRAPH_RETURNED")
        journal.register("graph",graph);observation("GRAPH_COMPLETED")
        work["capacity_semantic_inputs_attempted"]=1;observation("FEATURES_STARTED")
        start=time.process_time();counter=dict(vg.WORK)
        X,feature_report=vg.semantic_inputs(ctx,graph["public"],policy,graph["states"],budget)
        work["capacity_semantic_inputs_completed"]=1;mark("semantic_inputs",start,counter)
        journal.register("features",X);journal.register("feature_report",feature_report)
        observation("FEATURES_COMPLETED")
        work["capacity_hidden_attempted"]=1;observation("HIDDEN_STARTED")
        start=time.process_time();counter=dict(vg.WORK)
        H=vg.strict_hidden(base,X);work["capacity_hidden_completed"]=1
        journal.register("hidden",H);mark("hidden_reconstruction",start,counter)
        if H.dtype!=cached_hidden.dtype or H.tobytes()!=cached_hidden.tobytes():
            raise ValueError("original cached hidden bytes differ; no head replay")
        observation("HIDDEN_COMPLETED")
        start=time.process_time();counter=dict(vg.WORK)
        result,_=P.evaluate_world(graph,H,heads,head_pins,domain,vg,exact,work,budget,prefix=prefix,sink=journal,seen_public_sha256=seen_public_sha256)
        mark("three_fixed_heads_policy_and_exact_checks",start,counter)
        journal.close();journal=None
        raw=F.read(groups.root/"CURRENT_WORLD.bin",J.CAP)
        work["capacity_raw_bytes_read"]=len(raw);sections={}
        for item in frames:
            sections.setdefault(item["section"],[]).append(raw[item["start"]:item["end"]])
        section_report=[];start=time.process_time()
        for name,parts in sections.items():
            budget();value=b"".join(parts)
            work["capacity_section_compressions_attempted"]=work.get("capacity_section_compressions_attempted",0)+1
            compressed=zlib.compress(value,6)
            work["capacity_section_input_bytes"]=work.get("capacity_section_input_bytes",0)+len(value)
            work["capacity_section_output_bytes"]=work.get("capacity_section_output_bytes",0)+len(compressed)
            work["capacity_section_compressions_completed"]=work.get("capacity_section_compressions_completed",0)+1
            section_report.append(dict(section=name,frames=len(parts),raw_bytes=len(value),
                raw_sha256=J.digest(value),zlib6_bytes=len(compressed)))
        phase["section_compression_diagnostic"]=dict(cpu_seconds=time.process_time()-start)
        start=time.process_time();item=groups.commit(0)
        phase["one_actual_frame_commit"]=dict(cpu_seconds=time.process_time()-start)
        group=groups.manifest["groups"][0]
        final=F.read(groups.root/group["name"],F.GROUP_CAP)
        work["capacity_group_bytes_read"]=len(final)
        verified=F.inspect_group(final,group,[item],work,budget)
        if verified["tail_status"]!="EMPTY":raise ValueError("complete original one-world frame")
        delta={k:vg.WORK[k]-before[k] for k in before}
        for name,wanted in (("own_graphs",0),("own_optimal_DPs",0),("hidden_forward_calls",1),
            ("hidden_forward_rows",n),("semantic_complete_rows",n),("readout_forward_calls",3),
            ("readout_forward_rows",3*n),("complete_policy_DPs",3)):
            if delta[name]!=wanted:raise ArithmeticError("actual predeclared call counts")
        budget()
        return dict(schema="hepta-seen-world-retention-capacity-v1",completed=True,states=n,
            current_bytes=len(raw),current_sha256=J.digest(raw),current_cap_bytes=J.CAP,
            full_group_bytes=len(final),full_frame_bytes=item["end"]-item["start"],
            full_frame_sha256=item["frame_sha256"],sections=section_report,
            section_compression_scope="Separately compressed diagnostic sections; sums do not predict whole-stream compression.",
            original_work_delta=delta,phase_costs=phase,writer_work=dict(work),
            body_cpu_seconds=time.process_time()-started,body_wall_seconds=time.monotonic()-wall,
            original_graph_rebuilt=False,original_optimal_DP_recomputed=False,
            features_and_hidden_replayed=True,actual_cached_hidden_bit_parity=True,
            seen_public_admission=result["contract"].get("seen_public_admission"),
            three_fixed_heads_evaluated=True,actual_new_worlds=0,entropy_draws=0,new_candidates=0,
            retained_groups_complete=False,not_a512_world_batch=True,all512_capacity_guaranteed=False,
            header_difference="Old-world capacity schedule metadata, not a future entropy-derived schedule; graph/arrays/checkpoint encoding is original.",
            original_external_owner_cost_required=True,production_adoption=False)
    except BaseException as error:
        if journal is not None and not journal.failed:
            try:
                journal.register("capacity_failure",dict(type=type(error).__name__,message=str(error)[:1024],work=dict(work)))
                journal.checkpoint("CAPACITY_FAILED",prefix or None)
            except BaseException:work["capacity_failure_checkpoint_unknown"]=1
        raise
    finally:
        if journal is not None:journal.close()
