package org.trillionnium.hepta.local;

import android.os.SystemClock;
import java.io.File;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.UUID;
import org.json.JSONArray;
import org.json.JSONObject;
import org.trillionnium.hepta.background.ExplicitReadTaskIntent;
import org.trillionnium.hepta.background.ProfileInstallation;
import org.trillionnium.hepta.hcsn.HcsnModel;
import org.trillionnium.hepta.hcsn.HcsnStep;
import org.trillionnium.hepta.hcsn.policy.HcsnIntent;

/** Finite JD semantics and actual HCSN candidate scoring. Existing exact005
 * dispatch retains every input fence. No legacy model or fake child identity. */
final class GeneralAppHcsnJdQuery {
    static final String PACKAGE="com.jingdong.app.mall";
    static final String CHECKPOINT=GeneralAppHcsnNoteProposal.CHECKPOINT;
    private static final long AGE_MS=1500;
    private static final float SCORE=.5f,MARGIN=.1f;
    private GeneralAppHcsnJdQuery(){}
    private enum Kind { OBSERVE(20),OPEN_SEARCH(21),TYPE_QUERY(22),SEARCH(21),DISMISS_AUTHENTICATION(21);
        final int head;Kind(int h){head=h;} }
    private static final class Choice {
        final Kind kind;final GeneralAppObservation.Node node;
        Choice(Kind k,GeneralAppObservation.Node n){kind=k;node=n;}
    }
    private static final class Selected {
        final Choice choice;final GeneralAppObservation source;final float[] next;
        final String modelRunId,receiptSha;final JSONObject numeric;
        final ActionDecision action;final long deadline;
        Selected(Choice c,GeneralAppObservation v,HcsnStep s,String id,String sha,JSONObject e,ActionDecision a,long d){
            choice=c;source=v;next=s.state.clone();modelRunId=id;receiptSha=sha;numeric=e;action=a;deadline=d;}
    }
    static boolean supports(GeneralAppSession.Run run){
        if(run==null||run.resource==null||!run.runtime.configuration().hcsnConfiguration())return false;
        HcsnIntent p=HcsnIntent.parse(run.intent.owner);ProfileInstallation t=run.resource.target();
        GeneralAppJdReadOnlyRequest.Search original=GeneralAppJdReadOnlyRequest.parseSearch(run.intent.owner,t.packageName);
        return p.kind==HcsnIntent.Kind.PRODUCT&&"query_results_only".equals(p.fields.get("scope"))
                &&PACKAGE.equals(p.packageName)&&PACKAGE.equals(t.packageName)&&original!=null
                &&original.query.equals(p.fields.get("query"))&&original.ownerSha256.equals(run.intent.ownerSha256)
                &&t.profile.userId==10&&t.versionCode==GeneralAppJdHomeProjection.VERSION
                &&GeneralAppJdHomeProjection.APK.equals(t.apkHashes.get("base"))
                &&t.signerSha256.size()==1&&t.signerSha256.contains(GeneralAppJdHomeProjection.SIGNER);
    }
    static final class Request {
        final GeneralAppSession.Run run;final GeneralAppResource resource;
        final LocalModelEngine.RuntimeGeneration runtime;final HcsnLocalInferenceAdapter adapter;
        final LocalRuntimeConfig config;final LocalInference.CurrentTask originalTask;
        final GeneralAppJdReadOnlyRequest.Search owner;
        final String ownerText,targetSha,authorizationSha,runtimeSha;final long began;
        private final Thread thread=Thread.currentThread();private final JSONArray events=new JSONArray();
        private float[] state=HcsnModel.initialState();private volatile boolean cancelled;
        private Selected pending;private JSONObject returned,querySource,queryReturn,submitSource,submitReturn,result;
        private boolean dispatchInFlight,executed,terminalWritten,gpuReady;private int forwards,decisions,verifiedInputs;
        private long returnedAt;
        private long dispatchPreparationStarted,dispatchPreparationDeadline;
        private boolean initialReadRecoveryUsed;private JSONObject initialReadRecovery;
        private boolean authenticationDismissAttempted;
        // Only the original verified-effect commit writes these live markers.
        private Kind lastVerifiedEffectKind;
        private GeneralAppObservation lastVerifiedEffectObservation;
        private String lastVerifiedEffectAttemptId,lastVerifiedEffectStateSha;
        private HomeProposalRetirement homeRetirement;
        private boolean homeFrameRecoveryUsed;
        private long homeRecoveryDecisionDeadline;
        private HomeReadAttempt originalHomeRead;
        private boolean preparedHomeUsed;
        private GeneralAppHcsnJdPreparedInput preparedHome;
        private static final class HomeReadAttempt {
            final Selected selected;final GeneralAppSession.DispatchGate.UnclaimedBoundary boundary;
            final long started,deadline;boolean claimStamped;JSONObject stampedAttempt;String claimSha256;
            HomeReadAttempt(Selected s,GeneralAppSession.DispatchGate.UnclaimedBoundary b,long start,long end){
                selected=s;boundary=b;started=start;deadline=end;}
        }
        private static final class HomeProposalRetirement {
            final String id;final HomeReadAttempt original;final Selected retired;
            final GeneralAppObservation source;final Thread thread=Thread.currentThread();
            final String stateSha;final int decisions,actions;final long retiredAt;
            Selected replacement;boolean admissionRecorded;
            HomeProposalRetirement(HomeReadAttempt o,String sha,int d,int a,long at){
                id=UUID.randomUUID().toString();original=o;retired=o.selected;source=o.selected.source;
                stateSha=sha;decisions=d;actions=a;retiredAt=at;}
        }

