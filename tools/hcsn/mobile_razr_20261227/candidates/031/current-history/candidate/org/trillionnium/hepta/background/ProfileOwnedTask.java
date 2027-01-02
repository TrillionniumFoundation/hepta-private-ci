package org.trillionnium.hepta.background;

import java.util.ArrayList;
import java.util.Collections;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.UUID;

/**
 * One new organizer root and one new profile app leaf. The root is only a container;
 * initial launch has no launchTaskId/inTask bypass, existing-task reparent, global organizer or user switch.
 * Managed Notes may open its compiled standard editor only in this already retained original leaf.
 */
public final class ProfileOwnedTask {
    public interface Platform {
        ProfileInstallation recheck(boolean requireReady)throws Exception;
        default ProfileTaskPolicy.Activity resolvedLaunchActivity(){return null;}
        void guard()throws Exception;
        long now();
        Object newCookie();
        ProfileTaskPolicy.Snapshot snapshot()throws Exception;
        /** Fresh raw membership for a complete current-history read. Its caller
         * must finish the same read's full physical/history projection before
         * using the result; this snapshot alone grants no task authority. */
        default ProfileTaskPolicy.Snapshot currentHistorySnapshot()throws Exception{return snapshot();}
        /** Complete raw ATM membership for a cleanup-only first claim; never effect authority. */
        default ProfileTaskPolicy.Snapshot retirementOwnershipSnapshot()throws Exception{return snapshot();}
        ProfileTaskPolicy.Recents recents()throws Exception;
        default String publicRecentsDump()throws Exception{throw new IllegalStateException("PUBLIC_HISTORY_PLATFORM_UNAVAILABLE");}
        default long publicHistoryDeadline(){throw new IllegalStateException("PUBLIC_HISTORY_DEADLINE_UNAVAILABLE");}
        List<BackgroundOwnedSingleTask.Task> roots()throws Exception;
        List<BackgroundOwnedSingleTask.Task> children(Object token)throws Exception;
        void createRoot(Object cookie)throws Exception;
        void bindRoot(Object rootToken,Object launchCookie)throws Exception;
        void removeLeaf(Object token)throws Exception;
        boolean deleteRoot(Object token)throws Exception;
        default void removeLeaf(Object token,CleanupEffectCheck check)throws Exception{check.check();removeLeaf(token);}
        default boolean deleteRoot(Object token,CleanupEffectCheck check)throws Exception{check.check();return deleteRoot(token);}
        void pause()throws Exception;
        default OwnedProcesslessRecentScope processlessRecentScope(DetachedRecentRead read)throws Exception{
            throw new IllegalStateException("PROCESSLESS_RECENT_PLATFORM_UNAVAILABLE");
        }
        default OwnedBackRecentScope detachedBackRecentScope(DetachedRecentRead read)throws Exception{
            throw new IllegalStateException("OWNED_BACK_SCOPE_PLATFORM_UNAVAILABLE");
        }
        default OwnedDetachedRecentScope detachedRecentScope(DetachedRecentRead read)throws Exception{
            throw new IllegalStateException("OWNED_RECENT_SCOPE_PLATFORM_UNAVAILABLE");
        }
        default void auditDetachedRecentPhysical(RetainedPhysicalRead read,long deadline)throws Exception{
            throw new IllegalStateException("OWNED_RECENT_PHYSICAL_PLATFORM_UNAVAILABLE");
        }
        default void removeOwnedDetachedRecent(DetachedRecentPermit permit)throws Exception{
            throw new IllegalStateException("OWNED_RECENT_REMOVE_PLATFORM_UNAVAILABLE");
        }
        default Map<String,Object> permissionReadMismatchEvidence(){return Collections.emptyMap();}
        default ProfilePermissionTransient.Proof permissionTransient(BackgroundOwnedSingleTask.Task root,
                BackgroundOwnedSingleTask.Task leaf)throws Exception{return null;}
    }
    interface CleanupEffectCheck {void check()throws Exception;}
    private long ordinaryRetireDeadline=-1;
    private long retirementSampleStarted=-1,retirementSampleDeadline=-1;
    private Thread retirementSampleThread;
    private DetachedRecentRead detachedRecentRead;
    private DetachedRecentPermit detachedRecentPermit;
    private boolean detachedRecentEffectAttempted;
    private Map<String,Object> detachedRecentProof,detachedRecentNormalProof;
    private CleanupPhase normalCleanupPhase;
    private NormalPermissionRetirementRead normalPermissionRetirementRead;
    private ReturnedLeafRetirementRead returnedLeafRetirementRead;
    private GeneralBackDeparture generalBackDeparture;

    /** Only this live, non-normal retirement may record its actual returned
     * removal. It grants read-discard/re-read only, inside the original deadline;
     * diagnostic fields and later leaf absence cannot construct this object. */
    private static final class ReturnedLeafRetirementRead {
        private final ProfileOwnedTask owner;
        private final long started,deadline;
        private long entered=-1,returned=-1,sampleStarted=-1;
        private int discardedSamples;
        private String stage="leaf_remove_not_entered",discardedReason=null,failureCode=null,failureClass=null;
        private ReturnedLeafRetirementRead(ProfileOwnedTask owner,long deadline){
            this.owner=owner;this.started=owner.platform.now();this.deadline=deadline;
        }
        private void requireOwner(ProfileOwnedTask expected)throws Exception{
            need(owner==expected&&owner.returnedLeafRetirementRead==this&&owner.normalCleanupPhase==null
                    &&owner.publicHistory!=null&&owner.retiring&&!owner.identityUnknown
                    &&owner.root!=null&&owner.leaf!=null,
                    "PROFILE_RETURNED_LEAF_READ_OWNER_RETIRED");
        }
        private void entered(ProfileOwnedTask expected)throws Exception{
            requireOwner(expected);long now=owner.platform.now();
            need(entered<0&&returned<0&&!owner.leafRemoveAttempted&&!owner.leafRemoved
                    &&now>=started&&now<deadline,"PROFILE_RETURNED_LEAF_CALL_REPLAY_OR_LATE");
            entered=now;stage="leaf_remove_call_entered";
        }
        private void returned(ProfileOwnedTask expected)throws Exception{
            requireOwner(expected);returned=owner.platform.now();stage="leaf_remove_call_returned";
            need(entered>=started&&returned>=entered&&returned<deadline
                    &&owner.leafRemoveAttempted&&owner.leafRemoved,
                    "PROFILE_RETURNED_LEAF_CALL_RETURN_UNCONFIRMED");
        }
        private void beginRead(ProfileOwnedTask expected)throws Exception{
            requireOwner(expected);long now=owner.platform.now();
            need(returned>=entered&&entered>=started&&now>=returned
                    &&(sampleStarted<0||now>=sampleStarted)&&now<deadline,
                    "PROFILE_RETURNED_LEAF_READ_DEADLINE");
            sampleStarted=now;stage="retirement_census_started";
        }
        private void requireFresh(ProfileOwnedTask expected)throws Exception{
            requireOwner(expected);long now=owner.platform.now();
            need(sampleStarted>=returned&&returned>=entered&&entered>=started
                    &&now>=sampleStarted&&now<deadline&&now-sampleStarted<1500,
                    "PROFILE_RETURNED_LEAF_CENSUS_STALE_OR_DEADLINE");
        }
        private void requireReturnedRead(ProfileOwnedTask expected)throws Exception{
            requireFresh(expected);
            need(owner.leafRemoveAttempted&&owner.leafRemoved&&!owner.rootDeleteAttempted
                    &&returned<deadline,"PROFILE_RETURNED_LEAF_READ_REQUIRES_ACTUAL_RETURN");
        }
        private void discarded(ProfileOwnedTask expected,String reason)throws Exception{
            requireReturnedRead(expected);discardedSamples++;discardedReason=reason;
            stage="returned_leaf_sample_discarded";
        }
        private Map<String,Object> evidence(){
            Map<String,Object> out=new LinkedHashMap<String,Object>();
            out.put("schema","hepta.profile-returned-leaf-retirement-read.v1");
            out.put("original_deadline_elapsed_ms",deadline);out.put("started_elapsed_ms",started);
            out.put("leaf_effect_entered_elapsed_ms",entered);out.put("leaf_effect_returned_elapsed_ms",returned);
            out.put("leaf_call_return_observed",returned>=0);out.put("last_sample_started_elapsed_ms",sampleStarted);
            out.put("discarded_sample_count",discardedSamples);out.put("last_discarded_reason",discardedReason);
            out.put("last_stage",stage);out.put("failure_code",failureCode);out.put("failure_exception_class",failureClass);
            out.put("maximum_census_age_ms",1500);out.put("deadline_extended",false);
            out.put("business_admission_restored",false);out.put("serialized_evidence_is_authority",false);
            return Collections.unmodifiableMap(out);
        }
    }

    /** One authenticated ordinary close. Only a returned, original leaf removal
     * can open its bounded read-convergence interval. No wire/JSON constructor. */
    static final class CleanupPhase {
        private final ProfileOwnedTask owner;
        private final java.util.function.BooleanSupplier normalAllowed;
        private final boolean generalAppLease;
        private boolean staleReadReplaced;
        private NormalReadStage readStage=NormalReadStage.UNSTARTED;
        private long readStageEntered=-1,readStageReturned=-1;
        private boolean readStageSucceeded;
        private final List<Map<String,Object>> completedReads=new ArrayList<Map<String,Object>>();
        private Map<String,Object> firstStaleRead=Collections.emptyMap(),failureRead=Collections.emptyMap();
        private Map<String,Object> firstPermissionReadChange=Collections.emptyMap();
        final long started,originalDeadline,convergenceDeadline,maximumCensusAgeMillis;
        private volatile boolean activated,failed;
        private volatile long sampleStarted=-1,sampleDeadline=-1;
        private volatile long leafEntered=-1,leafReturned=-1,rootEntered=-1,rootReturned=-1;
        private volatile long displayEntered=-1,displayReturned=-1;
        private CleanupPhase(ProfileOwnedTask owner,long started,long requestDeadline,
                java.util.function.BooleanSupplier normalAllowed,boolean generalAppLease){
            this.owner=owner;this.started=started;this.normalAllowed=normalAllowed;this.generalAppLease=generalAppLease;
            // The General close performs complete installation, recents and
            // live-task checks before its first effect. The measured ordinary
            // phone path takes more than the private path's 1.4-second budget.
            // Select all bounds once; no sample or effect extends the phase.
            originalDeadline=started+(generalAppLease?4500:1400);
            maximumCensusAgeMillis=generalAppLease?4000:1500;
            // Selected once from the authenticated General App domain. Only an
            // actually returned leaf removal activates this fixed total interval.
            convergenceDeadline=Math.min(started+(generalAppLease?9000:3000),requestDeadline-150);
        }
        private void requireOwner(ProfileOwnedTask expected)throws Exception{
            need(expected==owner&&owner.normalCleanupPhase==this&&!failed&&!owner.identityUnknown
                    &&normalAllowed.getAsBoolean(),"PROFILE_NORMAL_CLEANUP_RETIRED");
        }
        void beginRead(ProfileOwnedTask expected)throws Exception{
            requireOwner(expected);long now=owner.platform.now();
            need(now>=started&&now<readDeadline(),"PROFILE_NORMAL_CLEANUP_READ_DEADLINE");
            sampleStarted=now;sampleDeadline=Math.min(readDeadline(),now+maximumCensusAgeMillis);
            readStage=NormalReadStage.UNSTARTED;readStageEntered=readStageReturned=-1;readStageSucceeded=false;completedReads.clear();
        }
        private long freshNow(ProfileOwnedTask expected)throws Exception{
            requireOwner(expected);long now=owner.platform.now();
            if(generalAppLease&&activated&&sampleStarted>=started&&now>=sampleStarted
                    &&now<readDeadline()&&now-sampleStarted>=maximumCensusAgeMillis){
                ProfileTaskPolicy.Refusal refused=new ProfileTaskPolicy.Refusal("PROFILE_NORMAL_CLEANUP_CENSUS_STALE_OR_DEADLINE");
                refused.initCause(new StaleNormalRead(this,sampleStarted,sampleDeadline,now));
                if(firstStaleRead.isEmpty())firstStaleRead=readDiagnostic(refused,now);
                throw refused;
            }
            need(sampleStarted>=started&&now>=sampleStarted&&now<sampleDeadline&&now<readDeadline()
                    &&now-sampleStarted<maximumCensusAgeMillis,"PROFILE_NORMAL_CLEANUP_CENSUS_STALE_OR_DEADLINE");
            return now;
        }
        void requireFresh(ProfileOwnedTask expected)throws Exception{freshNow(expected);}
        private void requireReturnedLeafRead(ProfileOwnedTask expected)throws Exception{
            long now=freshNow(expected);
            need(activated&&leafEntered>=started&&leafReturned>=leafEntered
                    &&leafReturned<originalDeadline&&sampleStarted>=leafReturned&&now>=leafReturned
                    &&owner.leafRemoveAttempted&&owner.leafRemoved&&!owner.rootDeleteAttempted,
                    "PROFILE_NORMAL_CLEANUP_RETURNED_LEAF_READ_REQUIRED");
        }
        private void claimLeaf(ProfileOwnedTask expected)throws Exception{
            long now=freshNow(expected);
            need(!activated&&leafEntered<0&&now<originalDeadline,
                    "PROFILE_NORMAL_CLEANUP_LEAF_ALREADY_ATTEMPTED_OR_LATE");
            leafEntered=now;
        }
        private void returnedLeaf(ProfileOwnedTask expected)throws Exception{
            long now=freshNow(expected);
            need(leafEntered>=started&&leafReturned<0&&now>=leafEntered&&now<originalDeadline
                    &&owner.leafRemoveAttempted&&owner.leafRemoved,
                    "PROFILE_NORMAL_CLEANUP_LEAF_RETURN_UNCONFIRMED");
            leafReturned=now;activated=true;
        }
        private void claimRoot(ProfileOwnedTask expected)throws Exception{
            long now=freshNow(expected);need(rootEntered<0,"PROFILE_NORMAL_CLEANUP_ROOT_ALREADY_ATTEMPTED");
            rootEntered=now;
        }
        private void returnedRoot(ProfileOwnedTask expected)throws Exception{
            long now=freshNow(expected);need(rootEntered>=started&&rootReturned<0&&owner.rootRemoved,
                    "PROFILE_NORMAL_CLEANUP_ROOT_RETURN_UNCONFIRMED");
            rootReturned=now;
        }
        void claimDisplay(ProfileOwnedTask expected)throws Exception{
            long now=freshNow(expected);
            need(owner.cleanupKnown()&&displayEntered<0,"PROFILE_NORMAL_CLEANUP_DISPLAY_NOT_READY_OR_REPLAY");
            displayEntered=now;
        }
        void returnedDisplay(ProfileOwnedTask expected)throws Exception{
            long now=freshNow(expected);need(displayEntered>=started&&displayReturned<0,
                    "PROFILE_NORMAL_CLEANUP_DISPLAY_RETURN_UNCONFIRMED");
            displayReturned=now;
        }
        long readDeadline(){return activated?convergenceDeadline:originalDeadline;}
        long ioDeadline(){return sampleDeadline<0?readDeadline():Math.min(readDeadline(),sampleDeadline);}
        long watchdogDeadline(){return activated&&!failed?convergenceDeadline+100:originalDeadline+100;}
        boolean mayAwait(long now){return activated&&!failed&&normalAllowed.getAsBoolean()
                &&now>=started&&now<convergenceDeadline;}
        void fail(){failed=true;}
        /** Discard only a read after the original leaf call returned. Any task
         * effect attempt in this sample permanently excludes replacement. */
        private boolean replaceStaleRead(ProfileOwnedTask expected,ProfileTaskPolicy.Refusal refused)throws Exception{
            if(!(refused.getCause() instanceof StaleNormalRead))return false;
            StaleNormalRead stale=(StaleNormalRead)refused.getCause();requireOwner(expected);
            long now=owner.platform.now();
            if(!generalAppLease||staleReadReplaced||stale.phase!=this||!Thread.holdsLock(owner)
                    ||stale.thread!=Thread.currentThread()||stale.sampleStarted!=sampleStarted
                    ||stale.sampleDeadline!=sampleDeadline||stale.observed<sampleStarted
                    ||stale.observed-sampleStarted<maximumCensusAgeMillis||now<stale.observed
                    ||now>=convergenceDeadline||convergenceDeadline-now<=20
                    ||!activated||leafEntered<started||leafReturned<leafEntered||leafReturned>=originalDeadline
                    ||sampleStarted<leafReturned||!owner.retiring||owner.identityUnknown
                    ||!owner.leafRemoveAttempted||!owner.leafRemoved||owner.rootDeleteAttempted||owner.rootRemoved
                    ||owner.detachedRecentEffectAttempted||owner.detachedRecentPermit!=null||owner.detachedRecentRead!=null
                    ||rootEntered>=0||rootReturned>=0||displayEntered>=0
                    ||owner.root==null||owner.leaf==null)return false;
            staleReadReplaced=true;return true;
        }
        /** One pre-effect permission-to-target change may discard the entire
         * initial census. It spends the same single budget as replaceStaleRead. */
        private ProfilePermissionTransient.ReadChanged replacePermissionRead(ProfileOwnedTask expected,
                NormalPermissionRetirementRead read,ProfilePermissionTransient.ReadChanged changed)throws Exception{
            requireOwner(expected);long now=freshNow(expected);
            if(!generalAppLease||staleReadReplaced||activated||!Thread.holdsLock(owner)
                    ||read==null||read!=owner.normalPermissionRetirementRead||read.owner!=owner||read.phase!=this
                    ||read.thread!=Thread.currentThread()||read.replacement!=null||read.rejected!=changed
                    ||read.sampleStarted!=sampleStarted||read.sampleDeadline!=sampleDeadline
                    ||read.rejectedAt<sampleStarted||now<read.rejectedAt||now>=originalDeadline
                    ||changed.root!=read.rejectedRoot||changed.leaf!=read.rejectedLeaf
                    ||changed.exitedRoot!=null||changed.exitedLeaf!=null
                    ||owner.root!=read.retainedRoot||owner.leaf!=read.retainedLeaf
                    ||owner.root==null||owner.leaf==null||!owner.retiring||owner.identityUnknown||owner.cleanupKnown
                    ||!owner.prepared||!owner.dispatchMarked||!owner.startAccepted||owner.publicHistory==null
                    ||owner.retirementFirstClaim!=null||owner.returnedLeafRetirementRead!=null
                    ||owner.retainedCleanupClaimed||owner.retainedEmptyDisplayClaimed
                    ||owner.leafRemoveAttempted||owner.leafRemoved||owner.rootDeleteAttempted||owner.rootRemoved
                    ||owner.detachedRecentEffectAttempted||owner.detachedRecentPermit!=null||owner.detachedRecentRead!=null
                    ||leafEntered>=0||leafReturned>=0||rootEntered>=0||rootReturned>=0
                    ||displayEntered>=0||displayReturned>=0)return null;
            ProfilePermissionTransient.ReadChanged after=changed.readyConfirmationExit(owner.target);
            // Do not import the launch-only root-lag or cookie-exit alternatives.
            // Both observed tasks must already be the same exact target pair.
            need(after.exitedRoot==read.rejectedRoot&&after.exitedLeaf==read.rejectedLeaf
                    &&ProfilePermissionTransient.sameReadIdentity(changed.root,after.root)
                    &&ProfilePermissionTransient.sameReadIdentity(changed.leaf,after.leaf)
                    &&after.root.activities==1&&after.leaf.activities==1
                    &&after.root.topUid==owner.target.fullUid&&after.leaf.topUid==owner.target.fullUid
                    &&owner.inPackage(after.root.top)&&owner.inPackage(after.leaf.top)
                    &&sameTask(owner.root,after.root)&&owner.root.uid==after.root.uid
                    &&sameTask(owner.leaf,after.leaf)&&owner.leaf.uid==after.leaf.uid,
                    "PROFILE_NORMAL_PERMISSION_EXIT_UNPROVEN");
            owner.requireRootIdentity(after.root);
            staleReadReplaced=true;
            firstPermissionReadChange=readDiagnostic(changed,now);
            return after;
        }
        private void readEntered(ProfileOwnedTask expected,NormalReadStage stage){
            if(expected!=owner||!Thread.holdsLock(owner))return;
            readStage=stage;readStageEntered=owner.platform.now();readStageReturned=-1;readStageSucceeded=false;
        }
        private void readReturned(ProfileOwnedTask expected,NormalReadStage stage,boolean succeeded){
            if(expected!=owner||!Thread.holdsLock(owner)||readStage!=stage)return;
            readStageReturned=owner.platform.now();readStageSucceeded=succeeded;
            Map<String,Object> read=new LinkedHashMap<String,Object>();
            read.put("stage",readStage.name());read.put("entered_elapsed_ms",readStageEntered);
            read.put("returned_elapsed_ms",readStageReturned);read.put("succeeded",succeeded);
            if(completedReads.size()==12)completedReads.remove(0);
            completedReads.add(Collections.unmodifiableMap(read));
        }
        private Map<String,Object> readDiagnostic(Throwable error,long observed){
            Map<String,Object> out=new LinkedHashMap<String,Object>();
            out.put("stage",readStage.name());out.put("read_entered_elapsed_ms",readStageEntered);
            out.put("read_returned_elapsed_ms",readStageReturned);out.put("read_succeeded",readStageSucceeded);
            out.put("completed_reads",Collections.unmodifiableList(new ArrayList<Map<String,Object>>(completedReads)));
            out.put("sample_started_elapsed_ms",sampleStarted);
            out.put("observed_elapsed_ms",observed);
            out.put("sample_age_ms",sampleStarted<0?org.json.JSONObject.NULL:Long.valueOf(observed-sampleStarted));
            out.put("sample_deadline_elapsed_ms",sampleDeadline);out.put("fixed_total_deadline_elapsed_ms",convergenceDeadline);
            out.put("leaf_remove_attempted",owner.leafRemoveAttempted);
            out.put("leaf_call_return_observed",owner.leafRemoved&&leafReturned>=0);
            out.put("root_delete_attempted",owner.rootDeleteAttempted);
            out.put("root_call_return_observed",owner.rootRemoved&&rootReturned>=0);
            out.put("detached_recent_permit_created",owner.detachedRecentPermit!=null);
            out.put("detached_recent_effect_attempted",owner.detachedRecentEffectAttempted);
            out.put("detached_recent_effect_entered_elapsed_ms",owner.detachedRecentPermit==null?-1:owner.detachedRecentPermit.entered);
            out.put("detached_recent_effect_returned_elapsed_ms",owner.detachedRecentPermit==null?-1:owner.detachedRecentPermit.returned);
            out.put("display_effect_entered_elapsed_ms",displayEntered);
            List<Map<String,Object>> locations=new ArrayList<Map<String,Object>>();
            if(error!=null)for(StackTraceElement frame:error.getStackTrace()){
                String name=frame.getClassName();
                if(!name.equals("org.trillionnium.hepta.background.ProfileOwnedTask")
                        &&!name.startsWith("org.trillionnium.hepta.background.ProfileOwnedTask$")
                        &&!name.equals("org.trillionnium.hepta.background.ProfileTaskPlatform")
                        &&!name.equals("org.trillionnium.hepta.background.BackgroundTaskOrganizer"))continue;
                Map<String,Object> item=new LinkedHashMap<String,Object>();
                item.put("class",name);item.put("method",frame.getMethodName());item.put("line",frame.getLineNumber());
                locations.add(Collections.unmodifiableMap(item));if(locations.size()==8)break;
            }
            out.put("source_locations",Collections.unmodifiableList(locations));
            return Collections.unmodifiableMap(out);
        }
        private void failedRead(ProfileOwnedTask expected,Throwable error){
            if(expected==owner&&Thread.holdsLock(owner)&&failureRead.isEmpty())
                failureRead=readDiagnostic(error,owner.platform.now());
        }
        Map<String,Object> evidence(){
            Map<String,Object> out=new LinkedHashMap<String,Object>();
            out.put("schema","hepta.profile-normal-cleanup-phase.v1");
            out.put("original_task_reads_deadline_elapsed_ms",originalDeadline);
            out.put("bounded_convergence_deadline_elapsed_ms",convergenceDeadline);
            out.put("maximum_census_to_effect_age_ms",maximumCensusAgeMillis);
            out.put("read_convergence_activated",activated);out.put("failed",failed);
            out.put("last_sample_started_elapsed_ms",sampleStarted);
            out.put("leaf_effect_entered_elapsed_ms",leafEntered);out.put("leaf_effect_returned_elapsed_ms",leafReturned);
            out.put("root_effect_entered_elapsed_ms",rootEntered);out.put("root_effect_returned_elapsed_ms",rootReturned);
            out.put("display_effect_entered_elapsed_ms",displayEntered);out.put("display_effect_returned_elapsed_ms",displayReturned);
            if(generalAppLease&&(!firstStaleRead.isEmpty()||!firstPermissionReadChange.isEmpty()||!failureRead.isEmpty())){
                Map<String,Object> diagnostic=new LinkedHashMap<String,Object>();
                diagnostic.put("schema","hepta.normal-cleanup-read-diagnostics.v1");
                diagnostic.put("first_stale_read",firstStaleRead.isEmpty()?org.json.JSONObject.NULL:firstStaleRead);
                diagnostic.put("first_permission_read_change",firstPermissionReadChange.isEmpty()?org.json.JSONObject.NULL:firstPermissionReadChange);
                diagnostic.put("failed_read",failureRead.isEmpty()?org.json.JSONObject.NULL:failureRead);
                diagnostic.put("complete_read_replacement_count",staleReadReplaced?1:0);
                diagnostic.put("maximum_complete_read_replacements",1);
                diagnostic.put("discarded_sample_accepted",false);diagnostic.put("diagnostics_grant_authority",false);
                out.put("read_diagnostics",Collections.unmodifiableMap(diagnostic));
            }
            out.put("business_admission_restored",false);out.put("serialized_evidence_is_authority",false);
            return Collections.unmodifiableMap(out);
        }
    }
    /** An exact in-process rejected read, never a proof or an effect permit.
     * Only the initial pre-leaf census installs it; no decoder or ID constructor. */
    private static final class NormalPermissionRetirementRead {
        private final ProfileOwnedTask owner;private final CleanupPhase phase;
        private final Thread thread=Thread.currentThread();
        private final BackgroundOwnedSingleTask.Task retainedRoot,retainedLeaf;
        private final long sampleStarted,sampleDeadline;
        private final ProfilePermissionTransient.ReadChanged replacement;
        private ProfilePermissionTransient.ReadChanged rejected;
        private BackgroundOwnedSingleTask.Task rejectedRoot,rejectedLeaf;
        private long rejectedAt=-1;
        private NormalPermissionRetirementRead(ProfileOwnedTask owner,CleanupPhase phase,
                ProfilePermissionTransient.ReadChanged replacement){
            this.owner=owner;this.phase=phase;this.replacement=replacement;
            retainedRoot=owner.root;retainedLeaf=owner.leaf;
            sampleStarted=phase.sampleStarted;sampleDeadline=phase.sampleDeadline;
        }
        private void record(ProfileOwnedTask expected,BackgroundOwnedSingleTask.Task root,
                BackgroundOwnedSingleTask.Task leaf,ProfilePermissionTransient.ReadChanged changed){
            if(expected!=owner||owner.normalPermissionRetirementRead!=this||owner.normalCleanupPhase!=phase
                    ||thread!=Thread.currentThread()||!Thread.holdsLock(owner)||replacement!=null||rejected!=null
                    ||phase.sampleStarted!=sampleStarted||phase.sampleDeadline!=sampleDeadline
                    ||changed.root!=root||changed.leaf!=leaf||changed.exitedRoot!=null||changed.exitedLeaf!=null)return;
            rejected=changed;rejectedRoot=root;rejectedLeaf=leaf;rejectedAt=owner.platform.now();
        }
        private void requireReplacementPair(ProfileOwnedTask expected,BackgroundOwnedSingleTask.Task root,
                BackgroundOwnedSingleTask.Task leaf)throws Exception{
            if(replacement==null)return;
            phase.requireOwner(expected);
            need(expected==owner&&owner.normalPermissionRetirementRead==this&&thread==Thread.currentThread()
                    &&Thread.holdsLock(owner)&&owner.root==retainedRoot&&owner.leaf==retainedLeaf
                    &&phase.sampleStarted==sampleStarted&&phase.sampleDeadline==sampleDeadline
                    &&phase.staleReadReplaced&&!phase.activated&&!owner.leafRemoveAttempted&&!owner.rootDeleteAttempted
                    &&ProfilePermissionTransient.sameTaskInfo(replacement.root,root)
                    &&ProfilePermissionTransient.sameTaskInfo(replacement.leaf,leaf),
                    "PROFILE_NORMAL_PERMISSION_REPLACEMENT_CHANGED");
            phase.requireFresh(expected);
        }
    }
    private enum NormalReadStage {
        UNSTARTED, INSTALLATION_RECHECK, SCOPED_SNAPSHOT_BEFORE_RECENTS,
        RECENTS_AND_DETACHED_CHECK, SCOPED_SNAPSHOT_AFTER_RECENTS,
        OWNED_ROOTS, OWNED_CHILDREN, FINAL_ROOT_PAIR, TASK_ABSENCE
    }
    private interface NormalCleanupRead<T>{T read()throws Exception;}
    private <T>T normalCleanupRead(NormalReadStage stage,NormalCleanupRead<T> read)throws Exception{
        CleanupPhase phase=normalCleanupPhase;
        if(phase==null||!phase.generalAppLease)return read.read();
        phase.readEntered(this,stage);boolean succeeded=false;
        try{T result=read.read();succeeded=true;return result;}
        finally{phase.readReturned(this,stage,succeeded);}
    }
    /** Only freshNow creates this typed rejection. The rejected sample carries
     * no task/recents/display authority and is never reused by a replacement. */
    private static final class StaleNormalRead extends Exception {
        private static final long serialVersionUID=1L;
        final CleanupPhase phase;final long sampleStarted,sampleDeadline,observed;
        final Thread thread=Thread.currentThread();
        private StaleNormalRead(CleanupPhase phase,long started,long deadline,long observed){
            this.phase=phase;sampleStarted=started;sampleDeadline=deadline;this.observed=observed;
        }
    }
    /** The live owner, never a serialized ID, creates this optional close phase.
     * Private, unlaunched and already unknown paths keep their old deadline. */
    synchronized CleanupPhase beginNormalCleanup(long started,long requestDeadline,
            java.util.function.BooleanSupplier normalAllowed)throws Exception{
        return beginNormalCleanup(started,requestDeadline,normalAllowed,false);
    }
    /** Separate authenticated General App close with measured bounded teardown.
     * The original API keeps its 1400/1500/3000ms bounds. */
    synchronized CleanupPhase beginNormalCleanup(long started,long requestDeadline,
            java.util.function.BooleanSupplier normalAllowed,boolean generalAppLease)throws Exception{
        long admissionMillis=generalAppLease?4500:1400;
        if(publicHistory==null||!prepared||!dispatchMarked||!startAccepted||root==null||leaf==null
                ||retiring||identityUnknown||cleanupKnown||normalAllowed==null||!normalAllowed.getAsBoolean()
                ||requestDeadline<=started+admissionMillis+150)return null;
        need(normalCleanupPhase==null&&platform.now()>=started&&platform.now()<started+admissionMillis,
                "PROFILE_NORMAL_CLEANUP_PHASE_ALREADY_BOUND_OR_LATE");
        normalCleanupPhase=new CleanupPhase(this,started,requestDeadline,normalAllowed,generalAppLease);return normalCleanupPhase;
    }
    private long retirementReadDeadline(long original){return normalCleanupPhase==null?original:normalCleanupPhase.readDeadline();}
    private void beginNormalRead()throws Exception{
        if(normalCleanupPhase!=null){normalCleanupPhase.beginRead(this);return;}
        if(publicHistory==null)return;
        long now=platform.now();
        need(retiring&&!identityUnknown&&now>=0&&now<=Long.MAX_VALUE-1500&&now<ordinaryRetireDeadline,
                "PROFILE_RETIRE_READ_DEADLINE");
        retirementSampleStarted=now;retirementSampleDeadline=Math.min(ordinaryRetireDeadline,now+1500);
        retirementSampleThread=Thread.currentThread();
    }
    private void requireNormalFresh()throws Exception{
        if(normalCleanupPhase!=null){normalCleanupPhase.requireFresh(this);return;}
        if(publicHistory==null)return;
        long now=platform.now();
        need(retiring&&!identityUnknown&&Thread.currentThread()==retirementSampleThread
                &&retirementSampleStarted>=0&&now>=retirementSampleStarted
                &&now<retirementSampleDeadline&&now<ordinaryRetireDeadline&&now-retirementSampleStarted<1500,
                "PROFILE_RETIRE_CENSUS_STALE_OR_DEADLINE");
    }
    /** Final complete live identity after the same fresh public recents read.
     * It does not freeze unrelated physical-screen activity. */
    private void normalCleanupFinalPair(boolean requireLeafNow)throws Exception{
        requireNormalFresh();actual(false);
        ProfileTaskPolicy.Snapshot all=platform.snapshot();personalAudit=all.personalAudit(target,personal);
        List<BackgroundOwnedSingleTask.Task> roots=checked(platform.roots());
        need(roots.size()==1,"PROFILE_NORMAL_CLEANUP_FINAL_ROOT_MISSING");
        BackgroundOwnedSingleTask.Task currentRoot=roots.get(0);requireRootIdentity(currentRoot);
        List<BackgroundOwnedSingleTask.Task> children=checked(platform.children(root.token));
        if(requireLeafNow){
            need(children.size()==1&&sameTask(leaf,children.get(0))&&leaf.uid==children.get(0).uid,
                    "PROFILE_NORMAL_CLEANUP_FINAL_LEAF_CHANGED");
            requireNormalPermissionReplacementPair(currentRoot,children.get(0));
            ProfilePermissionTransient.Proof permission=permissionForOwnedPair(currentRoot,children.get(0),all);
            if(permission==null){requireRoot(currentRoot,true);requireLeaf(children.get(0),all);}
            all.requireOnlyOwned(target,display,root.id,leaf.id);
        }else{
            need(children.isEmpty(),"PROFILE_NORMAL_CLEANUP_FINAL_ROOT_NOT_EMPTY");
            requireRoot(currentRoot,false);all.requireDedicatedEmpty(target);
            all.requireOnlyOwned(target,display,root.id,-1);
            need(leaf==null||!all.allIds.contains(leaf.id),"PROFILE_NORMAL_CLEANUP_FINAL_LEAF_MOVED");
        }
        requireNormalFresh();
    }
    synchronized void prepareNormalDisplayRelease(CleanupPhase phase)throws Exception{
        need(phase!=null&&phase==normalCleanupPhase&&retiring&&cleanupKnown(),
                "PROFILE_NORMAL_CLEANUP_DISPLAY_UNBOUND");
        phase.beginRead(this);need(absent(),"PROFILE_NORMAL_CLEANUP_PRE_RELEASE_ABSENCE");
        phase.requireFresh(this);
    }

