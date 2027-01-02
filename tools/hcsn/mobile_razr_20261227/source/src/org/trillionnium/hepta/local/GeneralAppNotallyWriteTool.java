package org.trillionnium.hepta.local;

import android.os.SystemClock;
import java.io.File;
import java.nio.charset.StandardCharsets;
import java.util.*;
import org.json.JSONArray;
import org.json.JSONObject;
import org.trillionnium.hepta.background.GeneralAppContract;

/**
 * One typed local-model proposal executed through the existing General capture,
 * policy, task authorization, final-read, dispatch claim and original lease.
 * This class has no Android input, shell, network, display creation or global Back API.
 */
final class GeneralAppNotallyWriteTool {
    private GeneralAppNotallyWriteTool() {}
    static final String PLAN_SCHEMA="hepta.notally-model-proposal-binding.v1";

    /** The caller must retain the exact CurrentTask it originally prepared.
     * The LiteRT overload preserves its original live callback and State binding,
     * never by JSON, a model-supplied identifier, a saved record or this class. */
    static JSONObject execute(GeneralAppSession.Run run,LocalInference.CurrentTask originalTask,
            LiteRtInferenceAdapter.NoteRequest originalRequest,LiteRtInferenceAdapter.NoteProposal proposal,
            GeneralAppObservation proposalContext)throws Exception {
        return executeOriginal(run,originalTask,new ModelOrigin(originalRequest,proposal),proposalContext);
    }
    static JSONObject execute(GeneralAppSession.Run run,LocalInference.CurrentTask originalTask,
            GeneralAppLfmNoteProposal.Request originalRequest,GeneralAppLfmNoteProposal.Proposal proposal,
            GeneralAppObservation proposalContext)throws Exception {
        return executeOriginal(run,originalTask,new ModelOrigin(originalRequest,proposal),proposalContext);
    }
    static JSONObject execute(GeneralAppSession.Run run,LocalInference.CurrentTask originalTask,
            GeneralAppQwenNoteProposal.Request originalRequest,GeneralAppQwenNoteProposal.Proposal proposal,
            GeneralAppObservation proposalContext)throws Exception {
        return executeOriginal(run,originalTask,new ModelOrigin(originalRequest,proposal),proposalContext);
    }
    static JSONObject execute(GeneralAppSession.Run run,LocalInference.CurrentTask originalTask,
            GeneralAppMobiNoteProposal.Request originalRequest,GeneralAppMobiNoteProposal.Proposal proposal,
            GeneralAppObservation proposalContext)throws Exception {
        return executeOriginal(run,originalTask,new ModelOrigin(originalRequest,proposal),proposalContext);
    }
    static JSONObject execute(GeneralAppSession.Run run,LocalInference.CurrentTask originalTask,
            GeneralAppMini5NoteProposal.Request originalRequest,GeneralAppMini5NoteProposal.Proposal proposal,
            GeneralAppObservation proposalContext)throws Exception {
        return executeOriginal(run,originalTask,new ModelOrigin(originalRequest,proposal),proposalContext);
    }
    static JSONObject execute(GeneralAppSession.Run run,LocalInference.CurrentTask originalTask,
            GeneralAppHcsnNoteProposal.Request request,GeneralAppHcsnNoteProposal.Proposal proposal,
            GeneralAppObservation context)throws Exception{
        return executeOriginal(run,originalTask,new ModelOrigin(request,proposal),context);
    }
    private static JSONObject executeOriginal(GeneralAppSession.Run run,LocalInference.CurrentTask originalTask,
            ModelOrigin proposal,GeneralAppObservation proposalContext)throws Exception {
        final Grant grant;
        synchronized(run){
            need(run.notallyWriteGrant==null&&run.actions==0&&run.modelRounds==1&&run.round==null,
                    "ONE_PROPOSAL_BEFORE_TOOL_INPUT_REQUIRED");
            grant=new Grant(run,originalTask,proposal,proposalContext);
            run.notallyWriteGrant=grant;
        }
        return grant.execute();
    }

