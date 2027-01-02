package org.trillionnium.hepta.background;

import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.function.LongSupplier;

/** One authenticated cleanup interval. This object has no launch/input API and
 * never resets either the business deadline or the original failure receipts. */
final class RetainedProfileCleanupAttempt {
    interface Work {ProfileOwnedTask.RetainedCleanupProof run(long deadline)throws Exception;}
    interface ContactsWork {ContactsReadOnlyGroup.RetainedCleanupProof run(BrokerProtocol.RetainedCleanupRequest request)throws Exception;}
    private boolean contactsAttempt;
    private ContactsReadOnlyGroup contactsOwner;
    private ContactsReadOnlyGroup.RetainedCleanupProof contactsProof;
    interface GeneralWork {GeneralAppRetainedAbsence.Proof run(BrokerProtocol.RetainedCleanupRequest request)throws Exception;}
    interface UnlaunchedWork {GeneralAppUnlaunchedDisplayCleanup.Proof run(BrokerProtocol.RetainedCleanupRequest request)throws Exception;}
    interface PartialPrepareWork {ProfileOwnedTask.PartialPrepareProof run(BrokerProtocol.RetainedCleanupRequest request)throws Exception;}
    private ProfileOwnedTask.PartialPrepareProof partialPrepareProof;
    private boolean partialPrepareAttempt;
    private final BrokerProtocol.Config config;
    private final LongSupplier clock;
    private BrokerProtocol.RetainedCleanupRequest request;
    private BrokerProtocol.RetiredOwnerCleanupRequest retiredOwnerRequest;
    private ProfileOwnedTask.RetainedCleanupProof proof;
    private GeneralAppRetainedAbsence.Proof generalProof;
    private boolean generalAttempt,unlaunchedAttempt;
    private GeneralAppUnlaunchedDisplayCleanup unlaunchedOwner;
    private GeneralAppUnlaunchedDisplayCleanup.Proof unlaunchedProof;
    private boolean entered,finished;
    private String failure;
    private long finishedAt;
    RetainedProfileCleanupAttempt(BrokerProtocol.Config config,LongSupplier clock){
        if(config==null||clock==null)throw new IllegalArgumentException("RETAINED_CLEANUP_ATTEMPT_ARGUMENTS");
        this.config=config;this.clock=clock;
    }
    synchronized void claim(BrokerProtocol.RetainedCleanupRequest next,int peerUid)throws Exception{
        next.authenticate(config,peerUid,clock.getAsLong());
        if(request!=null)throw new BrokerProtocol.Refusal("RETAINED_CLEANUP_ALREADY_CLAIMED");
        request=next;
    }
    synchronized void claimRetiredOwner(BrokerProtocol.RetiredOwnerCleanupRequest next,int peerUid)throws Exception{
        next.authenticate(config,peerUid,clock.getAsLong());
        if(request!=null)throw new BrokerProtocol.Refusal("RETAINED_CLEANUP_ALREADY_CLAIMED");
        request=next.original;retiredOwnerRequest=next;
    }
    static boolean retiredOwnerReady(boolean general,boolean token,boolean scoped,boolean target,boolean admissionRetired,
            boolean closing,boolean serving,boolean creating,boolean effect,boolean cleanupDone,boolean detached,
            boolean retained,boolean originalTask,boolean exactHandle,boolean frozen,boolean launched,boolean contacts){
        return general&&token&&scoped&&target&&admissionRetired&&closing&&!serving&&!creating&&!effect&&cleanupDone
                &&detached&&retained&&originalTask&&exactHandle&&frozen&&launched&&!contacts;
    }
    synchronized boolean claimed(){return request!=null;}
    synchronized void requireFailedRequest(String id)throws BrokerProtocol.Refusal{
        if(explicitUnlaunchedAttempt032)throw new BrokerProtocol.Refusal("RETAINED_EMPTY_PRIOR_FAILURE_REQUIRED");
        if(retiredOwnerRequest!=null||contactsAttempt||generalAttempt||partialPrepareAttempt||unlaunchedAttempt||request==null||!request.requestId.equals(id)||!entered||!finished||proof!=null||failure==null)
            throw new BrokerProtocol.Refusal("RETAINED_EMPTY_PRIOR_FAILURE_REQUIRED");
    }
    void run(Work work)throws Exception{
        final long deadline;
        synchronized(this){
            if(request==null||entered||work==null)throw new BrokerProtocol.Refusal("RETAINED_CLEANUP_ALREADY_ENTERED");
            entered=true;deadline=request.deadline;
        }
        try{
            if(clock.getAsLong()>=deadline)throw new BrokerProtocol.Refusal("RETAINED_CLEANUP_DEADLINE");
            ProfileOwnedTask.RetainedCleanupProof result=work.run(deadline);
            if(result==null||clock.getAsLong()>=deadline)throw new BrokerProtocol.Refusal("RETAINED_CLEANUP_PROOF_LATE_OR_MISSING");
            synchronized(this){proof=result;}
        }catch(Exception error){synchronized(this){failure=error.getMessage()==null?error.getClass().getSimpleName():error.getMessage();}throw error;}
        finally{synchronized(this){finishedAt=clock.getAsLong();finished=true;}}
    }
    synchronized ProfileOwnedTask.RetainedCleanupProof completedProof(){return finished?proof:null;}
    void runContacts(ContactsReadOnlyGroup owner,ContactsWork work)throws Exception{
        final BrokerProtocol.RetainedCleanupRequest exact;
        synchronized(this){
            if(request==null||retiredOwnerRequest!=null||entered||work==null||owner==null||config.generalAppLease
                    ||config.protocolVersion()!=BrokerProtocol.EXPLICIT_PROFILE_READONLY_VERSION)
                throw new BrokerProtocol.Refusal("CONTACTS_RETAINED_CLEANUP_ALREADY_ENTERED_OR_DOMAIN");
            entered=true;contactsAttempt=true;contactsOwner=owner;exact=request;
        }
        try{
            if(clock.getAsLong()>=exact.deadline)throw new BrokerProtocol.Refusal("RETAINED_CLEANUP_DEADLINE");
            ContactsReadOnlyGroup.RetainedCleanupProof result=work.run(exact);
            if(result==null||!owner.ownsRetainedCleanupProof(result))throw new BrokerProtocol.Refusal("CONTACTS_RETAINED_ORIGINAL_PROOF");
            result.requireRequest(exact);
            synchronized(this){
                long at=clock.getAsLong();if(at>=exact.deadline)throw new BrokerProtocol.Refusal("CONTACTS_RETAINED_PROOF_LATE");
                contactsProof=result;finishedAt=at;finished=true;
            }
        }catch(Exception error){synchronized(this){failure=error.getMessage()==null?error.getClass().getSimpleName():error.getMessage();}throw error;}
        finally{synchronized(this){if(!finished){finishedAt=clock.getAsLong();finished=true;}}}
    }
    synchronized ContactsReadOnlyGroup.RetainedCleanupProof completedContactsProof(){return finished?contactsProof:null;}
    private Map<String,Object> contactsEvidence(){
        Map<String,Object> value=new LinkedHashMap<String,Object>();
        value.put("schema","hepta.contacts-retained-cleanup-attempt.v1");value.put("request",request==null?null:request.evidence());
        value.put("plan_sha256",contactsOwner.plan.sha256);value.put("claimed",request!=null);value.put("entered",entered);
        value.put("finished",finished);value.put("finished_elapsed_ms",finishedAt);
        value.put("current_absence_verified",finished&&contactsProof!=null);
        value.put("failure",failure==null?org.json.JSONObject.NULL:failure);
        value.put("interval",contactsProof==null?org.json.JSONObject.NULL:contactsProof.evidence());
        value.put("business_admission_restored",false);value.put("business_deadline_extended",false);
        value.put("old_failure_rewritten",false);value.put("request_replayed",false);
        return Collections.unmodifiableMap(value);
    }
    void runGeneral(GeneralWork work)throws Exception{
        final BrokerProtocol.RetainedCleanupRequest exact;
        synchronized(this){
            if(request==null||entered||work==null)throw new BrokerProtocol.Refusal("RETAINED_CLEANUP_ALREADY_ENTERED");
            entered=true;generalAttempt=true;exact=request;
        }
        try{
            if(clock.getAsLong()>=exact.deadline)throw new BrokerProtocol.Refusal("RETAINED_CLEANUP_DEADLINE");
            GeneralAppRetainedAbsence.Proof result=work.run(exact);
            if(result==null)throw new BrokerProtocol.Refusal("GENERAL_ABSENCE_PROOF_LATE_OR_MISSING");
            result.requireRequest(exact);
            synchronized(this){
                long completedAt=clock.getAsLong();
                if(completedAt>=exact.deadline)throw new BrokerProtocol.Refusal("GENERAL_ABSENCE_PROOF_LATE_OR_MISSING");
                generalProof=result;finishedAt=completedAt;finished=true;
            }
        }catch(Exception error){synchronized(this){failure=error.getMessage()==null?error.getClass().getSimpleName():error.getMessage();}throw error;}
        finally{synchronized(this){if(!finished){finishedAt=clock.getAsLong();finished=true;}}}
    }
    synchronized GeneralAppRetainedAbsence.Proof completedGeneralProof(){return finished?generalProof:null;}