    /** Package-local public-mode observation seam. The default private path has
     * no dependency on public recents/JSON adapters and retains its strict gate. */
    interface PublicRecentHistory {
        default boolean currentDormantHistory(){return false;}
        default boolean currentUnassignedHistory(){return false;}
        /** Read selection is distinct from permission to preserve selected dormant history. */
        default boolean requiresCurrentRead(){return currentDormantHistory()||currentUnassignedHistory();}
        default void observeCurrentParsed(String raw,ProfileTaskPolicy.Recents.Observation parsed,
                ProfileInstallation target,BackgroundOwnedSingleTask.Task root,BackgroundOwnedSingleTask.Task leaf,
                ProfileTaskPolicy.Snapshot global,ProfilePermissionTransient.Proof permission,int display,
                long began,long deadline,java.util.function.LongSupplier clock,boolean initialization)throws Exception{
            throw new IllegalStateException("PUBLIC_HISTORY_CURRENT_READ_UNAVAILABLE");
        }
        default void refusePhysicalPresentation(PhysicalPresentationReadChanged rejected,Exception reason,long now){
            throw new IllegalStateException("PUBLIC_HISTORY_PHYSICAL_REJECTION_UNAVAILABLE",reason);
        }
        void observe(String raw,ProfileInstallation target,BackgroundOwnedSingleTask.Task root,
                BackgroundOwnedSingleTask.Task leaf,int display,long elapsed)throws Exception;
        default void observeParsed(String raw,ProfileTaskPolicy.Recents.Observation parsed,ProfileInstallation target,
                BackgroundOwnedSingleTask.Task root,BackgroundOwnedSingleTask.Task leaf,int display,long elapsed)throws Exception{
            need(parsed!=null,"PROFILE_RECENT_OBSERVATION_MISSING");parsed.claim(raw);
            observe(raw,target,root,leaf,display,elapsed);
        }
        default void observeOwnedParsed(String raw,ProfileTaskPolicy.Recents.Observation parsed,ProfileInstallation target,
                BackgroundOwnedSingleTask.Task root,BackgroundOwnedSingleTask.Task leaf,ProfileTaskPolicy.Snapshot global,
                ProfilePermissionTransient.Proof permission,int display,long elapsed)throws Exception{
            observeParsed(raw,parsed,target,root,leaf,display,elapsed);
        }
        default void observeInitializationOwnedParsed(String raw,ProfileTaskPolicy.Recents.Observation parsed,
                ProfileInstallation target,BackgroundOwnedSingleTask.Task root,BackgroundOwnedSingleTask.Task leaf,
                ProfileTaskPolicy.Snapshot global,ProfilePermissionTransient.Proof permission,int display,long elapsed)throws Exception{
            observeOwnedParsed(raw,parsed,target,root,leaf,global,permission,display,elapsed);
        }
        Set<Integer> observedIds();
        Map<String,Object> evidence();
        default boolean retainedOwnershipRecorded(ProfileInstallation target,
                BackgroundOwnedSingleTask.Task root,BackgroundOwnedSingleTask.Task leaf,int display)throws Exception{return false;}
        default RetainedRecentIdentity originalGeneralBackIdentity(ProfileInstallation target,
                BackgroundOwnedSingleTask.Task root,BackgroundOwnedSingleTask.Task leaf,int display)throws Exception{
            throw new IllegalStateException("OWNED_BACK_ORIGINAL_HISTORY_UNAVAILABLE");
        }
        default RetainedRecentIdentity originalOwnedDetachedIdentity(ProfileInstallation target,
                BackgroundOwnedSingleTask.Task root,BackgroundOwnedSingleTask.Task leaf,int display)throws Exception{
            throw new IllegalStateException("OWNED_RECENT_ORIGINAL_HISTORY_UNAVAILABLE");
        }
        default RetainedRecentHistory beginRetainedCleanup(String raw,ProfileInstallation target,
                BackgroundOwnedSingleTask.Task root,BackgroundOwnedSingleTask.Task leaf,int display,long elapsed)throws Exception{
            throw new IllegalStateException("PROFILE_RETAINED_HISTORY_UNAVAILABLE");
        }
        default RetainedRecentHistory beginRetainedCleanup(String raw,ProfileInstallation target,
                BackgroundOwnedSingleTask.Task root,BackgroundOwnedSingleTask.Task leaf,int display,long elapsed,
                PublicOwnGroupPhysicalFence.OwnedPair owned)throws Exception{
            need(owned==null,"PROFILE_RETAINED_OWNED_HISTORY_UNAVAILABLE");
            return beginRetainedCleanup(raw,target,root,leaf,display,elapsed);
        }
        default RetainedRecentHistory beginRetainedCleanup(String raw,ProfileInstallation target,
                BackgroundOwnedSingleTask.Task root,BackgroundOwnedSingleTask.Task leaf,int display,long elapsed,
                PublicOwnGroupPhysicalFence.OwnedPair owned,ProfileTaskPolicy.Snapshot live,long began,long deadline)throws Exception{
            return beginRetainedCleanup(raw,target,root,leaf,display,elapsed,owned);
        }
        default RetainedRecentHistory beginRetainedCleanup(String raw,ProfileInstallation target,
                BackgroundOwnedSingleTask.Task root,BackgroundOwnedSingleTask.Task leaf,int display,long elapsed,
                PublicOwnGroupPhysicalFence.OwnedPair owned,ProfileTaskPolicy.Snapshot live,long began,long deadline,
                RetirementFirstClaim claim)throws Exception{
            need(claim==null,"PROFILE_RETIRE_FIRST_CLAIM_HISTORY_UNAVAILABLE");
            return beginRetainedCleanup(raw,target,root,leaf,display,elapsed,owned,live,began,deadline);
        }
    }
    /** Fresh cleanup observations have their own baseline; the business latch is never reset. */
    interface RetainedRecentHistory {
        void observe(String raw,long elapsed)throws Exception;
        default void observe(String raw,long elapsed,PublicOwnGroupPhysicalFence.OwnedPair owned)throws Exception{
            need(owned==null,"PROFILE_RETAINED_OWNED_HISTORY_UNAVAILABLE");observe(raw,elapsed);
        }
        default void observe(String raw,long elapsed,PublicOwnGroupPhysicalFence.OwnedPair owned,
                ProfileTaskPolicy.Snapshot live,long began,long deadline)throws Exception{observe(raw,elapsed,owned);}
        Set<Integer> observedIds();
        Map<String,Object> evidence();
        /** Default remains the strict legacy projection. Only complete current
         * history may provide the narrower user-0 physical observation join. */
        default List<List<?>> outsideTasks(ProfileTaskPolicy.Snapshot live,int root)throws Exception{return live.excludingRoot(root);}
        default RetainedRecentIdentity retainedRecent(){return null;}
        default PublicRetiredForeignObservation.Read retainedForeignRead(){return null;}
        default boolean dormantRecentRetained(){return false;}
        default Map<String,Object> dormantRecentEvidence(){return Collections.emptyMap();}
        default boolean preservedTargetHistory(){return false;}
        default boolean monotonicPreservedHistory(){return false;}
        default boolean unassignedPreservedHistory(){return false;}
        default void requireProtectedNoLive(ProfileTaskPolicy.Snapshot live)throws Exception{}
        default Map<String,Object> preservedTargetEvidence(){return Collections.emptyMap();}
    }
    private final Platform platform;
    private final ProfileInstallation target;
    private ProfileTaskAffinity aliasLaunchBinding;
    private final PublicRecentHistory publicHistory;
    private final String generation,requestId;
    private final int display;
    private final Object rootCookie,launchCookie;
    private final Set<Integer> beforeIds=new LinkedHashSet<Integer>();
    private Map<Integer,ProfileTaskPolicy.Leaf> personal=Collections.emptyMap();
    private Map<String,Object> personalAudit=Collections.emptyMap();
    private volatile Map<String,Object> lastLeafValidation=Collections.emptyMap();
    private volatile Map<String,Object> firstRootRefusal=Collections.emptyMap();
    private volatile Map<String,Object> permissionReadRefusal=Collections.emptyMap();
    private volatile Map<String,Object> initializationTaskInfoReadDiagnostics=Collections.emptyMap();
    private PublicOwnGroupPhysicalFence.OwnedTaskInfoReadChanged initializationTaskInfoRetry;
    private Map<String,Object> permissionEvidence=Collections.emptyMap();
    private BackgroundOwnedSingleTask.Task root,leaf;
    private String leafTokenId;
    private boolean rootAttempted,prepared,dispatchMarked,startAccepted,retiring,rootRemoved,leafRemoved;
    private boolean identityUnknown,foreignTasks,cleanupKnown,liveAbsent,recentsAbsent;
    private boolean retainedReleaseChecked,rootDeleteAttempted,leafRemoveAttempted,retainedCleanupClaimed,retainedEmptyDisplayClaimed;
    private ReleasedTaskAbsenceRead releasedTaskAbsenceRead;
    private long retainedLeafRemovalReturnedAt=-1,retainedLeafRemovalDeadline=-1;
    private int retainedEmptyReadDiscards;
    private String recentsBeforeSha,recentsAfterSha;
    private boolean initializationRecentProbe,initializationRecentResampleUsed;
    private volatile Map<String,Object> physicalPresentationReadDiagnostics=Collections.emptyMap();
    private PublicOwnGroupPhysicalFence.OwnedRecentChainReadChanged initializationChainRetry;
    private PublicOwnGroupPhysicalFence.PhysicalFocusReadChanged initializationFocusRetry;
    private volatile Map<String,Object> initializationFocusReadDiagnostics=Collections.emptyMap();
    private ProfilePermissionTransient.ReadChanged initializationPermissionRetry;
    private ProfilePermissionTransient.RetainedLeafCookieReplacement initializationLeafCookieRetry;
    private volatile Map<String,Object> initializationLeafCookieReadDiagnostics=Collections.emptyMap();
    private PublicOwnGroupPhysicalFence.FinishingOwnedRecentRead initializationFinishingRecentRetry;
    private volatile Map<String,Object> initializationFinishingRecentDiagnostics=Collections.emptyMap();
    private volatile Map<String,Object> initializationChainReadDiagnostics=Collections.emptyMap();
    private volatile Map<String,Object> initializationFinishingDrainDiagnostics=Collections.emptyMap();
    private static final int INITIALIZATION_FINISHING_FOLLOWUPS=8;
    private static final long INITIALIZATION_FINISHING_DRAIN_MS=1000;
    /** In-process read coordination only. No parser/wire can turn it into custody. */
    static final class InitializationRecentReadChanged extends Exception {
        private static final long serialVersionUID=1L;
        final BackgroundOwnedSingleTask.Task root,leaf;
        InitializationRecentReadChanged(BackgroundOwnedSingleTask.Task root,
                BackgroundOwnedSingleTask.Task leaf,Exception original){
            super("PROFILE_INITIALIZATION_RECENT_READ_CHANGED",original);this.root=root;this.leaf=leaf;
        }
    }
    /** In-process rejected-read identity only. Neither diagnostics nor wire
     * data can construct a retry or replace original retained custody. */
    static final class PhysicalPresentationReadChanged extends Exception {
        private static final long serialVersionUID=1L;
        final PublicRecentHistory history;final ProfileInstallation target;
        final BackgroundOwnedSingleTask.Task root,leaf;final int display;
        final long began,deadline;final Map<String,Object> facts;private final Thread thread=Thread.currentThread();
        PhysicalPresentationReadChanged(PublicRecentHistory history,ProfileInstallation target,
                BackgroundOwnedSingleTask.Task root,BackgroundOwnedSingleTask.Task leaf,int display,long began,long deadline,
                ProfileTaskFragments.CurrentReadChanged rejected){
            super("PROFILE_PHYSICAL_PRESENTATION_READ_CHANGED",rejected);
            this.history=history;this.target=target;this.root=root;this.leaf=leaf;this.display=display;
            this.began=began;this.deadline=deadline;facts=rejected.evidence();
        }
        void requireReplacement(ProfileInstallation target,BackgroundOwnedSingleTask.Task root,
                BackgroundOwnedSingleTask.Task leaf,int display,long began,long deadline,long now)throws Exception{
            need(Thread.currentThread()==thread&&this.target.same(target)&&this.display==display
                    &&this.began==began&&this.deadline==deadline&&now>=began&&now-began<1500&&now<deadline
                    &&bound(this.root,root)&&bound(this.leaf,leaf),"PROFILE_PHYSICAL_REPLACEMENT_REBOUND_OR_STALE");
        }
        private static boolean bound(BackgroundOwnedSingleTask.Task a,BackgroundOwnedSingleTask.Task b){
            return a==null?b==null:b!=null&&sameTask(a,b)&&a.uid==b.uid;
        }
    }
    public ProfileOwnedTask(Platform platform,ProfileInstallation target,String generation,String requestId,int display)throws Exception{
        this(platform,target,generation,requestId,display,null);
    }
    public ProfileOwnedTask(Platform platform,ProfileInstallation target,String generation,String requestId,int display,
            PublicRecentHistory publicHistory)throws Exception{
        need(platform!=null&&target!=null&&ProfileIdentity.uuid(generation)&&ProfileIdentity.uuid(requestId)&&display>0,
                "PROFILE_OWNED_ARGUMENTS_INVALID");
        this.platform=platform;this.target=target;this.generation=generation;this.requestId=requestId;this.display=display;
        this.publicHistory=publicHistory;need(publicHistory==null||display>1,"PUBLIC_HISTORY_DISPLAY_INVALID");
        rootCookie=platform.newCookie();launchCookie=platform.newCookie();
        need(rootCookie!=null&&launchCookie!=null&&!rootCookie.equals(launchCookie),"PROFILE_COOKIE_INVALID");
    }
    public synchronized void prepare()throws Exception{
        need(!rootAttempted&&!prepared,"PROFILE_LAUNCH_ALREADY_ATTEMPTED");
        platform.guard();actual(true);
        ProfileTaskPolicy.Snapshot before=platform.snapshot();before.requireDedicatedEmpty(target);
        ProfileTaskPolicy.Recents recents=readRecents();requireRecentEmpty(recents);
        beforeIds.addAll(before.allIds);beforeIds.addAll(recentIds(recents));personal=before.personalTargets(target);
        personalAudit=before.personalAudit(target,personal);
        recentsBeforeSha=recents.sha256;
        need(checked(platform.roots()).isEmpty(),"PROFILE_DISPLAY_NOT_EMPTY");
        platform.guard();if(publicHistory!=null)requireRecentEmpty(readRecents());rootAttempted=true;platform.createRoot(rootCookie);
        List<BackgroundOwnedSingleTask.Task> roots=checked(platform.roots());
        need(roots.size()==1,"PROFILE_NEW_ROOT_NOT_UNIQUE");root=roots.get(0);
        requireRoot(root,false);
        need(!beforeIds.contains(root.id)&&checked(platform.children(root.token)).isEmpty(),"PROFILE_ROOT_PREEXISTED");
        requirePrepared();platform.guard();if(publicHistory!=null)requireRecentEmpty(readRecents());platform.bindRoot(root.token,launchCookie);prepared=true;
    }
    public synchronized void beforeDispatch()throws Exception{
        need(prepared&&!dispatchMarked&&!retiring,"PROFILE_LAUNCH_ALREADY_ATTEMPTED");
        platform.guard();actual(true);requirePrepared();
        requireRecentEmpty(readRecents());platform.guard();dispatchMarked=true;
    }
    /** The same authenticated General launch phase keeps both original full
     * active guards. requirePrepared() already performs the complete public
     * history read after its new root/child census; no I/O or effect separates
     * it from the formerly repeated read. Legacy beforeDispatch is unchanged.
     * Both deadline checks use the original live broker acceptance slot.
     * No saved guard/history object or extended deadline is accepted here. */
    public synchronized void beforeGeneralDispatch(BrokerProtocol.Config config,BrokerProtocol.Request request,
            ProfileTaskPolicy.Activity initial,GeneralAppLaunchBudget.BrokerState originalLaunchBudget)throws Exception{
        need(config!=null&&config.generalAppLease&&config.publicOwnGroupScope!=null
                &&config.profileTarget!=null&&config.profileTarget.same(target)
                &&generation.equals(config.generation)&&request!=null&&requestId.equals(request.requestId)
                &&generation.equals(request.generation)&&"launch".equals(request.operation)
                &&target.packageName.equals(request.packageName)&&target.sha256.equals(request.profileTargetSha256)
                &&config.publicOwnGroupScope.sha256.equals(request.displayScopeSha256)
                &&publicHistory!=null&&initial!=null&&originalLaunchBudget!=null,
                "PROFILE_GENERAL_DISPATCH_SCOPE");
        final long deadline=Math.min(request.deadline,config.expiresElapsedMs);
        need(deadline==platform.publicHistoryDeadline(),"PROFILE_GENERAL_DISPATCH_DEADLINE_CHANGED");
        originalLaunchBudget.check(request,platform.now(),config.expiresElapsedMs);
        need(prepared&&!dispatchMarked&&!retiring,"PROFILE_LAUNCH_ALREADY_ATTEMPTED");
        platform.guard();actual(true);
        // This is a new installed ActivityInfo from the original guarded PM
        // adapter. The earlier Broker comparison used the same readBound()
        // contract; an old profileReadback is not a substitute.
        if(!initial.same(platform.resolvedLaunchActivity()))throw new BrokerProtocol.Refusal("PROFILE_ACTIVITY_INFO_CHANGED");
        requirePrepared();
        platform.guard();
        originalLaunchBudget.check(request,platform.now(),config.expiresElapsedMs);
        need(deadline==platform.publicHistoryDeadline(),"PROFILE_GENERAL_DISPATCH_DEADLINE_CHANGED");
        dispatchMarked=true;
    }
    public synchronized void accepted(int result)throws Exception{
        need(dispatchMarked&&!startAccepted&&result==0,"PROFILE_START_NOT_FRESH_SUCCESS");startAccepted=true;
    }

    /** Private live provenance for this owner's actual returned key pair.
     * Neither a serialized request nor a dump token can construct this marker. */
    static final class GeneralBackDeparture {
        private final ProfileOwnedTask owner;
        private final GeneralAppBackRequest.Attempt effect;
        private final BackgroundOwnedSingleTask.Task root,leaf;
        private final RetainedRecentIdentity original;
        private final Thread dispatchThread=Thread.currentThread();
        private final long prepared;
        private long returned=-1,cleanupStarted=-1;
        private boolean active=true;
        private GeneralBackDeparture(ProfileOwnedTask owner,GeneralAppBackRequest.Attempt effect,
                RetainedRecentIdentity original,long prepared){
            this.owner=owner;this.effect=effect;this.original=original;this.prepared=prepared;
            root=owner.root;leaf=owner.leaf;
        }
        private void require(ProfileOwnedTask actual,boolean returnedRequired)throws Exception{
            need(active&&actual==owner&&Thread.holdsLock(owner)&&owner.generalBackDeparture==this
                    &&owner.root==root&&owner.leaf==leaf&&owner.prepared&&owner.dispatchMarked&&owner.startAccepted
                    &&owner.target.same(original.target)&&owner.display==original.display
                    &&root.id==original.root&&leaf.id==original.leaf
                    &&effect.request.generation.equals(owner.generation)&&effect.request.taskId==leaf.id,
                    "OWNED_BACK_ORIGINAL_OWNER_CHANGED");
            if(returnedRequired)need(returned>=prepared&&returned<effect.request.deadline
                    &&"returned".equals(effect.phase)&&effect.downAttempted&&effect.downReturned
                    &&effect.upAttempted&&effect.upReturned&&Boolean.TRUE.equals(effect.downAccepted)
                    &&Boolean.TRUE.equals(effect.upAccepted),"OWNED_BACK_KEY_PAIR_NOT_RETURNED");
        }
        private Map<String,Object> evidence(){
            Map<String,Object> v=new LinkedHashMap<String,Object>(effect.evidence());
            v.put("prepared_elapsed_ms",prepared);v.put("returned_elapsed_ms",returned);
            v.put("cleanup_started_elapsed_ms",cleanupStarted);v.put("original_dump_identity",original.recordedEvidence());
            v.put("business_success_claimed",false);v.put("serialized_marker_grants_authority",false);
            return Collections.unmodifiableMap(v);
        }
    }
    synchronized GeneralBackDeparture prepareGeneralBackDeparture(BrokerProtocol.Config config,
            GeneralAppBackRequest.Attempt effect,WindowOwnership actual)throws Exception{
        need(config!=null&&config.generalAppLease&&config.publicOwnGroupScope!=null&&effect!=null
                &&publicHistory!=null&&prepared&&dispatchMarked&&startAccepted&&!retiring&&!identityUnknown
                &&root!=null&&leaf!=null&&root.token!=null&&leaf.token!=null&&!Objects.equals(root.token,leaf.token)
                &&root.id!=leaf.id&&!beforeIds.contains(root.id)&&!beforeIds.contains(leaf.id)
                &&root.cookies.contains(rootCookie)&&leaf.cookies.contains(launchCookie)
                &&leaf.parent==root.id&&leaf.user==target.profile.userId&&leaf.uid==target.fullUid
                &&root.display==display&&leaf.display==display&&display>1
                &&!effect.downAttempted&&!effect.upAttempted&&"claimed".equals(effect.phase),
                "OWNED_BACK_PREPARATION_DOMAIN");
        effect.request.authenticate(config);long now=platform.now();
        effect.request.requireCurrent(target,generation,display,actual,now);
        need(actual.parentTaskId==root.id&&actual.taskId==leaf.id&&actual.fullUid==target.fullUid
                &&Objects.equals(actual.taskTokenId,leafTokenId)&&now<effect.request.deadline,
                "OWNED_BACK_PREPARATION_REAL_TASK");
        RetainedRecentIdentity original=publicHistory.originalGeneralBackIdentity(target,root,leaf,display);
        need(original!=null&&!original.preservesTargetHistory(),"OWNED_BACK_ORIGINAL_DUMP_IDENTITY");
        if(generalBackDeparture!=null)generalBackDeparture.active=false;
        generalBackDeparture=new GeneralBackDeparture(this,effect,original,now);return generalBackDeparture;
    }
    synchronized void generalBackReturned(GeneralBackDeparture original)throws Exception{
        need(original!=null,"OWNED_BACK_RETURN_UNBOUND");original.require(this,false);long now=platform.now();
        need(original.dispatchThread==Thread.currentThread()&&!retiring&&!identityUnknown&&original.returned<0
                &&"returned".equals(original.effect.phase)&&original.effect.downReturned&&original.effect.upReturned
                &&Boolean.TRUE.equals(original.effect.downAccepted)&&Boolean.TRUE.equals(original.effect.upAccepted)
                &&now>=original.prepared&&now<original.effect.request.deadline,"OWNED_BACK_RETURN_NOT_CONFIRMED");
        original.returned=now;
    }
    synchronized void generalBackObservedActive(GeneralBackDeparture original)throws Exception{
        need(original!=null,"OWNED_BACK_ACTIVE_OBSERVATION_UNBOUND");original.require(this,true);
        need(!retiring&&!identityUnknown,"OWNED_BACK_ACTIVE_OBSERVATION_RETIRED");
        original.active=false;generalBackDeparture=null;
    }
    private boolean returnedBackCleanupDomain(){
        return generalBackDeparture!=null&&generalBackDeparture.active&&generalBackDeparture.cleanupStarted>=0
                &&generalBackDeparture.returned>=0&&!identityUnknown&&!leafRemoveAttempted;
    }
    private void requireReturnedBackCleanup()throws Exception{
        need(returnedBackCleanupDomain()&&retiring&&publicHistory!=null&&!cleanupKnown&&!rootDeleteAttempted
                &&!rootRemoved&&root!=null&&leaf!=null&&root.cookies.contains(rootCookie)&&leaf.cookies.contains(launchCookie)
                &&root.id!=leaf.id&&!beforeIds.contains(root.id)&&!beforeIds.contains(leaf.id)
                &&leaf.parent==root.id&&leaf.user==target.profile.userId&&leaf.uid==target.fullUid
                &&root.display==display&&leaf.display==display&&display>1,"OWNED_BACK_CLEANUP_ORIGINAL_OWNER");
        generalBackDeparture.require(this,true);requireNormalFresh();
    }
    /** Raw membership only selects a typed cleanup read; it is not an effect proof. */
    private void retireReturnedBackRecent(long deadline)throws Exception{
        GeneralBackDeparture original=generalBackDeparture;
        if(original==null||!original.active||original.returned<0||identityUnknown||leafRemoveAttempted)return;
        original.require(this,true);long began=platform.now();
        need(original.cleanupStarted<0&&began>=original.returned&&began-original.returned<1500
                &&began<retirementReadDeadline(deadline),"OWNED_BACK_CLEANUP_NOT_IMMEDIATE_OR_REPLAY");
        actual(false);ProfileTaskPolicy.Snapshot live=platform.retirementOwnershipSnapshot();
        if(live.allIds.contains(leaf.id))return;
        live.requireDedicatedEmpty(target);live.requireOnlyOwned(target,display,root.id,-1);
        List<BackgroundOwnedSingleTask.Task> roots=checked(platform.roots());
        need(roots.size()==1,"OWNED_BACK_CLEANUP_ROOT_UNRESOLVED");requireRootIdentity(roots.get(0));requireRoot(roots.get(0),false);
        need(checked(platform.children(root.token)).isEmpty(),"OWNED_BACK_CLEANUP_ROOT_NOT_EMPTY");
        String raw=platform.publicRecentsDump();
        // Exact target ProcessRecord is the supported returned-Back case.
        // Unknown, missing or foreign references retain the existing refusal.
        if(!processBearingRecent(raw,leaf.id))return;
        original.cleanupStarted=began;requireReturnedBackCleanup();
        removeDetachedRecent(raw,live,began,retirementReadDeadline(deadline),null,true);
        beginNormalRead();
    }
    public synchronized boolean observe()throws Exception{
        need(startAccepted&&!retiring,"PROFILE_TASK_NOT_ACTIVE");
        return observeTree(true)!=null;
    }
    /** The authenticated General launch alone may replace one first-read
     * permission-to-home transition. Ordinary windows/actions keep observe(). */
    public synchronized boolean observeGeneralLaunch(BrokerProtocol.Config config,long deadline)throws Exception{
        need(config!=null&&config.generalAppLease&&config.publicOwnGroupScope!=null
                &&config.profileTarget!=null&&config.profileTarget.same(target)&&generation.equals(config.generation)
                &&deadline<=config.expiresElapsedMs&&startAccepted&&prepared&&dispatchMarked&&!retiring&&!identityUnknown,
                "PROFILE_GENERAL_LAUNCH_READ_SCOPE");
        if(!(target instanceof ProfileTarget)||!ProfileTarget.CTRIP.equals(target.packageName))return observe();
        need(!generalLaunchPermissionRead&&platform.now()<deadline,"PROFILE_GENERAL_LAUNCH_READ_DEADLINE");
        if(generalLaunchPermissionDeadline<0)generalLaunchPermissionDeadline=deadline;
        need(generalLaunchPermissionDeadline==deadline&&deadline<=platform.publicHistoryDeadline(),
                "PROFILE_GENERAL_LAUNCH_DEADLINE_CHANGED");
        generalLaunchPermissionRead=true;
        try{
            try{return observeTree(true)!=null;}
            catch(ProfilePermissionTransient.ReadChanged changed){
                // Only the exact rejected read that retained this newly created
                // task can be replaced. No matching error text or JSON is used.
                GeneralLaunchPermissionBinding binding=generalLaunchPermissionBinding;
                if(binding==null||binding.changed!=changed)throw changed;
                need(!initializationRecentResampleUsed,"PROFILE_INITIALIZATION_RESAMPLE_EXHAUSTED");
                initializationRecentResampleUsed=true;
                platform.guard();actual(true);long now=platform.now();
                need(now<deadline&&deadline-now>20,"PROFILE_GENERAL_LAUNCH_READ_DEADLINE");
                platform.pause();platform.guard();actual(true);
                need(platform.now()<deadline,"PROFILE_GENERAL_LAUNCH_READ_DEADLINE");
                binding.require(this,changed,platform.now());
                // This executes the unchanged complete root/leaf/global/current
                // history checks on fresh TaskInfo. The rejected permission dump
                // is discarded and never becomes a permission/window proof.
                BackgroundOwnedSingleTask.Task current=observeTreeSample(true,changed);
                binding.require(this,changed,platform.now());platform.guard();actual(true);
                need(platform.now()<deadline,"PROFILE_GENERAL_LAUNCH_READ_DEADLINE");
                return current!=null;
            }
        }finally{generalLaunchPermissionRead=false;}
    }
    private boolean generalLaunchPermissionRead;
    private long generalLaunchPermissionDeadline=-1;
    private GeneralLaunchPermissionBinding generalLaunchPermissionBinding;
    /** Live provenance only. It pins the original cookie-bearing TaskInfo and
     * the actual typed exit read; no decoder or task-id constructor exists. */
    private static final class GeneralLaunchPermissionBinding {
        final ProfileOwnedTask owner;final ProfilePermissionTransient.ReadChanged changed;
        final BackgroundOwnedSingleTask.Task originalRoot,originalLeaf;final long deadline;
        final Thread thread=Thread.currentThread();
        private GeneralLaunchPermissionBinding(ProfileOwnedTask owner,ProfilePermissionTransient.ReadChanged changed,
                BackgroundOwnedSingleTask.Task root,BackgroundOwnedSingleTask.Task leaf,long deadline){
            this.owner=owner;this.changed=changed;originalRoot=root;originalLeaf=leaf;this.deadline=deadline;
        }
        void require(ProfileOwnedTask expected,ProfilePermissionTransient.ReadChanged actual,long now)throws Exception{
            need(expected==owner&&actual==changed&&owner.generalLaunchPermissionBinding==this
                    &&thread==Thread.currentThread()&&Thread.holdsLock(owner)&&owner.generalLaunchPermissionRead
                    &&!owner.retiring&&!owner.identityUnknown&&owner.prepared&&owner.dispatchMarked&&owner.startAccepted
                    &&owner.leaf==originalLeaf&&sameTask(owner.root,originalRoot)&&owner.root.uid==originalRoot.uid
                    &&deadline==owner.generalLaunchPermissionDeadline&&now<deadline,
                    "PROFILE_GENERAL_LAUNCH_COOKIE_BINDING_CHANGED");
        }
    }
    private void retainGeneralLaunchPermissionExit(BackgroundOwnedSingleTask.Task beforeRoot,
            BackgroundOwnedSingleTask.Task beforeLeaf,ProfileTaskPolicy.Snapshot global,
            ProfilePermissionTransient.ReadChanged changed)throws Exception{
        if(!generalLaunchPermissionRead||generalLaunchPermissionBinding!=null||leaf!=null
                ||!(target instanceof ProfileTarget)||!ProfileTarget.CTRIP.equals(target.packageName))return;
        final String home="ctrip.android.view/ctrip.android.publicproduct.home.view.CtripHomeActivity";
        BackgroundOwnedSingleTask.Task afterRoot=changed.root,afterLeaf=changed.leaf;
        // The platform's private ReadChanged retains these exact before objects
        // after its own complete before/after Binder reads. A first sighting of
        // a cookie-less task has no route here.
        if(changed.exitedRoot!=beforeRoot||changed.exitedLeaf!=beforeLeaf||afterRoot==null||afterLeaf==null)return;
        need(publicHistory!=null&&prepared&&dispatchMarked&&startAccepted&&!retiring&&!identityUnknown
                &&platform.now()<generalLaunchPermissionDeadline,"PROFILE_GENERAL_LAUNCH_COOKIE_READ_SCOPE");
        requireRootIdentity(beforeRoot);requireRootIdentity(afterRoot);requirePermissionLeafIdentity(beforeLeaf,global);
        need(beforeRoot.uid==0&&beforeRoot.cookies.size()==2&&beforeRoot.cookies.contains(rootCookie)
                &&beforeRoot.cookies.contains(launchCookie)&&beforeLeaf.cookies.size()==1&&beforeLeaf.cookies.contains(launchCookie)
                &&beforeRoot.activities==2&&beforeLeaf.activities==2&&beforeRoot.running&&beforeRoot.visible
                &&beforeLeaf.running&&beforeLeaf.visible&&ProfilePermissionTransient.COMPONENT.equals(beforeRoot.top)
                &&ProfilePermissionTransient.COMPONENT.equals(beforeLeaf.top)
                &&beforeRoot.topUid==(long)target.profile.userId*100000+10335&&beforeLeaf.topUid==beforeRoot.topUid
                &&home.equals(beforeRoot.base)&&home.equals(beforeLeaf.base)
                &&target.component.equals(beforeLeaf.intentComponent)&&target.component.equals(beforeLeaf.real)&&beforeLeaf.orig==null,
                "PROFILE_GENERAL_LAUNCH_ORIGINAL_COOKIE_UNPROVEN");
        need(sameTask(beforeRoot,afterRoot)&&beforeRoot.uid==afterRoot.uid&&sameTask(beforeLeaf,afterLeaf)
                &&afterLeaf.uid==target.fullUid&&afterRoot.activities==1&&afterLeaf.activities==1
                &&afterRoot.topUid==target.fullUid&&afterLeaf.topUid==target.fullUid
                &&afterRoot.running&&afterRoot.visible&&afterLeaf.running&&afterLeaf.visible
                &&home.equals(afterRoot.top)&&home.equals(afterLeaf.top)
                &&home.equals(afterRoot.base)&&home.equals(afterLeaf.base)
                &&Objects.equals(beforeRoot.intentComponent,afterRoot.intentComponent)
                &&Objects.equals(beforeRoot.real,afterRoot.real)&&Objects.equals(beforeRoot.orig,afterRoot.orig)
                &&Objects.equals(beforeLeaf.intentComponent,afterLeaf.intentComponent)
                &&Objects.equals(beforeLeaf.real,afterLeaf.real)&&Objects.equals(beforeLeaf.orig,afterLeaf.orig)
                &&afterRoot.cookies.size()==1&&afterRoot.cookies.contains(rootCookie)&&!afterRoot.cookies.contains(launchCookie)
                &&afterLeaf.cookies.isEmpty(),"PROFILE_GENERAL_LAUNCH_COOKIE_EXIT_CHANGED");
        global.requireOnlyOwned(target,display,root.id,beforeLeaf.id);
        // Preserve the original live cookie/Binder capability before any wait.
        // The fresh replacement must still prove all ordinary target rules. If
        // it fails, existing retirement performs its two fresh scoped censuses
        // and records the original Binder in its independent cleanup history.
        leaf=beforeLeaf;leafTokenId=UUID.randomUUID().toString();
        generalLaunchPermissionBinding=new GeneralLaunchPermissionBinding(this,changed,beforeRoot,beforeLeaf,
                generalLaunchPermissionDeadline);
    }

