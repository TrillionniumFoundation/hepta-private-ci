package org.trillionnium.hepta.background;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** Foreign records remain present. The child's ProcessRecord remains null.
 * Parent process identity is separate. Snapshot entries remain present diagnostic
 * references; neither their allocation nor visibility is inferred. The enclosing
 * complete WindowState/UID, target, AM and WM fences remain mandatory. */
final class PublicForeignNullableActivity {
    final int userId,fullUid,displayId,taskId;
    final String taskToken,activityToken,component,parentProcessRecord;
    final String childProcessRecord=null;
    final boolean taskPresent=true,activityPresent=true,activityWindowListEmpty=true,clientVisible=true;
    final boolean visibleRequested=false,visible=false,reportedVisible=false,reportedDrawn=false;
    final boolean provesResourceAbsence=false,grantsActionAuthority=false;
    final List<SnapshotReference> snapshotReferences;
    final List<PersonalWindow> personalWindows;
    static final class SnapshotReference {
        final int displayId,taskId;final String observedLine;
        final boolean referencePresent=true,allocationStateKnown=false,visibilityKnown=false;
        SnapshotReference(int display,int task,String line){displayId=display;taskId=task;observedLine=line;}
    }
    static final class PersonalWindow {
        final int display;final String component;
        PersonalWindow(int display,String component){this.display=display;this.component=component;}
    }
    private PublicForeignNullableActivity(PublicOwnGroupPhysicalFence.RecentRecord row,
            ProfileTargetForeground.Activity child,String parent,List<SnapshotReference> refs,List<PersonalWindow> personal){
        userId=row.user;fullUid=row.uid;displayId=row.display;taskId=row.task;taskToken=row.token;
        activityToken=child.token;component=child.component;parentProcessRecord=parent;
        snapshotReferences=Collections.unmodifiableList(refs);personalWindows=Collections.unmodifiableList(personal);
    }
    static PublicForeignNullableActivity observe(PublicOwnGroupPhysicalFence.RecentRecord row,
            ProfileTargetForeground.Activity child,Map<String,ProfileTargetForeground.Activity> expected,
            String declaredProcess,String[] recordedRoot,String activityRaw,String windowRaw,String body,String indent){
        String pkg=packageOf(row.base);
        need(row.user==10&&(row.display==0||row.display==1)&&row.uid/100000==row.user
                &&row.uid%100000>=10000&&row.uid%100000<90000&&row.root==row.task
                &&row.affinity.equals(row.uid+":"+pkg)&&!pkg.equals("org.trillionnium.hepta.local")
                &&recordedRoot!=null&&recordedRoot.length==3&&expected.size()>=2,"PHYSICAL_NULLABLE_PROFILE_SCOPE");
        need(child.task==row.task&&child.user==row.user&&expected.get(child.token)==child
                &&packageOf(child.component).equals(pkg)
                &&(declaredProcess.equals(pkg)||declaredProcess.startsWith(pkg+":")),"PHYSICAL_NULLABLE_PROFILE_CHILD_IDENTITY");
        ProfileTargetForeground.Activity root=expected.values().iterator().next();
        need(!root.token.equals(child.token)&&root.task==row.task&&root.user==row.user
                &&packageOf(root.component).equals(pkg),"PHYSICAL_NULLABLE_PROFILE_ROOT_IDENTITY");
        int sameComponent=0;for(ProfileTargetForeground.Activity item:expected.values())
            if(item.component.equals(child.component))sameComponent++;
        need(sameComponent==1,"PHYSICAL_NULLABLE_PROFILE_COMPONENT_AMBIGUOUS");
        String q=Pattern.quote(indent);
        one("^"+q+"app=null$",body,"PHYSICAL_NULLABLE_PROFILE_PROCESS_NOT_NULL");
        one("^"+q+"rootOfTask=false task="+Pattern.quote(row.label)+"$",body,"PHYSICAL_NULLABLE_PROFILE_PARENT");
        one("^"+q+"taskAffinity="+Pattern.quote(row.affinity)+"$",body,"PHYSICAL_NULLABLE_PROFILE_AFFINITY");
        one("^"+q+"dataDir="+Pattern.quote("/data/user/"+row.user+"/"+pkg)+"$",body,"PHYSICAL_NULLABLE_PROFILE_DATA_DIR");
        need(componentOf(one("^"+q+"mActivityComponent=([^\\r\\n]+)$",body,
                "PHYSICAL_NULLABLE_PROFILE_COMPONENT").group(1)).equals(child.component),"PHYSICAL_NULLABLE_PROFILE_COMPONENT");
        Matcher caller=one("^"+q+"launchedFromUid=([0-9]+) launchedFromPackage=[A-Za-z0-9_.$]+ launchedFromFeature=[^ \\r\\n]+ userId=([0-9]+)$",
                body,"PHYSICAL_NULLABLE_PROFILE_USER");
        need(number(caller.group(1))>=0&&number(caller.group(2))==row.user,"PHYSICAL_NULLABLE_PROFILE_USER");
        one("^"+q+"state=INITIALIZING delayedResume=false finishing=false$",body,"PHYSICAL_NULLABLE_PROFILE_STATE");
        one("^"+q+"launchFailed=false launchCount=0 lastLaunchTime=0$",body,"PHYSICAL_NULLABLE_PROFILE_LAUNCH_RECORD");
        one("^"+q+"mHaveState=true mIcicle=null$",body,"PHYSICAL_NULLABLE_PROFILE_SAVED_STATE");
        one("^"+q+"keysPaused=false inHistory=true idle=false$",body,"PHYSICAL_NULLABLE_PROFILE_HISTORY");
        one("^"+q+"windows=\\[\\]$",body,"PHYSICAL_NULLABLE_PROFILE_ACTIVITY_WINDOWS");
        one("^"+q+"mVisibleRequested=false mVisible=false mClientVisible=true reportedDrawn=false reportedVisible=false$",
                body,"PHYSICAL_NULLABLE_PROFILE_VISIBILITY");
        need(!Pattern.compile("^"+q+"[A-Za-z0-9_]*starting[A-Za-z0-9_]*[=: ]",
                Pattern.MULTILINE|Pattern.CASE_INSENSITIVE).matcher(body).find(),
                "PHYSICAL_NULLABLE_PROFILE_ACTIVITY_STARTING_RECORD");
        String activities=checked(activityRaw,"ACTIVITY MANAGER ACTIVITIES (dumpsys activity activities)");
        String end="\nActivityTaskSupervisor state:\n";
        need(activities.indexOf(end)>=0&&activities.indexOf(end)==activities.lastIndexOf(end),"PHYSICAL_NULLABLE_PROFILE_AM_END");
        String top=activities.substring(0,activities.indexOf(end));taskHeader(row,top,expected.size(),false);
        String[] parent=activityBody(top,root);String pq=Pattern.quote(parent[0]);
        one("^"+pq+"rootOfTask=true task="+Pattern.quote(row.label)+"$",parent[1],"PHYSICAL_NULLABLE_PROFILE_CURRENT_ROOT");
        one("^"+pq+"taskAffinity="+Pattern.quote(row.affinity)+"$",parent[1],"PHYSICAL_NULLABLE_PROFILE_CURRENT_ROOT_AFFINITY");
        one("^"+pq+"dataDir="+Pattern.quote("/data/user/"+row.user+"/"+pkg)+"$",parent[1],"PHYSICAL_NULLABLE_PROFILE_CURRENT_ROOT_DATA");
        Matcher proc=one("^"+pq+"app=(ProcessRecord\\{([0-9a-f]+) ([0-9]+):([A-Za-z0-9_.$]+(?::[A-Za-z0-9_.$]+)?)/([^ }\\r\\n]+)\\})$",
                parent[1],"PHYSICAL_NULLABLE_PROFILE_CURRENT_ROOT_PROCESS");
        String conventional="u"+row.user+"a"+(row.uid%100000-10000);
        need(proc.group(2).equals(recordedRoot[0])&&proc.group(3).equals(recordedRoot[1])
                &&proc.group(4).equals(recordedRoot[2])&&number(proc.group(3))>0
                &&(proc.group(5).equals(conventional)||proc.group(5).equals(Integer.toString(row.uid))),
                "PHYSICAL_NULLABLE_PROFILE_CURRENT_ROOT_PROCESS");

        String windows=checked(windowRaw,"WINDOW MANAGER DISPLAY CONTENTS (dumpsys window displays)");
        taskHeader(row,windows,expected.size(),true);
        List<Matcher> childRefs=matches("ActivityRecord\\{"+Pattern.quote(child.token)+" ([^{}\\r\\n]+)\\}",windows);
        need(childRefs.size()==1,"PHYSICAL_NULLABLE_PROFILE_WINDOW_TOKEN_REUSED");
        Matcher childRef=one("^u([0-9]+) ([A-Za-z0-9_.$]+/[A-Za-z0-9_.$]+) t([0-9]+)$",
                childRefs.get(0).group(1),"PHYSICAL_NULLABLE_PROFILE_WINDOW_CHILD");
        need(number(childRef.group(1))==row.user&&number(childRef.group(3))==row.task
                &&componentOf(childRef.group(2)).equals(child.component),"PHYSICAL_NULLABLE_PROFILE_WINDOW_CHILD");
        List<PersonalWindow> personal=new ArrayList<PersonalWindow>();
        for(Matcher window:matches("Window\\{([^{}\\r\\n]*)\\}",windows)){
            String value=window.group(1);
            need(!(value.contains("Splash Screen "+pkg)||value.contains("SnapshotStartingWindow for taskId="+row.task)),
                    "PHYSICAL_NULLABLE_PROFILE_UNBOUND_STARTING_WINDOW");
            Matcher id=Pattern.compile("^([0-9a-f]+) u([0-9]+) ([A-Za-z0-9_.$]+/[A-Za-z0-9_.$]+)$").matcher(value);
            if(!id.matches()){
                need(!value.contains(pkg+"/"),"PHYSICAL_NULLABLE_PROFILE_WINDOW_IDENTITY");continue;
            }
            if(!componentOf(id.group(3)).equals(child.component))continue;
            need(number(id.group(2))==0,"PHYSICAL_NULLABLE_PROFILE_CHILD_WINDOW_PRESENT");
            int display=displayAt(windows,window.start(),true);
            need(display==0||display==1,"PHYSICAL_NULLABLE_PROFILE_PERSONAL_WINDOW_DISPLAY");
            personal.add(new PersonalWindow(display,child.component));
        }
        List<String> amRefs=snapshots(activities,row,pkg),wmRefs=snapshots(windows,row,pkg);
        need(amRefs.equals(wmRefs),"PHYSICAL_NULLABLE_PROFILE_SNAPSHOT_REFERENCES_CHANGED");
        List<SnapshotReference> refs=new ArrayList<SnapshotReference>();
        for(String line:wmRefs)refs.add(new SnapshotReference(row.display,row.task,line));
        return new PublicForeignNullableActivity(row,child,proc.group(1),refs,personal);
    }
    private static List<String> snapshots(String text,PublicOwnGroupPhysicalFence.RecentRecord row,String pkg){
        List<String> out=new ArrayList<String>();
        for(Matcher line:matches("^ +Surface\\(name=[^\\r\\n]+$",text)){
            String raw=line.group();
            need(!raw.contains("Splash Screen "+pkg+")"),"PHYSICAL_NULLABLE_PROFILE_UNBOUND_SPLASH_REFERENCE");
            Matcher ref=Pattern.compile("^    Surface\\(name=SnapshotStartingWindow for taskId=([0-9]+)\\)/@0x([0-9a-f]+) create at [0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}:[0-9]{2}\\.[0-9]{3}$").matcher(raw);
            if(!ref.matches()){
                need(!raw.contains("SnapshotStartingWindow for taskId="+row.task+")"),"PHYSICAL_NULLABLE_PROFILE_SNAPSHOT_REFERENCE_FORMAT");continue;
            }
            if(number(ref.group(1))!=row.task)continue;
            int display=displayAt(text,line.start(),true);
            need(display==row.display,"PHYSICAL_NULLABLE_PROFILE_SNAPSHOT_DISPLAY");
            int marker=text.lastIndexOf("\n  mStartingWindowSurface:\n",line.start());
            need(marker>=0&&displayAt(text,marker,true)==display,"PHYSICAL_NULLABLE_PROFILE_SNAPSHOT_SECTION");
            String prefix=text.substring(marker+"\n  mStartingWindowSurface:\n".length(),line.start());
            for(String prior:prefix.split("\n",-1))if(!prior.isEmpty())
                need(prior.matches("    Surface\\(name=[^\\r\\n]+\\)/@0x[0-9a-f]+ create at [0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}:[0-9]{2}\\.[0-9]{3}"),
                        "PHYSICAL_NULLABLE_PROFILE_SNAPSHOT_SECTION");
            // Keep the reference itself. Do not claim a native allocation UID,
            // current visibility, surface absence, or a historical-only role.
            need(out.isEmpty(),"PHYSICAL_NULLABLE_PROFILE_SNAPSHOT_REFERENCE_DUPLICATE");out.add(raw);
        }return out;
    }
    private static void taskHeader(PublicOwnGroupPhysicalFence.RecentRecord row,String text,int count,boolean windows){
        Matcher h=one("^( +)\\* Task\\{([0-9a-f]+) #"+row.task+" ([^{}\\r\\n]+)\\}$",text,"PHYSICAL_NULLABLE_PROFILE_TASK_HEADER");
        String value=h.group(3);
        need(h.group(2).equals(row.token)&&field(value,"type").equals("standard")&&field(value,"A").equals(row.affinity)
                &&number(field(value,"U"))==row.user&&number(field(value,"sz"))==count
                &&field(value,"visible").equals("false")&&field(value,"visibleRequested").equals("false")
                &&displayAt(text,h.start(),windows)==row.display,"PHYSICAL_NULLABLE_PROFILE_TASK_IDENTITY");
    }
    private static String field(String text,String name){
        return one("(?:^| )"+Pattern.quote(name)+"=([^ ]+)(?= |$)",text,"PHYSICAL_NULLABLE_PROFILE_TASK_FIELD").group(1);
    }
    private static String[] activityBody(String text,ProfileTargetForeground.Activity expected){
        List<Matcher> heads=matches("^(?:Display #[^\\r\\n]+| +\\* (?:Task\\{[^\\r\\n]+|TaskFragment[^\\r\\n]+|Hist +#[0-9]+:[^\\r\\n]+))$",text);
        String[] result=null;
        for(int i=0;i<heads.size();i++){
            Matcher h=heads.get(i),a=Pattern.compile("^( +)\\* Hist +#[0-9]+: ActivityRecord\\{([0-9a-f]+) u([0-9]+) ([A-Za-z0-9_.$]+/[A-Za-z0-9_.$]+) t([0-9]+)\\}$").matcher(h.group());
            if(!a.matches()||!a.group(2).equals(expected.token))continue;
            need(result==null&&number(a.group(3))==expected.user&&number(a.group(5))==expected.task
                    &&componentOf(a.group(4)).equals(expected.component),"PHYSICAL_NULLABLE_PROFILE_ROOT_RECORD");
            result=new String[]{a.group(1)+"  ",text.substring(h.end(),i+1<heads.size()?heads.get(i+1).start():text.length())};
        }
        need(result!=null,"PHYSICAL_NULLABLE_PROFILE_ROOT_RECORD_MISSING");return result;
    }
    private static int displayAt(String text,int offset,boolean windows){
        String expression=windows?"^  Display: mDisplayId=([0-9]+)\\b[^\\r\\n]*$":"^Display #([0-9]+)\\b[^\\r\\n]*$";
        int result=-1;for(Matcher m:matches(expression,text))if(m.start()<offset)result=number(m.group(1));return result;
    }
    private static String checked(String text,String header){
        need(text!=null&&text.length()>header.length()&&text.length()<=8388608&&text.startsWith(header+"\n")
                &&text.indexOf('\0')<0&&text.indexOf('\r')<0,"PHYSICAL_NULLABLE_PROFILE_COMPLETE_INPUT");return text;
    }
    private static String packageOf(String value){int slash=value.indexOf('/');need(slash>0,"PHYSICAL_NULLABLE_PROFILE_COMPONENT");return value.substring(0,slash);}
    private static String componentOf(String value){
        String pkg=packageOf(value),cls=value.substring(value.indexOf('/')+1);
        need(pkg.matches("[A-Za-z_][A-Za-z0-9_]*(?:\\.[A-Za-z_][A-Za-z0-9_]*)+")&&cls.matches("[A-Za-z0-9_.$]+"),
                "PHYSICAL_NULLABLE_PROFILE_COMPONENT");return pkg+"/"+(cls.startsWith(".")?pkg+cls:cls);
    }
    private static int number(String value){
        need(value!=null&&value.matches("[0-9]{1,10}"),"PHYSICAL_NULLABLE_PROFILE_INTEGER");
        long n=Long.parseLong(value);need(n<=Integer.MAX_VALUE,"PHYSICAL_NULLABLE_PROFILE_INTEGER");return (int)n;
    }
    private static List<Matcher> matches(String expression,String value){
        List<Matcher> out=new ArrayList<Matcher>();Pattern compiled=Pattern.compile(expression,Pattern.MULTILINE);Matcher scanner=compiled.matcher(value);
        while(scanner.find()){Matcher copy=compiled.matcher(value);
            need(copy.find(scanner.start()),"PHYSICAL_NULLABLE_PROFILE_MATCH");out.add(copy);}return out;
    }
    private static Matcher one(String expression,String value,String code){
        List<Matcher> all=matches(expression,value);need(all.size()==1,code);return all.get(0);
    }
    private static void need(boolean value,String code){if(!value)throw new IllegalArgumentException(code);}
}
