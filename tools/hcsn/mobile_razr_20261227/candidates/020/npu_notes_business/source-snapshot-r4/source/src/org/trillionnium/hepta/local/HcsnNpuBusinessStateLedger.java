package org.trillionnium.hepta.local;

import java.util.ArrayList;
import java.util.Arrays;
import org.json.JSONArray;
import org.json.JSONObject;
import org.trillionnium.hepta.hcsn.HcsnModel;
import org.trillionnium.hepta.hcsn.HcsnStep;

/** Checks the original Notes state commits; it cannot dispatch or authorize an effect. */
final class HcsnNpuBusinessStateLedger {
    static final String SCHEMA="hepta.hcsn-npu-business-state-ledger.v1";
    static final double HEAD_COMPARISON_BUDGET=0.02;
    interface Scope {void requireCurrent()throws Exception;}
    interface Clock {long elapsedMillis();}
    static final class Choice {
        private final HcsnNpuBusinessStateLedger owner;
        private final long decision,sequence;
        private final String purpose,observation,graph;
        private final float[] parent,next;
        private final JSONObject evidence;
        private boolean committed;
        private Choice(HcsnNpuBusinessStateLedger owner,Candidate candidate,JSONObject evidence){
            this.owner=owner;decision=owner.decision;sequence=candidate.sequence;purpose=owner.purpose;
            observation=owner.observation;graph=owner.graph;parent=candidate.parent.clone();next=candidate.next.clone();
            this.evidence=evidence;
        }
    }
    private static final class Candidate {
        final HcsnStep original;
        final float[] parent,next,heads;
        final long sequence;
        final float score;
        final JSONObject evidence;
        Candidate(HcsnStep original,float[] parent,long sequence,int head,JSONObject evidence){
            this.original=original;this.parent=parent.clone();next=original.state.clone();heads=original.heads.clone();
            this.sequence=sequence;score=heads[head]-heads[27];this.evidence=evidence;
        }
    }
    private final String task,modelRun;
    private final Scope scope;
    private final Clock clock;
    private final long taskDeadline;
    private final Thread owner=Thread.currentThread();
    private final JSONArray events=new JSONArray();
    private final ArrayList<Candidate> candidates=new ArrayList<>();
    private float[] committedState=HcsnModel.initialState();
    private long decision,lastForward,commits,deadline;
    private String purpose,observation,graph;
    private boolean decisionOpen,terminal;
    private volatile boolean retired;
    private final Object retirementLock=new Object();
    private Choice pending;
    HcsnNpuBusinessStateLedger(String task,String modelRun,Scope scope,long taskDeadline,Clock clock){
        need(task!=null&&task.matches("[0-9a-f]{32}")&&modelRun!=null&&modelRun.matches("[0-9a-f]{32}")&&scope!=null
                &&clock!=null&&taskDeadline>0,"original ledger identity and task deadline required");
        this.task=task;this.modelRun=modelRun;this.scope=scope;this.taskDeadline=taskDeadline;this.clock=clock;
    }
    private static void need(boolean ok,String why){if(!ok)throw new IllegalStateException("NPU state ledger: "+why);}
    private void current()throws Exception{
        need(Thread.currentThread()==owner&&!retired&&!terminal,"ledger retired or foreign thread");scope.requireCurrent();
        need(!retired,"ledger retired during scope verification");
        need(clock.elapsedMillis()<taskDeadline,"original task deadline expired");
    }
    private static long integer(JSONObject obj,String key)throws Exception{
        Object value=obj.get(key);need(value instanceof Integer||value instanceof Long,"integer required: "+key);return ((Number)value).longValue();
    }
    private static void sha(String value){need(value!=null&&value.matches("[0-9a-f]{64}"),"complete SHA required");}
    private static void id(String value){need(value!=null&&!value.isEmpty()&&value.length()<=256,"bounded observation identity required");}
    private static JSONArray values(float[] array)throws Exception{JSONArray result=new JSONArray();for(float value:array)result.put((double)value);return result;}
    void begin(float[] parent,String observation,String graph,long deadline,String purpose)throws Exception{
        current();need(!decisionOpen&&pending==null,"unresolved original decision");
        HcsnModel.validateState(parent);need(Arrays.equals(parent,committedState),"business parent is not the last committed NPU state");
        id(observation);sha(graph);need(deadline>0&&deadline<=taskDeadline&&clock.elapsedMillis()<deadline,"original decision deadline absent or expired");
        need("macro".equals(purpose)||"typed_effect".equals(purpose)||"terminal_goal".equals(purpose),"explicit decision purpose required");
        this.observation=observation;this.graph=graph;this.deadline=deadline;this.purpose=purpose;
        decision++;decisionOpen=true;candidates.clear();
        events.put(new JSONObject().put("kind","begin_decision").put("decision",decision).put("purpose",purpose)
                .put("parent_state_sha256",HcsnModel.floatHash(committedState)).put("observation_id",observation)
                .put("graph_sha256",graph).put("original_deadline_elapsed_ms",deadline));
    }
    void candidate(float[] features,float[] parent,HcsnStep step,int head,JSONObject originalRef)throws Exception{
        current();need(decisionOpen&&candidates.size()<33&&step!=null&&originalRef!=null,"original open decision required");
        need(clock.elapsedMillis()<deadline,"original decision deadline expired");
        HcsnModel.validateInput(features);HcsnModel.validateState(parent);HcsnModel.validateState(step.state);
        need(step.heads!=null&&step.heads.length==28&&head>=0&&head<27,"head ABI differs");
        for(float value:step.heads)need(HcsnModel.finite(value),"nonfinite NPU head");
        need(Arrays.equals(parent,committedState),"candidate parent changed");
        long sequence=integer(originalRef,"sequence"),bytes=integer(originalRef,"bytes");
        long operation=integer(originalRef,"operation_deadline_elapsed_ms"),completed=integer(originalRef,"completed_elapsed_ms");
        JSONObject ref=new JSONObject(originalRef.toString());
        need("npu".equals(ref.getString("compute"))&&sequence==lastForward+1,"candidate forward replay, omission or foreign backend");
        need(HcsnModel.floatHash(features).equals(ref.getString("features_sha256"))
                &&HcsnModel.floatHash(parent).equals(ref.getString("parent_state_sha256"))
                &&HcsnModel.floatHash(step.state).equals(ref.getString("next_state_sha256"))
                &&HcsnModel.floatHash(step.heads).equals(ref.getString("heads_sha256")),"candidate differs from actual native return");
        sha(ref.getString("sha256"));need(bytes>0&&bytes<=1024*1024,"bounded original forward required");
        need(operation>0&&operation<=deadline&&completed>=0&&completed<operation,"late or extended original NPU operation");
        JSONObject event=new JSONObject().put("kind","npu_candidate").put("decision",decision).put("forward",ref)
                .put("selected_head_index",head).put("abstain_head_index",27).put("state_committed",false);
        Candidate value=new Candidate(step,parent,sequence,head,event);need(HcsnModel.finite(value.score),"nonfinite score");
        current();need(clock.elapsedMillis()<deadline,"original decision deadline expired");
        candidates.add(value);lastForward=sequence;events.put(event);
    }
    static JSONObject fp16Margin(float score,float margin,float minimumScore,float minimumMargin)throws Exception{
        need(HcsnModel.finite(score)&&HcsnModel.finite(margin)&&minimumScore==.5f&&minimumMargin==.1f,"original policy thresholds required");
        double scoreLower=(double)score-2*HEAD_COMPARISON_BUDGET;
        double marginLower=(double)margin-4*HEAD_COMPARISON_BUDGET;
        need(scoreLower>=minimumScore&&marginLower>=minimumMargin,"FP16 comparison-budget margin is not sufficient");
        return new JSONObject().put("head_absolute_comparison_budget",HEAD_COMPARISON_BUDGET)
                .put("score_lower_under_budget",scoreLower).put("margin_lower_under_budget",marginLower)
                .put("minimum_score",(double)minimumScore).put("minimum_margin",(double)minimumMargin)
                .put("conditional_on_error_budget",true).put("universal_error_bound_claimed",false);
    }
    Choice selected(HcsnStep step,float score,float margin,float minimumScore,float minimumMargin)throws Exception{
        current();need(decisionOpen&&candidates.size()>=2,"complete original alternatives required");
        need(clock.elapsedMillis()<deadline,"original decision deadline expired");
        Candidate winner=null;float best=-Float.MAX_VALUE,second=-Float.MAX_VALUE;
        for(Candidate candidate:candidates){
            if(candidate.score>best){second=best;best=candidate.score;winner=candidate;}else if(candidate.score>second)second=candidate.score;
        }
        need(winner!=null&&winner.original==step&&Arrays.equals(step.state,winner.next)&&Arrays.equals(step.heads,winner.heads)
                &&Float.floatToRawIntBits(best)==Float.floatToRawIntBits(score)
                &&Float.floatToRawIntBits(best-second)==Float.floatToRawIntBits(margin),"selected result or margin differs");
        JSONObject marginEvidence=fp16Margin(score,margin,minimumScore,minimumMargin);
        JSONObject event=new JSONObject().put("kind","selected_npu_candidate").put("decision",decision).put("purpose",purpose)
                .put("forward_sequence",winner.sequence).put("candidate",new JSONObject(winner.evidence.toString()))
                .put("score",(double)score).put("margin",(double)margin).put("fp16_margin",marginEvidence)
                .put("state_committed",false).put("grants_input_authority",false);
        current();need(clock.elapsedMillis()<deadline,"original decision deadline expired");
        Choice choice=new Choice(this,winner,event);events.put(event);decisionOpen=false;
        if(!"macro".equals(purpose))pending=choice;
        return choice;
    }
    private void requireCommit(Choice choice,float[] before,float[] after,String expected)throws Exception{
        current();need(!decisionOpen&&choice!=null&&choice.owner==this&&choice==pending&&!choice.committed
                &&choice.decision==decision&&expected.equals(choice.purpose),"foreign, replayed or planning-only state commit");
        need(Arrays.equals(before,committedState)&&Arrays.equals(before,choice.parent)&&Arrays.equals(after,choice.next),"commit does not use the original NPU parent and selected state");
        HcsnModel.validateState(after);
    }
    void typedEffect(Choice choice,float[] before,float[] after,JSONObject acceptedDispatch,
            String effectObservation,String effectGraph,JSONObject originalEffect,Runnable originalStateCommit)throws Exception{
        requireCommit(choice,before,after,"typed_effect");need(acceptedDispatch!=null&&originalEffect!=null,"original effect receipts absent");
        need("hepta.general-app-action-attempt.v1".equals(acceptedDispatch.optString("schema"))
                &&task.equals(acceptedDispatch.optString("task_id"))&&modelRun.equals(acceptedDispatch.optString("model_run_id"))
                &&choice.observation.equals(acceptedDispatch.optString("observation_id"))&&choice.graph.equals(acceptedDispatch.optString("graph_sha256"))
                &&Boolean.TRUE.equals(acceptedDispatch.opt("accepted"))&&Boolean.TRUE.equals(acceptedDispatch.opt("dispatch_attempted"))
                &&Boolean.FALSE.equals(acceptedDispatch.opt("physical_input"))&&Boolean.FALSE.equals(acceptedDispatch.opt("model_issued"))
                &&"tool_workflow".equals(acceptedDispatch.optString("actor_kind"))&&!acceptedDispatch.has("error"),"original typed dispatch differs");
        id(effectObservation);sha(effectGraph);need(!effectObservation.equals(choice.observation),"independent effect observation required");
        JSONObject event=commitRecord(choice,before,after,"typed_effect_committed")
                .put("accepted_dispatch_sha256",NotallyWriteWorkflow.hash(acceptedDispatch.toString()))
                .put("effect_observation_id",effectObservation).put("effect_graph_sha256",effectGraph)
                .put("effect_receipt_sha256",NotallyWriteWorkflow.hash(originalEffect.toString()))
                .put("original_effect_gate_precedes_ledger",true);
        current();commit(choice,after,event,originalStateCommit);
    }
    void terminalGoal(Choice choice,float[] before,float[] after,JSONObject originalTerminal,Runnable originalStateCommit)throws Exception{
        requireCommit(choice,before,after,"terminal_goal");
        need(originalTerminal!=null&&Boolean.TRUE.equals(originalTerminal.opt("goal_verified")),"original terminal goal absent");
        JSONObject event=commitRecord(choice,before,after,"terminal_goal_committed")
                .put("original_terminal_sha256",NotallyWriteWorkflow.hash(originalTerminal.toString()))
                .put("original_complete_workflow_gate_precedes_ledger",true);
        current();commit(choice,after,event,originalStateCommit);terminal=true;
    }
    private JSONObject commitRecord(Choice choice,float[] before,float[] after,String kind)throws Exception{
        return new JSONObject().put("kind",kind).put("decision",choice.decision).put("forward_sequence",choice.sequence)
                .put("parent_state_sha256",HcsnModel.floatHash(before)).put("committed_state_sha256",HcsnModel.floatHash(after))
                .put("candidate",new JSONObject(choice.evidence.toString())).put("state_source","actual_npu_return")
                .put("grants_action_authority",false);
    }
    private void commit(Choice choice,float[] after,JSONObject event,Runnable originalStateCommit)throws Exception{
        need(originalStateCommit!=null,"original state assignment absent");float[] snapshot=after.clone();
        synchronized(retirementLock){
            need(!retired&&pending==choice&&!choice.committed,"state commit retired before its assignment");
            long linearized=clock.elapsedMillis();
            need(linearized>=0&&linearized<taskDeadline,"original task deadline expired before state assignment");
            event.put("commit_linearized_elapsed_ms",linearized).put("original_task_deadline_elapsed_ms",taskDeadline)
                    .put("decision_deadline_elapsed_ms",deadline);
            originalStateCommit.run();
            choice.committed=true;committedState=snapshot;commits++;pending=null;events.put(event);
        }
    }
    void retire(){synchronized(retirementLock){retired=true;}}
    JSONObject evidence()throws Exception{
        need(Thread.currentThread()==owner,"original evidence owner required");
        return new JSONObject().put("schema",SCHEMA).put("task_id",task).put("model_run_id",modelRun)
                .put("checkpoint_sha256",LocalRuntimeConfig.MODEL_SHA256).put("initial_state",values(HcsnModel.initialState()))
                .put("initial_state_sha256",HcsnModel.floatHash(HcsnModel.initialState()))
                .put("committed_state",values(committedState)).put("committed_state_sha256",HcsnModel.floatHash(committedState))
                .put("forward_count",lastForward).put("decision_count",decision).put("state_commit_count",commits)
                .put("terminal_goal_committed",terminal).put("retired",retired).put("events",new JSONArray(events.toString()))
                .put("original_task_deadline_elapsed_ms",taskDeadline)
                .put("probe_state_committed",false).put("gpu_state_used",false).put("grants_action_authority",false);
    }
}
