package org.trillionnium.hepta.local;

import android.os.SystemClock;
import java.io.File;
import java.nio.charset.StandardCharsets;
import java.util.LinkedHashMap;
import java.util.Map;
import org.json.JSONObject;
import org.trillionnium.hepta.background.GeneralAppContract;
import org.trillionnium.hepta.background.GeneralAppPermissionRequest;
import org.trillionnium.hepta.background.ProfileTarget;

/**
 * One live initial-prepare reply, handed to its actual permission Work once.
 * This is only a read-scheduling capability. It never completes preparation or
 * grants input; the old prepare_done exchange and its full checks still decide.
 * No deserializer, public constructor, process-global cache, deadline renewal,
 * or copied journal can create this object.
 */
final class GeneralAppInitialReadyHandoff {
    private final GeneralAppPermissionPreparation preparation;
    private final GeneralAppResource resource;
    private final BackgroundSession.RootRpcReply actual;
    private final JSONObject response;
    private final String responseBytes, requestId;
    private final long received, firstDeadline, preparationDeadline;
    private Object worker;
    private Thread workerThread;
    private long workerDeadline=-1, claimedAt=-1, confirmationAt=-1, requestAt=-1;
    private String confirmationRequest;
    // 0 offered, 1 initial state handed off, 2 confirmation read handed off,
    // 3 original prepare_done entered, 4 retired by another original operation.
    private int phase;
    private boolean diagnosticWritten;

    private GeneralAppInitialReadyHandoff(GeneralAppPermissionPreparation preparation,
            GeneralAppResource resource,BackgroundSession.RootRpcReply actual,
            JSONObject request,JSONObject response,long now)throws Exception {
        this.preparation=preparation;this.resource=resource;this.actual=actual;
        this.response=response;responseBytes=response.toString();
        requestId=request.getString("request_id");
        firstDeadline=request.getLong("deadline_elapsed_ms");
        preparationDeadline=preparation.deadline;received=now;
    }

    /** Exact callsite is after the original authenticated exchange, currentness,
     * deadline, cancellation and controller-runtime-handoff validation. */
    static void returned(GeneralAppResource resource,GeneralAppPermissionPreparation preparation,
            String operation,BackgroundSession.RootRpcReply actual,JSONObject request,
            JSONObject response)throws Exception {
        if(!"prepare".equals(operation)){
            GeneralAppInitialReadyHandoff previous=preparation.initialReadyHandoff;
            if(previous!=null)previous.returnedConfirmation(operation,request);
            return;
        }
        if(!preparation.runtimeHandoffRequested()
                ||!"APP_READY".equals(response.optString("profile_permission_preparation_state"))
                ||!Boolean.TRUE.equals(response.opt("profile_permission_preparing")))return;
        need(preparation.initialReadyHandoff==null,"DUPLICATE_INITIAL_REPLY");
        resource.requirePermissionPreparationActive(preparation);preparation.requireWorker();
        long now=SystemClock.elapsedRealtime();
        need(actual!=null&&actual.response==response&&actual.peerUid==0
                &&resource.owner==preparation.run&&preparation.resource==resource
                &&preparation.run.permissionPreparation==preparation
                &&preparation.runtimeHandoffObserved()
                &&resource.target() instanceof ProfileTarget&&resource.target().profile.userId==10
                &&ProfileTarget.CTRIP.equals(resource.target().packageName)
                &&resource.spawned&&resource.launchAttempted&&!resource.closing&&resource.display>1
                &&"ACTIVE".equals(resource.state)&&"ACTIVE".equals(response.opt("state"))
                &&Boolean.TRUE.equals(response.opt("ok"))&&Boolean.TRUE.equals(response.opt("dispatched"))
                &&Boolean.TRUE.equals(response.opt("profile_current_identity_verified"))
                &&Boolean.FALSE.equals(response.opt("public_scope_admission_retired"))
                &&Boolean.FALSE.equals(response.opt("public_scope_closing"))
                &&resource.last!=null&&resource.last.toString().equals(response.toString()),
                "ACTUAL_PREPARE_REPLY");
        need(request.getInt("version")==GeneralAppPermissionRequest.VERSION
                &&"prepare".equals(request.getString("op"))
                &&GeneralAppPermissionRequest.RUNTIME_HANDOFF.equals(request.getString("controller_runtime_handoff"))
                &&resource.task.equals(request.getString("owner_task_id"))
                &&resource.generation.equals(request.getString("generation"))
                &&resource.generation.equals(response.getString("generation"))
                &&resource.scope.sha256.equals(request.getString("display_scope_sha256"))
                &&resource.scope.sha256.equals(response.getString("display_scope_sha256"))
                &&resource.target().sha256.equals(request.getString("target_sha256"))
                &&resource.intent.ownerSha256.equals(request.getString("owner_sha256"))
                &&resource.authorizationSha256.equals(request.getString("authorization_sha256"))
                &&preparation.goal.contractSha256.equals(request.getString("owner_goal_sha256"))
                &&preparation.id.equals(request.getString("preparation_id"))
                &&request.getString("request_id").equals(response.getString("request_id"))
                &&resource.display==response.getInt("display_id")
                &&resource.expires==response.getLong("expires_elapsed_ms")
                &&request.getLong("preparation_started_elapsed_ms")==preparation.started
                &&request.getLong("preparation_deadline_elapsed_ms")==preparation.deadline,
                "PREPARATION_BINDING");
        long deadline=request.getLong("deadline_elapsed_ms");
        need(actual.began>=preparation.started&&now>=actual.began&&now<deadline
                &&deadline<=preparation.deadline&&preparation.deadline<=resource.expires
                &&preparation.run.modelRounds==0&&preparation.run.actions==0
                &&preparation.run.round==null&&!preparation.run.inModelCall,"CLOCK_OR_EFFECT");
        preparation.initialReadyHandoff=new GeneralAppInitialReadyHandoff(preparation,resource,actual,request,response,now);
    }

