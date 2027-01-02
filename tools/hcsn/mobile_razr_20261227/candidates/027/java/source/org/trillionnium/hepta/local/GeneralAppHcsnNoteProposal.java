package org.trillionnium.hepta.local;

import android.os.SystemClock;
import java.io.File;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.IdentityHashMap;
import java.util.Arrays;
import java.util.UUID;
import org.json.JSONArray;
import org.json.JSONObject;
import org.trillionnium.hepta.hcsn.HcsnModel;
import org.trillionnium.hepta.hcsn.HcsnStep;
import org.trillionnium.hepta.hcsn.policy.HcsnIntent;

/** Actual HCSN numeric origin bound to the original Run and controlled note tool.
 * A saved record cannot construct a live proposal or grant Android input authority. */
final class GeneralAppHcsnNoteProposal {
    static final String SCHEMA="hepta.hcsn-note-proposal.v1";
    static final String CHECKPOINT="cf801d92029d8d346abf6cd53b22356f80ce48cff913738292f02db0a2a1aced";
    static final long EDIT_EPOCH=1,MAX_OBSERVATION_AGE_MS=1500;
    static final float MINIMUM_SCORE=.5f,MINIMUM_MARGIN=.1f;
    private GeneralAppHcsnNoteProposal(){}
    static boolean configured(LocalRuntimeConfig c){return c!=null&&c.hcsnConfiguration();}
    /** Explicit frozen ABI indices. The tool-internal BACK is not an option here. */
    private enum Kind {OBSERVE(20),CREATE(21),TITLE(22),BODY(22),REOPEN(21),FINISH(23);
        final int head;Kind(int h){head=h;}}
    private static final class Option {
        final Kind kind;final String node;final JSONObject actualNode;
        Option(Kind k,String n,JSONObject a){kind=k;node=n;actualNode=a;}
    }
    private static final class Selection {
        final Kind kind;final String node,observation,graphSha;final float[] next;final JSONObject evidence;
        HcsnNpuBusinessStateLedger.Choice npuChoice;
        GeneralAppLeasedStemState.Candidate leasedCandidate;
        Selection(Option o,GeneralAppObservation v,HcsnStep s,JSONObject e){kind=o.kind;node=o.node;
            observation=v.id;graphSha=v.graph.sha256;next=s.state.clone();evidence=e;}
        Selection(Option o,GeneralAppObservation v,GeneralAppLeasedStemState.Candidate c,JSONObject e){
            kind=o.kind;node=o.node;observation=v.id;graphSha=v.graph.sha256;next=null;evidence=e;leasedCandidate=c;}
    }
    static final class Request {
        final GeneralAppSession.Run run;final GeneralAppResource resource;
        final LocalModelEngine.RuntimeGeneration runtime;final HcsnLocalInferenceAdapter adapter;
        final LocalRuntimeConfig config;final LocalInference.CurrentTask originalTask;
        final String originalInstruction,expectedTitle,expectedContent,modelRunId;
        final long began;final Thread thread=Thread.currentThread();
        private final JSONArray events=new JSONArray();private float[] state;
        private volatile boolean cancelled;private Proposal accepted;
        private volatile GeneralAppLeasedStemState leased;
        private GeneralAppLeasedStemState.Round leasedRound;
        private final IdentityHashMap<Option,double[]> leasedInputs=new IdentityHashMap<>();
        private GeneralAppObservation leasedView,effectView;
        private NotallyWriteWorkflow.Frame effectFrame;
        private Option leasedWinner;
        private Kind leasedExpected;
        private long leasedDeadline;
        private GeneralAppNotallyWriteTool.OwnedDispatch pendingOwned;
        private boolean leasedNeedsFreshObservation;private long leasedCommitReturnedAt;
        private final HcsnNpuBusinessStateLedger npuLedger;
        private NotallyWriteWorkflow.Step pendingStep;private Selection pendingSelection,finalSelection;
        private JSONObject pendingDispatch;private long dispatchedElapsed;
        private int completedInputs,forwardCalls,phaseDecisions;private boolean macroIssued,finalSelected,terminalVerified;
        private Request(GeneralAppSession.Run run,GeneralAppObservation original)throws Exception{
            need(run!=null&&original!=null&&original.run==run&&run.resource!=null
                    &&run.inference instanceof HcsnLocalInferenceAdapter&&configured(run.runtime.configuration())
                    &&run.hcsnNoteRequest==null&&run.originalBoundModelTask==null&&run.notallyWriteGrant==null
                    &&run.actions==0&&run.modelRounds==0&&run.round==null&&run.notes.exactTask()&&!run.notes.writeForbidden,"ORIGINAL_REQUEST_REQUIRED");
            run.requireCurrent();original.requireNotallyWorkflowSource();
            this.run=run;resource=run.resource;runtime=run.runtime;config=runtime.configuration();adapter=(HcsnLocalInferenceAdapter)run.inference;
            state=config.leasedStemPhoneConfiguration()?null:HcsnModel.initialState();
            need(adapter.configuration()==config&&GeneralAppNotallyNotes.supports(resource.target())
                    &&original.notes.progress==run.notes&&original.notes.supported&&original.notes.notally
                    &&resource.owner==run&&resource.selected==run.selected&&resource.display>1,"ORIGINAL_OWNED_NOTALLY");
            originalInstruction=run.intent.owner;expectedTitle=run.notes.title;expectedContent=run.notes.body;
            HcsnIntent intent=HcsnIntent.parse(originalInstruction);
            need(intent.kind==HcsnIntent.Kind.NOTE&&expectedTitle.equals(intent.fields.get("title"))
                    &&expectedContent.equals(intent.fields.get("body")),"COMPLETE_FINITE_OWNER_AND_LITERAL_FIELDS");
            modelRunId=UUID.randomUUID().toString().replace("-","");began=SystemClock.elapsedRealtime();
            originalTask=new LocalInference.CurrentTask(run.task,run.intent.ownerSha256,resource.generation,
                    resource.target().packageName,resource.display,run.workDeadline(),originalInstruction.getBytes(StandardCharsets.UTF_8),this::requireScope);
            npuLedger=config.hcsnNpuBusinessConfiguration()?new HcsnNpuBusinessStateLedger(run.task,modelRunId,this::requireScope,
                    originalTask.taskDeadlineElapsedMillis,SystemClock::elapsedRealtime):null;
        }
        void requireScope()throws Exception{
            need(!cancelled&&Thread.currentThread()==thread&&run.hcsnNoteRequest==this
                    &&run.originalBoundModelTask==originalTask&&run.inference==adapter&&run.runtime==runtime&&run.resource==resource
                    &&adapter.configuration()==config&&configured(config)&&resource.owner==run&&resource.selected==run.selected
                    &&resource.display==originalTask.displayId&&resource.display>1&&resource.generation.equals(originalTask.backgroundGeneration)
                    &&resource.target().packageName.equals(originalTask.packageName)&&GeneralAppNotallyNotes.supports(resource.target())
                    &&run.task.equals(originalTask.taskId)&&run.intent.ownerSha256.equals(originalTask.ownerSha256)
                    &&run.workDeadline()==originalTask.taskDeadlineElapsedMillis&&SystemClock.elapsedRealtime()<run.workDeadline()
                    &&run.intent.owner.equals(originalInstruction)&&run.notes.intent==run.intent&&run.notes.exactTask()
                    &&!run.notes.writeForbidden&&expectedTitle.equals(run.notes.title)&&expectedContent.equals(run.notes.body),"REQUEST_RETIRED_OR_CHANGED");
            run.requireCurrent();run.gate.ready();resource.requireReadActive();
        }
        void cancel(){if(npuLedger!=null)npuLedger.retire();
            GeneralAppLeasedStemState owner=leased;if(owner!=null)owner.requestRetirement();cancelled=true;}
        Proposal propose(GeneralAppObservation original)throws Exception{
            requireScope();need(!macroIssued&&accepted==null,"ONE_MACRO_PROPOSAL");original.requireNotallyWorkflowSource();
            if(npuLedger!=null)adapter.bindNpuNotesRequest(this);
            if(config.leasedStemPhoneConfiguration())adapter.bindLeasedNotesRequest(this);
            run.hcsnOpen(originalTask,Math.min(originalTask.taskDeadlineElapsedMillis,SystemClock.elapsedRealtime()+20000));
            if(config.leasedStemPhoneConfiguration())
                need(leased!=null&&LeasedStemPhoneConfig.STEM_SHA.equals(adapter.modelSha256())
                        &&GeneralAppLeasedStemState.HEAD_SHA.equals(LeasedStemPhoneConfig.HEAD_SHA),"PINNED_LEASED_MODEL");
            else need(CHECKPOINT.equals(adapter.modelSha256())&&adapter.editEpoch()==EDIT_EPOCH,"PINNED_EDITED_GPU_MODEL");
            need(original.notes.home&&!original.notes.editor,"INITIAL_REAL_NOTE_LIST");
            Selection selected;
            if(leased!=null){
                // Initialization precedes this real observation; no stale pre-initialization frame is reused.
                try(GeneralAppObservation actual=GeneralAppObservation.capture(run)){
                    need(actual.notes.home&&!actual.notes.editor,"INITIAL_REAL_NOTE_LIST");
                    selected=choose(actual,Kind.CREATE,false);
                }
            }else selected=choose(original,Kind.CREATE,false);
            need(selected.kind==Kind.CREATE,"MODEL_ABSTAINED_FROM_NOTE_CREATION");
            String raw=new JSONObject().put("tool","write_note").put("title",expectedTitle).put("content",expectedContent).toString();
            NotallyWriteWorkflow.Plan plan=NotallyWriteWorkflow.Plan.parse(raw);plan.requireOwner(originalInstruction);
            JSONObject receipt=new JSONObject().put("schema",npuLedger==null?SCHEMA:"hepta.hcsn-npu-business-note-proposal.v1").put("task_id",run.task).put("owner_sha256",run.intent.ownerSha256)
                    .put("model_run_id",modelRunId).put("checkpoint_sha256",CHECKPOINT).put("edit_epoch",EDIT_EPOCH)
                    .put("backend",npuLedger==null?"hcsn_gles31":HcsnNpuBusinessConfig.BACKEND).put("actual_numeric_selection",selected.evidence)
                    .put("high_level_tool","write_note").put("literal_parameters_from_complete_owner",true)
                    .put("contains_controlled_save_and_leave_substep",true).put("tool_internal_back_is_model_click",false)
                    .put("raw_tool_proposal",raw).put("raw_tool_proposal_sha256",NotallyWriteWorkflow.hash(raw))
                    .put("grants_input_authority",false).put("external_model_used",false).put("old_llm_used",false);
            if(npuLedger!=null)receipt.put("npu_state_ledger",npuLedger.evidence());
            if(leased!=null)receipt.put("schema","hepta.leased-stem-owned-note-proposal.v1")
                    .put("checkpoint_sha256",LeasedStemPhoneConfig.STEM_SHA).put("phone_head_sha256",LeasedStemPhoneConfig.HEAD_SHA)
                    .put("edit_epoch",JSONObject.NULL).put("backend",leased.usesHtpDense()?LeasedStemHtpConfig.BACKEND:LeasedStemPhoneConfig.BACKEND)
                    .put("state_values",316).put("state_scalar","f64").put("legacy_state64_used",false);
            String text=receipt.toString();MobiMindPrivateFiles.writeNew(new File(resource.directory,"hcsn-note-macro-"+modelRunId+".json"),text.getBytes(StandardCharsets.UTF_8));
            // A planning proposal has no verified input effect and does not commit recurrent state.
            accepted=new Proposal(this,raw,NotallyWriteWorkflow.hash(text),receipt);macroIssued=true;
            if(leased!=null)leased.discardUninvoked(selected.leasedCandidate.round,accepted);
            return accepted;
        }
        void beforeStep(NotallyWriteWorkflow.Step step,GeneralAppObservation view,NotallyWriteWorkflow.Frame frame)throws Exception{
            requireScope();need(macroIssued&&accepted!=null&&pendingStep==null&&step.source==frame
                    &&frame.binding.authority==run.notallyWriteGrant&&step.ordinal==completedInputs+1,"ORIGINAL_NEXT_STEP");
            view.requireNotallyWorkflowSource();Kind role;
            switch(step.ordinal){case 1:role=Kind.CREATE;break;case 2:role=Kind.TITLE;break;case 3:role=Kind.BODY;break;
                case 4:
                    need("back".equals(step.action)&&step.node==null&&frame.backOffered&&frame.editor
                            &&expectedTitle.equals(frame.title)&&expectedContent.equals(frame.content)
                            &&frame.titleAccepted&&frame.bodyAccepted&&frame.titleCommitted,"CONTROLLED_SAVE_AND_LEAVE_SCOPE");
                    pendingStep=step;pendingSelection=null;
                    events.put(new JSONObject().put("kind","original_tool_internal_save_and_leave")
                            .put("child_id",step.id).put("observation_id",view.id).put("graph_sha256",view.graph.sha256)
                            .put("hcsn_separate_action_issued",false).put("fake_clickable_node",false)
                            .put("parent_hcsn_tool","write_note").put("original_dispatch_required",true));return;
                case 5:role=Kind.REOPEN;break;default:throw new IllegalStateException("HCSN_NOTE_INPUT_LIMIT");}
            Selection selected=choose(view,role,false);
            need(selected.kind==role&&step.node!=null&&step.node.equals(selected.node)
                    &&view.id.equals(selected.observation)&&view.graph.sha256.equals(selected.graphSha),"MODEL_SELECTION_DIFFERS_FROM_ORIGINAL_TYPED_STEP");
            need((role==Kind.TITLE&&expectedTitle.equals(step.value))||(role==Kind.BODY&&expectedContent.equals(step.value))
                    ||((role==Kind.CREATE||role==Kind.REOPEN)&&step.value==null),"LITERAL_TYPED_STEP_CHANGED");
            pendingStep=step;pendingSelection=selected;
        }
        void afterOwnedDispatch(GeneralAppNotallyWriteTool.OwnedDispatch actual)throws Exception{
            requireScope();need(actual!=null&&pendingOwned==null&&actual.step==pendingStep,"ORIGINAL_TYPED_DISPATCH_REQUIRED");
            actual.requireDispatch(originalTask,actual.source,pendingStep);
            pendingOwned=actual;afterDispatch(actual.step,actual.receipt);
            dispatchedElapsed=actual.returnedAt;
            if(leased!=null&&pendingSelection!=null)
                leased.recordDispatched(pendingSelection.leasedCandidate,actual);
        }
        void afterDispatch(NotallyWriteWorkflow.Step step,JSONObject receipt)throws Exception{
            requireScope();
            if(config.leasedStemPhoneConfiguration())need(pendingOwned!=null&&pendingOwned.step==step
                    &&pendingOwned.receipt==receipt,"JSON_CANNOT_REPLACE_ORIGINAL_DISPATCH");need(step==pendingStep&&pendingDispatch==null&&receipt!=null
                    &&"hepta.general-app-action-attempt.v1".equals(receipt.optString("schema"))
                    &&run.task.equals(receipt.optString("task_id"))&&run.intent.ownerSha256.equals(receipt.optString("owner_sha256"))
                    &&run.authorization.sha256.equals(receipt.optString("authorization_sha256"))
                    &&resource.generation.equals(receipt.optString("generation"))&&resource.target().sha256.equals(receipt.optString("target_sha256"))
                    &&modelRunId.equals(receipt.optString("model_run_id"))&&accepted.modelReceiptSha256.equals(receipt.optString("model_receipt_sha256"))
                    &&step.source.id.equals(receipt.optString("observation_id"))&&step.source.graphSha.equals(receipt.optString("graph_sha256"))
                    &&step.action.equals(receipt.optString("action"))&&receipt.optInt("display_id",-1)==resource.display
                    &&Boolean.TRUE.equals(receipt.opt("accepted"))&&Boolean.TRUE.equals(receipt.opt("dispatch_attempted"))
                    &&Boolean.FALSE.equals(receipt.opt("physical_input"))&&!receipt.has("error")
                    &&"tool_workflow".equals(receipt.optString("actor_kind"))&&Boolean.FALSE.equals(receipt.opt("model_issued")),"ORIGINAL_ACCEPTED_DISPATCH_RECEIPT");
            JSONObject child=receipt.getJSONObject("tool_workflow");
            need(step.id.equals(child.getString("child_id"))&&step.ordinal==child.getInt("child_index")
                    &&step.workflowId().equals(child.getString("workflow_id")),"ORIGINAL_CHILD_RECEIPT");
            if(step.node!=null)need(step.node.equals(receipt.optString("node_id")),"ORIGINAL_CHILD_NODE");
            if(step.value!=null)need(NotallyWriteWorkflow.hash(step.value).equals(receipt.optString("text_sha256")),"ORIGINAL_CHILD_LITERAL");
            pendingDispatch=new JSONObject(receipt.toString());dispatchedElapsed=SystemClock.elapsedRealtime();
        }
        void afterCapture(GeneralAppObservation view,NotallyWriteWorkflow.Frame frame)throws Exception{
            requireScope();view.requireNotallyWorkflowSource();
            if(leased!=null&&leasedNeedsFreshObservation){
                need(pendingStep==null&&view.started>=leasedCommitReturnedAt,"OBSERVATION_AFTER_ATOMIC_LEASED_COMMIT");
                leasedNeedsFreshObservation=false;
            }
            if(pendingStep!=null){
                need(pendingDispatch!=null&&frame.started>=dispatchedElapsed&&!frame.id.equals(pendingStep.source.id),"FRESH_INDEPENDENT_EFFECT_READBACK");
                boolean verified=effectVerified(view,frame);
                need(verified,"EFFECT_READBACK_NOT_VERIFIED_NO_STATE_ADVANCE");
                if(pendingSelection!=null){
                    if(leased!=null){
                        need(pendingOwned!=null,"OWNED_DISPATCH_BEFORE_EFFECT");
                        effectView=view;effectFrame=frame;
                        try{need(run.hcsnLeasedEffect(this,leased,pendingSelection.leasedCandidate.round,frame),"LEASED_EFFECT_COMMIT_REQUIRED");
                            leasedNeedsFreshObservation=true;leasedCommitReturnedAt=SystemClock.elapsedRealtime();}
                        finally{effectView=null;effectFrame=null;}
                    }else if(npuLedger!=null)npuLedger.typedEffect(pendingSelection.npuChoice,state,pendingSelection.next,
                            pendingDispatch,view.id,view.graph.sha256,frame.evidence(),()->state=pendingSelection.next.clone());
                    else state=pendingSelection.next.clone();
                }
                events.put(new JSONObject().put("kind","independent_effect_readback").put("child_id",pendingStep.id).put("child_index",pendingStep.ordinal)
                        .put("accepted_dispatch_sha256",NotallyWriteWorkflow.hash(pendingDispatch.toString()))
                        .put("actual_observation",frame.evidence()).put("verified",true).put("numeric_state_committed",pendingSelection!=null)
                        .put("state_sha256",leased==null?HcsnModel.floatHash(state):leased.stateSha()));
                completedInputs++;pendingStep=null;pendingSelection=null;pendingDispatch=null;pendingOwned=null;
            }
            if(leasedNeedsFreshObservation)return;
            if(completedInputs==5&&!finalSelected){
                need(frame.independentVerified&&view.goalVerified&&view.notes.verified(),"FINAL_ACTUAL_GOAL_READBACK");
                finalSelection=choose(view,Kind.FINISH,true);need(finalSelection.kind==Kind.FINISH,"MODEL_HAS_NOT_SELECTED_FINISH");finalSelected=true;
            }
        }
        void onTerminal(JSONObject terminal)throws Exception{
            if(Boolean.TRUE.equals(terminal.opt("goal_verified"))){
                requireScope();need(finalSelected&&completedInputs==5&&pendingStep==null&&finalSelection!=null,"ORIGINAL_TERMINAL_AFTER_HCSN_FINISH");
                if(leased!=null){
                    // A goal decision is not another Android invocation or independent input receipt.
                    leased.requestRetirement();
                }else if(npuLedger!=null)npuLedger.terminalGoal(finalSelection.npuChoice,state,finalSelection.next,
                        terminal,()->state=finalSelection.next.clone());
                else state=finalSelection.next.clone();
                terminalVerified=true;
            }
            terminal.put("hcsn_policy",evidence());
        }
        JSONObject evidence()throws Exception{
            JSONObject result=new JSONObject().put("schema",npuLedger==null?"hepta.hcsn-note-workflow-policy.v1":"hepta.hcsn-npu-note-workflow-policy.v1").put("checkpoint_sha256",CHECKPOINT)
                    .put("edit_epoch",EDIT_EPOCH).put("model_run_id",modelRunId).put("high_level_hcsn_tool","write_note")
                    .put("phase_decisions",phaseDecisions).put("actual_gpu_forward_calls",npuLedger==null?forwardCalls:0)
                    .put("independently_verified_inputs",completedInputs).put("terminal_goal_verified",terminalVerified)
                    .put("state_sha256",leased==null?HcsnModel.floatHash(state):leased.stateSha()).put("events",new JSONArray(events.toString()))
                    .put("back_is_original_tool_internal_step",true).put("back_encoded_as_clickable_node",false)
                    .put("general_language_model_claimed",false).put("external_model_used",false).put("old_llm_used",false);
            if(npuLedger!=null)result.put("actual_npu_forward_calls",forwardCalls).put("npu_state_ledger",npuLedger.evidence());
            if(leased!=null)result.put("schema",leased.usesHtpDense()?"hepta.leased-stem-htp-owned-notally-policy.v1":"hepta.leased-stem-owned-notally-policy.v1")
                    .put("checkpoint_sha256",LeasedStemPhoneConfig.STEM_SHA).put("phone_head_sha256",LeasedStemPhoneConfig.HEAD_SHA)
                    .put("edit_epoch",JSONObject.NULL).put("state_values",316).put("state_scalar","f64")
                    .put("actual_gpu_forward_calls",leased.usesHtpDense()?0:leased.forwardCount()).put("effect_commits",leased.commitCount())
                    .put("state_revision",leased.revision()).put("state_cursor",leased.cursor())
                    .put("runtime_profile",leased.runtimeProfile()).put("model_id",leased.modelId())
                    .put("numeric_goal_committed_without_dispatch",false).put("legacy_state64_used",false)
                    .put("owned_state_trace",LeasedStemOwnedTrace.capture(leased,originalTask,modelRunId,began));
            if(leased!=null&&leased.usesHtpDense())result.put("actual_htp_model_forwards",leased.forwardCount())
                    .put("native_hardware_counts_inferred_from_model_forwards",false);
            return result;
        }
        private Selection choose(GeneralAppObservation view,Kind expected,boolean goal)throws Exception{
            requireScope();view.requireNotallyWorkflowSource();
            need(view.run==run&&view.notes.progress==run.notes&&view.graph.window.display==resource.display,"ACTUAL_OBSERVATION_BINDING");
            long now=SystemClock.elapsedRealtime(),deadline=Math.min(originalTask.taskDeadlineElapsedMillis,view.completed+MAX_OBSERVATION_AGE_MS);
            need(now>=view.completed&&now<deadline,"ACTUAL_OBSERVATION_EXPIRED");List<Option> options=new ArrayList<>();
            if(expected==Kind.FINISH)options.add(new Option(Kind.FINISH,null,null));
            else for(GeneralAppNotes.Meaning meaning:view.notes.meanings.values()){
                String wanted=expected==Kind.CREATE?GeneralAppNotes.CREATE:expected==Kind.TITLE?GeneralAppNotes.TITLE_VALUE:
                        expected==Kind.BODY?GeneralAppNotes.BODY:GeneralAppNotes.ROW;
                if(!wanted.equals(meaning.role))continue;
                boolean edit=expected==Kind.TITLE||expected==Kind.BODY;if(!(edit?view.edits:view.clicks).containsKey(meaning.node))continue;
                JSONObject node=view.notes.nodes.get(meaning.node);
                need(node!=null&&node.optBoolean("visible")&&node.optBoolean("enabled")&&!node.optBoolean("password"),"ACTUAL_AX_CANDIDATE_REQUIRED");
                options.add(new Option(expected,meaning.node,node));
            }
            need(!options.isEmpty()&&options.size()<=32,"REAL_ROLE_CANDIDATE_REQUIRED");int roleCount=options.size();
            options.add(new Option(Kind.OBSERVE,null,null));
            if(leased!=null)return chooseLeased(view,expected,goal,roleCount,now,deadline,options);
            float[] parent=state.clone();
            if(npuLedger!=null)npuLedger.begin(parent,view.id,view.graph.sha256,deadline,!macroIssued?"macro":goal?"terminal_goal":"typed_effect");
            float best=-Float.MAX_VALUE,second=-Float.MAX_VALUE;Option winner=null;HcsnStep winnerStep=null;JSONObject winnerEvidence=null;
            for(Option option:options){
                requireScope();view.requireNotallyWorkflowSource();need(SystemClock.elapsedRealtime()<deadline,"NUMERIC_ORIGINAL_DEADLINE");
                float[] feature=features(view,option,expected,goal,roleCount,now);
                HcsnStep numeric=run.hcsnForward(originalTask,feature.clone(),parent.clone(),deadline);forwardCalls++;
                HcsnModel.validateState(numeric.state);need(numeric.heads.length==28,"HEAD_SHAPE");
                for(float head:numeric.heads)need(HcsnModel.finite(head),"HEAD_NONFINITE");
                requireScope();view.requireNotallyWorkflowSource();need(SystemClock.elapsedRealtime()<deadline,"LATE_NUMERIC_RESULT");
                JSONObject npuForward=null;
                if(npuLedger!=null){npuForward=adapter.npuBusinessForwardReference(originalTask,feature,parent,numeric,deadline);
                    npuLedger.candidate(feature,parent,numeric,option.kind.head,npuForward);}
                float score=numeric.heads[option.kind.head]-numeric.heads[27];need(HcsnModel.finite(score),"SCORE_NONFINITE");
                JSONObject ev=new JSONObject().put("kind","actual_hcsn_numeric_candidate").put("task_id",run.task)
                        .put("observation_id",view.id).put("graph_sha256",view.graph.sha256).put("candidate_role",option.kind.name())
                        .put("node_id",option.node==null?JSONObject.NULL:option.node).put("checkpoint_sha256",CHECKPOINT).put("edit_epoch",EDIT_EPOCH)
                        .put("features",array(feature)).put("parent_state",array(parent)).put("next_state",array(numeric.state)).put("heads",array(numeric.heads))
                        .put("score",(double)score).put("selected_head_index",option.kind.head).put("abstain_head_index",27)
                        .put("elapsed_nanos",numeric.elapsedNanos).put("original_deadline_elapsed_ms",deadline)
                        .put("grants_input_authority",false).put("same_parent_state_for_all_candidates",true);
                if(npuForward!=null)ev.put("npu_business_forward",npuForward);
                events.put(ev);
                if(score>best){second=best;best=score;winner=option;winnerStep=numeric;winnerEvidence=ev;}else if(score>second)second=score;
            }
            need(winner!=null&&best>=MINIMUM_SCORE&&best-second>=MINIMUM_MARGIN,"LOW_SCORE_OR_AMBIGUOUS_MARGIN");
            need(winner.kind==expected,"MODEL_SELECTED_OBSERVE_NO_TOOL_INPUT");phaseDecisions++;
            winnerEvidence.put("selected",true).put("margin",(double)(best-second)).put("minimum_score",(double)MINIMUM_SCORE).put("minimum_margin",(double)MINIMUM_MARGIN);
            Selection result=new Selection(winner,view,winnerStep,winnerEvidence);
            if(npuLedger!=null)result.npuChoice=npuLedger.selected(winnerStep,best,best-second,MINIMUM_SCORE,MINIMUM_MARGIN);
            return result;
        }