    /** Closed live origin: either the unchanged LiteRT State/request/callback,
     * or one callback of the original LFM/Qwen warm task or prepared Mini task. Data cannot select a branch. */
    private static final class ModelOrigin {
        final LocalInference.CurrentTask originalTask;
        final String originalInstruction,expectedTitle,expectedContent,requestModelRunId;
        final String tool,title,content,rawText,rawTextSha256,modelRunId,modelReceiptSha256;
        private final LiteRtInferenceAdapter.NoteRequest liteRequest;
        private final LiteRtInferenceAdapter.NoteProposal liteProposal;
        private final GeneralAppLfmNoteProposal.Request lfmRequest;
        private final GeneralAppLfmNoteProposal.Proposal lfmProposal;
        private final GeneralAppQwenNoteProposal.Request qwenRequest;
        private final GeneralAppQwenNoteProposal.Proposal qwenProposal;
        private final GeneralAppMobiNoteProposal.Request mobiRequest;
        private final GeneralAppMobiNoteProposal.Proposal mobiProposal;
        private final GeneralAppMini5NoteProposal.Request mini5Request;
        private final GeneralAppMini5NoteProposal.Proposal mini5Proposal;
        private final GeneralAppHcsnNoteProposal.Request hcsnRequest;
        private final GeneralAppHcsnNoteProposal.Proposal hcsnProposal;
        private ModelOrigin(LiteRtInferenceAdapter.NoteRequest request,LiteRtInferenceAdapter.NoteProposal proposal){
            hcsnRequest=null;hcsnProposal=null;
            need(request!=null&&proposal!=null,"ORIGINAL_LITERT_PROPOSAL");
            liteRequest=request;liteProposal=proposal;lfmRequest=null;lfmProposal=null;qwenRequest=null;qwenProposal=null;mobiRequest=null;mobiProposal=null;
            mini5Request=null;mini5Proposal=null;
            originalTask=request.originalTask;originalInstruction=request.originalInstruction;
            expectedTitle=request.expectedTitle;expectedContent=request.expectedContent;requestModelRunId=request.modelRunId;
            tool=proposal.tool;title=proposal.title;content=proposal.content;rawText=proposal.rawText;
            rawTextSha256=proposal.rawTextSha256;modelRunId=proposal.modelRunId;modelReceiptSha256=proposal.modelReceiptSha256;
        }
        private ModelOrigin(GeneralAppLfmNoteProposal.Request request,GeneralAppLfmNoteProposal.Proposal proposal){
            hcsnRequest=null;hcsnProposal=null;
            need(request!=null&&proposal!=null,"ORIGINAL_LFM_PROPOSAL");
            liteRequest=null;liteProposal=null;lfmRequest=request;lfmProposal=proposal;qwenRequest=null;qwenProposal=null;mobiRequest=null;mobiProposal=null;
            mini5Request=null;mini5Proposal=null;
            originalTask=request.originalTask;originalInstruction=request.originalInstruction;
            expectedTitle=request.expectedTitle;expectedContent=request.expectedContent;
            // The original engine allocates this identity; the model never supplies it.
            requestModelRunId=proposal.modelRunId;tool=proposal.tool;title=proposal.title;content=proposal.content;
            rawText=proposal.rawText;rawTextSha256=proposal.rawTextSha256;
            modelRunId=proposal.modelRunId;modelReceiptSha256=proposal.modelReceiptSha256;
        }
        private ModelOrigin(GeneralAppQwenNoteProposal.Request request,GeneralAppQwenNoteProposal.Proposal proposal){
            hcsnRequest=null;hcsnProposal=null;
            need(request!=null&&proposal!=null,"ORIGINAL_QWEN_PROPOSAL");
            liteRequest=null;liteProposal=null;lfmRequest=null;lfmProposal=null;qwenRequest=request;qwenProposal=proposal;mobiRequest=null;mobiProposal=null;
            mini5Request=null;mini5Proposal=null;
            originalTask=request.originalTask;originalInstruction=request.originalInstruction;
            expectedTitle=request.expectedTitle;expectedContent=request.expectedContent;
            // The original engine allocates this identity; the model never supplies it.
            requestModelRunId=proposal.modelRunId;tool=proposal.tool;title=proposal.title;content=proposal.content;
            rawText=proposal.rawText;rawTextSha256=proposal.rawTextSha256;
            modelRunId=proposal.modelRunId;modelReceiptSha256=proposal.modelReceiptSha256;
        }
        private ModelOrigin(GeneralAppMobiNoteProposal.Request request,GeneralAppMobiNoteProposal.Proposal proposal){
            hcsnRequest=null;hcsnProposal=null;
            need(request!=null&&proposal!=null,"ORIGINAL_MOBI_PROPOSAL");
            liteRequest=null;liteProposal=null;lfmRequest=null;lfmProposal=null;mobiRequest=request;mobiProposal=proposal;qwenRequest=null;qwenProposal=null;
            mini5Request=null;mini5Proposal=null;
            originalTask=request.originalTask;originalInstruction=request.originalInstruction;
            expectedTitle=request.expectedTitle;expectedContent=request.expectedContent;
            // The original engine allocates this identity; the model never supplies it.
            requestModelRunId=proposal.modelRunId;tool=proposal.tool;title=proposal.title;content=proposal.content;
            rawText=proposal.rawText;rawTextSha256=proposal.rawTextSha256;
            modelRunId=proposal.modelRunId;modelReceiptSha256=proposal.modelReceiptSha256;
        }
        private ModelOrigin(GeneralAppMini5NoteProposal.Request request,GeneralAppMini5NoteProposal.Proposal proposal){
            hcsnRequest=null;hcsnProposal=null;
            need(request!=null&&proposal!=null,"ORIGINAL_MINI5_PROPOSAL");
            liteRequest=null;liteProposal=null;lfmRequest=null;lfmProposal=null;mini5Request=request;mini5Proposal=proposal;qwenRequest=null;qwenProposal=null;
            mobiRequest=null;mobiProposal=null;
            originalTask=request.originalTask;originalInstruction=request.originalInstruction;
            expectedTitle=request.expectedTitle;expectedContent=request.expectedContent;
            // The original engine allocates this identity; the model never supplies it.
            requestModelRunId=proposal.modelRunId;tool=proposal.tool;title=proposal.title;content=proposal.content;
            rawText=proposal.rawText;rawTextSha256=proposal.rawTextSha256;
            modelRunId=proposal.modelRunId;modelReceiptSha256=proposal.modelReceiptSha256;
        }
        private ModelOrigin(GeneralAppHcsnNoteProposal.Request request,GeneralAppHcsnNoteProposal.Proposal proposal){
            need(request!=null&&proposal!=null,"ORIGINAL_HCSN_PROPOSAL");
            hcsnRequest=request;hcsnProposal=proposal;liteRequest=null;liteProposal=null;lfmRequest=null;lfmProposal=null;
            qwenRequest=null;qwenProposal=null;mobiRequest=null;mobiProposal=null;mini5Request=null;mini5Proposal=null;
            originalTask=request.originalTask;originalInstruction=request.originalInstruction;
            expectedTitle=request.expectedTitle;expectedContent=request.expectedContent;requestModelRunId=request.modelRunId;
            tool=proposal.tool;title=proposal.title;content=proposal.content;rawText=proposal.rawText;
            rawTextSha256=proposal.rawTextSha256;modelRunId=proposal.modelRunId;modelReceiptSha256=proposal.modelReceiptSha256;
        }
        boolean originalTask(GeneralAppSession.Run run,LocalInference.CurrentTask task){
            return originalTask==task&&(hcsnRequest!=null?run.hcsnNoteRequest==hcsnRequest&&run.originalBoundModelTask==task:
                    liteRequest!=null?run.originalBoundModelTask==task:
                    lfmRequest!=null?run.lfmNoteRequest==lfmRequest&&lfmRequest.originalTask==task:
                    qwenRequest!=null?run.qwenNoteRequest==qwenRequest&&qwenRequest.originalTask==task:
                    mobiRequest!=null?run.mobiNoteRequest==mobiRequest&&run.originalBoundModelTask==task&&mobiRequest.originalTask==task:
                    mini5Request!=null&&run.mini5NoteRequest==mini5Request&&run.originalBoundModelTask==task&&mini5Request.originalTask==task);
        }
        void requireCurrent(GeneralAppSession.Run run,LocalInference.CurrentTask task)throws Exception{
            need(originalTask(run,task),"ORIGINAL_MODEL_ORIGIN");
            if(hcsnRequest!=null)hcsnProposal.requireCurrent(task,hcsnRequest);
            else if(liteRequest!=null)liteProposal.requireCurrent(task,liteRequest);
            else if(lfmRequest!=null)lfmProposal.requireCurrent(task,lfmRequest);
            else if(qwenRequest!=null)qwenProposal.requireCurrent(task,qwenRequest);
            else if(mobiRequest!=null)mobiProposal.requireCurrent(task,mobiRequest);
            else mini5Proposal.requireCurrent(task,mini5Request);
        }
    }

