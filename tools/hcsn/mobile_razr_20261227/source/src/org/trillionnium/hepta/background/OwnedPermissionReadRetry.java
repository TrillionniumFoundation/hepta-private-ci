package org.trillionnium.hepta.background;

import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.List;
import java.util.Objects;
import java.util.function.LongSupplier;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** Discards one contradictory initialization read. It never accepts an
 * unproven permission Activity and never launches, inputs, or adopts a task.
 * The owner consumes its pre-existing initializationRecentResampleUsed bit.
 * No map, message, historical receipt, or diagnostic is a read capability. */
final class OwnedPermissionReadRetry {
    private static final String REFUSAL="PHYSICAL_OWNED_RECENT_FOREIGN_ACTIVITY";
    private static final String CHAIN_REFUSAL="PHYSICAL_OWNED_RECENT_ACTIVITY_CHAIN";
    private static final String HOME="ctrip.android.view/ctrip.android.publicproduct.home.view.CtripHomeActivity";
    private static final String PERMISSION="com.android.permissioncontroller/com.android.permissioncontroller.permission.ui.GrantPermissionsActivity";
    private static final Pattern CHAIN=Pattern.compile("\\[ActivityRecord\\{([0-9a-f]{1,32}) u([0-9]+) ([^ \\r\\n{}]+) t([0-9]+)\\}, ActivityRecord\\{([0-9a-f]{1,32}) u([0-9]+) ([^ \\r\\n{}]+) t([0-9]+)\\}\\]");
    private static final Pattern ACTIVITIES=Pattern.compile("(?m)^    Activities=(\\[[^\\r\\n]*\\])$");
    private static final ThreadLocal<Scope> ACTIVE=new ThreadLocal<Scope>();
    private OwnedPermissionReadRetry(){}

    static Scope open(ProfileOwnedTask owner,ProfileInstallation target,int display,String taskId,
            String generation,String scopeSha,String requestId,long deadline,LongSupplier clock){
        need(ACTIVE.get()==null&&owner!=null&&target instanceof ProfileTarget&&target.profile.userId==10
                &&target.profile.parentUserId==0&&"ctrip.android.view".equals(target.packageName)
                &&target.fullUid/100000==10&&display>1&&clock!=null
                &&taskId!=null&&taskId.matches("[0-9a-f]{32}")&&generation!=null&&!generation.isEmpty()
                &&scopeSha!=null&&scopeSha.matches("[0-9a-f]{64}")&&requestId!=null&&!requestId.isEmpty(),
                "OWNED_PERMISSION_RECENT_RETRY_SCOPE");
        long now=clock.getAsLong();need(now>=0&&deadline>now,"PROFILE_PERMISSION_READ_DEADLINE");
        Scope value=new Scope(owner,target,display,taskId,generation,scopeSha,requestId,deadline,clock,now);
        ACTIVE.set(value);return value;
    }

