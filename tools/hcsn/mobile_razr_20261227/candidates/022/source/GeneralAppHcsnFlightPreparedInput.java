package org.trillionnium.hepta.local;
import android.os.SystemClock;
import java.io.File;
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import org.json.JSONObject;
import org.trillionnium.hepta.background.WindowOwnership;

/** One read-only finite Ctrip route preparation before a new HCSN proposal. The original
 * dispatcher still reads a distinct complete AX graph, compares the live
 * target, performs finalInputRead and invokes one original claim. */
final class GeneralAppHcsnFlightPreparedInput implements AutoCloseable {
    final String id=UUID.randomUUID().toString();
    final GeneralAppHcsnSearchProposal.Request request;
    final GeneralAppSession.Run run;
    final GeneralAppResource resource;
    final GeneralAppObservation anchor,source;
    final GeneralAppSession.DispatchGate.UnclaimedBoundary boundary;
    final WindowOwnership before,after;
    final Lease lease;
    final int actions,decisions,forwards,verifiedInputs,consumedAttempts;
    final String stateSha;
    final GeneralAppHcsnFlightRoute.Plan plan;
    final int modelRounds,routedInputs;
    private final Thread thread=Thread.currentThread();

    /** The real path uses this state machine; identities are references. */
    static final class Lease {
        final Object owner,source,before,after;
        final Thread thread=Thread.currentThread();
        final long started,deadline,taskDeadline,leaseDeadline,proofObserved,proofExpires,firstProofExpires,inputDeadline;
        private Object action;
        private String model;
        private int phase; // 0 prepared, 1 selected, 2 read consumed, 3 retired
        Lease(Object owner,Object source,Object before,Object after,long started,long deadline,
                long completed,long taskDeadline,long leaseDeadline,long proofObserved,long proofExpires,long firstProofExpires){
            need(owner!=null&&source!=null&&before!=null&&after!=null&&before!=after,
                    "LIVE_PREPARATION_IDENTITIES");
            need(started>=0&&started<=completed&&completed<deadline&&deadline-started<=16000
                    &&deadline<=taskDeadline&&deadline<=leaseDeadline
                    &&proofObserved>=started&&proofObserved<=completed&&proofExpires>proofObserved
                    &&proofExpires-proofObserved<=10000,"ORIGINAL_PREPARATION_CLOCK");
            long input=Math.min(deadline,Math.min(proofExpires,firstProofExpires));
            need(completed<input,"ORIGINAL_PROOF_ALREADY_EXPIRED");
            this.owner=owner;this.source=source;this.before=before;this.after=after;
            this.started=started;this.deadline=deadline;this.taskDeadline=taskDeadline;
            this.leaseDeadline=leaseDeadline;this.proofObserved=proofObserved;this.proofExpires=proofExpires;
            this.firstProofExpires=firstProofExpires;
            inputDeadline=input;
        }

        void prepared(Object owner,Object source,Object before,Object after,long now){
            identities(owner,source,before,after,now);need(phase==0,"PREPARATION_ALREADY_SELECTED");
        }
        void select(Object owner,Object source,Object before,Object after,Object action,String model,long now){
            prepared(owner,source,before,after,now);
            need(action!=null&&model!=null&&model.matches("[0-9a-f]{32}"),"NEW_TYPED_SELECTION_REQUIRED");
            this.action=action;this.model=model;phase=1;
        }
        long bound(Object owner,Object source,Object before,Object after,Object action,String model,long now,long ordinary){
            selected(owner,source,before,after,action,model,now);
            need(phase==1&&ordinary>now,"PREPARATION_BEFORE_CONSUMPTION");
            return Math.min(ordinary,inputDeadline);
        }
        void consume(Object owner,Object source,Object before,Object after,Object action,String model,long now,long deadline){
            selected(owner,source,before,after,action,model,now);
            need(phase==1&&deadline>now&&deadline<=inputDeadline,"ONE_PREPARED_AX_READ");
            phase=2;
        }
        void readCurrent(Object owner,Object source,Object before,Object after,Object action,String model,long now){
            selected(owner,source,before,after,action,model,now);need(phase==2,"PREPARED_AX_READ_NOT_CONSUMED");
        }
        private void selected(Object owner,Object source,Object before,Object after,Object action,String model,long now){
            identities(owner,source,before,after,now);
            need((phase==1||phase==2)&&action==this.action&&model!=null&&model.equals(this.model),
                    "CURRENT_TYPED_SELECTION_IDENTITY");
        }
        private void identities(Object owner,Object source,Object before,Object after,long now){
            need(Thread.currentThread()==thread&&phase!=3&&owner==this.owner&&source==this.source
                    &&before==this.before&&after==this.after,"SAME_LIVE_PREPARATION_REQUIRED");
            need(now>=started&&now>=proofObserved&&now<inputDeadline,"ORIGINAL_PREPARATION_EXPIRED");
        }
        void retire(){need(Thread.currentThread()==thread,"PREPARATION_THREAD");phase=3;}
    }