    void runUnlaunched(GeneralAppUnlaunchedDisplayCleanup owner,UnlaunchedWork work)throws Exception{
        final BrokerProtocol.RetainedCleanupRequest exact;
        synchronized(this){
            if(request==null||entered||work==null||owner==null)
                throw new BrokerProtocol.Refusal("RETAINED_CLEANUP_ALREADY_ENTERED");
            entered=true;unlaunchedAttempt=true;unlaunchedOwner=owner;exact=request;
        }
        try{
            if(clock.getAsLong()>=exact.deadline)throw new BrokerProtocol.Refusal("RETAINED_CLEANUP_DEADLINE");
            GeneralAppUnlaunchedDisplayCleanup.Proof result=work.run(exact);
            if(result==null)throw new BrokerProtocol.Refusal("UNLAUNCHED_CLEANUP_PROOF_MISSING");
            result.requireRequest(exact);
            synchronized(this){
                long completedAt=clock.getAsLong();
                if(completedAt>=exact.deadline)throw new BrokerProtocol.Refusal("UNLAUNCHED_CLEANUP_PROOF_LATE");
                unlaunchedProof=result;finishedAt=completedAt;finished=true;
            }
        }catch(Exception error){
            synchronized(this){failure=error.getMessage()==null?error.getClass().getSimpleName():error.getMessage();}
            throw error;
        }finally{synchronized(this){if(!finished){finishedAt=clock.getAsLong();finished=true;}}}
    }
    synchronized GeneralAppUnlaunchedDisplayCleanup.Proof completedUnlaunchedProof(){
        return finished?unlaunchedProof:null;
    }
    private Map<String,Object> unlaunchedEvidence(){
        Map<String,Object> value=new LinkedHashMap<String,Object>();
        value.put("schema",GeneralAppUnlaunchedDisplayCleanup.ATTEMPT_SCHEMA);
        value.put("request",request==null?null:request.evidence());value.put("claimed",request!=null);
        value.put("entered",entered);value.put("finished",finished);value.put("finished_elapsed_ms",finishedAt);
        value.put("current_absence_verified",finished&&unlaunchedProof!=null);
        value.put("failure",failure==null?org.json.JSONObject.NULL:failure);
        try{value.put("interval",unlaunchedProof==null?org.json.JSONObject.NULL:unlaunchedProof.evidence());}
        catch(Exception impossible){throw new IllegalStateException("UNLAUNCHED_CLEANUP_PROOF_SERIALIZATION",impossible);}
        value.put("business_admission_restored",false);value.put("business_deadline_extended",false);
        value.put("old_failure_rewritten",false);value.put("request_replayed",false);
        // Read the consumed API-entry state even when no Proof was returned.
        value.put("retirement_effects_attempted",unlaunchedOwner.releaseAttempted());
        value.put("display_release_returned",unlaunchedOwner.releaseReturned());
        return Collections.unmodifiableMap(value);
    }