    /** A separate owner-only preparation state. The private marker is created
     * only after the original complete permission proof; no text/error matching.
     * Ordinary observe/window never accept a permission top. */
    public synchronized String initializationState(long deadline)throws Exception{
        need(startAccepted&&!retiring,"PROFILE_TASK_NOT_ACTIVE");platform.guard();actual(true);
        need(platform.now()<deadline,"PROFILE_PERMISSION_READ_DEADLINE");
        String result;
        try{result=observeStateSample(true,deadline,"PROFILE_PERMISSION_READ_DEADLINE")==null?"WAITING":"APP_READY";}
        catch(VerifiedPermissionPending pending){result="PERMISSION_PENDING";}
        platform.guard();need(platform.now()<deadline,"PROFILE_PERMISSION_READ_DEADLINE");return result;
    }
    /** Existing APP_READY preparation polling only. A fully audited mixed
     * global/TaskInfo read may consume the same single initialization resample
     * used by response verification. The rejected graph grants no authority. */
    public synchronized String initializationStateWithHistoryRetry(long deadline)throws Exception{
        need(publicHistory!=null&&prepared&&dispatchMarked&&startAccepted&&!retiring&&!identityUnknown
                &&root!=null&&leaf!=null&&!initializationRecentProbe,"PROFILE_INITIALIZATION_LIVE_OWNER_REQUIRED");
        platform.guard();actual(true);
        need(platform.now()<deadline,"PROFILE_PERMISSION_READ_DEADLINE");
        try{
            initializationRecentProbe=!initializationRecentResampleUsed;
            try{return initializationState(deadline);}
            catch(InitializationRecentReadChanged changed){
                initializationRecentProbe=false;initializationRecentResampleUsed=true;
                requireRootIdentity(changed.root);
                need(leaf!=null&&sameTask(leaf,changed.leaf)&&changed.leaf.uid==target.fullUid,
                        "PROFILE_INITIALIZATION_RECENT_LEAF_CHANGED");
                platform.guard();actual(true);long now=platform.now();
                Throwable cause=changed.getCause();
                if(cause instanceof PublicOwnGroupPhysicalFence.FinishingOwnedRecentRead
                        &&((PublicOwnGroupPhysicalFence.FinishingOwnedRecentRead)cause).permission!=null)
                    return drainInitializationFinishingPermission(
                            (PublicOwnGroupPhysicalFence.FinishingOwnedRecentRead)cause,deadline);
                need(now<deadline&&deadline-now>20,"PROFILE_PERMISSION_READ_DEADLINE");
                platform.pause();platform.guard();actual(true);
                need(platform.now()<deadline,"PROFILE_PERMISSION_READ_DEADLINE");
                // Unproved finishing rows and other mismatches keep the original
                // single ordinary replacement; prepare_done remains strict.
                return initializationState(deadline);
            }
        }finally{initializationRecentProbe=false;}
    }
    /** A proven permission exit may leave the same finishing record in Recents
     * after TaskInfo has returned to the app. Spend the existing lifetime event
     * once, and wait only for that exact rejected chain within this request.
     * Each followup re-reads the owner/global/history graph. No rejected census
     * becomes authority; a final ordinary read and the caller's physical fence
     * are still required. This wait is unavailable to input and cleanup paths. */
    private String drainInitializationFinishingPermission(
            PublicOwnGroupPhysicalFence.FinishingOwnedRecentRead first,long deadline)throws Exception{
        need(first!=null&&first.permission!=null&&initializationRecentResampleUsed
                &&prepared&&dispatchMarked&&startAccepted&&!retiring&&!identityUnknown,
                "PROFILE_INITIALIZATION_FINISHING_ANCHOR_REQUIRED");
        requireInitializationFinishingPair(first,first.root,first.leaf);
        long began=platform.now();
        first.permission.requireMatches(target,first.root,first.leaf,began);
        long limit=Math.min(deadline,began>Long.MAX_VALUE-INITIALIZATION_FINISHING_DRAIN_MS
                ?Long.MAX_VALUE:began+INITIALIZATION_FINISHING_DRAIN_MS);
        int discarded=1,followups=0;boolean complete=false;
        recordInitializationFinishingDrain(first,began,deadline,limit,discarded,followups,"WAITING",false);
        try{
            initializationRecentProbe=true;
            while(followups<INITIALIZATION_FINISHING_FOLLOWUPS){
                platform.guard();actual(true);long now=platform.now();
                need(now>=began&&now<limit&&limit-now>20,"PROFILE_PERMISSION_READ_DEADLINE");
                platform.pause();platform.guard();actual(true);
                need(platform.now()>=now&&platform.now()<limit,"PROFILE_PERMISSION_READ_DEADLINE");
                followups++;
                try{
                    initializationState(limit);
                }catch(InitializationRecentReadChanged changed){
                    Throwable cause=changed.getCause();
                    need(cause instanceof PublicOwnGroupPhysicalFence.FinishingOwnedRecentRead,
                            "PROFILE_INITIALIZATION_FINISHING_EVENT_CHANGED");
                    PublicOwnGroupPhysicalFence.FinishingOwnedRecentRead again=
                            (PublicOwnGroupPhysicalFence.FinishingOwnedRecentRead)cause;
                    requireInitializationFinishingPair(again,again.root,again.leaf);
                    need(first.activityRecord.equals(again.activityRecord)
                            &&sameTask(first.root,again.root)&&first.root.uid==again.root.uid
                            &&sameTask(first.leaf,again.leaf)&&first.leaf.uid==again.leaf.uid,
                            "PROFILE_INITIALIZATION_FINISHING_EVENT_CHANGED");
                    discarded++;
                    recordInitializationFinishingDrain(first,began,deadline,limit,discarded,followups,"WAITING",false);
                    continue;
                }
                // A successful probe is never the returned admission. Clear
                // initialization mode and perform the original strict read.
                initializationRecentProbe=false;
                String state=initializationState(limit);
                complete=true;
                recordInitializationFinishingDrain(first,began,deadline,limit,discarded,followups,"STRICT_REPLACEMENT_COMPLETE",true);
                return state;
            }
            throw new ProfileTaskPolicy.Refusal("PROFILE_INITIALIZATION_FINISHING_DRAIN_EXHAUSTED");
        }finally{
            initializationRecentProbe=false;
            if(!complete)recordInitializationFinishingDrain(first,began,deadline,limit,discarded,followups,"REFUSED",false);
        }
    }
    private void recordInitializationFinishingDrain(
            PublicOwnGroupPhysicalFence.FinishingOwnedRecentRead first,long began,long deadline,long limit,
            int discarded,int followups,String stage,boolean complete){
        Map<String,Object> out=new LinkedHashMap<String,Object>();
        out.put("schema","hepta.profile-initialization-finishing-drain.v1");
        out.put("root_task_id",first.root.id);out.put("leaf_task_id",first.leaf.id);
        out.put("activity_record_sha256",ProfileIdentity.sha(first.activityRecord));
        out.put("first_observed_elapsed_ms",began);out.put("original_deadline_elapsed_ms",deadline);
        out.put("drain_deadline_elapsed_ms",limit);out.put("maximum_followup_samples",INITIALIZATION_FINISHING_FOLLOWUPS);
        out.put("discarded_sample_count",discarded);out.put("followup_sample_count",followups);out.put("stage",stage);
        out.put("strict_replacement_complete",complete);out.put("lifetime_resample_budget_used",initializationRecentResampleUsed);
        out.put("discarded_sample_accepted",false);out.put("deadline_extended",false);
        out.put("serialized_evidence_is_authority",false);out.put("allows_input_or_cleanup",false);
        initializationFinishingDrainDiagnostics=Collections.unmodifiableMap(out);
    }
    /** Read-only final preparation confirmation. Only an exact, already owned
     * permission-to-target transition may discard one mixed sample. It grants no
     * permission/window/input authority; the replacement graph is read in full. */
    public synchronized boolean confirmInitializationReady(long deadline)throws Exception{
        need(startAccepted&&!retiring,"PROFILE_TASK_NOT_ACTIVE");
        platform.guard();actual(true);need(platform.now()<deadline,"PROFILE_PERMISSION_READ_DEADLINE");
        BackgroundOwnedSingleTask.Task current;
        try{
            try{current=observeTreeSample(true);}
            catch(ProfilePermissionTransient.ReadChanged changed){
                ProfilePermissionTransient.ReadChanged pinned=changed.readyConfirmationExit(target);
                requireRootIdentity(pinned.exitedRoot);requireRootIdentity(pinned.root);
                need(leaf!=null&&sameTask(leaf,pinned.exitedLeaf)&&sameTask(leaf,pinned.leaf)
                        &&pinned.exitedLeaf.uid==target.fullUid&&pinned.leaf.uid==target.fullUid,
                        "PROFILE_PERMISSION_LEAF_CHANGED_DURING_READ");
                platform.guard();actual(true);long now=platform.now();
                need(now<deadline&&deadline-now>20,"PROFILE_PERMISSION_READ_DEADLINE");
                platform.pause();platform.guard();actual(true);
                need(platform.now()<deadline,"PROFILE_PERMISSION_READ_DEADLINE");
                // No second retry: every field of the complete after-pair must
                // still match, followed by the normal global/recents/leaf checks.
                current=observeTreeSample(true,pinned);
            }
        }catch(VerifiedPermissionPending pending){
            platform.guard();actual(true);need(platform.now()<deadline,"PROFILE_PERMISSION_READ_DEADLINE");
            ProfileTaskPolicy.Refusal refused=new ProfileTaskPolicy.Refusal("PROFILE_PERMISSION_SETUP_REQUIRED");
            refused.initCause(pending);throw refused;
        }
        platform.guard();actual(true);need(platform.now()<deadline,"PROFILE_PERMISSION_READ_DEADLINE");
        return current!=null;
    }
    /** Only an actual complete retained-task permission observation carries this private cause. */
    public static boolean verifiedPermissionDuringConfirmation(ProfileTaskPolicy.Refusal refused){
        return refused!=null&&refused.getCause() instanceof VerifiedPermissionPending;
    }
    /** Read-only state coordination inside the caller's original request deadline.
     * A verified permission top is only a reason to read again, never a business
     * window or input grant. Ordinary observe/window and retirement stay separate. */
    public synchronized boolean observeStateUntil(long deadline)throws Exception{
        need(startAccepted&&!retiring,"PROFILE_TASK_NOT_ACTIVE");
        boolean permissionPending=false;
        while(true){
            platform.guard();
            need(platform.now()<deadline,permissionPending?"PROFILE_PERMISSION_SETUP_REQUIRED":"PROFILE_STATE_READ_DEADLINE");
            actual(true);
            need(platform.now()<deadline,permissionPending?"PROFILE_PERMISSION_SETUP_REQUIRED":"PROFILE_STATE_READ_DEADLINE");
            try{
                BackgroundOwnedSingleTask.Task current=observeStateSample(true,deadline,"PROFILE_STATE_READ_DEADLINE");
                platform.guard();
                need(platform.now()<deadline,"PROFILE_STATE_READ_DEADLINE");
                return current!=null;
            }catch(VerifiedPermissionPending pending){
                platform.guard();
                long now=platform.now();
                // The ordinary platform pause is 20 ms. Never start it without
                // room in this same deadline; a late return cannot become success.
                need(now<deadline&&deadline-now>20,"PROFILE_PERMISSION_SETUP_REQUIRED");
                permissionPending=true;platform.pause();
            }
        }
    }
    /** Private live capability, distinct from serialized WindowOwnership facts. */
    public static final class NotesLaunch {
        private final ProfileOwnedTask owner;
        private final ProfileNotesTarget component;
        private final WindowOwnership before;
        private final String attemptId;
        private final long deadline;
        private boolean claimed,optionsBound,returned,confirmed;
        private int result=-1;
        private NotesLaunch(ProfileOwnedTask owner,ProfileNotesTarget component,WindowOwnership before,String attempt,long deadline){
            this.owner=owner;this.component=component;this.before=before;attemptId=attempt;this.deadline=deadline;
        }
        public Map<String,Object> evidence(){
            Map<String,Object> v=new LinkedHashMap<String,Object>();v.put("schema","hepta.profile-notes-same-leaf.v1");
            v.put("generation",owner.generation);v.put("target_identity_sha256",owner.target.sha256);
            v.put("component_sha256",component.sha256);v.put("attempt_id",attemptId);
            v.put("display_id",owner.display);v.put("task_id",before.taskId);v.put("parent_task_id",before.parentTaskId);
            v.put("task_token_id",before.taskTokenId);v.put("target_uid",owner.target.fullUid);
            v.put("user_id",owner.target.profile.userId);v.put("user_serial",owner.target.profile.serial);
            v.put("original_deadline_elapsed_ms",deadline);v.put("claimed",claimed);v.put("api_returned",returned);
            v.put("framework_result",result);v.put("same_original_leaf_confirmed",confirmed);
            v.put("retained_root_and_cookie_options_bound",optionsBound);
            v.put("serialized_task_id_is_authority",false);v.put("new_leaf_allowed",false);v.put("saved_note_verified",false);
            return Collections.unmodifiableMap(v);
        }
    }
    private NotesLaunch notesLaunch;
    public synchronized NotesLaunch prepareNotes(ProfileNotesTarget component,WindowOwnership before,String attempt,long deadline)throws Exception{
        ProfileNotesTarget.requireTarget(target);
        need(notesLaunch==null&&startAccepted&&!retiring&&!identityUnknown&&component!=null&&target.same(component.target)
                &&before!=null&&attempt!=null&&attempt.matches("[0-9a-f]{64}"),"PROFILE_NOTES_LAUNCH_UNAVAILABLE");
        platform.guard();actual(true);BackgroundOwnedSingleTask.Task current=observeTree(true);
        requireNotesWindow(before,current,deadline);
        notesLaunch=new NotesLaunch(this,component,before,attempt,deadline);return notesLaunch;
    }
    private void requireNotesWindow(WindowOwnership before,BackgroundOwnedSingleTask.Task current,long deadline)throws Exception{
        long now=platform.now();need(!retiring&&!identityUnknown&&now<deadline&&current!=null&&root!=null&&leaf!=null
                &&sameTask(leaf,current)&&root.id==before.parentTaskId&&current.id==before.taskId
                &&leafTokenId.equals(before.taskTokenId),"PROFILE_NOTES_ORIGINAL_LEAF_CHANGED");
        before.requireMatches(target,generation,display,before.windowId,current.id,now);platform.guard();
    }
    /** Binds only retained live tokens to a fresh Android options object. No wire constructor. */
    public interface NotesOptionsBinding {void bind(Object rootToken,Object launchCookie,int leafId)throws Exception;}
    /** Consumes once before the Android call. Numeric task lookup alone is not a missing-task fence. */
    public synchronized int claimNotes(NotesLaunch plan,ProfileNotesTarget fresh,NotesOptionsBinding binding)throws Exception{
        need(plan!=null&&plan==notesLaunch&&plan.owner==this&&!plan.claimed&&!plan.returned
                &&plan.component.same(fresh)&&binding!=null,"PROFILE_NOTES_ATTEMPT_RETIRED_OR_CHANGED");
        platform.guard();actual(true);requireNotesWindow(plan.before,observeTree(true),plan.deadline);
        plan.claimed=true;
        binding.bind(root.token,launchCookie,leaf.id);
        platform.guard();actual(true);requireNotesWindow(plan.before,observeTree(true),plan.deadline);
        plan.optionsBound=true;return leaf.id;
    }
    public synchronized void notesReturned(NotesLaunch plan,int result)throws Exception{
        need(plan!=null&&plan==notesLaunch&&plan.owner==this&&plan.claimed&&plan.optionsBound&&!plan.returned,
                "PROFILE_NOTES_RETURN_WITHOUT_ORIGINAL_ATTEMPT");
        plan.returned=true;plan.result=result;need(result==0,"PROFILE_NOTES_START_NOT_FRESH_SUCCESS");
    }
    public synchronized boolean confirmNotes(NotesLaunch plan)throws Exception{
        need(plan!=null&&plan==notesLaunch&&plan.owner==this&&plan.claimed&&plan.optionsBound&&plan.returned&&plan.result==0,
                "PROFILE_NOTES_CONFIRM_WITHOUT_ORIGINAL_RETURN");
        platform.guard();actual(true);BackgroundOwnedSingleTask.Task current=observeTree(true);
        requireNotesWindow(plan.before,current,plan.deadline);
        if(!(ProfileNotesTarget.PACKAGE+"/"+ProfileNotesTarget.CLASS).equals(current.top))return false;
        plan.confirmed=true;return true;
    }
    public synchronized WindowOwnership window(int windowId,int observedTaskId,long deadline)throws Exception{
        need(startAccepted&&!retiring&&windowId>=0&&observedTaskId>0,"PROFILE_WINDOW_REQUEST_INVALID");
        platform.guard();ProfileInstallation fresh=actual(true);
        long at=platform.now();
        BackgroundOwnedSingleTask.Task current=observeTree(true);
        need(current!=null&&current.id==observedTaskId,"PROFILE_WINDOW_TASK_MISMATCH");
        platform.guard();need(platform.now()<deadline,"PROFILE_WINDOW_DEADLINE");
        return new WindowOwnership(fresh,generation,display,windowId,current.id,current.parent,
                leafTokenId,UUID.randomUUID().toString(),current.user,fresh.profile.serial,current.topUid,
                at,Math.min(deadline,at+10000));
    }
    /** A newly completed General App observation has a bounded readback lifetime
     * independent of this read RPC's execution deadline. The original observation
     * start, lease and full current read remain fixed; this value grants no input.
     * Legacy window() callers retain their original request-clipped contract. */
    public synchronized WindowOwnership windowForGeneralObservation(BrokerProtocol.Config config,
            int windowId,int observedTaskId,long deadline)throws Exception{
        need(config!=null&&config.generalAppLease&&config.publicOwnGroupScope!=null
                &&config.profileTarget!=null&&config.profileTarget.same(target)&&generation.equals(config.generation)
                &&publicHistory!=null&&deadline>0&&deadline<=config.expiresElapsedMs,
                "PROFILE_GENERAL_WINDOW_SCOPE");
        need(startAccepted&&!retiring&&windowId>=0&&observedTaskId>0,"PROFILE_WINDOW_REQUEST_INVALID");
        platform.guard();ProfileInstallation fresh=actual(true);
        long at=platform.now();
        need(at>=0&&at<=Long.MAX_VALUE-10000&&at<deadline,"PROFILE_GENERAL_WINDOW_CLOCK_OR_DEADLINE");
        BackgroundOwnedSingleTask.Task current=observeTree(true);
        need(current!=null&&current.id==observedTaskId,"PROFILE_WINDOW_TASK_MISMATCH");
        platform.guard();long completed=platform.now();
        need(completed>=at&&completed<deadline,"PROFILE_WINDOW_DEADLINE");
        return new WindowOwnership(fresh,generation,display,windowId,current.id,current.parent,
                leafTokenId,UUID.randomUUID().toString(),current.user,fresh.profile.serial,current.topUid,
                at,Math.min(config.expiresElapsedMs,at+10000));
    }
    /** A separate, read-only permission identity. It never becomes WindowOwnership,
     * a business observation, or an input permit. The caller still needs a separate
     * owner-bound initialization policy and a live accessibility-window corroboration. */
    public synchronized PermissionRead permissionForInitialization(int windowId,int observedTaskId,long deadline)throws Exception{
        need(startAccepted&&!retiring&&windowId>=0&&observedTaskId>0,"PROFILE_PERMISSION_READ_INVALID");
        platform.guard();actual(true);
        need(platform.now()<deadline,"PROFILE_PERMISSION_READ_DEADLINE");
        ProfileTaskPolicy.Snapshot global=platform.snapshot();personalAudit=global.personalAudit(target,personal);
        List<BackgroundOwnedSingleTask.Task> roots=checked(platform.roots());
        need(roots.size()==1,"PROFILE_DISPLAY_ROOT_CHANGED");
        BackgroundOwnedSingleTask.Task currentRoot=roots.get(0);requireRootIdentity(currentRoot);
        List<BackgroundOwnedSingleTask.Task> children=checked(platform.children(root.token));
        need(children.size()==1,"PROFILE_FOREIGN_CHILD_TASK");
        BackgroundOwnedSingleTask.Task candidate=children.get(0);
        need(candidate.id==observedTaskId,"PROFILE_PERMISSION_WINDOW_TASK_MISMATCH");
        ProfilePermissionTransient.Proof proof=permissionForOwnedPair(currentRoot,candidate,global);
        need(proof!=null,"PROFILE_PERMISSION_PROOF_UNAVAILABLE");
        if(leaf==null){leaf=candidate;leafTokenId=UUID.randomUUID().toString();}
        else need(sameTask(leaf,candidate),"PROFILE_LEAF_TOKEN_CHANGED");
        requireRecentOnlyOwned(readRecents(currentRoot,candidate,global,proof),candidate.id);platform.guard();
        long now=platform.now();need(now<deadline,"PROFILE_PERMISSION_READ_DEADLINE");
        proof.requireMatches(target,currentRoot,candidate,now);
        return new PermissionRead(target,generation,windowId,currentRoot,candidate,leafTokenId,proof,now,deadline);
    }
    /** Private construction from this live owned task. There is deliberately no
     * fromWire/fromJson constructor and no flag that promotes the retirement proof. */
    public static final class PermissionRead {
        public final ProfileInstallation target;
        public final String generation,leafTokenId,activityRecord,resultToActivityRecord;
        public final int displayId,windowId,rootTaskId,taskId,permissionUid;
        public final long observedElapsedMs,expiresElapsedMs;
        private final BackgroundOwnedSingleTask.Task root,leaf;
        private final ProfilePermissionTransient.Proof proof;
        private PermissionRead(ProfileInstallation target,String generation,int windowId,
                BackgroundOwnedSingleTask.Task root,BackgroundOwnedSingleTask.Task leaf,String leafTokenId,
                ProfilePermissionTransient.Proof proof,long now,long deadline)throws Exception{
            this.target=target;this.generation=generation;this.windowId=windowId;this.root=root;this.leaf=leaf;
            this.leafTokenId=leafTokenId;this.proof=proof;displayId=leaf.display;rootTaskId=root.id;taskId=leaf.id;
            Map<String,Object> facts=proof.evidence();permissionUid=((Number)facts.get("permission_uid")).intValue();
            activityRecord=(String)facts.get("activity_record");resultToActivityRecord=(String)facts.get("result_to_activity_record");
            long proofStart=((Number)facts.get("observed_start_elapsed_ms")).longValue();
            observedElapsedMs=now;expiresElapsedMs=Math.min(deadline,proofStart+ProfilePermissionTransient.MAX_AGE_MS);
            requireFresh(now);
        }
        public void requireFresh(long now)throws Exception{
            need(now>=observedElapsedMs&&now<expiresElapsedMs,"PROFILE_PERMISSION_READ_STALE");
            proof.requireMatches(target,root,leaf,now);
        }
        public boolean sameOwnedTask(PermissionRead other){
            return other!=null&&target.same(other.target)&&generation.equals(other.generation)
                    &&displayId==other.displayId&&leafTokenId.equals(other.leafTokenId)
                    &&sameTask(root,other.root)&&sameTask(leaf,other.leaf);
        }
        public boolean sameRequest(PermissionRead other){
            return sameOwnedTask(other)&&windowId==other.windowId&&permissionUid==other.permissionUid
                    &&activityRecord.equals(other.activityRecord)&&resultToActivityRecord.equals(other.resultToActivityRecord);
        }
        public Map<String,Object> evidence(){
            Map<String,Object> value=new LinkedHashMap<String,Object>(proof.evidence());
            value.put("schema","hepta.profile-permission-initialization-read.v1");
            value.put("generation",generation);value.put("window_id",windowId);
            value.put("observed_elapsed_ms",observedElapsedMs);value.put("expires_elapsed_ms",expiresElapsedMs);
            value.put("business_observation_allowed",false);value.put("permission_input_allowed",false);
            value.put("serialized_evidence_is_authority",false);return Collections.unmodifiableMap(value);
        }
    }
    private RetirementFirstClaim retirementFirstClaim;
    /** In-memory cleanup capability minted only after the original two complete
     * Binder/ATM samples. It has no decoder and is never reconstructed from IDs. */
    static final class RetirementFirstClaim {
        private final ProfileOwnedTask owner;
        private final BackgroundOwnedSingleTask.Task root,leaf;
        private RetirementFirstClaim(ProfileOwnedTask owner){
            this.owner=owner;root=owner.root;leaf=owner.leaf;
        }
        void require(PublicRecentHistory history,ProfileInstallation target,
                BackgroundOwnedSingleTask.Task root,BackgroundOwnedSingleTask.Task leaf,int display)throws Exception{
            need(Thread.holdsLock(owner)&&owner.retirementFirstClaim==this&&owner.publicHistory==history
                    &&owner.retiring&&owner.prepared&&owner.dispatchMarked&&owner.startAccepted&&!owner.cleanupKnown
                    &&owner.target.same(target)&&owner.display==display
                    &&sameTask(this.root,root)&&this.root.uid==root.uid
                    &&sameTask(this.leaf,leaf)&&this.leaf.uid==leaf.uid
                    &&sameTask(this.root,owner.root)&&sameTask(this.leaf,owner.leaf),
                    "PROFILE_RETIRE_FIRST_CLAIM_OWNER_CHANGED");
        }
    }
    /** A failed post-dispatch launch may reach retirement before observe() binds
     * its child. Retain that child's real capability before the scoped WM read.
     * This read-only claim neither admits business work nor skips any cleanup
     * policy/recents/physical gate below. Permission tops keep their typed path. */
    private void retainUnobservedLeafForRetirement(long deadline)throws Exception{
        if(publicHistory==null||!prepared||!dispatchMarked||!startAccepted)return;
        if(leaf!=null&&publicHistory.retainedOwnershipRecorded(target,root,leaf,display))return;
        final long began=platform.now();
        need(retiring&&root!=null&&began>=0&&began<deadline,"PROFILE_RETIRE_FIRST_CLAIM_DEADLINE");
        List<BackgroundOwnedSingleTask.Task> firstRoots=checked(platform.roots());
        if(firstRoots.isEmpty())return;
        need(firstRoots.size()==1,"PROFILE_RETIRE_FIRST_CLAIM_ROOT_NOT_UNIQUE");
        BackgroundOwnedSingleTask.Task firstRoot=firstRoots.get(0);requireRootIdentity(firstRoot);
        List<BackgroundOwnedSingleTask.Task> firstChildren=checked(platform.children(root.token));
        need(firstChildren.size()<=1,"PROFILE_FOREIGN_CHILD_TASK");
        if(firstChildren.isEmpty())return;
        BackgroundOwnedSingleTask.Task first=firstChildren.get(0);
        if(ProfilePermissionTransient.COMPONENT.equals(firstRoot.top)
                ||ProfilePermissionTransient.COMPONENT.equals(first.top))return;
        requireRoot(firstRoot,true);
        ProfileTaskPolicy.Snapshot before=platform.retirementOwnershipSnapshot();
        requireLeaf(first,before);
        actual(false);
        ProfileTaskPolicy.Snapshot after=platform.retirementOwnershipSnapshot();
        List<BackgroundOwnedSingleTask.Task> lastRoots=checked(platform.roots());
        need(lastRoots.size()==1,"PROFILE_RETIRE_FIRST_CLAIM_ROOT_CHANGED");
        BackgroundOwnedSingleTask.Task lastRoot=lastRoots.get(0);requireRoot(lastRoot,true);
        List<BackgroundOwnedSingleTask.Task> lastChildren=checked(platform.children(root.token));
        need(lastChildren.size()==1,"PROFILE_RETIRE_FIRST_CLAIM_CHILD_CHANGED");
        BackgroundOwnedSingleTask.Task last=lastChildren.get(0);
        need(sameTask(first,last)&&first.uid==last.uid,"PROFILE_RETIRE_FIRST_CLAIM_CHILD_CHANGED");
        requireLeaf(last,after);
        long finished=platform.now();
        need(finished>=began&&finished<deadline&&finished-began<1500,"PROFILE_RETIRE_FIRST_CLAIM_DEADLINE");
        // Both first-claim validations still require the original launch cookie,
        // full target UID, every target component and complete ATM membership.
        if(leaf==null){leaf=last;leafTokenId=UUID.randomUUID().toString();}
        else need(sameTask(leaf,last)&&leaf.uid==last.uid,"PROFILE_RETIRE_FIRST_CLAIM_CHILD_CHANGED");
        retirementFirstClaim=new RetirementFirstClaim(this);
        Map<String,Object> detail=new LinkedHashMap<String,Object>(lastLeafValidation);
        detail.put("retirement_only",true);detail.put("business_observation_allowed",false);
        detail.put("bound_before_scoped_policy_read",true);
        detail.put("claim_started_elapsed_ms",began);detail.put("claim_finished_elapsed_ms",finished);
        lastLeafValidation=Collections.unmodifiableMap(detail);
    }
    private static final class InitialRetirementRead {
        final ProfileTaskPolicy.Snapshot global;final boolean rootPresent,leafPresent;
        private InitialRetirementRead(ProfileTaskPolicy.Snapshot global,boolean rootPresent,boolean leafPresent){
            this.global=global;this.rootPresent=rootPresent;this.leafPresent=leafPresent;
        }
    }
    private void requireNormalPermissionReplacementPair(BackgroundOwnedSingleTask.Task root,
            BackgroundOwnedSingleTask.Task leaf)throws Exception{
        NormalPermissionRetirementRead read=normalPermissionRetirementRead;
        if(read!=null)read.requireReplacementPair(this,root,leaf);
    }
    /** Complete read-only census; all deletion calls remain in retire(). */
    private InitialRetirementRead initialRetirementRead()throws Exception{
        ProfileTaskPolicy.Snapshot global=normalCleanupRead(NormalReadStage.SCOPED_SNAPSHOT_BEFORE_RECENTS,
                ()->platform.snapshot());personalAudit=global.personalAudit(target,personal);
        List<BackgroundOwnedSingleTask.Task> roots=normalCleanupRead(NormalReadStage.OWNED_ROOTS,
                ()->checked(platform.roots()));
        if(!roots.isEmpty()){
            need(roots.size()==1,"PROFILE_FOREIGN_ROOT_ON_DISPLAY");
            BackgroundOwnedSingleTask.Task currentRoot=roots.get(0);
            if(ProfilePermissionTransient.COMPONENT.equals(currentRoot.top))requireRootIdentity(currentRoot);
            else requireRoot(currentRoot,true);
            List<BackgroundOwnedSingleTask.Task> children=normalCleanupRead(NormalReadStage.OWNED_CHILDREN,
                    ()->checked(platform.children(root.token)));
            need(children.size()<=1,"PROFILE_FOREIGN_CHILD_TASK");
            requireNormalPermissionReplacementPair(currentRoot,children.isEmpty()?null:children.get(0));
            if(!children.isEmpty()){
                BackgroundOwnedSingleTask.Task candidate=children.get(0);
                ProfilePermissionTransient.Proof permission=permissionForOwnedPair(currentRoot,candidate,global);
                if(permission==null){requireRoot(currentRoot,true);requireLeaf(candidate,global);}
                if(leaf==null){leaf=candidate;leafTokenId=UUID.randomUUID().toString();}
                else need(sameTask(leaf,candidate),"PROFILE_LEAF_TOKEN_CHANGED");
                global.requireOnlyOwned(target,display,root.id,leaf.id);
                requireRecentOnlyOwned(normalCleanupRead(NormalReadStage.RECENTS_AND_DETACHED_CHECK,
                        ()->readRecents(currentRoot,candidate,global,permission)),leaf.id);
                if(permission!=null)permission.requireMatches(target,currentRoot,candidate,platform.now());
                if(normalCleanupPhase!=null)normalCleanupRead(NormalReadStage.FINAL_ROOT_PAIR,
                        ()->{normalCleanupFinalPair(true);return null;});
                return new InitialRetirementRead(global,true,true);
            }
            requireRoot(currentRoot,true);global.requireDedicatedEmpty(target);
            if(leaf!=null)need(!global.allIds.contains(leaf.id)&&!recentIds(readRecents()).contains(leaf.id),
                    "PROFILE_DETACHED_RECENT_LEAF_UNRESOLVED");
            return new InitialRetirementRead(global,true,false);
        }
        requireNormalPermissionReplacementPair(null,null);
        return new InitialRetirementRead(global,false,false);
    }
    private InitialRetirementRead initialRetirementReadWithReplacement()throws Exception{
        CleanupPhase phase=normalCleanupPhase;
        if(phase==null||!phase.generalAppLease)return initialRetirementRead();
        need(normalPermissionRetirementRead==null,"PROFILE_NORMAL_PERMISSION_READ_REENTRANT");
        NormalPermissionRetirementRead first=new NormalPermissionRetirementRead(this,phase,null);
        normalPermissionRetirementRead=first;
        try{
            try{return initialRetirementRead();}
            catch(ProfilePermissionTransient.ReadChanged changed){
                ProfilePermissionTransient.ReadChanged after=phase.replacePermissionRead(this,first,changed);
                if(after==null)throw changed;
                // Same original deadline and one shared budget. No partial old
                // graph/history/permission result survives this new complete read.
                beginNormalRead();
                normalCleanupRead(NormalReadStage.INSTALLATION_RECHECK,()->{actual(false);return null;});
                normalPermissionRetirementRead=new NormalPermissionRetirementRead(this,phase,after);
                return initialRetirementRead(); // a second change is never caught here
            }
        }finally{normalPermissionRetirementRead=null;}
    }
    public synchronized void retire(long deadline)throws Exception{
        need(!retiring,"PROFILE_RETIRE_ALREADY_ATTEMPTED");retiring=true;ordinaryRetireDeadline=deadline;
        try{
            if(normalCleanupPhase!=null)need(deadline==normalCleanupPhase.originalDeadline,"PROFILE_NORMAL_CLEANUP_DEADLINE_BINDING");
            beginNormalRead();actual(false);
            if(!rootAttempted){
                platform.snapshot().requireDedicatedEmpty(target);requireRecentEmpty(readRecents());
                need(checked(platform.roots()).isEmpty(),"PROFILE_FOREIGN_ROOT_ON_DISPLAY");
                requireNormalFresh();liveAbsent=true;recentsAbsent=true;cleanupKnown=true;return;
            }
            need(root!=null,"PROFILE_ROOT_CREATE_UNRESOLVED");
            retainUnobservedLeafForRetirement(deadline);
            retireReturnedBackRecent(deadline);
            // The retirement-only capability read is complete. Start the next
            // entire scoped census before any raw facts used for an effect.
            if(normalCleanupPhase==null)beginNormalRead();
            InitialRetirementRead initial=initialRetirementReadWithReplacement();
            ProfileTaskPolicy.Snapshot global=initial.global;
            if(initial.rootPresent){
                if(initial.leafPresent){
                    // Retained real WindowContainerToken only. No removal by arbitrary task ID.
                    if(normalCleanupPhase==null){
                        requireNormalFresh();
                        if(publicHistory!=null){
                            need(returnedLeafRetirementRead==null,"PROFILE_RETURNED_LEAF_CALL_REPLAY_OR_LATE");
                            returnedLeafRetirementRead=new ReturnedLeafRetirementRead(this,deadline);
                            returnedLeafRetirementRead.entered(this);
                        }
                        leafRemoveAttempted=true;
                        if(publicHistory==null)platform.removeLeaf(leaf.token);
                        else platform.removeLeaf(leaf.token,()->requireNormalFresh());
                        leafRemoved=true;
                        if(returnedLeafRetirementRead!=null)returnedLeafRetirementRead.returned(this);
                    }
                    else{
                        need(!leafRemoveAttempted,"PROFILE_NORMAL_CLEANUP_LEAF_REPLAY");
                        leafRemoveAttempted=true;platform.removeLeaf(leaf.token,()->normalCleanupPhase.claimLeaf(this));
                        leafRemoved=true;normalCleanupPhase.returnedLeaf(this);
                    }
                }
                if(normalCleanupPhase==null)requireNormalFresh();
                while(platform.now()<retirementReadDeadline(deadline)){
                    try{
                    beginNormalRead();
                    if(returnedLeafRetirementRead!=null)returnedLeafRetirementRead.beginRead(this);
                    normalCleanupRead(NormalReadStage.INSTALLATION_RECHECK,()->{actual(false);return null;});
                    // Normal public cleanup records complete history before the final live census.
                    // A waiting live leaf must retain a freshly validated owner pair.
                    // The unchanged final live pair and effect guard still fence root deletion.
                    ProfileTaskPolicy.Recents normalRecent;
                    try{
                        normalRecent=null;
                        if(normalCleanupPhase!=null&&publicHistory!=null){
                            ProfileTaskPolicy.Snapshot beforeRecent=normalCleanupRead(
                                    NormalReadStage.SCOPED_SNAPSHOT_BEFORE_RECENTS,()->platform.snapshot());
                            normalRecent=normalCleanupRead(NormalReadStage.RECENTS_AND_DETACHED_CHECK,
                                    ()->readRetirementRecents(beforeRecent));
                        }
                    }catch(ReturnedEmptyLeafPending pending){
                        // No recents/history sample or effect survives this transitional TaskInfo.
                        // Only the original phase deadline permits another complete read.
                        requireNormalFresh();platform.pause();continue;
                    }
                    ProfileTaskPolicy.Snapshot current=normalCleanupRead(
                            NormalReadStage.SCOPED_SNAPSHOT_AFTER_RECENTS,()->platform.snapshot());
                    personalAudit=current.personalAudit(target,personal);
                    boolean liveLeafGone=leaf==null||!current.allIds.contains(leaf.id);
                    List<BackgroundOwnedSingleTask.Task> sampledRoots=null,sampledChildren=null;
                    if(publicHistory!=null&&liveLeafGone){
                        // Keep actual retained root/children from the same bounded interval.
                        // Without a normal phase, the original history-last ordering remains.
                        sampledRoots=normalCleanupRead(NormalReadStage.OWNED_ROOTS,()->checked(platform.roots()));
                        if(sampledRoots.size()==1){
                            requireRootIdentity(sampledRoots.get(0));
                            sampledChildren=normalCleanupRead(NormalReadStage.OWNED_CHILDREN,()->checked(platform.children(root.token)));
                        }
                    }
                    ProfileTaskPolicy.Recents recent;
                    try{recent=normalRecent==null?readRetirementRecents(current):normalRecent;}
                    catch(ReturnedEmptyLeafPending pending){
                        // Non-normal cleanup keeps its original history-last order.
                        // No mixed raw/history/census escapes into root deletion.
                        need(returnedLeafRetirementRead!=null,"PROFILE_RETURNED_LEAF_READ_REQUIRES_ACTUAL_RETURN");
                        returnedLeafRetirementRead.requireReturnedRead(this);platform.pause();continue;
                    }
                    recentsAfterSha=recent.sha256;
                    requireRecentOnlyOwned(recent,leaf==null?-1:leaf.id);requireNormalFresh();
                    if(returnedLeafRetirementRead!=null)returnedLeafRetirementRead.requireFresh(this);
                    boolean noLeaf=(leaf==null||(!current.allIds.contains(leaf.id)&&!recentIds(recent).contains(leaf.id)));
                    if(noLeaf){
                        current.requireDedicatedEmpty(target);requireRecentEmpty(recent);
                        List<BackgroundOwnedSingleTask.Task> currentRoots=sampledRoots==null?checked(platform.roots()):sampledRoots;
                        need(currentRoots.size()==1,"PROFILE_ROOT_CHANGED_DURING_RETIRE");requireRoot(currentRoots.get(0),false);
                        List<BackgroundOwnedSingleTask.Task> currentChildren=sampledChildren==null
                                ?checked(platform.children(root.token)):sampledChildren;
                        need(currentChildren.isEmpty(),"PROFILE_ROOT_CHILDREN_REMAIN");
                        if(normalCleanupPhase==null){
                            if(returnedLeafRetirementRead!=null)returnedLeafRetirementRead.requireFresh(this);
                            requireNormalFresh();rootDeleteAttempted=true;
                            boolean removed=publicHistory==null?platform.deleteRoot(root.token)
                                    :platform.deleteRoot(root.token,()->requireNormalFresh());
                            need(removed,"PROFILE_ROOT_DELETE_NOT_ACCEPTED");rootRemoved=true;
                        }else{
                            normalCleanupRead(NormalReadStage.FINAL_ROOT_PAIR,()->{normalCleanupFinalPair(false);return null;});
                            need(!rootDeleteAttempted,"PROFILE_NORMAL_CLEANUP_ROOT_REPLAY");
                            rootDeleteAttempted=true;
                            need(platform.deleteRoot(root.token,()->normalCleanupPhase.claimRoot(this)),"PROFILE_ROOT_DELETE_NOT_ACCEPTED");
                            rootRemoved=true;normalCleanupPhase.returnedRoot(this);
                        }
                        break;
                    }
                    // Any unrelated profile leaf or task on this display vetoes further cleanup.
                    current.requireOnlyOwned(target,display,root.id,liveLeafGone?-1:leaf.id);
                    platform.pause();
                    }catch(ProfileTaskPolicy.Refusal refused){
                        // Only this General phase's first typed rejection of a
                        // still effect-free sample may discard the whole
                        // local sample; the next iteration re-reads every source.
                        if(normalCleanupPhase==null||!normalCleanupPhase.replaceStaleRead(this,refused))throw refused;
                        platform.pause();
                    }
                }
                need(rootRemoved,"PROFILE_LEAF_RETIRE_NOT_CONFIRMED");
            }else{
                need(!global.allIds.contains(root.id),"PROFILE_ROOT_MOVED_OUTSIDE_DISPLAY");
                if(leaf!=null)need(!global.allIds.contains(leaf.id),"PROFILE_LEAF_MOVED_OUTSIDE_DISPLAY");
                if(normalCleanupPhase==null)requireNormalFresh();
            }
            while(platform.now()<retirementReadDeadline(deadline)){
                beginNormalRead();boolean gone=normalCleanupRead(NormalReadStage.TASK_ABSENCE,()->absent());requireNormalFresh();
                if(gone)return;platform.pause();
            }
            need(false,"PROFILE_RETIRE_ABSENCE_UNCONFIRMED");
        }catch(Exception error){
            if(normalCleanupPhase!=null){normalCleanupPhase.failedRead(this,error);normalCleanupPhase.fail();}
            if(returnedLeafRetirementRead!=null){
                returnedLeafRetirementRead.failureCode=error instanceof ProfileTaskPolicy.Refusal
                        ?"PROFILE_POLICY_REFUSAL":"OTHER_RETIREMENT_EXCEPTION";
                String type=error.getClass().getName();
                returnedLeafRetirementRead.failureClass=type.length()<=160?type:"OTHER_EXCEPTION_CLASS";
            }
            identityUnknown=true;
            if(error.getMessage()!=null&&error.getMessage().contains("FOREIGN"))foreignTasks=true;
            throw error;
        }
    }
    public synchronized boolean absent()throws Exception{
        if(identityUnknown||!retiring)return false;
        if(normalCleanupPhase==null)beginNormalRead();
        actual(false);ProfileTaskPolicy.Snapshot global=platform.snapshot();personalAudit=global.personalAudit(target,personal);
        ProfileTaskPolicy.Recents recent=readRecents();recentsAfterSha=recent.sha256;
        global.requireDedicatedEmpty(target);requireRecentEmpty(recent);
        List<BackgroundOwnedSingleTask.Task> remaining=checked(platform.roots());
        if(!remaining.isEmpty()){
            need(rootRemoved&&remaining.size()==1,"PROFILE_FOREIGN_ROOT_ON_DISPLAY");
            requireRoot(remaining.get(0),false);
            need(checked(platform.children(root.token)).isEmpty(),"PROFILE_FOREIGN_CHILD_TASK");
            if(normalCleanupPhase==null)requireNormalFresh();return false;
        }
        if(normalCleanupPhase==null)requireNormalFresh();
        liveAbsent=(root==null||!global.allIds.contains(root.id))&&(leaf==null||!global.allIds.contains(leaf.id));
        recentsAbsent=(root==null||!recentIds(recent).contains(root.id))&&(leaf==null||!recentIds(recent).contains(leaf.id));
        cleanupKnown=liveAbsent&&recentsAbsent&&(!dispatchMarked||leaf!=null);
        return cleanupKnown;
    }
    /** Owned by this broker only; the callback has no task launch, remove or input operation. */
    interface RetiredDisplay {
        default void beginFreshSample(long started,long deadline)throws Exception{}
        void requireState(boolean beforeRelease)throws Exception;
        default void requireState(boolean beforeRelease,RetainedPhysicalRead read)throws Exception{
            need(read==null||read.owned==null,"PROFILE_RETAINED_PHYSICAL_OWNED_READ_UNAVAILABLE");
            requireState(beforeRelease);
        }
        /** Diagnostic only; never authorizes a task or display effect. */
        default boolean physicalPresentationChanged(){return false;}
        void awaitAbsent()throws Exception;
        void releaseOriginalHandle()throws Exception;
        default void releaseOriginalHandle(long observedStarted,long deadline)throws Exception{releaseOriginalHandle();}
    }
    /** The exact complete recents observation already checked by this retired
     * owner and its fresh cleanup history. Only the synchronous physical audit
     * may claim it, on this thread and inside the original census deadline.
     * It carries no launch/removal/retry capability and cannot be serialized. */
    /** This observer exists only inside this live owner's retirement interval.
     * Neither a dump token nor these serialized facts can construct it. It
     * permits a full read of one process-bearing detached Recent, never input. */
    static final class DetachedRecentRead implements AutoCloseable {
        private final ProfileOwnedTask owner;
        final ProfileInstallation target;
        final String raw;
        final long started,deadline;
        final RetainedRecentIdentity original;
        final boolean present,retained,backDeparture,processless;
        final Thread thread=Thread.currentThread();
        private boolean active=true,physicalComplete;
        private final DetachedRecentRead anchor;
        private final ProfileTaskAffinity affinity;
        private String stableSelected,processRecordToken;
        private int permissionPid=-1;
        private OwnedDetachedRecentScope scope;
        private OwnedBackRecentScope backScope;
        private OwnedProcesslessRecentScope processlessScope;
        private PublicProfileRecentHistory.DetachedObservation observation;
        private List<List<?>> outside;
        private DetachedRecentRead(ProfileOwnedTask owner,String raw,long started,long deadline,
                boolean present,DetachedRecentRead anchor,ProfileTaskPolicy.Snapshot live,boolean processless)throws Exception{
            need(owner!=null&&owner.detachedRecentRead==null&&raw!=null,"OWNED_RECENT_READ_OVERLAP");
            if(processless)owner.requireProcesslessRetainedOwner();else owner.requireDetachedOwner();
            this.owner=owner;this.target=owner.target;this.raw=raw;this.started=started;this.deadline=deadline;
            this.present=present;this.retained=owner.identityUnknown;this.anchor=anchor;this.processless=processless;
            this.backDeparture=owner.returnedBackCleanupDomain();
            need(!processless||retained&&!backDeparture,"PROCESSLESS_RECENT_READ_DOMAIN");
            need(live!=null,"OWNED_RECENT_AFFINITY_CURRENT_READ");affinity=live.launchAffinity(target);
            if(anchor!=null)need(affinity==null?anchor.affinity==null:affinity.same(anchor.affinity),
                    "OWNED_RECENT_AFFINITY_CHANGED");
            if(anchor==null){
                need(present&&!owner.detachedRecentEffectAttempted,"OWNED_RECENT_EFFECT_REPLAY");
                RetainedRecentIdentity recorded=backDeparture?owner.generalBackDeparture.original:
                        owner.publicHistory.originalOwnedDetachedIdentity(target,owner.root,owner.leaf,owner.display);
                need(recorded!=null&&!recorded.preservesTargetHistory(),"OWNED_RECENT_ORIGINAL_DUMP_IDENTITY");
                original=processless?recorded.withCurrentAffinity(live):recorded;
            }else{
                need(anchor.owner==owner&&anchor.retained==retained&&anchor.backDeparture==backDeparture&&anchor.processless==processless&&!present
                        &&owner.detachedRecentPermit!=null&&owner.detachedRecentPermit.accepted,
                        "OWNED_RECENT_ABSENCE_READ_UNBOUND");
                original=anchor.original;stableSelected=anchor.stableSelected;
                processRecordToken=anchor.processRecordToken;permissionPid=anchor.permissionPid;
            }
            owner.detachedRecentRead=this;
            try{requireCurrent(target,owner.platform.now());}
            catch(Exception failure){close();throw failure;}
        }
        void requireCurrent(ProfileInstallation expected,long now)throws Exception{
            need(active&&owner.detachedRecentRead==this&&thread==Thread.currentThread()
                    &&target.same(expected)&&now>=started&&now<deadline&&now-started<1500,
                    "OWNED_RECENT_READ_STALE_OR_RETIRED");
            if(processless)owner.requireProcesslessRetainedOwner();else owner.requireDetachedOwner();
            need(retained==owner.identityUnknown,"OWNED_RECENT_READ_DOMAIN_CHANGED");
            if(retained)need(owner.retainedCleanupClaimed&&!owner.retainedEmptyDisplayClaimed,
                    "OWNED_RECENT_RETAINED_INTERVAL_UNBOUND");
            else{
                owner.requireNormalFresh();
                if(owner.returnedLeafRetirementRead!=null)owner.returnedLeafRetirementRead.requireFresh(owner);
                need(deadline<=owner.retirementReadDeadline(owner.ordinaryRetireDeadline),
                        "OWNED_RECENT_ORIGINAL_RETIRE_DEADLINE");
            }
        }
        boolean selects(int id){return id==original.leaf;}
        void requireRecord(PublicOwnGroupPhysicalFence.RecentRecord row)throws Exception{
            requireCurrent(target,owner.platform.now());
            need(present&&row!=null&&row.task==original.leaf&&row.root==original.leaf
                    &&row.user==target.profile.userId&&row.uid==target.fullUid&&row.display==owner.display
                    &&original.token.equals(row.token)&&target.component.equals(row.base)
                    &&target.component.equals(row.activity)&&"18000000".equals(row.flags)
                    &&"[]".equals(row.activityRecords)&&!row.visible&&!row.hasTask,
                    "OWNED_RECENT_COMPLETE_ROW_IDENTITY");
            need(ProfileTaskAffinity.owned(affinity,target,row.base,row.affinity)
                    &&row.affinity.equals(one("^    affinity=([^\\r\\n]+)$",row.rawBody)),
                    "OWNED_RECENT_AFFINITY");
            need("1".equals(one("^    autoRemoveRecents=(?:true|false) isPersistable=(?:true|false) activityType=([0-9]+)$",row.rawBody))
                    &&"false".equals(one("^    hasChildPipActivity=(true|false)$",row.rawBody))
                    &&"false".equals(one("^    isPerceptible=(true|false)$",row.rawBody)),
                    "OWNED_RECENT_NOT_EMPTY_DETACHED");
            if(processless){
                original.requireRecord(row);
                need(!java.util.regex.Pattern.compile("(?m)^\\s*mRootProcess\\s*=").matcher(row.rawBody).find(),
                        "PROCESSLESS_RECENT_ROOT_PROCESS_PRESENT");
                String stable=row.label+"\n"+row.rawBody.replaceAll(
                        "(?m)^(    lastActiveTime=[0-9]+) \\(inactive for [0-9]+s\\)$","$1 (inactive for 0s)");
                String digest=ProfileIdentity.sha(stable);
                need(stableSelected==null||stableSelected.equals(digest),"PROCESSLESS_RECENT_SELECTED_CHANGED");
                stableSelected=digest;return;
            }
            String process=one("^    mRootProcess=(ProcessRecord\\{[^{}\\r\\n]+\\})$",row.rawBody);
            String referencedName=backDeparture?target.packageName:ProfilePermissionTransient.PACKAGE;
            String referencedUser=backDeparture?"u"+target.profile.userId+"a"+(target.fullUid%100000-10000):"u10a335";
            java.util.regex.Matcher match=java.util.regex.Pattern.compile(
                    "ProcessRecord\\{([0-9a-f]{1,32}) ([0-9]+):"
                    +java.util.regex.Pattern.quote(referencedName)+"/"
                    +java.util.regex.Pattern.quote(referencedUser)+"\\}").matcher(process);
            need(match.matches(),backDeparture?"OWNED_BACK_TARGET_REFERENCE_UNKNOWN":"OWNED_RECENT_PERMISSION_REFERENCE_UNKNOWN");
            int pid=OwnedDetachedRecentScope.number(match.group(2));
            String stable=row.label+"\n"+row.rawBody.replaceAll(
                    "(?m)^(    lastActiveTime=[0-9]+) \\(inactive for [0-9]+s\\)$","$1 (inactive for 0s)");
            String digest=ProfileIdentity.sha(stable);
            if(stableSelected!=null)need(stableSelected.equals(digest)&&permissionPid==pid
                    &&processRecordToken.equals(match.group(1)),"OWNED_RECENT_SELECTED_RECORD_CHANGED");
            stableSelected=digest;permissionPid=pid;processRecordToken=match.group(1);
        }
        void requireCensus(PublicOwnGroupPhysicalFence.RecentCensus census)throws Exception{
            requireCurrent(target,owner.platform.now());
            need(census!=null&&!census.allIds.contains(original.root)
                    &&!census.hiddenLabels.containsKey(original.leaf),"OWNED_RECENT_HIDDEN_OR_ROOT_RECORD");
            PublicOwnGroupPhysicalFence.RecentRecord row=census.records.get(original.leaf);
            if(present)requireRecord(row);
            else need(row==null&&!census.allIds.contains(original.leaf),"OWNED_RECENT_NOT_ABSENT");
            for(PublicOwnGroupPhysicalFence.RecentRecord other:census.records.values())if(other.task!=original.leaf){
                need(other.display!=owner.display&&other.root!=original.root&&other.root!=original.leaf
                        &&!original.token.equals(other.token),"OWNED_RECENT_OTHER_OWNED_LOCATION");
                need(other.user!=target.profile.userId
                        ||other.uid!=target.fullUid&&!targetComponent(other.base)&&!targetComponent(other.activity),
                        "OWNED_RECENT_OTHER_TARGET_RECENT");
            }
        }
        private boolean targetComponent(String component){return component!=null&&component.startsWith(target.packageName+"/");}
        void requireNoAttached(Set<Integer> current)throws Exception{
            requireCurrent(target,owner.platform.now());
            need(current!=null&&!current.contains(original.leaf),"OWNED_RECENT_STILL_ATTACHED");
        }
        void physicalAudited()throws Exception{
            requireCurrent(target,owner.platform.now());need(!physicalComplete,"OWNED_RECENT_PHYSICAL_READ_REPLAY");
            physicalComplete=true;
        }
        int permissionPid()throws Exception{
            requireCurrent(target,owner.platform.now());need(permissionPid>0&&processRecordToken!=null,"OWNED_RECENT_PERMISSION_PID_UNBOUND");
            return permissionPid;
        }
        String permissionToken()throws Exception{permissionPid();return processRecordToken;}
        OwnedBackRecentScope checkedBackScope(OwnedBackRecentScope.Raw raw,String boot,long now)throws Exception{
            requireCurrent(target,now);need(backDeparture,"OWNED_BACK_READ_DOMAIN");
            return OwnedBackRecentScope.verify(target,boot,permissionPid(),permissionToken(),original.leaf,raw,
                    started,now,deadline,present,anchor==null?null:anchor.backScope);
        }
        void bindProcesslessScope(OwnedProcesslessRecentScope actual)throws Exception{
            requireCurrent(target,owner.platform.now());
            need(processless&&!backDeparture&&processlessScope==null&&scope==null&&backScope==null&&actual!=null
                    &&actual.targetSha256.equals(target.sha256)&&actual.user==target.profile.userId&&actual.fullUid==target.fullUid
                    &&actual.started==started&&actual.deadline==deadline,"PROCESSLESS_RECENT_SCOPE_BINDING");
            if(anchor!=null)need(anchor.processlessScope!=null&&anchor.processlessScope.boot.equals(actual.boot),
                    "PROCESSLESS_RECENT_SCOPE_BOOT_CHANGED");
            processlessScope=actual;
        }
        void bindBackScope(OwnedBackRecentScope actual)throws Exception{
            requireCurrent(target,owner.platform.now());
            need(backDeparture&&!processless&&processlessScope==null&&backScope==null&&scope==null&&actual!=null&&actual.targetSha256.equals(target.sha256)
                    &&actual.started==started&&actual.deadline==deadline&&actual.pid==permissionPid()
                    &&actual.processRecordToken.equals(processRecordToken),"OWNED_BACK_SCOPE_BINDING");
            backScope=actual;
        }
        void bindScope(OwnedDetachedRecentScope actual)throws Exception{
            requireCurrent(target,owner.platform.now());
            need(!backDeparture&&!processless&&processlessScope==null&&scope==null&&backScope==null&&actual!=null&&actual.targetSha256.equals(target.sha256)
                    &&actual.started==started&&actual.deadline==deadline&&actual.permission.pid==permissionPid()
                    &&actual.processRecordToken.equals(processRecordToken),"OWNED_RECENT_SCOPE_READ_BINDING");
            if(anchor!=null)anchor.scope.requireSamePermission(actual);scope=actual;
        }
        void requireComplete()throws Exception{
            requireCurrent(target,owner.platform.now());
            need((processless?processlessScope!=null&&scope==null&&backScope==null:
                    processlessScope==null&&(backDeparture?backScope!=null&&scope==null:scope!=null&&backScope==null))
                    &&observation!=null&&outside!=null&&physicalComplete,"OWNED_RECENT_COMPLETE_SAMPLE_REQUIRED");
        }
        Map<String,Object> evidence()throws Exception{
            requireComplete();Map<String,Object> out=new LinkedHashMap<String,Object>();
            out.put("schema",processless?"hepta.owned-processless-recent-observation.v1":"hepta.owned-detached-recent-observation.v1");
            out.put("started_elapsed_ms",started);out.put("finished_elapsed_ms",owner.platform.now());
            out.put("deadline_elapsed_ms",deadline);out.put("raw_recents_sha256",ProfileIdentity.sha(raw));
            out.put("selected_recent_present",present);out.put("selected_stable_sha256",stableSelected);
            out.put("complete_physical_audit",true);out.put("owned_leaf_live_absent",true);
            out.put("original_empty_root_preserved",true);out.put("protected_history_sha256",observation.protectedSha256());
            out.put("scope",processless?processlessScope.evidence():backDeparture?backScope.evidence():scope.evidence());out.put("serialized_observation_grants_removal",false);
            return Collections.unmodifiableMap(out);
        }
        private static String one(String regex,String raw)throws Exception{
            java.util.regex.Matcher m=java.util.regex.Pattern.compile(regex,java.util.regex.Pattern.MULTILINE).matcher(raw);
            need(m.find(),"OWNED_RECENT_FIELD_MISSING");String value=m.group(1);
            need(!m.find(),"OWNED_RECENT_FIELD_DUPLICATE");return value;
        }
        @Override public void close(){
            if(thread!=Thread.currentThread())throw new IllegalStateException("OWNED_RECENT_READ_THREAD");
            active=false;if(owner.detachedRecentRead==this)owner.detachedRecentRead=null;
        }
    }
    /** The normal IATM adapter accepts this object, never a caller-selected int.
     * Construction and the single claim remain private to the original owner. */
    static final class DetachedRecentPermit {
        private final ProfileOwnedTask owner;
        private final DetachedRecentRead read;
        private long entered=-1,returned=-1;
        private boolean accepted;
        private DetachedRecentPermit(ProfileOwnedTask owner,DetachedRecentRead read)throws Exception{
            need(owner.detachedRecentPermit==null&&read.owner==owner&&read.present,"OWNED_RECENT_PERMIT_SCOPE");
            read.requireComplete();this.owner=owner;this.read=read;
        }
        int claim(Platform actual)throws Exception{
            need(actual==owner.platform&&owner.detachedRecentPermit==this&&!owner.detachedRecentEffectAttempted
                    &&entered<0&&returned<0,"OWNED_RECENT_EFFECT_REPLAY_OR_OWNER");
            read.requireComplete();owner.detachedFinalPair(read);
            entered=owner.platform.now();read.requireCurrent(owner.target,entered);
            owner.detachedRecentEffectAttempted=true;return owner.leaf.id;
        }
        void returned(Platform actual,boolean result)throws Exception{
            need(actual==owner.platform&&owner.detachedRecentPermit==this&&owner.detachedRecentEffectAttempted
                    &&entered>=0&&returned<0,"OWNED_RECENT_RETURN_UNBOUND");
            returned=owner.platform.now();accepted=result;
            need(returned>=entered&&returned<read.deadline&&returned-read.started<1500,"OWNED_RECENT_RETURN_LATE");
            need(result,"OWNED_RECENT_REMOVE_NOT_ACCEPTED");
        }
    }
    private void requireDetachedOwner()throws Exception{
        if(returnedBackCleanupDomain()){requireReturnedBackCleanup();return;}
        need(target instanceof ProfileTarget&&ProfileTarget.CTRIP.equals(target.packageName)&&target.profile.userId==10
                &&target.profile.parentUserId==0&&publicHistory!=null&&prepared&&dispatchMarked&&startAccepted&&retiring
                &&root!=null&&leaf!=null&&root.token!=null&&leaf.token!=null&&!Objects.equals(root.token,leaf.token)
                &&root.id!=leaf.id&&!beforeIds.contains(root.id)&&!beforeIds.contains(leaf.id)
                &&root.cookies.contains(rootCookie)&&leaf.cookies.contains(launchCookie)
                &&leaf.parent==root.id&&leaf.user==target.profile.userId&&leaf.uid==target.fullUid
                &&root.display==display&&leaf.display==display&&display>1&&!rootDeleteAttempted
                &&leafRemoveAttempted&&(leafRemoved||retainedLeafRemovalReturnedAt>=0),
                "OWNED_RECENT_ORIGINAL_OWNER_UNAVAILABLE");
        need(returnedLeafRetirementRead!=null&&returnedLeafRetirementRead.returned>=0
                ||normalCleanupPhase!=null&&normalCleanupPhase.leafReturned>=0
                ||retainedLeafRemovalReturnedAt>=0,"OWNED_RECENT_ORIGINAL_LEAF_RETURN_UNPROVEN");
        if(identityUnknown)need(retainedCleanupClaimed&&!retainedEmptyDisplayClaimed,"OWNED_RECENT_RETAINED_INTERVAL_UNBOUND");
    }
    /** Separate retained-only admission. The old returned-leaf and Back gates
     * above remain unchanged; no missing leaf return is manufactured here. */
    private void requireProcesslessRetainedOwner()throws Exception{
        need(target instanceof ProfileTarget&&ProfileTarget.CTRIP.equals(target.packageName)&&target.profile.userId==10
                &&target.profile.parentUserId==0&&publicHistory!=null&&prepared&&dispatchMarked&&startAccepted&&retiring
                &&identityUnknown&&!cleanupKnown&&!foreignTasks&&retainedCleanupClaimed&&!retainedEmptyDisplayClaimed
                &&!retainedReleaseChecked&&root!=null&&leaf!=null&&root.token!=null&&leaf.token!=null
                &&!Objects.equals(root.token,leaf.token)&&root.id!=leaf.id&&!beforeIds.contains(root.id)&&!beforeIds.contains(leaf.id)
                &&root.user==0&&root.parent==-1&&root.cookies.contains(rootCookie)&&leaf.cookies.contains(launchCookie)
                &&leaf.parent==root.id&&leaf.user==target.profile.userId&&leaf.uid==target.fullUid
                &&root.display==display&&leaf.display==display&&display>1&&!rootDeleteAttempted&&!leafRemoveAttempted
                &&!leafRemoved&&retainedLeafRemovalReturnedAt<0&&!returnedBackCleanupDomain(),
                "PROCESSLESS_RECENT_ORIGINAL_OWNER_UNAVAILABLE");
    }
    private static boolean processBearingRecent(String raw,int id){
        java.util.regex.Matcher h=java.util.regex.Pattern.compile(
                "(?m)^  \\* Recent #[0-9]+: Task\\{[0-9a-f]+ #"+id+" [^{}\\r\\n]+\\}$").matcher(raw);
        if(!h.find())return false;
        int start=h.end(),end=raw.indexOf("\n  * Recent #",start);
        int visible=raw.indexOf("  Visible recent tasks (most recent first):\n",start);
        if(end<0||visible>=0&&visible<end)end=visible;
        if(end<0)end=raw.length();
        return java.util.regex.Pattern.compile("(?m)^    mRootProcess=").matcher(raw.substring(start,end)).find();
    }
    private void detachedFinalPair(DetachedRecentRead read)throws Exception{
        read.requireCurrent(target,platform.now());actual(false);
        ProfileTaskPolicy.Snapshot all=read.backDeparture?platform.retirementOwnershipSnapshot():platform.snapshot();
        all.requireDedicatedEmpty(target);
        ProfileTaskAffinity currentAffinity=all.launchAffinity(target);
        need(currentAffinity==null?read.affinity==null:currentAffinity.same(read.affinity),"OWNED_RECENT_AFFINITY_CHANGED");
        all.requireOnlyOwned(target,display,root.id,-1);
        need(!all.allIds.contains(leaf.id),"OWNED_RECENT_LIVE_LEAF_REAPPEARED");
        List<BackgroundOwnedSingleTask.Task> roots=checked(platform.roots());
        need(roots.size()==1,"OWNED_RECENT_ROOT_CHANGED");requireRootIdentity(roots.get(0));requireRoot(roots.get(0),false);
        need(checked(platform.children(root.token)).isEmpty(),"OWNED_RECENT_ROOT_NOT_EMPTY");
        String raw=platform.publicRecentsDump();
        read.observation.requireCurrentRaw(raw,all,read,platform.now());
        need(read.outside.equals(read.observation.outside(all,root.id)),"OWNED_RECENT_OUTSIDE_TASK_CHANGED");
        read.requireCurrent(target,platform.now());
    }
    private DetachedRecentRead detachedSample(String raw,ProfileTaskPolicy.Snapshot all,long began,long deadline,
            boolean present,DetachedRecentRead anchor,RetiredDisplay handle,boolean processless)throws Exception{
        DetachedRecentRead read=new DetachedRecentRead(this,raw,began,deadline,present,anchor,all,processless);
        try{
            all.requireDedicatedEmpty(target);all.requireOnlyOwned(target,display,root.id,-1);
            need(!all.allIds.contains(leaf.id),"OWNED_RECENT_LEAF_NOT_DETACHED");
            List<BackgroundOwnedSingleTask.Task> roots=checked(platform.roots());
            need(roots.size()==1,"OWNED_RECENT_ORIGINAL_ROOT_MISSING");requireRootIdentity(roots.get(0));requireRoot(roots.get(0),false);
            need(checked(platform.children(root.token)).isEmpty(),"OWNED_RECENT_ORIGINAL_ROOT_NOT_EMPTY");
            read.observation=PublicProfileRecentHistory.ownedDetachedObservation(read);
            read.outside=read.observation.outside(all,root.id);
            if(read.processless)read.bindProcesslessScope(platform.processlessRecentScope(read));
            else if(read.backDeparture)read.bindBackScope(platform.detachedBackRecentScope(read));
            else read.bindScope(platform.detachedRecentScope(read));
            try(RetainedPhysicalRead physical=new RetainedPhysicalRead(this,read)){
                if(handle==null)platform.auditDetachedRecentPhysical(physical,deadline);
                else handle.requireState(true,physical);
            }
            read.requireComplete();
            if(anchor!=null){
                anchor.observation.requireSame(read.observation,(platform.now()-anchor.started)/1000+2);
                need(anchor.outside.equals(read.outside),"OWNED_RECENT_OUTSIDE_TASK_CHANGED");
            }
            return read;
        }catch(Exception failure){read.close();throw failure;}
    }
    private boolean removeReturnedDetachedRecent(String raw,ProfileTaskPolicy.Snapshot all,long began,long deadline,
            RetiredDisplay handle)throws Exception{
        if(leaf==null||root==null||!leafRemoveAttempted||!processBearingRecent(raw,leaf.id))return false;
        return removeDetachedRecent(raw,all,began,deadline,handle,false);
    }
    private boolean removeProcesslessRetainedRecent(String raw,ProfileTaskPolicy.Snapshot all,long began,long deadline,
            RetiredDisplay handle)throws Exception{
        if(leaf==null||root==null||leafRemoveAttempted||processBearingRecent(raw,leaf.id))return false;
        PublicOwnGroupPhysicalFence.RecentCensus current=PublicOwnGroupPhysicalFence.inspectHistoryCandidates(raw);
        if(!current.allIds.contains(leaf.id))return false;
        requireProcesslessRetainedOwner();
        return removeDetachedRecent(raw,all,began,deadline,handle,false,true);
    }
    private boolean removeDetachedRecent(String raw,ProfileTaskPolicy.Snapshot all,long began,long deadline,
            RetiredDisplay handle,boolean fromBack)throws Exception{
        return removeDetachedRecent(raw,all,began,deadline,handle,fromBack,false);
    }
    private boolean removeDetachedRecent(String raw,ProfileTaskPolicy.Snapshot all,long began,long deadline,
            RetiredDisplay handle,boolean fromBack,boolean processless)throws Exception{
        need(fromBack==returnedBackCleanupDomain()&&(!processless||!fromBack),"OWNED_RECENT_DEPARTURE_DOMAIN");
        if(processless)requireProcesslessRetainedOwner();else requireDetachedOwner();
        need(!detachedRecentEffectAttempted,"OWNED_RECENT_EFFECT_REPLAY");
        Map<String,Object> historical=new LinkedHashMap<String,Object>(publicHistory.evidence());
        final DetachedRecentRead before=detachedSample(raw,all,began,Math.min(deadline,began+1500),true,null,handle,processless);
        final Map<String,Object> first;
        try{
            first=before.evidence();
            detachedRecentPermit=new DetachedRecentPermit(this,before);
            platform.removeOwnedDetachedRecent(detachedRecentPermit);
            need(detachedRecentPermit.accepted&&detachedRecentPermit.returned>=detachedRecentPermit.entered,
                    "OWNED_RECENT_API_RETURN_UNCONFIRMED");
        }finally{before.close();}
        List<Map<String,Object>> after=new ArrayList<Map<String,Object>>();
        for(int i=0;i<2;i++){
            platform.pause();long at=platform.now();need(at<deadline,"OWNED_RECENT_ABSENCE_DEADLINE");
            if(identityUnknown){need(handle!=null,"OWNED_RECENT_RETAINED_HANDLE");handle.beginFreshSample(at,Math.min(deadline,at+1500));}
            else{
                beginNormalRead();if(returnedLeafRetirementRead!=null)returnedLeafRetirementRead.beginRead(this);
            }
            actual(false);ProfileTaskPolicy.Snapshot live=platform.snapshot();String current=platform.publicRecentsDump();
            try(DetachedRecentRead read=detachedSample(current,live,at,Math.min(deadline,at+1500),false,before,handle,processless)){
                after.add(read.evidence());
            }
        }
        need(historical.equals(publicHistory.evidence()),"OWNED_RECENT_ORIGINAL_HISTORY_CHANGED");
        Map<String,Object> proof=new LinkedHashMap<String,Object>();
        proof.put("schema",processless?OwnedProcesslessRecentEvidence.EFFECT:fromBack?"hepta.general-back-detached-recent-removal.v1":"hepta.owned-detached-recent-removal.v1");proof.put("generation",generation);
        proof.put("target_sha256",target.sha256);proof.put("target_package",target.packageName);proof.put("base_component",target.component);
        proof.put("user_id",target.profile.userId);proof.put("full_uid",target.fullUid);
        proof.put("root_task_id",root.id);proof.put("leaf_task_id",leaf.id);proof.put("display_id",display);
        proof.put("original_dump_token",before.original.token);proof.put("phone_boot",processless?before.processlessScope.boot:fromBack?before.backScope.boot:before.scope.boot);
        proof.put("original_deadline_elapsed_ms",deadline);proof.put("effect_entered_elapsed_ms",detachedRecentPermit.entered);
        proof.put("effect_returned_elapsed_ms",detachedRecentPermit.returned);proof.put("normal_iatm_returned_true",true);
        proof.put("normal_iatm_call_count",1);
        if(processless){
            proof.put("original_start_accepted",true);proof.put("original_owner_retained",true);
            proof.put("original_live_binder_retained",true);proof.put("original_leaf_remove_attempted",false);
            proof.put("original_root_delete_attempted",false);
        }else{
            proof.put("original_leaf_call_returned",!fromBack);
            if(fromBack)proof.put("original_general_back",generalBackDeparture.evidence());
            else proof.put("original_leaf_returned_elapsed_ms",retainedLeafRemovalReturnedAt>=0?retainedLeafRemovalReturnedAt
                    :normalCleanupPhase!=null?normalCleanupPhase.leafReturned:returnedLeafRetirementRead.returned);
        }
        proof.put("before",first);proof.put("after",Collections.unmodifiableList(after));
        proof.put("current_owned_recent_absent",true);
        if(processless){
            proof.put("target_work_absent_before_and_after",true);proof.put("normal_api_may_cleanup_target_services",true);
            proof.put("normal_api_may_kill_target_processes",true);
        }else if(fromBack)proof.put("normal_api_target_process_exit_permitted",true);
        else proof.put("permission_process_preserved",true);
        proof.put("original_empty_root_preserved",true);proof.put("only_owned_recent_removed",true);
        proof.put("atomic_task_id_cas_claimed",false);proof.put("serialized_evidence_grants_removal",false);
        proof.put("old_failure_rewritten",false);proof.put("business_deadline_extended",false);
        if(identityUnknown)detachedRecentProof=Collections.unmodifiableMap(proof);
        else detachedRecentNormalProof=Collections.unmodifiableMap(proof);
        return true;
    }

