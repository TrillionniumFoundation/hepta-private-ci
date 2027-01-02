package org.trillionnium.hepta.background;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Paths;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.json.JSONObject;

/** HOST replay of immutable real dumps. Synthetic mutations are explicitly tests. */
public final class NullableFence035Replay {
    static String recent,am,wm,details;
    static int checks;
    static final JSONObject cases=new JSONObject();
    static String read(String p)throws Exception{return new String(Files.readAllBytes(Paths.get(p)),StandardCharsets.UTF_8);}
    static void need(boolean b,String s){if(!b)throw new AssertionError(s);}
    static PublicOwnGroupPhysicalFence.RecentCensus census(String a){
        return ProfileTaskFragments.resolve(PublicOwnGroupPhysicalFence.inspectHistoryCandidates(recent),a);
    }
    static PublicOwnGroupPhysicalFence.RecentRecord row(PublicOwnGroupPhysicalFence.RecentCensus c,int id){
        PublicOwnGroupPhysicalFence.RecentRecord r=c.records.get(id);need(r!=null,"fixture task absent");return r;
    }
    static void invoke(String a,String w,int id)throws Exception{
        PublicOwnGroupPhysicalFence.RecentCensus c=census(a);
        Method method=null;
        for(Method m:PublicOwnGroupPhysicalFence.class.getDeclaredMethods())
            if(m.getName().equals("requireOmittedProfileActivityProcesses")){need(method==null,"duplicate method");method=m;}
        need(method!=null,"method absent");method.setAccessible(true);
        try{method.invoke(null,row(c,id),a,w,c,null);}
        catch(InvocationTargetException e){
            Throwable cause=e.getCause();if(cause instanceof Exception)throw (Exception)cause;
            if(cause instanceof Error)throw (Error)cause;throw e;
        }
    }
    static String[] child(String a){
        Matcher m=Pattern.compile("(?m)^( +)\\* Hist +#[0-9]+: ActivityRecord\\{56720076 u10 com\\.zui\\.browser/[^\\r\\n]+ t1328\\}$").matcher(a);
        need(m.find(),"fixture child absent");int start=m.end();String indent=m.group(1)+"  ";
        need(!m.find(),"fixture child duplicate");
        Matcher end=Pattern.compile("(?m)^(?:Display #[^\\r\\n]+| +\\* (?:Task\\{[^\\r\\n]+|TaskFragment[^\\r\\n]+|Hist +#[0-9]+:[^\\r\\n]+))$").matcher(a);
        need(end.find(start),"fixture child end absent");return new String[]{indent,a.substring(start,end.start()),""+start,""+end.start()};
    }
    static String childChange(String original,String from,String to){
        String[] c=child(original);need(c[1].contains(from)&&c[1].indexOf(from)==c[1].lastIndexOf(from),"mutation target ambiguous");
        return original.substring(0,Integer.parseInt(c[2]))+c[1].replace(from,to)+original.substring(Integer.parseInt(c[3]));
    }
    static String replaceOne(String text,String from,String to){
        need(text.contains(from)&&text.indexOf(from)==text.lastIndexOf(from),"mutation target ambiguous");
        return text.replace(from,to);
    }
    static void pass(String label,String a,String w,int id)throws Exception{
        invoke(a,w,id);checks++;cases.put(label,"accepted");
    }
    static void reject(String label,String a,String w)throws Exception{
        try{invoke(a,w,1328);throw new AssertionError(label+" unexpectedly accepted");}
        catch(IllegalArgumentException expected){
            need(expected.getMessage()!=null&&expected.getMessage().startsWith("PHYSICAL_"),"unexpected refusal family");
            cases.put(label,expected.getMessage());checks++;
        }
    }
    static void witness()throws Exception{
        PublicOwnGroupPhysicalFence.RecentCensus c=census(am);PublicOwnGroupPhysicalFence.RecentRecord r=row(c,1328);
        Map<String,ProfileTargetForeground.Activity> expected=new LinkedHashMap<String,ProfileTargetForeground.Activity>();
        for(ProfileTargetForeground.Activity a:ProfileTargetForeground.activities(r))expected.put(a.token,a);
        String[] body=child(am);
        PublicForeignNullableActivity o=PublicForeignNullableActivity.observe(r,expected.get("56720076"),expected,
                "com.zui.browser",new String[]{"e21d5c5","11147","com.zui.browser"},am,wm,body[1],body[0]);
        need(o.userId==10&&o.fullUid==1010151&&o.taskId==1328&&o.displayId==0,"typed foreign identity");
        need(o.taskPresent&&o.activityPresent&&o.childProcessRecord==null&&o.clientVisible,"typed null process/current visibility");
        need(o.parentProcessRecord.equals("ProcessRecord{e21d5c5 11147:com.zui.browser/u10a151}"),"separate parent process");
        need(!o.provesResourceAbsence&&!o.grantsActionAuthority,"no authority promotion");
        need(o.snapshotReferences.size()==1,"actual snapshot diagnostic retained");
        PublicForeignNullableActivity.SnapshotReference s=o.snapshotReferences.get(0);
        need(s.referencePresent&&!s.allocationStateKnown&&!s.visibilityKnown&&s.displayId==0&&s.taskId==1328,
                "surface state must remain unknown");
        cases.put("typed_witness","present foreign task/child; null child process; separate parent; clientVisible=true; present snapshot reference with unknown allocation/visibility");
        checks++;
    }
    public static void main(String[] args)throws Exception{
        recent=read(args[1]);am=read(args[2]);wm=read(args[3]);details=read(args[4]);
        need(details.startsWith("WINDOW MANAGER WINDOWS"),"complete window details fixture");
        if(args[0].equals("baseline")){
            try{invoke(am,wm,1328);throw new AssertionError("baseline did not reproduce");}
            catch(IllegalArgumentException expected){
                need("PHYSICAL_OMITTED_PROFILE_PROCESS_MISSING".equals(expected.getMessage()),"wrong baseline refusal");
                cases.put("actual034",expected.getMessage());checks++;
            }
        }else{
            pass("actual_browser_nullable",am,wm,1328);
            pass("existing_fragment_foreign",am,wm,1327);witness();
            String[][] changes={
                {"wrong_user","userId=10","userId=0"},
                {"wrong_data_dir","dataDir=/data/user/10/com.zui.browser","dataDir=/data/user/0/com.zui.browser"},
                {"wrong_affinity","taskAffinity=1010151:com.zui.browser","taskAffinity=1010152:com.zui.browser"},
                {"root_relabel","rootOfTask=false","rootOfTask=true"},
                {"resumed","state=INITIALIZING","state=RESUMED"},
                {"finishing","finishing=false","finishing=true"},
                {"launch_count","launchCount=0","launchCount=1"},
                {"last_launch","lastLaunchTime=0","lastLaunchTime=1"},
                {"child_window","windows=[]","windows=[Window{bada u10 com.zui.browser/.BrowserActivity}]"},
                {"visible","mVisible=false","mVisible=true"},
                {"reported_visible","reportedVisible=false","reportedVisible=true"},
                {"client_visible_coerced","mClientVisible=true","mClientVisible=false"},
                {"process_missing","app=null","app_missing=null"},
                {"process_duplicate","app=null","app=null\n"+child(am)[0]+"app=null"},
                {"starting_child","app=null","app=null\n"+child(am)[0]+"mStartingWindow=Window{bada u10 Splash Screen com.zui.browser}"},
                {"wrong_process_user","app=null","app=ProcessRecord{e21d5c5 11147:com.zui.browser/u0a151}"}
            };
            for(String[] x:changes)reject("synthetic_"+x[0],childChange(am,x[1],x[2]),wm);
            String task="* Task{84909d1 #1328";
            int begin=wm.indexOf(task);need(begin>=0,"WM task missing");int end=wm.indexOf('\n',begin);
            String line=wm.substring(begin,end);
            reject("synthetic_wm_task_visible",am,replaceOne(wm,line,line.replace("visible=false","visible=true")));
            reject("synthetic_wm_task_user",am,replaceOne(wm,line,line.replace("U=10","U=0")));
            reject("synthetic_child_focus_reuse",am,wm+"\n  mCurrentFocusActivity=ActivityRecord{56720076 u10 com.zui.browser/.BrowserActivity t1328}\n");
            String snap="Surface(name=SnapshotStartingWindow for taskId=1328)/@0x99f2efc create at 01-02 10:19:26.511";
            reject("synthetic_snapshot_mismatch",am,replaceOne(wm,snap,snap.replace("0x99f2efc","0x99f2efd")));
            reject("synthetic_snapshot_duplicate",am,replaceOne(wm,snap,snap+"\n    "+snap));
            reject("synthetic_unbound_splash",am,wm+"\n  mCurrentFocus=Window{bada u10 Splash Screen com.zui.browser}\n");
            reject("synthetic_snapshot_outside_section",am,replaceOne(wm,"    "+snap,"  OtherSection:\n    "+snap));
            pass("synthetic_irrelevant_uri_starting_text",childChange(am,"app=null",
                    "app=null\n"+child(am)[0]+"hostReplayUri=https://fixture.invalid/starting"),wm,1328);
            // Synthetic fixture only, never a repair of the real nullable record.
            pass("synthetic_existing_nonnull_process_branch",childChange(am,"app=null",
                    "app=ProcessRecord{e21d5c5 11147:com.zui.browser/u10a151}"),wm,1328);
        }
        JSONObject result=new JSONObject();result.put("schema","hepta.nullable-fence035-host-replay.v1");
        result.put("mode",args[0]);result.put("passed",true);result.put("checks",checks);result.put("cases",cases);
        result.put("phone_calls",0);result.put("raw_private_uri_printed",false);
        System.out.println(result.toString());
    }
}