    void runPartialPrepare(PartialPrepareWork work)throws Exception{
        final BrokerProtocol.RetainedCleanupRequest exact;
        synchronized(this){
            if(request==null||entered||work==null)throw new BrokerProtocol.Refusal("RETAINED_CLEANUP_ALREADY_ENTERED");
            entered=true;partialPrepareAttempt=true;exact=request;
        }
        try{
            if(clock.getAsLong()>=exact.deadline)throw new BrokerProtocol.Refusal("RETAINED_CLEANUP_DEADLINE");
            ProfileOwnedTask.PartialPrepareProof result=work.run(exact);
            if(result==null)throw new BrokerProtocol.Refusal("PARTIAL_PREPARE_PROOF_LATE_OR_MISSING");
            result.requireRequest(exact);
            synchronized(this){
                long completedAt=clock.getAsLong();
                if(completedAt>=exact.deadline)throw new BrokerProtocol.Refusal("PARTIAL_PREPARE_PROOF_LATE_OR_MISSING");
                partialPrepareProof=result;finishedAt=completedAt;finished=true;
            }
        }catch(Exception error){
            synchronized(this){failure=error.getMessage()==null?error.getClass().getSimpleName():error.getMessage();}
            throw error;
        }finally{synchronized(this){if(!finished){finishedAt=clock.getAsLong();finished=true;}}}
    }
    synchronized ProfileOwnedTask.PartialPrepareProof completedPartialPrepareProof(){
        return finished?partialPrepareProof:null;
    }
    private Map<String,Object> partialPrepareEvidence(){
        Map<String,Object> value=new LinkedHashMap<String,Object>();
        value.put("schema",GeneralAppPartialPrepareCleanup.ATTEMPT_SCHEMA);
        value.put("request",request==null?null:request.evidence());value.put("claimed",request!=null);
        value.put("entered",entered);value.put("finished",finished);value.put("finished_elapsed_ms",finishedAt);
        value.put("current_absence_verified",finished&&partialPrepareProof!=null);
        value.put("failure",failure==null?org.json.JSONObject.NULL:failure);
        try{value.put("interval",partialPrepareProof==null?org.json.JSONObject.NULL:partialPrepareProof.evidence());}
        catch(Exception impossible){throw new IllegalStateException("PARTIAL_PREPARE_PROOF_SERIALIZATION",impossible);}
        value.put("business_admission_restored",false);value.put("business_deadline_extended",false);
        value.put("old_failure_rewritten",false);value.put("request_replayed",false);
        // A failed/lost callback may already have released the original handle.
        // Unknown is deliberately not reported as "no retirement effect".
        value.put("retirement_effects_attempted",partialPrepareProof==null?org.json.JSONObject.NULL:Boolean.TRUE);
        return Collections.unmodifiableMap(value);
    }