    GeneralAppHcsnFlightPreparedInput(GeneralAppHcsnSearchProposal.Request request,GeneralAppObservation anchor,
            GeneralAppObservation source,GeneralAppHcsnFlightRoute.Plan plan,
            GeneralAppSession.DispatchGate.UnclaimedBoundary boundary,
            long started,long deadline,int actions,int decisions,int forwards,int verifiedInputs,
            int consumedAttempts,int modelRounds,int routedInputs,String stateSha)throws Exception{
        need(request!=null&&source!=null&&anchor!=null&&source!=anchor&&boundary!=null&&stateSha!=null,
                "LIVE_PREPARATION_REQUIRED");
        this.request=request;run=request.run;resource=request.resource;this.anchor=anchor;this.source=source;
        this.boundary=boundary;before=source.before;after=source.after;
        need(plan!=null&&plan.sourceId.equals(source.id)&&plan.sourceGraph.equals(source.graph.sha256),
                "CURRENT_PREPARED_ROUTE");
        this.plan=plan;this.modelRounds=modelRounds;this.routedInputs=routedInputs;
        this.actions=actions;this.decisions=decisions;this.forwards=forwards;
        this.verifiedInputs=verifiedInputs;this.consumedAttempts=consumedAttempts;this.stateSha=stateSha;
        lease=new Lease(request,source,before,after,started,deadline,source.completed,
                request.originalTask.taskDeadlineElapsedMillis,resource.expires,
                after.observedElapsedMs,after.expiresElapsedMs,before.expiresElapsedMs);
        live();lease.prepared(request,source,before,after,SystemClock.elapsedRealtime());
    }

    void live()throws Exception{
        need(Thread.currentThread()==thread&&request.run==run&&request.resource==resource
                &&run.resource==resource&&run.hcsnSearchRequest==request&&anchor.run==run&&source.run==run
                &&source.graph!=anchor.graph&&!anchor.graph.closed&&!source.graph.closed
                &&source.graph.run==run&&before==source.before&&after==source.after
                &&resource.display>1&&source.graph.window.display==resource.display
                &&source.graph.window.same(anchor.graph.window)
                &&source.graph.window.set.sha256.equals(anchor.graph.window.set.sha256)
                &&anchor.after.taskTokenId.equals(after.taskTokenId)
                &&anchor.after.parentTaskId==after.parentTaskId
                &&before.taskTokenId.equals(after.taskTokenId)&&before.parentTaskId==after.parentTaskId
                &&before.sameDomain(after)&&boundary.unchanged(),"LIVE_PREPARATION_SCOPE_CHANGED");
        request.requireScope();
        after.requireMatches(resource.target(),resource.generation,source.graph.window.display,
                source.graph.window.id,source.graph.window.task,SystemClock.elapsedRealtime());
        source.graph.requireWindowCurrent();
    }
    void select(ActionDecision action,String model)throws Exception{
        live();lease.select(request,source,before,after,action,model,SystemClock.elapsedRealtime());
    }
    JSONObject evidence()throws Exception{
        return new JSONObject().put("preparation_id",id)
                .put("source_observation_id",anchor.id).put("source_graph_sha256",anchor.graph.sha256)
                .put("observation_id",source.id).put("graph_sha256",source.graph.sha256)
                .put("preparation_started_elapsed_ms",lease.started)
                .put("preparation_deadline_elapsed_ms",lease.deadline)
                .put("input_deadline_elapsed_ms",lease.inputDeadline)
                .put("original_work_deadline_elapsed_ms",lease.taskDeadline)
                .put("original_lease_deadline_elapsed_ms",lease.leaseDeadline)
                .put("before_proof_sha256",before.sha256).put("after_proof_sha256",after.sha256)
                .put("proof_observed_elapsed_ms",after.observedElapsedMs)
                .put("proof_expires_elapsed_ms",after.expiresElapsedMs)
                .put("before_proof_expires_elapsed_ms",before.expiresElapsedMs)
                .put("window_id",source.graph.window.id).put("task_id_android",source.graph.window.task)
                .put("display_id",source.graph.window.display).put("window_set_sha256",source.graph.window.set.sha256)
                .put("numeric_state_sha256",stateSha).put("action_attempts",actions)
                .put("consumed_attempts",consumedAttempts).put("model_rounds_before",modelRounds).put("routed_inputs_before",routedInputs).put("typed_numeric_decisions_before",decisions)
                .put("actual_gpu_forward_calls_before",forwards).put("verified_effects_before",verifiedInputs)
                .put("complete_preparation_before_model",true).put("new_proposal_only",true)
                .put("same_live_proof_objects",true).put("serialized_evidence_grants_authority",false)
                .put("numeric_state_committed",false).put("input_replayed",false)
                .put("proof_deadline_extended",false).put("preparation_deadline_extended",false);
    }
    static GeneralAppObservation prepare(GeneralAppSession.Run run,long deadline)throws Exception{
        return GeneralAppObservation.captureOriginalJd021(run,false,true,deadline,"GENERAL_APP_ACTION");
    }
    /** Always retain the original normal-search guard before clamping. */
    static long preparationDeadline(GeneralAppObservation source,ActionDecision action,String model,long ordinary)throws Exception{
        long original=GeneralAppHcsnJdPreparedInput.preparationDeadline(source,action,model,ordinary);
        GeneralAppHcsnFlightPreparedInput prepared=current(source,action,model);
        if(prepared==null)return original;
        prepared.live();
        return prepared.lease.bound(prepared.request,source,source.before,source.after,action,model,
                SystemClock.elapsedRealtime(),original);
    }

