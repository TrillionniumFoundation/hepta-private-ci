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
final class GeneralAppProductSearchTool {
    private GeneralAppProductSearchTool() {}
    static final String PLAN_SCHEMA="hepta.product-search-model-proposal-binding.v1";

    /** Both constructors retain actual callback objects; neither accepts serialized authority. */
    private static final class OriginalProposal {
        final GeneralAppSession.Run run;final LocalInference.CurrentTask task;
        final LiteRtInferenceAdapter.SearchRequest litertRequest;
        final LiteRtInferenceAdapter.SearchProposal litertProposal;
        final GeneralAppNativeSearchProposal.Request nativeRequest;
        final GeneralAppNativeSearchProposal.Proposal nativeProposal;
        final GeneralAppHcsnSearchProposal.Request hcsnRequest;
        final GeneralAppHcsnSearchProposal.Proposal hcsnProposal;
        final GeneralAppSearchProposal.Spec spec;
        final String rawText,modelRunId,modelReceiptSha256;
        private OriginalProposal(GeneralAppSession.Run run,LocalInference.CurrentTask task,
                LiteRtInferenceAdapter.SearchRequest request,LiteRtInferenceAdapter.SearchProposal proposal)throws Exception{
            need(run!=null&&task!=null&&request!=null&&proposal!=null&&request.originalTask==task
                    &&proposal.spec==request.spec&&request.modelRunId.equals(proposal.modelRunId),"ORIGINAL_LITERT_PROPOSAL");
            this.run=run;this.task=task;litertRequest=request;litertProposal=proposal;nativeRequest=null;nativeProposal=null;hcsnRequest=null;hcsnProposal=null;
            spec=proposal.spec;rawText=proposal.rawText;modelRunId=proposal.modelRunId;modelReceiptSha256=proposal.modelReceiptSha256;
            requireCurrent();
        }
        private OriginalProposal(GeneralAppSession.Run run,GeneralAppNativeSearchProposal.Request request,
                GeneralAppNativeSearchProposal.Proposal proposal)throws Exception{
            need(run!=null&&request!=null&&proposal!=null&&request.run==run&&proposal.spec==request.spec
                    &&GeneralAppNativeSearchProposal.PRODUCT_SCHEMA.equals(request.schema),"ORIGINAL_NATIVE_PROPOSAL");
            this.run=run;task=request.originalTask;nativeRequest=request;nativeProposal=proposal;litertRequest=null;litertProposal=null;hcsnRequest=null;hcsnProposal=null;
            spec=proposal.spec;rawText=proposal.rawText;modelRunId=proposal.modelRunId;modelReceiptSha256=proposal.modelReceiptSha256;
            requireCurrent();
        }
        private OriginalProposal(GeneralAppSession.Run run,GeneralAppHcsnSearchProposal.Request request,
                GeneralAppHcsnSearchProposal.Proposal proposal)throws Exception{
            need(run!=null&&request!=null&&proposal!=null&&request.run==run&&proposal.spec==request.spec
                    &&"search_products".equals(proposal.tool),"ORIGINAL_HCSN_PROPOSAL");
            this.run=run;task=request.originalTask;hcsnRequest=request;hcsnProposal=proposal;
            nativeRequest=null;nativeProposal=null;litertRequest=null;litertProposal=null;
            spec=proposal.spec;rawText=proposal.rawText;modelRunId=proposal.modelRunId;modelReceiptSha256=proposal.modelReceiptSha256;
            requireCurrent();
        }
        void requireCurrent()throws Exception{
            need("search_products".equals(spec.tool)&&spec.owner.equals(run.intent.owner)
                    &&spec.ownerSha.equals(run.intent.ownerSha256)&&spec.packageName.equals(task.packageName)
                    &&digest(modelReceiptSha256),"ORIGINAL_PRODUCT_OWNER");
            task.requireCurrent();
            if(hcsnRequest!=null){
                need(run.hcsnSearchRequest==hcsnRequest&&run.hcsnSearchProposal==hcsnProposal
                        &&run.originalBoundModelTask==task&&run.searchRequest==null&&run.searchProposal==null
                        &&run.nativeSearchRequest==null&&run.nativeSearchProposal==null
                        &&run.searchOrigin==null&&run.calendarReadGrant==null,"HCSN_PROPOSAL_REPLACED");
                hcsnProposal.requireCurrent(task,hcsnRequest);
                need(rawText.equals(hcsnProposal.rawText)&&modelRunId.equals(hcsnProposal.modelRunId)
                        &&modelReceiptSha256.equals(hcsnProposal.modelReceiptSha256),"HCSN_VALUE_CHANGED");
            }else if(nativeRequest!=null){
                need(run.nativeSearchRequest==nativeRequest&&run.nativeSearchProposal==nativeProposal
                        &&run.originalBoundModelTask==null&&run.searchRequest==null&&run.searchProposal==null
                        &&run.searchOrigin==null&&run.calendarReadGrant==null,"NATIVE_PROPOSAL_REPLACED");
                nativeProposal.requireCurrent(task,nativeRequest);
                need(rawText.equals(nativeProposal.rawText)&&modelRunId.equals(nativeProposal.modelRunId)
                        &&modelReceiptSha256.equals(nativeProposal.modelReceiptSha256),"NATIVE_VALUE_CHANGED");
            }else{
                need(run.originalBoundModelTask==task&&run.searchRequest==litertRequest&&run.searchProposal==litertProposal
                        &&run.nativeSearchRequest==null&&run.nativeSearchProposal==null,"LITERT_PROPOSAL_REPLACED");
                litertProposal.requireCurrent(task,litertRequest);
                need(rawText.equals(litertProposal.rawText)&&modelRunId.equals(litertProposal.modelRunId)
                        &&modelReceiptSha256.equals(litertProposal.modelReceiptSha256),"LITERT_VALUE_CHANGED");
            }
        }
        JSONObject fields()throws Exception{
            requireCurrent();return hcsnProposal!=null?hcsnProposal.fields():nativeProposal==null?litertProposal.fields():nativeProposal.fields();
        }
    }
    static JSONObject execute(GeneralAppSession.Run run,LocalInference.CurrentTask originalTask,
            LiteRtInferenceAdapter.SearchRequest originalRequest,LiteRtInferenceAdapter.SearchProposal proposal,
            GeneralAppObservation proposalContext)throws Exception {
        return execute(run,new OriginalProposal(run,originalTask,originalRequest,proposal),proposalContext);
    }
    static JSONObject executeNative(GeneralAppSession.Run run,GeneralAppNativeSearchProposal.Request originalRequest,
            GeneralAppNativeSearchProposal.Proposal proposal,GeneralAppObservation proposalContext)throws Exception {
        return execute(run,new OriginalProposal(run,originalRequest,proposal),proposalContext);
    }
    static JSONObject executeHcsn(GeneralAppSession.Run run,GeneralAppHcsnSearchProposal.Request originalRequest,
            GeneralAppHcsnSearchProposal.Proposal proposal,GeneralAppObservation proposalContext)throws Exception{
        return execute(run,new OriginalProposal(run,originalRequest,proposal),proposalContext);
    }
    private static JSONObject execute(GeneralAppSession.Run run,OriginalProposal proposal,
            GeneralAppObservation proposalContext)throws Exception{
        final Grant grant;
        synchronized(run){
            need(run.productSearchGrant==null&&run.actions==0&&run.modelRounds==1&&run.round==null,
                    "ONE_PROPOSAL_BEFORE_TOOL_INPUT_REQUIRED");
            grant=new Grant(run,proposal,proposalContext);run.productSearchGrant=grant;
        }
        return grant.execute();
    }

    /** One field in the original Run retains this object permanently; it is never reset. */
    static final class Grant {
        final GeneralAppSession.Run run;
        final GeneralAppResource resource;
        final LocalModelEngine.RuntimeGeneration runtime;
        final LocalInference inference;
        final LocalInference.CurrentTask task;
        final OriginalProposal proposal;
        final ProductSearchWorkflow.Plan plan;
        final ProductSearchWorkflow.Binding binding;
        final Thread thread=Thread.currentThread();
        final ProductSearchWorkflow workflow;
        final File planFile,terminalFile;
        private boolean entered;private volatile boolean retired;
        private JSONObject homeIdentityRefusal;
        private JSONObject detailCompletion;
        private Grant(GeneralAppSession.Run run,OriginalProposal proposal,
                GeneralAppObservation original)throws Exception {
            need(run!=null&&proposal!=null&&proposal.run==run&&original!=null
                    &&original.run==run,"ORIGINAL_PROPOSAL_CONTEXT");
            LocalInference.CurrentTask task=proposal.task;
            run.requireCurrent();original.requireProductSearchWorkflowSource();proposal.requireCurrent();
            resource=run.resource;runtime=run.runtime;inference=run.inference;
            need(resource!=null&&resource.owner==run&&resource.selected==run.selected
                    &&supports(run)&&resource.display==original.graph.window.display&&resource.display>1
                    &&task.taskId.equals(run.task)&&task.ownerSha256.equals(run.intent.ownerSha256)
                    &&task.backgroundGeneration.equals(resource.generation)
                    &&task.packageName.equals(resource.target().packageName)&&task.displayId==resource.display
                    &&task.taskDeadlineElapsedMillis==run.workDeadline()
                    &&proposal.spec.owner.equals(run.intent.owner)&&proposal.spec.ownerSha.equals(run.intent.ownerSha256)
                    &&proposal.spec.packageName.equals(resource.target().packageName)
                    &&"search_products".equals(proposal.spec.tool)&&digest(proposal.modelReceiptSha256),"PROPOSAL_SCOPE");
            this.run=run;this.task=task;this.proposal=proposal;
            plan=ProductSearchWorkflow.Plan.parse(proposal.rawText);plan.requireOwner(run.intent.owner);
            need(plan.query.equals(proposal.fields().getString("query")),"PROPOSAL_VALUE_CHANGED");
            binding=new ProductSearchWorkflow.Binding(this,run.task,run.intent.owner,resource.generation,
                    resource.target().sha256,run.authorization.sha256,runtime.id,runtime.source.sha(),
                    proposal.modelRunId,proposal.modelReceiptSha256,original.id,
                    android.os.Process.myUid(),resource.target().fullUid,resource.display,run.workDeadline(),run.intent.budget.maxRounds);
            workflow=new ProductSearchWorkflow(binding,plan,SystemClock.elapsedRealtime());
            planFile=new File(resource.directory,"product-search-plan-"+workflow.id+".json");
            terminalFile=new File(resource.directory,"product-search-workflow-"+workflow.id+".json");
        }
        void requireCurrent()throws Exception {
            need(!retired&&Thread.currentThread()==thread&&run.productSearchGrant==this
                    &&run.resource==resource&&run.runtime==runtime
                    &&run.inference==inference&&resource.owner==run&&resource.selected==run.selected
                    &&resource.display==binding.displayId&&resource.generation.equals(binding.generation)
                    &&resource.target().sha256.equals(binding.targetSha)
                    &&resource.target().fullUid==binding.targetUid&&android.os.Process.myUid()==binding.ownerUid
                    &&run.authorization.sha256.equals(binding.authorizationSha)
                    &&run.intent.owner.equals(binding.owner)&&run.task.equals(binding.task)
                    &&runtime.id.equals(binding.runtimeGeneration)&&runtime.source.sha().equals(binding.runtimeConfigSha)
                    &&run.workDeadline()==binding.workDeadline&&run.intent.budget.maxRounds==binding.parentActionBudget
                    &&run.actions>=0&&run.actions<=binding.maximumInputs
                    &&inference.configuration()==runtime.configuration()
                    &&supports(run),"GRANT_RETIRED_OR_CHANGED");
            run.requireCurrent();task.requireCurrent();proposal.requireCurrent();resource.requireReadActive();
            need(ProductSearchWorkflow.hash(proposal.rawText).equals(plan.sha)&&proposal.modelRunId.equals(binding.modelRun)
                    &&proposal.modelReceiptSha256.equals(binding.modelReceiptSha)
                    &&plan.query.equals(proposal.fields().getString("query")),"ORIGINAL_MODEL_OWNER_CHANGED");
            plan.requireOwner(run.intent.owner);
        }
        void requireDetailCompletion(GeneralAppProductDetail.Progress original,JSONObject terminal)throws Exception{
            requireCurrent();
            need(entered&&original==run.productDetail&&original.required()
                    &&terminal==detailCompletion&&terminal!=null
                    &&Boolean.TRUE.equals(terminal.opt("goal_verified"))
                    &&workflow.id.equals(terminal.optString("workflow_id")),"ORIGINAL_RETURNED_DETAIL_SEARCH_REQUIRED");
        }
        /** Only the entered original workflow may own a complete pending home read.
         * No Child, claim, action, Back role or model request is created here. */
        void requireUnclaimedHomeReadiness(GeneralAppObservation view,long originalReadDeadline)throws Exception{
            requireCurrent();
            need(entered&&!retired&&run.productSearchGrant==this&&run.actions==0
                    &&run.consumedAttempts.isEmpty()&&run.modelRounds==1&&run.round==null
                    &&view!=null&&view.run==run&&view.graph.run==run
                    &&view.started>=workflow.began&&view.completed>=view.started
                    &&originalReadDeadline<=workflow.deadline&&originalReadDeadline<=binding.workDeadline
                    &&SystemClock.elapsedRealtime()<originalReadDeadline,"PENDING_HOME_ORIGINAL_UNCLAIMED_WORKFLOW");
            view.requireProductSearchWorkflowSource();
            JSONArray rows=view.graph.json();
            need(ProductSearchFields.initialHomeContentPending(rows,view.graph.window.set.rows,
                    view.graph.window.display,view.graph.window.id,view.graph.window.task)
                    &&ProductSearchFields.emptySelectedHome(rows,view.graph.window.id),"PENDING_HOME_COMPLETE_PINNED_SHELL");
            ProductSearchFields fields=ProductSearchFields.inspect(rows,view.graph.window.id,false);
            need(fields.phase==ProductSearchWorkflow.Phase.HOME_PENDING
                    &&fields.open==null&&fields.field==null&&fields.normal==null&&fields.query.isEmpty()
                    &&!view.goalVerified&&!Boolean.TRUE.equals(view.productResult.get("verified"))
                    &&!Boolean.TRUE.equals(view.productResult.get("this_task_submitted_query_verified")),
                    "PENDING_HOME_HAS_NO_INPUT_OR_RESULT_ROLE");
            requireCurrent();
        }
        /** Screenshot callback read gate. It deliberately grants no input and
         * does not require the worker thread: Android invokes it on the main executor. */
        void requireHomeDiagnosticWindow(GeneralAppObservation view)throws Exception{
            synchronized(this){
                need(entered&&!retired&&run.productSearchGrant==this&&run.resource==resource
                        &&resource.owner==run&&run.runtime==runtime&&run.inference==inference
                        &&run.actions==0&&run.consumedAttempts.isEmpty()&&run.modelRounds==1&&run.round==null
                        &&view!=null&&view.run==run&&view.graph.run==run
                        &&!view.evidence.optBoolean("image_captured")&&resource.display==binding.displayId
                        &&resource.target().sha256.equals(binding.targetSha)
                        &&resource.target().fullUid==binding.targetUid,"HOME_DIAGNOSTIC_ORIGINAL_READ_ONLY_OWNER");
            }
            view.requireProductSearchWorkflowSource();view.graph.requireWindowCurrent();
        }
        private JSONObject execute()throws Exception {
            synchronized(this){need(!entered&&!retired,"GRANT_REPLAYED");entered=true;}
            try{
                requireCurrent();
                JSONObject proof=new JSONObject().put("schema",PLAN_SCHEMA).put("binding",binding.evidence())
                        .put("workflow_id",workflow.id).put("model_run_id",proposal.modelRunId)
                        .put("raw_model_output",proposal.rawText).put("raw_model_output_sha256",plan.sha)
                        .put("model_receipt_sha256",proposal.modelReceiptSha256).put("proposal",plan.evidence())
                        .put("context_observation_used_as_model_input",proposal.hcsnProposal!=null)
                        .put("proposal_is_business_success",false).put("serialized_record_grants_authority",false)
                        .put("model_decisions",1).put("child_actor_kind","tool_workflow")
                        .put("external_model_used",false).put("physical_input_count",0);
                if(proposal.nativeProposal!=null)proof.put("provider",proposal.nativeProposal.provider())
                        .put("native_search_proposal",proposal.nativeProposal.evidence());
                if(proposal.hcsnProposal!=null)proof.put("provider","hcsn_gles31")
                        .put("hcsn_numeric_origin",proposal.hcsnProposal.evidence())
                        .put("language_model_generated_parameters",false).put("parameters_from_complete_owner_literals",true)
                        .put("raw_model_output",JSONObject.NULL).put("raw_typed_tool_proposal",proposal.rawText);
                MobiMindPrivateFiles.writeNew(planFile,proof.toString().getBytes(StandardCharsets.UTF_8));
                JSONObject result=workflow.execute(new RuntimeIO(this));
                if(run.productDetail.required()){
                    detailCompletion=result;run.productDetail.searchReturned(this,result,SystemClock.elapsedRealtime());
                }
                return result;
            }finally{retired=true;}
        }
    }

