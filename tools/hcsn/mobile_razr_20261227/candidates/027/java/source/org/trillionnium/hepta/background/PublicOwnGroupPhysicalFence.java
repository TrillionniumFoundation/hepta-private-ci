package org.trillionnium.hepta.background;

import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** Read-only Android-16 dump projection for Razr's physical displays 0 and 1.
 * Activity/Window labels are observations, never Binder action authority. Every
 * section is read in full with a strict bound; a partial/unknown shape refuses.
 * This is the explicit new-scope diagnostic/permission-initialization audit;
 * comparing its entire hash is deliberately NOT the product's continuous
 * admission policy while a user operates the physical screens. All hidden
 * labels/order are retained, including detached references of unknown owner.
 * A dedicated positive target user is omitted only from internal/visible
 * recents (its actual ownership is guarded independently). Target user 0 never
 * causes all personal tasks/history to be omitted. */
public final class PublicOwnGroupPhysicalFence {
    public static final String SCHEMA="hepta.public-own-group.physical-audit.v1";
    public static final String BUSINESS_RECOVERY_SCHEMA="hepta.public-profile-recovery.physical-identity.v1";
    private static final String CONTROLLER="org.trillionnium.hepta.local";
    private static final int MAX=2*1024*1024;
    private static final String PERSONAL_MAIN=CONTROLLER+"/"+CONTROLLER+".MainActivity";
    private static final String BACKGROUND_CONTROL=CONTROLLER+"/"+CONTROLLER+".BackgroundControlActivity";
    private static final String BACKGROUND_AFFINITY=CONTROLLER+".background_control";
    /** Only user-0 Hepta belongs to this controller process. A same-package
     * installation in another user is not our controller. User-10's separate
     * dedicated-profile rule below is intentionally unchanged. */
    private static boolean controllerTask(int user,String affinity,String intent){
        boolean packageRow=affinity.matches("[0-9]+:"+Pattern.quote(CONTROLLER)+"(?:\\.[A-Za-z0-9_.]+)?")
                ||intent.startsWith(CONTROLLER+"/");
        return packageRow&&(user==0||affinity.startsWith("10481:"+CONTROLLER));
    }
    /** Complete read-only recents facts, joined to actual live task/activity
     * tokens. This exception never identifies the new background controller
     * and never grants launch, input, task-removal or cleanup authority. */
    private static final class PersonalMain {
        final Map<Integer,RecentRecord> rows=new LinkedHashMap<Integer,RecentRecord>();
        final Map<Integer,String> tokens=new LinkedHashMap<Integer,String>();
        final Set<Integer> liveTasks=new HashSet<Integer>(),liveActivities=new HashSet<Integer>();
        PersonalMain(RecentCensus census){
            need(census!=null,"PERSONAL_MAIN_RECENTS_REQUIRED");
            for(RecentRecord row:census.records.values()){
                if(row.user!=0||row.uid!=10481||row.root!=row.task||(row.display!=0&&row.display!=1)
                        ||!("10481:"+CONTROLLER).equals(row.affinity)||!PERSONAL_MAIN.equals(row.base)
                        ||!PERSONAL_MAIN.equals(row.activity)||(Long.parseLong(row.flags,16)&0x08000000L)!=0)continue;
                Matcher activity=Pattern.compile("^\\[ActivityRecord\\{([0-9a-f]+) u0 ([A-Za-z0-9_.$]+/[A-Za-z0-9_.$]+) t([0-9]+)\\}\\]$").matcher(row.activityRecords);
                if(activity.matches()&&PERSONAL_MAIN.equals(component(activity.group(2)))&&n(activity.group(3))==row.task){
                    rows.put(row.task,row);tokens.put(row.task,activity.group(1));
                }
            }
        }
        boolean task(int display,String token,int task,int parent,int user,String affinity,String intent){
            RecentRecord row=rows.get(task);boolean ok=row!=null&&row.display==display&&row.token.equals(token)
                    &&parent==-1&&user==0&&row.affinity.equals(affinity)&&(intent.isEmpty()||PERSONAL_MAIN.equals(component(intent)));
            if(ok)liveTasks.add(task);return ok;
        }
        boolean activity(int display,String token,int task,int user,String component){
            RecentRecord row=rows.get(task);boolean ok=row!=null&&liveTasks.contains(task)&&row.display==display&&user==0
                    &&PERSONAL_MAIN.equals(component)&&tokens.get(task).equals(token);
            if(ok){liveActivities.add(task);need(liveActivities.size()==1,"PERSONAL_MAIN_MULTIPLE_LIVE_TASKS");}return ok;
        }
        boolean app(int display,String token,int user,String component,int task){
            RecentRecord row=rows.get(task);return row!=null&&liveActivities.contains(task)&&row.display==display
                    &&user==0&&PERSONAL_MAIN.equals(component)&&tokens.get(task).equals(token);
        }
        boolean window(int display,int user,String title){
            if(user!=0||!PERSONAL_MAIN.equals(title))return false;
            int count=0;for(int task:liveActivities)if(rows.get(task).display==display)count++;
            return count==1;
        }
        boolean ime(int display,String value){
            Matcher window=Pattern.compile("^Window\\{[0-9a-f]+ u([0-9]+) ([^{}\\r\\n]+)\\}$").matcher(value);
            if(window.matches())return window(display,n(window.group(1)),component(window.group(2)));
            Matcher app=Pattern.compile("^ActivityRecord\\{([0-9a-f]+) u([0-9]+) ([A-Za-z0-9_.$]+/[A-Za-z0-9_.$]+) t([0-9]+)\\}$").matcher(value);
            return app.matches()&&app(display,app.group(1),n(app.group(2)),component(app.group(3)),n(app.group(4)));
        }
    }
    /** Complete current physical Activity/Recents cross-join for one selected
     * target. Same-user presence alone is not a target identity. */
    private static final class SelectedPhysical {
        final ProfileInstallation target;final RecentCensus census;
        final Set<Integer> tasks=new HashSet<Integer>();
        final Map<Integer,Set<String>> observed=new LinkedHashMap<Integer,Set<String>>();
        final Map<Integer,int[]> nodes=new LinkedHashMap<Integer,int[]>();final Set<Integer> containers=new HashSet<Integer>();
        void node(int display,int task,int parent,int user){need(nodes.put(task,new int[]{display,parent,user})==null,"PHYSICAL_FOREIGN_NODE_DUPLICATE");}
        SelectedPhysical(ProfileInstallation target,RecentCensus census){
            need(target!=null&&target.profile.userId==10&&census!=null,"PHYSICAL_TARGET_SCOPE_REQUIRED");
            this.target=target;this.census=census;
        }
        boolean task(int display,String token,int task,int parent,int user,String affinity,String intent){
            RecentRecord r=census.records.get(task);
            if(user==target.profile.userId&&r==null&&affinity.isEmpty()&&intent.isEmpty()){
                containers.add(task);return true; // Provisional structural node; complete() must prove its whole subtree.
            }
            if(user!=target.profile.userId||!ProfileTargetForeground.foreignPhysical(r,target)
                    ||ProfileTargetForeground.activities(r).isEmpty()||r.user!=user||r.display!=display||!r.token.equals(token)
                    ||!r.affinity.equals(affinity)
                    ||!intent.isEmpty()&&!ProfileTargetForeground.matchesName(intent,r))return false;
            tasks.add(task);observed.put(task,new HashSet<String>());return true;
        }
        boolean activity(int display,String token,int task,int user,String comp){
            RecentRecord r=census.records.get(task);
            if(r==null||!tasks.contains(task)||r.display!=display||r.user!=user)return false;
            String key=token+"|"+user+"|"+component(comp)+"|"+task;
            for(ProfileTargetForeground.Activity a:ProfileTargetForeground.activities(r))if(a.key().equals(key))
                return observed.get(task).add(key);
            return false;
        }
        void complete(){
            for(int task:tasks){Set<String> expected=new HashSet<String>();
                RecentRecord row=census.records.get(task);int root=task;Set<Integer> ancestry=new HashSet<Integer>();
                while(nodes.get(root)[1]>=0){need(ancestry.add(root),"PHYSICAL_FOREIGN_PARENT_CYCLE");root=nodes.get(root)[1];need(nodes.containsKey(root),"PHYSICAL_FOREIGN_PARENT_MISSING");}
                need(row.root==root,"PHYSICAL_FOREIGN_RECENT_ROOT_DISAGREES");
                for(ProfileTargetForeground.Activity a:ProfileTargetForeground.activities(row))expected.add(a.key());
                need(expected.equals(observed.get(task)),"PHYSICAL_FOREIGN_ACTIVITY_CENSUS_INCOMPLETE");}
            Set<Integer> complete=new HashSet<Integer>(tasks),pending=new HashSet<Integer>(containers);
            while(!pending.isEmpty()){
                boolean progress=false;for(int task:new HashSet<Integer>(pending)){
                    int[] parent=nodes.get(task);int children=0;boolean covered=true;
                    for(Map.Entry<Integer,int[]> child:nodes.entrySet())if(child.getValue()[1]==task){children++;
                        covered&=complete.contains(child.getKey())&&child.getValue()[0]==parent[0]&&child.getValue()[2]==parent[2];}
                    if(children>0&&covered){complete.add(task);pending.remove(task);progress=true;}
                }
                need(progress,"PHYSICAL_FOREIGN_CONTAINER_UNRESOLVED");
            }
        }
        boolean app(int display,String token,int user,String comp,int task){
            RecentRecord r=census.records.get(task);return r!=null&&tasks.contains(task)&&r.display==display&&r.user==user
                    &&observed.get(task).contains(token+"|"+user+"|"+component(comp)+"|"+task);
        }
        boolean window(int display,int user,String title){
            if(user!=target.profile.userId||title==null||!title.matches("[A-Za-z0-9_.$]+/[A-Za-z0-9_.$]+"))return false;
            int matches=0;String comp=component(title);
            for(int task:tasks){RecentRecord r=census.records.get(task);if(r.display!=display||r.user!=user)continue;
                for(ProfileTargetForeground.Activity a:ProfileTargetForeground.activities(r))
                    if(a.component.equals(comp)&&observed.get(task).contains(a.key()))matches++;}
            return matches==1;
        }
        boolean ime(int display,String value){
            Matcher w=Pattern.compile("^Window\\{[0-9a-f]+ u([0-9]+) ([^{}\\r\\n]+)\\}$").matcher(value);
            if(w.matches())return window(display,n(w.group(1)),w.group(2));
            Matcher a=Pattern.compile("^ActivityRecord\\{([0-9a-f]+) u([0-9]+) ([A-Za-z0-9_.$]+/[A-Za-z0-9_.$]+) t([0-9]+)(?: f\\})?(?: isExiting)?\\}$").matcher(value);
            return a.matches()&&app(display,a.group(1),n(a.group(2)),a.group(3),n(a.group(4)));
        }
    }
    private PublicOwnGroupPhysicalFence(){}
    public static final class DisplayFacts {
        public final int id,type,state,rotation,width,height;
        public final String uniqueId;
        public DisplayFacts(int id,String uniqueId,int type,int state,int rotation,int width,int height){
            need((id==0||id==1)&&uniqueId!=null&&uniqueId.matches("local:[0-9]+")&&type==1
                    &&(state==1||state==2)&&rotation>=0&&rotation<=3&&width>0&&height>0,"PHYSICAL_DISPLAY_IDENTITY_INVALID");
            this.id=id;this.uniqueId=uniqueId;this.type=type;this.state=state;this.rotation=rotation;this.width=width;this.height=height;
        }
        String data(){return id+"|"+uniqueId+"|"+type+"|"+state+"|"+rotation+"|"+width+"|"+height;}
    }
    private static void need(boolean ok,String code){if(!ok)throw new IllegalArgumentException(code);}
    private static Matcher one(String regex,String text,String code){
        Matcher m=Pattern.compile(regex,Pattern.MULTILINE).matcher(text);need(m.find(),code);int a=m.start(),b=m.end();
        need(!m.find(),code);m.reset();need(m.find()&&m.start()==a&&m.end()==b,code);return m;
    }
    private static List<Matcher> matches(String regex,String text){
        List<Matcher> out=new ArrayList<Matcher>();Pattern p=Pattern.compile(regex,Pattern.MULTILINE);Matcher scan=p.matcher(text);
        while(scan.find()){Matcher row=p.matcher(text);row.region(scan.start(),scan.end());need(row.find(),"PHYSICAL_MATCH_FAILED");out.add(row);}
        return out;
    }
    private static String checked(String text,String header){
        need(text!=null&&text.length()>0&&text.getBytes(StandardCharsets.UTF_8).length<=MAX&&text.indexOf('\0')<0
                &&text.startsWith(header+"\n")&&!Pattern.compile("dump timed out|permission denial|exception while dumping|output truncated",
                Pattern.CASE_INSENSITIVE).matcher(text).find(),"PHYSICAL_DUMP_INCOMPLETE");return text;
    }
    private static int n(String value){try{return Integer.parseInt(value);}catch(Exception e){throw new IllegalArgumentException("PHYSICAL_NUMBER_INVALID",e);}}
    private static String component(String value){
        need(value!=null&&value.matches("[A-Za-z0-9_.$]+/[A-Za-z0-9_.$]+"),"PHYSICAL_COMPONENT_INVALID");
        int slash=value.indexOf('/');String pkg=value.substring(0,slash),cls=value.substring(slash+1);return pkg+"/"+(cls.startsWith(".")?pkg+cls:cls);
    }
    private static String optional(String regex,String text){List<Matcher> rows=matches(regex,text);need(rows.size()<=1,"PHYSICAL_FIELD_AMBIGUOUS");return rows.isEmpty()?"":rows.get(0).group(1);}
    private static void append(StringBuilder b,String value){b.append(value.length()).append(':').append(value);}
    private static final class Activity {
        final String token,component;final int user,task;
        Activity(String token,int user,String component,int task){this.token=token;this.user=user;this.component=component(component);this.task=task;}
        String data(){return token+"|"+user+"|"+component+"|"+task;}
    }
    private static final class Hierarchy {
        final Map<Integer,StringBuilder> rows=new LinkedHashMap<Integer,StringBuilder>();
        final Map<Integer,List<Activity>> activities=new LinkedHashMap<Integer,List<Activity>>();
        // Complete observed task tuples, not Binder ownership or action rights.
        final Map<Integer,String[]> tasks=new LinkedHashMap<Integer,String[]>();
    }
    private static Hierarchy activities(String raw,int targetUser,PublicPermissionControllerUi.Observation controller,PersonalMain personal){
        return activities(raw,targetUser,controller,personal,null);
    }
    private static Hierarchy activities(String raw,int targetUser,PublicPermissionControllerUi.Observation controller,PersonalMain personal,SelectedPhysical selected){
        String text=checked(raw,"ACTIVITY MANAGER ACTIVITIES (dumpsys activity activities)");
        ProfileTaskFragments.Census fragments=ProfileTaskFragments.parse(raw);
        String end="\nActivityTaskSupervisor state:\n";need(text.indexOf(end)>=0&&text.indexOf(end)==text.lastIndexOf(end),"PHYSICAL_HIERARCHY_END_MISSING");
        Hierarchy result=new Hierarchy();Set<Integer> ids=new HashSet<Integer>();List<int[]> stack=new ArrayList<int[]>();int display=-1;
        for(String line:text.substring(0,text.indexOf(end)).split("\n")){
            if(line.startsWith("Display #")){
                Matcher m=one("^Display #([0-9]+) \\(activities from top to bottom\\):$",line,"PHYSICAL_ACTIVITY_DISPLAY_INVALID");
                display=n(m.group(1));need(!result.rows.containsKey(display),"PHYSICAL_ACTIVITY_DISPLAY_DUPLICATE");
                result.rows.put(display,new StringBuilder());result.activities.put(display,new ArrayList<Activity>());stack.clear();
            }else if(line.matches("\\s*\\* TaskFragment.*")){
                ProfileTaskFragments.Fragment fragment=fragments.byHeader.get(line);
                need(fragment!=null&&!stack.isEmpty()&&fragment.parent(display,stack.get(stack.size()-1)[1],stack.get(stack.size()-1)[2]),
                        "PHYSICAL_FRAGMENT_PARENT_INVALID");
                append(result.rows.get(display),"task_fragment|"+fragment.data());
            }else if(line.matches("\\s*\\* Task.*")){
                Matcher m=one("^( +)\\* Task\\{([0-9a-f]+) #([0-9]+) ([^{}\\r\\n]+)\\}$",line,"PHYSICAL_TASK_INVALID");
                need(display>=0,"PHYSICAL_TASK_OUTSIDE_DISPLAY");int level=m.group(1).length(),task=n(m.group(3));String body=m.group(4);
                need(ids.add(task),"PHYSICAL_TASK_DUPLICATE");int user=n(one("(?:^| )U=([0-9]+)(?= |$)",body,"PHYSICAL_TASK_USER_MISSING").group(1));
                while(!stack.isEmpty()&&stack.get(stack.size()-1)[0]>=level)stack.remove(stack.size()-1);
                int parent=stack.isEmpty()?-1:stack.get(stack.size()-1)[1];
                String affinity=optional("(?:^| )A=([^\\s]+)",body),intent=optional("(?:^| )I=([^\\s]+)",body);
                result.tasks.put(task,new String[]{m.group(2),String.valueOf(display),String.valueOf(user),
                        String.valueOf(parent),affinity,intent});
                if(selected!=null&&(display==0||display==1))selected.node(display,task,parent,user);
                if(display==0||display==1)need((targetUser==0||user!=targetUser
                        ||selected!=null&&selected.task(display,m.group(2),task,parent,user,affinity,intent))
                        &&(!controllerTask(user,affinity,intent)
                        ||(controller!=null&&controller.taskRow(display,task,user,affinity,intent.isEmpty()?"":component(intent)))
                        ||personal.task(display,m.group(2),task,parent,user,affinity,intent)),
                        "PHYSICAL_BACKGROUND_TASK_ESCAPED");
                append(result.rows.get(display),"task|"+m.group(2)+"|"+task+"|"+parent+"|"+user+"|"+affinity+"|"+intent);
                stack.add(new int[]{level,task,user});
            }else if(line.matches("\\s*\\* Hist\\b.*")){
                Matcher m=one("^( +)\\* Hist +#[0-9]+: ActivityRecord\\{([0-9a-f]+) u([0-9]+) ([A-Za-z0-9_.$]+/[A-Za-z0-9_.$]+) t([0-9]+)(?: f\\})?(?: isExiting)?\\}$",line,"PHYSICAL_ACTIVITY_INVALID");
                need(display>=0&&!stack.isEmpty(),"PHYSICAL_ACTIVITY_OUTSIDE_TASK");int[] parent=stack.get(stack.size()-1);int user=n(m.group(3)),task=n(m.group(5));
                need(m.group(1).length()>parent[0]&&task==parent[1]&&user==parent[2],"PHYSICAL_ACTIVITY_PARENT_INVALID");
                Activity activity=new Activity(m.group(2),user,m.group(4),task);
                if(display==0||display==1)need((targetUser==0||user!=targetUser
                        ||selected!=null&&selected.activity(display,activity.token,task,user,activity.component))
                        &&(user!=0||!activity.component.startsWith(CONTROLLER+"/")
                        ||(controller!=null&&controller.activityRow(display,task,user,activity.component))
                        ||personal.activity(display,activity.token,task,user,activity.component)),"PHYSICAL_BACKGROUND_ACTIVITY_ESCAPED");
                result.activities.get(display).add(activity);append(result.rows.get(display),"activity|"+activity.data());
            }
        }
        need(result.rows.containsKey(0)&&result.rows.containsKey(1)&&!ids.isEmpty(),"PHYSICAL_BOTH_HIERARCHIES_REQUIRED");
        if(selected!=null)selected.complete();return result;
    }
    /** An otherwise complete initialization sample may straddle navigation
     * inside one already known personal task. The strict entry rejects the
     * sample; the separately scoped owned-initialization entry may retain this
     * fully joined presentation in its observation-only audit. Neither path
     * supplies an input, cleanup or task-exemption capability. */
    private static final class InitializationFocusProbe {
        final OwnedPair pair;
        final RecentCensus census;
        // Only the normal presentation entry opts in. Its known personal-page
        // joins already pass without a retry; mixing one with a new root does
        // not import the strict history entry's lifetime retry exception.
        final boolean newPersonalReadAllowed;
        boolean newPersonalTaskRead;
        final List<Map<String,Object>> rejected=new ArrayList<Map<String,Object>>();
        InitializationFocusProbe(OwnedPair pair,RecentCensus census,boolean newPersonalReadAllowed){
            need(pair!=null&&pair.initializationChainProbe&&!pair.hasRejectedGlobalRead()
                    &&pair.rejectedChainFacts.isEmpty()&&census!=null,"PHYSICAL_INITIALIZATION_FOCUS_SCOPE");
            this.pair=pair;this.census=census;this.newPersonalReadAllowed=newPersonalReadAllowed;
        }
        boolean discard(int display,Activity expected,int windowUser,String windowTitle,Hierarchy hierarchy){
            if((display!=0&&display!=1)||expected.user!=0||windowUser!=0
                    ||!windowTitle.matches("[A-Za-z0-9_.$]+/[A-Za-z0-9_.$]+")
                    ||!component(windowTitle).equals(expected.component))return false;
            String pkg=expected.component.substring(0,expected.component.indexOf('/'));
            if(CONTROLLER.equals(pkg)||"android".equals(pkg)||"com.android.systemui".equals(pkg)
                    ||"com.android.settings".equals(pkg)||"com.android.permissioncontroller".equals(pkg)
                    ||"com.google.android.permissioncontroller".equals(pkg))return false;
            RecentRecord row=census.records.get(expected.task);
            String[] task=hierarchy.tasks.get(expected.task);
            if(row==null||row.user!=0||row.uid<10000||row.uid>=90000||row.uid==10481
                    ||row.display!=display||!row.visible||!row.hasTask||row.root<=0
                    ||!row.affinity.equals(row.uid+":"+pkg)||!row.base.startsWith(pkg+"/")
                    ||!row.activity.startsWith(pkg+"/"))return false;
            if(task==null)return newPersonalReadAllowed&&discardNewPersonalRoot(display,expected,pkg,row,hierarchy);
            if(!row.token.equals(task[0])||n(task[1])!=display||n(task[2])!=0
                    ||!row.affinity.equals(task[4])
                    ||!task[5].isEmpty()&&!component(task[5]).startsWith(pkg+"/"))return false;
            int ancestry=expected.task;Set<Integer> visited=new HashSet<Integer>();
            while(true){
                if(!visited.add(ancestry))return false;
                String[] parent=hierarchy.tasks.get(ancestry);
                if(parent==null||n(parent[1])!=display||n(parent[2])!=0)return false;
                int next=n(parent[3]);if(next<0)break;ancestry=next;
            }
            if(ancestry!=row.root)return false;
            int oldTaskActivities=0;
            for(Map.Entry<Integer,List<Activity>> group:hierarchy.activities.entrySet())for(Activity actual:group.getValue()){
                // Reused or cross-display tokens are an identity refusal.
                if(actual.token.equals(expected.token))return false;
                if(actual.task==expected.task){
                    if(group.getKey()!=display||actual.user!=0||!actual.component.startsWith(pkg+"/"))return false;
                    oldTaskActivities++;
                }
            }
            if(oldTaskActivities==0)return false;
            int matches=0;
            for(ProfileTargetForeground.Activity actual:ProfileTargetForeground.activities(row)){
                if(actual.user!=0||actual.task!=expected.task||!actual.component.startsWith(pkg+"/"))return false;
                if(actual.key().equals(expected.data()))matches++;
            }
            if(matches!=1)return false;
            int liveMatches=0;
            ProfileTaskPolicy.Leaf live=pair.global.leaves.get(expected.task);
            if(live!=null&&live.user==0&&live.display==display&&live.parent==n(task[3])
                    &&ProfileTargetForeground.matchesName(live.name,row))liveMatches++;
            for(ProfileTaskPolicy.Root liveRoot:pair.global.roots)if(liveRoot.id==expected.task
                    &&liveRoot.user==0&&liveRoot.display==display&&n(task[3])<0
                    &&liveRoot.base!=null&&component(liveRoot.base).equals(row.base)
                    &&liveRoot.top!=null&&component(liveRoot.top).equals(expected.component))liveMatches++;
            if(liveMatches!=1)return false;
            need(rejected.size()<2,"PHYSICAL_INITIALIZATION_FOCUS_BOUND");
            Map<String,Object> facts=new LinkedHashMap<String,Object>();
            facts.put("physical_display_id",display);facts.put("personal_task_id",row.task);
            facts.put("personal_full_uid",row.uid);facts.put("old_activity_count",oldTaskActivities);
            facts.put("new_focused_activity_sha256",ProfileIdentity.sha(expected.data()));
            facts.put("complete_recent_body_sha256",ProfileIdentity.sha(row.rawBody));
            rejected.add(Collections.unmodifiableMap(facts));return true;
        }
        /** A root created after the Activities dump is never accepted as an
         * observed task. The complete later Recents/global join can identify
         * only a discarded physical read, after every other parser guard has
         * finished. The caller must replace the entire observation. */
        private boolean discardNewPersonalRoot(int display,Activity expected,String pkg,RecentRecord row,Hierarchy hierarchy){
            if(row.root!=row.task||hierarchy.tasks.containsKey(row.task)||pair.global.leaves.containsKey(row.task)
                    ||row.task==pair.root.id||row.task==pair.leaf.id
                    ||!row.affinity.equals(optional("^    affinity=([^\\r\\n]+)$",row.rawBody)))return false;
            for(String[] old:hierarchy.tasks.values())if(row.token.equals(old[0]))return false;
            for(RecentRecord other:census.records.values())if(other.task!=row.task&&row.token.equals(other.token))return false;
            List<ProfileTargetForeground.Activity> current=ProfileTargetForeground.activities(row);
            Set<String> currentTokens=new HashSet<String>();int matches=0;
            for(ProfileTargetForeground.Activity activity:current){
                if(activity.user!=0||activity.task!=row.task||!activity.component.startsWith(pkg+"/")
                        ||!currentTokens.add(activity.token))return false;
                if(activity.key().equals(expected.data()))matches++;
            }
            if(matches!=1||current.isEmpty()||!row.activity.equals(expected.component))return false;
            for(List<Activity> group:hierarchy.activities.values())for(Activity activity:group)
                if(currentTokens.contains(activity.token))return false;
            for(RecentRecord other:census.records.values())if(other.task!=row.task)
                for(ProfileTargetForeground.Activity activity:ProfileTargetForeground.activities(other))
                    if(currentTokens.contains(activity.token))return false;
            for(ProfileTaskPolicy.Leaf child:pair.global.leaves.values())if(child.parent==row.task)return false;
            int liveMatches=0;
            for(ProfileTaskPolicy.Root live:pair.global.roots)if(live.id==row.task){
                if(live.user!=0||live.display!=display||!live.visible||live.activities!=current.size()
                        ||live.base==null||!component(live.base).equals(row.base)
                        ||live.top==null||!component(live.top).equals(expected.component))return false;
                liveMatches++;
            }
            if(liveMatches!=1)return false;
            need(rejected.size()<2,"PHYSICAL_INITIALIZATION_FOCUS_BOUND");
            Map<String,Object> facts=new LinkedHashMap<String,Object>();
            facts.put("physical_display_id",display);facts.put("personal_task_id",row.task);
            facts.put("personal_full_uid",row.uid);facts.put("old_activity_count",0);
            facts.put("new_personal_root_created_during_read",true);
            facts.put("new_focused_activity_sha256",ProfileIdentity.sha(expected.data()));
            facts.put("complete_recent_body_sha256",ProfileIdentity.sha(row.rawBody));
            rejected.add(Collections.unmodifiableMap(facts));newPersonalTaskRead=true;return true;
        }
        /** The normal public initialization projection does not freeze an
         * unrelated physical app's page. Every row here already passed the
         * complete task/token/user/UID/root/package/current-global join above.
         * Keep the sampled presentation in a distinct audit hash; it never
         * supplies a target window, an input token or a task exemption. */
        Map<Integer,String> presentationAudit(Map<Integer,String> original){
            need(original!=null&&original.size()==2&&original.containsKey(0)&&original.containsKey(1)
                    &&!rejected.isEmpty()&&rejected.size()<=2&&!newPersonalTaskRead&&pair.initializationChainProbe
                    &&!pair.hasRejectedGlobalRead()&&pair.rejectedChainFacts.isEmpty(),
                    "PHYSICAL_INITIALIZATION_PRESENTATION_SCOPE");
            Map<Integer,String> out=new LinkedHashMap<Integer,String>(original);
            Set<Integer> seen=new HashSet<Integer>();
            for(Map<String,Object> row:rejected){
                int display=(Integer)row.get("physical_display_id");
                need((display==0||display==1)&&seen.add(display),"PHYSICAL_INITIALIZATION_PRESENTATION_SCOPE");
                StringBuilder value=new StringBuilder();
                append(value,"hepta.public-initialization.known-physical-presentation.v1");
                append(value,original.get(display));
                for(String key:Arrays.asList("personal_task_id","personal_full_uid","old_activity_count",
                        "new_focused_activity_sha256","complete_recent_body_sha256")){
                    append(value,key);append(value,String.valueOf(row.get(key)));
                }
                out.put(display,ProfileIdentity.sha(value.toString().getBytes(StandardCharsets.UTF_8)));
            }
            return Collections.unmodifiableMap(out);
        }
    }
    /** Created only after the complete original physical parser has finished.
     * Retained objects bind this refusal to the actual in-process owner. */
    static final class PhysicalFocusReadChanged extends IllegalArgumentException {
        private static final long serialVersionUID=1L;
        final ProfileInstallation target;final ProfileTaskPolicy.Snapshot global;
        final BackgroundOwnedSingleTask.Task root,leaf;final int display;
        final boolean newPersonalTaskRead;
        final Map<String,Object> facts;
        private PhysicalFocusReadChanged(InitializationFocusProbe probe,String activities,String windows,String recents){
            super("PHYSICAL_FOCUSED_ACTIVITY_NOT_IN_DISPLAY");
            need(probe!=null&&!probe.rejected.isEmpty(),"PHYSICAL_INITIALIZATION_FOCUS_SCOPE");
            target=probe.pair.target;global=probe.pair.global;root=probe.pair.root;leaf=probe.pair.leaf;display=probe.pair.display;
            newPersonalTaskRead=probe.newPersonalTaskRead;
            Map<String,Object> out=new LinkedHashMap<String,Object>();
            out.put("schema","hepta.initialization-physical-focus-rejected-sample.v1");
            out.put("new_personal_root_created_during_read",newPersonalTaskRead);
            out.put("rejected_joins",Collections.unmodifiableList(new ArrayList<Map<String,Object>>(probe.rejected)));
            out.put("activities_sha256",ProfileIdentity.sha(activities));out.put("windows_sha256",ProfileIdentity.sha(windows));
            out.put("recents_sha256",ProfileIdentity.sha(recents));out.put("all_other_physical_guards_completed",true);
            out.put("discarded_sample_accepted",false);out.put("serialized_evidence_is_authority",false);
            out.put("allows_input_or_cleanup",false);facts=Collections.unmodifiableMap(out);
        }
    }
    private static Map<Integer,String> windows(String raw,Hierarchy hierarchy,Map<Integer,DisplayFacts> displays,int targetUser,
            PublicPermissionControllerUi.Observation controller,PersonalMain personal){
        return windows(raw,hierarchy,displays,targetUser,controller,personal,null);
    }
    private static Map<Integer,String> windows(String raw,Hierarchy hierarchy,Map<Integer,DisplayFacts> displays,int targetUser,
            PublicPermissionControllerUi.Observation controller,PersonalMain personal,SelectedPhysical selected){
        return windows(raw,hierarchy,displays,targetUser,controller,personal,selected,null);
    }
    private static Map<Integer,String> windows(String raw,Hierarchy hierarchy,Map<Integer,DisplayFacts> displays,int targetUser,
            PublicPermissionControllerUi.Observation controller,PersonalMain personal,SelectedPhysical selected,InitializationFocusProbe probe){
        String text=checked(raw,"WINDOW MANAGER DISPLAY CONTENTS (dumpsys window displays)");
        List<Matcher> heads=matches("^  Display: mDisplayId=([0-9]+)\\b[^\\r\\n]*$",text);Set<Integer> seen=new HashSet<Integer>();
        Map<Integer,String> out=new LinkedHashMap<Integer,String>();
        for(int i=0;i<heads.size();i++){
            Matcher h=heads.get(i);int display=n(h.group(1));need(seen.add(display),"PHYSICAL_WINDOW_DISPLAY_DUPLICATE");
            if(display!=0&&display!=1)continue;
            String body=text.substring(h.end(),i+1<heads.size()?heads.get(i+1).start():text.length());
            String focus=one("^  mCurrentFocus=([^\\r\\n]+)$",body,"PHYSICAL_WINDOW_FOCUS_MISSING").group(1);
            String app=one("^  mFocusedApp=([^\\r\\n]+)$",body,"PHYSICAL_FOCUSED_APP_MISSING").group(1);
            if("null".equals(focus)||"null".equals(app))need(focus.equals(app)&&displays.get(display).state==1,"PHYSICAL_NULL_FOCUS_NOT_OFF");
            else{
                Matcher w=one("^Window\\{([0-9a-f]+) u([0-9]+) ([^{}\\r\\n]+)\\}$",focus,"PHYSICAL_FOCUS_INVALID");
                Matcher a=one("^ActivityRecord\\{([0-9a-f]+) u([0-9]+) ([A-Za-z0-9_.$]+/[A-Za-z0-9_.$]+) t([0-9]+)(?: f\\})?(?: isExiting)?\\}$",app,"PHYSICAL_FOCUSED_ACTIVITY_INVALID");
                boolean controllerFocus=n(w.group(2))==0&&w.group(3).contains(CONTROLLER+"/");
                boolean allowedFocus=!controllerFocus
                        ||(controller!=null&&controller.component().equals(component(w.group(3)))
                        &&controller.activityRow(display,n(a.group(4)),n(a.group(2)),component(a.group(3))))
                        ||(personal.window(display,n(w.group(2)),component(w.group(3)))
                        &&personal.app(display,a.group(1),n(a.group(2)),component(a.group(3)),n(a.group(4))));
                need((targetUser==0||n(w.group(2))!=targetUser||selected!=null
                        &&n(w.group(2))==n(a.group(2))&&selected.window(display,n(w.group(2)),w.group(3))
                        &&selected.app(display,a.group(1),n(a.group(2)),a.group(3),n(a.group(4))))&&allowedFocus,"PHYSICAL_BACKGROUND_FOCUS_ESCAPED");
                Activity expected=new Activity(a.group(1),n(a.group(2)),a.group(3),n(a.group(4)));int count=0;
                for(Activity actual:hierarchy.activities.get(display))if(actual.data().equals(expected.data()))count++;
                need(count==1||count==0&&probe!=null
                        &&probe.discard(display,expected,n(w.group(2)),w.group(3),hierarchy),
                        "PHYSICAL_FOCUSED_ACTIVITY_NOT_IN_DISPLAY");
            }
            StringBuilder value=new StringBuilder();append(value,focus);append(value,app);
            for(String key:Arrays.asList("mInputMethodWindow","mImeInputTarget","mImeLayeringTarget","mImeControlTarget")){
                String observed=optional("^  "+key+"=([^\\r\\n]+)$",body);
                if(selected!=null&&Pattern.compile("(?:^|[ {])u"+targetUser+"(?:[ }]|$)").matcher(observed).find())
                    need(selected.ime(display,observed),"PHYSICAL_BACKGROUND_IME_ESCAPED");
                append(value,key+"="+observed);
            }
            out.put(display,value.toString());
        }
        need(out.size()==2,"PHYSICAL_BOTH_FOCI_REQUIRED");return out;
    }
    private static final class Recent {
        int task,user,uid,root,display;String token,affinity,activity,base,flags,label,activityRecords,rawBody;
        boolean visible,hasTask,omittedPersonal,omittedProfilePhysical,historyCandidate,retiredFragmentCandidate,retiredHomeCandidate,retiredDetachedCandidate;
        String data(){return task+"|"+token+"|"+affinity+"|"+user+"|"+uid+"|"+root+"|"+display+"|"+activity+"|"+base+"|"+flags;}
    }
    /** Complete read-only membership and actual UID facts. These values never
     * authorize task removal; detached hidden labels retain unknown ownership. */
    public static final class RecentRecord {
        public final int task,user,uid,root,display;
        public final String token,affinity,activity,base,flags,label,identity,activityRecords,rawBody;
        public final boolean visible,hasTask;
        private final boolean omittedPersonal,omittedProfilePhysical,historyCandidate;
        final boolean retiredFragmentCandidate,retiredHomeCandidate,retiredDetachedCandidate;
        final ProfileTaskFragments.Proof fragmentProof;
        private RecentRecord(Recent row){task=row.task;user=row.user;uid=row.uid;root=row.root;display=row.display;
            token=row.token;affinity=row.affinity;activity=row.activity;base=row.base;flags=row.flags;label=row.label;activityRecords=row.activityRecords;
            rawBody=row.rawBody;visible=row.visible;hasTask=row.hasTask;omittedPersonal=row.omittedPersonal;
            omittedProfilePhysical=row.omittedProfilePhysical;historyCandidate=row.historyCandidate;
            retiredFragmentCandidate=row.retiredFragmentCandidate;retiredHomeCandidate=row.retiredHomeCandidate;retiredDetachedCandidate=row.retiredDetachedCandidate;
            identity=row.data()+"|"+label;fragmentProof=null;}
        private RecentRecord(RecentRecord row,ProfileTaskFragments.Proof proof){
            task=row.task;user=row.user;uid=row.uid;root=row.root;display=row.display;
            token=row.token;affinity=row.affinity;activity=row.activity;base=row.base;flags=row.flags;label=row.label;
            identity=row.identity;activityRecords=row.activityRecords;rawBody=row.rawBody;visible=row.visible;hasTask=row.hasTask;
            omittedPersonal=row.omittedPersonal;omittedProfilePhysical=row.omittedProfilePhysical;historyCandidate=row.historyCandidate;
            retiredFragmentCandidate=row.retiredFragmentCandidate;retiredHomeCandidate=row.retiredHomeCandidate;retiredDetachedCandidate=row.retiredDetachedCandidate;fragmentProof=proof;
            if(proof!=null)proof.activities(this);
        }
    }
    private static final class RecentFact {
        final int task;final String value;
        RecentFact(int task,String value){this.task=task;this.value=value;}
    }
    public static final class RecentCensus {
        public final Map<Integer,RecentRecord> records;
        public final Map<Integer,String> hiddenLabels;
        public final Set<Integer> allIds;
        public final String rawSha256;
        final ProfileTaskFragments.Read fragmentRead;
        final PublicRetiredForeignObservation.Read retainedForeign;
        private final String projection;
        private final List<RecentFact> facts;
        private RecentCensus(String projection,Map<Integer,Recent> rows,Map<Integer,String> hidden,List<RecentFact> facts,String raw){
            this.projection=projection;Map<Integer,RecentRecord> copy=new LinkedHashMap<Integer,RecentRecord>();
            for(Map.Entry<Integer,Recent> entry:rows.entrySet())copy.put(entry.getKey(),new RecentRecord(entry.getValue()));
            records=Collections.unmodifiableMap(copy);hiddenLabels=Collections.unmodifiableMap(new LinkedHashMap<Integer,String>(hidden));
            Set<Integer> ids=new java.util.LinkedHashSet<Integer>(rows.keySet());ids.addAll(hidden.keySet());allIds=Collections.unmodifiableSet(ids);
            this.facts=Collections.unmodifiableList(new ArrayList<RecentFact>(facts));
            rawSha256=ProfileIdentity.sha(raw.getBytes(StandardCharsets.UTF_8));fragmentRead=null;retainedForeign=null;
        }
        private RecentCensus(RecentCensus source,Map<Integer,ProfileTaskFragments.Proof> proofs){
            projection=source.projection;facts=source.facts;hiddenLabels=source.hiddenLabels;allIds=source.allIds;rawSha256=source.rawSha256;fragmentRead=null;retainedForeign=null;
            Map<Integer,RecentRecord> copy=new LinkedHashMap<Integer,RecentRecord>();
            for(Map.Entry<Integer,RecentRecord> entry:source.records.entrySet())
                copy.put(entry.getKey(),new RecentRecord(entry.getValue(),proofs.get(entry.getKey())));
            records=Collections.unmodifiableMap(copy);
        }
        RecentCensus withTaskFragments(Map<Integer,ProfileTaskFragments.Proof> proofs){return new RecentCensus(this,proofs);}
        private RecentCensus(RecentCensus source,ProfileTaskFragments.Read read){
            need(source.fragmentRead==null&&read!=null&&read.recentsSha256.equals(source.rawSha256),"PHYSICAL_FRAGMENT_READ_BINDING");
            projection=source.projection;facts=source.facts;hiddenLabels=source.hiddenLabels;allIds=source.allIds;
            rawSha256=source.rawSha256;records=source.records;fragmentRead=read;retainedForeign=source.retainedForeign;
        }
        RecentCensus withFragmentRead(ProfileTaskFragments.Read read){return new RecentCensus(this,read);}
        private RecentCensus(RecentCensus source,PublicRetiredForeignObservation.Read read){
            need(read!=null&&source.retainedForeign==null&&source.rawSha256.equals(read.recentsSha256),"PHYSICAL_RETAINED_FOREIGN_REBOUND");
            projection=source.projection;facts=source.facts;hiddenLabels=source.hiddenLabels;allIds=source.allIds;rawSha256=source.rawSha256;
            records=source.records;fragmentRead=source.fragmentRead;retainedForeign=read;
        }
        RecentCensus withRetainedForeign(PublicRetiredForeignObservation.Read read){return new RecentCensus(this,read);}
        /** A closed Recents shape is only a candidate. It remains in every
         * original ID/history set and cannot establish current detachment. */
        Set<Integer> historyCandidateIds(){
            Set<Integer> ids=new java.util.LinkedHashSet<Integer>();
            for(RecentRecord row:records.values())if(row.historyCandidate)ids.add(row.task);
            return Collections.unmodifiableSet(ids);
        }
        /** Pending classification is data only. Every final consumer must join
         * all provisional kinds, including user-0 HOME, to the complete typed read. */
        boolean requiresRetiredRead(){
            for(RecentRecord row:records.values())if(row.retiredFragmentCandidate||row.retiredHomeCandidate||row.retiredDetachedCandidate)return true;
            return false;
        }
        void requireRetiredResolved(){
            for(RecentRecord row:records.values())if(row.retiredFragmentCandidate||row.retiredHomeCandidate||row.retiredDetachedCandidate)
                need(retainedForeign!=null&&rawSha256.equals(retainedForeign.recentsSha256)
                        &&(row.retiredHomeCandidate?retainedForeign.secondaryHome(row):
                            row.retiredDetachedCandidate?retainedForeign.detached(row):retainedForeign.observed(row)),
                        "PHYSICAL_RETIRED_CURRENT_JOIN_REQUIRED");
        }
        /** Call only with the complete independently read current task tree,
         * or an independently validated recorded sample in evidence replay.
         * This check grants no ownership, input, removal or target absence. */
        void requireHistoryCandidatesDetached(Set<Integer> attached){
            need(attached!=null,"PHYSICAL_HISTORY_CURRENT_CENSUS_REQUIRED");
            for(RecentRecord row:records.values())if(row.historyCandidate){
                need(!attached.contains(row.task)&&!attached.contains(row.root),"PHYSICAL_HISTORY_CANDIDATE_ATTACHED");
                for(RecentRecord other:records.values())
                    need(other.task==row.task||!other.token.equals(row.token),"PHYSICAL_HISTORY_CANDIDATE_TOKEN_REUSED");
                for(String text:hiddenLabels.values()){
                    Recent other=label(text);
                    need(other.task==row.task?other.label.equals(row.label):!other.token.equals(row.token),
                            "PHYSICAL_HISTORY_CANDIDATE_HIDDEN_TOKEN_REUSED");
                }
            }
        }
        String historyExcept(Set<Integer> owned){
            need(owned!=null,"RECENT_HISTORY_OWNED_IDS_MISSING");StringBuilder out=new StringBuilder();
            for(RecentFact fact:facts)if(!owned.contains(fact.task))append(out,fact.value);
            return out.toString();
        }
        /** Observation-only exception for resolved, unrelated user-0 activity
         * on the two physical displays. Never includes an owned ID, target UID,
         * virtual-display record or detached label with unresolved identity. */
        Set<Integer> unrelatedPhysicalIds(Set<Integer> owned,int targetUid){
            need(owned!=null&&targetUid>=0,"RECENT_PHYSICAL_SCOPE_MISSING");
            Set<Integer> out=new java.util.LinkedHashSet<Integer>();
            for(RecentRecord row:records.values())if(!owned.contains(row.task)&&row.uid!=targetUid
                    &&row.user==0&&row.uid>=0&&row.uid<100000&&(row.display==0||row.display==1))out.add(row.task);
            return out;
        }
        Set<Integer> unrelatedPhysicalIds(Set<Integer> owned,ProfileInstallation target){
            need(target!=null,"RECENT_PHYSICAL_TARGET_SCOPE_MISSING");
            Set<Integer> out=unrelatedPhysicalIds(owned,target.fullUid);
            for(RecentRecord row:records.values())if(!owned.contains(row.task)&&ProfileTargetForeground.foreignPhysical(row,target))out.add(row.task);
            return out;
        }
        void requirePhysicalIdentities(RecentCensus after,Set<Integer> owned,ProfileInstallation target){
            need(after!=null,"RECENT_PHYSICAL_READ_UNAVAILABLE");Set<Integer> next=after.unrelatedPhysicalIds(owned,target);
            for(int id:unrelatedPhysicalIds(owned,target)){
                RecentRecord before=records.get(id),later=after.records.get(id);
                if(later!=null)need(next.contains(id)&&before.token.equals(later.token)&&before.user==later.user
                        &&before.uid==later.uid&&before.root==later.root,"RECENT_PHYSICAL_IDENTITY_CHANGED");
            }
        }
        String unrelatedPhysicalHistory(Set<Integer> owned,int targetUid){
            Set<Integer> physical=unrelatedPhysicalIds(owned,targetUid);StringBuilder out=new StringBuilder();
            for(RecentFact fact:facts)if(physical.contains(fact.task))append(out,fact.value);
            return out.toString();
        }
        private static boolean presentationFact(RecentFact fact){return fact.task==-1
                &&(fact.value.startsWith("mFreezeTaskListReordering=")||fact.value.startsWith("mFreezeTaskListReorderingPendingTimeout="));}
        String recentsPresentation(){StringBuilder out=new StringBuilder();
            for(RecentFact fact:facts)if(presentationFact(fact))append(out,fact.value);return out.toString();}
        String protectedRuntimeHistoryExcept(Set<Integer> excluded){
            need(excluded!=null,"RECENT_HISTORY_OWNED_IDS_MISSING");StringBuilder out=new StringBuilder();
            // Both booleans were already uniquely and strictly parsed above.
            // Their presentation state is audited separately, never discarded
            // from the original full physical or recovery projection.
            for(RecentFact fact:facts)if(!excluded.contains(fact.task)&&!presentationFact(fact))append(out,fact.value);
            return out.toString();
        }
        void requirePhysicalIdentities(RecentCensus after,Set<Integer> owned,int targetUid){
            need(after!=null,"RECENT_PHYSICAL_READ_UNAVAILABLE");
            Set<Integer> next=after.unrelatedPhysicalIds(owned,targetUid);
            for(int id:unrelatedPhysicalIds(owned,targetUid)){
                RecentRecord before=records.get(id),later=after.records.get(id);
                if(later!=null)need(next.contains(id)&&before.token.equals(later.token)&&before.user==later.user
                        &&before.uid==later.uid&&before.root==later.root,"RECENT_PHYSICAL_IDENTITY_CHANGED");
            }
        }
    }
    /** Provisional observation only. Callers must cross-join all candidate
     * task/root IDs to their own complete current or recorded sample before
     * admitting an action or cleanup. The raw-only public parser stays strict. */
    static RecentCensus inspectHistoryCandidates(String raw){return recents(raw,0,null,null,null,null,true);}
    /** Re-resolve only this call's complete raw bytes. An existing live Read
     * must independently accept the new Activity carrier before being rejoined;
     * serialized reads and stale/thread-mismatched reads cannot use this path. */
    private static RecentCensus resolvePhysicalCensus(RecentCensus census,String raw){
        PublicRetiredForeignObservation.Read read=census.retainedForeign;
        if(read!=null)read.requireActivities(raw);
        RecentCensus out=ProfileTaskFragments.resolve(census,raw);
        if(read!=null&&out.retainedForeign==null)out=out.withRetainedForeign(read);
        out.requireRetiredResolved();return out;
    }
    /** Complete existing all-display Activity hierarchy, including ordinary
     * tasks when there are no TaskFragments. This is observation, not ownership. */
    static Set<Integer> currentActivityTaskIds(String raw,RecentCensus census,ProfileInstallation target){
        need(census!=null&&target!=null,"PHYSICAL_HISTORY_CURRENT_CENSUS_REQUIRED");
        RecentCensus resolved=ProfileTaskFragments.resolve(census,raw);
        Hierarchy hierarchy=activities(raw,target.profile.userId,null,new PersonalMain(resolved),new SelectedPhysical(target,resolved));
        return Collections.unmodifiableSet(new java.util.LinkedHashSet<Integer>(hierarchy.tasks.keySet()));
    }
    public static RecentCensus inspectRecents(String raw){return recents(raw,0);}
    static RecentCensus inspectRecents(String raw,ProfileTaskPolicy.Recents.Observation parsed){
        need(parsed!=null,"PHYSICAL_RECENTS_OBSERVATION_MISSING");return recents(raw,0,parsed);
    }
    /** Motorola's final lastDisplayId is printed without a newline; the next
     * RecentTaskInfo header may immediately follow it. Recognize only that
     * complete field boundary. Preserve the original body bytes and raw hash;
     * inserting a newline would change the last surviving foreign row on removal. */
    static List<Matcher> visibleRecentHeaders(String visible){
        need(visible!=null&&visible.length()<=MAX,"PHYSICAL_VISIBLE_RECENTS_BOUND");
        List<Matcher> heads=matches("  \\* RecentTaskInfo #([0-9]+):[ \\t]*$",visible);
        need(!heads.isEmpty()&&heads.size()<=ProfileTaskPolicy.MAX_LEAVES
                &&visible.substring(0,heads.get(0).start()).trim().isEmpty(),"PHYSICAL_VISIBLE_RECENTS_MISSING");
        int count=0,at=0;String marker="RecentTaskInfo";
        while((at=visible.indexOf(marker,at))>=0){count++;at+=marker.length();}
        need(count==heads.size(),"PHYSICAL_VISIBLE_HEADER_INCOMPLETE");
        for(Matcher head:heads){
            int start=head.start();if(start==0||visible.charAt(start-1)=='\n')continue;
            int line=visible.lastIndexOf('\n',start-1)+1;
            need(visible.substring(line,start).matches("    lastDisplayId=-?[0-9]+"),"PHYSICAL_VISIBLE_HEADER_BOUNDARY");
        }
        return heads;
    }
    private static Recent label(String label){
        Matcher m=one("^Task\\{([0-9a-f]+) #([0-9]+) ([^{}\\r\\n]+)\\}$",label,"PHYSICAL_RECENT_LABEL_INVALID");
        Recent r=new Recent();r.token=m.group(1);r.task=n(m.group(2));r.affinity=optional("(?:^| )A=([^\\s]+)",m.group(3));r.label=label;return r;
    }
    private static String[] intent(String value){
        if("null".equals(value))return new String[]{"null","null"};
        String comp=optional("(?:^|[ {])cmp=([^\\s}]+)",value),flags=optional("(?:^|[ {])flg=0x([0-9a-fA-F]+)(?= |\\}|$)",value);
        return new String[]{comp.isEmpty()?"null":component(comp),flags.isEmpty()?"0":Long.toHexString(Long.parseLong(flags,16))};
    }
    private static int uid(String value){
        if(value.matches("[0-9]+"))return n(value);Matcher m=one("^u([0-9]+)(ai|a|s|i)([0-9]+)$",value,"PHYSICAL_RECENT_UID_INVALID");
        long out=(long)n(m.group(1))*100000+("a".equals(m.group(2))?10000:"ai".equals(m.group(2))?90000:"i".equals(m.group(2))?99000:0)+n(m.group(3));
        need(out<=Integer.MAX_VALUE,"PHYSICAL_RECENT_UID_INVALID");return (int)out;
    }
    /** This is only the observed current read-only launch shape. Missing dump
     * metadata stays missing; it is not rewritten to an activityType value.
     * GeneralAppTarget.additional retains this same ExplicitProfileTarget type.
     * The caller must still complete the in-memory pair and census checks;
     * this observation grants no launch, input, removal or cleanup authority. */
    static boolean explicitReadonlyTypeOmitted(RecentRecord row,ProfileInstallation target){
        if(!(target instanceof ExplicitProfileTarget)||row==null||!"18800000".equals(row.flags))return false;
        String body=row.rawBody;
        if(body.contains("autoRemoveRecents")||body.contains("isPersistable")||body.contains("activityType"))return false;
        need(row.label.equals("Task{"+row.token+" #"+row.task+" type=undefined A="
                        +target.fullUid+":"+target.packageName+"}"),
                "PHYSICAL_EXPLICIT_OWNED_OMITTED_LABEL");
        String configuration=one("^    CurrentConfiguration=(\\{[^\\r\\n]+\\})$",body,
                "PHYSICAL_EXPLICIT_OWNED_CONFIGURATION").group(1);
        need("standard".equals(one("(?:^|[ \\t])mActivityType=([^ \\t\\r\\n{}]+)(?=[ \\t}]|$)",configuration,
                        "PHYSICAL_EXPLICIT_OWNED_CONFIGURATION_TYPE").group(1))
                &&matches("(?:^|[ \\t])mActivityType=",body).size()==1,
                "PHYSICAL_EXPLICIT_OWNED_CONFIGURATION_TYPE");
        requireExplicitOwnedLauncherIntent(row,target);
        return true;
    }
    /** Exact original launcher intent for every currently owned 18800000 row,
     * including complete type-1 metadata. This is not an authority constructor. */
    private static void requireExplicitOwnedLauncherIntent(RecentRecord row,ProfileInstallation target){
        String body=row.rawBody;
        Matcher launch=one("^    intent=\\{act=android\\.intent\\.action\\.MAIN cat=\\[android\\.intent\\.category\\.LAUNCHER\\]"
                        +" flg=0x18800000 pkg=([A-Za-z0-9_.$]+) cmp=([A-Za-z0-9_.$]+/[A-Za-z0-9_.$]+)\\}$",
                body,"PHYSICAL_EXPLICIT_OWNED_READONLY_INTENT");
        need(target.packageName.equals(launch.group(1))&&component(launch.group(2)).equals(row.base),
                "PHYSICAL_EXPLICIT_OWNED_READONLY_INTENT");
    }
    /** One already validated live pair for a single synchronous recents read.
     * TaskInfo/Binder objects are retained in memory; no JSON or task-ID constructor.
     * This only interprets the omitted presentation section, never an input/cleanup grant. */
    static final class OwnedPair {
        final ProfileInstallation target;
        final ProfileTaskPolicy.Snapshot global;
        final BackgroundOwnedSingleTask.Task root,leaf;
        final int display;
        final long observedElapsedMs;
        final String permissionActivity,permissionResult,permissionActivitiesSha;
        // Enabled only by the in-process initialization reader. A mismatch never
        // becomes a census or authority: the complete physical audit must finish
        // before its typed refusal may request one new observation.
        private boolean initializationChainProbe;
        private boolean initializationFinishingChainProbe;
        private final ProfilePermissionTransient.Proof finishingPermissionProof;
        private Map<String,Object> rejectedChainFacts=Collections.emptyMap();
        private Map<String,Object> rejectedGlobalFacts=Collections.emptyMap();
        private OwnedPair(ProfileInstallation target,ProfileTaskPolicy.Snapshot global,
                BackgroundOwnedSingleTask.Task root,BackgroundOwnedSingleTask.Task leaf,
                int display,ProfilePermissionTransient.Proof permission,
                ProfilePermissionTransient.RecoveryObservation recovery,long now)throws Exception{
            this(target,global,root,leaf,display,permission,recovery,now,false);
        }
        private OwnedPair(ProfileInstallation target,ProfileTaskPolicy.Snapshot global,
                BackgroundOwnedSingleTask.Task root,BackgroundOwnedSingleTask.Task leaf,
                int display,ProfilePermissionTransient.Proof permission,
                ProfilePermissionTransient.RecoveryObservation recovery,long now,boolean initializationPairProbe)throws Exception{
            need(target!=null&&target.profile.userId==10&&target.profile.parentUserId==0
                    &&(target instanceof ProfileTarget&&ProfileTarget.supportsPackage(target.packageName)
                    ||target instanceof ExplicitProfileTarget&&ExplicitProfileTarget.acceptsNewPackage(target.packageName))&&global!=null&&display>1
                    &&root!=null&&leaf!=null&&root.id>0&&leaf.id>0&&root.id!=leaf.id
                    &&root.token!=null&&leaf.token!=null&&!java.util.Objects.equals(root.token,leaf.token)
                    &&root.display==display&&leaf.display==display&&root.user==0&&root.parent==-1
                    &&root.uid>=0&&root.uid<100000&&leaf.parent==root.id
                    &&leaf.user==target.profile.userId&&leaf.uid==target.fullUid,
                    "PHYSICAL_OWNED_RECENT_PAIR_IDENTITY");
            Map<String,Boolean> taskInfoChecks=new LinkedHashMap<String,Boolean>();
            taskInfoChecks.put("root_cookie_present",!root.cookies.isEmpty());
            taskInfoChecks.put("root_intent_absent",root.intentComponent==null);
            taskInfoChecks.put("root_real_absent",root.real==null);
            taskInfoChecks.put("root_orig_absent",root.orig==null);
            taskInfoChecks.put("leaf_intent_target",targetComponent(target,leaf.intentComponent));
            taskInfoChecks.put("leaf_base_target",targetComponent(target,leaf.base));
            taskInfoChecks.put("leaf_real_target",targetComponent(target,leaf.real));
            taskInfoChecks.put("leaf_orig_target_or_absent",leaf.orig==null||targetComponent(target,leaf.orig));
            taskInfoChecks.put("root_base_matches_leaf",root.base==null||java.util.Objects.equals(root.base,leaf.base));
            taskInfoChecks.put("root_top_matches_leaf",java.util.Objects.equals(root.top,leaf.top));
            taskInfoChecks.put("root_top_uid_matches_leaf",root.topUid==leaf.topUid);
            taskInfoChecks.put("leaf_activity_count_positive",leaf.activities>0);
            taskInfoChecks.put("leaf_activity_count_bounded",leaf.activities<=2048);
            boolean taskInfoValid=true;
            for(boolean check:taskInfoChecks.values())taskInfoValid&=check;
            if(!taskInfoValid)throw new OwnedTaskInfoReadChanged(target,global,root,leaf,display,
                    permission,recovery,now,initializationPairProbe,taskInfoChecks);
            global.requireOnlyOwned(target,display,root.id,leaf.id);this.global=global;
            ProfileTaskAffinity launch=global.launchAffinity(target);
            need(launch==null||launch.originalTask(target,leaf),"PHYSICAL_OWNED_ALIAS_COMPONENTS");
            ProfileTaskPolicy.Root observed=null;
            for(ProfileTaskPolicy.Root value:global.roots)if(value.id==root.id)observed=value;
            // RootTaskInfo.visible is shouldBeVisible(); TaskInfo.isVisible is
            // hasVisibleChildren(). Keep both original observations; they are
            // different presentation facts, not an identity equality.
            need(observed!=null&&observed.display==display&&observed.user==root.user,
                    "PHYSICAL_OWNED_RECENT_GLOBAL_PAIR");
            boolean countMatches=observed.activities==root.activities,
                    baseMatches=java.util.Objects.equals(observed.base,root.base),
                    topMatches=java.util.Objects.equals(observed.top,root.top);
            // RootTaskInfo reports the top ActivityRecord's original intent;
            // held TaskInfo reports its resolved component. Only the exact
            // current PM alias, original held leaf and full UID may align them.
            if(!topMatches&&target instanceof ExplicitProfileTarget&&launch!=null&&launch.alias)
                topMatches=ProfileTaskAffinity.globalTopActivity(launch,target,observed.top,root.top)
                        &&launch.realComponent.equals(leaf.top)
                        &&root.topUid==target.fullUid&&leaf.topUid==target.fullUid;
            if(!(countMatches&&baseMatches&&topMatches)){
                Map<String,Object> facts=new LinkedHashMap<String,Object>();
                facts.put("schema","hepta.initialization-owned-global-pair-rejected-sample.v1");
                facts.put("root_task_id",root.id);facts.put("leaf_task_id",leaf.id);
                facts.put("display_id",display);facts.put("root_user_id",root.user);
                facts.put("global_activity_count",observed.activities);facts.put("task_info_activity_count",root.activities);
                facts.put("global_base",observed.base);facts.put("task_info_base",root.base);
                facts.put("global_top",observed.top);facts.put("task_info_top",root.top);
                facts.put("count_matches",countMatches);facts.put("base_matches",baseMatches);facts.put("top_matches",topMatches);
                boolean eligible=observed.activities>0&&observed.activities<=2048
                        &&targetComponent(target,observed.base)
                        &&(targetComponent(target,observed.top)||permission!=null
                            &&ProfilePermissionTransient.COMPONENT.equals(observed.top));
                facts.put("presentation_retry_eligible",eligible);
                facts.put("same_root_display_and_user",true);facts.put("global_ownership_checked",true);
                facts.put("discarded_sample_accepted",false);facts.put("allows_input_or_cleanup",false);
                rejectedGlobalFacts=Collections.unmodifiableMap(facts);
                if(!initializationPairProbe||!eligible)
                    throw new OwnedGlobalPairReadChanged(root,leaf,rejectedGlobalFacts);
            }
            this.target=target;this.root=root;this.leaf=leaf;this.display=display;observedElapsedMs=now;
            finishingPermissionProof=permission;
            if(ProfilePermissionTransient.COMPONENT.equals(root.top)||ProfilePermissionTransient.COMPONENT.equals(leaf.top)){
                need((permission!=null)^(recovery!=null),"PHYSICAL_OWNED_RECENT_PERMISSION_MISSING");
                Map<String,Object> facts;
                if(permission!=null){permission.requireMatches(target,root,leaf,now);facts=permission.evidence();}
                else{recovery.requireMatches(target,root,leaf,now);facts=recovery.evidence();}
                permissionActivity=(String)facts.get("activity_record");
                permissionResult=(String)facts.get("result_to_activity_record");
                permissionActivitiesSha=(String)facts.get("activities_sha256");
                need(permissionActivity!=null&&permissionResult!=null&&permissionActivitiesSha!=null,
                        "PHYSICAL_OWNED_RECENT_PERMISSION_FIELDS");
            }else{
                need(permission==null&&recovery==null&&leaf.topUid==target.fullUid&&targetComponent(target,leaf.top),
                        "PHYSICAL_OWNED_RECENT_TARGET_TOP");
                permissionActivity=null;permissionResult=null;permissionActivitiesSha=null;
            }
        }
        boolean hasRejectedGlobalRead(){return !rejectedGlobalFacts.isEmpty();}
        OwnedGlobalPairReadChanged rejectedGlobalRead(){
            need(hasRejectedGlobalRead(),"PHYSICAL_OWNED_GLOBAL_REJECTION_MISSING");
            return new OwnedGlobalPairReadChanged(root,leaf,rejectedGlobalFacts);
        }
        boolean hasRejectedChainRead(){return !rejectedChainFacts.isEmpty();}
        OwnedRecentChainMismatch rejectedHistoryChainRead(){
            need(hasRejectedChainRead(),"PHYSICAL_OWNED_CHAIN_REJECTION_MISSING");
            return new OwnedRecentChainMismatch(this);
        }
        private static boolean targetComponent(ProfileInstallation target,String value){
            return value!=null&&value.matches("[A-Za-z0-9_.$]+/[A-Za-z0-9_.$]+")
                    &&value.startsWith(target.packageName+"/");
        }
        private void requireRow(Recent row,String body,int kind){requireRow(new RecentRecord(row),body,kind);}
        private void requireCurrentRow(RecentRecord row){
            int kind=explicitReadonlyTypeOmitted(row,target)?-1:n(one(
                    "^    autoRemoveRecents=(?:true|false) isPersistable=(?:true|false) activityType=([0-9]+)$",
                    row.rawBody,"PHYSICAL_OWNED_RECENT_TYPE").group(1));
            requireRow(row,row.rawBody,kind);
        }
        private void requireRow(RecentRecord row,String body,int kind){
            boolean readonlyFlags=target instanceof ExplicitProfileTarget&&permissionActivity==null&&"18800000".equals(row.flags);
            if(readonlyFlags)requireExplicitOwnedLauncherIntent(row,target);
            need((kind==1||kind==-1&&readonlyFlags&&explicitReadonlyTypeOmitted(row,target))
                    &&row.task==leaf.id&&row.user==leaf.user&&row.uid==leaf.uid
                    &&row.root==root.id&&row.display==display
                    &&ProfileTaskAffinity.owned(global.launchAffinity(target),target,component(leaf.intentComponent),row.affinity)
                    &&component(leaf.intentComponent).equals(row.base)&&component(leaf.real).equals(row.activity)
                    &&("18000000".equals(row.flags)||readonlyFlags)&&(!readonlyFlags||!hasRejectedGlobalRead()),
                    "PHYSICAL_OWNED_RECENT_TUPLE");
            need(one("^    affinity=([^\\r\\n]+)$",body,"PHYSICAL_OWNED_RECENT_AFFINITY").group(1).equals(row.affinity),
                    "PHYSICAL_OWNED_RECENT_AFFINITY");
            String values=one("^    Activities=(\\[[^\\r\\n]*\\])$",body,"PHYSICAL_OWNED_RECENT_ACTIVITIES").group(1);
            Pattern pattern=Pattern.compile("ActivityRecord\\{([0-9a-f]+) u([0-9]+) ([A-Za-z0-9_.$]+/[A-Za-z0-9_.$]+) t([0-9]+)( f\\}| isExiting| f\\} isExiting)?\\}");
            Matcher scan=pattern.matcher(values);Set<String> tokens=new HashSet<String>();int end=1,count=0,live=0;
            String base=null,top=null,topToken=null;boolean permissionResultSeen=false,topExiting=false,allSuffixesAbsent=true;
            boolean finishingLaunchOnly=true;int suffixRecordCount=0;
            boolean finishingChainShape=true,finishingPermissionSeen=false;
            while(scan.find()){
                need(values.substring(end,scan.start()).equals(count==0?"":", ")
                        &&tokens.add(scan.group(1))&&n(scan.group(2))==leaf.user&&n(scan.group(4))==leaf.id,
                        "PHYSICAL_OWNED_RECENT_ACTIVITY_IDENTITY");
                String comp=component(scan.group(3)),suffix=scan.group(5);allSuffixesAbsent&=suffix==null;
                if(suffix!=null){
                    suffixRecordCount++;finishingLaunchOnly&=count==0
                            &&ProfileTaskAffinity.real(global.launchAffinity(target),target,comp)&&" f}".equals(suffix);
                }
                boolean permissionRow=ProfilePermissionTransient.COMPONENT.equals(comp);
                boolean accepted=targetComponent(target,comp)||(permissionActivity!=null&&permissionRow
                        &&scan.group(1).equals(permissionActivity));
                if(!accepted&&permissionActivity==null&&permissionRow&&" f}".equals(suffix))
                    throw new FinishingOwnedRecentRead(this,scan.group(1));
                try{need(accepted,"PHYSICAL_OWNED_RECENT_FOREIGN_ACTIVITY");}
                catch(IllegalArgumentException refused){
                    OwnedRecentRejectionDiagnostic.attach(refused,this,row,scan.group(1),n(scan.group(2)),
                            comp,n(scan.group(4)),suffix,count,permissionRow,values);
                    throw refused;
                }
                if(scan.group(1).equals(permissionResult))permissionResultSeen=targetComponent(target,comp);
                // This shape can only discard an initialization read.
                // Finishing target records precede live target records; the
                // exact proved permission record may finish last. No row
                // with an unknown suffix or a different package is eligible.
                if(suffix==null){
                    finishingChainShape&=!finishingPermissionSeen&&targetComponent(target,comp);
                }else if(targetComponent(target,comp)){
                    finishingChainShape&=live==0&&!finishingPermissionSeen
                            &&(" f}".equals(suffix)||" f} isExiting".equals(suffix));
                }else{
                    finishingChainShape&=permissionRow&&scan.group(1).equals(permissionActivity)
                            &&" f}".equals(suffix)&&live>0&&!finishingPermissionSeen;
                    finishingPermissionSeen=true;
                }
                if(suffix==null||!suffix.contains(" f}")){
                    if(base==null)base=comp;top=comp;topToken=scan.group(1);
                    topExiting=suffix!=null&&suffix.contains("isExiting");live++;
                }
                end=scan.end();count++;need(count<=2048,"PHYSICAL_OWNED_RECENT_ACTIVITY_BOUND");
            }
            need(count>0&&values.startsWith("[")&&values.substring(end).equals("]")&&!topExiting,
                    "PHYSICAL_OWNED_RECENT_ACTIVITY_CHAIN");
            boolean countMatches=live==leaf.activities,baseMatches=ProfileTaskAffinity.baseActivity(
                    global.launchAffinity(target),target,component(leaf.base),base),
                    topMatches=component(leaf.top).equals(top);
            // Recent ActivityRecord may retain the selected launch alias while
            // TaskInfo reports its real component. This direction is limited to
            // one non-finishing original record and the same current PM binding.
            if(countMatches&&count==1&&live==1&&allSuffixesAbsent&&permissionActivity==null
                    &&target instanceof ExplicitProfileTarget
                    &&target.component.equals(base)&&target.component.equals(top)){
                ProfileTaskAffinity launch=global.launchAffinity(target);
                if(launch!=null&&launch.alias&&launch.originalTask(target,leaf)
                        &&root.topUid==target.fullUid&&leaf.topUid==target.fullUid){
                    baseMatches=baseMatches||ProfileTaskAffinity.globalTopActivity(
                            launch,target,base,component(leaf.base));
                    topMatches=topMatches||ProfileTaskAffinity.globalTopActivity(
                            launch,target,top,component(leaf.top));
                }
            }
            if(!(countMatches&&baseMatches&&topMatches)&&initializationFinishingChainProbe
                    &&finishingPermissionProof!=null&&permissionActivity!=null
                    &&finishingChainShape&&finishingPermissionSeen&&permissionResultSeen
                    &&permissionResult.equals(topToken)&&live>0
                    &&targetComponent(target,base)&&targetComponent(target,top))
                throw new FinishingOwnedRecentRead(this,permissionActivity,finishingPermissionProof);
            // The current pair may have independently proved a same-task system
            // permission page after the raw recents row was sampled. Only its
            // actual requester ActivityRecord and exact permission token are
            // eligible for a discarded initialization read. This never accepts
            // a mixed chain, a finishing row, or a serialized permission proof.
            boolean permissionPairReadChanged=permissionActivity!=null&&permissionResultSeen
                    &&(targetComponent(target,top)||permissionActivity.equals(topToken));
            // The configured launch may finish before TaskInfo drops its count/base.
            // Only that first record plus one live target matching the current top
            // can request the existing complete replacement. This sample is rejected.
            boolean finishingLaunchReadChanged=permissionActivity==null&&finishingLaunchOnly
                    &&suffixRecordCount==1&&count==2&&live==1&&topMatches&&leaf.activities<=2
                    &&target.component.equals(component(leaf.intentComponent))
                    &&ProfileTaskAffinity.real(global.launchAffinity(target),target,component(leaf.real))
                    &&(baseMatches||ProfileTaskAffinity.real(global.launchAffinity(target),target,component(leaf.base))
                        ||target.component.equals(component(leaf.base)))&&targetComponent(target,base);
            if(!(countMatches&&baseMatches&&topMatches)){
                Map<String,Object> facts=new LinkedHashMap<String,Object>();
                facts.put("schema","hepta.initialization-owned-chain-rejected-sample.v1");
                facts.put("recent_record_count",count);facts.put("recent_live_count",live);
                facts.put("task_info_activity_count",leaf.activities);
                facts.put("count_matches",countMatches);facts.put("base_matches",baseMatches);facts.put("top_matches",topMatches);
                facts.put("recent_base",base);facts.put("recent_top",top);
                facts.put("task_info_base",component(leaf.base));facts.put("task_info_top",component(leaf.top));
                facts.put("root_task_id",root.id);facts.put("leaf_task_id",leaf.id);facts.put("display_id",display);
                facts.put("user_id",leaf.user);facts.put("full_uid",leaf.uid);facts.put("observed_elapsed_ms",observedElapsedMs);
                facts.put("discarded_sample_accepted",false);facts.put("allows_input_or_cleanup",false);
                facts.put("recent_base_sha256",base==null?null:ProfileIdentity.sha(base.getBytes(StandardCharsets.UTF_8)));
                facts.put("recent_top_sha256",top==null?null:ProfileIdentity.sha(top.getBytes(StandardCharsets.UTF_8)));
                facts.put("task_info_base_sha256",ProfileIdentity.sha(component(leaf.base).getBytes(StandardCharsets.UTF_8)));
                facts.put("task_info_top_sha256",ProfileIdentity.sha(component(leaf.top).getBytes(StandardCharsets.UTF_8)));
                facts.put("complete_owned_row",true);facts.put("same_target_user_task_uid",true);
                facts.put("all_record_suffixes_absent",allSuffixesAbsent);
                if(finishingLaunchReadChanged)facts.put("finishing_launch_then_single_current_target",true);
                facts.put("permission_top_present",ProfilePermissionTransient.COMPONENT.equals(top));
                facts.put("permission_pair_present",permissionActivity!=null);
                if(permissionActivity!=null){
                    facts.put("permission_requester_record_seen",permissionResultSeen);
                    facts.put("permission_activity_record_sha256",ProfileIdentity.sha(permissionActivity));
                    facts.put("permission_result_record_sha256",ProfileIdentity.sha(permissionResult));
                    facts.put("permission_activities_sha256",permissionActivitiesSha);
                }
                rejectedChainFacts=Collections.unmodifiableMap(facts);
                if(!(initializationChainProbe&&(permissionActivity==null||permissionPairReadChanged)
                        &&(allSuffixesAbsent||finishingLaunchReadChanged)&&live>0&&base!=null&&top!=null))
                    throw new OwnedRecentChainMismatch(this);
            }
            // A rejected chain cannot become an accepted permission census.
            // captureCurrentHistory must finish all other guards and then throw
            // its typed refusal; the owner alone may request a fresh full read.
            if(permissionActivity!=null&&rejectedChainFacts.isEmpty())need(permissionActivity.equals(topToken)&&permissionResultSeen,
                    "PHYSICAL_OWNED_RECENT_PERMISSION_CHAIN");
            if(readonlyFlags)need(rejectedChainFacts.isEmpty(),"PHYSICAL_EXPLICIT_OWNED_COMPLETE_CHAIN_REQUIRED");
        }
    }
    /** A rejected TaskInfo pair, never a census or ownership grant. The live
     * objects cannot be reconstructed from the bounded diagnostic. Only the
     * existing initialization coordinator may spend its shared read budget. */
    static final class OwnedTaskInfoReadChanged extends IllegalArgumentException {
        private static final long serialVersionUID=1L;
        final ProfileInstallation target;
        final ProfileTaskPolicy.Snapshot global;
        final BackgroundOwnedSingleTask.Task root,leaf;
        final int display;
        final boolean replacementEligible;
        final Map<String,Object> facts;
        private OwnedTaskInfoReadChanged(ProfileInstallation target,ProfileTaskPolicy.Snapshot global,
                BackgroundOwnedSingleTask.Task root,BackgroundOwnedSingleTask.Task leaf,int display,
                ProfilePermissionTransient.Proof permission,ProfilePermissionTransient.RecoveryObservation recovery,
                long observed,boolean initializationProbe,Map<String,Boolean> checks){
            super("PHYSICAL_OWNED_RECENT_TASKINFO");
            this.target=target;this.global=global;this.root=root;this.leaf=leaf;this.display=display;
            boolean stable=true;
            for(Map.Entry<String,Boolean> check:checks.entrySet())
                if(!"root_base_matches_leaf".equals(check.getKey())&&!"root_top_matches_leaf".equals(check.getKey()))
                    stable&=check.getValue();
            boolean bounded=bounded(root)&&bounded(leaf);
            replacementEligible=initializationProbe&&target instanceof ProfileTarget
                    &&"ctrip.android.view".equals(target.packageName)&&permission==null&&recovery==null&&stable&&bounded
                    &&root.activities>0&&root.activities<=2048&&root.topUid==target.fullUid&&leaf.topUid==target.fullUid
                    &&(root.base==null||OwnedPair.targetComponent(target,root.base))
                    &&OwnedPair.targetComponent(target,root.top)&&OwnedPair.targetComponent(target,leaf.top)
                    &&(!checks.get("root_base_matches_leaf")||!checks.get("root_top_matches_leaf"));
            Map<String,Object> out=new LinkedHashMap<String,Object>();
            out.put("schema","hepta.initialization-owned-taskinfo-rejected-sample.v1");
            out.put("target_sha256",target.sha256);out.put("target_package",target.packageName);
            out.put("display_id",display);out.put("observed_elapsed_ms",observed);
            out.put("checks",Collections.unmodifiableMap(new LinkedHashMap<String,Boolean>(checks)));
            out.put("root",task(root));out.put("leaf",task(leaf));
            Map<String,Object> globalRoot=new LinkedHashMap<String,Object>();globalRoot.put("present",false);
            for(ProfileTaskPolicy.Root value:global.roots)if(value.id==root.id){
                globalRoot.put("present",true);globalRoot.put("task_id",value.id);globalRoot.put("display_id",value.display);
                globalRoot.put("user_id",value.user);globalRoot.put("activity_count",value.activities);
                globalRoot.put("base",component(value.base));globalRoot.put("top",component(value.top));
            }
            out.put("global_root",Collections.unmodifiableMap(globalRoot));
            out.put("same_package_presentation_replacement_eligible",replacementEligible);
            out.put("complete_physical_audit",false);out.put("discarded_sample_accepted",false);
            out.put("serialized_evidence_is_authority",false);out.put("allows_input_or_cleanup",false);
            facts=Collections.unmodifiableMap(out);
        }
        private static boolean bounded(BackgroundOwnedSingleTask.Task task){
            for(String s:new String[]{task.intentComponent,task.base,task.top,task.real,task.orig})
                if(s!=null&&s.length()>512)return false;
            return true;
        }
        private static Map<String,Object> component(String value){
            Map<String,Object> out=new LinkedHashMap<String,Object>();
            out.put("present",value!=null);out.put("utf16_length",value==null?0:value.length());
            out.put("truncated",value!=null&&value.length()>512);
            out.put("value",value==null?"":value.substring(0,Math.min(value.length(),512)));
            return Collections.unmodifiableMap(out);
        }
        private static Map<String,Object> task(BackgroundOwnedSingleTask.Task task){
            Map<String,Object> out=new LinkedHashMap<String,Object>();
            out.put("task_id",task.id);out.put("parent_task_id",task.parent);out.put("display_id",task.display);
            out.put("user_id",task.user);out.put("full_uid",task.uid);out.put("top_activity_info_uid",task.topUid);
            out.put("activity_count",task.activities);out.put("running",task.running);out.put("visible",task.visible);
            out.put("actual_token_present",task.token!=null);out.put("cookie_count",task.cookies.size());
            out.put("intent",component(task.intentComponent));out.put("base",component(task.base));
            out.put("top",component(task.top));out.put("real",component(task.real));out.put("orig",component(task.orig));
            return Collections.unmodifiableMap(out);
        }
    }
    /** Exact presentation-field disagreement after all global ownership checks.
     * This type alone never authorizes a retry: the history reader must first
     * validate the complete raw census and both protected-history comparisons. */
    static final class OwnedGlobalPairReadChanged extends IllegalArgumentException {
        private static final long serialVersionUID=1L;
        final BackgroundOwnedSingleTask.Task root,leaf;
        final Map<String,Object> facts;
        private OwnedGlobalPairReadChanged(BackgroundOwnedSingleTask.Task root,
                BackgroundOwnedSingleTask.Task leaf,Map<String,Object> facts){
            super("PHYSICAL_OWNED_RECENT_GLOBAL_PAIR");
            this.root=root;this.leaf=leaf;
            this.facts=Collections.unmodifiableMap(new LinkedHashMap<String,Object>(facts));
        }
    }
    /** Exact same-read count/base/top mismatch. This refusal grants no retry:
     * history initialization must finish all foreign/protected-history checks
     * before the original live owner can spend its existing one-read budget. */
    static final class OwnedRecentChainMismatch extends IllegalArgumentException {
        private static final long serialVersionUID=1L;
        final BackgroundOwnedSingleTask.Task root,leaf;
        final Map<String,Object> facts;
        private OwnedRecentChainMismatch(OwnedPair pair){
            super("PHYSICAL_OWNED_RECENT_ACTIVITY_CHAIN");root=pair.root;leaf=pair.leaf;
            Map<String,Object> out=new LinkedHashMap<String,Object>(pair.rejectedChainFacts);
            if(pair.hasRejectedGlobalRead())out.put("additional_global_pair_disagreement",pair.rejectedGlobalFacts);
            out.put("serialized_evidence_is_authority",false);
            facts=Collections.unmodifiableMap(out);
        }
    }
    /** Only a complete, otherwise accepted initialization audit creates this
     * refusal. The retained TaskInfo/Binder objects are private process memory;
     * diagnostic hashes and task numbers cannot recreate a right to read. */
    static final class OwnedRecentChainReadChanged extends IllegalArgumentException {
        private static final long serialVersionUID=1L;
        final BackgroundOwnedSingleTask.Task root,leaf;
        final boolean permissionPairReadChanged;
        final Map<String,Object> facts;
        private OwnedRecentChainReadChanged(OwnedPair pair,String activities,String windows,String recents){
            super(pair.hasRejectedGlobalRead()?"PHYSICAL_OWNED_RECENT_GLOBAL_PAIR":"PHYSICAL_OWNED_RECENT_ACTIVITY_CHAIN");
            root=pair.root;leaf=pair.leaf;
            permissionPairReadChanged=Boolean.TRUE.equals(pair.rejectedChainFacts.get("permission_pair_present"));
            Map<String,Object> out=new LinkedHashMap<String,Object>(
                    pair.hasRejectedGlobalRead()?pair.rejectedGlobalFacts:pair.rejectedChainFacts);
            if(pair.hasRejectedGlobalRead()&&!pair.rejectedChainFacts.isEmpty())
                out.put("additional_recent_chain_disagreement",pair.rejectedChainFacts);
            out.put("activities_sha256",ProfileIdentity.sha(activities.getBytes(StandardCharsets.UTF_8)));
            out.put("windows_sha256",ProfileIdentity.sha(windows.getBytes(StandardCharsets.UTF_8)));
            out.put("recents_sha256",ProfileIdentity.sha(recents.getBytes(StandardCharsets.UTF_8)));
            out.put("complete_physical_audit",true);out.put("serialized_evidence_is_authority",false);
            out.put("allows_input_or_cleanup",false);facts=Collections.unmodifiableMap(out);
        }
    }
    /** A refusal from an untrusted finishing row, never an ownership proof.
     * Only the initialization response coordinator may use its type to read again.
     * Ordinary callers still receive the original IllegalArgumentException/code. */
    static final class FinishingOwnedRecentRead extends IllegalArgumentException {
        private static final long serialVersionUID=1L;
        final BackgroundOwnedSingleTask.Task root,leaf;
        final String activityRecord;
        final ProfilePermissionTransient.Proof permission;
        private FinishingOwnedRecentRead(OwnedPair pair,String record){
            this(pair,record,null);
        }
        private FinishingOwnedRecentRead(OwnedPair pair,String record,ProfilePermissionTransient.Proof permission){
            super(permission==null?"PHYSICAL_OWNED_RECENT_FOREIGN_ACTIVITY":"PHYSICAL_OWNED_RECENT_ACTIVITY_CHAIN");
            root=pair.root;leaf=pair.leaf;activityRecord=record;this.permission=permission;
        }
    }
    static OwnedPair ownedPair(ProfileInstallation target,ProfileTaskPolicy.Snapshot global,
            BackgroundOwnedSingleTask.Task root,BackgroundOwnedSingleTask.Task leaf,int display,
            ProfilePermissionTransient.Proof permission,long now)throws Exception{
        return new OwnedPair(target,global,root,leaf,display,permission,null,now);
    }
    /** A probe can discard a complete observation, never accept a mismatched row. */
    static OwnedPair ownedInitializationPair(ProfileInstallation target,ProfileTaskPolicy.Snapshot global,
            BackgroundOwnedSingleTask.Task root,BackgroundOwnedSingleTask.Task leaf,int display,
            ProfilePermissionTransient.Proof permission,long now)throws Exception{
        OwnedPair pair=new OwnedPair(target,global,root,leaf,display,permission,null,now,true);
        pair.initializationChainProbe=true;
        // A bound finishing permission row is a rejected observation.
        // Only the live owner may spend its existing one-read budget.
        pair.initializationFinishingChainProbe=true;return pair;
    }
    /** History initialization only; a mismatched chain is discarded, never accepted. */
    static OwnedPair ownedInitializationHistoryPair(ProfileInstallation target,ProfileTaskPolicy.Snapshot global,
            BackgroundOwnedSingleTask.Task root,BackgroundOwnedSingleTask.Task leaf,int display,
            ProfilePermissionTransient.Proof permission,long now)throws Exception{
        OwnedPair pair=new OwnedPair(target,global,root,leaf,display,permission,null,now,true);
        // Ctrip launch-to-home may settle between the held TaskInfo and Recents
        // reads. The history caller must still reject the entire mixed sample.
        pair.initializationChainProbe=target instanceof ProfileTarget&&ProfileTarget.CTRIP.equals(target.packageName)
                &&permission==null;
        pair.initializationFinishingChainProbe=true;return pair;
    }
    static OwnedPair recoveryOwnedPair(ProfileInstallation target,ProfileTaskPolicy.Snapshot global,
            BackgroundOwnedSingleTask.Task root,BackgroundOwnedSingleTask.Task leaf,int display,
            ProfilePermissionTransient.RecoveryObservation permission,long now)throws Exception{
        return new OwnedPair(target,global,root,leaf,display,null,permission,now);
    }
    private static String componentPackage(String value){
        if(value==null||"null".equals(value))return "";
        String checked=component(value);return checked.substring(0,checked.indexOf('/'));
    }
    private static String personalPhysicalPackage(Recent row){
        if(row.user!=0||row.uid<10000||row.uid>=90000||row.uid==10481
                ||row.task<=0||row.root!=row.task||(row.display!=0&&row.display!=1)
                ||(Long.parseLong(row.flags,16)&0x08000000L)!=0)return "";
        String value=componentPackage(row.base);
        return !value.isEmpty()&&!CONTROLLER.equals(value)&&value.equals(componentPackage(row.activity))?value:"";
    }
    /** A provisional omitted-Visible row, never live ownership or absence.
     * The selected-target physical reader must still join the complete same
     * Activity and Window samples before returning any audit. The public
     * recents-only parser does not admit this new observation shape. */
    private static boolean omittedProfilePhysicalCandidate(Recent row,int kind){
        if(row.user!=10||(row.display!=0&&row.display!=1)||kind!=1)return false;
        String pkg=componentPackage(row.base);
        need(row.uid/100000==row.user&&row.uid%100000>=10000&&row.uid%100000<90000
                &&row.task>0&&row.root==row.task&&!pkg.isEmpty()&&!CONTROLLER.equals(pkg)
                &&pkg.equals(componentPackage(row.activity))
                &&row.affinity.equals(row.uid+":"+pkg)
                &&row.affinity.equals(one("^    affinity=([^\\r\\n]+)$",row.rawBody,
                        "PHYSICAL_OMITTED_PROFILE_AFFINITY").group(1))
                &&(Long.parseLong(row.flags,16)&0x08000000L)==0,
                "PHYSICAL_OMITTED_PROFILE_IDENTITY");
        need(!row.activityRecords.contains(" f}")&&!row.activityRecords.contains(" isExiting"),
                "PHYSICAL_OMITTED_PROFILE_TRANSIENT_ACTIVITY");
        if(!row.activityRecords.contains("TaskFragment")){
            List<ProfileTargetForeground.Activity> records=ProfileTargetForeground.activities(new RecentRecord(row));
            need(!records.isEmpty(),"PHYSICAL_OMITTED_PROFILE_ACTIVITY_MISSING");
            for(ProfileTargetForeground.Activity a:records)
                need(componentPackage(a.component).equals(pkg),"PHYSICAL_OMITTED_PROFILE_ACTIVITY_PACKAGE");
        }
        // A framework container is only provisional Recents data here. The
        // existing complete Fragment resolver must bind all children to the
        // same raw Activity sample before the selected physical join below.
        // No fragment/list, process, target absence or action is inferred.
        // A missing process is only provisional observation data. The selected
        // full Activity/Window join below must prove the entire task inactive.
        if(omittedProfileHasRootProcess(row.rawBody))
            omittedProfileProcess(row.rawBody,"    mRootProcess",row.uid,pkg);
        else need("false".equals(one("^    isPerceptible=(true|false)$",row.rawBody,
                "PHYSICAL_OMITTED_PROFILE_INACTIVE_PERCEPTIBLE").group(1)),
                "PHYSICAL_OMITTED_PROFILE_INACTIVE_PERCEPTIBLE");
        row.omittedProfilePhysical=true;return true;
    }
    private static boolean omittedProfileHasRootProcess(String body){
        // Explicit null, malformed or duplicate fields still take the old strict
        // ProcessRecord path. Only a genuinely absent field can be provisional.
        return Pattern.compile("(?m)^\\s*mRootProcess\\b").matcher(body).find();
    }
    private static String[] omittedProfileProcess(String body,String field,int expectedUid,String pkg){
        Matcher p=one("^"+Pattern.quote(field)+"=ProcessRecord\\{([0-9a-f]+) ([0-9]+):([A-Za-z0-9_.$]+(?::[A-Za-z0-9_.$]+)?)/([^ }\\r\\n]+)\\}$",
                body,"PHYSICAL_OMITTED_PROFILE_PROCESS_MISSING");
        need(n(p.group(2))>0&&uid(p.group(4))==expectedUid
                &&(p.group(3).equals(pkg)||p.group(3).startsWith(pkg+":")),
                "PHYSICAL_OMITTED_PROFILE_PROCESS_OWNER");
        return new String[]{p.group(1),p.group(2),p.group(3)};
    }
    /** Complete closed history shapes only. Physical history is provisional
     * until the unchanged complete current census proves its task/root absent.
     * No package/task allowlist, omitted ID, live exemption or action authority. */
    private static boolean omittedHistoryCandidate(Recent row,int kind){
        boolean detachedPhysical=row.user==10&&(row.display==0||row.display==1)&&kind==1
                &&"10000000".equals(row.flags)&&"[]".equals(row.activityRecords)
                &&!omittedProfileHasRootProcess(row.rawBody);
        if(row.user<=0||(!detachedPhysical&&row.display<=1)||row.uid/100000!=row.user
                ||row.uid%100000<10000||row.uid%100000>=90000)return false;
        String pkg=componentPackage(row.base);
        need(kind==1&&row.task>0&&row.root==row.task&&row.token.matches("[0-9a-f]{1,32}")
                &&!pkg.isEmpty()&&!CONTROLLER.equals(pkg)&&pkg.equals(componentPackage(row.activity))
                &&(detachedPhysical?"10000000":"18000000").equals(row.flags)&&"[]".equals(row.activityRecords)
                &&(!detachedPhysical||row.base.equals(row.activity)&&row.affinity.equals(row.uid+":"+pkg))
                &&!row.visible&&!row.hasTask,"PHYSICAL_HISTORY_CANDIDATE_IDENTITY");
        need(row.affinity.startsWith(row.uid+":")
                &&row.affinity.substring(String.valueOf(row.uid).length()+1).matches("[A-Za-z0-9_.$]+")
                &&row.affinity.equals(one("^    affinity=([^\\r\\n]+)$",row.rawBody,
                        "PHYSICAL_HISTORY_CANDIDATE_AFFINITY").group(1)),"PHYSICAL_HISTORY_CANDIDATE_AFFINITY");
        need("false isPersistable=true activityType=1".equals(one(
                        "^    autoRemoveRecents=([^\\r\\n]+)$",row.rawBody,"PHYSICAL_HISTORY_CANDIDATE_TYPE").group(1))
                &&"false".equals(one("^    hasChildPipActivity=(true|false)$",row.rawBody,
                        "PHYSICAL_HISTORY_CANDIDATE_PIP").group(1))
                &&"false".equals(one("^    isPerceptible=(true|false)$",row.rawBody,
                        "PHYSICAL_HISTORY_CANDIDATE_PERCEPTIBLE").group(1))
                &&!Pattern.compile("(?m)^\\s*mRootProcess=").matcher(row.rawBody).find(),
                "PHYSICAL_HISTORY_CANDIDATE_NOT_DETACHED");
        // Reuse the full unique age/affinity/body parser; this is still only data.
        PublicProfileRecentHistory.dormantRecordEvidence(new RecentRecord(row));
        row.historyCandidate=true;return true;
    }
    /** Complete unassigned persisted launcher history, observed after reboot.
     * This is only a provisional row: the existing complete current Activity
     * census must prove it detached. No Visible membership, target exemption,
     * task ownership, input, removal or recovery authority is inferred. */
    private static boolean omittedUnassignedHistoryCandidate(Recent row,int kind){
        if(row.user!=10||row.display!=-1||kind!=0)return false;
        String pkg=componentPackage(row.base);
        need(row.uid/100000==row.user&&row.uid%100000>=10000&&row.uid%100000<90000
                &&row.task>0&&row.root==row.task&&row.token.matches("[0-9a-f]{1,32}")
                &&!pkg.isEmpty()&&!CONTROLLER.equals(pkg)&&row.base.equals(row.activity)
                &&row.affinity.equals(row.uid+":"+pkg)
                &&row.label.equals("Task{"+row.token+" #"+row.task+" type=undefined A="+row.affinity+"}")
                &&"10200000".equals(row.flags)&&"[]".equals(row.activityRecords)
                &&!row.visible&&!row.hasTask,"PHYSICAL_UNASSIGNED_HISTORY_IDENTITY");
        need(row.affinity.equals(one("^    affinity=([^\\r\\n]+)$",row.rawBody,
                        "PHYSICAL_UNASSIGNED_HISTORY_AFFINITY").group(1)),"PHYSICAL_UNASSIGNED_HISTORY_AFFINITY");
        Matcher intent=one("^    intent=\\{act=android\\.intent\\.action\\.MAIN cat=\\[android\\.intent\\.category\\.LAUNCHER\\] flg=0x10200000 cmp=([A-Za-z0-9_.$]+/[A-Za-z0-9_.$]+)\\}$",
                row.rawBody,"PHYSICAL_UNASSIGNED_HISTORY_INTENT");
        need(row.base.equals(component(intent.group(1)))
                &&"false isPersistable=true activityType=0".equals(one("^    autoRemoveRecents=([^\\r\\n]+)$",
                        row.rawBody,"PHYSICAL_UNASSIGNED_HISTORY_TYPE").group(1))
                &&"false".equals(one("^    hasChildPipActivity=(true|false)$",row.rawBody,
                        "PHYSICAL_UNASSIGNED_HISTORY_PIP").group(1))
                &&"false".equals(one("^    mHasBeenVisible=(true|false)$",row.rawBody,
                        "PHYSICAL_UNASSIGNED_HISTORY_VISIBLE").group(1))
                &&"false".equals(one("^    isPerceptible=(true|false)$",row.rawBody,
                        "PHYSICAL_UNASSIGNED_HISTORY_PERCEPTIBLE").group(1))
                &&!Pattern.compile("(?m)^\\s*mRootProcess\\b").matcher(row.rawBody).find(),
                "PHYSICAL_UNASSIGNED_HISTORY_NOT_EMPTY");
        PublicProfileRecentHistory.dormantRecordEvidence(new RecentRecord(row));
        row.historyCandidate=true;return true;
    }
    /** Three exact provisional shapes. None proves detachment by parsing:
     * an attached empty-fragment root, an empty process-referenced app history,
     * or a secondary-HOME obligation on the same independently checked display. */
    private static boolean omittedRetiredCandidate(Recent row,int kind){
        boolean fragment=kind==1&&row.user==10&&row.display>1&&row.activityRecords.startsWith("[TaskFragment{");
        boolean home=kind==2&&row.user==0&&row.display>1;
        // This process reference does not prove attachment or process exit.
        // The new provisional shape needs the complete current retained read.
        boolean detached=kind==1&&row.user==10&&row.display>1
                &&"10000000".equals(row.flags)&&"[]".equals(row.activityRecords);
        if(!fragment&&!home&&!detached)return false;
        String pkg=componentPackage(row.base);
        need(row.task>0&&row.root==row.task&&row.token.matches("[0-9a-f]{1,32}")
                &&row.uid/100000==row.user&&row.uid%100000>=10000&&row.uid%100000<90000
                &&!pkg.isEmpty()&&!CONTROLLER.equals(pkg)&&pkg.equals(componentPackage(row.activity))
                &&!row.visible&&!row.hasTask,"PHYSICAL_RETIRED_CANDIDATE_IDENTITY");
        need(row.affinity.equals(row.uid+":"+pkg)&&row.affinity.equals(one("^    affinity=([^\\r\\n]+)$",
                row.rawBody,"PHYSICAL_RETIRED_CANDIDATE_AFFINITY").group(1)),"PHYSICAL_RETIRED_CANDIDATE_AFFINITY");
        need(("false isPersistable=true activityType="+kind).equals(one("^    autoRemoveRecents=([^\\r\\n]+)$",
                row.rawBody,"PHYSICAL_RETIRED_CANDIDATE_TYPE").group(1))
                &&"false".equals(one("^    hasChildPipActivity=(true|false)$",row.rawBody,"PHYSICAL_RETIRED_CANDIDATE_PIP").group(1))
                &&"false".equals(one("^    isPerceptible=(true|false)$",row.rawBody,"PHYSICAL_RETIRED_CANDIDATE_PERCEPTIBLE").group(1)),
                "PHYSICAL_RETIRED_CANDIDATE_INTERACTIVE");
        if(!detached||omittedProfileHasRootProcess(row.rawBody))
            omittedProfileProcess(row.rawBody,"    mRootProcess",row.uid,pkg);
        if(fragment){
            need("10000000".equals(row.flags)&&row.activityRecords.matches(
                    "\\[TaskFragment\\{[0-9a-f]+ mode=fullscreen\\}(?:, TaskFragment\\{[0-9a-f]+ mode=fullscreen\\})*\\]"),
                    "PHYSICAL_RETIRED_FRAGMENT_SHAPE");
            row.retiredFragmentCandidate=true;
        }else if(detached){
            need(row.base.equals(row.activity),"PHYSICAL_RETIRED_DETACHED_COMPONENT");
            row.retiredDetachedCandidate=true;
        }else{
            need("10000100".equals(row.flags)&&"[]".equals(row.activityRecords),"PHYSICAL_RETIRED_HOME_SHAPE");
            Matcher intent=one("^    intent=\\{act=android.intent.action.MAIN cat=\\[android.intent.category.SECONDARY_HOME\\] flg=0x10000100 pkg=([A-Za-z0-9_.$]+) cmp=([A-Za-z0-9_.$]+/[A-Za-z0-9_.$]+)\\}$",
                    row.rawBody,"PHYSICAL_RETIRED_HOME_INTENT");
            need(pkg.equals(intent.group(1))&&component(intent.group(2)).equals(row.base),"PHYSICAL_RETIRED_HOME_INTENT");
            row.retiredHomeCandidate=true;
        }
        PublicProfileRecentHistory.dormantRecordEvidence(new RecentRecord(row));return true;
    }
    /** Presentation-only compatibility for the observed AOSP16 empty Visible list.
     * Every internal/hidden ID and original byte remains in the census. These
     * labels never prove live attachment, ownership, release, or absence. */
    private static boolean omittedVisibleRow(Recent row,String body,OwnedPair owned,RetainedRecentIdentity retained,PublicDormantRecentRead dormant,boolean historyCandidates,
            ProfileOwnedTask.DetachedRecentRead detached,ContactsReadOnlyGroup.Read contacts){
        for(String line:body.split("\\n",-1))need(line.trim().isEmpty()||line.startsWith("    "),
                "PHYSICAL_OMITTED_VISIBLE_PARTIAL_SECTION");
        if(owned!=null&&owned.target instanceof ExplicitProfileTarget&&row.task==owned.leaf.id){
            owned.requireCurrentRow(new RecentRecord(row));return false;
        }
        if(dormant!=null&&dormant.provisionalExplicitOwnedRow(new RecentRecord(row)))return false;
        int kind=n(one("^    autoRemoveRecents=(?:true|false) isPersistable=(?:true|false) activityType=([0-9]+)$",
                body,"PHYSICAL_OMITTED_VISIBLE_TYPE").group(1));
        if(contacts!=null&&contacts.selects(row.task)){
            need(kind==1,"CONTACTS_RECENT_ACTIVITY_TYPE");
            try{contacts.requireRow(new RecentRecord(row));}catch(Exception refused){throw new IllegalArgumentException("CONTACTS_RECENT_READ_REFUSED",refused);}
            return false;
        }
        if(owned!=null&&row.task==owned.leaf.id){owned.requireRow(row,body,kind);return false;}
        if(detached!=null&&detached.selects(row.task)){
            try{detached.requireRecord(new RecentRecord(row));}
            catch(RuntimeException e){throw e;}catch(Exception e){throw new IllegalArgumentException("OWNED_RECENT_TYPED_ROW_REFUSED",e);}
            return false;
        }
        if(retained!=null&&retained.selects(row.task)){retained.requireRecord(new RecentRecord(row));return false;}
        if(dormant!=null&&dormant.selects(new RecentRecord(row))){dormant.requireOmittedRow(new RecentRecord(row));return false;}
        if(historyCandidates&&omittedUnassignedHistoryCandidate(row,kind))return false;
        if(historyCandidates&&omittedRetiredCandidate(row,kind))return false;
        if(historyCandidates&&omittedHistoryCandidate(row,kind))return false;
        if(kind==2){
            // Preserve the observed framework profile-HOME row as history.
            // Owned/retained/current-task checks above retain their precedence.
            if(PublicProfileRecentHistory.omittedDormantProfileHome(new RecentRecord(row)))return false;
            need(row.user==0&&(row.display==0||row.display==1)
                    &&!"null".equals(row.base)&&!"null".equals(row.activity),"PHYSICAL_OMITTED_VISIBLE_HOME");
            return false;
        }
        // A complete unrelated user-0 physical app observation. The package is
        // derived from actual components, never from an allowlist. This creates
        // no Visible membership, live attachment or mutation capability.
        String personalPackage=personalPhysicalPackage(row);
        if(kind==1&&!personalPackage.isEmpty()){
            need(row.affinity.startsWith(row.uid+":")
                    &&row.affinity.substring(String.valueOf(row.uid).length()+1).matches("[A-Za-z0-9_.$]+")
                    &&one("^    affinity=([^\\r\\n]+)$",body,"PHYSICAL_OMITTED_PERSONAL_AFFINITY").group(1).equals(row.affinity),
                    "PHYSICAL_OMITTED_PERSONAL_AFFINITY");
            need(!row.activityRecords.contains(" f}")&&!row.activityRecords.contains(" isExiting"),
                    "PHYSICAL_OMITTED_PERSONAL_TRANSIENT_ACTIVITY");
            List<ProfileTargetForeground.Activity> records=ProfileTargetForeground.activities(new RecentRecord(row));
            need(!records.isEmpty(),"PHYSICAL_OMITTED_PERSONAL_ACTIVITY_MISSING");
            for(ProfileTargetForeground.Activity activity:records)
                need(componentPackage(activity.component).equals(personalPackage),"PHYSICAL_OMITTED_PERSONAL_ACTIVITY_PACKAGE");
            row.omittedPersonal=true;return false;
        }
        if(historyCandidates&&omittedProfilePhysicalCandidate(row,kind))return false;
        boolean background=row.display>1&&("10481:"+BACKGROUND_AFFINITY).equals(row.affinity)
                &&BACKGROUND_CONTROL.equals(row.base)&&BACKGROUND_CONTROL.equals(row.activity)&&"18800000".equals(row.flags);
        // A complete ordinary Main VD row is presentation evidence only.
        // Keep the row in the census and share the original single-controller
        // limit with BackgroundControl; this grants no ownership or input.
        boolean ordinaryMainVd=row.display>1&&("10481:"+CONTROLLER).equals(row.affinity)
                &&PERSONAL_MAIN.equals(row.base)&&PERSONAL_MAIN.equals(row.activity)&&"18800000".equals(row.flags);
        if(ordinaryMainVd)one("^    autoRemoveRecents=true isPersistable=false activityType=1$",body,
                "PHYSICAL_OMITTED_VISIBLE_MAIN_VD_LIFECYCLE");
        boolean personal=(row.display==0||row.display==1)&&("10481:"+CONTROLLER).equals(row.affinity)
                &&PERSONAL_MAIN.equals(row.base)&&PERSONAL_MAIN.equals(row.activity)
                &&(Long.parseLong(row.flags,16)&0x08000000L)==0;
        String main=background?BACKGROUND_CONTROL:PERSONAL_MAIN;
        need(kind==1&&row.user==0&&row.uid==10481&&row.root==row.task&&(background||ordinaryMainVd||personal),"PHYSICAL_OMITTED_VISIBLE_NON_HOME");
        Matcher activity=one("^    Activities=\\[ActivityRecord\\{([0-9a-f]+) u0 ([A-Za-z0-9_.$]+/[A-Za-z0-9_.$]+) t([0-9]+)\\}\\]$",
                body,"PHYSICAL_OMITTED_VISIBLE_CONTROLLER_ACTIVITY");
        need(component(activity.group(2)).equals(main)&&n(activity.group(3))==row.task,
                "PHYSICAL_OMITTED_VISIBLE_CONTROLLER_ACTIVITY");
        return background||ordinaryMainVd;
    }
    private static void requireOmittedProfileActivityProcesses(RecentRecord row,String raw,String windowRaw,
            RecentCensus census,Hierarchy hierarchy){
        String text=checked(raw,"ACTIVITY MANAGER ACTIVITIES (dumpsys activity activities)");
        boolean resolvedFragments=row.omittedProfilePhysical&&row.activityRecords.contains("TaskFragment");
        if(resolvedFragments)
            need(row.fragmentProof!=null&&row.fragmentProof.activitiesSha256.equals(ProfileIdentity.sha(raw)),
                    "PHYSICAL_OMITTED_PROFILE_FRAGMENT_CURRENT_JOIN");
        String end="\nActivityTaskSupervisor state:\n";
        need(text.indexOf(end)>=0&&text.indexOf(end)==text.lastIndexOf(end),"PHYSICAL_HIERARCHY_END_MISSING");
        text=text.substring(0,text.indexOf(end));
        List<Matcher> heads=matches("^(?:Display #[^\\r\\n]+| +\\* (?:Task\\{[^\\r\\n]+|TaskFragment[^\\r\\n]+|Hist +#[0-9]+:[^\\r\\n]+))$",text);
        Map<String,ProfileTargetForeground.Activity> expected=new LinkedHashMap<String,ProfileTargetForeground.Activity>();
        for(ProfileTargetForeground.Activity a:ProfileTargetForeground.activities(row))
            need(expected.put(a.token,a)==null,"PHYSICAL_OMITTED_PROFILE_ACTIVITY_TOKEN_REUSED");
        Set<String> seen=new HashSet<String>();String pkg=componentPackage(row.base);
        String[] root=omittedProfileHasRootProcess(row.rawBody)
                ?omittedProfileProcess(row.rawBody,"    mRootProcess",row.uid,pkg):null;
        for(int i=0;i<heads.size();i++){
            Matcher h=heads.get(i);Matcher a=Pattern.compile("^( +)\\* Hist +#[0-9]+: ActivityRecord\\{([0-9a-f]+) u([0-9]+) ([A-Za-z0-9_.$]+/[A-Za-z0-9_.$]+) t([0-9]+)(?: f\\})?(?: isExiting)?\\}$").matcher(h.group());
            if(!a.matches()||!expected.containsKey(a.group(2)))continue;
            ProfileTargetForeground.Activity want=expected.get(a.group(2));
            need(seen.add(a.group(2))&&want.user==n(a.group(3))&&want.task==n(a.group(5))
                    &&want.component.equals(component(a.group(4))),"PHYSICAL_OMITTED_PROFILE_ACTIVITY_TOKEN_REUSED");
            String body=text.substring(h.end(),i+1<heads.size()?heads.get(i+1).start():text.length());
            String indent=a.group(1)+"  ";
            Matcher declared=one("^"+Pattern.quote(indent)+"packageName=([A-Za-z0-9_.$]+) processName=([A-Za-z0-9_.$]+(?::[A-Za-z0-9_.$]+)?)$",
                    body,"PHYSICAL_OMITTED_PROFILE_ACTIVITY_PROCESS_MISSING");
            need(pkg.equals(declared.group(1)),"PHYSICAL_OMITTED_PROFILE_ACTIVITY_PROCESS_PACKAGE");
            if(resolvedFragments){
                need(!h.group().contains(" f}")&&!h.group().contains(" isExiting"),
                        "PHYSICAL_OMITTED_PROFILE_TRANSIENT_ACTIVITY");
                one("^"+Pattern.quote(indent)+"state=[A-Z_]+ delayedResume=(?:true|false) finishing=false$",body,
                        "PHYSICAL_OMITTED_PROFILE_TRANSIENT_ACTIVITY");
            }
            if(root!=null&&resolvedFragments&&"null".equals(one("^"+Pattern.quote(indent)+"app=([^\\r\\n]+)$",
                    body,"PHYSICAL_OMITTED_PROFILE_ACTIVITY_PROCESS_MISSING").group(1))){
                // The same-read typed Fragment proof has already checked this
                // exact Activity's full UID/container/parent/affinity/dataDir.
                // Keep it present; an unlaunched child is never process absence.
                need(declared.group(2).equals(pkg)||declared.group(2).startsWith(pkg+":"),
                        "PHYSICAL_OMITTED_PROFILE_ACTIVITY_PROCESS_PACKAGE");
                one("^"+Pattern.quote(indent)+"state=INITIALIZING delayedResume=false finishing=false$",body,
                        "PHYSICAL_OMITTED_PROFILE_FRAGMENT_INITIALIZING_STATE");
                one("^"+Pattern.quote(indent)+"windows=\\[\\]$",body,
                        "PHYSICAL_OMITTED_PROFILE_FRAGMENT_INITIALIZING_WINDOWS");
                need(n(one("^"+Pattern.quote(indent)+"launchedFromUid=[0-9]+ launchedFromPackage=[A-Za-z0-9_.$]+ launchedFromFeature=[^ \\r\\n]+ userId=([0-9]+)$",
                        body,"PHYSICAL_OMITTED_PROFILE_FRAGMENT_INITIALIZING_USER").group(1))==row.user,
                        "PHYSICAL_OMITTED_PROFILE_FRAGMENT_INITIALIZING_USER");
            }else if(root!=null){
                String[] actual=omittedProfileProcess(body,indent+"app",row.uid,pkg);
                need(actual[2].equals(declared.group(2))&&(!actual[2].equals(root[2])
                        ||actual[0].equals(root[0])&&actual[1].equals(root[1])),
                        "PHYSICAL_OMITTED_PROFILE_ACTIVITY_PROCESS_CHANGED");
            }else{
                need(declared.group(2).equals(pkg)||declared.group(2).startsWith(pkg+":"),
                        "PHYSICAL_OMITTED_PROFILE_ACTIVITY_PROCESS_PACKAGE");
                need("null".equals(one("^"+Pattern.quote(indent)+"app=([^\\r\\n]+)$",body,
                        "PHYSICAL_OMITTED_PROFILE_INACTIVE_APP").group(1)),
                        "PHYSICAL_OMITTED_PROFILE_INACTIVE_APP");
                need(n(one("^"+Pattern.quote(indent)+"launchedFromUid=[0-9]+ launchedFromPackage=[A-Za-z0-9_.$]+ launchedFromFeature=[^ \\r\\n]+ userId=([0-9]+)$",
                        body,"PHYSICAL_OMITTED_PROFILE_INACTIVE_USER").group(1))==row.user,
                        "PHYSICAL_OMITTED_PROFILE_INACTIVE_USER");
                // Destroyed records can remain attached as history after their
                // process exits. No other lifecycle state or partial visibility
                // sample is accepted, and no process absence is inferred.
                one("^"+Pattern.quote(indent)+"state=DESTROYED delayedResume=false finishing=false$",body,
                        "PHYSICAL_OMITTED_PROFILE_INACTIVE_STATE");
                one("^"+Pattern.quote(indent)+"mVisibleRequested=false mVisible=false mClientVisible=false reportedDrawn=false reportedVisible=false$",body,
                        "PHYSICAL_OMITTED_PROFILE_INACTIVE_VISIBILITY");
                one("^"+Pattern.quote(indent)+"mAppStopped=true$",body,
                        "PHYSICAL_OMITTED_PROFILE_INACTIVE_STOPPED");
                one("^"+Pattern.quote(indent)+"mHaveState=true mIcicle=Bundle\\[[^\\r\\n]*\\]$",body,
                        "PHYSICAL_OMITTED_PROFILE_INACTIVE_SAVED_STATE");
            }
        }
        need(seen.equals(expected.keySet()),"PHYSICAL_OMITTED_PROFILE_ACTIVITY_PROCESS_INCOMPLETE");
        if(root==null)requireInactiveProfileTaskWindows(row,raw,windowRaw,expected,census,hierarchy);
    }
    /** The inactive branch is stricter than the existing live foreign task
     * branch. This admits an observation only; target selection, token/root/UID
     * joins, and the complete physical parser retain their original precedence. */
    private static void requireInactiveProfileTaskWindows(RecentRecord row,String activityRaw,
            String windowRaw,Map<String,ProfileTargetForeground.Activity> expected,
            RecentCensus census,Hierarchy hierarchy){
        need(!row.visible&&!row.hasTask&&"false".equals(one("^    isPerceptible=(true|false)$",row.rawBody,
                "PHYSICAL_OMITTED_PROFILE_INACTIVE_PERCEPTIBLE").group(1)),
                "PHYSICAL_OMITTED_PROFILE_INACTIVE_PERCEPTIBLE");
        String activityText=checked(activityRaw,"ACTIVITY MANAGER ACTIVITIES (dumpsys activity activities)");
        activityText=activityText.substring(0,activityText.indexOf("\nActivityTaskSupervisor state:\n"));
        requireInactiveProfileTaskHeader(row,activityText,expected.size());
        String text=checked(windowRaw,"WINDOW MANAGER DISPLAY CONTENTS (dumpsys window displays)");
        Matcher task=requireInactiveProfileTaskHeader(row,text,expected.size());
        int indentation=task.group(1).length();String tail=text.substring(task.end());
        List<ProfileTargetForeground.Activity> reverse=new ArrayList<ProfileTargetForeground.Activity>(expected.values());
        Collections.reverse(reverse);int count=0;boolean bounds=false;
        for(String line:tail.split("\n",-1)){
            if(line.trim().isEmpty())continue;
            int depth=0;while(depth<line.length()&&line.charAt(depth)==' ')depth++;
            if(depth<=indentation)break;
            if(line.matches(" +bounds=\\[-?[0-9]+,-?[0-9]+\\]\\[-?[0-9]+,-?[0-9]+\\]")){
                need(!bounds,"PHYSICAL_OMITTED_PROFILE_INACTIVE_WINDOW_BOUNDS");bounds=true;continue;
            }
            Matcher a=one("^ +\\* ActivityRecord\\{([0-9a-f]+) u([0-9]+) ([A-Za-z0-9_.$]+/[A-Za-z0-9_.$]+) t([0-9]+)\\}$",
                    line,"PHYSICAL_OMITTED_PROFILE_INACTIVE_WINDOW_CONTENT");
            String key=a.group(1)+"|"+a.group(2)+"|"+component(a.group(3))+"|"+a.group(4);
            need(count<reverse.size()&&reverse.get(count++).key().equals(key),
                    "PHYSICAL_OMITTED_PROFILE_INACTIVE_WINDOW_CHAIN");
        }
        need(bounds&&count==expected.size(),"PHYSICAL_OMITTED_PROFILE_INACTIVE_WINDOW_INCOMPLETE");
        String pkg=componentPackage(row.base);
        for(Matcher window:matches("Window\\{([^{}\\r\\n]*)\\}",text)){
            if(!window.group(1).contains(pkg+"/"))continue;
            Matcher identity=one("^([0-9a-f]+) u([0-9]+) ([A-Za-z0-9_.$]+/[A-Za-z0-9_.$]+)$",
                    window.group(1),"PHYSICAL_OMITTED_PROFILE_INACTIVE_WINDOW_IDENTITY");
            // A personal-profile instance of the same package may be in use.
            // Its distinct full UID and complete live activity/process join are
            // required; a package name or user label alone is not an exemption.
            need(n(identity.group(2))==0&&componentPackage(identity.group(3)).equals(pkg),
                    "PHYSICAL_OMITTED_PROFILE_INACTIVE_LIVE_WINDOW");
            int display=-1;
            for(Matcher h:matches("^  Display: mDisplayId=([0-9]+)\\b[^\\r\\n]*$",text))
                if(h.start()<window.start())display=n(h.group(1));
            need(display==0||display==1,"PHYSICAL_OMITTED_PROFILE_INACTIVE_WINDOW_DISPLAY");
            requireDistinctPersonalWindow(census,hierarchy,activityRaw,windowRaw,display,
                    component(identity.group(3)),pkg);
        }
        for(ProfileTargetForeground.Activity a:expected.values()){
            // The one structural row above is allowed; a focus/IME/top-resumed
            // reference or cross-display reuse of that token is a refusal.
            need(matches("ActivityRecord\\{"+Pattern.quote(a.token)+" [^{}\\r\\n]+\\}",text).size()==1,
                    "PHYSICAL_OMITTED_PROFILE_INACTIVE_WINDOW_TOKEN_REUSED");
        }
    }
    private static void requireDistinctPersonalWindow(RecentCensus census,Hierarchy hierarchy,
            String activityRaw,String windowRaw,int display,String component,String pkg){
        int matches=0;
        for(RecentRecord other:census.records.values()){
            if(other.user!=0||other.display!=display||other.uid<10000||other.uid>=90000||other.uid==10481
                    ||other.task<=0||other.root!=other.task||!other.affinity.equals(other.uid+":"+pkg)
                    ||!componentPackage(other.base).equals(pkg)||!componentPackage(other.activity).equals(pkg))continue;
            String[] task=hierarchy.tasks.get(other.task);
            if(task==null||!other.token.equals(task[0])||n(task[1])!=display||n(task[2])!=0
                    ||!"-1".equals(task[3])||!other.affinity.equals(task[4])
                    ||!task[5].isEmpty()&&!component(task[5]).equals(other.base))continue;
            List<ProfileTargetForeground.Activity> expected=ProfileTargetForeground.activities(other);
            int count=0,selected=0;
            for(Activity actual:hierarchy.activities.get(display))if(actual.task==other.task){
                need(count<expected.size()&&expected.get(expected.size()-1-count).key().equals(actual.data()),
                        "PHYSICAL_OMITTED_PROFILE_PERSONAL_WINDOW_CHAIN");
                count++;if(actual.component.equals(component))selected++;
            }
            if(selected==0)continue;
            need(selected==1&&count==expected.size()&&count>0,
                    "PHYSICAL_OMITTED_PROFILE_PERSONAL_WINDOW_AMBIGUOUS");
            need(omittedProfileHasRootProcess(other.rawBody),
                    "PHYSICAL_OMITTED_PROFILE_PERSONAL_WINDOW_PROCESS_MISSING");
            requireOmittedProfileActivityProcesses(other,activityRaw,windowRaw,census,hierarchy);
            matches++;
        }
        need(matches==1,"PHYSICAL_OMITTED_PROFILE_PERSONAL_WINDOW_JOIN");
    }
    private static Matcher requireInactiveProfileTaskHeader(RecentRecord row,String text,int count){
        Matcher h=one("^( +)\\* Task\\{([0-9a-f]+) #"+row.task+" ([^{}\\r\\n]+)\\}$",text,
                "PHYSICAL_OMITTED_PROFILE_INACTIVE_TASK_MISSING");
        String body=h.group(3);
        need(h.group(2).equals(row.token)
                &&"standard".equals(one("(?:^| )type=([^ ]+)(?= |$)",body,"PHYSICAL_OMITTED_PROFILE_INACTIVE_TASK_IDENTITY").group(1))
                &&row.affinity.equals(one("(?:^| )A=([^ ]+)(?= |$)",body,"PHYSICAL_OMITTED_PROFILE_INACTIVE_TASK_IDENTITY").group(1))
                &&n(one("(?:^| )U=([0-9]+)(?= |$)",body,"PHYSICAL_OMITTED_PROFILE_INACTIVE_TASK_IDENTITY").group(1))==row.user
                &&n(one("(?:^| )sz=([0-9]+)(?= |$)",body,"PHYSICAL_OMITTED_PROFILE_INACTIVE_TASK_IDENTITY").group(1))==count,
                "PHYSICAL_OMITTED_PROFILE_INACTIVE_TASK_IDENTITY");
        need("false".equals(one("(?:^| )visible=(true|false)(?= |$)",body,
                        "PHYSICAL_OMITTED_PROFILE_INACTIVE_TASK_VISIBILITY").group(1))
                &&"false".equals(one("(?:^| )visibleRequested=(true|false)(?= |$)",body,
                        "PHYSICAL_OMITTED_PROFILE_INACTIVE_TASK_VISIBILITY").group(1)),
                "PHYSICAL_OMITTED_PROFILE_INACTIVE_TASK_VISIBILITY");
        return h;
    }
    /** New omitted personal records must cross-join the complete actual dumps
     * before a physical audit is returned. Recents-only readers retain raw
     * history data and gain no live, input, cleanup or absence capability. */
    private static void requireOmittedPersonalJoin(RecentCensus census,Hierarchy hierarchy,
            String activityRaw,String windowRaw,SelectedPhysical selection){
        census.requireHistoryCandidatesDetached(hierarchy.tasks.keySet());
        census.requireRetiredResolved();
        // A dormant system routing row must remain detached in the complete
        // same-read hierarchy, including virtual displays. Recents alone never
        // grants live-task, input, removal or absence authority.
        for(RecentRecord row:census.records.values())
            if(PublicProfileRecentHistory.omittedDormantProfileHome(row))
                need(!hierarchy.tasks.containsKey(row.task),"PHYSICAL_SYSTEM_HOME_ATTACHED");
        Map<Integer,RecentRecord> rows=new LinkedHashMap<Integer,RecentRecord>();
        for(RecentRecord row:census.records.values())if(row.omittedPersonal||row.omittedProfilePhysical){
            if(row.omittedProfilePhysical){
                need(selection!=null&&selection.census==census&&selection.target.profile.userId==row.user
                        &&ProfileTargetForeground.foreignPhysical(row,selection.target)
                        &&selection.tasks.contains(row.task),"PHYSICAL_OMITTED_PROFILE_SELECTED_JOIN");
                for(Map.Entry<Integer,String[]> other:hierarchy.tasks.entrySet())
                    need(other.getKey()==row.task||!row.token.equals(other.getValue()[0]),
                            "PHYSICAL_OMITTED_PROFILE_TASK_TOKEN_REUSED");
                for(RecentRecord other:census.records.values())
                    need(other.task==row.task||!row.token.equals(other.token),
                            "PHYSICAL_OMITTED_PROFILE_RECENT_TOKEN_REUSED");
                for(Map.Entry<Integer,String> hidden:census.hiddenLabels.entrySet()){
                    Recent other=label(hidden.getValue());
                    need(other.task==row.task?other.label.equals(row.label):!other.token.equals(row.token),
                            "PHYSICAL_OMITTED_PROFILE_HIDDEN_TOKEN_REUSED");
                }
                requireOmittedProfileActivityProcesses(row,activityRaw,windowRaw,census,hierarchy);
            }
            String[] task=hierarchy.tasks.get(row.task);
            need(task!=null&&row.token.equals(task[0])&&row.display==n(task[1])&&row.user==n(task[2])
                    &&row.root==row.task&&"-1".equals(task[3])&&row.affinity.equals(task[4])
                    &&(task[5].isEmpty()||component(task[5]).equals(row.base)),
                    "PHYSICAL_OMITTED_PERSONAL_TASK_JOIN");
            List<ProfileTargetForeground.Activity> expected=ProfileTargetForeground.activities(row);
            int count=0;
            for(Activity activity:hierarchy.activities.get(row.display))if(activity.task==row.task){
                // Recents enumerates bottom-to-top; Hist enumerates top-to-bottom.
                need(count<expected.size()&&expected.get(expected.size()-1-count).key().equals(activity.data()),
                        "PHYSICAL_OMITTED_PERSONAL_ACTIVITY_JOIN");count++;
            }
            need(count>0&&count==expected.size(),"PHYSICAL_OMITTED_PERSONAL_ACTIVITY_INCOMPLETE");
            rows.put(row.task,row);
        }
        if(rows.isEmpty())return;
        String text=checked(windowRaw,"WINDOW MANAGER DISPLAY CONTENTS (dumpsys window displays)");
        List<Matcher> heads=matches("^  Display: mDisplayId=([0-9]+)\\b[^\\r\\n]*$",text);
        for(int i=0;i<heads.size();i++){
            int display=n(heads.get(i).group(1));if(display!=0&&display!=1)continue;
            String body=text.substring(heads.get(i).end(),i+1<heads.size()?heads.get(i+1).start():text.length());
            String focus=one("^  mCurrentFocus=([^\\r\\n]+)$",body,"PHYSICAL_WINDOW_FOCUS_MISSING").group(1);
            String app=one("^  mFocusedApp=([^\\r\\n]+)$",body,"PHYSICAL_FOCUSED_APP_MISSING").group(1);
            Matcher activity=Pattern.compile("^ActivityRecord\\{([0-9a-f]+) u([0-9]+) ([A-Za-z0-9_.$]+/[A-Za-z0-9_.$]+) t([0-9]+)\\}$").matcher(app);
            RecentRecord selected=activity.matches()?rows.get(n(activity.group(4))):null;
            if(selected!=null){
                String key=activity.group(1)+"|"+activity.group(2)+"|"+component(activity.group(3))+"|"+activity.group(4);
                int count=0;for(ProfileTargetForeground.Activity row:ProfileTargetForeground.activities(selected))if(row.key().equals(key))count++;
                need(selected.display==display&&count==1,"PHYSICAL_OMITTED_PERSONAL_FOCUSED_APP_JOIN");
            }
            Matcher window=Pattern.compile("^Window\\{[0-9a-f]+ u([0-9]+) ([A-Za-z0-9_.$]+/[A-Za-z0-9_.$]+)\\}$").matcher(focus);
            if(window.matches()){
                String name=component(window.group(2));
                boolean personalPackage=false;
                for(RecentRecord row:rows.values())if(componentPackage(row.base).equals(componentPackage(name)))
                    personalPackage=true;
                if(personalPackage){
                    need(selected!=null&&n(window.group(1))==selected.user&&selected.display==display
                            &&component(activity.group(3)).equals(name),
                            "PHYSICAL_OMITTED_PERSONAL_FOCUSED_WINDOW_JOIN");
                }
            }
        }
    }
    private static RecentCensus recents(String raw,int targetUser){return recents(raw,targetUser,null);}
    private static RecentCensus recents(String raw,int targetUser,ProfileTaskPolicy.Recents.Observation parsed){
        return recents(raw,targetUser,parsed,null);
    }
    static RecentCensus inspectOwnedRecents(String raw,ProfileTaskPolicy.Recents.Observation parsed,OwnedPair owned){
        need(parsed!=null&&owned!=null,"PHYSICAL_OWNED_RECENT_PROOF_MISSING");
        RecentCensus result=recents(raw,0,parsed,owned,null,null,true);
        result.requireHistoryCandidatesDetached(owned.global.allIds);return result;
    }
    private static RecentCensus recents(String raw,int targetUser,ProfileTaskPolicy.Recents.Observation parsed,OwnedPair owned){
        return recents(raw,targetUser,parsed,owned,null);
    }
    static RecentCensus inspectRetainedRecents(String raw,ProfileTaskPolicy.Recents.Observation parsed,RetainedRecentIdentity retained){
        need(retained!=null,"PHYSICAL_RETAINED_RECENT_IDENTITY_MISSING");
        RecentCensus result=recents(raw,0,parsed,null,retained);retained.requireCensus(result);return result;
    }
    /** Original retained identity data only. The complete retained physical
     * read must cross-join candidates before its single-use result is claimed. */
    static RecentCensus inspectRetainedHistoryCandidates(String raw,ProfileTaskPolicy.Recents.Observation parsed,
            RetainedRecentIdentity retained){
        need(retained!=null,"PHYSICAL_RETAINED_RECENT_IDENTITY_MISSING");
        RecentCensus result=recents(raw,0,parsed,null,retained,null,true);retained.requireCensus(result);return result;
    }
    static RecentCensus inspectRetainedOwnedRecents(String raw,ProfileTaskPolicy.Recents.Observation parsed,
            OwnedPair owned,RetainedRecentIdentity retained){
        need(parsed!=null&&owned!=null&&retained!=null&&retained.preservesTargetHistory()
                &&owned.target.same(retained.target)&&owned.root.id==retained.root&&owned.leaf.id==retained.leaf
                &&owned.display==retained.display,"PHYSICAL_RETAINED_PRESERVED_OWNER_BINDING");
        RecentCensus result=recents(raw,0,parsed,owned,retained,null,true);
        result.requireHistoryCandidatesDetached(owned.global.allIds);
        retained.requireProtectedCensus(result,Long.MAX_VALUE);
        for(RecentRecord row:result.records.values())if(row.uid==retained.target.fullUid)
            need(row.task==owned.leaf.id||retained.preserved.contains(row.task),"PHYSICAL_RETAINED_UNEXPECTED_TARGET_ROW");
        return result;
    }
    static RecentCensus inspectCurrentDormantRecents(String raw,ProfileTaskPolicy.Recents.Observation parsed,PublicDormantRecentRead dormant){
        need(parsed!=null&&dormant!=null,"PHYSICAL_CURRENT_DORMANT_READ_MISSING");dormant.requireFresh();
        return recents(raw,0,parsed,dormant.pair,null,dormant,true);
    }
    static void requireCurrentOwnedRecent(RecentRecord row,OwnedPair owned){
        need(row!=null&&owned!=null,"PHYSICAL_CURRENT_OWNED_ROW_MISSING");
        owned.requireCurrentRow(row);
    }
    private static RecentCensus recents(String raw,int targetUser,ProfileTaskPolicy.Recents.Observation parsed,OwnedPair owned,RetainedRecentIdentity retained){
        return recents(raw,targetUser,parsed,owned,retained,null);
    }
    private static RecentCensus recents(String raw,int targetUser,ProfileTaskPolicy.Recents.Observation parsed,OwnedPair owned,RetainedRecentIdentity retained,PublicDormantRecentRead dormant){
        return recents(raw,targetUser,parsed,owned,retained,dormant,false);
    }
    private static RecentCensus recents(String raw,int targetUser,ProfileTaskPolicy.Recents.Observation parsed,OwnedPair owned,RetainedRecentIdentity retained,PublicDormantRecentRead dormant,boolean historyCandidates){
        return recents(raw,targetUser,parsed,owned,retained,dormant,historyCandidates,null);
    }
    static RecentCensus inspectOwnedDetachedRecents(String raw,ProfileTaskPolicy.Recents.Observation parsed,
            ProfileOwnedTask.DetachedRecentRead detached)throws Exception{
        need(detached!=null,"OWNED_RECENT_TYPED_READ_REQUIRED");
        detached.requireCurrent(detached.target,android.os.SystemClock.elapsedRealtime());
        RecentCensus result=recents(raw,0,parsed,null,null,null,true,detached);
        detached.requireCensus(result);return result;
    }
    static RecentCensus inspectContactsRecents(String raw,ProfileTaskPolicy.Recents.Observation parsed,ContactsReadOnlyGroup.Read read)throws Exception{
        need(parsed!=null&&read!=null,"CONTACTS_CURRENT_RECENT_READ_MISSING");read.fresh();
        RecentCensus value=recents(raw,0,parsed,null,null,null,true,null,read);
        value.requireHistoryCandidatesDetached(read.global.allIds);return value;
    }
    private static RecentCensus recents(String raw,int targetUser,ProfileTaskPolicy.Recents.Observation parsed,OwnedPair owned,
            RetainedRecentIdentity retained,PublicDormantRecentRead dormant,boolean historyCandidates,
            ProfileOwnedTask.DetachedRecentRead detached){
        return recents(raw,targetUser,parsed,owned,retained,dormant,historyCandidates,detached,null);
    }
    private static RecentCensus recents(String raw,int targetUser,ProfileTaskPolicy.Recents.Observation parsed,OwnedPair owned,
            RetainedRecentIdentity retained,PublicDormantRecentRead dormant,boolean historyCandidates,
            ProfileOwnedTask.DetachedRecentRead detached,ContactsReadOnlyGroup.Read contacts){
        need(contacts==null||targetUser==0&&parsed!=null&&owned==null&&retained==null&&dormant==null&&detached==null,
                "CONTACTS_RECENT_PARSER_DOMAIN");
        need(detached==null||owned==null&&retained==null&&dormant==null,"OWNED_RECENT_PARSER_CONTEXT_CONFLICT");
        String text=checked(raw,"ACTIVITY MANAGER RECENT TASKS (dumpsys activity recents)");
        // The same complete membership proof remains mandatory. Only the exact
        // current synchronous read can carry it into the richer projection.
        try{if(parsed==null)ProfileTaskPolicy.Recents.parse(text);else parsed.claim(text);}
        catch(Exception e){throw new IllegalArgumentException("PHYSICAL_RECENTS_MEMBERSHIP_INVALID",e);}
        String a="  Recent tasks:\n",b="  Visible recent tasks (most recent first):\n";
        int begin=text.indexOf(a),end=text.indexOf(b);boolean omitted=end<0;
        need(begin>=0&&begin==text.lastIndexOf(a)&&(omitted||end>begin&&end==text.lastIndexOf(b)),"PHYSICAL_RECENTS_SECTIONS_INCOMPLETE");
        if(omitted)need(text.endsWith("\n")&&!Pattern.compile("(?i)visible recent|recenttaskinfo").matcher(text).find(),
                "PHYSICAL_OMITTED_VISIBLE_PARTIAL_SECTION");
        String pre=text.substring(0,begin),internal=text.substring(begin+a.length(),omitted?text.length():end),visible=omitted?"":text.substring(end+b.length());
        int omittedControllers=0;
        String[] lines=pre.split("\n");need(lines.length==5||lines.length==6,"PHYSICAL_RECENTS_PREAMBLE_INVALID");
        need(lines[1].matches("mRecentsUid=[0-9]+")&&lines[2].matches("mRecentsComponent=ComponentInfo\\{[^{}\\r\\n]+\\}")
                &&lines[3].matches("mFreezeTaskListReordering=(true|false)")&&lines[4].matches("mFreezeTaskListReorderingPendingTimeout=(true|false)"),"PHYSICAL_RECENTS_PREAMBLE_INVALID");
        Map<Integer,Recent> rows=new LinkedHashMap<Integer,Recent>();StringBuilder out=new StringBuilder();List<RecentFact> facts=new ArrayList<RecentFact>();
        for(int i=1;i<5;i++){append(out,lines[i]);facts.add(new RecentFact(-1,lines[i]));}
        List<Matcher> heads=matches("^  \\* Recent #([0-9]+): (Task\\{[^{}\\r\\n]+\\})$",internal);
        need(!heads.isEmpty()&&internal.substring(0,heads.get(0).start()).trim().isEmpty(),"PHYSICAL_INTERNAL_RECENTS_MISSING");
        for(int i=0;i<heads.size();i++){
            Matcher h=heads.get(i);need(n(h.group(1))==i,"PHYSICAL_RECENTS_INDICES_INCOMPLETE");
            String body=internal.substring(h.end(),i+1<heads.size()?heads.get(i+1).start():internal.length());Recent r=label(h.group(2));r.rawBody=body;
            Matcher who=one("^    userId=([0-9]+) effectiveUid=([^ ]+) .*$",body,"PHYSICAL_RECENT_USER_MISSING");r.user=n(who.group(1));r.uid=uid(who.group(2));
            Matcher task=one("^    taskId=([0-9]+) rootTaskId=([0-9]+)$",body,"PHYSICAL_RECENT_ROOT_MISSING");
            need(n(task.group(1))==r.task&&r.uid/100000==r.user,"PHYSICAL_RECENT_IDENTITY_DISAGREES");r.root=n(task.group(2));
            r.activityRecords=one("^    Activities=(\\[[^\\r\\n]*\\])$",body,"PHYSICAL_RECENT_ACTIVITIES_MISSING").group(1);
            String activity=one("^    mActivityComponent=([^\\r\\n]+)$",body,"PHYSICAL_RECENT_COMPONENT_MISSING").group(1);
            r.activity="null".equals(activity)?"null":component(activity);
            r.display=n(one("^    lastDisplayId=(-?[0-9]+)[ \\t\\r\\n]*\\z",body,"PHYSICAL_RECENT_DISPLAY_MISSING").group(1));
            String[] in=intent(one("^    intent=(\\{[^\\r\\n]*\\}|null)$",body,"PHYSICAL_RECENT_INTENT_MISSING").group(1));r.base=in[0];r.flags=in[1];
            if(omitted&&omittedVisibleRow(r,body,owned,retained,dormant,historyCandidates,detached,contacts))need(++omittedControllers==1,"PHYSICAL_OMITTED_VISIBLE_MULTIPLE_CONTROLLERS");
            need(rows.put(r.task,r)==null,"PHYSICAL_RECENT_DUPLICATE");if(targetUser==0||r.user!=targetUser){
                String fact="internal|"+r.data();append(out,fact);facts.add(new RecentFact(r.task,fact));}
        }
        Set<Integer> seen=new HashSet<Integer>();heads=omitted?Collections.<Matcher>emptyList():visibleRecentHeaders(visible);
        need(omitted||!heads.isEmpty()&&visible.substring(0,heads.get(0).start()).trim().isEmpty(),"PHYSICAL_VISIBLE_RECENTS_MISSING");
        for(int i=0;i<heads.size();i++){
            Matcher h=heads.get(i);need(n(h.group(1))==i,"PHYSICAL_VISIBLE_INDICES_INCOMPLETE");
            String body=visible.substring(h.end(),i+1<heads.size()?heads.get(i+1).start():visible.length());
            Matcher identity=one("^    id=([0-9]+) userId=([0-9]+) hasTask=(true|false) lastActiveTime=[0-9]+$",body,"PHYSICAL_VISIBLE_IDENTITY_MISSING");
            int id=n(identity.group(1)),user=n(identity.group(2));Recent r=rows.get(id);need(r!=null&&seen.add(id)&&r.user==user,"PHYSICAL_VISIBLE_INTERNAL_MISMATCH");r.visible=true;r.hasTask="true".equals(identity.group(3));
            int display=n(one("^    lastDisplayId=(-?[0-9]+)[ \\t\\r\\n]*\\z",body,"PHYSICAL_VISIBLE_DISPLAY_MISSING").group(1));
            String excluded=one("^    isExcluded=(true|false) [^\\r\\n]*$",body,"PHYSICAL_VISIBLE_EXCLUSION_MISSING").group(1);
            String[] in=intent(one("^    baseIntent=(Intent \\{[^\\r\\n]*\\}|null)$",body,"PHYSICAL_VISIBLE_INTENT_MISSING").group(1));
            need(display==r.display&&in[0].equals(r.base)&&in[1].equals(r.flags),"PHYSICAL_VISIBLE_INTERNAL_MISMATCH");
            if(targetUser==0||user!=targetUser){String fact="visible|"+id+"|"+user+"|"+identity.group(3)+"|"+excluded+"|"+display+"|"+in[0]+"|"+in[1];
                append(out,fact);facts.add(new RecentFact(id,fact));}
        }
        Map<Integer,String> hiddenLabels=new LinkedHashMap<Integer,String>();
        if(lines.length==6){
            Matcher m=one("^mHiddenTasks=(\\[.*\\])$",lines[5],"PHYSICAL_HIDDEN_LIST_INVALID");String value=m.group(1);
            List<Matcher> hidden=matches("Task\\{[^{}\\r\\n]+\\}",value);String residual=value.replaceAll("Task\\{[^{}\\r\\n]+\\}","");
            need(residual.matches("\\[(?:, )*\\]"),"PHYSICAL_HIDDEN_LIST_INCOMPLETE");seen.clear();
            Set<String> tokens=new HashSet<String>();
            for(Matcher h:hidden){Recent item=label(h.group());Recent r=rows.get(item.task);
                need(seen.add(item.task)&&tokens.add(item.token),"PHYSICAL_HIDDEN_IDENTITY_DUPLICATE");
                if(r!=null)need(item.token.equals(r.token)&&item.affinity.equals(r.affinity),"PHYSICAL_HIDDEN_IDENTITY_MISMATCH");
                // AOSP mHiddenTasks may retain references absent from mTasks. Preserve the
                // complete observed label and sequence for every user, including unknown
                // ownership. No user, child count, task death or action authority is inferred.
                append(out,"hidden|"+h.group());facts.add(new RecentFact(item.task,"hidden|"+h.group()));
                hiddenLabels.put(item.task,h.group());
            }
        }
        return new RecentCensus(out.toString(),rows,hiddenLabels,facts,text);
    }
    /** Business recovery reads never mutate tasks or windows. Main-screen
     * presentation may change between independent dumps; each complete dump still
     * rejects target-profile/controller escape. Compare typed physical device
     * facts, not unrelated activity/focus/IME or recent-list presentation. */
    public static Map<Integer,String> captureBusinessRecovery(String activityRaw,String windowRaw,String recentRaw,
            Map<Integer,DisplayFacts> displays,ProfileInstallation target)throws Exception{
        return captureBusinessRecovery(activityRaw,windowRaw,recentRaw,displays,target,null);
    }
    static Map<Integer,String> captureBusinessRecovery(String activityRaw,String windowRaw,String recentRaw,
            Map<Integer,DisplayFacts> displays,ProfileInstallation target,RetainedLiveRecovery.Scope retained)throws Exception{
        return captureBusinessRecovery(activityRaw,windowRaw,recentRaw,displays,target,retained,null,-1);
    }
    static Map<Integer,String> captureBusinessRecovery(String activityRaw,String windowRaw,String recentRaw,
            Map<Integer,DisplayFacts> displays,ProfileInstallation target,RetainedLiveRecovery.Scope retained,
            PublicProfileRecentHistory.HistoryContext context,long now)throws Exception{
        return captureBusinessRecovery(activityRaw,windowRaw,recentRaw,displays,target,retained,context,now,null);
    }
    static Map<Integer,String> captureBusinessRecovery(String activityRaw,String windowRaw,String recentRaw,
            Map<Integer,DisplayFacts> displays,ProfileInstallation target,RetainedLiveRecovery.Scope retained,
            PublicProfileRecentHistory.HistoryContext context,long now,PublicProfileRecentHistory.Snapshot currentAbsence)throws Exception{
        need(currentAbsence==null||retained==null&&context==null,"PHYSICAL_RETIRED_CONTEXT_CONFLICT");
        if(retained!=null)retained.requireTarget(target);
        need(target!=null&&target.profile.userId==10&&displays!=null&&displays.size()==2
                &&displays.containsKey(0)&&displays.containsKey(1)&&displays.get(0).id==0&&displays.get(1).id==1
                &&!displays.get(0).uniqueId.equals(displays.get(1).uniqueId),"PHYSICAL_DISPLAY_CENSUS_INCOMPLETE");
        RetainedRecentIdentity current=retained==null?null:retained.recent;
        if(current!=null&&current.monotonicPreservedHistory()){
            need(context!=null,"PHYSICAL_CURRENT_RETAINED_CONTEXT_REQUIRED");current=context.currentRecent(recentRaw,current,now);
        }
        RecentCensus census=currentAbsence!=null?currentAbsence.physicalCensus(recentRaw,activityRaw,target)
                :current==null?inspectHistoryCandidates(recentRaw):inspectRetainedHistoryCandidates(recentRaw,null,current);
        PersonalMain personal=new PersonalMain(census);
        census=resolvePhysicalCensus(census,activityRaw);
        SelectedPhysical selected=new SelectedPhysical(target,census);
        Hierarchy hierarchy=activities(activityRaw,target.profile.userId,null,personal,selected);
        businessRecoveryWindows(windowRaw,displays,target.profile.userId,personal,selected);
        requireOmittedPersonalJoin(census,hierarchy,activityRaw,windowRaw,selected);
        if(current!=null&&current.preservesTargetHistory())current.preserved.requireNoAttached(hierarchy.tasks.keySet());
        Map<Integer,String> result=new LinkedHashMap<Integer,String>();
        for(int id:new int[]{0,1}){
            StringBuilder raw=new StringBuilder();append(raw,BUSINESS_RECOVERY_SCHEMA);
            append(raw,displays.get(id).data());result.put(id,ProfileIdentity.sha(raw.toString().getBytes(StandardCharsets.UTF_8)));
        }
        return Collections.unmodifiableMap(result);
    }
    /** The original strict physical projection, with a completed same-read
     * absence census. This does not substitute the business device-only hash. */
    static Map<Integer,String> captureCurrentAbsence(String activities,String windows,String recents,
            Map<Integer,DisplayFacts> displays,ProfileInstallation target,PublicProfileRecentHistory.Snapshot absence)throws Exception{
        need(absence!=null,"PHYSICAL_CURRENT_ABSENCE_REQUIRED");
        return capture(activities,windows,recents,displays,target.profile.userId,target,
                absence.physicalCensus(recents,activities,target));
    }
    /** Same-read bootstrap recovery audit. The supplied typed read has already
     * claimed the full recents carrier; this path never claims or parses it again. */
    static Map<Integer,String> captureBootstrapRecovery(String activityRaw,String windowRaw,String recentRaw,
            Map<Integer,DisplayFacts> displays,ProfileInstallation target,PublicProfileRecentHistory.RecoveryRead read,long now)throws Exception{
        need(read!=null&&target!=null&&target.profile.userId==10&&displays!=null&&displays.size()==2
                &&displays.containsKey(0)&&displays.containsKey(1)&&displays.get(0).id==0&&displays.get(1).id==1
                &&!displays.get(0).uniqueId.equals(displays.get(1).uniqueId),"PHYSICAL_DISPLAY_CENSUS_INCOMPLETE");
        RecentCensus census=read.physicalCensus(activityRaw,recentRaw,target,now);PersonalMain personal=new PersonalMain(census);
        census=resolvePhysicalCensus(census,activityRaw);
        SelectedPhysical selected=new SelectedPhysical(target,census);
        Hierarchy hierarchy=activities(activityRaw,target.profile.userId,null,personal,selected);
        businessRecoveryWindows(windowRaw,displays,target.profile.userId,personal,selected);
        requireOmittedPersonalJoin(census,hierarchy,activityRaw,windowRaw,selected);
        Map<Integer,String> result=new LinkedHashMap<Integer,String>();
        for(int id:new int[]{0,1}){
            StringBuilder raw=new StringBuilder();append(raw,BUSINESS_RECOVERY_SCHEMA);
            append(raw,displays.get(id).data());result.put(id,ProfileIdentity.sha(raw.toString().getBytes(StandardCharsets.UTF_8)));
        }
        return Collections.unmodifiableMap(result);
    }
    private static void businessRecoveryWindows(String raw,Map<Integer,DisplayFacts> displays,int targetUser,PersonalMain personal,SelectedPhysical selected){
        String text=checked(raw,"WINDOW MANAGER DISPLAY CONTENTS (dumpsys window displays)");
        List<Matcher> heads=matches("^  Display: mDisplayId=([0-9]+)\\b[^\\r\\n]*$",text);Set<Integer> seen=new HashSet<Integer>();
        Set<Integer> physical=new HashSet<Integer>();
        for(int i=0;i<heads.size();i++){
            Matcher h=heads.get(i);int display=n(h.group(1));need(seen.add(display),"PHYSICAL_WINDOW_DISPLAY_DUPLICATE");
            if(display!=0&&display!=1)continue;
            need(displays.containsKey(display),"PHYSICAL_DISPLAY_CENSUS_INCOMPLETE");physical.add(display);
            String body=text.substring(h.end(),i+1<heads.size()?heads.get(i+1).start():text.length());
            String focus=one("^  mCurrentFocus=([^\\r\\n]+)$",body,"PHYSICAL_WINDOW_FOCUS_MISSING").group(1);
            String app=one("^  mFocusedApp=([^\\r\\n]+)$",body,"PHYSICAL_FOCUSED_APP_MISSING").group(1);
            if(!"null".equals(focus)){
                Matcher w=one("^Window\\{([0-9a-f]+) u([0-9]+) ([^{}\\r\\n]+)\\}$",focus,"PHYSICAL_FOCUS_INVALID");
                need((n(w.group(2))!=targetUser||selected.window(display,n(w.group(2)),w.group(3)))
                        &&(n(w.group(2))!=0||!w.group(3).contains(CONTROLLER+"/")
                        ||personal.window(display,n(w.group(2)),component(w.group(3)))),"PHYSICAL_BACKGROUND_FOCUS_ESCAPED");
            }
            if(!"null".equals(app)){
                Matcher a=one("^ActivityRecord\\{([0-9a-f]+) u([0-9]+) ([A-Za-z0-9_.$]+/[A-Za-z0-9_.$]+) t([0-9]+)(?: f\\})?(?: isExiting)?\\}$",
                        app,"PHYSICAL_FOCUSED_ACTIVITY_INVALID");
                need((n(a.group(2))!=targetUser||selected.app(display,a.group(1),n(a.group(2)),a.group(3),n(a.group(4))))
                        &&(n(a.group(2))!=0||!component(a.group(3)).startsWith(CONTROLLER+"/")
                        ||personal.app(display,a.group(1),n(a.group(2)),component(a.group(3)),n(a.group(4)))),"PHYSICAL_BACKGROUND_ACTIVITY_ESCAPED");
            }
            for(String key:Arrays.asList("mInputMethodWindow","mImeInputTarget","mImeLayeringTarget","mImeControlTarget")){
                String value=optional("^  "+key+"=([^\\r\\n]+)$",body);
                need((!Pattern.compile("(?:^|[ {])u"+targetUser+"(?:[ }]|$)").matcher(value).find()||selected.ime(display,value))
                        &&(!value.contains(CONTROLLER+"/")||foreignControllerWindow(value,targetUser)
                        ||selected.ime(display,value)
                        ||personal.ime(display,value)),"PHYSICAL_BACKGROUND_IME_ESCAPED");
            }
        }
        need(physical.size()==2,"PHYSICAL_BOTH_FOCI_REQUIRED");
    }
    private static boolean foreignControllerWindow(String value,int targetUser){
        Matcher row=Pattern.compile("^(?:Window|ActivityRecord)\\{[0-9a-f]+ u([0-9]+) ([A-Za-z0-9_.$]+/[A-Za-z0-9_.$]+)(?: t[0-9]+)?\\}$").matcher(value);
        return row.matches()&&n(row.group(1))>0&&n(row.group(1))!=targetUser
                &&component(row.group(2)).startsWith(CONTROLLER+"/");
    }
    /** The ordinary physical parser stays strict. Only the current broker owner
     * may supply this in-memory validated pair for a single initialization read. */
    static Map<Integer,String> captureOwnedInitialization(String activities,String windows,String recent,
            Map<Integer,DisplayFacts> displays,ProfileInstallation target,PublicPermissionControllerUi.Observation controller,
            OwnedPair owned)throws Exception{
        need(owned!=null&&target!=null&&owned.target.same(target)&&owned.display>1,
                "PHYSICAL_INITIALIZATION_OWNED_PROOF_REQUIRED");
        try(ProfileTaskPolicy.Recents.Observation parsed=ProfileTaskPolicy.Recents.parseObservation(recent)){
            RecentCensus census=inspectOwnedRecents(recent,parsed,owned);
            Map<Integer,String> result=controller==null?capture(activities,windows,recent,displays,target.profile.userId,target,census)
                    :captureControllerInitialization(activities,windows,recent,displays,target.profile.userId,controller,target,census);
            // Foreign/unknown structure anywhere in the complete physical input
            // refuses above. No partial census escapes when this row differed.
            if(owned.hasRejectedGlobalRead()||!owned.rejectedChainFacts.isEmpty())
                throw new OwnedRecentChainReadChanged(owned,activities,windows,recent);
            return result;
        }
    }
    /** Current normal public read: complete current census, old dormant history,
     * and the original physical hierarchy/window joins share one bounded read. */
    static Map<Integer,String> captureCurrentHistory(String activities,String windows,String recent,
            Map<Integer,DisplayFacts> displays,ProfileInstallation target,PublicPermissionControllerUi.Observation controller,
            PublicDormantRecentRead current)throws Exception{
        return captureCurrentHistory(activities,windows,recent,displays,target,controller,current,false);
    }
    /** Only an actual live owned initialization may separate a fully proved
     * unrelated personal-task page change from the target's admission facts.
     * The strict audit/recovery entries and unknown joins remain unchanged. */
    static Map<Integer,String> captureCurrentInitializationPresentation(String activities,String windows,String recent,
            Map<Integer,DisplayFacts> displays,ProfileInstallation target,PublicPermissionControllerUi.Observation controller,
            PublicDormantRecentRead current)throws Exception{
        need(current!=null&&current.pair!=null&&current.pair.initializationChainProbe
                &&target!=null&&current.pair.target.same(target)&&current.pair.display>1,
                "PHYSICAL_INITIALIZATION_PRESENTATION_SCOPE");
        return captureCurrentHistory(activities,windows,recent,displays,target,controller,current,true);
    }
    private static Map<Integer,String> captureCurrentHistory(String activities,String windows,String recent,
            Map<Integer,DisplayFacts> displays,ProfileInstallation target,PublicPermissionControllerUi.Observation controller,
            PublicDormantRecentRead current,boolean observeKnownPhysicalPresentation)throws Exception{
        need(current!=null&&target!=null&&current.target.same(target),"PHYSICAL_CURRENT_HISTORY_READ_REQUIRED");
        RecentCensus census=current.claim(recent,target,current.live);
        // Reuse the complete original parsing logic for the same bytes, then
        // explicitly reject any old dormant ID attached in the actual dump.
        census=resolvePhysicalCensus(census,activities);
        PersonalMain personal=new PersonalMain(census);SelectedPhysical selected=new SelectedPhysical(target,census);
        Hierarchy hierarchy=activities(activities,target.profile.userId,controller,personal,selected);
        current.requirePhysicalHistoryAbsent(hierarchy.tasks.keySet());
        OwnedPair pair=current.pair;
        InitializationFocusProbe focus=pair!=null&&pair.initializationChainProbe&&!pair.hasRejectedGlobalRead()
                &&pair.rejectedChainFacts.isEmpty()?new InitializationFocusProbe(pair,census,observeKnownPhysicalPresentation):null;
        Map<Integer,String> result=controller==null?capture(activities,windows,recent,displays,target.profile.userId,target,census,focus)
                :captureControllerInitialization(activities,windows,recent,displays,target.profile.userId,controller,target,census,focus);
        if(pair!=null&&(pair.hasRejectedGlobalRead()||!pair.rejectedChainFacts.isEmpty()))
            throw new OwnedRecentChainReadChanged(pair,activities,windows,recent);
        current.requireFresh();
        if(focus!=null&&!focus.rejected.isEmpty()){
            if(focus.newPersonalTaskRead||!observeKnownPhysicalPresentation)
                throw new PhysicalFocusReadChanged(focus,activities,windows,recent);
            result=focus.presentationAudit(result);
            current.requireFresh();
        }
        return result;
    }
    /** Same-read retained cleanup projection. The complete original physical
     * hierarchy/window/parser guards still run. Only the currently proved live
     * leaf is excluded from the comparison, after its full row has been joined;
     * every unrelated row and hidden label stays in the projection. */
    static Map<Integer,String> captureRetainedCleanup(String activityRaw,String windowRaw,Map<Integer,DisplayFacts> displays,
            ProfileInstallation target,ProfileOwnedTask.RetainedPhysicalRead read,long now)throws Exception{
        need(read!=null&&target!=null&&target.profile.userId==10&&displays!=null&&displays.size()==2
                &&displays.containsKey(0)&&displays.containsKey(1)&&displays.get(0).id==0&&displays.get(1).id==1
                &&!displays.get(0).uniqueId.equals(displays.get(1).uniqueId),"PHYSICAL_DISPLAY_CENSUS_INCOMPLETE");
        String recentRaw=read.raw(target,now);OwnedPair owned=read.claim(target,now);
        RetainedRecentIdentity retained=read.protectedRecent(target,now);
        ProfileOwnedTask.DetachedRecentRead detached=read.detachedRecent(target,now);
        RecentCensus census;
        try(ProfileTaskPolicy.Recents.Observation parsed=ProfileTaskPolicy.Recents.parseObservation(recentRaw)){
            census=detached!=null?inspectOwnedDetachedRecents(recentRaw,parsed,detached)
                    :owned!=null&&retained!=null&&retained.preservesTargetHistory()?inspectRetainedOwnedRecents(recentRaw,parsed,owned,retained)
                    :owned!=null?inspectOwnedRecents(recentRaw,parsed,owned):retained!=null?
                    inspectRetainedHistoryCandidates(recentRaw,parsed,retained):recents(recentRaw,0,parsed,null,null,null,true);
        }
        census=read.currentForeign(census,target,now);
        String projection=census.projection;
        if(owned!=null){
            need(owned.target.same(target)&&owned.display>1&&!owned.initializationChainProbe
                    &&!owned.hasRejectedGlobalRead()&&owned.rejectedChainFacts.isEmpty(),"PHYSICAL_RETAINED_OWNED_PAIR_REQUIRED");
            RecentRecord leaf=census.records.get(owned.leaf.id);
            if(leaf!=null){
                owned.requireCurrentRow(leaf);
            }else need(!census.allIds.contains(owned.leaf.id),"PHYSICAL_RETAINED_UNRESOLVED_HIDDEN_LEAF");
            projection=census.historyExcept(Collections.singleton(owned.leaf.id));
        }
        census=resolvePhysicalCensus(census,activityRaw);
        PersonalMain personal=new PersonalMain(census);SelectedPhysical selected=new SelectedPhysical(target,census);
        Hierarchy hierarchy=activities(activityRaw,target.profile.userId,null,personal,selected);
        Map<Integer,String> focused=windows(windowRaw,hierarchy,displays,target.profile.userId,null,personal,selected);
        requireOmittedPersonalJoin(census,hierarchy,activityRaw,windowRaw,selected);
        if(detached!=null){detached.requireNoAttached(hierarchy.tasks.keySet());detached.physicalAudited();}
        if(retained!=null&&retained.preservesTargetHistory())retained.preserved.requireNoAttached(hierarchy.tasks.keySet());
        Map<Integer,String> result=new LinkedHashMap<Integer,String>();
        for(int id:new int[]{0,1}){StringBuilder raw=new StringBuilder();append(raw,SCHEMA);append(raw,displays.get(id).data());
            append(raw,hierarchy.rows.get(id).toString());append(raw,focused.get(id));append(raw,projection);
            result.put(id,ProfileIdentity.sha(raw.toString().getBytes(StandardCharsets.UTF_8)));}
        return Collections.unmodifiableMap(result);
    }
    public static Map<Integer,String> capture(String activities,String windows,String recents,Map<Integer,DisplayFacts> displays,int targetUser){
        return capture(activities,windows,recents,displays,targetUser,null);
    }
    public static Map<Integer,String> capture(String activities,String windows,String recents,Map<Integer,DisplayFacts> displays,ProfileInstallation target){
        need(target!=null&&target.profile.userId==10,"PHYSICAL_TARGET_SCOPE_REQUIRED");
        return capture(activities,windows,recents,displays,target.profile.userId,target);
    }
    private static Map<Integer,String> capture(String activities,String windows,String recents,Map<Integer,DisplayFacts> displays,int targetUser,ProfileInstallation target){
        return capture(activities,windows,recents,displays,targetUser,target,null);
    }
    private static Map<Integer,String> capture(String activities,String windows,String recents,Map<Integer,DisplayFacts> displays,
            int targetUser,ProfileInstallation target,RecentCensus reviewed){
        return capture(activities,windows,recents,displays,targetUser,target,reviewed,null);
    }
    private static Map<Integer,String> capture(String activities,String windows,String recents,Map<Integer,DisplayFacts> displays,
            int targetUser,ProfileInstallation target,RecentCensus reviewed,InitializationFocusProbe probe){
        need(targetUser>=0&&displays!=null&&displays.size()==2&&displays.containsKey(0)&&displays.containsKey(1)
                &&displays.get(0).id==0&&displays.get(1).id==1&&!displays.get(0).uniqueId.equals(displays.get(1).uniqueId),"PHYSICAL_DISPLAY_CENSUS_INCOMPLETE");
        RecentCensus census=reviewed==null?recents(recents,target==null?targetUser:0,null,null,null,null,true):reviewed;PersonalMain personal=new PersonalMain(census);
        census=resolvePhysicalCensus(census,activities);
        SelectedPhysical selected=target==null?null:new SelectedPhysical(target,census);
        Hierarchy hierarchy=activities(activities,targetUser,null,personal,selected);Map<Integer,String> focused=windows(windows,hierarchy,displays,targetUser,null,personal,selected,probe);
        requireOmittedPersonalJoin(census,hierarchy,activities,windows,selected);
        String recent=census.projection;Map<Integer,String> result=new LinkedHashMap<Integer,String>();
        for(int id:new int[]{0,1}){StringBuilder raw=new StringBuilder();append(raw,SCHEMA);append(raw,displays.get(id).data());
            append(raw,hierarchy.rows.get(id).toString());append(raw,focused.get(id));append(raw,recent);
            result.put(id,ProfileIdentity.sha(raw.toString().getBytes(StandardCharsets.UTF_8)));}
        return Collections.unmodifiableMap(result);
    }
    /** Permission initialization only: the exact actual Start-button owner stays
     * in the projection. This never suppresses an owned/background task or
     * changes strict capture(), which remains the recovery/diagnostic entry. */
    static Map<Integer,String> captureControllerInitialization(String activities,String windows,String recents,
            Map<Integer,DisplayFacts> displays,int targetUser,PublicPermissionControllerUi.Observation controller){
        return captureControllerInitialization(activities,windows,recents,displays,targetUser,controller,null);
    }
    static Map<Integer,String> captureControllerInitialization(String activities,String windows,String recents,
            Map<Integer,DisplayFacts> displays,ProfileInstallation target,PublicPermissionControllerUi.Observation controller){
        need(target!=null&&target.profile.userId==10,"PHYSICAL_TARGET_SCOPE_REQUIRED");
        return captureControllerInitialization(activities,windows,recents,displays,target.profile.userId,controller,target);
    }
    private static Map<Integer,String> captureControllerInitialization(String activities,String windows,String recents,
            Map<Integer,DisplayFacts> displays,int targetUser,PublicPermissionControllerUi.Observation controller,ProfileInstallation target){
        return captureControllerInitialization(activities,windows,recents,displays,targetUser,controller,target,null);
    }
    private static Map<Integer,String> captureControllerInitialization(String activities,String windows,String recents,
            Map<Integer,DisplayFacts> displays,int targetUser,PublicPermissionControllerUi.Observation controller,ProfileInstallation target,RecentCensus reviewed){
        return captureControllerInitialization(activities,windows,recents,displays,targetUser,controller,target,reviewed,null);
    }
    private static Map<Integer,String> captureControllerInitialization(String activities,String windows,String recents,
            Map<Integer,DisplayFacts> displays,int targetUser,PublicPermissionControllerUi.Observation controller,ProfileInstallation target,RecentCensus reviewed,
            InitializationFocusProbe probe){
        need(targetUser==10&&controller!=null&&displays!=null&&displays.size()==2&&displays.containsKey(0)&&displays.containsKey(1)
                &&displays.get(0).id==0&&displays.get(1).id==1&&!displays.get(0).uniqueId.equals(displays.get(1).uniqueId),
                "CONTROLLER_UI_PHYSICAL_CENSUS_INVALID");
        controller.requireValid();Map<String,Object> owner=controller.evidence();
        RecentCensus recentCensus=reviewed==null?recents(recents,target==null?targetUser:0,null,null,null,null,true):reviewed;PersonalMain personal=new PersonalMain(recentCensus);
        recentCensus=resolvePhysicalCensus(recentCensus,activities);
        SelectedPhysical selected=target==null?null:new SelectedPhysical(target,recentCensus);
        Hierarchy hierarchy=activities(activities,targetUser,controller,personal,selected);
        need(hierarchy.activities.containsKey(controller.display()),"CONTROLLER_UI_DISPLAY_NOT_IN_HIERARCHY");
        int matches=0;for(Activity row:hierarchy.activities.get(controller.display()))
            if(controller.activityRow(controller.display(),row.task,row.user,row.component))matches++;
        need(matches==1,"CONTROLLER_UI_ACTIVITY_NOT_UNIQUE");
        Map<Integer,String> focused=windows(windows,hierarchy,displays,targetUser,controller,personal,selected,probe);
        requireOmittedPersonalJoin(recentCensus,hierarchy,activities,windows,selected);
        RecentRecord source=recentCensus.records.get(controller.task());
        need(source!=null&&source.user==0&&source.uid==controller.uid()&&source.display==controller.display()
                &&source.root==controller.rootTask()&&controller.component().equals(source.base)
                &&controller.component().equals(source.activity),"CONTROLLER_UI_RECENT_IDENTITY_DISAGREES");
        String recent=recentCensus.projection;Map<Integer,String> result=new LinkedHashMap<Integer,String>();
        for(int id:new int[]{0,1}){StringBuilder raw=new StringBuilder();append(raw,"hepta.permission-controller-physical-audit.v1");
            append(raw,(String)owner.get("scope_sha256"));append(raw,(String)owner.get("locator_sha256"));append(raw,displays.get(id).data());
            append(raw,hierarchy.rows.get(id).toString());append(raw,focused.get(id));append(raw,recent);
            result.put(id,ProfileIdentity.sha(raw.toString().getBytes(StandardCharsets.UTF_8)));}
        return Collections.unmodifiableMap(result);
    }
}
