package org.trillionnium.hepta.background;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeSet;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** Complete WM observation for already identified foreign, noninteractive task
 * containers. This class obtains no services and grants no input, removal,
 * launch, or ownership capability. The caller must join fresh DM/ATM/Binder
 * facts and exclude its own identities. Serialized evidence is not authority.
 */
public final class PublicRetiredForeignWindows {
    private PublicRetiredForeignWindows() {}
    private static final int MAX_BYTES=2*1024*1024,MAX_DISPLAYS=256,MAX_WINDOWS=2048;
    private static final String DH="WINDOW MANAGER DISPLAY CONTENTS (dumpsys window displays)";
    private static final String WH="WINDOW MANAGER WINDOWS (dumpsys window windows)";
    private static final Pattern DISPLAY=Pattern.compile("^  Display: mDisplayId=(\\d+)(?: \\(organized\\))?$",Pattern.MULTILINE);
    private static final Pattern WINDOW=Pattern.compile("^  Window #(\\d+) Window\\{([0-9a-f]+) u(\\d+) ([^\\r\\n}]+)\\}:$",Pattern.MULTILINE);
    private static final String HIDING="  Hiding System Alert Windows:";
    private static final Pattern HIDING_WINDOW=Pattern.compile("^  #(\\d+) Window\\{([0-9a-f]+) u(\\d+) ([^\\r\\n}]+)\\}:$",Pattern.MULTILINE);
    private static final Pattern TASK=Pattern.compile("^\\* Task\\{([0-9a-f]+) #(\\d+) ([^\\r\\n]+)\\}$");
    private static final Pattern FRAGMENT=Pattern.compile("^\\* TaskFragment\\{([0-9a-f]+) mode=([^ ]+) organizerUid=(\\d+) organizerProc=([^ }]+)\\}$");
    private static final Pattern WINDOW_REF=Pattern.compile("^Window\\{([0-9a-f]+) u(\\d+) ([^\\r\\n}]+)\\}$");
    private static final Pattern REMOTE_IME_CONTROL_REF=Pattern.compile(
            "^com\\.android\\.server\\.wm\\.DisplayContent\\$RemoteInsetsControlTarget@(?:0|[1-9a-f][0-9a-f]{0,7})$");

    public static final class Observation {
        public final String identity;
        private final Map<String,Object> facts;
        private final Map<Integer,DisplayRow> completeDisplays;
        private final Windows completeWindows;
        private Observation(Map<String,Object> identityFacts,Map<String,Object> evidence,
                Map<Integer,DisplayRow> displays,Windows windows) throws Exception {
            identity=sha(canonical(identityFacts));
            evidence.put("identity_sha256",identity);
            facts=map(evidence);completeDisplays=Collections.unmodifiableMap(new LinkedHashMap<Integer,DisplayRow>(displays));
            completeWindows=windows;
        }
        public Map<String,Object> evidence(){return facts;}
        /** A hidden label has no independently known display. It is retained as
         * history and must have no task, fragment token or window attachment in
         * this complete current parse. No display absence is inferred. */
        void requireDetachedHidden(Set<Integer> taskIds,Set<String> taskTokens)throws Exception{
            need(taskIds!=null&&!taskIds.isEmpty()&&taskTokens!=null&&taskTokens.size()==taskIds.size(),"HIDDEN_SCOPE");
            for(int id:taskIds)need(id>0,"HIDDEN_TASK_ID");
            for(String token:taskTokens)need(token!=null&&token.matches("[0-9a-f]{1,32}"),"HIDDEN_TASK_TOKEN");
            for(DisplayRow display:completeDisplays.values()){
                need(count("^\\s+\\* Task\\{",display.raw)==display.tasks.size(),"HIDDEN_TASK_CENSUS");
                need(count("^\\s+\\* Task",display.raw)==display.tasks.size()+display.fragments.size()
                        &&count("^\\s+\\* TaskFragment",display.raw)==display.fragments.size(),"HIDDEN_CONTAINER_CENSUS");
                for(String header:display.tasks){
                    Matcher task=TASK.matcher(header);need(task.matches(),"HIDDEN_TASK_HEADER");
                    need(!taskIds.contains(num(task.group(2)))&&!taskTokens.contains(task.group(1)),"HIDDEN_TASK_PRESENT");
                }
                for(String header:display.fragments){
                    Matcher fragment=FRAGMENT.matcher(header);need(fragment.matches(),"HIDDEN_FRAGMENT_HEADER");
                    need(!taskTokens.contains(fragment.group(1)),"HIDDEN_FRAGMENT_TOKEN_REUSED");
                }
            }
            for(WindowRow window:completeWindows.rows)
                need((window.task==null||!taskIds.contains(window.task))&&!taskTokens.contains(window.token),"HIDDEN_TASK_WINDOW_PRESENT");
        }
        /** Query the same complete parse. A process reference is neither
         * current task membership nor evidence that a process has exited. */
        void requireDetachedHistory(Set<Integer> displayIds,Set<Integer> taskIds,Set<String> taskTokens)throws Exception{
            need(displayIds!=null&&!displayIds.isEmpty()&&taskIds!=null&&!taskIds.isEmpty()
                    &&taskTokens!=null&&taskTokens.size()==taskIds.size(),"DETACHED_SCOPE");
            for(int id:displayIds)need(id>1&&!completeDisplays.containsKey(id),"DETACHED_DISPLAY_PRESENT");
            for(DisplayRow display:completeDisplays.values()){
                need(count("^\\s+\\* Task\\{",display.raw)==display.tasks.size(),"DETACHED_TASK_CENSUS");
                for(String header:display.tasks){
                    Matcher task=TASK.matcher(header);need(task.matches(),"DETACHED_TASK_HEADER");
                    need(!taskIds.contains(num(task.group(2)))&&!taskTokens.contains(task.group(1)),"DETACHED_TASK_PRESENT");
                }
            }
            for(WindowRow window:completeWindows.rows)
                need(!displayIds.contains(window.display)&&(window.task==null||!taskIds.contains(window.task)),
                        "DETACHED_TASK_WINDOW_PRESENT");
        }
    }

