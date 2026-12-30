package org.trillionnium.hepta.background;

import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** Complete read-only TaskFragment identity. A fragment is a container, never
 * an invented ActivityRecord or a task/input/removal capability. Only the
 * complete direct, same-app Activity children are supported. Empty containers
 * remain in the census; an empty Activity list is not task/display absence. */
final class ProfileTaskFragments {
    private static final int MAX=2*1024*1024;
    private static final String END="\nActivityTaskSupervisor state:\n";
    private static final Pattern RECENT=Pattern.compile("TaskFragment\\{([0-9a-f]+) mode=(fullscreen)\\}|ActivityRecord\\{([0-9a-f]+) u([0-9]+) ([A-Za-z0-9_.$]+/[A-Za-z0-9_.$]+) t([0-9]+)\\}");
    // Immutable regex programs only. Every call still creates its own Matcher and
    // performs the complete fresh raw parse; no read, target, or deadline is cached.
    private static final Pattern VISIBLE=Pattern.compile("(?:^| )visible=(true|false)(?= |$)",Pattern.MULTILINE);
    private static final Pattern VISIBLE_REQUESTED=Pattern.compile("(?:^| )visibleRequested=(true|false)(?= |$)",Pattern.MULTILINE);
    private static final Pattern PAUSED_REFERENCE=Pattern.compile("^ +mLastPausedActivity: ActivityRecord\\{[0-9a-f]+ u([0-9]+) ([A-Za-z0-9_.$]+/[A-Za-z0-9_.$]+) t-1 f\\}\\}$",Pattern.MULTILINE);
    private static final Pattern ROOT_PROCESS=Pattern.compile("^    mRootProcess=ProcessRecord\\{[0-9a-f]+ ([0-9]+):([^/ ]+)/([^ }\\r\\n]+)\\}$",Pattern.MULTILINE);
    private static final Pattern DISPLAY_LINE=Pattern.compile("^Display #([0-9]+) \\(activities from top to bottom\\):$",Pattern.MULTILINE);
    private static final Pattern FRAGMENT_HEADER=Pattern.compile("^( +)\\* TaskFragment\\{([0-9a-f]+) mode=(fullscreen) organizerUid=([0-9]+) organizerProc=([A-Za-z0-9_.$]+(?::[A-Za-z0-9_.$]+)?)\\}$",Pattern.MULTILINE);
    private static final Pattern TASK_HEADER=Pattern.compile("^( +)\\* Task\\{([0-9a-f]+) #([0-9]+) ([^{}\\r\\n]+)\\}$",Pattern.MULTILINE);
    private static final Pattern TASK_USER=Pattern.compile("(?:^| )U=([0-9]+)(?= |$)",Pattern.MULTILINE);
    private static final Pattern TASK_MODE=Pattern.compile("(?:^| )mode=([^ ]+)(?= |$)",Pattern.MULTILINE);
    private static final Pattern TASK_SIZE=Pattern.compile("(?:^| )sz=([0-9]+)(?= |$)",Pattern.MULTILINE);
    private static final Pattern ACTIVITY_HEADER=Pattern.compile("^( +)\\* Hist +#([0-9]+): ActivityRecord\\{([0-9a-f]+) u([0-9]+) ([A-Za-z0-9_.$]+/[A-Za-z0-9_.$]+) t([0-9]+)(?: f\\})?(?: isExiting)?\\}$",Pattern.MULTILINE);
    private static final Pattern AFFINITY=Pattern.compile("(?:^| )A=([^ ]+)");
    private static final Pattern COMPACT_UID=Pattern.compile("u(0|[1-9][0-9]*)a(0|[1-9][0-9]*)");
    private static final Pattern NEXT_ROOT=Pattern.compile("(?m)^(?:Display #[0-9]+ \\(activities from top to bottom\\):| {1,2}\\* Task\\{)");
    private static final Pattern HIDDEN_UID=Pattern.compile("(?:^| )A=([0-9]+):[A-Za-z0-9_.$]+(?= |\\})");
    private static final Pattern INCOMPLETE_DUMP=Pattern.compile("dump timed out|permission denial|exception while dumping|output truncated",Pattern.CASE_INSENSITIVE);
    private static final Pattern ANY_FRAGMENT=Pattern.compile("(?m)^\\s*\\* TaskFragment");
    private static final Pattern NUMERIC_UID=Pattern.compile("0|[1-9][0-9]*");
    private static final Pattern TOKEN=Pattern.compile("[0-9a-f]{1,32}");
    private static final Pattern FRAGMENT_LINE=Pattern.compile("\\s*\\* TaskFragment.*");
    private static final Pattern TASK_LINE=Pattern.compile("\\s*\\* Task.*");
    private static final Pattern ACTIVITY_LINE=Pattern.compile("\\s*\\* Hist\\b.*");
    private static final Pattern CONTAINER_LINE=Pattern.compile("\\s*\\* .*");
    private ProfileTaskFragments(){}
    private static void need(boolean value,String code){if(!value)throw new IllegalArgumentException(code);}
    private static int n(String value){try{return Integer.parseInt(value);}catch(NumberFormatException e){throw new IllegalArgumentException("FRAGMENT_INTEGER",e);}}
    private static Matcher one(String regex,String text,String code){
        return one(Pattern.compile(regex,Pattern.MULTILINE),text,code);
    }
    private static Matcher one(Pattern regex,String text,String code){
        Matcher scan=regex.matcher(text);
        need(scan.find(),code);int begin=scan.start(),end=scan.end();need(!scan.find(),code);
        scan.reset();need(scan.find()&&scan.start()==begin&&scan.end()==end,code);return scan;
    }
    private static String optional(Pattern regex,String text){
        Matcher scan=regex.matcher(text);if(!scan.find())return "";
        String value=scan.group(1);need(!scan.find(),"FRAGMENT_DUPLICATE_FIELD");return value;
    }
    private static int uid(String value){
        if(NUMERIC_UID.matcher(value).matches())return n(value);
        Matcher m=COMPACT_UID.matcher(value);
        need(m.matches(),"FRAGMENT_PROCESS_UID");long result=100000L*n(m.group(1))+10000L+n(m.group(2));
        need(n(m.group(2))<80000&&result<=Integer.MAX_VALUE,"FRAGMENT_PROCESS_UID");return (int)result;
    }
    private static final class Task {
        int id,display,user,level,size,parent;
        String token,affinity,mode,header;
        final List<Fragment> fragments=new ArrayList<Fragment>();
        final List<Integer> children=new ArrayList<Integer>();
        final List<String> direct=new ArrayList<String>();
        final List<ProfileTargetForeground.Activity> directActivities=new ArrayList<ProfileTargetForeground.Activity>();
        final List<Child> orderedChildren=new ArrayList<Child>();
    }
    static final class Fragment {
        final Task task;
        final String header,token,mode,process,packageName;
        final int organizerUid,level;
        private final List<ObservedActivity> observed=new ArrayList<ObservedActivity>();
        Fragment(Task task,String header,String token,String mode,int uid,String process,int level){
            this.task=task;this.header=header;this.token=token;this.mode=mode;organizerUid=uid;
            this.process=process;packageName=process.split(":",2)[0];this.level=level;
        }
        boolean parent(int display,int task,int user){return this.task.display==display&&this.task.id==task&&this.task.user==user;}
        String data(){return token+"|"+mode+"|"+organizerUid+"|"+process+"|"+task.id+"|"+task.token;}
    }
    private static final class Container {
        final Task task;final Fragment fragment;final int level;
        Container(Task task,Fragment fragment,int level){this.task=task;this.fragment=fragment;this.level=level;}
    }
    private static final class ObservedActivity {
        final ProfileTargetForeground.Activity value;final int ordinal,level;final Fragment fragment;
        final StringBuilder body=new StringBuilder();boolean root;int pid=-1;String process;
        ObservedActivity(ProfileTargetForeground.Activity value,int ordinal,int level,Fragment fragment){
            this.value=value;this.ordinal=ordinal;this.level=level;this.fragment=fragment;
        }
    }
    /** Complete container order only; neither a task nor an input capability. */
    private static final class Child {
        final Fragment fragment;final ObservedActivity activity;
        Child(Fragment fragment){this.fragment=fragment;activity=null;}
        Child(ObservedActivity activity){fragment=null;this.activity=activity;}
        String identity(){return fragment!=null?"fragment:"+fragment.token:activityIdentity(activity.value);}
    }
    private static String activityIdentity(ProfileTargetForeground.Activity activity){
        return "activity:"+activity.token+"|"+activity.user+"|"+activity.component+"|"+activity.task;
    }
    private static List<ObservedActivity> orderedActivities(Task task){
        List<ObservedActivity> out=new ArrayList<ObservedActivity>();
        for(int i=task.orderedChildren.size()-1;i>=0;i--){
            Child child=task.orderedChildren.get(i);
            if(child.fragment==null)out.add(child.activity);
            else for(int j=child.fragment.observed.size()-1;j>=0;j--)out.add(child.fragment.observed.get(j));
        }
        return out;
    }
    static final class Census {
        final String rawSha256;
        final Map<String,Fragment> byHeader;
        private final Map<Integer,Task> tasks;
        private final boolean completeHierarchy;
        Census(String raw,Map<String,Fragment> headers,Map<Integer,Task> tasks){
            this(raw,headers,tasks,false);
        }
        private Census(String raw,Map<String,Fragment> headers,Map<Integer,Task> tasks,boolean complete){
            rawSha256=ProfileIdentity.sha(raw);byHeader=Collections.unmodifiableMap(new LinkedHashMap<String,Fragment>(headers));
            this.tasks=Collections.unmodifiableMap(new LinkedHashMap<Integer,Task>(tasks));completeHierarchy=complete;
        }
    }
    /** Structural data only. A zero Activity count does not establish resource
     * absence or give ownership of this retained Task/TaskFragment tree. */
    static final class EmptyTask {
        final int id,display,user,uid,parent;
        final String token,affinity,packageName,header,rawBlock;
        final List<String> fragmentHeaders,fragmentTokens;
        private EmptyTask(Task task,String raw){
            id=task.id;display=task.display;user=task.user;parent=task.parent;token=task.token;
            affinity=task.affinity;header=task.header;uid=task.fragments.get(0).organizerUid;
            packageName=task.fragments.get(0).packageName;
            need(task.parent==-1&&task.level==2&&task.children.isEmpty()&&task.direct.isEmpty()
                    &&task.size==task.fragments.size(),"RETIRED_FRAGMENT_ROOT_SHAPE");
            need("false".equals(one(VISIBLE,header,"RETIRED_FRAGMENT_VISIBLE").group(1))
                    &&"false".equals(one(VISIBLE_REQUESTED,header,"RETIRED_FRAGMENT_VISIBLE_REQUESTED").group(1)),
                    "RETIRED_FRAGMENT_VISIBLE");
            List<String> heads=new ArrayList<String>(),tokens=new ArrayList<String>();
            for(Fragment fragment:task.fragments){
                need(fragment.observed.isEmpty()&&fragment.organizerUid==uid&&fragment.packageName.equals(packageName),
                        "RETIRED_FRAGMENT_NOT_EMPTY");
                heads.add(fragment.header.trim());tokens.add(fragment.token);
            }
            fragmentHeaders=Collections.unmodifiableList(heads);fragmentTokens=Collections.unmodifiableList(tokens);
            int hierarchyEnd=raw.indexOf(END);need(hierarchyEnd>0,"RETIRED_FRAGMENT_RAW_BOUNDARY");
            Matcher headerLine=one("^"+Pattern.quote(header)+"$",raw.substring(0,hierarchyEnd),"RETIRED_FRAGMENT_RAW_HEADER");
            int at=headerLine.start(),end=hierarchyEnd;
            Matcher next=NEXT_ROOT.matcher(raw);
            if(next.find(at+header.length()+1))end=Math.min(end,next.start());
            rawBlock=raw.substring(at,end);
            for(String line:rawBlock.split("\n"))if(line.contains("ActivityRecord{")){
                Matcher paused=one(PAUSED_REFERENCE,line,
                        "RETIRED_FRAGMENT_UNRESOLVED_ACTIVITY_REFERENCE");
                need(n(paused.group(1))==user&&paused.group(2).split("/",2)[0].equals(packageName),
                        "RETIRED_FRAGMENT_PAUSED_IDENTITY");
            }
        }
        String identity(){return id+"|"+display+"|"+user+"|"+uid+"|"+token+"|"+affinity+"|"+ProfileIdentity.sha(rawBlock);}
    }
    static Map<Integer,EmptyTask> emptyFragmentTasks(Census census,String raw){
        need(census!=null&&census.rawSha256.equals(ProfileIdentity.sha(raw)),"RETIRED_FRAGMENT_CENSUS_REBOUND");
        tokenOwners(census); // Every task/fragment/activity token retains its complete owner.
        Map<Integer,EmptyTask> out=new LinkedHashMap<Integer,EmptyTask>();
        for(Task task:census.tasks.values())if(task.display>1&&!task.fragments.isEmpty()){
            boolean empty=task.direct.isEmpty()&&task.children.isEmpty();
            for(Fragment fragment:task.fragments)empty&=fragment.observed.isEmpty();
            if(empty)out.put(task.id,new EmptyTask(task,raw));
        }
        return Collections.unmodifiableMap(out);
    }
    /** Identity join for a different physical task of the same foreign App.
     * Activity presentation is not compared across samples or granted effects. */
    static void requirePhysicalTaskIdentity(Census census,PublicOwnGroupPhysicalFence.RecentRecord row){
        Task task=census.tasks.get(row.task);
        need(task!=null&&(task.display==0||task.display==1)&&task.display==row.display&&task.user==row.user
                &&task.token.equals(row.token)&&task.affinity.equals(row.affinity),"RETIRED_PHYSICAL_ATM_TASK_JOIN");
        int root=task.id;Set<Integer> seen=new HashSet<Integer>();
        while(census.tasks.get(root).parent!=-1){need(seen.add(root),"RETIRED_PHYSICAL_ATM_PARENT_CYCLE");
            root=census.tasks.get(root).parent;need(census.tasks.containsKey(root),"RETIRED_PHYSICAL_ATM_PARENT_MISSING");}
        need(root==row.root&&row.affinity.startsWith(row.uid+":"),"RETIRED_PHYSICAL_ATM_ROOT_JOIN");
        String pkg=ProfileTargetForeground.component(row.base).split("/",2)[0];
        for(ProfileTargetForeground.Activity activity:task.directActivities)
            need(activity.user==row.user&&activity.task==row.task&&activity.component.split("/",2)[0].equals(pkg),
                    "RETIRED_PHYSICAL_ATM_ACTIVITY_IDENTITY");
        for(Fragment fragment:task.fragments)need(fragment.organizerUid==row.uid&&fragment.packageName.equals(pkg),
                "RETIRED_PHYSICAL_ATM_FRAGMENT_IDENTITY");
    }
    /** Bound to the untouched RecentRecord bytes and the complete live tree. */
    static final class Proof {
        private final String identity,body,children;
        final String activitiesSha256;
        private final List<ProfileTargetForeground.Activity> activities;
        private Proof(PublicOwnGroupPhysicalFence.RecentRecord row,String sha,List<ProfileTargetForeground.Activity> activities){
            identity=row.identity;body=row.rawBody;children=row.activityRecords;activitiesSha256=sha;
            this.activities=Collections.unmodifiableList(new ArrayList<ProfileTargetForeground.Activity>(activities));
        }
        List<ProfileTargetForeground.Activity> activities(PublicOwnGroupPhysicalFence.RecentRecord row){
            need(row!=null&&identity.equals(row.identity)&&body.equals(row.rawBody)&&children.equals(row.activityRecords),
                    "FRAGMENT_RECENT_PROOF_REBOUND");return activities;
        }
    }
    /** Full data for replay by the authenticated enclosing receipt. The clock
     * interval is recorded, never an input/task/cleanup capability. */
    static final class Read {
        final String raw,encoded,recentsSha256,targetSha256;final int user,uid;
        final long started,finished,deadline;
        private final ProfileTaskPolicy.MonitorRead.Scope monitorScope;
        private Read(String raw,String encoded,String recent,ProfileInstallation target,long started,long finished,long deadline){
            this(raw,encoded,recent,target,started,finished,deadline,null);
        }
        private Read(String raw,String encoded,String recent,ProfileInstallation target,long started,long finished,long deadline,
                ProfileTaskPolicy.MonitorRead.Scope monitorScope){
            this.monitorScope=monitorScope;
            if(monitorScope!=null)monitorScope.requireInterval(target,started,deadline,finished);
            need(raw!=null&&raw.getBytes(StandardCharsets.UTF_8).length>0&&raw.getBytes(StandardCharsets.UTF_8).length<=MAX
                    &&target!=null&&target.profile.userId==10&&target.profile.parentUserId==0
                    &&ProfileIdentity.hash(recent)&&started>=0&&finished>=started
                    &&(monitorScope!=null||finished-started<1500)&&finished<deadline,"FRAGMENT_READ_CONTEXT");
            this.raw=raw;this.encoded=encoded;recentsSha256=recent;targetSha256=target.sha256;user=target.profile.userId;uid=target.fullUid;
            this.started=started;this.finished=finished;this.deadline=deadline;
        }
        Map<String,Object> evidence(){
            need(monitorScope==null,"PROFILE_MONITOR_NO_SERIALIZED_PROOF");
            Map<String,Object> out=new LinkedHashMap<String,Object>();
            out.put("schema","hepta.public-profile-task-fragment-read.v1");
            out.put("target_sha256",targetSha256);out.put("target_user_id",user);out.put("target_full_uid",uid);
            out.put("recents_sha256",recentsSha256);out.put("codec","zlib-deflate-base64.v1");out.put("raw_deflate_base64",encoded);
            out.put("raw_bytes",raw.getBytes(StandardCharsets.UTF_8).length);out.put("raw_sha256",ProfileIdentity.sha(raw));
            out.put("read_started_elapsed_ms",started);out.put("read_finished_elapsed_ms",finished);
            out.put("operation_deadline_elapsed_ms",deadline);out.put("serialized_task_ids_grant_authority",false);
            return Collections.unmodifiableMap(out);
        }
        void require(PublicOwnGroupPhysicalFence.RecentCensus census,ProfileInstallation target){
            if(monitorScope!=null)monitorScope.requireInterval(target,started,deadline,finished);
            need(census!=null&&target!=null&&recentsSha256.equals(census.rawSha256)&&targetSha256.equals(target.sha256)
                    &&user==target.profile.userId&&uid==target.fullUid,"FRAGMENT_READ_REBOUND");
        }
    }
    /** A current location classification only. It is consumed once by the same
     * task fence; it is never a Fragment.Proof, a history sample, or a cleanup
     * capability. The global Binder tree is retained without removing any ID. */
    static final class LocationRead {
        final ProfileTaskPolicy.Snapshot live;
        private final ProfileInstallation target;
        private final PublicOwnGroupTaskFence fence;
        private final int display;
        private final Set<Integer> owned,physical,retained,projected;
        private final long started,finished,deadline;
        private final java.util.function.LongSupplier clock;
        private final ProfileTaskPolicy.MonitorRead.Scope monitor;
        private final Thread thread=Thread.currentThread();
        private boolean consumed;
        private LocationRead(ProfileTaskPolicy.Snapshot live,ProfileInstallation target,
                PublicOwnGroupTaskFence fence,int display,Set<Integer> owned,Set<Integer> physical,
                Set<Integer> retained,Set<Integer> projected,long started,long deadline,
                java.util.function.LongSupplier clock,ProfileTaskPolicy.MonitorRead.Scope monitor)throws Exception{
            need(live!=null&&target!=null&&fence!=null&&display>1&&owned!=null&&physical!=null
                    &&retained!=null&&projected!=null&&clock!=null,"TASK_LOCATION_READ_BINDING");
            this.live=live;this.target=target;this.fence=fence;this.display=display;
            this.owned=Collections.unmodifiableSet(new HashSet<Integer>(owned));
            this.physical=Collections.unmodifiableSet(new HashSet<Integer>(physical));
            this.retained=Collections.unmodifiableSet(new HashSet<Integer>(retained));
            this.projected=Collections.unmodifiableSet(new HashSet<Integer>(projected));
            this.started=started;this.deadline=deadline;this.clock=clock;this.monitor=monitor;
            this.finished=clock.getAsLong();requireClock(finished);
        }
        private void requireClock(long now){
            if(monitor!=null)monitor.requireInterval(target,started,deadline,now);
            else need(started>=0&&now>=started&&now-started<1500&&now<deadline,
                    "TASK_LOCATION_READ_STALE_OR_EXPIRED");
        }
        void consume(PublicOwnGroupTaskFence current,ProfileInstallation selected,int ownedDisplay,long now)throws Exception{
            need(!consumed&&Thread.currentThread()==thread&&current==fence&&selected!=null
                    &&target.same(selected)&&ownedDisplay==display,"TASK_LOCATION_READ_REPLAY_OR_REBOUND");
            need(now>=finished,"TASK_LOCATION_READ_FINISH_IN_FUTURE");
            requireClock(now);long currentNow=clock.getAsLong();need(currentNow>=now,"TASK_LOCATION_READ_CLOCK_ROLLBACK");
            requireClock(currentNow);
            Set<Integer> currentOwned=fence.locationScopeOwned(target,display);
            need(owned.equals(currentOwned),"TASK_LOCATION_READ_OWNER_CHANGED");
            for(int id:projected)need(!currentOwned.contains(id),"TASK_LOCATION_READ_OWNED_PROJECTION");
            consumed=true;
        }
        Set<Integer> physical(){need(consumed,"TASK_LOCATION_READ_NOT_CONSUMED");return physical;}
        Set<Integer> retained(){need(consumed,"TASK_LOCATION_READ_NOT_CONSUMED");return retained;}
    }
    static LocationRead strictLocations(ProfileTaskPolicy.Snapshot live,ProfileInstallation target,
            PublicOwnGroupTaskFence fence,int display,long started,long deadline,
            java.util.function.LongSupplier clock,ProfileTaskPolicy.MonitorRead.Scope monitor)throws Exception{
        Set<Integer> physical=new HashSet<Integer>(),retained=new HashSet<Integer>();
        for(int id:live.allIds){if(live.foreignPhysical(target,id))physical.add(id);if(live.foreignRetained(target,id))retained.add(id);}
        return new LocationRead(live,target,fence,display,fence.locationScopeOwned(target,display),physical,retained,
                Collections.<Integer>emptySet(),started,deadline,clock,monitor);
    }
    /** Private construction separates a location-only identity join from the
     * complete Activity presentation proof required by all other consumers. */
    static final class LocationProjection {
        private final PublicOwnGroupPhysicalFence.RecentCensus census;
        private final ProfileTaskPolicy.Snapshot live;
        private final ProfileInstallation target;
        private final Set<Integer> ids;
        private final Read read;
        private final java.util.function.LongSupplier clock;
        private final Thread thread=Thread.currentThread();
        private LocationProjection(PublicOwnGroupPhysicalFence.RecentCensus census,
                ProfileTaskPolicy.Snapshot live,ProfileInstallation target,Set<Integer> ids,Read read,
                java.util.function.LongSupplier clock){
            this.census=census;this.live=live;this.target=target;
            this.ids=Collections.unmodifiableSet(new HashSet<Integer>(ids));this.read=read;this.clock=clock;
        }
        void require(ProfileTaskPolicy.Snapshot current,ProfileInstallation selected,
                PublicOwnGroupPhysicalFence.RecentCensus rows){
            need(Thread.currentThread()==thread&&current==live&&selected!=null&&target.same(selected)&&rows==census,
                    "TASK_LOCATION_PROJECTION_REBOUND");
            read.require(census,target);long now=clock.getAsLong();
            if(read.monitorScope!=null)read.monitorScope.requireInterval(target,read.started,read.deadline,now);
            else need(now>=read.finished&&now-read.started<1500&&now<read.deadline,
                    "TASK_LOCATION_PROJECTION_STALE");
        }
        boolean contains(int id){return ids.contains(id);}
    }
    private static boolean selectedText(String value,ProfileInstallation target){
        return Pattern.compile("(?<![A-Za-z0-9_.])"+Pattern.quote(target.packageName)+"(?=$|[^A-Za-z0-9_.])").matcher(value).find()
                ||selectedUidText(value,target);
    }
    private static boolean selectedUidText(String value,ProfileInstallation target){
        return Pattern.compile("(?<![0-9])"+target.fullUid+"(?=$|[^0-9])").matcher(value).find()
                ||Pattern.compile("(?<![A-Za-z0-9])u"+target.profile.userId+"a"+(target.fullUid%100000-10000)+"(?=$|[^A-Za-z0-9])").matcher(value).find();
    }
    private static String taskOwner(Task task){return task.id+"|"+task.token+"|"+task.user+"|"+task.display+"|"+task.affinity;}
    private static void recentPhysicalTokens(PublicOwnGroupPhysicalFence.RecentRecord row,Task task,Map<String,String> tokens,String pkg){
        String value=row.activityRecords;
        need(value!=null&&value.startsWith("[")&&value.endsWith("]"),"TASK_LOCATION_RECENT_CHILD_LIST");
        String body=value.substring(1,value.length()-1);Matcher scan=RECENT.matcher(body);int at=0,count=0;
        Set<String> unique=new HashSet<String>();String owner=taskOwner(task);
        while(scan.find()){
            boolean fragment=scan.group(1)!=null;String token=fragment?scan.group(1):scan.group(3);
            need(scan.start()==at&&++count<=ProfileTaskPolicy.MAX_LEAVES&&unique.add(token),"TASK_LOCATION_RECENT_CHILD_LIST");
            String kind=fragment?"fragment:":"activity:",expected=kind+token;
            ProfileTargetForeground.Activity activity=fragment?null:new ProfileTargetForeground.Activity(token,n(scan.group(4)),scan.group(5),n(scan.group(6)));
            if(activity!=null)need(activity.user==row.user&&activity.task==row.task&&activity.component.split("/",2)[0].equals(pkg),
                    "TASK_LOCATION_RECENT_ACTIVITY_IDENTITY");
            for(Map.Entry<String,String> actual:tokens.entrySet())if(actual.getKey().endsWith(":"+token)){
                need(actual.getKey().equals(expected)&&actual.getValue().startsWith(owner+"|"),"TASK_LOCATION_TOKEN_REUSED");
                if(activity!=null){
                    boolean found=false;for(ObservedActivity current:orderedActivities(task))if(current.value.token.equals(token)){
                        need(current.value.key().equals(activity.key()),"TASK_LOCATION_ACTIVITY_TOKEN_REUSED");found=true;}
                    need(found,"TASK_LOCATION_ACTIVITY_TOKEN_UNRESOLVED");
                }
            }
            at=scan.end();if(at<body.length()){need(body.startsWith(", ",at)&&at+2<body.length(),"TASK_LOCATION_RECENT_CHILD_LIST");at+=2;}
        }
        need(count>0&&at==body.length(),"TASK_LOCATION_RECENT_CHILD_LIST");
    }
    private static boolean physicalLocationRoot(PublicOwnGroupPhysicalFence.RecentRecord row,Census tree,
            ProfileTaskPolicy.Snapshot global,ProfileInstallation target,Set<Integer> owned,Map<String,String> tokens){
        if(row==null||row.display!=0||row.root!=row.task||owned.contains(row.task)||row.uid==target.fullUid
                ||(row.user!=0&&row.user!=target.profile.userId)||row.uid/100000!=row.user
                ||row.uid%100000<10000||row.uid%100000>=90000||row.base==null||row.activity==null
                ||"null".equals(row.base)||"null".equals(row.activity)||row.affinity==null
                ||row.activityRecords==null||!row.activityRecords.contains("TaskFragment"))return false;
        String pkg=ProfileTargetForeground.component(row.base).split("/",2)[0];
        if(pkg.equals("org.trillionnium.hepta.local"))return false;
        // The same installed package has a distinct full UID in user 0 and
        // user 10. Only that exact personal-user peer may share the package
        // name here. It still needs every live/Binder/Recents/token join below;
        // this location-only result never grants input or cleanup authority.
        boolean personalSamePackage=pkg.equals(target.packageName)&&row.user==0
                &&target.profile.userId==10&&target.profile.parentUserId==0
                &&target.fullUid/100000==target.profile.userId&&row.uid==target.fullUid%100000;
        String selectedIdentityText=row.label+"\n"+row.rawBody;
        if(personalSamePackage?selectedUidText(selectedIdentityText,target):
                pkg.equals(target.packageName)||selectedText(selectedIdentityText,target))return false;
        need(ProfileTargetForeground.component(row.activity).split("/",2)[0].equals(pkg)
                &&row.affinity.equals(row.uid+":"+pkg),"TASK_LOCATION_PHYSICAL_RECENT_IDENTITY");
        Task task=tree.tasks.get(row.task);
        need(task!=null&&task.id==row.task&&task.parent==-1&&task.level==2&&task.children.isEmpty()
                &&task.display==0&&task.user==row.user&&task.token.equals(row.token)&&task.affinity.equals(row.affinity)
                &&"fullscreen".equals(task.mode)&&!task.fragments.isEmpty(),"TASK_LOCATION_PHYSICAL_ROOT_IDENTITY");
        need(tokens.get("task:"+row.token).equals(taskOwner(task)),"TASK_LOCATION_PHYSICAL_ROOT_TOKEN");
        for(Map.Entry<String,String> token:tokens.entrySet())if(token.getKey().endsWith(":"+row.token))
            need(token.getKey().equals("task:"+row.token),"TASK_LOCATION_ROOT_TOKEN_REUSED");
        ProfileTaskPolicy.Root binder=null;
        for(ProfileTaskPolicy.Root current:global.roots)if(current.id==row.task){need(binder==null,"TASK_LOCATION_BINDER_DUPLICATE");binder=current;}
        need(binder!=null&&binder.user==row.user&&binder.display==0&&binder.activities>0
                &&binder.base!=null&&binder.top!=null
                &&ProfileTargetForeground.component(binder.base).split("/",2)[0].equals(pkg)
                &&ProfileTargetForeground.component(binder.top).split("/",2)[0].equals(pkg),"TASK_LOCATION_PHYSICAL_BINDER_IDENTITY");
        int binderChildren=0;
        for(ProfileTaskPolicy.Leaf child:global.leaves.values())if(child.parent==row.task){
            need(++binderChildren<=1&&child.id==row.task&&child.user==row.user&&child.display==0
                    &&(child.name.equals(pkg)||child.name.contains("/")&&ProfileTargetForeground.component(child.name).split("/",2)[0].equals(pkg)),
                    "TASK_LOCATION_PHYSICAL_BINDER_CHILD");
        }
        for(ProfileTaskPolicy.Leaf child:global.leaves.values())if(child.id==row.task)
            need(child.parent==row.task&&child.user==row.user&&child.display==0,"TASK_LOCATION_PHYSICAL_BINDER_PARENT");
        List<ObservedActivity> children=orderedActivities(task);need(!children.isEmpty(),"TASK_LOCATION_PHYSICAL_EMPTY_ROOT");
        for(Fragment fragment:task.fragments)need(fragment.organizerUid==row.uid&&fragment.packageName.equals(pkg),"TASK_LOCATION_PHYSICAL_FRAGMENT_OWNER");
        for(ObservedActivity child:children)need(child.value.user==row.user&&child.value.task==row.task
                &&child.value.component.split("/",2)[0].equals(pkg),"TASK_LOCATION_PHYSICAL_ACTIVITY_OWNER");
        Matcher process=one(ROOT_PROCESS,row.rawBody,"TASK_LOCATION_PHYSICAL_RECENT_PROCESS");
        need(n(process.group(1))>0&&process.group(2).split(":",2)[0].equals(pkg)&&uid(process.group(3))==row.uid,
                "TASK_LOCATION_PHYSICAL_RECENT_PROCESS");
        recentPhysicalTokens(row,task,tokens,pkg);return true;
    }
    /** null means that the unchanged full scope reader must decide. A retained
     * foreign object is never classified by this physical-only projection. */
    static LocationRead taskLocations(PublicOwnGroupPhysicalFence.RecentCensus recent,String raw,
            ProfileInstallation target,ProfileTaskPolicy.Snapshot global,PublicOwnGroupTaskFence fence,int display,
            long started,long deadline,java.util.function.LongSupplier clock,ProfileTaskPolicy.MonitorRead.Scope monitor)throws Exception{
        need(recent!=null&&target!=null&&global!=null&&fence!=null&&clock!=null,"TASK_LOCATION_SCOPE_BINDING");
        Set<Integer> owned=fence.locationScopeOwned(target,display);
        Census tree=parseComplete(raw);Map<String,String> tokens=tokenOwners(tree);
        Read read=new Read(raw,monitor==null?encode(raw):null,recent.rawSha256,target,started,clock.getAsLong(),deadline,monitor);
        read.require(recent,target);
        if(PublicRetiredForeignObservation.required(recent.withFragmentRead(read),target))return null;
        Set<Integer> physical=new java.util.LinkedHashSet<Integer>();
        for(PublicOwnGroupPhysicalFence.RecentRecord row:recent.records.values())
            if(physicalLocationRoot(row,tree,global,target,owned,tokens))physical.add(row.task);
        if(physical.isEmpty())return null;
        Map<Integer,Proof> proofs=new LinkedHashMap<Integer,Proof>();Set<Integer> changed=new java.util.LinkedHashSet<Integer>();
        for(PublicOwnGroupPhysicalFence.RecentRecord row:recent.records.values())
            if(row.activityRecords!=null&&row.activityRecords.contains("TaskFragment")&&!physical.contains(row.task))
                proofs.put(row.task,resolveRecord(row,tree,changed));
        if(!changed.isEmpty())throw new CurrentReadChanged(new ChildReadMismatch(recent,tree,changed),read);
        PublicOwnGroupPhysicalFence.RecentCensus strict=recent.withTaskFragments(proofs);
        strict.requireHistoryCandidatesDetached(global.allIds);strict.requireRetiredResolved();
        LocationProjection projection=new LocationProjection(strict,global,target,physical,read,clock);
        ProfileTargetForeground.Scope scope=ProfileTargetForeground.locationScope(global,target,strict,projection);
        return new LocationRead(global,target,fence,display,owned,scope.foreignPhysicalIds,Collections.<Integer>emptySet(),
                physical,started,deadline,clock,monitor);
    }

