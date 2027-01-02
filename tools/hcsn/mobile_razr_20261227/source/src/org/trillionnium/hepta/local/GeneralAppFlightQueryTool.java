package org.trillionnium.hepta.local;

import android.os.SystemClock;
import java.io.File;
import java.nio.charset.StandardCharsets;
import java.util.Collections;
import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.UUID;
import org.json.JSONArray;
import org.json.JSONObject;

/** Completes the retained typed search after the existing calendar subtool.
 * One offered AX query uses the unchanged ordinary fresh/final dispatch.
 * Accepted input is never substituted for independently observed results. */
final class GeneralAppFlightQueryTool {
    static final String SCHEMA="hepta.general-flight-query-tool.v2";
    static final String CHILD="hepta.general-flight-query-child.v1";
    static final int MAX_RESULT_READS=12;
    static final long MAX_MILLIS=45000;
    private GeneralAppFlightQueryTool(){}

    /** Configuration routing only; no model-quality claim. */
    static boolean supportsConfiguration(LocalRuntimeConfig configuration){
        return GeneralAppNativeSearchProposal.configured(configuration)||configuration.hcsnConfiguration();
    }
    static boolean ready(GeneralAppSession.Run run,GeneralAppObservation view)throws Exception{
        if(!GeneralAppCalendarDateTool.supports(run)
                ||!supportsConfiguration(run.runtime.configuration())||run.searchOrigin==null
                ||run.calendarReadGrant==null||run.round!=null||view==null||view.run!=run
                ||run.searchOrigin.flightQueryClaimed())return false;
        run.requireCurrent();run.searchOrigin.requireCurrent();view.requireFlightQuerySource();
        JSONObject fields=run.searchOrigin.fields();
        CtripFlightFields.Page page=CtripFlightFields.inspect(view.evidence.getJSONArray("nodes"),view.graph.window.id);
        if(!CtripFlightFields.FORM.equals(page.phase)
                ||!GeneralAppCalendarDateTool.matchingForm(page.form,fields)
                ||!page.form.matches(fields.getString("from"),fields.getString("to"),
                        java.time.LocalDate.parse(fields.getString("departure_date"))))return false;
        return view.flightResult.optBoolean("full_form_date_proven")
                &&fields.getString("departure_date").equals(view.flightResult.optString("proved_form_date"))
                &&view.flightFormNavigation.offersQuery(page.form.query.id)
                &&view.clicks.containsKey(page.form.query.id)
                &&run.flight.queryPreparationReady(view.evidence,page.form.query.id,SystemClock.elapsedRealtime());
    }

    static final class Failure extends Exception {
        final JSONObject terminal;
        Failure(Exception cause,JSONObject terminal){super(cause.getMessage(),cause);this.terminal=terminal;}
    }

    /** Returned by this original call only; it grants no input. A pending
     * login return re-enters the existing model/current-AX path on a new read. */
    static final class Outcome {
        final JSONObject terminal;
        final boolean originalLoginReturnPending;
        private Outcome(JSONObject terminal,boolean pending){
            this.terminal=terminal;this.originalLoginReturnPending=pending;
        }
    }