    static final class RetainedPhysicalRead implements AutoCloseable {
        private final ProfileOwnedTask owner;
        private final String raw;
        private final PublicOwnGroupPhysicalFence.OwnedPair owned;
        private final RetainedRecentIdentity recentOnly;
        private final DetachedRecentRead detached;
        private final PublicRetiredForeignObservation.Read foreign;
        private final long started,deadline;
        private final Thread thread=Thread.currentThread();
        private boolean active=true,claimed;
        private RetainedPhysicalRead(ProfileOwnedTask owner,String raw,PublicOwnGroupPhysicalFence.OwnedPair owned,
                RetainedRecentIdentity recentOnly,long started,long deadline)throws ProfileTaskPolicy.Refusal{
            this(owner,raw,owned,recentOnly,null,started,deadline);
        }
        private RetainedPhysicalRead(ProfileOwnedTask owner,String raw,PublicOwnGroupPhysicalFence.OwnedPair owned,
                RetainedRecentIdentity recentOnly,PublicRetiredForeignObservation.Read foreign,long started,long deadline)throws ProfileTaskPolicy.Refusal{
            need(owner!=null&&raw!=null&&started>=0&&deadline>started,"PROFILE_RETAINED_PHYSICAL_READ_SCOPE");
            this.owner=owner;this.raw=raw;this.owned=owned;this.recentOnly=recentOnly;this.started=started;this.deadline=deadline;
            this.detached=null;this.foreign=foreign;
        }
        private RetainedPhysicalRead(ProfileOwnedTask owner,DetachedRecentRead detached)throws Exception{
            need(owner!=null&&detached!=null&&detached.owner==owner,"OWNED_RECENT_PHYSICAL_OWNER");
            this.owner=owner;this.raw=detached.raw;this.owned=null;this.recentOnly=null;
            this.started=detached.started;this.deadline=detached.deadline;this.detached=detached;this.foreign=null;
            detached.requireCurrent(owner.target,owner.platform.now());
        }
        void requireCurrent(ProfileInstallation target,long now)throws ProfileTaskPolicy.Refusal{
            if(detached!=null){
                need(active&&thread==Thread.currentThread(),"OWNED_RECENT_PHYSICAL_READ_CLOSED");
                try{detached.requireCurrent(target,now);}
                catch(ProfileTaskPolicy.Refusal e){throw e;}
                catch(Exception e){throw new ProfileTaskPolicy.Refusal(e.getMessage()==null?"OWNED_RECENT_PHYSICAL_READ_REFUSED":e.getMessage());}
                return;
            }
            need(active&&thread==Thread.currentThread()&&target!=null&&owner.target.same(target)
                    &&(owner.retainedCleanupClaimed||owner.retainedEmptyDisplayClaimed)&&owner.retiring
                    &&(owner.identityUnknown||owner.currentReleasedTaskAbsenceRead(now))
                    &&now>=started&&now<deadline&&now-started<1500,"PROFILE_RETAINED_PHYSICAL_READ_STALE_OR_CLOSED");
            if(owned!=null)need(owned.target.same(target)&&owned.display==owner.display
                    &&sameTask(owner.root,owned.root)&&sameTask(owner.leaf,owned.leaf)
                    &&owner.leaf.uid==owned.leaf.uid,"PROFILE_RETAINED_PHYSICAL_OWNER_CHANGED");
        }
        String raw(ProfileInstallation target,long now)throws ProfileTaskPolicy.Refusal{requireCurrent(target,now);return raw;}
        DetachedRecentRead detachedRecent(ProfileInstallation target,long now)throws ProfileTaskPolicy.Refusal{
            requireCurrent(target,now);need(claimed,"PROFILE_RETAINED_PHYSICAL_READ_NOT_CLAIMED");return detached;
        }
        RetainedRecentIdentity retainedRecent(ProfileInstallation target,long now)throws ProfileTaskPolicy.Refusal{
            requireCurrent(target,now);need(claimed,"PROFILE_RETAINED_PHYSICAL_READ_NOT_CLAIMED");return owned==null?recentOnly:null;
        }
        RetainedRecentIdentity protectedRecent(ProfileInstallation target,long now)throws ProfileTaskPolicy.Refusal{
            requireCurrent(target,now);need(claimed,"PROFILE_RETAINED_PHYSICAL_READ_NOT_CLAIMED");
            return recentOnly!=null&&recentOnly.preservesTargetHistory()?recentOnly:owned==null?recentOnly:null;
        }
        PublicOwnGroupPhysicalFence.RecentCensus currentForeign(PublicOwnGroupPhysicalFence.RecentCensus census,
                ProfileInstallation target,long now)throws Exception{
            requireCurrent(target,now);need(claimed&&census!=null&&census.rawSha256.equals(ProfileIdentity.sha(raw)),
                    "PROFILE_RETAINED_PHYSICAL_CENSUS_CHANGED");
            if(foreign==null)return census;
            foreign.fresh();foreign.outsideOwned(owner.root,owner.leaf,owner.display);
            need(foreign.target.same(target)&&foreign.recentsSha256.equals(census.rawSha256)
                    &&foreign.started==started&&foreign.deadline==Math.min(deadline,started+1500)
                    &&foreign.finished>=started&&foreign.finished<=now,
                    "PROFILE_RETAINED_PHYSICAL_FOREIGN_CHANGED");
            return census.withRetainedForeign(foreign);
        }
        PublicOwnGroupPhysicalFence.OwnedPair claim(ProfileInstallation target,long now)throws ProfileTaskPolicy.Refusal{
            requireCurrent(target,now);need(!claimed,"PROFILE_RETAINED_PHYSICAL_READ_ALREADY_CLAIMED");claimed=true;return owned;
        }
        @Override public void close()throws ProfileTaskPolicy.Refusal{need(thread==Thread.currentThread(),"PROFILE_RETAINED_PHYSICAL_READ_THREAD");active=false;}
    }
    /** A private-construction proof for a separate cleanup interval. It does not
     * change the original task's cleanupKnown/identityUnknown/history fields. */
    static final class RetainedCleanupProof {
        private final ProfileOwnedTask owner;
        private final Map<String,Object> facts;
        private RetainedCleanupProof(ProfileOwnedTask owner,Map<String,Object> facts){
            this.owner=owner;this.facts=Collections.unmodifiableMap(new LinkedHashMap<String,Object>(facts));
        }
        Map<String,Object> evidence(){return facts;}
        boolean unassignedPreservedHistory(){return SelectedUnassignedRecents.INTERVAL.equals(facts.get("schema"));}
        boolean preservedTargetHistory(){return unassignedPreservedHistory()||"hepta.retained-profile-cleanup-interval.v4".equals(facts.get("schema"))||monotonicPreservedHistory();}
        boolean monotonicPreservedHistory(){return "hepta.retained-profile-cleanup-interval.v5".equals(facts.get("schema"));}
        boolean liveOnly(){return preservedTargetHistory()||Boolean.TRUE.equals(facts.get("dormant_recent_retained"));}
    }

