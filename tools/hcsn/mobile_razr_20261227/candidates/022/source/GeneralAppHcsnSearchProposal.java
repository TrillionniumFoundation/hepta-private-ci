package org.trillionnium.hepta.local;

import android.os.SystemClock;
import java.io.File;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.HashSet;
import java.util.Set;
import java.util.UUID;
import org.json.JSONArray;
import org.json.JSONObject;
import org.trillionnium.hepta.hcsn.HcsnModel;
import org.trillionnium.hepta.hcsn.HcsnStep;
import org.trillionnium.hepta.hcsn.policy.HcsnIntent;

/** Finite owner parsing plus actual HCSN numeric decisions on current AX roles.
 * Tool parameters are owner literals, never fabricated language-model output.
 * The original workflow, authorization and final dispatch retain input authority. */
final class GeneralAppHcsnSearchProposal {
    static final String CHECKPOINT=GeneralAppHcsnNoteProposal.CHECKPOINT;
    static final long EDIT_EPOCH=1,MAX_OBSERVATION_AGE_MS=1500;
    static final float MINIMUM_SCORE=.5f,MINIMUM_MARGIN=.1f;
    private GeneralAppHcsnSearchProposal(){}
    private enum Kind {
        OBSERVE(20),PRODUCT_OPEN(21),PRODUCT_TYPE(22),PRODUCT_SUBMIT(21),
        FLIGHT_CITY_OPEN(21),FLIGHT_CITY_SELECT(21),FLIGHT_DATE_TOOL(21),FLIGHT_QUERY(21),
        FLIGHT_ROUTE_ENTRY(21),FLIGHT_ROUTE_OPEN(21),FLIGHT_ROUTE_TYPE(22),FLIGHT_ROUTE_SELECT(21),FINISH(23);
        final int head;Kind(int h){head=h;}
    }
    private static final class Option {
        final Kind kind;final String node;final JSONObject actual;
        Option(Kind k,String n,JSONObject a){kind=k;node=n;actual=a;}
    }
    private static final class Selection {
        final Kind kind;final String node,observation,graph;final float[] next;final JSONObject evidence;final long deadline;
        Selection(Option o,GeneralAppObservation v,HcsnStep s,JSONObject e,long d){kind=o.kind;node=o.node;
            observation=v.id;graph=v.graph.sha256;next=s.state.clone();evidence=e;deadline=d;}
    }
    private static final class Routed {
        final Selection selection;final GeneralAppHcsnFlightRoute.Plan plan;final GeneralAppObservation source;
        final ActionDecision action;final String modelRun,receiptSha;
        Routed(Selection s,GeneralAppHcsnFlightRoute.Plan p,GeneralAppObservation v,ActionDecision a,String id,String sha){
            selection=s;plan=p;source=v;action=a;modelRun=id;receiptSha=sha;}
    }
    static boolean supports(GeneralAppSession.Run run){
        if(run==null||run.resource==null||!run.runtime.configuration().hcsnConfiguration())return false;
        HcsnIntent owner=HcsnIntent.parse(run.intent.owner);
        if(!owner.packageName.equals(run.resource.target().packageName))return false;
        if(owner.kind==HcsnIntent.Kind.PRODUCT)return GeneralAppProductSearchTool.supports(run)&&!run.productDetail.required();
        return owner.kind==HcsnIntent.Kind.FLIGHT&&"1".equals(owner.fields.get("adults"))
                &&GeneralAppCalendarDateTool.supportsInstallation(run.resource.target());
    }
    static final class Request {
        final GeneralAppSession.Run run;final GeneralAppResource resource;
        final LocalModelEngine.RuntimeGeneration runtime;final HcsnLocalInferenceAdapter adapter;
        final LocalRuntimeConfig config;final LocalInference.CurrentTask originalTask;
        final GeneralAppSearchProposal.Spec spec;
        final String modelRunId,owner,targetSha,authorizationSha,runtimeSha;final long began;
        final Thread thread=Thread.currentThread();
        private final JSONArray events=new JSONArray();private float[] state=HcsnModel.initialState();
        private volatile boolean cancelled;private Proposal accepted;private boolean macroIssued,finishSelected,terminalVerified;
        private int verifiedInputs,forwardCalls,phaseDecisions;
        private ProductSearchWorkflow.Step productPending;
        private Selection pending,finished;private JSONObject pendingReceipt;private long returnedAt;
        private String pendingFlightRole;private FlightArrivalCityWorkflow.Plan cityPlan;
        private final Set<String> routedOneUseKeys=new HashSet<>();
        private boolean routingStarted,routingComplete,routingWritten,routedDispatchInFlight;
        private long routingDeadline;private int routedInputs,routingReads;
        private Routed routedPending;private JSONObject routedReceipt,routingFinalForm;
        private GeneralAppSession.DispatchGate.UnclaimedBoundary routedUnclaimedBoundary;
        private JSONObject routedOriginalAttempt;private String routedOriginalClaimSha;
        private boolean routedHomeReadRecoveryUsed;
        private GeneralAppHcsnFlightPreparedInput routedPreparation;
        private static final class RecoveredRoute {
            final GeneralAppObservation view;final GeneralAppHcsnFlightRoute.Plan plan;
            RecoveredRoute(GeneralAppObservation v,GeneralAppHcsnFlightRoute.Plan p){view=v;plan=p;}
        }
        private Request(GeneralAppSession.Run run,GeneralAppObservation view)throws Exception{
            need(run!=null&&view!=null&&view.run==run&&supports(run)&&run.inference instanceof HcsnLocalInferenceAdapter
                    &&run.hcsnSearchRequest==null&&run.hcsnSearchProposal==null&&run.hcsnNoteRequest==null
                    &&run.originalBoundModelTask==null&&run.nativeSearchRequest==null&&run.nativeSearchProposal==null
                    &&run.searchRequest==null&&run.searchProposal==null&&run.searchOrigin==null
                    &&run.productSearchGrant==null&&run.calendarReadGrant==null
                    &&run.actions==0&&run.modelRounds==0&&run.round==null,"ORIGINAL_EMPTY_SEARCH_SCOPE");
            run.requireCurrent();this.run=run;resource=run.resource;runtime=run.runtime;config=runtime.configuration();
            adapter=(HcsnLocalInferenceAdapter)run.inference;owner=run.intent.owner;
            targetSha=resource.target().sha256;authorizationSha=run.authorization.sha256;runtimeSha=runtime.source.sha();
            spec=GeneralAppSearchProposal.Spec.parse(owner,resource.target().packageName);
            HcsnIntent parsed=HcsnIntent.parse(owner);
            need(spec!=null&&spec.owner.equals(owner)&&spec.ownerSha.equals(run.intent.ownerSha256)
                    &&parsed.packageName.equals(spec.packageName),"COMPLETE_OWNER_AND_INSTALLED_SPEC");
            if(parsed.kind==HcsnIntent.Kind.PRODUCT)need("search_products".equals(spec.tool)
                    &&spec.query.equals(parsed.fields.get("query")),"PRODUCT_LITERAL_EQUALITY");
            else need(parsed.kind==HcsnIntent.Kind.FLIGHT&&"search_flights".equals(spec.tool)
                    &&spec.from.equals(parsed.fields.get("origin"))&&spec.to.equals(parsed.fields.get("destination"))
                    &&spec.date.equals(parsed.fields.get("date"))&&"1".equals(parsed.fields.get("adults")),"FLIGHT_LITERAL_EQUALITY");
            began=SystemClock.elapsedRealtime();modelRunId=UUID.randomUUID().toString().replace("-","");
            originalTask=new LocalInference.CurrentTask(run.task,run.intent.ownerSha256,resource.generation,
                    resource.target().packageName,resource.display,run.workDeadline(),owner.getBytes(StandardCharsets.UTF_8),this::requireScope);
        }
        void requireScope()throws Exception{
            need(!cancelled&&Thread.currentThread()==thread&&run.hcsnSearchRequest==this&&run.hcsnNoteRequest==null
                    &&run.originalBoundModelTask==originalTask&&run.runtime==runtime&&run.resource==resource&&run.inference==adapter
                    &&adapter.configuration()==config&&config.hcsnConfiguration()&&resource.owner==run&&resource.selected==run.selected
                    &&resource.display>1&&resource.display==originalTask.displayId&&resource.generation.equals(originalTask.backgroundGeneration)
                    &&targetSha.equals(resource.target().sha256)&&authorizationSha.equals(run.authorization.sha256)
                    &&runtimeSha.equals(runtime.source.sha())&&run.task.equals(originalTask.taskId)
                    &&run.intent.ownerSha256.equals(originalTask.ownerSha256)&&owner.equals(run.intent.owner)
                    &&spec.packageName.equals(resource.target().packageName)&&supports(run)
                    &&run.workDeadline()==originalTask.taskDeadlineElapsedMillis&&SystemClock.elapsedRealtime()<run.workDeadline(),
                    "REQUEST_RETIRED_OR_CHANGED");
            run.requireCurrent();run.gate.ready();resource.requireReadActive();
        }
        void cancel(){cancelled=true;}
        Proposal propose(GeneralAppObservation view)throws Exception{
            requireScope();need(!macroIssued&&accepted==null,"ONE_INITIAL_PROPOSAL");requireObservation(view);
            run.hcsnOpen(originalTask,Math.min(originalTask.taskDeadlineElapsedMillis,SystemClock.elapsedRealtime()+20000));
            need(CHECKPOINT.equals(adapter.modelSha256())&&adapter.editEpoch()==EDIT_EPOCH,"PINNED_EDITED_GPU_MODEL");
            Selection selected;
            if(product()){
                view.requireProductSearchWorkflowSource();
                ProductSearchFields f=ProductSearchFields.inspect(view.evidence.getJSONArray("nodes"),view.graph.window.id,false);
                Kind role=f.phase==ProductSearchWorkflow.Phase.HOME||f.phase==ProductSearchWorkflow.Phase.RESULTS_ENTRY
                        ?Kind.PRODUCT_OPEN:f.phase==ProductSearchWorkflow.Phase.EDITOR?Kind.PRODUCT_TYPE:null;
                need(role!=null,"INITIAL_ACTUAL_PRODUCT_HOME_OR_EDITOR_REQUIRED");
                CtripFlightFields.Node n=role==Kind.PRODUCT_OPEN?f.open:f.field;
                List<Option> options=new ArrayList<>();options.add(option(view,role,n==null?null:n.id));
                selected=choose(view,role,options,false);
            }else{
                GeneralAppHcsnFlightRoute.Plan route=routePlan(view);need(route!=null,"NO_CURRENT_FINITE_FLIGHT_ROUTE");
                Kind role;String node;
                if(route.role==GeneralAppHcsnFlightRoute.Role.FORM_READY){
                    CtripFlightFields.Page page=CtripFlightFields.inspect(view.evidence.getJSONArray("nodes"),view.graph.window.id);
                    need(GeneralAppCalendarDateTool.matchingForm(page.form,fieldsLiteral()),"ACTUAL_PASSENGERS_AND_ROUTE_REQUIRED");
                    role=Kind.FLIGHT_DATE_TOOL;node=page.form.date.id;
                }else{role=routeKind(route);node=route.node;}
                List<Option> options=new ArrayList<>();options.add(option(view,role,node));selected=choose(view,role,options,false);
            }
            String raw=fieldsLiteral().toString();spec.parseProposal(raw);
            JSONObject receipt=new JSONObject().put("schema","hepta.hcsn-search-proposal.v1").put("task_id",run.task)
                    .put("owner_sha256",run.intent.ownerSha256).put("target_sha256",targetSha).put("display_id",resource.display)
                    .put("model_run_id",modelRunId).put("checkpoint_sha256",CHECKPOINT).put("edit_epoch",EDIT_EPOCH)
                    .put("backend","hcsn_gles31").put("high_level_tool",spec.tool).put("actual_numeric_selection",selected.evidence)
                    .put("literal_parameters_from_complete_owner",true).put("language_model_generated_text",false)
                    .put("typed_tool_proposal",fieldsLiteral()).put("grants_input_authority",false)
                    .put("external_model_used",false).put("old_llm_used",false);
            String text=receipt.toString();MobiMindPrivateFiles.writeNew(new File(resource.directory,"hcsn-search-macro-"+modelRunId+".json"),text.getBytes(StandardCharsets.UTF_8));
            accepted=new Proposal(this,raw,hash(text),receipt);macroIssued=true;return accepted;
        }
        boolean product(){return "search_products".equals(spec.tool);}
        private JSONObject fieldsLiteral()throws Exception{
            JSONObject f=new JSONObject().put("tool",spec.tool);
            if(product())return f.put("query",spec.query);
            return f.put("from",spec.from).put("to",spec.to).put("departure_date",spec.date)
                    .put("adults",1).put("trip","one_way").put("cabin","economy");
        }
        void beforeProductStep(ProductSearchWorkflow.Step step,GeneralAppObservation view,ProductSearchWorkflow.Frame frame)throws Exception{
            requireScope();view.requireProductSearchWorkflowSource();
            need(product()&&macroIssued&&accepted!=null&&productPending==null&&pendingFlightRole==null
                    &&step.source==frame&&frame.binding.authority==run.productSearchGrant,"ORIGINAL_PRODUCT_STEP");
            need(step.ordinal==verifiedInputs+1,"PRODUCT_VERIFIED_EFFECT_PREFIX");
            if(step.initialBack()){
                need(verifiedInputs==0&&"back".equals(step.action)&&step.node==null
                        &&frame.phase==ProductSearchWorkflow.Phase.UNAVAILABLE,"ORIGINAL_INTERNAL_BACK_ONLY");
                productPending=step;pending=null;
                events.put(new JSONObject().put("kind","original_tool_internal_initial_scoped_back")
                        .put("child_id",step.id).put("observation_id",view.id).put("fake_clickable_node",false));return;
            }
            Kind kind;ProductSearchWorkflow.Role role;
            if("open_search".equals(step.role)){kind=Kind.PRODUCT_OPEN;role=ProductSearchWorkflow.Role.OPEN_SEARCH;}
            else if("query_field".equals(step.role)){kind=Kind.PRODUCT_TYPE;role=ProductSearchWorkflow.Role.QUERY_FIELD;}
            else {need("normal_search".equals(step.role),"UNKNOWN_PRODUCT_ROLE");kind=Kind.PRODUCT_SUBMIT;role=ProductSearchWorkflow.Role.NORMAL_SEARCH;}
            need((kind==Kind.PRODUCT_TYPE&&"type".equals(step.action)&&spec.query.equals(step.value))
                    ||(kind!=Kind.PRODUCT_TYPE&&"click".equals(step.action)&&step.value==null),"EXACT_OWNER_LITERAL_ACTION");
            if(kind==Kind.PRODUCT_SUBMIT)need(frame.phase==ProductSearchWorkflow.Phase.EDITOR&&spec.query.equals(frame.query),"QUERY_READBACK_BEFORE_SUBMIT");
            List<Option> options=new ArrayList<>();for(ProductSearchWorkflow.Choice c:frame.choices)
                if(c.role==role)options.add(option(view,kind,c.node));
            Selection selected=choose(view,kind,options,false);
            need(step.node.equals(selected.node)&&view.id.equals(selected.observation),"ORIGINAL_PRODUCT_NODE_MUST_MATCH_SELECTION");
            productPending=step;pending=selected;
        }
        void afterProductDispatch(ProductSearchWorkflow.Step step,JSONObject receipt)throws Exception{
            requireScope();need(productPending==step&&pendingReceipt==null,"ONE_PRODUCT_RETURN");
            ProductSearchWorkflow.validateReturned(step,receipt);
            boolean freshSource=!step.initialBack()&&(ProductHomeControlContinuity.CONTINUITY.equals(receipt.optString("target_continuity"))
                    ||"same_live_ax_identity_and_subtree".equals(receipt.optString("target_continuity")));
            requireAccepted(receipt,step.source.id,step.source.graphSha,step.action,step.node,freshSource);
            pendingReceipt=new JSONObject(receipt.toString());returnedAt=receipt.getLong("finished_elapsed_ms");
        }
        void discardedProductStep(ProductSearchWorkflow.Step step,Exception sealedRejection)throws Exception{
            requireScope();need(productPending==step&&pendingReceipt==null&&run.actions==step.ordinal-1
                    &&(sealedRejection instanceof ProductSearchWorkflow.UnclaimedHomePreparationChanged
                    ||sealedRejection instanceof ProductSearchWorkflow.UnclaimedNormalSearchPreparationChanged),"ONLY_ORIGINAL_UNCLAIMED_REJECTION");
            events.put(new JSONObject().put("kind","original_preclaim_rejection_discarded")
                    .put("child_id",step.id).put("observation_id",step.source.id).put("numeric_state_committed",false)
                    .put("replay_permission_from_this_policy",false));
            productPending=null;pending=null;
        }
        void afterProductCapture(GeneralAppObservation view,ProductSearchWorkflow.Frame frame)throws Exception{
            requireScope();view.requireProductSearchWorkflowSource();requireObservation(view);
            if(productPending!=null){
                need(pendingReceipt!=null&&frame.started>=returnedAt&&!frame.id.equals(productPending.source.id),"NEW_PRODUCT_EFFECT_READ");
                boolean verified;
                if(productPending.initialBack())verified=frame.phase==ProductSearchWorkflow.Phase.HOME
                        ||frame.phase==ProductSearchWorkflow.Phase.EDITOR||frame.phase==ProductSearchWorkflow.Phase.RESULTS_ENTRY;
                else if("open_search".equals(productPending.role))verified=frame.phase==ProductSearchWorkflow.Phase.EDITOR;
                else if("query_field".equals(productPending.role))verified=frame.phase==ProductSearchWorkflow.Phase.EDITOR&&spec.query.equals(frame.query);
                else verified=frame.phase==ProductSearchWorkflow.Phase.RESULTS&&frame.independentVerified&&frame.queryVerified;
                if(verified){commit(view,frame.evidence(),pending!=null);productPending=null;}
            }
            if(productPending==null&&frame.independentVerified&&frame.queryVerified&&!finishSelected){
                need(verifiedInputs>=2&&frame.phase==ProductSearchWorkflow.Phase.RESULTS&&view.goalVerified,"ACTUAL_PRODUCT_GOAL_REQUIRED");
                finished=choose(view,Kind.FINISH,finishOptions(),true);finishSelected=true;
            }
        }
        void productTerminal(JSONObject terminal)throws Exception{
            if(Boolean.TRUE.equals(terminal.opt("goal_verified"))){
                requireScope();need(finishSelected&&finished!=null&&productPending==null&&verifiedInputs>=2,"PRODUCT_FINISH_BEFORE_TERMINAL");
                state=finished.next.clone();terminalVerified=true;
            }
            terminal.put("hcsn_policy",evidence());
        }
        void beforeCityDispatch(GeneralAppObservation view,FlightArrivalCityWorkflow.Plan plan,
                FlightArrivalCityWorkflow.Candidate candidate)throws Exception{
            requireScope();view.requireFlightCitySource();need(!product()&&macroIssued&&pendingFlightRole==null
                    &&productPending==null&&run.searchOrigin!=null&&!routingStarted,"ORIGINAL_FLIGHT_CITY_STEP");
            FlightArrivalCityWorkflow.Candidate actual=FlightArrivalCityWorkflow.current(plan,candidate.phase,
                    view.evidence.getJSONArray("nodes"),view.graph.window.id);
            need(candidate.node.equals(actual.node)&&candidate.path.equals(actual.path)&&candidate.label.equals(actual.label),"EXACT_CURRENT_CITY_ROLE");
            if(cityPlan==null)cityPlan=plan;else need(cityPlan==plan,"SAME_ORIGINAL_CITY_PLAN");
            Kind kind=FlightArrivalCityWorkflow.OPEN.equals(candidate.phase)?Kind.FLIGHT_CITY_OPEN:Kind.FLIGHT_CITY_SELECT;
            List<Option> options=new ArrayList<>();options.add(option(view,kind,candidate.node));
            pending=choose(view,kind,options,false);pendingFlightRole=candidate.phase;
        }
        void afterCityDispatch(FlightArrivalCityWorkflow.Candidate candidate,JSONObject receipt)throws Exception{
            requireScope();need(pending!=null&&candidate.phase.equals(pendingFlightRole)&&candidate.node.equals(pending.node)
                    &&pendingReceipt==null,"ORIGINAL_CITY_DISPATCH_MATCH");
            requireAccepted(receipt,pending.observation,pending.graph,"click",pending.node,true);
            pendingReceipt=new JSONObject(receipt.toString());returnedAt=receipt.getLong("finished_elapsed_ms");
        }
        void afterCityCapture(GeneralAppObservation view,FlightArrivalCityWorkflow.Plan plan)throws Exception{
            requireScope();view.requireFlightCitySource();requireObservation(view);
            if(pendingFlightRole==null)return;
            need(plan==cityPlan&&pending!=null&&pendingReceipt!=null,"ORIGINAL_PENDING_CITY_EFFECT");
            FlightArrivalCityWorkflow.requireSameScope(plan.source,view.evidence,returnedAt,SystemClock.elapsedRealtime(),run.workDeadline());
            CtripFlightFields.Page page=CtripFlightFields.inspect(view.evidence.getJSONArray("nodes"),view.graph.window.id);
            if(FlightArrivalCityWorkflow.OPEN.equals(pendingFlightRole)){
                if(CtripFlightFields.FORM.equals(page.phase))return;
                FlightArrivalCityWorkflow.Candidate target=FlightArrivalCityWorkflow.picker(view.evidence.getJSONArray("nodes"),view.graph.window.id,spec.to);
                commit(view,new JSONObject().put("actual_picker",target.evidence()),true);pendingFlightRole=null;
            }else if(FlightArrivalCityWorkflow.SELECT.equals(pendingFlightRole)&&CtripFlightFields.FORM.equals(page.phase)){
                JSONObject proof=FlightArrivalCityWorkflow.readback(plan,view.evidence);commit(view,proof,true);pendingFlightRole=null;
            }
        }
        void beforeDateTool(GeneralAppObservation view)throws Exception{
            requireScope();view.requireCalendarSource();need(!product()&&macroIssued&&routingComplete
                    &&routedPending==null&&routedReceipt==null&&pendingFlightRole==null&&productPending==null,"ONE_DATE_TOOL_PROPOSAL");
            CtripFlightFields.Page page=CtripFlightFields.inspect(view.evidence.getJSONArray("nodes"),view.graph.window.id);
            need(CtripFlightFields.FORM.equals(page.phase)&&GeneralAppCalendarDateTool.matchingForm(page.form,fieldsLiteral()),"CURRENT_ROUTE_FOR_DATE_TOOL");
            List<Option> options=new ArrayList<>();options.add(option(view,Kind.FLIGHT_DATE_TOOL,page.form.date.id));
            pending=choose(view,Kind.FLIGHT_DATE_TOOL,options,false);pendingFlightRole="date_tool";
        }
        void afterDateOpen(JSONObject receipt)throws Exception{
            requireScope();need("date_tool".equals(pendingFlightRole)&&pending!=null&&pendingReceipt==null,"ONE_DATE_OPEN_RETURN");
            requireAccepted(receipt,pending.observation,pending.graph,"click",pending.node,true);
            pendingReceipt=new JSONObject(receipt.toString());returnedAt=receipt.getLong("finished_elapsed_ms");
        }
        void discardedDateOpening(GeneralAppCalendarDateTool.UnclaimedOpeningFrameChanged witness)throws Exception{
            requireScope();need(witness!=null&&witness.child.grant.run==run&&"date_tool".equals(pendingFlightRole)
                    &&pending!=null&&pendingReceipt==null&&run.actions==witness.child.grant.initialActions,
                    "ONLY_ORIGINAL_UNCLAIMED_CALENDAR_REJECTION");
            events.put(new JSONObject().put("kind","original_calendar_preclaim_rejection_discarded")
                    .put("observation_id",pending.observation).put("numeric_state_committed",false)
                    .put("replay_permission_from_this_policy",false));pending=null;pendingFlightRole=null;
        }
        void dateToolEffect(GeneralAppObservation view,JSONObject terminal)throws Exception{
            requireScope();requireObservation(view);need("date_tool".equals(pendingFlightRole)&&pending!=null&&pendingReceipt!=null
                    &&view.started>=returnedAt&&!view.id.equals(pending.observation)
                    &&Boolean.TRUE.equals(terminal.opt("date_selected_and_read_back")),"INDEPENDENT_DATE_TOOL_EFFECT");
            CtripFlightFields.Page page=CtripFlightFields.inspect(view.evidence.getJSONArray("nodes"),view.graph.window.id);
            need(CtripFlightFields.FORM.equals(page.phase)&&GeneralAppCalendarDateTool.matchingForm(page.form,fieldsLiteral())
                    &&page.form.matches(spec.from,spec.to,java.time.LocalDate.parse(spec.date)),"DATE_TOOL_LITERAL_READBACK");
            commit(view,terminal,true);verifiedInputs++;pendingFlightRole=null;
            events.put(new JSONObject().put("kind","original_local_ocr_date_selection_substep")
                    .put("model_issued_coordinates",false).put("fake_clickable_date_node",false)
                    .put("controlled_by_existing_calendar_grant",true));
        }
        void beforeFlightQuery(GeneralAppObservation view)throws Exception{
            requireScope();view.requireFlightQuerySource();need(!product()&&macroIssued&&routingComplete
                    &&routedPending==null&&routedReceipt==null&&pendingFlightRole==null&&productPending==null,"ONE_FLIGHT_QUERY_PROPOSAL");
            JSONObject form=GeneralAppFlightQueryTool.verifiedForm(view.evidence,fieldsLiteral());
            List<Option> options=new ArrayList<>();options.add(option(view,Kind.FLIGHT_QUERY,form.getString("query_node_id")));
            pending=choose(view,Kind.FLIGHT_QUERY,options,false);pendingFlightRole="flight_query";
        }
        void afterFlightQueryDispatch(JSONObject receipt)throws Exception{
            requireScope();need("flight_query".equals(pendingFlightRole)&&pending!=null&&pendingReceipt==null,"ONE_QUERY_RETURN");
            requireAccepted(receipt,pending.observation,pending.graph,"click",pending.node,true);
            pendingReceipt=new JSONObject(receipt.toString());returnedAt=receipt.getLong("finished_elapsed_ms");
        }
        void verifiedFlightResult(GeneralAppObservation view)throws Exception{
            requireScope();requireObservation(view);need("flight_query".equals(pendingFlightRole)&&pending!=null&&pendingReceipt!=null
                    &&view.started>=returnedAt&&!view.id.equals(pending.observation)&&view.goalVerified
                    &&Boolean.TRUE.equals(view.flightResult.opt("verified")),"FRESH_INDEPENDENT_FLIGHT_RESULT");
            commit(view,view.flightResult,true);pendingFlightRole=null;
            finished=choose(view,Kind.FINISH,finishOptions(),true);finishSelected=true;
        }
        void flightTerminal(JSONObject terminal)throws Exception{
            if(Boolean.TRUE.equals(terminal.opt("independent_result_verified"))){
                requireScope();need(finishSelected&&finished!=null&&pendingFlightRole==null,"FLIGHT_FINISH_BEFORE_TERMINAL");
                state=finished.next.clone();terminalVerified=true;
            }
            terminal.put("hcsn_policy",evidence());
        }
        private void requireObservation(GeneralAppObservation view)throws Exception{
            requireScope();need(view!=null&&view.run==run&&view.graph.run==run&&view.graph.window.display==resource.display
                    &&Boolean.TRUE.equals(view.evidence.opt("complete"))&&run.task.equals(view.evidence.optString("task_id"))
                    &&run.intent.ownerSha256.equals(view.evidence.optString("owner_sha256"))
                    &&resource.generation.equals(view.evidence.optString("generation"))
                    &&targetSha.equals(view.evidence.optString("target_sha256"))
                    &&authorizationSha.equals(view.evidence.optString("authorization_sha256"))
                    &&spec.packageName.equals(view.evidence.optString("package"))
                    &&view.evidence.optInt("physical_input_count",-1)==0,"REAL_COMPLETE_SAME_OWNER_OBSERVATION");
            view.graph.requireWindowCurrent();
        }
        private Option option(GeneralAppObservation view,Kind kind,String node)throws Exception{
            need(node!=null,"CURRENT_ROLE_NODE_MISSING");JSONObject actual=null;JSONArray rows=view.evidence.getJSONArray("nodes");
            for(int i=0;i<rows.length();i++){JSONObject row=rows.getJSONObject(i);if(node.equals(row.getString("id"))){need(actual==null,"DUPLICATE_NODE");actual=row;}}
            boolean edit=kind==Kind.PRODUCT_TYPE||kind==Kind.FLIGHT_ROUTE_TYPE;
            need(actual!=null&&actual.optBoolean("visible")&&actual.optBoolean("enabled")&&!actual.optBoolean("password")
                    &&actual.optInt("window",-1)==view.graph.window.id&&(edit?view.edits:view.clicks).containsKey(node)
                    &&(edit||"ordinary_local_navigation".equals(view.risks.get(node))),"ACTUAL_ALLOWED_AX_ROLE");
            return new Option(kind,node,actual);
        }
        private List<Option> finishOptions(){List<Option> list=new ArrayList<>();list.add(new Option(Kind.FINISH,null,null));return list;}
        private Selection choose(GeneralAppObservation view,Kind expected,List<Option> roles,boolean goal)throws Exception{
            requireObservation(view);need(roles!=null&&!roles.isEmpty()&&roles.size()<=32,"BOUNDED_REAL_ROLE_CANDIDATES");
            long now=SystemClock.elapsedRealtime(),deadline=Math.min(originalTask.taskDeadlineElapsedMillis,view.completed+MAX_OBSERVATION_AGE_MS);
            if(routingStarted&&!routingComplete)deadline=Math.min(deadline,routingDeadline);
            if(routedPreparation!=null){
                need(routedPreparation.source==view&&routedPending==null&&routedReceipt==null
                        &&!routedDispatchInFlight,"PREPARED_ROUTE_MODEL_SOURCE_REQUIRED");
                routedPreparation.live();
                routedPreparation.lease.prepared(this,view,view.before,view.after,now);
                deadline=Math.min(deadline,routedPreparation.lease.inputDeadline);
            }
            need(now>=view.completed&&now<deadline,"ACTUAL_OBSERVATION_EXPIRED");
            List<Option> choices=new ArrayList<>(roles);choices.add(new Option(Kind.OBSERVE,null,null));
            float[] parent=state.clone();float best=-Float.MAX_VALUE,second=-Float.MAX_VALUE;
            Option winner=null;HcsnStep winnerValue=null;JSONObject winnerEvidence=null;
            for(Option candidate:choices){
                need(candidate.kind==expected||candidate.kind==Kind.OBSERVE,"UNRESOLVED_SEMANTIC_ROLE");
                requireObservation(view);need(SystemClock.elapsedRealtime()<deadline,"EXPIRED_BEFORE_FORWARD");
                float[] feature=features(view,candidate,expected,goal,roles.size(),now);
                HcsnStep value=run.hcsnForward(originalTask,feature.clone(),parent.clone(),deadline);forwardCalls++;
                HcsnModel.validateState(value.state);need(value.heads!=null&&value.heads.length==28,"HEAD_SHAPE");
                for(float f:value.heads)need(HcsnModel.finite(f),"NONFINITE_HEAD");
                requireObservation(view);need(SystemClock.elapsedRealtime()<deadline&&CHECKPOINT.equals(adapter.modelSha256())
                        &&EDIT_EPOCH==adapter.editEpoch(),"LATE_OR_CHANGED_MODEL_RESULT");
                float score=value.heads[candidate.kind.head]-value.heads[27];need(HcsnModel.finite(score),"NONFINITE_SCORE");
                JSONObject event=new JSONObject().put("kind","actual_hcsn_numeric_candidate").put("task_id",run.task)
                        .put("observation_id",view.id).put("graph_sha256",view.graph.sha256).put("role",candidate.kind.name())
                        .put("node_id",candidate.node==null?JSONObject.NULL:candidate.node).put("checkpoint_sha256",CHECKPOINT)
                        .put("edit_epoch",EDIT_EPOCH).put("features",array(feature)).put("parent_state",array(parent))
                        .put("next_state",array(value.state)).put("heads",array(value.heads)).put("score",(double)score)
                        .put("selected_head_index",candidate.kind.head).put("abstain_head_index",27)
                        .put("elapsed_nanos",value.elapsedNanos).put("original_deadline_elapsed_ms",deadline)
                        .put("same_parent_state_for_all_candidates",true).put("grants_input_authority",false);
                events.put(event);
                if(score>best){second=best;best=score;winner=candidate;winnerValue=value;winnerEvidence=event;}
                else if(score>second)second=score;
            }
            need(winner!=null&&best>=MINIMUM_SCORE&&best-second>=MINIMUM_MARGIN,"LOW_SCORE_OR_AMBIGUOUS_MARGIN");
            need(winner.kind==expected,"MODEL_SELECTED_OBSERVE_NO_INPUT");phaseDecisions++;
            winnerEvidence.put("selected",true).put("margin",(double)(best-second)).put("minimum_score",(double)MINIMUM_SCORE).put("minimum_margin",(double)MINIMUM_MARGIN);
            return new Selection(winner,view,winnerValue,winnerEvidence,deadline);
        }
        private float[] features(GeneralAppObservation view,Option c,Kind phase,boolean goal,int roleCount,long now)throws Exception{
            float[] x=new float[32];x[0]=1;x[product()?3:2]=1;
            if(phase==Kind.PRODUCT_OPEN||phase==Kind.FLIGHT_ROUTE_ENTRY)x[4]=1;else if(phase==Kind.FINISH)x[7]=1;else x[5]=1;
            if(c.actual!=null){x[8]=c.actual.optBoolean("visible")?1:0;x[9]=c.actual.optBoolean("enabled")?1:0;
                x[10]=c.actual.optBoolean("editable")?1:0;x[11]=c.actual.optBoolean("clickable")?1:0;x[12]=c.actual.optBoolean("scrollable")?1:0;}
            x[13]=view.grammar().actions.contains("back")?1:0;x[14]=x[15]=x[16]=1;
            x[17]=c.kind==Kind.PRODUCT_TYPE||c.kind==Kind.FLIGHT_CITY_SELECT||c.kind==Kind.FLIGHT_DATE_TOOL
                    ||c.kind==Kind.FLIGHT_ROUTE_TYPE||c.kind==Kind.FLIGHT_ROUTE_SELECT?1:0;
            x[18]=goal?1:0;x[19]=verifiedInputs>0?1:0;x[c.kind.head]=1;x[24]=roleCount>1?.5f:0;
            int budget=run.intent.budget.maxRounds;need(budget>0&&run.actions>=0&&run.actions<=budget,"ACTUAL_INPUT_BUDGET");
            x[25]=(float)(budget-run.actions)/budget;
            x[26]=(float)((double)(originalTask.taskDeadlineElapsedMillis-now)/(originalTask.taskDeadlineElapsedMillis-began));
            x[27]=c.kind==Kind.OBSERVE||c.kind==Kind.FINISH?0:(c.kind==Kind.FLIGHT_DATE_TOOL?2f:1f)/budget;
            x[28]=0;x[29]=1;x[30]=0;x[31]=1;HcsnModel.validateInput(x);return x;
        }
        private void requireAccepted(JSONObject receipt,String observation,String graph,String action,String node,boolean freshSource)throws Exception{
            need(receipt!=null&&"hepta.general-app-action-attempt.v1".equals(receipt.optString("schema"))
                    &&run.task.equals(receipt.optString("task_id"))&&run.intent.ownerSha256.equals(receipt.optString("owner_sha256"))
                    &&authorizationSha.equals(receipt.optString("authorization_sha256"))&&targetSha.equals(receipt.optString("target_sha256"))
                    &&resource.generation.equals(receipt.optString("generation"))&&resource.display==receipt.optInt("display_id",-1)
                    &&modelRunId.equals(receipt.optString("model_run_id"))&&accepted.modelReceiptSha256.equals(receipt.optString("model_receipt_sha256"))
                    &&observation.equals(receipt.optString("observation_id"))
                    &&graph.equals(receipt.optString(freshSource?"source_graph_sha256":"graph_sha256"))
                    &&action.equals(receipt.optString("action"))&&(node==null||node.equals(receipt.optString(freshSource?"proposed_node_id":"node_id")))
                    &&Boolean.TRUE.equals(receipt.opt("accepted"))&&Boolean.TRUE.equals(receipt.opt("dispatch_attempted"))
                    &&Boolean.FALSE.equals(receipt.opt("physical_input"))&&"tool_workflow".equals(receipt.optString("actor_kind"))
                    &&Boolean.FALSE.equals(receipt.opt("model_issued"))&&!receipt.has("error"),"ACTUAL_ORIGINAL_DISPATCH_RECEIPT");
            need(receipt.getLong("finished_elapsed_ms")<=SystemClock.elapsedRealtime(),"RETURN_CLOCK");
        }
        private void commit(GeneralAppObservation view,JSONObject proof,boolean numeric)throws Exception{
            requireObservation(view);need(pendingReceipt!=null&&view.started>=returnedAt
                    &&!view.id.equals(pendingReceipt.getString("observation_id")),"FRESH_EFFECT_BEFORE_COMMIT");
            if(numeric){need(pending!=null,"PENDING_NUMERIC_BRANCH");state=pending.next.clone();}
            appendEffectRecord(view.id,view.graph.sha256,hash(pendingReceipt.toString()),proof,numeric);
            verifiedInputs++;pending=null;pendingReceipt=null;
        }
        private void appendEffectRecord(String observation,String graph,String receiptSha,JSONObject proof,boolean numeric)throws Exception{
            events.put(new JSONObject().put("kind","independent_effect_readback").put("observation_id",observation)
                    .put("graph_sha256",graph).put("accepted_receipt_sha256",receiptSha)
                    .put("proof",immutableProof(proof)).put("numeric_state_committed",numeric).put("state_sha256",HcsnModel.floatHash(state)));
        }
        JSONObject evidence()throws Exception{
            return new JSONObject().put("schema","hepta.hcsn-search-workflow-policy.v1").put("tool",spec.tool)
                    .put("model_run_id",modelRunId).put("checkpoint_sha256",CHECKPOINT).put("edit_epoch",EDIT_EPOCH)
                    .put("actual_gpu_forward_calls",forwardCalls).put("phase_decisions",phaseDecisions)
                    .put("independently_verified_inputs",verifiedInputs).put("terminal_goal_verified",terminalVerified)
                    .put("state_sha256",HcsnModel.floatHash(state)).put("events",new JSONArray(events.toString()))
                    .put("language_model_generated_parameters",false).put("general_language_model_claimed",false)
                    .put("tool_internal_steps_retain_original_scope",true).put("external_model_used",false).put("old_llm_used",false);
        }
        private Kind routeKind(GeneralAppHcsnFlightRoute.Plan p){
            switch(p.role){
                case PRE_FORM:return Kind.FLIGHT_ROUTE_ENTRY;
                case OPEN_CITY:return Kind.FLIGHT_ROUTE_OPEN;
                case TYPE_CITY:return Kind.FLIGHT_ROUTE_TYPE;
                case SELECT_CITY:return Kind.FLIGHT_ROUTE_SELECT;
                default:throw new IllegalStateException("HCSN_FLIGHT_NO_ACTION_FOR_READY_FORM");
            }
        }
        private GeneralAppHcsnFlightRoute.Plan routePlan(GeneralAppObservation view)throws Exception{
            requireObservation(view);requireLatestRouteView(view);
            return GeneralAppHcsnFlightRoute.inspect(owner,resource.target().packageName,resource.target().profile.userId,
                    resource.target().versionCode,resource.target().apkHashes.get("base"),view.evidence,
                    view.clicks.keySet(),view.edits.keySet(),view.labels.labels,view.risks);
        }
        private void requireLatestRouteView(GeneralAppObservation view)throws Exception{
            need(view!=null&&!view.graph.closed,"ROUTING_CLOSED_VIEW");
            GeneralAppSession.LastObservation.Snapshot latest=run.lastObservation.snapshot();
            need(latest!=null&&view.id.equals(latest.id),"ROUTING_NEWER_FRAME_EXISTS");
            need(CHECKPOINT.equals(adapter.modelSha256())&&adapter.editEpoch()==EDIT_EPOCH,"ROUTING_CHECKPOINT_CHANGED");
        }
        void prepareFlightForm()throws Exception{
            requireScope();need(!product()&&macroIssued&&accepted!=null&&!routingStarted&&run.searchOrigin!=null
                    &&run.hcsnSearchProposal==accepted&&run.calendarReadGrant==null&&pending==null
                    &&pendingFlightRole==null&&productPending==null,"ONE_ORIGINAL_FLIGHT_PREPARATION");
            run.searchOrigin.requireCurrent();routingStarted=true;
            routingDeadline=Math.min(originalTask.taskDeadlineElapsedMillis,SystemClock.elapsedRealtime()+45000);
            GeneralAppObservation current=null;GeneralAppHcsnFlightRoute.Plan awaitingSearch=null;
            try{
                current=GeneralAppObservation.capture(run);routingReads++;
                while(true){
                    requireScope();need(SystemClock.elapsedRealtime()<routingDeadline,"ROUTING_BUDGET_EXPIRED");
                    GeneralAppHcsnFlightRoute.Plan plan=routePlan(current);
                    if(awaitingSearch!=null){
                        if(plan==null){GeneralAppObservation next=awaitCityResult(current,awaitingSearch);current.close();current=next;plan=routePlan(current);}
                        need(plan!=null&&plan.role==GeneralAppHcsnFlightRoute.Role.SELECT_CITY
                                &&awaitingSearch.field.equals(plan.field)&&awaitingSearch.literal.equals(plan.literal),"NEW_LITERAL_CITY_RESULT_REQUIRED");
                        awaitingSearch=null;
                    }
                    need(plan!=null,"CURRENT_ROUTING_LAYOUT_UNSUPPORTED");
                    if(plan.role==GeneralAppHcsnFlightRoute.Role.FORM_READY){
                        CtripFlightFields.Page page=CtripFlightFields.inspect(current.evidence.getJSONArray("nodes"),current.graph.window.id);
                        need(GeneralAppCalendarDateTool.matchingForm(page.form,fieldsLiteral())&&routedPending==null&&routedReceipt==null,
                                "CURRENT_FULL_ROUTE_BEFORE_DATE_TOOL");
                        routingFinalForm=GeneralAppHcsnFlightRoute.formValues(page.form).put("observation_id",current.id)
                                .put("graph_sha256",current.graph.sha256).put("date_verified",false).put("business_goal_verified",false);
                        routingComplete=true;return;
                    }
                    need(routedInputs<9&&run.actions+4<=run.intent.budget.maxRounds
                            &&run.modelRounds<run.intent.budget.maxRounds-1,"RESERVE_ORIGINAL_CALENDAR_AND_QUERY_SLOTS");
                    need(!routedOneUseKeys.contains(plan.oneUseKey()),"ROUTED_ACTION_CANNOT_REPLAY");
                    final GeneralAppObservation anchor=current;
                    RecoveredRoute prepared=prepareRoutedInput(anchor,plan,routingDeadline);
                    current=prepared.view;plan=prepared.plan;
                    try{
                        try{dispatchRoute(current,plan);}
                        finally{retireRoutedPreparation();}
                    }catch(Exception stale){
                        RecoveredRoute recovered=recoverUnclaimedHomeRead(current,plan,stale);
                        if(recovered==null)throw stale;
                        current.close();current=recovered.view;plan=recovered.plan;
                    }finally{anchor.close();}
                    GeneralAppObservation next=awaitRouteEffect(current,plan);current.close();current=next;
                    if(plan.role==GeneralAppHcsnFlightRoute.Role.TYPE_CITY)awaitingSearch=plan;
                }
            }finally{if(current!=null)current.close();}
        }
        private JSONObject routeEffect(GeneralAppHcsnFlightRoute.Plan plan,GeneralAppObservation view)throws Exception{
            requireObservation(view);requireLatestRouteView(view);
            return GeneralAppHcsnFlightRoute.effect(plan,owner,resource.target().packageName,resource.target().profile.userId,
                    resource.target().versionCode,resource.target().apkHashes.get("base"),view.evidence,
                    view.clicks.keySet(),view.edits.keySet(),view.labels.labels,view.risks);
        }
        private void sameRoutedEffectScope(GeneralAppObservation source,GeneralAppObservation current,long returned)throws Exception{
            requireObservation(current);requireLatestRouteView(current);
            need(current.started>=returned&&!current.id.equals(source.id)&&current.completed<=SystemClock.elapsedRealtime(),"ROUTED_FRESH_EFFECT_READ");
            JSONObject a=source.evidence.getJSONObject("window_after"),b=current.evidence.getJSONObject("window_after");
            for(String key:new String[]{"display_id","task_id","parent_task_id","full_uid","user_id","user_serial"})
                need(a.getInt(key)==b.getInt(key),"ROUTED_EFFECT_OWNERSHIP_CHANGED");
            need(a.getString("task_token_id").equals(b.getString("task_token_id")),"ROUTED_EFFECT_TASK_CHANGED");
        }
        private GeneralAppObservation awaitRouteEffect(GeneralAppObservation source,GeneralAppHcsnFlightRoute.Plan plan)throws Exception{
            need(routedPending!=null&&routedReceipt!=null,"ROUTED_ACCEPTED_INPUT_REQUIRED");
            long returned=routedReceipt.getLong("finished_elapsed_ms");
            long limit=Math.min(routingDeadline,SystemClock.elapsedRealtime()+8000);
            for(int i=0;i<8&&SystemClock.elapsedRealtime()<limit;i++){
                requireScope();GeneralAppObservation next=GeneralAppObservation.capture(run);routingReads++;boolean keep=false;
                try{
                    sameRoutedEffectScope(source,next,returned);JSONObject proof=routeEffect(plan,next);
                    events.put(new JSONObject().put("kind","routed_fresh_effect_read").put("observation_id",next.id)
                            .put("graph_sha256",next.graph.sha256).put("expected",plan.evidence())
                            .put("actual_effect_verified",proof!=null).put("numeric_state_committed",false));
                    if(proof!=null){
                        state=routedPending.selection.next.clone();verifiedInputs++;
                        events.put(new JSONObject().put("kind","routed_actual_effect_commit").put("model_run_id",routedPending.modelRun)
                                .put("accepted_receipt_sha256",hash(routedReceipt.toString())).put("proof",immutableProof(proof))
                                .put("numeric_state_committed",true).put("state_sha256",HcsnModel.floatHash(state)));
                        routedPending=null;routedReceipt=null;keep=true;return next;
                    }
                }finally{if(!keep)next.close();}
                pauseRoute(limit);
            }
            throw new IllegalStateException("HCSN_FLIGHT_EFFECT_NOT_VERIFIED_NO_REPLAY");
        }
        private GeneralAppObservation awaitCityResult(GeneralAppObservation source,GeneralAppHcsnFlightRoute.Plan typed)throws Exception{
            long limit=Math.min(routingDeadline,SystemClock.elapsedRealtime()+8000);
            for(int i=0;i<8&&SystemClock.elapsedRealtime()<limit;i++){
                pauseRoute(limit);GeneralAppObservation next=GeneralAppObservation.capture(run);routingReads++;boolean keep=false;
                try{
                    sameRoutedEffectScope(source,next,source.completed);
                    need(routeEffect(typed,next)!=null,"CURRENT_CITY_QUERY_TEXT_CHANGED");
                    GeneralAppHcsnFlightRoute.Plan plan=routePlan(next);
                    boolean selected=plan!=null&&plan.role==GeneralAppHcsnFlightRoute.Role.SELECT_CITY
                            &&typed.field.equals(plan.field)&&typed.literal.equals(plan.literal);
                    events.put(new JSONObject().put("kind","city_result_read_only_wait").put("observation_id",next.id)
                            .put("graph_sha256",next.graph.sha256).put("unique_original_offered_city",selected)
                            .put("numeric_state_committed",false).put("input_replayed",false));
                    if(selected){keep=true;return next;}
                }finally{if(!keep)next.close();}
            }
            throw new IllegalStateException("HCSN_FLIGHT_CURRENT_CITY_RESULT_NOT_AVAILABLE");
        }
        private void pauseRoute(long limit)throws Exception{
            requireScope();long remaining=limit-SystemClock.elapsedRealtime();
            need(remaining>0,"ROUTING_READ_DEADLINE");Thread.sleep(Math.min(200,remaining));requireScope();
        }
        /** Full read-only ACTION preparation precedes this input's numerical
         * selection. The caller retains the old anchor until dispatch returns.
         * A failed preparation cannot issue a proposal or retry an input. */
        private RecoveredRoute prepareRoutedInput(GeneralAppObservation anchor,
                GeneralAppHcsnFlightRoute.Plan previous,long originalLimit)throws Exception{
            requireScope();requireObservation(anchor);run.searchOrigin.requireCurrent();
            need(routingStarted&&!routingComplete&&routedPending==null&&routedReceipt==null
                    &&!routedDispatchInFlight&&routedPreparation==null&&previous!=null
                    &&previous.sourceId.equals(anchor.id)&&previous.sourceGraph.equals(anchor.graph.sha256),
                    "ONE_UNSELECTED_ROUTE_PREPARATION");
            final int oldActions=run.actions,oldDecisions=phaseDecisions,oldForwards=forwardCalls;
            final int oldInputs=verifiedInputs,oldConsumed=run.consumedAttempts.size();
            final int oldModelRounds=run.modelRounds,oldRoutedInputs=routedInputs;
            final String parent=HcsnModel.floatHash(state);
            final GeneralAppSession.DispatchGate.UnclaimedBoundary boundary=run.dispatchGate.unclaimedBoundary();
            final long start=SystemClock.elapsedRealtime();
            final long deadline=Math.min(Math.min(originalLimit,routingDeadline),
                    GeneralAppObservation.actionPreparationDeadline(start,anchor.started,
                            originalTask.taskDeadlineElapsedMillis,resource.expires));
            GeneralAppObservation fresh=GeneralAppHcsnFlightPreparedInput.prepare(run,deadline);routingReads++;
            GeneralAppHcsnFlightPreparedInput preparation=null;boolean keep=false;
            try{
                requireObservation(fresh);requireLatestRouteView(fresh);
                need(boundary.unchanged()&&routedPending==null&&routedReceipt==null&&!routedDispatchInFlight
                        &&run.actions==oldActions&&phaseDecisions==oldDecisions&&forwardCalls==oldForwards
                        &&verifiedInputs==oldInputs&&run.consumedAttempts.size()==oldConsumed
                        &&run.modelRounds==oldModelRounds&&routedInputs==oldRoutedInputs
                        &&parent.equals(HcsnModel.floatHash(state))&&fresh.started>=start&&fresh.completed<deadline,
                        "ROUTE_PREPARATION_CHANGED_BEFORE_MODEL");
                GeneralAppHcsnFlightRoute.Plan next=routePlan(fresh);
                need(GeneralAppHcsnFlightPreparedInput.sameRole(previous,next),"PREPARED_ROUTE_CURRENT_ROLE_REQUIRED");
                preparation=new GeneralAppHcsnFlightPreparedInput(this,anchor,fresh,next,boundary,start,deadline,
                        oldActions,oldDecisions,oldForwards,oldInputs,oldConsumed,oldModelRounds,oldRoutedInputs,parent);
                events.put(preparation.evidence().put("kind","routing_prepared_before_model")
                        .put("prior_role",previous.evidence()).put("prepared_role",next.evidence()));
                routedPreparation=preparation;keep=true;return new RecoveredRoute(fresh,next);
            }finally{if(!keep){if(preparation!=null)preparation.close();fresh.close();}}
        }
        private void retireRoutedPreparation(){
            GeneralAppHcsnFlightPreparedInput old=routedPreparation;routedPreparation=null;
            if(old!=null)old.close();
        }
        private boolean preparedRoutedProgressCurrent(Routed selected){
            GeneralAppHcsnFlightPreparedInput p=routedPreparation;
            return p!=null&&selected!=null&&p.request==this&&p.source==selected.source&&p.plan==selected.plan
                    &&p.anchor!=p.source&&Thread.currentThread()==thread&&!cancelled&&p.boundary.unchanged()
                    &&routedPending==selected&&routedReceipt==null&&routedDispatchInFlight
                    &&run.actions==p.actions&&verifiedInputs==p.verifiedInputs
                    &&run.consumedAttempts.size()==p.consumedAttempts&&phaseDecisions==p.decisions+1
                    &&forwardCalls==p.forwards+2&&run.modelRounds==p.modelRounds+1
                    &&routedInputs==p.routedInputs+1&&p.stateSha.equals(HcsnModel.floatHash(state));
        }
        GeneralAppHcsnFlightPreparedInput requirePreparedRoutedSelection(GeneralAppObservation source,
                ActionDecision action,String model)throws Exception{
            if(routedPreparation==null)return null;
            requireRoutedOrigin(source,action,model,true);
            need(preparedRoutedProgressCurrent(routedPending)&&routedPreparation.source==source
                    &&source.before==routedPreparation.before&&source.after==routedPreparation.after,
                    "PREPARED_ROUTE_ORIGINAL_SELECTION_REQUIRED");
            return routedPreparation;
        }
        private void dispatchRoute(GeneralAppObservation view,GeneralAppHcsnFlightRoute.Plan plan)throws Exception{
            requireScope();requireObservation(view);requireLatestRouteView(view);run.searchOrigin.requireCurrent();
            need(routingStarted&&!routingComplete&&routedPending==null&&routedReceipt==null&&!routedDispatchInFlight
                    &&plan.sourceId.equals(view.id)&&plan.sourceGraph.equals(view.graph.sha256),"ONE_LIVE_ROUTING_PROPOSAL");
            Kind kind=routeKind(plan);List<Option> options=new ArrayList<>();options.add(option(view,kind,plan.node));
            Selection selected=choose(view,kind,options,false);
            need(plan.node.equals(selected.node)&&plan.label.equals(view.labels.labels.get(selected.node)),"ORIGINAL_ROUTED_ROLE_PAIR");
            String id=UUID.randomUUID().toString().replace("-","");boolean type=plan.role==GeneralAppHcsnFlightRoute.Role.TYPE_CITY;
            JSONObject typed=new JSONObject().put("action",type?"type":"click").put("observation_id",view.id)
                    .put("package",spec.packageName).put("node_label",plan.label).put("node_id",plan.node);
            if(type)typed.put("text",plan.literal);
            ActionDecision action=ActionDecision.parse(typed.toString(),view.grammar().schema);
            need(action.toolChildOrigin==null&&!action.visualPoint()&&plan.node.equals(action.nodeId)
                    &&plan.label.equals(action.nodeLabel)&&(!type||plan.literal.equals(action.text)),"EXACT_TYPED_ROUTED_ACTION");
            JSONObject packet=new JSONObject().put("schema","hepta.hcsn-flight-routing-proposal.v1")
                    .put("task_id",run.task).put("owner_sha256",run.intent.ownerSha256).put("model_run_id",id)
                    .put("parent_model_run_id",modelRunId).put("parent_model_receipt_sha256",accepted.modelReceiptSha256)
                    .put("checkpoint_sha256",CHECKPOINT).put("edit_epoch",EDIT_EPOCH).put("runtime_generation",runtime.id)
                    .put("generation",resource.generation).put("display_id",resource.display).put("target_sha256",targetSha)
                    .put("observation_id",view.id).put("graph_sha256",view.graph.sha256).put("role_contract",plan.evidence())
                    .put("typed_proposal",typed).put("actual_numeric_selection",selected.evidence)
                    .put("language_model_generated_text",false).put("parameters_are_original_owner_literals",true)
                    .put("grants_action_authority",false).put("external_model_used",false).put("old_llm_used",false);
            String wire=packet.toString(),sha=hash(wire);
            MobiMindPrivateFiles.writeNew(new File(resource.directory,"hcsn-flight-route-proposal-"+id+".json"),wire.getBytes(StandardCharsets.UTF_8));
            routedPending=new Routed(selected,plan,view,action,id,sha);routedOneUseKeys.add(plan.oneUseKey());
            need(routedPreparation!=null&&routedPreparation.source==view&&routedPreparation.plan==plan,
                    "PREPARED_ROUTE_BEFORE_DISPATCH_REQUIRED");
            routedPreparation.select(action,id);
            events.put(routedPreparation.evidence().put("kind","prepared_route_proposal_selected")
                    .put("model_run_id",id).put("numeric_proposal_sha256",sha)
                    .put("selection_deadline_elapsed_ms",selected.deadline));
            run.modelRounds++;int ordinal=run.actions+1;routedInputs++;routedDispatchInFlight=true;JSONObject receipt;
            routedOriginalAttempt=null;routedOriginalClaimSha=null;
            routedUnclaimedBoundary=null;
            try{routedUnclaimedBoundary=run.dispatchGate.unclaimedBoundary();receipt=view.dispatch(action,id);}
            finally{routedDispatchInFlight=false;}
            requireScope();requireRoutedReturned(receipt);
            routedReceipt=new JSONObject(receipt.toString());
            run.actionHistory.record(ordinal,view.evidence,action,id,receipt);
            run.readTask.accepted(view.evidence,receipt,action.text);run.calculator.accepted(view.evidence,receipt,action.text);
            run.flight.accepted(view.evidence,receipt);run.product.accepted(view.evidence,receipt,action.text);
            events.put(new JSONObject().put("kind","routed_original_dispatch_returned").put("model_run_id",id)
                    .put("numeric_proposal_sha256",sha).put("receipt",new JSONObject(receipt.toString()))
                    .put("numeric_state_committed",false));
        }
        /** The original dispatch stamp hook retains this live record. Serialized
         * copies never authorize recovery; the private CAS witness must match. */
        private void retainRoutedAttempt(JSONObject record)throws Exception{
            need(routedOriginalAttempt==null&&routedUnclaimedBoundary!=null&&routedUnclaimedBoundary.unchanged()
                    &&routedDispatchInFlight&&routedPending!=null&&routedReceipt==null
                    &&record!=null&&routedPending.modelRun.equals(record.optString("model_run_id"))
                    &&routedPending.receiptSha.equals(record.optString("model_receipt_sha256"))
                    &&Boolean.FALSE.equals(record.opt("dispatch_attempted"))&&record.opt("accepted")==JSONObject.NULL,
                    "ORIGINAL_UNCLAIMED_ROUTING_RECORD");
            routedOriginalAttempt=record;routedOriginalClaimSha=hash(record.toString());
        }
        private RecoveredRoute recoverUnclaimedHomeRead(GeneralAppObservation source,
                GeneralAppHcsnFlightRoute.Plan plan,Exception stale)throws Exception{
            if(!GeneralAppObservation.stale(stale)||routedHomeReadRecoveryUsed||product()||plan.role!=GeneralAppHcsnFlightRoute.Role.PRE_FORM
                    ||!"flight_home".equals(plan.phase)||routedInputs!=1||verifiedInputs!=0||run.actions!=0
                    ||!run.consumedAttempts.isEmpty()||routedDispatchInFlight||routedReceipt!=null
                    ||routedPending==null||routedPending.source!=source||routedPending.plan!=plan
                    ||routedOriginalAttempt==null||routedUnclaimedBoundary==null
                    ||!routedUnclaimedBoundary.unchanged()||GeneralAppObservation.initialRootRefreshStale(stale)
                    ||!"GENERAL_APP_NODE_REFRESH_STALE".equals(stale.getMessage()))return null;
            requireScope();run.searchOrigin.requireCurrent();
            JSONObject record=routedOriginalAttempt,read=record.optJSONObject("final_input_read");
            if(read==null||!Boolean.FALSE.equals(record.opt("dispatch_attempted"))||record.opt("accepted")!=JSONObject.NULL
                    ||!Boolean.FALSE.equals(record.opt("replay_allowed"))||!Boolean.FALSE.equals(record.opt("physical_input"))
                    ||!"GENERAL_APP_NODE_REFRESH_STALE".equals(record.optString("error"))
                    ||!Boolean.FALSE.equals(read.opt("complete"))||read.opt("graph_sha256")!=JSONObject.NULL
                    ||!Boolean.FALSE.equals(read.opt("proof_renewed"))||read.optInt("graph_reads",-1)!=1
                    ||!"same_live_ax_identity_and_subtree".equals(read.optString("target_continuity")))return null;
            Routed rejected=routedPending;
            need(run.task.equals(record.getString("task_id"))&&resource.generation.equals(record.getString("generation"))
                    &&run.intent.ownerSha256.equals(record.getString("owner_sha256"))
                    &&authorizationSha.equals(record.getString("authorization_sha256"))&&targetSha.equals(record.getString("target_sha256"))
                    &&rejected.modelRun.equals(record.getString("model_run_id"))&&rejected.receiptSha.equals(record.getString("model_receipt_sha256"))
                    &&source.id.equals(record.getString("observation_id"))&&source.graph.sha256.equals(record.getString("source_graph_sha256"))
                    &&plan.node.equals(record.getString("proposed_node_id"))&&"click".equals(record.getString("action"))
                    &&resource.display==record.getInt("display_id")&&source.graph.window.id==record.getInt("window_id")
                    &&source.graph.window.task==record.getInt("task_id_android")
                    &&routedOneUseKeys.size()==1&&routedOneUseKeys.contains(plan.oneUseKey()),"UNCLAIMED_HOME_ORIGINAL_JOIN");
            JSONObject owned=record.getJSONObject("window_ownership"),prior=source.evidence.getJSONObject("window_after");
            for(String key:new String[]{"display_id","window_id","task_id","parent_task_id","user_id","user_serial","full_uid"})
                need(prior.getInt(key)==owned.getInt(key),"UNCLAIMED_HOME_OWNER_CHANGED");
            need(prior.getString("task_token_id").equals(owned.getString("task_token_id")),"UNCLAIMED_HOME_TOKEN_CHANGED");
            need(owned.toString().equals(read.getJSONObject("original_window_ownership").toString())
                    &&record.getString("graph_sha256").equals(read.getString("expected_graph_sha256"))
                    &&source.graph.window.set.sha256.equals(read.getString("expected_window_set_sha256"))
                    &&plan.node.equals(read.getString("prepared_node_id")),"UNCLAIMED_HOME_FINAL_READ_JOIN");
            long failedAt=record.getLong("finished_elapsed_ms");
            long deadline=Math.min(Math.min(routingDeadline,originalTask.taskDeadlineElapsedMillis),
                    Math.min(read.getLong("original_preparation_deadline_elapsed_ms"),read.getLong("read_deadline_elapsed_ms")));
            need(read.getLong("started_elapsed_ms")>=source.completed
                    &&read.getLong("finished_elapsed_ms")>=read.getLong("started_elapsed_ms")
                    &&read.getLong("finished_elapsed_ms")<=failedAt
                    &&failedAt<=SystemClock.elapsedRealtime()&&SystemClock.elapsedRealtime()<deadline
                    &&deadline<=owned.getLong("expires_elapsed_ms"),"UNCLAIMED_HOME_ORIGINAL_READ_CLOCK");
            routedHomeReadRecoveryUsed=true;
            need(routedUnclaimedBoundary.consume(),"UNCLAIMED_HOME_CAS_WITNESS_CHANGED");
            String resultSha=hash(record.toString());
            events.put(new JSONObject().put("kind","original_routing_preclaim_rejection_discarded")
                    .put("model_run_id",rejected.modelRun).put("observation_id",source.id)
                    .put("graph_sha256",source.graph.sha256).put("numeric_proposal_sha256",rejected.receiptSha)
                    .put("attempt_id",record.getString("attempt_id")).put("claim_sha256",routedOriginalClaimSha)
                    .put("result_sha256",resultSha).put("original_read_deadline_elapsed_ms",deadline)
                    .put("typed_failure","GENERAL_APP_NODE_REFRESH_STALE").put("live_gate_unchanged",true)
                    .put("numeric_state_committed",false).put("input_replayed",false)
                    .put("serialized_evidence_grants_authority",false).put("maximum_recoveries",1));
            // The logical key stays spent. This private once-only path retires
            // the old proposal and creates a new proposal from a new full read.
            routedPending=null;routedOriginalAttempt=null;routedOriginalClaimSha=null;
            GeneralAppObservation fresh=null;boolean keep=false;
            try(GeneralAppSession.Run.HcsnReadLimit limit=run.boundHcsnRead(this,deadline,routedUnclaimedBoundary)){
                RecoveredRoute preparation=prepareRoutedInput(source,plan,deadline);fresh=preparation.view;
                sameRoutedEffectScope(source,fresh,failedAt);
                need(source.graph.window.same(fresh.graph.window)
                        &&source.graph.window.set.sha256.equals(fresh.graph.window.set.sha256)
                        &&run.actions==0&&run.consumedAttempts.isEmpty()&&routedUnclaimedBoundary.unchanged(),
                        "UNCLAIMED_HOME_FRESH_WINDOW_OR_GATE_CHANGED");
                GeneralAppHcsnFlightRoute.Plan next=preparation.plan;
                need(next!=null&&next.role==plan.role&&next.phase.equals(plan.phase)&&next.field.equals(plan.field)
                        &&next.literal.equals(plan.literal)&&next.label.equals(plan.label),"UNCLAIMED_HOME_ROLE_CHANGED");
                String current=GeneralAppAxTargetContinuity.currentTarget(source.graph.continuityEntries(),
                        fresh.graph.continuityEntries(),plan.node);
                need(next.node.equals(current),"UNCLAIMED_HOME_AX_TARGET_CHANGED");
                need(routedInputs<9&&run.actions+4<=run.intent.budget.maxRounds
                        &&run.modelRounds<run.intent.budget.maxRounds-1,"RESERVE_ORIGINAL_CALENDAR_AND_QUERY_SLOTS");
                dispatchRoute(fresh,next);
                keep=true;return new RecoveredRoute(fresh,next);
            }finally{retireRoutedPreparation();if(!keep&&fresh!=null)fresh.close();}
        }