    static Outcome execute(GeneralAppSession.Run run,GeneralAppSearchOrigin origin,
            GeneralAppObservation source,int ordinal)throws Exception{
        need(ready(run,source)&&origin==run.searchOrigin&&ordinal>0
                &&ordinal<=run.intent.budget.maxRounds,"ORIGINAL_TYPED_FORM_REQUIRED");
        if(run.hcsnSearchRequest!=null)run.hcsnSearchRequest.beforeFlightQuery(source);
        // Spend before any new capture, durable claim, or Android call.
        origin.claimFlightQuery();
        long began=SystemClock.elapsedRealtime(),deadline=Math.min(run.workDeadline(),began+MAX_MILLIS);
        String workflow=UUID.randomUUID().toString().replace("-","");
        Child child=new Child(run,origin,source,ordinal,workflow,began,deadline);
        JSONObject terminal=null;Exception failure=null;boolean handoff=false;
        JSONArray reads=new JSONArray();
        try{
            write(run,workflow,"plan",child.plan());
            ActionDecision action=ActionDecision.flightQueryWorkflowChild(child,source.id,child.node,child.label);
            child.bind(action);child.enterService(run.task,run.authorization.sha256,origin.modelRunId,source.id);
            JSONObject receipt;
            try{receipt=source.dispatch(action,origin.modelRunId);}
            finally{child.dispatchReturned=true;}
            child.returned(receipt);
            GeneralAppCalendarDateTool.recordAccepted(run.actionHistory,run.flight,ordinal,
                    source.evidence,action,origin.modelRunId,receipt);
            if(run.hcsnSearchRequest!=null)run.hcsnSearchRequest.afterFlightQueryDispatch(receipt);
            child.recorded=true;
            for(int i=0;i<MAX_RESULT_READS;i++){
                child.requireActive();
                try(GeneralAppObservation after=GeneralAppObservation.captureFlightQueryTool(run,deadline)){
                    JSONObject proof=after.flightResult;
                    reads.put(new JSONObject().put("observation_id",after.id)
                            .put("observation_sha256",hash(after.evidence.toString()))
                            .put("started_elapsed_ms",after.started).put("finished_elapsed_ms",after.completed)
                            .put("graph_sha256",after.graph.sha256).put("window_set_sha256",after.graph.window.set.sha256)
                            .put("verified",proof.optBoolean("verified")).put("reason",proof.optString("reason")));
                    child.requireResult(after);
                    if(proof.optBoolean("verified")){
                        if(run.hcsnSearchRequest!=null)run.hcsnSearchRequest.verifiedFlightResult(after);
                        terminal=child.terminal(reads,true,null,proof);break;
                    }
                    String reason=proof.optString("reason");
                    if("AUTHENTICATION_REQUIRED".equals(reason)){
                        // Preserve the already-existing one-use 989 guest-return path.
                        // No back action is manufactured: the next ordinary model
                        // round must select the fresh offered node under every
                        // original authentication/final-graph/return-slot gate.
                        handoff=after.originalFlightLoginReturnPending(SystemClock.elapsedRealtime());
                        terminal=child.terminal(reads,false,handoff?null:reason,proof);
                        if(handoff)terminal.put("original_login_return_pending",true)
                                .put("login_return_source_observation_id",after.id);
                        break;
                    }
                    if("CURRENT_RESULT_ROUTE_OR_DATE_DIFFERS".equals(reason)){
                        terminal=child.terminal(reads,false,reason,proof);break;
                    }
                }
                if(i+1<MAX_RESULT_READS){
                    long remaining=deadline-SystemClock.elapsedRealtime();
                    if(remaining<=500)break;
                    Thread.sleep(500);
                }
            }
            if(terminal==null)terminal=child.terminal(reads,false,"FRESH_FLIGHT_RESULTS_NOT_VERIFIED",null);
            return new Outcome(terminal,handoff);
        }catch(Exception error){
            failure=error;terminal=child.terminal(reads,false,HeptaAccessibilityService.message(error),null);
            throw new Failure(error,terminal);
        }finally{
            child.retired=true;
            if(terminal==null)terminal=child.terminal(reads,false,"UNKNOWN_QUERY_TERMINAL",null);
            try{
                if(run.hcsnSearchRequest!=null)run.hcsnSearchRequest.flightTerminal(terminal);
                write(run,workflow,"terminal",terminal);}
            catch(Exception audit){if(failure!=null)failure.addSuppressed(audit);else throw audit;}
        }
    }