    /** Separate proof: original business/cleanup failure fields stay immutable. */
    static final class RetainedEmptyDisplayProof {
        private final ProfileOwnedTask owner;
        private final Map<String,Object> facts;
        private RetainedEmptyDisplayProof(ProfileOwnedTask owner,Map<String,Object> facts){
            this.owner=owner;this.facts=Collections.unmodifiableMap(new LinkedHashMap<String,Object>(facts));
        }
        Map<String,Object> evidence(){return facts;}
    }
    synchronized boolean ownsRetainedEmptyDisplayProof(RetainedEmptyDisplayProof proof){
        return proof!=null&&proof.owner==this&&retainedEmptyDisplayClaimed;
    }
    synchronized RetainedEmptyDisplayProof finalizeRetainedEmptyDisplay(long deadline,RetiredDisplay handle)throws Exception{
        need(!retainedEmptyDisplayClaimed&&!retainedReleaseChecked&&publicHistory!=null&&retiring&&identityUnknown
                &&root!=null&&leaf!=null&&prepared&&dispatchMarked&&startAccepted&&handle!=null,
                "RETAINED_EMPTY_NOT_ELIGIBLE");
        retainedEmptyDisplayClaimed=true;
        long began=platform.now();
        need(began<deadline&&deadline-began<=10000,"RETAINED_EMPTY_DEADLINE");
        Map<String,Object> historical=new LinkedHashMap<String,Object>(publicHistory.evidence());
        RetainedSample current=retainedCleanupSample(null,null,deadline,handle,true);
        requireRetainedEmptyRoot(current);
        RetainedRecentHistory fresh=current.history;final List<List<?>> outside=current.outside;
        platform.pause();current=retainedCleanupSample(fresh,outside,deadline,handle,true);
        requireRetainedEmptyRoot(current);
        retainedCleanupFinalPair(false,fresh,outside,current.started,deadline);
        requireRetainedFresh(current.started,deadline);
        // This operation never calls removeLeaf or deleteRoot. The exact original
        // destroy-content display handle is the only capability passed to it.
        handle.releaseOriginalHandle(current.started,deadline);handle.awaitAbsent();
        for(int i=0;i<2;i++){
            platform.pause();current=retainedCleanupSample(fresh,outside,deadline,handle,false);
            need(current.tasksAbsent(),"RETAINED_EMPTY_POST_TASK_PRESENT");
        }
        need(historical.equals(publicHistory.evidence()),"RETAINED_EMPTY_ORIGINAL_HISTORY_CHANGED");
        Map<String,Object> facts=new LinkedHashMap<String,Object>();
        facts.put("schema","hepta.retained-empty-display-finalization-interval.v1");
        facts.put("generation",generation);facts.put("target_sha256",target.sha256);facts.put("display_id",display);
        facts.put("root_task_id",root.id);facts.put("leaf_task_id",leaf.id);
        facts.put("started_elapsed_ms",began);facts.put("finished_elapsed_ms",platform.now());facts.put("deadline_elapsed_ms",deadline);
        facts.put("maximum_census_to_effect_age_ms",1500);facts.put("current_tasks_absent",true);facts.put("current_display_absent",true);
        facts.put("leaf_remove_attempted",false);facts.put("root_delete_attempted",false);facts.put("original_display_release_attempted",true);
        facts.put("outside_nonphysical_tasks_unchanged",true);facts.put("physical_history_frozen",false);
        facts.put("physical_device_identity_verified",true);facts.put("physical_owned_exclusion_verified",true);
        facts.put("physical_presentation_changes_observed",handle.physicalPresentationChanged());
        facts.put("original_cleanup_known",cleanupKnown());facts.put("original_identity_unknown",identityUnknown);
        facts.put("original_history",Collections.unmodifiableMap(historical));facts.put("fresh_cleanup_history",fresh.evidence());
        facts.put("business_admission_restored",false);facts.put("old_failure_rewritten",false);facts.put("serialized_tokens_grant_authority",false);
        return new RetainedEmptyDisplayProof(this,facts);
    }
    private void requireRetainedEmptyRoot(RetainedSample sample)throws Exception{
        need(sample.rootLive&&!sample.leafLive&&!sample.rootRecent&&!sample.leafRecent,
                "RETAINED_EMPTY_ORIGINAL_ROOT_NOT_EMPTY");
    }
    /** Only a returned call in this same retained interval permits discarding
     * an asynchronous empty TaskInfo sample. It grants no effect or new budget. */
    private static final class RetainedEmptyLeafPending extends Exception {
        private static final long serialVersionUID=1L;
    }
    private void requireRetainedReturnedRead(long began,long deadline)throws Exception{
        need(retainedCleanupClaimed&&!retainedEmptyDisplayClaimed&&retiring&&identityUnknown
                &&retainedLeafRemovalReturnedAt>=0&&retainedLeafRemovalReturnedAt<deadline
                &&retainedLeafRemovalDeadline==deadline&&began>=retainedLeafRemovalReturnedAt
                &&leafRemoveAttempted&&!rootDeleteAttempted,"PROFILE_RETAINED_RETURNED_LEAF_READ_REQUIRED");
        requireRetainedFresh(began,deadline);
    }
    private void discardRetainedEmptyLeaf(BackgroundOwnedSingleTask.Task currentRoot,
            BackgroundOwnedSingleTask.Task current,ProfileTaskPolicy.Snapshot all,long began,long deadline)throws Exception{
        requireRetainedReturnedRead(began,deadline);requireRoot(currentRoot,true);
        need(emptyRetirementLeaf(current)&&sameTask(leaf,current)&&current.id>0&&current.id!=root.id
                &&!beforeIds.contains(current.id)&&current.token!=null&&!Objects.equals(root.token,current.token)
                &&current.display==display&&current.user==target.profile.userId&&current.parent==root.id
                &&current.uid==target.fullUid&&leaf.uid==current.uid
                &&inPackage(current.intentComponent)&&Objects.equals(current.intentComponent,leaf.intentComponent)
                &&inPackage(current.real)&&Objects.equals(current.real,leaf.real)
                &&(current.orig==null||inPackage(current.orig))&&Objects.equals(current.orig,leaf.orig),
                "PROFILE_RETAINED_EMPTY_LEAF_IDENTITY_CHANGED");
        ProfileTaskPolicy.Leaf actual=all.leaves.get(current.id);
        need(actual!=null&&actual.user==current.user&&actual.parent==root.id&&actual.display==display,
                "PROFILE_LEAF_NOT_IN_COMPLETE_GLOBAL_SNAPSHOT");
        all.requireOnlyOwned(target,display,root.id,leaf.id);
        requireRetainedFresh(began,deadline);retainedEmptyReadDiscards++;
        throw new RetainedEmptyLeafPending();
    }
    private static final class RetainedSample {
        final boolean rootLive,leafLive,rootRecent,leafRecent;
        final List<List<?>> outside;
        final long started;final RetainedRecentHistory history;
        RetainedSample(boolean rootLive,boolean leafLive,boolean rootRecent,boolean leafRecent,List<List<?>> outside,long started,
                RetainedRecentHistory history){
            this.rootLive=rootLive;this.leafLive=leafLive;this.rootRecent=rootRecent;this.leafRecent=leafRecent;this.outside=outside;this.started=started;
            this.history=history;
        }
        boolean tasksAbsent(){return !rootLive&&!leafLive&&!rootRecent&&!leafRecent;}
        boolean leafAbsent(){return !leafLive&&!leafRecent;}
        boolean liveLeafRetired(){return !leafLive&&(!leafRecent||history.dormantRecentRetained());}
        boolean liveResourcesRetired(){return !rootLive&&!rootRecent&&liveLeafRetired();}
    }
    /** Cleanup-only access to this object's originally retained Binder capabilities.
     * Serialized IDs are never accepted. Each original or new effect is attempted
     * at most once, including a call that threw before its result was observed. */
    /** A new authenticated cleanup interval after the original display release
     * was already attempted. This only observes current absence; it never
     * repeats a task removal or the create-returned display release. */
    synchronized RetainedCleanupProof confirmRetainedReleased(long deadline,RetiredDisplay handle)throws Exception{
        boolean knownTasks=knownReturnedGeneralRelease(normalCleanupPhase);
        need(!retainedCleanupClaimed&&!retainedReleaseChecked&&publicHistory!=null&&retiring&&(identityUnknown||knownTasks)
                &&root!=null&&leaf!=null&&prepared&&dispatchMarked&&startAccepted&&handle!=null,
                "PROFILE_RETAINED_RELEASED_NOT_ELIGIBLE");
        retainedCleanupClaimed=true;
        long began=platform.now();
        need(began<deadline&&deadline-began<=10000,"PROFILE_RETAINED_CLEANUP_DEADLINE");
        if(knownTasks)releasedTaskAbsenceRead=new ReleasedTaskAbsenceRead(this,normalCleanupPhase,deadline);
        try{
        Map<String,Object> historical=new LinkedHashMap<String,Object>(publicHistory.evidence());
        RetainedSample current=retainedCleanupSample(null,null,deadline,handle,false,true);
        need(current.tasksAbsent(),"PROFILE_RETAINED_RELEASED_TASK_PRESENT");
        RetainedRecentHistory fresh=current.history;final List<List<?>> outside=current.outside;
        for(int i=0;i<2;i++){
            platform.pause();current=retainedCleanupSample(fresh,outside,deadline,handle,false);
            need(current.tasksAbsent(),"PROFILE_RETAINED_RELEASED_TASK_PRESENT");
        }
        return retainedCleanupProof(current,fresh,historical,handle,began,deadline,false,false,false);
        }finally{releasedTaskAbsenceRead=null;}
    }

    /** A normal General close can finish task retirement and return the original
     * display release before its final global census fails. Task identity stays
     * known in that case. This separate, in-process interval permits only the
     * existing post-release absence reads; it never rewrites that historical
     * task result or admits a task/display effect. */
    private boolean knownReturnedGeneralRelease(CleanupPhase phase){
        return phase!=null&&phase==normalCleanupPhase&&phase.owner==this&&phase.generalAppLease&&phase.failed
                &&phase.displayEntered>=phase.started&&phase.displayReturned>=phase.displayEntered
                &&retiring&&!identityUnknown&&!foreignTasks&&cleanupKnown&&liveAbsent&&recentsAbsent;
    }
    private static final class ReleasedTaskAbsenceRead {
        private final ProfileOwnedTask owner;private final CleanupPhase phase;
        private final Thread thread=Thread.currentThread();private final long deadline;
        private ReleasedTaskAbsenceRead(ProfileOwnedTask owner,CleanupPhase phase,long deadline){
            this.owner=owner;this.phase=phase;this.deadline=deadline;
        }
        private boolean current(ProfileOwnedTask expected,long now){
            return expected==owner&&owner.releasedTaskAbsenceRead==this&&thread==Thread.currentThread()
                    &&now<deadline&&owner.retainedCleanupClaimed&&!owner.retainedEmptyDisplayClaimed
                    &&owner.knownReturnedGeneralRelease(phase);
        }
    }
    private boolean currentReleasedTaskAbsenceRead(long now){
        ReleasedTaskAbsenceRead read=releasedTaskAbsenceRead;return read!=null&&read.current(this,now);
    }

    private RetainedCleanupProof retainedCleanupProof(RetainedSample current,RetainedRecentHistory fresh,
            Map<String,Object> historical,RetiredDisplay handle,long began,long deadline,
            boolean leafAttempted,boolean rootAttemptedNow,boolean releaseAttempted)throws Exception{
        need(historical.equals(publicHistory.evidence()),"PROFILE_RETAINED_ORIGINAL_HISTORY_CHANGED");
        Map<String,Object> facts=new LinkedHashMap<String,Object>();
        boolean preserved=fresh.preservedTargetHistory(),liveOnly=current.leafRecent||preserved;
        need(detachedRecentProof==null||!liveOnly&&!preserved,"OWNED_RECENT_FULL_ABSENCE_REQUIRED");
        facts.put("schema",detachedRecentProof!=null?(OwnedProcesslessRecentEvidence.EFFECT.equals(detachedRecentProof.get("schema"))
                ?OwnedProcesslessRecentEvidence.INTERVAL:"hepta.retained-profile-cleanup-interval.v6")
                :fresh.unassignedPreservedHistory()?SelectedUnassignedRecents.INTERVAL:fresh.monotonicPreservedHistory()?"hepta.retained-profile-cleanup-interval.v5":preserved?"hepta.retained-profile-cleanup-interval.v4"
                :liveOnly?"hepta.retained-profile-cleanup-interval.v3":"hepta.retained-profile-cleanup-interval.v2");
        if(liveOnly){facts.put("live_resources_absent",true);facts.put("dormant_recent_retained",current.leafRecent);
            facts.put("recent_history_removed",false);facts.put("same_app_launch_admitted",false);
            facts.put("retained_dormant_recent",current.leafRecent?fresh.dormantRecentEvidence():org.json.JSONObject.NULL);}
        if(preserved){
            facts.put("preserved_target_history",fresh.preservedTargetEvidence());
            facts.put("owned_recent_identity",fresh.retainedRecent().recordedEvidence());
            facts.put("current_owned_tasks_absent",current.tasksAbsent());
            facts.put("target_recents_absent",false);
        }
        facts.put("generation",generation);
        facts.put("target_sha256",target.sha256);facts.put("display_id",display);facts.put("root_task_id",root.id);facts.put("leaf_task_id",leaf.id);
        facts.put("started_elapsed_ms",began);facts.put("finished_elapsed_ms",platform.now());facts.put("deadline_elapsed_ms",deadline);
        facts.put("maximum_census_to_effect_age_ms",1500);facts.put("detached_recent_task_removal_supported",detachedRecentProof!=null);
        if(detachedRecentProof!=null)facts.put("owned_detached_recent_removal",detachedRecentProof);
        facts.put("leaf_remove_attempted",leafAttempted);facts.put("root_delete_attempted",rootAttemptedNow);
        facts.put("returned_empty_leaf_samples_discarded",retainedEmptyReadDiscards);
        facts.put("original_display_release_attempted",releaseAttempted);facts.put("current_tasks_absent",current.tasksAbsent());
        facts.put("current_display_absent",true);facts.put("outside_nonphysical_tasks_unchanged",true);
        facts.put("physical_history_frozen",false);facts.put("physical_device_identity_verified",true);
        facts.put("physical_owned_exclusion_verified",true);facts.put("physical_presentation_changes_observed",handle.physicalPresentationChanged());
        facts.put("original_cleanup_known",cleanupKnown());facts.put("original_identity_unknown",identityUnknown);
        facts.put("original_history",Collections.unmodifiableMap(historical));facts.put("fresh_cleanup_history",fresh.evidence());
        facts.put("business_admission_restored",false);facts.put("old_failure_rewritten",false);facts.put("serialized_tokens_grant_authority",false);
        return new RetainedCleanupProof(this,facts);
    }

    synchronized RetainedCleanupProof cleanupRetained(long deadline,RetiredDisplay handle)throws Exception{
        need(!retainedCleanupClaimed&&!retainedReleaseChecked&&publicHistory!=null&&retiring&&identityUnknown
                &&root!=null&&leaf!=null&&prepared&&dispatchMarked&&startAccepted&&handle!=null,
                "PROFILE_RETAINED_CLEANUP_NOT_ELIGIBLE");
        retainedCleanupClaimed=true;
        need(platform.now()<deadline&&deadline-platform.now()<=10000,"PROFILE_RETAINED_CLEANUP_DEADLINE");
        Map<String,Object> historical=new LinkedHashMap<String,Object>(publicHistory.evidence());
        long began=platform.now();
        // Establish the new history only after this interval's complete live
        // census. An omitted Visible section alone never proves an owned leaf.
        RetainedSample current=retainedCleanupSample(null,null,deadline,handle,true);
        RetainedRecentHistory fresh=current.history;
        final List<List<?>> outside=current.outside;
        platform.pause();current=retainedCleanupSample(fresh,outside,deadline,handle,true);
        boolean leafAttempted=false,rootAttemptedNow=false,releaseAttempted=false;
        need(current.leafLive||current.liveLeafRetired(),"PROFILE_RETAINED_RECENT_ONLY_IDENTITY_UNPROVED");
        if(current.leafLive){
            need(!leafRemoveAttempted,"PROFILE_RETAINED_LEAF_EFFECT_ALREADY_ATTEMPTED");
            retainedCleanupFinalPair(true,fresh,outside,current.started,deadline);
            requireRetainedFresh(current.started,deadline);
            leafAttempted=true;leafRemoveAttempted=true;
            platform.removeLeaf(leaf.token);
            retainedLeafRemovalReturnedAt=platform.now();retainedLeafRemovalDeadline=deadline;
            need(retainedLeafRemovalReturnedAt<deadline,"PROFILE_RETAINED_LEAF_RETURN_LATE");
        }
        while(!current.liveLeafRetired()){
            platform.pause();current=retainedCleanupSample(fresh,outside,deadline,handle,true);
        }
        // A separate read proves no live leaf. Any exact detached Recent is
        // preserved, not mistaken for a WCT-removable attached task.
        platform.pause();current=retainedCleanupSample(fresh,outside,deadline,handle,true);
        need(current.liveLeafRetired(),"PROFILE_RETAINED_LEAF_REAPPEARED");
        if(current.rootLive){
            need(!rootDeleteAttempted,"PROFILE_RETAINED_ROOT_EFFECT_ALREADY_ATTEMPTED");
            retainedCleanupFinalPair(false,fresh,outside,current.started,deadline);
            requireRetainedFresh(current.started,deadline);
            rootAttemptedNow=true;rootDeleteAttempted=true;
            need(platform.deleteRoot(root.token),"PROFILE_RETAINED_ROOT_DELETE_NOT_ACCEPTED");
        }
        while(!current.liveResourcesRetired()){
            platform.pause();current=retainedCleanupSample(fresh,outside,deadline,handle,true);
        }
        platform.pause();current=retainedCleanupSample(fresh,outside,deadline,handle,true);
        need(current.liveResourcesRetired(),"PROFILE_RETAINED_TASK_REAPPEARED");
        // Even after every owned Recent is absent, unrelated retired HOME or
        // hidden history still needs this complete read's live foreign join.
        // The plain physical callback cannot carry that short-lived proof.
        // Re-read under the original deadline; never reuse a closed carrier.
        current=retainedCleanupSample(fresh,outside,deadline,handle,true);
        need(current.liveResourcesRetired(),"PROFILE_RETAINED_PRE_RELEASE_LIVE_REAPPEARED");
        requireRetainedFresh(current.started,deadline);
        releaseAttempted=true;handle.releaseOriginalHandle(current.started,deadline);handle.awaitAbsent();
        for(int i=0;i<2;i++){
            platform.pause();current=retainedCleanupSample(fresh,outside,deadline,handle,false);
            need(current.liveResourcesRetired(),"PROFILE_RETAINED_POST_TASK_PRESENT");
        }
        return retainedCleanupProof(current,fresh,historical,handle,began,deadline,leafAttempted,rootAttemptedNow,releaseAttempted);
    }