    /** One field in the original Run retains this object permanently; it is never reset. */
    static final class Grant {
        final GeneralAppSession.Run run;
        final GeneralAppResource resource;
        final LocalModelEngine.RuntimeGeneration runtime;
        final LocalInference inference;
        final LocalInference.CurrentTask task;
        final ModelOrigin proposal;
        final NotallyWriteWorkflow.Plan plan;
        final NotallyWriteWorkflow.Binding binding;
        final Thread thread=Thread.currentThread();
        final NotallyWriteWorkflow workflow;
        final File planFile,terminalFile;
        private boolean entered,retired;
        private Grant(GeneralAppSession.Run run,LocalInference.CurrentTask task,
                ModelOrigin proposal,
                GeneralAppObservation original)throws Exception {
            need(run!=null&&task!=null&&proposal!=null&&original!=null
                    &&original.run==run&&proposal.originalTask(run,task),"ORIGINAL_PROPOSAL_CONTEXT");
            run.requireCurrent();original.requireNotallyWorkflowSource();
            proposal.requireCurrent(run,task);
            resource=run.resource;runtime=run.runtime;inference=run.inference;
            need(resource!=null&&resource.owner==run&&resource.selected==run.selected
                    &&GeneralAppNotallyNotes.supports(resource.target())
                    &&original.notes.progress==run.notes&&original.notes.supported&&original.notes.notally
                    &&resource.display==original.graph.window.display&&resource.display>1
                    &&task.taskId.equals(run.task)&&task.ownerSha256.equals(run.intent.ownerSha256)
                    &&task.backgroundGeneration.equals(resource.generation)
                    &&task.packageName.equals(resource.target().packageName)&&task.displayId==resource.display
                    &&task.taskDeadlineElapsedMillis==run.workDeadline()
                    &&proposal.originalTask==task&&proposal.originalInstruction.equals(run.intent.owner)
                    &&proposal.expectedTitle.equals(run.notes.title)&&proposal.expectedContent.equals(run.notes.body)
                    &&proposal.requestModelRunId.equals(proposal.modelRunId)
                    &&"write_note".equals(proposal.tool)
                    &&digest(proposal.rawTextSha256)&&digest(proposal.modelReceiptSha256)
                    &&NotallyWriteWorkflow.hash(proposal.rawText).equals(proposal.rawTextSha256),"PROPOSAL_SCOPE");
            this.run=run;this.task=task;this.proposal=proposal;
            plan=NotallyWriteWorkflow.Plan.parse(proposal.rawText);
            plan.requireOwner(run.intent.owner);
            need(plan.title.equals(proposal.title)&&plan.content.equals(proposal.content)
                    &&plan.sha.equals(proposal.rawTextSha256),"PROPOSAL_VALUE_CHANGED");
            binding=new NotallyWriteWorkflow.Binding(this,run.task,run.intent.owner,resource.generation,
                    resource.target().sha256,run.authorization.sha256,runtime.id,runtime.source.sha(),
                    proposal.modelRunId,proposal.modelReceiptSha256,original.id,
                    android.os.Process.myUid(),resource.target().fullUid,resource.display,run.workDeadline());
            workflow=new NotallyWriteWorkflow(binding,plan,SystemClock.elapsedRealtime());
            planFile=new File(resource.directory,"notally-plan-"+workflow.id+".json");
            terminalFile=new File(resource.directory,"notally-workflow-"+workflow.id+".json");
        }
        void requireCurrent()throws Exception {
            need(!retired&&Thread.currentThread()==thread&&run.notallyWriteGrant==this
                    &&proposal.originalTask(run,task)&&run.resource==resource&&run.runtime==runtime
                    &&run.inference==inference&&resource.owner==run&&resource.selected==run.selected
                    &&resource.display==binding.displayId&&resource.generation.equals(binding.generation)
                    &&resource.target().sha256.equals(binding.targetSha)
                    &&resource.target().fullUid==binding.targetUid&&android.os.Process.myUid()==binding.ownerUid
                    &&run.authorization.sha256.equals(binding.authorizationSha)
                    &&run.intent.owner.equals(binding.owner)&&run.task.equals(binding.task)
                    &&runtime.id.equals(binding.runtimeGeneration)&&runtime.source.sha().equals(binding.runtimeConfigSha)
                    &&run.workDeadline()==binding.workDeadline
                    &&inference.configuration()==runtime.configuration()
                    &&GeneralAppNotallyNotes.supports(resource.target()),"GRANT_RETIRED_OR_CHANGED");
            run.requireCurrent();task.requireCurrent();proposal.requireCurrent(run,task);resource.requireReadActive();
            need(proposal.rawTextSha256.equals(plan.sha)&&proposal.modelRunId.equals(binding.modelRun)
                    &&proposal.modelReceiptSha256.equals(binding.modelReceiptSha)
                    &&plan.title.equals(run.notes.title)&&plan.content.equals(run.notes.body)
                    &&run.notes.intent==run.intent&&run.notes.exactTask()&&!run.notes.writeForbidden,
                    "ORIGINAL_MODEL_OWNER_CHANGED");
        }
        private JSONObject execute()throws Exception {
            synchronized(this){need(!entered&&!retired,"GRANT_REPLAYED");entered=true;}
            try{
                requireCurrent();
                JSONObject proof=new JSONObject().put("schema",PLAN_SCHEMA).put("binding",binding.evidence())
                        .put("workflow_id",workflow.id).put("model_run_id",proposal.modelRunId)
                        .put("raw_model_output",proposal.rawText).put("raw_model_output_sha256",proposal.rawTextSha256)
                        .put("model_receipt_sha256",proposal.modelReceiptSha256).put("proposal",plan.evidence())
                        .put("context_observation_used_as_model_input",false)
                        .put("proposal_is_business_success",false).put("serialized_record_grants_authority",false)
                        .put("model_decisions",1).put("child_actor_kind","tool_workflow")
                        .put("external_model_used",false).put("physical_input_count",0);
                if(proposal.hcsnProposal!=null)proof.put("hcsn_note_proposal",proposal.hcsnProposal.evidence()).put("context_observation_used_as_model_input",true);
                if(proposal.lfmProposal!=null)proof.put("lfm_note_proposal",proposal.lfmProposal.evidence());
                if(proposal.qwenProposal!=null)proof.put("qwen_note_proposal",proposal.qwenProposal.evidence());
                if(proposal.mobiProposal!=null)proof.put("mobi_note_proposal",proposal.mobiProposal.evidence());
                if(proposal.mini5Proposal!=null)proof.put("mini5_note_proposal",proposal.mini5Proposal.evidence());
                MobiMindPrivateFiles.writeNew(planFile,proof.toString().getBytes(StandardCharsets.UTF_8));
                return workflow.execute(new RuntimeIO(this));
            }finally{retired=true;}
        }
    }