    /** Called at the original permissionRpc entrance. An intervening state,
     * permission-window or unexpected confirm retires this scheduling offer. */
    static void beforeRequest(GeneralAppPermissionPreparation preparation,String operation)throws Exception {
        GeneralAppInitialReadyHandoff value=preparation.initialReadyHandoff;
        if(value==null)return;
        synchronized(value){
            if(value.phase==2&&"prepare_done".equals(operation)){
                value.requireWorker(value.worker,value.workerDeadline);
                need(Thread.currentThread()==value.workerThread,"CONFIRM_THREAD");
                value.phase=3;value.requestAt=SystemClock.elapsedRealtime();
            }else{
                value.phase=4;
            }
        }
    }

    /** Returns null only when the old complete-read path remains applicable. */
    static String initial(GeneralAppPermissionPreparation preparation,Object worker,long deadline)throws Exception {
        if(preparation==null)return null;
        GeneralAppInitialReadyHandoff value=preparation.initialReadyHandoff;
        if(value==null)return null;
        synchronized(value){
            need(value.phase==0,"INITIAL_HANDOFF_REPLAY");
            value.requireWorker(worker,deadline);
            value.worker=worker;value.workerThread=Thread.currentThread();
            value.workerDeadline=deadline;value.claimedAt=SystemClock.elapsedRealtime();value.phase=1;
            return "APP_READY";
        }
    }

    /** Used only by the same Work.confirmReady immediately after initial().
     * The following original prepare_done performs fresh full owner and physical
     * confirmation; this method cannot produce COMPLETE. */
    static String confirmation(GeneralAppPermissionPreparation preparation,Object worker,long deadline)throws Exception {
        if(preparation==null)return null;
        GeneralAppInitialReadyHandoff value=preparation.initialReadyHandoff;
        if(value==null)return null;
        synchronized(value){
            if(value.phase>=3)return null; // original late-transition read path
            need(value.phase==1,"CONFIRM_HANDOFF_ORDER");
            value.requireWorker(worker,deadline);
            need(value.worker==worker&&value.workerThread==Thread.currentThread()
                    &&value.workerDeadline==deadline,"CONFIRM_WORKER_CHANGED");
            value.confirmationAt=SystemClock.elapsedRealtime();value.phase=2;
            return "APP_READY";
        }
    }