    private static final class RuntimeIO implements ProductSearchWorkflow.IO {
        final Grant grant;private boolean diagnosticStarted;
        private final Set<String> resultsStageAttempts=new HashSet<>();
        RuntimeIO(Grant grant){this.grant=grant;}
        public long now(){return SystemClock.elapsedRealtime();}
        public void pause(long millis)throws Exception{grant.requireCurrent();Thread.sleep(millis);grant.requireCurrent();}
        public void requireCurrent(ProductSearchWorkflow.Binding original)throws Exception{
            need(original==grant.binding&&original.authority==grant,"FOREIGN_BINDING");grant.requireCurrent();
        }
        public ProductSearchWorkflow.Frame capture(ProductSearchWorkflow.Binding original,long originalReadDeadline)throws Exception{
            requireCurrent(original);
            need(originalReadDeadline<=grant.workflow.deadline&&originalReadDeadline<=grant.run.workDeadline(),"READ_DEADLINE_EXTENDED");
            GeneralAppObservation view=GeneralAppObservation.captureProductSearchWorkflow(grant.run,originalReadDeadline);
            boolean returned=false;
            try{
                requireCurrent(original);view.requireProductSearchWorkflowSource();
                RuntimeFrame frame=new RuntimeFrame(grant,view);
                if(grant.proposal.hcsnRequest!=null)grant.proposal.hcsnRequest.afterProductCapture(view,frame);
                returned=true;return frame;
            }finally{if(!returned)view.close();}
        }
        public JSONObject diagnosePendingHome(ProductSearchWorkflow.Binding original,ProductSearchWorkflow.Frame source,
                long originalStartupDeadline)throws Exception{
            requireCurrent(original);RuntimeFrame actual=frame(source);actual.requireOpen();
            need(!diagnosticStarted,"HOME_DIAGNOSTIC_ONCE");diagnosticStarted=true;
            grant.requireUnclaimedHomeReadiness(actual.view,originalStartupDeadline);
            return GeneralAppVisualCapture.captureProductHomeDiagnostic(actual.view,grant,originalStartupDeadline);
        }
        public void publishClaim(ProductSearchWorkflow.Step step,ProductSearchWorkflow.Frame frame)throws Exception{
            RuntimeFrame actual=frame(frame);requireCurrent(step.binding());actual.requireOpen();
            need(step.source==actual,"CLAIM_SOURCE_CHANGED");step.requireCurrent();
            if(grant.proposal.hcsnRequest!=null)grant.proposal.hcsnRequest.beforeProductStep(step,actual.view,actual);
            need(grant.run.actions==step.ordinal-1&&grant.run.actions<grant.binding.maximumInputs
                    &&grant.run.actions<grant.binding.parentActionBudget,"PARENT_INPUT_BUDGET_OR_PRIOR_CLAIM");
            JSONObject proof=new JSONObject().put("schema","hepta.product-search-workflow-child-claim.v1")
                    .put("binding",grant.binding.evidence()).put("tool_workflow",step.evidence())
                    .put("source",frame.evidence()).put("dispatch_attempted",false)
                    .put("input_authority_granted",false).put("automatic_retry",false);
            MobiMindPrivateFiles.writeNew(new File(grant.resource.directory,"product-search-child-"+step.id+".claim.json"),
                    proof.toString().getBytes(StandardCharsets.UTF_8));
        }
        public ProductSearchWorkflow.Returned dispatch(ProductSearchWorkflow.Step step,ProductSearchWorkflow.Frame source)throws Exception{
            RuntimeFrame frame=frame(source);requireCurrent(step.binding());frame.requireOpen();
            Child child=new Child(grant,step,frame);
            ActionDecision action=step.initialBack()?ActionDecision.productSearchInitialBackChild(child,frame.id)
                    :ActionDecision.productSearchWorkflowChild(child,step.action,frame.id,step.node,step.label,step.value);
            child.bindAction(action);
            child.enterService(grant.run.task,grant.run.authorization.sha256,grant.proposal.modelRunId,frame.id);
            JSONObject receipt;
            try{receipt=frame.view.dispatch(action,grant.proposal.modelRunId);}
            catch(ProductSearchWorkflow.UnclaimedHomePreparationChanged|ProductSearchWorkflow.UnclaimedNormalSearchPreparationChanged rejected){
                if(grant.proposal.hcsnRequest!=null)grant.proposal.hcsnRequest.discardedProductStep(step,rejected);
                throw rejected;
            }
            child.requireDispatch(grant.run.task,grant.run.authorization.sha256,grant.proposal.modelRunId,action);
            ProductSearchWorkflow.validateReturned(step,receipt);
            // Actual returned history must validate before query progress consumes it.
            recordAccepted(grant.run.actionHistory,grant.run.product,step.ordinal,frame.view.evidence,
                    action,grant.proposal.modelRunId,receipt);
            if(grant.proposal.hcsnRequest!=null)grant.proposal.hcsnRequest.afterProductDispatch(step,receipt);
            return new ProductSearchWorkflow.Returned(step,receipt);
        }
        public JSONObject publishResultsStage(ProductSearchWorkflow.Binding original,
                ProductSearchWorkflow.Step submitted,JSONObject stage)throws Exception{
            need(original==grant.binding&&original.authority==grant&&submitted!=null
                    &&submitted.binding()==original&&Thread.currentThread()==grant.thread
                    &&"normal_search".equals(submitted.role)&&"click".equals(submitted.action),
                    "RESULTS_STAGE_ORIGINAL_CALLBACK");
            String[] fields={"schema","event","observed_elapsed_ms",
                    "submitted_elapsed_ms","ordinary_deadline_elapsed_ms","pending_deadline_elapsed_ms",
                    "workflow_deadline_elapsed_ms","task_deadline_elapsed_ms","accepted_child_inputs",
                    "capture_calls","last_observed_phase","normal_search_accepted","failure_kind",
                    "diagnostic_only","network_observed","grants_action_authority","grants_cleanup_authority"};
            need(stage!=null&&"hepta.product-results-stage.v1".equals(stage.getString("schema")),
                    "RESULTS_STAGE_FIXED_FIELDS");
            GeneralAppContract.keys(stage,fields);
            String event=stage.getString("event");
            need(("RESULTS_WAIT_ENTERED".equals(event)||"FAILURE_BEFORE_CLEANUP".equals(event))
                    &&resultsStageAttempts.add(event),"RESULTS_STAGE_ONCE");
            if("RESULTS_WAIT_ENTERED".equals(event))requireCurrent(original);
            // A failure record remains writable after action authority has retired,
            // exactly like the existing terminal. It grants no further read/input.
            long submittedAt=stage.getLong("submitted_elapsed_ms");
            need(submittedAt>=submitted.source.completed
                    &&submittedAt<=Long.MAX_VALUE-ProductSearchWorkflow.RESULTS_WAIT_MS
                    &&stage.getLong("observed_elapsed_ms")>=submittedAt
                    &&stage.getLong("workflow_deadline_elapsed_ms")==grant.workflow.deadline
                    &&stage.getLong("task_deadline_elapsed_ms")==original.workDeadline
                    &&stage.getLong("ordinary_deadline_elapsed_ms")==Math.min(grant.workflow.deadline,submittedAt+ProductSearchWorkflow.TRANSITION_MS)
                    &&stage.getLong("pending_deadline_elapsed_ms")==Math.min(grant.workflow.deadline,submittedAt+ProductSearchWorkflow.RESULTS_WAIT_MS)
                    &&Boolean.TRUE.equals(stage.get("normal_search_accepted"))
                    &&Boolean.TRUE.equals(stage.get("diagnostic_only"))
                    &&Boolean.FALSE.equals(stage.get("network_observed"))
                    &&Boolean.FALSE.equals(stage.get("grants_action_authority"))
                    &&Boolean.FALSE.equals(stage.get("grants_cleanup_authority")),
                    "RESULTS_STAGE_ORIGINAL_FACTS");
            String failure=stage.getString("failure_kind"),phase=stage.getString("last_observed_phase");
            need(("RESULTS_WAIT_ENTERED".equals(event)?"NONE".equals(failure):
                    "APP_REPORTED_DATA_ERROR".equals(failure)||"OTHER_WORKFLOW_FAILURE".equals(failure))
                    &&Arrays.asList("UNKNOWN","HOME","EDITOR","RESULTS","UNAVAILABLE","HOME_PENDING",
                        "RESULTS_ENTRY","RESULTS_PENDING","APP_DATA_ERROR").contains(phase),
                    "RESULTS_STAGE_ENUMS");
            int accepted=stage.getInt("accepted_child_inputs"),captures=stage.getInt("capture_calls");
            need(accepted>=2&&accepted<=original.maximumInputs&&captures>=1&&captures<=ProductSearchWorkflow.MAX_CAPTURES,
                    "RESULTS_STAGE_COUNTS");
            byte[] bytes=stage.toString().getBytes(StandardCharsets.UTF_8);
            need(bytes.length<=4096,"RESULTS_STAGE_SIZE");
            String basename="RESULTS_WAIT_ENTERED".equals(event)?
                    "product-search-stage-entered.json":"product-search-stage-failed.json";
            MobiMindPrivateFiles.writeNew(new File(grant.resource.directory,basename),bytes);
            return new JSONObject().put("event",event).put("status","PUBLISHED")
                    .put("file",basename).put("bytes",bytes.length).put("sha256",GeneralAppContract.sha(bytes))
                    .put("diagnostic_only",true).put("network_observed",false).put("grants_action_authority",false)
                    .put("facts",new JSONObject(stage.toString()));
        }
        public void publishTerminal(JSONObject value)throws Exception{
            // Stop/failure must remain recordable after action authority retires.
            // This is the original private resource directory, not a new session.
            need(value!=null&&grant.workflow.id.equals(value.optString("workflow_id")),"TERMINAL_IDENTITY");
            attachHomeIdentityRefusal(value,grant.homeIdentityRefusal);
            if(grant.proposal.hcsnRequest!=null)grant.proposal.hcsnRequest.productTerminal(value);
            MobiMindPrivateFiles.writeNew(grant.terminalFile,value.toString().getBytes(StandardCharsets.UTF_8));
        }
        private RuntimeFrame frame(ProductSearchWorkflow.Frame source){
            need(source instanceof RuntimeFrame,"RUNTIME_FRAME_REQUIRED");
            RuntimeFrame value=(RuntimeFrame)source;need(value.grant==grant,"FOREIGN_RUNTIME_FRAME");return value;
        }
    }

