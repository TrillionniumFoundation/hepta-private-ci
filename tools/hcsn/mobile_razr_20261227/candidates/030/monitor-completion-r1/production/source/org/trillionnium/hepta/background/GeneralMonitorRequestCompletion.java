package org.trillionnium.hepta.background;

import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.Map;

/** In-memory completion identity for one authenticated RPC. This object only
 * permits discarding an unusable monitor read; it never grants a policy result,
 * an input, a deadline extension, or cleanup authority. */
final class GeneralMonitorRequestCompletion {
    private final Object broker,peer,request;
    private final Thread requestThread;
    private final String requestId,generation,targetSha,scopeSha;
    private final int ownerUid;
    private final long opened,deadline,lease;
    private boolean ended,completed;
    private long endedAt=-1;

    private GeneralMonitorRequestCompletion(Object broker,Object peer,BrokerProtocol.Config config,
            BrokerProtocol.Request request,long lease,long now){
        this.broker=broker;this.peer=peer;this.request=request;requestThread=Thread.currentThread();
        requestId=request.requestId;generation=config.generation;targetSha=config.profileTarget.sha256;
        scopeSha=config.publicOwnGroupScope.sha256;ownerUid=config.ownerUid;
        opened=now;deadline=Math.min(request.deadline,lease);this.lease=lease;
    }

    /** Called only immediately after the existing request.authenticate returned.
     * A replay or unsupported domain can invalidate a preceding ticket, but
     * cannot acquire new execution authority here. */
    static GeneralMonitorRequestCompletion authenticated(Object broker,Object peer,BrokerProtocol.Config config,
            BrokerProtocol.Request request,int peerUid,long lease,long now){
        if(broker==null||peer==null||config==null||request==null||!config.generalAppLease
                ||config.publicOwnGroupScope==null||config.profileTarget==null
                ||peerUid!=config.ownerUid||lease!=config.expiresElapsedMs
                ||!config.generation.equals(request.generation)
                ||!config.profileTarget.sha256.equals(request.profileTargetSha256)
                ||!config.publicOwnGroupScope.sha256.equals(request.displayScopeSha256)
                ||now<0||now>=lease||now>=request.deadline)return null;
        return new GeneralMonitorRequestCompletion(broker,peer,config,request,lease,now);
    }

    /** Called from the original socket finally, after writeFrame and socket
     * close returned/was attempted, before the original deadline fields clear.
     * Failure, retirement, an old peer, a replay with no live request deadline,
     * or completion at/after the original deadline never creates proof. */
    static void finish(GeneralMonitorRequestCompletion exact,Object broker,Object peer,boolean frameReturned,
            long activeDeadline,long now,boolean retired){
        if(exact!=null)exact.finishOriginal(broker,peer,frameReturned,activeDeadline,now,retired);
    }
    private synchronized void finishOriginal(Object owner,Object socket,boolean frameReturned,
            long activeDeadline,long now,boolean retired){
        if(owner!=broker||socket!=peer||Thread.currentThread()!=requestThread||ended)return;
        ended=true;endedAt=now;
        completed=frameReturned&&!retired&&activeDeadline==deadline&&now>=opened&&now<deadline&&now<lease;
    }
    synchronized boolean binds(Object owner,long readStarted,long originalRequestDeadline,long originalLease){
        return owner==broker&&request!=null&&originalLease==lease&&originalRequestDeadline==deadline
                &&readStarted>=opened&&readStarted<deadline&&(!ended||(completed&&readStarted<=endedAt));
    }
    synchronized boolean completedFor(Object owner,GeneralMonitorRequestCompletion current,
            long readStarted,long originalRequestDeadline,long originalLease,long now){
        return current==this&&binds(owner,readStarted,originalRequestDeadline,originalLease)
                &&completed&&ended&&endedAt>=readStarted&&now>=endedAt;
    }
    synchronized Map<String,Object> evidence(){
        Map<String,Object> row=new LinkedHashMap<String,Object>();
        row.put("schema","hepta.general-monitor-original-request-completion.v1");
        row.put("request_id",requestId);row.put("generation",generation);row.put("owner_uid",ownerUid);
        row.put("target_sha256",targetSha);row.put("scope_sha256",scopeSha);
        row.put("authenticated_elapsed_ms",opened);row.put("original_request_deadline_elapsed_ms",deadline);
        row.put("lease_deadline_elapsed_ms",lease);row.put("original_socket_finally_elapsed_ms",endedAt);
        row.put("original_frame_returned_and_completed_before_deadline",completed);
        row.put("original_request_object_retained",request!=null);
        row.put("original_deadline_extended",false);row.put("serialized_evidence_is_authority",false);
        row.put("grants_action_or_cleanup_authority",false);
        return Collections.unmodifiableMap(row);
    }
}