    /** Unrelated callers delegate to the unchanged private original capture. */
    static GeneralAppObservation capture(GeneralAppSession.Run run,boolean modelInput,boolean actionPreparation,
            long deadline,String code,GeneralAppObservation source,ActionDecision action,String model)throws Exception{
        GeneralAppHcsnFlightPreparedInput prepared=current(source,action,model);
        if(prepared==null)return GeneralAppHcsnJdPreparedInput.capture(run,modelInput,actionPreparation,deadline,code,source,action,model);
        need(run==prepared.run&&!modelInput&&actionPreparation&&"GENERAL_APP_ACTION".equals(code),
                "ORIGINAL_ACTION_CAPTURE_DOMAIN");
        prepared.live();
        prepared.lease.consume(prepared.request,source,source.before,source.after,action,model,
                SystemClock.elapsedRealtime(),deadline);
        long started=SystemClock.elapsedRealtime();
        GeneralAppObservation.Graph graph=null;GeneralAppObservation fresh=null;boolean keep=false;
        try{
            graph=GeneralAppObservation.Graph.read(run,deadline);
            prepared.request.requirePreparedRoutedSelection(source,action,model);
            prepared.live();
            prepared.lease.readCurrent(prepared.request,source,source.before,source.after,action,model,
                    SystemClock.elapsedRealtime());
            need(graph!=source.graph&&graph.run==run&&!graph.closed
                    &&source.graph.window.same(graph.window)
                    &&source.graph.window.set.sha256.equals(graph.window.set.sha256),
                    "CURRENT_COMPLETE_AX_WINDOW_CHANGED");
            prepared.after.requireMatches(prepared.resource.target(),prepared.resource.generation,
                    graph.window.display,graph.window.id,graph.window.task,SystemClock.elapsedRealtime());
            need(SystemClock.elapsedRealtime()<deadline,"CURRENT_COMPLETE_AX_DEADLINE");
            fresh=GeneralAppObservation.constructJd021(run,started,SystemClock.elapsedRealtime(),
                    graph,prepared.before,prepared.after);graph=null;
            fresh.evidence.put("graph_consistency","latest_complete_owned_ax_snapshot")
                    .put("observation_alone_grants_input",false)
                    .put("hcsn_flight_prepared_route",prepared.evidence()
                            .put("phase","new_complete_ax_under_original_live_preparation"));
            String wire=fresh.evidence.toString();
            MobiMindPrivateFiles.writeNew(new File(run.resource.directory,"observation-"+fresh.id+".json"),
                    wire.getBytes(StandardCharsets.UTF_8));
            run.lastObservation.publishedAfterWrite(wire);
            // currentAxTarget, semantic checks, finalInputRead and one-use claim
            // remain in the original caller. No target is substituted here.
            keep=true;return fresh;
        }finally{
            if(graph!=null)graph.close();
            if(!keep&&fresh!=null)fresh.close();
        }
    }
    private static GeneralAppHcsnFlightPreparedInput current(GeneralAppObservation source,
            ActionDecision action,String model)throws Exception{
        need(source!=null&&source.run!=null,"ORIGINAL_DISPATCH_SOURCE_REQUIRED");
        GeneralAppHcsnSearchProposal.Request request=source.run.hcsnSearchRequest;
        return request==null?null:request.requirePreparedRoutedSelection(source,action,model);
    }
    static boolean sameRole(GeneralAppHcsnFlightRoute.Plan a,GeneralAppHcsnFlightRoute.Plan b){
        return a!=null&&b!=null&&a!=b&&a.role!=GeneralAppHcsnFlightRoute.Role.FORM_READY
                &&a.role==b.role&&a.phase.equals(b.phase)&&a.field.equals(b.field)
                &&a.literal.equals(b.literal)&&a.label!=null&&a.label.equals(b.label)
                &&a.oneUseKey().equals(b.oneUseKey())&&!a.sourceId.equals(b.sourceId);
    }
    public void close(){lease.retire();}
    private static void need(boolean ok,String why){
        if(!ok)throw new IllegalStateException("HCSN_FLIGHT_PREPARED_"+why);
    }
}