    private static final class RuntimeFrame extends ProductSearchWorkflow.Frame {
        final Grant grant;final GeneralAppObservation view;final JSONObject initialBackWindow;private boolean closed;
        RuntimeFrame(Grant grant,GeneralAppObservation view)throws Exception {
            this(grant,view,runtimeFields(grant,view));
        }
        private static ProductSearchFields runtimeFields(Grant grant,GeneralAppObservation view)throws Exception{
            ProductSearchFields fields=ProductSearchFields.inspect(view.evidence.getJSONArray("nodes"),view.graph.window.id,
                    Boolean.TRUE.equals(view.productResult.get("displayed_price_fact_verified"))
                            ||Boolean.TRUE.equals(view.productResult.get("search_result_fact_verified")));
            if(grant.run.productDetail.required()&&!Boolean.TRUE.equals(view.productResult.get("this_task_submitted_query_verified"))){
                ProductSearchFields prior=ProductSearchFields.existingResultsEntry(view.evidence.getJSONArray("nodes"),view.graph.window.id);
                if(prior!=null)return prior;
            }
            return fields;
        }
        private RuntimeFrame(Grant grant,GeneralAppObservation view,ProductSearchFields fields)throws Exception {
            this(grant,view,fields,fields.phase==ProductSearchWorkflow.Phase.UNAVAILABLE
                    &&grant.run.actions==0&&grant.run.consumedAttempts.isEmpty()
                    &&grant.binding.maximumInputs>=ProductSearchWorkflow.MAX_INPUTS_WITH_INITIAL_BACK
                    &&grant.run.gate.frame().allows("back")
                    &&Boolean.TRUE.equals(view.evidence.get("complete"))
                    &&Boolean.TRUE.equals(view.evidence.get("scoped_system_back_available"))&&view.evidence.isNull("back_node")
                    ?backWindow(grant,view.graph):null);
        }
        private RuntimeFrame(Grant grant,GeneralAppObservation view,ProductSearchFields fields,JSONObject initialBackWindow)throws Exception {
            super(grant.binding,view.id,view.graph.sha256,view.graph.window.set.sha256,view.graph.window.id,view.graph.window.task,
                    view.started,view.completed,fields.phase,fields.query,
                    Boolean.TRUE.equals(view.productResult.get("verified"))&&view.goalVerified
                            ||view.run.productDetail.required()&&Boolean.TRUE.equals(view.productResult.get("search_component_verified")),
                    Boolean.TRUE.equals(view.productResult.get("this_task_submitted_query_verified")),choices(grant,view,fields,initialBackWindow));
            this.grant=grant;this.view=view;this.initialBackWindow=initialBackWindow;
            need(view.run==grant.run&&view.graph.window.display==grant.binding.displayId,"FRAME_NOT_ORIGINAL_PRODUCT");
        }
        void requireOpen()throws Exception{need(!closed,"FRAME_CLOSED");grant.requireCurrent();view.requireProductSearchWorkflowSource();}
        public void close(){if(!closed){closed=true;view.close();}}
        private static List<ProductSearchWorkflow.Choice> choices(Grant grant,GeneralAppObservation view,ProductSearchFields fields,JSONObject initialBackWindow){
            List<ProductSearchWorkflow.Choice> result=new ArrayList<>();
            add(result,view,fields,fields.open,ProductSearchWorkflow.Role.OPEN_SEARCH,false);
            add(result,view,fields,fields.field,ProductSearchWorkflow.Role.QUERY_FIELD,true);
            add(result,view,fields,fields.normal,ProductSearchWorkflow.Role.NORMAL_SEARCH,false);
            if(fields.phase==ProductSearchWorkflow.Phase.UNAVAILABLE&&initialBackWindow!=null)
                result.add(new ProductSearchWorkflow.Choice(ProductSearchWorkflow.Role.INITIAL_SCOPED_BACK,null,null));
            return result;
        }
        private static void add(List<ProductSearchWorkflow.Choice> out,GeneralAppObservation view,ProductSearchFields fields,
                CtripFlightFields.Node node,ProductSearchWorkflow.Role role,boolean edit){
            if(node==null)return;
            need((edit?view.edits:view.clicks).containsKey(node.id),"MAPPED_ROLE_NOT_OFFERED");
            if(!edit)need("ordinary_local_navigation".equals(view.risks.get(node.id)),"ROLE_REQUIRES_HUMAN_CONFIRMATION");
            String label=view.labels.labels.get(node.id);need(label!=null,"ROLE_LABEL_MISSING");
            fields.requireRoleLabel(role,node.id,label);
            out.add(new ProductSearchWorkflow.Choice(role,node.id,label));
        }
    }

    private static JSONObject backWindow(Grant grant,GeneralAppObservation.Graph graph)throws Exception{
        grant.requireCurrent();
        need(graph!=null&&!graph.closed&&graph.run==grant.run&&graph.window.display==grant.binding.displayId,
                "INITIAL_BACK_LIVE_GRAPH");
        grant.resource.appDisplay(grant.binding.displayId);graph.requireWindowCurrent();
        android.hardware.display.DisplayManager manager=(android.hardware.display.DisplayManager)
                grant.run.service.getSystemService(android.content.Context.DISPLAY_SERVICE);
        android.view.Display actual=manager==null?null:manager.getDisplay(grant.binding.displayId);
        need(actual!=null&&actual.isValid()&&actual.getDisplayId()==grant.binding.displayId
                &&("hepta-bg-"+grant.binding.generation).equals(actual.getName()),"INITIAL_BACK_OWNED_DISPLAY");
        android.util.DisplayMetrics metrics=new android.util.DisplayMetrics();actual.getRealMetrics(metrics);
        JSONObject value=ProductSearchFields.initialBackWindow(graph.json(),graph.window.set.rows,graph.window.display,
                graph.window.id,graph.window.task,metrics.widthPixels,metrics.heightPixels,actual.getRotation());
        if(value==null&&grant.run.productDetail.required())
            value=GeneralAppProductDetail.initialDetailBackWindow(graph.json(),graph.window.set.rows,graph.window.display,
                    graph.window.id,graph.window.task,metrics.widthPixels,metrics.heightPixels,actual.getRotation());
        grant.requireCurrent();return value;
    }
    private static boolean sameBackWindow(JSONObject a,JSONObject b)throws Exception{
        if(a==null||b==null||!a.getString("schema").equals(b.getString("schema")))return false;
        if("hepta.product-initial-detail-back-window.v1".equals(a.getString("schema"))
                &&!a.getJSONObject("detail_facts").toString().equals(b.getJSONObject("detail_facts").toString()))return false;
        for(String k:new String[]{"display_id","width","height","rotation","window_id","task_id_android"})
            if(a.getInt(k)!=b.getInt(k))return false;
        return a.getJSONArray("bounds").toString().equals(b.getJSONArray("bounds").toString());
    }

    private static boolean initialBackDomain(String owner,JSONObject window){
        if("hepta.product-initial-back-window.v1".equals(window.optString("schema")))
            return Boolean.TRUE.equals(window.opt("complete_unlabelled_inset_window"));
        ProductRequest request=ProductRequest.parse(owner,ProductSearchWorkflow.PACKAGE);
        return request!=null&&request.detailRequired
                &&"hepta.product-initial-detail-back-window.v1".equals(window.optString("schema"))
                &&Boolean.TRUE.equals(window.opt("complete_native_detail_window"))
                &&Boolean.FALSE.equals(window.opt("requested_product_match_claimed"))
                &&window.opt("detail_facts") instanceof JSONObject;
    }
    static boolean initialDetailBackGraph(GeneralAppSession.Run run,JSONArray rows,int window)throws Exception{
        if(run==null||run.productSearchGrant==null||!run.productDetail.required()||run.productDetail.active())return false;
        Grant grant=run.productSearchGrant;
        if(!grant.entered||grant.retired||run.actions!=0||!run.consumedAttempts.isEmpty())return false;
        grant.requireCurrent();
        return GeneralAppProductDetail.initialDetail(rows,window)!=null;
    }
    /** Bounded diagnostic bytes only; cannot create a Grant, Child or input permit. */
    static JSONObject initialBackNodesEvidence(JSONArray nodes)throws Exception{
        need(nodes!=null,"INITIAL_BACK_FINAL_GRAPH_REQUIRED");
        String raw=nodes.toString();byte[] bytes=raw.getBytes(StandardCharsets.UTF_8);
        need(bytes.length<=65536,"INITIAL_BACK_FINAL_GRAPH_EVIDENCE_BOUND");
        return new JSONObject().put("nodes_original_utf8",raw).put("nodes_utf8_bytes",bytes.length)
                .put("nodes_sha256",ProductSearchWorkflow.hash(raw));
    }

    /** These serializers consume the live Step but grant no dispatch authority.
     * The Child calls them only after the complete live source/prepared/final guards. */
    private static JSONObject initialBackRecordSubject(ProductSearchWorkflow.Step step,String preparedGraph,String windowSet,
            JSONObject window,long originalActionDeadline,int priorClaims,int consumedAttempts)throws Exception{
        need(step!=null,"INITIAL_BACK_RECORD_STEP");step.requireEntered();
        JSONObject subject=step.evidence();
        need(step.initialBack()&&step.ordinal==1&&priorClaims==0&&consumedAttempts==0
                &&step.binding().maximumInputs>=ProductSearchWorkflow.MAX_INPUTS_WITH_INITIAL_BACK
                &&step.source.graphSha.equals(preparedGraph)&&step.source.windowSetSha.equals(windowSet)
                &&window!=null&&initialBackDomain(step.binding().owner,window)
                &&window.getInt("display_id")==step.binding().displayId&&window.getInt("window_id")==step.source.windowId
                &&window.getInt("task_id_android")==step.source.androidTaskId
                &&originalActionDeadline>step.source.completed
                &&originalActionDeadline<=subject.getLong("original_workflow_deadline")
                &&originalActionDeadline<=step.binding().workDeadline,"INITIAL_BACK_RECORD_BINDING_OR_BUDGET");
        return subject;
    }
    static JSONObject initialBackPreparedRecord(ProductSearchWorkflow.Step step,String preparedId,String preparedGraph,
            String windowSet,JSONObject window,long originalActionDeadline,int priorClaims,int consumedAttempts)throws Exception{
        JSONObject subject=initialBackRecordSubject(step,preparedGraph,windowSet,window,originalActionDeadline,priorClaims,consumedAttempts);
        need(preparedId!=null&&preparedId.matches("[0-9a-f]{32}")&&!step.source.id.equals(preparedId),"INITIAL_BACK_NEW_PREPARED_ID");
        return new JSONObject().put("schema","hepta.product-initial-scoped-back.v1")
                .put("workflow_id",subject.getString("workflow_id")).put("child_id",step.id)
                .put("source_observation_id",step.source.id).put("prepared_observation_id",preparedId)
                .put("source_graph_sha256",step.source.graphSha).put("prepared_graph_sha256",preparedGraph)
                .put("window_set_sha256",windowSet).put("window",window)
                .put("prior_action_claims",priorClaims).put("maximum_initial_scoped_back_inputs",1)
                .put("original_workflow_deadline",subject.getLong("original_workflow_deadline"))
                .put("original_action_deadline",originalActionDeadline).put("serialized_evidence_grants_authority",false);
    }
    static JSONObject initialBackFinalRecord(ProductSearchWorkflow.Step step,String preparedGraph,String finalGraph,
            String windowSet,JSONObject window,JSONArray nodes,JSONArray windows,long originalActionDeadline,
            int priorClaims,int consumedAttempts)throws Exception{
        JSONObject subject=initialBackRecordSubject(step,preparedGraph,windowSet,window,originalActionDeadline,priorClaims,consumedAttempts);
        need(preparedGraph.equals(finalGraph),"INITIAL_BACK_RECORD_FINAL_GRAPH");
        JSONObject checked=ProductSearchFields.initialBackWindow(nodes,windows,window.getInt("display_id"),window.getInt("window_id"),
                window.getInt("task_id_android"),window.getInt("width"),window.getInt("height"),window.getInt("rotation"));
        if("hepta.product-initial-detail-back-window.v1".equals(window.getString("schema")))
            checked=GeneralAppProductDetail.initialDetailBackWindow(nodes,windows,window.getInt("display_id"),window.getInt("window_id"),
                    window.getInt("task_id_android"),window.getInt("width"),window.getInt("height"),window.getInt("rotation"));
        need(sameBackWindow(window,checked),"INITIAL_BACK_RECORD_FINAL_NODES");
        JSONObject data=initialBackNodesEvidence(nodes);
        return new JSONObject().put("schema","hepta.product-initial-scoped-back-final.v1")
                .put("workflow_id",subject.getString("workflow_id")).put("child_id",step.id)
                .put("prepared_graph_sha256",preparedGraph).put("final_graph_sha256",finalGraph)
                .put("window_set_sha256",windowSet).put("window",window)
                .put("nodes_original_utf8",data.getString("nodes_original_utf8"))
                .put("nodes_utf8_bytes",data.getInt("nodes_utf8_bytes")).put("nodes_sha256",data.getString("nodes_sha256"))
                .put("original_workflow_deadline",subject.getLong("original_workflow_deadline"))
                .put("original_action_deadline",originalActionDeadline).put("serialized_evidence_grants_authority",false);
    }

