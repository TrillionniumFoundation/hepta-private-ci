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
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** Dedicated managed-profile admission; the user-0 and Xiaomi policies remain separate. */
public final class ProfileTaskPolicy {
    public static final int MAX_ROOTS=256, MAX_LEAVES=2048;
    private ProfileTaskPolicy() {}
    public static final class Refusal extends Exception {
        private static final long serialVersionUID=1L;
        public final String code;
        public Refusal(String code){super(code);this.code=code;}
    }
    public static void need(boolean value,String code)throws Refusal {if(!value)throw new Refusal(code);}
    /** Fixed original read bounds. Only continuous General monitoring can
     * claim the longer, live observation scope below. Request/action reads
     * keep their original 1500 ms bound and always perform fresh checks. */
    static final class MonitorRead {
        static final long GENERAL_READ_MS=4000,GENERAL_GAP_MS=4500;
        final long started,previousCheck,leaseDeadline,requestAtStart,deadline;
        private final Thread thread;
        private final boolean requestBoundsCensus;
        private boolean scopeClaimed;
        private Refusal exactDeadlineFailure;
        private GeneralMonitorRequestCompletion originalCompletion;
        private Object completionOwner;
        private boolean completedRequestDiscarded;
        MonitorRead(long now,long previous,long lease,long request,boolean frameworkReady)throws Refusal{
            this(now,previous,lease,request,frameworkReady,true);
        }
        static MonitorRead continuousGeneral(long now,long previous,long lease,long request,boolean frameworkReady)throws Refusal{
            return new MonitorRead(now,previous,lease,request,frameworkReady,false);
        }
        static long watchdogGap(boolean continuousGeneral){return continuousGeneral?GENERAL_GAP_MS:1500;}
        private MonitorRead(long now,long previous,long lease,long request,boolean frameworkReady,
                boolean requestBoundsCensus)throws Refusal{
            need(frameworkReady,"PROFILE_MONITOR_NOT_READY");
            long gap=requestBoundsCensus?1500:GENERAL_GAP_MS;
            need(now>=0&&previous>=0&&now>=previous&&previous<=Long.MAX_VALUE-gap
                    &&now<=Long.MAX_VALUE-GENERAL_READ_MS&&lease>0&&request>=0,"PROFILE_MONITOR_CLOCK_INVALID");
            started=now;previousCheck=previous;leaseDeadline=lease;requestAtStart=request;
            this.requestBoundsCensus=requestBoundsCensus;
            long cadence=previous+gap;
            if(!requestBoundsCensus)cadence=Math.min(cadence,now+GENERAL_READ_MS);
            deadline=Math.min(lease,Math.min(cadence,request!=0?request:Long.MAX_VALUE));
            thread=Thread.currentThread();
            requireFresh(now,lease,request,false);
        }
        long deadline(){return deadline;}
        void requireFresh(long now,long lease,long request,boolean retired)throws Refusal{
            need(Thread.currentThread()==thread,"PROFILE_MONITOR_THREAD_CHANGED");
            need(lease==leaseDeadline&&!retired,"PROFILE_MONITOR_LIFETIME_CHANGED");
            try{
                need(now>=started&&now<deadline&&request>=0&&(request==0||now<request),
                        "PROFILE_MONITOR_READ_DEADLINE");
            }catch(Refusal refused){exactDeadlineFailure=refused;throw refused;}
        }
        /** Preserve the actual authenticated RPC identity seen by this monitor.
         * No serialized value or zero deadline can substitute for completion. */
        void bindRequestCompletion(Object broker,GeneralMonitorRequestCompletion original){
            if(!requestBoundsCensus&&Thread.currentThread()==thread&&originalCompletion==null
                    &&original!=null&&original.binds(broker,started,requestAtStart,leaseDeadline)){
                completionOwner=broker;originalCompletion=original;
            }
        }
        boolean discardCompletedRequestDeadline(Exception failure,Object broker,
                GeneralMonitorRequestCompletion current,long now,long lease,long request,boolean retired){
            if(requestBoundsCensus||!scopeClaimed||completedRequestDiscarded||exactDeadlineFailure==null
                    ||originalCompletion==null||completionOwner!=broker||Thread.currentThread()!=thread
                    ||retired||lease!=leaseDeadline||request!=0||requestAtStart<=started||deadline!=requestAtStart
                    ||now<deadline||now<started||now>=leaseDeadline||now-started>=GENERAL_READ_MS
                    ||now<previousCheck||now-previousCheck>=GENERAL_GAP_MS)return false;
            // Scope wraps exactly this checked refusal once. A matching message,
            // a foreign refusal, or a different wrapper is never sufficient.
            if(failure!=exactDeadlineFailure&&!(failure!=null&&failure.getClass()==IllegalArgumentException.class
                    &&failure.getCause()==exactDeadlineFailure))return false;
            if(!originalCompletion.completedFor(broker,current,started,requestAtStart,leaseDeadline,now))return false;
            completedRequestDiscarded=true;return true;
        }
        Scope claimScope(ProfileInstallation target,String generation,int ownerUid,
                java.util.function.LongSupplier clock,java.util.function.LongSupplier request,
                java.util.function.BooleanSupplier retired)throws Refusal{
            need(!requestBoundsCensus&&!scopeClaimed&&Thread.currentThread()==thread,
                    "PROFILE_MONITOR_SCOPE_NOT_CONTINUOUS_OR_REPLAYED");
            need(target!=null&&target.profile.userId==10&&target.profile.parentUserId==0
                    &&ProfileIdentity.uuid(generation)&&ownerUid>=10000&&ownerUid<90000
                    &&clock!=null&&request!=null&&retired!=null,"PROFILE_MONITOR_SCOPE_BINDING");
            requireFresh(clock.getAsLong(),leaseDeadline,request.getAsLong(),retired.getAsBoolean());
            scopeClaimed=true;return new Scope(this,target,generation,ownerUid,clock,request,retired);
        }
        /** Live, same-thread, one-monitor scope; no serialized constructor and
         * no duration argument. Nested readers can only shorten this deadline.
         * It never authorizes input, adoption, history or cleanup. */
        static final class Scope implements AutoCloseable {
            private final MonitorRead parent;
            private final ProfileInstallation target;
            private final String generation;
            private final int ownerUid;
            private final java.util.function.LongSupplier clock,request;
            private final java.util.function.BooleanSupplier retired;
            private long until;
            private boolean closed;
            private Scope(MonitorRead parent,ProfileInstallation target,String generation,int ownerUid,
                    java.util.function.LongSupplier clock,java.util.function.LongSupplier request,
                    java.util.function.BooleanSupplier retired){
                this.parent=parent;this.target=target;this.generation=generation;this.ownerUid=ownerUid;
                this.clock=clock;this.request=request;this.retired=retired;until=parent.deadline;
            }
            private static void check(boolean ok,String code){if(!ok)throw new IllegalArgumentException(code);}
            void requireBinding(ProfileInstallation actual,String generation,int ownerUid){
                check(actual!=null&&target.same(actual)&&this.generation.equals(generation)&&this.ownerUid==ownerUid,
                        "PROFILE_MONITOR_SCOPE_OWNER_CHANGED");
                deadline();
            }
            void requireOwner(ProfileInstallation actual,int ownerUid){requireBinding(actual,generation,ownerUid);}
            long deadline(){
                check(!closed&&Thread.currentThread()==parent.thread,"PROFILE_MONITOR_SCOPE_RETIRED_OR_THREAD");
                long current=request.getAsLong(),now=clock.getAsLong();
                check(current>=0,"PROFILE_MONITOR_CLOCK_INVALID");
                if(current>0)until=Math.min(until,current);
                try{parent.requireFresh(now,parent.leaseDeadline,current,retired.getAsBoolean());}
                catch(Refusal refused){throw new IllegalArgumentException(refused.code,refused);}
                check(now<until,"PROFILE_MONITOR_READ_DEADLINE");return until;
            }
            void requireInterval(ProfileInstallation actual,long began,long deadline,long observed){
                requireBinding(actual,generation,ownerUid);
                long bound=deadline();
                check(began>=parent.started&&deadline>began&&deadline<=parent.deadline
                        &&observed>=began&&observed-began<GENERAL_READ_MS
                        &&observed<Math.min(deadline,bound),"PROFILE_MONITOR_CHILD_READ_REBOUND_OR_STALE");
            }
            @Override public void close(){
                check(!closed&&Thread.currentThread()==parent.thread,"PROFILE_MONITOR_SCOPE_RETIRED_OR_THREAD");closed=true;
            }
        }
        Map<String,Object> evidence(){
            Map<String,Object> row=new LinkedHashMap<String,Object>();
            row.put("schema",requestBoundsCensus?"hepta.profile-policy-monitor-read.v1":"hepta.general-profile-policy-monitor-read.v1");
            row.put("started_elapsed_ms",started);row.put("previous_check_elapsed_ms",previousCheck);
            row.put("fixed_deadline_elapsed_ms",deadline);row.put("lease_deadline_elapsed_ms",leaseDeadline);
            row.put("authenticated_request_deadline_at_start",requestAtStart);
            if(!requestBoundsCensus){
                row.put("authenticated_request_bounds_census_deadline",true);
                row.put("maximum_read_ms",GENERAL_READ_MS);row.put("maximum_successful_check_gap_ms",GENERAL_GAP_MS);
                row.put("live_observation_scope_claimed",scopeClaimed);
            }
            if(completedRequestDiscarded){
                row.put("completed_request_deadline_read_discarded",true);
                row.put("completed_original_request",originalCompletion.evidence());
                row.put("discarded_read_updates_last_successful_check",false);
                row.put("discarded_partial_read_used_as_policy",false);
            }
            row.put("deadline_refreshed",false);row.put("grants_action_or_cleanup_authority",false);
            return Collections.unmodifiableMap(row);
        }
    }
    /** Actual framework fields. Child users must never be copied from root.userId. */
    public static final class Root {
        public final int id,display,user,activities;
        public final boolean visible;
        public final String base,top;
        private final int[] childIds,childUsers;
        private final String[] childNames;
        private final int[][] childBounds;
        public Root(int id,int display,int user,int activities,boolean visible,String base,String top,
                    int[] ids,int[] users,String[] names,int[][] bounds)throws Refusal{
            need(id>0&&display>=0&&user>=0&&activities>=0&&activities<=MAX_LEAVES,"PROFILE_ROOT_FIELDS_INVALID");
            need(ids!=null&&users!=null&&names!=null&&bounds!=null&&ids.length==users.length
                    &&ids.length==names.length&&ids.length==bounds.length&&ids.length<=MAX_LEAVES,
                    "PROFILE_CHILD_ARRAYS_INCOMPLETE");
            need(validComponent(base)&&validComponent(top),"PROFILE_ROOT_COMPONENT_INVALID");
            this.id=id;this.display=display;this.user=user;this.activities=activities;this.visible=visible;
            this.base=base;this.top=top;childIds=ids.clone();childUsers=users.clone();childNames=names.clone();
            childBounds=new int[bounds.length][];Set<Integer> unique=new HashSet<Integer>();
            boolean empty=activities==0&&!visible&&base==null&&top==null;
            for(int i=0;i<ids.length;i++){
                need(ids[i]>0&&users[i]>=0&&unique.add(ids[i]),"PROFILE_CHILD_IDENTITY_INVALID");
                need(names[i]!=null&&(validName(names[i])||(empty&&"unknown".equals(names[i]))),
                        "PROFILE_CHILD_COMPONENT_UNKNOWN");
                int[] b=bounds[i];need(b!=null&&b.length==4&&b[2]>=b[0]&&b[3]>=b[1],"PROFILE_CHILD_BOUNDS_INVALID");
                for(int v:b)need(v>=-32768&&v<=32768,"PROFILE_CHILD_BOUNDS_INVALID");
                childBounds[i]=b.clone();
            }
        }
        boolean sameObservation(Root other){
            return other!=null&&id==other.id&&display==other.display&&user==other.user&&activities==other.activities&&visible==other.visible
                    &&java.util.Objects.equals(base,other.base)&&java.util.Objects.equals(top,other.top)
                    &&java.util.Arrays.equals(childIds,other.childIds)&&java.util.Arrays.equals(childUsers,other.childUsers)
                    &&java.util.Arrays.equals(childNames,other.childNames)&&java.util.Arrays.deepEquals(childBounds,other.childBounds);
        }
    }
    public static final class Leaf {
        public final int id,parent,display,user;
        public final String name;
        Leaf(Root root,int index){id=root.childIds[index];parent=root.id;display=root.display;
            user=root.childUsers[index];name=root.childNames[index];}
    }
    interface PhysicalActivityReader {String read(long deadline)throws Exception;}
    public static final class Snapshot {
        public final List<Root> roots;
        public final Map<Integer,Leaf> leaves;
        public final Set<Integer> allIds;
        private final ProfileTargetForeground.Scope foreground;
        private final PhysicalActivityReader physicalActivityReader;
        private final ProfileTaskAffinity launchAffinity;
        private final PublicRetiredForeignObservation.Read retainedForeign;
        private final PublicRetiredForeignObservation.Source retainedReader;
        private final MonitorRead.Scope monitorScope;
        private Snapshot(Snapshot source,ProfileTargetForeground.Scope scope){
            monitorScope=source.monitorScope;
            roots=source.roots;leaves=source.leaves;allIds=source.allIds;foreground=scope;
            physicalActivityReader=source.physicalActivityReader;launchAffinity=source.launchAffinity;retainedForeign=source.retainedForeign;retainedReader=source.retainedReader;
        }
        private Snapshot(Snapshot source,PhysicalActivityReader reader){
            monitorScope=source.monitorScope;
            roots=source.roots;leaves=source.leaves;allIds=source.allIds;foreground=source.foreground;physicalActivityReader=reader;launchAffinity=source.launchAffinity;retainedForeign=source.retainedForeign;retainedReader=source.retainedReader;
        }
        private Snapshot(Snapshot source,ProfileTaskAffinity affinity){
            monitorScope=source.monitorScope;
            roots=source.roots;leaves=source.leaves;allIds=source.allIds;foreground=source.foreground;
            physicalActivityReader=source.physicalActivityReader;launchAffinity=affinity;retainedForeign=source.retainedForeign;retainedReader=source.retainedReader;
        }
        private Snapshot(Snapshot source,PublicRetiredForeignObservation.Read retained){
            MonitorRead.Scope scoped=retained.monitorScopeForSnapshot();
            if(source.monitorScope!=null&&scoped!=null&&source.monitorScope!=scoped)
                throw new IllegalArgumentException("PROFILE_MONITOR_SNAPSHOT_SCOPE_CHANGED");
            monitorScope=scoped==null?source.monitorScope:scoped;
            roots=source.roots;leaves=source.leaves;allIds=source.allIds;foreground=source.foreground;
            physicalActivityReader=source.physicalActivityReader;launchAffinity=source.launchAffinity;retainedForeign=retained;retainedReader=source.retainedReader;
        }
        private Snapshot(Snapshot source,PublicRetiredForeignObservation.Source reader){
            monitorScope=source.monitorScope;
            roots=source.roots;leaves=source.leaves;allIds=source.allIds;foreground=source.foreground;
            physicalActivityReader=source.physicalActivityReader;launchAffinity=source.launchAffinity;retainedForeign=source.retainedForeign;retainedReader=reader;
        }
        private Snapshot(Snapshot source,MonitorRead.Scope monitor){
            roots=source.roots;leaves=source.leaves;allIds=source.allIds;foreground=source.foreground;
            physicalActivityReader=source.physicalActivityReader;launchAffinity=source.launchAffinity;
            retainedForeign=source.retainedForeign;retainedReader=source.retainedReader;monitorScope=monitor;
        }
        Snapshot monitorOnly(MonitorRead.Scope monitor){
            if(monitor==null)throw new IllegalArgumentException("PROFILE_MONITOR_SCOPE_REQUIRED");
            monitor.deadline();return new Snapshot(this,monitor);
        }
        Snapshot withRetainedReader(PublicRetiredForeignObservation.Source reader)throws Refusal{
            need(reader!=null&&retainedReader==null,"PROFILE_RETAINED_READER_BINDING");return new Snapshot(this,reader);
        }
        PublicRetiredForeignObservation.Read readRetained(PublicOwnGroupPhysicalFence.RecentCensus census,ProfileInstallation target,
                long started,long deadline,java.util.function.LongSupplier clock,PublicRetiredForeignObservation.Parser parser)throws Exception{
            return retainedReader==null?null:retainedReader.read(census,target,started,deadline,clock,parser);
        }
        boolean hasRetainedReader(){return retainedReader!=null;}
        Snapshot withRetainedForeign(PublicRetiredForeignObservation.Read read)throws Exception{
            need(read!=null,"PROFILE_RETAINED_READ_REQUIRED");read.requireSnapshot(this);return new Snapshot(this,read);
        }
        boolean foreignRetained(ProfileInstallation target,int task){return retainedForeign!=null&&retainedForeign.scoped(target,task);}
        PublicRetiredForeignObservation.Read retainedForeignRead(){return retainedForeign;}
        /** In-process current PM facts, separate from task fields and target wire. */
        Snapshot withResolvedActivity(ProfileInstallation target,Activity actual)throws Refusal{
            ProfileTaskAffinity value=ProfileTaskAffinity.current(target,actual);
            need(launchAffinity==null||launchAffinity.same(value),"PROFILE_AFFINITY_SNAPSHOT_REBOUND");
            return new Snapshot(this,value);
        }
        ProfileTaskAffinity launchAffinity(ProfileInstallation target){
            if(launchAffinity!=null&&!launchAffinity.target.same(target))
                throw new IllegalArgumentException("PROFILE_AFFINITY_SNAPSHOT_TARGET");
            return launchAffinity;
        }
        Snapshot withPhysicalActivityReader(PhysicalActivityReader reader)throws Refusal{
            need(reader!=null&&physicalActivityReader==null,"PROFILE_PHYSICAL_READER_BINDING");return new Snapshot(this,reader);
        }
        String readPhysicalActivities(long deadline)throws Exception{
            need(physicalActivityReader!=null,"PROFILE_PHYSICAL_ACTIVITY_SOURCE_REQUIRED");return physicalActivityReader.read(deadline);
        }
        /** Explicit current public-target scope; legacy snapshots stay strict. */
        public Snapshot forTargetPhysical(ProfileInstallation target,String completeRecents)throws Exception{
            need(foreground==null,"PROFILE_FOREGROUND_SCOPE_ALREADY_BOUND");
            return new Snapshot(this,ProfileTargetForeground.scope(this,target,completeRecents));
        }
        /** Recompute only the foreign-physical observation scope from this same
         * complete global tree and the current full census; old scopes are not
         * reused as a new current observation. Selected target IDs stay guarded. */
        Snapshot forCurrentTargetPhysical(ProfileInstallation target,PublicOwnGroupPhysicalFence.RecentCensus census)throws Exception{
            need(foreground==null||foreground.target.same(target),"PROFILE_FOREGROUND_SCOPE_CHANGED");
            return new Snapshot(this,ProfileTargetForeground.scope(this,target,census));
        }
        boolean foreignPhysical(ProfileInstallation target,int task){return foreground!=null&&foreground.exempts(target,task);}
        PublicOwnGroupPhysicalFence.RecentRecord foreignPhysicalRecord(ProfileInstallation target,int task){
            return foreignPhysical(target,task)?foreground.record(task):null;
        }
        public Snapshot(List<Root> input)throws Refusal{
            monitorScope=null;foreground=null;physicalActivityReader=null;launchAffinity=null;retainedForeign=null;retainedReader=null;
            need(input!=null&&!input.isEmpty()&&input.size()<=MAX_ROOTS,"PROFILE_GLOBAL_ROOT_QUERY_INCOMPLETE");
            List<Root> copy=new ArrayList<Root>();Map<Integer,Leaf> children=new LinkedHashMap<Integer,Leaf>();
            Set<Integer> rootIds=new HashSet<Integer>(),ids=new LinkedHashSet<Integer>();
            for(Root root:input){
                need(root!=null&&rootIds.add(root.id),"PROFILE_GLOBAL_ROOT_DUPLICATE");copy.add(root);ids.add(root.id);
                for(int i=0;i<root.childIds.length;i++){
                    Leaf leaf=new Leaf(root,i);
                    need(children.put(leaf.id,leaf)==null&&children.size()<=MAX_LEAVES,"PROFILE_GLOBAL_LEAF_DUPLICATE");
                    ids.add(leaf.id);
                }
            }
            roots=Collections.unmodifiableList(copy);leaves=Collections.unmodifiableMap(children);
            allIds=Collections.unmodifiableSet(ids);
        }
        /** A read-only snapshot outside one proven empty root. Typed unrelated
         * physical tasks retain their complete stable identity; their activity
         * presentation may advance. Task membership and relocation stay fenced. */
        List<List<?>> excludingRoot(int id){
            if(monitorScope!=null)throw new IllegalArgumentException("PROFILE_MONITOR_NO_HISTORY_PROOF");
            List<List<?>> rows=new ArrayList<List<?>>();
            for(Root root:roots)if(root.id!=id){
                if(foreground!=null&&foreground.foreignPhysicalIds.contains(root.id)){
                    rows.add(java.util.Arrays.asList("selected_foreign_physical_root",foreground.identity(root.id)));
                    for(int child:root.childIds)rows.add(java.util.Arrays.asList("selected_foreign_physical_leaf",root.id,foreground.identity(child)));
                    continue;
                }
                rows.add(java.util.Arrays.asList(root.id,root.display,root.user,root.activities,root.visible,root.base,root.top));
                for(int i=0;i<root.childIds.length;i++)rows.add(java.util.Arrays.asList(root.id,root.childIds[i],root.childUsers[i],
                        root.childNames[i],java.util.Arrays.toString(root.childBounds[i])));
            }
            return rows;
        }
        public void requireDedicatedEmpty(ProfileInstallation target)throws Refusal{
            need(monitorScope==null,"PROFILE_MONITOR_NO_EFFECT_AUTHORITY");
            for(Root root:roots)need(root.user!=target.profile.userId||foreignPhysical(target,root.id)||foreignRetained(target,root.id),"PROFILE_ALREADY_HAS_ROOT_TASK");
            for(Leaf leaf:leaves.values())need(leaf.user!=target.profile.userId||foreignPhysical(target,leaf.id)||foreignRetained(target,leaf.id),"PROFILE_ALREADY_HAS_LEAF_TASK");
        }
        public void requireOnlyOwned(ProfileInstallation target,int display,int rootId,int leafId)throws Refusal{
            need(monitorScope==null,"PROFILE_MONITOR_NO_EFFECT_AUTHORITY");
            if(retainedForeign!=null)retainedForeign.outsideOwned(display,rootId,leafId);
            int onDisplay=0;
            for(Root root:roots){
                if(root.display==display){onDisplay++;need(root.id==rootId,"PROFILE_FOREIGN_ROOT_ON_DISPLAY");}
                need(root.user!=target.profile.userId||root.id==leafId||foreignPhysical(target,root.id)||foreignRetained(target,root.id),"PROFILE_FOREIGN_TARGET_ROOT");
            }
            need(onDisplay==1,"PROFILE_OWNED_ROOT_MISSING");
            for(Leaf leaf:leaves.values()){
                if(leaf.user==target.profile.userId&&!foreignPhysical(target,leaf.id)&&!foreignRetained(target,leaf.id))
                    need(leaf.id==leafId&&leaf.parent==rootId&&leaf.display==display,"PROFILE_FOREIGN_TARGET_LEAF");
                if(leaf.display==display)
                    need((leafId>0&&leaf.id==leafId&&leaf.user==target.profile.userId&&leaf.parent==rootId)
                            ||(leafId<0&&leaf.id==rootId&&leaf.user==0),"PROFILE_FOREIGN_DISPLAY_LEAF");
            }
            if(leafId>0){Leaf leaf=leaves.get(leafId);need(leaf!=null&&leaf.user==target.profile.userId
                    &&leaf.parent==rootId&&leaf.display==display,"PROFILE_OWNED_LEAF_MISSING");}
        }
        /** Closed explicit-readonly group. Every ID is independently joined
         * to current child TaskInfo by ContactsReadOnlyGroup; this global check
         * keeps the original foreign physical/history exemptions unchanged. */
        void requireContactsGroup(ContactsReadOnlyPlan plan,int display,int rootId,Set<Integer> members)throws Refusal{
            need(monitorScope==null&&plan!=null&&members!=null&&members.size()<=2,"CONTACTS_GLOBAL_SCOPE");
            int count=0;
            for(Root root:roots){
                if(root.display==display){count++;need(root.id==rootId,"CONTACTS_FOREIGN_ROOT");}
                need(root.user!=10||members.contains(root.id)||foreignPhysical(plan.selected,root.id)
                        ||foreignRetained(plan.selected,root.id),"CONTACTS_FOREIGN_PROFILE_ROOT");
                if(root.user==10&&(plan.containsComponent(root.base)||plan.containsComponent(root.top)))
                    need(root.display==display&&root.id==rootId,"CONTACTS_DECLARED_MEMBER_ESCAPED");
            }
            need(count==1,"CONTACTS_ROOT_MISSING");
            for(Leaf leaf:leaves.values()){
                if(leaf.user==10&&(plan.containsComponent(leaf.name)||members.contains(leaf.id)))
                    need(members.contains(leaf.id)&&leaf.parent==rootId&&leaf.display==display,"CONTACTS_DECLARED_MEMBER_ESCAPED");
                if(leaf.user==10&&!foreignPhysical(plan.selected,leaf.id)&&!foreignRetained(plan.selected,leaf.id))
                    need(members.contains(leaf.id)&&leaf.parent==rootId&&leaf.display==display,"CONTACTS_FOREIGN_PROFILE_LEAF");
                if(leaf.display==display)need(members.contains(leaf.id)&&leaf.user==10&&leaf.parent==rootId
                        ||members.isEmpty()&&leaf.id==rootId&&leaf.user==0,"CONTACTS_FOREIGN_DISPLAY_LEAF");
            }
            for(int id:members){Leaf leaf=leaves.get(id);need(leaf!=null&&leaf.user==10&&leaf.parent==rootId
                    &&leaf.display==display,"CONTACTS_GLOBAL_CHILD_MISSING");}
        }
        /** The original Contacts anchor and one independently proven logical
         * leaf-root. This does not accept a second arbitrary root or reparent it. */
        void requireContactsTwoRoots(ContactsReadOnlyPlan plan,int display,int anchor,int logical,Set<Integer> children)throws Refusal{
            need(monitorScope==null&&plan!=null&&display>1&&anchor>0&&logical>0&&anchor!=logical
                    &&children!=null&&children.size()<=1&&!children.contains(anchor)&&!children.contains(logical),
                    "CONTACTS_TWO_ROOT_SCOPE");
            Set<Integer> members=new LinkedHashSet<Integer>(children);members.add(logical);int count=0;
            for(Root root:roots){
                if(root.display==display){
                    count++;need(root.id==anchor||root.id==logical,"CONTACTS_TWO_ROOT_FOREIGN");
                    if(root.id==logical)need(root.user==10&&root.childIds.length==1&&root.childIds[0]==logical
                            &&root.childUsers[0]==10&&inPackageName(root.childNames[0],plan.logical),
                            "CONTACTS_LOGICAL_ROOT_NOT_SELF_LEAF");
                    else{
                        need(root.user==0,"CONTACTS_ANCHOR_USER_CHANGED");
                        Set<Integer> ids=new LinkedHashSet<Integer>();for(int id:root.childIds)ids.add(id);
                        need(ids.equals(children)||children.isEmpty()&&(ids.isEmpty()||ids.equals(Collections.singleton(anchor))),
                                "CONTACTS_ANCHOR_CHILDREN_CHANGED");
                    }
                }
                need(root.user!=10||root.id==logical||foreignPhysical(plan.selected,root.id)
                        ||foreignRetained(plan.selected,root.id),"CONTACTS_FOREIGN_PROFILE_ROOT");
                if(root.user==10&&(plan.containsComponent(root.base)||plan.containsComponent(root.top)))
                    need(root.display==display&&root.id==logical,"CONTACTS_DECLARED_ROOT_ESCAPED");
            }
            need(count==2,"CONTACTS_TWO_ROOT_MISSING");
            for(Leaf leaf:leaves.values()){
                boolean owned=members.contains(leaf.id)&&leaf.user==10&&leaf.display==display
                        &&leaf.parent==(leaf.id==logical?logical:anchor);
                if(leaf.user==10&&(plan.containsComponent(leaf.name)||members.contains(leaf.id)))
                    need(owned,"CONTACTS_DECLARED_MEMBER_ESCAPED");
                if(leaf.user==10&&!foreignPhysical(plan.selected,leaf.id)&&!foreignRetained(plan.selected,leaf.id))
                    need(owned,"CONTACTS_FOREIGN_PROFILE_LEAF");
                if(leaf.display==display)need(owned||children.isEmpty()&&leaf.id==anchor&&leaf.parent==anchor&&leaf.user==0,
                        "CONTACTS_FOREIGN_DISPLAY_LEAF");
            }
            for(int id:members){Leaf leaf=leaves.get(id);need(leaf!=null&&leaf.user==10&&leaf.display==display
                    &&leaf.parent==(id==logical?logical:anchor),"CONTACTS_GLOBAL_MEMBER_MISSING");}
        }
        public Map<Integer,Leaf> personalTargets(ProfileInstallation target){
            Map<Integer,Leaf> result=new LinkedHashMap<Integer,Leaf>();
            for(Leaf leaf:leaves.values())if(leaf.user==0&&leaf.display==0&&inPackageName(leaf.name,target))result.put(leaf.id,leaf);
            for(Root root:roots)if(root.user==0&&root.display==0&&(inPackage(root.base,target)||inPackage(root.top,target)))
                for(int id:root.childIds){Leaf leaf=leaves.get(id);if(leaf.user==0)result.put(id,leaf);}
            return Collections.unmodifiableMap(result);
        }
        public Map<String,Object> personalAudit(ProfileInstallation target,Map<Integer,Leaf> previous){
            List<Integer> absent=new ArrayList<Integer>(),relocated=new ArrayList<Integer>(),added=new ArrayList<Integer>();
            for(Leaf old:previous.values()){
                Leaf now=leaves.get(old.id);
                if(now==null)absent.add(old.id);
                else if(now.user!=0||now.display!=0||now.parent!=old.parent)relocated.add(old.id);
            }
            Map<Integer,Leaf> current=personalTargets(target);
            for(int id:current.keySet())if(!previous.containsKey(id))added.add(id);
            Map<String,Object> out=new LinkedHashMap<String,Object>();
            out.put("schema","hepta.profile-personal-task-audit.v1");out.put("user_id",0);
            out.put("before_count",previous.size());out.put("current_count",current.size());
            out.put("absent_task_ids",Collections.unmodifiableList(absent));
            out.put("relocated_task_ids",Collections.unmodifiableList(relocated));
            out.put("new_task_ids",Collections.unmodifiableList(added));
            out.put("controls_profile_admission",false);out.put("repair_attempted",false);
            return Collections.unmodifiableMap(out);
        }
    }
    public static final class Recent {
        public final int id,user,uid;
        Recent(int id,int user,int uid){this.id=id;this.user=user;this.uid=uid;}
    }
    public static final class Recents {
        public final Map<Integer,Recent> rows;
        public final Set<Integer> ids;
        public final String sha256;
        public final int bytes;
        private Recents(Map<Integer,Recent> rows,BackgroundOwnedSingleTask.RecentTasks validated){
            this.rows=Collections.unmodifiableMap(rows);ids=validated.ids;sha256=validated.sha256;bytes=validated.bytes;
        }
        /** One synchronous observation only. The opaque proof carries the exact
         * immutable String parsed here; it is neither serialized nor cached. */
        static final class Observation implements AutoCloseable {
            private final String raw;
            private final Recents value;
            private final Thread owner;
            private boolean active=true,claimed;
            private Observation(String raw,Recents value){
                this.raw=raw;this.value=value;owner=Thread.currentThread();
            }
            private void requireActive()throws Refusal{
                need(Thread.currentThread()==owner&&active,"PROFILE_RECENT_OBSERVATION_INACTIVE");
            }
            Recents result()throws Refusal{requireActive();return value;}
            void claim(String current)throws Refusal{
                requireActive();need(!claimed,"PROFILE_RECENT_OBSERVATION_REUSED");claimed=true;
                // Reference identity also refuses another read of equal bytes.
                need(current==raw,"PROFILE_RECENT_OBSERVATION_RAW_MISMATCH");
            }
            @Override public void close(){
                if(Thread.currentThread()!=owner)throw new IllegalStateException("PROFILE_RECENT_OBSERVATION_THREAD");
                active=false;
            }
        }
        static Observation parseObservation(String raw)throws Exception{
            return new Observation(raw,parse(raw));
        }
        public static Recents parse(String text)throws Exception{
            BackgroundOwnedSingleTask.RecentTasks checked=BackgroundOwnedSingleTask.RecentTasks.parse(text);
            Map<Integer,Recent> rows=new LinkedHashMap<Integer,Recent>();int current=-1;boolean raw=false;
            Pattern header=Pattern.compile("  \\* Recent #[0-9]+: Task\\{[^\\s{}]+ #([0-9]+) .+\\}");
            Pattern identity=Pattern.compile("    userId=(0|[1-9][0-9]*) effectiveUid=([^\\s]+)(?: (.*))?");
            Pattern duplicateIdentity=Pattern.compile("(?:^|\\s)(?:userId|effectiveUid)=");
            for(String line:text.split("\\n",-1)){
                if("  Recent tasks:".equals(line)){raw=true;continue;}
                if("  Visible recent tasks (most recent first):".equals(line))break;
                if(!raw)continue;
                Matcher h=header.matcher(line);
                if(h.matches()){current=parseInt(h.group(1));continue;}
                if(line.startsWith("    userId=")){
                    Matcher m=identity.matcher(line);need(current>0&&m.matches(),"PROFILE_RECENT_USER_UNKNOWN");
                    need(m.group(3)==null||!duplicateIdentity.matcher(m.group(3)).find(),
                            "PROFILE_RECENT_IDENTITY_DUPLICATE");
                    int user=parseInt(m.group(1)),uid=recentUid(m.group(2));
                    need(uid/100000==user,"PROFILE_RECENT_UID_USER_MISMATCH");
                    need(rows.put(current,new Recent(current,user,uid))==null,"PROFILE_RECENT_IDENTITY_DUPLICATE");
                }
            }
            need(rows.keySet().equals(checked.ids),"PROFILE_RECENT_IDENTITY_INCOMPLETE");
            return new Recents(rows,checked);
        }
        // Android 16 QPR2 UserHandle.formatUid(PrintWriter,int), not a package UID guess.
        // Keep the pre-existing decimal UID input; formatted forms must be canonical.
        private static int recentUid(String text)throws Refusal{
            if(text.matches("0|[1-9][0-9]*"))return parseInt(text);
            Matcher m=Pattern.compile("u(0|[1-9][0-9]*)(ai|a|i|s)(0|[1-9][0-9]*)").matcher(text);
            need(m.matches(),"PROFILE_RECENT_UID_INVALID");
            int user=parseInt(m.group(1)),offset=parseInt(m.group(3));
            String kind=m.group(2);long appId;
            if("a".equals(kind)){
                need(offset<=79999,"PROFILE_RECENT_UID_INVALID");appId=10000L+offset;
            }else if("s".equals(kind)){
                need(user>0&&offset<=9999,"PROFILE_RECENT_UID_INVALID");appId=offset;
            }else if("ai".equals(kind)){
                // The producer uses ai at exactly FIRST_ISOLATED_UID (99000) too.
                need(offset<=9000,"PROFILE_RECENT_UID_INVALID");appId=90000L+offset;
            }else{
                need(offset>=1&&offset<=999,"PROFILE_RECENT_UID_INVALID");appId=99000L+offset;
            }
            long uid=(long)user*100000L+appId;
            need(uid>=10000L&&uid<=Integer.MAX_VALUE,"PROFILE_RECENT_UID_INVALID");
            return (int)uid;
        }
        public void requireDedicatedEmpty(ProfileInstallation target)throws Refusal{
            for(Recent row:rows.values())need(row.user!=target.profile.userId,"PROFILE_ALREADY_HAS_RECENT_TASK");
        }
        public void requireOnlyOwned(ProfileInstallation target,int leafId)throws Refusal{
            for(Recent row:rows.values())if(row.user==target.profile.userId)
                need(row.id==leafId&&row.uid==target.fullUid,"PROFILE_FOREIGN_RECENT_TASK");
        }
    }
    /** Actual PM fields, captured independently of the expected target identity. */
    public static final class Activity {
        public final String packageName,component,sourceDir,affinity,targetActivity,permission;
        public final int uid,launchMode,documentMode,flags,forbiddenMask;
        public final boolean enabled,applicationEnabled,exported;
        // Only the actual PM adapter binds this second independent ActivityInfo.
        // The existing constructor, target wire and recorded JSON cannot bind it.
        private final Activity aliasTarget;
        public Activity(String pkg,String component,int uid,int launchMode,int documentMode,int flags,
                int forbiddenMask,boolean enabled,boolean appEnabled,boolean exported,String targetActivity,
                String permission,String sourceDir,String affinity){
            packageName=pkg;this.component=component;this.uid=uid;this.launchMode=launchMode;
            this.documentMode=documentMode;this.flags=flags;this.forbiddenMask=forbiddenMask;
            this.enabled=enabled;applicationEnabled=appEnabled;this.exported=exported;
            this.targetActivity=targetActivity;this.permission=permission;this.sourceDir=sourceDir;this.affinity=affinity;
            aliasTarget=null;
        }
        private Activity(Activity entry,Activity real){
            packageName=entry.packageName;component=entry.component;uid=entry.uid;launchMode=entry.launchMode;
            documentMode=entry.documentMode;flags=entry.flags;forbiddenMask=entry.forbiddenMask;
            enabled=entry.enabled;applicationEnabled=entry.applicationEnabled;exported=entry.exported;
            targetActivity=entry.targetActivity;permission=entry.permission;sourceDir=entry.sourceDir;affinity=entry.affinity;
            aliasTarget=real;
        }
        static Activity bindAlias(Activity entry,Activity real)throws Refusal{
            need(entry!=null&&entry.aliasTarget==null&&entry.targetActivity!=null,"PROFILE_ALIAS_ENTRY_REQUIRED");
            Activity bound=new Activity(entry,real);bound.requireAliasIdentity();return bound;
        }
        boolean isAlias(){return aliasTarget!=null;}
        private void requireAliasIdentity()throws Refusal{
            need(aliasTarget!=null&&aliasTarget.aliasTarget==null&&aliasTarget.targetActivity==null
                    &&targetActivity!=null&&targetActivity.matches("[A-Za-z_$][A-Za-z0-9_.$]*")
                    &&packageName!=null&&packageName.equals(aliasTarget.packageName)
                    &&(packageName+"/"+targetActivity).equals(aliasTarget.component)
                    &&!Objects.equals(component,aliasTarget.component)&&uid==aliasTarget.uid
                    &&sourceDir!=null&&sourceDir.startsWith("/")&&sourceDir.equals(aliasTarget.sourceDir)
                    &&launchMode==aliasTarget.launchMode&&documentMode==aliasTarget.documentMode
                    &&flags==aliasTarget.flags&&forbiddenMask==aliasTarget.forbiddenMask
                    &&Objects.equals(affinity,aliasTarget.affinity),"PROFILE_ALIAS_TARGET_IDENTITY");
        }
        void requireIdentity(ProfileInstallation target)throws Refusal{
            need(target!=null&&target.packageName.equals(packageName)&&target.component.equals(component)
                    &&uid==target.fullUid&&uid/100000==target.profile.userId,"PROFILE_LAUNCH_IDENTITY_MISMATCH");
            if(targetActivity!=null){
                need(target instanceof ExplicitProfileTarget,"PROFILE_ALIAS_DOMAIN_UNSUPPORTED");requireAliasIdentity();
            }else need(aliasTarget==null,"PROFILE_ALIAS_UNEXPECTED_BINDING");
        }
        void requirePublicCapability(boolean explicit)throws Refusal{
            if(targetActivity!=null){need(explicit,"PROFILE_ALIAS_DOMAIN_UNSUPPORTED");requireAliasIdentity();}
            // Android checks the selected alias's effective enabled/exported/permission
            // fields. The real target's private entry must never be dispatched instead.
            need(enabled&&applicationEnabled&&exported&&(permission==null||permission.isEmpty())
                    &&sourceDir!=null&&sourceDir.startsWith("/")&&forbiddenMask!=0&&(flags&forbiddenMask)==0
                    &&documentMode==0&&(launchMode==0||launchMode==2||explicit&&launchMode==1),
                    "PROFILE_LAUNCH_CAPABILITY_UNAVAILABLE");
        }
        public void requireEligible(ProfileInstallation target)throws Refusal{
            requireIdentity(target);requirePublicCapability(target instanceof ExplicitProfileTarget);
        }
        String realComponent(){
            if(targetActivity==null)return component;
            if(aliasTarget==null)throw new IllegalArgumentException("PROFILE_ALIAS_CURRENT_BINDING_REQUIRED");
            return aliasTarget.component;
        }
        boolean sameDeclared(Activity a){return a!=null&&uid==a.uid&&launchMode==a.launchMode&&documentMode==a.documentMode
                &&flags==a.flags&&forbiddenMask==a.forbiddenMask&&enabled==a.enabled&&applicationEnabled==a.applicationEnabled
                &&exported==a.exported&&Objects.equals(packageName,a.packageName)&&Objects.equals(component,a.component)
                &&Objects.equals(sourceDir,a.sourceDir)&&Objects.equals(affinity,a.affinity)
                &&Objects.equals(targetActivity,a.targetActivity)&&Objects.equals(permission,a.permission);}
        public boolean same(Activity a){return sameDeclared(a)&&(aliasTarget==null?a.aliasTarget==null:aliasTarget.same(a.aliasTarget));}
    }
    private static int parseInt(String value)throws Refusal{
        try{return Integer.parseInt(value);}catch(NumberFormatException invalid){throw new Refusal("PROFILE_INTEGER_INVALID");}
    }
    private static boolean validComponent(String s){return s==null||s.matches("[A-Za-z][A-Za-z0-9_.]*/[A-Za-z_.$][A-Za-z0-9_.$]*");}
    private static boolean validName(String s){return (validComponent(s)&&s!=null)||BrokerProtocol.packageName(s);}
    private static boolean inPackageName(String s,ProfileInstallation target){return target.packageName.equals(s)||inPackage(s,target);}
    private static boolean inPackage(String s,ProfileInstallation target){return s!=null&&s.startsWith(target.packageName+"/");}
}