    /** Inputs are full, unfiltered dumps from the same bounded interval as the
     * caller's ATM candidate census. Lists contain exact trimmed ATM headers.
     * Only candidate identities participate in identity; unrelated physical
     * window order, focus, IME routes, and presentation remain observations.
     */
    public static Observation observe(String fullDisplays,String fullWindows,
            Map<Integer,List<String>> expectedTaskHeaders,Map<Integer,List<String>> expectedFragmentHeaders,
            int targetUid,String targetPackage,int ownerUid,String ownerPackage) throws Exception {
        checked(fullDisplays,DH);checked(fullWindows,WH);
        need(targetUid>=0&&ownerUid>=0&&pkg(targetPackage)&&pkg(ownerPackage),"REQUEST_IDENTITY");
        need(expectedTaskHeaders!=null&&expectedFragmentHeaders!=null
                &&expectedTaskHeaders.keySet().equals(expectedFragmentHeaders.keySet())
                &&expectedTaskHeaders.size()<=MAX_DISPLAYS,"EXPECTED_SCOPE");
        Set<Integer> candidates=new TreeSet<Integer>();
        for(Integer id:expectedTaskHeaders.keySet()){
            need(id!=null&&id>1,"CANDIDATE_PHYSICAL_DISPLAY");candidates.add(id);
        }
        Map<Integer,List<String>> tasks=new LinkedHashMap<Integer,List<String>>();
        Map<Integer,List<String>> fragments=new LinkedHashMap<Integer,List<String>>();
        Set<Integer> appUids=new LinkedHashSet<Integer>();
        Set<String> appUserPackages=new LinkedHashSet<String>();
        Set<Integer> taskIds=new HashSet<Integer>();Set<String> taskTokens=new HashSet<String>();
        Set<String> fragmentTokens=new HashSet<String>();
        for(Integer id:candidates){
            List<String> a=copyHeaders(expectedTaskHeaders.get(id),false),b=copyHeaders(expectedFragmentHeaders.get(id),true);
            need(!a.isEmpty(),"EXPECTED_TASKS_EMPTY");int expectedChildren=0;Set<Integer> displayUids=new HashSet<Integer>();
            for(String line:a){
                Matcher m=TASK.matcher(line);need(m.matches(),"EXPECTED_TASK_HEADER");
                int task=num(m.group(2)),uid=num(one("(?:^| )A=(\\d+):[A-Za-z0-9_.]+(?: |$)",m.group(3),"TASK_UID"));
                String name=one("(?:^| )A=\\d+:([A-Za-z0-9_.]+)(?: |$)",m.group(3),"TASK_PACKAGE");
                int user=num(one("(?:^| )U=(\\d+)(?: |$)",m.group(3),"TASK_USER"));
                need(user==targetUid/100000&&uid/100000==user&&pkg(name),"TASK_USER_IDENTITY");
                need(uid!=targetUid&&uid!=ownerUid&&!name.equals(targetPackage)&&!name.equals(ownerPackage),"TASK_IS_REQUEST_IDENTITY");
                need(task>0&&taskIds.add(task)&&taskTokens.add(m.group(1)),"DUPLICATE_EXPECTED_TASK");
                need("false".equals(one("(?:^| )visible=(true|false)(?: |$)",m.group(3),"TASK_VISIBLE"))
                        &&"false".equals(one("(?:^| )visibleRequested=(true|false)(?: |$)",m.group(3),"TASK_VISIBLE_REQUESTED")),"TASK_VISIBLE");
                int children=num(one("(?:^| )sz=(\\d+)(?: |$)",m.group(3),"TASK_CHILD_COUNT"));
                need(children<=MAX_WINDOWS&&expectedChildren<=MAX_WINDOWS-children,"TASK_CHILD_COUNT");expectedChildren+=children;
                displayUids.add(uid);appUids.add(uid);appUserPackages.add(user+":"+name);
            }
            for(String line:b){Matcher m=FRAGMENT.matcher(line);need(m.matches(),"EXPECTED_FRAGMENT_HEADER");
                need(fragmentTokens.add(m.group(1)),"DUPLICATE_EXPECTED_FRAGMENT");
                int uid=num(m.group(3));String process=m.group(4),name=process.split(":",2)[0];
                need(displayUids.contains(uid)&&uid!=targetUid&&uid!=ownerUid&&!name.equals(targetPackage)
                        &&!name.equals(ownerPackage),"FRAGMENT_IDENTITY");
            }
            need(expectedChildren==b.size(),"EXPECTED_CHILD_CONTAINERS");tasks.put(id,a);fragments.put(id,b);
        }
        Map<Integer,DisplayRow> displays=displays(fullDisplays);
        need(displays.keySet().containsAll(candidates),"CANDIDATE_DISPLAY_MISSING");
        Windows all=windows(fullWindows,displays.keySet());
        need(!candidates.contains(all.topFocus),"TOP_FOCUS_ON_CANDIDATE");
        for(Route route:all.routes){
            need(!candidates.contains(route.display),"IME_ROUTE_ON_CANDIDATE");
            if(route.windowToken!=null)need(!candidates.contains(all.byToken.get(route.windowToken).display),"IME_ROUTE_TOKEN_ON_CANDIDATE");
        }
        for(Integer id:all.axVisibleDisplays)need(!candidates.contains(id),"AX_VISIBLE_ROUTE_ON_CANDIDATE");
        for(Integer id:all.axHandleDisplays)need(!candidates.contains(id),"AX_HANDLE_ROUTE_ON_CANDIDATE");
        List<Object> sameAppPhysical=new ArrayList<Object>();
        for(WindowRow w:all.rows){
            need(w.task==null||!taskIds.contains(w.task),"CANDIDATE_TASK_WINDOW_PRESENT");
            if(appUids.contains(w.uid)||appUserPackages.contains(w.showUser+":"+w.pkg)){
                // A distinct physical task of the same App is not this retained
                // container. The caller still joins it to its complete ATM and
                // Binder census; this observation gives it no effect authority.
                need((w.display==0||w.display==1)&&w.task!=null&&w.task>0,"FOREIGN_APP_WINDOW_UNJOINED");
                sameAppPhysical.add(w.identity());
            }
        }
        List<Object> identities=new ArrayList<Object>(),evidenceRows=new ArrayList<Object>();
        int retainedWindows=0;
        for(Integer id:candidates){
            DisplayRow d=displays.get(id);d.requireInactive(tasks.get(id),fragments.get(id));
            List<WindowRow> on=new ArrayList<WindowRow>();
            for(WindowRow w:all.rows)if(w.display==id){
                w.requireRetainedIme(targetUid,targetPackage,ownerUid,ownerPackage);on.add(w);
            }
            Collections.sort(on,Comparator.comparing(w->w.token));
            Set<String> found=new HashSet<String>();List<Object> wi=new ArrayList<Object>(),we=new ArrayList<Object>();
            for(WindowRow w:on){found.add(w.token);wi.add(w.identity());we.add(w.evidence());}
            for(String ref:d.windowContainerRefs)windowRef(ref,all.byToken);
            need(d.windowContainers.equals(found),"IME_CONTAINER_WINDOW_JOIN");
            need(!d.imeShowing||on.isEmpty(),"IME_SHOWING_WINDOW_PRESENT");
            retainedWindows+=on.size();
            Map<String,Object> row=new LinkedHashMap<String,Object>();row.put("display_id",id);
            row.put("task_headers",tasks.get(id));row.put("fragment_headers",fragments.get(id));
            row.put("current_focus",null);row.put("focused_app",null);row.put("hold_screen_window",null);
            row.put("ime_showing",d.imeShowing);row.put("ime_client_visible",false);
            row.put("ime_control_observations",list(d.imeLines));
            row.put("window_container_tokens",list(d.windowContainers));row.put("retained_windows",list(wi));
            identities.add(map(row));
            Map<String,Object> ev=new LinkedHashMap<String,Object>(row);ev.put("wm_display_source",digest(d.raw));
            ev.put("ime_showing_detached_provider",d.imeShowing);
            ev.put("retained_windows",list(we));ev.put("ime_observations",list(d.imeLines));
            ev.put("historical_orientation_references",list(d.historicalOrientation));
            ev.put("all_window_objects_absent",on.isEmpty());ev.put("all_interactive_windows_absent_in_observation",true);
            ev.put("task_and_fragment_objects_retained",true);evidenceRows.add(map(ev));
        }
        Map<String,Object> identity=new LinkedHashMap<String,Object>();identity.put("schema","hepta.retired-foreign-windows.identity.v1");
        identity.put("candidate_displays",list(identities));
        Map<String,Object> evidence=new LinkedHashMap<String,Object>();evidence.put("schema","hepta.retired-foreign-windows.observation.v1");
        evidence.put("complete",true);evidence.put("full_displays_source",digest(fullDisplays));evidence.put("full_windows_source",digest(fullWindows));
        evidence.put("candidate_display_count",candidates.size());evidence.put("full_window_state_count",all.rows.size());
        evidence.put("retained_candidate_window_count",retainedWindows);evidence.put("candidate_displays",list(evidenceRows));
        evidence.put("top_focused_display_id_observed",all.topFocus);evidence.put("ime_routes_observed",list(all.routeEvidence));
        evidence.put("global_input_method_window_observed",all.inputMethodWindow);
        if(all.inputMethodWindowOmitted) evidence.put("global_input_method_window_omitted_with_empty_ime_census",true);
        evidence.put("same_foreign_app_other_physical_task_windows",list(sameAppPhysical));
        evidence.put("other_physical_task_identity_requires_caller_census_join",!sameAppPhysical.isEmpty());
        evidence.put("accessibility_visible_windows_observed",all.axVisibleRaw);evidence.put("accessibility_handle_groups_observed",list(all.axHandleRaw));
        evidence.put("unrelated_physical_presentation_frozen",false);evidence.put("all_framework_objects_absent_claimed",false);
        evidence.put("input_channel_absence_claimed",false);evidence.put("surface_leash_absence_claimed",false);
        evidence.put("audio_isolation_proven",false);evidence.put("binder_or_display_device_absence_proven",false);
        evidence.put("grants_input_removal_or_launch_authority",false);return new Observation(identity,evidence,displays,all);
    }