        private Request(GeneralAppSession.Run r,GeneralAppObservation view)throws Exception{
            need(supports(r)&&view!=null&&view.run==r&&r.inference instanceof HcsnLocalInferenceAdapter
                    &&r.hcsnJdRequest==null&&r.hcsnNoteRequest==null&&r.hcsnSearchRequest==null
                    &&r.originalBoundModelTask==null&&r.round==null&&r.actions==0&&r.modelRounds==0
                    &&r.searchOrigin==null&&r.searchRequest==null&&r.searchProposal==null
                    &&r.nativeSearchRequest==null&&r.nativeSearchProposal==null&&r.readTask.matched(),"EMPTY_ORIGINAL_JD_SCOPE");
            r.requireCurrent();run=r;resource=r.resource;runtime=r.runtime;config=runtime.configuration();
            adapter=(HcsnLocalInferenceAdapter)r.inference;ownerText=r.intent.owner;
            owner=GeneralAppJdReadOnlyRequest.parseSearch(ownerText,resource.target().packageName);
            targetSha=resource.target().sha256;authorizationSha=r.authorization.sha256;runtimeSha=runtime.source.sha();
            began=SystemClock.elapsedRealtime();
            originalTask=new LocalInference.CurrentTask(r.task,r.intent.ownerSha256,resource.generation,PACKAGE,
                    resource.display,r.workDeadline(),ownerText.getBytes(StandardCharsets.UTF_8),this::requireScope);
        }
        void requireScope()throws Exception{
            need(!cancelled&&Thread.currentThread()==thread&&run.hcsnJdRequest==this&&run.hcsnNoteRequest==null
                    &&run.hcsnSearchRequest==null&&run.originalBoundModelTask==originalTask&&run.runtime==runtime
                    &&run.resource==resource&&run.inference==adapter&&adapter.configuration()==config
                    &&resource.owner==run&&resource.selected==run.selected&&resource.display>1
                    &&resource.display==originalTask.displayId&&resource.generation.equals(originalTask.backgroundGeneration)
                    &&targetSha.equals(resource.target().sha256)&&authorizationSha.equals(run.authorization.sha256)
                    &&runtimeSha.equals(runtime.source.sha())&&run.task.equals(originalTask.taskId)
                    &&ownerText.equals(run.intent.owner)&&owner.ownerSha256.equals(run.intent.ownerSha256)
                    &&supports(run)&&(!gpuReady||CHECKPOINT.equals(adapter.modelSha256())&&adapter.editEpoch()==1)
                    &&run.workDeadline()==originalTask.taskDeadlineElapsedMillis
                    &&SystemClock.elapsedRealtime()<originalTask.taskDeadlineElapsedMillis,"SCOPE_RETIRED_OR_CHANGED");
            run.requireCurrent();run.gate.ready();resource.requireReadActive();
        }
        void cancel(){cancelled=true;}
        JSONObject execute(GeneralAppObservation initial)throws Exception{
            requireScope();need(!executed,"ONE_WORKFLOW");executed=true;
            GeneralAppObservation entry=initial,current=null;
            try{
                entry=admitInitialRead(initial);
                run.hcsnOpen(originalTask,Math.min(originalTask.taskDeadlineElapsedMillis,SystemClock.elapsedRealtime()+20000));
                need(CHECKPOINT.equals(adapter.modelSha256())&&adapter.editEpoch()==1,"EDITED_GPU_IDENTITY");gpuReady=true;
                current=entry;
                if(current.readOnlyLogin.active){
                    need(!authenticationDismissAttempted&&forwards==0&&decisions==0&&verifiedInputs==0
                            &&run.actions==0&&run.modelRounds==0&&pending==null&&returned==null,
                            "ONE_INITIAL_AUTHENTICATION_DISMISS");
                    authenticationDismissAttempted=true;
                    List<Choice> dismiss=authenticationDismisses(current);
                    need(dismiss.size()==1,"CURRENT_UNIQUE_AUTHENTICATION_DISMISS_REQUIRED");
                    Selected selected=choose(current,Kind.DISMISS_AUTHENTICATION,dismiss);
                    dispatch(selected);
                    current=awaitEffect(entry,current,Kind.DISMISS_AUTHENTICATION);
                    commit(current);
                }
                List<Choice> edit=queries(current);
                if(edit.isEmpty()){
                    need(current.jdHomeProjection!=null&&current.jdHomeProjection.search!=null
                            &&current.jdHomeProjection.search.contractSha256.equals(owner.contractSha256)
                            &&!current.jdHomeProjection.diagnostic,"ORIGINAL_HOME_SEARCH_ROLE_REQUIRED");
                    GeneralAppObservation previous=current;
                    current=dispatchPreparedHome(current);
                    if(previous!=entry&&previous!=current)previous.close();
                    current=awaitEffect(entry,current,Kind.OPEN_SEARCH);commit(current);
                }
                edit=queries(current);need(!edit.isEmpty(),"QUERY_EDITOR_REQUIRED");
                Selected type=choose(current,Kind.TYPE_QUERY,edit);querySource=new JSONObject(current.evidence.toString());
                dispatch(type);queryReturn=new JSONObject(returned.toString());
                current=awaitEffect(entry,current,Kind.TYPE_QUERY);commit(current);
                JSONObject progress=current.readResult.getJSONObject("jd_query_progress");
                need(Boolean.TRUE.equals(progress.opt("literal_query_readback_verified"))
                        &&Boolean.TRUE.equals(progress.opt("query_chain_current")),"REAL_LITERAL_READBACK_BEFORE_SEARCH");
                List<Choice> submits=searchButtons(current);need(!submits.isEmpty(),"CURRENT_ORDINARY_SEARCH_BUTTON_REQUIRED");
                Selected search=choose(current,Kind.SEARCH,submits);submitSource=new JSONObject(current.evidence.toString());
                dispatch(search);submitReturn=new JSONObject(returned.toString());
                current=awaitEffect(entry,current,Kind.SEARCH);
                // Retain the pending branch: a returned query is not a verified result.
                result=GeneralAppHcsnJdResult.collect(run,current,querySource,queryReturn,submitSource,submitReturn);
                events.put(new JSONObject().put("kind","accepted_search_and_fresh_read_result_unverified")
                        .put("observation_id",current.id).put("graph_sha256",current.graph.sha256)
                        .put("numeric_state_committed",false).put("result_candidate",result));
                return evidence(null);
            }finally{
                if(current!=null&&current!=entry)current.close();
                if(entry!=initial)entry.close();
            }
        }
        /** Complete the original read-only ACTION preparation before creating
         * any OPEN_SEARCH proposal. Its 16s clock is never restarted. */
        private GeneralAppObservation dispatchPreparedHome(GeneralAppObservation source)throws Exception{
            requireObservation(source);
            need(!preparedHomeUsed&&preparedHome==null&&originalHomeRead==null&&homeRetirement==null
                    &&!homeFrameRecoveryUsed&&pending==null&&returned==null&&!dispatchInFlight
                    &&homeVerifiedPrefixCurrent(source)&&decisions==verifiedInputs
                    &&forwards==decisions*2&&run.modelRounds==decisions,
                    "ONE_UNSELECTED_HOME_PREPARATION");
            preparedHomeUsed=true;
            final int oldActions=run.actions,oldDecisions=decisions,oldForwards=forwards;
            final int oldInputs=verifiedInputs,oldConsumed=run.consumedAttempts.size();
            final String parent=HcsnModel.floatHash(state);
            final GeneralAppSession.DispatchGate.UnclaimedBoundary boundary=run.dispatchGate.unclaimedBoundary();
            final long start=SystemClock.elapsedRealtime();
            final long deadline=GeneralAppObservation.actionPreparationDeadline(start,source.started,
                    originalTask.taskDeadlineElapsedMillis,resource.expires);
            GeneralAppObservation fresh=GeneralAppHcsnJdPreparedInput.prepare(run,deadline);
            boolean keep=false;
            try{
                requireObservation(fresh);sameHomeTask(source,fresh.evidence);
                need(boundary.unchanged()&&pending==null&&returned==null&&!dispatchInFlight
                        &&homeVerifiedPrefixCurrent(source)&&run.actions==oldActions&&decisions==oldDecisions
                        &&forwards==oldForwards&&verifiedInputs==oldInputs&&run.modelRounds==oldDecisions
                        &&run.consumedAttempts.size()==oldConsumed&&parent.equals(HcsnModel.floatHash(state))
                        &&fresh.started>=start&&fresh.completed<deadline,
                        "HOME_PREPARATION_CHANGED_BEFORE_MODEL");
                preparedHome=new GeneralAppHcsnJdPreparedInput(this,source,fresh,boundary,start,deadline,
                        oldActions,oldDecisions,oldForwards,oldInputs,oldConsumed,parent);
                boolean ready=fresh.jdHomeProjection!=null&&fresh.jdHomeProjection.search!=null
                        &&!fresh.jdHomeProjection.diagnostic
                        &&fresh.jdHomeProjection.search.contractSha256.equals(owner.contractSha256)
                        &&queries(fresh).isEmpty();
                events.put(preparedHome.evidence().put("kind","home_prepared_before_model").put("home_ready",ready)
                        .put("prior_verified_effect_role",lastVerifiedEffectKind==null?JSONObject.NULL:lastVerifiedEffectKind.name())
                        .put("prior_verified_effect_attempt_id",lastVerifiedEffectAttemptId==null?JSONObject.NULL:lastVerifiedEffectAttemptId)
                        .put("prior_verified_effect_observation_id",lastVerifiedEffectObservation==null?JSONObject.NULL:lastVerifiedEffectObservation.id)
                        .put("prior_verified_effect_state_sha256",lastVerifiedEffectStateSha==null?JSONObject.NULL:lastVerifiedEffectStateSha));
                need(ready,"PREPARED_HOME_CURRENT_ROLE_REQUIRED");
                List<Choice> choices=new ArrayList<>();
                choices.add(choice(fresh,Kind.OPEN_SEARCH,fresh.jdHomeProjection.textId));
                Selected selected=choose(fresh,Kind.OPEN_SEARCH,choices);
                need(preparedHomeProgressCurrent(selected),"PREPARED_HOME_SELECTION_CHANGED");
                preparedHome.select(selected.action,selected.modelRunId);
                events.put(preparedHome.evidence().put("kind","prepared_home_proposal_selected")
                        .put("model_run_id",selected.modelRunId).put("numeric_proposal_sha256",selected.receiptSha)
                        .put("model_rounds",run.modelRounds).put("selection_deadline_elapsed_ms",selected.deadline));
                dispatch(selected);keep=true;return fresh;
            }finally{
                if(preparedHome!=null){preparedHome.close();preparedHome=null;}
                if(!keep)fresh.close();
            }
        }
        private boolean preparedHomeProgressCurrent(Selected selected){
            GeneralAppHcsnJdPreparedInput p=preparedHome;
            return p!=null&&selected!=null&&p.request==this&&p.source==selected.source&&p.anchor!=p.source
                    &&Thread.currentThread()==thread&&!cancelled&&homeVerifiedPrefixCurrent(p.anchor)
                    &&p.boundary.unchanged()&&pending==selected&&returned==null
                    &&selected.choice.kind==Kind.OPEN_SEARCH&&run.actions==p.actions
                    &&verifiedInputs==p.verifiedInputs&&run.consumedAttempts.size()==p.consumedAttempts
                    &&decisions==p.decisions+1&&run.modelRounds==decisions&&forwards==p.forwards+2
                    &&p.stateSha.equals(HcsnModel.floatHash(state));
        }
        GeneralAppHcsnJdPreparedInput requirePreparedHomeSelection(GeneralAppObservation source,
                ActionDecision action,String model)throws Exception{
            if(preparedHome==null)return null;
            requireOrigin(source,action,model,true);
            need(pending!=null&&preparedHomeProgressCurrent(pending)&&preparedHome.source==source
                    &&source.before==preparedHome.before&&source.after==preparedHome.after,
                    "PREPARED_HOME_ORIGINAL_SELECTION_REQUIRED");
            return preparedHome;
        }
        private void recordPreparedHomeAdmission(Selected selected)throws Exception{
            if(preparedHome==null)return;
            requirePreparedHomeSelection(selected.source,selected.action,selected.modelRunId);
            need(dispatchPreparationDeadline==preparedHome.lease.inputDeadline
                    &&dispatchPreparationStarted>=selected.source.completed
                    &&dispatchPreparationStarted<selected.deadline,"PREPARED_HOME_ORIGINAL_ADMISSION");
            events.put(preparedHome.evidence().put("kind","prepared_home_dispatch_admitted")
                    .put("model_run_id",selected.modelRunId).put("numeric_proposal_sha256",selected.receiptSha)
                    .put("selection_deadline_elapsed_ms",selected.deadline)
                    .put("dispatch_started_elapsed_ms",dispatchPreparationStarted)
                    .put("dispatch_deadline_elapsed_ms",dispatchPreparationDeadline));
        }

