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

/** One two-click arrival-city subtool on the original native text proposal.
 * No grammar, policy allowance, confirmation, coordinates or retry is added.
 * The original generic loop handles unsupported initial pages and departures. */
final class GeneralAppFlightCityTool {
    private GeneralAppFlightCityTool(){}
    static boolean supports(GeneralAppSession.Run run){
        return GeneralAppCalendarDateTool.supports(run)
                &&(GeneralAppNativeSearchProposal.configured(run.runtime.configuration())||run.runtime.configuration().hcsnConfiguration())
                &&!run.inference.acceptsObservedImage();
    }
    static boolean ready(GeneralAppSession.Run run,GeneralAppObservation source)throws Exception{
        if(!supports(run)||run.searchOrigin==null||run.searchOrigin.arrivalCityClaimed()
                ||run.calendarReadGrant!=null||run.searchOrigin.flightQueryClaimed()
                ||run.round!=null||source==null||source.run!=run)return false;
        run.requireCurrent();run.searchOrigin.requireCurrent();source.requireFlightCitySource();
        FlightArrivalCityWorkflow.Plan plan;
        try{plan=FlightArrivalCityWorkflow.initial(run.intent.owner,run.searchOrigin.fields(),source.evidence);}
        catch(IllegalArgumentException|IllegalStateException unsupported){return false;}
        return plan!=null&&offered(source,plan.open);
    }
    private static boolean offered(GeneralAppObservation view,FlightArrivalCityWorkflow.Candidate candidate){
        return candidate!=null&&view.clicks.containsKey(candidate.node)
                &&candidate.label.equals(view.labels.labels.get(candidate.node))
                &&"ordinary_local_navigation".equals(view.risks.get(candidate.node));
    }
    static final class Failure extends Exception{
        final JSONObject terminal;
        Failure(Exception cause,JSONObject terminal){super("GENERAL_FLIGHT_CITY_WORKFLOW_STOPPED",cause);this.terminal=terminal;}
    }
    static JSONObject execute(GeneralAppSession.Run run,GeneralAppSearchOrigin origin,GeneralAppObservation source,int firstStep)throws Exception{
        need(ready(run,source)&&origin==run.searchOrigin&&firstStep>0&&firstStep+1<=run.intent.budget.maxRounds
                &&run.actions+FlightArrivalCityWorkflow.MAX_INPUTS<=run.intent.budget.maxRounds,"ORIGINAL_SCOPE_AND_SLOTS");
        // Consume once before plan persistence or any new read/input. There is
        // no path from a failed city tool back to generic replay in this Run.
        origin.claimArrivalCity();
        Grant grant=new Grant(run,origin,source,firstStep);JSONObject terminal=null;Exception failure=null;
        try{
            write(grant,"plan",grant.planEvidence());
            terminal=FlightArrivalCityWorkflow.execute(grant.plan,grant,new RuntimeFrame(grant,source,false),grant.deadline,firstStep);
            need(terminal.getBoolean("route_readback_verified")&&grant.completed==2,"ROUTE_READBACK_REQUIRED");
            return grant.finish(terminal);
        }catch(FlightArrivalCityWorkflow.Failure stopped){
            failure=stopped;terminal=grant.finish(stopped.terminal);throw new Failure(stopped,terminal);
        }catch(Exception stopped){
            failure=stopped;terminal=grant.finish(new JSONObject().put("schema",FlightArrivalCityWorkflow.SCHEMA)
                    .put("route_readback_verified",false).put("error_code","FLIGHT_CITY_RUNTIME_REJECTED")
                    .put("automatic_retry",false).put("replay_allowed",false).put("business_goal_verified",false));
            throw new Failure(stopped,terminal);
        }finally{
            grant.retired=true;
            if(terminal!=null)try{write(grant,"terminal",terminal);}
            catch(Exception audit){if(failure!=null)failure.addSuppressed(audit);else throw audit;}
        }
    }
    private static final class Grant implements FlightArrivalCityWorkflow.IO{
        final GeneralAppSession.Run run;final GeneralAppSearchOrigin origin;final GeneralAppObservation initial;
        final FlightArrivalCityWorkflow.Plan plan;final Thread ownerThread=Thread.currentThread();
        final String id=UUID.randomUUID().toString().replace("-","");
        final long began,deadline;final int initialActions,initialModels,firstStep;
        int completed,dispatches,reads;boolean retired;
        Grant(GeneralAppSession.Run run,GeneralAppSearchOrigin origin,GeneralAppObservation source,int firstStep)throws Exception{
            this.run=run;this.origin=origin;initial=source;this.firstStep=firstStep;
            began=SystemClock.elapsedRealtime();deadline=Math.min(run.workDeadline(),began+FlightArrivalCityWorkflow.MAX_MILLIS);
            initialActions=run.actions;initialModels=run.modelRounds;
            plan=FlightArrivalCityWorkflow.initial(run.intent.owner,origin.fields(),source.evidence);
            need(plan!=null&&origin.arrivalCityClaimed()&&offered(source,plan.open),"RETAINED_INITIAL_PLAN");requireCurrent();
        }
        public long now(){return SystemClock.elapsedRealtime();}
        public void requireCurrent()throws Exception{
            need(!retired&&Thread.currentThread()==ownerThread&&run.searchOrigin==origin&&run.round==null
                    &&run.calendarReadGrant==null&&run.modelRounds==initialModels
                    &&run.actions>=initialActions&&run.actions<=initialActions+2
                    &&now()>=began&&now()<deadline&&deadline<=run.workDeadline(),"LIVE_GRANT_SCOPE");
            run.requireCurrent();run.resource.requireReadActive();origin.requireCurrent();
            need(supports(run)&&origin.arrivalCityClaimed(),"ORIGINAL_NATIVE_TEXT_RUNTIME");
        }
        public FlightArrivalCityWorkflow.Frame capture()throws Exception{
            requireCurrent();need(reads<2*FlightArrivalCityWorkflow.MAX_READS_PER_STAGE,"READ_COUNT");reads++;
            GeneralAppObservation view=GeneralAppObservation.captureFlightCityTool(run,deadline);boolean retained=false;
            try{view.requireFlightCitySource();requireCurrent();
                if(run.hcsnSearchRequest!=null)run.hcsnSearchRequest.afterCityCapture(view,plan);
                retained=true;return new RuntimeFrame(this,view,true);}
            finally{if(!retained)view.close();}
        }
        public void pause(long millis)throws Exception{
            requireCurrent();need(millis==200&&deadline-now()>millis,"WAIT_BOUND");
            long end=now()+millis;while(now()<end){requireCurrent();Thread.sleep(Math.min(50,end-now()));}requireCurrent();
        }
        public JSONObject dispatch(FlightArrivalCityWorkflow.Frame frame,FlightArrivalCityWorkflow.Candidate candidate,int ordinal)throws Exception{
            requireCurrent();need(frame instanceof RuntimeFrame&&((RuntimeFrame)frame).grant==this
                    &&dispatches==completed&&dispatches<2&&ordinal==firstStep+dispatches
                    &&(dispatches==0?FlightArrivalCityWorkflow.OPEN:FlightArrivalCityWorkflow.SELECT).equals(candidate.phase),"ORDERED_CURRENT_CHILD");
            RuntimeFrame actual=(RuntimeFrame)frame;actual.requireOpen();
            need(offered(actual.view,candidate)&&run.actions==initialActions+completed,"CURRENT_ALLOWED_CHILD");
            if(run.hcsnSearchRequest!=null)run.hcsnSearchRequest.beforeCityDispatch(actual.view,plan,candidate);
            Child child=new Child(this,actual.view,candidate,ordinal);dispatches++;
            ActionDecision action=ActionDecision.flightCityWorkflowChild(child,actual.view.id,candidate.node,candidate.label);
            child.bind(action);child.enterService(run.task,run.authorization.sha256,origin.modelRunId,actual.view.id);
            JSONObject result;try{result=actual.view.dispatch(action,origin.modelRunId);}finally{child.dispatchReturned=true;}
            child.returned(result);
            GeneralAppCalendarDateTool.recordAccepted(run.actionHistory,run.flight,ordinal,actual.view.evidence,action,origin.modelRunId,result);
            if(run.hcsnSearchRequest!=null)run.hcsnSearchRequest.afterCityDispatch(candidate,result);
            completed++;return result;
        }
        JSONObject planEvidence()throws Exception{return new JSONObject().put("schema","hepta.general-flight-arrival-plan.v1")
                .put("workflow_id",id).put("task_id",run.task).put("generation",run.resource.generation)
                .put("owner_sha256",run.intent.ownerSha256).put("authorization_sha256",run.authorization.sha256)
                .put("target_sha256",run.resource.target().sha256).put("display_id",run.resource.display)
                .put("model_origin",origin.evidence()).put("parameters",origin.fields()).put("open",plan.open.evidence())
                .put("before_form",plan.before).put("source_observation_id",initial.id).put("source_graph_sha256",initial.graph.sha256)
                .put("initial_action_attempts",initialActions).put("initial_model_rounds",initialModels)
                .put("first_history_slot",firstStep).put("maximum_input_attempts",2)
                .put("original_work_deadline_elapsed_ms",run.workDeadline()).put("read_deadline_elapsed_ms",deadline)
                .put("arrival_only",true).put("input_authority_from_serialized_record",false);}
        JSONObject finish(JSONObject value)throws Exception{return value.put("workflow_id",id).put("model_origin",origin.evidence())
                .put("input_attempts",run.actions-initialActions).put("new_model_rounds",run.modelRounds-initialModels)
                .put("started_elapsed_ms",began).put("finished_elapsed_ms",now()).put("read_deadline_elapsed_ms",deadline)
                .put("actor_kind","tool_workflow").put("model_issued",false).put("physical_input_count",0);}
    }
    private static final class RuntimeFrame implements FlightArrivalCityWorkflow.Frame{
        final Grant grant;final GeneralAppObservation view;final boolean owned;boolean closed;
        RuntimeFrame(Grant grant,GeneralAppObservation view,boolean owned){this.grant=grant;this.view=view;this.owned=owned;}
        public JSONObject source(){return view.evidence;}
        public void requireOpen()throws Exception{need(!closed&&view.run==grant.run,"ORIGINAL_OPEN_FRAME");grant.requireCurrent();view.requireFlightCitySource();}
        public void close(){if(closed)return;closed=true;if(owned)view.close();}
    }
    static final class Child implements ActionDecision.ToolChildOrigin{
        final Grant grant;final GeneralAppObservation source;final FlightArrivalCityWorkflow.Candidate candidate;
        final int ordinal,initialActions;final JSONObject binding;
        private ActionDecision action;private String attempt;private boolean entered,finished,dispatchReturned;
        private Child(Grant grant,GeneralAppObservation source,FlightArrivalCityWorkflow.Candidate candidate,int ordinal)throws Exception{
            this.grant=grant;this.source=source;this.candidate=candidate;this.ordinal=ordinal;initialActions=grant.run.actions;
            grant.requireCurrent();source.requireFlightCitySource();need(offered(source,candidate),"ORIGINAL_ALLOWED_CHILD");
            binding=new JSONObject().put("schema","hepta.general-flight-arrival-child.v1").put("workflow_id",grant.id)
                    .put("phase",candidate.phase).put("task_id",grant.run.task).put("generation",grant.run.resource.generation)
                    .put("owner_sha256",grant.run.intent.ownerSha256).put("authorization_sha256",grant.run.authorization.sha256)
                    .put("target_sha256",grant.run.resource.target().sha256).put("package",CtripFlightFields.PACKAGE)
                    .put("display_id",source.graph.window.display).put("window_id",source.graph.window.id).put("task_id_android",source.graph.window.task)
                    .put("parent_model_run_id",grant.origin.modelRunId).put("model_receipt_sha256",grant.origin.modelReceiptSha256)
                    .put("raw_text_sha256",grant.origin.rawTextSha256).put("source_observation_id",source.id)
                    .put("source_graph_sha256",source.graph.sha256).put("source_window_set_sha256",source.graph.window.set.sha256)
                    .put("node_id",candidate.node).put("node_label",candidate.label).put("node_path",candidate.path)
                    .put("ordinal",ordinal).put("initial_action_attempts",initialActions).put("read_deadline_elapsed_ms",grant.deadline)
                    .put("actor_kind","local_flight_arrival_city_tool").put("model_issued",false).put("replay_allowed",false)
                    .put("input_authority_from_serialized_record",false);
        }
        void bind(ActionDecision value)throws Exception{
            grant.requireCurrent();need(action==null&&!entered&&!finished&&value!=null&&value.toolChildOrigin==this
                    &&"click".equals(value.action)&&!value.visualPoint()&&source.id.equals(value.observationId)
                    &&candidate.node.equals(value.nodeId)&&candidate.label.equals(value.nodeLabel)
                    &&CtripFlightFields.PACKAGE.equals(value.packageName),"EXACT_CHILD_BINDING");action=value;
        }
        public synchronized void enterService(String task,String authorization,String model,String observation){
            try{grant.requireCurrent();need(!entered&&!finished&&action!=null&&grant.run.task.equals(task)
                    &&grant.run.authorization.sha256.equals(authorization)&&grant.origin.modelRunId.equals(model)
                    &&source.id.equals(observation),"ENTRY_ONCE");entered=true;}
            catch(Exception e){throw new IllegalStateException("FLIGHT_CITY_ENTRY_REJECTED",e);}
        }
        public synchronized void requireDispatch(String task,String authorization,String model,ActionDecision value){
            try{grant.requireCurrent();source.requireFlightCitySource();
                need(entered&&!finished&&!dispatchReturned&&action==value&&value.toolChildOrigin==this
                        &&grant.run.task.equals(task)&&grant.run.authorization.sha256.equals(authorization)
                        &&grant.origin.modelRunId.equals(model)&&grant.run.actions>=initialActions&&grant.run.actions<=initialActions+1
                        &&offered(source,candidate),"ACTIVE_EXACT_CHILD");
                checkPage(source.graph.json(),source.graph.window.id,candidate.node);
            }catch(Exception e){throw new IllegalStateException("FLIGHT_CITY_DISPATCH_REJECTED",e);}
        }
        void requireObservation(GeneralAppObservation view,ActionDecision value,String model){
            need(view==source&&view.run==grant.run,"EXACT_SOURCE_OBJECT");requireDispatch(grant.run.task,grant.run.authorization.sha256,model,value);
        }
        void checkPage(JSONArray nodes,int window,String currentNode)throws Exception{
            FlightArrivalCityWorkflow.Candidate current=FlightArrivalCityWorkflow.current(grant.plan,candidate.phase,nodes,window);
            need(currentNode.equals(current.node)&&candidate.path.equals(current.path)&&candidate.label.equals(current.label),"CURRENT_PAGE_ROLE_CHANGED");
        }
        synchronized void auditClaim(JSONObject receipt)throws Exception{
            requireObservation(source,action,grant.origin.modelRunId);
            need(attempt==null&&source.id.equals(receipt.getString("observation_id"))
                    &&receipt.getString("attempt_id").matches("[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}"),"CLAIM_ONCE");
            attempt=receipt.getString("attempt_id");
        }
        synchronized void returned(JSONObject value)throws Exception{
            need(entered&&!finished&&dispatchReturned,"RETURN_ONCE");finished=true;grant.requireCurrent();
            requireReturned(binding,source.evidence,value,attempt,grant.now());
            need(grant.run.actions==initialActions+1,"ONE_ACCEPTED_INPUT");
        }
        public Map<String,Object> evidence(){
            try{Map<String,Object> out=new LinkedHashMap<>();for(Iterator<String> k=binding.keys();k.hasNext();){String key=k.next();out.put(key,binding.get(key));}return Collections.unmodifiableMap(out);}
            catch(Exception e){throw new IllegalStateException("FLIGHT_CITY_EVIDENCE_REJECTED",e);}
        }
    }
    static void requireDispatch(GeneralAppObservation source,ActionDecision action,String model){
        need(action.toolChildOrigin instanceof Child,"CLOSED_CHILD");((Child)action.toolChildOrigin).requireObservation(source,action,model);
    }
    /** Extra checks for this new family at the existing fresh and final reads.
     * Ordinary dispatch guards and all other child families are unchanged. */
    static void requireCurrentPage(GeneralAppObservation source,ActionDecision action,String model,JSONArray nodes,int window,String node)throws Exception{
        if(!(action.toolChildOrigin instanceof Child))return;
        Child child=(Child)action.toolChildOrigin;child.requireObservation(source,action,model);child.checkPage(nodes,window,node);
    }
    static void stampClaim(JSONObject receipt,GeneralAppObservation source,ActionDecision action,String model)throws Exception{
        requireDispatch(source,action,model);Child child=(Child)action.toolChildOrigin;child.auditClaim(receipt);
        receipt.put("actor_kind","tool_workflow").put("model_issued",false).put("parent_model_run_id",model)
                .put("model_receipt_sha256",child.grant.origin.modelReceiptSha256)
                .put("tool_workflow",new JSONObject(child.evidence())).put("model_observed_image",false);
    }
    static void requireReturned(JSONObject binding,JSONObject source,JSONObject receipt,String attempt,long now)throws Exception{
        need(receipt!=null&&"hepta.general-app-action-attempt.v1".equals(receipt.getString("schema"))
                &&"click".equals(receipt.getString("action"))&&Boolean.TRUE.equals(receipt.get("dispatch_attempted"))
                &&Boolean.TRUE.equals(receipt.get("accepted"))&&Boolean.FALSE.equals(receipt.get("physical_input"))
                &&Boolean.FALSE.equals(receipt.get("replay_allowed"))&&Boolean.FALSE.equals(receipt.get("requires_human_confirmation"))
                &&receipt.isNull("confirmation_nonce")&&!receipt.has("error")&&attempt!=null
                &&attempt.equals(receipt.getString("attempt_id")),"ORIGINAL_ACCEPTED_RETURN");
        for(String key:new String[]{"task_id","generation","owner_sha256","authorization_sha256","target_sha256"})
            need(binding.getString(key).equals(source.getString(key))&&binding.getString(key).equals(receipt.getString(key)),"RETURN_SCOPE");
        for(String key:new String[]{"display_id","window_id","task_id_android"})
            need(binding.getInt(key)==source.getInt(key)&&binding.getInt(key)==receipt.getInt(key),"RETURN_WINDOW");
        need(binding.getString("parent_model_run_id").equals(receipt.getString("model_run_id"))
                &&binding.getString("parent_model_run_id").equals(receipt.getString("parent_model_run_id"))
                &&binding.getString("model_receipt_sha256").equals(receipt.getString("model_receipt_sha256"))
                &&"tool_workflow".equals(receipt.getString("actor_kind"))&&Boolean.FALSE.equals(receipt.get("model_issued"))
                &&same(binding,receipt.getJSONObject("tool_workflow")),"RETURN_ORIGIN");
        need(source.getString("observation_id").equals(receipt.getString("observation_id"))
                &&source.getString("graph_sha256").equals(receipt.getString("source_graph_sha256"))
                &&source.getString("window_set_sha256").equals(receipt.getString("source_window_set_sha256"))
                &&binding.getString("node_id").equals(receipt.getString("proposed_node_id"))
                &&receipt.getString("fresh_observation_id").matches("[0-9a-f]{32}")
                &&!source.getString("observation_id").equals(receipt.getString("fresh_observation_id"))
                &&("same_live_ax_identity_and_subtree".equals(receipt.getString("target_continuity"))
                    ||"unchanged_complete_graph".equals(receipt.getString("target_continuity"))),"RETURN_SOURCE");
        JSONObject a=source.getJSONObject("window_after"),b=receipt.getJSONObject("window_ownership");
        for(String key:new String[]{"display_id","task_id","parent_task_id","full_uid","user_id"})need(a.getInt(key)==b.getInt(key),"RETURN_OWNER");
        need(b.getInt("user_id")==10&&a.getString("task_token_id").equals(b.getString("task_token_id"))
                &&receipt.getLong("finished_elapsed_ms")>=source.getLong("finished_elapsed_ms")
                &&receipt.getLong("finished_elapsed_ms")<=now&&now<binding.getLong("read_deadline_elapsed_ms"),"RETURN_CLOCK");
    }
    private static boolean same(JSONObject a,JSONObject b)throws Exception{
        if(a.length()!=b.length())return false;for(Iterator<String> it=a.keys();it.hasNext();){String k=it.next();if(!b.has(k))return false;
            Object x=a.get(k),y=b.get(k);if(x instanceof JSONObject&&y instanceof JSONObject){if(!same((JSONObject)x,(JSONObject)y))return false;}
            else if(!x.equals(y))return false;}return true;
    }
    private static void write(Grant grant,String part,JSONObject value)throws Exception{
        MobiMindPrivateFiles.writeNew(new File(grant.run.resource.directory,"flight-arrival-"+grant.id+"-"+part+".json"),value.toString().getBytes(StandardCharsets.UTF_8));
    }
    private static void need(boolean yes,String why){if(!yes)throw new IllegalStateException("FLIGHT_CITY_"+why);}
}