    private static final class RuntimeIO implements NotallyWriteWorkflow.IO {
        final Grant grant;
        RuntimeIO(Grant grant){this.grant=grant;}
        public long now(){return SystemClock.elapsedRealtime();}
        public void requireCurrent(NotallyWriteWorkflow.Binding original)throws Exception{
            need(original==grant.binding&&original.authority==grant,"FOREIGN_BINDING");grant.requireCurrent();
        }
        public NotallyWriteWorkflow.Frame capture(NotallyWriteWorkflow.Binding original)throws Exception{
            requireCurrent(original);GeneralAppObservation view=GeneralAppObservation.capture(grant.run);
            boolean returned=false;
            try{
                requireCurrent(original);view.requireNotallyWorkflowSource();
                RuntimeFrame frame=new RuntimeFrame(grant,view);
                if(grant.proposal.hcsnRequest!=null)grant.proposal.hcsnRequest.afterCapture(view,frame);
                returned=true;return frame;
            }finally{if(!returned)view.close();}
        }
        public void publishClaim(NotallyWriteWorkflow.Step step,NotallyWriteWorkflow.Frame frame)throws Exception{
            RuntimeFrame actual=frame(frame);requireCurrent(step.binding());actual.requireOpen();
            need(step.source==actual,"CLAIM_SOURCE_CHANGED");step.requireCurrent();
            if(grant.proposal.hcsnRequest!=null)grant.proposal.hcsnRequest.beforeStep(step,actual.view,actual);
            JSONObject proof=new JSONObject().put("schema","hepta.notally-workflow-child-claim.v1")
                    .put("binding",grant.binding.evidence()).put("tool_workflow",step.evidence())
                    .put("source",frame.evidence()).put("dispatch_attempted",false)
                    .put("input_authority_granted",false).put("automatic_retry",false);
            MobiMindPrivateFiles.writeNew(new File(grant.resource.directory,"notally-child-"+step.id+".claim.json"),
                    proof.toString().getBytes(StandardCharsets.UTF_8));
        }
        public NotallyWriteWorkflow.Returned dispatch(NotallyWriteWorkflow.Step step,NotallyWriteWorkflow.Frame source)throws Exception{
            RuntimeFrame frame=frame(source);requireCurrent(step.binding());frame.requireOpen();
            Child child=new Child(grant,step,frame);
            ActionDecision action=ActionDecision.notallyWorkflowChild(child,step.action,frame.id,step.node,step.label,step.value);
            child.bindAction(action);
            child.enterService(grant.run.task,grant.run.authorization.sha256,grant.proposal.modelRunId,frame.id);
            JSONObject receipt=frame.view.dispatch(action,grant.proposal.modelRunId);
            child.requireDispatch(grant.run.task,grant.run.authorization.sha256,grant.proposal.modelRunId,action);
            if(grant.proposal.hcsnRequest!=null)grant.proposal.hcsnRequest.afterDispatch(step,receipt);
            return new NotallyWriteWorkflow.Returned(step,receipt);
        }
        public void publishTerminal(JSONObject value)throws Exception{
            // Stop/failure must remain recordable after action authority retires.
            // This is the original private resource directory, not a new session.
            need(value!=null&&grant.workflow.id.equals(value.optString("workflow_id")),"TERMINAL_IDENTITY");
            if(grant.proposal.hcsnRequest!=null)grant.proposal.hcsnRequest.onTerminal(value);
            MobiMindPrivateFiles.writeNew(grant.terminalFile,value.toString().getBytes(StandardCharsets.UTF_8));
        }
        private RuntimeFrame frame(NotallyWriteWorkflow.Frame source){
            need(source instanceof RuntimeFrame,"RUNTIME_FRAME_REQUIRED");
            RuntimeFrame value=(RuntimeFrame)source;need(value.grant==grant,"FOREIGN_RUNTIME_FRAME");return value;
        }
    }