    synchronized Map<String,Object> evidence(){
        Map<String,Object> original=originalEvidence();
        if(retiredOwnerRequest==null)return original;
        Map<String,Object> value=new LinkedHashMap<String,Object>(original);
        value.put("schema","hepta.retired-general-owner-cleanup-attempt.v1");
        value.put("request",retiredOwnerRequest.evidence());
        value.put("original_retained_attempt",original);
        return Collections.unmodifiableMap(value);
    }
    private Map<String,Object> originalEvidence(){
        if(explicitUnlaunchedAttempt032)return explicitUnlaunchedEvidence032();
        if(contactsAttempt)return contactsEvidence();
        if(unlaunchedAttempt)return unlaunchedEvidence();
        if(partialPrepareAttempt)return partialPrepareEvidence();
        if(generalAttempt){
            Map<String,Object> value=new LinkedHashMap<String,Object>();
            value.put("schema",GeneralAppRetainedAbsence.ATTEMPT_SCHEMA);value.put("request",request==null?null:request.evidence());
            value.put("claimed",request!=null);value.put("entered",entered);value.put("finished",finished);
            value.put("finished_elapsed_ms",finishedAt);value.put("current_absence_verified",finished&&generalProof!=null);
            value.put("failure",failure==null?org.json.JSONObject.NULL:failure);
            try{value.put("interval",generalProof==null?org.json.JSONObject.NULL:generalProof.evidence());}
            catch(Exception impossible){throw new IllegalStateException("GENERAL_ABSENCE_PROOF_SERIALIZATION",impossible);}
            value.put("business_admission_restored",false);value.put("business_deadline_extended",false);
            value.put("old_failure_rewritten",false);value.put("request_replayed",false);value.put("retirement_effects_attempted",false);
            return Collections.unmodifiableMap(value);
        }
        boolean liveOnly=finished&&proof!=null&&proof.liveOnly(),preserved=liveOnly&&proof.preservedTargetHistory();
        Map<String,Object> value=new LinkedHashMap<String,Object>();
        value.put("schema",preserved&&proof.unassignedPreservedHistory()?SelectedUnassignedRecents.ATTEMPT:preserved&&proof.monotonicPreservedHistory()?"hepta.retained-profile-cleanup-attempt.v4":preserved?"hepta.retained-profile-cleanup-attempt.v3"
                :liveOnly?"hepta.retained-profile-cleanup-attempt.v2":"hepta.retained-profile-cleanup-attempt.v1");
        if(liveOnly){value.put("current_live_absence_verified",true);value.put("recent_history_retained",true);}
        if(preserved){value.put("current_owned_absence_verified",proof.evidence().get("current_owned_tasks_absent"));
            value.put("target_recents_absent",false);}
        value.put("request",request==null?null:request.evidence());value.put("claimed",request!=null);value.put("entered",entered);
        value.put("finished",finished);value.put("finished_elapsed_ms",finishedAt);value.put("current_absence_verified",finished&&proof!=null&&!liveOnly);
        value.put("failure",failure);value.put("interval",proof==null?null:proof.evidence());
        value.put("business_admission_restored",false);value.put("business_deadline_extended",false);
        value.put("old_failure_rewritten",false);value.put("request_replayed",false);
        return Collections.unmodifiableMap(value);
    }