    /** Called only at the original strict owned-row failure site, while this
     * physical read is open. Returning the original error is the default. */
    static IllegalArgumentException rejected(IllegalArgumentException original,
            PublicOwnGroupPhysicalFence.OwnedPair pair,PublicOwnGroupPhysicalFence.RecentCensus census,
            PublicOwnGroupPhysicalFence.RecentRecord row,long started,long deadline,long now){
        Scope scope=ACTIVE.get();
        if(scope==null||scope.closed||scope.used||scope.rejected!=null||scope.thread!=Thread.currentThread()
                ||original==null)return original;
        if(original.getClass()==PublicOwnGroupPhysicalFence.OwnedRecentChainMismatch.class)
            return rejectedTargetChain((PublicOwnGroupPhysicalFence.OwnedRecentChainMismatch)original,
                    scope,pair,census,row,started,deadline,now);
        if(original.getClass()!=IllegalArgumentException.class||!REFUSAL.equals(original.getMessage()))return original;
        try{
            scope.current();
            need(pair!=null&&pair.target.same(scope.target)&&pair.display==scope.display
                    &&pair.permissionActivity==null&&pair.permissionResult==null&&pair.permissionActivitiesSha==null
                    &&!pair.hasRejectedGlobalRead(),"OWNED_PERMISSION_RECENT_RETRY_PAIR");
            BackgroundOwnedSingleTask.Task root=pair.root,leaf=pair.leaf;
            requirePair(scope.target,scope.display,root,leaf);
            need(leaf.activities==1&&leaf.topUid==scope.target.fullUid&&HOME.equals(normal(leaf.base))
                    &&HOME.equals(normal(leaf.top)),"OWNED_PERMISSION_RECENT_RETRY_PRESENTATION");
            need(census!=null&&row!=null&&census.records.get(leaf.id)==row&&row.task==leaf.id
                    &&row.root==root.id&&row.display==scope.display&&row.user==leaf.user&&row.uid==leaf.uid
                    &&"18000000".equals(row.flags)&&row.rawBody!=null&&row.activityRecords!=null
                    &&census.rawSha256!=null&&census.rawSha256.matches("[0-9a-f]{64}"),
                    "OWNED_PERMISSION_RECENT_RETRY_SAME_ROW");
            need(pair.global!=null&&pair.global.allIds.contains(root.id)&&pair.global.allIds.contains(leaf.id),
                    "OWNED_PERMISSION_RECENT_RETRY_GLOBAL");
            ProfileTaskPolicy.Leaf current=pair.global.leaves.get(leaf.id);
            need(current!=null&&current.parent==root.id&&current.display==scope.display&&current.user==leaf.user,
                    "OWNED_PERMISSION_RECENT_RETRY_GLOBAL_JOIN");
            need(started>=scope.opened&&now>=started&&now-started<1500&&deadline==scope.deadline&&now<deadline
                    &&pair.observedElapsedMs>=started&&pair.observedElapsedMs<=now,
                    "PROFILE_PERMISSION_READ_DEADLINE");
            Matcher line=ACTIVITIES.matcher(row.rawBody);
            need(line.find(),"OWNED_PERMISSION_RECENT_RETRY_CHAIN");String chain=line.group(1);
            need(!line.find()&&chain.equals(row.activityRecords),"OWNED_PERMISSION_RECENT_RETRY_CHAIN");
            Matcher m=CHAIN.matcher(chain);
            need(m.matches()&&!m.group(1).equals(m.group(5))&&"10".equals(m.group(2))&&"10".equals(m.group(6))
                    &&Integer.toString(leaf.id).equals(m.group(4))&&Integer.toString(leaf.id).equals(m.group(8))
                    &&HOME.equals(normal(m.group(3)))&&PERMISSION.equals(normal(m.group(7))),
                    "OWNED_PERMISSION_RECENT_RETRY_CHAIN");
            Rejected typed=new Rejected(original,scope,pair,row,census,chain,started,deadline,now,REFUSAL);
            scope.rejected=typed;scope.outcome="MATCHING_SAMPLE_REJECTED";return typed;
        }catch(IllegalArgumentException outsideNarrowScope){return original;}
    }