        private GeneralAppObservation dispatchHome(GeneralAppObservation source)throws Exception{
            need(originalHomeRead==null&&!homeFrameRecoveryUsed,"ONE_ORIGINAL_HOME_READ");
            List<Choice> open=new ArrayList<>();open.add(choice(source,Kind.OPEN_SEARCH,source.jdHomeProjection.textId));
            Selected selected=choose(source,Kind.OPEN_SEARCH,open);
            long now=SystemClock.elapsedRealtime();
            long deadline=GeneralAppObservation.actionPreparationDeadline(now,source.started,
                    originalTask.taskDeadlineElapsedMillis,resource.expires);
            originalHomeRead=new HomeReadAttempt(selected,run.dispatchGate.unclaimedBoundary(),now,deadline);
            try{dispatch(selected);return source;}
            catch(Exception failure){
                if(homeNewRoundEligible(source,selected,failure))
                    return retireHomeProposalForNewRound(source,selected,failure);
                GeneralAppObservation fresh=recoverHomeBeforeClaim(source,selected,failure);
                if(fresh==null)throw failure;
                return fresh;
            }
        }
        private boolean homeVerifiedPrefixCurrent(GeneralAppObservation source){
            if(source==null||source.run!=run||source.graph==null||source.graph.closed)return false;
            if(run.actions==0&&verifiedInputs==0&&run.consumedAttempts.isEmpty())
                return !authenticationDismissAttempted&&lastVerifiedEffectKind==null
                        &&lastVerifiedEffectObservation==null&&lastVerifiedEffectAttemptId==null
                        &&lastVerifiedEffectStateSha==null;
            return authenticationDismissAttempted&&run.actions==1&&verifiedInputs==1
                    &&lastVerifiedEffectKind==Kind.DISMISS_AUTHENTICATION
                    &&lastVerifiedEffectObservation==source&&lastVerifiedEffectAttemptId!=null
                    &&run.consumedAttempts.size()==1&&run.consumedAttempts.contains(lastVerifiedEffectAttemptId)
                    &&state!=null&&lastVerifiedEffectStateSha!=null
                    &&lastVerifiedEffectStateSha.equals(HcsnModel.floatHash(state));
        }
        private boolean homeNewRoundEligible(GeneralAppObservation source,Selected selected,Exception failure){
            HomeReadAttempt original=originalHomeRead;
            return !cancelled&&Thread.currentThread()==thread&&GeneralAppObservation.targetStateChangedStale(failure)
                    &&!GeneralAppObservation.initialRootRefreshStale(failure)
                    &&"GENERAL_APP_ACTION_GENERAL_APP_AX_CONTINUITY_TARGET_STATE_CHANGED".equals(failure.getMessage())
                    &&homeRetirement==null&&!homeFrameRecoveryUsed&&homeRecoveryDecisionDeadline==0
                    &&original!=null&&original.selected==selected&&!original.claimStamped
                    &&original.stampedAttempt==null&&original.claimSha256==null
                    &&selected!=null&&selected.source==source&&selected.choice.kind==Kind.OPEN_SEARCH
                    &&pending==selected&&returned==null&&!dispatchInFlight
                    &&dispatchPreparationStarted==0&&dispatchPreparationDeadline==0
                    &&homeVerifiedPrefixCurrent(source)&&decisions==verifiedInputs+1
                    &&forwards==decisions*2&&run.modelRounds==decisions
                    &&run.modelRounds<run.intent.budget.maxRounds&&original.boundary.unchanged();
        }
        private HomeProposalRetirement retireHomeSelection(GeneralAppObservation source,Selected selected,
                Exception failure,long now){
            need(homeNewRoundEligible(source,selected,failure),"HOME_NEW_ROUND_UNCLAIMED_RETIREMENT_REQUIRED");
            need(now>=originalHomeRead.started&&now<originalTask.taskDeadlineElapsedMillis,
                    "HOME_NEW_ROUND_ORIGINAL_TASK_EXPIRED");
            HomeProposalRetirement retired=new HomeProposalRetirement(originalHomeRead,HcsnModel.floatHash(state),
                    decisions,run.actions,now);
            // Retire the old selection itself before boundary.consume can hand
            // its single claim custody to the new round. Never restore pending.
            pending=null;homeRetirement=retired;return retired;
        }
        private boolean retiredHomeStateCurrent(HomeProposalRetirement retired){
            if(cancelled||retired==null||homeRetirement!=retired||Thread.currentThread()!=retired.thread
                    ||homeFrameRecoveryUsed||homeRecoveryDecisionDeadline!=0
                    ||originalHomeRead!=retired.original||originalHomeRead.selected!=retired.retired
                    ||retired.retired.source!=retired.source||originalHomeRead.claimStamped
                    ||originalHomeRead.stampedAttempt!=null||originalHomeRead.claimSha256!=null
                    ||returned!=null||!originalHomeRead.boundary.unchanged()
                    ||!homeVerifiedPrefixCurrent(retired.source)||run.actions!=retired.actions
                    ||!retired.stateSha.equals(HcsnModel.floatHash(state)))return false;
            int expected=retired.decisions+(retired.replacement==null?0:1);
            return pending==retired.replacement&&decisions==expected&&run.modelRounds==expected
                    &&forwards==expected*2;
        }
        private GeneralAppObservation retireHomeProposalForNewRound(GeneralAppObservation source,
                Selected selected,Exception failure)throws Exception{
            requireScope();
            GeneralAppSession.LastObservation.Snapshot failed=run.lastObservation.snapshot();
            HomeReadAttempt original=originalHomeRead;
            need(failed!=null&&!failed.id.equals(source.id)&&failed.finished>=original.started,
                    "HOME_NEW_ROUND_FAILED_COMPLETE_READ_REQUIRED");
            JSONObject failedRead=failed.copy();sameHomeTask(source,failedRead);
            long now=SystemClock.elapsedRealtime();
            need(failedRead.getLong("started_elapsed_ms")>=original.started&&failed.finished<=now
                    &&failed.finished<original.deadline&&!source.graph.sha256.equals(failedRead.getString("graph_sha256")),
                    "HOME_NEW_ROUND_ORIGINAL_RECHECK_CLOCK_AND_CHANGE");
            HomeProposalRetirement retired=retireHomeSelection(source,selected,failure,now);
            events.put(new JSONObject().put("kind","unclaimed_home_proposal_retired_for_new_round")
                    .put("retirement_id",retired.id).put("model_run_id",selected.modelRunId)
                    .put("numeric_proposal_sha256",selected.receiptSha)
                    .put("observation_id",source.id).put("graph_sha256",source.graph.sha256)
                    .put("failed_observation_id",failed.id).put("failed_observation_sha256",failed.sha256)
                    .put("first_dispatch_started_elapsed_ms",original.started)
                    .put("old_preparation_deadline_elapsed_ms",original.deadline).put("retired_elapsed_ms",now)
                    .put("original_work_deadline_elapsed_ms",originalTask.taskDeadlineElapsedMillis)
                    .put("typed_failure",failure.getMessage()).put("maximum_retirements",1)
                    .put("old_pending_retired",true).put("claim_stamp_seen",false).put("live_gate_unchanged",true)
                    .put("action_attempts",run.actions).put("consumed_attempts",run.consumedAttempts.size())
                    .put("retired_proposal_action_attempts",0).put("retired_proposal_consumed_attempts",0)
                    .put("retired_proposal_dispatch_attempted",false).put("typed_numeric_decisions",decisions)
                    .put("actual_gpu_forward_calls",forwards).put("model_rounds",run.modelRounds)
                    .put("prior_verified_effect_role",lastVerifiedEffectKind==null?JSONObject.NULL:lastVerifiedEffectKind.name())
                    .put("prior_verified_effect_attempt_id",lastVerifiedEffectAttemptId==null?JSONObject.NULL:lastVerifiedEffectAttemptId)
                    .put("prior_verified_effect_observation_id",lastVerifiedEffectObservation==null?JSONObject.NULL:lastVerifiedEffectObservation.id)
                    .put("prior_verified_effect_state_sha256",lastVerifiedEffectStateSha==null?JSONObject.NULL:lastVerifiedEffectStateSha)
                    .put("numeric_state_sha256",retired.stateSha).put("numeric_state_committed",false)
                    .put("input_replayed",false).put("old_proposal_deadline_extended",false)
                    .put("dispatch_gate_replaced",false).put("task_or_lease_replaced",false)
                    .put("serialized_evidence_grants_authority",false));
            requireScope();need(retiredHomeStateCurrent(retired)&&!dispatchInFlight,
                    "HOME_NEW_ROUND_RETIREMENT_CHANGED");
            need(original.boundary.consume(),"HOME_NEW_ROUND_ORIGINAL_GATE_CHANGED");
            // This custody limit is the unchanged task deadline. capture keeps
            // its own original 16s full-read budget; the new selected proposal
            // gets its own unchanged admission/preparation limits below.
            try(GeneralAppSession.Run.HcsnReadLimit limit=run.boundHcsnRead(this,
                    originalTask.taskDeadlineElapsedMillis,original.boundary)){
                requireScope();need(retiredHomeStateCurrent(retired)&&!dispatchInFlight,
                        "HOME_NEW_ROUND_BEFORE_READ_CHANGED");
                GeneralAppObservation fresh=GeneralAppObservation.capture(run);boolean keep=false;
                try{
                    requireObservation(fresh);sameHomeTask(source,fresh.evidence);
                    need(retiredHomeStateCurrent(retired)&&!dispatchInFlight&&fresh.started>=retired.retiredAt
                            &&!fresh.id.equals(source.id)&&!fresh.id.equals(failed.id)
                            &&source.graph.window.same(fresh.graph.window)
                            &&source.graph.window.set.sha256.equals(fresh.graph.window.set.sha256),
                            "HOME_NEW_ROUND_FRESH_OWNED_READ_REQUIRED");
                    boolean ready=fresh.jdHomeProjection!=null&&fresh.jdHomeProjection.search!=null
                            &&!fresh.jdHomeProjection.diagnostic
                            &&fresh.jdHomeProjection.search.contractSha256.equals(owner.contractSha256)
                            &&queries(fresh).isEmpty();
                    events.put(new JSONObject().put("kind","fresh_home_new_round_read")
                            .put("retirement_id",retired.id).put("retired_model_run_id",selected.modelRunId)
                            .put("observation_id",fresh.id).put("graph_sha256",fresh.graph.sha256)
                            .put("sample",1).put("home_ready",ready)
                            .put("original_work_deadline_elapsed_ms",originalTask.taskDeadlineElapsedMillis)
                            .put("numeric_state_sha256",retired.stateSha).put("action_attempts",run.actions)
                            .put("consumed_attempts",run.consumedAttempts.size()).put("model_rounds",run.modelRounds)
                            .put("numeric_state_committed",false).put("input_replayed",false));
                    need(ready,"HOME_NEW_ROUND_CURRENT_HOME_ROLE_REQUIRED");
                    need(retiredHomeStateCurrent(retired)&&run.modelRounds<run.intent.budget.maxRounds,
                            "HOME_NEW_ROUND_ORIGINAL_BUDGET_REQUIRED");
                    List<Choice> choices=new ArrayList<>();
                    choices.add(choice(fresh,Kind.OPEN_SEARCH,fresh.jdHomeProjection.textId));
                    Selected replacement=choose(fresh,Kind.OPEN_SEARCH,choices);retired.replacement=replacement;
                    need(!replacement.modelRunId.equals(selected.modelRunId)&&retiredHomeStateCurrent(retired),
                            "HOME_NEW_ROUND_DISTINCT_CURRENT_SELECTION_REQUIRED");
                    events.put(new JSONObject().put("kind","new_home_round_proposal_selected")
                            .put("retirement_id",retired.id).put("retired_model_run_id",selected.modelRunId)
                            .put("model_run_id",replacement.modelRunId).put("numeric_proposal_sha256",replacement.receiptSha)
                            .put("observation_id",fresh.id).put("graph_sha256",fresh.graph.sha256)
                            .put("model_rounds",run.modelRounds).put("selection_deadline_elapsed_ms",replacement.deadline)
                            .put("original_work_deadline_elapsed_ms",originalTask.taskDeadlineElapsedMillis)
                            .put("numeric_state_sha256",retired.stateSha).put("numeric_state_committed",false)
                            .put("input_replayed",false).put("old_proposal_deadline_extended",false));
                    // This is a new proposal. The original dispatcher still
                    // makes a full fresh preparation and final input read.
                    dispatch(replacement);keep=true;return fresh;
                }finally{if(!keep)fresh.close();}
            }
        }
        private void recordNewHomeAdmission(Selected selected)throws Exception{
            HomeProposalRetirement retired=homeRetirement;
            if(retired==null||retired.replacement!=selected)return;
            requireScope();need(retiredHomeStateCurrent(retired)&&dispatchInFlight
                    &&!retired.admissionRecorded&&dispatchPreparationStarted>=selected.source.completed
                    &&dispatchPreparationStarted<selected.deadline
                    &&dispatchPreparationDeadline>dispatchPreparationStarted,"HOME_NEW_ROUND_EXACT_ADMISSION_REQUIRED");
            retired.admissionRecorded=true;
            events.put(new JSONObject().put("kind","new_home_round_dispatch_admitted")
                    .put("retirement_id",retired.id).put("retired_model_run_id",retired.retired.modelRunId)
                    .put("model_run_id",selected.modelRunId).put("numeric_proposal_sha256",selected.receiptSha)
                    .put("observation_id",selected.source.id).put("graph_sha256",selected.source.graph.sha256)
                    .put("preparation_started_elapsed_ms",dispatchPreparationStarted)
                    .put("preparation_deadline_elapsed_ms",dispatchPreparationDeadline)
                    .put("selection_deadline_elapsed_ms",selected.deadline)
                    .put("original_work_deadline_elapsed_ms",originalTask.taskDeadlineElapsedMillis)
                    .put("numeric_state_committed",false).put("input_replayed",false)
                    .put("old_proposal_deadline_extended",false));
        }
        private boolean homeRecoveryEligible(GeneralAppObservation source,Selected selected,Exception failure){
            HomeReadAttempt original=originalHomeRead;
            if(!GeneralAppObservation.stale(failure)||GeneralAppObservation.initialRootRefreshStale(failure))return false;
            boolean node="GENERAL_APP_NODE_REFRESH_STALE".equals(failure.getMessage());
            boolean frame="GENERAL_APP_FRAME_CHANGED_BEFORE_ACTION".equals(failure.getMessage());
            return (node||frame)&&!homeFrameRecoveryUsed&&original!=null&&original.selected==selected
                    &&original.claimStamped==node&&(node?original.stampedAttempt!=null&&original.claimSha256!=null:
                    original.stampedAttempt==null&&original.claimSha256==null)
                    &&selected.source==source&&selected.choice.kind==Kind.OPEN_SEARCH&&pending==selected
                    &&returned==null&&!dispatchInFlight&&decisions==1&&forwards==2&&verifiedInputs==0
                    &&run.actions==0&&run.modelRounds==1&&run.consumedAttempts.isEmpty()
                    &&original.boundary.unchanged();
        }
        private void retainOriginalHomeStamp(JSONObject record)throws Exception{
            HomeReadAttempt original=originalHomeRead;
            if(original==null||original.selected!=pending)return;
            need(!original.claimStamped&&original.stampedAttempt==null&&original.claimSha256==null
                    &&original.boundary.unchanged()&&dispatchInFlight&&returned==null&&record!=null
                    &&pending.modelRunId.equals(record.optString("model_run_id"))
                    &&pending.receiptSha.equals(record.optString("model_receipt_sha256"))
                    &&Boolean.FALSE.equals(record.opt("dispatch_attempted"))&&record.opt("accepted")==JSONObject.NULL,
                    "HOME_ONE_ORIGINAL_UNCLAIMED_STAMP");
            // This is the original mutable dispatch record. The stamp precedes
            // finalInputRead and is not a DispatchGate claim or input receipt.
            original.claimStamped=true;original.stampedAttempt=record;original.claimSha256=hash(record.toString());
        }
        private long homeNodeReadDeadline(GeneralAppObservation source,Selected selected,
                JSONObject failedRead)throws Exception{
            HomeReadAttempt original=originalHomeRead;
            need(original!=null&&original.selected==selected&&original.claimStamped
                    &&original.stampedAttempt!=null&&original.claimSha256!=null
                    &&original.boundary.unchanged(),"HOME_ORIGINAL_NODE_RECORD_CUSTODY");
            JSONObject record=original.stampedAttempt,read=record.getJSONObject("final_input_read");
            need("hepta.general-app-action-attempt.v1".equals(record.optString("schema"))
                    &&"hepta.general-app-final-input-read.v1".equals(read.optString("schema"))
                    &&Boolean.FALSE.equals(record.opt("dispatch_attempted"))&&record.opt("accepted")==JSONObject.NULL
                    &&Boolean.FALSE.equals(record.opt("physical_input"))&&Boolean.FALSE.equals(record.opt("replay_allowed"))
                    &&Boolean.FALSE.equals(record.opt("requires_human_confirmation"))
                    &&"GENERAL_APP_NODE_REFRESH_STALE".equals(record.optString("error"))
                    &&Boolean.FALSE.equals(read.opt("complete"))&&read.opt("graph_sha256")==JSONObject.NULL
                    &&read.opt("window_set_sha256")==JSONObject.NULL&&Boolean.FALSE.equals(read.opt("proof_renewed"))
                    &&Boolean.FALSE.equals(read.opt("input_or_model_replayed"))&&read.optInt("graph_reads",-1)==1
                    &&Boolean.FALSE.equals(read.opt("complete_graph_equality_required"))
                    &&"same_live_ax_identity_and_subtree".equals(read.optString("target_continuity"))
                    &&"same_live_ax_identity_and_subtree".equals(record.optString("target_continuity")),
                    "HOME_ORIGINAL_NODE_READ_UNCLAIMED");
            need(run.task.equals(record.getString("task_id"))&&resource.generation.equals(record.getString("generation"))
                    &&owner.ownerSha256.equals(record.getString("owner_sha256"))
                    &&authorizationSha.equals(record.getString("authorization_sha256"))&&targetSha.equals(record.getString("target_sha256"))
                    &&selected.modelRunId.equals(record.getString("model_run_id"))
                    &&selected.receiptSha.equals(record.getString("model_receipt_sha256"))
                    &&source.id.equals(record.getString("observation_id"))
                    &&source.graph.sha256.equals(record.getString("source_graph_sha256"))
                    &&source.graph.window.set.sha256.equals(record.getString("source_window_set_sha256"))
                    &&failedRead.getString("observation_id").equals(record.getString("fresh_observation_id"))
                    &&source.graph.sha256.equals(failedRead.getString("graph_sha256"))
                    &&source.graph.sha256.equals(record.getString("graph_sha256"))
                    &&source.graph.window.set.sha256.equals(failedRead.getString("window_set_sha256"))
                    &&source.graph.window.id==failedRead.getInt("window_id")
                    &&resource.display==record.getInt("display_id")&&source.graph.window.id==record.getInt("window_id")
                    &&source.graph.window.task==record.getInt("task_id_android")
                    &&selected.choice.node.id.equals(record.getString("proposed_node_id"))
                    &&selected.choice.node.id.equals(record.getString("node_id"))
                    &&selected.choice.node.path.equals(record.getString("node_path"))
                    &&"click".equals(record.getString("action"))
                    &&GeneralAppConfirmation.actionHash(selected.action).equals(record.getString("action_sha256")),
                    "HOME_ORIGINAL_NODE_RECORD_JOIN");
            String attempt=record.getString("attempt_id");
            need(UUID.fromString(attempt).toString().equals(attempt),"HOME_ORIGINAL_NODE_ATTEMPT_ID");
            JSONObject owned=record.getJSONObject("window_ownership");
            need(owned.toString().equals(failedRead.getJSONObject("window_after").toString())
                    &&owned.toString().equals(read.getJSONObject("original_window_ownership").toString())
                    &&source.graph.sha256.equals(read.getString("expected_graph_sha256"))
                    &&source.graph.window.set.sha256.equals(read.getString("expected_window_set_sha256"))
                    &&selected.choice.node.id.equals(read.getString("prepared_node_id"))
                    &&read.getLong("original_observation_finished_elapsed_ms")==failedRead.getLong("finished_elapsed_ms"),
                    "HOME_ORIGINAL_NODE_FINAL_READ_JOIN");
            long deadline=Math.min(original.deadline,Math.min(read.getLong("original_preparation_deadline_elapsed_ms"),
                    read.getLong("read_deadline_elapsed_ms")));
            long readStarted=read.getLong("started_elapsed_ms"),readFinished=read.getLong("finished_elapsed_ms");
            long finished=record.getLong("finished_elapsed_ms"),now=SystemClock.elapsedRealtime();
            need(failedRead.getLong("finished_elapsed_ms")<=readStarted&&readStarted<=readFinished
                    &&readFinished<=finished&&finished<=now&&now<deadline
                    &&deadline<=owned.getLong("expires_elapsed_ms")&&deadline<=resource.expires
                    &&deadline<=originalTask.taskDeadlineElapsedMillis,"HOME_ORIGINAL_NODE_READ_CLOCK");
            return deadline;
        }
        private GeneralAppObservation recoverHomeBeforeClaim(GeneralAppObservation source,
                Selected selected,Exception failure)throws Exception{
            if(!homeRecoveryEligible(source,selected,failure))return null;
            HomeReadAttempt original=originalHomeRead;
            boolean nodeFailure="GENERAL_APP_NODE_REFRESH_STALE".equals(failure.getMessage());
            requireScope();
            GeneralAppSession.LastObservation.Snapshot failed=run.lastObservation.snapshot();
            need(failed!=null&&!failed.id.equals(source.id)&&failed.finished>=original.started,
                    "HOME_FAILED_COMPLETE_RECHECK_REQUIRED");
            JSONObject failedRead=failed.copy();sameHomeTask(source,failedRead);
            need(failedRead.getLong("started_elapsed_ms")>=original.started
                    &&failed.finished<original.deadline,"HOME_ORIGINAL_COMPLETE_RECHECK_CLOCK");
            long recoveryDeadline=original.deadline;
            if(nodeFailure)recoveryDeadline=homeNodeReadDeadline(source,selected,failedRead);
            else need(!source.graph.sha256.equals(failedRead.getString("graph_sha256"))
                    ||source.graph.window.id!=failedRead.getInt("window_id"),"HOME_RECHECK_DID_NOT_CHANGE");
            need(SystemClock.elapsedRealtime()<recoveryDeadline,"HOME_ORIGINAL_READ_DEADLINE");
            homeFrameRecoveryUsed=true;need(original.boundary.consume(),"HOME_ORIGINAL_GATE_CHANGED");
            JSONObject discard=new JSONObject().put("kind",nodeFailure?
                    "unclaimed_home_node_rejection_discarded":"unclaimed_home_frame_rejection_discarded")
                    .put("model_run_id",selected.modelRunId).put("numeric_proposal_sha256",selected.receiptSha)
                    .put("observation_id",source.id).put("graph_sha256",source.graph.sha256)
                    .put("failed_observation_id",failed.id).put("failed_observation_sha256",failed.sha256)
                    .put("first_dispatch_started_elapsed_ms",original.started)
                    .put("original_read_deadline_elapsed_ms",recoveryDeadline)
                    .put("typed_failure",failure.getMessage())
                    .put("maximum_recoveries",1).put("claim_stamp_seen",original.claimStamped)
                    .put("live_gate_unchanged",true).put("action_attempts",0).put("consumed_attempts",0)
                    .put("numeric_state_sha256",HcsnModel.floatHash(state))
                    .put("numeric_state_committed",false).put("input_replayed",false)
                    .put("serialized_evidence_grants_authority",false);
            if(nodeFailure){
                JSONObject record=original.stampedAttempt,read=record.getJSONObject("final_input_read");
                discard.put("attempt_id",record.getString("attempt_id")).put("claim_sha256",original.claimSha256)
                        .put("result_sha256",hash(record.toString())).put("dispatch_gate_unclaimed",true)
                        .put("original_preparation_deadline_elapsed_ms",read.getLong("original_preparation_deadline_elapsed_ms"))
                        .put("original_final_read_deadline_elapsed_ms",read.getLong("read_deadline_elapsed_ms"));
            }
            events.put(discard);
            // The discarded proposal remains in the original files and counters.
            // Only a new complete read may supply a new model proposal.
            pending=null;
            try(GeneralAppSession.Run.HcsnReadLimit limit=run.boundHcsnRead(this,recoveryDeadline,original.boundary)){
                for(int sample=1;sample<=8&&SystemClock.elapsedRealtime()<recoveryDeadline;sample++){
                    requireScope();need(original.boundary.unchanged()&&original.claimStamped==nodeFailure
                            &&run.actions==0&&run.consumedAttempts.isEmpty(),"HOME_REOBSERVATION_GATE_CHANGED");
                    GeneralAppObservation fresh=GeneralAppObservation.capture(run);boolean keep=false;
                    try{
                        requireObservation(fresh);sameHomeTask(source,fresh.evidence);
                        need(fresh.started>=failed.finished&&!fresh.id.equals(source.id)&&!fresh.id.equals(failed.id)
                                &&SystemClock.elapsedRealtime()<recoveryDeadline,"HOME_NEW_FULL_READ_REQUIRED");
                        boolean ready=fresh.jdHomeProjection!=null&&fresh.jdHomeProjection.search!=null
                                &&!fresh.jdHomeProjection.diagnostic
                                &&fresh.jdHomeProjection.search.contractSha256.equals(owner.contractSha256)
                                &&queries(fresh).isEmpty();
                        boolean loading=!ready&&homeLoadingOnly(fresh);
                        events.put(new JSONObject().put("kind","fresh_home_frame_read")
                                .put("observation_id",fresh.id).put("graph_sha256",fresh.graph.sha256)
                                .put("sample",sample).put("home_ready",ready).put("loading_only",loading)
                                .put("original_read_deadline_elapsed_ms",recoveryDeadline)
                                .put("numeric_state_committed",false).put("input_replayed",false));
                        need(ready||loading,"HOME_REOBSERVATION_UNEXPECTED_SURFACE");
                        if(ready){
                            need(source.graph.window.same(fresh.graph.window)
                                    &&source.graph.window.set.sha256.equals(fresh.graph.window.set.sha256)
                                    &&original.boundary.unchanged()&&original.claimStamped==nodeFailure
                                    &&run.actions==0&&run.consumedAttempts.isEmpty()
                                    &&run.modelRounds<run.intent.budget.maxRounds,"HOME_ORIGINAL_WINDOW_AND_GATE");
                            List<Choice> choices=new ArrayList<>();
                            choices.add(choice(fresh,Kind.OPEN_SEARCH,fresh.jdHomeProjection.textId));
                            if(nodeFailure){
                                String current=GeneralAppAxTargetContinuity.currentTarget(source.graph.continuityEntries(),
                                        fresh.graph.continuityEntries(),selected.choice.node.id);
                                need(fresh.jdHomeProjection.textId.equals(current),"HOME_NODE_TARGET_CONTINUITY_CHANGED");
                            }
                            homeRecoveryDecisionDeadline=recoveryDeadline;
                            try{dispatch(choose(fresh,Kind.OPEN_SEARCH,choices));}
                            finally{homeRecoveryDecisionDeadline=0;}
                            keep=true;return fresh;
                        }
                    }finally{if(!keep)fresh.close();}
                    long remaining=recoveryDeadline-SystemClock.elapsedRealtime();
                    if(remaining>0)Thread.sleep(Math.min(125,remaining));
                }
            }
            throw new IllegalStateException("HCSN_JD_HOME_ORIGINAL_READ_DID_NOT_SETTLE");
        }
        private void sameHomeTask(GeneralAppObservation source,JSONObject now)throws Exception{
            need(Boolean.TRUE.equals(now.opt("complete"))&&run.task.equals(now.optString("task_id"))
                    &&owner.ownerSha256.equals(now.optString("owner_sha256"))
                    &&authorizationSha.equals(now.optString("authorization_sha256"))
                    &&targetSha.equals(now.optString("target_sha256"))&&resource.generation.equals(now.optString("generation"))
                    &&PACKAGE.equals(now.optString("package"))&&now.optInt("display_id",-1)==resource.display
                    &&now.optInt("task_id_android",-1)==source.graph.window.task
                    &&now.optInt("physical_input_count",-1)==0,"HOME_SAME_ORIGINAL_TASK");
            JSONObject auth=now.getJSONObject("ordinary_authentication_surface_restriction");
            JSONObject readAuth=now.getJSONObject("read_only_authentication_restriction");
            need(Boolean.FALSE.equals(auth.opt("authentication_page"))
                    &&Boolean.FALSE.equals(readAuth.opt("authentication_page")),"HOME_AUTHENTICATION_SURFACE");
            JSONObject prior=source.evidence.getJSONObject("window_after");
            for(String side:new String[]{"window_before","window_after"}){
                JSONObject current=now.getJSONObject(side);
                for(String key:new String[]{"display_id","task_id","parent_task_id","user_id","user_serial","full_uid"})
                    need(prior.getInt(key)==current.getInt(key),"HOME_OWNER_CHANGED_"+key);
                need(prior.getString("task_token_id").equals(current.getString("task_token_id"))
                        &&resource.generation.equals(current.getString("generation"))
                        &&targetSha.equals(current.getString("target_identity_sha256"))
                        &&now.getInt("window_id")==current.getInt("window_id")
                        &&now.getLong("finished_elapsed_ms")<current.getLong("expires_elapsed_ms"),
                        "HOME_ORIGINAL_TASK_TOKEN_AND_CURRENT_WINDOW");
            }
        }
        private boolean homeLoadingOnly(GeneralAppObservation view)throws Exception{
            if(view.jdHomeProjection!=null||!view.clicks.isEmpty()||!view.edits.isEmpty())return false;
            boolean progress=false;
            for(GeneralAppObservation.Node n:view.graph.nodes.values()){
                if(!n.visible)continue;
                if(n.password||n.editable||!n.text.isEmpty()||!n.description.isEmpty())return false;
                if("android.widget.ProgressBar".equals(n.clazz)&&n.enabled)progress=true;
            }
            return progress;
        }

