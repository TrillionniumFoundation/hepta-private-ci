package org.trillionnium.hepta.local;

import android.content.Context;
import android.net.Credentials;
import android.net.LocalSocket;
import android.net.LocalSocketAddress;
import android.os.Looper;
import android.os.SystemClock;
import android.provider.Settings;
import android.system.Os;
import java.io.ByteArrayOutputStream;
import java.io.DataInputStream;
import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import org.json.JSONObject;
import org.trillionnium.hepta.background.BrokerProtocol;
import org.trillionnium.hepta.background.GeneralAppContract;
import org.trillionnium.hepta.background.GeneralAppCompletedRecovery;
import org.trillionnium.hepta.background.GeneralAppRetiredOwnerRecovery;
import org.trillionnium.hepta.background.GeneralAppNeverEffectiveOrigin;
import org.trillionnium.hepta.background.GeneralAppHcsnPreNativeEvidence;
import org.trillionnium.hepta.background.GeneralAppNeverEffectiveRecovery;
import org.trillionnium.hepta.background.GeneralAppRetainedAbsence;
import org.trillionnium.hepta.background.GeneralAppUnlaunchedDisplayCleanup;
import org.trillionnium.hepta.background.GeneralAppPartialPrepareCleanup;
import org.trillionnium.hepta.background.PublicProfileAbsenceRecovery;
import org.trillionnium.hepta.background.PublicProfileBusinessAbsenceRecovery;
import org.trillionnium.hepta.background.RecoveryControllerIdentity;

/** App-owned v2 recovery. One durable cleanup claim may contact only the old
 * authenticated owner socket. Every path then requires a new independent,
 * read-only root census; replies and exit status alone never retire a lease. */