    /** The strict original row guard may observe a same-target Activity
     * transition between TaskInfo and Recents. This typed exception still
     * rejects that complete sample. Only the held owner's one existing
     * initialization reread can proceed; all normal guards run on new data. */
    private static IllegalArgumentException rejectedTargetChain(
            PublicOwnGroupPhysicalFence.OwnedRecentChainMismatch original,Scope scope,
            PublicOwnGroupPhysicalFence.OwnedPair pair,PublicOwnGroupPhysicalFence.RecentCensus census,
            PublicOwnGroupPhysicalFence.RecentRecord row,long started,long deadline,long now){
        try{
            scope.current();
            need(pair!=null&&pair.target.same(scope.target)&&pair.display==scope.display
                    &&pair.permissionActivity==null&&pair.permissionResult==null&&pair.permissionActivitiesSha==null
                    &&pair.hasRejectedChainRead()&&!pair.hasRejectedGlobalRead()
                    &&original.root==pair.root&&original.leaf==pair.leaf,
                    "OWNED_TARGET_CHAIN_RETRY_ORIGINAL_PAIR");
            BackgroundOwnedSingleTask.Task root=pair.root,leaf=pair.leaf;
            requirePair(scope.target,scope.display,root,leaf);
            need(leaf.activities>0&&leaf.activities<=ProfileTaskPolicy.MAX_LEAVES&&leaf.topUid==scope.target.fullUid
                    &&targetComponent(leaf.base,scope.target)&&targetComponent(leaf.top,scope.target),
                    "OWNED_TARGET_CHAIN_RETRY_PRESENTATION");
            need(census!=null&&row!=null&&census.records.get(leaf.id)==row&&row.task==leaf.id
                    &&row.root==root.id&&row.display==scope.display&&row.user==leaf.user&&row.uid==leaf.uid
                    &&"18000000".equals(row.flags)&&row.rawBody!=null&&row.activityRecords!=null
                    &&row.token!=null&&row.token.matches("[0-9a-f]{1,32}")
                    &&targetComponent(row.base,scope.target)&&targetComponent(row.activity,scope.target)
                    &&census.rawSha256!=null&&census.rawSha256.matches("[0-9a-f]{64}"),
                    "OWNED_TARGET_CHAIN_RETRY_SAME_ROW");
            need(pair.global!=null&&pair.global.allIds.contains(root.id)&&pair.global.allIds.contains(leaf.id),
                    "OWNED_TARGET_CHAIN_RETRY_GLOBAL");
            ProfileTaskPolicy.Leaf current=pair.global.leaves.get(leaf.id);
            need(current!=null&&current.parent==root.id&&current.display==scope.display&&current.user==leaf.user,
                    "OWNED_TARGET_CHAIN_RETRY_GLOBAL_JOIN");
            need(started>=scope.opened&&now>=started&&now-started<1500&&deadline==scope.deadline&&now<deadline
                    &&pair.observedElapsedMs>=started&&pair.observedElapsedMs<=now,
                    "PROFILE_PERMISSION_READ_DEADLINE");
            Matcher line=ACTIVITIES.matcher(row.rawBody);
            need(line.find(),"OWNED_TARGET_CHAIN_RETRY_CHAIN");String chain=line.group(1);
            need(!line.find()&&chain.equals(row.activityRecords)&&!chain.contains("TaskFragment"),
                    "OWNED_TARGET_CHAIN_RETRY_CHAIN");
            List<ProfileTargetForeground.Activity> records=ProfileTargetForeground.activities(row);
            need(!records.isEmpty()&&records.size()<=ProfileTaskPolicy.MAX_LEAVES,"OWNED_TARGET_CHAIN_RETRY_CHAIN");
            for(ProfileTargetForeground.Activity value:records)
                need(value.user==leaf.user&&value.task==leaf.id&&targetComponent(value.component,scope.target),
                        "OWNED_TARGET_CHAIN_RETRY_FOREIGN_ACTIVITY");
            Rejected typed=new Rejected(original,scope,pair,row,census,chain,started,deadline,now,CHAIN_REFUSAL);
            scope.rejected=typed;scope.outcome="MATCHING_SAMPLE_REJECTED";return typed;
        }catch(IllegalArgumentException outsideNarrowScope){return original;}
    }
    private static boolean targetComponent(String value,ProfileInstallation target){
        return value!=null&&value.matches("[A-Za-z0-9_.$]+/[A-Za-z0-9_.$]+")
                &&target.packageName.equals(value.substring(0,value.indexOf('/')));
    }

    /** This private constructor can only be reached by the exact original
     * current-census failure hook above; messages and maps cannot create it. */
    static final class Rejected extends IllegalArgumentException {
        private static final long serialVersionUID=1L;
        private final Scope scope;
        private final PublicOwnGroupPhysicalFence.OwnedPair pair;
        private final PublicOwnGroupPhysicalFence.RecentRecord row;
        private final PublicOwnGroupPhysicalFence.RecentCensus census;
        private final String censusSha,chainSha,originalRefusal;
        private final long started,deadline,observed;
        private Rejected(IllegalArgumentException original,Scope scope,PublicOwnGroupPhysicalFence.OwnedPair pair,
                PublicOwnGroupPhysicalFence.RecentRecord row,PublicOwnGroupPhysicalFence.RecentCensus census,String chain,long started,long deadline,long observed,String refusal){
            super(refusal,original);this.originalRefusal=refusal;this.scope=scope;this.pair=pair;this.row=row;this.census=census;this.censusSha=census.rawSha256;
            this.chainSha=ProfileIdentity.sha(chain);this.started=started;this.deadline=deadline;this.observed=observed;
        }
    }

    /** Invoked under the original synchronized owner, after its original
     * Platform.guard and actual(true) and before the same shared bit is set. */
    static Scope beforeResample(Rejected error,ProfileOwnedTask owner,ProfileInstallation actual,
            BackgroundOwnedSingleTask.Task root,BackgroundOwnedSingleTask.Task leaf,long deadline,long now,
            boolean allowed,boolean sharedUsed,boolean retiring,boolean identityUnknown){
        Scope scope=ACTIVE.get();
        need(scope!=null&&error!=null&&error.scope==scope&&error==scope.rejected&&scope.owner==owner
                &&Thread.holdsLock(owner)&&allowed&&!sharedUsed&&!retiring&&!identityUnknown&&!scope.used,
                "PROFILE_INITIALIZATION_RESAMPLE_EXHAUSTED");
        scope.current();
        need(deadline==scope.deadline&&deadline==error.deadline&&now>=error.observed&&deadline-now>20
                &&scope.target.same(actual),"PROFILE_PERMISSION_READ_DEADLINE");
        requirePair(scope.target,scope.display,root,leaf);
        need(sameTask(root,error.pair.root)&&sameTask(leaf,error.pair.leaf),"OWNED_PERMISSION_RECENT_RETRY_OWNER_CHANGED");
        scope.used=true;scope.requested=now;return scope;
    }