    private static final class RuntimeFrame extends NotallyWriteWorkflow.Frame {
        final Grant grant;final GeneralAppObservation view;private boolean closed;
        RuntimeFrame(Grant grant,GeneralAppObservation view)throws Exception {
            super(grant.binding,view.id,view.graph.sha256,view.graph.window.set.sha256,
                    view.graph.window.id,view.graph.window.task,view.started,view.completed,
                    view.notes.titleText,view.notes.bodyText,view.notes.home,view.notes.editor,
                    view.grammar().actions.contains("back"),existingTitle(view,grant.plan.title),
                    view.notes.progress.created,view.notes.progress.newEditorObserved,
                    view.notes.progress.titleTyped,view.notes.progress.bodyTyped,view.notes.progress.titleCommitted,
                    view.notes.progress.leftEditor,view.notes.progress.reopenAccepted,
                    view.notes.verified()&&view.goalVerified,choices(view));
            this.grant=grant;this.view=view;
            need(view.run==grant.run&&view.notes.progress==grant.run.notes&&view.notes.supported&&view.notes.notally
                    &&view.graph.window.display==grant.binding.displayId,"FRAME_NOT_ORIGINAL_NOTALLY");
        }
        void requireOpen()throws Exception{need(!closed,"FRAME_CLOSED");grant.requireCurrent();view.requireNotallyWorkflowSource();}
        public void close(){if(!closed){closed=true;view.close();}}
        private static List<NotallyWriteWorkflow.Choice> choices(GeneralAppObservation view){
            List<NotallyWriteWorkflow.Choice> choices=new ArrayList<>();
            for(GeneralAppNotes.Meaning meaning:view.notes.meanings.values()){
                NotallyWriteWorkflow.Role role=null;boolean edit=false;
                if(GeneralAppNotes.CREATE.equals(meaning.role))role=NotallyWriteWorkflow.Role.CREATE;
                else if(GeneralAppNotes.TITLE_VALUE.equals(meaning.role)){role=NotallyWriteWorkflow.Role.TITLE;edit=true;}
                else if(GeneralAppNotes.BODY.equals(meaning.role)){role=NotallyWriteWorkflow.Role.BODY;edit=true;}
                else if(GeneralAppNotes.ROW.equals(meaning.role))role=NotallyWriteWorkflow.Role.REOPEN;
                if(role==null||!(edit?view.edits:view.clicks).containsKey(meaning.node))continue;
                String label=view.labels.labels.get(meaning.node);
                need(label!=null&&label.equals(ObservedTargetLabels.project(meaning.label)),"OBSERVED_SEMANTIC_LABEL_CHANGED");
                choices.add(new NotallyWriteWorkflow.Choice(role,meaning.node,label));
            }
            return choices;
        }
        private static boolean existingTitle(GeneralAppObservation view,String title){
            for(JSONObject node:view.notes.nodes.values())
                if((GeneralAppNotallyNotes.PREFIX+"Title").equals(node.optString("resource"))
                        &&node.optBoolean("visible")&&node.optBoolean("enabled")&&!node.optBoolean("password")
                        &&title.equals(node.optString("text")))return true;
            return false;
        }
    }

