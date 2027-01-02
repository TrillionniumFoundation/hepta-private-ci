package org.trillionnium.hepta.background;

import android.content.Context;
import android.hardware.display.DisplayManager;
import android.os.IBinder;
import android.os.Looper;
import android.os.SystemClock;
import android.system.ErrnoException;
import android.system.Os;
import android.system.OsConstants;
import android.system.StructStat;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileDescriptor;
import java.io.IOException;
import java.util.Arrays;
import java.util.Map;
import java.util.TreeMap;
import java.util.concurrent.atomic.AtomicBoolean;
import org.json.JSONObject;
import org.json.JSONArray;

/** Independent absence checker for the explicit model task domain. No task removal,
 * display creation/release, input, process signal or journal write exists here.
 * The exact pending private record is read twice; all shared task/history/process
 * parsers remain complete and reject unknown observations.
 */
public final class GeneralAppRecoveryMain {
    private GeneralAppRecoveryMain(){}
    private static void need(boolean b,String code)throws Exception{GeneralAppContract.need(b,code);}
    public static void main(String[] args){
        final AtomicBoolean emitted=new AtomicBoolean();final ProfileRecoveryBootCount bootReader=new ProfileRecoveryBootCount(SystemClock::elapsedRealtime);
        String request=null;int exit=70;
        try{
            boolean completedRequest=args.length==12&&"--completed-origin-sha256".equals(args[10]);
            boolean retiredRequest=args.length==12&&"--retired-owner-origin-sha256".equals(args[10]);
            boolean neverRequest=args.length==12&&"--never-effective-origin-sha256".equals(args[10]);
            need((args.length==10||(completedRequest||neverRequest||retiredRequest)&&ProfileIdentity.hash(args[11]))
                    &&"--owner-uid".equals(args[0])&&"--journal-sha256".equals(args[2])&&"--request-id".equals(args[4])
                    &&"--started".equals(args[6])&&"--boot".equals(args[8])&&android.os.Process.myUid()==0,"GENERAL_RECOVERY_ARGUMENTS");
            int owner=Integer.parseInt(args[1]),requestBoot=Integer.parseInt(args[9]);request=args[5];String hash=args[3];
            long started=Long.parseLong(args[7]),deadline=Math.addExact(started,GeneralAppContract.LIMIT_MS);
            need(owner>=10000&&owner<90000&&ProfileIdentity.hash(hash)&&ProfileIdentity.uuid(request)&&requestBoot>=0
                    &&SystemClock.elapsedRealtime()>=started&&SystemClock.elapsedRealtime()<deadline,"GENERAL_RECOVERY_REQUEST");
            final String requestId=request;
            Thread watchdog=new Thread(()->{
                while(SystemClock.elapsedRealtime()<deadline){try{Thread.sleep(Math.max(1,Math.min(100,deadline-SystemClock.elapsedRealtime())));}catch(InterruptedException ignored){}}
                try{bootReader.abortForDeadline();}finally{failure(emitted,requestId,"GENERAL_RECOVERY_DEADLINE");Runtime.getRuntime().halt(70);}
            },"HeptaExplicitAbsenceDeadline");watchdog.setDaemon(true);watchdog.start();
            if(Looper.getMainLooper()==null)Looper.prepareMainLooper();Object thread=Class.forName("android.app.ActivityThread").getMethod("systemMain").invoke(null);
            Context system=(Context)thread.getClass().getMethod("getSystemContext").invoke(thread);Context shell=system.createPackageContext("com.android.shell",0);
            android.content.pm.ApplicationInfo app=shell.getPackageManager().getApplicationInfo("org.trillionnium.hepta.local",0);
            need(app.uid==owner&&app.dataDir!=null,"GENERAL_RECOVERY_CONTROLLER_UID");
            File root=new File(app.dataDir,"files").getCanonicalFile();StructStat rootStat=Os.lstat(root.getPath());
            need(OsConstants.S_ISDIR(rootStat.st_mode)&&rootStat.st_uid==owner,"GENERAL_RECOVERY_PRIVATE_ROOT");
            File path=new File(root,GeneralAppContract.JOURNAL);byte[] original=privateFile(path,owner,deadline);
            need(hash.equals(GeneralAppContract.sha(original)),"GENERAL_RECOVERY_ORIGINAL_CHANGED");
            GeneralAppContract.Lease lease=new GeneralAppContract.Lease(original,owner);
            int boot=bootReader.read(deadline);need(boot==requestBoot,"GENERAL_RECOVERY_BOOT_CHANGED");
            GeneralAppCompletedRecovery.Origin completed=null;GeneralAppNeverEffectiveOrigin never=null;
            GeneralAppRetiredOwnerRecovery.Origin retired=null;
            if(retiredRequest)retired=retiredOwnerOrigin(root,lease,request,args[11],owner,boot,deadline);
            else if(completedRequest)completed=completedOrigin(root,lease,request,args[11],owner,boot,deadline);
            else{
                lease.requireExpired(boot,SystemClock.elapsedRealtime());
                if(neverRequest)never=neverOrigin(root,lease,request,args[11],owner,boot,deadline);
            }
            JSONObject controller=RecoveryControllerIdentity.read(shell,owner,deadline);
            Object atm=Class.forName("android.app.ActivityTaskManager").getMethod("getService").invoke(null);
            Object wm=Class.forName("android.view.WindowManagerGlobal").getMethod("getWindowManagerService").invoke(null);
            DisplayManager dm=(DisplayManager)shell.getSystemService(Context.DISPLAY_SERVICE);need(atm!=null&&wm!=null&&dm!=null,"GENERAL_RECOVERY_SERVICES");
            ProfilePackages packages=new ProfilePackages(shell);AndroidProc proc=new AndroidProc(started,deadline,lease.task);
            JSONObject before=never==null?sample(lease,packages,proc,atm,wm,dm,started,deadline,true):
                    neverSample(lease,never,packages,proc,atm,wm,dm,started,deadline,true);
            JSONObject after=never==null?sample(lease,packages,proc,atm,wm,dm,started,deadline,false):
                    neverSample(lease,never,packages,proc,atm,wm,dm,started,deadline,false);
            need(before.getJSONObject("physical").toString().equals(after.getJSONObject("physical").toString()),"GENERAL_RECOVERY_PHYSICAL_IDENTITY_CHANGED");
            need(controller.toString().equals(RecoveryControllerIdentity.read(shell,owner,deadline).toString()),"GENERAL_RECOVERY_CONTROLLER_CHANGED");
            need(Arrays.equals(original,privateFile(path,owner,deadline)),"GENERAL_RECOVERY_ORIGINAL_CHANGED");
            if(completed!=null)need(completed.sha256.equals(completedOrigin(root,lease,request,args[11],owner,boot,deadline).sha256),"GENERAL_COMPLETED_ORIGIN_CHANGED");
            if(retired!=null)need(retired.sha256.equals(retiredOwnerOrigin(root,lease,request,args[11],owner,boot,deadline).sha256),"GENERAL_RETIRED_OWNER_ORIGIN_CHANGED");
            if(never!=null)need(never.sha256.equals(neverOrigin(root,lease,request,args[11],owner,boot,deadline).sha256),"GENERAL_NEVER_EFFECTIVE_ORIGIN_CHANGED");
            need(bootReader.read(deadline)==boot&&SystemClock.elapsedRealtime()<deadline,"GENERAL_RECOVERY_FINAL_CLOCK");
            JSONObject proof;
            if(never!=null){
                proof=new JSONObject().put("schema",GeneralAppNeverEffectiveRecovery.SCHEMA).put("request_id",request).put("task_id",lease.task)
                        .put("generation",lease.generation).put("owner_uid",owner).put("journal_sha256",hash).put("target_sha256",lease.target.sha256)
                        .put("scope_sha256",lease.scope.sha256).put("current_boot_count",boot).put("request_started_elapsed_ms",started)
                        .put("finished_elapsed_ms",SystemClock.elapsedRealtime()).put("deadline_elapsed_ms",deadline)
                        .put("never_effective_origin_sha256",never.sha256).put("before",before).put("after",after).put("current_controller",controller)
                        .put("physical_presentation_deltas",GeneralAppPhysicalObservation.between(before.getJSONObject("observation").getJSONObject("physical_observation"),
                                after.getJSONObject("observation").getJSONObject("physical_observation")))
                        .put("physical_device_identity_unchanged",true).put("current_generation_resources_absent",true)
                        .put("selected_target_history_absence_claimed",false).put("original_cleanup_known",false).put("reservation_may_retire",true)
                        .put("historical_cleanup_rewritten",false).put("automatic_resume",false).put("grants_action_authority",false);
                GeneralAppNeverEffectiveRecovery.requireRecovery(proof,lease,never,request,boot,started,SystemClock.elapsedRealtime());
            }else{
            proof=new JSONObject().put("schema",retired!=null?GeneralAppRetiredOwnerRecovery.RECOVERY_SCHEMA:completed==null?GeneralAppContract.RECOVERY_SCHEMA:GeneralAppCompletedRecovery.RECOVERY_SCHEMA).put("request_id",request).put("task_id",lease.task)
                    .put("generation",lease.generation).put("owner_uid",owner).put("journal_sha256",hash).put("target_sha256",lease.target.sha256)
                    .put("scope_sha256",lease.scope.sha256).put("current_boot_count",boot).put("request_started_elapsed_ms",started)
                    .put("finished_elapsed_ms",SystemClock.elapsedRealtime()).put("deadline_elapsed_ms",deadline)
                    .put("before",before).put("after",after).put("current_controller",controller)
                    .put("physical_presentation_deltas",GeneralAppPhysicalObservation.between(before.getJSONObject("physical_observation"),after.getJSONObject("physical_observation")))
                    .put("current_absence_verified",true).put("physical_device_identity_unchanged",true)
                    .put("historical_cleanup_rewritten",false).put("automatic_resume",false).put("grants_action_authority",false).put("cleanup_known",true);
            if(retired!=null){proof.put("retired_owner_origin_sha256",retired.sha256);
                GeneralAppRetiredOwnerRecovery.requireRecovery(proof,lease,retired,request,boot,started,SystemClock.elapsedRealtime());}
            else if(completed==null)GeneralAppContract.requireRecovery(proof,lease,request,boot,started,SystemClock.elapsedRealtime());
            else{proof.put("completed_origin_sha256",completed.sha256);
                GeneralAppCompletedRecovery.requireRecovery(proof,lease,completed,request,boot,started,SystemClock.elapsedRealtime());}
            }
            need(SystemClock.elapsedRealtime()<deadline,"GENERAL_RECOVERY_FINAL_CLOCK");
            emit(emitted,proof);exit=0;
        }catch(Throwable failure){String code=failure.getMessage();if(code==null||!code.matches("[A-Z0-9_]{1,96}"))code="GENERAL_RECOVERY_UNAVAILABLE";failure(emitted,request,code,failure);}
        System.exit(exit);
    }
    private static JSONObject neverSample(GeneralAppContract.Lease lease,GeneralAppNeverEffectiveOrigin origin,
            ProfilePackages pm,AndroidProc proc,Object atm,Object wm,DisplayManager dm,long started,long deadline,boolean first)throws Exception{
        long began=SystemClock.elapsedRealtime();
        JSONObject processes=first?ProfileRecoveryProcesses.captureBusiness(proc,android.os.Process.myPid(),lease.ownerUid,lease.generation,started,deadline):null;
        ProfilePackages.Readback target=pm.readBound(lease.target,true,deadline);need(lease.target.same(target.target),"GENERAL_RECOVERY_TARGET_CHANGED");
        JSONObject displayBefore=displays(lease);
        JSONObject observation=PublicOwnGroupPhysicalReader.readGeneralAppNeverEffective(atm,wm,dm,lease,origin,()->deadline);
        JSONObject displayAfter=displays(lease);
        Map<Integer,String> identity=GeneralAppPhysicalObservation.recordedDeviceIdentities(observation.getJSONObject("physical_observation"));
        JSONObject physical=new JSONObject().put("0",identity.get(0)).put("1",identity.get(1));
        if(!first)processes=ProfileRecoveryProcesses.captureBusiness(proc,android.os.Process.myPid(),lease.ownerUid,lease.generation,started,deadline);
        long end=SystemClock.elapsedRealtime();need(end<deadline,"GENERAL_RECOVERY_DEADLINE");
        JSONObject preserved=GeneralAppNeverEffectiveObservation.validate(observation,lease,origin,began,end);
        need(SystemClock.elapsedRealtime()<deadline,"GENERAL_RECOVERY_DEADLINE");
        return new JSONObject().put("started_elapsed_ms",began).put("finished_elapsed_ms",SystemClock.elapsedRealtime())
                .put("processes",processes).put("displays_before",displayBefore).put("displays_after",displayAfter)
                .put("physical",physical).put("observation",observation).put("preserved_history",preserved)
                .put("model_workers_absent",true).put("model_task_id",lease.task);
    }
    private static JSONObject sample(GeneralAppContract.Lease lease,ProfilePackages pm,AndroidProc proc,Object atm,Object wm,
            DisplayManager dm,long started,long deadline,boolean first)throws Exception{
        long began=SystemClock.elapsedRealtime();JSONObject processes=first?ProfileRecoveryProcesses.captureBusiness(proc,android.os.Process.myPid(),lease.ownerUid,lease.generation,started,deadline):null;
        ProfilePackages.Readback target=pm.readBound(lease.target,true,deadline);need(lease.target.same(target.target),"GENERAL_RECOVERY_TARGET_CHANGED");
        ProfileTaskPolicy.Snapshot live=ProfileTaskPlatform.targetSnapshot(atm,lease.target,target.activity,()->deadline);live.requireDedicatedEmpty(lease.target);
        for(ProfileTaskPolicy.Root root:live.roots)need(root.display!=lease.display,"GENERAL_RECOVERY_OLD_DISPLAY_TASK_PRESENT");
        for(ProfileTaskPolicy.Leaf leaf:live.leaves.values())need(leaf.display!=lease.display,"GENERAL_RECOVERY_OLD_DISPLAY_TASK_PRESENT");
        JSONObject liveProof=liveEvidence(live,lease.target);
        long recentAt=SystemClock.elapsedRealtime();String raw=BackgroundTaskOrganizer.profileRecents(()->deadline);
        PublicProfileRecentHistory.Snapshot history=PublicProfileRecentHistory.currentAbsence(raw,lease.target,live,recentAt,deadline,SystemClock::elapsedRealtime);
        JSONObject display=displays(lease);GeneralAppPhysicalObservation physicalRead=PublicOwnGroupPhysicalReader.readGeneralAppRecoveryObservation(wm,dm,lease.target,()->deadline);
        Map<Integer,String> physical=physicalRead.deviceIdentities();
        if(!first)processes=ProfileRecoveryProcesses.captureBusiness(proc,android.os.Process.myPid(),lease.ownerUid,lease.generation,started,deadline);
        need(SystemClock.elapsedRealtime()<deadline,"GENERAL_RECOVERY_DEADLINE");
        JSONObject devices=new JSONObject();devices.put("0",physical.get(0));devices.put("1",physical.get(1));
        return new JSONObject().put("started_elapsed_ms",began).put("finished_elapsed_ms",SystemClock.elapsedRealtime())
                .put("processes",processes).put("displays",display).put("physical",devices)
                .put("physical_observation",physicalRead.evidence())
                .put("live",liveProof).put("recents",new JSONObject(history.evidence()))
                .put("model_workers_absent",true).put("model_task_id",lease.task);
    }
    private static JSONObject liveEvidence(ProfileTaskPolicy.Snapshot snapshot,ProfileInstallation target)throws Exception{
        snapshot.requireDedicatedEmpty(target);TreeMap<Integer,String> roots=new TreeMap<Integer,String>(),leaves=new TreeMap<Integer,String>();
        for(ProfileTaskPolicy.Root row:snapshot.roots)roots.put(row.id,row.id+":"+row.display+":"+row.user+":"+row.activities+":"+row.visible+":"+row.base+":"+row.top);
        for(ProfileTaskPolicy.Leaf row:snapshot.leaves.values())leaves.put(row.id,row.id+":"+row.parent+":"+row.display+":"+row.user+":"+row.name);
        StringBuilder canonical=new StringBuilder("roots\n");for(String row:roots.values())canonical.append(row).append('\n');canonical.append("leaves\n");
        for(String row:leaves.values())canonical.append(row).append('\n');
        return new JSONObject().put("complete",true).put("root_count",roots.size()).put("leaf_count",leaves.size())
                .put("snapshot_sha256",ProfileIdentity.sha(canonical.toString())).put("target_user_id",target.profile.userId)
                .put("target_task_ids",new JSONArray()).put("all_task_ids",new JSONArray(new java.util.TreeSet<Integer>(snapshot.allIds)))
                .put("recorded_display_empty",true);
    }
    private static JSONObject displays(GeneralAppContract.Lease lease)throws Exception{
        Object binder=Class.forName("android.os.ServiceManager").getMethod("getService",String.class).invoke(null,"display");need(binder instanceof IBinder,"GENERAL_RECOVERY_DISPLAY_SERVICE");
        Class<?> api=Class.forName("android.hardware.display.IDisplayManager"),info=Class.forName("android.view.DisplayInfo");
        Object service=Class.forName("android.hardware.display.IDisplayManager$Stub").getMethod("asInterface",IBinder.class).invoke(null,binder);
        java.lang.reflect.Method ids=api.getMethod("getDisplayIds",boolean.class),get=api.getMethod("getDisplayInfo",int.class);
        Object raw=ids.invoke(service,true);need(raw instanceof int[],"GENERAL_RECOVERY_DISPLAY_CENSUS");int[] values=(int[])raw;
        need(values.length>=2&&values.length<=256,"GENERAL_RECOVERY_DISPLAY_BOUND");Map<Integer,String> rows=new TreeMap<Integer,String>();
        for(int id:values){Object d=get.invoke(service,id);need(id>=0&&info.isInstance(d)&&info.getField("displayId").getInt(d)==id,"GENERAL_RECOVERY_DISPLAY_UNKNOWN");
            String name=(String)info.getField("name").get(d),unique=(String)info.getField("uniqueId").get(d);
            need(id!=lease.display&&!("hepta-bg-"+lease.generation).equals(name),"GENERAL_RECOVERY_DISPLAY_PRESENT");
            need(name!=null&&unique!=null&&name.length()<=512&&unique.length()<=1024&&rows.put(id,id+":"+name+":"+unique)==null,"GENERAL_RECOVERY_DISPLAY_IDENTITY");
        }
        need(rows.containsKey(0)&&rows.containsKey(1)&&Arrays.equals(values,(int[])ids.invoke(service,true)),"GENERAL_RECOVERY_DISPLAY_CENSUS_CHANGED");
        return new JSONObject().put("complete",true).put("include_disabled",true).put("count",rows.size()).put("exact_name_absent",true)
                .put("recorded_id_absent",true).put("snapshot_sha256",ProfileIdentity.sha(rows.toString()));
    }
    private static GeneralAppRetiredOwnerRecovery.Origin retiredOwnerOrigin(File root,GeneralAppContract.Lease lease,String request,
            String expected,int owner,int boot,long deadline)throws Exception{
        File parent=privateDirectory(new File(root,"general-app-v1"),owner);
        File task=privateDirectory(new File(parent,lease.task),owner);
        File attempt=privateDirectory(new File(task,"recovery-"+request),owner);
        byte[] bytes=privateFile(new File(attempt,"retired-owner-origin.json"),owner,deadline,GeneralAppRetiredOwnerRecovery.MAX_ORIGIN);
        need(expected.equals(GeneralAppContract.sha(bytes)),"GENERAL_RETIRED_OWNER_ORIGIN_CHANGED");
        return GeneralAppRetiredOwnerRecovery.read(bytes,lease,boot,SystemClock.elapsedRealtime(),
                (name,max)->privateFile(new File(task,name),owner,deadline,max));
    }
    private static GeneralAppNeverEffectiveOrigin neverOrigin(File root,GeneralAppContract.Lease lease,String request,
            String expected,int owner,int boot,long deadline)throws Exception{
        File parent=privateDirectory(new File(root,"general-app-v1"),owner);
        File task=privateDirectory(new File(parent,lease.task),owner);
        File attempt=privateDirectory(new File(task,"recovery-"+request),owner);
        byte[] bytes=privateFile(new File(attempt,"never-effective-origin.json"),owner,deadline,GeneralAppNeverEffectiveOrigin.MAX_ORIGIN);
        need(expected.equals(GeneralAppContract.sha(bytes)),"GENERAL_NEVER_EFFECTIVE_ORIGIN_CHANGED");
        return GeneralAppNeverEffectiveOrigin.read(bytes,lease,boot,SystemClock.elapsedRealtime(),
                (name,max)->neverOriginal(root,task,attempt,lease,name,max,owner,deadline));
    }
    private static byte[] neverOriginal(File root,File task,File attempt,GeneralAppContract.Lease lease,
            String name,int maximum,int owner,long deadline)throws Exception{
        GeneralAppNeverEffectiveOrigin.bound(name);
        if(GeneralAppHcsnPreNativeEvidence.CONFIG_FILE.equals(name))
            return privateFile(new File(attempt,name),owner,deadline,maximum);
        if(GeneralAppHcsnPreNativeEvidence.CLEANUP_FILE.equals(name)){
            File runs=privateDirectory(new File(root,"hcsn-model-runs-v1"),owner);
            File run=privateDirectory(new File(runs,GeneralAppHcsnPreNativeEvidence.workerGeneration(lease)),owner);
            return privateFile(new File(run,"LEASED-HTP-CLEANUP.json"),owner,deadline,maximum);
        }
        return privateFile(new File(task,name),owner,deadline,maximum);
    }
    private static GeneralAppCompletedRecovery.Origin completedOrigin(File root,GeneralAppContract.Lease lease,String request,
            String expected,int owner,int boot,long deadline)throws Exception{
        File parent=privateDirectory(new File(root,"general-app-v1"),owner);
        File task=privateDirectory(new File(parent,lease.task),owner);
        File attempt=privateDirectory(new File(task,"recovery-"+request),owner);
        byte[] bytes=privateFile(new File(attempt,"completed-broker-origin.json"),owner,deadline,GeneralAppCompletedRecovery.MAX_ORIGIN);
        need(expected.equals(GeneralAppContract.sha(bytes)),"GENERAL_COMPLETED_ORIGIN_CHANGED");
        return GeneralAppCompletedRecovery.read(bytes,lease,boot,SystemClock.elapsedRealtime(),
                (name,max)->privateFile(new File(task,name),owner,deadline,max));
    }
    private static File privateDirectory(File path,int owner)throws Exception{
        need(path.getCanonicalFile().equals(path),"GENERAL_COMPLETED_PRIVATE_DIRECTORY_PATH");StructStat stat=Os.lstat(path.getPath());
        need(OsConstants.S_ISDIR(stat.st_mode)&&stat.st_uid==owner&&(stat.st_mode&0777)==0700,"GENERAL_COMPLETED_PRIVATE_DIRECTORY");return path;
    }
    private static byte[] privateFile(File path,int owner,long deadline)throws Exception{
        return privateFile(path,owner,deadline,GeneralAppContract.MAX_JOURNAL);
    }
    private static byte[] privateFile(File path,int owner,long deadline,int maximum)throws Exception{
        need(maximum>0&&maximum<=GeneralAppCompletedRecovery.MAX_BROKER,"GENERAL_RECOVERY_PRIVATE_LIMIT");
        FileDescriptor fd=Os.open(path.getPath(),OsConstants.O_RDONLY|OsConstants.O_NOFOLLOW|OsConstants.O_CLOEXEC,0);Throwable primary=null;
        try{StructStat a=Os.fstat(fd);need(OsConstants.S_ISREG(a.st_mode)&&a.st_uid==owner&&a.st_nlink==1&&(a.st_mode&0777)==0600
                    &&a.st_size>0&&a.st_size<=maximum,"GENERAL_RECOVERY_PRIVATE_FILE");
            ByteArrayOutputStream out=new ByteArrayOutputStream();byte[] b=new byte[8192];int n;
            while((n=Os.read(fd,b,0,b.length))>0){need(SystemClock.elapsedRealtime()<deadline&&out.size()+n<=maximum,"GENERAL_RECOVERY_PRIVATE_BOUND");out.write(b,0,n);}
            need(out.size()==a.st_size&&same(a,Os.fstat(fd))&&same(a,Os.lstat(path.getPath())),"GENERAL_RECOVERY_PRIVATE_CHANGED");return out.toByteArray();
        }catch(Exception|Error e){primary=e;throw e;}finally{try{Os.close(fd);}catch(Exception|Error e){if(primary==null)throw e;primary.addSuppressed(e);}}
    }
    private static boolean same(StructStat a,StructStat b)throws Exception{return a.st_dev==b.st_dev&&a.st_ino==b.st_ino&&a.st_uid==b.st_uid&&a.st_gid==b.st_gid
            &&a.st_mode==b.st_mode&&a.st_nlink==b.st_nlink&&a.st_size==b.st_size&&a.st_mtime==b.st_mtime&&a.st_ctime==b.st_ctime
            &&time(a,"st_mtim").equals(time(b,"st_mtim"))&&time(a,"st_ctim").equals(time(b,"st_ctim"));}
    private static String time(StructStat stat,String name)throws Exception{
        Object value=StructStat.class.getField(name).get(stat);need(value!=null,"GENERAL_RECOVERY_STAT_UNKNOWN");
        Object seconds=value.getClass().getField("tv_sec").get(value),nanos=value.getClass().getField("tv_nsec").get(value);
        need(seconds instanceof Long&&nanos instanceof Long&&(Long)nanos>=0&&(Long)nanos<1000000000L,"GENERAL_RECOVERY_STAT_UNKNOWN");
        return seconds+":"+nanos;
    }
    private static void failure(AtomicBoolean emitted,String request,String code){try{emit(emitted,new JSONObject().put("schema",GeneralAppContract.RECOVERY_SCHEMA)
            .put("request_id",request==null?JSONObject.NULL:request).put("cleanup_known",false).put("error",code));}catch(Throwable ignored){}}
    private static void failure(AtomicBoolean emitted,String request,String code,Throwable cause){
        if(ProfileRecoveryIdentityConflict.emitIfExact(emitted,request,code,cause))return;
        if(!(cause instanceof ProfileRecoveryProcesses.CmdlineUnknown)||!"RECOVERY_PROC_CMDLINE_UNKNOWN".equals(code)){
            failure(emitted,request,code);return;
        }
        try{
            JSONObject diagnostic=((ProfileRecoveryProcesses.CmdlineUnknown)cause).diagnostic();
            if(diagnostic==null){failure(emitted,request,code);return;}
            emit(emitted,new JSONObject().put("schema",GeneralAppContract.RECOVERY_SCHEMA)
                    .put("request_id",request==null?JSONObject.NULL:request).put("cleanup_known",false).put("error",code)
                    .put("process_census_diagnostic",diagnostic));
        }catch(Throwable ignored){failure(emitted,request,code);}
    }
    private static void emit(AtomicBoolean emitted,JSONObject value){if(emitted.compareAndSet(false,true)){System.out.println(value);System.out.flush();}}