    /** Only a successful strict physical census claim can supply this record.
     * It is not returned as authority and is checked again after the entire
     * original callback (including physical/window checks) returns. */
    static void observed(PublicOwnGroupPhysicalFence.OwnedPair pair,
            PublicOwnGroupPhysicalFence.RecentCensus census,long started,long deadline,long now){
        Scope scope=ACTIVE.get();if(scope==null||!scope.used)return;
        scope.current();
        need(scope.replacement==null&&pair!=null&&census!=null&&pair!=scope.rejected.pair&&census!=scope.rejected.census
                &&census.rawSha256!=null&&census.rawSha256.matches("[0-9a-f]{64}")&&deadline==scope.deadline
                &&started>=scope.requested&&now>=started&&now-started<1500&&now<deadline
                &&pair.observedElapsedMs>=started&&pair.observedElapsedMs<=now&&!pair.hasRejectedGlobalRead()&&!pair.hasRejectedChainRead()
                &&scope.target.same(pair.target)&&pair.display==scope.display,
                "OWNED_PERMISSION_RECENT_RETRY_FRESH_READ");
        requirePair(scope.target,scope.display,pair.root,pair.leaf);
        need(sameTask(scope.rejected.pair.root,pair.root)&&sameTask(scope.rejected.pair.leaf,pair.leaf),
                "OWNED_PERMISSION_RECENT_RETRY_OWNER_CHANGED");
        PublicOwnGroupPhysicalFence.RecentRecord row=census.records.get(pair.leaf.id);
        need(row!=null&&row!=scope.rejected.row&&row.user==pair.leaf.user&&row.uid==pair.leaf.uid&&row.display==scope.display
                &&row.root==pair.root.id,"OWNED_PERMISSION_RECENT_RETRY_FRESH_ROW");
        scope.replacement=pair;scope.replacementCensusSha=census.rawSha256;
        scope.replacementStarted=started;scope.replacementObserved=now;
    }