    /** An independently authenticated, already-retired root-only interval.
     * Only the exact live owner can construct this proof. Wire facts never
     * recreate its original Binder/root-cookie or release authority. */
    static final class PartialPrepareProof {
        private final ProfileOwnedTask owner;
        private final BrokerProtocol.RetainedCleanupRequest request;
        private final String interval;
        private PartialPrepareProof(ProfileOwnedTask owner,BrokerProtocol.RetainedCleanupRequest request,
                org.json.JSONObject interval){
            this.owner=owner;this.request=request;this.interval=interval.toString();
        }
        org.json.JSONObject evidence()throws Exception{return new org.json.JSONObject(interval);}
        void requireRequest(BrokerProtocol.RetainedCleanupRequest expected)throws Exception{
            need(request==expected,"PARTIAL_PREPARE_REQUEST_CHANGED");
        }
    }
    private boolean retainedPartialPrepareClaimed;
    private PartialPrepareProof completedPartialPrepareProof;
    private boolean partialPrepareOriginalState(){
        return publicHistory!=null&&retiring&&identityUnknown&&!foreignTasks&&!cleanupKnown
                &&rootAttempted&&root!=null&&leaf==null&&!beforeIds.contains(root.id)
                &&!dispatchMarked&&!startAccepted&&!rootRemoved&&!leafRemoved
                &&!rootDeleteAttempted&&!leafRemoveAttempted&&!retainedReleaseChecked
                &&!retainedCleanupClaimed&&!retainedEmptyDisplayClaimed&&display>1;
    }
    synchronized boolean partialPrepareRetainedEligible(Platform expected){
        return expected==platform&&!retainedPartialPrepareClaimed&&partialPrepareOriginalState();
    }
    synchronized void requirePartialPrepareRetainedOwner(Platform expected)throws Exception{
        need(expected==platform&&retainedPartialPrepareClaimed&&partialPrepareOriginalState(),
                "PARTIAL_PREPARE_ORIGINAL_OWNER_CHANGED");
    }
    synchronized boolean ownsPartialPrepareProof(PartialPrepareProof proof){
        return proof!=null&&proof==completedPartialPrepareProof&&proof.owner==this&&retainedPartialPrepareClaimed;
    }
    private String partialPrepareHistorySha()throws Exception{
        return ProfileIdentity.sha(PublicProfileBusinessAbsenceRecovery.canonical(
                new org.json.JSONObject(publicHistory.evidence())));
    }
    synchronized PartialPrepareProof cleanupRetainedPartialPrepare(BrokerProtocol.Config config,
            BrokerProtocol.RetainedCleanupRequest request,RetiredDisplay handle)throws Exception{
        need(config!=null&&config.generalAppLease&&config.publicOwnGroupScope!=null
                &&config.profileTarget!=null&&config.profileTarget.same(target)
                &&config.generation.equals(generation)&&handle!=null&&request!=null
                &&partialPrepareRetainedEligible(platform),"PARTIAL_PREPARE_NOT_ELIGIBLE");
        request.authenticate(config,config.ownerUid,platform.now());
        retainedPartialPrepareClaimed=true;
        final long began=platform.now(),deadline=request.deadline;
        need(began>=request.started&&began<deadline&&deadline-began<=10000,"PARTIAL_PREPARE_DEADLINE");
        final Object interval=new Object();
        final BackgroundOwnedSingleTask.Task originalRoot=root;
        final boolean originallyPrepared=prepared;
        final String historical=partialPrepareHistorySha();
        PartialPrepareSample first=partialPrepareSample(interval,null,deadline,handle,true,
                originalRoot,originallyPrepared,historical);
        platform.pause();
        PartialPrepareSample second=partialPrepareSample(interval,first.history,deadline,handle,true,
                originalRoot,originallyPrepared,historical);
        // The final live Binder/children/global guard belongs to the second
        // original sample. Neither it nor the callback can renew that deadline.
        requirePartialPrepareState(originalRoot,originallyPrepared,historical);
        requireRetainedFresh(second.started,deadline);actual(false);
        ProfileTaskPolicy.Snapshot finalLive=platform.snapshot();
        requirePartialPrepareEmptyRoot(finalLive,true);
        second.history.requireFinalLive(finalLive,platform.now());
        requirePartialPrepareState(originalRoot,originallyPrepared,historical);
        requireRetainedFresh(second.started,deadline);
        handle.releaseOriginalHandle(second.started,deadline);
        handle.awaitAbsent();
        platform.pause();
        PartialPrepareSample third=partialPrepareSample(interval,second.history,deadline,handle,false,
                originalRoot,originallyPrepared,historical);
        platform.pause();
        PartialPrepareSample fourth=partialPrepareSample(interval,third.history,deadline,handle,false,
                originalRoot,originallyPrepared,historical);
        requirePartialPrepareState(originalRoot,originallyPrepared,historical);
        long ended=platform.now();
        need(ended>=began&&ended<deadline,"PARTIAL_PREPARE_DEADLINE");
        org.json.JSONObject facts=new org.json.JSONObject()
                .put("schema",GeneralAppPartialPrepareCleanup.INTERVAL_SCHEMA)
                .put("task_id",config.publicOwnGroupScope.taskId).put("generation",generation)
                .put("owner_uid",config.ownerUid).put("boot_count",config.publicOwnGroupScope.bootCount)
                .put("target_sha256",target.sha256).put("scope_sha256",config.publicOwnGroupScope.sha256)
                .put("token_sha256",config.retainedCleanupTokenSha256).put("request_id",request.requestId)
                .put("request_started_elapsed_ms",request.started).put("deadline_elapsed_ms",deadline)
                .put("started_elapsed_ms",began).put("finished_elapsed_ms",ended)
                .put("display_id",display).put("root_task_id",root.id).put("prepared_before",originallyPrepared)
                .put("original_history_sha256",historical).put("root_cookie_retained",true)
                .put("actual_binder_retained",true).put("task_launch_attempted",true)
                .put("dispatch_marked",false).put("start_accepted",false)
                .put("admission_irrevocably_retired",true).put("historical_unknown_preserved",true)
                .put("old_cleanup_known",false).put("old_identity_unknown",true)
                .put("root_delete_attempted",false).put("leaf_remove_attempted",false)
                .put("display_release_attempts",1).put("current_owned_display_absent",true)
                .put("current_root_absent",true).put("target_tasks_absent",true).put("target_recents_absent",true)
                .put("physical_presentation_changed",handle.physicalPresentationChanged())
                .put("before",new org.json.JSONArray().put(first.facts).put(second.facts))
                .put("after",new org.json.JSONArray().put(third.facts).put(fourth.facts));
        GeneralAppPartialPrepareCleanup.requireInterval(facts,config.publicOwnGroupScope,target,
                config.retainedCleanupTokenSha256,request,ended);
        PartialPrepareProof proof=new PartialPrepareProof(this,request,facts);
        completedPartialPrepareProof=proof;return proof;
    }
    private void requirePartialPrepareState(BackgroundOwnedSingleTask.Task originalRoot,
            boolean originallyPrepared,String historical)throws Exception{
        requirePartialPrepareRetainedOwner(platform);
        need(root==originalRoot&&prepared==originallyPrepared&&historical.equals(partialPrepareHistorySha()),
                "PARTIAL_PREPARE_ORIGINAL_STATE_CHANGED");
    }
    private static final class PartialPrepareSample {
        final long started;
        final PublicProfileRecentHistory.PartialPrepareHistory history;
        final org.json.JSONObject facts;
        PartialPrepareSample(long started,PublicProfileRecentHistory.PartialPrepareHistory history,
                org.json.JSONObject facts){this.started=started;this.history=history;this.facts=facts;}
    }
    private PartialPrepareSample partialPrepareSample(Object interval,
            PublicProfileRecentHistory.PartialPrepareHistory previous,long deadline,RetiredDisplay handle,
            boolean before,BackgroundOwnedSingleTask.Task originalRoot,boolean originallyPrepared,
            String historical)throws Exception{
        final long began=platform.now();
        need(began<deadline,"PARTIAL_PREPARE_DEADLINE");
        handle.beginFreshSample(began,Math.min(deadline,began+1500));
        requirePartialPrepareState(originalRoot,originallyPrepared,historical);actual(false);
        ProfileTaskPolicy.Snapshot live=platform.snapshot();
        requirePartialPrepareEmptyRoot(live,before);
        String raw=platform.publicRecentsDump();
        PublicProfileRecentHistory.PartialPrepareHistory history=PublicProfileRecentHistory.partialPrepareAbsence(
                interval,raw,target,live,root.id,display,began,deadline,platform::now);
        if(previous!=null)previous.requirePair(history,platform.now());
        // This distinct callback performs the full current physical exclusion
        // audit. It does not pretend a missing App leaf is a retained pair.
        handle.requireState(before);
        actual(false);requirePartialPrepareState(originalRoot,originallyPrepared,historical);
        requireRetainedFresh(began,deadline);
        long ended=platform.now();
        org.json.JSONObject facts=new org.json.JSONObject().put("started_elapsed_ms",began)
                .put("finished_elapsed_ms",ended).put("complete",true).put("target_sha256",target.sha256)
                .put("target_user_id",target.profile.userId).put("target_full_uid",target.fullUid)
                .put("display_id",display).put("root_task_id",root.id).put("root_present",before)
                .put("root_children",0).put("current_owned_display_absent",!before)
                .put("installation_before_after_same",true).put("target_tasks_absent",true)
                .put("target_recents_absent",true).put("original_history_preserved",true)
                .put("physical_target_windows_absent",true).put("live_root_count",live.roots.size())
                .put("live_leaf_count",live.leaves.size()).put("recents_sha256",history.rawSha256())
                .put("outside_sha256",history.outsideSha256());
        return new PartialPrepareSample(began,history,facts);
    }
    private void requirePartialPrepareEmptyRoot(ProfileTaskPolicy.Snapshot live,boolean before)throws Exception{
        live.requireDedicatedEmpty(target);
        if(before){
            List<BackgroundOwnedSingleTask.Task> roots=checked(platform.roots());
            need(roots.size()==1,"PARTIAL_PREPARE_ORIGINAL_ROOT_MISSING");
            requireRoot(roots.get(0),false);
            need(checked(platform.children(root.token)).isEmpty(),"PARTIAL_PREPARE_ROOT_NOT_EMPTY");
            live.requireOnlyOwned(target,display,root.id,-1);
            ProfileTaskPolicy.Root exact=null;
            for(ProfileTaskPolicy.Root row:live.roots)if(row.display==display){
                need(exact==null&&row.id==root.id,"PARTIAL_PREPARE_FOREIGN_DISPLAY_ROOT");exact=row;
            }
            need(exact!=null&&exact.user==0&&exact.activities==0&&!exact.visible
                    &&exact.base==null&&exact.top==null,"PARTIAL_PREPARE_GLOBAL_ROOT_NOT_EMPTY");
            for(ProfileTaskPolicy.Leaf row:live.leaves.values())if(row.display==display)
                need(row.id==root.id&&row.parent==root.id&&row.user==0&&"unknown".equals(row.name),
                        "PARTIAL_PREPARE_GLOBAL_CHILD_PRESENT");
        }else{
            need(!live.allIds.contains(root.id),"PARTIAL_PREPARE_ROOT_REMAINED_OR_MOVED");
            for(ProfileTaskPolicy.Root row:live.roots)
                need(row.display!=display,"PARTIAL_PREPARE_FOREIGN_DISPLAY_ROOT");
            for(ProfileTaskPolicy.Leaf row:live.leaves.values())
                need(row.display!=display,"PARTIAL_PREPARE_GLOBAL_CHILD_PRESENT");
        }
    }

    private RetainedSample retainedCleanupSample(RetainedRecentHistory history,List<List<?>> baseline,long deadline,
            RetiredDisplay handle,boolean beforeRelease)throws Exception{
        return retainedCleanupSample(history,baseline,deadline,handle,beforeRelease,false);
    }
    private RetainedSample retainedCleanupSample(RetainedRecentHistory history,List<List<?>> baseline,long deadline,
            RetiredDisplay handle,boolean beforeRelease,boolean releasedHistoryStart)throws Exception{
        while(true){
            try{return retainedCleanupSampleOnce(history,baseline,deadline,handle,beforeRelease,releasedHistoryStart);}
            catch(RetainedEmptyLeafPending pending){
                need(beforeRelease&&!retainedEmptyDisplayClaimed,"PROFILE_RETAINED_READ_DISCARD_SCOPE");
                requireRetainedReturnedRead(platform.now(),deadline);platform.pause();
            }
        }
    }
    private RetainedSample retainedCleanupSampleOnce(RetainedRecentHistory history,List<List<?>> baseline,long deadline,
            RetiredDisplay handle,boolean beforeRelease,boolean releasedHistoryStart)throws Exception{
        long began=platform.now();need(began<deadline,"PROFILE_RETAINED_CLEANUP_DEADLINE");
        handle.beginFreshSample(began,Math.min(deadline,began+1500));actual(false);
        ProfileTaskPolicy.Snapshot all=platform.snapshot();List<BackgroundOwnedSingleTask.Task> roots=beforeRelease?
                checked(platform.roots()):Collections.<BackgroundOwnedSingleTask.Task>emptyList();
        boolean rootLive=!roots.isEmpty(),leafLive=false;
        PublicOwnGroupPhysicalFence.OwnedPair owned=null;
        if(rootLive){
            need(roots.size()==1,"PROFILE_RETAINED_FOREIGN_ROOT");BackgroundOwnedSingleTask.Task currentRoot=roots.get(0);
            requireRootIdentity(currentRoot);List<BackgroundOwnedSingleTask.Task> children=checked(platform.children(root.token));
            need(children.size()<=1,"PROFILE_RETAINED_FOREIGN_CHILD");
            if(!children.isEmpty()){
                BackgroundOwnedSingleTask.Task currentLeaf=children.get(0);
                need(sameTask(leaf,currentLeaf)&&leaf.uid==currentLeaf.uid,"PROFILE_RETAINED_LEAF_TOKEN_CHANGED");
                if(retainedLeafRemovalReturnedAt>=0&&emptyRetirementLeaf(currentLeaf))
                    discardRetainedEmptyLeaf(currentRoot,currentLeaf,all,began,deadline);
                ProfilePermissionTransient.Proof permission=permissionForOwnedPair(currentRoot,currentLeaf,all);
                if(permission==null){requireRoot(currentRoot,true);requireLeaf(currentLeaf,all);}
                all.requireOnlyOwned(target,display,root.id,leaf.id);leafLive=true;
                owned=PublicOwnGroupPhysicalFence.ownedPair(target,all,currentRoot,currentLeaf,display,permission,platform.now());
            }else{
                if(all.allIds.contains(leaf.id)&&retainedLeafRemovalReturnedAt>=0){
                    requireRetainedReturnedRead(began,deadline);requireRoot(currentRoot,true);
                    ProfileTaskPolicy.Leaf prior=all.leaves.get(leaf.id);
                    need(prior!=null&&prior.display==display&&prior.parent==root.id&&prior.user==target.profile.userId,
                            "PROFILE_RETAINED_LEAF_MOVED");
                    all.requireOnlyOwned(target,display,root.id,leaf.id);
                    retainedEmptyReadDiscards++;throw new RetainedEmptyLeafPending();
                }
                requireRoot(currentRoot,false);all.requireOnlyOwned(target,display,root.id,-1);all.requireDedicatedEmpty(target);
                need(!all.allIds.contains(leaf.id),"PROFILE_RETAINED_LEAF_MOVED");
            }
        }else{
            all.requireDedicatedEmpty(target);need(!all.allIds.contains(root.id)&&!all.allIds.contains(leaf.id),"PROFILE_RETAINED_TASK_MOVED");
            for(ProfileTaskPolicy.Root row:all.roots)need(row.display!=display,"PROFILE_RETAINED_FOREIGN_DISPLAY_TASK");
        }
        String raw=platform.publicRecentsDump();long observed=platform.now();requireRetainedFresh(began,deadline);
        if(beforeRelease&&rootLive&&!leafLive
                &&(removeReturnedDetachedRecent(raw,all,began,deadline,handle)
                        ||removeProcesslessRetainedRecent(raw,all,began,deadline,handle)))
            return retainedCleanupSampleOnce(history,baseline,deadline,handle,true,false);
        if(history==null){
            need((beforeRelease||releasedHistoryStart)&&baseline==null,"PROFILE_RETAINED_HISTORY_START_SCOPE");
            history=publicHistory.beginRetainedCleanup(raw,target,root,leaf,display,observed,owned,all,began,
                    Math.min(deadline,began+1500),retirementFirstClaim);
        }else history.observe(raw,observed,owned,all,began,Math.min(deadline,began+1500));
        history.requireProtectedNoLive(all);
        if(!leafLive&&history.retainedRecent()!=null)history.retainedRecent().requireNoLiveLeaf(all);
        List<List<?>> outside=history.outsideTasks(all,root.id);
        need(baseline==null||baseline.equals(outside),"PROFILE_RETAINED_OUTSIDE_TASK_CHANGED");
        Set<Integer> ids=history.observedIds();
        try(RetainedPhysicalRead read=new RetainedPhysicalRead(this,raw,owned,history.retainedRecent(),history.retainedForeignRead(),began,deadline)){
            handle.requireState(beforeRelease,read);requireRetainedFresh(began,deadline);
        }
        return new RetainedSample(rootLive,leafLive,ids.contains(root.id),ids.contains(leaf.id),outside,began,history);
    }
    private void retainedCleanupFinalPair(boolean requireLeafNow,RetainedRecentHistory history,List<List<?>> baseline,long observedStarted,long deadline)throws Exception{
        requireRetainedFresh(observedStarted,deadline);actual(false);
        ProfileTaskPolicy.Snapshot all=platform.snapshot();
        need(baseline.equals(history.outsideTasks(all,root.id)),"PROFILE_RETAINED_FINAL_OUTSIDE_CHANGED");
        history.requireProtectedNoLive(all);
        List<BackgroundOwnedSingleTask.Task> roots=checked(platform.roots());need(roots.size()==1,"PROFILE_RETAINED_FINAL_ROOT_MISSING");
        requireRootIdentity(roots.get(0));List<BackgroundOwnedSingleTask.Task> children=checked(platform.children(root.token));
        if(requireLeafNow){
            need(children.size()==1&&sameTask(leaf,children.get(0))&&leaf.uid==children.get(0).uid,"PROFILE_RETAINED_FINAL_LEAF_CHANGED");
            ProfilePermissionTransient.Proof permission=permissionForOwnedPair(roots.get(0),children.get(0),all);
            if(permission==null){requireRoot(roots.get(0),true);requireLeaf(children.get(0),all);}
            all.requireOnlyOwned(target,display,root.id,leaf.id);
        }else{
            need(children.isEmpty(),"PROFILE_RETAINED_FINAL_ROOT_NOT_EMPTY");requireRoot(roots.get(0),false);
            all.requireDedicatedEmpty(target);all.requireOnlyOwned(target,display,root.id,-1);
        }
        requireRetainedFresh(observedStarted,deadline);
    }
    private void requireRetainedFresh(long observedStarted,long deadline)throws Exception{
        long now=platform.now();need(now>=observedStarted&&now<deadline&&now-observedStarted<1500,"PROFILE_RETAINED_CENSUS_STALE_OR_DEADLINE");
    }
    synchronized boolean ownsRetainedCleanupProof(RetainedCleanupProof proof){return proof!=null&&proof.owner==this&&retainedCleanupClaimed;}
    synchronized void closeRetainedEmptyDisplay(long deadline,RetiredDisplay displayHandle)throws Exception{
        need(!retainedReleaseChecked&&publicHistory!=null&&retiring&&identityUnknown&&!foreignTasks
                &&root!=null&&leaf!=null&&startAccepted&&dispatchMarked&&!rootDeleteAttempted,
                "PROFILE_RETAINED_EMPTY_NOT_ELIGIBLE");
        retainedReleaseChecked=true;
        List<List<?>> protectedFacts=retainedEmptySample(true,deadline,displayHandle);
        platform.pause();
        need(retainedEmptySample(true,deadline,displayHandle).equals(protectedFacts),"PROFILE_RETAINED_LIVE_CHANGED");
        need(platform.now()<deadline,"PROFILE_RETAINED_READ_DEADLINE");
        // No task removal is replayed. The sole authorized effect is the release of this
        // broker's original, verified destroy-content VD after its own empty root was reread.
        displayHandle.releaseOriginalHandle();
        displayHandle.awaitAbsent();
        for(int sample=0;sample<2;sample++){
            platform.pause();
            need(retainedEmptySample(false,deadline,displayHandle).equals(protectedFacts),"PROFILE_RETAINED_POST_CHANGED");
        }
        liveAbsent=true;recentsAbsent=true;cleanupKnown=true;identityUnknown=false;
    }
    private List<List<?>> retainedEmptySample(boolean before,long deadline,RetiredDisplay displayHandle)throws Exception{
        need(platform.now()<deadline,"PROFILE_RETAINED_READ_DEADLINE");
        actual(false);ProfileTaskPolicy.Snapshot all=platform.snapshot();
        all.requireDedicatedEmpty(target);
        need(!all.allIds.contains(leaf.id),"PROFILE_RETAINED_LEAF_LIVE");
        ProfileTaskPolicy.Recents recents=readRecents();requireRecentEmpty(recents);
        Set<Integer> recent=recentIds(recents);
        need(!recent.contains(root.id)&&!recent.contains(leaf.id),"PROFILE_RETAINED_TASK_IN_RECENTS");
        if(before){
            List<BackgroundOwnedSingleTask.Task> roots=checked(platform.roots());
            all.requireOnlyOwned(target,display,root.id,-1);
            need(roots.size()==1,"PROFILE_RETAINED_ROOT_NOT_UNIQUE");
            requireRoot(roots.get(0),false);
            need(checked(platform.children(root.token)).isEmpty(),"PROFILE_RETAINED_ROOT_HAS_CHILD");
        }else{
            need(!all.allIds.contains(root.id),"PROFILE_RETAINED_ROOT_LIVE");
            for(ProfileTaskPolicy.Root row:all.roots)need(row.display!=display,"PROFILE_RETAINED_DISPLAY_TASK");
        }
        displayHandle.requireState(before);
        need(platform.now()<deadline,"PROFILE_RETAINED_READ_DEADLINE");
        return all.excludingRoot(root.id);
    }
    synchronized boolean retainedAbsenceVerified(){return retainedReleaseChecked&&cleanupKnown()&&liveAbsent&&recentsAbsent;}
    public synchronized boolean cleanupKnown(){return cleanupKnown&&!identityUnknown&&!foreignTasks;}
    public synchronized boolean started(){return dispatchMarked;}
    public synchronized Map<String,Object> personalAudit(){return personalAudit;}
    /** Diagnostic readback only; neither serialized identifiers nor these booleans grant authority. */
    public Map<String,Object> lastLeafValidation(){return lastLeafValidation;}
    /** First rejected root sample only. It neither claims a task nor changes any admission rule. */
    public Map<String,Object> firstRootRefusal(){return firstRootRefusal;}
    /** First TaskInfo refusal plus read-only replacement progress; cleanup cannot overwrite it. */
    public Map<String,Object> initializationTaskInfoReadDiagnostics(){return initializationTaskInfoReadDiagnostics;}
    /** First bounded platform sampling mismatch; it never grants task or input authority. */
    public Map<String,Object> firstPermissionReadMismatch(){
        Map<String,Object> first=platform.permissionReadMismatchEvidence();
        if(permissionReadRefusal.isEmpty())return first;
        Map<String,Object> out=new LinkedHashMap<String,Object>(first);
        out.put("final_rejected_read",permissionReadRefusal);return Collections.unmodifiableMap(out);
    }
    public synchronized Map<String,Object> cleanupEvidence(){
        Map<String,Object> out=new LinkedHashMap<String,Object>();
        out.put("schema",detachedRecentNormalProof!=null&&cleanupKnown()?"hepta.profile-task-cleanup.v2":"hepta.profile-task-cleanup.v1");
        out.put("generation",generation);out.put("display_id",display);
        out.put("target_sha256",target.sha256);out.put("user_id",target.profile.userId);out.put("user_serial",target.profile.serial);
        out.put("full_uid",target.fullUid);out.put("cleanup_known",cleanupKnown());out.put("live_tasks_absent",liveAbsent);
        out.put("recents_tasks_absent",recentsAbsent);out.put("foreign_tasks_present",foreignTasks);out.put("identity_unknown",identityUnknown);
        List<Map<String,Object>> owned=new ArrayList<Map<String,Object>>();
        if(leaf!=null){
            Map<String,Object> item=new LinkedHashMap<String,Object>();item.put("task_id",leaf.id);item.put("parent_task_id",leaf.parent);
            item.put("task_token_id",leafTokenId);item.put("user_id",leaf.user);item.put("user_serial",target.profile.serial);
            item.put("full_uid",leaf.uid);item.put("live_absent",liveAbsent);item.put("recents_absent",recentsAbsent);owned.add(item);
        }
        out.put("owned_tasks",owned);
        if(detachedRecentNormalProof!=null&&cleanupKnown())out.put("owned_detached_recent_removal",detachedRecentNormalProof);
        if(normalCleanupPhase!=null)out.put("normal_cleanup_phase",normalCleanupPhase.evidence());
        if(returnedLeafRetirementRead!=null)out.put("returned_leaf_retirement_read",returnedLeafRetirementRead.evidence());
        if(publicHistory!=null){Map<String,Object> history=publicHistory.evidence();out.put("public_foreign_recent_history",history);
            out.put("recents_absence_scope",PublicProfileRecentHistory.DETACHED_CUSTODY.equals(history.get("schema"))
                    ?PublicProfileRecentHistory.DETACHED_SCOPE:SelectedUnassignedRecents.CUSTODY.equals(history.get("schema"))
                    ?"owned_target_only_with_preserved_selected_unassigned_history"
                    :"hepta.public-profile-history-custody.v3".equals(history.get("schema"))
                    ?"owned_target_only_with_preserved_target_dormant_history"
                    :"hepta.public-profile-history-custody.v2".equals(history.get("schema"))
                    ?"owned_target_only_with_unrelated_physical_history_audited":"owned_target_only_with_foreign_history_preserved");}
        return Collections.unmodifiableMap(out);
    }
    public synchronized Map<String,Object> evidence(){
        Map<String,Object> out=new LinkedHashMap<String,Object>();
        out.put("schema","hepta.profile-owned-task.v1");out.put("generation",generation);out.put("request_id",requestId);
        out.put("target_sha256",target.sha256);out.put("display_id",display);out.put("prepared",prepared);
        out.put("dispatch_marked",dispatchMarked);out.put("start_fresh_success",startAccepted);
        out.put("root_create_attempted",rootAttempted);out.put("root_task_id",root==null?null:root.id);
        out.put("leaf_task_id",leaf==null?null:leaf.id);out.put("leaf_token_id",leafTokenId);
        out.put("root_removal_requested",rootRemoved);out.put("leaf_removal_requested",leafRemoved);
        out.put("recents_before_sha256",recentsBeforeSha);out.put("recents_after_sha256",recentsAfterSha);
        out.put("launch_task_id_override",false);out.put("preexisting_task_reparented",false);
        out.put("default_cross_profile_filters_modified",false);out.put("serialized_token_is_authority",false);
        out.put("personal_task_audit",personalAudit);
        out.put("last_leaf_validation",lastLeafValidation);
        out.put("permission_transient",permissionEvidence);
        out.put("permission_first_read_mismatch",firstPermissionReadMismatch());
        if(!physicalPresentationReadDiagnostics.isEmpty())
            out.put("physical_presentation_read_diagnostics",physicalPresentationReadDiagnostics);
        if(!initializationFocusReadDiagnostics.isEmpty())
            out.put("initialization_physical_focus_read_diagnostics",initializationFocusReadDiagnostics);
        if(!initializationChainReadDiagnostics.isEmpty())
            out.put("initialization_chain_read_diagnostics",initializationChainReadDiagnostics);
        if(!initializationTaskInfoReadDiagnostics.isEmpty())
            out.put("initialization_taskinfo_read_diagnostics",initializationTaskInfoReadDiagnostics);
        if(!initializationLeafCookieReadDiagnostics.isEmpty())
            out.put("initialization_leaf_cookie_read_diagnostics",initializationLeafCookieReadDiagnostics);
        if(!initializationFinishingRecentDiagnostics.isEmpty())
            out.put("initialization_finishing_recent_diagnostics",initializationFinishingRecentDiagnostics);
        if(!initializationFinishingDrainDiagnostics.isEmpty())
            out.put("initialization_finishing_drain",initializationFinishingDrainDiagnostics);
        if(publicHistory!=null)out.put("public_foreign_recent_history",publicHistory.evidence());
        out.put("cleanup",cleanupEvidence());return Collections.unmodifiableMap(out);
    }
    private ProfileInstallation actual(boolean ready)throws Exception{
        ProfileInstallation actual=platform.recheck(ready);
        need(target.same(actual),"PROFILE_INSTALLATION_IDENTITY_CHANGED");
        ProfileTaskPolicy.Activity facts=platform.resolvedLaunchActivity();
        if(facts!=null&&facts.targetActivity!=null){
            ProfileTaskAffinity current=ProfileTaskAffinity.current(target,facts);
            need(current.alias,"PROFILE_ALIAS_CURRENT_BINDING_REQUIRED");
            if(aliasLaunchBinding==null){
                need(!rootAttempted&&!dispatchMarked,"PROFILE_ALIAS_OWNER_BINDING_LATE");aliasLaunchBinding=current;
            }else need(aliasLaunchBinding.same(current),"PROFILE_ALIAS_OWNER_BINDING_CHANGED");
        }else need(aliasLaunchBinding==null,"PROFILE_ALIAS_CURRENT_BINDING_REQUIRED");
        return actual;
    }
    private void requirePrepared()throws Exception{
        ProfileTaskPolicy.Snapshot global=platform.snapshot();
        global.requireDedicatedEmpty(target);personalAudit=global.personalAudit(target,personal);
        List<BackgroundOwnedSingleTask.Task> roots=checked(platform.roots());
        need(roots.size()==1,"PROFILE_PREPARED_ROOT_CHANGED");requireRoot(roots.get(0),false);
        need(checked(platform.children(root.token)).isEmpty(),"PROFILE_PREPARED_ROOT_NOT_EMPTY");
        global.requireOnlyOwned(target,display,root.id,-1);
        if(publicHistory!=null)requireRecentEmpty(readRecents());
    }
    private static final class VerifiedPermissionPending extends Exception {
        private static final long serialVersionUID=1L;
        private VerifiedPermissionPending(){}
    }
    private BackgroundOwnedSingleTask.Task observeTree(boolean visible)throws Exception{
        try{return observeTreeSample(visible);}
        catch(VerifiedPermissionPending pending){throw new ProfileTaskPolicy.Refusal("PROFILE_PERMISSION_SETUP_REQUIRED");}
    }
    /** Retry only a typed, identity-stable presentation change while reading init/state.
     * Every retry re-reads the complete graph. The first live pair stays pinned even
     * before the first leaf claim; ordinary window, permission input and cleanup do not retry. */
    private BackgroundOwnedSingleTask.Task observeStateSample(boolean visible,long deadline,String deadlineCode)throws Exception{
        ProfilePermissionTransient.ReadChanged pinned=null;
        for(int attempt=0;attempt<3;attempt++){
            try{return observeTreeSample(visible,pinned);}
            catch(ProfilePermissionTransient.ReadChanged changed){
                if(changed.exitedRoot!=null){
                    // A discarded permission-to-App pair is not a first claim or a proof.
                    // Both samples must retain this coordinator's actual owned capabilities.
                    requireRootIdentity(changed.exitedRoot);requireRootIdentity(changed.root);
                    need(leaf!=null&&sameTask(leaf,changed.exitedLeaf)&&sameTask(leaf,changed.leaf)
                            &&changed.exitedLeaf.uid==target.fullUid&&changed.leaf.uid==target.fullUid,
                            "PROFILE_PERMISSION_LEAF_CHANGED_DURING_READ");
                }
                if(pinned==null)pinned=changed;else requirePinnedAttempt(pinned,changed);
                need(attempt<2,changed.code);
                platform.guard();long now=platform.now();
                need(now<deadline&&deadline-now>20,deadlineCode);platform.pause();
                platform.guard();actual(true);need(platform.now()<deadline,deadlineCode);
            }
        }
        throw new AssertionError("bounded state sampling exhausted");
    }