    /** Exact in-process child. There is deliberately no JSON decoder or public constructor. */
    static final class Child implements ActionDecision.ToolChildOrigin {
        final Grant grant;final NotallyWriteWorkflow.Step step;final RuntimeFrame frame;
        private ActionDecision action;private boolean entered;
        private Child(Grant grant,NotallyWriteWorkflow.Step step,RuntimeFrame frame){
            need(step.binding()==grant.binding&&step.source==frame&&frame.grant==grant,"CHILD_BINDING");
            this.grant=grant;this.step=step;this.frame=frame;
        }
        private void bindAction(ActionDecision action){
            need(this.action==null&&action!=null&&action.toolChildOrigin==this
                    &&action.action.equals(step.action)&&Objects.equals(action.nodeId,step.node)
                    &&Objects.equals(action.nodeLabel,step.label)&&Objects.equals(action.text,step.value)
                    &&action.observationId.equals(frame.id)&&action.packageName.equals(NotallyWriteWorkflow.PACKAGE),
                    "CHILD_ACTION_CHANGED");
            this.action=action;
        }
        public synchronized void enterService(String task,String authorizationSha,String run,String observation){
            try{
                need(!entered&&action!=null&&grant.run.task.equals(task)&&grant.run.authorization.sha256.equals(authorizationSha)
                        &&grant.binding.modelRun.equals(run)&&frame.id.equals(observation),"CHILD_SERVICE_REPLAY_OR_FOREIGN");
                frame.requireOpen();step.enter(frame);entered=true;
            }catch(Exception failure){throw new IllegalStateException("NOTALLY_TOOL_CHILD_ENTRY_REFUSED",failure);}
        }
        public synchronized void requireDispatch(String task,String authorizationSha,String run,ActionDecision actual){
            try{
                need(entered&&actual==action&&actual.toolChildOrigin==this&&grant.run.task.equals(task)
                        &&grant.run.authorization.sha256.equals(authorizationSha)&&grant.binding.modelRun.equals(run),
                        "CHILD_DISPATCH_FOREIGN");
                frame.requireOpen();step.requireEntered();
            }catch(Exception failure){throw new IllegalStateException("NOTALLY_TOOL_CHILD_DISPATCH_REFUSED",failure);}
        }
        public Map<String,Object> evidence(){
            try{JSONObject object=step.evidence();Map<String,Object> result=new LinkedHashMap<>();
                for(Iterator<String> keys=object.keys();keys.hasNext();){String key=keys.next();Object value=object.get(key);
                    result.put(key,value==JSONObject.NULL?null:value);}return Collections.unmodifiableMap(result);}
            catch(Exception error){throw new IllegalStateException("NOTALLY_TOOL_CHILD_EVIDENCE",error);}
        }
        void requireObservation(GeneralAppObservation source,ActionDecision action,String modelRun){
            need(source==frame.view&&source.run==grant.run,"CHILD_OBSERVATION_CHANGED");
            requireDispatch(grant.run.task,grant.run.authorization.sha256,modelRun,action);
        }
    }

    /** Ordinary model actions have no child origin and retain their original behavior. */
    static void requireDispatch(GeneralAppObservation source,ActionDecision action,String modelRun){
        if(action.toolChildOrigin==null)return;
        need(action.toolChildOrigin instanceof Child,"GENERAL_UNKNOWN_TOOL_CHILD");
        ((Child)action.toolChildOrigin).requireObservation(source,action,modelRun);
    }
    static void stampClaim(JSONObject receipt,GeneralAppObservation source,ActionDecision action,String modelRun)throws Exception{
        if(action.toolChildOrigin==null)return;
        requireDispatch(source,action,modelRun);Child child=(Child)action.toolChildOrigin;
        receipt.put("actor_kind","tool_workflow").put("model_issued",false)
                .put("parent_model_run_id",modelRun).put("tool_workflow",child.step.evidence())
                .put("model_receipt_sha256",child.grant.proposal.modelReceiptSha256);
    }
    private static boolean digest(String value){return value!=null&&value.matches("[0-9a-f]{64}");}
    private static void need(boolean condition,String why){if(!condition)throw new IllegalStateException("NOTALLY_TOOL_"+why);}
}