    static final class Scope implements AutoCloseable {
        private final ProfileOwnedTask owner;
        private final ProfileInstallation target;
        private final int display;
        private final String taskId,generation,scopeSha,requestId;
        private final long deadline,opened;
        private final LongSupplier clock;
        private final Thread thread=Thread.currentThread();
        private boolean closed,used,completed;
        private Rejected rejected;
        private long requested,finished,replacementStarted,replacementObserved;
        private PublicOwnGroupPhysicalFence.OwnedPair replacement;
        private String replacementCensusSha,outcome="NO_MATCHING_REJECTION";
        private Scope(ProfileOwnedTask owner,ProfileInstallation target,int display,String taskId,String generation,
                String scopeSha,String requestId,long deadline,LongSupplier clock,long opened){
            this.owner=owner;this.target=target;this.display=display;this.taskId=taskId;this.generation=generation;
            this.scopeSha=scopeSha;this.requestId=requestId;this.deadline=deadline;this.clock=clock;this.opened=opened;
        }
        private void current(){
            need(!closed&&ACTIVE.get()==this&&thread==Thread.currentThread(),"OWNED_PERMISSION_RECENT_RETRY_RETIRED");
            long now=clock.getAsLong();need(now>=opened&&now<deadline,"PROFILE_PERMISSION_READ_DEADLINE");
        }
        void finish(ProfileOwnedTask currentOwner,ProfileInstallation actual,BackgroundOwnedSingleTask.Task root,
                BackgroundOwnedSingleTask.Task leaf,long originalDeadline,long now,boolean sharedUsed,
                boolean retiring,boolean identityUnknown){
            current();
            need(currentOwner==owner&&Thread.holdsLock(owner)&&used&&sharedUsed&&!completed&&!retiring&&!identityUnknown
                    &&replacement!=null&&scopeTarget(actual)&&originalDeadline==deadline
                    &&now>=replacementObserved&&now<deadline,"OWNED_PERMISSION_RECENT_RETRY_COMPLETION");
            requirePair(target,display,root,leaf);
            need(sameTask(root,rejected.pair.root)&&sameTask(leaf,rejected.pair.leaf)
                    &&sameTask(root,replacement.root)&&sameTask(leaf,replacement.leaf),
                    "OWNED_PERMISSION_RECENT_RETRY_OWNER_CHANGED");
            completed=true;finished=now;outcome="FRESH_COMPLETE_READ_ACCEPTED";
        }
        private boolean scopeTarget(ProfileInstallation actual){return target.same(actual);}
        void failed(Throwable original){
            if(thread==Thread.currentThread()&&!closed&&ACTIVE.get()==this&&used&&!completed){
                finished=clock.getAsLong();outcome="FRESH_COMPLETE_READ_REJECTED";
            }
        }
        Map<String,Object> evidence(){
            if(rejected==null)return Collections.emptyMap();
            Map<String,Object> out=new LinkedHashMap<String,Object>();
            out.put("schema","hepta.owned-permission-recent-reread.v1");
            out.put("task_id",taskId);out.put("generation",generation);out.put("display_scope_sha256",scopeSha);
            out.put("request_id",requestId);out.put("target_sha256",target.sha256);out.put("display_id",display);
            out.put("root_task_id",rejected.pair.root.id);out.put("leaf_task_id",rejected.pair.leaf.id);
            out.put("user_id",target.profile.userId);out.put("full_uid",target.fullUid);
            out.put("original_refusal",rejected.originalRefusal);out.put("original_census_sha256",rejected.censusSha);
            out.put("original_row_sha256",ProfileIdentity.sha(rejected.row.rawBody));out.put("original_chain_sha256",rejected.chainSha);
            out.put("original_read_started_elapsed_ms",rejected.started);out.put("original_rejected_elapsed_ms",rejected.observed);
            out.put("original_deadline_elapsed_ms",deadline);out.put("shared_resample_budget_consumed",used);
            out.put("resample_requested_elapsed_ms",used?requested:null);out.put("replacement_read_started_elapsed_ms",replacement==null?null:replacementStarted);
            out.put("replacement_read_observed_elapsed_ms",replacement==null?null:replacementObserved);
            out.put("replacement_census_sha256",replacementCensusSha);out.put("finished_elapsed_ms",finished==0?null:finished);
            out.put("outcome",outcome);out.put("resample_count",used?1:0);
            out.put("original_rejected_sample_accepted",false);out.put("foreign_activity_guard_bypassed",false);
            out.put("launches_or_inputs_replayed",false);out.put("grants_input_or_cleanup_authority",false);
            return Collections.unmodifiableMap(out);
        }
        @Override public void close(){
            need(thread==Thread.currentThread()&&ACTIVE.get()==this&&!closed,"OWNED_PERMISSION_RECENT_RETRY_RETIRED");
            closed=true;ACTIVE.remove();
        }
    }
    private static void requirePair(ProfileInstallation target,int display,BackgroundOwnedSingleTask.Task root,
            BackgroundOwnedSingleTask.Task leaf){
        need(root!=null&&leaf!=null&&root.id>0&&leaf.id>0&&root.id!=leaf.id&&root.token!=null&&leaf.token!=null
                &&!Objects.equals(root.token,leaf.token)&&root.cookies!=null&&!root.cookies.isEmpty()
                &&root.display==display&&root.user==0&&root.parent==-1&&root.uid>=0&&root.uid<100000
                &&leaf.display==display&&leaf.parent==root.id&&leaf.user==target.profile.userId&&leaf.uid==target.fullUid,
                "OWNED_PERMISSION_RECENT_RETRY_OWNER");
    }
    private static boolean sameTask(BackgroundOwnedSingleTask.Task a,BackgroundOwnedSingleTask.Task b){
        return a!=null&&b!=null&&a.id==b.id&&a.display==b.display&&a.user==b.user&&a.parent==b.parent&&a.uid==b.uid
                &&a.token!=null&&Objects.equals(a.token,b.token);
    }
    private static String normal(String component){
        if(component==null)return null;int slash=component.indexOf('/');
        return slash>0&&slash+1<component.length()&&component.charAt(slash+1)=='.'
                ?component.substring(0,slash+1)+component.substring(0,slash)+component.substring(slash+1):component;
    }
    private static void need(boolean value,String code){if(!value)throw new IllegalArgumentException(code);}
}