    private void recordPinnedReadRefusal(ProfilePermissionTransient.ReadChanged pinned,
            BackgroundOwnedSingleTask.Task currentRoot,BackgroundOwnedSingleTask.Task currentLeaf,
            int leafCount,String phase,ProfileTaskPolicy.Refusal refusal,Exception unavailable){
        Map<String,Object> detail=new LinkedHashMap<String,Object>(
                pinned.rejectedPair(phase,platform.now(),leafCount,currentRoot,currentLeaf,refusal.code));
        if(unavailable!=null)detail.put("leaf_read_failure_type",unavailable.getClass().getName());
        permissionReadRefusal=Collections.unmodifiableMap(detail);
    }
    private void requirePinnedAttempt(ProfilePermissionTransient.ReadChanged pinned,
            ProfilePermissionTransient.ReadChanged current)throws Exception{
        try{pinned.requireAttempt(current);}
        catch(ProfileTaskPolicy.Refusal refusal){
            if(pinned.sameRetainedRootLagCookieExit(target,root,leaf,rootCookie,launchCookie,current.root,current.leaf))return;
            recordPinnedReadRefusal(pinned,current.root,current.leaf,1,"state_attempt",refusal,null);
            throw refusal;
        }
    }
    private void requirePinnedLeaf(ProfilePermissionTransient.ReadChanged pinned,
            BackgroundOwnedSingleTask.Task currentRoot,BackgroundOwnedSingleTask.Task currentLeaf,int leafCount)throws Exception{
        try{pinned.requireLeaf(currentLeaf);}
        catch(ProfileTaskPolicy.Refusal refusal){
            recordPinnedReadRefusal(pinned,currentRoot,currentLeaf,leafCount,"state_leaf",refusal,null);
            throw refusal;
        }
    }
    private BackgroundOwnedSingleTask.Task observeTreeSample(boolean visible)throws Exception{
        return observeTreeSample(visible,null);
    }
    private BackgroundOwnedSingleTask.Task observeTreeSample(boolean visible,ProfilePermissionTransient.ReadChanged pinned)throws Exception{
        ProfileTaskPolicy.Snapshot global=platform.snapshot();personalAudit=global.personalAudit(target,personal);
        List<BackgroundOwnedSingleTask.Task> roots=checked(platform.roots());
        need(roots.size()==1,"PROFILE_DISPLAY_ROOT_CHANGED");
        List<BackgroundOwnedSingleTask.Task> pinnedChildren=null;boolean retainedRootLagCookieExit=false;
        if(pinned!=null){
            try{pinned.requireRoot(roots.get(0));}
            catch(ProfileTaskPolicy.Refusal refusal){
                // Finish this same retained-root read once, including on refusal,
                // so the final rejected pair is observable without another retry.
                try{pinnedChildren=checked(platform.children(root.token));}
                catch(Exception unavailable){
                    recordPinnedReadRefusal(pinned,roots.get(0),null,-1,"state_root",refusal,unavailable);
                    throw refusal;
                }
                BackgroundOwnedSingleTask.Task currentLeaf=pinnedChildren.size()==1?pinnedChildren.get(0):null;
                retainedRootLagCookieExit=pinnedChildren.size()==1&&pinned.sameRetainedRootLagCookieExit(
                        target,root,leaf,rootCookie,launchCookie,roots.get(0),currentLeaf);
                if(!retainedRootLagCookieExit){
                    recordPinnedReadRefusal(pinned,roots.get(0),currentLeaf,pinnedChildren.size(),"state_root",refusal,null);
                    throw refusal;
                }
            }
        }
        if(ProfilePermissionTransient.COMPONENT.equals(roots.get(0).top)){
            // A verified permission transient can retain ownership, never a business window.
            requireRootIdentity(roots.get(0));
            List<BackgroundOwnedSingleTask.Task> permissionChildren=pinnedChildren!=null?pinnedChildren:checked(platform.children(root.token));
            need(permissionChildren.size()==1,"PROFILE_FOREIGN_CHILD_TASK");
            BackgroundOwnedSingleTask.Task candidate=permissionChildren.get(0);
            if(pinned!=null&&!retainedRootLagCookieExit)requirePinnedLeaf(pinned,roots.get(0),candidate,permissionChildren.size());
            ProfilePermissionTransient.Proof permission=permissionForOwnedPair(roots.get(0),candidate,global);
            requireRootActivity(permission!=null,"permission_root_without_verified_leaf",roots.get(0),candidate);
            if(leaf==null){leaf=candidate;leafTokenId=UUID.randomUUID().toString();}
            else need(sameTask(leaf,candidate),"PROFILE_LEAF_TOKEN_CHANGED");
            global.requireOnlyOwned(target,display,root.id,candidate.id);
            if(publicHistory!=null)requireRecentOnlyOwned(readRecents(roots.get(0),candidate,global,permission),candidate.id);
            throw new VerifiedPermissionPending();
        }
        requireRoot(roots.get(0),true);
        List<BackgroundOwnedSingleTask.Task> children=pinnedChildren!=null?pinnedChildren:checked(platform.children(root.token));
        need(children.size()<=1,"PROFILE_FOREIGN_CHILD_TASK");
        if(children.isEmpty()){
            if(pinned!=null)requirePinnedLeaf(pinned,roots.get(0),null,0);
            need(leaf==null,"PROFILE_OWNED_LEAF_DISAPPEARED");
            global.requireOnlyOwned(target,display,root.id,-1);
            if(publicHistory!=null)requireRecentEmpty(readRecents());return null;
        }
        BackgroundOwnedSingleTask.Task candidate=children.get(0);
        if(pinned!=null&&!retainedRootLagCookieExit)requirePinnedLeaf(pinned,roots.get(0),candidate,children.size());
        requireLeaf(candidate,global);
        if(leaf==null){leaf=candidate;leafTokenId=UUID.randomUUID().toString();}
        else need(sameTask(leaf,candidate),"PROFILE_LEAF_TOKEN_CHANGED");
        global.requireOnlyOwned(target,display,root.id,candidate.id);
        if(publicHistory!=null)requireRecentOnlyOwned(readRecents(roots.get(0),candidate,global,null),candidate.id);
        if(visible&&(!candidate.running||!candidate.visible||candidate.activities<1))return null;
        return candidate;
    }
    /** Private read-only wait; no wire/JSON constructor and no task capability. */
    private static final class ReturnedEmptyLeafPending extends Exception {
        private static final long serialVersionUID=1L;
        private ReturnedEmptyLeafPending(){}
    }
    private static boolean emptyRetirementLeaf(BackgroundOwnedSingleTask.Task current){
        return current!=null&&current.activities==0&&current.base==null&&current.top==null
                &&current.topUid==-1&&!current.running&&!current.visible;
    }
    /** Read-only post-return presentation, never a running-leaf or absence proof. */
    private boolean finishingRetirementLeaf(BackgroundOwnedSingleTask.Task current){
        return current!=null&&current.activities>=0&&current.activities<=2048
                &&(current.base==null||inPackage(current.base))
                &&(current.top==null||inPackage(current.top))
                &&(current.topUid==-1||current.topUid==target.fullUid)
                &&(current.base==null||current.top==null||current.topUid==-1);
    }
    private void awaitReturnedFinishingLeaf(BackgroundOwnedSingleTask.Task currentRoot,
            BackgroundOwnedSingleTask.Task current,ProfileTaskPolicy.Snapshot global)throws Exception{
        CleanupPhase phase=normalCleanupPhase;
        need(phase!=null&&phase.generalAppLease,"PROFILE_GENERAL_FINISHING_LEAF_PHASE_REQUIRED");
        // Synchronous read inside the original synchronized retire call.
        // This branch cannot be borrowed outside its current, unreturned stage.
        need(Thread.holdsLock(this)&&phase.readStage==NormalReadStage.RECENTS_AND_DETACHED_CHECK
                &&phase.readStageEntered>=phase.sampleStarted&&phase.readStageReturned<0
                &&!phase.readStageSucceeded,"PROFILE_GENERAL_FINISHING_LEAF_READ_STAGE_REQUIRED");
        // Preserve this owner's live lease, original sample/deadline and actual return.
        phase.requireReturnedLeafRead(this);
        requireRoot(currentRoot,true);
        need(dispatchMarked&&startAccepted&&retiring&&!identityUnknown&&!cleanupKnown&&leaf!=null
                &&phase==normalCleanupPhase&&!rootDeleteAttempted
                &&finishingRetirementLeaf(current)&&sameTask(leaf,current)
                &&current.id>0&&current.id!=root.id&&!beforeIds.contains(current.id)
                &&current.token!=null&&!Objects.equals(root.token,current.token)
                &&current.display==display&&current.user==target.profile.userId&&current.parent==root.id
                &&current.uid==target.fullUid&&leaf.uid==current.uid
                &&inPackage(current.intentComponent)&&Objects.equals(current.intentComponent,leaf.intentComponent)
                &&inPackage(current.real)&&Objects.equals(current.real,leaf.real)
                &&(current.orig==null||inPackage(current.orig))&&Objects.equals(current.orig,leaf.orig),
                "PROFILE_RETIRE_FINISHING_LEAF_IDENTITY_CHANGED");
        ProfileTaskPolicy.Leaf actual=global.leaves.get(current.id);
        need(actual!=null&&actual.user==current.user&&actual.parent==root.id&&actual.display==display,
                "PROFILE_LEAF_NOT_IN_COMPLETE_GLOBAL_SNAPSHOT");
        global.requireOnlyOwned(target,display,currentRoot.id,current.id);
        requireNormalFresh();
        // Reuse only the existing whole-sample discard/wait signal. No current
        // recents, absence fact, root effect or renewed input authority escapes.
        throw new ReturnedEmptyLeafPending();
    }
    /** Discard-only after the original removal returned; never leaf absence.
     * TaskInfo may clear its component/top-UID fields before activity count,
     * running and visible settle. These lagging fields cannot authorize any
     * effect. The retained Binder/identity/global checks below must still pass;
     * the whole sample is then discarded before history or root deletion.
     * The strict emptyRetirementLeaf predicate and its other callers stay exact. */
    private static boolean clearedRetirementLeafPresentation(BackgroundOwnedSingleTask.Task current){
        return current!=null&&current.activities>=0&&current.base==null&&current.top==null
                &&current.topUid==-1;
    }
    private void awaitReturnedClearedLeafPresentation(BackgroundOwnedSingleTask.Task currentRoot,
            BackgroundOwnedSingleTask.Task current,ProfileTaskPolicy.Snapshot global)throws Exception{
        if(normalCleanupPhase!=null)normalCleanupPhase.requireReturnedLeafRead(this);
        else{
            need(returnedLeafRetirementRead!=null,"PROFILE_RETURNED_LEAF_READ_REQUIRES_ACTUAL_RETURN");
            returnedLeafRetirementRead.requireReturnedRead(this);
        }
        requireRoot(currentRoot,true);
        need(dispatchMarked&&startAccepted&&retiring&&!identityUnknown&&leaf!=null
                &&clearedRetirementLeafPresentation(current)&&sameTask(leaf,current)
                &&current.id>0&&current.id!=root.id&&!beforeIds.contains(current.id)
                &&current.token!=null&&!Objects.equals(root.token,current.token)
                &&current.display==display&&current.user==target.profile.userId&&current.parent==root.id
                &&current.uid==target.fullUid&&leaf.uid==current.uid
                &&inPackage(current.intentComponent)&&Objects.equals(current.intentComponent,leaf.intentComponent)
                &&inPackage(current.real)&&Objects.equals(current.real,leaf.real)
                &&(current.orig==null||inPackage(current.orig))&&Objects.equals(current.orig,leaf.orig),
                "PROFILE_RETIRE_EMPTY_LEAF_IDENTITY_CHANGED");
        ProfileTaskPolicy.Leaf actual=global.leaves.get(current.id);
        need(actual!=null&&actual.user==current.user&&actual.parent==root.id&&actual.display==display,
                "PROFILE_LEAF_NOT_IN_COMPLETE_GLOBAL_SNAPSHOT");
        global.requireOnlyOwned(target,display,currentRoot.id,current.id);
        requireNormalFresh();
        if(returnedLeafRetirementRead!=null)returnedLeafRetirementRead.discarded(this,"same_owned_post_remove_cleared_presentation");
        throw new ReturnedEmptyLeafPending();
    }
    /** Observation only after this owner's original leaf-removal call returned.
     * A surviving live leaf must be joined again to its current Binder pair.
     * A detached or unknown leaf never gains authority from retained task IDs. */
    private ProfileTaskPolicy.Recents readRetirementRecents(ProfileTaskPolicy.Snapshot global)throws Exception{
        if(publicHistory==null)return platform.recents();
        need(global!=null,"PROFILE_RETIRE_READ_GLOBAL_REQUIRED");
        if(leaf==null||!global.allIds.contains(leaf.id)){
            if(leaf!=null&&leafRemoveAttempted&&leafRemoved){
                long began=normalCleanupPhase!=null?normalCleanupPhase.sampleStarted
                        :returnedLeafRetirementRead==null?-1:returnedLeafRetirementRead.sampleStarted;
                if(began>=0){
                    String raw=platform.publicRecentsDump();
                    removeReturnedDetachedRecent(raw,global,began,retirementReadDeadline(ordinaryRetireDeadline),null);
                }
            }
            return readRecents();
        }
        need(retiring&&!identityUnknown&&root!=null&&leafRemoveAttempted&&leafRemoved,
                "PROFILE_RETIRE_READ_OWNER_UNAVAILABLE");
        List<BackgroundOwnedSingleTask.Task> roots=checked(platform.roots());
        need(roots.size()==1,"PROFILE_RETIRE_READ_ROOT_MISSING");
        BackgroundOwnedSingleTask.Task currentRoot=roots.get(0);requireRootIdentity(currentRoot);
        List<BackgroundOwnedSingleTask.Task> children=checked(platform.children(root.token));
        if(children.isEmpty()&&(normalCleanupPhase!=null||returnedLeafRetirementRead!=null)){
            // The earlier global snapshot may precede asynchronous leaf disappearance.
            // Discard the whole sample only after this object's actual returned call.
            if(normalCleanupPhase!=null)normalCleanupPhase.requireReturnedLeafRead(this);
            else returnedLeafRetirementRead.requireReturnedRead(this);
            requireRoot(currentRoot,true);
            global.requireOnlyOwned(target,display,currentRoot.id,leaf.id);
            requireNormalFresh();
            if(returnedLeafRetirementRead!=null)returnedLeafRetirementRead.discarded(this,"global_leaf_precedes_empty_children");
            throw new ReturnedEmptyLeafPending();
        }
        need(children.size()==1,"PROFILE_RETIRE_READ_LEAF_MISSING");
        BackgroundOwnedSingleTask.Task currentLeaf=children.get(0);
        need(sameTask(leaf,currentLeaf),"PROFILE_LEAF_TOKEN_CHANGED");
        if((normalCleanupPhase!=null||returnedLeafRetirementRead!=null)&&clearedRetirementLeafPresentation(currentLeaf))
            awaitReturnedClearedLeafPresentation(currentRoot,currentLeaf,global);
        if(normalCleanupPhase!=null&&normalCleanupPhase.generalAppLease&&finishingRetirementLeaf(currentLeaf))
            awaitReturnedFinishingLeaf(currentRoot,currentLeaf,global);
        ProfilePermissionTransient.Proof permission=permissionForOwnedPair(currentRoot,currentLeaf,global);
        if(permission==null){requireRoot(currentRoot,true);requireLeaf(currentLeaf,global);}
        global.requireOnlyOwned(target,display,currentRoot.id,currentLeaf.id);
        ProfileTaskPolicy.Recents recent=readRecents(currentRoot,currentLeaf,global,permission);
        if(permission!=null)permission.requireMatches(target,currentRoot,currentLeaf,platform.now());
        return recent;
    }
    private ProfileTaskPolicy.Recents readRecents()throws Exception{
        if(publicHistory==null)return platform.recents();
        if(publicHistory.requiresCurrentRead())return readCurrentRecents(root,leaf,null,false);
        String raw=platform.publicRecentsDump();
        try(ProfileTaskPolicy.Recents.Observation parsed=ProfileTaskPolicy.Recents.parseObservation(raw)){
            publicHistory.observeParsed(raw,parsed,target,root,leaf,display,platform.now());return parsed.result();
        }
    }
    private ProfileTaskPolicy.Recents readRecents(BackgroundOwnedSingleTask.Task currentRoot,
            BackgroundOwnedSingleTask.Task currentLeaf,ProfileTaskPolicy.Snapshot global,
            ProfilePermissionTransient.Proof permission)throws Exception{
        if(publicHistory==null)return platform.recents();
        if(publicHistory.requiresCurrentRead())return readCurrentRecents(currentRoot,currentLeaf,permission,initializationRecentProbe);
        String raw=platform.publicRecentsDump();
        try(ProfileTaskPolicy.Recents.Observation parsed=ProfileTaskPolicy.Recents.parseObservation(raw)){
            if(initializationRecentProbe)
                publicHistory.observeInitializationOwnedParsed(raw,parsed,target,currentRoot,currentLeaf,global,permission,display,platform.now());
            else publicHistory.observeOwnedParsed(raw,parsed,target,currentRoot,currentLeaf,global,permission,display,platform.now());
            return parsed.result();
        }
    }
    private ProfileTaskPolicy.Recents currentRecentsOnce(BackgroundOwnedSingleTask.Task currentRoot,
            BackgroundOwnedSingleTask.Task currentLeaf,ProfilePermissionTransient.Proof permission,
            boolean initialization,long began,long deadline)throws Exception{
        need(platform.now()>=began&&platform.now()-began<1500&&platform.now()<deadline,"PROFILE_PHYSICAL_READ_DEADLINE");
        try(PublicCurrentHistoryRead sameRead=PublicCurrentHistoryRead.open(platform,began,deadline)){
            ProfileTaskPolicy.Snapshot current=sameRead==null?platform.currentHistorySnapshot():sameRead.snapshot();
            String raw=platform.publicRecentsDump();
            try(ProfileTaskPolicy.Recents.Observation parsed=ProfileTaskPolicy.Recents.parseObservation(raw)){
                publicHistory.observeCurrentParsed(raw,parsed,target,currentRoot,currentLeaf,current,permission,display,
                        began,deadline,platform::now,initialization);return parsed.result();
            }
        }
    }
    /** Runtime only: one complete read, original interval and the existing
     * shared lifetime resample budget. No action/input is replayed. */
    private ProfileTaskPolicy.Recents readCurrentRecents(BackgroundOwnedSingleTask.Task currentRoot,
            BackgroundOwnedSingleTask.Task currentLeaf,ProfilePermissionTransient.Proof permission,boolean initialization)throws Exception{
        long began=platform.now(),deadline=platform.publicHistoryDeadline();
        try{return currentRecentsOnce(currentRoot,currentLeaf,permission,initialization,began,deadline);}
        catch(PhysicalPresentationReadChanged changed){
            try{
                need(Thread.holdsLock(this)&&changed.history==publicHistory&&!initialization&&!initializationRecentProbe
                        &&prepared&&dispatchMarked&&startAccepted&&!retiring&&!identityUnknown&&root!=null&&leaf!=null
                        &&currentRoot!=null&&currentLeaf!=null&&sameTask(root,currentRoot)&&root.uid==currentRoot.uid
                        &&sameTask(leaf,currentLeaf)&&leaf.uid==currentLeaf.uid,
                        "PROFILE_PHYSICAL_REPLACEMENT_LIVE_OWNER_REQUIRED");
                changed.requireReplacement(target,currentRoot,currentLeaf,display,began,deadline,platform.now());
                need(!initializationRecentResampleUsed,"PROFILE_INITIALIZATION_RESAMPLE_EXHAUSTED");
                initializationRecentResampleUsed=true;recordPhysicalPresentationRead(changed,"COMPLETE_REPLACEMENT_STARTED",false);
                platform.guard();actual(true);changed.requireReplacement(target,currentRoot,currentLeaf,display,began,deadline,platform.now());
                List<BackgroundOwnedSingleTask.Task> roots=checked(platform.roots());
                need(roots.size()==1,"PROFILE_PHYSICAL_REPLACEMENT_ROOT_COUNT");BackgroundOwnedSingleTask.Task freshRoot=roots.get(0);
                requireRootIdentity(freshRoot);
                List<BackgroundOwnedSingleTask.Task> children=checked(platform.children(freshRoot.token));
                need(children.size()==1,"PROFILE_PHYSICAL_REPLACEMENT_LEAF_COUNT");BackgroundOwnedSingleTask.Task freshLeaf=children.get(0);
                need(sameTask(leaf,freshLeaf)&&leaf.uid==freshLeaf.uid&&freshLeaf.uid==target.fullUid,"PROFILE_PHYSICAL_REPLACEMENT_LEAF_IDENTITY");
                ProfilePermissionTransient.Proof freshPermission=platform.permissionTransient(freshRoot,freshLeaf);
                changed.requireReplacement(target,freshRoot,freshLeaf,display,began,deadline,platform.now());
                ProfileTaskPolicy.Recents result=currentRecentsOnce(freshRoot,freshLeaf,freshPermission,false,began,deadline);
                platform.guard();actual(true);need(platform.now()-began<1500&&platform.now()<deadline,"PROFILE_PHYSICAL_READ_DEADLINE");
                recordPhysicalPresentationRead(changed,"STRICT_REPLACEMENT_COMPLETED",true);return result;
            }catch(Exception refused){
                publicHistory.refusePhysicalPresentation(changed,refused,platform.now());
                recordPhysicalPresentationRead(changed,"REPLACEMENT_REFUSED",false);throw refused;
            }
        }
    }
    private void recordPhysicalPresentationRead(PhysicalPresentationReadChanged changed,String stage,boolean complete){
        Map<String,Object> facts=new LinkedHashMap<String,Object>(changed.facts);
        facts.put("stage",stage);facts.put("replacement_complete",complete);facts.put("lifetime_resample_budget_used",initializationRecentResampleUsed);
        facts.put("input_replayed",false);facts.put("deadline_extended",false);facts.put("old_history_latch_cleared",false);
        facts.put("provides_input_or_cleanup_authority",false);physicalPresentationReadDiagnostics=Collections.unmodifiableMap(facts);
    }
    /** The reader supplies an entire new physical observation, not an old raw
     * string or an input operation. Owned/history changes retain the existing
     * one-resample lifetime budget. A newly created unrelated personal root
     * may discard one complete observation per call, under its original deadline. */
    interface PublicInitializationRead<T>{T read()throws Exception;}
    synchronized <T> T readPublicInitializationWithChainRetry(ProfileInstallation expected,int expectedDisplay,
            PublicInitializationRead<T> read,long deadline)throws Exception{
        return readPublicInitializationWithChainRetry(expected,expectedDisplay,read,deadline,false);
    }
    synchronized <T> T readPublicInitializationWithChainRetry(ProfileInstallation expected,int expectedDisplay,
            PublicInitializationRead<T> read,long deadline,boolean permissionExitRetryAllowed)throws Exception{
        return readPublicInitializationWithChainRetry(expected,expectedDisplay,read,deadline,permissionExitRetryAllowed,false);
    }
    synchronized <T> T readPublicInitializationWithChainRetry(ProfileInstallation expected,int expectedDisplay,
            PublicInitializationRead<T> read,long deadline,boolean permissionExitRetryAllowed,boolean taskInfoRetryAllowed)throws Exception{
        return readPublicInitializationWithChainRetry(expected,expectedDisplay,read,deadline,
                permissionExitRetryAllowed,taskInfoRetryAllowed,false);
    }
    synchronized <T> T readPublicInitializationWithChainRetry(ProfileInstallation expected,int expectedDisplay,
            PublicInitializationRead<T> read,long deadline,boolean permissionExitRetryAllowed,boolean taskInfoRetryAllowed,
            boolean permissionPairReadRetryAllowed)throws Exception{
        if(permissionPairReadRetryAllowed)
            need(expected instanceof ProfileTarget&&expected.profile.userId==10&&"ctrip.android.view".equals(expected.packageName),
                    "GENERAL_PERMISSION_PAIR_READ_SCOPE_INVALID");
        need(publicHistory!=null&&read!=null&&target.same(expected)&&display==expectedDisplay&&display>1
                &&prepared&&dispatchMarked&&startAccepted&&!retiring&&!identityUnknown&&root!=null&&leaf!=null
                &&initializationChainRetry==null&&initializationPermissionRetry==null&&initializationLeafCookieRetry==null
                &&initializationFinishingRecentRetry==null&&initializationTaskInfoRetry==null
                &&initializationFocusRetry==null&&!initializationRecentProbe,
                "PROFILE_INITIALIZATION_LIVE_OWNER_REQUIRED");
        platform.guard();actual(true);need(platform.now()<deadline,"PROFILE_PERMISSION_READ_DEADLINE");
        try{return read.read();}
        catch(PublicOwnGroupPhysicalFence.PhysicalFocusReadChanged changed){
            requireInitializationFocusPair(changed,changed.root,changed.leaf);
            long observed=platform.now();
            recordInitializationFocusRead(changed,observed,deadline,"REJECTED",false);
            // A newly created unrelated physical root discards only this
            // complete observation. It may spend one replacement per call,
            // independently of the lifetime budget for owned/history changes.
            // The replacement below has no catch, so continuous churn refuses.
            if(!changed.newPersonalTaskRead){
                need(!initializationRecentResampleUsed,"PROFILE_INITIALIZATION_RESAMPLE_EXHAUSTED");
                initializationRecentResampleUsed=true;
            }
            initializationFocusRetry=changed;
            try{
                platform.guard();actual(true);long now=platform.now();
                need(now>=observed&&now<deadline&&deadline-now>20,"PROFILE_PERMISSION_READ_DEADLINE");
                recordInitializationFocusRead(changed,observed,deadline,"RESAMPLE_REQUESTED",false);
                platform.pause();platform.guard();actual(true);
                need(platform.now()>=now&&platform.now()<deadline,"PROFILE_PERMISSION_READ_DEADLINE");
                // Discard every old raw read. This replacement has no catch,
                // additional budget, input retry, or authority to extend time.
                T result=read.read();
                platform.guard();actual(true);need(platform.now()<deadline,"PROFILE_PERMISSION_READ_DEADLINE");
                recordInitializationFocusRead(changed,observed,deadline,"REPLACEMENT_COMPLETE",true);
                return result;
            }finally{
                if(!Boolean.TRUE.equals(initializationFocusReadDiagnostics.get("replacement_complete")))
                    recordInitializationFocusRead(changed,observed,deadline,"REPLACEMENT_REFUSED",false);
                initializationFocusRetry=null;
            }
        }catch(PublicOwnGroupPhysicalFence.OwnedTaskInfoReadChanged changed){
            recordInitializationTaskInfoRead(changed,platform.now(),deadline,"REJECTED",false);
            if(!taskInfoRetryAllowed||!changed.replacementEligible)throw changed;
            requireInitializationTaskInfoPair(changed,changed.root,changed.leaf);
            long observed=platform.now();
            need(!initializationRecentResampleUsed,"PROFILE_INITIALIZATION_RESAMPLE_EXHAUSTED");
            initializationRecentResampleUsed=true;initializationTaskInfoRetry=changed;
            try{
                platform.guard();actual(true);long now=platform.now();
                need(now>=observed&&now<deadline&&deadline-now>20,"PROFILE_PERMISSION_READ_DEADLINE");
                recordInitializationTaskInfoRead(changed,observed,deadline,"RESAMPLE_REQUESTED",false);
                platform.pause();platform.guard();actual(true);
                need(platform.now()>=now&&platform.now()<deadline,"PROFILE_PERMISSION_READ_DEADLINE");
                // Discard every old dump and pair. No catch or second budget exists.
                T result=read.read();
                platform.guard();actual(true);need(platform.now()<deadline,"PROFILE_PERMISSION_READ_DEADLINE");
                recordInitializationTaskInfoRead(changed,observed,deadline,"REPLACEMENT_COMPLETE",true);
                return result;
            }finally{
                if(!Boolean.TRUE.equals(initializationTaskInfoReadDiagnostics.get("replacement_complete")))
                    recordInitializationTaskInfoRead(changed,observed,deadline,"REPLACEMENT_REFUSED",false);
                initializationTaskInfoRetry=null;
            }
        }catch(PublicOwnGroupPhysicalFence.OwnedRecentChainReadChanged changed){
            // A current verified permission pair may discard an earlier raw
            // recents chain only inside the original APP_READY prepare_state
            // read admission. It shares the existing lifetime budget below.
            if(changed.permissionPairReadChanged&&!permissionExitRetryAllowed)throw changed;
            requireInitializationChainPair(changed,changed.root,changed.leaf);
            long observed=platform.now();
            recordInitializationChainRead(changed,observed,deadline,"REJECTED",false);
            need(!initializationRecentResampleUsed,"PROFILE_INITIALIZATION_RESAMPLE_EXHAUSTED");
            // A consumed budget remains consumed even if the replacement fails.
            initializationRecentResampleUsed=true;initializationChainRetry=changed;
            try{
                platform.guard();actual(true);long now=platform.now();
                need(now>=observed&&now<deadline&&deadline-now>20,"PROFILE_PERMISSION_READ_DEADLINE");
                recordInitializationChainRead(changed,observed,deadline,"RESAMPLE_REQUESTED",false);
                platform.pause();platform.guard();actual(true);
                need(platform.now()>=now&&platform.now()<deadline,"PROFILE_PERMISSION_READ_DEADLINE");
                // There is no catch around this second full read.
                T result=read.read();
                platform.guard();actual(true);need(platform.now()<deadline,"PROFILE_PERMISSION_READ_DEADLINE");
                recordInitializationChainRead(changed,observed,deadline,"REPLACEMENT_COMPLETE",true);
                return result;
            }finally{
                if(!Boolean.TRUE.equals(initializationChainReadDiagnostics.get("replacement_complete")))
                    recordInitializationChainRead(changed,observed,deadline,"REPLACEMENT_REFUSED",false);
                initializationChainRetry=null;
            }
        }catch(ProfilePermissionTransient.RetainedLeafCookieReadChanged changed){
            if(!permissionExitRetryAllowed)throw changed;
            // Only this retained owner's actual cookies may bind the rejected
            // platform pair. The whole physical read has already been discarded
            // after its original final topology/deadline guards.
            ProfilePermissionTransient.RetainedLeafCookieReplacement pinned=changed.bindRetained(
                    this,target,root,leaf,rootCookie,launchCookie);
            requireRootIdentity(changed.beforeRoot);requireRootIdentity(changed.root);
            need(!initializationRecentResampleUsed,"PROFILE_INITIALIZATION_RESAMPLE_EXHAUSTED");
            initializationRecentResampleUsed=true;initializationLeafCookieRetry=pinned;
            long observed=platform.now();
            recordInitializationLeafCookieRead(changed,observed,deadline,"RESAMPLE_REQUESTED",false,pinned);
            try{
                platform.guard();actual(true);long now=platform.now();
                need(now>=observed&&now<deadline&&deadline-now>20,"PROFILE_PERMISSION_READ_DEADLINE");
                platform.pause();platform.guard();actual(true);
                need(platform.now()>=now&&platform.now()<deadline,"PROFILE_PERMISSION_READ_DEADLINE");
                // One entire new framework/window/activities/Recents read.
                // No second catch, launch, input or permission effect exists.
                T result=read.read();
                platform.guard();actual(true);need(platform.now()<deadline,"PROFILE_PERMISSION_READ_DEADLINE");
                recordInitializationLeafCookieRead(changed,observed,deadline,"REPLACEMENT_COMPLETE",true,pinned);
                return result;
            }finally{
                if(!Boolean.TRUE.equals(initializationLeafCookieReadDiagnostics.get("replacement_complete")))
                    recordInitializationLeafCookieRead(changed,observed,deadline,"REPLACEMENT_REFUSED",false,pinned);
                initializationLeafCookieRetry=null;
            }
        }catch(ProfilePermissionTransient.ReadChanged changed){
            if(!permissionExitRetryAllowed&&!permissionPairReadRetryAllowed)throw changed;
            // Only the broker's APP_READY prepare_state gates opt into this pair.
            // The reader completed its final topology/clock guards before this
            // typed signal; none of its raw observations may be reused.
            ProfilePermissionTransient.ReadChanged pinned=changed.readyConfirmationExit(target);
            requireRootIdentity(pinned.exitedRoot);requireRootIdentity(pinned.root);
            need(leaf!=null&&sameTask(leaf,pinned.exitedLeaf)&&sameTask(leaf,pinned.leaf)
                    &&pinned.exitedLeaf.uid==target.fullUid&&pinned.leaf.uid==target.fullUid,
                    "PROFILE_PERMISSION_LEAF_CHANGED_DURING_READ");
            need(!initializationRecentResampleUsed,"PROFILE_INITIALIZATION_RESAMPLE_EXHAUSTED");
            initializationRecentResampleUsed=true;initializationPermissionRetry=pinned;
            try{
                platform.guard();actual(true);long now=platform.now();
                need(now<deadline&&deadline-now>20,"PROFILE_PERMISSION_READ_DEADLINE");
                platform.pause();platform.guard();actual(true);
                need(platform.now()>=now&&platform.now()<deadline,"PROFILE_PERMISSION_READ_DEADLINE");
                // The callback starts a new complete framework/windows/recents
                // read. There is no catch or second retry around this call.
                T result=read.read();
                platform.guard();actual(true);need(platform.now()<deadline,"PROFILE_PERMISSION_READ_DEADLINE");
                return result;
            }finally{initializationPermissionRetry=null;}
        }catch(PublicOwnGroupPhysicalFence.FinishingOwnedRecentRead changed){
            if(!permissionExitRetryAllowed)throw changed;
            // The old row is still rejected. Only an APP_READY initialization
            // call may discard it and spend the same lifetime read budget.
            requireInitializationFinishingPair(changed,changed.root,changed.leaf);
            long observed=platform.now();
            recordInitializationFinishingRecent(changed,observed,deadline,"REJECTED",false);
            need(!initializationRecentResampleUsed,"PROFILE_INITIALIZATION_RESAMPLE_EXHAUSTED");
            initializationRecentResampleUsed=true;initializationFinishingRecentRetry=changed;
            try{
                platform.guard();actual(true);long now=platform.now();
                need(now>=observed&&now<deadline&&deadline-now>20,"PROFILE_PERMISSION_READ_DEADLINE");
                recordInitializationFinishingRecent(changed,observed,deadline,"RESAMPLE_REQUESTED",false);
                platform.pause();platform.guard();actual(true);
                need(platform.now()>=now&&platform.now()<deadline,"PROFILE_PERMISSION_READ_DEADLINE");
                // No catch around the replacement: every raw source is read
                // again and all normal physical/history guards must succeed.
                T result=read.read();
                platform.guard();actual(true);need(platform.now()<deadline,"PROFILE_PERMISSION_READ_DEADLINE");
                recordInitializationFinishingRecent(changed,observed,deadline,"REPLACEMENT_COMPLETE",true);
                return result;
            }finally{
                if(!Boolean.TRUE.equals(initializationFinishingRecentDiagnostics.get("replacement_complete")))
                    recordInitializationFinishingRecent(changed,observed,deadline,"REPLACEMENT_REFUSED",false);
                initializationFinishingRecentRetry=null;
            }
        }
    }
    private void requireInitializationFocusPair(PublicOwnGroupPhysicalFence.PhysicalFocusReadChanged changed,
            BackgroundOwnedSingleTask.Task currentRoot,BackgroundOwnedSingleTask.Task currentLeaf)throws Exception{
        need(changed!=null&&changed.target.same(target)&&changed.display==display&&root!=null&&leaf!=null,
                "PROFILE_INITIALIZATION_FOCUS_IDENTITY");
        requireRootIdentity(changed.root);requireRootIdentity(currentRoot);
        need(sameTask(root,changed.root)&&root.uid==changed.root.uid&&sameTask(changed.root,currentRoot)
                &&changed.root.uid==currentRoot.uid&&sameTask(leaf,changed.leaf)&&changed.leaf.uid==target.fullUid
                &&sameTask(changed.leaf,currentLeaf)&&currentLeaf.uid==target.fullUid,
                "PROFILE_INITIALIZATION_FOCUS_IDENTITY");
        changed.global.requireOnlyOwned(target,display,changed.root.id,changed.leaf.id);
    }
    private void recordInitializationFocusRead(PublicOwnGroupPhysicalFence.PhysicalFocusReadChanged changed,
            long observed,long deadline,String stage,boolean complete){
        Map<String,Object> out=new LinkedHashMap<String,Object>();
        out.put("schema","hepta.profile-initialization-physical-focus-read.v1");
        boolean newObservation="REJECTED".equals(stage)&&(changed.newPersonalTaskRead
                ||Boolean.TRUE.equals(initializationFocusReadDiagnostics.get("new_personal_task_observation_reread")));
        out.put("first_rejected_sample",newObservation||initializationFocusReadDiagnostics.isEmpty()?changed.facts:
                initializationFocusReadDiagnostics.get("first_rejected_sample"));
        out.put("first_observed_elapsed_ms",newObservation||initializationFocusReadDiagnostics.isEmpty()?observed:
                initializationFocusReadDiagnostics.get("first_observed_elapsed_ms"));
        out.put("original_deadline_elapsed_ms",newObservation||initializationFocusReadDiagnostics.isEmpty()?deadline:
                initializationFocusReadDiagnostics.get("original_deadline_elapsed_ms"));
        out.put("new_personal_task_observation_reread",changed.newPersonalTaskRead);
        out.put("maximum_complete_reads_in_call",2);out.put("deadline_extended",false);
        out.put("stage",stage);out.put("lifetime_resample_budget_used",initializationRecentResampleUsed);
        out.put("replacement_complete",complete);out.put("discarded_sample_accepted",false);
        out.put("serialized_evidence_is_authority",false);out.put("allows_input_or_cleanup",false);
        initializationFocusReadDiagnostics=Collections.unmodifiableMap(out);
    }
    private void requireInitializationTaskInfoPair(PublicOwnGroupPhysicalFence.OwnedTaskInfoReadChanged changed,
            BackgroundOwnedSingleTask.Task currentRoot,BackgroundOwnedSingleTask.Task currentLeaf)throws Exception{
        need(changed!=null&&changed.replacementEligible&&changed.target.same(target)&&changed.display==display
                &&root!=null&&leaf!=null,"PROFILE_INITIALIZATION_TASKINFO_IDENTITY");
        requireRootIdentity(changed.root);requireRootIdentity(currentRoot);
        need(sameTask(root,changed.root)&&root.uid==changed.root.uid&&sameTask(changed.root,currentRoot)
                &&changed.root.uid==currentRoot.uid&&sameTask(leaf,changed.leaf)&&changed.leaf.uid==target.fullUid
                &&sameTask(changed.leaf,currentLeaf)&&currentLeaf.uid==target.fullUid,
                "PROFILE_INITIALIZATION_TASKINFO_IDENTITY");
        changed.global.requireOnlyOwned(target,display,changed.root.id,changed.leaf.id);
    }
    private void recordInitializationTaskInfoRead(PublicOwnGroupPhysicalFence.OwnedTaskInfoReadChanged changed,
            long observed,long deadline,String stage,boolean complete){
        Map<String,Object> out=new LinkedHashMap<String,Object>();
        out.put("schema","hepta.profile-initialization-taskinfo-read.v1");
        out.put("first_rejected_sample",initializationTaskInfoReadDiagnostics.isEmpty()?changed.facts:
                initializationTaskInfoReadDiagnostics.get("first_rejected_sample"));
        out.put("first_observed_elapsed_ms",initializationTaskInfoReadDiagnostics.isEmpty()?observed:
                initializationTaskInfoReadDiagnostics.get("first_observed_elapsed_ms"));
        out.put("original_deadline_elapsed_ms",initializationTaskInfoReadDiagnostics.isEmpty()?deadline:
                initializationTaskInfoReadDiagnostics.get("original_deadline_elapsed_ms"));
        out.put("stage",stage);out.put("lifetime_resample_budget_used",initializationRecentResampleUsed);
        out.put("replacement_complete",complete);out.put("discarded_sample_accepted",false);
        out.put("serialized_evidence_is_authority",false);out.put("allows_input_or_cleanup",false);
        initializationTaskInfoReadDiagnostics=Collections.unmodifiableMap(out);
    }
    private void recordInitializationLeafCookieRead(ProfilePermissionTransient.RetainedLeafCookieReadChanged changed,
            long observed,long deadline,String stage,boolean complete,
            ProfilePermissionTransient.RetainedLeafCookieReplacement pinned){
        Map<String,Object> out=new LinkedHashMap<String,Object>();
        out.put("schema","hepta.profile-initialization-leaf-cookie-read.v1");
        out.put("target_sha256",target.sha256);out.put("root_task_id",changed.root.id);out.put("leaf_task_id",changed.leaf.id);
        out.put("first_observed_elapsed_ms",observed);out.put("original_deadline_elapsed_ms",deadline);
        out.put("stage",stage);out.put("lifetime_resample_budget_used",initializationRecentResampleUsed);
        out.put("replacement_complete",complete);out.put("root_launch_cookie_retired_in_replacement",pinned.rootLaunchRetired());
        out.put("discarded_sample_accepted",false);out.put("permissions_changed_proven",false);
        out.put("serialized_evidence_is_authority",false);out.put("allows_input_or_cleanup",false);
        initializationLeafCookieReadDiagnostics=Collections.unmodifiableMap(out);
    }
    private void requireInitializationFinishingPair(PublicOwnGroupPhysicalFence.FinishingOwnedRecentRead changed,
            BackgroundOwnedSingleTask.Task currentRoot,BackgroundOwnedSingleTask.Task currentLeaf)throws Exception{
        need(changed!=null&&root!=null&&leaf!=null,"PROFILE_INITIALIZATION_FINISHING_IDENTITY");
        requireRootIdentity(changed.root);requireRootIdentity(currentRoot);
        need(sameTask(root,changed.root)&&root.uid==changed.root.uid&&sameTask(changed.root,currentRoot)
                &&changed.root.uid==currentRoot.uid
                &&sameTask(leaf,changed.leaf)&&changed.leaf.uid==target.fullUid
                &&sameTask(changed.leaf,currentLeaf)&&currentLeaf.uid==target.fullUid,
                "PROFILE_INITIALIZATION_FINISHING_IDENTITY");
    }
    private void recordInitializationFinishingRecent(PublicOwnGroupPhysicalFence.FinishingOwnedRecentRead changed,
            long observed,long deadline,String stage,boolean complete){
        Map<String,Object> out=new LinkedHashMap<String,Object>();
        out.put("schema","hepta.profile-initialization-finishing-recent-read.v1");
        out.put("target_sha256",target.sha256);out.put("root_task_id",changed.root.id);out.put("leaf_task_id",changed.leaf.id);
        out.put("activity_record_sha256",ProfileIdentity.sha(changed.activityRecord));
        out.put("first_observed_elapsed_ms",initializationFinishingRecentDiagnostics.isEmpty()?observed:
                initializationFinishingRecentDiagnostics.get("first_observed_elapsed_ms"));
        out.put("original_deadline_elapsed_ms",initializationFinishingRecentDiagnostics.isEmpty()?deadline:
                initializationFinishingRecentDiagnostics.get("original_deadline_elapsed_ms"));
        out.put("stage",stage);out.put("lifetime_resample_budget_used",initializationRecentResampleUsed);
        out.put("replacement_complete",complete);out.put("discarded_sample_accepted",false);
        out.put("discarded_physical_audit_complete",false);out.put("serialized_evidence_is_authority",false);
        out.put("allows_input_or_cleanup",false);
        initializationFinishingRecentDiagnostics=Collections.unmodifiableMap(out);
    }
    private void requireInitializationChainPair(PublicOwnGroupPhysicalFence.OwnedRecentChainReadChanged changed,
            BackgroundOwnedSingleTask.Task currentRoot,BackgroundOwnedSingleTask.Task currentLeaf)throws Exception{
        need(changed!=null&&root!=null&&leaf!=null,"PROFILE_INITIALIZATION_CHAIN_IDENTITY");
        requireRootIdentity(changed.root);requireRootIdentity(currentRoot);
        // Launch cookies belong to the activity admission, not to the retained task.
        // Android may remove them while the same owned task finishes its splash activity.
        // Both root samples still require our root cookie; both leaf samples must keep
        // the retained actual token, complete task tuple and installed target UID.
        need(sameTask(root,changed.root)&&root.uid==changed.root.uid&&sameTask(changed.root,currentRoot)
                &&changed.root.uid==currentRoot.uid
                &&sameTask(leaf,changed.leaf)&&changed.leaf.uid==target.fullUid
                &&sameTask(changed.leaf,currentLeaf)&&currentLeaf.uid==target.fullUid,
                "PROFILE_INITIALIZATION_CHAIN_IDENTITY");
    }
    private void recordInitializationChainRead(PublicOwnGroupPhysicalFence.OwnedRecentChainReadChanged changed,
            long observed,long deadline,String stage,boolean complete){
        Map<String,Object> out=new LinkedHashMap<String,Object>();
        out.put("schema","hepta.profile-initialization-chain-read.v1");
        out.put("first_rejected_sample",initializationChainReadDiagnostics.isEmpty()?changed.facts:
                initializationChainReadDiagnostics.get("first_rejected_sample"));
        out.put("first_observed_elapsed_ms",initializationChainReadDiagnostics.isEmpty()?observed:
                initializationChainReadDiagnostics.get("first_observed_elapsed_ms"));
        out.put("original_deadline_elapsed_ms",initializationChainReadDiagnostics.isEmpty()?deadline:
                initializationChainReadDiagnostics.get("original_deadline_elapsed_ms"));
        out.put("stage",stage);out.put("lifetime_resample_budget_used",initializationRecentResampleUsed);
        out.put("replacement_complete",complete);out.put("discarded_sample_accepted",false);
        out.put("serialized_evidence_is_authority",false);out.put("allows_input_or_cleanup",false);
        initializationChainReadDiagnostics=Collections.unmodifiableMap(out);
    }
    /** Observation-only callback over this owner's freshly revalidated live pair.
     * It cannot be reconstructed from a task ID, wire, or historical cleanup receipt. */
    interface PublicInitializationAudit {
        Map<Integer,String> read(ProfileTaskPolicy.Snapshot global,BackgroundOwnedSingleTask.Task root,
                BackgroundOwnedSingleTask.Task leaf,ProfilePermissionTransient.Proof permission,long observed)throws Exception;
    }
    synchronized Map<Integer,String> readPublicInitializationAudit(ProfileInstallation expected,int expectedDisplay,
            PublicInitializationAudit audit,long deadline)throws Exception{
        return readPublicInitializationAudit(expected,expectedDisplay,audit,deadline,false);
    }
    synchronized Map<Integer,String> readPublicInitializationAudit(ProfileInstallation expected,int expectedDisplay,
            PublicInitializationAudit audit,long deadline,boolean finishingRetryAllowed)throws Exception{
        return readPublicInitializationAudit(expected,expectedDisplay,audit,deadline,finishingRetryAllowed,false);
    }
    synchronized Map<Integer,String> readPublicInitializationAudit(ProfileInstallation expected,int expectedDisplay,
            PublicInitializationAudit audit,long deadline,boolean finishingRetryAllowed,boolean taskInfoRetryAllowed)throws Exception{
        need(publicHistory!=null&&audit!=null&&target.same(expected)&&display==expectedDisplay&&display>1
                &&prepared&&dispatchMarked&&startAccepted&&!retiring&&!identityUnknown&&root!=null&&leaf!=null,
                "PROFILE_INITIALIZATION_LIVE_OWNER_REQUIRED");
        long began=platform.now();need(began<deadline,"PROFILE_PERMISSION_READ_DEADLINE");
        platform.guard();actual(true);
        ProfileTaskPolicy.Snapshot global=platform.snapshot();
        List<BackgroundOwnedSingleTask.Task> roots=checked(platform.roots());
        need(roots.size()==1,"PROFILE_DISPLAY_ROOT_CHANGED");
        BackgroundOwnedSingleTask.Task currentRoot=roots.get(0);requireRootIdentity(currentRoot);
        List<BackgroundOwnedSingleTask.Task> children=checked(platform.children(root.token));
        need(children.size()==1,"PROFILE_FOREIGN_CHILD_TASK");
        BackgroundOwnedSingleTask.Task currentLeaf=children.get(0);
        need(sameTask(leaf,currentLeaf)&&leaf.uid==currentLeaf.uid,"PROFILE_LEAF_TOKEN_CHANGED");
        if(initializationChainRetry!=null)requireInitializationChainPair(initializationChainRetry,currentRoot,currentLeaf);
        if(initializationFocusRetry!=null)requireInitializationFocusPair(initializationFocusRetry,currentRoot,currentLeaf);
        if(initializationFinishingRecentRetry!=null)requireInitializationFinishingPair(initializationFinishingRecentRetry,currentRoot,currentLeaf);
        if(initializationTaskInfoRetry!=null)requireInitializationTaskInfoPair(initializationTaskInfoRetry,currentRoot,currentLeaf);
        if(initializationPermissionRetry!=null){
            initializationPermissionRetry.requireRoot(currentRoot);initializationPermissionRetry.requireLeaf(currentLeaf);
        }
        if(initializationLeafCookieRetry!=null)
            initializationLeafCookieRetry.requirePair(this,currentRoot,currentLeaf);
        ProfilePermissionTransient.Proof permission=permissionForOwnedPair(currentRoot,currentLeaf,global);
        if(permission==null){requireRoot(currentRoot,true);requireLeaf(currentLeaf,global);}
        global.requireOnlyOwned(target,display,currentRoot.id,currentLeaf.id);
        long observed=platform.now();need(observed>=began&&observed<deadline,"PROFILE_PERMISSION_READ_DEADLINE");
        Map<Integer,String> result=null;
        PublicOwnGroupPhysicalFence.OwnedRecentChainReadChanged deferred=null;
        PublicOwnGroupPhysicalFence.FinishingOwnedRecentRead finishingDeferred=null;
        PublicOwnGroupPhysicalFence.OwnedTaskInfoReadChanged taskInfoDeferred=null;
        PublicOwnGroupPhysicalFence.PhysicalFocusReadChanged focusDeferred=null;
        try{result=audit.read(global,currentRoot,currentLeaf,permission,observed);}
        catch(PublicOwnGroupPhysicalFence.PhysicalFocusReadChanged changed){
            need(changed.root==currentRoot&&changed.leaf==currentLeaf,"PROFILE_INITIALIZATION_FOCUS_SAMPLE_DIFFERENT");
            requireInitializationFocusPair(changed,currentRoot,currentLeaf);focusDeferred=changed;
        }catch(PublicOwnGroupPhysicalFence.OwnedRecentChainReadChanged changed){
            need(changed.root==currentRoot&&changed.leaf==currentLeaf,"PROFILE_INITIALIZATION_CHAIN_SAMPLE_DIFFERENT");
            deferred=changed;
        }catch(PublicOwnGroupPhysicalFence.FinishingOwnedRecentRead changed){
            if(!finishingRetryAllowed)throw changed;
            need(changed.permission==permission&&changed.root==currentRoot&&changed.leaf==currentLeaf,
                    "PROFILE_INITIALIZATION_FINISHING_SAMPLE_DIFFERENT");
            // Preserve the exact live proof from this read, never a
            // serialized or earlier permission observation.
            if(permission!=null)permission.requireMatches(target,currentRoot,currentLeaf,platform.now());
            finishingDeferred=changed;
        }catch(PublicOwnGroupPhysicalFence.OwnedTaskInfoReadChanged changed){
            need(changed.root==currentRoot&&changed.leaf==currentLeaf&&changed.target.same(target)
                    &&changed.display==display,"PROFILE_INITIALIZATION_TASKINFO_SAMPLE_DIFFERENT");
            recordInitializationTaskInfoRead(changed,platform.now(),deadline,"REJECTED",false);
            if(!taskInfoRetryAllowed||!changed.replacementEligible)throw changed;
            requireInitializationTaskInfoPair(changed,currentRoot,currentLeaf);
            taskInfoDeferred=changed;
        }
        platform.guard();actual(true);
        need(platform.now()>=observed&&platform.now()<deadline,"PROFILE_PERMISSION_READ_DEADLINE");
        if(deferred!=null)throw deferred;
        if(finishingDeferred!=null)throw finishingDeferred;
        if(taskInfoDeferred!=null)throw taskInfoDeferred;
        if(focusDeferred!=null)throw focusDeferred;
        return result;
    }
    /** One read-only resample before a preparation response. The caller still
     * holds the original authenticated request and has issued no input authority.
     * A rejected sample is never committed, replayed, or used for cleanup. */
    public synchronized void verifyPublicInitializationRecentHistory(long deadline)throws Exception{
        need(publicHistory!=null&&prepared&&dispatchMarked&&startAccepted&&!retiring&&!identityUnknown
                &&root!=null&&leaf!=null&&!initializationRecentProbe,"PROFILE_INITIALIZATION_LIVE_OWNER_REQUIRED");
        platform.guard();actual(true);
        need(platform.now()<deadline,"PROFILE_PERMISSION_READ_DEADLINE");
        try{
            initializationRecentProbe=!initializationRecentResampleUsed;
            try{verifyPublicRecentHistory();}
            catch(InitializationRecentReadChanged changed){
                initializationRecentProbe=false;initializationRecentResampleUsed=true;
                requireRootIdentity(changed.root);
                need(leaf!=null&&sameTask(leaf,changed.leaf)&&changed.leaf.uid==target.fullUid,
                        "PROFILE_INITIALIZATION_RECENT_LEAF_CHANGED");
                platform.guard();actual(true);long now=platform.now();
                need(now<deadline&&deadline-now>20,"PROFILE_PERMISSION_READ_DEADLINE");
                platform.pause();platform.guard();actual(true);
                need(platform.now()<deadline,"PROFILE_PERMISSION_READ_DEADLINE");
                // No second exception is caught: the new graph and new raw census
                // pass the unchanged strict history path, or its failure is latched.
                verifyPublicRecentHistory();
            }catch(ProfilePermissionTransient.ReadChanged changed){
                // The response may straddle an owned permission-to-target exit.
                // The rejected pair grants no proof; use the existing exact exit
                // classification and the same lifetime resample budget as history.
                ProfilePermissionTransient.ReadChanged pinned=changed.readyConfirmationExit(target);
                need(!initializationRecentResampleUsed,"PROFILE_INITIALIZATION_RESAMPLE_EXHAUSTED");
                initializationRecentProbe=false;initializationRecentResampleUsed=true;
                requireRootIdentity(pinned.exitedRoot);requireRootIdentity(pinned.root);
                need(leaf!=null&&sameTask(leaf,pinned.exitedLeaf)&&sameTask(leaf,pinned.leaf)
                        &&pinned.exitedLeaf.uid==target.fullUid&&pinned.leaf.uid==target.fullUid,
                        "PROFILE_PERMISSION_LEAF_CHANGED_DURING_READ");
                platform.guard();actual(true);long now=platform.now();
                need(now<deadline&&deadline-now>20,"PROFILE_PERMISSION_READ_DEADLINE");
                platform.pause();platform.guard();actual(true);
                need(platform.now()<deadline,"PROFILE_PERMISSION_READ_DEADLINE");
                // A single new complete graph must match the after-pair before
                // strict global/leaf/history checks. No replacement is retried.
                observeTreeSample(false,pinned);
            }
            platform.guard();actual(true);need(platform.now()<deadline,"PROFILE_PERMISSION_READ_DEADLINE");
        }finally{initializationRecentProbe=false;}
    }
    public synchronized void verifyPublicRecentHistory()throws Exception{
        if(publicHistory==null)return;
        if(root==null||leaf==null){readRecents();return;}
        // Broker responses have no current pair to carry: re-read the unchanged
        // complete owner validators. A permission observation is read-only only.
        try{observeTreeSample(false);}catch(VerifiedPermissionPending observed){/* History was fully checked above. */}
    }
    private Set<Integer> recentIds(ProfileTaskPolicy.Recents recent){return publicHistory==null?recent.ids:publicHistory.observedIds();}
    private void requireRecentEmpty(ProfileTaskPolicy.Recents recent)throws Exception{
        if(publicHistory==null)recent.requireDedicatedEmpty(target);
        else need(leaf==null||!publicHistory.observedIds().contains(leaf.id),"PUBLIC_HISTORY_OWNED_TARGET_RECENT_REMAINS");
    }
    private void requireRecentOnlyOwned(ProfileTaskPolicy.Recents recent,int id)throws Exception{
        if(publicHistory==null)recent.requireOnlyOwned(target,id);
        else need(id<0||leaf!=null&&leaf.id==id,"PUBLIC_HISTORY_OWNED_TARGET_UNBOUND");
    }
    private void requireRoot(BackgroundOwnedSingleTask.Task current,boolean mayHaveActivities)throws Exception{
        requireRootIdentity(current);
        if(!mayHaveActivities)need(current.activities==0&&!current.running&&!current.visible
                &&current.base==null&&current.top==null&&current.topUid==-1,"PROFILE_ROOT_NOT_EMPTY");
        else requireRootActivity((current.base==null||inPackage(current.base))&&(current.top==null||inPackage(current.top))
                &&(current.topUid==-1||current.topUid==target.fullUid),"root_activity",current,null);
    }
    private void requireRootActivity(boolean allowed,String phase,BackgroundOwnedSingleTask.Task current,
            BackgroundOwnedSingleTask.Task candidate)throws Exception{
        if(!allowed&&firstRootRefusal.isEmpty()){
            Map<String,Object> detail=new LinkedHashMap<String,Object>();
            detail.put("schema","hepta.profile-first-root-refusal.v1");detail.put("phase",phase);
            detail.put("refusal_code","PROFILE_ROOT_FOREIGN_ACTIVITY");
            detail.put("generation",generation);detail.put("request_id",requestId);
            detail.put("target_sha256",target.sha256);detail.put("expected_display_id",display);
            detail.put("expected_target_user_id",target.profile.userId);detail.put("expected_target_full_uid",target.fullUid);
            detail.put("serialized_evidence_is_authority",false);detail.put("allows_input_or_model_resumption",false);
            try{
                detail.put("observed_elapsed_ms",platform.now());detail.put("during_retirement",retiring);
                detail.put("root",rootRefusalTask(current,root));
                detail.put("candidate_read_in_this_path",candidate!=null);
                detail.put("candidate",rootRefusalTask(candidate,leaf));
                detail.put("retained_leaf",rootRefusalTask(leaf,leaf));
                detail.put("retained_leaf_is_current_sample",false);
                detail.put("prior_leaf_validation",lastLeafValidation);
                Map<String,Object> checks=new LinkedHashMap<String,Object>();
                checks.put("root_base_package_or_null",current!=null&&(current.base==null||inPackage(current.base)));
                checks.put("root_top_package_or_null",current!=null&&(current.top==null||inPackage(current.top)));
                checks.put("root_top_uid_target_or_absent",current!=null&&(current.topUid==-1||current.topUid==target.fullUid));
                checks.put("root_top_is_permission_component",current!=null&&ProfilePermissionTransient.COMPONENT.equals(current.top));
                checks.put("candidate_top_is_permission_component",candidate!=null&&ProfilePermissionTransient.COMPONENT.equals(candidate.top));
                checks.put("root_and_candidate_top_uid_equal",current!=null&&candidate!=null&&current.topUid==candidate.topUid);
                checks.put("candidate_top_uid_is_target_user",candidate!=null&&candidate.topUid/100000==target.profile.userId);
                detail.put("checks",Collections.unmodifiableMap(checks));detail.put("diagnostic_capture_complete",true);
            }catch(RuntimeException unavailable){
                // Diagnostic failure must not replace the original refusal or obstruct owned cleanup.
                detail.put("diagnostic_capture_complete",false);
                detail.put("diagnostic_failure_type",unavailable.getClass().getName());
            }
            firstRootRefusal=Collections.unmodifiableMap(detail);
        }
        need(allowed,"PROFILE_ROOT_FOREIGN_ACTIVITY");
    }
    private Map<String,Object> rootRefusalTask(BackgroundOwnedSingleTask.Task current,
            BackgroundOwnedSingleTask.Task retained){
        Map<String,Object> out=new LinkedHashMap<String,Object>();out.put("present",current!=null);
        if(current==null)return Collections.unmodifiableMap(out);
        out.put("task_id",current.id);out.put("parent_task_id",current.parent);out.put("display_id",current.display);
        out.put("user_id",current.user);out.put("effective_uid",current.uid);out.put("top_activity_info_uid",current.topUid);
        out.put("num_activities",current.activities);out.put("running",current.running);out.put("visible",current.visible);
        out.put("actual_token_present",current.token!=null);out.put("retained_present",retained!=null);
        out.put("actual_token_equal_to_retained",retained!=null&&Objects.equals(retained.token,current.token));
        out.put("retained_identity_matches",retained!=null&&sameTask(retained,current)&&retained.uid==current.uid);
        out.put("root_cookie_present",current.cookies.contains(rootCookie));
        out.put("launch_cookie_present",current.cookies.contains(launchCookie));out.put("cookie_count",current.cookies.size());
        Map<String,Object> components=new LinkedHashMap<String,Object>();
        String[] names={"intent","base","top","real","orig"};
        String[] values={current.intentComponent,current.base,current.top,current.real,current.orig};
        for(int i=0;i<names.length;i++){
            String value=values[i];Map<String,Object> component=new LinkedHashMap<String,Object>();
            component.put("present",value!=null);component.put("utf16_length",value==null?0:value.length());
            component.put("truncated",value!=null&&value.length()>512);
            component.put("value",value==null?"":value.substring(0,Math.min(value.length(),512)));
            components.put(names[i],Collections.unmodifiableMap(component));
        }
        out.put("components",Collections.unmodifiableMap(components));out.put("serialized_token_is_authority",false);
        return Collections.unmodifiableMap(out);
    }
    private void requireRootIdentity(BackgroundOwnedSingleTask.Task current)throws Exception{
        need(current!=null&&current.id>0&&current.token!=null&&current.display==display&&current.user==0
                &&current.parent==-1&&current.cookies.contains(rootCookie)&&current.intentComponent==null
                &&current.real==null&&current.orig==null,"PROFILE_ROOT_IDENTITY_CHANGED");
        if(root!=null)need(sameTask(root,current)&&root.uid==current.uid,"PROFILE_ROOT_TOKEN_CHANGED");
    }
    private void requireLeaf(BackgroundOwnedSingleTask.Task current,ProfileTaskPolicy.Snapshot global)throws Exception{
        requireLeaf(current,global,null,null);
    }
    private void requireLeaf(BackgroundOwnedSingleTask.Task current,ProfileTaskPolicy.Snapshot global,
            BackgroundOwnedSingleTask.Task currentRoot,ProfilePermissionTransient.Proof permission)throws Exception{
        // Typed fresh proof is the sole exception for a permission top; every stable identity
        // and retained-Binder rule below is the upstream validator, including its diagnostics.
        if(permission!=null)permission.requireMatches(target,currentRoot,current,platform.now());
        final boolean retained=leaf!=null;
        final boolean cookiePresent=current!=null&&current.cookies.contains(launchCookie);
        Map<String,Boolean> checks=new LinkedHashMap<String,Boolean>();
        checks.put("dispatch_marked",dispatchMarked);
        checks.put("task_info_present",current!=null);
        checks.put("task_id_positive",current!=null&&current.id>0);
        checks.put("task_id_differs_from_root",current!=null&&current.id!=root.id);
        checks.put("task_id_absent_before_launch",current!=null&&!beforeIds.contains(current.id));
        checks.put("actual_task_token_present",current!=null&&current.token!=null);
        checks.put("actual_task_token_differs_from_root",current!=null&&current.token!=null&&!root.token.equals(current.token));
        checks.put("display_matches",current!=null&&current.display==display);
        checks.put("user_matches",current!=null&&current.user==target.profile.userId);
        checks.put("parent_matches",current!=null&&current.parent==root.id);
        checks.put("full_uid_matches",current!=null&&current.uid==target.fullUid);
        checks.put("top_activity_info_uid_matches",current!=null&&current.topUid==target.fullUid);
        // Activity launch cookies are admission proof, not a durable Task identity. Once claimed,
        // only the retained actual token and exact task tuple can authorize another observation.
        // The retained leaf is never cleared or replaced, including after disappearance/refusal.
        checks.put("first_claim_launch_cookie",retained||cookiePresent);
        checks.put("intent_package_matches",current!=null&&inPackage(current.intentComponent));
        checks.put("base_package_matches",current!=null&&inPackage(current.base));
        checks.put("top_package_matches",current!=null&&inPackage(current.top));
        checks.put("real_package_matches",current!=null&&inPackage(current.real));
        checks.put("orig_package_matches",current!=null&&(current.orig==null||inPackage(current.orig)));
        ProfileTaskAffinity currentLaunch=global.launchAffinity(target);
        if(aliasLaunchBinding!=null){
            checks.put("alias_current_pm_binding",currentLaunch!=null&&aliasLaunchBinding.same(currentLaunch));
            checks.put("alias_original_components_match",aliasLaunchBinding.originalTask(target,current));
        }else need(currentLaunch==null||!currentLaunch.alias,"PROFILE_ALIAS_OWNER_BINDING_MISSING");
        boolean identity=true;
        for(Map.Entry<String,Boolean> check:checks.entrySet()){
            boolean provedPermissionTop=permission!=null&&("top_activity_info_uid_matches".equals(check.getKey())
                    ||"top_package_matches".equals(check.getKey()));
            if(!provedPermissionTop)identity&=check.getValue();
        }
        boolean retainedIdentity=!retained||sameTask(leaf,current);
        ProfileTaskPolicy.Leaf actual=global.leaves.get(current==null?-1:current.id);
        boolean complete=actual!=null&&current!=null&&actual.user==current.user
                &&actual.parent==root.id&&actual.display==display;
        String refusal=!identity?"PROFILE_NEW_LEAF_NOT_PROVEN":!retainedIdentity?"PROFILE_LEAF_TOKEN_CHANGED"
                :!complete?"PROFILE_LEAF_NOT_IN_COMPLETE_GLOBAL_SNAPSHOT":null;
        Map<String,Object> detail=new LinkedHashMap<String,Object>();
        detail.put("schema","hepta.profile-leaf-validation.v1");detail.put("observed_elapsed_ms",platform.now());
        detail.put("phase",retained?"retained_leaf":"first_claim");detail.put("valid",refusal==null);
        detail.put("refusal_code",refusal);detail.put("launch_cookie_present",cookiePresent);
        detail.put("retained_task_id",retained?leaf.id:null);
        detail.put("actual_task_token_equal_to_retained",retained&&current!=null?Objects.equals(leaf.token,current.token):null);
        detail.put("retained_task_identity_matches",retained?retainedIdentity:null);
        detail.put("complete_global_leaf_matches",complete);detail.put("checks",Collections.unmodifiableMap(checks));
        detail.put("observed_task_id",current==null?null:current.id);
        detail.put("observed_parent_id",current==null?null:current.parent);
        detail.put("observed_display_id",current==null?null:current.display);
        detail.put("observed_user_id",current==null?null:current.user);
        detail.put("observed_full_uid",current==null?null:current.uid);
        detail.put("observed_top_activity_info_uid",current==null?null:current.topUid);
        detail.put("observed_activity_count",current==null?org.json.JSONObject.NULL:current.activities);
        detail.put("observed_running",current==null?org.json.JSONObject.NULL:current.running);
        detail.put("observed_visible",current==null?org.json.JSONObject.NULL:current.visible);
        detail.put("observed_base_component",current==null||current.base==null?org.json.JSONObject.NULL:current.base);
        detail.put("observed_top_component",current==null||current.top==null?org.json.JSONObject.NULL:current.top);
        detail.put("serialized_token_is_authority",false);
        if(permission!=null){
            // Keep the actual target-top check values false; this is cleanup ownership only.
            detail.put("permission_transient_verified",true);detail.put("business_observation_allowed",false);
            detail.put("permission_input_allowed",false);detail.put("retirement_only",true);
        }
        lastLeafValidation=Collections.unmodifiableMap(detail);
        need(refusal==null,refusal);
    }
    private void requirePermissionLeafIdentity(BackgroundOwnedSingleTask.Task current,
            ProfileTaskPolicy.Snapshot global)throws Exception{
        // Read-only proof admission. A first claim still needs its own launch cookie; an
        // already retained leaf uses its exact actual Binder/tuple and is never re-claimed.
        need(dispatchMarked&&current!=null&&current.id>0&&current.id!=root.id&&!beforeIds.contains(current.id)
                &&current.token!=null&&!root.token.equals(current.token)&&current.display==display
                &&current.user==target.profile.userId&&current.parent==root.id&&current.uid==target.fullUid
                &&(leaf!=null||current.cookies.contains(launchCookie))
                &&inPackage(current.intentComponent)&&inPackage(current.base)
                &&inPackage(current.real)&&(current.orig==null||inPackage(current.orig)),"PROFILE_NEW_LEAF_NOT_PROVEN");
        if(leaf!=null)need(sameTask(leaf,current),"PROFILE_LEAF_TOKEN_CHANGED");
        ProfileTaskPolicy.Leaf actual=global.leaves.get(current.id);
        need(actual!=null&&actual.user==current.user&&actual.parent==root.id&&actual.display==display,
                "PROFILE_LEAF_NOT_IN_COMPLETE_GLOBAL_SNAPSHOT");
    }
    private ProfilePermissionTransient.Proof permissionForOwnedPair(BackgroundOwnedSingleTask.Task currentRoot,
            BackgroundOwnedSingleTask.Task candidate,ProfileTaskPolicy.Snapshot global)throws Exception{
        // A lone foreign leaf top remains an ordinary upstream refusal, including its error code.
        if(!ProfilePermissionTransient.COMPONENT.equals(currentRoot.top)
                ||!ProfilePermissionTransient.COMPONENT.equals(candidate.top))return null;
        requireRootIdentity(currentRoot);requirePermissionLeafIdentity(candidate,global);
        requireRootActivity((currentRoot.base==null||inPackage(currentRoot.base))
                &&currentRoot.topUid==candidate.topUid&&candidate.topUid/100000==target.profile.userId,
                "permission_pair",currentRoot,candidate);
        global.requireOnlyOwned(target,display,root.id,candidate.id);
        ProfilePermissionTransient.Proof proof;
        try{proof=platform.permissionTransient(currentRoot,candidate);}
        catch(ProfilePermissionTransient.ReadChanged changed){
            NormalPermissionRetirementRead read=normalPermissionRetirementRead;
            if(read!=null)read.record(this,currentRoot,candidate,changed);
            retainGeneralLaunchPermissionExit(currentRoot,candidate,global,changed);throw changed;
        }
        need(proof!=null,"PROFILE_PERMISSION_PROOF_UNAVAILABLE");
        requireLeaf(candidate,global,currentRoot,proof);
        permissionEvidence=proof.evidence();return proof;
    }
    private static List<BackgroundOwnedSingleTask.Task> checked(List<BackgroundOwnedSingleTask.Task> rows)throws Exception{
        need(rows!=null&&rows.size()<=2048,"PROFILE_TASK_QUERY_INCOMPLETE");
        Set<Integer> ids=new HashSet<Integer>();Set<Object> tokens=new HashSet<Object>();
        for(BackgroundOwnedSingleTask.Task row:rows)need(row!=null&&row.id>0&&row.token!=null
                &&row.activities>=0&&row.activities<=2048&&ids.add(row.id)&&tokens.add(row.token),"PROFILE_TASK_QUERY_INVALID");
        return rows;
    }
    private static boolean sameTask(BackgroundOwnedSingleTask.Task a,BackgroundOwnedSingleTask.Task b){
        return a!=null&&b!=null&&a.id==b.id&&a.user==b.user&&a.parent==b.parent&&a.display==b.display&&Objects.equals(a.token,b.token);
    }
    private boolean inPackage(String component){return component!=null&&component.startsWith(target.packageName+"/");}
    private static void need(boolean value,String reason)throws ProfileTaskPolicy.Refusal{ProfileTaskPolicy.need(value,reason);}
}