    /** Pure eligibility projection, never an input capability. */
    static JSONObject verifiedForm(JSONObject source,JSONObject fields)throws Exception{
        need(source!=null&&Boolean.TRUE.equals(source.get("complete"))
                &&"hepta.general-app-observation.v1".equals(source.getString("schema"))
                &&CtripFlightFields.PACKAGE.equals(source.getString("package")),"COMPLETE_FORM_SOURCE");
        CtripFlightFields.Page page=CtripFlightFields.inspect(source.getJSONArray("nodes"),source.getInt("window_id"));
        need(CtripFlightFields.FORM.equals(page.phase)&&GeneralAppCalendarDateTool.matchingForm(page.form,fields)
                &&page.form.matches(fields.getString("from"),fields.getString("to"),
                        java.time.LocalDate.parse(fields.getString("departure_date"))),"EXACT_OWNER_FORM_FIELDS");
        JSONObject proof=source.getJSONObject("flight_result");
        need(Boolean.TRUE.equals(proof.get("full_form_date_proven"))
                &&fields.getString("departure_date").equals(proof.getString("proved_form_date"))
                &&Boolean.TRUE.equals(proof.get("form_parameters_match")),"INDEPENDENT_FULL_DATE_PROOF");
        GeneralAppCalendarOpenForm form=GeneralAppObservation.FlightFormNavigation.queryForm(
                source.getJSONArray("nodes"),source.getInt("window_id"),page.form.query.id);
        return new JSONObject().put("fields",page.form.facts()).put("query_node_id",page.form.query.id)
                .put("query_node_path",page.form.query.path).put("root_id",form.rootId)
                .put("root_path",form.rootPath).put("source_observation_id",source.getString("observation_id"))
                .put("source_graph_sha256",source.getString("graph_sha256"))
                .put("source_window_set_sha256",source.getString("window_set_sha256"));
    }

    /** Checks only an actual synchronous return; cannot create or replay input. */
    static void requireReturned(JSONObject binding,JSONObject source,JSONObject returned,String attempt,long now)throws Exception{
        need(returned!=null&&"hepta.general-app-action-attempt.v1".equals(returned.getString("schema"))
                &&"click".equals(returned.getString("action"))
                &&Boolean.TRUE.equals(returned.get("dispatch_attempted"))
                &&Boolean.TRUE.equals(returned.get("accepted"))
                &&Boolean.FALSE.equals(returned.get("physical_input"))
                &&Boolean.FALSE.equals(returned.get("replay_allowed"))
                &&Boolean.FALSE.equals(returned.get("requires_human_confirmation"))
                &&returned.isNull("confirmation_nonce")&&!returned.has("error"),"ACTUAL_ACCEPTED_QUERY_RETURN");
        need(attempt!=null&&attempt.matches("[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")
                &&attempt.equals(returned.getString("attempt_id")),"ORIGINAL_QUERY_ATTEMPT");
        for(String key:new String[]{"task_id","generation","owner_sha256","authorization_sha256","target_sha256"})
            need(binding.getString(key).equals(source.getString(key))
                    &&binding.getString(key).equals(returned.getString(key)),"QUERY_RETURN_"+key);
        for(String key:new String[]{"display_id","window_id","task_id_android"})
            need(binding.getInt(key)==source.getInt(key)&&binding.getInt(key)==returned.getInt(key),"QUERY_RETURN_"+key);
        need(binding.getString("parent_model_run_id").equals(returned.getString("model_run_id"))
                &&binding.getString("parent_model_run_id").equals(returned.getString("parent_model_run_id"))
                &&binding.getString("model_receipt_sha256").equals(returned.getString("model_receipt_sha256"))
                &&"tool_workflow".equals(returned.getString("actor_kind"))
                &&Boolean.FALSE.equals(returned.get("model_issued"))
                &&same(binding,returned.getJSONObject("tool_workflow")),"ORIGINAL_QUERY_CHILD_BINDING");
        need(binding.getString("source_observation_id").equals(returned.getString("observation_id"))
                &&binding.getString("source_graph_sha256").equals(returned.getString("source_graph_sha256"))
                &&binding.getString("source_window_set_sha256").equals(returned.getString("source_window_set_sha256"))
                &&binding.getString("query_node_id").equals(returned.getString("proposed_node_id"))
                &&"same_live_ax_identity_and_subtree".equals(returned.getString("target_continuity"))
                &&returned.getString("fresh_observation_id").matches("[0-9a-f]{32}")
                &&!source.getString("observation_id").equals(returned.getString("fresh_observation_id")),
                "ORIGINAL_QUERY_LIVE_CONTINUITY");
        JSONObject owned=returned.getJSONObject("window_ownership"),sourceOwned=source.getJSONObject("window_after");
        for(String key:new String[]{"display_id","task_id","parent_task_id","full_uid","user_id"})
            need(owned.getInt(key)==sourceOwned.getInt(key),"QUERY_OWNED_"+key);
        need(sourceOwned.getString("task_token_id").equals(owned.getString("task_token_id"))
                &&owned.getInt("user_id")==10,"QUERY_OWNED_TOKEN");
        JSONObject input=returned.getJSONObject("flight_input_context"),last=returned.getJSONObject("final_input_read");
        need("hepta.general-flight-input-context.v1".equals(input.getString("schema"))
                &&Boolean.FALSE.equals(input.get("grants_action_authority"))
                &&Boolean.FALSE.equals(input.get("serialized_evidence_is_authority"))
                &&Boolean.FALSE.equals(input.get("query_submitted_or_verified"))
                &&"click".equals(input.getString("action"))
                &&source.getString("observation_id").equals(input.getString("source_observation_id"))
                &&returned.getString("fresh_observation_id").equals(input.getString("prepared_observation_id"))
                &&last.getString("graph_sha256").equals(input.getString("final_graph_sha256"))
                &&last.getString("current_node_id").equals(input.getString("final_node_id")),"FINAL_QUERY_INPUT_CONTEXT");
        long ended=returned.getLong("finished_elapsed_ms");
        need(source.getLong("finished_elapsed_ms")<=ended&&ended<=now
                &&now<binding.getLong("original_read_deadline_elapsed_ms")
                &&source.getLong("started_elapsed_ms")>=binding.getLong("source_started_elapsed_ms")
                &&last.getLong("finished_elapsed_ms")<=ended,"ORIGINAL_QUERY_RETURN_CLOCK");
    }

