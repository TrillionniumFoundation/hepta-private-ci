package org.trillionnium.hepta.background;

import java.util.Collections;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.function.LongSupplier;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** Same-read classification only. No historical recovery receipt is a new
 * launch permission. A full target Recent is preserved as history; it is never
 * adopted, removed, resumed, or excluded from the normal original-ID guards. */
final class PublicDormantRecentRead implements AutoCloseable {
    final ProfileInstallation target;
    final ProfileTaskPolicy.Snapshot live;
    final SelectedUnassignedRecents selectedUnassigned;
    PublicOwnGroupPhysicalFence.OwnedPair pair;
    private final BackgroundOwnedSingleTask.Task root,leaf;
    private final ProfilePermissionTransient.Proof permission;
    private final boolean scopeOnly,initializationProbe,physicalInitialization,discoveryOnly;
    private ProfileTaskPolicy.Snapshot scoped;
    private final String raw;
    private final Thread thread=Thread.currentThread();
    private final int display;
    private final long started,deadline;
    private final LongSupplier clock;
    private final ProfileTaskPolicy.MonitorRead.Scope monitorScope;
    private PublicOwnGroupPhysicalFence.RecentCensus census,initialParsed,lastParsed;
    private String lastParsedRaw;
    private final Map<Integer,PublicOwnGroupPhysicalFence.RecentRecord> dormant=
            new LinkedHashMap<Integer,PublicOwnGroupPhysicalFence.RecentRecord>();
    private boolean closed,claimed;