        private void requireRoutedReturned(JSONObject receipt)throws Exception{
            Routed p=routedPending;need(p!=null&&receipt!=null&&"hepta.general-app-action-attempt.v1".equals(receipt.optString("schema"))
                    &&run.task.equals(receipt.optString("task_id"))&&run.intent.ownerSha256.equals(receipt.optString("owner_sha256"))
                    &&authorizationSha.equals(receipt.optString("authorization_sha256"))&&targetSha.equals(receipt.optString("target_sha256"))
                    &&resource.generation.equals(receipt.optString("generation"))&&resource.display==receipt.optInt("display_id",-1)
                    &&p.modelRun.equals(receipt.optString("model_run_id"))&&p.receiptSha.equals(receipt.optString("model_receipt_sha256"))
                    &&p.source.id.equals(receipt.optString("observation_id"))&&p.source.graph.sha256.equals(receipt.optString("source_graph_sha256"))
                    &&p.plan.node.equals(receipt.optString("proposed_node_id"))&&p.action.action.equals(receipt.optString("action"))
                    &&Boolean.TRUE.equals(receipt.opt("accepted"))&&Boolean.TRUE.equals(receipt.opt("dispatch_attempted"))
                    &&Boolean.FALSE.equals(receipt.opt("physical_input"))&&Boolean.FALSE.equals(receipt.opt("requires_human_confirmation"))
                    &&"hcsn_numeric_typed_proposal".equals(receipt.optString("actor_kind"))&&Boolean.TRUE.equals(receipt.opt("model_issued"))
                    &&!receipt.has("error"),"ROUTED_ORIGINAL_DISPATCH_RECEIPT");
            need(receipt.getLong("finished_elapsed_ms")<=SystemClock.elapsedRealtime(),"ROUTED_RETURN_CLOCK");
        }
        void requireRoutedOrigin(GeneralAppObservation view,ActionDecision action,String modelRun,boolean starting)throws Exception{
            requireScope();need(routingStarted&&!routingComplete&&routedDispatchInFlight&&routedPending!=null&&routedReceipt==null
                    &&routedPending.source==view&&routedPending.action==action&&routedPending.modelRun.equals(modelRun)
                    &&action.toolChildOrigin==null&&!action.visualPoint()&&view.run==run
                    &&SystemClock.elapsedRealtime()<routingDeadline&&(!starting||SystemClock.elapsedRealtime()<routedPending.selection.deadline),
                    "LIVE_PRIVATE_ROUTING_ORIGIN_REQUIRED");
        }
        JSONObject routingEvidence(String failure)throws Exception{
            return new JSONObject().put("schema","hepta.hcsn-flight-routing.v1").put("task_id",run.task)
                    .put("owner_sha256",run.intent.ownerSha256).put("target_sha256",targetSha).put("generation",resource.generation)
                    .put("display_id",resource.display).put("checkpoint_sha256",CHECKPOINT).put("edit_epoch",EDIT_EPOCH)
                    .put("parent_model_run_id",modelRunId).put("routing_started",routingStarted).put("route_form_verified",routingComplete)
                    .put("routing_dispatch_calls",routedInputs).put("routing_actual_reads",routingReads)
                    .put("routing_deadline_elapsed_ms",routingDeadline).put("pending_numeric_branch",routedPending!=null)
                    .put("form",routingFinalForm==null?JSONObject.NULL:new JSONObject(routingFinalForm.toString())).put("hcsn_policy",evidence())
                    .put("date_verified",false).put("business_goal_verified",false).put("month_scroll_supported",false)
                    .put("grants_action_authority",false).put("error",failure==null?JSONObject.NULL:failure);
        }
        JSONObject writeRoutingTerminal(String failure)throws Exception{
            need(!routingWritten,"ONE_ROUTING_TERMINAL");JSONObject value=routingEvidence(failure);
            MobiMindPrivateFiles.writeNew(new File(resource.directory,"hcsn-flight-routing.json"),value.toString().getBytes(StandardCharsets.UTF_8));
            routingWritten=true;return value;
        }
    }
    static Request create(GeneralAppSession.Run run,GeneralAppObservation view)throws Exception{return new Request(run,view);}
    static void requireRoutedDispatch(GeneralAppObservation source,ActionDecision action,String modelRun){
        try{need(source!=null&&source.run.hcsnSearchRequest!=null,"ROUTED_REQUEST_MISSING");
            source.run.hcsnSearchRequest.requireRoutedOrigin(source,action,modelRun,true);}
        catch(RuntimeException e){throw e;}catch(Exception e){throw new IllegalStateException("HCSN_ROUTED_ORIGIN_RETIRED",e);}
    }
    static void stampRoutedClaim(JSONObject receipt,GeneralAppObservation source,ActionDecision action,String modelRun)throws Exception{
        need(source!=null&&source.run.hcsnSearchRequest!=null,"ROUTED_REQUEST_MISSING");Request r=source.run.hcsnSearchRequest;
        r.requireRoutedOrigin(source,action,modelRun,false);
        receipt.put("actor_kind","hcsn_numeric_typed_proposal").put("model_issued",true)
                .put("model_receipt_sha256",r.routedPending.receiptSha).put("hcsn_checkpoint_sha256",CHECKPOINT)
                .put("hcsn_edit_epoch",EDIT_EPOCH).put("parent_model_run_id",r.modelRunId)
                .put("typed_literal_parameters",true).put("language_model_generated_text",false).put("hcsn_flight_routing",true);
        r.retainRoutedAttempt(receipt);
    }
    static final class Proposal {
        final GeneralAppSearchProposal.Spec spec;final String tool,rawText,modelRunId,modelReceiptSha256;
        private final Request request;private final JSONObject receipt;
        private Proposal(Request r,String raw,String sha,JSONObject evidence){request=r;spec=r.spec;tool=spec.tool;
            rawText=raw;modelRunId=r.modelRunId;modelReceiptSha256=sha;receipt=evidence;}
        void requireCurrent(LocalInference.CurrentTask task,Request r)throws Exception{
            need(r==request&&task==request.originalTask&&request.accepted==this&&request.macroIssued
                    &&request.run.hcsnSearchProposal==this,"ORIGINAL_RETAINED_PROPOSAL");request.requireScope();
        }
        JSONObject fields()throws Exception{requireCurrent(request.originalTask,request);return spec.parseProposal(rawText);}
        JSONObject evidence()throws Exception{return new JSONObject(receipt.toString());}
    }
    private static JSONObject immutableProof(JSONObject proof)throws Exception{return new JSONObject(proof.toString());}
    private static JSONArray array(float[] values)throws Exception{JSONArray out=new JSONArray();for(float f:values)out.put((double)f);return out;}
    private static String hash(String value){return MobiMindContract.sha(value.getBytes(StandardCharsets.UTF_8));}
    private static void need(boolean yes,String why){if(!yes)throw new IllegalStateException("HCSN_SEARCH_"+why);}
}
