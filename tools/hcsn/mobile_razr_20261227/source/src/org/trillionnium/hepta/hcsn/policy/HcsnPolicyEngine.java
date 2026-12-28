package org.trillionnium.hepta.hcsn.policy;

import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

/**
 * Data-only HCSN policy contract, reconstructed-r2 (new revision after workspace loss).
 * A proposal never grants input authority. The existing controller owns AX, leases,
 * semantic role validation, dispatch, claims, and independent effect readback.
 */
public final class HcsnPolicyEngine {
    public static final String REVISION="hepta-hcsn-policy.reconstructed-r2";
    public static final String PROFILE="hepta-hcsn-razr-v1";
    public static final String ARCHITECTURE="hepta.razr.hcsn-renewal.v1";
    private static final String[] FEATURES={"intent_known","intent_note","intent_flight","intent_product",
        "stage_entry","stage_form","stage_results","stage_verify","candidate_visible","candidate_enabled",
        "candidate_editable","candidate_clickable","candidate_scrollable","candidate_back_available",
        "candidate_target_match","observation_complete","task_fields_complete","literal_available",
        "goal_evidence_present","previous_effect_verified","candidate_observe","candidate_click",
        "candidate_set_text","candidate_finish","uncertainty","budget_remaining","deadline_remaining",
        "action_cost","target_changed","current_owner_verified","prior_failed","bias_one"};
    private static final String[] HEADS={"PERC.visible","PERC.enabled","PERC.target_match","PERC.complete",
        "MEM.prior_effect","MEM.target_changed","MEM.failure","MEM.history_activity","PRED.progress",
        "PRED.completion","PRED.effect","PRED.uncertainty","CTRL.utility","CTRL.budget","CTRL.deadline",
        "CTRL.risk","VERIFY.owner","VERIFY.fields","VERIFY.observation","VERIFY.goal","ACT.observe",
        "ACT.click","ACT.set_text","ACT.finish","LEARN.edit_need","LEARN.retention","LEARN.cost","LEARN.abstain"};
    public static String[] featureNames(){return FEATURES.clone();}
    public static String[] headNames(){return HEADS.clone();}
    public enum Tool { OBSERVE, CLICK, SET_TEXT, FINISH }
    public enum Stage { ENTRY, FORM, RESULTS, VERIFY }
    public enum Role {
        OBSERVE(Tool.OBSERVE,null,null), FINISH(Tool.FINISH,null,null),
        NOTE_CREATE(Tool.CLICK,HcsnIntent.Kind.NOTE,null), NOTE_TITLE(Tool.SET_TEXT,HcsnIntent.Kind.NOTE,"title"),
        NOTE_BODY(Tool.SET_TEXT,HcsnIntent.Kind.NOTE,"body"), NOTE_SAVE(Tool.CLICK,HcsnIntent.Kind.NOTE,null),
        NOTE_REOPEN(Tool.CLICK,HcsnIntent.Kind.NOTE,null), NOTE_VERIFY(Tool.OBSERVE,HcsnIntent.Kind.NOTE,null),
        FLIGHT_OPEN(Tool.CLICK,HcsnIntent.Kind.FLIGHT,null), FLIGHT_ORIGIN(Tool.SET_TEXT,HcsnIntent.Kind.FLIGHT,"origin"),
        FLIGHT_DESTINATION(Tool.SET_TEXT,HcsnIntent.Kind.FLIGHT,"destination"), FLIGHT_DATE(Tool.SET_TEXT,HcsnIntent.Kind.FLIGHT,"date"),
        FLIGHT_PASSENGERS(Tool.SET_TEXT,HcsnIntent.Kind.FLIGHT,"adults"), FLIGHT_QUERY(Tool.CLICK,HcsnIntent.Kind.FLIGHT,null),
        FLIGHT_VERIFY(Tool.OBSERVE,HcsnIntent.Kind.FLIGHT,null), PRODUCT_OPEN_SEARCH(Tool.CLICK,HcsnIntent.Kind.PRODUCT,null),
        PRODUCT_QUERY(Tool.SET_TEXT,HcsnIntent.Kind.PRODUCT,"query"), PRODUCT_SUBMIT(Tool.CLICK,HcsnIntent.Kind.PRODUCT,null),
        PRODUCT_RESULTS(Tool.OBSERVE,HcsnIntent.Kind.PRODUCT,null);
        public final Tool tool; public final HcsnIntent.Kind kind; public final String literalField;
        Role(Tool t,HcsnIntent.Kind k,String f){tool=t;kind=k;literalField=f;}
    }
    public static final class Rejected extends RuntimeException {
        public final String reason;
        public Rejected(String reason){super(reason);this.reason=reason;}
    }
    public static final class Identity {
        public final String profile, architecture, checkpointSha256; public final long editEpoch;
        public Identity(String profile,String architecture,String sha,long epoch){
            need(PROFILE.equals(profile),"retired_or_unknown_model_profile");
            need(ARCHITECTURE.equals(architecture),"unknown_architecture"); need(sha(sha),"checkpoint_sha");need(epoch>=0,"edit_epoch");
            this.profile=profile;this.architecture=architecture;checkpointSha256=sha;editEpoch=epoch;
        }
    }
    public interface Clock { long elapsedMillis(); }
    public interface Provider {
        Identity identity();
        default String boundTaskId(){return null;}
        Step step(float[] features32,float[] previousState64,long absoluteDeadlineElapsedMillis) throws Exception;
    }
    public static final class Step {
        private final float[] state, heads;
        public Step(float[] state,float[] heads){check(state,64,true,"state");check(heads,28,false,"head");this.state=state.clone();this.heads=heads.clone();}
        public float[] state(){return state.clone();} public float[] heads(){return heads.clone();}
    }
    /** Supplied by the original controller, never supplied by the model or a graph. */
    public interface BindingChecks {
        void requireTask(Task task);
        void requireObservation(Task task,Observation observation);
        /** Must bind each role to actual AX and the current unmet workflow field. */
        void requireCandidateRole(Task task,Observation observation,Candidate candidate);
        /** Verify original dispatch claim and independent actual effect readback. */
        void requireEffect(Task task,Proposal proposal,Effect effect);
    }
    public static final class Task {
        public final String taskId, ownerSha256, backgroundGeneration, packageName, installationSha256, leaseSha256, bootId;
        public final int userId, displayId, androidTaskId, targetUid, maximumProposals;
        public final long createdElapsedMillis, deadlineElapsedMillis;
        public final HcsnIntent intent; public final Identity identity; public final BindingChecks checks;
        public Task(String taskId,String ownerText,String generation,String packageName,String installationSha256,
                String leaseSha256,String bootId,int userId,int displayId,int androidTaskId,int targetUid,
                long created,long deadline,int maximumProposals,Identity identity,BindingChecks checks){
            need(taskId!=null&&taskId.matches("[0-9a-f]{32}"),"task_id");
            need(nonempty(generation)&&nonempty(bootId),"generation_boot");need(sha(installationSha256)&&sha(leaseSha256),"installation_lease");
            need(userId==10 && displayId>=2 && androidTaskId>=0 && targetUid>=0 && targetUid/100000==userId,"background_identity_required");
            need(created>=0&&deadline>created,"task_deadline");need(maximumProposals>=1&&maximumProposals<=4096,"proposal_budget");
            need(identity!=null&&checks!=null,"controller_binding_required");
            this.intent=HcsnIntent.parse(ownerText);need(intent.kind!=HcsnIntent.Kind.UNKNOWN,"unknown_owner_intent");
            need(intent.packageName.equals(packageName),"task_package_mismatch");
            this.taskId=taskId;ownerSha256=hash(ownerText.getBytes(StandardCharsets.UTF_8));backgroundGeneration=generation;
            this.packageName=packageName;this.installationSha256=installationSha256;this.leaseSha256=leaseSha256;this.bootId=bootId;
            this.userId=userId;this.displayId=displayId;this.androidTaskId=androidTaskId;this.targetUid=targetUid;
            createdElapsedMillis=created;deadlineElapsedMillis=deadline;this.maximumProposals=maximumProposals;this.identity=identity;this.checks=checks;
        }
    }
    public static final class Facts {
        public final Stage stage;
        public final boolean observationComplete,taskFieldsComplete,goalEvidencePresent,previousEffectVerified,targetChanged,currentOwnerVerified,priorFailed;
        public final float uncertainty,budgetRemaining;
        public Facts(Stage stage,boolean complete,boolean fields,boolean goal,boolean previous,boolean changed,boolean owner,boolean failed,float uncertainty,float budget){
            need(stage!=null,"stage");unit(uncertainty,"uncertainty");unit(budget,"budget");this.stage=stage;
            observationComplete=complete;taskFieldsComplete=fields;goalEvidencePresent=goal;previousEffectVerified=previous;
            targetChanged=changed;currentOwnerVerified=owner;priorFailed=failed;this.uncertainty=uncertainty;budgetRemaining=budget;
        }
    }
    public static final class Candidate {
        public final String candidateId,nodeKey; public final Role role;
        public final boolean visible,enabled,editable,clickable,scrollable,backAvailable,targetMatch;
        public final float actionCost;
        public Candidate(String id,Role role,String nodeKey,boolean visible,boolean enabled,boolean editable,boolean clickable,
                boolean scrollable,boolean backAvailable,boolean targetMatch,float cost){
            need(nonempty(id)&&id.length()<=160&&role!=null,"candidate_identity");unit(cost,"action_cost");
            if(role.tool==Tool.CLICK||role.tool==Tool.SET_TEXT)need(nonempty(nodeKey),"input_requires_original_node");
            candidateId=id;this.role=role;this.nodeKey=nodeKey==null?"":nodeKey;this.visible=visible;this.enabled=enabled;
            this.editable=editable;this.clickable=clickable;this.scrollable=scrollable;this.backAvailable=backAvailable;this.targetMatch=targetMatch;actionCost=cost;
        }
    }
    public static final class Progress {
        public final Role currentUnmetRole;
        public final String actualReadbackSha256,previousVerifiedProposalId;
        public Progress(Role role,String readbackSha,String previousVerifiedProposalId){
            need(role!=null&&role!=Role.OBSERVE&&sha(readbackSha),"workflow_progress_identity");
            need(previousVerifiedProposalId!=null&&(previousVerifiedProposalId.isEmpty()||sha(previousVerifiedProposalId)),"workflow_previous_effect");
            currentUnmetRole=role;actualReadbackSha256=readbackSha;this.previousVerifiedProposalId=previousVerifiedProposalId;
        }
    }
    public static final class Observation {
        public final Task task; public final String observationId,evidenceSha256;public final long capturedElapsedMillis;public final int windowId;
        public final Facts facts;public final Progress progress; public final List<Candidate> candidates;
        public Observation(Task task,String id,String evidence,long captured,int windowId,Facts facts,Progress progress,List<Candidate> candidates){
            need(task!=null&&nonempty(id)&&sha(evidence)&&facts!=null&&progress!=null,"observation_identity");need(captured>=task.createdElapsedMillis&&windowId>=0,"observation_time_window");
            need(progress.currentUnmetRole.kind==null||progress.currentUnmetRole.kind==task.intent.kind,"workflow_intent_mismatch");
            need(candidates!=null&&candidates.size()<=64,"candidate_count");Set<String> ids=new HashSet<String>();
            for(Candidate c:candidates)need(c!=null&&ids.add(c.candidateId),"duplicate_candidate");
            this.task=task;observationId=id;evidenceSha256=evidence;capturedElapsedMillis=captured;this.windowId=windowId;this.facts=facts;this.progress=progress;
            this.candidates=Collections.unmodifiableList(new ArrayList<Candidate>(candidates));
        }
    }
    public static final class Thresholds {
        public final float minimumScore,minimumMargin,maximumUncertainty;public final long maxObservationAgeMillis;
        public final String sha256;
        public Thresholds(float score,float margin,float uncertainty,long age){
            need(finite(score)&&finite(margin)&&margin>0,"threshold_score_margin");unit(uncertainty,"threshold_uncertainty");need(age>0&&age<=60000,"observation_max_age");
            minimumScore=score;minimumMargin=margin;maximumUncertainty=uncertainty;maxObservationAgeMillis=age;
            sha256=hash((REVISION+"|"+Float.toHexString(score)+"|"+Float.toHexString(margin)+"|"+Float.toHexString(uncertainty)+"|"+age).getBytes(StandardCharsets.UTF_8));
        }
    }
    public static final class Proposal {
        public final String proposalId,taskId,ownerSha256,observationId,observationSha256,checkpointSha256,featureSha256,parentStateSha256,nextStateSha256,thresholdSha256;
        public final String progressReadbackSha256,previousVerifiedProposalId;
        public final long editEpoch,expiresElapsedMillis;public final Role role;public final Tool tool;
        public final String candidateId,nodeKey,literal;public final float score,margin;
        public final boolean grantsInputAuthority=false;
        private final float[] nextState;
        private Proposal(Task task,Observation obs,Candidate c,float[] features,float[] parent,Step step,float score,float margin,Thresholds threshold,long expiry,int serial){
            taskId=task.taskId;ownerSha256=task.ownerSha256;observationId=obs.observationId;observationSha256=obs.evidenceSha256;
            checkpointSha256=task.identity.checkpointSha256;editEpoch=task.identity.editEpoch;featureSha256=hashFloats(features);
            progressReadbackSha256=obs.progress.actualReadbackSha256;previousVerifiedProposalId=obs.progress.previousVerifiedProposalId;
            parentStateSha256=hashFloats(parent);nextState=step.state();nextStateSha256=hashFloats(nextState);thresholdSha256=threshold.sha256;
            expiresElapsedMillis=expiry;role=c.role;tool=c.role.tool;candidateId=c.candidateId;nodeKey=c.nodeKey;
            literal=c.role.literalField==null?null:task.intent.fields.get(c.role.literalField);this.score=score;this.margin=margin;
            proposalId=hash((taskId+"|"+serial+"|"+observationId+"|"+observationSha256+"|"+candidateId+"|"+checkpointSha256+"|"+editEpoch+"|"+featureSha256+"|"+progressReadbackSha256+"|"+previousVerifiedProposalId).getBytes(StandardCharsets.UTF_8));
        }
    }
    public static final class Effect {
        public final String proposalId,taskId,observationSha256,checkpointSha256,receiptSha256;
        public final long editEpoch;public final boolean outcomeKnown,dispatchAccepted,effectVerified;
        public Effect(String proposalId,String taskId,String observationSha256,String checkpoint,long epoch,String receipt,
                boolean known,boolean accepted,boolean verified){
            need(sha(proposalId)&&nonempty(taskId)&&sha(observationSha256)&&sha(checkpoint)&&sha(receipt),"effect_identity");
            need(!verified || (known&&accepted),"inconsistent_effect");this.proposalId=proposalId;this.taskId=taskId;
            this.observationSha256=observationSha256;checkpointSha256=checkpoint;editEpoch=epoch;receiptSha256=receipt;
            outcomeKnown=known;dispatchAccepted=accepted;effectVerified=verified;
        }
    }
    public static final class Decision {
        public final Proposal proposal;public final String reason;
        private Decision(Proposal p,String r){proposal=p;reason=r;}
        public boolean proposed(){return proposal!=null;}
    }

