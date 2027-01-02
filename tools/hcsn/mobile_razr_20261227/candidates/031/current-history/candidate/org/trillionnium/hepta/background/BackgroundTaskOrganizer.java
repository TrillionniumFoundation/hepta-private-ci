package org.trillionnium.hepta.background;

import android.app.ActivityOptions;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.pm.ActivityInfo;
import android.content.pm.PackageManager;
import android.content.pm.ResolveInfo;
import android.os.Binder;
import android.os.IBinder;
import android.os.IInterface;
import android.os.ParcelFileDescriptor;
import android.os.SystemClock;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.lang.reflect.Method;
import java.nio.ByteBuffer;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.atomic.AtomicReference;
import java.util.function.LongSupplier;

/** Exact hidden framework capability; it never registers a global TaskOrganizer or invokes adb. */
final class BackgroundTaskOrganizer implements BackgroundOwnedSingleTask.Platform {
    interface Check { void check() throws Exception; }
    private final Object activityTasks, organizer, windowOrganizer;
    private final Method roots, children, create, delete, allRoots, apply;
    private final Method reparent, remove, tokenBinder, setTask, setRoot, setCookie;
    private final Class<?> transactionType;
    private final ActivityOptions options;
    private final int display, fullscreen;
    private final Check activeCheck, locationCheck;
    private final LongSupplier deadline;
    private final ProfileInstallation profileTarget;
    private final java.util.function.Supplier<ProfileTaskPolicy.Activity> profileLaunchActivity;
    private final IBinder activityManager;
    private final Map<Object,Object> tokenWrappers=new HashMap<Object,Object>();

    BackgroundTaskOrganizer(Object activityTasks, ActivityOptions options, int display,
                            Check activeCheck, Check locationCheck, LongSupplier deadline) throws Exception {
        this(activityTasks,options,display,activeCheck,locationCheck,deadline,null,null);
    }
    BackgroundTaskOrganizer(Object activityTasks, ActivityOptions options, int display,
            Check activeCheck, Check locationCheck, LongSupplier deadline,ProfileInstallation profileTarget,
            java.util.function.Supplier<ProfileTaskPolicy.Activity> profileLaunchActivity) throws Exception {
        this.activityTasks=activityTasks;this.options=options;this.display=display;
        this.activeCheck=activeCheck;this.locationCheck=locationCheck;this.deadline=deadline;
        if((profileTarget==null)!=(profileLaunchActivity==null))throw new IOException("PROFILE_ALIAS_ORGANIZER_BINDING");
        this.profileTarget=profileTarget;this.profileLaunchActivity=profileLaunchActivity;
        if(android.os.Build.VERSION.SDK_INT!=36)throw new IOException("OWNED_TASK_PLATFORM_VERSION_UNSUPPORTED");
        Class<?> atm=Class.forName("android.app.IActivityTaskManager");
        Class<?> woc=Class.forName("android.window.IWindowOrganizerController");
        Class<?> toc=Class.forName("android.window.ITaskOrganizerController");
        Class<?> token=Class.forName("android.window.WindowContainerToken");
        transactionType=Class.forName("android.window.WindowContainerTransaction");
        windowOrganizer=atm.getMethod("getWindowOrganizerController").invoke(activityTasks);
        organizer=woc.getMethod("getTaskOrganizerController").invoke(windowOrganizer);
        roots=toc.getMethod("getRootTasks",int.class,int[].class);
        children=toc.getMethod("getChildTasks",token,int[].class);
        create=toc.getMethod("createRootTask",int.class,int.class,IBinder.class,boolean.class);
        delete=toc.getMethod("deleteRootTask",token);
        allRoots=atm.getMethod("getAllRootTaskInfos");
        apply=woc.getMethod("applyTransaction",transactionType);
        reparent=transactionType.getMethod("reparent",token,token,boolean.class);
        remove=transactionType.getMethod("removeTask",token);
        tokenBinder=token.getMethod("asBinder");
        setTask=ActivityOptions.class.getMethod("setLaunchTaskId",int.class);
        setRoot=ActivityOptions.class.getMethod("setLaunchRootTask",token);
        setCookie=ActivityOptions.class.getMethod("setLaunchCookie",IBinder.class);
        fullscreen=Class.forName("android.app.WindowConfiguration").getField("WINDOWING_MODE_FULLSCREEN").getInt(null);
        if(fullscreen!=1||display<=0||organizer==null||windowOrganizer==null)throw new IOException("OWNED_TASK_FRAMEWORK_UNAVAILABLE");
        Object am=Class.forName("android.app.ActivityManager").getMethod("getService").invoke(null);
        if(!(am instanceof IInterface))throw new IOException("OWNED_TASK_DUMP_SERVICE_UNAVAILABLE");
        activityManager=((IInterface)am).asBinder();
        if(activityManager==null)throw new IOException("OWNED_TASK_DUMP_SERVICE_UNAVAILABLE");
    }