    static final class Child implements ActionDecision.ToolChildOrigin {
        final GeneralAppSession.Run run;final GeneralAppSearchOrigin origin;final GeneralAppObservation source;
        final Thread ownerThread=Thread.currentThread();
        final String workflow,node,label;final int ordinal,initialActions,initialModels;
        final long began,deadline;final JSONObject binding,projection;
        private ActionDecision action;private String attempt;
        private boolean entered,finished,dispatchReturned,recorded,retired;
        private JSONObject receipt;
        private Child(GeneralAppSession.Run run,GeneralAppSearchOrigin origin,GeneralAppObservation source,
                int ordinal,String workflow,long began,long deadline)throws Exception{
            this.run=run;this.origin=origin;this.source=source;this.ordinal=ordinal;
            this.workflow=workflow;this.began=began;this.deadline=deadline;
            initialActions=run.actions;initialModels=run.modelRounds;
            projection=verifiedForm(source.evidence,origin.fields());node=projection.getString("query_node_id");
            label=source.flightFormNavigation.labels.get(node);
            need("查询机票".equals(label)&&source.clicks.get(node)==source.graph.nodes.get(node)
                    &&source.flightFormNavigation.offersQuery(node),"CURRENT_OFFERED_QUERY");
            binding=new JSONObject().put("schema",CHILD).put("workflow_id",workflow)
                    .put("task_id",run.task).put("generation",run.resource.generation)
                    .put("owner_sha256",run.intent.ownerSha256).put("authorization_sha256",run.authorization.sha256)
                    .put("target_sha256",run.resource.target().sha256).put("package",CtripFlightFields.PACKAGE)
                    .put("display_id",source.graph.window.display).put("window_id",source.graph.window.id)
                    .put("task_id_android",source.graph.window.task)
                    .put("parent_model_run_id",origin.modelRunId).put("model_receipt_sha256",origin.modelReceiptSha256)
                    .put("raw_text_sha256",origin.rawTextSha256).put("model_origin",origin.evidence())
                    .put("source_observation_id",source.id).put("source_graph_sha256",source.graph.sha256)
                    .put("source_window_set_sha256",source.graph.window.set.sha256)
                    .put("source_started_elapsed_ms",source.started).put("source_finished_elapsed_ms",source.completed)
                    .put("query_node_id",node).put("query_node_path",projection.getString("query_node_path"))
                    .put("query_node_label",label).put("complete_form",projection)
                    .put("ordinal",ordinal).put("initial_action_attempts",initialActions).put("initial_model_rounds",initialModels)
                    .put("original_work_deadline_elapsed_ms",run.workDeadline())
                    .put("original_read_deadline_elapsed_ms",deadline).put("began_elapsed_ms",began)
                    .put("actor_kind","local_flight_query_tool").put("model_issued",false)
                    .put("replay_allowed",false).put("input_authority_from_serialized_record",false);
            requireActive();
        }
        void requireActive()throws Exception{
            need(!retired&&Thread.currentThread()==ownerThread&&run.searchOrigin==origin&&run.round==null
                    &&SystemClock.elapsedRealtime()<deadline&&deadline<=run.workDeadline()
                    &&run.modelRounds==initialModels,"ORIGINAL_QUERY_SCOPE_AND_DEADLINE");
            run.requireCurrent();run.resource.requireReadActive();origin.requireCurrent();
        }
        void bind(ActionDecision selected)throws Exception{
            requireActive();need(action==null&&!entered&&!finished&&selected!=null
                    &&selected.toolChildOrigin==this&&"click".equals(selected.action)&&!selected.visualPoint()
                    &&source.id.equals(selected.observationId)&&node.equals(selected.nodeId)
                    &&label.equals(selected.nodeLabel)&&CtripFlightFields.PACKAGE.equals(selected.packageName),
                    "EXACT_QUERY_CHILD_ACTION");action=selected;
        }
        public synchronized void enterService(String task,String authorization,String model,String observation){
            try{requireActive();need(!entered&&!finished&&action!=null&&run.task.equals(task)
                    &&run.authorization.sha256.equals(authorization)&&origin.modelRunId.equals(model)
                    &&source.id.equals(observation),"QUERY_ENTRY_ONCE");entered=true;}
            catch(Exception error){throw new IllegalStateException("FLIGHT_QUERY_CHILD_ENTRY",error);}
        }
        public synchronized void requireDispatch(String task,String authorization,String model,ActionDecision selected){
            try{
                requireActive();source.requireFlightQuerySource();
                need(entered&&!finished&&!dispatchReturned&&action==selected&&selected.toolChildOrigin==this
                        &&run.task.equals(task)&&run.authorization.sha256.equals(authorization)
                        &&origin.modelRunId.equals(model)&&run.actions<=initialActions+1,
                        "EXACT_ACTIVE_QUERY_CHILD");
                need(same(projection,verifiedForm(source.evidence,origin.fields()))
                        &&run.flight.queryPreparationReady(source.evidence,node,SystemClock.elapsedRealtime()),
                        "UNCHANGED_ORIGINAL_QUERY_PROPOSAL");
            }catch(Exception error){throw new IllegalStateException("FLIGHT_QUERY_CHILD_DISPATCH",error);}
        }
        void requireObservation(GeneralAppObservation view,ActionDecision selected,String model){
            need(view==source&&view.run==run,"ORIGINAL_QUERY_OBSERVATION");
            requireDispatch(run.task,run.authorization.sha256,model,selected);
        }
        synchronized void auditClaim(JSONObject value)throws Exception{
            requireObservation(source,action,origin.modelRunId);
            need(attempt==null&&value.getString("attempt_id").matches("[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")
                    &&source.id.equals(value.getString("observation_id")),"ONE_QUERY_CLAIM");
            attempt=value.getString("attempt_id");
        }
        synchronized void returned(JSONObject value)throws Exception{
            need(entered&&!finished&&dispatchReturned,"ONE_QUERY_RETURN");finished=true;
            requireActive();
            requireReturned(binding,source.evidence,value,attempt,SystemClock.elapsedRealtime());
            need(run.actions==initialActions+1,"EXACT_ONE_QUERY_INPUT");receipt=value;
        }
        void requireResult(GeneralAppObservation view)throws Exception{
            requireActive();need(recorded&&receipt!=null&&view!=source&&view.run==run
                    &&!view.id.equals(source.id)&&view.started>=receipt.getLong("finished_elapsed_ms")
                    &&view.completed<=SystemClock.elapsedRealtime()&&view.completed<deadline
                    &&Boolean.TRUE.equals(view.evidence.get("complete"))
                    &&run.task.equals(view.evidence.getString("task_id"))
                    &&run.resource.generation.equals(view.evidence.getString("generation"))
                    &&run.intent.ownerSha256.equals(view.evidence.getString("owner_sha256"))
                    &&run.authorization.sha256.equals(view.evidence.getString("authorization_sha256"))
                    &&run.resource.target().sha256.equals(view.evidence.getString("target_sha256"))
                    &&view.graph.window.display==source.graph.window.display
                    &&view.graph.window.task==source.graph.window.task,"NEW_OWNED_QUERY_RESULT_READ");
        }
        JSONObject plan()throws Exception{
            return new JSONObject().put("schema","hepta.general-flight-query-plan.v1").put("child",binding)
                    .put("original_model_output",origin.rawText).put("parameters",origin.fields())
                    .put("maximum_input_attempts",1).put("maximum_result_reads",MAX_RESULT_READS)
                    .put("maximum_duration_ms",MAX_MILLIS).put("model_observed_image",false)
                    .put("model_coordinates_used",false).put("automatic_retry",false);
        }
        JSONObject terminal(JSONArray reads,boolean verified,String error,JSONObject result)throws Exception{
            return new JSONObject().put("schema",SCHEMA).put("child",binding)
                    .put("query_dispatched_once",receipt!=null).put("query_attempt_id",attempt==null?JSONObject.NULL:attempt)
                    .put("query_receipt_sha256",receipt==null?JSONObject.NULL:hash(receipt.toString()))
                    .put("query_effect",receipt==null?JSONObject.NULL:receipt)
                    .put("result_reads",reads).put("independent_result_verified",verified)
                    .put("result_proof",result==null?JSONObject.NULL:result)
                    .put("error",error==null?JSONObject.NULL:error).put("input_attempts",run.actions-initialActions)
                    .put("new_model_rounds",run.modelRounds-initialModels)
                    .put("finished_elapsed_ms",SystemClock.elapsedRealtime())
                    .put("automatic_retry",false).put("replay_allowed",false)
                    .put("business_goal_from_accepted_click",false).put("physical_input_count",0)
                    .put("original_login_return_pending",false).put("login_return_source_observation_id",JSONObject.NULL);
        }
        public Map<String,Object> evidence(){
            try{Map<String,Object> result=new LinkedHashMap<>();
                for(Iterator<String> it=binding.keys();it.hasNext();){String key=it.next();result.put(key,binding.get(key));}
                return Collections.unmodifiableMap(result);
            }catch(Exception error){throw new IllegalStateException("FLIGHT_QUERY_CHILD_EVIDENCE",error);}
        }
    }
    static void requireDispatch(GeneralAppObservation source,ActionDecision action,String model){
        need(action!=null&&action.toolChildOrigin instanceof Child,"CLOSED_QUERY_CHILD");
        ((Child)action.toolChildOrigin).requireObservation(source,action,model);
    }
    static void stampClaim(JSONObject receipt,GeneralAppObservation source,ActionDecision action,String model)throws Exception{
        requireDispatch(source,action,model);Child child=(Child)action.toolChildOrigin;
        child.auditClaim(receipt);
        receipt.put("actor_kind","tool_workflow").put("model_issued",false).put("parent_model_run_id",model)
                .put("model_receipt_sha256",child.origin.modelReceiptSha256)
                .put("tool_workflow",new JSONObject(child.evidence())).put("model_observed_image",false);
    }
    private static void write(GeneralAppSession.Run run,String id,String part,JSONObject value)throws Exception{
        MobiMindPrivateFiles.writeNew(new File(run.resource.directory,"flight-query-"+id+"-"+part+".json"),
                value.toString().getBytes(StandardCharsets.UTF_8));
    }
    private static String hash(String text){return MobiMindContract.sha(text.getBytes(StandardCharsets.UTF_8));}
    private static boolean same(JSONObject a,JSONObject b)throws Exception{
        if(a.length()!=b.length())return false;
        for(Iterator<String> it=a.keys();it.hasNext();){String k=it.next();if(!b.has(k))return false;
            Object x=a.get(k),y=b.get(k);
            if(x instanceof JSONObject&&y instanceof JSONObject){if(!same((JSONObject)x,(JSONObject)y))return false;}
            else if(x instanceof JSONArray&&y instanceof JSONArray){if(!x.toString().equals(y.toString()))return false;}
            else if(!x.equals(y))return false;
        }return true;
    }
    private static void need(boolean ok,String why){if(!ok)throw new IllegalStateException("FLIGHT_QUERY_"+why);}
}