    static PublicDormantRecentRead read(String raw,ProfileTaskPolicy.Recents.Observation parsed,
            ProfileInstallation target,ProfileTaskPolicy.Snapshot live,
            BackgroundOwnedSingleTask.Task root,BackgroundOwnedSingleTask.Task leaf,
            ProfilePermissionTransient.Proof permission,int display,
            long started,long deadline,LongSupplier clock)throws Exception{
        return read(raw,parsed,target,live,root,leaf,permission,display,started,deadline,clock,false);
    }
    static PublicDormantRecentRead read(String raw,ProfileTaskPolicy.Recents.Observation parsed,
            ProfileInstallation target,ProfileTaskPolicy.Snapshot live,
            BackgroundOwnedSingleTask.Task root,BackgroundOwnedSingleTask.Task leaf,
            ProfilePermissionTransient.Proof permission,int display,
            long started,long deadline,LongSupplier clock,boolean initializationProbe)throws Exception{
        PublicDormantRecentRead read=new PublicDormantRecentRead(raw,target,live,root,leaf,
                permission,display,started,deadline,clock,false,initializationProbe,false);
        try{
            need(parsed!=null,"DORMANT_RECENT_MEMBERSHIP_REQUIRED");
            read.census=PublicOwnGroupPhysicalFence.inspectCurrentDormantRecents(raw,parsed,read);
            read.initialParsed=read.census;read.finish();read.requireFresh();return read;
        }catch(Exception error){read.close();throw error;}
    }
    static PublicDormantRecentRead readPhysical(String raw,ProfileTaskPolicy.Recents.Observation parsed,
            ProfileInstallation target,ProfileTaskPolicy.Snapshot live,
            BackgroundOwnedSingleTask.Task root,BackgroundOwnedSingleTask.Task leaf,
            ProfilePermissionTransient.Proof permission,int display,long started,long deadline,LongSupplier clock)throws Exception{
        PublicDormantRecentRead read=new PublicDormantRecentRead(raw,target,live,root,leaf,permission,display,
                started,deadline,clock,false,true,true);
        try{
            need(parsed!=null,"DORMANT_RECENT_MEMBERSHIP_REQUIRED");
            read.census=PublicOwnGroupPhysicalFence.inspectCurrentDormantRecents(raw,parsed,read);
            read.initialParsed=read.census;read.finish();read.requireFresh();return read;
        }catch(Exception error){read.close();throw error;}
    }
    static PublicDormantRecentRead readSelected(String raw,ProfileTaskPolicy.Recents.Observation parsed,
            ProfileInstallation target,ProfileTaskPolicy.Snapshot live,BackgroundOwnedSingleTask.Task root,
            BackgroundOwnedSingleTask.Task leaf,ProfilePermissionTransient.Proof permission,int display,
            long began,long deadline,LongSupplier clock,boolean initialization,boolean physical,
            SelectedUnassignedRecents selected)throws Exception{
        need(selected!=null,"UNASSIGNED_RECENT_CURRENT_BINDING_REQUIRED");
        PublicDormantRecentRead read=new PublicDormantRecentRead(raw,target,live,root,leaf,permission,display,
                began,deadline,clock,false,initialization,physical,null,selected);
        try{
            need(parsed!=null,"DORMANT_RECENT_MEMBERSHIP_REQUIRED");
            read.census=PublicOwnGroupPhysicalFence.inspectCurrentDormantRecents(raw,parsed,read);
            read.initialParsed=read.census;read.finish();read.requireFresh();return read;
        }catch(Exception error){read.close();throw error;}
    }
    static PublicDormantRecentRead readPhysicalSelectedIfPresent(String raw,ProfileTaskPolicy.Recents.Observation parsed,
            ProfileInstallation target,ProfileTaskPolicy.Snapshot live,BackgroundOwnedSingleTask.Task root,
            BackgroundOwnedSingleTask.Task leaf,ProfilePermissionTransient.Proof permission,int display,
            long began,long deadline,LongSupplier clock)throws Exception{
        SelectedUnassignedRecents selected=detectSelectedForRead(raw,target,live,root,leaf,permission,display,began,deadline,clock,true);
        return selected==null?readPhysical(raw,parsed,target,live,root,leaf,permission,display,began,deadline,clock)
                :readSelected(raw,parsed,target,live,root,leaf,permission,display,began,deadline,clock,true,true,selected);
    }
    static PublicDormantRecentRead readSelectedIfPresent(String raw,ProfileTaskPolicy.Recents.Observation parsed,
            ProfileInstallation target,ProfileTaskPolicy.Snapshot live,BackgroundOwnedSingleTask.Task root,
            BackgroundOwnedSingleTask.Task leaf,ProfilePermissionTransient.Proof permission,int display,
            long began,long deadline,LongSupplier clock)throws Exception{
        SelectedUnassignedRecents selected=detectSelectedForRead(raw,target,live,root,leaf,permission,display,began,deadline,clock,false);
        return selected==null?read(raw,parsed,target,live,root,leaf,permission,display,began,deadline,clock)
                :readSelected(raw,parsed,target,live,root,leaf,permission,display,began,deadline,clock,false,false,selected);
    }
    /** Same-read discovery has only the existing provisional owned-row
     * classifier. It must not construct OwnedPair before finish() has resolved
     * foreign physical/retained rows from the complete current census.
     * No census or claim capability escapes this temporary discovery read. */
    private static SelectedUnassignedRecents detectSelectedForRead(String raw,ProfileInstallation target,
            ProfileTaskPolicy.Snapshot live,BackgroundOwnedSingleTask.Task root,
            BackgroundOwnedSingleTask.Task leaf,ProfilePermissionTransient.Proof permission,int display,
            long began,long deadline,LongSupplier clock,boolean physical)throws Exception{
        if(!(target instanceof ExplicitProfileTarget)||ContactsReadOnlyPlan.applies(target)
                ||live==null||leaf==null||!live.allIds.contains(leaf.id))
            return SelectedUnassignedRecents.detect(raw,target,live);
        try(PublicDormantRecentRead discovery=new PublicDormantRecentRead(raw,target,live,root,leaf,permission,
                display,began,deadline,clock,false,physical,physical,null,null,true);
                ProfileTaskPolicy.Recents.Observation parsed=ProfileTaskPolicy.Recents.parseObservation(raw)){
            PublicOwnGroupPhysicalFence.RecentCensus census=
                    PublicOwnGroupPhysicalFence.inspectCurrentDormantRecents(raw,parsed,discovery);
            discovery.requireFresh();
            for(PublicOwnGroupPhysicalFence.RecentRecord row:census.records.values())
                if(row.user==target.profile.userId&&row.uid==target.fullUid&&row.display==-1)
                    return SelectedUnassignedRecents.current(target,live);
            return null;
        }
    }
    static ProfileTaskPolicy.Snapshot physicalScopeSelectedIfPresent(String raw,ProfileInstallation target,
            ProfileTaskPolicy.Snapshot live,long began,long deadline,LongSupplier clock,
            ProfileTaskPolicy.MonitorRead.Scope monitor)throws Exception{
        SelectedUnassignedRecents selected=SelectedUnassignedRecents.detect(raw,target,live);
        if(selected==null)return physicalScope(raw,target,live,began,deadline,clock,monitor);
        try(ProfileTaskPolicy.Recents.Observation parsed=ProfileTaskPolicy.Recents.parseObservation(raw);
                PublicDormantRecentRead read=new PublicDormantRecentRead(raw,target,live,null,null,null,-1,began,deadline,
                        clock,true,false,false,monitor,selected)){
            read.census=PublicOwnGroupPhysicalFence.inspectCurrentDormantRecents(raw,parsed,read);
            read.initialParsed=read.census;read.finish();read.requireFresh();
            return monitor==null?read.scoped:read.scoped.monitorOnly(monitor);
        }
    }
    /** Dedicated TASK_LOCATION consumer. A projected result is never stored
     * in this read's census/scoped fields or returned as history/cleanup proof. */
    static ProfileTaskFragments.LocationRead taskLocationScopeSelectedIfPresent(String raw,ProfileInstallation target,
            ProfileTaskPolicy.Snapshot live,long began,long deadline,LongSupplier clock,
            ProfileTaskPolicy.MonitorRead.Scope monitor,PublicOwnGroupTaskFence fence,int ownedDisplay)throws Exception{
        SelectedUnassignedRecents selected=SelectedUnassignedRecents.detect(raw,target,live);
        try(ProfileTaskPolicy.Recents.Observation parsed=ProfileTaskPolicy.Recents.parseObservation(raw);
                PublicDormantRecentRead read=new PublicDormantRecentRead(raw,target,live,null,null,null,-1,began,deadline,
                        clock,true,false,false,monitor,selected)){
            read.census=PublicOwnGroupPhysicalFence.inspectCurrentDormantRecents(raw,parsed,read);
            read.initialParsed=read.census;read.requireFresh();String activities=null;
            if(ProfileTaskFragments.required(read.census)){
                activities=live.readPhysicalActivities(monitor==null?Math.min(deadline,began+1500):Math.min(deadline,monitor.deadline()));
                read.requireFresh();
                ProfileTaskFragments.LocationRead location=ProfileTaskFragments.taskLocations(read.census,activities,target,
                        live,fence,ownedDisplay,began,deadline,clock,monitor);
                if(location!=null){read.requireFresh();return location;}
            }
            // The original complete foreign/selected/retained rules decide all
            // cases outside the narrow projection, using the same captured bytes.
            read.finish(activities);read.requireFresh();
            ProfileTaskPolicy.Snapshot scoped=monitor==null?read.scoped:read.scoped.monitorOnly(monitor);
            return ProfileTaskFragments.strictLocations(scoped,target,fence,ownedDisplay,began,deadline,clock,monitor);
        }
    }
    /** Scope-only parsing never exempts a selected target or supplies a normal
     * history read. All selected live tasks remain in the returned global tree;
     * requireDedicatedEmpty/requireOnlyOwned still decides admission. */
    static ProfileTaskPolicy.Snapshot physicalScope(String raw,ProfileInstallation target,
            ProfileTaskPolicy.Snapshot live,long started,long deadline,LongSupplier clock)throws Exception{
        return physicalScope(raw,target,live,started,deadline,clock,null);
    }
    static ProfileTaskPolicy.Snapshot physicalScope(String raw,ProfileInstallation target,
            ProfileTaskPolicy.Snapshot live,long started,long deadline,LongSupplier clock,
            ProfileTaskPolicy.MonitorRead.Scope monitorScope)throws Exception{
        try(ProfileTaskPolicy.Recents.Observation parsed=ProfileTaskPolicy.Recents.parseObservation(raw);
                PublicDormantRecentRead read=new PublicDormantRecentRead(raw,target,live,null,null,null,
                        -1,started,deadline,clock,true,false,false,monitorScope)){
            read.census=PublicOwnGroupPhysicalFence.inspectCurrentDormantRecents(raw,parsed,read);
            read.initialParsed=read.census;read.finish();read.requireFresh();return monitorScope==null?read.scoped:read.scoped.monitorOnly(monitorScope);
        }
    }
    private PublicDormantRecentRead(String raw,ProfileInstallation target,ProfileTaskPolicy.Snapshot live,
            BackgroundOwnedSingleTask.Task root,BackgroundOwnedSingleTask.Task leaf,
            ProfilePermissionTransient.Proof permission,int display,
            long started,long deadline,LongSupplier clock,boolean scopeOnly,boolean initializationProbe,boolean physicalInitialization)throws Exception{
        this(raw,target,live,root,leaf,permission,display,started,deadline,clock,scopeOnly,initializationProbe,physicalInitialization,null);
    }
    private PublicDormantRecentRead(String raw,ProfileInstallation target,ProfileTaskPolicy.Snapshot live,
            BackgroundOwnedSingleTask.Task root,BackgroundOwnedSingleTask.Task leaf,
            ProfilePermissionTransient.Proof permission,int display,
            long started,long deadline,LongSupplier clock,boolean scopeOnly,boolean initializationProbe,boolean physicalInitialization,
            ProfileTaskPolicy.MonitorRead.Scope monitorScope)throws Exception{
        this(raw,target,live,root,leaf,permission,display,started,deadline,clock,scopeOnly,initializationProbe,physicalInitialization,monitorScope,null);
    }
    private PublicDormantRecentRead(String raw,ProfileInstallation target,ProfileTaskPolicy.Snapshot live,
            BackgroundOwnedSingleTask.Task root,BackgroundOwnedSingleTask.Task leaf,
            ProfilePermissionTransient.Proof permission,int display,long started,long deadline,LongSupplier clock,
            boolean scopeOnly,boolean initializationProbe,boolean physicalInitialization,
            ProfileTaskPolicy.MonitorRead.Scope monitorScope,SelectedUnassignedRecents selected)throws Exception{
        this(raw,target,live,root,leaf,permission,display,started,deadline,clock,scopeOnly,
                initializationProbe,physicalInitialization,monitorScope,selected,false);
    }
    private PublicDormantRecentRead(String raw,ProfileInstallation target,ProfileTaskPolicy.Snapshot live,
            BackgroundOwnedSingleTask.Task root,BackgroundOwnedSingleTask.Task leaf,
            ProfilePermissionTransient.Proof permission,int display,long started,long deadline,LongSupplier clock,
            boolean scopeOnly,boolean initializationProbe,boolean physicalInitialization,
            ProfileTaskPolicy.MonitorRead.Scope monitorScope,SelectedUnassignedRecents selected,boolean discoveryOnly)throws Exception{
        this.discoveryOnly=discoveryOnly;
        selectedUnassigned=selected;if(selected!=null)selected.requireCurrent(target,live);
        need(monitorScope==null||scopeOnly&&!initializationProbe&&!physicalInitialization&&root==null&&leaf==null&&permission==null,
                "DORMANT_MONITOR_OBSERVATION_ONLY");
        this.monitorScope=monitorScope;
        need(raw!=null&&target!=null&&live!=null&&clock!=null
                &&target.profile.userId==10&&target.profile.parentUserId==0
                &&started>=0&&deadline>started&&(display==-1||display>1),"DORMANT_RECENT_READ_SCOPE");
        this.raw=raw;this.target=target;this.live=live;this.display=display;
        this.root=root;this.leaf=leaf;this.permission=permission;
        this.scopeOnly=scopeOnly;this.initializationProbe=initializationProbe;this.physicalInitialization=physicalInitialization;
        this.started=started;this.deadline=deadline;this.clock=clock;requireFresh();
        need(!scopeOnly||root==null&&leaf==null&&permission==null&&!initializationProbe&&!physicalInitialization,
                "DORMANT_RECENT_SCOPE_ONLY_HAS_OWNER");
    }
    private void finish()throws Exception{finish(null);}
    private void finish(String currentActivities)throws Exception{
        need(census!=null&&census.rawSha256.equals(ProfileIdentity.sha(raw)),"DORMANT_RECENT_CENSUS_BINDING");
        if(ProfileTaskFragments.required(census)){
            requireFresh();
            String activities=currentActivities!=null?currentActivities:live.readPhysicalActivities(monitorScope==null?Math.min(deadline,started+1500):Math.min(deadline,monitorScope.deadline()));
            census=ProfileTaskFragments.resolveCurrent(census,activities,target,started,deadline,clock,monitorScope);requireFresh();
        }
        census.requireHistoryCandidatesDetached(live.allIds);
        scoped=live.forCurrentTargetPhysical(target,census);
        if(live.hasRetainedReader()&&PublicRetiredForeignObservation.required(census,target)){
            final PublicOwnGroupPhysicalFence.RecentCensus original=census;
            PublicRetiredForeignObservation.Read read=live.readRetained(census,target,started,deadline,clock,
                    new PublicRetiredForeignObservation.CurrentParser(){
                        public PublicOwnGroupPhysicalFence.RecentCensus parse(String value)throws Exception{
                            return parseRetainedBracket(value);
                        }
                        public String originalRecents(PublicOwnGroupPhysicalFence.RecentCensus requested){
                            requireFresh();need(requested==original&&census==original,"DORMANT_RETIRED_SOURCE_CHANGED");return raw;
                        }
                    });
            if(read!=null){read.outsideOwned(root,leaf,display);census=census.withRetainedForeign(read);scoped=scoped.withRetainedForeign(read);}
        }
        census.requireRetiredResolved();
        if(!scopeOnly){
            boolean leafLive=leaf!=null&&live.allIds.contains(leaf.id);
            if(leafLive){
                need(root!=null&&display>1,"DORMANT_RECENT_UNBOUND_LEAF");
                try{
                    pair=physicalInitialization?PublicOwnGroupPhysicalFence.ownedInitializationPair(
                            target,scoped,root,leaf,display,permission,clock.getAsLong())
                            :initializationProbe?PublicOwnGroupPhysicalFence.ownedInitializationHistoryPair(
                            target,scoped,root,leaf,display,permission,clock.getAsLong())
                            :PublicOwnGroupPhysicalFence.ownedPair(target,scoped,root,leaf,display,permission,clock.getAsLong());
                }catch(PublicOwnGroupPhysicalFence.OwnedGlobalPairReadChanged rejected){
                    // Preserve the same refusal object and every original guard.
                    // The marker has no message, stack, Binder call or capability.
                    bindGlobalReadStage(rejected,root,leaf,display,started,deadline,target.sha256,
                            scopeOnly,initializationProbe,physicalInitialization,discoveryOnly);
                    throw rejected;
                }
            }else{
                need(permission==null,"DORMANT_RECENT_UNBOUND_PERMISSION");
                scoped.requireDedicatedEmpty(target);
                ProfileTaskPolicy.Root currentRoot=null;
                for(ProfileTaskPolicy.Root value:live.roots)if(value.display==display){
                    need(currentRoot==null&&root!=null&&value.id==root.id,"DORMANT_RECENT_FOREIGN_ROOT_ON_DISPLAY");
                    currentRoot=value;
                }
                if(currentRoot!=null){
                    need(root.token!=null&&root.user==0&&root.parent==-1&&root.display==display
                            &&currentRoot.user==0&&currentRoot.activities==0&&!currentRoot.visible
                            &&currentRoot.base==null&&currentRoot.top==null,"DORMANT_RECENT_CURRENT_ROOT_NOT_EMPTY");
                    scoped.requireOnlyOwned(target,display,root.id,-1);
                }else if(root!=null)need(!live.allIds.contains(root.id),"DORMANT_RECENT_ROOT_RELOCATED");
            }
        }
        requireCensus();
    }
    /** Provisional parsing of this held read-only leaf only. finish() still
     * constructs the complete OwnedPair and requires the full census before
     * claim() can return it; this method grants no action or cleanup authority. */
    boolean provisionalExplicitOwnedRow(PublicOwnGroupPhysicalFence.RecentRecord row){
        requireFresh();
        if(scopeOnly||!(target instanceof ExplicitProfileTarget)||leaf==null||row==null||row.task!=leaf.id)return false;
        if(!PublicOwnGroupPhysicalFence.explicitReadonlyTypeOmitted(row,target))return false;
        need(!claimed&&root!=null&&permission==null&&display>1
                &&root.id>0&&leaf.id>0&&root.id!=leaf.id
                &&root.token!=null&&leaf.token!=null&&!Objects.equals(root.token,leaf.token)&&!root.cookies.isEmpty()
                &&root.display==display&&root.user==0&&root.parent==-1
                &&leaf.display==display&&leaf.parent==root.id&&leaf.user==target.profile.userId&&leaf.uid==target.fullUid
                &&row.root==root.id&&row.display==display&&row.user==leaf.user&&row.uid==leaf.uid
                &&live.allIds.contains(root.id)&&live.allIds.contains(leaf.id),
                "DORMANT_EXPLICIT_OWNED_PROVISIONAL_IDENTITY");
        ProfileTaskPolicy.Leaf current=live.leaves.get(leaf.id);
        need(current!=null&&current.parent==root.id&&current.display==display&&current.user==leaf.user
                &&ProfileTargetForeground.matchesName(current.name,row),
                "DORMANT_EXPLICIT_OWNED_PROVISIONAL_LIVE_JOIN");
        return true;
    }
    /** A selected row may be tentatively parsed, but no census leaves this
     * object until finish() runs every original complete pair/global check. */
    void requireOmittedRow(PublicOwnGroupPhysicalFence.RecentRecord row){
        requireFresh();
        if(scopeOnly&&live.allIds.contains(row.task)){requireScopeLiveRow(row);return;}
        if(!scopeOnly&&leaf!=null&&row.task==leaf.id&&live.allIds.contains(leaf.id))return;
        requireSelectedHistory(row);
    }
    private void requireScopeLiveRow(PublicOwnGroupPhysicalFence.RecentRecord row){
        need(scopeOnly&&selects(row)&&live.allIds.contains(row.task),"DORMANT_RECENT_SCOPE_LIVE_BINDING");
        ProfileTaskPolicy.Leaf current=live.leaves.get(row.task);
        need(current!=null&&current.user==row.user&&current.display==row.display&&current.parent==row.root
                &&ProfileTargetForeground.matchesName(current.name,row)
                &&!ProfileTargetForeground.activities(row).isEmpty(),"DORMANT_RECENT_SCOPE_LIVE_JOIN");
    }
    void requireFresh(){
        need(Thread.currentThread()==thread&&!closed,"DORMANT_RECENT_READ_RETIRED");
        long now=clock.getAsLong();
        if(monitorScope!=null)monitorScope.requireInterval(target,started,deadline,now);
        else need(now>=started&&now-started<1500&&now<deadline,"DORMANT_RECENT_READ_STALE");
    }
    boolean selects(PublicOwnGroupPhysicalFence.RecentRecord row){
        requireFresh();return row.user==target.profile.userId&&row.uid==target.fullUid;
    }
    private void requireSelectedHistory(PublicOwnGroupPhysicalFence.RecentRecord row){
        if(discoveryOnly&&row.display==-1){
            requireFresh();
            try{SelectedUnassignedRecents.current(target,live).requireRow(row,live);}
            catch(RuntimeException error){throw error;}
            catch(Exception error){throw new IllegalArgumentException("UNASSIGNED_RECENT_CURRENT_PM_CHANGED",error);}
            return;
        }
        if(selectedUnassigned==null){requireDormant(row);return;}
        requireFresh();
        try{selectedUnassigned.requireRow(row,live);}
        catch(RuntimeException error){throw error;}
        catch(Exception error){throw new IllegalArgumentException("UNASSIGNED_RECENT_CURRENT_PM_CHANGED",error);}
        PublicOwnGroupPhysicalFence.RecentRecord prior=dormant.get(row.task);
        need(prior==null||prior.identity.equals(row.identity)&&prior.rawBody.equals(row.rawBody),
                "UNASSIGNED_RECENT_CURRENT_ROW_CHANGED");
        for(PublicOwnGroupPhysicalFence.RecentRecord other:dormant.values())
            need(other.task==row.task||!other.token.equals(row.token),"UNASSIGNED_RECENT_TOKEN_REUSED");
        need(prior!=null||dormant.size()<SelectedUnassignedRecents.MAX_SELECTED_ROWS,"UNASSIGNED_RECENT_CENSUS_BOUND");
        dormant.put(row.task,row);
    }
    void requireDormant(PublicOwnGroupPhysicalFence.RecentRecord row){
        requireFresh();
        need(row!=null&&row.task>0&&row.root==row.task&&selects(row)&&row.display>1
                &&row.display!=display&&!live.allIds.contains(row.task)
                &&row.token!=null&&row.token.matches("[0-9a-f]{1,32}")
                &&ProfileTaskAffinity.components(live.launchAffinity(target),target,row.base,row.activity)
                &&"18000000".equals(row.flags)&&"[]".equals(row.activityRecords)
                &&!row.visible&&!row.hasTask,"DORMANT_RECENT_FULL_CURRENT_IDENTITY");
        need(ProfileTaskAffinity.dormant(live.launchAffinity(target),target,row.base,row.affinity)
                &&row.affinity.equals(one("^    affinity=([^\\r\\n]+)$",row.rawBody))
                &&"1".equals(one("^    autoRemoveRecents=(?:true|false) isPersistable=(?:true|false) activityType=([0-9]+)$",row.rawBody))
                &&"false".equals(one("^    hasChildPipActivity=(true|false)$",row.rawBody))
                &&"false".equals(one("^    isPerceptible=(true|false)$",row.rawBody))
                &&!Pattern.compile("(?m)^    mRootProcess=").matcher(row.rawBody).find(),"DORMANT_RECENT_ACTIVITY_NOT_DETACHED");
        PublicOwnGroupPhysicalFence.RecentRecord previous=dormant.get(row.task);
        need(previous==null||previous.identity.equals(row.identity)&&previous.rawBody.equals(row.rawBody),
                "DORMANT_RECENT_CURRENT_ROW_CHANGED");
        for(PublicOwnGroupPhysicalFence.RecentRecord other:dormant.values())
            need(other.task==row.task||!other.token.equals(row.token),"DORMANT_RECENT_TOKEN_REUSED");
        need(previous!=null||dormant.size()<ProfileTaskPolicy.MAX_LEAVES,"DORMANT_RECENT_CENSUS_BOUND");
        dormant.put(row.task,row);
    }
    private void requireCensus(){
        need(census!=null&&census.rawSha256.equals(ProfileIdentity.sha(raw)),"DORMANT_RECENT_CENSUS_BINDING");
        for(PublicOwnGroupPhysicalFence.RecentRecord row:census.records.values())if(selects(row)){
            if(scopeOnly&&live.allIds.contains(row.task)){requireScopeLiveRow(row);}
            else if(pair!=null&&row.task==pair.leaf.id){
                try{PublicOwnGroupPhysicalFence.requireCurrentOwnedRecent(row,pair);}
                catch(IllegalArgumentException refused){
                    try{OwnedRecentRejectionDiagnostic.bindCensus(refused,census,started,deadline,clock.getAsLong());}
                    catch(Throwable diagnosticUnavailable){/* Preserve the original guard failure. */}
                    if(physicalInitialization&&initializationProbe&&!scopeOnly&&!discoveryOnly&&!closed
                            &&thread==Thread.currentThread())
                        throw OwnedPermissionReadRetry.rejected(refused,pair,census,row,started,deadline,clock.getAsLong());
                    throw refused;
                }
            }else requireSelectedHistory(row);
        }
        for(Map.Entry<Integer,String> h:census.hiddenLabels.entrySet())if(!census.records.containsKey(h.getKey())){
            Matcher m=Pattern.compile("(?:^| )A=([0-9]+):([^ }]+)").matcher(h.getValue());
            need(m.find(),"DORMANT_RECENT_HIDDEN_USER_UNKNOWN");String uidText=m.group(1);
            need(!m.find()&&uidText.length()<=10,"DORMANT_RECENT_HIDDEN_UID_AMBIGUOUS");
            long uid=Long.parseLong(uidText);
            need(uid<=Integer.MAX_VALUE&&uid!=target.fullUid&&(uid/100000!=target.profile.userId
                    ||census.retainedForeign!=null&&census.retainedForeign.hidden(h.getKey(),h.getValue())),
                    "DORMANT_RECENT_UNRESOLVED_PROFILE_LABEL");
        }
    }
    private PublicOwnGroupPhysicalFence.RecentCensus parseRetainedBracket(String raw)throws Exception{
        requireFresh();
        // Reuse only a parse of exactly these immutable bytes inside this one
        // still-open read. Every real before/after system sample is retained.
        if(this.raw.equals(raw)&&initialParsed!=null){requireFresh();return initialParsed;}
        if(raw.equals(lastParsedRaw)&&lastParsed!=null){requireFresh();return lastParsed;}
        try(ProfileTaskPolicy.Recents.Observation parsed=ProfileTaskPolicy.Recents.parseObservation(raw)){
            PublicOwnGroupPhysicalFence.RecentCensus value=PublicOwnGroupPhysicalFence.inspectCurrentDormantRecents(raw,parsed,this);
            requireFresh();lastParsedRaw=raw;lastParsed=value;return value;
        }
    }
    PublicOwnGroupPhysicalFence.RecentCensus claim(String currentRaw,ProfileInstallation currentTarget,
            ProfileTaskPolicy.Snapshot currentLive)throws Exception{
        requireFresh();
        need(!scopeOnly&&!discoveryOnly&&!claimed&&census!=null&&raw==currentRaw&&target.same(currentTarget)&&live==currentLive,
                "DORMANT_RECENT_READ_REPLAY_OR_REBOUND");
        claimed=true;
        if(physicalInitialization&&initializationProbe&&!scopeOnly&&!discoveryOnly)
            OwnedPermissionReadRetry.observed(pair,census,started,deadline,clock.getAsLong());
        return census;
    }
    Map<Integer,PublicOwnGroupPhysicalFence.RecentRecord> dormantRecords(){
        requireFresh();need(claimed&&!scopeOnly,"DORMANT_RECENT_READ_NOT_CLAIMED");
        return Collections.unmodifiableMap(new LinkedHashMap<Integer,PublicOwnGroupPhysicalFence.RecentRecord>(dormant));
    }
    ProfileTaskPolicy.Snapshot scopedLive(){requireFresh();need(scoped!=null,"DORMANT_RECENT_UNFINISHED");return scoped;}
    void requirePhysicalHistoryAbsent(java.util.Set<Integer> attached){
        requireFresh();need(claimed&&!scopeOnly&&attached!=null,"DORMANT_RECENT_PHYSICAL_READ_UNBOUND");
        census.requireHistoryCandidatesDetached(attached);
        for(int id:dormant.keySet())need(!attached.contains(id),"DORMANT_RECENT_ATTACHED_IN_PHYSICAL_READ");
    }
    boolean classifies(PublicOwnGroupPhysicalFence.RecentRecord row){
        requireFresh();PublicOwnGroupPhysicalFence.RecentRecord observed=row==null?null:dormant.get(row.task);
        return claimed&&observed!=null&&Objects.equals(row.identity,observed.identity)&&Objects.equals(row.rawBody,observed.rawBody)
                &&!row.visible&&!row.hasTask;
    }
    Map<String,Object> evidence(){
        requireFresh();need(claimed&&census!=null,"DORMANT_RECENT_READ_NOT_CLAIMED");
        Map<String,Object> out=new LinkedHashMap<String,Object>();
        out.put("schema",selectedUnassigned==null?"hepta.current-target-dormant-recent.draft.v1":SelectedUnassignedRecents.CURRENT);
        if(selectedUnassigned!=null)out.put("selected_unassigned_launch_activity",selectedUnassigned.evidence());
        out.put("target_sha256",target.sha256);out.put("user_id",target.profile.userId);out.put("full_uid",target.fullUid);
        out.put("census_sha256",census.rawSha256);out.put("read_started_elapsed_ms",started);
        if(selectedUnassigned!=null)out.put("read_observed_elapsed_ms",clock.getAsLong());
        out.put("normal_operation_deadline_elapsed_ms",deadline);out.put(selectedUnassigned==null?"dormant_count":"selected_unassigned_count",dormant.size());
        List<Map<String,Object>> records=new ArrayList<Map<String,Object>>();
        for(PublicOwnGroupPhysicalFence.RecentRecord row:dormant.values()){
            Map<String,Object> record=new LinkedHashMap<String,Object>();
            record.put("task_id",row.task);record.put("task_dump_token",row.token);
            record.put("last_display_id",row.display);record.put("raw_body_sha256",ProfileIdentity.sha(row.rawBody));
            records.add(Collections.unmodifiableMap(record));
        }
        out.put(selectedUnassigned==null?"dormant_records":"selected_unassigned_records",Collections.unmodifiableList(records));
        out.put("history_excluded",false);out.put("task_adoption_or_removal_authority",false);
        out.put("same_app_launch_admitted",false);out.put("historical_receipt_used_as_authority",false);
        out.put("old_cleanup_known_changed",false);out.put("atomic_new_instance_guaranteed",false);
        return Collections.unmodifiableMap(out);
    }
    @Override public void close(){closed=true;initialParsed=null;lastParsed=null;lastParsedRaw=null;}
    /** A private marker on the original exception. It is never a read permit. */
    static final class OwnedGlobalReadStage extends Exception {
        private static final long serialVersionUID=1L;
        final Map<String,Object> data;
        OwnedGlobalReadStage(Map<String,Object> data){
            super(null,null,false,false);this.data=Collections.unmodifiableMap(new LinkedHashMap<String,Object>(data));
        }
    }
    static void bindGlobalReadStage(PublicOwnGroupPhysicalFence.OwnedGlobalPairReadChanged rejected,
            BackgroundOwnedSingleTask.Task root,BackgroundOwnedSingleTask.Task leaf,int display,
            long started,long deadline,String targetSha,boolean scopeOnly,boolean initializationProbe,
            boolean physicalInitialization,boolean discoveryOnly){
        try{
            if(rejected==null||root==null||leaf==null||rejected.root!=root||rejected.leaf!=leaf
                    ||display<=1||root.display!=display||leaf.display!=display)return;
            for(Throwable item:rejected.getSuppressed())if(item instanceof OwnedGlobalReadStage)return;
            Map<String,Object> data=new LinkedHashMap<String,Object>();
            data.put("schema","hepta.owned-global-pair-read-stage.v1");
            data.put("phase","DORMANT_FINISH_OWNED_PAIR");
            data.put("factory",physicalInitialization?"OWNED_INITIALIZATION_PAIR":
                    initializationProbe?"OWNED_INITIALIZATION_HISTORY_PAIR":"OWNED_PAIR");
            data.put("scope_only",scopeOnly);data.put("initialization_probe",initializationProbe);
            data.put("physical_initialization",physicalInitialization);data.put("discovery_only",discoveryOnly);
            data.put("read_started_elapsed_ms",started);data.put("original_deadline_elapsed_ms",deadline);
            data.put("target_sha256",targetSha!=null&&targetSha.matches("[0-9a-f]{64}")?targetSha:null);
            data.put("same_exception_root_and_leaf_objects",true);
            data.put("diagnostic_only",true);data.put("grants_authority",false);
            rejected.addSuppressed(new OwnedGlobalReadStage(data));
        }catch(Throwable unavailable){/* Diagnostic failure cannot replace the original refusal. */}
    }
    /** Copy only this private typed exception's owned task facts. No screen,
     * message, path, raw Binder token or foreign task snapshot is serialized. */
    static Map<String,Object> ownedGlobalFailureDiagnostic(Throwable error){
        try{
            java.util.IdentityHashMap<Throwable,Boolean> seen=new java.util.IdentityHashMap<Throwable,Boolean>();
            Throwable cause=error;
            for(int depth=0;cause!=null&&depth<8;depth++){
                if(seen.put(cause,Boolean.TRUE)!=null)return null;
                if(cause instanceof PublicOwnGroupPhysicalFence.OwnedGlobalPairReadChanged){
                    PublicOwnGroupPhysicalFence.OwnedGlobalPairReadChanged rejected=
                            (PublicOwnGroupPhysicalFence.OwnedGlobalPairReadChanged)cause;
                    BackgroundOwnedSingleTask.Task root=rejected.root,leaf=rejected.leaf;
                    if(root==null||leaf==null||root.display<=1||leaf.display!=root.display
                            ||root.id<=0||leaf.id<=0||root.id==leaf.id||root.user!=0
                            ||root.parent!=-1||leaf.parent!=root.id||leaf.user!=10
                            ||root.uid<0||root.uid>=100000||leaf.uid/100000!=10)return null;
                    if(!"hepta.initialization-owned-global-pair-rejected-sample.v1".equals(rejected.facts.get("schema"))
                            ||!Integer.valueOf(root.id).equals(rejected.facts.get("root_task_id"))
                            ||!Integer.valueOf(leaf.id).equals(rejected.facts.get("leaf_task_id"))
                            ||!Integer.valueOf(root.display).equals(rejected.facts.get("display_id")))return null;
                    Map<String,Object> facts=new LinkedHashMap<String,Object>();boolean complete=true;
                    String[] names={"schema","root_task_id","leaf_task_id","display_id","root_user_id",
                            "global_activity_count","task_info_activity_count","global_base","task_info_base",
                            "global_top","task_info_top","count_matches","base_matches","top_matches",
                            "presentation_retry_eligible","same_root_display_and_user","global_ownership_checked",
                            "discarded_sample_accepted","allows_input_or_cleanup"};
                    for(String name:names){
                        Object value=rejected.facts.get(name);boolean present=rejected.facts.containsKey(name);
                        boolean safe=value==null||value instanceof Integer||value instanceof Long||value instanceof Boolean
                                ||value instanceof String&&((String)value).length()<=512
                                &&("schema".equals(name)||((String)value).matches("[A-Za-z0-9_.$]+/[A-Za-z0-9_.$]+"));
                        if(!present||!safe)complete=false;
                        facts.put(name,present&&safe?value:null);
                    }
                    complete&=rejected.facts.size()==names.length;
                    Map<String,Object> data=new LinkedHashMap<String,Object>();
                    data.put("schema","hepta.owned-global-pair-rejection-diagnostic.v1");
                    data.put("typed_facts",Collections.unmodifiableMap(facts));
                    data.put("typed_facts_complete",complete);data.put("typed_fact_count",rejected.facts.size());
                    data.put("owned_display_id",root.display);data.put("root_task_id",root.id);data.put("leaf_task_id",leaf.id);
                    data.put("root_full_uid",root.uid);data.put("leaf_full_uid",leaf.uid);
                    data.put("root_token_present",root.token!=null);data.put("leaf_token_present",leaf.token!=null);
                    data.put("distinct_task_tokens",root.token!=null&&leaf.token!=null&&!Objects.equals(root.token,leaf.token));
                    Map<String,Object> stage=null;
                    for(Throwable item:rejected.getSuppressed())if(item instanceof OwnedGlobalReadStage){
                        stage=((OwnedGlobalReadStage)item).data;break;
                    }
                    data.put("read_stage",stage);data.put("read_stage_observed",stage!=null);
                    data.put("diagnostic_only",true);data.put("owned_task_data_only",true);
                    data.put("changes_admission_retry_deadline_or_cleanup",false);
                    data.put("grants_authority",false);data.put("business_resumption_allowed",false);
                    return Collections.unmodifiableMap(data);
                }
                cause=cause instanceof java.lang.reflect.InvocationTargetException?
                        ((java.lang.reflect.InvocationTargetException)cause).getTargetException():cause.getCause();
            }
        }catch(Throwable unavailable){/* The original operation failure remains decisive. */}
        return null;
    }
    private static String one(String regex,String value){
        Matcher scan=Pattern.compile(regex,Pattern.MULTILINE).matcher(value);
        need(scan.find(),"DORMANT_RECENT_FIELD_MISSING");String out=scan.group(1);
        need(!scan.find(),"DORMANT_RECENT_FIELD_DUPLICATE");return out;
    }
    private static void need(boolean value,String code){if(!value)throw new IllegalArgumentException(code);}
}