    private static final class AndroidProc implements ProfileRecoveryProcesses.Proc {
        final long started,deadline;final String task;
        AndroidProc(long started,long deadline,String task){this.started=started;this.deadline=deadline;this.task=task;}
        public long now(){return SystemClock.elapsedRealtime();}
        void check()throws Exception{need(now()>=started&&now()<deadline,"GENERAL_RECOVERY_PROC_DEADLINE");}
        public String[] entries()throws Exception{check();String[] rows=new File("/proc").list();need(rows!=null,"RECOVERY_PROC_ENUMERATION");return rows;}
        public ProfileRecoveryProcesses.Directory directory(int pid)throws Exception{
            check();try{StructStat s=Os.lstat("/proc/"+pid);need(OsConstants.S_ISDIR(s.st_mode),"RECOVERY_PROC_NOT_DIRECTORY");return new ProfileRecoveryProcesses.Directory(s.st_uid,s.st_dev,s.st_ino);}
            catch(ErrnoException error){if(error.errno==OsConstants.ENOENT&&error.getSuppressed().length==0)throw new ProfileRecoveryProcesses.ProcessGone(pid,error);throw error;}
        }
        public byte[] read(int pid,String leaf,int max)throws Exception{
            check();need(Arrays.asList("stat","status","cmdline").contains(leaf),"RECOVERY_PROC_LEAF");FileDescriptor fd;
            try{fd=Os.open("/proc/"+pid+"/"+leaf,OsConstants.O_RDONLY|OsConstants.O_NOFOLLOW|OsConstants.O_CLOEXEC,0);}
            catch(ErrnoException error){
                if((error.errno==OsConstants.ENOENT||error.errno==OsConstants.ESRCH)&&error.getSuppressed().length==0){
                    try{Os.lstat("/proc/"+pid);}catch(ErrnoException gone){if(gone.errno==OsConstants.ENOENT&&gone.getSuppressed().length==0){check();throw new ProfileRecoveryProcesses.ProcessGone(pid,error);}error.addSuppressed(gone);}
                }throw error;
            }
            Throwable primary=null;
            try{StructStat a=Os.fstat(fd);need(OsConstants.S_ISREG(a.st_mode),"RECOVERY_PROC_FILE_TYPE");ByteArrayOutputStream out=new ByteArrayOutputStream();byte[] b=new byte[4096];int n;
                while((n=Os.read(fd,b,0,b.length))>0){check();need(out.size()+n<=max,"RECOVERY_PROC_FILE_BOUND");out.write(b,0,n);}
                StructStat z=Os.fstat(fd);need(a.st_dev==z.st_dev&&a.st_ino==z.st_ino&&a.st_uid==z.st_uid&&a.st_mode==z.st_mode,"RECOVERY_PROC_FILE_CHANGED");check();byte[] bytes=out.toByteArray();
                if("cmdline".equals(leaf)){
                    String command=java.nio.charset.StandardCharsets.UTF_8.newDecoder()
                            .onMalformedInput(java.nio.charset.CodingErrorAction.REPORT)
                            .onUnmappableCharacter(java.nio.charset.CodingErrorAction.REPORT)
                            .decode(java.nio.ByteBuffer.wrap(bytes)).toString();
                    need(!command.contains(task)&&!command.contains("--warm-task-id")
                            &&!command.contains("libhepta_local_runner.so"),"GENERAL_APP_MODEL_STILL_VISIBLE");
                }
                return bytes;
            }catch(Exception|Error e){primary=e;throw e;}finally{try{Os.close(fd);}catch(Exception|Error e){if(primary==null)throw e;primary.addSuppressed(e);}}
        }
    }
}