    interface ExplicitUnlaunchedWork032 {
        ExplicitReadOnlyUnlaunchedDisplayCleanup.Proof run(BrokerProtocol.RetainedCleanupRequest request)throws Exception;
    }
    private boolean explicitUnlaunchedAttempt032;
    private ExplicitReadOnlyUnlaunchedDisplayCleanup explicitUnlaunchedOwner032;
    private ExplicitReadOnlyUnlaunchedDisplayCleanup.Proof explicitUnlaunchedProof032;
    void runExplicitUnlaunched032(ExplicitReadOnlyUnlaunchedDisplayCleanup owner,ExplicitUnlaunchedWork032 work)throws Exception{
        final BrokerProtocol.RetainedCleanupRequest exact;
        synchronized(this){
            if(request==null||retiredOwnerRequest!=null||entered||work==null||owner==null||config.generalAppLease
                    ||config.protocolVersion()!=BrokerProtocol.EXPLICIT_PROFILE_READONLY_VERSION)
                throw new BrokerProtocol.Refusal("EXPLICIT_UNLAUNCHED_CLEANUP_ALREADY_ENTERED_OR_DOMAIN");
            entered=true;explicitUnlaunchedAttempt032=true;explicitUnlaunchedOwner032=owner;exact=request;
        }
        try{
            if(clock.getAsLong()>=exact.deadline)throw new BrokerProtocol.Refusal("RETAINED_CLEANUP_DEADLINE");
            ExplicitReadOnlyUnlaunchedDisplayCleanup.Proof result=work.run(exact);
            if(result==null||!owner.ownsProof(result))throw new BrokerProtocol.Refusal("EXPLICIT_UNLAUNCHED_CLEANUP_PROOF_MISSING");
            result.requireRequest(exact);
            synchronized(this){
                long completedAt=clock.getAsLong();
                if(completedAt<exact.started||completedAt>=exact.deadline)
                    throw new BrokerProtocol.Refusal("EXPLICIT_UNLAUNCHED_CLEANUP_PROOF_LATE");
                explicitUnlaunchedProof032=result;finishedAt=completedAt;finished=true;
            }
        }catch(Exception error){
            synchronized(this){failure=error.getMessage()==null?error.getClass().getSimpleName():error.getMessage();}
            throw error;
        }finally{synchronized(this){if(!finished){finishedAt=clock.getAsLong();finished=true;}}}
    }
    synchronized ExplicitReadOnlyUnlaunchedDisplayCleanup.Proof completedExplicitUnlaunchedProof032(){
        return finished?explicitUnlaunchedProof032:null;
    }
    private Map<String,Object> explicitUnlaunchedEvidence032(){
        Map<String,Object> value=new LinkedHashMap<String,Object>();
        value.put("schema",ExplicitReadOnlyUnlaunchedDisplayCleanup.ATTEMPT_SCHEMA);
        value.put("request",request==null?null:request.evidence());value.put("claimed",request!=null);
        value.put("entered",entered);value.put("finished",finished);value.put("finished_elapsed_ms",finishedAt);
        value.put("current_absence_verified",finished&&explicitUnlaunchedProof032!=null);
        value.put("failure",failure==null?org.json.JSONObject.NULL:failure);
        try{value.put("interval",explicitUnlaunchedProof032==null?org.json.JSONObject.NULL:explicitUnlaunchedProof032.evidence());}
        catch(Exception impossible){throw new IllegalStateException("EXPLICIT_UNLAUNCHED_CLEANUP_PROOF_SERIALIZATION",impossible);}
        value.put("business_admission_restored",false);value.put("business_deadline_extended",false);
        value.put("old_failure_rewritten",false);value.put("request_replayed",false);
        value.put("retirement_effects_attempted",explicitUnlaunchedOwner032.releaseAttempted());
        value.put("display_release_returned",explicitUnlaunchedOwner032.releaseReturned());
        return Collections.unmodifiableMap(value);
    }

}
