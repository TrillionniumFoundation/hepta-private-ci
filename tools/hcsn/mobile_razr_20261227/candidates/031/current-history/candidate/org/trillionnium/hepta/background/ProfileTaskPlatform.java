package org.trillionnium.hepta.background;

import android.app.ActivityOptions;
import android.content.Context;
import android.os.Binder;
import android.os.SystemClock;
import java.util.List;
import java.util.function.LongSupplier;

/** Privileged, read-back driven adapter for the dedicated managed-profile coordinator. */
final class ProfileTaskPlatform implements ProfileOwnedTask.Platform,ContactsReadOnlyGroup.Platform {
    private final Object activityTasks;
    private final ProfilePackages packages;
    private final ProfileInstallation expected;
    private final BackgroundTaskOrganizer organizer;
    private final BackgroundTaskOrganizer.Check active;
    private final LongSupplier deadline;
    private final boolean publicForeground;
    private final String detachedOriginalBoot;
    private final EarlyLaunchCookieCustody earlyLaunchCookie;
    private final OwnedTargetLeafRemoval ownedTargetLeafRemoval;
    interface DetachedPhysicalAudit {void read(ProfileOwnedTask.RetainedPhysicalRead read,long deadline)throws Exception;}
    private DetachedPhysicalAudit detachedPhysicalAudit;
    void bindDetachedPhysicalAudit(DetachedPhysicalAudit value)throws Exception{
        ProfileTaskPolicy.need(value!=null&&detachedPhysicalAudit==null&&publicForeground,"OWNED_RECENT_PHYSICAL_BINDING");
        detachedPhysicalAudit=value;
    }
    private volatile ProfilePackages.Readback last;
    private volatile java.util.Map<String,Object> firstPermissionReadMismatch=java.util.Collections.emptyMap();
    private volatile java.util.Map<String,Object> firstPermissionActivityIdentityFailure=java.util.Collections.emptyMap();
    ProfileTaskPlatform(Object activityTasks,ActivityOptions options,int display,ProfilePackages packages,
            ProfileInstallation expected,BackgroundTaskOrganizer.Check active,LongSupplier deadline)throws Exception {
        this(activityTasks,options,display,packages,expected,active,deadline,false);
    }
    ProfileTaskPlatform(Object activityTasks,ActivityOptions options,int display,ProfilePackages packages,
            ProfileInstallation expected,BackgroundTaskOrganizer.Check active,LongSupplier deadline,boolean publicForeground)throws Exception {
        this.publicForeground=publicForeground;
        this.activityTasks=activityTasks;this.packages=packages;this.expected=expected;
        this.active=active;this.deadline=deadline;
        organizer=new BackgroundTaskOrganizer(activityTasks,options,display,active,()->recheck(false),deadline,
                expected,()->last==null?null:last.activity);
        detachedOriginalBoot=publicForeground?OwnedDetachedRecentScopeReader.boot(deadline.getAsLong()):null;
        ownedTargetLeafRemoval=publicForeground?new OwnedTargetLeafRemoval(display,expected.profile.userId,expected.fullUid,
                root->new OwnedTargetLeafRemoval.Frame(organizer.roots(),organizer.children(root)),
                ()->recents().rows,()->recheck(false),SystemClock::elapsedRealtime,deadline):null;
        earlyLaunchCookie=publicForeground&&"ctrip.android.view".equals(expected.packageName)
                ?new EarlyLaunchCookieCustody(display,expected.profile.userId,expected.fullUid,expected.packageName,
                        root->new EarlyLaunchCookieCustody.Frame(organizer.roots(),organizer.children(root)),
                        SystemClock::elapsedRealtime,deadline):null;
    }
    static ProfilePackages.Readback preflight(Object activityTasks,ProfilePackages packages,
            ProfileInstallation expected,long deadline)throws Exception {
        ProfilePackages.Readback actual=packages.readBound(expected,true,deadline);
        ProfileTaskPolicy.need(expected.same(actual.target),"PROFILE_INSTALLATION_IDENTITY_CHANGED");
        BackgroundTaskOrganizer.profileSnapshot(activityTasks).requireDedicatedEmpty(actual.target);
        ProfileTaskPolicy.Recents.parse(BackgroundTaskOrganizer.profileRecents(()->deadline))
                .requireDedicatedEmpty(actual.target);
        return actual;
    }
    static ProfileTaskPolicy.Snapshot targetSnapshot(Object activityTasks,ProfileInstallation target,LongSupplier deadline)throws Exception{
        return targetSnapshot(activityTasks,target,null,deadline);
    }
    static ProfileTaskPolicy.Snapshot targetSnapshot(Object activityTasks,ProfileInstallation target,
            ProfileTaskPolicy.Activity activity,LongSupplier deadline)throws Exception{
        ProfileTaskPolicy.need(SystemClock.elapsedRealtime()<deadline.getAsLong(),"PROFILE_FOREGROUND_READ_DEADLINE");
        long began=SystemClock.elapsedRealtime();
        ProfileTaskPolicy.Snapshot live=BackgroundTaskOrganizer.profileSnapshot(activityTasks);
        return targetSnapshotRows(live,target,activity,deadline,began);
    }
    static ProfileTaskPolicy.Snapshot targetSnapshot(BackgroundTaskOrganizer.PublicTaskRead read,
            ProfileInstallation target,ProfileTaskPolicy.Activity activity)throws Exception{
        ProfileTaskPolicy.need(read!=null&&target!=null,"PROFILE_FOREGROUND_READ_BINDING");
        ProfileTaskPolicy.need(SystemClock.elapsedRealtime()<read.deadline(),"PROFILE_FOREGROUND_READ_DEADLINE");
        return targetSnapshotRows(read.snapshot(),target,activity,read::deadline,read.started);
    }
    /** General policy guards may share this current Binder result with their
     * own retired-before bracket. Legacy and other source paths remain separate. */
    static ProfileTaskPolicy.Snapshot generalTargetSnapshot(BackgroundTaskOrganizer.PublicTaskRead read,
            ProfileInstallation target,ProfileTaskPolicy.Activity activity)throws Exception{
        ProfileTaskPolicy.need(read!=null&&target!=null,"PROFILE_FOREGROUND_READ_BINDING");
        ProfileTaskPolicy.need(SystemClock.elapsedRealtime()<read.deadline(),"PROFILE_FOREGROUND_READ_DEADLINE");
        ProfileTaskPolicy.MonitorRead.Scope monitor=read.monitorScope();
        ProfileTaskPolicy.Snapshot result=targetSnapshotRows(read.snapshot(true),target,activity,read::deadline,read.started,monitor);
        return monitor==null?result:result.monitorOnly(monitor);
    }
    /** Location-only scope for the original public task fence. Other callers
     * keep the full Activity/Recents join and cannot consume this private read. */
    static ProfileTaskFragments.LocationRead generalTaskLocations(BackgroundTaskOrganizer.PublicTaskRead read,
            ProfileInstallation target,ProfileTaskPolicy.Activity activity,PublicOwnGroupTaskFence fence,int display)throws Exception{
        ProfileTaskPolicy.need(read!=null&&target!=null&&fence!=null,"PROFILE_FOREGROUND_READ_BINDING");
        ProfileTaskPolicy.need(SystemClock.elapsedRealtime()<read.deadline(),"PROFILE_FOREGROUND_READ_DEADLINE");
        ProfileTaskPolicy.MonitorRead.Scope monitor=read.monitorScope();
        if(monitor!=null)monitor.requireInterval(target,read.started,read.deadline(),SystemClock.elapsedRealtime());
        ProfileTaskPolicy.Snapshot live=read.snapshot(true);
        if(activity!=null)live=live.withResolvedActivity(target,activity);
        boolean physical=false;
        for(ProfileTaskPolicy.Root row:live.roots)physical|=row.user==target.profile.userId&&(row.display==0||row.display==1);
        for(ProfileTaskPolicy.Leaf row:live.leaves.values())physical|=row.user==target.profile.userId&&(row.display==0||row.display==1);
        ProfileTaskFragments.LocationRead result;
        if(!physical&&!PublicRetiredForeignObservation.possible(live,target))
            result=ProfileTaskFragments.strictLocations(live,target,fence,display,read.started,read.deadline(),SystemClock::elapsedRealtime,monitor);
        else{
            String raw=BackgroundTaskOrganizer.profileRecents(read::deadline);
            result=PublicDormantRecentRead.taskLocationScopeSelectedIfPresent(raw,target,live,read.started,read.deadline(),
                    SystemClock::elapsedRealtime,monitor,fence,display);
        }
        ProfileTaskPolicy.need(SystemClock.elapsedRealtime()<read.deadline(),"PROFILE_FOREGROUND_READ_DEADLINE");return result;
    }
    private static ProfileTaskPolicy.Snapshot targetSnapshotRows(ProfileTaskPolicy.Snapshot live,
            ProfileInstallation target,ProfileTaskPolicy.Activity activity,LongSupplier deadline,long began)throws Exception{
        return targetSnapshotRows(live,target,activity,deadline,began,null);
    }
    private static ProfileTaskPolicy.Snapshot targetSnapshotRows(ProfileTaskPolicy.Snapshot live,
            ProfileInstallation target,ProfileTaskPolicy.Activity activity,LongSupplier deadline,long began,
            ProfileTaskPolicy.MonitorRead.Scope monitor)throws Exception{
        if(monitor!=null)monitor.requireInterval(target,began,deadline.getAsLong(),SystemClock.elapsedRealtime());
        if(activity!=null)live=live.withResolvedActivity(target,activity);
        boolean physical=false;
        for(ProfileTaskPolicy.Root row:live.roots)physical|=row.user==target.profile.userId&&(row.display==0||row.display==1);
        for(ProfileTaskPolicy.Leaf row:live.leaves.values())physical|=row.user==target.profile.userId&&(row.display==0||row.display==1);
        if(!physical&&!PublicRetiredForeignObservation.possible(live,target))return live;
        String raw=BackgroundTaskOrganizer.profileRecents(deadline);
        ProfileTaskPolicy.Snapshot scoped=PublicDormantRecentRead.physicalScopeSelectedIfPresent(raw,target,live,began,
                deadline.getAsLong(),SystemClock::elapsedRealtime,monitor);
        ProfileTaskPolicy.need(SystemClock.elapsedRealtime()<deadline.getAsLong(),"PROFILE_FOREGROUND_READ_DEADLINE");return scoped;
    }
    static ProfilePackages.Readback publicPreflight(Object activityTasks,ProfilePackages packages,
            ProfileInstallation expected,long deadline)throws Exception {
        ProfilePackages.Readback actual=packages.readBound(expected,true,deadline);
        ProfileTaskPolicy.need(expected.same(actual.target),"PROFILE_INSTALLATION_IDENTITY_CHANGED");
        targetSnapshot(activityTasks,actual.target,actual.activity,()->deadline).requireDedicatedEmpty(actual.target);
        return actual;
    }
    @Override public ProfileInstallation recheck(boolean ready)throws Exception {
        ProfilePackages.Readback actual=packages.readBound(expected,ready,deadline.getAsLong());
        ProfileTaskPolicy.need(expected.same(actual.target),"PROFILE_INSTALLATION_IDENTITY_CHANGED");
        if(ready)actual.activity.requireEligible(actual.target);
        last=actual;return actual.target;
    }
    ProfilePackages.Readback readback(){return last;}
    @Override public ProfileTaskPolicy.Activity resolvedLaunchActivity(){return last==null?null:last.activity;}
    @Override public void guard()throws Exception{active.check();}
    @Override public long now(){return SystemClock.elapsedRealtime();}
    @Override public long publicHistoryDeadline(){return deadline.getAsLong();}
    @Override public Object newCookie(){return new Binder();}
    @Override public ProfileTaskPolicy.Snapshot snapshot()throws Exception{
        if(!publicForeground)return BackgroundTaskOrganizer.profileSnapshot(activityTasks);
        // The existing deadline and APK/ActivityInfo brackets remain in force.
        // A decoded target or an old history receipt cannot supply this value.
        recheck(false);ProfilePackages.Readback current=last;
        return targetSnapshot(activityTasks,current.target,current.activity,deadline);
    }
    @Override public ProfileTaskPolicy.Snapshot retirementOwnershipSnapshot()throws Exception{
        long began=SystemClock.elapsedRealtime(),until=deadline.getAsLong();
        ProfileTaskPolicy.need(began>=0&&began<until,"PROFILE_RETIRE_FIRST_CLAIM_DEADLINE");
        recheck(false);
        // No WM/foreign-history projection is needed to bind an already owned
        // root's child. The original scoped snapshot still gates every effect.
        ProfileTaskPolicy.Snapshot current=BackgroundTaskOrganizer.profileSnapshot(activityTasks);
        if(last!=null&&last.activity.isAlias())current=current.withResolvedActivity(expected,last.activity);
        long finished=SystemClock.elapsedRealtime();
        ProfileTaskPolicy.need(finished>=began&&finished<until&&finished-began<1500,
                "PROFILE_RETIRE_FIRST_CLAIM_DEADLINE");
        return current;
    }