        boolean requiresFreshAfterLeasedCommit()throws Exception{requireScope();return leasedNeedsFreshObservation;}
        void requireLeasedOwner(GeneralAppLeasedStemState owner)throws Exception{
            requireScope();need(owner!=null&&owner==leased&&config.leasedStemPhoneConfiguration(),"ORIGINAL_LEASED_STATE_OWNER");
        }
        void attachLeasedOwner(GeneralAppLeasedStemState owner)throws Exception{
            requireScope();need(config.leasedStemPhoneConfiguration()&&owner!=null&&leased==null,"ONE_ORIGINAL_LEASED_OWNER");
            leased=owner;
        }
        private boolean effectVerified(GeneralAppObservation view,NotallyWriteWorkflow.Frame frame){
            boolean verified;
            switch(pendingStep.ordinal){
                    case 1:verified=frame.editor&&!frame.home&&frame.created&&frame.blankObserved&&frame.title.isEmpty()&&frame.content.isEmpty();break;
                    case 2:verified=frame.editor&&frame.created&&frame.titleAccepted&&frame.titleCommitted&&expectedTitle.equals(frame.title)&&frame.content.isEmpty();break;
                    case 3:verified=frame.editor&&frame.titleAccepted&&frame.bodyAccepted&&frame.titleCommitted&&expectedTitle.equals(frame.title)&&expectedContent.equals(frame.content);break;
                    case 4:verified=frame.home&&!frame.editor&&frame.leftAccepted&&frame.created&&frame.titleAccepted&&frame.bodyAccepted;break;
                    case 5:verified=frame.editor&&!frame.home&&frame.reopenAccepted&&frame.independentVerified&&view.goalVerified
                            &&expectedTitle.equals(frame.title)&&expectedContent.equals(frame.content);break;
                    default:verified=false;
                }

            return verified;
        }
        public void requireTask(LocalInference.CurrentTask task,long started,long deadline)throws Exception{
            need(config.leasedStemPhoneConfiguration()&&task==originalTask&&started==began
                    &&deadline>0&&deadline<=originalTask.taskDeadlineElapsedMillis,"EXACT_LEASED_TASK");
            requireScope();adapter.requireLeasedCurrent(this,deadline);
        }
        public void requireObservation(LocalInference.CurrentTask task,Object observation,long observedAt,long deadline)throws Exception{
            requireTask(task,began,deadline);
            need(observation==leasedView&&observation instanceof GeneralAppObservation,"LIVE_LEASED_OBSERVATION");
            GeneralAppObservation view=(GeneralAppObservation)observation;
            need(view.run==run&&view.notes.progress==run.notes&&view.graph.window.display==resource.display
                    &&observedAt==view.completed&&deadline==leasedDeadline
                    &&deadline==Math.min(originalTask.taskDeadlineElapsedMillis,view.completed+MAX_OBSERVATION_AGE_MS),
                    "ORIGINAL_LEASED_OBSERVATION_WINDOW");
            view.requireNotallyWorkflowSource();
        }
        public void requireCandidate(LocalInference.CurrentTask task,Object observation,Object candidate,double[] input)throws Exception{
            requireObservation(task,observation,leasedView.completed,leasedDeadline);
            need(candidate instanceof Option&&leasedInputs.containsKey((Option)candidate)
                    &&Arrays.equals(leasedInputs.get((Option)candidate),input),"EXACT_NEUTRAL_INPUT_FROM_LIVE_OPTION");
            Option option=(Option)candidate;
            if(option.actualNode!=null)
                need(option.actualNode==leasedView.notes.nodes.get(option.node)
                        &&option.actualNode.optBoolean("visible")&&option.actualNode.optBoolean("enabled")
                        &&!option.actualNode.optBoolean("password")
                        &&((option.kind==Kind.TITLE||option.kind==Kind.BODY)?leasedView.edits:leasedView.clicks).containsKey(option.node),
                        "LIVE_OWNED_OPTION_NODE");
            else need(option.node==null&&(option.kind==Kind.OBSERVE
                    ||option.kind==Kind.FINISH&&leasedView.goalVerified&&leasedView.notes.verified()),"LIVE_NO_INPUT_OPTION");
        }
        public void requireSelection(LocalInference.CurrentTask task,Object observation,Object candidate)throws Exception{
            requireCandidate(task,observation,candidate,leasedInputs.get((Option)candidate));
            need(candidate==leasedWinner&&leasedWinner.kind==leasedExpected,"ORIGINAL_NUMERIC_WINNER");
        }
        public GeneralAppLeasedStemState.DispatchEvidence verifyDispatch(LocalInference.CurrentTask task,
                Object observation,Object candidate,Object originalDispatch)throws Exception{
            requireTask(task,began,originalTask.taskDeadlineElapsedMillis);
            need(originalDispatch==pendingOwned&&pendingOwned!=null&&pendingSelection!=null
                    &&pendingSelection.leasedCandidate!=null&&pendingSelection.leasedCandidate.original==candidate
                    &&pendingOwned.source==observation&&pendingOwned.step==pendingStep
                    &&pendingSelection.node!=null&&pendingSelection.node.equals(pendingStep.node),
                    "EXACT_SELECTED_TYPED_DISPATCH");
            pendingOwned.requireDispatch(originalTask,(GeneralAppObservation)observation,pendingStep);
            return new GeneralAppLeasedStemState.DispatchEvidence(pendingOwned.claim,pendingOwned.claim.attempt,
                    pendingOwned.invokedAt,pendingOwned.inputDeadline);
        }
        public GeneralAppLeasedStemState.EffectEvidence verifyEffect(LocalInference.CurrentTask task,
                Object originalDispatch,Object actualReadback)throws Exception{
            requireTask(task,began,originalTask.taskDeadlineElapsedMillis);
            need(originalDispatch==pendingOwned&&pendingOwned!=null&&actualReadback==effectFrame
                    &&effectFrame!=null&&effectView!=null&&pendingStep==pendingOwned.step,"ACTUAL_ORIGINAL_EFFECT_OBJECT");
            pendingOwned.requireReadback(originalTask,effectView,effectFrame);
            need(effectVerified(effectView,effectFrame),"INDEPENDENT_EFFECT_NOT_VERIFIED");
            long verified=SystemClock.elapsedRealtime();
            long deadline=Math.min(originalTask.taskDeadlineElapsedMillis,effectView.completed+MAX_OBSERVATION_AGE_MS);
            need(verified>=effectView.completed&&verified<deadline,"ORIGINAL_EFFECT_NUMERIC_WINDOW");
            String receiptSha=NotallyWriteWorkflow.hash(originalTask.taskId+"\n"+pendingOwned.claim.attempt+"\n"
                    +pendingStep.id+"\n"+effectFrame.evidence().toString());
            return new GeneralAppLeasedStemState.EffectEvidence(pendingOwned.claim,pendingOwned.claim.attempt,
                    GeneralAppLeasedStemState.Fact.VERIFIED_SUCCESS,verified,deadline,receiptSha);
        }
        public void requireUninvoked(LocalInference.CurrentTask task,Object observation,Object candidate,Object originalAttempt)throws Exception{
            requireTask(task,began,originalTask.taskDeadlineElapsedMillis);
            need(originalAttempt==accepted&&accepted!=null&&macroIssued&&completedInputs==0&&pendingStep==null
                    &&pendingOwned==null&&run.notallyWriteGrant==null&&run.actions==0&&run.modelRounds==0
                    &&observation==leasedView&&candidate==leasedWinner,"ORIGINAL_PLANNING_WITHOUT_DISPATCH");
            accepted.requireCurrent(originalTask,this);
        }
        private Selection chooseLeased(GeneralAppObservation view,Kind expected,boolean goal,int roleCount,long now,
                long deadline,List<Option> options)throws Exception{
            leasedView=view;leasedExpected=expected;leasedDeadline=deadline;leasedWinner=null;leasedInputs.clear();
            for(Option option:options){
                float[] legacyFeatures=features(view,option,expected,goal,roleCount,now);
                double[] neutral=new double[32];
                for(int i=1;i<32;i++)neutral[i]=legacyFeatures[i];
                // Only an independently verified receipt may place a nonzero fact in feature zero.
                neutral[0]=0.0d;leasedInputs.put(option,neutral);
            }
            leasedRound=leased.begin(view,view.completed,deadline);
            double best=-Double.MAX_VALUE,second=-Double.MAX_VALUE;
            Option winner=null;GeneralAppLeasedStemState.Candidate chosen=null;JSONObject chosenEvidence=null;
            for(Option option:options){
                GeneralAppLeasedStemState.Candidate numeric=run.hcsnLeasedEvaluate(this,leased,leasedRound,option,leasedInputs.get(option));forwardCalls++;
                double[] heads=numeric.phoneSupport();double score=heads[option.kind.head]-heads[27];
                need(!Double.isNaN(score)&&!Double.isInfinite(score),"LEASED_SCORE_NONFINITE");
                JSONObject ev=new JSONObject().put("kind","actual_leased_stem_numeric_candidate").put("task_id",run.task)
                        .put("observation_id",view.id).put("graph_sha256",view.graph.sha256)
                        .put("candidate_role",option.kind.name()).put("node_id",option.node==null?JSONObject.NULL:option.node)
                        .put("stem_sha256",LeasedStemPhoneConfig.STEM_SHA).put("phone_head_sha256",LeasedStemPhoneConfig.HEAD_SHA)
                        .put("owner_round_id",numeric.round.id).put("owner_candidate_id",numeric.id)
                        .put("feature_snapshot_elapsed_ms",now)
                        .put("neutral_input32",doubles(numeric.neutralInput())).put("features71",doubles(numeric.features()))
                        .put("phone_heads28",doubles(heads)).put("candidate_state_sha256",numeric.stateSha())
                        .put("committed_parent_state_sha256",leased.stateSha()).put("state_values",316).put("state_scalar","f64")
                        .put("score",score).put("selected_head_index",option.kind.head).put("abstain_head_index",27)
                        .put("original_deadline_elapsed_ms",deadline).put("grants_input_authority",false)
                        .put("same_parent_state_for_all_candidates",true).put("numeric_state_committed",false);
                events.put(ev);
                if(score>best){second=best;best=score;winner=option;chosen=numeric;chosenEvidence=ev;}else if(score>second)second=score;
            }
            need(winner!=null&&best>=MINIMUM_SCORE&&best-second>=MINIMUM_MARGIN,"LEASED_LOW_SCORE_OR_AMBIGUOUS_MARGIN");
            need(winner.kind==expected,"LEASED_MODEL_SELECTED_OBSERVE_NO_TOOL_INPUT");
            leasedWinner=winner;leased.select(chosen);phaseDecisions++;
            chosenEvidence.put("selected",true).put("margin",best-second).put("minimum_score",(double)MINIMUM_SCORE)
                    .put("minimum_margin",(double)MINIMUM_MARGIN);
            return new Selection(winner,view,chosen,chosenEvidence);
        }
        private static JSONArray doubles(double[] values)throws Exception{
            JSONArray result=new JSONArray();for(double value:values)result.put(value);return result;
        }

