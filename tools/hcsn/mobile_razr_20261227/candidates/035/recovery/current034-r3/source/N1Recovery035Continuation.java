package org.trillionnium.hepta.background;

import android.content.Context;
import android.content.pm.ApplicationInfo;
import android.os.Looper;
import android.os.SystemClock;
import android.system.Os;
import android.system.OsConstants;
import android.system.StructStat;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileDescriptor;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.TreeMap;
import java.util.concurrent.TimeUnit;
import org.json.JSONObject;

/** Fixed N1 continuation only. No task/display/input/broker request or model call.
 * The original independent checker must prove current absence before the exact
 * pending journal is atomically archived. Historical business failure stays false.
 */
public final class N1Recovery035Continuation {
    static final int OWNER=10481,BOOT=86;
    static final String TASK="172b8cd90b3f45079a4ee307a19b426f";
    static final String GENERATION="07ad343b-5470-4d4c-93b7-46497d3f92bf";
    static final String REQUEST="c349f035-5ad0-411b-8cf1-7981e29f0012";
    static final String PACKAGE="org.trillionnium.hepta.local";
    static final String BOOT_ID="bb5a93d4-42c9-4b5c-98fa-b56646967ade";
    static final String JOURNAL_SHA="02d2368334b39a2c91bf5d8981cb57c4b832d99bc4579b9d47f6b9865cd68b5d";
    static final String APK="/data/app/~~bspTLyULg2bxqwXbVW92mg==/org.trillionnium.hepta.local-GCRvNF4aK9QWvm6KpeGFyg==/base.apk";
    static final String APK_SHA="d44366f7868c5c4689ac108cf4c5f6eaa2a4e0eca3d92bcf8f7205ccae63094f";
    static final String STAGE="/data/local/tmp/hepta-7981e29f-n1-recovery035-r3/probe.dex";
    static final String CLASSPATH=STAGE+":"+APK;
    static final String WORKER="eaf4f0a4ba4a47a5b08dcc2bf7929cd6";
    static final String CONFIG_SHA="9259afae6285dd48392b09524b4429f3282e48cf664b6c1071845632c4694f36";
    static final String CLEANUP_SHA="30ae4b55fa29833b28f04ad764bbe5c9b210f1781fdd298b91ee29153944dc06";
    static final String SCHEMA="hepta.fixed-n1-never-effective-continuation.v2";
    static final String PREVIOUS_REQUEST="c349f035-5ad0-411b-8cf1-7981e29f0011";
    static final String PREVIOUS_RESULT_SHA="58006cf150423e00c7239287117a6b3b0c868bf048d1b9ea1985374847003b0d";
    static final String PREVIOUS_CHECKER_SHA="492b685c915a3719d384bfa014f0c66e9d3405a246280f4605c81e5c4f75500c";
    static final String PREVIOUS_ORIGIN_SHA="a37df4434653894e9ed4893226dc8553c7884b5a87481ba872cee416f0da4fff";
    static final String PREVIOUS_DEX_SHA="a32f38e96ce27391ad91a8497e04ad6ed9598940cd9df5c0a84f79702b3973ef";
    static void requirePredecessor(JSONObject prior,JSONObject checker)throws Exception{
        need("hepta.fixed-n1-never-effective-continuation.v1".equals(prior.getString("schema"))
                &&TASK.equals(prior.getString("task_id"))&&GENERATION.equals(prior.getString("generation"))
                &&PREVIOUS_REQUEST.equals(prior.getString("request_id"))
                &&JOURNAL_SHA.equals(prior.getString("original_journal_sha256"))
                &&APK_SHA.equals(prior.getString("installed_apk_sha256"))
                &&PREVIOUS_DEX_SHA.equals(prior.getString("overlay_dex_sha256"))
                &&PREVIOUS_ORIGIN_SHA.equals(prior.getString("never_effective_origin_sha256"))
                &&PREVIOUS_CHECKER_SHA.equals(prior.getString("checker_stdout_sha256")),
                "FIXED_N1_PREDECESSOR_IDENTITY");
        for(String name:new String[]{"claim_created","checker_attempted","checker_exit_observed","checker_stdout_eof"})
            need(Boolean.TRUE.equals(prior.get(name)),"FIXED_N1_PREDECESSOR_COMPLETION");
        for(String name:new String[]{"passed","archive_rename_attempted","archive_rename_returned",
                "business_goal_satisfied","original_business_result_rewritten","original_cleanup_known",
                "request_bytes_attempted","request_replayed","checker_stdout_overflow","checker_stdout_read_failed"})
            need(Boolean.FALSE.equals(prior.get(name)),"FIXED_N1_PREDECESSOR_NO_RETIREMENT");
        for(String name:new String[]{"physical_ui_inputs","task_removals","display_mutations","model_calls"})
            need(prior.getLong(name)==0,"FIXED_N1_PREDECESSOR_NO_EFFECT");
        need(prior.getInt("checker_exit_code")==70
                &&prior.getLong("checker_started_elapsed_ms")==997213782L
                &&prior.getLong("checker_deadline_elapsed_ms")==997225782L
                &&"FIXED_N1_CHECKER_INCOMPLETE".equals(prior.getString("error"))
                &&!prior.has("reservation_retired")&&!prior.has("current_generation_resources_absent"),
                "FIXED_N1_PREDECESSOR_FAILURE");
        need("hepta.general-app-current-absence.v2".equals(checker.getString("schema"))
                &&PREVIOUS_REQUEST.equals(checker.getString("request_id"))
                &&Boolean.FALSE.equals(checker.get("cleanup_known"))
                &&"PHYSICAL_OMITTED_PROFILE_PROCESS_MISSING".equals(checker.getString("error")),
                "FIXED_N1_PREDECESSOR_CHECKER_FAILURE");
    }
    static final String[] NAMES={"RESULT.json","RESOURCE-RESULT.json","DISPLAY-CLOSE.json",
        "BROKER-DRAIN.json","broker-output-stream.txt","broker-output.txt",
        "HCSN-LEASED-HTP-CLEANUP.json","HCSN-RUNTIME-CONFIG.json"};
    static final String[] HASHES={
        "e51e01db93af5a02fff20dca608aeffb0e69ff62219630a9e70be37106c9c550",
        "c0fd5854d8462a52bdfa5115ed3abba2fe0b9128a24239370b346e9345405284",
        "7ce662427a3e454cdd52d757bbf8dfb996c6b5604c0e720a839c655b6f3879d1",
        "c86f965600ddf68d8b93140522d7f8c2484741044654446c15f20761835bd16f",
        "966c15a4285dc5cf0e602b0e657682eb1a93a2c7b8c1acb63d2b914c46f024f2",
        "966c15a4285dc5cf0e602b0e657682eb1a93a2c7b8c1acb63d2b914c46f024f2",
        CLEANUP_SHA,CONFIG_SHA};
    static final String[] MUST_STAY_ABSENT={"task-owner.json","final-journal.json",
        "CREATE-FAILURE.json"};
    private N1Recovery035Continuation(){}
    private static void need(boolean value,String code)throws Exception{GeneralAppContract.need(value,code);}
    private static long now(){return SystemClock.elapsedRealtime();}
    private static void clock(long deadline)throws Exception{need(now()<deadline,"FIXED_N1_DEADLINE");}
    private static byte[] json(JSONObject value){return (value.toString()+"\n").getBytes(StandardCharsets.UTF_8);}

