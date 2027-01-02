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
import org.trillionnium.hepta.background.ExplicitReadOnlyContract;
import org.trillionnium.hepta.background.PublicProfileAbsenceRecovery;
import org.trillionnium.hepta.background.PublicProfileBusinessAbsenceRecovery;
import org.trillionnium.hepta.background.RecoveryControllerIdentity;

/** App-owned v2 recovery. One durable cleanup claim may contact only the old
 * authenticated owner socket. Every path then requires a new independent,
 * read-only root census; replies and exit status alone never retire a lease. */
final class ExplicitReadOnlyRecoveryClient {
    private ExplicitReadOnlyRecoveryClient(){}
    static boolean recover(Context context,ExplicitReadOnlySession.RecoveryPermit permit)throws Exception{
        if(Looper.myLooper()==Looper.getMainLooper())throw new IOException("后台只读清理不得阻塞主线程");
        QualificationScopeConfig.FilesRoot root=new QualificationScopeConfig.FilesRoot(context);permit.requireCurrent(context);
        ExplicitReadOnlyContract.Lease lease=permit.lease;
        int boot=Settings.Global.getInt(context.getContentResolver(),Settings.Global.BOOT_COUNT);
        lease.requireExpired(boot,SystemClock.elapsedRealtime());
        File parent=MobiMindPrivateFiles.directory(new File(root.path,"explicit-readonly-v2"),false);
        File task=MobiMindPrivateFiles.directory(new File(parent,lease.task),false);
        String requestId=UUID.randomUUID().toString();File attempt=MobiMindPrivateFiles.directory(new File(task,"recovery-"+requestId),true);
        MobiMindPrivateFiles.writeNew(new File(attempt,"original-journal.json"),lease.bytes());
        if(boot==lease.boot)cleanupOnce(context,root,task,attempt,permit);
        else write(new File(attempt,"cleanup-attempt.json"),new JSONObject().put("schema","hepta.explicit-readonly-cleanup-client.v2")
                .put("boot_changed",true).put("request_bytes_attempted",false).put("request_replayed",false).put("independent_current_absence_still_required",true));
        permit.requireCurrent(context);root.unchanged(context);
        long started=SystemClock.elapsedRealtime(),deadline=started+ExplicitReadOnlyContract.LIMIT_MS;
        lease.requireExpired(boot,started);
        JSONObject controller=RecoveryControllerIdentity.read(context,android.os.Process.myUid(),deadline);
        File apk=new File(context.getApplicationInfo().sourceDir).getCanonicalFile();
        if(!apk.isFile()||!apk.getPath().equals(ExplicitReadOnlyContract.string(controller,"source_path")))throw new IOException("当前安装路径不能确认");
        String command="CLASSPATH="+quote(apk.getPath())+" /system/bin/app_process / org.trillionnium.hepta.background.ExplicitReadOnlyRecoveryMain"
                +" --owner-uid "+android.os.Process.myUid()+" --journal-sha256 "+quote(lease.journalSha256)+" --request-id "+quote(requestId)
                +" --started "+started+" --boot "+boot;
        Process process=new ProcessBuilder("su","-c",command).redirectErrorStream(true).start();
        Capture capture=new Capture(process);Thread reader=new Thread(capture,"hepta-explicit-absence-output");reader.setDaemon(true);reader.start();
        boolean exited=process.waitFor(Math.max(1,deadline-SystemClock.elapsedRealtime()+1500),TimeUnit.MILLISECONDS);
        reader.join(300);byte[] bytes=capture.bytes();
        MobiMindPrivateFiles.writeNew(new File(attempt,"checker-output.txt"),bytes);
        JSONObject receipt=new JSONObject().put("schema","hepta.explicit-readonly-checker-client.v2").put("request_id",requestId)
                .put("journal_sha256",lease.journalSha256).put("exit_observed",exited).put("exit_code",exited?process.exitValue():JSONObject.NULL)
                .put("stdout_eof",capture.eof).put("stdout_overflow",capture.overflow).put("stdout_read_failed",capture.failed)
                .put("stdout_sha256",ExplicitReadOnlyContract.sha(bytes)).put("current_absence_verified",false).put("journal_retired",false);
        JSONObject proof=null;String error=null;
        try{
            if(!exited||process.exitValue()!=0||!capture.eof||capture.overflow||capture.failed)throw new IOException("只读后台状态检查未完成");
            proof=ExplicitReadOnlyContract.requireRecovery(ExplicitReadOnlyContract.object(bytes),lease,requestId,boot,started,SystemClock.elapsedRealtime());
            if(!PublicProfileBusinessAbsenceRecovery.same(controller,proof.getJSONObject("current_controller")))throw new IOException("只读后台状态检查安装身份不一致");
            if(Settings.Global.getInt(context.getContentResolver(),Settings.Global.BOOT_COUNT)!=boot)throw new IOException("清理期间设备启动身份变化");
            permit.requireCurrent(context);root.unchanged(context);
            receipt.put("current_absence_verified",true);
            write(new File(attempt,"absence-proof.json"),proof);
            write(new File(attempt,"before-retire.json"),receipt);
            MobiMindPrivateFiles.syncDirectory(attempt);
            permit.requireCurrent(context);
            Os.remove(new File(root.path,ExplicitReadOnlyContract.JOURNAL).getPath());MobiMindPrivateFiles.syncDirectory(root.path);
            receipt.put("journal_retired",true);
        }catch(Exception failure){error=HeptaAccessibilityService.message(failure);receipt.put("error",error);}
        write(new File(attempt,"RESULT.json"),receipt);
        if(error!=null)throw new IOException(error);
        return proof!=null&&receipt.getBoolean("journal_retired");
    }
    private static void cleanupOnce(Context context,QualificationScopeConfig.FilesRoot root,File task,File attempt,
            ExplicitReadOnlySession.RecoveryPermit permit)throws Exception{
        ExplicitReadOnlyContract.Lease lease=permit.lease;File claimPath=new File(task,"retained-cleanup.claim.v2.json");
        JSONObject old=lease.json();String commitment=ExplicitReadOnlyContract.string(old,"retained_nonce_sha256");
        if(MobiMindPrivateFiles.exists(claimPath)){
            JSONObject claim=ExplicitReadOnlyContract.object(MobiMindPrivateFiles.read(claimPath,8192,true).bytes);
            ExplicitReadOnlyContract.keys(claim,"schema","task_id","generation","target_sha256","scope_sha256","journal_sha256",
                    "token_sha256","request_id","request_record_sha256");
            requireClaim(claim,lease,commitment);
            write(new File(attempt,"cleanup-attempt.json"),new JSONObject().put("schema","hepta.explicit-readonly-cleanup-client.v2")
                    .put("consumed_request_id",ExplicitReadOnlyContract.string(claim,"request_id")).put("request_bytes_attempted",false)
                    .put("request_replayed",false).put("prior_claim_preserved",true).put("independent_current_absence_still_required",true));
            return;
        }
        MobiMindPrivateFiles.Read key=MobiMindPrivateFiles.read(new File(task,"cleanup.key"),64,true);
        String nonce=new String(key.bytes,StandardCharsets.US_ASCII);
        if(!nonce.matches("[0-9a-f]{64}")||!commitment.equals(ExplicitReadOnlyContract.sha(key.bytes)))throw new IOException("只读清理凭据身份不一致");
        long began=SystemClock.elapsedRealtime(),deadline=began+BrokerProtocol.RetainedCleanupRequest.LIMIT_MS;lease.requireExpired(lease.boot,began);
        String id=UUID.randomUUID().toString();
        JSONObject wire=new JSONObject().put("version",2).put("op","cleanup_retained_explicit_readonly").put("request_id",id)
                .put("generation",lease.generation).put("task_id",lease.task).put("display_scope_sha256",lease.scope.sha256)
                .put("profile_target_sha256",lease.target.sha256).put("nonce",nonce).put("started_elapsed_ms",began).put("deadline_elapsed_ms",deadline);
        byte[] bytes=wire.toString().getBytes(StandardCharsets.UTF_8);
        BrokerProtocol.RetainedCleanupRequest request=BrokerProtocol.RetainedCleanupRequest.parse(bytes);
        JSONObject requestRecord=new JSONObject().put("schema","hepta.explicit-readonly-cleanup-request.v2")
                .put("request",new JSONObject(request.evidence())).put("request_sha256",ExplicitReadOnlyContract.sha(bytes))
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
            JSONObject claim=new JSONObject().put("schema","hepta.explicit-readonly-cleanup-claim.v2").put("task_id",lease.task)
                    .put("generation",lease.generation).put("target_sha256",lease.target.sha256).put("scope_sha256",lease.scope.sha256)
                    .put("journal_sha256",lease.journalSha256).put("token_sha256",commitment).put("request_id",id)
                    .put("request_record_sha256",ExplicitReadOnlyContract.sha(record));
            requireClaim(claim,lease,commitment);MobiMindPrivateFiles.writeNew(claimPath,claim.toString().getBytes(StandardCharsets.UTF_8));
            MobiMindPrivateFiles.syncDirectory(task);
            timeout(socket,deadline);attempted=true;BrokerProtocol.writeFrame(socket.getOutputStream(),bytes);
            timeout(socket,deadline);DataInputStream input=new DataInputStream(socket.getInputStream());int size=input.readInt();
            if(size<=0||size>BrokerProtocol.MAX_RESPONSE)throw new IOException("只读清理回复长度无效");
            byte[] reply=new byte[size];input.readFully(reply);timeout(socket,deadline);response=ExplicitReadOnlyContract.object(reply);
            // A cleanup receipt is observation only. The separate checker below
            // reparses full live/history/process evidence before any retirement.
            String schema=ExplicitReadOnlyContract.string(response,"schema");
            boolean explicitUnlaunchedReceipt=org.trillionnium.hepta.background.ExplicitReadOnlyUnlaunchedDisplayCleanup.ATTEMPT_SCHEMA.equals(schema);
            if(explicitUnlaunchedReceipt)org.trillionnium.hepta.background.ExplicitReadOnlyUnlaunchedDisplayCleanup.requireAttempt(response,lease,request,SystemClock.elapsedRealtime());
            boolean contactsReceipt="hepta.contacts-retained-cleanup-attempt.v1".equals(schema)&&lease.contactsPlan!=null
                    &&lease.contactsPlan.sha256.equals(response.optString("plan_sha256",""));
            if(!(schema.matches("hepta\\.retained-profile-cleanup-attempt\\.v[1-4]")||contactsReceipt||explicitUnlaunchedReceipt)
                    ||!PublicProfileBusinessAbsenceRecovery.same(response.getJSONObject("request"),new JSONObject(request.evidence()))
                    ||!Boolean.TRUE.equals(response.get("claimed"))||!Boolean.TRUE.equals(response.get("entered"))||!Boolean.TRUE.equals(response.get("finished"))
                    ||!Boolean.FALSE.equals(response.get("business_admission_restored"))||!Boolean.FALSE.equals(response.get("business_deadline_extended"))
                    ||!Boolean.FALSE.equals(response.get("old_failure_rewritten"))||!Boolean.FALSE.equals(response.get("request_replayed"))
                    ||ExplicitReadOnlyContract.number(response,"finished_elapsed_ms")<began||ExplicitReadOnlyContract.number(response,"finished_elapsed_ms")>=deadline)
                throw new IOException("只读清理回复身份或终态无效");
        }catch(Exception error){failure=HeptaAccessibilityService.message(error);}
        finally{
            done.set(true);Arrays.fill(bytes,(byte)0);Arrays.fill(key.bytes,(byte)0);
            write(new File(attempt,"cleanup-attempt.json"),new JSONObject().put("schema","hepta.explicit-readonly-cleanup-client.v2")
                    .put("request_id",id).put("generation",lease.generation).put("journal_sha256",lease.journalSha256)
                    .put("root_peer_authenticated",connected).put("peer_pid",peerPid).put("request_bytes_attempted",attempted)
                    .put("request_replayed",false).put("response",response==null?JSONObject.NULL:response)
                    .put("failure",failure==null?JSONObject.NULL:failure).put("independent_current_absence_still_required",true));
        }
    }
    private static void requireClaim(JSONObject claim,ExplicitReadOnlyContract.Lease lease,String commitment)throws Exception{
        if(!"hepta.explicit-readonly-cleanup-claim.v2".equals(ExplicitReadOnlyContract.string(claim,"schema"))
                ||!lease.task.equals(ExplicitReadOnlyContract.string(claim,"task_id"))||!lease.generation.equals(ExplicitReadOnlyContract.string(claim,"generation"))
                ||!lease.target.sha256.equals(ExplicitReadOnlyContract.string(claim,"target_sha256"))||!lease.scope.sha256.equals(ExplicitReadOnlyContract.string(claim,"scope_sha256"))
                ||!lease.journalSha256.equals(ExplicitReadOnlyContract.string(claim,"journal_sha256"))||!commitment.equals(ExplicitReadOnlyContract.string(claim,"token_sha256"))
                ||!ExplicitReadOnlyContract.string(claim,"request_id").matches("[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
                ||!ExplicitReadOnlyContract.string(claim,"request_record_sha256").matches("[0-9a-f]{64}"))throw new IOException("只读清理预约不属于当前原始会话，拒绝重放");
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
            if(out.size()+n>ExplicitReadOnlyContract.MAX_RECOVERY_OUTPUT)overflow=true;else if(!overflow)out.write(b,0,n);}eof=true;
        }catch(Exception failure){failed=true;}}
        byte[] bytes(){synchronized(out){return out.toByteArray();}}
    }
}