        private float[] features(GeneralAppObservation view,Option option,Kind current,boolean goal,int roleCount,long now)throws Exception{
            float[] x=new float[32];x[0]=x[1]=1;
            if(current==Kind.CREATE)x[4]=1;else if(current==Kind.TITLE||current==Kind.BODY)x[5]=1;else if(current==Kind.REOPEN)x[6]=1;else x[7]=1;
            if(option.actualNode!=null){x[8]=option.actualNode.optBoolean("visible")?1:0;x[9]=option.actualNode.optBoolean("enabled")?1:0;
                x[10]=view.edits.containsKey(option.node)?1:0;x[11]=view.clicks.containsKey(option.node)?1:0;x[12]=option.actualNode.optBoolean("scrollable")?1:0;}
            x[13]=view.grammar().actions.contains("back")?1:0;x[14]=x[15]=x[16]=1;
            x[17]=option.kind==Kind.TITLE||option.kind==Kind.BODY?1:0;x[18]=goal?1:0;x[19]=completedInputs>0?1:0;
            x[option.kind.head]=1;x[24]=roleCount>1?.5f:0;x[25]=(5-completedInputs)/5f;
            x[26]=(float)((double)(originalTask.taskDeadlineElapsedMillis-now)/(originalTask.taskDeadlineElapsedMillis-began));
            x[27]=option.kind==Kind.OBSERVE||option.kind==Kind.FINISH?0:.2f;x[28]=0;x[29]=1;x[30]=0;x[31]=1;
            HcsnModel.validateInput(x);return x;
        }
    }
    static Request create(GeneralAppSession.Run run,GeneralAppObservation context)throws Exception{return new Request(run,context);}
    static final class Proposal {
        final String tool="write_note",title,content,rawText,rawTextSha256,modelRunId,modelReceiptSha256;
        private final Request request;private final JSONObject receipt;
        private Proposal(Request r,String raw,String sha,JSONObject receipt){request=r;this.receipt=receipt;title=r.expectedTitle;content=r.expectedContent;
            rawText=raw;rawTextSha256=NotallyWriteWorkflow.hash(raw);modelRunId=r.modelRunId;modelReceiptSha256=sha;}
        void requireCurrent(LocalInference.CurrentTask task,Request original)throws Exception{
            need(original==request&&task==request.originalTask&&request.accepted==this&&request.macroIssued,"ORIGINAL_LIVE_HCSN_PROPOSAL");request.requireScope();}
        JSONObject evidence()throws Exception{return new JSONObject(receipt.toString());}
    }
    private static JSONArray array(float[] a)throws Exception{JSONArray out=new JSONArray();for(float f:a)out.put((double)f);return out;}
    private static void need(boolean ok,String reason){if(!ok)throw new IllegalStateException("HCSN_NOTE_"+reason);}
}