    public static void main(String[] args){
        Scope scope=null;File attempt=null;boolean claim=false,checkerAttempted=false,renameAttempted=false,retired=false;
        final long overall=now()+60000;
        JSONObject result=new JSONObject();int exit=70;
        try{
            need(args.length==1&&"--recover-once".equals(args[0])&&android.os.Process.myUid()==0,
                    "FIXED_N1_ARGUMENTS");
            Thread watchdog=new Thread(()->{while(now()<overall){try{Thread.sleep(Math.max(1,Math.min(100,overall-now())));}
                catch(InterruptedException ignored){}}Runtime.getRuntime().halt(70);},"HeptaFixedN1Deadline");
            watchdog.setDaemon(true);watchdog.start();
            scope=new Scope(overall);
            result.put("schema",SCHEMA).put("task_id",TASK).put("generation",GENERATION).put("request_id",REQUEST)
                    .put("original_journal_sha256",JOURNAL_SHA).put("original_business_result_rewritten",false)
                    .put("original_cleanup_known",false).put("business_goal_satisfied",false)
                    .put("request_bytes_attempted",false).put("request_replayed",false)
                    .put("physical_ui_inputs",0).put("task_removals",0).put("display_mutations",0)
                    .put("model_calls",0).put("installed_apk_sha256",APK_SHA)
                    .put("overlay_dex_sha256",GeneralAppContract.sha(scope.dex.bytes))
                    .put("predecessor_request_id",PREVIOUS_REQUEST).put("predecessor_result_sha256",PREVIOUS_RESULT_SHA)
                    .put("predecessor_checker_sha256",PREVIOUS_CHECKER_SHA).put("predecessor_preserved",true)
                    .put("prior_claim_reused",false).put("original_business_deadline_renewed",false);
            File selected=new File(scope.task,"recovery-"+REQUEST);
            need(!exists(selected),"FIXED_N1_ONCE_ATTEMPT_ALREADY_EXISTS");
            scope.unchanged(overall);
            Os.mkdir(selected.getPath(),0700);claim=true;attempt=selected;
            Os.chown(attempt.getPath(),OWNER,OWNER);directory(attempt);
            writeNew(new File(attempt,"original-journal.json"),scope.journal.bytes);
            writeNew(new File(attempt,GeneralAppHcsnPreNativeEvidence.CONFIG_FILE),scope.originals.get(GeneralAppHcsnPreNativeEvidence.CONFIG_FILE).bytes);
            final Scope fixed=scope;final File fixedAttempt=attempt;
            GeneralAppNeverEffectiveOrigin origin=GeneralAppNeverEffectiveOrigin.captureRecognized(scope.recognition,
                    scope.lease,BOOT,now(),(name,max)->fixed.original(name,max,fixedAttempt,overall));
            need(GeneralAppNeverEffectiveOrigin.HCSN_SCHEMA.equals(origin.json().getString("schema")),"FIXED_N1_ORIGIN_SUBTYPE");
            writeNew(new File(attempt,"never-effective-origin.json"),origin.bytes());
            JSONObject action=new JSONObject().put("schema","hepta.general-app-never-effective-readonly-attempt.v1")
                    .put("never_effective_origin_sha256",origin.sha256).put("request_bytes_attempted",false)
                    .put("request_replayed",false).put("independent_current_census_required",true)
                    .put("provides_cleanup_proof",false).put("selected_target_history_absence_claimed",false);
            writeNew(new File(attempt,"cleanup-attempt.json"),json(action));
            // Positive app-context reads validate ownership/label usability before the root census.
            appRead(new File(attempt,"original-journal.json"),scope.journal.bytes,overall);
            appRead(new File(attempt,GeneralAppHcsnPreNativeEvidence.CONFIG_FILE),
                    scope.originals.get(GeneralAppHcsnPreNativeEvidence.CONFIG_FILE).bytes,overall);
            appRead(new File(attempt,"never-effective-origin.json"),origin.bytes(),overall);
            scope.unchanged(overall);
            long started=now(),deadline=started+GeneralAppContract.LIMIT_MS;
            scope.lease.requireExpired(BOOT,started);origin.requireLease(scope.lease,BOOT,started);
            result.put("checker_started_elapsed_ms",started).put("checker_deadline_elapsed_ms",deadline)
                    .put("never_effective_origin_sha256",origin.sha256);
            ProcessBuilder command=new ProcessBuilder("/system/bin/app_process","/",
                    "org.trillionnium.hepta.background.GeneralAppRecoveryMain",
                    "--owner-uid",Integer.toString(OWNER),"--journal-sha256",JOURNAL_SHA,"--request-id",REQUEST,
                    "--started",Long.toString(started),"--boot",Integer.toString(BOOT),
                    "--never-effective-origin-sha256",origin.sha256);
            command.environment().put("CLASSPATH",CLASSPATH);command.redirectErrorStream(true);
            checkerAttempted=true;
            Child checked=child(command,deadline+1500,GeneralAppContract.MAX_RECOVERY_OUTPUT);
            writeNew(new File(attempt,"checker-output.txt"),checked.bytes);
            result.put("checker_exit_observed",checked.exited).put("checker_exit_code",checked.exited?checked.code:JSONObject.NULL)
                    .put("checker_stdout_eof",checked.eof).put("checker_stdout_overflow",checked.overflow)
                    .put("checker_stdout_read_failed",checked.failed).put("checker_stdout_sha256",GeneralAppContract.sha(checked.bytes));
            need(checked.exited&&checked.code==0&&checked.eof&&!checked.overflow&&!checked.failed,"FIXED_N1_CHECKER_INCOMPLETE");
            JSONObject proof=GeneralAppNeverEffectiveRecovery.requireRecovery(GeneralAppContract.object(checked.bytes),
                    scope.lease,origin,REQUEST,BOOT,started,now());
            need(PublicProfileBusinessAbsenceRecovery.same(scope.controller,proof.getJSONObject("current_controller")),"FIXED_N1_CONTROLLER_CHANGED");
            scope.unchanged(deadline);
            GeneralAppNeverEffectiveOrigin repeated=GeneralAppNeverEffectiveOrigin.read(
                    read(new File(attempt,"never-effective-origin.json"),OWNER,0600,GeneralAppNeverEffectiveOrigin.MAX_ORIGIN,deadline).bytes,
                    scope.lease,BOOT,now(),(name,max)->fixed.original(name,max,fixedAttempt,deadline));
            need(origin.sha256.equals(repeated.sha256),"FIXED_N1_ORIGIN_CHANGED");
            writeNew(new File(attempt,"absence-proof.json"),json(proof));
            result.put("current_generation_resources_absent",true).put("selected_target_history_absence_claimed",false)
                    .put("historical_cleanup_rewritten",false).put("automatic_resume",false).put("grants_action_authority",false)
                    .put("reservation_retired",false);
            writeNew(new File(attempt,"before-retire.json"),json(result));sync(attempt);
            // Recheck the exact original inode/bytes, all originals, installation and boot
            // immediately before atomic archival under the same 12-second proof.
            scope.unchanged(deadline);
            GeneralAppNeverEffectiveRecovery.requireRecovery(proof,scope.lease,repeated,REQUEST,BOOT,started,now());
            File archived=new File(attempt,"retired-journal.json");need(!exists(archived),"FIXED_N1_ARCHIVE_ALREADY_EXISTS");
            clock(deadline);long retiring=now();renameAttempted=true;
            Os.rename(scope.journal.path.getPath(),archived.getPath());retired=true;
            sync(scope.root);sync(attempt);
            need(!exists(scope.journal.path),"FIXED_N1_ACTIVE_JOURNAL_STILL_PRESENT");
            Read moved=read(archived,OWNER,0600,GeneralAppContract.MAX_JOURNAL,overall);
            need(Arrays.equals(scope.journal.bytes,moved.bytes)&&scope.journal.stat.st_dev==moved.stat.st_dev
                    &&scope.journal.stat.st_ino==moved.stat.st_ino,"FIXED_N1_ARCHIVE_NOT_ORIGINAL_INODE");
            result.put("reservation_retired",true).put("retirement_elapsed_ms",retiring)
                    .put("retired_journal_sha256",GeneralAppContract.sha(moved.bytes)).put("retired_original_inode",true)
                    .put("passed",true);exit=0;
        }catch(Throwable failure){
            try{String code=failure.getMessage();if(code==null||!code.matches("[A-Z0-9_]{1,120}"))code=failure.getClass().getName();
                result.put("schema",SCHEMA).put("passed",false).put("error",code).put("task_id",TASK)
                        .put("generation",GENERATION).put("request_id",REQUEST)
                        .put("original_business_result_rewritten",false).put("original_cleanup_known",false);}
            catch(Throwable ignored){}
        }
        try{
            result.put("claim_created",claim).put("checker_attempted",checkerAttempted)
                    .put("archive_rename_attempted",renameAttempted).put("archive_rename_returned",retired);
            if(attempt!=null&&claim)writeNew(new File(attempt,"RESULT.json"),json(result));
            System.out.println(result.toString());System.out.flush();
        }catch(Throwable finalFailure){
            try{System.out.println(new JSONObject().put("schema",SCHEMA).put("passed",false)
                    .put("error","FIXED_N1_FINAL_PUBLICATION_FAILED").put("claim_created",claim)
                    .put("checker_attempted",checkerAttempted).put("archive_rename_attempted",renameAttempted)
                    .put("archive_rename_returned",retired).put("automatic_retry_permitted",false).toString());}
            catch(Throwable ignored){}exit=70;
        }
        System.exit(exit);
    }

