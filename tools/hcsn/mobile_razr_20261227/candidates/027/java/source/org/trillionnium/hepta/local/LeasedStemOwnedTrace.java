package org.trillionnium.hepta.local;

import org.json.JSONArray;
import org.json.JSONObject;

/** Bounded read-only serialization of the original owner's immutable events.
 * It creates no task, dispatch, state transition, numerical result or authority. */
final class LeasedStemOwnedTrace {
    static final String SCHEMA="hepta.leased-stem-owned-state-trace.v1";
    private static final int MAX_EVENTS=2800;
    private LeasedStemOwnedTrace(){}
    private static Object value(String text){return text==null?JSONObject.NULL:text;}
    static JSONObject capture(GeneralAppLeasedStemState owner,LocalInference.CurrentTask task,
                              String modelRunId,long taskStarted)throws Exception {
        if(owner==null||task==null||modelRunId==null||!modelRunId.matches("[0-9a-f]{32}")
                ||taskStarted<0||taskStarted>=task.taskDeadlineElapsedMillis)
            throw new IllegalArgumentException("original leased owner and task required");
        // events() enforces the same original worker; every field below is a direct read.
        GeneralAppLeasedStemState.Event[] source=owner.events();
        if(source.length>MAX_EVENTS)throw new IllegalStateException("owned state event bound");
        JSONArray rows=new JSONArray();
        for(int i=0;i<source.length;i++){
            GeneralAppLeasedStemState.Event event=source[i];
            if(event==null)throw new IllegalStateException("missing actual owner event");
            rows.put(new JSONObject().put("sequence",i+1).put("kind",event.kind)
                    .put("round_id",value(event.round)).put("candidate_id",value(event.candidate))
                    .put("parent_state_sha256",value(event.parentSha)).put("state_sha256",event.stateSha)
                    .put("state_revision",event.revision).put("state_cursor",event.cursor)
                    .put("elapsed_ms",event.elapsed).put("fact",event.fact)
                    .put("attempt_id",value(event.attempt)).put("receipt_sha256",value(event.receiptSha)));
        }
        JSONObject result=new JSONObject().put("schema",owner.usesHtpDense()?"hepta.leased-stem-htp-owned-state-trace.v1":SCHEMA)
                .put("state_abi",GeneralAppLeasedStemState.ABI)
                .put("task_id",task.taskId).put("owner_sha256",task.ownerSha256)
                .put("model_run_id",modelRunId).put("background_generation",task.backgroundGeneration)
                .put("display_id",task.displayId).put("target_package",task.packageName)
                .put("task_started_elapsed_ms",taskStarted)
                .put("original_task_deadline_elapsed_ms",task.taskDeadlineElapsedMillis)
                .put("owner_thread_id",Thread.currentThread().getId())
                .put("core_id",owner.coreId()).put("model_id",owner.modelId())
                .put("phone_head_id",owner.phoneHeadId()).put("runtime_profile",owner.runtimeProfile())
                .put("state_sha256",owner.stateSha()).put("state_values",316).put("state_scalar","f64")
                .put("round_count",owner.roundCount()).put("actual_gpu_forward_calls",owner.usesHtpDense()?0:owner.forwardCount())
                .put("effect_commits",owner.commitCount()).put("state_revision",owner.revision())
                .put("state_cursor",owner.cursor()).put("receipt_fact",owner.receipt())
                .put("receipt_cursor",owner.receiptCursor()).put("retired",owner.retired())
                .put("events",rows).put("serializes_actual_owner_events",true)
                .put("serialized_record_grants_authority",false).put("physical_input_authority",false);
        if(owner.usesHtpDense())result.put("actual_htp_model_forwards",owner.forwardCount())
                .put("native_hardware_counts_inferred_from_model_forwards",false);
        return result;
    }
    static void appendPlanEvidence(JSONObject proof,GeneralAppHcsnNoteProposal.Proposal proposal,
                                   LocalRuntimeConfig configuration)throws Exception {
        if(proof==null||proposal==null||configuration==null)
            throw new IllegalArgumentException("original plan, proposal and runtime required");
        JSONObject evidence=proposal.evidence();
        boolean leased=configuration.leasedStemPhoneConfiguration();
        String observation=null;
        if(leased){
            observation=evidence.getJSONObject("actual_numeric_selection").getString("observation_id");
            if(!observation.matches("[0-9a-f]{32}"))
                throw new IllegalStateException("actual post-initialization observation required");
        }
        proof.put("hcsn_note_proposal",evidence).put("context_observation_used_as_model_input",!leased);
        if(leased)proof.put("model_input_observation_id",observation)
                .put("model_input_captured_after_initialization",true);
    }
}
