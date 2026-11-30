"""One fixed512-world partition, with actual original calls and durable prefixes.

Conditional on the outer source/cohort/schedule/numeric/owner authority. Never
draw entropy, select a head, replace a world, retry a phase or authorize adoption.
"""
import json
import numpy as np
import paired_world as P
import upper_schedule as S
import world_journal as J
import world_groups as G

STATE_CAP=312500


def tick(work,budget,key,count=1):
    work[key]=work.get(key,0)+count;budget()


def replay_partition(seeds,expected,schedule_fields,work,budget):
    """All512 schedules must match the already sealed table before graph calls."""
    fit,domain=expected["fit"],expected["domain"]
    if ((fit,domain) not in S.STRATA or type(fit) is not int or expected["n"]!=512
            or type(seeds) is not bytes or len(seeds)!=16384 or np.__version__!="2.3.5"
            or expected["seed_table_bytes"]!=len(seeds) or J.digest(seeds)!=expected["seed_table_sha256"]):
        raise ValueError("fixed complete seed partition and original numerical library")
    if (type(schedule_fields) not in (tuple,list) or not schedule_fields
            or len(schedule_fields)>32 or len(set(schedule_fields))!=len(schedule_fields)
            or any(type(k) is not str for k in schedule_fields)):
        raise ValueError("original authenticated schedule fields")
    offset=S.STRATA.index((fit,domain))*512;rows=[]
    for index in range(512):
        seed=seeds[index*32:(index+1)*32]
        tick(work,budget,"replay_pcg64_initializations_attempted")
        rng=np.random.Generator(np.random.PCG64(int.from_bytes(seed,"little")))
        work["replay_pcg64_initializations_completed"]=work.get("replay_pcg64_initializations_completed",0)+1
        tick(work,budget,"replay_public_samplers_attempted")
        public=S.S.public_world(rng,S.sampler_domain(domain),(.125,.375,.75),
            S.NAMESPACE+"/"+str(fit)+"/"+domain+"/"+str(index))
        work["replay_public_samplers_completed"]=work.get("replay_public_samplers_completed",0)+1
        P.public_contract(public,domain)
        rows.append(dict(ordinal=offset+index,fit=fit,domain=domain,index=index,
            seed_offset=(offset+index)*32,seed_sha256=J.digest(seed),public=public,
            status="FRESHNESS_CONDITIONAL_ON_SUPPLIED_HISTORY",
            fingerprint=J.digest(P.canonical({k:public[k] for k in schedule_fields}))))
    raw=P.canonical(rows)+b"\n"
    if len(raw)!=expected["schedule_rows_bytes"] or J.digest(raw)!=expected["schedule_rows_sha256"]:
        raise ValueError("complete presealed512 schedule replay differs; no graph or replacement")
    tick(work,budget,"complete_schedule_partition_replays")
    return rows