    static final class Scope {
        final Context shell;final File root,task;final Read journal,dex;final StructStat apk;
        final GeneralAppContract.Lease lease;final GeneralAppNeverEffectiveOrigin.Recognition recognition;
        final TreeMap<String,Read> originals=new TreeMap<String,Read>();
        final TreeMap<String,Read> predecessor=new TreeMap<String,Read>();
        final TreeMap<String,String> children,routing;final JSONObject controller;
        final ProfileRecoveryBootCount bootReader=new ProfileRecoveryBootCount(SystemClock::elapsedRealtime);
        Scope(long deadline)throws Exception{
            need(CLASSPATH.equals(System.getenv("CLASSPATH")),"FIXED_N1_CLASSPATH");
            dex=read(new File(STAGE),0,0444,1048576,deadline);
            if(Looper.getMainLooper()==null)Looper.prepareMainLooper();
            Object thread=Class.forName("android.app.ActivityThread").getMethod("systemMain").invoke(null);
            Context system=(Context)thread.getClass().getMethod("getSystemContext").invoke(thread);
            shell=system.createPackageContext("com.android.shell",0);
            ApplicationInfo app=shell.getPackageManager().getApplicationInfo(PACKAGE,0);
            need(app.uid==OWNER&&app.dataDir!=null&&APK.equals(app.sourceDir),"FIXED_N1_INSTALLED_IDENTITY");
            root=directory(new File(app.dataDir,"files").getCanonicalFile());
            task=directory(new File(directory(new File(root,"general-app-v1")),TASK));
            journal=read(new File(root,GeneralAppContract.JOURNAL),OWNER,0600,GeneralAppContract.MAX_JOURNAL,deadline);
            need(JOURNAL_SHA.equals(GeneralAppContract.sha(journal.bytes)),"FIXED_N1_JOURNAL_CHANGED");
            lease=new GeneralAppContract.Lease(journal.bytes,OWNER);
            need(TASK.equals(lease.task)&&GENERATION.equals(lease.generation)&&lease.boot==BOOT
                    &&lease.created==992852736L&&lease.expires==993152736L
                    &&"CLEANUP_UNKNOWN".equals(lease.state)&&lease.spawned&&!lease.launchAttempted&&lease.display==-1,
                    "FIXED_N1_LEASE_IDENTITY");
            currentBoot(deadline);lease.requireExpired(BOOT,now());
            controller=RecoveryControllerIdentity.read(shell,OWNER,deadline);
            need(APK.equals(controller.getString("source_path"))&&APK_SHA.equals(controller.getString("source_sha256"))
                    &&controller.getLong("source_bytes")==110240416L&&controller.getLong("version_code")==568766034L,
                    "FIXED_N1_APK_CHANGED");
            apk=Os.lstat(APK);
            for(int i=0;i<NAMES.length;i++){
                String name=NAMES[i];File file;
                if(GeneralAppHcsnPreNativeEvidence.CLEANUP_FILE.equals(name))
                    file=new File(directory(new File(directory(new File(root,"hcsn-model-runs-v1")),WORKER)),"LEASED-HTP-CLEANUP.json");
                else if(GeneralAppHcsnPreNativeEvidence.CONFIG_FILE.equals(name))
                    file=new File(directory(new File(root,"model")),"runtime-config.json");
                else file=new File(task,name);
                Read value=read(file,OWNER,0600,GeneralAppNeverEffectiveOrigin.bound(name),deadline);
                need(HASHES[i].equals(GeneralAppContract.sha(value.bytes)),"FIXED_N1_ORIGINAL_CHANGED");
                originals.put(name,value);
            }
            need(WORKER.equals(GeneralAppHcsnPreNativeEvidence.workerGeneration(lease)),"FIXED_N1_MODEL_WORKER_CHANGED");
            recognition=GeneralAppNeverEffectiveOrigin.recognize(lease,originals.get("broker-output-stream.txt").bytes);
            need(recognition!=null,"FIXED_N1_ORIGIN_UNRECOGNIZED");
            GeneralAppNeverEffectiveOrigin pre=GeneralAppNeverEffectiveOrigin.captureRecognized(recognition,lease,BOOT,now(),
                    (name,max)->originals.get(name).bytes.clone());
            need(GeneralAppNeverEffectiveOrigin.HCSN_SCHEMA.equals(pre.json().getString("schema")),"FIXED_N1_ORIGIN_SUBTYPE");
            for(String name:MUST_STAY_ABSENT)need(!exists(new File(task,name)),"FIXED_N1_UNEXPECTED_LATER_RECORD");
            previous(deadline);
            routing=routingAbsent(root);children=children(task);unchanged(deadline);
        }
        void previous(long deadline)throws Exception{
            File old=directory(new File(task,"recovery-"+PREVIOUS_REQUEST));
            String[] names={"RESULT.json","checker-output.txt","never-effective-origin.json",
                    "original-journal.json",GeneralAppHcsnPreNativeEvidence.CONFIG_FILE};
            String[] hashes={PREVIOUS_RESULT_SHA,PREVIOUS_CHECKER_SHA,PREVIOUS_ORIGIN_SHA,JOURNAL_SHA,CONFIG_SHA};
            for(int i=0;i<names.length;i++){
                Read value=read(new File(old,names[i]),OWNER,0600,GeneralAppContract.MAX_JOURNAL,deadline);
                need(hashes[i].equals(GeneralAppContract.sha(value.bytes)),"FIXED_N1_PREDECESSOR_BYTES_CHANGED");
                predecessor.put(names[i],value);
            }
            requirePredecessor(GeneralAppContract.object(predecessor.get("RESULT.json").bytes),
                    GeneralAppContract.object(predecessor.get("checker-output.txt").bytes));
            previousAbsent();
        }
        void previousAbsent()throws Exception{
            File old=directory(new File(task,"recovery-"+PREVIOUS_REQUEST));
            for(String name:new String[]{"retired-journal.json","absence-proof.json","before-retire.json"})
                need(!exists(new File(old,name)),"FIXED_N1_PREDECESSOR_RETIREMENT_AMBIGUOUS");
        }
        void currentBoot(long deadline)throws Exception{
            need(bootReader.read(deadline)==BOOT,"FIXED_N1_BOOT_CHANGED");
            need((BOOT_ID+"\n").equals(new String(proc(new File("/proc/sys/kernel/random/boot_id"),128,deadline),StandardCharsets.US_ASCII)),
                    "FIXED_N1_BOOT_ID_CHANGED");
            Object serial=Class.forName("android.os.SystemProperties").getMethod("get",String.class).invoke(null,"ro.serialno");
            need("ZY22LS7WZT".equals(serial),"FIXED_N1_SERIAL_CHANGED");
        }
        byte[] original(String name,int max,File attempt,long deadline)throws Exception{
            GeneralAppNeverEffectiveOrigin.bound(name);
            Read pinned=originals.get(name);need(pinned!=null&&pinned.bytes.length<=max,"FIXED_N1_ORIGINAL_NAME");
            File path=GeneralAppHcsnPreNativeEvidence.CONFIG_FILE.equals(name)?new File(attempt,name):pinned.path;
            Read fresh=read(path,OWNER,0600,max,deadline);
            need(Arrays.equals(pinned.bytes,fresh.bytes),"FIXED_N1_ORIGINAL_CHANGED");return fresh.bytes;
        }
        void unchanged(long deadline)throws Exception{
            clock(deadline);currentBoot(deadline);journal.unchanged();dex.unchanged();
            need(same(apk,Os.lstat(APK)),"FIXED_N1_APK_CHANGED");
            ApplicationInfo app=shell.getPackageManager().getApplicationInfo(PACKAGE,0);
            need(app.uid==OWNER&&APK.equals(app.sourceDir)&&root.equals(new File(app.dataDir,"files").getCanonicalFile())
                    &&shell.getPackageManager().getPackageInfo(PACKAGE,0).getLongVersionCode()==568766034L,"FIXED_N1_INSTALLED_IDENTITY");
            directory(root);directory(task);
            for(Read value:originals.values())value.unchanged();
            for(Read value:predecessor.values())value.unchanged();previousAbsent();
            for(String name:MUST_STAY_ABSENT)need(!exists(new File(task,name)),"FIXED_N1_UNEXPECTED_LATER_RECORD");
            if(children!=null)need(children.equals(children(task)),"FIXED_N1_TASK_DIRECTORY_CHANGED");
            if(routing!=null)need(routing.equals(routingAbsent(root)),"FIXED_N1_ROUTING_DIRECTORY_CHANGED");
            clock(deadline);
        }
    }
    static final class Read {
        final File path;final byte[] bytes;final StructStat stat;
        Read(File path,byte[] bytes,StructStat stat){this.path=path;this.bytes=bytes;this.stat=stat;}
        void unchanged()throws Exception{need(same(stat,Os.lstat(path.getPath())),"FIXED_N1_FILE_IDENTITY_CHANGED");}
    }
    private static File directory(File file)throws Exception{
        need(file.equals(file.getCanonicalFile()),"FIXED_N1_DIRECTORY_PATH");
        StructStat s=Os.lstat(file.getPath());need(OsConstants.S_ISDIR(s.st_mode)&&s.st_uid==OWNER&&(s.st_mode&0777)==0700,
                "FIXED_N1_PRIVATE_DIRECTORY");return file;
    }
    private static boolean exists(File file)throws Exception{
        try{Os.lstat(file.getPath());return true;}
        catch(android.system.ErrnoException e){if(e.errno==OsConstants.ENOENT)return false;throw e;}
    }
    private static Read read(File path,int uid,int mode,int max,long deadline)throws Exception{
        need(path.equals(path.getCanonicalFile())&&max>0,"FIXED_N1_FILE_PATH");
        FileDescriptor fd=Os.open(path.getPath(),OsConstants.O_RDONLY|OsConstants.O_NOFOLLOW|OsConstants.O_CLOEXEC,0);
        Throwable primary=null;
        try{
            StructStat before=Os.fstat(fd);
            need(OsConstants.S_ISREG(before.st_mode)&&before.st_uid==uid&&(before.st_mode&0777)==mode
                    &&before.st_nlink==1&&before.st_size>0&&before.st_size<=max,"FIXED_N1_FILE_IDENTITY");
            ByteArrayOutputStream out=new ByteArrayOutputStream();byte[] b=new byte[8192];int n;
            while((n=Os.read(fd,b,0,b.length))>0){clock(deadline);need(out.size()+n<=max,"FIXED_N1_FILE_BOUND");out.write(b,0,n);}
            need(out.size()==before.st_size&&same(before,Os.fstat(fd))&&same(before,Os.lstat(path.getPath())),"FIXED_N1_FILE_CHANGED");
            return new Read(path,out.toByteArray(),before);
        }catch(Exception|Error e){primary=e;throw e;}finally{try{Os.close(fd);}catch(Exception|Error e){if(primary==null)throw e;primary.addSuppressed(e);}}
    }
    private static byte[] proc(File file,int max,long deadline)throws Exception{
        FileDescriptor fd=Os.open(file.getPath(),OsConstants.O_RDONLY|OsConstants.O_NOFOLLOW|OsConstants.O_CLOEXEC,0);
        try{ByteArrayOutputStream out=new ByteArrayOutputStream();byte[] b=new byte[256];int n;
            while((n=Os.read(fd,b,0,b.length))>0){clock(deadline);need(out.size()+n<=max,"FIXED_N1_PROC_BOUND");out.write(b,0,n);}
            return out.toByteArray();
        }finally{Os.close(fd);}
    }
    private static TreeMap<String,String> routingAbsent(File root)throws Exception{
        TreeMap<String,String> state=new TreeMap<String,String>();
        File base=new File(root,"general-app-routing-v1");
        if(!exists(base)){state.put("base","absent");return state;}
        directory(base);StructStat b=Os.lstat(base.getPath());
        state.put("base",b.st_dev+":"+b.st_ino+":"+b.st_uid+":"+b.st_gid+":"+b.st_mode);
        File task=new File(base,TASK);
        if(!exists(task)){state.put("task","absent");return state;}
        directory(task);StructStat t=Os.lstat(task.getPath());
        state.put("task",t.st_dev+":"+t.st_ino+":"+t.st_uid+":"+t.st_gid+":"+t.st_mode);
        for(String name:new String[]{"REQUEST.json","RESULT.json"})
            need(!exists(new File(task,name)),"FIXED_N1_UNEXPECTED_ROUTING_RECORD");
        return state;
    }
    private static TreeMap<String,String> children(File task)throws Exception{
        String[] names=task.list();need(names!=null&&names.length<=256,"FIXED_N1_TASK_DIRECTORY_BOUND");
        TreeMap<String,String> values=new TreeMap<String,String>();
        for(String name:names){if(name.equals("recovery-"+REQUEST))continue;
            need(!name.contains("/")&&!name.equals(".")&&!name.equals(".."),"FIXED_N1_TASK_DIRECTORY_NAME");
            StructStat st=Os.lstat(new File(task,name).getPath());
            need(st.st_uid==OWNER&&!OsConstants.S_ISLNK(st.st_mode),"FIXED_N1_TASK_DIRECTORY_ENTRY");
            values.put(name,key(st));
        }return values;
    }
    private static String key(StructStat s)throws Exception{
        return s.st_dev+":"+s.st_ino+":"+s.st_uid+":"+s.st_gid+":"+s.st_mode+":"+s.st_nlink+":"+s.st_size
                +":"+time(s,"st_mtim")+":"+time(s,"st_ctim");
    }
    private static boolean same(StructStat a,StructStat b)throws Exception{return key(a).equals(key(b));}
    private static String time(StructStat s,String name)throws Exception{
        Object t=StructStat.class.getField(name).get(s);need(t!=null,"FIXED_N1_STAT_TIME");
        Object seconds=t.getClass().getField("tv_sec").get(t),nanos=t.getClass().getField("tv_nsec").get(t);
        need(seconds instanceof Long&&nanos instanceof Long&&(Long)nanos>=0&&(Long)nanos<1000000000L,"FIXED_N1_STAT_TIME");
        return seconds+":"+nanos;
    }
    private static void writeNew(File file,byte[] bytes)throws Exception{
        need(file.equals(file.getCanonicalFile())&&bytes!=null&&bytes.length<=GeneralAppContract.MAX_RECOVERY_OUTPUT,
                "FIXED_N1_NEW_FILE_PATH");
        FileDescriptor fd=Os.open(file.getPath(),OsConstants.O_WRONLY|OsConstants.O_CREAT|OsConstants.O_EXCL
                |OsConstants.O_NOFOLLOW|OsConstants.O_CLOEXEC,0600);
        try{Os.fchown(fd,OWNER,OWNER);int at=0;while(at<bytes.length){int n=Os.write(fd,bytes,at,bytes.length-at);
                need(n>0,"FIXED_N1_SHORT_WRITE");at+=n;}Os.fsync(fd);}finally{Os.close(fd);}
        sync(file.getParentFile());
    }
    private static void sync(File directory)throws Exception{
        FileDescriptor fd=Os.open(directory.getPath(),OsConstants.O_RDONLY|OsConstants.O_NOFOLLOW|OsConstants.O_CLOEXEC,0);
        try{Os.fsync(fd);}finally{Os.close(fd);}
    }
    private static void appRead(File file,byte[] expected,long deadline)throws Exception{
        Child value=child(new ProcessBuilder("/system/bin/run-as",PACKAGE,"/system/bin/cat",file.getPath()).redirectErrorStream(true),
                deadline,Math.max(65536,expected.length+1));
        need(value.exited&&value.code==0&&value.eof&&!value.overflow&&!value.failed&&Arrays.equals(expected,value.bytes),"FIXED_N1_APP_READBACK_FAILED");
    }
    static final class Child {
        final ByteArrayOutputStream out=new ByteArrayOutputStream();
        volatile boolean eof,overflow,failed;boolean exited;int code;byte[] bytes;
    }
    private static Child child(ProcessBuilder command,long deadline,int max)throws Exception{
        Process p=command.start();Child value=new Child();
        Thread reader=new Thread(()->{try(InputStream in=p.getInputStream()){
            byte[] b=new byte[8192];int n;while((n=in.read(b))!=-1){synchronized(value.out){
                if(value.out.size()+n>max)value.overflow=true;else if(!value.overflow)value.out.write(b,0,n);}}value.eof=true;
        }catch(Exception e){value.failed=true;}},"HeptaFixedN1Read");reader.setDaemon(true);reader.start();
        value.exited=p.waitFor(Math.max(1,deadline-now()),TimeUnit.MILLISECONDS);if(value.exited)value.code=p.exitValue();
        reader.join(300);synchronized(value.out){value.bytes=value.out.toByteArray();}return value;
    }
}