final class GeneralAppRecoveryClient {
    private GeneralAppRecoveryClient(){}
    static boolean recover(Context context,GeneralAppSession.RecoveryPermit permit)throws Exception{
        if(Looper.myLooper()==Looper.getMainLooper())throw new IOException("后台只读清理不得阻塞主线程");
        QualificationScopeConfig.FilesRoot root=new QualificationScopeConfig.FilesRoot(context);permit.requireCurrent(context);
        GeneralAppContract.Lease lease=permit.lease;
        int boot=Settings.Global.getInt(context.getContentResolver(),Settings.Global.BOOT_COUNT);
        if(permit.completed==null&&permit.retiredOwner==null)lease.requireExpired(boot,SystemClock.elapsedRealtime());
        else if(boot!=lease.boot)throw new IOException("GENERAL_COMPLETED_RECOVERY_BOOT_CHANGED");
        File parent=MobiMindPrivateFiles.directory(new File(root.path,"general-app-v1"),false);
        File task=MobiMindPrivateFiles.directory(new File(parent,lease.task),false);
        String requestId=UUID.randomUUID().toString();File attempt=MobiMindPrivateFiles.directory(new File(task,"recovery-"+requestId),true);
        MobiMindPrivateFiles.writeNew(new File(attempt,"original-journal.json"),lease.bytes());
        final GeneralAppCompletedRecovery.Origin completed=permit.completed==null?null:permit.completed.completedOrigin(lease);
        final GeneralAppRetiredOwnerRecovery.Origin retired=permit.retiredOwner==null?null:permit.retiredOwner.retiredOwnerOrigin(lease);
        final GeneralAppNeverEffectiveOrigin never=completed==null&&retired==null&&boot==lease.boot?neverOrigin(task,attempt,lease,boot):null;
        if(retired!=null){
            MobiMindPrivateFiles.writeNew(new File(attempt,"retired-owner-origin.json"),retired.bytes());
            cleanupOnce(context,root,task,attempt,permit,retired);
        }else if(never!=null){
            MobiMindPrivateFiles.writeNew(new File(attempt,"never-effective-origin.json"),never.bytes());
            write(new File(attempt,"cleanup-attempt.json"),new JSONObject().put("schema","hepta.general-app-never-effective-readonly-attempt.v1")
                    .put("never_effective_origin_sha256",never.sha256).put("request_bytes_attempted",false).put("request_replayed",false)
                    .put("independent_current_census_required",true).put("provides_cleanup_proof",false).put("selected_target_history_absence_claimed",false));
        }else if(completed!=null){
            MobiMindPrivateFiles.writeNew(new File(attempt,"completed-broker-origin.json"),completed.bytes());
            write(new File(attempt,"cleanup-attempt.json"),new JSONObject().put("schema","hepta.general-app-completed-readonly-attempt.v1")
                    .put("completed_origin_sha256",completed.sha256).put("request_bytes_attempted",false).put("request_replayed",false)
                    .put("independent_current_absence_still_required",true).put("provides_cleanup_proof",false));
        }else if(boot==lease.boot)cleanupOnce(context,root,task,attempt,permit);
        else write(new File(attempt,"cleanup-attempt.json"),new JSONObject().put("schema","hepta.general-app-cleanup-client.v1")
                .put("boot_changed",true).put("request_bytes_attempted",false).put("request_replayed",false).put("independent_current_absence_still_required",true));
        permit.requireCurrent(context);root.unchanged(context);
        long started=SystemClock.elapsedRealtime(),deadline=started+GeneralAppContract.LIMIT_MS;
        if(retired!=null)retired.requireLease(lease,boot,started);
        else if(completed==null)lease.requireExpired(boot,started);else completed.requireLease(lease,boot,started);
        JSONObject controller=RecoveryControllerIdentity.read(context,android.os.Process.myUid(),deadline);
        File apk=new File(context.getApplicationInfo().sourceDir).getCanonicalFile();
        if(!apk.isFile()||!apk.getPath().equals(GeneralAppContract.string(controller,"source_path")))throw new IOException("当前安装路径不能确认");
        String command="CLASSPATH="+quote(apk.getPath())+" /system/bin/app_process / org.trillionnium.hepta.background.GeneralAppRecoveryMain"
                +" --owner-uid "+android.os.Process.myUid()+" --journal-sha256 "+quote(lease.journalSha256)+" --request-id "+quote(requestId)
                +" --started "+started+" --boot "+boot
                +(retired!=null?" --retired-owner-origin-sha256 "+quote(retired.sha256):
                    never!=null?" --never-effective-origin-sha256 "+quote(never.sha256):
                    completed==null?"":" --completed-origin-sha256 "+quote(completed.sha256));
        Process process=new ProcessBuilder("su","-c",command).redirectErrorStream(true).start();
        Capture capture=new Capture(process);Thread reader=new Thread(capture,"hepta-explicit-absence-output");reader.setDaemon(true);reader.start();
        boolean exited=process.waitFor(Math.max(1,deadline-SystemClock.elapsedRealtime()+1500),TimeUnit.MILLISECONDS);
        reader.join(300);byte[] bytes=capture.bytes();
        MobiMindPrivateFiles.writeNew(new File(attempt,"checker-output.txt"),bytes);
        JSONObject receipt=new JSONObject().put("schema","hepta.general-app-checker-client.v1").put("request_id",requestId)
                .put("journal_sha256",lease.journalSha256).put("exit_observed",exited).put("exit_code",exited?process.exitValue():JSONObject.NULL)
                .put("stdout_eof",capture.eof).put("stdout_overflow",capture.overflow).put("stdout_read_failed",capture.failed)
                .put("stdout_sha256",GeneralAppContract.sha(bytes)).put("current_absence_verified",false).put("journal_retired",false);
        JSONObject proof=null;String error=null;
        try{
            if(!exited||process.exitValue()!=0||!capture.eof||capture.overflow||capture.failed)throw new IOException("只读后台状态检查未完成");
            proof=retired!=null?GeneralAppRetiredOwnerRecovery.requireRecovery(GeneralAppContract.object(bytes),lease,retired,requestId,boot,started,SystemClock.elapsedRealtime()):
                    never!=null?GeneralAppNeverEffectiveRecovery.requireRecovery(GeneralAppContract.object(bytes),lease,never,requestId,boot,started,SystemClock.elapsedRealtime()):
                    completed==null?GeneralAppContract.requireRecovery(GeneralAppContract.object(bytes),lease,requestId,boot,started,SystemClock.elapsedRealtime()):
                    GeneralAppCompletedRecovery.requireRecovery(GeneralAppContract.object(bytes),lease,completed,requestId,boot,started,SystemClock.elapsedRealtime());
            if(!PublicProfileBusinessAbsenceRecovery.same(controller,proof.getJSONObject("current_controller")))throw new IOException("只读后台状态检查安装身份不一致");
            if(Settings.Global.getInt(context.getContentResolver(),Settings.Global.BOOT_COUNT)!=boot)throw new IOException("清理期间设备启动身份变化");
            permit.requireCurrent(context);root.unchanged(context);
            if(retired!=null){
                GeneralAppRetiredOwnerRecovery.Origin repeated=GeneralAppRetiredOwnerRecovery.read(
                        MobiMindPrivateFiles.read(new File(attempt,"retired-owner-origin.json"),GeneralAppRetiredOwnerRecovery.MAX_ORIGIN,true).bytes,
                        lease,boot,SystemClock.elapsedRealtime(),(name,max)->MobiMindPrivateFiles.read(new File(task,name),max,true).bytes);
                if(!retired.sha256.equals(repeated.sha256))throw new IOException("GENERAL_RETIRED_OWNER_ORIGIN_CHANGED");
                receipt.put("retired_owner_origin_sha256",retired.sha256).put("original_business_result_rewritten",false);
            }
            if(completed!=null){
                GeneralAppCompletedRecovery.Origin repeated=GeneralAppCompletedRecovery.read(
                        MobiMindPrivateFiles.read(new File(attempt,"completed-broker-origin.json"),GeneralAppCompletedRecovery.MAX_ORIGIN,true).bytes,
                        lease,boot,SystemClock.elapsedRealtime(),(name,max)->MobiMindPrivateFiles.read(new File(task,name),max,true).bytes);
                if(!completed.sha256.equals(repeated.sha256))throw new IOException("GENERAL_COMPLETED_ORIGIN_CHANGED");
                receipt.put("completed_origin_sha256",completed.sha256).put("original_business_result_rewritten",false);
            }
            if(never!=null){
                GeneralAppNeverEffectiveOrigin repeated=GeneralAppNeverEffectiveOrigin.read(
                        MobiMindPrivateFiles.read(new File(attempt,"never-effective-origin.json"),GeneralAppNeverEffectiveOrigin.MAX_ORIGIN,true).bytes,
                        lease,boot,SystemClock.elapsedRealtime(),(name,max)->neverOriginal(task,attempt,lease,name,max));
                if(!never.sha256.equals(repeated.sha256))throw new IOException("GENERAL_NEVER_EFFECTIVE_ORIGIN_CHANGED");
                receipt.put("never_effective_origin_sha256",never.sha256).put("current_generation_resources_absent",true)
                        .put("selected_target_history_absence_claimed",false).put("original_business_result_rewritten",false);
            }else receipt.put("current_absence_verified",true);
            write(new File(attempt,"absence-proof.json"),proof);
            write(new File(attempt,"before-retire.json"),receipt);
            MobiMindPrivateFiles.syncDirectory(attempt);
            permit.requireCurrent(context);
            if((completed!=null||never!=null||retired!=null)&&SystemClock.elapsedRealtime()>=deadline)throw new IOException("GENERAL_COMPLETED_RECOVERY_FINAL_DEADLINE");
            Os.remove(new File(root.path,GeneralAppContract.JOURNAL).getPath());MobiMindPrivateFiles.syncDirectory(root.path);
            receipt.put("journal_retired",true);
        }catch(Exception failure){error=HeptaAccessibilityService.message(failure);receipt.put("error",error);}
        write(new File(attempt,"RESULT.json"),receipt);
        if(error!=null)throw new IOException(error);
        return proof!=null&&receipt.getBoolean("journal_retired");
    }
    private static GeneralAppNeverEffectiveOrigin neverOrigin(File task,File attempt,GeneralAppContract.Lease lease,int boot)throws Exception{
        if(!GeneralAppNeverEffectiveOrigin.candidate(lease))return null;
        File stream=new File(task,"broker-output-stream.txt");
        if(!MobiMindPrivateFiles.exists(stream))return null; // Older/unrelated failures retain ordinary recovery.
        byte[] bytes=MobiMindPrivateFiles.read(stream,GeneralAppNeverEffectiveOrigin.MAX_BROKER,true).bytes;
        GeneralAppNeverEffectiveOrigin.Recognition recognized=GeneralAppNeverEffectiveOrigin.recognize(lease,bytes);
        if(recognized==null)return null;
        // Freeze only byte-identical original HCSN config; never substitute a
        // later runtime selection for the cleanup receipt's source hash.
        if(GeneralAppHcsnPreNativeEvidence.candidate(lease)){
            byte[] cleanup=neverOriginal(task,attempt,lease,GeneralAppHcsnPreNativeEvidence.CLEANUP_FILE,GeneralAppContract.MAX_JOURNAL);
            File files=task.getParentFile().getParentFile();
            File model=MobiMindPrivateFiles.directory(new File(files,"model"),false);
            byte[] config=MobiMindPrivateFiles.read(new File(model,"runtime-config.json"),GeneralAppContract.MAX_JOURNAL,true).bytes;
            GeneralAppHcsnPreNativeEvidence.requireConfiguration(lease,cleanup,config);
            MobiMindPrivateFiles.writeNew(new File(attempt,GeneralAppHcsnPreNativeEvidence.CONFIG_FILE),config);
        }
        // Recognition commits the subtype; any absent/changed original fails.
        return GeneralAppNeverEffectiveOrigin.captureRecognized(recognized,lease,boot,SystemClock.elapsedRealtime(),
                (name,max)->neverOriginal(task,attempt,lease,name,max));
    }
    private static byte[] neverOriginal(File task,File attempt,GeneralAppContract.Lease lease,String name,int maximum)throws Exception{
        GeneralAppNeverEffectiveOrigin.bound(name);
        if(GeneralAppHcsnPreNativeEvidence.CONFIG_FILE.equals(name))
            return MobiMindPrivateFiles.read(new File(attempt,name),maximum,true).bytes;
        if(GeneralAppHcsnPreNativeEvidence.CLEANUP_FILE.equals(name)){
            File root=task.getParentFile().getParentFile();
            File runs=MobiMindPrivateFiles.directory(new File(root,"hcsn-model-runs-v1"),false);
            File run=MobiMindPrivateFiles.directory(new File(runs,GeneralAppHcsnPreNativeEvidence.workerGeneration(lease)),false);
            return MobiMindPrivateFiles.read(new File(run,"LEASED-HTP-CLEANUP.json"),maximum,true).bytes;
        }
        return MobiMindPrivateFiles.read(new File(task,name),maximum,true).bytes;
    }
    private static void cleanupOnce(Context context,QualificationScopeConfig.FilesRoot root,File task,File attempt,
            GeneralAppSession.RecoveryPermit permit)throws Exception{
        cleanupOnce(context,root,task,attempt,permit,null);
    }
    private static void cleanupOnce(Context context,QualificationScopeConfig.FilesRoot root,File task,File attempt,
            GeneralAppSession.RecoveryPermit permit,GeneralAppRetiredOwnerRecovery.Origin retired)throws Exception{
        GeneralAppContract.Lease lease=permit.lease;File claimPath=new File(task,"retained-cleanup.claim.agent.v1.json");
        JSONObject old=lease.json();String commitment=GeneralAppContract.string(old,"retained_nonce_sha256");
        if(MobiMindPrivateFiles.exists(claimPath)){
            MobiMindPrivateFiles.Read originalClaim=MobiMindPrivateFiles.read(claimPath,8192,true);
            JSONObject claim=GeneralAppContract.object(originalClaim.bytes);
            GeneralAppContract.keys(claim,"schema","task_id","generation","target_sha256","scope_sha256","journal_sha256",
                    "token_sha256","request_id","request_record_sha256");
            requireClaim(claim,lease,commitment);
            write(new File(attempt,"cleanup-attempt.json"),new JSONObject().put("schema","hepta.general-app-cleanup-client.v1")
                    .put("consumed_request_id",GeneralAppContract.string(claim,"request_id")).put("request_bytes_attempted",false)
                    .put("request_replayed",false).put("prior_claim_preserved",true).put("independent_current_absence_still_required",true));
            if(retired==null)GeneralAppEmptyFinalizer.once(context,root,task,attempt,permit,originalClaim,claim);
            return;
        }
        MobiMindPrivateFiles.Read key=MobiMindPrivateFiles.read(new File(task,"cleanup.key"),64,true);
        String nonce=new String(key.bytes,StandardCharsets.US_ASCII);
        if(!nonce.matches("[0-9a-f]{64}")||!commitment.equals(GeneralAppContract.sha(key.bytes)))throw new IOException("只读清理凭据身份不一致");
        long began=SystemClock.elapsedRealtime(),deadline=began+BrokerProtocol.RetainedCleanupRequest.LIMIT_MS;
        if(retired==null)lease.requireExpired(lease.boot,began);else retired.requireLease(lease,lease.boot,began);
        String id=UUID.randomUUID().toString();
        JSONObject wire=new JSONObject().put("version",lease.choice.known()?1:2).put("op",lease.choice.known()?"cleanup_retained_profile":"cleanup_retained_explicit_readonly").put("request_id",id)
                .put("generation",lease.generation).put("task_id",lease.task).put("display_scope_sha256",lease.scope.sha256)
                .put("profile_target_sha256",lease.target.sha256).put("nonce",nonce).put("started_elapsed_ms",began).put("deadline_elapsed_ms",deadline);
        if(retired!=null)wire.put("version",lease.choice.known()?3:4)
                .put("op",lease.choice.known()?BrokerProtocol.RetiredOwnerCleanupRequest.PROFILE_OPERATION:BrokerProtocol.RetiredOwnerCleanupRequest.EXPLICIT_OPERATION)
                .put("retired_owner_origin_sha256",retired.sha256);
        byte[] bytes=wire.toString().getBytes(StandardCharsets.UTF_8);
        BrokerProtocol.RetiredOwnerCleanupRequest retiredRequest=retired==null?null:BrokerProtocol.RetiredOwnerCleanupRequest.parse(bytes);
        BrokerProtocol.RetainedCleanupRequest request=retiredRequest==null?BrokerProtocol.RetainedCleanupRequest.parse(bytes):retiredRequest.original;
        JSONObject requestRecord=new JSONObject().put("schema",retired==null?"hepta.general-app-cleanup-request.v1":"hepta.general-app-retired-owner-cleanup-request.v1")
                .put("request",new JSONObject(retiredRequest==null?request.evidence():retiredRequest.evidence())).put("request_sha256",GeneralAppContract.sha(bytes))
                .put("journal_sha256",lease.journalSha256).put("secret_archived",false);
        byte[] record=requestRecord.toString().getBytes(StandardCharsets.UTF_8);MobiMindPrivateFiles.writeNew(new File(attempt,"cleanup-request.json"),record);
        boolean attempted=false,connected=false;int peerPid=-1;JSONObject response=null;String failure=null;
        AtomicBoolean done=new AtomicBoolean();
        try(LocalSocket socket=new LocalSocket()){
            Thread closer=new Thread(()->{
                while(!done.get()&&SystemClock.elapsedRealtime()<deadline){try{Thread.sleep(Math.max(1,Math.min(50,deadline-SystemClock.elapsedRealtime())));}catch(InterruptedException ignored){}}
                if(!done.get())try{socket.close();}catch(Exception ignored){}
            },"hepta-explicit-cleanup-deadline");closer.setDaemon(true);closer.start();
            socket.connect(new LocalSocketAddress(BrokerProtocol.retainedCleanupSocket(lease.generation),LocalSocketAddress.Namespace.ABSTRACT));
            Credentials peer=socket.getPeerCredentials();if(peer==null||peer.getUid()!=0||peer.getPid()<=0)throw new IOException("只读清理服务不是 root 对端");
            connected=true;peerPid=peer.getPid();permit.requireCurrent(context);key.unchangedPath();root.unchanged(context);
            if(Settings.Global.getInt(context.getContentResolver(),Settings.Global.BOOT_COUNT)!=lease.boot)throw new IOException("清理期间设备已重启");
            JSONObject claim=new JSONObject().put("schema","hepta.general-app-cleanup-claim.v1").put("task_id",lease.task)
                    .put("generation",lease.generation).put("target_sha256",lease.target.sha256).put("scope_sha256",lease.scope.sha256)
                    .put("journal_sha256",lease.journalSha256).put("token_sha256",commitment).put("request_id",id)
                    .put("request_record_sha256",GeneralAppContract.sha(record));
            requireClaim(claim,lease,commitment);MobiMindPrivateFiles.writeNew(claimPath,claim.toString().getBytes(StandardCharsets.UTF_8));
            MobiMindPrivateFiles.syncDirectory(task);
            timeout(socket,deadline);attempted=true;BrokerProtocol.writeFrame(socket.getOutputStream(),bytes);
            timeout(socket,deadline);DataInputStream input=new DataInputStream(socket.getInputStream());int size=input.readInt();
            if(size<=0||size>BrokerProtocol.MAX_RESPONSE)throw new IOException("只读清理回复长度无效");
            byte[] reply=new byte[size];input.readFully(reply);timeout(socket,deadline);response=GeneralAppContract.object(reply);
            // A cleanup receipt is not journal-retirement proof. The separate checker below
            // reparses full live/history/process evidence before any retirement.
            if(retired!=null){
                GeneralAppRetiredOwnerRecovery.requireAttempt(response,lease,retired,retiredRequest,SystemClock.elapsedRealtime());
                permit.retiredOwner.resource.awaitRetiredOwnerBrokerExit(lease,deadline);
            }else{
            String schema=GeneralAppContract.string(response,"schema");
            if(!(schema.matches("hepta\\.retained-profile-cleanup-attempt\\.v[1-4]")||GeneralAppRetainedAbsence.ATTEMPT_SCHEMA.equals(schema)
                    ||GeneralAppPartialPrepareCleanup.ATTEMPT_SCHEMA.equals(schema)
                    ||GeneralAppUnlaunchedDisplayCleanup.ATTEMPT_SCHEMA.equals(schema))
                    ||!PublicProfileBusinessAbsenceRecovery.same(response.getJSONObject("request"),new JSONObject(request.evidence()))
                    ||!Boolean.TRUE.equals(response.get("claimed"))||!Boolean.TRUE.equals(response.get("entered"))||!Boolean.TRUE.equals(response.get("finished"))
                    ||!Boolean.FALSE.equals(response.get("business_admission_restored"))||!Boolean.FALSE.equals(response.get("business_deadline_extended"))
                    ||!Boolean.FALSE.equals(response.get("old_failure_rewritten"))||!Boolean.FALSE.equals(response.get("request_replayed"))
                    ||GeneralAppContract.number(response,"finished_elapsed_ms")<began||GeneralAppContract.number(response,"finished_elapsed_ms")>=deadline)
                throw new IOException("只读清理回复身份或终态无效");
            if(GeneralAppRetainedAbsence.ATTEMPT_SCHEMA.equals(schema))
                GeneralAppRetainedAbsence.requireAttempt(response,lease,request,SystemClock.elapsedRealtime());
            if(GeneralAppUnlaunchedDisplayCleanup.ATTEMPT_SCHEMA.equals(schema))
                GeneralAppUnlaunchedDisplayCleanup.requireAttempt(response,lease,request,SystemClock.elapsedRealtime());
            if(GeneralAppPartialPrepareCleanup.ATTEMPT_SCHEMA.equals(schema))
                GeneralAppPartialPrepareCleanup.requireAttempt(response,lease,request,SystemClock.elapsedRealtime());
            }
        }catch(Exception error){failure=HeptaAccessibilityService.message(error);}
        finally{
            done.set(true);Arrays.fill(bytes,(byte)0);Arrays.fill(key.bytes,(byte)0);
            write(new File(attempt,"cleanup-attempt.json"),new JSONObject().put("schema","hepta.general-app-cleanup-client.v1")
                    .put("request_id",id).put("generation",lease.generation).put("journal_sha256",lease.journalSha256)
                    .put("root_peer_authenticated",connected).put("peer_pid",peerPid).put("request_bytes_attempted",attempted)
                    .put("request_replayed",false).put("response",response==null?JSONObject.NULL:response)
                    .put("failure",failure==null?JSONObject.NULL:failure).put("independent_current_absence_still_required",true));
        }
    }
    private static void requireClaim(JSONObject claim,GeneralAppContract.Lease lease,String commitment)throws Exception{
        if(!"hepta.general-app-cleanup-claim.v1".equals(GeneralAppContract.string(claim,"schema"))
                ||!lease.task.equals(GeneralAppContract.string(claim,"task_id"))||!lease.generation.equals(GeneralAppContract.string(claim,"generation"))
                ||!lease.target.sha256.equals(GeneralAppContract.string(claim,"target_sha256"))||!lease.scope.sha256.equals(GeneralAppContract.string(claim,"scope_sha256"))
                ||!lease.journalSha256.equals(GeneralAppContract.string(claim,"journal_sha256"))||!commitment.equals(GeneralAppContract.string(claim,"token_sha256"))
                ||!GeneralAppContract.string(claim,"request_id").matches("[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
                ||!GeneralAppContract.string(claim,"request_record_sha256").matches("[0-9a-f]{64}"))throw new IOException("只读清理预约不属于当前原始会话，拒绝重放");
    }
    private static void timeout(LocalSocket socket,long deadline)throws Exception{
        long left=deadline-SystemClock.elapsedRealtime();if(left<=0)throw new IOException("只读清理请求已到期");socket.setSoTimeout((int)Math.min(Integer.MAX_VALUE,left));
    }
    private static void write(File file,JSONObject value)throws Exception{MobiMindPrivateFiles.writeNew(file,value.toString().getBytes(StandardCharsets.UTF_8));}
    private static String quote(String value){return "'"+value.replace("'","'\\''")+"'";}
    private static final class Capture implements Runnable {
        final Process process;final ByteArrayOutputStream out=new ByteArrayOutputStream();volatile boolean eof,overflow,failed;
        Capture(Process p){process=p;}
        public void run(){try(InputStream in=process.getInputStream()){byte[] b=new byte[8192];int n;while((n=in.read(b))!=-1)synchronized(out){
            if(out.size()+n>GeneralAppContract.MAX_RECOVERY_OUTPUT)overflow=true;else if(!overflow)out.write(b,0,n);}eof=true;
        }catch(Exception failure){failed=true;}}
        byte[] bytes(){synchronized(out){return out.toByteArray();}}
    }
}