    private static final class DisplayRow {
        final int id;final String raw;final List<String> tasks,fragments;
        boolean imeShowing;
        final Set<String> windowContainers=new LinkedHashSet<String>();
        final List<String> windowContainerRefs=new ArrayList<String>();
        final List<String> imeLines=new ArrayList<String>(),historicalOrientation=new ArrayList<String>();
        DisplayRow(int id,String raw)throws Exception{
            this.id=id;this.raw=raw;tasks=trimmed("^\\s+\\* Task\\{[^\\r\\n]+\\}$",raw);
            fragments=trimmed("^\\s+\\* TaskFragment\\{[^\\r\\n]+\\}$",raw);
        }
        void requireInactive(List<String> expectedTasks,List<String> expectedFragments)throws Exception{
            need(tasks.equals(expectedTasks)&&fragments.equals(expectedFragments),"ATM_WM_CONTAINER_JOIN");
            need(count("^\\s+\\* Task",raw)==tasks.size()+fragments.size()
                    &&count("^\\s+\\* TaskFragment",raw)==fragments.size(),"UNKNOWN_CONTAINER_HEADER");
            int expected=-1,children=0,rootIndent=-1;
            for(String line:raw.split("\n")){
                String header=line.trim();
                if(header.startsWith("* Task{")){
                    need(expected<0||children==expected,"WM_FRAGMENT_PARENT_JOIN");
                    int indent=line.indexOf('*');need(rootIndent<0||rootIndent==indent,"WM_NESTED_TASK_UNKNOWN");rootIndent=indent;
                    Matcher task=TASK.matcher(header);need(task.matches(),"WM_TASK_SHAPE");
                    expected=num(one("(?:^| )sz=(\\d+)(?: |$)",task.group(3),"WM_TASK_CHILD_COUNT"));children=0;
                }else if(header.startsWith("* TaskFragment{")){
                    need(expected>=0&&line.indexOf('*')>rootIndent,"WM_FRAGMENT_PARENT_JOIN");children++;
                }
            }
            need(expected>=0&&children==expected,"WM_FRAGMENT_PARENT_JOIN");
            for(String field:new String[]{"mCurrentFocus","mFocusedApp","mHoldScreenWindow","mObscuringWindow","mWallpaperTarget"})
                need("null".equals(one("^  "+field+"=(.*)$",raw,"DISPLAY_"+field)),"DISPLAY_ACTIVE_"+field);
            need(count("^\\s+\\* (?:ActivityRecord|Hist)",raw)==0,"LIVE_ACTIVITY_PRESENT");
            for(String line:raw.split("\n"))if(line.contains("ActivityRecord{")){
                need(line.matches("  deepestLastOrientationSource=ActivityRecord\\{[^\\r\\n]+ t-1 f\\}\\}"),"UNKNOWN_ACTIVITY_REFERENCE");
                historicalOrientation.add(line.trim());
            }
            need("false".equals(one("^    mIsImeShowing=(true|false)$",raw,"PINNED_IME_SHOWING")),"PINNED_IME_SHOWING");
            imeShowing=bool(one("\\bmImeShowing=(true|false)\\b",raw,"IME_SHOWING"));
            need("false".equals(one("\\bmClientVisible=(true|false)\\b",raw,"IME_CLIENT_VISIBLE")),"IME_CLIENT_VISIBLE");
            need("null".equals(one("\\bmImeRequester=([^\\r\\n ]+)",raw,"IME_REQUESTER")),"IME_REQUESTER");
            need(count("showImePostLayout not scheduled",raw)==1,"IME_PENDING_SHOW");
            List<String> imeSources=trimmed("^\\s+(?:mSource=)?InsetsSource [^\\r\\n]*\\btype=ime\\b[^\\r\\n]*$",raw);
            need(!imeSources.isEmpty()&&imeSources.size()<=8,"IME_SOURCE_CENSUS");
            for(String line:imeSources)need("false".equals(one("\\bvisible=(true|false)\\b",line,"IME_SOURCE_VISIBLE")),"IME_SOURCE_VISIBLE");
            for(String line:raw.split("\n")){
                if(line.contains("mWindowContainer=")){
                    String ref=one("^\\s+mWindowContainer=(Window\\{[^\\r\\n]+\\})$",line,"IME_CONTAINER_REFERENCE");
                    Matcher m=WINDOW_REF.matcher(ref);need(m.matches()&&windowContainers.add(m.group(1)),"IME_CONTAINER_REFERENCE");
                    windowContainerRefs.add(ref);
                }
                if(line.contains("type=ime")||line.contains("mImeShowing=")||line.contains("mIsImeShowing=")
                        ||line.contains("mClientVisible=")||line.contains("mWindowContainer=")||line.contains("mLeash=")
                        ||line.contains("mCapturedLeash="))imeLines.add(line.trim());
            }
            if(imeShowing){
                // IMMS's showing intent can outlive a removed display's provider.
                // The caller has already bracketed DM absence and empty ATM/Binder
                // identities. Accept this bit only with a detached, nonrendering
                // provider; the complete windows/routes census still joins below.
                need(windowContainers.isEmpty(),"IME_SHOWING_WINDOW_CONTAINER");
                need(count("^      ImeInsetsSourceProvider$",raw)==1
                        &&count("^      [A-Za-z][A-Za-z0-9]*InsetsSourceProvider$",raw)==1,"IME_SHOWING_PROVIDER_SCOPE");
                need(count("^    Control map:\\n      none[ ]*InsetsSourceProviders:$",raw)==1,"IME_SHOWING_CONTROL_MAP");
                need(count("\\b(?:mWindowContainer|mControl|mAdapter|mLeash|mCapturedLeash|mControlTarget|mFakeControlTarget)=",raw)==0,
                        "IME_SHOWING_CONTROL_ATTACHED");
                need("false".equals(one("\\bmLastDrawn=(true|false)\\b",raw,"IME_SHOWING_DRAWN")),"IME_SHOWING_DRAWN");
                need("false".equals(one("\\bmHasPendingPosition=(true|false)\\b",raw,"IME_SHOWING_PENDING_POSITION")),"IME_SHOWING_PENDING_POSITION");
                need(count("^        mSourceFrame=Rect\\(0, 0 - 0, 0\\)$",raw)==1,"IME_SHOWING_SOURCE_FRAME");
                for(String line:imeSources)need(count("\\bframe=\\[0,0\\]\\[0,0\\](?: |$)",line)==1,"IME_SHOWING_INSETS_FRAME");
                int pending=count("\\bmPendingControlTarget=",raw);
                need(pending<=1&&pending==count("^        mPendingControlTarget=com\\.android\\.server\\.wm\\.InsetsStateController\\$1@[0-9a-f]+$",raw),
                        "IME_SHOWING_PENDING_CONTROL_TARGET");
            }
        }
    }
    private static Map<Integer,DisplayRow> displays(String raw)throws Exception{
        List<Matcher> marks=matches(DISPLAY,raw);need(!marks.isEmpty()&&marks.size()<=MAX_DISPLAYS
                &&marks.size()==count("^[ ]+Display:",raw),"DISPLAY_CENSUS");
        Map<Integer,DisplayRow> out=new LinkedHashMap<Integer,DisplayRow>();
        for(int i=0;i<marks.size();i++){Matcher m=marks.get(i);int id=num(m.group(1));
            need(!out.containsKey(id),"DUPLICATE_DISPLAY");
            out.put(id,new DisplayRow(id,raw.substring(m.start(),i+1<marks.size()?marks.get(i+1).start():raw.length())));
        }
        need(out.containsKey(0)&&out.containsKey(1),"PHYSICAL_DISPLAY_HEADERS_MISSING");return out;
    }
    private static final class WindowRow {
        // WindowState.toString() prints mShowUserId, which is independent of
        // mOwnerUid's user for windows created on behalf of another profile.
        int ordinal,showUser,ownerUser,display,uid;Integer task;String token,title,pkg,session,client,container,type,view,draw,im,raw,flags,touchable;
        boolean surface,ready,removal,onScreen,visible;List<String> leashes;
        void requireRetainedIme(int targetUid,String targetPackage,int ownerUid,String ownerPackage)throws Exception{
            need(uid!=targetUid&&uid!=ownerUid&&!pkg.equals(targetPackage)&&!pkg.equals(ownerPackage),"WINDOW_IS_REQUEST_IDENTITY");
            need("INPUT_METHOD".equals(type)&&"true".equals(im)&&task==null,"RETAINED_WINDOW_NOT_IME");
            need(container.matches("WindowToken\\{[0-9a-f]+ type=2011 [^\\r\\n}]+\\}"),"IME_WINDOW_TOKEN_TYPE");
            need(!surface&&!ready&&"NO_SURFACE".equals(draw)&&!onScreen&&!visible
                    &&("0x4".equals(view)||"0x8".equals(view)),"RETAINED_WINDOW_INTERACTIVE");
            need(Pattern.compile("(?:^| )NOT_FOCUSABLE(?: |$)").matcher(flags).find(),"IME_WINDOW_FOCUSABLE");
        }
        Map<String,Object> identity(){Map<String,Object> m=new LinkedHashMap<String,Object>();
            // Keep user_id as the WM show-user/task reference for existing consumers.
            m.put("window_token",token);m.put("user_id",showUser);m.put("display_id",display);m.put("task_id",task);m.put("owner_uid",uid);
            m.put("package",pkg);m.put("title",title);m.put("session",session);m.put("client",client);m.put("container_token",container);
            m.put("window_type",type);m.put("is_ime_window",im);m.put("flags",flags);m.put("view_visibility",view);
            m.put("has_surface",surface);m.put("ready_for_display",ready);m.put("draw_state",draw);m.put("on_screen",onScreen);m.put("visible",visible);
            m.put("window_removal_allowed",removal);m.put("touchable_region",touchable);m.put("leash_references",list(leashes));return map(m);}
        Map<String,Object> evidence(){Map<String,Object> m=new LinkedHashMap<String,Object>(identity());
            m.put("show_user_id_observed",showUser);m.put("owner_user_id_observed",ownerUser);
            m.put("global_ordinal_observed",ordinal);m.put("source",digest(raw));m.put("noninteractive_window_state_observed",true);return map(m);}
    }
    private static final class Route {int display;String windowToken,remoteInsetsControlTarget;}
    private static final class Windows {
        final List<WindowRow> rows=new ArrayList<WindowRow>();final Map<String,WindowRow> byToken=new LinkedHashMap<String,WindowRow>();
        final List<Route> routes=new ArrayList<Route>();final List<Object> routeEvidence=new ArrayList<Object>();
        final List<Integer> axVisibleDisplays=new ArrayList<Integer>(),axHandleDisplays=new ArrayList<Integer>();
        final List<String> axHandleRaw=new ArrayList<String>();int topFocus;String inputMethodWindow,axVisibleRaw;
        boolean inputMethodWindowOmitted;
    }
    private static Windows windows(String raw,Set<Integer> displayIds)throws Exception{
        List<Matcher> foot=matches(Pattern.compile("^  mGlobalConfiguration=",Pattern.MULTILINE),raw);need(foot.size()==1,"WINDOW_FOOTER");
        String preceding=raw.substring(0,foot.get(0).start()),footer=raw.substring(foot.get(0).start());
        List<Matcher> hiding=matches(Pattern.compile("^"+Pattern.quote(HIDING)+"$",Pattern.MULTILINE),preceding);
        need(hiding.size()<=1&&hiding.size()==count("^"+Pattern.quote(HIDING)+"$",raw),"WINDOW_SUMMARY_CENSUS");
        String body=hiding.isEmpty()?preceding:preceding.substring(0,hiding.get(0).start());
        String summary=hiding.isEmpty()?"":preceding.substring(hiding.get(0).start());
        need(count("^  Animation settings: .+$",footer)==1,"WINDOW_FOOTER_END");
        List<Matcher> marks=matches(WINDOW,body);need(!marks.isEmpty()&&marks.size()<=MAX_WINDOWS
                &&marks.size()==count("^[ ]+Window #",raw),"WINDOW_CENSUS");
        need(body.substring(0,marks.get(0).start()).matches(Pattern.quote(WH)+"\\n+"),"WINDOW_PREAMBLE");
        Windows out=new Windows();
        for(int i=0;i<marks.size();i++){
            Matcher m=marks.get(i);WindowRow w=new WindowRow();w.ordinal=num(m.group(1));need(w.ordinal==i,"WINDOW_ORDINAL");
            w.token=m.group(2);w.showUser=num(m.group(3));w.title=m.group(4);w.raw=body.substring(m.start(),i+1<marks.size()?marks.get(i+1).start():body.length());
            windowContents(w.raw);
            Matcher owner=single("^    mDisplayId=(\\d+)(?: taskId=(\\d+))? mSession=(Session\\{[^\\r\\n}]+\\}) mClient=([^\\r\\n]+)$",w.raw,"WINDOW_DISPLAY_SESSION");
            w.display=num(owner.group(1));w.task=owner.group(2)==null?null:num(owner.group(2));w.session=owner.group(3);w.client=owner.group(4);
            need(displayIds.contains(w.display),"WINDOW_DISPLAY_UNKNOWN");
            Matcher uid=single("^    mOwnerUid=(\\d+) showForAllUsers=(?:true|false) package=([^ ]+) appop=[^\\r\\n]+$",w.raw,"WINDOW_UID_PACKAGE");
            w.uid=num(uid.group(1));w.ownerUser=w.uid/100000;w.pkg=uid.group(2);
            // The header's show-user is not the owner UID's user. Preserve
            // both identities; task/UID ownership joins remain with callers.
            need(pkg(w.pkg)||(w.uid==1000&&w.showUser==0&&w.display==0&&"android".equals(w.pkg)),"WINDOW_UID_PACKAGE");
            w.container=one("^    mBaseLayer=\\d+ mSubLayer=-?\\d+\\s+mToken=(.+)$",w.raw,"WINDOW_CONTAINER_TOKEN");
            w.type=one("^    mAttrs=\\{[^\\r\\n]*? ty=([A-Z_]+)(?: |$)",w.raw,"WINDOW_TYPE");
            w.flags=one("^      fl=([^\\r\\n]*)$",w.raw,"WINDOW_FLAGS");
            w.view=one("^    mViewVisibility=(0x[0-9a-f]+) .+$",w.raw,"WINDOW_VIEW");
            Matcher surf=single("^    mHasSurface=(true|false) isReadyForDisplay\\(\\)=(true|false) mWindowRemovalAllowed=(true|false)$",w.raw,"WINDOW_SURFACE");
            w.surface=bool(surf.group(1));w.ready=bool(surf.group(2));w.removal=bool(surf.group(3));
            // WindowStateAnimator.dump prints this true-only flag without a
            // newline; its prefix can precede mDrawState when no surface exists.
            w.draw=one("^      (?: mAnimationIsEntrance=true {6})?(?:Surface: shown=(?:true|false)\\s+)?mDrawState=([A-Z_]+)\\s+.+$",w.raw,"WINDOW_DRAW");
            w.onScreen=bool(one("^    isOnScreen=(true|false)$",w.raw,"WINDOW_ON_SCREEN"));w.visible=bool(one("^    isVisible=(true|false)$",w.raw,"WINDOW_VISIBLE"));
            List<Matcher> im=matches(Pattern.compile("^    mIsImWindow=(true|false) .+$",Pattern.MULTILINE),w.raw);
            need(im.size()<=1&&im.size()==count("^    mIsImWindow=",w.raw),"WINDOW_IS_IME");w.im=im.isEmpty()?null:im.get(0).group(1);
            List<Matcher> touch=matches(Pattern.compile("^    touchable region=(.+)$",Pattern.MULTILINE),w.raw);
            need(touch.size()<=1&&touch.size()==count("^    touchable region=",w.raw),"WINDOW_TOUCHABLE_REGION");w.touchable=touch.isEmpty()?null:touch.get(0).group(1);
            w.leashes=trimmed("^[^\\r\\n]*(?:mLeash=|mCapturedLeash=)[^\\r\\n]*$",w.raw);
            need(out.byToken.put(w.token,w)==null,"DUPLICATE_WINDOW_TOKEN");out.rows.add(w);
        }
        joinHidingSummary(summary,out);
        need(count("^  #",raw)==(summary.isEmpty()?0:matches(HIDING_WINDOW,summary).size()),"WINDOW_SUMMARY_CENSUS");
        out.topFocus=signed(one("^  mTopFocusedDisplayId=(-?\\d+)$",footer,"GLOBAL_TOP_FOCUS"));
        need(out.topFocus==-1||displayIds.contains(out.topFocus),"GLOBAL_TOP_FOCUS_UNKNOWN");
        List<Matcher> routes=matches(Pattern.compile("^  (ime(?:Input|Control|Layering)Target) in display# (-?\\d+) (.+)$",Pattern.MULTILINE),footer);
        need(routes.size()==count("^  ime[A-Za-z]*Target",footer),"UNKNOWN_IME_ROUTE");
        Set<String> seenRoutes=new HashSet<String>();
        for(Matcher m:routes){Route r=new Route();r.display=signed(m.group(2));need(displayIds.contains(r.display),"IME_ROUTE_DISPLAY_UNKNOWN");
            need(seenRoutes.add(m.group(1)+":"+r.display),"DUPLICATE_IME_ROUTE");
            String reference=m.group(3);
            // AOSP prints InsetsControlTarget here. Its display-bound remote
            // controller has no WindowState; input/layering and IME windows
            // still require the complete window-token/user/title/display join.
            if("imeControlTarget".equals(m.group(1))&&REMOTE_IME_CONTROL_REF.matcher(reference).matches())
                r.remoteInsetsControlTarget=reference;
            else r.windowToken=windowRef(reference,out.byToken);
            Map<String,Object> e=new LinkedHashMap<String,Object>();e.put("kind",m.group(1));e.put("display_id",r.display);
            e.put("window",r.remoteInsetsControlTarget==null?reference:null);
            if(r.remoteInsetsControlTarget!=null){
                e.put("reference_kind","remote_insets_control_target");
                e.put("remote_control_object",r.remoteInsetsControlTarget);
            }
            if(r.windowToken!=null)need(out.byToken.get(r.windowToken).display==r.display,"IME_ROUTE_DISPLAY_MISMATCH");
            out.routes.add(r);out.routeEvidence.add(map(e));
        }
        List<Matcher> imeWindow=matches(Pattern.compile("^  mInputMethodWindow=(.+)$",Pattern.MULTILINE),footer);
        need(imeWindow.size()<=1&&imeWindow.size()==count("^  mInputMethodWindow=",footer),"GLOBAL_IME_WINDOW");
        if(imeWindow.isEmpty()){
            // AOSP dumpWindowsLocked omits this field when its current IME
            // window is null. Require the same complete census to contain no
            // IME WindowState before accepting that exact omitted form.
            for(WindowRow w:out.rows)need(!"INPUT_METHOD".equals(w.type)&&!"INPUT_METHOD_DIALOG".equals(w.type)
                    &&!"true".equals(w.im),"GLOBAL_IME_OMITTED_WITH_WINDOW");
            out.inputMethodWindow="null";out.inputMethodWindowOmitted=true;
        }else out.inputMethodWindow=imeWindow.get(0).group(1);
        windowRef(out.inputMethodWindow,out.byToken);
        need(count("^AccessibilityController:$",footer)==1&&count("^  AccessibilityWindowsPopulator$",footer)==1,"AX_SECTION");
        need("true".equals(one("^    mWindowsNotificationEnabled: (true|false)$",footer,"AX_NOTIFICATION")),"AX_NOTIFICATION_DISABLED");
        Matcher visible=single("^    (\\d+) visible windows: (\\[[^\\r\\n]*\\])$",footer,"AX_VISIBLE_CENSUS");
        int visibleCount=num(visible.group(1));need(visibleCount<=MAX_WINDOWS,"AX_VISIBLE_COUNT");out.axVisibleRaw=visible.group(2);
        List<Matcher> visibleIds=matches(Pattern.compile("(?:^|[ ,])displayId=(-?\\d+)(?:,|\\])"),out.axVisibleRaw);
        need(visibleIds.size()==visibleCount&&count("windowToken=",out.axVisibleRaw)==visibleCount
                &&(visibleCount>0||"[]".equals(out.axVisibleRaw)),"AX_VISIBLE_FIELDS");
        for(Matcher m:visibleIds){int id=signed(m.group(1));need(displayIds.contains(id),"AX_VISIBLE_DISPLAY_UNKNOWN");out.axVisibleDisplays.add(id);}
        Matcher handles=single("^    (\\d+) window handles on display\\(s\\):$",footer,"AX_HANDLE_CENSUS");
        int handleCount=num(handles.group(1));need(handleCount<=MAX_DISPLAYS,"AX_HANDLE_COUNT");
        List<Matcher> groups=matches(Pattern.compile("^  Display #(-?\\d+): (\\[[^\\r\\n]*\\])$",Pattern.MULTILINE),footer);
        need(groups.size()==handleCount&&groups.size()==count("^  Display #",footer),"AX_HANDLE_GROUPS");Set<Integer> seen=new HashSet<Integer>();
        for(Matcher m:groups){int id=signed(m.group(1));need(displayIds.contains(id)&&seen.add(id),"AX_HANDLE_DISPLAY");
            String group=m.group(2);if(!"[]".equals(group)){
                List<Matcher> ids=matches(Pattern.compile("(?:^|[ ,])displayId=(-?\\d+)(?:,|\\])"),group);
                need(!ids.isEmpty()&&ids.size()==count("windowToken=",group),"AX_HANDLE_FIELDS");
                for(Matcher x:ids)need(signed(x.group(1))==id,"AX_HANDLE_DISPLAY_MISMATCH");out.axHandleDisplays.add(id);
            }
            out.axHandleRaw.add(m.group());
        }
        return out;
    }
    /** WMS repeats full WindowState dumps in this optional, separate section.
     * Join every repeated object to the primary census; never add or discard
     * a window based on its membership in this presentation-only list. */
    private static void joinHidingSummary(String raw,Windows all)throws Exception{
        if(raw.isEmpty())return;
        need(raw.startsWith(HIDING+"\n"),"WINDOW_SUMMARY_HEADER");
        List<Matcher> marks=matches(HIDING_WINDOW,raw);
        need(!marks.isEmpty()&&marks.size()<=all.rows.size()
                &&raw.substring(0,marks.get(0).start()).equals(HIDING+"\n"),"WINDOW_SUMMARY_CENSUS");
        Set<String> seen=new HashSet<String>();
        for(int i=0;i<marks.size();i++){
            Matcher m=marks.get(i);
            need(num(m.group(1))==marks.size()-1-i,"WINDOW_SUMMARY_ORDINAL");
            WindowRow w=all.byToken.get(m.group(2));
            need(w!=null&&w.showUser==num(m.group(3))&&w.title.equals(m.group(4))
                    &&seen.add(m.group(2)),"WINDOW_SUMMARY_JOIN");
            String repeated=raw.substring(m.start(),i+1<marks.size()?marks.get(i+1).start():raw.length());
            need(windowContents(repeated).equals(windowContents(w.raw)),"WINDOW_SUMMARY_CONTENT");
        }
    }
    /** Only remove empty inter-record line separators. Preserve every body
     * character, including whitespace, and refuse an unknown top-level section. */
    private static String windowContents(String raw)throws Exception{
        int first=raw.indexOf('\n');need(first>=0,"WINDOW_RECORD_BODY");
        String body=raw.substring(first+1);
        for(String line:body.split("\n",-1))
            need(line.isEmpty()||line.startsWith("    "),"WINDOW_SECTION_SHAPE");
        int end=body.length();
        while(end>0&&body.charAt(end-1)=='\n')end--;
        need(end>0,"WINDOW_RECORD_BODY");
        return body.substring(0,end);
    }
    private static String windowRef(String raw,Map<String,WindowRow> windows)throws Exception{
        if("null".equals(raw))return null;Matcher m=WINDOW_REF.matcher(raw);need(m.matches(),"WINDOW_REFERENCE_SHAPE");
        WindowRow w=windows.get(m.group(1));need(w!=null&&w.showUser==num(m.group(2))&&w.title.equals(m.group(3)),"WINDOW_REFERENCE_JOIN");return w.token;
    }
    private static List<String> copyHeaders(List<String> rows,boolean fragment)throws Exception{
        need(rows!=null&&rows.size()<=MAX_WINDOWS,"EXPECTED_HEADERS");List<String> out=new ArrayList<String>();
        for(String x:rows){need(x!=null&&x.equals(x.trim())&&x.length()<4096&&x.indexOf('\n')<0&&x.indexOf('\r')<0,"EXPECTED_HEADER_SHAPE");out.add(x);}
        return Collections.unmodifiableList(out);
    }
    private static void checked(String text,String heading)throws Exception{
        need(text!=null&&text.startsWith(heading+"\n")&&text.endsWith("\n")&&text.indexOf('\0')<0&&text.indexOf('\r')<0
                &&text.getBytes(StandardCharsets.UTF_8).length<=MAX_BYTES,"FULL_DUMP");
        need(!text.contains("Permission Denial:")&&!text.contains("Can't find service:")&&count("^"+Pattern.quote(heading)+"$",text)==1,"DUMP_DENIED_OR_DUPLICATE");
    }
    private static List<Matcher> matches(Pattern p,String text){List<Matcher> out=new ArrayList<Matcher>();Matcher m=p.matcher(text);
        while(m.find()){Matcher keep=p.matcher(text);keep.region(m.start(),text.length());keep.find();out.add(keep);}return out;}
    private static Matcher single(String regex,String text,String code)throws Exception{List<Matcher> rows=matches(Pattern.compile(regex,Pattern.MULTILINE),text);need(rows.size()==1,code);return rows.get(0);}
    private static String one(String regex,String text,String code)throws Exception{return single(regex,text,code).group(1);}
    private static List<String> trimmed(String regex,String text){List<String> out=new ArrayList<String>();Matcher m=Pattern.compile(regex,Pattern.MULTILINE).matcher(text);while(m.find())out.add(m.group().trim());return out;}
    private static int count(String regex,String text){int n=0;Matcher m=Pattern.compile(regex,Pattern.MULTILINE).matcher(text);while(m.find())n++;return n;}
    private static int num(String text)throws Exception{need(text!=null&&text.matches("0|[1-9][0-9]{0,9}"),"INTEGER_SHAPE");long n=Long.parseLong(text);need(n<=Integer.MAX_VALUE,"INTEGER_RANGE");return(int)n;}
    private static int signed(String text)throws Exception{if("-1".equals(text))return-1;return num(text);}
    private static boolean bool(String s){return"true".equals(s);}
    private static boolean pkg(String s){return s!=null&&s.length()<256&&s.matches("[A-Za-z][A-Za-z0-9_]*(?:\\.[A-Za-z0-9_]+)+");}
    private static void need(boolean ok,String code)throws ProfileTaskPolicy.Refusal{if(!ok)throw new ProfileTaskPolicy.Refusal("RETIRED_FOREIGN_WM_"+code);}
    private static <T> List<T> list(java.util.Collection<T> x){return Collections.unmodifiableList(new ArrayList<T>(x));}
    private static Map<String,Object> map(Map<String,Object> x){return Collections.unmodifiableMap(new LinkedHashMap<String,Object>(x));}
    private static Map<String,Object> digest(String text){Map<String,Object> m=new LinkedHashMap<String,Object>();m.put("utf8_bytes",text.getBytes(StandardCharsets.UTF_8).length);m.put("sha256",sha(text));return map(m);}
    private static String sha(String text){try{byte[] b=MessageDigest.getInstance("SHA-256").digest(text.getBytes(StandardCharsets.UTF_8));StringBuilder s=new StringBuilder();for(byte v:b)s.append(String.format(java.util.Locale.ROOT,"%02x",v&255));return s.toString();}catch(Exception e){throw new IllegalStateException(e);}}
    private static String canonical(Object value){StringBuilder s=new StringBuilder();append(s,value);return s.toString();}
    private static void append(StringBuilder s,Object v){if(v==null){s.append('n');return;}if(v instanceof String){String t=(String)v;s.append('s').append(t.length()).append(':').append(t);return;}
        if(v instanceof Number){s.append('i').append(v).append(';');return;}if(v instanceof Boolean){s.append((Boolean)v?'t':'f');return;}
        if(v instanceof List){s.append('[');for(Object x:(List<?>)v)append(s,x);s.append(']');return;}
        if(v instanceof Map){s.append('{');for(Map.Entry<?,?>e:((Map<?,?>)v).entrySet()){append(s,e.getKey());append(s,e.getValue());}s.append('}');return;}throw new IllegalArgumentException("Unsupported identity value");}
}
