package org.trillionnium.hepta.background;

import java.io.IOException;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.function.LongSupplier;
import org.json.JSONArray;
import org.json.JSONObject;

/** A separate expired-owner cleanup interval, never a business admission.
 * Only the live broker supplies its original create-returned handle. Serialized
 * observations cannot construct Proof or confer release authority. */
public final class ExplicitReadOnlyUnlaunchedDisplayCleanup {
    public static final String ATTEMPT_SCHEMA="hepta.explicit-readonly-unlaunched-display-cleanup-attempt.v1";
    private static final String INTERVAL_SCHEMA="hepta.explicit-readonly-unlaunched-display-cleanup.v1";
    private final BrokerProtocol.Config config;
    private final ProfileDisplayCustody custody;
    private final LongSupplier clock;
    private final AtomicBoolean entered=new AtomicBoolean();
    private volatile Proof completed;
    private volatile boolean releaseAttempted,releaseReturned;
    private volatile long releaseBegan,releaseEnded;
    ExplicitReadOnlyUnlaunchedDisplayCleanup(BrokerProtocol.Config config,ProfileDisplayCustody custody,LongSupplier clock){
        if(config==null||config.generalAppLease||config.protocolVersion()!=BrokerProtocol.EXPLICIT_PROFILE_READONLY_VERSION
                ||config.publicOwnGroupScope==null||config.profileTarget==null
                ||config.profileTarget.profile.userId!=10||config.retainedCleanupTokenSha256==null
                ||custody==null||clock==null)throw new IllegalArgumentException("EXPLICIT_UNLAUNCHED_CLEANUP_OWNER_REQUIRED");
        this.config=config;this.custody=custody;this.clock=clock;
    }
    static final class State {
        final GeneralAppRetainedAbsence.State original;
        final boolean watchdogHeld,detachCompleted,frozenFramework,originalHandle;
        State(GeneralAppRetainedAbsence.State original,boolean watchdogHeld,boolean detachCompleted,
                boolean frozenFramework,boolean originalHandle){
            this.original=original;this.watchdogHeld=watchdogHeld;this.detachCompleted=detachCompleted;
            this.frozenFramework=frozenFramework;this.originalHandle=originalHandle;
        }
        void require(boolean released,boolean sealed)throws IOException{
            need(original!=null,"EXPLICIT_UNLAUNCHED_CLEANUP_STATE_MISSING");original.require(sealed);
            need(original.display>1&&original.releaseAttempted==released&&watchdogHeld&&detachCompleted
                    &&frozenFramework&&originalHandle,"EXPLICIT_UNLAUNCHED_CLEANUP_ORIGINAL_OWNER_NOT_DRAINED");
        }
    }
    interface ApiEntry {
        void beforeCall()throws Exception;
        void returned()throws Exception;
    }
    interface Probe {
        State state()throws Exception;
        String originalHistorySha256()throws Exception;
        JSONObject sample(long deadline,boolean afterRelease)throws Exception;
        void requireCurrentHistoryPair(int first,int last,long maximumAgeAdvance)throws Exception;
        void releaseOriginalHandle(long sampleStarted,long deadline,ApiEntry entry)throws Exception;
        void sealAfterCurrentDisplayAbsence(long deadline)throws Exception;
        void pause()throws Exception;
    }
    static final class Proof {
        private final ExplicitReadOnlyUnlaunchedDisplayCleanup owner;
        private final BrokerProtocol.RetainedCleanupRequest request;
        private final String interval;
        private Proof(ExplicitReadOnlyUnlaunchedDisplayCleanup owner,BrokerProtocol.RetainedCleanupRequest request,JSONObject interval){
            this.owner=owner;this.request=request;this.interval=interval.toString();
        }
        JSONObject evidence()throws Exception{return new JSONObject(interval);}
        void requireRequest(BrokerProtocol.RetainedCleanupRequest exact)throws IOException{
            need(request==exact,"EXPLICIT_UNLAUNCHED_CLEANUP_REQUEST_CHANGED");
        }
    }
    boolean owns(ProfileDisplayCustody exact,Proof proof){
        return exact==custody&&ownsProof(proof);
    }
    boolean ownsProof(Proof proof){return proof!=null&&proof==completed&&proof.owner==this;}
    boolean releaseAttempted(){return releaseAttempted;}
    boolean releaseReturned(){return releaseReturned;}
    Proof cleanup(final BrokerProtocol.RetainedCleanupRequest request,final Probe probe)throws Exception{
        need(request!=null&&probe!=null&&entered.compareAndSet(false,true),"EXPLICIT_UNLAUNCHED_CLEANUP_ALREADY_ENTERED");
        final long began=clock.getAsLong();request.authenticate(config,config.ownerUid,began);
        final Thread thread=Thread.currentThread();
        State origin=probe.state();origin.require(false,false);
        final int display=origin.original.display;
        final String history=probe.originalHistorySha256();
        need(ProfileIdentity.hash(history),"EXPLICIT_UNLAUNCHED_CLEANUP_HISTORY_PROVENANCE");
        JSONArray before=new JSONArray(),after=new JSONArray();
        JSONObject first=sample(probe,request,display,history,began,false);
        before.put(first);probe.pause();
        JSONObject second=sample(probe,request,display,history,began,false);before.put(second);
        sameOutside(first,second);
        need(first.get("original_display_present").equals(second.get("original_display_present")),
                "EXPLICIT_UNLAUNCHED_CLEANUP_DISPLAY_CHANGED_BEFORE_EFFECT");
        probe.requireCurrentHistoryPair(0,1,(clock.getAsLong()-began)/1000+2);
        requireOwner(probe,display,history,request.deadline,false);
        final long lastStarted=number(second,"started_elapsed_ms");
        final boolean alreadyAbsent=!second.getBoolean("original_display_present");
        if(!alreadyAbsent){
            need(first.get("original_display_identity_sha256").equals(second.get("original_display_identity_sha256")),
                    "EXPLICIT_UNLAUNCHED_CLEANUP_DISPLAY_IDENTITY_CHANGED");
            probe.releaseOriginalHandle(lastStarted,request.deadline,new ApiEntry(){
                public void beforeCall()throws Exception{
                    need(Thread.currentThread()==thread&&!releaseAttempted,"EXPLICIT_UNLAUNCHED_CLEANUP_RELEASE_REPLAY");
                    requireOwner(probe,display,history,request.deadline,false);
                    long now=clock.getAsLong();
                    need(now>=lastStarted&&now-lastStarted<1500&&now<request.deadline,
                            "EXPLICIT_UNLAUNCHED_CLEANUP_FINAL_CENSUS_STALE");
                    // Consume immediately before the adapter's only original-handle call.
                    // A thrown/lost callback can never turn this flag back to false.
                    releaseBegan=now;releaseAttempted=true;
                }
                public void returned()throws Exception{
                    need(Thread.currentThread()==thread&&releaseAttempted&&!releaseReturned,
                            "EXPLICIT_UNLAUNCHED_CLEANUP_RELEASE_RETURN_ORDER");
                    releaseEnded=clock.getAsLong();releaseReturned=true;
                    need(releaseEnded>=releaseBegan&&releaseEnded<request.deadline,
                            "EXPLICIT_UNLAUNCHED_CLEANUP_RELEASE_RETURN_LATE");
                }
            });
            need(releaseAttempted&&releaseReturned,"EXPLICIT_UNLAUNCHED_CLEANUP_RELEASE_ENTRY_OR_RETURN_MISSING");
        }
        requireOwner(probe,display,history,request.deadline,false);
        // Full include-disabled absence precedes the original future-worker seal.
        probe.sealAfterCurrentDisplayAbsence(request.deadline);
        requireOwner(probe,display,history,request.deadline,true);
        for(int i=0;i<2;i++){
            if(i>0)probe.pause();
            JSONObject current=sample(probe,request,display,history,began,true);
            sameOutside(first,current);after.put(current);
            probe.requireCurrentHistoryPair(0,2+i,(clock.getAsLong()-began)/1000+2);
        }
        requireOwner(probe,display,history,request.deadline,true);
        long finished=clock.getAsLong();
        JSONObject interval=new JSONObject().put("schema",INTERVAL_SCHEMA)
                .put("task_id",config.publicOwnGroupScope.taskId).put("generation",config.generation)
                .put("owner_uid",config.ownerUid).put("boot_count",config.publicOwnGroupScope.bootCount)
                .put("target_sha256",config.profileTarget.sha256).put("scope_sha256",config.publicOwnGroupScope.sha256)
                .put("token_sha256",config.retainedCleanupTokenSha256).put("request_id",request.requestId)
                .put("request_started_elapsed_ms",request.started).put("deadline_elapsed_ms",request.deadline)
                .put("started_elapsed_ms",began).put("finished_elapsed_ms",finished).put("display_id",display)
                .put("original_history_sha256",history).put("original_create_handle_retained",true)
                .put("task_launch_attempted",false).put("target_input_dispatched",false)
                .put("admission_irrevocably_retired",true).put("future_surface_calls_sealed",true)
                .put("historical_unknown_preserved",true).put("old_cleanup_known",false)
                .put("old_history_restored",false).put("current_interval_history_verified",true)
                .put("already_absent_before",alreadyAbsent).put("display_release_attempts",releaseAttempted?1:0)
                .put("display_release_returned",releaseReturned).put("release_started_elapsed_ms",releaseBegan)
                .put("release_returned_elapsed_ms",releaseEnded).put("retirement_effects_attempted",releaseAttempted)
                .put("current_owned_display_absent",true).put("before",before).put("after",after);
        requireInterval(interval,config.publicOwnGroupScope,config.profileTarget,config.retainedCleanupTokenSha256,request,finished);
        Proof proof=new Proof(this,request,interval);completed=proof;return proof;
    }
    private void requireOwner(Probe probe,int display,String history,long deadline,boolean sealed)throws Exception{
        State state=probe.state();state.require(releaseAttempted,sealed);
        need(state.original.display==display&&history.equals(probe.originalHistorySha256()),
                "EXPLICIT_UNLAUNCHED_CLEANUP_ORIGINAL_STATE_CHANGED");
        need(clock.getAsLong()<deadline,"EXPLICIT_UNLAUNCHED_CLEANUP_DEADLINE");
    }
    private JSONObject sample(Probe probe,BrokerProtocol.RetainedCleanupRequest request,int display,String history,
            long began,boolean after)throws Exception{
        requireOwner(probe,display,history,request.deadline,after);
        JSONObject out=probe.sample(request.deadline,after);
        requireSample(out,config.profileTarget,display,began,clock.getAsLong(),request.deadline,after);
        requireOwner(probe,display,history,request.deadline,after);
        return new JSONObject(out.toString());
    }
    private static void sameOutside(JSONObject first,JSONObject last)throws Exception{
        need(number(first,"finished_elapsed_ms")<=number(last,"started_elapsed_ms"),
                "EXPLICIT_UNLAUNCHED_CLEANUP_SAMPLE_ORDER");
        for(String key:new String[]{"outside_live_sha256","outside_display_sha256"})
            need(first.get(key).equals(last.get(key)),"EXPLICIT_UNLAUNCHED_CLEANUP_OUTSIDE_CHANGED");
        need(PublicProfileBusinessAbsenceRecovery.same(first.getJSONObject("physical"),last.getJSONObject("physical")),
                "EXPLICIT_UNLAUNCHED_CLEANUP_PHYSICAL_DEVICE_CHANGED");
    }
    /** Receipt validation grants no capability and never retires the App journal.
     * The unchanged ExplicitReadOnlyRecoveryMain independently proves full current
     * absence and root-process exit. A lost create reply may leave lease.display=-1. */
    public static void requireAttempt(JSONObject reply,ExplicitReadOnlyContract.Lease lease,
            BrokerProtocol.RetainedCleanupRequest request,long now)throws Exception{
        // Bounded old normal-cleanup diagnostics confer no authority.
        if(reply.has("prior_normal_cleanup_diagnostic")){
            need(reply.get("prior_normal_cleanup_diagnostic") instanceof JSONObject,
                    "EXPLICIT_UNLAUNCHED_CLEANUP_DIAGNOSTIC_TYPE");
            reply=new JSONObject(reply.toString());reply.remove("prior_normal_cleanup_diagnostic");
        }
        GeneralAppContract.keys(reply,"schema","request","claimed","entered","finished","finished_elapsed_ms",
                "current_absence_verified","failure","interval","business_admission_restored",
                "business_deadline_extended","old_failure_rewritten","request_replayed",
                "retirement_effects_attempted","display_release_returned");
        need(ATTEMPT_SCHEMA.equals(reply.get("schema"))&&lease!=null&&lease.spawned&&!lease.launchAttempted
                &&(lease.display==-1||lease.display>1)&&PublicProfileBusinessAbsenceRecovery.same(reply.getJSONObject("request"),
                        new JSONObject(request.evidence())),"EXPLICIT_UNLAUNCHED_CLEANUP_ATTEMPT_BINDING");
        yes(reply,"claimed","entered","finished","current_absence_verified");
        no(reply,"business_admission_restored","business_deadline_extended","old_failure_rewritten","request_replayed");
        long finished=number(reply,"finished_elapsed_ms");
        need(reply.get("failure")==JSONObject.NULL&&finished>=request.started&&finished<=now&&now<request.deadline,
                "EXPLICIT_UNLAUNCHED_CLEANUP_ATTEMPT_FAILED_OR_LATE");
        JSONObject interval=reply.getJSONObject("interval");
        requireInterval(interval,lease.scope,lease.target,lease.json().getString("retained_nonce_sha256"),request,now);
        need(number(interval,"finished_elapsed_ms")<=finished&&(lease.display==-1||number(interval,"display_id")==lease.display)
                &&interval.get("retirement_effects_attempted").equals(reply.get("retirement_effects_attempted"))
                &&interval.get("display_release_returned").equals(reply.get("display_release_returned")),
                "EXPLICIT_UNLAUNCHED_CLEANUP_ATTEMPT_EFFECT_OR_CLOCK");
    }
    private static void requireInterval(JSONObject p,PublicOwnGroupPolicy.Scope scope,ProfileInstallation target,
            String token,BrokerProtocol.RetainedCleanupRequest r,long now)throws Exception{
        GeneralAppContract.keys(p,"schema","task_id","generation","owner_uid","boot_count","target_sha256","scope_sha256",
                "token_sha256","request_id","request_started_elapsed_ms","deadline_elapsed_ms","started_elapsed_ms",
                "finished_elapsed_ms","display_id","original_history_sha256","original_create_handle_retained",
                "task_launch_attempted","target_input_dispatched","admission_irrevocably_retired","future_surface_calls_sealed",
                "historical_unknown_preserved","old_cleanup_known","old_history_restored","current_interval_history_verified",
                "already_absent_before","display_release_attempts","display_release_returned","release_started_elapsed_ms",
                "release_returned_elapsed_ms","retirement_effects_attempted","current_owned_display_absent","before","after");
        need(INTERVAL_SCHEMA.equals(p.get("schema"))&&scope.taskId.equals(p.get("task_id"))
                &&scope.generation.equals(p.get("generation"))&&number(p,"owner_uid")==scope.appUid
                &&number(p,"boot_count")==scope.bootCount&&target.sha256.equals(p.get("target_sha256"))
                &&scope.sha256.equals(p.get("scope_sha256"))&&token.equals(p.get("token_sha256"))
                &&r.requestId.equals(p.get("request_id"))&&scope.taskId.equals(r.taskId)
                &&scope.generation.equals(r.generation)&&scope.sha256.equals(r.scopeSha256)
                &&target.sha256.equals(r.targetSha256),"EXPLICIT_UNLAUNCHED_CLEANUP_INTERVAL_BINDING");
        long began=number(p,"started_elapsed_ms"),ended=number(p,"finished_elapsed_ms"),display=number(p,"display_id");
        need(number(p,"request_started_elapsed_ms")==r.started&&number(p,"deadline_elapsed_ms")==r.deadline
                &&r.deadline>r.started&&r.deadline-r.started<=BrokerProtocol.RetainedCleanupRequest.LIMIT_MS
                &&scope.expiresElapsedMs<=Long.MAX_VALUE-2000&&r.started>scope.expiresElapsedMs+2000
                &&began>=r.started&&ended>=began&&ended<=now&&now<r.deadline
                &&display>1&&display<=Integer.MAX_VALUE&&ProfileIdentity.hash(p.getString("original_history_sha256")),
                "EXPLICIT_UNLAUNCHED_CLEANUP_INTERVAL_CLOCK_OR_STATE");
        yes(p,"original_create_handle_retained","admission_irrevocably_retired","future_surface_calls_sealed",
                "historical_unknown_preserved","current_interval_history_verified","current_owned_display_absent");
        no(p,"task_launch_attempted","target_input_dispatched","old_cleanup_known","old_history_restored");
        need(p.get("already_absent_before") instanceof Boolean,"EXPLICIT_UNLAUNCHED_CLEANUP_ABSENCE_TYPE");
        boolean absent=p.getBoolean("already_absent_before");long attempts=number(p,"display_release_attempts");
        need(attempts==(absent?0:1)&&Boolean.valueOf(!absent).equals(p.get("retirement_effects_attempted"))
                &&Boolean.valueOf(!absent).equals(p.get("display_release_returned")),"EXPLICIT_UNLAUNCHED_CLEANUP_EFFECT_ACCOUNTING");
        JSONArray before=p.getJSONArray("before"),after=p.getJSONArray("after");
        need(before.length()==2&&after.length()==2,"EXPLICIT_UNLAUNCHED_CLEANUP_SAMPLE_COUNT");
        long previous=began;JSONObject first=before.getJSONObject(0);
        for(int i=0;i<4;i++){
            JSONObject current=i<2?before.getJSONObject(i):after.getJSONObject(i-2);
            requireSample(current,target,(int)display,began,ended,r.deadline,i>=2);
            need(number(current,"started_elapsed_ms")>=previous,"EXPLICIT_UNLAUNCHED_CLEANUP_SAMPLE_ORDER");
            previous=number(current,"finished_elapsed_ms");
            if(i>0)sameOutside(first,current);
            if(i<2)need(Boolean.valueOf(!absent).equals(current.get("original_display_present")),
                    "EXPLICIT_UNLAUNCHED_CLEANUP_DISPLAY_PRESENCE");
        }
        long releaseAt=number(p,"release_started_elapsed_ms"),returnedAt=number(p,"release_returned_elapsed_ms");
        if(absent)need(releaseAt==0&&returnedAt==0,"EXPLICIT_UNLAUNCHED_CLEANUP_NO_EFFECT_CLOCK");
        else{
            JSONObject second=before.getJSONObject(1);
            need(first.get("original_display_identity_sha256").equals(second.get("original_display_identity_sha256"))
                    &&releaseAt>=number(second,"finished_elapsed_ms")
                    &&releaseAt-number(second,"started_elapsed_ms")<1500&&returnedAt>=releaseAt
                    &&returnedAt<=number(after.getJSONObject(0),"started_elapsed_ms"),
                    "EXPLICIT_UNLAUNCHED_CLEANUP_RELEASE_ORDER");
        }
        for(int i=0;i<2;i++)need(number(before.getJSONObject(i),"display_count")
                ==number(after.getJSONObject(i),"display_count")+(absent?0:1),"EXPLICIT_UNLAUNCHED_CLEANUP_DISPLAY_MEMBERSHIP");
    }
    private static void requireSample(JSONObject s,ProfileInstallation target,int display,long began,long ended,
            long deadline,boolean after)throws Exception{
        GeneralAppContract.keys(s,"started_elapsed_ms","finished_elapsed_ms","complete","target_sha256","target_user_id",
                "target_full_uid","display_id","installation_before_after_same","target_tasks_absent","target_recents_absent",
                "recorded_display_empty","physical_target_windows_absent","live_root_count","live_leaf_count","live_sha256",
                "outside_live_sha256","recents_sha256","current_history_validated","display_count","display_sha256",
                "outside_display_sha256","include_disabled_displays","original_display_present","original_display_identity_sha256",
                "physical","physical_observation");
        long a=number(s,"started_elapsed_ms"),b=number(s,"finished_elapsed_ms");
        need(a>=began&&b>=a&&b<=ended&&b<deadline&&b-a<1500,"EXPLICIT_UNLAUNCHED_CLEANUP_SAMPLE_STALE");
        need(target.sha256.equals(s.get("target_sha256"))&&number(s,"target_user_id")==target.profile.userId
                &&number(s,"target_full_uid")==target.fullUid&&number(s,"display_id")==display,
                "EXPLICIT_UNLAUNCHED_CLEANUP_SAMPLE_TARGET");
        yes(s,"complete","installation_before_after_same","target_tasks_absent","target_recents_absent",
                "recorded_display_empty","physical_target_windows_absent","current_history_validated","include_disabled_displays");
        need(s.get("original_display_present") instanceof Boolean,"EXPLICIT_UNLAUNCHED_CLEANUP_DISPLAY_PRESENCE_TYPE");
        boolean present=s.getBoolean("original_display_present");
        need(!after||!present,"EXPLICIT_UNLAUNCHED_CLEANUP_DISPLAY_STILL_PRESENT");
        if(present)need(ProfileIdentity.hash(s.getString("original_display_identity_sha256")),"EXPLICIT_UNLAUNCHED_CLEANUP_DISPLAY_IDENTITY");
        else need(s.get("original_display_identity_sha256")==JSONObject.NULL,"EXPLICIT_UNLAUNCHED_CLEANUP_ABSENT_IDENTITY");
        need(number(s,"live_root_count")>0&&number(s,"live_root_count")<=ProfileTaskPolicy.MAX_ROOTS
                &&number(s,"live_leaf_count")>=0&&number(s,"live_leaf_count")<=ProfileTaskPolicy.MAX_LEAVES
                &&number(s,"display_count")>=(present?3:2)&&number(s,"display_count")<=256,
                "EXPLICIT_UNLAUNCHED_CLEANUP_CENSUS_BOUND");
        for(String key:new String[]{"live_sha256","outside_live_sha256","recents_sha256","display_sha256","outside_display_sha256"})
            need(ProfileIdentity.hash(s.getString(key)),"EXPLICIT_UNLAUNCHED_CLEANUP_SAMPLE_HASH");
        JSONObject physical=s.getJSONObject("physical");GeneralAppContract.keys(physical,"0","1");
        need(ProfileIdentity.hash(physical.getString("0"))&&ProfileIdentity.hash(physical.getString("1")),
                "EXPLICIT_UNLAUNCHED_CLEANUP_PHYSICAL_IDENTITY");
        GeneralAppPhysicalObservation.requireEvidence(s.getJSONObject("physical_observation"),physical);
    }
    private static long number(JSONObject j,String key)throws Exception{return GeneralAppContract.number(j,key);}
    private static void yes(JSONObject j,String... keys)throws Exception{
        for(String key:keys)need(Boolean.TRUE.equals(j.get(key)),"EXPLICIT_UNLAUNCHED_CLEANUP_TRUE_FLAG");
    }
    private static void no(JSONObject j,String... keys)throws Exception{
        for(String key:keys)need(Boolean.FALSE.equals(j.get(key)),"EXPLICIT_UNLAUNCHED_CLEANUP_FALSE_FLAG");
    }
    private static void need(boolean value,String error)throws IOException{if(!value)throw new IOException(error);}
}