    static PublicOwnGroupPhysicalFence.RecentCensus resolveCurrent(PublicOwnGroupPhysicalFence.RecentCensus recent,
            String raw,ProfileInstallation target,long started,long deadline,java.util.function.LongSupplier clock){
        return resolveCurrent(recent,raw,target,started,deadline,clock,null);
    }
    static PublicOwnGroupPhysicalFence.RecentCensus resolveCurrent(PublicOwnGroupPhysicalFence.RecentCensus recent,
            String raw,ProfileInstallation target,long started,long deadline,java.util.function.LongSupplier clock,
            ProfileTaskPolicy.MonitorRead.Scope monitorScope){
        need(clock!=null,"FRAGMENT_READ_CLOCK");
        if(monitorScope!=null)monitorScope.requireInterval(target,started,deadline,clock.getAsLong());
        final PublicOwnGroupPhysicalFence.RecentCensus resolved;
        try{resolved=resolve(recent,raw);}
        catch(ChildReadMismatch mixed){
            Read rejected=new Read(raw,monitorScope==null?encode(raw):null,recent.rawSha256,target,started,clock.getAsLong(),deadline,monitorScope);
            throw new CurrentReadChanged(mixed,rejected);
        }
        Read read=new Read(raw,monitorScope==null?encode(raw):null,recent.rawSha256,target,started,clock.getAsLong(),deadline,monitorScope);
        read.require(resolved,target);return resolved.withFragmentRead(read);
    }
    static Read recorded(String encoded,String recent,ProfileInstallation target,long started,long finished,long deadline){
        return new Read(decode(encoded),encoded,recent,target,started,finished,deadline);
    }
    /** Lossless transport only. Preserve the received compressed bytes; replay
     * checks decoded raw bytes/SHA and the entire identity tree, not a particular
     * zlib encoder's output. The existing 64KiB checker output limit is unchanged. */
    static String encode(String raw){
        byte[] input=raw.getBytes(StandardCharsets.UTF_8);
        need(input.length>0&&input.length<=MAX,"FRAGMENT_COMPRESSED_RAW_BOUND");
        java.util.zip.Deflater worker=new java.util.zip.Deflater(9);
        try{
            worker.setInput(input);worker.finish();java.io.ByteArrayOutputStream output=new java.io.ByteArrayOutputStream();
            byte[] block=new byte[4096];
            while(!worker.finished()){
                int count=worker.deflate(block);need(count>0||worker.finished(),"FRAGMENT_COMPRESSED_ENCODE");
                need(output.size()+count<=49152,"FRAGMENT_COMPRESSED_ENCODE_BOUND");output.write(block,0,count);
            }
            need(worker.getTotalIn()==input.length,"FRAGMENT_COMPRESSED_ENCODE");
            return java.util.Base64.getEncoder().encodeToString(output.toByteArray());
        }finally{worker.end();}
    }
    static String decode(String encoded){
        need(encoded!=null&&!encoded.isEmpty()&&encoded.length()<=65536,"FRAGMENT_COMPRESSED_INPUT_BOUND");
        final byte[] input;
        try{input=java.util.Base64.getDecoder().decode(encoded);}
        catch(IllegalArgumentException error){throw new IllegalArgumentException("FRAGMENT_COMPRESSED_BASE64",error);}
        need(input.length>0&&input.length<=49152&&java.util.Base64.getEncoder().encodeToString(input).equals(encoded),
                "FRAGMENT_COMPRESSED_BASE64");
        java.util.zip.Inflater worker=new java.util.zip.Inflater();
        try{
            worker.setInput(input);java.io.ByteArrayOutputStream output=new java.io.ByteArrayOutputStream();byte[] block=new byte[4096];
            while(!worker.finished()){
                need(!worker.needsDictionary(),"FRAGMENT_COMPRESSED_DICTIONARY");
                int count=worker.inflate(block);need(!worker.needsDictionary(),"FRAGMENT_COMPRESSED_DICTIONARY");
                need(output.size()+count<=MAX,"FRAGMENT_COMPRESSED_RAW_BOUND");output.write(block,0,count);
                need(count>0||worker.finished(),worker.needsInput()?"FRAGMENT_COMPRESSED_EOF":"FRAGMENT_COMPRESSED_STALLED");
            }
            need(worker.finished()&&!worker.needsDictionary()&&worker.getRemaining()==0&&output.size()>0,
                    "FRAGMENT_COMPRESSED_TRAILING");
            return StandardCharsets.UTF_8.newDecoder().onMalformedInput(java.nio.charset.CodingErrorAction.REPORT)
                    .onUnmappableCharacter(java.nio.charset.CodingErrorAction.REPORT)
                    .decode(java.nio.ByteBuffer.wrap(output.toByteArray())).toString();
        }catch(java.util.zip.DataFormatException|java.nio.charset.CharacterCodingException invalid){
            throw new IllegalArgumentException("FRAGMENT_COMPRESSED_DATA",invalid);
        }finally{worker.end();}
    }
    static PublicOwnGroupPhysicalFence.RecentCensus replay(PublicOwnGroupPhysicalFence.RecentCensus recent,Read read,ProfileInstallation target){
        need(read!=null&&required(recent),"FRAGMENT_RECORDED_INPUT_REQUIRED");read.require(recent,target);
        return resolve(recent,read.raw).withFragmentRead(read);
    }
    private static boolean inlineRequired(PublicOwnGroupPhysicalFence.RecentCensus census){
        for(PublicOwnGroupPhysicalFence.RecentRecord row:census.records.values())
            if(row.activityRecords!=null&&row.activityRecords.contains("TaskFragment"))return true;
        return false;
    }
    static boolean required(PublicOwnGroupPhysicalFence.RecentCensus census){
        need(census!=null,"FRAGMENT_RECENT_CENSUS_REQUIRED");
        if(inlineRequired(census)||census.requiresRetiredRead())return true;
        // Hidden profile labels still require an independent current ATM read,
        // even after their complete Recent bodies leave the visible history.
        for(Map.Entry<Integer,String> h:census.hiddenLabels.entrySet())if(!census.records.containsKey(h.getKey())){
            Matcher m=HIDDEN_UID.matcher(h.getValue());
            if(m.find()){
                int fullUid=n(m.group(1));need(!m.find(),"FRAGMENT_HIDDEN_UID_AMBIGUOUS");
                if(fullUid/100000==10&&fullUid%100000>=10000&&fullUid%100000<90000)return true;
            }
        }
        return false;
    }
    static PublicOwnGroupPhysicalFence.RecentCensus resolve(PublicOwnGroupPhysicalFence.RecentCensus recent,String raw){
        if(!required(recent))return recent;
        if(!inlineRequired(recent)){parseComplete(raw);return recent;}
        Census live=parse(raw);Map<Integer,Proof> proofs=new LinkedHashMap<Integer,Proof>();
        Set<Integer> changed=new java.util.LinkedHashSet<Integer>();
        for(PublicOwnGroupPhysicalFence.RecentRecord row:recent.records.values()){
            if(row.activityRecords==null||!row.activityRecords.contains("TaskFragment"))continue;
            proofs.put(row.task,resolveRecord(row,live,changed));
        }
        need(!proofs.isEmpty(),"FRAGMENT_PROOF_NOT_CONSUMED");
        if(!changed.isEmpty())throw new ChildReadMismatch(recent,live,changed);
        return recent.withTaskFragments(proofs);
    }
    private static Proof resolveRecord(PublicOwnGroupPhysicalFence.RecentRecord row,Census live,Set<Integer> changed){
        String value=row.activityRecords;
        need(value.startsWith("[")&&value.endsWith("]"),"FRAGMENT_RECENT_LIST");
        String body=value.substring(1,value.length()-1);Matcher scan=RECENT.matcher(body);int at=0;
        List<String> children=new ArrayList<String>();Set<String> unique=new HashSet<String>();
        while(scan.find()){
            String token=scan.group(1)!=null?scan.group(1):scan.group(3);
            need(scan.start()==at&&children.size()<ProfileTaskPolicy.MAX_LEAVES&&unique.add(token),"FRAGMENT_RECENT_LIST");
            if(scan.group(1)!=null)children.add("fragment:"+token);
            else children.add(activityIdentity(new ProfileTargetForeground.Activity(token,n(scan.group(4)),scan.group(5),n(scan.group(6)))));
            at=scan.end();
            if(at<body.length()){need(body.startsWith(", ",at)&&at+2<body.length(),"FRAGMENT_RECENT_LIST");at+=2;}
        }
        need(!children.isEmpty()&&at==body.length(),"FRAGMENT_RECENT_LIST");
        Task task=live.tasks.get(row.task);
        need(task!=null&&task.token.equals(row.token)&&task.user==row.user&&task.display==row.display
                &&task.affinity.equals(row.affinity)&&!task.fragments.isEmpty(),"FRAGMENT_RECENT_TASK_JOIN");
        int root=task.id;Set<Integer> ancestors=new HashSet<Integer>();
        while(live.tasks.get(root).parent!=-1){need(ancestors.add(root),"FRAGMENT_PARENT_CYCLE");root=live.tasks.get(root).parent;
            need(live.tasks.containsKey(root),"FRAGMENT_PARENT_MISSING");}
        need(root==row.root,"FRAGMENT_RECENT_ROOT_JOIN");
        List<ProfileTargetForeground.Activity> activities=new ArrayList<ProfileTargetForeground.Activity>();
        if(task.orderedChildren.size()!=children.size())changed.add(row.task);
        for(int i=0;i<task.orderedChildren.size();i++){
            Child child=task.orderedChildren.get(task.orderedChildren.size()-1-i);
            if(child.fragment!=null)need(child.fragment.organizerUid==row.uid,"FRAGMENT_RECENT_CHILD_JOIN");
            if(i>=children.size()||!children.get(i).equals(child.identity()))changed.add(row.task);
        }
        // Recents prints direct activities and fragments in one bottom-to-top
        // list. Keep that order and every attached activity, including an
        // INITIALIZING record whose process has not been attached yet.
        for(ObservedActivity observed:orderedActivities(task)){
            activities.add(observed.value);
            if(observed.root){
                Matcher process=one(ROOT_PROCESS,row.rawBody,"FRAGMENT_RECENT_ROOT_PROCESS");
                need(observed.pid>0&&n(process.group(1))==observed.pid&&process.group(2).equals(observed.process)
                        &&uid(process.group(3))==row.uid,"FRAGMENT_RECENT_ROOT_PROCESS");
            }
        }
        return new Proof(row,live.rawSha256,activities);
    }
    /** Re-read the complete current tree against an already joined foreign
     * physical record. This is preservation evidence, never ownership. */
    static void requirePreservedPhysical(PublicOwnGroupPhysicalFence.RecentRecord row,Census live){
        need(row!=null&&row.fragmentProof!=null&&live!=null,"FRAGMENT_PRESERVED_PROOF_REQUIRED");
        List<ProfileTargetForeground.Activity> before=row.fragmentProof.activities(row);
        Set<Integer> changed=new HashSet<Integer>();Proof current=resolveRecord(row,live,changed);
        need(changed.isEmpty(),"FRAGMENT_PRESERVED_CHILDREN_CHANGED");
        List<ProfileTargetForeground.Activity> after=current.activities(row);
        need(!before.isEmpty()&&before.size()==after.size(),"FRAGMENT_PRESERVED_ACTIVITIES_CHANGED");
        for(int i=0;i<before.size();i++)
            need(before.get(i).key().equals(after.get(i).key()),"FRAGMENT_PRESERVED_ACTIVITIES_CHANGED");
    }
    /** Hist ordinals are local to a container. Bind them, and rootOfTask, to
     * the same full parser instead of flattening a fragment into a fake row. */
    static void requirePreservedPhysicalActivity(Census live,PublicOwnGroupPhysicalFence.RecentRecord row,
            String token,int ordinal,boolean root){
        need(live!=null&&row!=null&&row.fragmentProof!=null,"FRAGMENT_PRESERVED_PROOF_REQUIRED");
        Task task=live.tasks.get(row.task);need(task!=null,"FRAGMENT_PRESERVED_TASK_MISSING");int count=0;
        for(ObservedActivity value:orderedActivities(task))if(value.value.token.equals(token)){
            count++;need(value.ordinal==ordinal&&value.root==root,"FRAGMENT_PRESERVED_ACTIVITY_CONTAINER");
        }
        need(count==1,"FRAGMENT_PRESERVED_ACTIVITY_CONTAINER");
    }
    /** A completely parsed rejected join, never a resolved census. Only the
     * original live-read entry point adds its real bounded clock context. */
    private static final class ChildReadMismatch extends IllegalArgumentException {
        private static final long serialVersionUID=1L;
        final PublicOwnGroupPhysicalFence.RecentCensus recent;final Census activities;final Set<Integer> changed;
        ChildReadMismatch(PublicOwnGroupPhysicalFence.RecentCensus recent,Census activities,Set<Integer> changed){
            super("FRAGMENT_RECENT_CHILD_JOIN");this.recent=recent;this.activities=activities;
            this.changed=Collections.unmodifiableSet(new java.util.LinkedHashSet<Integer>(changed));
        }
    }
    static final class CurrentReadChanged extends IllegalArgumentException {
        private static final long serialVersionUID=1L;
        private final ChildReadMismatch rejected;final Read read;
        private CurrentReadChanged(ChildReadMismatch rejected,Read read){
            super(rejected.getMessage(),rejected);this.rejected=rejected;this.read=read;
        }
        /** Old Activity bytes prove the OLD rejected child identities only.
         * They are never stamped fresh or returned as a current observation. */
        PublicOwnGroupPhysicalFence.RecentCensus proveUnrelated(
                PublicOwnGroupPhysicalFence.RecentCensus previous,ProfileInstallation target,
                ProfileTaskPolicy.Snapshot global,Set<Integer> owned,long began,long deadline,long now){
            need(read.monitorScope==null&&previous!=null&&previous.fragmentRead!=null&&target!=null&&global!=null&&owned!=null,
                    "FRAGMENT_REJECTED_PREVIOUS_PROOF_REQUIRED");
            read.require(rejected.recent,target);previous.fragmentRead.require(previous,target);
            need(read.started==began&&read.deadline==deadline&&now>=read.finished&&now-began<1500&&now<deadline,
                    "FRAGMENT_REJECTED_READ_STALE_OR_REBOUND");
            Census before=parse(previous.fragmentRead.raw),after=rejected.activities;
            PublicOwnGroupPhysicalFence.RecentCensus oldJoined=resolve(rejected.recent,previous.fragmentRead.raw);
            Map<String,String> oldTokens=tokenOwners(before),newTokens=tokenOwners(after);
            for(int id:rejected.changed){
                PublicOwnGroupPhysicalFence.RecentRecord row=oldJoined.records.get(id),prior=previous.records.get(id);
                Task a=before.tasks.get(id),b=after.tasks.get(id);
                need(row!=null&&prior!=null&&a!=null&&b!=null&&!owned.contains(id)
                        &&row.user==0&&row.uid>=10000&&row.uid<90000&&row.uid!=target.fullUid
                        &&(row.display==0||row.display==1)&&row.root==id
                        &&prior.user==row.user&&prior.uid==row.uid&&prior.task==row.task&&prior.root==row.root
                        &&prior.display==row.display&&prior.token.equals(row.token)&&prior.affinity.equals(row.affinity)
                        &&a.parent==-1&&b.parent==-1&&a.id==b.id&&a.display==b.display&&a.user==b.user
                        &&a.token.equals(b.token)&&a.token.equals(row.token)&&a.affinity.equals(b.affinity)
                        &&a.affinity.equals(row.affinity)&&a.mode.equals("fullscreen")&&b.mode.equals("fullscreen"),
                        "FRAGMENT_REJECTED_NOT_UNRELATED_PHYSICAL");
                String pkg=ProfileTargetForeground.component(row.base).split("/",2)[0];
                need(row.affinity.equals(row.uid+":"+pkg)
                        &&ProfileTargetForeground.component(row.activity).split("/",2)[0].equals(pkg),
                        "FRAGMENT_REJECTED_PACKAGE_SCOPE");
                for(Task task:new Task[]{a,b})for(Fragment f:task.fragments)
                    need(f.organizerUid==row.uid&&f.packageName.equals(pkg)&&f.task.user==0,
                            "FRAGMENT_REJECTED_FRAGMENT_OWNER");
                ProfileTaskPolicy.Root binder=null;
                for(ProfileTaskPolicy.Root root:global.roots)if(root.id==id){need(binder==null,"FRAGMENT_REJECTED_BINDER_DUPLICATE");binder=root;}
                need(binder!=null&&binder.user==0&&binder.display==row.display
                        &&(matchesBinder(binder,a)||matchesBinder(binder,b)),"FRAGMENT_REJECTED_BINDER_JOIN");
                for(ProfileTaskPolicy.Leaf child:global.leaves.values())need(child.parent!=id,"FRAGMENT_REJECTED_BINDER_CHILD");
                Set<String> relevant=new HashSet<String>();taskTokens(a,relevant);taskTokens(b,relevant);
                for(String token:relevant)if(oldTokens.containsKey(token)&&newTokens.containsKey(token))
                    need(oldTokens.get(token).equals(newTokens.get(token)),"FRAGMENT_REJECTED_TOKEN_REUSED");
            }
            return oldJoined;
        }
        Map<String,Object> evidence(){
            Map<String,Object> out=new LinkedHashMap<String,Object>();
            out.put("schema","hepta.rejected-unrelated-physical-read.v1");out.put("recents_sha256",rejected.recent.rawSha256);
            out.put("activity_sha256",read.raw==null?null:ProfileIdentity.sha(read.raw));out.put("changed_task_ids",new ArrayList<Integer>(rejected.changed));
            out.put("started_elapsed_ms",read.started);out.put("finished_elapsed_ms",read.finished);out.put("original_deadline_elapsed_ms",read.deadline);
            out.put("sample_admitted",false);out.put("grants_input_or_cleanup_authority",false);return Collections.unmodifiableMap(out);
        }
    }
    private static boolean matchesBinder(ProfileTaskPolicy.Root root,Task task){
        List<ObservedActivity> activities=orderedActivities(task);
        if(root.activities!=activities.size()||root.base==null||root.top==null)return false;
        boolean base=false,top=false;
        for(ObservedActivity a:activities){
            base|=ProfileTargetForeground.component(root.base).equals(a.value.component);
            top|=ProfileTargetForeground.component(root.top).equals(a.value.component);
        }
        return base&&top;
    }
    private static void token(Map<String,String> out,String token,String owner){
        need(out.put(token,owner)==null,"FRAGMENT_REJECTED_DUPLICATE_TOKEN");
    }
    private static Map<String,String> tokenOwners(Census census){
        Map<String,String> out=new LinkedHashMap<String,String>();
        for(Task task:census.tasks.values()){
            String owner=task.id+"|"+task.token+"|"+task.user+"|"+task.display+"|"+task.affinity;
            token(out,"task:"+task.token,owner);
            for(String a:task.direct)token(out,"activity:"+a,owner+"|direct");
            for(Fragment f:task.fragments){
                token(out,"fragment:"+f.token,owner+"|"+f.organizerUid+"|"+f.process);
                for(ObservedActivity a:f.observed)token(out,"activity:"+a.value.token,owner+"|"+f.token+"|"+a.value.component);
            }
        }
        return out;
    }
    private static void taskTokens(Task task,Set<String> out){
        out.add("task:"+task.token);
        for(String a:task.direct)out.add("activity:"+a);
        for(Fragment f:task.fragments){out.add("fragment:"+f.token);for(ObservedActivity a:f.observed)out.add("activity:"+a.value.token);}
    }
    private static void finish(ObservedActivity current){
        if(current==null||current.fragment==null)return;
        finishActivity(current,current.fragment);
        current.fragment.observed.add(current);
    }
    private static void finishActivity(ObservedActivity current,Fragment owner){
        Task task=owner.task;String body=current.body.toString();
        String prefix="^ {"+(current.level+2)+"}";
        Matcher names=one(prefix+"packageName=([^ ]+) processName=([^\\r\\n]+)$",body,"FRAGMENT_ACTIVITY_PACKAGE_PROCESS");
        String declaredProcess=names.group(2);
        need(names.group(1).equals(owner.packageName)&&declaredProcess.matches("[A-Za-z0-9_.$]+(?::[A-Za-z0-9_.$]+)?")
                &&declaredProcess.split(":",2)[0].equals(owner.packageName)
                &&(current.fragment==null||declaredProcess.equals(owner.process)),"FRAGMENT_ACTIVITY_PACKAGE_PROCESS");
        String app=one(prefix+"app=([^\\r\\n]+)$",body,"FRAGMENT_ACTIVITY_PROCESS").group(1);
        if("null".equals(app)){
            // Android can retain a real, not-yet-launched ActivityRecord. It is
            // still present and must never be treated as an empty fragment.
            need(one(prefix+"state=([^ ]+) delayedResume=(true|false) finishing=(true|false)$",body,
                    "FRAGMENT_ACTIVITY_PROCESS_STATE").group(1).equals("INITIALIZING"),"FRAGMENT_ACTIVITY_PROCESS_STATE");
            need(one(prefix+"windows=(.*)$",body,"FRAGMENT_ACTIVITY_PROCESS_WINDOWS").group(1).equals("[]"),
                    "FRAGMENT_ACTIVITY_PROCESS_WINDOWS");
            current.pid=-1;current.process=null;
        }else{
            Matcher process=one("^ProcessRecord\\{[0-9a-f]+ ([0-9]+):([^/ ]+)/([^ }\\r\\n]+)\\}$",app,"FRAGMENT_ACTIVITY_PROCESS");
            current.pid=n(process.group(1));current.process=process.group(2);
            need(current.pid>0&&current.process.equals(declaredProcess)&&uid(process.group(3))==owner.organizerUid,"FRAGMENT_ACTIVITY_PROCESS_UID");
        }
        need(one(prefix+"taskAffinity=([^\\r\\n]+)$",body,"FRAGMENT_ACTIVITY_AFFINITY").group(1).equals(task.affinity),"FRAGMENT_ACTIVITY_AFFINITY");
        need(ProfileTargetForeground.component(one(prefix+"mActivityComponent=([^\\r\\n]+)$",body,"FRAGMENT_ACTIVITY_COMPONENT").group(1))
                .equals(current.value.component),"FRAGMENT_ACTIVITY_COMPONENT");
        Matcher root=one(prefix+"rootOfTask=(true|false) task=Task\\{([0-9a-f]+) #([0-9]+) ([^{}\\r\\n]+)\\}$",body,"FRAGMENT_ACTIVITY_PARENT");
        need(root.group(2).equals(task.token)&&n(root.group(3))==task.id&&optional(AFFINITY,root.group(4)).equals(task.affinity),"FRAGMENT_ACTIVITY_PARENT");
        need(one(prefix+"dataDir=([^\\r\\n]+)$",body,"FRAGMENT_ACTIVITY_DATA_DIRECTORY").group(1)
                .equals("/data/user/"+task.user+"/"+owner.packageName),"FRAGMENT_ACTIVITY_DATA_DIRECTORY");
        need(current.value.component.split("/",2)[0].equals(owner.packageName),"FRAGMENT_ACTIVITY_CROSS_PACKAGE");
        current.root="true".equals(root.group(1));
    }
    static Census parse(String raw){return parse(raw,false);}
    static Census parseComplete(String raw){return parse(raw,true);}
    /** Complete current hierarchy, not historical numeric or allocation hints. */
    static void requireDetachedAbsent(Census census,Set<Integer> ids,Set<String> tokens){
        need(census!=null&&census.completeHierarchy&&ids!=null&&!ids.isEmpty()
                &&tokens!=null&&tokens.size()==ids.size(),"RETIRED_DETACHED_ATM_CENSUS");
        Map<String,String> owners=tokenOwners(census);
        for(int id:ids)need(id>0&&!census.tasks.containsKey(id),"RETIRED_DETACHED_ATM_ATTACHED");
        for(String token:tokens){
            need(token!=null&&TOKEN.matcher(token).matches(),"RETIRED_DETACHED_ATM_TOKEN");
            for(String key:owners.keySet())need(!key.endsWith(":"+token),"RETIRED_DETACHED_ATM_TOKEN_REUSED");
        }
    }
    private static Census parse(String raw,boolean complete){
        need(raw!=null&&raw.getBytes(StandardCharsets.UTF_8).length<=MAX&&raw.indexOf('\0')<0
                &&raw.startsWith("ACTIVITY MANAGER ACTIVITIES (dumpsys activity activities)\n")
                &&!INCOMPLETE_DUMP.matcher(raw).find(),"FRAGMENT_COMPLETE_DUMP");
        int end=raw.indexOf(END);need(end>=0&&end==raw.lastIndexOf(END),"FRAGMENT_HIERARCHY_BOUNDARY");
        String hierarchy=raw.substring(0,end);Map<Integer,Task> tasks=new LinkedHashMap<Integer,Task>();
        Map<String,Fragment> fragments=new LinkedHashMap<String,Fragment>(),headers=new LinkedHashMap<String,Fragment>();
        if(!complete&&!ANY_FRAGMENT.matcher(hierarchy).find())return new Census(raw,headers,tasks);
        List<Container> stack=new ArrayList<Container>();Set<String> tokens=new HashSet<String>();Set<Integer> displays=new HashSet<Integer>();
        ObservedActivity current=null;int display=-1;
        for(String line:hierarchy.split("\n")){
            if(line.startsWith("Display #")){
                finish(current);current=null;Matcher m=one(DISPLAY_LINE,line,"FRAGMENT_DISPLAY");
                display=n(m.group(1));need(displays.add(display),"FRAGMENT_DUPLICATE_DISPLAY");stack.clear();continue;
            }
            if(FRAGMENT_LINE.matcher(line).matches()){
                finish(current);current=null;
                Matcher m=one(FRAGMENT_HEADER,line,"FRAGMENT_HEADER");
                int level=m.group(1).length();while(!stack.isEmpty()&&stack.get(stack.size()-1).level>=level)stack.remove(stack.size()-1);
                need(display>=0&&!stack.isEmpty()&&stack.get(stack.size()-1).fragment==null&&level==stack.get(stack.size()-1).level+2,"FRAGMENT_DIRECT_TASK_PARENT");
                Task task=stack.get(stack.size()-1).task;int fullUid=n(m.group(4));String process=m.group(5),pkg=process.split(":",2)[0];
                need(fragments.size()<ProfileTaskPolicy.MAX_LEAVES&&!fragments.containsKey(m.group(2))&&fullUid/100000==task.user
                        &&fullUid%100000>=10000&&fullUid%100000<90000&&task.affinity.equals(fullUid+":"+pkg)&&task.mode.equals(m.group(3)),"FRAGMENT_ORGANIZER_IDENTITY");
                Fragment fragment=new Fragment(task,line,m.group(2),m.group(3),fullUid,process,level);
                fragments.put(fragment.token,fragment);headers.put(line,fragment);task.fragments.add(fragment);
                task.orderedChildren.add(new Child(fragment));stack.add(new Container(task,fragment,level));continue;
            }
            if(TASK_LINE.matcher(line).matches()){
                finish(current);current=null;Matcher m=one(TASK_HEADER,line,"FRAGMENT_TASK_HEADER");
                int level=m.group(1).length();while(!stack.isEmpty()&&stack.get(stack.size()-1).level>=level)stack.remove(stack.size()-1);
                need(display>=0&&(stack.isEmpty()||stack.get(stack.size()-1).fragment==null),"FRAGMENT_NESTED_TASK_UNSUPPORTED");
                Task task=new Task();task.id=n(m.group(3));task.token=m.group(2);task.level=level;task.display=display;
                task.header=line;String body=m.group(4);task.user=n(one(TASK_USER,body,"FRAGMENT_TASK_USER").group(1));
                task.affinity=optional(AFFINITY,body);task.mode=one(TASK_MODE,body,"FRAGMENT_TASK_MODE").group(1);
                task.size=n(one(TASK_SIZE,body,"FRAGMENT_TASK_SIZE").group(1));
                task.parent=stack.isEmpty()?-1:stack.get(stack.size()-1).task.id;
                need(task.id>0&&tasks.size()<ProfileTaskPolicy.MAX_LEAVES&&!tasks.containsKey(task.id),"FRAGMENT_DUPLICATE_TASK");
                if(task.parent!=-1)stack.get(stack.size()-1).task.children.add(task.id);
                tasks.put(task.id,task);stack.add(new Container(task,null,level));continue;
            }
            if(ACTIVITY_LINE.matcher(line).matches()){
                finish(current);current=null;
                Matcher m=one(ACTIVITY_HEADER,line,"FRAGMENT_ACTIVITY_HEADER");
                int level=m.group(1).length();while(!stack.isEmpty()&&stack.get(stack.size()-1).level>=level)stack.remove(stack.size()-1);
                need(!stack.isEmpty()&&level==stack.get(stack.size()-1).level+2,"FRAGMENT_ACTIVITY_CONTAINER");
                Container container=stack.get(stack.size()-1);Task task=container.task;
                ProfileTargetForeground.Activity activity=new ProfileTargetForeground.Activity(m.group(3),n(m.group(4)),m.group(5),n(m.group(6)));
                need(tokens.size()<ProfileTaskPolicy.MAX_LEAVES&&tokens.add(activity.token)&&activity.task==task.id&&activity.user==task.user,"FRAGMENT_ACTIVITY_IDENTITY");
                if(container.fragment==null){task.direct.add(activity.token);task.directActivities.add(activity);}
                else need(activity.component.split("/",2)[0].equals(container.fragment.packageName),"FRAGMENT_ACTIVITY_CROSS_PACKAGE");
                current=new ObservedActivity(activity,n(m.group(2)),level,container.fragment);
                if(container.fragment==null)task.orderedChildren.add(new Child(current));
                continue;
            }
            need(!CONTAINER_LINE.matcher(line).matches(),"FRAGMENT_UNKNOWN_CONTAINER");
            if(current!=null)current.body.append(line).append('\n');
        }
        finish(current);int consumed=0;
        if(complete)for(Task task:tasks.values())
            need(task.size==task.children.size()+task.direct.size()+task.fragments.size(),
                    "FRAGMENT_COMPLETE_HIERARCHY_CHILDREN");
        for(Task task:tasks.values())if(!task.fragments.isEmpty()){
            need(task.children.isEmpty()&&task.size==task.fragments.size()+task.direct.size()
                    &&task.orderedChildren.size()==task.size,"FRAGMENT_COMPLETE_TASK_CHILDREN");int roots=0,count=0;
            for(int i=0;i<task.orderedChildren.size();i++){
                Child child=task.orderedChildren.get(i);
                if(child.fragment==null){
                    finishActivity(child.activity,task.fragments.get(0));
                    need(child.activity.ordinal==task.orderedChildren.size()-1-i,"FRAGMENT_COMPLETE_ACTIVITY_CHILDREN");
                    if(child.activity.root)roots++;count++;
                }
            }
            for(Fragment fragment:task.fragments){
                // Unfiltered Android dumps include empty containers and print
                // all direct Activity children in descending child-index order.
                for(int i=0;i<fragment.observed.size();i++){
                    ObservedActivity observed=fragment.observed.get(i);
                    need(observed.ordinal==fragment.observed.size()-1-i,"FRAGMENT_COMPLETE_ACTIVITY_CHILDREN");
                    if(observed.root)roots++;count++;
                }
                consumed++;
            }
            // No root Activity can be inferred for an empty task. Its task and
            // fragment identities remain present for the enclosing foreign guards.
            need(count==0?roots==0:roots==1,"FRAGMENT_SINGLE_ROOT_ACTIVITY");
        }
        need(consumed==fragments.size()&&(consumed>0||complete),"FRAGMENT_COMPLETE_CENSUS");
        if(complete)need(displays.contains(0)&&displays.contains(1),"FRAGMENT_PHYSICAL_DISPLAYS_MISSING");
        return new Census(raw,headers,tasks,complete);
    }
}