    /** Reuse only this new raw Binder read as its own retained-before prefix.
     * The original caller begins the 1500 ms interval before PM and Binder I/O. */
    PublicCurrentHistoryRead openCurrentHistoryRead(long began,long originalDeadline)throws Exception{
        if(!publicForeground)return null;
        long now=SystemClock.elapsedRealtime();
        ProfileTaskPolicy.need(began>=0&&began<=Long.MAX_VALUE-1500
                &&now>=began&&now-began<1500&&now<originalDeadline,
                "PROFILE_CURRENT_HISTORY_SNAPSHOT_DEADLINE");
        recheck(false);ProfilePackages.Readback current=last;
        BackgroundTaskOrganizer.PublicTaskRead read=BackgroundTaskOrganizer.currentHistoryTaskRead(
                activityTasks,began,originalDeadline,deadline);
        boolean returned=false;
        try{
            ProfileTaskPolicy.Snapshot live=read.snapshot(true).withResolvedActivity(current.target,current.activity);
            PublicCurrentHistoryRead result=new PublicCurrentHistoryRead(read,live,began,originalDeadline);
            returned=true;return result;
        }finally{if(!returned)read.close();}
    }

    @Override public ProfileTaskPolicy.Snapshot currentHistorySnapshot()throws Exception{
        if(!publicForeground)return snapshot();
        final long began=SystemClock.elapsedRealtime(),until=deadline.getAsLong();
        ProfileTaskPolicy.need(began>=0&&began<until,"PROFILE_CURRENT_HISTORY_SNAPSHOT_DEADLINE");
        recheck(false);ProfilePackages.Readback current=last;
        // PublicDormantRecentRead.finish() performs the complete projection
        // against the following current Recents dump, including fragments,
        // retained foreign tasks and owned Binder/UID pairs. Doing a separate
        // scope-only Recents/activities read here duplicated that work and
        // consumed the same original launch/read deadline. Keep this fresh raw
        // tree and its live readers; never return a cached projection.
        ProfileTaskPolicy.Snapshot live=BackgroundTaskOrganizer.profileSnapshot(activityTasks)
                .withResolvedActivity(current.target,current.activity);
        final long finished=SystemClock.elapsedRealtime();
        ProfileTaskPolicy.need(finished>=began&&finished-began<1500&&finished<until,
                "PROFILE_CURRENT_HISTORY_SNAPSHOT_DEADLINE");
        return live;
    }
    @Override public ProfileTaskPolicy.Recents recents()throws Exception{
        return ProfileTaskPolicy.Recents.parse(BackgroundTaskOrganizer.profileRecents(deadline));
    }
    @Override public String publicRecentsDump()throws Exception{return BackgroundTaskOrganizer.profileRecents(deadline);}
    @Override public List<BackgroundOwnedSingleTask.Task> roots()throws Exception{return organizer.roots();}
    @Override public List<BackgroundOwnedSingleTask.Task> children(Object token)throws Exception{return organizer.children(token);}
    @Override public ProfilePermissionTransient.Proof permissionTransient(BackgroundOwnedSingleTask.Task root,
            BackgroundOwnedSingleTask.Task leaf)throws Exception{
        // No new process/service or task mutation. The existing binder dump is bounded by
        // its byte ceiling/deadline; real TaskInfo tokens/cookies bracket the full chain.
        // Retirement is permitted after cancellation. Do not reuse active-request
        // input guards here: this operation only gathers bounded identity evidence.
        long started=SystemClock.elapsedRealtime();
        ProfileTaskPolicy.need(started<deadline.getAsLong(),"PROFILE_PERMISSION_PROOF_DEADLINE");recheck(false);
        ProfilePermissionTransient.Authority before=packages.permissionController(expected.profile.userId,deadline.getAsLong());
        requireSamePermissionPair(root,leaf,"before_activity_dump");
        ProfileTaskPolicy.Snapshot beforePhysical=snapshot();
        beforePhysical.requireOnlyOwned(expected,root.display,root.id,leaf.id);
        String chain=organizer.activitiesDump();
        ProfilePermissionTransient.Authority after=packages.permissionController(expected.profile.userId,deadline.getAsLong());
        ProfileTaskPolicy.need(before.same(after),"PROFILE_PERMISSION_SYSTEM_IDENTITY_CHANGED");
        requireSamePermissionPair(root,leaf,"after_activity_dump");recheck(false);
        ProfileTaskPolicy.Snapshot afterPhysical=snapshot();
        afterPhysical.requireOnlyOwned(expected,root.display,root.id,leaf.id);
        ProfileTaskPolicy.need(SystemClock.elapsedRealtime()<deadline.getAsLong(),"PROFILE_PERMISSION_PROOF_DEADLINE");
        java.util.Map<String,Object> diagnostic=new java.util.LinkedHashMap<String,Object>();
        try{return publicForeground
                ?ProfilePermissionTransient.verifyWithPublicPhysicalIdentityFailure(chain,expected,root,leaf,after,
                        started,SystemClock.elapsedRealtime(),diagnostic,beforePhysical,afterPhysical)
                :ProfilePermissionTransient.verifyWithIdentityFailure(chain,expected,root,leaf,after,
                        started,SystemClock.elapsedRealtime(),diagnostic);}
        catch(ProfileTaskPolicy.Refusal refused){recordPermissionActivityIdentityFailure(diagnostic);throw refused;}
    }
    @Override public java.util.Map<String,Object> permissionReadMismatchEvidence(){
        java.util.Map<String,Object> identity=firstPermissionActivityIdentityFailure;
        if(identity.isEmpty())return firstPermissionReadMismatch;
        java.util.Map<String,Object> out=new java.util.LinkedHashMap<String,Object>(firstPermissionReadMismatch);
        out.put("activity_identity_failure",identity);return java.util.Collections.unmodifiableMap(out);
    }
    private synchronized void recordPermissionActivityIdentityFailure(java.util.Map<String,Object> diagnostic){
        if(diagnostic==null||diagnostic.isEmpty()||!firstPermissionActivityIdentityFailure.isEmpty())return;
        try{firstPermissionActivityIdentityFailure=java.util.Collections.unmodifiableMap(
                new java.util.LinkedHashMap<String,Object>(diagnostic));}
        catch(RuntimeException ignored){/* Keep the original refusal even if diagnostic retention fails. */}
    }
    private synchronized void recordPermissionMismatch(String phase,List<BackgroundOwnedSingleTask.Task> roots,
            List<BackgroundOwnedSingleTask.Task> leaves,BackgroundOwnedSingleTask.Task root,BackgroundOwnedSingleTask.Task leaf){
        if(!firstPermissionReadMismatch.isEmpty())return;
        try{firstPermissionReadMismatch=ProfilePermissionTransient.readMismatch(phase,SystemClock.elapsedRealtime(),
                roots==null?-1:roots.size(),leaves==null?-1:leaves.size(),root,leaf,
                roots!=null&&roots.size()==1?roots.get(0):null,leaves!=null&&leaves.size()==1?leaves.get(0):null);}
        catch(RuntimeException ignored){/* Diagnostics cannot change the original refusal or create authority. */}
    }
    private void requireSamePermissionPair(BackgroundOwnedSingleTask.Task root,BackgroundOwnedSingleTask.Task leaf,
            String phase)throws Exception{
        List<BackgroundOwnedSingleTask.Task> roots=organizer.roots();
        BackgroundOwnedSingleTask.Task currentRoot=roots!=null&&roots.size()==1?roots.get(0):null;
        boolean cookieExit=ProfilePermissionTransient.mayReadCookieExitLeaf(expected,root,currentRoot);
        if(!ProfilePermissionTransient.sameReadIdentity(root,currentRoot)&&!cookieExit){
            recordPermissionMismatch(phase,roots,null,root,leaf);
            throw new ProfileTaskPolicy.Refusal("PROFILE_PERMISSION_ROOT_CHANGED_DURING_READ");
        }
        List<BackgroundOwnedSingleTask.Task> leaves=organizer.children(root.token);
        BackgroundOwnedSingleTask.Task currentLeaf=leaves!=null&&leaves.size()==1?leaves.get(0):null;
        if(!ProfilePermissionTransient.sameTaskInfo(root,currentRoot)||!ProfilePermissionTransient.sameTaskInfo(leaf,currentLeaf))
            recordPermissionMismatch(phase,roots,leaves,root,leaf);
        if(cookieExit)ProfilePermissionTransient.requireCookieExitRead(expected,root,leaf,currentRoot,currentLeaf);
        ProfilePermissionTransient.requireRetainedLeafCookieExitRead(expected,root,leaf,currentRoot,currentLeaf);
        ProfilePermissionTransient.requireSameRead(expected,root,leaf,currentRoot,currentLeaf);
    }
    @Override public void createRoot(Object cookie)throws Exception{organizer.createRoot(cookie);}
    @Override public void bindRoot(Object token,Object cookie)throws Exception{
        organizer.bindProfileRoot(token,cookie);
        if(earlyLaunchCookie!=null)earlyLaunchCookie.bind(token,cookie);
        if(ownedTargetLeafRemoval!=null)ownedTargetLeafRemoval.bind(token,cookie);
    }
    void observeEarlyLaunchCookie(){if(earlyLaunchCookie!=null)earlyLaunchCookie.observe();}
    boolean earlyLaunchCookieMatches(Object cookie,BackgroundOwnedSingleTask.Task root,BackgroundOwnedSingleTask.Task leaf){
        return earlyLaunchCookie!=null&&earlyLaunchCookie.matches(cookie,root,leaf);
    }
    java.util.Map<String,Object> earlyLaunchCookieEvidence(Object cookie,BackgroundOwnedSingleTask.Task root,BackgroundOwnedSingleTask.Task leaf){
        return earlyLaunchCookie==null?java.util.Collections.emptyMap():earlyLaunchCookie.evidence(cookie,root,leaf);
    }
    void bindNotesLeaf(ActivityOptions options,Object root,Object cookie,int leafId)throws Exception{
        organizer.bindProfileNotesLeaf(options,root,cookie,leafId);
    }
    @Override public void removeLeaf(Object token)throws Exception{organizer.removeOwnedLeaf(token);}
    @Override public boolean deleteRoot(Object token)throws Exception{return organizer.deleteOwnedContainer(token);}
    @Override public void removeLeaf(Object token,ProfileOwnedTask.CleanupEffectCheck check)throws Exception{
        if(ownedTargetLeafRemoval!=null){
            ProfileTaskPolicy.need(android.os.Process.myUid()==0,"OWNED_LEAF_NATIVE_PRIVILEGED_OWNER");
            if(ownedTargetLeafRemoval.removeIfTarget(token,check,OwnedTargetLeafRemoval.nativeEffect(activityTasks)))return;
        }
        organizer.removeOwnedLeaf(token,()->check.check());
    }
    @Override public boolean deleteRoot(Object token,ProfileOwnedTask.CleanupEffectCheck check)throws Exception{
        return organizer.deleteOwnedContainer(token,()->check.check());
    }
    @Override public OwnedProcesslessRecentScope processlessRecentScope(ProfileOwnedTask.DetachedRecentRead read)throws Exception{
        read.requireCurrent(expected,SystemClock.elapsedRealtime());
        ProfileTaskPolicy.need(read.processless&&read.retained&&!read.backDeparture&&publicForeground&&detachedOriginalBoot!=null,
                "PROCESSLESS_RECENT_PLATFORM_DOMAIN");
        recheck(false);long until=Math.min(read.deadline,deadline.getAsLong());
        OwnedProcesslessRecentScope.Raw raw=OwnedDetachedRecentScopeReader.readProcesslessTarget(until);
        recheck(false);read.requireCurrent(expected,SystemClock.elapsedRealtime());
        return OwnedProcesslessRecentScope.verify(expected,detachedOriginalBoot,raw,read.started,SystemClock.elapsedRealtime(),read.deadline);
    }
    @Override public OwnedBackRecentScope detachedBackRecentScope(ProfileOwnedTask.DetachedRecentRead read)throws Exception{
        read.requireCurrent(expected,SystemClock.elapsedRealtime());
        ProfileTaskPolicy.need(read.backDeparture&&detachedOriginalBoot!=null&&publicForeground,"OWNED_BACK_PLATFORM_DOMAIN");
        recheck(false);long until=Math.min(read.deadline,deadline.getAsLong());
        OwnedBackRecentScope.Raw raw=OwnedDetachedRecentScopeReader.readBackTarget(read.permissionPid(),until);
        recheck(false);read.requireCurrent(expected,SystemClock.elapsedRealtime());
        return read.checkedBackScope(raw,detachedOriginalBoot,SystemClock.elapsedRealtime());
    }
    @Override public OwnedDetachedRecentScope detachedRecentScope(ProfileOwnedTask.DetachedRecentRead read)throws Exception{
        read.requireCurrent(expected,SystemClock.elapsedRealtime());
        ProfileTaskPolicy.need(detachedOriginalBoot!=null&&publicForeground,"OWNED_RECENT_PLATFORM_DOMAIN");
        recheck(false);long until=Math.min(read.deadline,deadline.getAsLong());
        ProfilePermissionTransient.Authority before=packages.permissionController(expected.profile.userId,until);
        OwnedDetachedRecentScope.Raw raw=OwnedDetachedRecentScopeReader.read(read.permissionPid(),until);
        ProfilePermissionTransient.Authority after=packages.permissionController(expected.profile.userId,until);
        ProfileTaskPolicy.need(before.same(after),"OWNED_RECENT_PERMISSION_INSTALLATION_CHANGED");
        recheck(false);read.requireCurrent(expected,SystemClock.elapsedRealtime());
        return OwnedDetachedRecentScope.verify(expected,after,detachedOriginalBoot,read.permissionPid(),read.permissionToken(),
                raw,read.started,SystemClock.elapsedRealtime(),read.deadline);
    }
    @Override public void auditDetachedRecentPhysical(ProfileOwnedTask.RetainedPhysicalRead read,long until)throws Exception{
        ProfileTaskPolicy.need(detachedPhysicalAudit!=null,"OWNED_RECENT_PHYSICAL_BINDING_MISSING");
        detachedPhysicalAudit.read(read,Math.min(until,deadline.getAsLong()));
    }
    @Override public void removeOwnedDetachedRecent(ProfileOwnedTask.DetachedRecentPermit permit)throws Exception{
        ProfileTaskPolicy.need(publicForeground&&detachedOriginalBoot!=null
                &&detachedOriginalBoot.equals(OwnedDetachedRecentScopeReader.boot(deadline.getAsLong())),
                "OWNED_RECENT_BOOT_OR_PLATFORM_CHANGED");
        organizer.removeOwnedDetachedRecent(permit,this);
    }
    @Override public void requirePlan(ContactsReadOnlyPlan plan,boolean ready)throws Exception{
        ProfileTaskPolicy.need(expected.same(plan.selected)&&publicForeground,"CONTACTS_PLATFORM_SCOPE");
        packages.requireContactsPlan(plan,ready,deadline.getAsLong());recheck(ready);
    }
    @Override public void bindDeclaredRoot(BackgroundOwnedSingleTask.Task root,Object rootCookie,Object cookie)throws Exception{
        organizer.bindContactsLaunchRoot(root,rootCookie,cookie);
    }
    @Override public void pause()throws Exception{Thread.sleep(20);}
}