        private GeneralAppObservation admitInitialRead(GeneralAppObservation initial)throws Exception{
            GeneralAppSession.DispatchGate.UnclaimedBoundary boundary=run.dispatchGate.unclaimedBoundary();
            try{requireInitialObservation(initial);return initial;}
            catch(Exception stale){
                if(!GeneralAppObservation.initialRootRefreshStale(stale)||initialReadRecoveryUsed||gpuReady
                        ||forwards!=0||decisions!=0||verifiedInputs!=0||pending!=null||returned!=null||dispatchInFlight
                        ||run.actions!=0||run.modelRounds!=0||!run.consumedAttempts.isEmpty()
                        ||!boundary.unchanged())throw stale;
                requireScope();
                need(initial!=null&&initial.run==run&&initial.started>=0&&initial.started<=Long.MAX_VALUE-16000,
                        "ORIGINAL_INITIAL_CAPTURE_CLOCK");
                long deadline=Math.min(originalTask.taskDeadlineElapsedMillis,initial.started+16000);
                need(SystemClock.elapsedRealtime()<deadline,"ORIGINAL_INITIAL_CAPTURE_EXPIRED");
                initialReadRecoveryUsed=true;need(boundary.consume(),"INITIAL_READ_GATE_CHANGED");
                JSONObject prior=initial.evidence.getJSONObject("window_after");
                initialReadRecovery=new JSONObject().put("schema","hepta.hcsn-jd-initial-read-recovery.v1")
                        .put("task_id",run.task).put("owner_sha256",owner.ownerSha256).put("generation",resource.generation)
                        .put("target_sha256",targetSha).put("display_id",resource.display)
                        .put("typed_failure","GENERAL_APP_ROOT_REFRESH_STALE")
                        .put("original_observation_id",initial.id).put("original_graph_sha256",initial.graph.sha256)
                        .put("original_window_set_sha256",initial.graph.window.set.sha256)
                        .put("original_window_ownership",new JSONObject(prior.toString()))
                        .put("original_capture_deadline_elapsed_ms",deadline).put("maximum_recoveries",1)
                        .put("started_elapsed_ms",SystemClock.elapsedRealtime()).put("complete",false)
                        .put("fresh_observation_id",JSONObject.NULL).put("fresh_graph_sha256",JSONObject.NULL)
                        .put("live_gate_unchanged",true).put("gpu_open_before_recovery",false)
                        .put("actual_gpu_forward_calls_before_recovery",0).put("numeric_decisions_before_recovery",0)
                        .put("numeric_state_committed",false).put("input_replayed",false)
                        .put("serialized_evidence_grants_authority",false);
                initial.close();GeneralAppObservation fresh=null;boolean keep=false;
                try(GeneralAppSession.Run.HcsnReadLimit limit=run.boundHcsnRead(this,deadline,boundary)){
                    fresh=GeneralAppObservation.capture(run);requireInitialObservation(fresh);
                    JSONObject now=fresh.evidence.getJSONObject("window_after");
                    for(String key:new String[]{"display_id","window_id","task_id","parent_task_id","user_id","user_serial","full_uid"})
                        need(prior.getInt(key)==now.getInt(key),"INITIAL_READ_OWNERSHIP_CHANGED");
                    need(prior.getString("task_token_id").equals(now.getString("task_token_id"))
                            &&initial.graph.window.same(fresh.graph.window)
                            &&initial.graph.window.set.sha256.equals(fresh.graph.window.set.sha256)
                            &&fresh.started>=initialReadRecovery.getLong("started_elapsed_ms")&&!fresh.id.equals(initial.id)
                            &&boundary.unchanged()&&!gpuReady&&forwards==0&&decisions==0&&pending==null&&returned==null
                            &&run.actions==0&&run.modelRounds==0&&run.consumedAttempts.isEmpty(),"INITIAL_READ_SCOPE_OR_GATE_CHANGED");
                    initialReadRecovery.put("fresh_observation_id",fresh.id).put("fresh_graph_sha256",fresh.graph.sha256)
                            .put("finished_elapsed_ms",SystemClock.elapsedRealtime()).put("complete",true);
                    keep=true;return fresh;
                }finally{if(!keep&&fresh!=null)fresh.close();}
            }
        }