    /** This registered empty home entry avoids the launcher's singleTask trampoline. No query is supplied. */
    static Intent nativeHome(Context context, Intent launcher) throws Exception {
        ComponentName source=launcher==null?null:launcher.getComponent();
        if(source==null||!BackgroundOwnedSingleTask.PACKAGE.equals(source.getPackageName()))return null;
        ActivityInfo launcherInfo=context.getPackageManager().getActivityInfo(source,0);
        if(launcherInfo.launchMode!=2)return null;
        ActivityInfo info=registeredHome(context);
        if(launcherInfo.applicationInfo==null||info.applicationInfo.uid!=launcherInfo.applicationInfo.uid
            ||!info.applicationInfo.sourceDir.equals(launcherInfo.applicationInfo.sourceDir))
            throw new IOException("OWNED_HOME_INSTALLED_IDENTITY_CHANGED");
        return new Intent(BackgroundOwnedSingleTask.ACTION).setComponent(new ComponentName(info.packageName,info.name))
            .setPackage(BackgroundOwnedSingleTask.PACKAGE)
            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK|Intent.FLAG_ACTIVITY_MULTIPLE_TASK);
    }

    static void recheckHome(Context context, BackgroundOwnedTaskPolicy.Activity expected) throws Exception {
        ActivityInfo info=registeredHome(context);
        if(info.applicationInfo.uid!=expected.uid||!info.applicationInfo.sourceDir.equals(expected.sourceDir)
            ||!(info.packageName+"/"+info.name).equals(expected.component)||info.launchMode!=expected.launchMode
            ||info.documentLaunchMode!=expected.documentLaunchMode||info.flags!=expected.manifestFlags
            ||info.enabled!=expected.enabled||info.exported!=expected.exported
            ||info.applicationInfo.enabled!=expected.applicationEnabled
            ||!java.util.Objects.equals(info.targetActivity,expected.targetActivity)
            ||!java.util.Objects.equals(info.permission,expected.permission))
            throw new IOException("OWNED_HOME_ACTIVITY_INFO_CHANGED");
    }

    private static ActivityInfo registeredHome(Context context) throws Exception {
        Intent query=new Intent(BackgroundOwnedSingleTask.ACTION).setPackage(BackgroundOwnedSingleTask.PACKAGE);
        List<ResolveInfo> result=context.getPackageManager().queryIntentActivities(query,PackageManager.MATCH_DEFAULT_ONLY);
        if(result==null||result.size()!=1||result.get(0)==null)throw new IOException("OWNED_HOME_REGISTRATION_NOT_UNIQUE");
        ActivityInfo info=result.get(0).activityInfo;
        if(info==null||info.applicationInfo==null||!BackgroundOwnedSingleTask.PACKAGE.equals(info.packageName)
            ||!BackgroundOwnedSingleTask.PACKAGE.equals(info.applicationInfo.packageName)
            ||!BackgroundOwnedSingleTask.COMPONENT.equals(info.packageName+"/"+info.name)
            ||!info.enabled||!info.applicationInfo.enabled||!info.exported||info.targetActivity!=null
            ||info.launchMode!=2||info.documentLaunchMode!=0||info.applicationInfo.sourceDir==null)
            throw new IOException("OWNED_HOME_REGISTRATION_CHANGED");
        return info;
    }

    /** Profile path: keep the normal target-user singleTask rules; never set launchTaskId/inTask. */
    void bindProfileRoot(Object root,Object cookie)throws Exception{
        activeCheck.check();setRoot.invoke(options,wrapper(root));setCookie.invoke(options,(IBinder)cookie);
        ActivityOptions copy=(ActivityOptions)ActivityOptions.class.getMethod("fromBundle",android.os.Bundle.class)
                .invoke(null,options.toBundle());
        Object actualRoot=ActivityOptions.class.getMethod("getLaunchRootTask").invoke(copy);
        Object actualCookie=ActivityOptions.class.getMethod("getLaunchCookie").invoke(copy);
        Object task=ActivityOptions.class.getMethod("getLaunchTaskId").invoke(copy);
        if(!(task instanceof Integer)||((Integer)task)!=-1||actualRoot==null
                ||!root.equals(tokenBinder.invoke(actualRoot))||!cookie.equals(actualCookie)
                ||copy.getLaunchDisplayId()!=display)throw new IOException("PROFILE_LAUNCH_OPTIONS_MISMATCH");
    }

    /** Only a newly created, empty, retained explicit-readonly container may
     * receive this per-display launch-root rule. No task is reparented. The
     * returned Binder transaction is recorded separately from later observed
     * containment; a returned transaction alone does not prove containment. */
    void bindContactsLaunchRoot(BackgroundOwnedSingleTask.Task retained,Object rootCookie,Object launchCookie)throws Exception{
        activeCheck.check();locationCheck.check();
        List<BackgroundOwnedSingleTask.Task> before=roots();
        if(retained==null||before.size()!=1||!sameEmptyContactsRoot(retained,before.get(0),rootCookie)
                ||!children(retained.token).isEmpty())throw new IOException("CONTACTS_LAUNCH_ROOT_NOT_NEW_EMPTY");
        Object tx=transactionType.getConstructor().newInstance();
        Method setLaunchRoot=transactionType.getMethod("setLaunchRoot",Class.forName("android.window.WindowContainerToken"),int[].class,int[].class);
        Object returned=setLaunchRoot.invoke(tx,wrapper(retained.token),new int[]{1},new int[]{1});
        if(returned!=tx)throw new IOException("CONTACTS_LAUNCH_ROOT_TRANSACTION_CHANGED");
        activeCheck.check();apply.invoke(windowOrganizer,tx);
        List<BackgroundOwnedSingleTask.Task> after=roots();
        if(after.size()!=1||!sameEmptyContactsRoot(retained,after.get(0),rootCookie)
                ||!children(retained.token).isEmpty())throw new IOException("CONTACTS_LAUNCH_ROOT_CHANGED");
        bindProfileRoot(retained.token,launchCookie);activeCheck.check();
    }
    private boolean sameEmptyContactsRoot(BackgroundOwnedSingleTask.Task a,BackgroundOwnedSingleTask.Task b,Object cookie){
        return a.id==b.id&&a.display==display&&b.display==display&&a.user==0&&b.user==0&&a.parent==-1&&b.parent==-1
                &&a.uid==b.uid&&a.token!=null&&a.token.equals(b.token)&&a.cookies.equals(b.cookies)&&b.cookie(cookie)
                &&b.activities==0&&!b.running&&!b.visible&&b.topUid==-1&&b.intentComponent==null
                &&b.base==null&&b.top==null&&b.real==null&&b.orig==null;
    }

    /** Standard Notes editor within the retained profile root and original leaf only.
     * Android may fall through when a launchTaskId disappears; retaining the real
     * root token keeps root selection bound as well. The owner rechecks the leaf
     * after this options-only operation and after the framework launch returns. */
    void bindProfileNotesLeaf(ActivityOptions destination,Object root,Object cookie,int leafId)throws Exception{
        activeCheck.check();
        if(destination==null||root==null||cookie==null||leafId<=0||destination.getLaunchDisplayId()!=display)
            throw new IOException("PROFILE_NOTES_LAUNCH_OPTIONS_CHANGED");
        setRoot.invoke(destination,wrapper(root));setCookie.invoke(destination,(IBinder)cookie);
        ActivityOptions.class.getMethod("setLaunchTaskId",int.class).invoke(destination,leafId);
        ActivityOptions copy=(ActivityOptions)ActivityOptions.class.getMethod("fromBundle",android.os.Bundle.class)
                .invoke(null,destination.toBundle());
        Object actualRoot=ActivityOptions.class.getMethod("getLaunchRootTask").invoke(copy);
        Object actualCookie=ActivityOptions.class.getMethod("getLaunchCookie").invoke(copy);
        Object actualTask=ActivityOptions.class.getMethod("getLaunchTaskId").invoke(copy);
        if(actualRoot==null||!root.equals(tokenBinder.invoke(actualRoot))||!cookie.equals(actualCookie)
                ||!Integer.valueOf(leafId).equals(actualTask)||copy.getLaunchDisplayId()!=display)
            throw new IOException("PROFILE_NOTES_LAUNCH_OPTIONS_CHANGED");
        activeCheck.check();
    }

    /** Strict parallel arrays from RootTaskInfo, including every actual child user. */
    static ProfileTaskPolicy.Snapshot profileSnapshot(Object activityTasks)throws Exception{
        Object raw=Class.forName("android.app.IActivityTaskManager").getMethod("getAllRootTaskInfos").invoke(activityTasks);
        return profileSnapshotRows(raw);
    }
    private static ProfileTaskPolicy.Snapshot profileSnapshotRows(Object raw)throws Exception{
        return profileSnapshotRows(raw,PublicRetiredForeignReader::read);
    }
    private static ProfileTaskPolicy.Snapshot profileSnapshotRows(Object raw,PublicRetiredForeignObservation.Source retained)throws Exception{
        if(!(raw instanceof List)||((List<?>)raw).size()>ProfileTaskPolicy.MAX_ROOTS)
            throw new IOException("PROFILE_ROOT_QUERY_INCOMPLETE");
        List<ProfileTaskPolicy.Root> out=new ArrayList<ProfileTaskPolicy.Root>();
        for(Object row:(List<?>)raw){
            if(row==null)throw new IOException("PROFILE_ROOT_QUERY_INCOMPLETE");
            Object ids=field(row,"childTaskIds"),users=field(row,"childTaskUserIds");
            Object names=field(row,"childTaskNames"),bounds=field(row,"childTaskBounds");
            if(!(ids instanceof int[])||!(users instanceof int[])||!(names instanceof String[])
                    ||!(bounds instanceof android.graphics.Rect[]))throw new IOException("PROFILE_CHILD_ARRAYS_UNAVAILABLE");
            android.graphics.Rect[] rectangles=(android.graphics.Rect[])bounds;int[][] geometry=new int[rectangles.length][];
            for(int i=0;i<rectangles.length;i++){
                android.graphics.Rect r=rectangles[i];
                if(r==null)throw new IOException("PROFILE_CHILD_BOUNDS_UNAVAILABLE");
                geometry[i]=new int[]{r.left,r.top,r.right,r.bottom};
            }
            out.add(new ProfileTaskPolicy.Root(integer(row,"taskId"),integer(row,"displayId"),integer(row,"userId"),
                    integer(row,"numActivities"),bool(row,"visible"),component(field(row,"baseActivity")),
                    component(field(row,"topActivity")),(int[])ids,(int[])users,(String[])names,geometry));
        }
        return new ProfileTaskPolicy.Snapshot(out).withPhysicalActivityReader(
                deadline->profileActivities(()->deadline)).withRetainedReader(retained);
    }

    /** Complete task locations for the observational public-scope fence only.
     * App names are not interpreted here. The broker's package snapshot and
     * retained-token/profile ownership checks remain separate effect gates. */
    static PublicOwnGroupTaskFence.Census publicTaskLocations(Object activityTasks)throws Exception{
        Object raw=Class.forName("android.app.IActivityTaskManager").getMethod("getAllRootTaskInfos").invoke(activityTasks);
        return publicTaskLocationRows(raw);
    }
    private static PublicOwnGroupTaskFence.Census publicTaskLocationRows(Object raw)throws Exception{
        if(!(raw instanceof List)||((List<?>)raw).size()>ProfileTaskPolicy.MAX_ROOTS)
            throw new IOException("PUBLIC_TASK_LOCATION_ROOT_QUERY_INCOMPLETE");
        List<PublicOwnGroupTaskFence.LocationRoot> out=new ArrayList<PublicOwnGroupTaskFence.LocationRoot>();
        for(Object row:(List<?>)raw){
            if(row==null)throw new IOException("PUBLIC_TASK_LOCATION_ROOT_QUERY_INCOMPLETE");
            Object ids=field(row,"childTaskIds"),users=field(row,"childTaskUserIds");
            Object names=field(row,"childTaskNames"),bounds=field(row,"childTaskBounds");
            if(!(ids instanceof int[])||!(users instanceof int[])||!(names instanceof String[])
                    ||!(bounds instanceof android.graphics.Rect[]))throw new IOException("PUBLIC_TASK_LOCATION_CHILD_ARRAYS_UNAVAILABLE");
            android.graphics.Rect[] rectangles=(android.graphics.Rect[])bounds;int[][] geometry=new int[rectangles.length][];
            for(int i=0;i<rectangles.length;i++){
                android.graphics.Rect r=rectangles[i];
                if(r==null)throw new IOException("PUBLIC_TASK_LOCATION_CHILD_BOUNDS_UNAVAILABLE");
                geometry[i]=new int[]{r.left,r.top,r.right,r.bottom};
            }
            out.add(new PublicOwnGroupTaskFence.LocationRoot(integer(row,"taskId"),integer(row,"displayId"),integer(row,"userId"),
                    (int[])ids,(int[])users,(String[])names,geometry));
        }
        return new PublicOwnGroupTaskFence.Census(out);
    }


    /** One new Binder response, with independent location and strict identity
     * projections. The raw response never leaves this lexical, same-thread read.
     * Neither a later sample nor a mutation may borrow this object's contents. */
    static final class PublicTaskRead implements AutoCloseable {
        private Object raw,retiredRaw;
        private RetiredPrefix retiredPrefix;
        private boolean retiredClaimed;
        private final PublicOwnGroupTaskFence.Census locations;
        final long started;
        private final Thread owner=Thread.currentThread();
        private final LongSupplier source,clock;
        private final ProfileTaskPolicy.MonitorRead.Scope monitorScope;
        private long until;
        private boolean projected,closed;
        private PublicTaskRead(Object raw,long started,long originalDeadline,
                LongSupplier source,LongSupplier clock)throws Exception{
            this(raw,started,originalDeadline,source,clock,null);
        }
        private PublicTaskRead(Object raw,long started,long originalDeadline,
                LongSupplier source,LongSupplier clock,ProfileTaskPolicy.MonitorRead.Scope monitorScope)throws Exception{
            this.monitorScope=monitorScope;
            if(source==null||clock==null||started<0||originalDeadline<=started)
                throw new IOException("PUBLIC_TASK_READ_BINDING");
            this.raw=raw;this.started=started;this.until=originalDeadline;this.source=source;this.clock=clock;
            requireCurrent();locations=publicTaskLocationRows(raw);requireCurrent();
        }
        private void requireCurrent()throws IOException{
            if(closed||Thread.currentThread()!=owner)throw new IOException("PUBLIC_TASK_READ_RETIRED");
            until=Math.min(until,source.getAsLong());
            if(monitorScope!=null)until=Math.min(until,monitorScope.deadline());
            long now=clock.getAsLong();
            if(now<started||now>=until)throw new IOException("PROFILE_FOREGROUND_READ_DEADLINE");
        }
        long deadline(){
            if(closed||Thread.currentThread()!=owner)throw new IllegalStateException("PUBLIC_TASK_READ_RETIRED");
            until=Math.min(until,source.getAsLong());
            if(monitorScope!=null)until=Math.min(until,monitorScope.deadline());return until;
        }
        ProfileTaskPolicy.MonitorRead.Scope monitorScope()throws Exception{requireCurrent();return monitorScope;}
        PublicOwnGroupTaskFence.Census locations()throws Exception{requireCurrent();return locations;}
        ProfileTaskPolicy.Snapshot snapshot()throws Exception{return snapshot(false);}
        ProfileTaskPolicy.Snapshot snapshot(boolean shareRetiredBefore)throws Exception{
            requireCurrent();
            if(projected)throw new IOException("PUBLIC_TASK_READ_ALREADY_PROJECTED");
            projected=true;Object same=raw;raw=null;
            ProfileTaskPolicy.Snapshot value;
            if(shareRetiredBefore){
                retiredRaw=same;
                value=profileSnapshotRows(same,(original,target,began,deadline,clock,parser)->{
                    RetiredPrefix prefix=claimRetiredPrefix(began);
                    PublicRetiredForeignObservation.Read read=PublicRetiredForeignReader.read(
                            original,target,began,deadline,clock,parser,prefix);
                    prefix.requireCurrent();return read;
                });
            }else value=profileSnapshotRows(same);
            requireCurrent();return value;
        }
        private RetiredPrefix claimRetiredPrefix(long began)throws Exception{
            requireCurrent();
            if(!projected||retiredClaimed||retiredRaw==null||began!=started)
                throw new IOException("PUBLIC_TASK_RETIRED_PREFIX_REPLAY_OR_REBOUND");
            retiredClaimed=true;Object same=retiredRaw;retiredRaw=null;
            List<PublicRetiredForeignObservation.TaskRow> before=PublicRetiredForeignReader.taskRows(same);
            requireCurrent();retiredPrefix=new RetiredPrefix(this,before);return retiredPrefix;
        }
        /** Only the containing current Binder read can construct this prefix.
         * It never outlives that same-thread read or permits a second claim. */
        static final class RetiredPrefix {
            private final PublicTaskRead source;
            private boolean consumed;
            final List<PublicRetiredForeignObservation.TaskRow> before;
            private RetiredPrefix(PublicTaskRead source,List<PublicRetiredForeignObservation.TaskRow> before){
                this.source=source;this.before=java.util.Collections.unmodifiableList(new ArrayList<>(before));
            }
            void requireCurrent()throws Exception{
                source.requireCurrent();
                if(source.retiredPrefix!=this||!source.retiredClaimed)
                    throw new IOException("PUBLIC_TASK_RETIRED_PREFIX_CHANGED");
            }
            String consumeCurrentRecents(PublicRetiredForeignObservation.CurrentParser parser,
                    PublicOwnGroupPhysicalFence.RecentCensus original,long began)throws Exception{
                requireCurrent();
                if(consumed||parser==null||original==null||began!=source.started)
                    throw new IOException("PUBLIC_TASK_RETIRED_PREFIX_REPLAY_OR_REBOUND");
                consumed=true;String raw=parser.originalRecents(original);requireCurrent();
                if(raw==null||!ProfileIdentity.sha(raw).equals(original.rawSha256))
                    throw new IOException("PUBLIC_TASK_RETIRED_PREFIX_RECENTS_CHANGED");
                return raw;
            }
            long deadline()throws Exception{requireCurrent();return source.deadline();}
            ProfileTaskPolicy.MonitorRead.Scope monitorScope()throws Exception{requireCurrent();return source.monitorScope;}
        }
        @Override public void close(){
            if(closed||Thread.currentThread()!=owner)throw new IllegalStateException("PUBLIC_TASK_READ_RETIRED");
            closed=true;raw=null;retiredRaw=null;retiredPrefix=null;
        }
    }

    /** The caller's existing current-history interval is never rebased here. */
    static PublicTaskRead currentHistoryTaskRead(Object activityTasks,long began,
            long originalDeadline,LongSupplier deadline)throws Exception{
        if(deadline==null||began<0||began>Long.MAX_VALUE-1500||originalDeadline<=began)
            throw new IOException("PROFILE_CURRENT_HISTORY_PREFIX_BINDING");
        long now=SystemClock.elapsedRealtime();
        long until=Math.min(Math.min(originalDeadline,began+1500),deadline.getAsLong());
        if(now<began||now>=until)throw new IOException("PROFILE_FOREGROUND_READ_DEADLINE");
        Object raw=Class.forName("android.app.IActivityTaskManager")
                .getMethod("getAllRootTaskInfos").invoke(activityTasks);
        return new PublicTaskRead(raw,began,until,deadline,SystemClock::elapsedRealtime,null);
    }

    static PublicTaskRead publicTaskRead(Object activityTasks,LongSupplier deadline)throws Exception{
        return publicTaskRead(activityTasks,deadline,null);
    }
    static PublicTaskRead publicTaskRead(Object activityTasks,LongSupplier deadline,
            ProfileTaskPolicy.MonitorRead.Scope monitorScope)throws Exception{
        if(deadline==null)throw new IOException("PUBLIC_TASK_READ_BINDING");
        long began=SystemClock.elapsedRealtime(),until=deadline.getAsLong();
        if(began<0||began>=until)throw new IOException("PROFILE_FOREGROUND_READ_DEADLINE");
        Object raw=Class.forName("android.app.IActivityTaskManager").getMethod("getAllRootTaskInfos").invoke(activityTasks);
        return new PublicTaskRead(raw,began,until,deadline,SystemClock::elapsedRealtime,monitorScope);
    }

    /** Read-only Notes census: complete global child arrays and real TaskInfo fields
     * from this same ATM response. Existing organizer roots()/children()/rows()
     * contracts, including null refusal, are unchanged. */
    static final class ReadOnlyRootCensus {
        final ProfileTaskPolicy.Snapshot global;
        final List<BackgroundOwnedSingleTask.Task> displayRoots;
        ReadOnlyRootCensus(ProfileTaskPolicy.Snapshot global,List<BackgroundOwnedSingleTask.Task> roots){
            this.global=global;
            this.displayRoots=java.util.Collections.unmodifiableList(new ArrayList<BackgroundOwnedSingleTask.Task>(roots));
        }
    }
    ReadOnlyRootCensus readOnlyRootCensus()throws Exception{
        Object raw=allRoots.invoke(activityTasks);
        ProfileTaskPolicy.Snapshot global=profileSnapshotRows(raw);
        List<Object> selected=new ArrayList<Object>();
        for(Object row:(List<?>)raw)if(integer(row,"displayId")==display)selected.add(row);
        return new ReadOnlyRootCensus(global,rows(selected));
    }

    /** Read-only locator resolution. No organizer is registered and no launch,
     * transaction, task-id action, reparent or removal method is called. */
    static PublicPermissionControllerUi.Task readOnlyControllerTask(Object activityTasks,int task,int display,
            LongSupplier deadline)throws Exception{
        return readOnlyControllerTask(activityTasks,null,task,display,deadline);
    }
    static PublicPermissionControllerUi.Task readOnlyControllerTask(Object activityTasks,
            android.hardware.display.DisplayManager displays,int task,int display,LongSupplier deadline)throws Exception{
        if(task<=0||display<0||(display>1&&displays==null)||deadline==null||SystemClock.elapsedRealtime()>=deadline.getAsLong())
            throw new IOException("CONTROLLER_UI_QUERY_INVALID");
        Class<?> atm=Class.forName("android.app.IActivityTaskManager");
        Object raw=atm.getMethod("getAllRootTaskInfos").invoke(activityTasks);
        ProfileTaskPolicy.Snapshot global=profileSnapshotRows(raw);
        ProfileTaskPolicy.Leaf leaf=global.leaves.get(task);int rootId=leaf==null?task:leaf.parent;
        Object root=null;
        for(Object row:(List<?>)raw)if(integer(row,"taskId")==rootId){
            if(root!=null||integer(row,"displayId")!=display)throw new IOException("CONTROLLER_UI_GLOBAL_TASK_AMBIGUOUS");
            root=row;
        }
        if(root==null||(leaf!=null&&(leaf.display!=display||leaf.user!=0)))
            throw new IOException("CONTROLLER_UI_NOT_IN_GLOBAL_CENSUS");
        Class<?> tokenType=Class.forName("android.window.WindowContainerToken");
        Method binder=tokenType.getMethod("asBinder");Object selected=root;
        if(integer(root,"taskId")!=task){
            Object window=atm.getMethod("getWindowOrganizerController").invoke(activityTasks);
            Object organizer=Class.forName("android.window.IWindowOrganizerController").getMethod("getTaskOrganizerController").invoke(window);
            Method children=Class.forName("android.window.ITaskOrganizerController").getMethod("getChildTasks",tokenType,int[].class);
            List<Object> queue=new ArrayList<Object>();queue.add(root);Set<Integer> seen=new LinkedHashSet<Integer>();selected=null;
            for(int at=0;at<queue.size();at++){
                if(queue.size()>ProfileTaskPolicy.MAX_LEAVES||SystemClock.elapsedRealtime()>=deadline.getAsLong())
                    throw new IOException("CONTROLLER_UI_QUERY_BOUND");
                Object current=queue.get(at);int id=integer(current,"taskId");
                if(!seen.add(id)||integer(current,"displayId")!=display)throw new IOException("CONTROLLER_UI_TREE_AMBIGUOUS");
                if(id==task){if(selected!=null)throw new IOException("CONTROLLER_UI_TREE_AMBIGUOUS");selected=current;continue;}
                Object value=children.invoke(organizer,field(current,"token"),null);
                if(value==null)continue;
                if(!(value instanceof List)||((List<?>)value).size()>ProfileTaskPolicy.MAX_LEAVES)
                    throw new IOException("CONTROLLER_UI_CHILDREN_UNKNOWN");
                for(Object child:(List<?>)value){
                    if(child==null||integer(child,"parentTaskId")!=id)throw new IOException("CONTROLLER_UI_CHILD_PARENT_CHANGED");
                    queue.add(child);
                }
            }
        }
        if(selected==null||SystemClock.elapsedRealtime()>=deadline.getAsLong())throw new IOException("CONTROLLER_UI_TASK_NOT_FOUND");
        PublicPermissionControllerUi.Task value=readControllerTaskRow(selected,binder,displays);
        if(value.id!=task||value.display!=display||value.user!=0
                ||(leaf!=null&&value.id!=rootId&&value.parent!=leaf.parent))
            throw new IOException("CONTROLLER_UI_GLOBAL_TASK_DISAGREES");
        return value;
    }
    private static PublicPermissionControllerUi.Task readControllerTaskRow(Object row,Method tokenBinder,
            android.hardware.display.DisplayManager displays)throws Exception{
        Object token=field(row,"token"),binder=token==null?null:tokenBinder.invoke(token);
        if(!(binder instanceof IBinder))throw new IOException("CONTROLLER_UI_TASK_TOKEN_UNKNOWN");
        Object rawIntent=field(row,"baseIntent"),rawInfo=field(row,"topActivityInfo");
        if(!(rawIntent instanceof Intent)||!(rawInfo instanceof ActivityInfo))throw new IOException("CONTROLLER_UI_TASK_INFO_UNKNOWN");
        ActivityInfo info=(ActivityInfo)rawInfo;String top=component(field(row,"topActivity"));
        if(info.applicationInfo==null||info.packageName==null||info.name==null
                ||!info.packageName.equals(info.applicationInfo.packageName)||!(info.packageName+"/"+info.name).equals(top))
            throw new IOException("CONTROLLER_UI_TOP_UID_UNKNOWN");
        PublicPermissionControllerUi.BackgroundState background=null;
        if(integer(row,"displayId")>1){
            if(displays==null||(!PublicPermissionControllerUi.BACKGROUND_COMPONENT.equals(top)
                    &&!PublicPermissionControllerUi.COMPONENT.equals(top)))
                throw new IOException("CONTROLLER_UI_BACKGROUND_COMPONENT_REQUIRED");
            android.view.Display display=displays.getDisplay(integer(row,"displayId"));
            if(display==null)throw new IOException("CONTROLLER_UI_BACKGROUND_DISPLAY_MISSING");
            if(info.targetActivity!=null)throw new IOException("CONTROLLER_UI_BACKGROUND_ALIAS_REFUSED");
            background=new PublicPermissionControllerUi.BackgroundState(display.getDisplayId(),
                    (Integer)android.view.Display.class.getMethod("getType").invoke(display),display.getFlags(),
                    (String)android.view.Display.class.getMethod("getUniqueId").invoke(display),display.getName(),display.isValid(),
                    info.launchMode,info.taskAffinity,((Intent)rawIntent).getFlags());
        }
        return new PublicPermissionControllerUi.Task(integer(row,"taskId"),integer(row,"displayId"),integer(row,"userId"),
                integer(row,"parentTaskId"),integer(row,"effectiveUid"),info.applicationInfo.uid,integer(row,"numActivities"),binder,
                component(((Intent)rawIntent).getComponent()),component(field(row,"baseActivity")),top,
                component(field(row,"realActivity")),component(field(row,"origActivity")),bool(row,"isRunning"),bool(row,"isVisible"),background);
    }

    /** Full raw recent-task dump, before any profile display or organizer container exists. */
    static String profileRecents(LongSupplier deadline)throws Exception{
        long until=deadline.getAsLong();
        Object am=Class.forName("android.app.ActivityManager").getMethod("getService").invoke(null);
        if(!(am instanceof IInterface))throw new IOException("PROFILE_RECENTS_SERVICE_UNAVAILABLE");
        final IBinder binder=((IInterface)am).asBinder();
        if(binder==null)throw new IOException("PROFILE_RECENTS_SERVICE_UNAVAILABLE");
        BoundedFrameworkDump.Result read=BoundedFrameworkDump.read(binder,"recents",until,deadline,
                BackgroundOwnedSingleTask.MAX_DUMP_BYTES,new IOException("PROFILE_RECENTS_SIZE"),"HeptaProfileRecents");
        if(read.timedOut)throw new IOException("PROFILE_RECENTS_DEADLINE");
        if(read.failure!=null)throw new IOException("PROFILE_RECENTS_READ_FAILED",read.failure);
        until=Math.min(read.deadline,deadline.getAsLong());
        if(SystemClock.elapsedRealtime()>=until)throw new IOException("PROFILE_RECENTS_DEADLINE");
        String result=StandardCharsets.UTF_8.newDecoder().onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT).decode(ByteBuffer.wrap(read.bytes)).toString();
        until=Math.min(until,deadline.getAsLong());
        if(SystemClock.elapsedRealtime()>=until)throw new IOException("PROFILE_RECENTS_DEADLINE");
        return result;
    }

    /** Same bounded original Binder reader; no task/VD/input capability. */
    static String profileActivities(LongSupplier deadline)throws Exception{
        long until=deadline.getAsLong();
        Object am=Class.forName("android.app.ActivityManager").getMethod("getService").invoke(null);
        if(!(am instanceof IInterface))throw new IOException("PROFILE_ACTIVITIES_SERVICE_UNAVAILABLE");
        final IBinder binder=((IInterface)am).asBinder();
        if(binder==null)throw new IOException("PROFILE_ACTIVITIES_SERVICE_UNAVAILABLE");
        BoundedFrameworkDump.Result read=BoundedFrameworkDump.read(binder,"activities",until,deadline,
                BackgroundOwnedSingleTask.MAX_DUMP_BYTES,new IOException("PROFILE_ACTIVITIES_SIZE"),"HeptaProfileActivities");
        if(read.timedOut)throw new IOException("PROFILE_ACTIVITIES_DEADLINE");
        if(read.failure!=null)throw new IOException("PROFILE_ACTIVITIES_READ_FAILED",read.failure);
        until=Math.min(read.deadline,deadline.getAsLong());
        if(SystemClock.elapsedRealtime()>=until)throw new IOException("PROFILE_ACTIVITIES_DEADLINE");
        String result=StandardCharsets.UTF_8.newDecoder().onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT).decode(ByteBuffer.wrap(read.bytes)).toString();
        until=Math.min(until,deadline.getAsLong());
        if(SystemClock.elapsedRealtime()>=until)throw new IOException("PROFILE_ACTIVITIES_DEADLINE");
        return result;
    }

    @Override public Object newCookie(){return new Binder();}
    @Override public void guard() throws Exception {activeCheck.check();}
    @Override public List<BackgroundOwnedSingleTask.Task> roots() throws Exception {return rows(roots.invoke(organizer,display,null));}
    @Override public List<BackgroundOwnedSingleTask.Task> children(Object token) throws Exception {
        return rows(children.invoke(organizer,wrapper(token),null));
    }
    @Override public void createRoot(Object cookie) throws Exception {
        activeCheck.check();create.invoke(organizer,display,fullscreen,(IBinder)cookie,false);
    }
    @Override public void reparentEmpty(Object child,Object parent) throws Exception {
        activeCheck.check();Object transaction=transactionType.getConstructor().newInstance();
        reparent.invoke(transaction,wrapper(child),wrapper(parent),false);
        apply.invoke(windowOrganizer,transaction);
    }
    @Override public void bindLaunch(Object root,int rootId,Object cookie) throws Exception {
        setTask.invoke(options,rootId);setRoot.invoke(options,wrapper(root));setCookie.invoke(options,(IBinder)cookie);
        ActivityOptions roundtrip=(ActivityOptions)ActivityOptions.class.getMethod("fromBundle",android.os.Bundle.class)
            .invoke(null,options.toBundle());
        Object actualRoot=ActivityOptions.class.getMethod("getLaunchRootTask").invoke(roundtrip);
        Object actualCookie=ActivityOptions.class.getMethod("getLaunchCookie").invoke(roundtrip);
        int actualTask=((Integer)ActivityOptions.class.getMethod("getLaunchTaskId").invoke(roundtrip)).intValue();
        if(actualTask!=rootId||actualRoot==null||!root.equals(tokenBinder.invoke(actualRoot))
            ||!cookie.equals(actualCookie)||roundtrip.getLaunchDisplayId()!=display)
            throw new IOException("OWNED_TASK_OPTIONS_ROUNDTRIP_MISMATCH");
    }
    @Override public void removeOwnedLeaf(Object token) throws Exception {
        locationCheck.check();Object transaction=transactionType.getConstructor().newInstance();
        // AOSP REMOVE_TASK requests killProcess=true and removes recents. The proof records this.
        // Only the coordinator's new, fully-bound leaf token reaches this operation.
        remove.invoke(transaction,wrapper(token));apply.invoke(windowOrganizer,transaction);
    }
    /** The final guard runs after package/Binder preparation, immediately before the actual effect. */
    void removeOwnedLeaf(Object token,Check finalCheck) throws Exception {
        locationCheck.check();Object transaction=transactionType.getConstructor().newInstance();
        remove.invoke(transaction,wrapper(token));finalCheck.check();apply.invoke(windowOrganizer,transaction);
    }
    /** Normal privileged IATM API, admitted only by this owner's unforgeable
     * once-only permit. Android exposes no atomic task-ID compare-and-swap. */
    void removeOwnedDetachedRecent(ProfileOwnedTask.DetachedRecentPermit permit,ProfileOwnedTask.Platform actual)throws Exception{
        if(permit==null||actual==null||android.os.Process.myUid()!=0)
            throw new IOException("OWNED_RECENT_ADMIN_PERMIT_REQUIRED");
        locationCheck.check();
        Method method=Class.forName("android.app.IActivityTaskManager").getMethod("removeTask",int.class);
        int id=permit.claim(actual);
        Object returned=method.invoke(activityTasks,id);
        permit.returned(actual,Boolean.TRUE.equals(returned));
    }
    boolean deleteOwnedContainer(Object token,Check finalCheck) throws Exception {
        locationCheck.check();Object actual=wrapper(token);finalCheck.check();
        return Boolean.TRUE.equals(delete.invoke(organizer,actual));
    }
    @Override public boolean deleteOwnedContainer(Object token) throws Exception {
        locationCheck.check();return Boolean.TRUE.equals(delete.invoke(organizer,wrapper(token)));
    }
    @Override public Set<Integer> liveTaskIds() throws Exception {return taskIds(false);}
    @Override public Set<Integer> liveLeafTaskIds() throws Exception {return taskIds(true);}
    @Override public String activitiesDump() throws Exception {return dump("activities");}
    @Override public String recentsDump() throws Exception {return dump("recents");}

    private Object wrapper(Object binder) throws IOException {
        Object wrapper=tokenWrappers.get(binder);
        if(wrapper==null)throw new IOException("OWNED_TASK_TOKEN_NOT_OBSERVED");return wrapper;
    }
    private Set<Integer> taskIds(boolean onlyLeaves) throws Exception {
        Object value=allRoots.invoke(activityTasks);
        if(!(value instanceof List)||((List<?>)value).size()>256)throw new IOException("OWNED_GLOBAL_TASK_QUERY_INCOMPLETE");
        Set<Integer> result=new LinkedHashSet<Integer>(),leafIds=new LinkedHashSet<Integer>();int count=0;
        for(Object root:(List<?>)value){
            if(root==null)throw new IOException("OWNED_GLOBAL_TASK_QUERY_INCOMPLETE");
            int id=integer(root,"taskId");if(id<=0)throw new IOException("OWNED_GLOBAL_TASK_ID_INVALID");
            if(!onlyLeaves)result.add(id);
            Object ids=field(root,"childTaskIds");
            if(!(ids instanceof int[]))throw new IOException("OWNED_GLOBAL_TASK_CHILDREN_UNKNOWN");
            for(int child:(int[])ids){
                if(child<=0||!leafIds.add(child)||++count>2048)throw new IOException("OWNED_GLOBAL_LEAF_IDS_INVALID");
                result.add(child);
            }
        }
        return result;
    }
    private List<BackgroundOwnedSingleTask.Task> rows(Object value) throws Exception {
        if(!(value instanceof List)||((List<?>)value).size()>2048)throw new IOException("OWNED_TASK_ROWS_UNAVAILABLE");
        ArrayList<BackgroundOwnedSingleTask.Task> out=new ArrayList<BackgroundOwnedSingleTask.Task>();
        for(Object row:(List<?>)value){
            if(row==null)throw new IOException("OWNED_TASK_ROW_NULL");
            Object token=field(row,"token");Object binder=token==null?null:tokenBinder.invoke(token);
            if(!(binder instanceof IBinder))throw new IOException("OWNED_TASK_TOKEN_INVALID");
            tokenWrappers.put(binder,token);
            Object rawCookies=field(row,"launchCookies");
            if(!(rawCookies instanceof List)||((List<?>)rawCookies).size()>128)throw new IOException("OWNED_TASK_COOKIES_INVALID");
            ArrayList<Object> cookies=new ArrayList<Object>();
            for(Object c:(List<?>)rawCookies){if(!(c instanceof IBinder))throw new IOException("OWNED_TASK_COOKIE_INVALID");cookies.add(c);}
            Object rawIntent=field(row,"baseIntent");
            if(!(rawIntent instanceof Intent))throw new IOException("OWNED_TASK_BASE_INTENT_UNKNOWN");
            Object rawInfo=field(row,"topActivityInfo");int topUid=-1;
            String top=component(field(row,"topActivity"));
            if(rawInfo!=null){
                if(!(rawInfo instanceof ActivityInfo))throw new IOException("OWNED_TASK_TOP_INFO_INVALID");
                ActivityInfo info=(ActivityInfo)rawInfo;
                if(info.applicationInfo==null||info.packageName==null||info.name==null
                    ||!info.packageName.equals(info.applicationInfo.packageName)
                    ||!(info.packageName+"/"+info.name).equals(top)&&!profileAliasTop(info,top))
                    throw new IOException("OWNED_TASK_TOP_INFO_IDENTITY_INVALID");
                topUid=info.applicationInfo.uid;
            }else if(top!=null)throw new IOException("OWNED_TASK_TOP_UID_UNKNOWN");
            out.add(new BackgroundOwnedSingleTask.Task(integer(row,"taskId"),integer(row,"displayId"),
                integer(row,"userId"),integer(row,"parentTaskId"),integer(row,"effectiveUid"),topUid,
                integer(row,"numActivities"),binder,cookies,component(((Intent)rawIntent).getComponent()),
                component(field(row,"baseActivity")),top,component(field(row,"realActivity")),
                component(field(row,"origActivity")),bool(row,"isRunning"),bool(row,"isVisible")));
        }
        return out;
    }
    /** Only the selected ordinary-profile alias may explain this framework
     * name difference; raw targetActivity text alone never grants the join. */
    private boolean profileAliasTop(ActivityInfo info,String top)throws Exception{
        if(!(profileTarget instanceof ExplicitProfileTarget)||profileLaunchActivity==null)return false;
        return profileAliasTop(profileTarget,profileLaunchActivity.get(),info,top);
    }
    static boolean profileAliasTop(ProfileInstallation profileTarget,ProfileTaskPolicy.Activity current,
            ActivityInfo info,String top)throws Exception{
        if(!(profileTarget instanceof ExplicitProfileTarget))return false;
        if(current==null||!current.isAlias())return false;
        current.requireIdentity(profileTarget);
        if(!current.realComponent().equals(top))return false;
        ProfileTaskPolicy.Activity observed=ProfilePackages.activityFacts(info,current.forbiddenMask);
        if(current.sameDeclared(observed))return true;
        // ActivityRecord qualifies a runtime alias affinity with its full UID.
        // Only that exact namespace is equivalent; all other declaration facts
        // still pass the original complete comparison. Neither source is mutated.
        if(current.affinity==null||observed.affinity==null
                ||!ProfileTaskAffinity.normalize(current.uid,current.affinity).equals(observed.affinity))return false;
        return current.sameDeclared(new ProfileTaskPolicy.Activity(observed.packageName,observed.component,
                observed.uid,observed.launchMode,observed.documentMode,observed.flags,observed.forbiddenMask,
                observed.enabled,observed.applicationEnabled,observed.exported,observed.targetActivity,
                observed.permission,observed.sourceDir,current.affinity));
    }
    private static Object field(Object row,String name) throws Exception {return row.getClass().getField(name).get(row);}
    private static int integer(Object row,String name) throws Exception {Object value=field(row,name);if(!(value instanceof Integer))throw new IOException("OWNED_TASK_FIELD_NOT_INTEGER");return (Integer)value;}
    private static boolean bool(Object row,String name) throws Exception {Object value=field(row,name);if(!(value instanceof Boolean))throw new IOException("OWNED_TASK_FIELD_NOT_BOOLEAN");return (Boolean)value;}
    private static String component(Object value) throws IOException {
        if(value==null)return null;if(!(value instanceof ComponentName))throw new IOException("OWNED_TASK_COMPONENT_INVALID");
        ComponentName c=(ComponentName)value;return c.getPackageName()+"/"+c.getClassName();
    }

    private String dump(String command) throws Exception {
        long remaining=deadline.getAsLong()-SystemClock.elapsedRealtime();
        if(remaining<=0)throw new IOException("OWNED_TASK_DUMP_DEADLINE");
        final ParcelFileDescriptor[] pipe=ParcelFileDescriptor.createPipe();
        final ByteArrayOutputStream bytes=new ByteArrayOutputStream();
        final AtomicReference<Throwable> failure=new AtomicReference<Throwable>();
        Thread reader=new Thread(()->{
            try(ParcelFileDescriptor.AutoCloseInputStream in=new ParcelFileDescriptor.AutoCloseInputStream(pipe[0])){
                byte[] buffer=new byte[8192];int n;
                while((n=in.read(buffer))!=-1){
                    if(bytes.size()+n>BackgroundOwnedSingleTask.MAX_DUMP_BYTES)throw new IOException("OWNED_TASK_DUMP_SIZE");
                    bytes.write(buffer,0,n);
                }
            }catch(Throwable e){failure.set(e);}
        },"HeptaOwnedTaskDump");
        reader.setDaemon(true);reader.start();
        try {
            activityManager.dump(pipe[1].getFileDescriptor(),new String[]{"-a",command});
        } finally {pipe[1].close();}
        remaining=deadline.getAsLong()-SystemClock.elapsedRealtime();
        if(remaining>0)reader.join(remaining);
        if(reader.isAlive()) {pipe[0].close();throw new IOException("OWNED_TASK_DUMP_DEADLINE");}
        if(failure.get()!=null)throw new IOException("OWNED_TASK_DUMP_READ_FAILED",failure.get());
        return StandardCharsets.UTF_8.newDecoder().onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT).decode(ByteBuffer.wrap(bytes.toByteArray())).toString();
    }
}