    private final Provider provider;private final Clock clock;private final Thresholds thresholds;
    private final Set<String> usedTaskIds=new HashSet<String>();private Session active;
    public HcsnPolicyEngine(Provider provider,Clock clock,Thresholds thresholds){
        need(provider!=null&&clock!=null&&thresholds!=null,"engine_dependencies");this.provider=provider;this.clock=clock;this.thresholds=thresholds;
    }
    public synchronized Session begin(Task task){
        need(task!=null,"task_required");need(active==null || (active.closed&&!active.inFlight),"previous_session_not_drained");
        need(provider.identity()==task.identity,"provider_identity_object_mismatch");
        need(provider.boundTaskId()==null||provider.boundTaskId().equals(task.taskId),"provider_task_mismatch");
        need(usedTaskIds.size()<4096&&!usedTaskIds.contains(task.taskId),"task_reuse_or_ledger_exhausted");
        requireTask(task);usedTaskIds.add(task.taskId);active=new Session(task);return active;
    }
    private void requireTask(Task task){
        long now=clock.elapsedMillis();need(now>=task.createdElapsedMillis&&now<task.deadlineElapsedMillis,"task_expired_or_clock");
        need(provider.identity()==task.identity,"provider_checkpoint_changed");task.checks.requireTask(task);
    }
    public final class Session {
        public final Task task;private float[] state=new float[64];private final Set<String> seenObservations=new HashSet<String>();
        private final Object publication=new Object();private volatile boolean closed,inFlight;private int count;private Proposal pending;
        private boolean hasEffect,lastVerified,lastFailed;private Role workflowRole;private String previousVerifiedProposalId="";
        private Session(Task task){this.task=task;Arrays.fill(state,.5f);}
        public boolean isClosed(){return closed;} public boolean isDrained(){return !inFlight;}
        public void cancel(){synchronized(publication){closed=true;}}
        public synchronized String stateSha256(){return hashFloats(state);}
        private void current(Observation obs){
            need(!closed,"session_closed");requireTask(task);need(obs!=null&&obs.task==task,"foreign_observation_task");
            long now=clock.elapsedMillis();need(now>=obs.capturedElapsedMillis&&now-obs.capturedElapsedMillis<thresholds.maxObservationAgeMillis,"stale_or_future_observation");
            task.checks.requireObservation(task,obs);
            need(obs.facts.currentOwnerVerified&&!obs.facts.targetChanged,"owner_or_target_changed");
            need(obs.progress.previousVerifiedProposalId.equals(previousVerifiedProposalId),"workflow_effect_link_mismatch");
            if(workflowRole==null)workflowRole=obs.progress.currentUnmetRole;
            need(obs.progress.currentUnmetRole==workflowRole,"workflow_phase_not_verified");
            if(hasEffect)need(obs.facts.previousEffectVerified==lastVerified&&obs.facts.priorFailed==lastFailed,"effect_history_mismatch");
            else need(!obs.facts.previousEffectVerified&&!obs.facts.priorFailed,"unearned_effect_history");
        }
        public synchronized Decision propose(Observation obs){
            current(obs);need(pending==null,"effect_readback_required");need(count<task.maximumProposals,"proposal_budget_exhausted");
            need(seenObservations.size()<4096&&seenObservations.add(obs.observationId),"observation_reuse_or_ledger_exhausted");
            final long expiry=Math.min(task.deadlineElapsedMillis,safeAdd(obs.capturedElapsedMillis,thresholds.maxObservationAgeMillis));
            final long featureTime=clock.elapsedMillis();
            final float[] parent=state.clone();Candidate best=null;Step bestStep=null;float[] bestFeatures=null;float bestScore=-Float.MAX_VALUE,second=-Float.MAX_VALUE;
            int considered=0;inFlight=true;
            try {
                for(Candidate c:obs.candidates){
                    if(!eligible(task,obs,c,thresholds))continue;
                    task.checks.requireCandidateRole(task,obs,c);current(obs);
                    float[] f=features(task,obs,c,featureTime);Step step;
                    try { step=provider.step(f.clone(),parent.clone(),expiry); }
                    catch(Rejected e){throw e;}catch(Exception e){throw new Rejected("provider_failed:"+e.getClass().getSimpleName());}
                    need(step!=null,"null_provider_step");current(obs);task.checks.requireCandidateRole(task,obs,c);
                    check(step.state,64,true,"returned_state");check(step.heads,28,false,"returned_heads");
                    float score=step.heads[20+c.role.tool.ordinal()]-step.heads[27];need(finite(score),"nonfinite_score");considered++;
                    if(score>bestScore){second=bestScore;bestScore=score;best=c;bestStep=step;bestFeatures=f;}
                    else if(score>second)second=score;
                }
                current(obs);
                if(best==null)return new Decision(null,"no_eligible_candidate");
                if(bestScore<thresholds.minimumScore)return new Decision(null,"below_authored_threshold");
                float margin=bestScore-(considered>1?second:thresholds.minimumScore);
                if(!finite(margin)||margin<thresholds.minimumMargin)return new Decision(null,"ambiguous_candidate_margin");
                task.checks.requireCandidateRole(task,obs,best);current(obs);
                synchronized(publication){
                    need(!closed,"session_cancelled_before_publication");
                    pending=new Proposal(task,obs,best,bestFeatures,parent,bestStep,bestScore,margin,thresholds,expiry,++count);
                    return new Decision(pending,"typed_proposal_requires_original_dispatch");
                }
            } catch(RuntimeException e){closed=true;throw e;}
            finally {inFlight=false;}
        }
        public synchronized void recordEffect(Proposal original,Effect effect){
            need(!closed,"session_closed");requireTask(task);need(original!=null&&original==pending&&effect!=null,"foreign_or_missing_proposal");
            need(original.proposalId.equals(effect.proposalId)&&task.taskId.equals(effect.taskId)&&
                original.observationSha256.equals(effect.observationSha256)&&task.identity.checkpointSha256.equals(effect.checkpointSha256)&&
                task.identity.editEpoch==effect.editEpoch,"effect_binding_mismatch");
            try {task.checks.requireEffect(task,original,effect);requireTask(task);}
            catch(RuntimeException e){closed=true;throw e;}
            if(!effect.outcomeKnown){closed=true;pending=null;throw new Rejected("effect_outcome_unknown_no_replay");}
            if(original.tool==Tool.FINISH && !(effect.dispatchAccepted&&effect.effectVerified)){
                closed=true;pending=null;throw new Rejected("finish_requires_real_goal_readback");
            }
            synchronized(publication){
                need(!closed,"session_cancelled_before_effect_commit");
                if(effect.effectVerified){state=original.nextState.clone();previousVerifiedProposalId=original.proposalId;workflowRole=nextRole(original.role,workflowRole);}
                pending=null;hasEffect=true;lastVerified=effect.effectVerified;lastFailed=!effect.effectVerified;
                if(original.tool==Tool.FINISH)closed=true;
            }
        }
    }
    private static boolean eligible(Task task,Observation obs,Candidate c,Thresholds threshold){
        Facts f=obs.facts;Role r=c.role;
        if(r.kind!=null&&r.kind!=task.intent.kind)return false;
        if(r!=Role.OBSERVE&&r!=obs.progress.currentUnmetRole)return false;
        if(!stage(r,f.stage)||!c.targetMatch||f.uncertainty>threshold.maximumUncertainty)return false;
        if(r.tool==Tool.OBSERVE)return true;
        if(!f.observationComplete||!f.taskFieldsComplete)return false;
        if(r.tool==Tool.FINISH)return f.goalEvidencePresent&&f.previousEffectVerified&&f.stage==Stage.VERIFY;
        if(!c.visible||!c.enabled||f.budgetRemaining<c.actionCost)return false;
        if(r.tool==Tool.CLICK)return c.clickable;
        return c.editable&&r.literalField!=null&&task.intent.fields.containsKey(r.literalField);
    }
    private static boolean stage(Role r,Stage s){
        switch(r){
            case OBSERVE:return true;
            case NOTE_CREATE:case FLIGHT_OPEN:case PRODUCT_OPEN_SEARCH:return s==Stage.ENTRY;
            case NOTE_TITLE:case NOTE_BODY:case NOTE_SAVE:case FLIGHT_ORIGIN:case FLIGHT_DESTINATION:case FLIGHT_DATE:
            case FLIGHT_PASSENGERS:case FLIGHT_QUERY:case PRODUCT_QUERY:case PRODUCT_SUBMIT:return s==Stage.FORM;
            case NOTE_REOPEN:return s==Stage.RESULTS;
            case PRODUCT_RESULTS:case FLIGHT_VERIFY:return s==Stage.RESULTS||s==Stage.VERIFY;
            case NOTE_VERIFY:case FINISH:return s==Stage.VERIFY;
            default:return false;
        }
    }
    private static Role nextRole(Role verified,Role current){
        switch(verified){
            case NOTE_CREATE:return Role.NOTE_TITLE;case NOTE_TITLE:return Role.NOTE_BODY;case NOTE_BODY:return Role.NOTE_SAVE;
            case NOTE_SAVE:return Role.NOTE_REOPEN;case NOTE_REOPEN:return Role.NOTE_VERIFY;case NOTE_VERIFY:return Role.FINISH;
            case FLIGHT_OPEN:return Role.FLIGHT_ORIGIN;case FLIGHT_ORIGIN:return Role.FLIGHT_DESTINATION;case FLIGHT_DESTINATION:return Role.FLIGHT_DATE;
            case FLIGHT_DATE:return Role.FLIGHT_PASSENGERS;case FLIGHT_PASSENGERS:return Role.FLIGHT_QUERY;case FLIGHT_QUERY:return Role.FLIGHT_VERIFY;case FLIGHT_VERIFY:return Role.FINISH;
            case PRODUCT_OPEN_SEARCH:return Role.PRODUCT_QUERY;case PRODUCT_QUERY:return Role.PRODUCT_SUBMIT;case PRODUCT_SUBMIT:return Role.PRODUCT_RESULTS;case PRODUCT_RESULTS:return Role.FINISH;
            default:return current;
        }
    }
    public static float[] features(Task task,Observation obs,Candidate c,long now){
        need(task!=null&&obs!=null&&obs.task==task&&c!=null&&obs.candidates.contains(c),"feature_binding");
        need(now>=task.createdElapsedMillis&&now<task.deadlineElapsedMillis,"feature_deadline");Facts f=obs.facts;float[] x=new float[32];
        x[0]=1;x[task.intent.kind==HcsnIntent.Kind.NOTE?1:task.intent.kind==HcsnIntent.Kind.FLIGHT?2:3]=1;
        x[4+f.stage.ordinal()]=1;x[8]=b(c.visible);x[9]=b(c.enabled);x[10]=b(c.editable);x[11]=b(c.clickable);
        x[12]=b(c.scrollable);x[13]=b(c.backAvailable);x[14]=b(c.targetMatch);x[15]=b(f.observationComplete);x[16]=b(f.taskFieldsComplete);
        x[17]=b(c.role.literalField!=null&&task.intent.fields.containsKey(c.role.literalField));x[18]=b(f.goalEvidencePresent);x[19]=b(f.previousEffectVerified);
        x[20+c.role.tool.ordinal()]=1;x[24]=f.uncertainty;x[25]=f.budgetRemaining;
        x[26]=(float)((double)(task.deadlineElapsedMillis-now)/(double)(task.deadlineElapsedMillis-task.createdElapsedMillis));
        x[27]=c.actionCost;x[28]=b(f.targetChanged);x[29]=b(f.currentOwnerVerified);x[30]=b(f.priorFailed);x[31]=1;
        check(x,32,true,"features");return x;
    }
    private static float b(boolean value){return value?1:0;}
    static void need(boolean condition,String reason){if(!condition)throw new Rejected(reason);}
    private static boolean nonempty(String s){return s!=null&&!s.isEmpty();}
    private static boolean sha(String s){return s!=null&&s.matches("[0-9a-f]{64}");}
    private static boolean finite(float x){return !Float.isNaN(x)&&!Float.isInfinite(x);}
    private static void unit(float x,String reason){need(finite(x)&&x>=0&&x<=1,reason);}
    private static void check(float[] a,int n,boolean unit,String what){need(a!=null&&a.length==n,what+"_shape");for(float x:a){need(finite(x),what+"_nonfinite");if(unit)unit(x,what+"_range");}}
    private static long safeAdd(long a,long b){return a>Long.MAX_VALUE-b?Long.MAX_VALUE:a+b;}
    public static String hashFloats(float[] floats){ByteBuffer b=ByteBuffer.allocate(floats.length*4).order(ByteOrder.LITTLE_ENDIAN);for(float x:floats)b.putFloat(x);return hash(b.array());}
    public static String hash(byte[] bytes){try{byte[] d=MessageDigest.getInstance("SHA-256").digest(bytes);StringBuilder s=new StringBuilder();for(byte b:d)s.append(String.format(java.util.Locale.ROOT,"%02x",b&255));return s.toString();}catch(Exception e){throw new IllegalStateException(e);}}
}