    private void requireWorker(Object actualWorker,long originalDeadline)throws Exception {
        need(actualWorker!=null&&preparation.initialReadyHandoff==this
                &&preparation.resource==resource&&resource.owner==preparation.run
                &&preparation.run.permissionPreparation==preparation
                &&preparation.deadline==preparationDeadline,"OWNER_CHANGED");
        preparation.requireInitialReadyWorker(actualWorker);
        resource.requirePermissionPreparationActive(preparation);
        long now=SystemClock.elapsedRealtime();
        need(now>=received&&now<preparationDeadline&&originalDeadline>now
                &&originalDeadline<=preparationDeadline&&resource.expires>=preparationDeadline
                &&actual.response==response&&response.toString().equals(responseBytes)
                &&resource.last!=null&&resource.last.toString().equals(responseBytes)
                &&preparation.run.modelRounds==0&&preparation.run.actions==0
                &&preparation.run.round==null&&!preparation.run.inModelCall,"NO_LONGER_INITIAL");
    }

    private synchronized void returnedConfirmation(String operation,JSONObject request)throws Exception {
        if(phase!=3||!"prepare_done".equals(operation))return;
        need(preparation.initialReadyHandoff==this&&Thread.currentThread()==workerThread
                &&requestAt>=confirmationAt&&confirmationAt>=claimedAt&&claimedAt>=received
                &&preparation.id.equals(request.getString("preparation_id"))
                &&preparationDeadline==request.getLong("preparation_deadline_elapsed_ms")
                &&!requestId.equals(request.getString("request_id")),"CONFIRM_RETURN_BINDING");
        confirmationRequest=request.getString("request_id");
    }

    /** A separate diagnostic, written only during original terminal publication.
     * The original RESULT and permission-terminal schema/meaning are unchanged. */
    static void record(GeneralAppPermissionPreparation preparation)throws Exception {
        GeneralAppInitialReadyHandoff value=preparation.initialReadyHandoff;
        if(value==null)return;
        synchronized(value){
            if(value.diagnosticWritten)return;
            Map<String,Object> m=new LinkedHashMap<String,Object>();
            m.put("schema","hepta.general-initial-ready-handoff.v1");
            m.put("task_id",value.resource.task);m.put("generation",value.resource.generation);
            m.put("target_sha256",value.resource.target().sha256);m.put("scope_sha256",value.resource.scope.sha256);
            m.put("preparation_id",preparation.id);m.put("original_preparation_deadline_elapsed_ms",value.preparationDeadline);
            m.put("first_request_id",value.requestId);m.put("first_request_deadline_elapsed_ms",value.firstDeadline);
            m.put("received_elapsed_ms",value.received);m.put("claimed_elapsed_ms",value.claimedAt);
            m.put("confirmation_handoff_elapsed_ms",value.confirmationAt);m.put("confirm_request_entered_elapsed_ms",value.requestAt);
            m.put("confirm_request_id",value.confirmationRequest==null?JSONObject.NULL:value.confirmationRequest);
            m.put("phase",value.phase);m.put("diagnostic_only",true);
            m.put("grants_input_or_cleanup_authority",false);m.put("business_success_claimed",false);
            m.put("deadline_extended",false);
            MobiMindPrivateFiles.writeNew(new File(value.resource.directory,"INITIAL-READY-HANDOFF.json"),
                    new JSONObject(m).toString().getBytes(StandardCharsets.UTF_8));
            value.diagnosticWritten=true;
        }
    }

    static void recordQuietly(GeneralAppPermissionPreparation preparation) {
        try { record(preparation); } catch(Exception unavailable) {
            // Diagnostic persistence cannot replace the original failure or
            // change preparation, cleanup, input or task admission.
        }
    }
    private static void need(boolean condition,String code){
        if(!condition)throw new IllegalStateException("GENERAL_INITIAL_READY_"+code);
    }
}