    /** Exact in-process child. There is deliberately no JSON decoder or public constructor. */
    static final class Child implements ActionDecision.ToolChildOrigin {
        final Grant grant;final ProductSearchWorkflow.Step step;final RuntimeFrame frame;
        private ActionDecision action;private boolean entered;
        private Child(Grant grant,ProductSearchWorkflow.Step step,RuntimeFrame frame){
            need(step.binding()==grant.binding&&step.source==frame&&frame.grant==grant,"CHILD_BINDING");
            this.grant=grant;this.step=step;this.frame=frame;
        }
        private void bindAction(ActionDecision action){
            need(this.action==null&&action!=null&&action.toolChildOrigin==this
                    &&action.action.equals(step.action)&&Objects.equals(action.nodeId,step.node)
                    &&Objects.equals(action.nodeLabel,step.label)&&Objects.equals(action.text,step.value)
                    &&action.observationId.equals(frame.id)&&action.packageName.equals(ProductSearchWorkflow.PACKAGE),
                    "CHILD_ACTION_CHANGED");
            this.action=action;
        }
        public synchronized void enterService(String task,String authorizationSha,String run,String observation){
            try{
                need(!entered&&action!=null&&grant.run.task.equals(task)&&grant.run.authorization.sha256.equals(authorizationSha)
                        &&grant.binding.modelRun.equals(run)&&frame.id.equals(observation),"CHILD_SERVICE_REPLAY_OR_FOREIGN");
                frame.requireOpen();step.enter(frame);entered=true;
            }catch(Exception failure){throw new IllegalStateException("PRODUCT_SEARCH_TOOL_CHILD_ENTRY_REFUSED",failure);}
        }
        public synchronized void requireDispatch(String task,String authorizationSha,String run,ActionDecision actual){
            try{
                need(entered&&actual==action&&actual.toolChildOrigin==this&&grant.run.task.equals(task)
                        &&grant.run.authorization.sha256.equals(authorizationSha)&&grant.binding.modelRun.equals(run),
                        "CHILD_DISPATCH_FOREIGN");
                frame.requireOpen();step.requireEntered();
            }catch(Exception failure){throw new IllegalStateException("PRODUCT_SEARCH_TOOL_CHILD_DISPATCH_REFUSED",failure);}
        }
        boolean initialBack(){return step.initialBack()&&step.ordinal==1&&frame.phase==ProductSearchWorkflow.Phase.UNAVAILABLE;}
        long initialBackDeadline(long original)throws Exception{
            requireObservation(frame.view,action,grant.binding.modelRun);
            need(initialBack(),"INITIAL_BACK_CHILD_REQUIRED");
            return Math.min(original,grant.workflow.deadline);
        }
        private JSONObject requireInitialBackView(GeneralAppObservation current)throws Exception{
            requireObservation(frame.view,action,grant.binding.modelRun);
            need(initialBack()&&frame.initialBackWindow!=null&&grant.run.actions==0&&grant.run.consumedAttempts.isEmpty()
                    &&grant.binding.maximumInputs>=ProductSearchWorkflow.MAX_INPUTS_WITH_INITIAL_BACK
                    &&grant.run.gate.frame().allows("back")&&current!=null&&current.run==grant.run
                    &&Boolean.TRUE.equals(current.evidence.get("complete"))
                    &&Boolean.TRUE.equals(current.evidence.get("scoped_system_back_available"))&&current.evidence.isNull("back_node")
                    &&frame.view.graph.sha256.equals(current.graph.sha256)&&frame.view.graph.window.same(current.graph.window)
                    &&frame.view.after.taskTokenId.equals(current.after.taskTokenId)
                    &&frame.view.after.parentTaskId==current.after.parentTaskId,"INITIAL_BACK_ORIGINAL_WINDOW");
            current.requireProductSearchWorkflowSource();
            JSONObject actual=backWindow(grant,current.graph);
            need(sameBackWindow(frame.initialBackWindow,actual),"INITIAL_BACK_WINDOW_OR_GEOMETRY_CHANGED");return actual;
        }
        JSONObject initialBackEvidence(GeneralAppObservation current,long originalActionDeadline)throws Exception{
            JSONObject actual=requireInitialBackView(current);
            return initialBackPreparedRecord(step,current.id,current.graph.sha256,current.graph.window.set.sha256,actual,
                    originalActionDeadline,grant.run.actions,grant.run.consumedAttempts.size());
        }
        JSONObject initialBackFinalEvidence(GeneralAppObservation prepared,GeneralAppObservation.Graph current,long originalActionDeadline)throws Exception{
            JSONObject original=requireInitialBackView(prepared);
            need(current!=null&&current!=prepared.graph&&!current.closed&&current.run==grant.run
                    &&prepared.graph.sha256.equals(current.sha256)&&prepared.graph.window.same(current.window),
                    "INITIAL_BACK_FINAL_COMPLETE_GRAPH_CHANGED");
            JSONObject actual=backWindow(grant,current);
            need(sameBackWindow(original,actual),"INITIAL_BACK_FINAL_WINDOW_OR_GEOMETRY_CHANGED");
            return initialBackFinalRecord(step,prepared.graph.sha256,current.sha256,current.window.set.sha256,actual,
                    current.json(),current.window.set.rows,originalActionDeadline,grant.run.actions,grant.run.consumedAttempts.size());
        }
        public Map<String,Object> evidence(){
            try{JSONObject object=step.evidence();Map<String,Object> result=new LinkedHashMap<>();
                for(Iterator<String> keys=object.keys();keys.hasNext();){String key=keys.next();Object value=object.get(key);
                    result.put(key,value==JSONObject.NULL?null:value);}return Collections.unmodifiableMap(result);}
            catch(Exception error){throw new IllegalStateException("PRODUCT_SEARCH_TOOL_CHILD_EVIDENCE",error);}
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
    /** Consumes already-returned facts only; no action/lease authority. */
    static void recordAccepted(GeneralAppActionHistory actionHistory,GeneralAppProductQuery.Progress product,
            int ordinal,JSONObject source,ActionDecision action,String modelRun,JSONObject receipt)throws Exception{
        actionHistory.record(ordinal,source,action,modelRun,receipt);
        product.accepted(source,receipt,action.text);
    }
    /** No model JSON activates this role. Only the retained, entered live
     * Grant may classify one exact homepage entry during this workflow. */
    static ProductSearchFields currentHomeFields(GeneralAppSession.Run run,JSONArray rows,int window)throws Exception{
        if(run==null||run.productSearchGrant==null)return null;
        Grant grant=run.productSearchGrant;
        if(!grant.entered||grant.retired)return null;
        grant.requireCurrent();
        ProductSearchFields fields=ProductSearchFields.inspect(rows,window,false);
        if(fields.phase==ProductSearchWorkflow.Phase.HOME)return fields;
        return run.productDetail.required()?ProductSearchFields.existingResultsEntry(rows,window):null;
    }
    static void requireHomeChild(GeneralAppObservation source,ActionDecision action,String modelRun){
        need(action.toolChildOrigin instanceof Child,"HOME_ORIGINAL_CHILD_REQUIRED");
        Child child=(Child)action.toolChildOrigin;child.requireObservation(source,action,modelRun);
        need("open_search".equals(child.step.role)&&"click".equals(action.action)
                &&(child.frame.phase==ProductSearchWorkflow.Phase.HOME
                    ||child.frame.phase==ProductSearchWorkflow.Phase.RESULTS_ENTRY&&source.run.productDetail.required()
                        &&source.evidence.optJSONObject("product_home_entry")!=null
                        &&"hepta.product-existing-results-entry.v1".equals(source.evidence.optJSONObject("product_home_entry").optString("schema"))),"HOME_OPEN_CHILD_ONLY");
    }
    static long homePreparationDeadline(GeneralAppObservation source,ActionDecision action,String modelRun,long proposed)throws Exception{
        requireHomeChild(source,action,modelRun);
        return ((Child)action.toolChildOrigin).step.homePreparationDeadline(proposed);
    }

    static long normalSearchPreparationDeadline(GeneralAppObservation source,ActionDecision action,
            String modelRun,long proposed)throws Exception{
        if(!(action.toolChildOrigin instanceof Child))return proposed;
        Child child=(Child)action.toolChildOrigin;
        if(!"normal_search".equals(child.step.role))return proposed;
        child.requireObservation(source,action,modelRun);
        return child.step.normalSearchPreparationDeadline(proposed);
    }
    /** Reached only from the actual toolbar refusal, before any General attempt/DispatchClaim. */
    static ProductSearchWorkflow.UnclaimedNormalSearchPreparationChanged normalSearchChangedBeforeClaim(
            GeneralAppObservation source,ActionDecision action,String modelRun,GeneralAppObservation rejected,
            String selected,long began,long deadline,GeneralAppProductQuery.InputChanged failure)throws Exception{
        need(action.toolChildOrigin instanceof Child,"NORMAL_SEARCH_ORIGINAL_CHILD_REQUIRED");
        Child child=(Child)action.toolChildOrigin;child.requireObservation(source,action,modelRun);
        Grant grant=child.grant;
        need("normal_search".equals(child.step.role)&&"click".equals(action.action)
                &&child.frame.phase==ProductSearchWorkflow.Phase.EDITOR
                &&source!=rejected&&rejected!=null&&rejected.run==grant.run&&failure.normalSearchTopologyChange(),
                "NORMAL_SEARCH_EXACT_PRECLAIM_REJECTION");
        grant.requireCurrent();source.requireProductSearchWorkflowSource();rejected.requireProductSearchWorkflowSource();
        need(source.graph.window.same(rejected.graph.window)
                &&source.graph.window.set.sha256.equals(rejected.graph.window.set.sha256)
                &&source.after.taskTokenId.equals(rejected.after.taskTokenId)
                &&source.after.parentTaskId==rejected.after.parentTaskId,"NORMAL_SEARCH_OWNED_WINDOW_UNCHANGED");
        long now=SystemClock.elapsedRealtime();
        JSONObject toolbar=failure.consumeNormalSearchChange(grant.run.product,source.evidence,rejected.evidence,
                action.action,action.nodeId,selected,now);
        ProductSearchWorkflow.UnclaimedNormalSearchPreparationChanged witness=child.step.normalSearchChangedBeforeClaim(
                rejected.id,rejected.graph.sha256,rejected.graph.window.set.sha256,
                rejected.started,rejected.completed,began,deadline,now,grant.run.actions,grant.run.consumedAttempts,toolbar);
        MobiMindPrivateFiles.writeNew(new File(grant.resource.directory,"product-search-child-"+child.step.id+".preclaim.json"),
                witness.evidence().toString().getBytes(StandardCharsets.UTF_8));
        return witness;
    }

    /** Retains only the actual first Child and already-written failed intent.
     * This object is not created by model JSON, stored IDs or a successful input. */
    static final class UnclaimedFinalRead {
        private final GeneralAppObservation source,prepared;
        private final ActionDecision action;private final String modelRun,record;
        private final Child child;private final Thread thread;
        private final long began,deadline;
        private final GeneralAppObservation.StaleFrame failure;
        private boolean used;
        private UnclaimedFinalRead(GeneralAppObservation source,ActionDecision action,String modelRun,
                GeneralAppObservation prepared,long began,long deadline,GeneralAppObservation.StaleFrame failure,
                JSONObject record){
            this.source=source;this.action=action;this.modelRun=modelRun;this.prepared=prepared;
            this.began=began;this.deadline=deadline;this.failure=failure;this.record=record.toString();
            this.child=(Child)action.toolChildOrigin;this.thread=Thread.currentThread();
        }
        private void require(GeneralAppObservation source,ActionDecision action,String modelRun,
                long began,long deadline,GeneralAppObservation.StaleFrame failure)throws Exception{
            need(!used&&Thread.currentThread()==thread&&this.source==source&&this.action==action
                    &&this.modelRun.equals(modelRun)&&this.began==began&&this.deadline==deadline
                    &&this.failure==failure&&action.toolChildOrigin==child,"FINAL_UNCLAIMED_LIVE_CUSTODY");
            requireHomeChild(source,action,modelRun);child.grant.requireCurrent();
            source.requireProductSearchWorkflowSource();prepared.requireProductSearchWorkflowSource();
            need(source.run==prepared.run&&source.run.resource==prepared.run.resource
                    &&SystemClock.elapsedRealtime()<deadline,"FINAL_UNCLAIMED_NO_ACTION_OR_RENEWAL");
            requireUnclaimedHomeInputPrefix(child,failure);
        }
    }
    /** Called after writeNew(attempt.result) returned, while DispatchClaim is null. */
    static UnclaimedFinalRead unclaimedFinalRead(GeneralAppObservation source,ActionDecision action,String modelRun,
            GeneralAppObservation prepared,long began,long deadline,String attempt,byte[] claimBytes,byte[] resultBytes,
            GeneralAppObservation.StaleFrame failure)throws Exception{
        requireHomeChild(source,action,modelRun);Child child=(Child)action.toolChildOrigin;
        child.grant.requireCurrent();
        need(source!=prepared&&source.run==prepared.run&&source.run.resource==prepared.run.resource,
                "FINAL_UNCLAIMED_FIRST_HOME_ONLY");
        requireUnclaimedHomeInputPrefix(child,failure);
        source.requireProductSearchWorkflowSource();prepared.requireProductSearchWorkflowSource();
        need(GeneralAppObservation.targetStateChangedStale(failure)
                ||GeneralAppObservation.targetSubtreeIdentityChangedStale(failure),"FINAL_UNCLAIMED_TYPED_CAUSE");
        JSONObject record=unclaimedFinalReadRecord(child.step.binding().evidence(),child.step.evidence(),
                source.evidence,prepared.evidence,attempt,claimBytes,resultBytes,began,deadline,failure.getMessage());
        UnclaimedFinalRead result=new UnclaimedFinalRead(source,action,modelRun,prepared,began,deadline,failure,record);
        result.require(source,action,modelRun,began,deadline,failure);return result;
    }
    private static void requireUnclaimedHomeInputPrefix(Child child,GeneralAppObservation.StaleFrame failure)throws Exception{
        String prior=child.step.requireUnclaimedHomeInputPrefix(child.grant.run.actions,child.grant.run.consumedAttempts);
        need(prior==null||GeneralAppObservation.targetStateChangedStale(failure),"INITIAL_BACK_FINAL_TARGET_STATE_ONLY");
    }
    /** Pure verification of already-returned bytes, not an input capability. */
    static JSONObject unclaimedFinalReadRecord(JSONObject binding,JSONObject child,JSONObject source,JSONObject prepared,
            String attempt,byte[] claimBytes,byte[] resultBytes,long began,long deadline,String refusal)throws Exception{
        need(attempt!=null&&attempt.matches("[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
                &&claimBytes!=null&&resultBytes!=null&&claimBytes.length>0&&resultBytes.length>0
                &&claimBytes.length<=262144&&resultBytes.length<=262144,"FINAL_UNCLAIMED_RECORD_BOUND");
        need("GENERAL_APP_ACTION_AFTER_INTENT_GENERAL_APP_AX_CONTINUITY_TARGET_STATE_CHANGED".equals(refusal)
                ||"GENERAL_APP_ACTION_AFTER_INTENT_GENERAL_APP_AX_CONTINUITY_TARGET_SUBTREE_IDENTITY_CHANGED".equals(refusal),
                "FINAL_UNCLAIMED_EXACT_REFUSAL");
        JSONObject claim=new JSONObject(new String(claimBytes,StandardCharsets.UTF_8));
        JSONObject result=new JSONObject(new String(resultBytes,StandardCharsets.UTF_8));
        for(Iterator<String> keys=claim.keys();keys.hasNext();){String key=keys.next();
            need(result.has(key)&&sameUnclaimedJson(claim.get(key),result.get(key)),"FINAL_UNCLAIMED_RESULT_CHANGED_INTENT");}
        for(JSONObject row:new JSONObject[]{claim,result}){
            need("hepta.general-app-action-attempt.v1".equals(row.getString("schema"))
                    &&attempt.equals(row.getString("attempt_id"))&&"click".equals(row.getString("action"))
                    &&"tool_workflow".equals(row.getString("actor_kind"))&&Boolean.FALSE.equals(row.get("model_issued"))
                    &&Boolean.FALSE.equals(row.get("dispatch_attempted"))&&row.isNull("accepted")
                    &&Boolean.FALSE.equals(row.get("physical_input"))&&Boolean.FALSE.equals(row.get("requires_human_confirmation"))
                    &&row.isNull("confirmation_nonce")&&unclaimedLong(row,"text_utf8_bytes")==0
                    &&row.isNull("text_sha256")&&!row.has("input_route"),"FINAL_UNCLAIMED_NO_INPUT");
            for(String key:new String[]{"task_id","generation","owner_sha256","authorization_sha256","target_sha256"})
                need(binding.getString(key).equals(row.getString(key)),"FINAL_UNCLAIMED_BINDING");
            need(binding.getString("parent_model_run_id").equals(row.getString("model_run_id"))
                    &&binding.getString("parent_model_run_id").equals(row.getString("parent_model_run_id"))
                    &&sameUnclaimedJson(child,row.getJSONObject("tool_workflow")),"FINAL_UNCLAIMED_CHILD");
            need(source.getString("observation_id").equals(row.getString("observation_id"))
                    &&prepared.getString("observation_id").equals(row.getString("fresh_observation_id"))
                    &&source.getString("graph_sha256").equals(row.getString("source_graph_sha256"))
                    &&prepared.getString("graph_sha256").equals(row.getString("graph_sha256"))
                    &&source.getString("window_set_sha256").equals(row.getString("source_window_set_sha256"))
                    &&"same_live_ax_identity_and_subtree".equals(row.getString("target_continuity")),"FINAL_UNCLAIMED_SOURCE_PREPARATION");
            for(String key:new String[]{"display_id","window_id","task_id_android"})
                need(unclaimedLong(source,key)==unclaimedLong(prepared,key)
                        &&unclaimedLong(prepared,key)==unclaimedLong(row,key),"FINAL_UNCLAIMED_OWNED_WINDOW");
        }
        need(!claim.has("error")&&!claim.has("finished_elapsed_ms")&&!claim.has("final_input_read")
                &&refusal.equals(result.getString("error")),"FINAL_UNCLAIMED_FAILED_RETURN_ONLY");
        JSONObject last=result.getJSONObject("final_input_read");
        need("hepta.general-app-final-input-read.v1".equals(last.getString("schema"))
                &&Boolean.FALSE.equals(last.get("complete"))&&Boolean.FALSE.equals(last.get("proof_renewed"))
                &&Boolean.FALSE.equals(last.get("input_or_model_replayed"))
                &&Boolean.FALSE.equals(last.get("complete_graph_equality_required"))
                &&"same_live_ax_identity_and_subtree".equals(last.getString("target_continuity"))
                &&prepared.getString("graph_sha256").equals(last.getString("expected_graph_sha256"))
                &&prepared.getString("window_set_sha256").equals(last.getString("expected_window_set_sha256"))
                &&claim.getString("node_id").equals(last.getString("prepared_node_id")),"FINAL_UNCLAIMED_ORIGINAL_FINAL_READ");
        long start=unclaimedLong(last,"started_elapsed_ms"),end=unclaimedLong(last,"finished_elapsed_ms");
        long readLimit=unclaimedLong(last,"read_deadline_elapsed_ms"),finished=unclaimedLong(result,"finished_elapsed_ms");
        need(unclaimedLong(source,"finished_elapsed_ms")<=began&&began<=unclaimedLong(prepared,"started_elapsed_ms")
                &&unclaimedLong(prepared,"finished_elapsed_ms")<=start&&start<=end&&end<=finished
                &&finished<readLimit&&readLimit<=deadline&&end-start<=2500
                &&unclaimedLong(last,"original_observation_finished_elapsed_ms")==unclaimedLong(prepared,"finished_elapsed_ms")
                &&unclaimedLong(last,"original_preparation_deadline_elapsed_ms")==deadline,
                "FINAL_UNCLAIMED_ORIGINAL_CLOCKS");
        JSONArray passes=last.getJSONArray("product_final_ax_passes");int count=passes.length();
        need((count==1||count==2)&&unclaimedLong(last,"graph_reads")==count
                &&unclaimedLong(last,"maximum_complete_reads")==2
                &&unclaimedLong(last,"original_started_elapsed_ms")==start
                &&unclaimedLong(last,"original_deadline_elapsed_ms")==readLimit
                &&Boolean.FALSE.equals(last.get("original_deadlines_extended"))
                &&Boolean.FALSE.equals(last.get("grants_action_authority")),"FINAL_UNCLAIMED_BOUNDED_FINAL_READ");
        JSONObject pass=passes.getJSONObject(count-1);
        need(unclaimedLong(pass,"ordinal")==count&&Boolean.TRUE.equals(pass.get("complete_graph"))
                &&Boolean.FALSE.equals(pass.get("target_and_path_verified"))&&Boolean.FALSE.equals(pass.get("retained"))
                &&Boolean.TRUE.equals(pass.get("returned_graph_closed"))&&"target_and_path".equals(pass.getString("phase"))
                &&refusal.equals(pass.getString("failure_code"))
                &&start<=unclaimedLong(pass,"started_elapsed_ms")
                &&unclaimedLong(pass,"started_elapsed_ms")<=unclaimedLong(pass,"graph_finished_elapsed_ms")
                &&unclaimedLong(pass,"graph_finished_elapsed_ms")<=unclaimedLong(pass,"finished_elapsed_ms")
                &&unclaimedLong(pass,"finished_elapsed_ms")<=end,"FINAL_UNCLAIMED_COMPLETE_REJECTED_READ");
        return new JSONObject().put("schema","hepta.product-home-unclaimed-final-read.v1")
                .put("attempt_id",attempt).put("prepared_observation_id",prepared.getString("observation_id"))
                .put("claim_name","attempt-"+attempt+".claim.json").put("claim_bytes",claimBytes.length)
                .put("claim_sha256",GeneralAppContract.sha(claimBytes))
                .put("result_name","attempt-"+attempt+".result.json").put("result_bytes",resultBytes.length)
                .put("result_sha256",GeneralAppContract.sha(resultBytes)).put("refusal_code",refusal)
                .put("original_preparation_started_elapsed_ms",began).put("original_preparation_deadline_elapsed_ms",deadline)
                .put("final_read_started_elapsed_ms",start).put("final_read_finished_elapsed_ms",end)
                .put("final_read_deadline_elapsed_ms",readLimit).put("attempt_finished_elapsed_ms",finished)
                .put("durable_intent_written",true).put("failed_result_written",true)
                .put("dispatch_claim_issued",false).put("platform_input_attempted",false)
                .put("input_replayed",false).put("original_deadlines_extended",false).put("grants_action_authority",false);
    }
    private static long unclaimedLong(JSONObject row,String key)throws Exception{
        Object value=row.get(key);need(value instanceof Integer||value instanceof Long,"FINAL_UNCLAIMED_INTEGER");
        return ((Number)value).longValue();
    }
    private static boolean sameUnclaimedJson(Object a,Object b)throws Exception{
        if(a instanceof JSONObject&&b instanceof JSONObject){JSONObject x=(JSONObject)a,y=(JSONObject)b;
            if(x.length()!=y.length())return false;
            for(Iterator<String> keys=x.keys();keys.hasNext();){String key=keys.next();if(!y.has(key)||!sameUnclaimedJson(x.get(key),y.get(key)))return false;}return true;}
        if(a instanceof JSONArray&&b instanceof JSONArray){JSONArray x=(JSONArray)a,y=(JSONArray)b;
            if(x.length()!=y.length())return false;for(int i=0;i<x.length();i++)if(!sameUnclaimedJson(x.get(i),y.get(i)))return false;return true;}
        if(a instanceof Integer||a instanceof Long)
            return (b instanceof Integer||b instanceof Long)&&((Number)a).longValue()==((Number)b).longValue();
        return a.equals(b);
    }

    /** Called only by Observation's private live-comparator classification,
     * before its attempt UUID/claim block. The old Child is retired first.
     * Rebuilt homepage hints require their own closed, complete-graph proof. */
    static ProductSearchWorkflow.UnclaimedHomePreparationChanged homeChangedBeforeClaim(GeneralAppObservation source,
            ActionDecision action,String modelRun,GeneralAppObservation rejected,long began,long deadline,
            GeneralAppObservation.StaleFrame failure)throws Exception{
        return homeChangedBeforeClaim(source,action,modelRun,rejected,began,deadline,failure,null);
    }
    static ProductSearchWorkflow.UnclaimedHomePreparationChanged homeChangedAfterUnclaimedFinalRead(
            GeneralAppObservation source,ActionDecision action,String modelRun,GeneralAppObservation rejected,
            long began,long deadline,GeneralAppObservation.StaleFrame failure,UnclaimedFinalRead intent)throws Exception{
        need(intent!=null,"FINAL_UNCLAIMED_LIVE_INTENT_REQUIRED");
        intent.require(source,action,modelRun,began,deadline,failure);
        return homeChangedBeforeClaim(source,action,modelRun,rejected,began,deadline,failure,intent);
    }
    private static ProductSearchWorkflow.UnclaimedHomePreparationChanged homeChangedBeforeClaim(
            GeneralAppObservation source,ActionDecision action,String modelRun,GeneralAppObservation rejected,
            long began,long deadline,GeneralAppObservation.StaleFrame failure,UnclaimedFinalRead intent)throws Exception{
        requireHomeChild(source,action,modelRun);Child child=(Child)action.toolChildOrigin;
        Grant grant=child.grant;
        boolean hintRebuilt=GeneralAppObservation.targetSubtreeIdentityChangedStale(failure);
        need((GeneralAppObservation.targetStateChangedStale(failure)||hintRebuilt)
                &&rejected!=null&&rejected!=source&&rejected.run==grant.run,
                "EXACT_UNCLAIMED_HOME_REJECTION");
        if(intent==null)need(grant.run.actions==0&&grant.run.consumedAttempts.isEmpty()
                &&child.step.ordinal==1&&!child.step.initialBack(),"EXACT_UNCLAIMED_HOME_REJECTION");
        else requireUnclaimedHomeInputPrefix(child,failure);
        grant.requireCurrent();source.requireProductSearchWorkflowSource();rejected.requireProductSearchWorkflowSource();
        need(source.graph.window.same(rejected.graph.window)
                &&source.graph.window.set.sha256.equals(rejected.graph.window.set.sha256)
                &&source.after.taskTokenId.equals(rejected.after.taskTokenId)
                &&source.after.parentTaskId==rejected.after.parentTaskId,"PRECLAIM_HOME_OWNED_WINDOW_UNCHANGED");
        ProductSearchFields before=ProductSearchFields.inspect(source.graph.json(),source.graph.window.id,false);
        ProductSearchFields after=ProductSearchFields.inspect(rejected.graph.json(),rejected.graph.window.id,false);
        need(before.phase==ProductSearchWorkflow.Phase.HOME&&after.phase==before.phase
                &&before.open.id.equals(child.step.node)&&before.open.path.equals(after.open.path)
                &&before.open.id.equals(after.open.id)
                &&(!before.sameHome(after)||(hintRebuilt&&intent==null)),
                "TWO_COMPLETE_PINNED_HOME_GROUPS_REQUIRED");
        // The stale content is never dispatched. Original live identities of
        // the whole selected subtree and ordered ancestors must still exist.
        Map<String,Object> originalIdentities=new LinkedHashMap<>(),rejectedIdentities=new LinkedHashMap<>();
        for(GeneralAppObservation.Node n:source.graph.nodes.values())
            need(originalIdentities.put(n.path,n.handle)==null,"PRECLAIM_HOME_AMBIGUOUS_PATH");
        for(GeneralAppObservation.Node n:rejected.graph.nodes.values())
            need(rejectedIdentities.put(n.path,n.handle)==null,"PRECLAIM_HOME_AMBIGUOUS_PATH");
        if(hintRebuilt){
            if(intent!=null)requireHomeHintRebuildRows(source.graph.json(),rejected.graph.json(),source.graph.window.id,before.open.path);
            try{
                if(intent==null)requireHomeHintPreclaimReobservation(source.graph.json(),rejected.graph.json(),
                        source.graph.window.id,before.open.path,originalIdentities,rejectedIdentities);
                else requireHomeHintRebuildIdentities(originalIdentities,rejectedIdentities,before.open.path);
            }
            catch(IllegalStateException refusal){
                recordHomeIdentityRefusal(grant,child,source,rejected,originalIdentities,rejectedIdentities,
                        before.open.path,began,deadline,refusal);
                throw refusal;
            }
        }else requireHomeReobservationIdentities(originalIdentities,rejectedIdentities,before.open.path);
        long now=SystemClock.elapsedRealtime();
        ProductSearchWorkflow.UnclaimedHomePreparationChanged witness=intent!=null
                ?child.step.changedFinalReadAfterInputPrefix(rejected.id,rejected.graph.sha256,rejected.graph.window.set.sha256,
                    rejected.started,rejected.completed,began,deadline,now,grant.run.actions,grant.run.consumedAttempts,
                    hintRebuilt?"target_hint_subtree_rebuilt":"target_subtree_state_changed",new JSONObject(intent.record))
                :hintRebuilt?child.step.changedHintSubtreeBeforeClaim(rejected.id,rejected.graph.sha256,
                    rejected.graph.window.set.sha256,rejected.started,rejected.completed,began,deadline,now,
                    grant.run.actions,grant.run.consumedAttempts.size())
                :child.step.changedBeforeClaim(rejected.id,rejected.graph.sha256,
                    rejected.graph.window.set.sha256,rejected.started,rejected.completed,began,deadline,now,
                    grant.run.actions,grant.run.consumedAttempts.size());
        MobiMindPrivateFiles.writeNew(new File(grant.resource.directory,"product-search-child-"+child.step.id+".preclaim.json"),
                witness.evidence().toString().getBytes(StandardCharsets.UTF_8));
        if(intent!=null)intent.used=true;
        return witness;
    }

    /** Keep two copies in the existing General terminal comfortably below
     * its unchanged 262144-byte reader cap. No input outcome is changed. */
    static void attachHomeIdentityRefusal(JSONObject terminal,JSONObject diagnostic)throws Exception{
        if(diagnostic==null)return;
        int originalBytes=terminal.toString().getBytes(StandardCharsets.UTF_8).length;
        int diagnosticBytes=diagnostic.toString().getBytes(StandardCharsets.UTF_8).length;
        JSONObject selected=diagnostic;
        if(diagnosticBytes>49152||originalBytes+diagnosticBytes+32>65536)
            selected=new JSONObject().put("schema","hepta.product-home-live-identity-refusal.v1")
                    .put("refusal_code","PRODUCT_SEARCH_TOOL_HINT_REBUILD_NON_HINT_IDENTITY_CHANGED")
                    .put("complete",false).put("diagnostic_error_class","RecordBudgetExceeded")
                    .put("grants_action_authority",false).put("input_or_model_replayed",false)
                    .put("original_deadlines_extended",false).put("business_success_claimed",false)
                    .put("node_identity_material_exported",false);
        if(originalBytes+selected.toString().getBytes(StandardCharsets.UTF_8).length+32<=65536)
            terminal.put("home_identity_refusal",selected);
    }

    /** Invoked only after the unchanged identity guard has already rejected.
     * Reads retained in-memory objects only; no refresh, capture, input, claim,
     * reobservation witness or deadline extension can be obtained here. */
    private static void recordHomeIdentityRefusal(Grant grant,Child child,
            GeneralAppObservation source,GeneralAppObservation rejected,
            Map<String,Object> original,Map<String,Object> current,String targetPath,
            long began,long deadline,IllegalStateException refusal){
        if(!"PRODUCT_SEARCH_TOOL_HINT_REBUILD_NON_HINT_IDENTITY_CHANGED".equals(refusal.getMessage()))return;
        try{
            JSONObject value=homeIdentityRefusalDiagnostic(original,current,source.graph.json(),rejected.graph.json(),
                    targetPath,source.graph.closed,rejected.graph.closed,
                    source.graph.window.root!=null,rejected.graph.window.root!=null,
                    source.graph.window.info!=null,rejected.graph.window.info!=null,
                    began,deadline,SystemClock.elapsedRealtime());
            value.put("binding",grant.binding.evidence()).put("child",child.step.evidence())
                    .put("source_observation_id",source.id).put("current_observation_id",rejected.id)
                    .put("source_graph_sha256",source.graph.sha256).put("current_graph_sha256",rejected.graph.sha256)
                    .put("window_set_sha256",source.graph.window.set.sha256)
                    .put("window_id",source.graph.window.id).put("task_id_android",source.graph.window.task)
                    .put("source_started_elapsed_ms",source.started).put("source_finished_elapsed_ms",source.completed)
                    .put("current_started_elapsed_ms",rejected.started).put("current_finished_elapsed_ms",rejected.completed)
                    .put("action_claims_observed",grant.run.actions)
                    .put("consumed_attempts_observed",grant.run.consumedAttempts.size());
            need(value.toString().getBytes(StandardCharsets.UTF_8).length<=49152,"IDENTITY_REFUSAL_DIAGNOSTIC_BOUND");
            grant.homeIdentityRefusal=value;
        }catch(Exception diagnosticFailure){
            // Recording availability cannot replace the original rejection.
            try{grant.homeIdentityRefusal=new JSONObject()
                    .put("schema","hepta.product-home-live-identity-refusal.v1")
                    .put("refusal_code","PRODUCT_SEARCH_TOOL_HINT_REBUILD_NON_HINT_IDENTITY_CHANGED")
                    .put("complete",false).put("diagnostic_error_class",diagnosticFailure.getClass().getSimpleName())
                    .put("grants_action_authority",false).put("input_or_model_replayed",false)
                    .put("original_deadlines_extended",false).put("business_success_claimed",false)
                    .put("node_identity_material_exported",false);
            }catch(Exception ignored){/* the original refusal still propagates unchanged */}
        }
    }

    /** Pure serializer for complete failed comparisons. Handles never leave
     * this method: only equals() results, graph custody flags and UI roles do.
     * HOST carriers can exercise serialization, not Android handle authority. */
    static JSONObject homeIdentityRefusalDiagnostic(Map<String,Object> original,Map<String,Object> current,
            JSONArray sourceRows,JSONArray currentRows,String targetPath,
            boolean sourceClosed,boolean currentClosed,boolean sourceRootHeld,boolean currentRootHeld,
            boolean sourceWindowHeld,boolean currentWindowHeld,long began,long deadline,long observed)throws Exception{
        need(original!=null&&current!=null&&targetPath!=null&&!original.isEmpty()&&original.size()<=512
                &&original.keySet().equals(current.keySet())&&original.containsKey(targetPath)
                &&began>=0&&deadline>began&&observed>=began,"IDENTITY_REFUSAL_DIAGNOSTIC_INPUT");
        Map<String,JSONObject> old=homeRowsByPath(sourceRows),now=homeRowsByPath(currentRows);
        need(old.keySet().equals(original.keySet())&&now.keySet().equals(current.keySet()),
                "IDENTITY_REFUSAL_DIAGNOSTIC_PATHS");
        JSONArray changed=new JSONArray();int nonHint=0;
        for(String path:original.keySet()){
            Object a=original.get(path),b=current.get(path);
            need(path!=null&&path.length()<=4096&&path.matches("0(?:/(?:0|[1-9][0-9]{0,2}))*")
                    &&a!=null&&b!=null,"IDENTITY_REFUSAL_DIAGNOSTIC_ROW");
            if(!a.equals(b)){
                String relation=homeIdentityPathRole(path,targetPath);
                if(!relation.equals("hint")&&!relation.equals("term"))nonHint++;
                changed.put(new JSONObject().put("path",path).put("relation_to_target",relation)
                        .put("source_role",homeIdentityNodeRole(old.get(path)))
                        .put("current_role",homeIdentityNodeRole(now.get(path))));
            }
        }
        need(nonHint>0,"IDENTITY_REFUSAL_DIAGNOSTIC_NON_HINT_REQUIRED");
        JSONObject value=new JSONObject().put("schema","hepta.product-home-live-identity-refusal.v1")
                .put("refusal_code","PRODUCT_SEARCH_TOOL_HINT_REBUILD_NON_HINT_IDENTITY_CHANGED")
                .put("complete",true).put("comparison","AccessibilityNodeInfo.equals")
                .put("target_path",targetPath).put("compared_node_count",original.size())
                .put("changed_count",changed.length()).put("changed_non_hint_count",nonHint).put("changed_paths",changed)
                .put("source_graph_closed",sourceClosed).put("current_graph_closed",currentClosed)
                .put("source_root_held",sourceRootHeld).put("current_root_held",currentRootHeld)
                .put("source_window_info_held",sourceWindowHeld).put("current_window_info_held",currentWindowHeld)
                .put("individual_handle_recycle_state_known",false)
                .put("original_preparation_started_elapsed_ms",began)
                .put("original_preparation_deadline_elapsed_ms",deadline)
                .put("diagnostic_observed_elapsed_ms",observed)
                .put("preparation_deadline_expired_at_diagnostic",observed>=deadline)
                .put("serialized_node_values_prove_live_identity",false).put("node_identity_material_exported",false)
                .put("grants_action_authority",false).put("input_or_model_replayed",false)
                .put("original_deadlines_extended",false).put("business_success_claimed",false);
        need(value.toString().getBytes(StandardCharsets.UTF_8).length<=49152,"IDENTITY_REFUSAL_DIAGNOSTIC_BOUND");
        return value;
    }
    private static String homeIdentityPathRole(String path,String target){
        if(path.equals(target))return "target";
        if(path.equals(target+"/0"))return "hint";
        if(path.equals(target+"/0/0"))return "term";
        if(target.startsWith(path+"/"))return "ancestor";
        if(path.startsWith(target+"/"))return "descendant";
        return "outside_target";
    }
    private static JSONObject homeIdentityNodeRole(JSONObject row)throws Exception{
        JSONObject role=new JSONObject();
        for(String key:new String[]{"resource","class"}){
            String value=row.getString(key);need(value.length()<=(key.equals("resource")?512:256),
                    "IDENTITY_REFUSAL_DIAGNOSTIC_ROLE_BOUND");role.put(key,value);
        }
        for(String key:new String[]{"visible","enabled","clickable","editable","password","scrollable","collection"}){
            Object value=row.get(key);need(value instanceof Boolean,"IDENTITY_REFUSAL_DIAGNOSTIC_ROLE_TYPE");role.put(key,value);
        }
        int children=row.getInt("children");need(children>=0&&children<=512,"IDENTITY_REFUSAL_DIAGNOSTIC_CHILD_BOUND");
        return role.put("children",children);
    }
    static void requireHomeReobservationIdentities(Map<String,Object> original,Map<String,Object> current,String targetPath){
        need(original!=null&&current!=null&&targetPath!=null&&original.size()<=512&&current.size()<=512
                &&original.get(targetPath)!=null&&current.get(targetPath)!=null,"PRECLAIM_HOME_IDENTITY_INVENTORIES");
        for(Map.Entry<String,Object> row:original.entrySet()){
            String path=row.getKey();need(path!=null&&row.getValue()!=null,"PRECLAIM_HOME_IDENTITY_ROW");
            if(path.equals(targetPath)||path.startsWith(targetPath+"/")||targetPath.startsWith(path+"/"))
                need(row.getValue().equals(current.get(path)),"PRECLAIM_HOME_LIVE_IDENTITY_CHANGED");
        }
    }
    /** A visually unchanged search group can still contain newly allocated
     * non-input hint nodes. Only the recorded background banner ViewPager may
     * clip its existing leaf pages horizontally. This is discard eligibility,
     * never a target lookup or input permit; every other row stays exact. */
    static void requireUnchangedHomeHintRebuildRows(JSONArray original,JSONArray current,
            int window,String targetPath)throws Exception{
        ProductSearchFields before=ProductSearchFields.inspect(original,window,false);
        ProductSearchFields after=ProductSearchFields.inspect(current,window,false);
        need(before.phase==ProductSearchWorkflow.Phase.HOME&&before.sameHome(after)
                &&before.open.path.equals(targetPath)&&after.open.path.equals(targetPath)
                &&before.open.id.equals(after.open.id),"UNCHANGED_HINT_COMPLETE_HOME_GROUPS");
        Map<String,JSONObject> old=homeRowsByPath(original),now=homeRowsByPath(current);
        need(old.keySet().equals(now.keySet()),"UNCHANGED_HINT_COMPLETE_PATHS");
        JSONObject found=null;
        for(JSONObject row:old.values())if("com.xiaomi.shop:id/bannerViewPager".equals(row.getString("resource"))){
            need(found==null,"UNCHANGED_HINT_BANNER_AMBIGUOUS");found=row;
        }
        need(found!=null,"UNCHANGED_HINT_BANNER_REQUIRED");
        String bannerPath=found.getString("path"),holderPath=homeParentPath(bannerPath);
        String listPath=homeParentPath(holderPath),pagerPath=homeParentPath(listPath);
        JSONObject banner=homeFixedBannerAncestor(old,now,bannerPath,"com.xiaomi.shop:id/bannerViewPager",
                "androidx.viewpager.widget.ViewPager",window);
        JSONObject holder=homeFixedBannerAncestor(old,now,holderPath,"","android.widget.FrameLayout",window);
        JSONObject list=homeFixedBannerAncestor(old,now,listPath,"com.xiaomi.shop:id/recyclerView",
                "androidx.recyclerview.widget.RecyclerView",window);
        JSONObject pager=homeFixedBannerAncestor(old,now,pagerPath,ProductSearchFields.PREFIX+"home_3_vp",
                "androidx.viewpager.widget.ViewPager",window);
        need(banner.getString("parent").equals(holder.getString("id"))
                &&holder.getString("parent").equals(list.getString("id"))
                &&list.getString("parent").equals(pager.getString("id"))
                &&old.get(targetPath).getString("parent").equals(pager.getString("id"))
                &&holder.getInt("children")==1&&!targetPath.startsWith(listPath+"/")
                &&!listPath.startsWith(targetPath+"/"),"UNCHANGED_HINT_BANNER_SEPARATE_BRANCH");
        int count=banner.getInt("children");
        need(count>=2&&count<=16&&Boolean.TRUE.equals(banner.get("scrollable"))
                &&Boolean.FALSE.equals(banner.get("clickable"))&&Boolean.FALSE.equals(banner.get("collection"))
                &&banner.getString("text").isEmpty()&&banner.getString("description").isEmpty()
                &&banner.getString("hint").isEmpty(),"UNCHANGED_HINT_BANNER_ROLE");
        for(String flag:new String[]{"editable","password","showing_hint_text","heading","selected","checkable","checked","focused"})
            need(Boolean.FALSE.equals(banner.get(flag)),"UNCHANGED_HINT_BANNER_STATE");
        int[] viewport=homeBannerBox(banner),bounds=homeBannerBox(pager);long width=(long)viewport[2]-viewport[0];
        need(width>0&&width<=8192&&viewport[3]>viewport[1]&&viewport[0]>=bounds[0]&&viewport[2]<=bounds[2]
                &&viewport[1]>=bounds[1]&&viewport[3]<=bounds[3],"UNCHANGED_HINT_BANNER_VIEWPORT");
        Set<String> pages=new HashSet<>();
        for(int i=0;i<count;i++)pages.add(bannerPath+"/"+i);
        need(old.keySet().containsAll(pages),"UNCHANGED_HINT_BANNER_COMPLETE_PAGES");
        int changed=0;
        for(String path:old.keySet()){
            JSONObject a=old.get(path),b=now.get(path);
            need(homeKeys(a).equals(homeKeys(b)),"UNCHANGED_HINT_NODE_FIELDS");
            if(!pages.contains(path)){need(sameHomeLiteral(a,b),"UNCHANGED_HINT_OUTSIDE_BANNER_CHANGED");continue;}
            need(a.getString("parent").equals(banner.getString("id"))&&a.getInt("children")==0
                    &&"android.widget.FrameLayout".equals(a.getString("class"))&&a.getString("resource").isEmpty()
                    &&a.getString("text").isEmpty()&&a.getString("description").isEmpty()&&a.getString("hint").isEmpty()
                    &&a.getInt("window")==window&&Boolean.TRUE.equals(a.get("enabled"))
                    &&Boolean.TRUE.equals(a.get("clickable")),"UNCHANGED_HINT_BANNER_LEAF_ROLE");
            for(String flag:new String[]{"editable","password","scrollable","showing_hint_text","heading","collection",
                    "selected","checkable","checked","focused"})
                need(Boolean.FALSE.equals(a.get(flag)),"UNCHANGED_HINT_BANNER_LEAF_STATE");
            for(String key:homeKeys(a))if(!key.equals("bounds")&&!key.equals("visible"))
                need(sameHomeLiteral(a.get(key),b.get(key)),"UNCHANGED_HINT_BANNER_LITERAL_CHANGED");
            if(!sameHomeLiteral(a,b))changed++;
        }
        need(changed>0,"UNCHANGED_HINT_BANNER_CHANGE_REQUIRED");
        for(Map<String,JSONObject> frame:Arrays.asList(old,now)){
            long priorLeft=Long.MIN_VALUE,priorRight=Long.MIN_VALUE;int visibleRight=viewport[0],visibleCount=0;
            for(int i=0;i<count;i++){
                JSONObject page=frame.get(bannerPath+"/"+i);int[] box=homeBannerBox(page);
                need(page.get("visible") instanceof Boolean&&box[1]==viewport[1]&&box[3]==viewport[3]
                        &&box[0]>=viewport[0]&&box[2]<=viewport[2]
                        &&(long)box[0]<=viewport[2]+count*width&&(long)box[2]>=viewport[0]-count*width
                        &&box[0]>=priorLeft&&box[2]>=priorRight
                        &&page.getBoolean("visible")==(box[2]>box[0]),"UNCHANGED_HINT_HORIZONTAL_CLIP_ONLY");
                if(page.getBoolean("visible")){
                    need(box[0]==visibleRight,"UNCHANGED_HINT_VISIBLE_PAGES_OVERLAP_OR_GAP");
                    visibleRight=box[2];visibleCount++;
                }
                priorLeft=box[0];priorRight=box[2];
            }
            need(visibleCount>0&&visibleRight==viewport[2],"UNCHANGED_HINT_COMPLETE_VISIBLE_VIEWPORT");
        }
    }

    /** Pure closed-domain checks for the two non-input rotating hint nodes.
     * They never return a target or dispatch permission. A later fresh capture,
     * original deadline and complete final input proof remain mandatory. */
    static void requireHomeHintRebuildRows(JSONArray original,JSONArray current,int window,String targetPath)throws Exception{
        ProductSearchFields before=ProductSearchFields.inspect(original,window,false);
        ProductSearchFields after=ProductSearchFields.inspect(current,window,false);
        need(before.phase==ProductSearchWorkflow.Phase.HOME&&after.phase==before.phase
                &&before.open.path.equals(targetPath)&&after.open.path.equals(targetPath)
                &&before.open.id.equals(after.open.id)&&!before.sameHome(after),"HINT_REBUILD_TWO_COMPLETE_HOME_GROUPS");
        Map<String,JSONObject> old=homeRowsByPath(original),now=homeRowsByPath(current);
        need(old.keySet().equals(now.keySet()),"HINT_REBUILD_COMPLETE_PATHS_CHANGED");
        String hint=targetPath+"/0",term=hint+"/0";
        need(old.containsKey(hint)&&old.containsKey(term),"HINT_REBUILD_ROLES_REQUIRED");
        need(!old.get(hint).getString("description").equals(now.get(hint).getString("description"))
                &&!old.get(term).getString("text").equals(now.get(term).getString("text")),"HINT_REBUILD_LITERAL_CHANGE_REQUIRED");
        for(String path:old.keySet()){
            JSONObject a=old.get(path),b=now.get(path);
            need(homeKeys(a).equals(homeKeys(b)),"HINT_REBUILD_NODE_FIELDS_CHANGED");
            boolean bannerClip=homeBannerHorizontalClip(old,now,path,targetPath);
            for(String key:homeKeys(a)){
                if(bannerClip&&(key.equals("bounds")||key.equals("visible")))continue;
                if(path.equals(hint)&&key.equals("description"))continue;
                if(path.equals(term)&&key.equals("text"))continue;
                if(path.equals(term)&&key.equals("bounds")){
                    JSONArray x=a.getJSONArray(key),y=b.getJSONArray(key);
                    need(x.length()==4&&y.length()==4,"HINT_REBUILD_TERM_BOUNDS");
                    for(int i:new int[]{0,1,3})need(sameHomeLiteral(x.get(i),y.get(i)),"HINT_REBUILD_TERM_ORIGIN_CHANGED");
                }else need(sameHomeLiteral(a.get(key),b.get(key)),"HINT_REBUILD_UNRELATED_STATE_CHANGED");
            }
        }
    }
    /** Only discard eligibility: an unchanged, known recommendation carousel
     * may clip its banner children horizontally while the hint rotates.
     * No target or authority is returned. Full paths, every other row field,
     * target/ordered-ancestor live identities and the original deadline remain. */
    private static boolean homeBannerHorizontalClip(Map<String,JSONObject> old,Map<String,JSONObject> now,
            String path,String targetPath)throws Exception{
        JSONObject a=old.get(path),b=now.get(path);
        if(sameHomeLiteral(a.get("bounds"),b.get("bounds"))
                &&sameHomeLiteral(a.get("visible"),b.get("visible")))return false;
        boolean image="com.xiaomi.shop:id/banner_image".equals(a.getString("resource"))
                &&"android.widget.ImageView".equals(a.getString("class"));
        boolean card="com.xiaomi.shop.plugin.homepage:id/banner_container".equals(a.getString("resource"))
                &&"android.widget.FrameLayout".equals(a.getString("class"));
        if(!image&&!card)return false;
        String cardPath=image?homeParentPath(path):path,carouselPath=homeParentPath(cardPath);
        String holderPath=homeParentPath(carouselPath),listPath=homeParentPath(holderPath),pagerPath=homeParentPath(listPath);
        need(!cardPath.equals(targetPath)&&!cardPath.startsWith(targetPath+"/")
                &&!targetPath.startsWith(cardPath+"/"),"HINT_REBUILD_BANNER_OUTSIDE_TARGET");
        JSONObject banner=old.get(cardPath);
        need(banner!=null&&"com.xiaomi.shop.plugin.homepage:id/banner_container".equals(banner.getString("resource"))
                &&"android.widget.FrameLayout".equals(banner.getString("class"))&&banner.getInt("children")==1,
                "HINT_REBUILD_BANNER_CARD");
        if(image)need(path.equals(cardPath+"/0")&&a.getString("parent").equals(banner.getString("id"))
                &&a.getInt("children")==0,"HINT_REBUILD_BANNER_IMAGE");
        int window=old.get(targetPath).getInt("window");
        JSONObject carousel=homeFixedBannerAncestor(old,now,carouselPath,"com.xiaomi.shop:id/recycle_view",
                "androidx.recyclerview.widget.RecyclerView",window);
        JSONObject holder=homeFixedBannerAncestor(old,now,holderPath,"","android.widget.FrameLayout",window);
        JSONObject list=homeFixedBannerAncestor(old,now,listPath,"com.xiaomi.shop:id/recyclerView",
                "androidx.recyclerview.widget.RecyclerView",window);
        JSONObject pager=homeFixedBannerAncestor(old,now,pagerPath,ProductSearchFields.PREFIX+"home_3_vp",
                "androidx.viewpager.widget.ViewPager",window);
        need(banner.getString("parent").equals(carousel.getString("id"))
                &&carousel.getString("parent").equals(holder.getString("id"))
                &&holder.getString("parent").equals(list.getString("id"))
                &&list.getString("parent").equals(pager.getString("id"))
                &&targetPath.startsWith(pagerPath+"/")&&holder.getInt("children")==1,
                "HINT_REBUILD_BANNER_PARENT_CHAIN");
        need(carousel.getInt("children")>0&&carousel.getInt("children")<=16
                &&carousel.getBoolean("scrollable")&&carousel.getBoolean("collection")
                &&!carousel.getBoolean("clickable")&&!carousel.getBoolean("editable")
                &&!carousel.getBoolean("password"),"HINT_REBUILD_BANNER_VIEWPORT_ROLE");
        JSONObject home=null,icon=null;
        for(JSONObject row:old.values()){
            if((ProductSearchFields.PREFIX+"main_view_nav_bar_text").equals(row.getString("resource"))
                    &&"首页".equals(row.getString("text"))&&row.getBoolean("selected")){
                need(home==null,"HINT_REBUILD_BANNER_HOME_AMBIGUOUS");home=row;
            }
            if((ProductSearchFields.PREFIX+"searchIcon").equals(row.getString("resource"))){
                need(icon==null,"HINT_REBUILD_BANNER_ICON_AMBIGUOUS");icon=row;
            }
        }
        need(home!=null&&icon!=null&&sameHomeLiteral(home,now.get(home.getString("path")))
                &&sameHomeLiteral(icon,now.get(icon.getString("path")))
                &&sameHomeLiteral(old.get(targetPath),now.get(targetPath)),"HINT_REBUILD_BANNER_SEARCH_ROLES_CHANGED");
        int[] viewport=homeBannerBox(carousel),entry=homeBannerBox(old.get(targetPath)),searchIcon=homeBannerBox(icon);
        int[] homeBox=homeBannerBox(home),pagerBox=homeBannerBox(pager);
        long width=(long)viewport[2]-viewport[0];
        need(width>0&&width<=8192&&viewport[3]>viewport[1]
                &&viewport[0]>=pagerBox[0]&&viewport[2]<=pagerBox[2]
                &&viewport[1]>=Math.max(entry[3],searchIcon[3])&&viewport[3]<=homeBox[1],
                "HINT_REBUILD_BANNER_DISJOINT_FROM_SEARCH");
        for(JSONObject row:Arrays.asList(a,b)){
            int[] box=homeBannerBox(row);
            need(row.get("visible") instanceof Boolean&&box[1]==viewport[1]&&box[3]==viewport[3]
                    &&box[0]>=viewport[0]&&box[2]<=viewport[2]
                    &&(long)box[0]<=viewport[2]+width&&(long)box[2]>=viewport[0]-width
                    &&row.getBoolean("visible")==(box[2]>box[0]),"HINT_REBUILD_BANNER_HORIZONTAL_CLIPPING_ONLY");
        }
        return true;
    }
    private static JSONObject homeFixedBannerAncestor(Map<String,JSONObject> old,Map<String,JSONObject> now,
            String path,String resource,String clazz,int window)throws Exception{
        JSONObject a=old.get(path),b=now.get(path);
        need(a!=null&&b!=null&&sameHomeLiteral(a,b)&&resource.equals(a.getString("resource"))
                &&clazz.equals(a.getString("class"))&&a.getInt("window")==window
                &&a.getBoolean("visible")&&a.getBoolean("enabled"),"HINT_REBUILD_BANNER_ANCESTOR_CHANGED");
        return a;
    }
    private static String homeParentPath(String path){
        int slash=path.lastIndexOf('/');need(slash>0,"HINT_REBUILD_BANNER_PATH");return path.substring(0,slash);
    }
    private static int[] homeBannerBox(JSONObject row)throws Exception{
        JSONArray box=row.getJSONArray("bounds");need(box.length()==4,"HINT_REBUILD_BANNER_BOUNDS");
        int[] values=new int[4];
        for(int i=0;i<4;i++){
            Object value=box.get(i);need(value instanceof Integer||value instanceof Long,"HINT_REBUILD_BANNER_INTEGER_BOUNDS");
            long n=((Number)value).longValue();need(n>=Integer.MIN_VALUE&&n<=Integer.MAX_VALUE,"HINT_REBUILD_BANNER_INTEGER_RANGE");
            values[i]=(int)n;
        }
        return values;
    }
    private static Map<String,JSONObject> homeRowsByPath(JSONArray rows)throws Exception{
        need(rows!=null&&rows.length()>0&&rows.length()<=512,"HINT_REBUILD_COMPLETE_ROWS_REQUIRED");
        Map<String,JSONObject> result=new LinkedHashMap<>();
        for(int i=0;i<rows.length();i++){
            JSONObject row=rows.getJSONObject(i);String path=row.getString("path");
            need(result.put(path,row)==null,"HINT_REBUILD_DUPLICATE_PATH");
        }return result;
    }
    private static Set<String> homeKeys(JSONObject value){
        Set<String> keys=new TreeSet<>();for(Iterator<String> it=value.keys();it.hasNext();)keys.add(it.next());return keys;
    }
    private static boolean sameHomeLiteral(Object a,Object b)throws Exception{
        if(a instanceof JSONArray&&b instanceof JSONArray){
            JSONArray x=(JSONArray)a,y=(JSONArray)b;if(x.length()!=y.length())return false;
            for(int i=0;i<x.length();i++)if(!sameHomeLiteral(x.get(i),y.get(i)))return false;return true;
        }
        if(a instanceof JSONObject&&b instanceof JSONObject){
            JSONObject x=(JSONObject)a,y=(JSONObject)b;if(!homeKeys(x).equals(homeKeys(y)))return false;
            for(String key:homeKeys(x))if(!sameHomeLiteral(x.get(key),y.get(key)))return false;return true;
        }
        if(a instanceof Number&&b instanceof Number)return a.toString().equals(b.toString());
        return a==b||(a!=null&&a.equals(b));
    }
    /**
     * Read-discard eligibility only, used exclusively before an attempt UUID or
     * DispatchClaim exists. The original target and ordered ancestors remain the
     * same live objects. Equal-state nodes outside that target may have been
     * rebuilt while the two fixed hint nodes rotate; they are never input
     * targets. This returns no node or authority. The old child is then retired
     * and the existing one-read workflow must capture and validate a new child.
     */
    static void requireHomeHintPreclaimReobservation(JSONArray originalRows,JSONArray currentRows,
            int window,String targetPath,Map<String,Object> original,Map<String,Object> current)throws Exception{
        ProductSearchFields before=ProductSearchFields.inspect(originalRows,window,false);
        ProductSearchFields after=ProductSearchFields.inspect(currentRows,window,false);
        if(before.sameHome(after))requireUnchangedHomeHintRebuildRows(originalRows,currentRows,window,targetPath);
        else requireHomeHintRebuildRows(originalRows,currentRows,window,targetPath);
        Set<String> paths=homeRowsByPath(originalRows).keySet();
        need(original!=null&&current!=null&&!original.isEmpty()&&original.size()<=512
                &&paths.equals(original.keySet())&&paths.equals(current.keySet())
                &&original.containsKey(targetPath),"HINT_REBUILD_IDENTITY_INVENTORIES");
        String hint=targetPath+"/0",term=hint+"/0";
        Set<String> rotating=new HashSet<>(Arrays.asList(hint,term));
        need(paths.containsAll(rotating),"HINT_REBUILD_IDENTITY_ROLES");
        Set<Object> oldHandles=new HashSet<>(),newHandles=new HashSet<>();int changedHints=0;
        for(String path:paths){
            Object a=original.get(path),b=current.get(path);
            need(path!=null&&a!=null&&b!=null&&oldHandles.add(a)&&newHandles.add(b),
                    "HINT_REBUILD_AMBIGUOUS_IDENTITY");
            if(!a.equals(b)){
                boolean selectedChain=path.equals(targetPath)||targetPath.startsWith(path+"/")
                        ||path.startsWith(targetPath+"/");
                need(!selectedChain||rotating.contains(path),"HINT_REBUILD_NON_HINT_IDENTITY_CHANGED");
                need(!original.containsValue(b),"HINT_REBUILD_OLD_IDENTITY_REASSIGNED");
                if(rotating.contains(path))changedHints++;
            }
        }
        need(changedHints>0,"HINT_REBUILD_REPLACEMENT_REQUIRED");
    }

    /** Read-only discard qualification after the complete HOME row check.
     * Target, ordered ancestors and all other target descendants retain their
     * live identity. The two closed non-input hint roles may be rebuilt.
     * Outside that dependency scope, an object with already-qualified state
     * may have a new identity, but no old identity may move to another path.
     * This returns no target or input authority: the old child is discarded,
     * and the original once-only fresh-read and dispatch gates still apply. */
    static void requireHomeHintRebuildIdentities(Map<String,Object> original,Map<String,Object> current,String targetPath){
        need(original!=null&&current!=null&&targetPath!=null&&!original.isEmpty()&&original.size()<=512
                &&original.keySet().equals(current.keySet())&&original.containsKey(targetPath),"HINT_REBUILD_IDENTITY_INVENTORIES");
        String hint=targetPath+"/0",term=hint+"/0";Set<String> allowed=new HashSet<>(Arrays.asList(hint,term));
        need(original.keySet().containsAll(allowed),"HINT_REBUILD_IDENTITY_ROLES");
        Set<Object> oldHandles=new HashSet<>(),newHandles=new HashSet<>();int changed=0;
        for(String path:original.keySet()){
            Object a=original.get(path),b=current.get(path);
            need(path!=null&&a!=null&&b!=null&&oldHandles.add(a)&&newHandles.add(b),"HINT_REBUILD_AMBIGUOUS_IDENTITY");
            if(!a.equals(b)){
                boolean targetDependency=path.equals(targetPath)||targetPath.startsWith(path+"/")
                        ||path.startsWith(targetPath+"/");
                need(!targetDependency||allowed.contains(path),"HINT_REBUILD_NON_HINT_IDENTITY_CHANGED");
                need(!original.containsValue(b),"HINT_REBUILD_OLD_IDENTITY_REASSIGNED");
                if(allowed.contains(path))changed++;
            }
        }
        need(changed>0,"HINT_REBUILD_REPLACEMENT_REQUIRED");
    }
    static boolean supports(GeneralAppSession.Run run){
        if(run==null||run.resource==null)return false;
        org.trillionnium.hepta.background.ProfileInstallation t=run.resource.target();
        ProductRequest goal=GeneralAppProductResult.request(run.intent.owner,t.packageName);
        return goal!=null&&goal.readOnlyToolsEligible
                &&supportsInstallation(t);
    }
    /** Installation-only part of supports(); the original owner goal is still required. */
    static boolean supportsInstallation(org.trillionnium.hepta.background.ProfileInstallation t){
        return t!=null&&t.profile.userId==10&&t.versionCode==GeneralAppProductResult.VERSION
                &&GeneralAppProductResult.BASE_APK.equals(t.apkHashes.get("base"));
    }
    private static boolean digest(String value){return value!=null&&value.matches("[0-9a-f]{64}");}
    private static void need(boolean condition,String why){if(!condition)throw new IllegalStateException("PRODUCT_SEARCH_TOOL_"+why);}
}