        private GeneralAppObservation awaitEffect(GeneralAppObservation initial,GeneralAppObservation old,Kind effect)throws Exception{
            need(pending!=null&&returned!=null,"ACCEPTED_INPUT_REQUIRED");
            long limit=Math.min(originalTask.taskDeadlineElapsedMillis,SystemClock.elapsedRealtime()+8000);
            for(int i=0;i<8&&SystemClock.elapsedRealtime()<limit;i++){
                requireScope();GeneralAppObservation next=GeneralAppObservation.capture(run);boolean keep=false;
                try{
                    requireObservation(next);need(next.started>=returnedAt&&!next.id.equals(pending.source.id),"FRESH_EFFECT_OBSERVATION");
                    JSONObject progress=next.readResult.optJSONObject("jd_query_progress");boolean verified;
                    if(effect==Kind.DISMISS_AUTHENTICATION)verified=!next.readOnlyLogin.active&&!next.authenticationSurface.active;
                    else if(effect==Kind.OPEN_SEARCH)verified=!queries(next).isEmpty()&&next.jdHomeProjection==null;
                    else if(effect==Kind.TYPE_QUERY)verified=progress!=null
                            &&Boolean.TRUE.equals(progress.opt("literal_query_edit_accepted"))
                            &&Boolean.TRUE.equals(progress.opt("literal_query_readback_verified"))
                            &&Boolean.TRUE.equals(progress.opt("query_chain_current"))
                            &&returned.getString("attempt_id").equals(progress.optString("query_attempt_id"));
                    else verified=progress!=null&&Boolean.TRUE.equals(progress.opt("submit_accepted_and_bound"))
                            &&Boolean.TRUE.equals(progress.opt("fresh_current_read_after_submit"));
                    events.put(new JSONObject().put("kind","fresh_effect_read").put("observation_id",next.id)
                            .put("graph_sha256",next.graph.sha256).put("expected_effect",effect.name())
                            .put("effect_readback_condition",verified).put("business_result_verified",false)
                            .put("numeric_state_committed",false));
                    if(verified){keep=true;if(old!=initial)old.close();return next;}
                }finally{if(!keep)next.close();}
                requireScope();long remaining=limit-SystemClock.elapsedRealtime();if(remaining>0)Thread.sleep(Math.min(200,remaining));
            }
            throw new IllegalStateException("HCSN_JD_FRESH_EFFECT_NOT_VERIFIED_NO_REPLAY");
        }
        private void commit(GeneralAppObservation view)throws Exception{
            requireObservation(view);need(pending!=null&&returned!=null&&view.started>=returnedAt
                    &&pending.choice.kind!=Kind.SEARCH,"REAL_FIELD_EFFECT_BEFORE_COMMIT");
            String verifiedAttempt=returned.getString("attempt_id");
            state=pending.next.clone();verifiedInputs++;
            lastVerifiedEffectKind=pending.choice.kind;lastVerifiedEffectObservation=view;
            lastVerifiedEffectAttemptId=verifiedAttempt;lastVerifiedEffectStateSha=HcsnModel.floatHash(state);
            events.put(new JSONObject().put("kind","verified_effect_numeric_commit").put("observation_id",view.id)
                    .put("accepted_receipt_sha256",hash(returned.toString())).put("role",pending.choice.kind.name())
                    .put("verified_effect_attempt_id",verifiedAttempt)
                    .put("model_run_id",pending.modelRunId).put("state_sha256",HcsnModel.floatHash(state))
                    .put("numeric_state_committed",true));pending=null;returned=null;
        }
        private Selected choose(GeneralAppObservation view,Kind role,List<Choice> actual)throws Exception{
            requireDecisionObservation(view,role);need(pending==null&&returned==null&&actual!=null&&!actual.isEmpty()
                    &&actual.size()<=16&&run.modelRounds<run.intent.budget.maxRounds,"BOUNDED_NEW_DECISION");
            long now=SystemClock.elapsedRealtime(),deadline=Math.min(originalTask.taskDeadlineElapsedMillis,view.completed+AGE_MS);
            if(homeRecoveryDecisionDeadline>0)deadline=Math.min(deadline,homeRecoveryDecisionDeadline);
            if(preparedHome!=null){need(role==Kind.OPEN_SEARCH&&view==preparedHome.source,
                    "PREPARED_HOME_MODEL_SOURCE_REQUIRED");deadline=Math.min(deadline,preparedHome.lease.inputDeadline);}
            need(now>=view.completed&&now<deadline,"OBSERVATION_EXPIRED");
            String modelRun=UUID.randomUUID().toString().replace("-","");
            float[] parent=state.clone();List<Choice> options=new ArrayList<>(actual);options.add(new Choice(Kind.OBSERVE,null));
            float best=-Float.MAX_VALUE,second=-Float.MAX_VALUE;Choice winner=null;HcsnStep next=null;
            JSONObject winnerEvent=null;JSONArray candidates=new JSONArray();
            for(Choice c:options){
                requireDecisionObservation(view,role);need(c.kind==role||c.kind==Kind.OBSERVE,"ONE_CURRENT_TYPED_ROLE");
                need(SystemClock.elapsedRealtime()<deadline,"LATE_CANDIDATE");float[] x=features(view,c,role,actual.size(),now);
                HcsnStep value=run.hcsnForward(originalTask,x.clone(),parent.clone(),deadline);forwards++;
                HcsnModel.validateState(value.state);need(value.heads!=null&&value.heads.length==28,"HEAD_SHAPE");
                for(float f:value.heads)need(HcsnModel.finite(f),"NONFINITE_HEAD");
                requireDecisionObservation(view,role);need(SystemClock.elapsedRealtime()<deadline&&CHECKPOINT.equals(adapter.modelSha256())
                        &&adapter.editEpoch()==1,"LATE_OR_REPLACED_CHECKPOINT");
                float score=value.heads[c.kind.head]-value.heads[27];need(HcsnModel.finite(score),"NONFINITE_SCORE");
                JSONObject event=new JSONObject().put("kind","actual_hcsn_numeric_candidate").put("model_run_id",modelRun)
                        .put("task_id",run.task).put("observation_id",view.id).put("graph_sha256",view.graph.sha256)
                        .put("role",c.kind.name()).put("node_id",c.node==null?JSONObject.NULL:c.node.id)
                        .put("checkpoint_sha256",CHECKPOINT).put("edit_epoch",1).put("features",array(x))
                        .put("parent_state",array(parent)).put("next_state",array(value.state)).put("heads",array(value.heads))
                        .put("selected_head_index",c.kind.head).put("abstain_head_index",27).put("score",(double)score)
                        .put("elapsed_nanos",value.elapsedNanos).put("original_deadline_elapsed_ms",deadline)
                        .put("same_parent_state_for_all_candidates",true).put("grants_input_authority",false);
                candidates.put(event);events.put(event);
                if(score>best){second=best;best=score;winner=c;next=value;winnerEvent=event;}
                else if(score>second)second=score;
            }
            need(winner!=null&&best>=SCORE&&best-second>=MARGIN,"ABSTAIN_LOW_SCORE_OR_ROLE_AMBIGUITY");
            need(winner.kind==role,"MODEL_SELECTED_OBSERVE_NO_INPUT");
            winnerEvent.put("selected",true).put("margin",(double)(best-second)).put("minimum_score",(double)SCORE).put("minimum_margin",(double)MARGIN);
            JSONObject typed=new JSONObject().put("action",role==Kind.TYPE_QUERY?"type":"click")
                    .put("observation_id",view.id).put("package",PACKAGE).put("node_id",winner.node.id)
                    .put("node_label",view.labels.labels.get(winner.node.id));
            if(role==Kind.TYPE_QUERY)typed.put("text",owner.query);
            ActionDecision action=ActionDecision.parse(typed.toString(),view.grammar().schema);
            need(action.toolChildOrigin==null&&!action.visualPoint()&&action.nodeId.equals(winner.node.id),"TYPED_AX_ONLY");
            JSONObject record=new JSONObject().put("schema","hepta.hcsn-jd-typed-proposal.v1")
                    .put("task_id",run.task).put("owner_sha256",run.intent.ownerSha256).put("model_run_id",modelRun)
                    .put("runtime_generation",runtime.id).put("checkpoint_sha256",CHECKPOINT).put("edit_epoch",1)
                    .put("display_id",resource.display).put("generation",resource.generation).put("target_sha256",targetSha)
                    .put("observation_id",view.id).put("graph_sha256",view.graph.sha256).put("typed_proposal",typed)
                    .put("numeric_candidates",candidates).put("selected_numeric_candidate",winnerEvent)
                    .put("owner_literal_preserved",true).put("language_model_generated_text",false)
                    .put("numeric_model_issued_selection",true).put("grants_input_authority",false)
                    .put("external_model_used",false).put("old_llm_used",false);
            String wire=record.toString(),sha=hash(wire);
            MobiMindPrivateFiles.writeNew(new File(resource.directory,"hcsn-jd-proposal-"+modelRun+".json"),wire.getBytes(StandardCharsets.UTF_8));
            pending=new Selected(winner,view,next,modelRun,sha,record,action,deadline);decisions++;run.modelRounds++;
            return pending;
        }
        private float[] features(GeneralAppObservation view,Choice c,Kind role,int count,long now)throws Exception{
            float[] x=new float[32];x[0]=1;x[3]=1;x[role==Kind.OPEN_SEARCH||role==Kind.DISMISS_AUTHENTICATION?4:5]=1;
            if(c.node!=null){x[8]=c.node.visible?1:0;x[9]=c.node.enabled?1:0;x[10]=c.node.editable?1:0;
                x[11]=c.node.clickable?1:0;x[12]=c.node.scrollable?1:0;}
            x[13]=view.grammar().actions.contains("back")?1:0;x[14]=x[15]=x[16]=1;
            x[17]=c.kind==Kind.TYPE_QUERY?1:0;x[18]=0;x[19]=verifiedInputs>0?1:0;x[c.kind.head]=1;
            x[24]=count>1?.5f:0;int budget=run.intent.budget.maxRounds;
            need(budget>0&&run.actions>=0&&run.actions<budget,"ORIGINAL_ACTION_BUDGET");
            x[25]=(float)(budget-run.actions)/budget;
            x[26]=(float)((double)(originalTask.taskDeadlineElapsedMillis-now)/(originalTask.taskDeadlineElapsedMillis-began));
            x[27]=c.kind==Kind.OBSERVE?0:1f/budget;x[28]=0;x[29]=1;x[30]=0;x[31]=1;
            HcsnModel.validateInput(x);return x;
        }
        private void admitDispatch(Selected selected,long now){
            need(Thread.currentThread()==thread&&selected!=null&&selected.source!=null
                    &&pending==selected&&returned==null&&!dispatchInFlight
                    &&dispatchPreparationStarted==0&&dispatchPreparationDeadline==0
                    &&now>=selected.source.completed&&now<selected.deadline,"ONE_CURRENT_TYPED_DISPATCH");
            // The 1500 ms window admits this exact model selection once. The
            // original dispatcher then performs a new complete frame and final
            // target read under its existing preparation/freshness deadlines.
            long deadline=GeneralAppObservation.actionPreparationDeadline(now,selected.source.started,
                    originalTask.taskDeadlineElapsedMillis,resource.expires);
            HomeReadAttempt home=originalHomeRead;
            if(home!=null&&home.selected==selected)deadline=Math.min(deadline,home.deadline);
            if(homeRecoveryDecisionDeadline>0)deadline=Math.min(deadline,homeRecoveryDecisionDeadline);
            if(preparedHome!=null){need(preparedHomeProgressCurrent(selected),"PREPARED_HOME_ADMISSION_SOURCE");
                deadline=Math.min(deadline,preparedHome.lease.inputDeadline);}
            need(now<deadline,"DISPATCH_PREPARATION_EXPIRED");
            dispatchPreparationStarted=now;dispatchPreparationDeadline=deadline;dispatchInFlight=true;
        }
        private void retireDispatch(){
            dispatchInFlight=false;dispatchPreparationStarted=0;dispatchPreparationDeadline=0;
        }
        private void dispatch(Selected selected)throws Exception{
            requireScope();admitDispatch(selected,SystemClock.elapsedRealtime());JSONObject receipt;
            try{recordPreparedHomeAdmission(selected);recordNewHomeAdmission(selected);receipt=selected.source.dispatch(selected.action,selected.modelRunId);}
            finally{retireDispatch();}
            requireScope();requireReturned(selected,receipt);
            returned=new JSONObject(receipt.toString());returnedAt=receipt.getLong("finished_elapsed_ms");
            run.actionHistory.record(decisions,selected.source.evidence,selected.action,selected.modelRunId,receipt);
            run.readTask.accepted(selected.source.evidence,receipt,selected.action.text);
            events.put(new JSONObject().put("kind","original_dispatch_returned")
                    .put("model_run_id",selected.modelRunId).put("proposal_sha256",selected.receiptSha)
                    .put("attempt_id",receipt.getString("attempt_id")).put("receipt_sha256",hash(receipt.toString()))
                    .put("receipt",new JSONObject(receipt.toString())).put("numeric_state_committed",false));
        }
        private void requireReturned(Selected s,JSONObject receipt)throws Exception{
            need(receipt!=null&&"hepta.general-app-action-attempt.v1".equals(receipt.optString("schema"))
                    &&run.task.equals(receipt.optString("task_id"))&&owner.ownerSha256.equals(receipt.optString("owner_sha256"))
                    &&authorizationSha.equals(receipt.optString("authorization_sha256"))&&targetSha.equals(receipt.optString("target_sha256"))
                    &&resource.generation.equals(receipt.optString("generation"))&&resource.display==receipt.optInt("display_id",-1)
                    &&s.modelRunId.equals(receipt.optString("model_run_id"))&&s.receiptSha.equals(receipt.optString("model_receipt_sha256"))
                    &&s.source.id.equals(receipt.optString("observation_id"))
                    &&s.source.graph.sha256.equals(receipt.optString("source_graph_sha256"))
                    &&s.choice.node.id.equals(receipt.optString("proposed_node_id"))
                    &&s.action.action.equals(receipt.optString("action"))
                    &&Boolean.TRUE.equals(receipt.opt("accepted"))&&Boolean.TRUE.equals(receipt.opt("dispatch_attempted"))
                    &&Boolean.FALSE.equals(receipt.opt("physical_input"))&&!receipt.has("error")
                    &&"hcsn_numeric_typed_proposal".equals(receipt.optString("actor_kind"))
                    &&Boolean.TRUE.equals(receipt.opt("model_issued"))
                    &&Boolean.FALSE.equals(receipt.opt("requires_human_confirmation")),"ORIGINAL_ACCEPTED_DISPATCH_JOIN");
            need(receipt.getLong("finished_elapsed_ms")<=SystemClock.elapsedRealtime(),"RETURN_TIME");
        }
        private void requireOriginState(GeneralAppObservation source,ActionDecision action,String modelRun,boolean starting){
            need(Thread.currentThread()==thread&&dispatchInFlight&&pending!=null&&returned==null
                    &&pending.source==source&&pending.action==action&&pending.modelRunId.equals(modelRun)
                    &&source.run==run&&action.toolChildOrigin==null&&!action.visualPoint()
                    &&dispatchPreparationStarted>0&&dispatchPreparationDeadline>dispatchPreparationStarted,
                    "LIVE_TYPED_PROPOSAL_ORIGIN");
            long now=SystemClock.elapsedRealtime();
            need(now>=dispatchPreparationStarted&&(!starting||now<dispatchPreparationDeadline),
                    "DISPATCH_PREPARATION_EXPIRED");
        }
        private void requireOrigin(GeneralAppObservation source,ActionDecision action,String modelRun,boolean starting)throws Exception{
            requireScope();requireOriginState(source,action,modelRun,starting);
        }
        private void requireObservation(GeneralAppObservation view)throws Exception{
            requireObservation(view,false);
        }
        private void requireObservation(GeneralAppObservation view,boolean dismissOnly)throws Exception{
            requireScope();need(view!=null&&view.run==run&&view.graph.run==run&&!view.graph.closed
                    &&view.graph.window.display==resource.display&&Boolean.TRUE.equals(view.evidence.opt("complete"))
                    &&run.task.equals(view.evidence.optString("task_id"))&&owner.ownerSha256.equals(view.evidence.optString("owner_sha256"))
                    &&resource.generation.equals(view.evidence.optString("generation"))&&targetSha.equals(view.evidence.optString("target_sha256"))
                    &&authorizationSha.equals(view.evidence.optString("authorization_sha256"))&&PACKAGE.equals(view.evidence.optString("package"))
                    &&view.evidence.optInt("physical_input_count",-1)==0
                    &&(!view.readOnlyLogin.active||dismissOnly&&view.readOnlyLogin.readOnly&&view.authenticationSurface.active),
                    "REAL_OWNED_AX_OBSERVATION");
            GeneralAppSession.LastObservation.Snapshot latest=run.lastObservation.snapshot();
            need(latest!=null&&latest.id.equals(view.id),"NEWER_OBSERVATION_REPLACED_FRAME");view.graph.requireWindowCurrent();
        }
        private void requireInitialObservation(GeneralAppObservation view)throws Exception{
            if(view!=null&&view.readOnlyLogin!=null&&view.readOnlyLogin.active){
                need(authenticationDismisses(view).size()==1,"CURRENT_EXPLICIT_LOGIN_CLOSE_UNAVAILABLE");
            }else requireObservation(view);
        }
        private void requireDecisionObservation(GeneralAppObservation view,Kind role)throws Exception{
            boolean dismiss=role==Kind.DISMISS_AUTHENTICATION;
            requireObservation(view,dismiss);
            if(dismiss)need(view.readOnlyLogin.readOnly&&view.readOnlyLogin.active&&view.authenticationSurface.active,
                    "CURRENT_AUTHENTICATION_DISMISS_SURFACE_REQUIRED");
        }
        private List<Choice> authenticationDismisses(GeneralAppObservation view)throws Exception{
            requireDecisionObservation(view,Kind.DISMISS_AUTHENTICATION);
            List<Choice> out=new ArrayList<>();
            for(GeneralAppObservation.Node n:view.clicks.values())
                if(authenticationDismissNode(view,n))out.add(choice(view,Kind.DISMISS_AUTHENTICATION,n.id));
            return out;
        }
        private boolean authenticationDismissNode(GeneralAppObservation view,GeneralAppObservation.Node n)throws Exception{
            if(view==null||n==null||view.graph==null||view.graph.closed
                    ||view.readOnlyLogin==null||view.authenticationSurface==null
                    ||!view.readOnlyLogin.readOnly||!view.readOnlyLogin.active||!view.authenticationSurface.active
                    ||n!=view.graph.nodes.get(n.id)||n!=view.clicks.get(n.id)
                    ||n.window!=view.graph.window.id||!n.visible||!n.enabled||!n.clickable
                    ||n.editable||n.password||n.checkable||!n.actions.contains(16)||n.actions.contains(2097152)
                    ||!"android.widget.Button".equals(n.clazz)||!"关闭".equals(n.description)
                    ||!n.text.isEmpty()||!n.hint.isEmpty()
                    ||!"com.jd.lib.login.feature:id/fu".equals(n.resource)
                    ||!"ordinary_local_navigation".equals(view.risks.get(n.id)))return false;
            // These role lists come from the current in-process policy objects,
            // not a retained JSON file. They select a candidate only; dispatch
            // still performs its original complete frame and fresh input proof.
            JSONObject read=view.readOnlyLogin.evidence(),auth=view.authenticationSurface.evidence();
            if(!"hepta.read-only-authentication-restriction.v1".equals(read.optString("schema"))
                    ||!"hepta.ordinary-authentication-surface-restriction.v1".equals(auth.optString("schema"))
                    ||!Boolean.TRUE.equals(read.opt("original_read_only_task_matched"))
                    ||!Boolean.TRUE.equals(read.opt("authentication_page"))
                    ||!Boolean.TRUE.equals(auth.opt("authentication_page"))
                    ||!owner.ownerSha256.equals(read.optString("owner_sha256"))
                    ||!owner.ownerSha256.equals(auth.optString("owner_sha256"))
                    ||!view.graph.sha256.equals(read.optString("graph_sha256"))
                    ||!view.graph.sha256.equals(auth.optString("graph_sha256"))
                    ||!view.graph.window.set.sha256.equals(read.optString("window_set_sha256"))
                    ||!view.graph.window.set.sha256.equals(auth.optString("window_set_sha256"))
                    ||!run.task.equals(auth.optString("task_id"))||!resource.generation.equals(auth.optString("generation"))
                    ||!authorizationSha.equals(auth.optString("authorization_sha256"))
                    ||!targetSha.equals(auth.optString("target_sha256"))||!PACKAGE.equals(auth.optString("package"))
                    ||auth.optInt("display_id",-1)!=resource.display||auth.optInt("window_id",-1)!=view.graph.window.id
                    ||auth.optInt("task_id_android",-1)!=view.graph.window.task
                    ||!onlyDismiss(read,n.id)||!onlyDismiss(auth,n.id))return false;
            JSONArray denied=read.optJSONArray("denied_authentication_nodes");
            if(denied==null)return false;
            for(int i=0;i<denied.length();i++)if(n.id.equals(denied.optString(i)))return false;
            return true;
        }
        private boolean onlyDismiss(JSONObject policy,String node){
            JSONArray ids=policy.optJSONArray("observed_dismiss_nodes");
            return ids!=null&&ids.length()==1&&node.equals(ids.optString(0));
        }
        private Choice choice(GeneralAppObservation view,Kind role,String id)throws Exception{
            requireDecisionObservation(view,role);GeneralAppObservation.Node n=(role==Kind.TYPE_QUERY?view.edits:view.clicks).get(id);
            need(n!=null&&n==view.graph.nodes.get(id)&&n.visible&&n.enabled&&!n.password&&n.window==view.graph.window.id
                    &&view.labels.labels.containsKey(id)&&n.actions.contains(role==Kind.TYPE_QUERY?2097152:16)
                    &&(role==Kind.TYPE_QUERY?n.editable:"ordinary_local_navigation".equals(view.risks.get(id))),"ACTUAL_ALLOWED_NODE");
            if(role==Kind.DISMISS_AUTHENTICATION)need(authenticationDismissNode(view,n),"CURRENT_EXPLICIT_AUTHENTICATION_DISMISS_ONLY");
            return new Choice(role,n);
        }
        private List<Choice> queries(GeneralAppObservation view)throws Exception{
            requireObservation(view);List<Choice> out=new ArrayList<>();
            for(GeneralAppObservation.Node n:view.edits.values())if(queryNode(n))out.add(choice(view,Kind.TYPE_QUERY,n.id));
            return out;
        }
        private List<Choice> searchButtons(GeneralAppObservation view)throws Exception{
            requireObservation(view);List<Choice> fields=queries(view);need(fields.size()==1,"UNIQUE_REAL_QUERY_EDITOR");
            GeneralAppObservation.Node field=fields.get(0).node;
            need(!field.showingHintText&&owner.query.equals(field.text),"EXACT_LITERAL_CURRENT_EDITOR");
            List<Choice> out=new ArrayList<>();
            for(GeneralAppObservation.Node n:view.clicks.values()){
                if(!searchButton(n)||!"ordinary_local_navigation".equals(view.risks.get(n.id)))continue;
                GeneralAppObservation.Node container=commonContainer(view,field,n);if(container==null)continue;
                int buttons=0;boolean onlyQuery=true;
                for(GeneralAppObservation.Node child:view.graph.nodes.values()){
                    if(!child.visible||!child.enabled||child.password||!descendant(view,child,container))continue;
                    if(searchButton(child))buttons++;
                    if((child.editable||child.clickable)&&child!=field&&child!=n
                            &&!descendant(view,child,field)&&!descendant(view,child,n))onlyQuery=false;
                }
                if(buttons==1&&GeneralAppJdSearchForm.controlsAllowed(view.evidence,field.id,n.id,owner.query,onlyQuery))
                    out.add(choice(view,Kind.SEARCH,n.id));
            }
            return out;
        }
        private boolean queryNode(GeneralAppObservation.Node n){
            return n.visible&&n.enabled&&!n.password&&n.editable&&n.actions.contains(2097152)
                    &&(ExplicitReadTaskIntent.searchLabel(n.hint)||ExplicitReadTaskIntent.searchLabel(n.description)
                    ||n.resource.toLowerCase(Locale.ROOT).matches(".*(?:search|query).*"));
        }
        private boolean searchButton(GeneralAppObservation.Node n){
            return n.visible&&n.enabled&&!n.password&&!n.editable&&n.clickable&&n.actions.contains(16)
                    &&(!n.text.isEmpty()||!n.description.isEmpty())
                    &&(n.text.isEmpty()||ExplicitReadTaskIntent.searchLabel(n.text))
                    &&(n.description.isEmpty()||ExplicitReadTaskIntent.searchLabel(n.description));
        }
        private GeneralAppObservation.Node commonContainer(GeneralAppObservation view,GeneralAppObservation.Node field,
                GeneralAppObservation.Node button){
            GeneralAppObservation.Node n=view.graph.nodes.get(field.parent);
            for(int i=0;i<512&&n!=null;i++,n=view.graph.nodes.get(n.parent))
                if(!n.parent.isEmpty()&&n.visible&&n.enabled&&!n.password&&n.window==view.graph.window.id
                        &&descendant(view,button,n))return n;
            return null;
        }
        private boolean descendant(GeneralAppObservation view,GeneralAppObservation.Node node,GeneralAppObservation.Node ancestor){
            for(int i=0;i<512&&node!=null;i++,node=view.graph.nodes.get(node.parent))if(node==ancestor)return true;
            return false;
        }
        JSONObject evidence(String error)throws Exception{
            return new JSONObject().put("schema","hepta.hcsn-jd-query-workflow.v1")
                    .put("task_id",run.task).put("owner_sha256",owner.ownerSha256).put("owner_request",new JSONObject(owner.evidence()))
                    .put("generation",resource.generation).put("display_id",resource.display).put("target_sha256",targetSha)
                    .put("runtime_generation",runtime.id).put("runtime_config_sha256",runtimeSha)
                    .put("checkpoint_sha256",CHECKPOINT).put("edit_epoch",1)
                    .put("checkpoint_provenance","locally-authored-and-weight-edited; no upstream pretrained checkpoint")
                    .put("actual_gpu_forward_calls",forwards).put("typed_numeric_decisions",decisions)
                    .put("authentication_dismiss_attempted",authenticationDismissAttempted).put("authentication_performed",false)
                    .put("verified_input_effects",verifiedInputs).put("state_sha256",HcsnModel.floatHash(state))
                    .put("numeric_branch_pending",pending!=null).put("pending_branch_committed",false)
                    .put("initial_read_recovery",initialReadRecovery==null?JSONObject.NULL:initialReadRecovery)
                    .put("events",events).put("result_candidate",result==null?JSONObject.NULL:result)
                    .put("status",error==null?"partial":"failed").put("goal_verified",false)
                    .put("business_success_claimed",false).put("requires_result_surface_qualification",true)
                    .put("input_permission_from_original_dispatch",true).put("main_display_input",false)
                    .put("language_model_generated_parameters",false).put("general_language_model_claimed",false)
                    .put("external_model_used",false).put("old_llm_used",false)
                    .put("error",error==null?JSONObject.NULL:error)
                    .put("failure_code",error==null?JSONObject.NULL:failureCode(error))
                    .put("user_message",failureMessage(failureCode(error))==null?JSONObject.NULL:failureMessage(failureCode(error)));
        }
        JSONObject writeTerminal(String error)throws Exception{
            need(!terminalWritten,"ONE_TERMINAL_RECORD");JSONObject terminal=evidence(error);
            MobiMindPrivateFiles.writeNew(new File(resource.directory,"hcsn-jd-query.json"),terminal.toString().getBytes(StandardCharsets.UTF_8));
            terminalWritten=true;return terminal;
        }
    }
    static Request create(GeneralAppSession.Run run,GeneralAppObservation view)throws Exception{return new Request(run,view);}
    static void requireDispatch(GeneralAppObservation source,ActionDecision action,String modelRun){
        try{need(source!=null&&source.run.hcsnJdRequest!=null,"REQUEST_MISSING");
            source.run.hcsnJdRequest.requireOrigin(source,action,modelRun,true);}
        catch(RuntimeException e){throw e;}catch(Exception e){throw new IllegalStateException("HCSN_JD_ORIGIN_RETIRED",e);}
    }
    static void stampClaim(JSONObject receipt,GeneralAppObservation source,ActionDecision action,String modelRun)throws Exception{
        need(source!=null&&source.run.hcsnJdRequest!=null,"REQUEST_MISSING");Request r=source.run.hcsnJdRequest;
        r.requireOrigin(source,action,modelRun,false);
        receipt.put("actor_kind","hcsn_numeric_typed_proposal").put("model_issued",true)
                .put("model_receipt_sha256",r.pending.receiptSha).put("hcsn_checkpoint_sha256",CHECKPOINT)
                .put("hcsn_edit_epoch",1).put("typed_literal_parameters",true)
                .put("language_model_generated_text",false).put("hcsn_numeric_proposal_only",true);
        if(r.originalHomeRead!=null&&r.originalHomeRead.selected==r.pending)r.retainOriginalHomeStamp(receipt);
    }
    private static String hash(String value){return MobiMindContract.sha(value.getBytes(StandardCharsets.UTF_8));}
    private static JSONArray array(float[] values)throws Exception{JSONArray out=new JSONArray();for(float v:values)out.put((double)v);return out;}
    static String failureCode(String error){
        if(error==null)return null;int split=error.indexOf('\n');
        return split<0?error:error.substring(0,split);
    }
    static String failureMessage(String code){
        return "HCSN_JD_CURRENT_EXPLICIT_LOGIN_CLOSE_UNAVAILABLE".equals(code)
                ?"京东后台工作配置停在登录页，无法继续访客搜索。":null;
    }
    private static void need(boolean ok,String why){
        if(!ok){String code="HCSN_JD_"+why,message=failureMessage(code);
            throw new IllegalStateException(code+(message==null?"":"\n"+message));}
    }
}