def run_batch(root,seeds,partition,schedule_fields,base,heads,head_pins,world_cap,
              ctx,vg,exact,dc,work,budget=lambda:None,*,retention_factory=G.Groups):
    """Source-pinned outer supplies the immutable objects and whole-job budget."""
    rows=replay_partition(seeds,partition,schedule_fields,work,budget)
    if type(world_cap) is not int or not 1<=world_cap<=STATE_CAP:
        raise ValueError("original source-bound per-world state cap required")
    if set(heads)!=set(P.ARMS) or set(head_pins)!=set(P.ARMS):raise ValueError("fixed three arms")
    original=dc.head(base)
    if original.tobytes()!=np.asarray(heads["KEEP"]).tobytes():raise ValueError("parent KEEP head identity")
    radius={}
    for arm in P.ARMS:
        head=np.asarray(heads[arm])
        if head.dtype!=np.dtype(np.float64) or head.shape!=(4,49) or P.array_hash(head)!=head_pins[arm]:
            raise ValueError("sealed head bytes")
        if head[3].tobytes()!=original[3].tobytes():raise ValueError("Belief49 protection")
        tick(work,budget,"batch_radius_checks_attempted")
        radius[arm]=dc.exact_radius(original,head)
        work["batch_radius_checks_completed"]=work.get("batch_radius_checks_completed",0)+1
        if not radius[arm]["within_shared_ball"]:raise ValueError("original parameter ball")
    base_sha=J.digest(P.canonical(base));before=dict(vg.WORK)
    groups=retention_factory(root,work,budget);journal=None;prefix={};total_states=0
    differences={arm:[] for arm in P.ARMS[1:]}
    try:
        groups._event("MODEL_CONTEXT_STARTED",base_canonical_sha256=base_sha,head_sha256=head_pins)
        tick(work,budget,"model_context_initializations_attempted")
        policy=ctx.NumpyPolicy(base)
        work["model_context_initializations_completed"]=work.get("model_context_initializations_completed",0)+1
        groups._event("MODEL_CONTEXT_COMPLETED")
        for row in rows:
            budget();index=row["index"];prefix={}
            journal=J.Journal(groups.root/"CURRENT_WORLD.bin",index,row["public"],work,budget)
            def checkpoint(stage):
                journal.register("observation_"+stage,dict(work=dict(work),
                    original_work_delta={k:vg.WORK[k]-before[k] for k in before},
                    original_arithmetic_audit=dict(ctx.arithmetic_audit)))
                journal.checkpoint(stage,None)
            journal.register("schedule",row)
            tick(work,budget,"graph_builds_attempted");checkpoint("GRAPH_STARTED")
            remaining=STATE_CAP-total_states
            if remaining<=0:raise ValueError("fixed stratum state budget exhausted; no replacement")
            built=vg.build(ctx,row["public"],base,min(world_cap,remaining),budget)
            work["graph_builds_completed"]=work.get("graph_builds_completed",0)+1
            total_states+=len(built["states"]);work["complete_states_constructed"]=total_states
            journal.register("original_build_return",built);checkpoint("GRAPH_RETURNED")
            # Original build contains ndarrays; original saved/read representation is JSON.
            # Preserve its return before this conversion; do not repeat graph/optimal DP.
            normalized=dc.canonical(dc.serializable(built)).encode()
            work["graph_normalization_bytes"]=work.get("graph_normalization_bytes",0)+len(normalized)
            graph=json.loads(normalized)
            if P.canonical(graph)!=normalized:raise ValueError("original graph serialization differs")
            if not 0<len(graph["states"])<=min(world_cap,remaining):raise ValueError("complete source state cap")
            journal.register("graph",graph);checkpoint("GRAPH_COMPLETED")
            tick(work,budget,"semantic_inputs_attempted");checkpoint("FEATURES_STARTED")
            X,feature_report=vg.semantic_inputs(ctx,row["public"],policy,graph["states"],budget)
            work["semantic_inputs_completed"]=work.get("semantic_inputs_completed",0)+1
            journal.register("features",X);journal.register("feature_report",feature_report)
            checkpoint("FEATURES_COMPLETED")
            tick(work,budget,"hidden_calls_attempted");checkpoint("HIDDEN_STARTED")
            H=vg.strict_hidden(base,X)
            work["hidden_calls_completed"]=work.get("hidden_calls_completed",0)+1
            journal.register("hidden",H);checkpoint("HIDDEN_COMPLETED")
            result,_=P.evaluate_world(graph,H,heads,head_pins,partition["domain"],vg,exact,work,
                budget,prefix=prefix,sink=journal)
            journal.close();journal=None
            groups.commit(index)
            for arm in differences:differences[arm].append(result["differences"][arm]["f64_le_hex"])
            work["whole_worlds_grouped"]=work.get("whole_worlds_grouped",0)+1
        delta={k:vg.WORK[k]-before[k] for k in before}
        expected=dict(own_graphs=512,own_optimal_DPs=512,hidden_forward_calls=512,
            hidden_forward_rows=total_states,semantic_complete_rows=total_states,
            readout_forward_calls=1536,readout_forward_rows=3*total_states,complete_policy_DPs=1536)
        if any(delta[k]!=v for k,v in expected.items()) or J.digest(P.canonical(base))!=base_sha:
            raise ArithmeticError("original call count or immutable parent changed")
        record=dict(schema="hepta-fixed-upper-batch-v1",fit=partition["fit"],domain=partition["domain"],
            complete_worlds=512,complete_states=total_states,partition=partition,
            base_canonical_sha256=base_sha,head_sha256=head_pins,radius=radius,
            differences_f64_le_hex=differences,original_work_delta=delta,
            original_arithmetic_audit=dict(ctx.arithmetic_audit),work_before_final_group_commit=dict(work),
            source_schedule_numeric_owner_authenticated=False,statistical_claim_eligible=False,
            production_adoption=False,entropy_draws=0,parameter_writes=0)
        record["retention"]=groups.finish(record)
        budget();work["batches_completed"]=work.get("batches_completed",0)+1
        return record
    except BaseException as error:
        failure=dict(type=type(error).__name__,message=str(error)[:1024],work=dict(work),
            original_work_delta={k:vg.WORK[k]-before[k] for k in before},
            original_arithmetic_audit=dict(ctx.arithmetic_audit),automatic_retry=False)
        if journal is not None and not journal.failed:
            try:
                journal.register("batch_failure_observation",failure)
                journal.checkpoint("BATCH_FAILED",prefix or None)
            except BaseException:work["batch_failure_checkpoint_errors"]=work.get("batch_failure_checkpoint_errors",0)+1
        if not groups.failed:
            try:groups._event("BATCH_FAILED",failure=failure)
            except BaseException:work["batch_failure_ledger_errors"]=work.get("batch_failure_ledger_errors",0)+1
        raise
    finally:
        if journal is not None:journal.close()
