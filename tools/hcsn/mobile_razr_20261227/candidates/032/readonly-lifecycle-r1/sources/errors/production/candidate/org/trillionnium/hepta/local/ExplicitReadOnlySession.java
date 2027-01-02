package org.trillionnium.hepta.local;

import android.content.Context;
import android.hardware.display.DisplayManager;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.provider.Settings;
import android.system.Os;
import android.view.Display;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.CopyOnWriteArrayList;
import org.json.JSONObject;
import org.trillionnium.hepta.background.BrokerProtocol;
import org.trillionnium.hepta.background.ExplicitProfileTarget;
import org.trillionnium.hepta.background.ExplicitReadOnlyContract;
import org.trillionnium.hepta.background.PublicOwnGroupPolicy;
import org.trillionnium.hepta.background.WindowOwnership;
import org.trillionnium.hepta.background.ProfileInstallation;
import org.trillionnium.hepta.background.ContactsReadOnlyPlan;

/** Ordinary explicitly selected additional App: one launch, one read-only initial
 * view, one normal close. This path has no model or input dispatcher. A separate
 * v2 durable record blocks other work after interruption until current absence
 * is proved; legacy task records and claims are never replaced or retired here.
 */
final class ExplicitReadOnlySession {
    interface Listener { void onExplicitReadOnlyChanged(); }
    private final LocalProbeApplication app;
    private final Handler mainHandler=new Handler(Looper.getMainLooper());
    private final CopyOnWriteArrayList<Listener> listeners=new CopyOnWriteArrayList<>();
    private volatile boolean running;
    private volatile String message="可明确选择其他工作资料应用，查看其独立后台首页后退出。";
    private volatile Run active;
    // Published before running becomes visible, including the catalogue/PM
    // preparation interval in which there is deliberately no Run or display.
    private LocalModelEngine.ExternalRunLease currentReservation;
    ExplicitReadOnlySession(LocalProbeApplication app){this.app=app;}
    boolean running(){return running;}
    String message(){return message;}
    void addListener(Listener listener){listeners.addIfAbsent(listener);}
    void removeListener(Listener listener){listeners.remove(listener);}
    private void changed(){mainHandler.post(()->{for(Listener listener:listeners)listener.onExplicitReadOnlyChanged();});}
    static boolean hasPending(Context context){
        try{return MobiMindPrivateFiles.exists(new File(context.getFilesDir().getCanonicalFile(),ExplicitReadOnlyContract.JOURNAL));}
        catch(Exception unknown){return true;}
    }
    static ExplicitReadOnlyContract.Lease pending(Context context)throws Exception{
        QualificationScopeConfig.FilesRoot root=new QualificationScopeConfig.FilesRoot(context);
        return new ExplicitReadOnlyContract.Lease(MobiMindPrivateFiles.read(new File(root.path,ExplicitReadOnlyContract.JOURNAL),
                ExplicitReadOnlyContract.MAX_JOURNAL,true).bytes,android.os.Process.myUid());
    }
    void start(ExplicitProfilePreferences.Selection selected){
        app.requireExplicitReadOnlyIdle(false);
        if(running||hasPending(app)||selected==null)throw new IllegalStateException("所选应用后台空间尚未空闲");
        String task=UUID.randomUUID().toString().replace("-","");
        LocalModelEngine.ExternalRunLease reservation=app.modelEngine().reserveExternal(task);
        try{beginReservation(reservation);}catch(RuntimeException failure){reservation.releaseAfterTerminalPublication(true);throw failure;}
        message="正在核验所选安装并读取独立后台首页……";
        Runnable worker=()->{
            Run run=null;boolean known=false;String failure=null;JSONObject observed=null;
            try{
                requireCurrentReservation(reservation);
                ExplicitProfilePreferences.requireSaved(app,selected);
                ExplicitProfileCatalogueClient.requireCurrent(app,selected.choice,selected.target);
                requireCurrentReservation(reservation);
                run=new Run(selected,task,reservation);publishRun(reservation,run);run.start();
                observed=ExplicitReadOnlyObservation.capture(HeptaAccessibilityService.connected(),this,run.directory);
            }catch(Exception error){failure=HeptaAccessibilityService.message(error);if(run!=null)run.rememberFirstFailure(error,failure);}
            finally{
                try{
                    known=run==null?!hasPending(app):run.closeAndPublish(observed,failure);
                    // No process is ever attached to this capacity reservation.
                    // An unknown display remains blocked by its durable v2 lease;
                    // releasing the empty model slot does not retire that lease.
                    if(known||hasPending(app))reservation.releaseAfterTerminalPublication(true);
                }catch(Exception error){known=false;String publicationError=HeptaAccessibilityService.message(error);
                    if(run!=null)run.publishFailureEvidence("finalizer-error-evidence.v1.json",error);
                    failure=failure==null?publicationError:failure+"\n终态处理失败："+publicationError;}
                String terminal=known?(observed==null?"首页查看未完成，后台空间已退出。":"已读取所选应用的后台初始画面，后台空间已退出。")
                        :"所选应用后台退出尚未确认；请使用该应用的后台清理按钮。";
                if(failure!=null)terminal+="\n"+failure;
                if(observed!=null&&!observed.optBoolean("ax_complete",false))terminal+="\n截图已保存；可访问性文字读取不完整，未将其用于操作。";
                finishReservation(reservation,terminal);
            }
        };
        startWorker(worker,"hepta-explicit-readonly",reservation);
    }
    private synchronized void beginReservation(LocalModelEngine.ExternalRunLease reservation){
        if(reservation==null||running||currentReservation!=null||active!=null||reservation.isCancellationRequested())
            throw new IllegalStateException("所选应用只读容量已变化或已停止");
        currentReservation=reservation;running=true;
    }
    private synchronized void requireCurrentReservation(LocalModelEngine.ExternalRunLease reservation){
        if(!running||reservation==null||currentReservation!=reservation||reservation.isCancellationRequested())
            throw new IllegalStateException("所选应用只读查看已停止");
    }
    private synchronized void publishRun(LocalModelEngine.ExternalRunLease reservation,Run run){
        requireCurrentReservation(reservation);
        if(active!=null||run==null||run.reservation!=reservation)throw new IllegalStateException("只读会话准备归属不一致");
        active=run;
    }
    private boolean finishReservation(LocalModelEngine.ExternalRunLease reservation,String terminal){
        synchronized(this){
            if(currentReservation!=reservation)return false;
            active=null;currentReservation=null;message=terminal;running=false;
        }
        // Publish only after the original owner finished its terminal state.
        // This is UI notification, not task admission or cleanup authority.
        changed();return true;
    }
    private void startWorker(Runnable worker,String name,LocalModelEngine.ExternalRunLease reservation){
        try{new Thread(worker,name).start();}
        catch(RuntimeException|Error failure){
            reservation.cancel();reservation.releaseAfterTerminalPublication(true);
            finishReservation(reservation,"所选应用后台工作线程未开始，未创建后台空间。");throw failure;
        }
    }
    void stop(){
        LocalModelEngine.ExternalRunLease reservation;synchronized(this){reservation=currentReservation;}
        // No privileged process is attached: this only sets the captured lease's
        // cancellation flags. Cleanup remains the owning worker's responsibility.
        if(reservation!=null)reservation.cancel();
    }
    String taskId(){Run r=readRun();return r.task;}
    String generation(){return readRun().generation;}
    ExplicitProfileTarget target(){return readRun().selected.target;}
    ProfileInstallation observedTarget(){Run r=readRun();return r.contactsPlan==null?r.selected.target:r.contactsPlan.logical;}
    ContactsReadOnlyPlan contactsPlan(){return readRun().contactsPlan;}
    int displayId(){return readRun().display;}
    long expiresElapsed(){return readRun().expires;}
    void requireReadActive(){readRun().requireReadActive();}
    WindowOwnership window(int window,int task,long deadline)throws Exception{return readRun().window(window,task,deadline);}
    private Run readRun(){Run r=active;if(!running||r==null)throw new IllegalStateException("所选应用只读会话已结束");return r;}

    /** Main-thread recovery admission is tied to one actually read pending v2
     * record; it is not a generic flag to bypass an unrelated task barrier. */
    static final class RecoveryPermit {
        final ExplicitReadOnlyContract.Lease lease;
        private RecoveryPermit(ExplicitReadOnlyContract.Lease lease){this.lease=lease;}
        void requireCurrent(Context context)throws Exception{
            if(!lease.journalSha256.equals(pending(context).journalSha256))throw new IllegalStateException("只读会话记录已变化");
        }
    }
    void recover(){
        app.requireExplicitReadOnlyIdle(true);if(running)throw new IllegalStateException("只读会话仍在运行");
        try{
            RecoveryPermit permit=new RecoveryPermit(pending(app));permit.requireCurrent(app);
            int boot=Settings.Global.getInt(app.getContentResolver(),Settings.Global.BOOT_COUNT);
            if(boot==permit.lease.boot&&SystemClock.elapsedRealtime()<=permit.lease.expires+2000)
                throw new IllegalStateException("上一次后台查看仍在退出，请等待原租约结束后再清理。");
            LocalModelEngine.ExternalRunLease reservation=app.modelEngine().reserveExplicitReadOnlyRecovery(permit);
            try{beginReservation(reservation);}catch(RuntimeException failure){reservation.releaseAfterTerminalPublication(true);throw failure;}
            message="正在核验并清理上一次所选应用的后台空间……";
            Runnable worker=()->{
                boolean known=false;String error=null;
                try{requireCurrentReservation(reservation);known=ExplicitReadOnlyRecoveryClient.recover(app,permit);}
                catch(Exception failure){error=HeptaAccessibilityService.message(failure);}
                finally{
                    // The recovery reservation itself owns no process after the
                    // bounded read-only helper exits; the durable v2 barrier is
                    // retained on every failure, independently of this slot.
                    try{reservation.releaseAfterTerminalPublication(true);}catch(Exception failure){known=false;error=HeptaAccessibilityService.message(failure);}
                    String terminal=known?"所选应用后台空间已实测不存在，可重新查看。":"所选应用后台空间仍未确认释放。";
                    if(error!=null)terminal+="\n"+error;
                    finishReservation(reservation,terminal);
                }
            };
            startWorker(worker,"hepta-explicit-readonly-recovery",reservation);
        }catch(Exception failed){throw new IllegalStateException(HeptaAccessibilityService.message(failed),failed);}
    }
    private final class Run {
        final ExplicitProfilePreferences.Selection selected;
        final String task,generation,nonce;
        final LocalModelEngine.ExternalRunLease reservation;
        final QualificationScopeConfig.FilesRoot files;
        final File directory,journal;
        final long created,expires;
        final int boot;
        final PublicOwnGroupPolicy.Scope scope;
        final Object scopeOwner=new Object();final PublicOwnGroupPolicy.LiveLease live;
        volatile String state="RESERVED";volatile int display=-1;volatile boolean spawned,launchAttempted,closing;
        JSONObject last;ContactsReadOnlyPlan contactsPlan;Process broker;Thread drain;
        final ByteArrayOutputStream output=new ByteArrayOutputStream();volatile boolean overflow,outputFailed,outputEof;
        String firstFailureEvidence,firstFailureMessage,closeFailureEvidence,closeFailureMessage;
        long firstFailureElapsed,closeFailureElapsed;
        Run(ExplicitProfilePreferences.Selection selected,String task,LocalModelEngine.ExternalRunLease reservation)throws Exception{
            this.selected=selected;this.task=task;this.reservation=reservation;
            files=new QualificationScopeConfig.FilesRoot(app);journal=new File(files.path,ExplicitReadOnlyContract.JOURNAL);
            if(MobiMindPrivateFiles.exists(journal))throw new IllegalStateException("上次所选应用会话仍未退出");
            File parent=MobiMindPrivateFiles.directory(new File(files.path,"explicit-readonly-v2"),false);
            directory=MobiMindPrivateFiles.directory(new File(parent,task),true);
            generation=UUID.randomUUID().toString();created=SystemClock.elapsedRealtime();expires=created+ExplicitReadOnlyContract.TTL_MS;
            boot=Settings.Global.getInt(app.getContentResolver(),Settings.Global.BOOT_COUNT);
            scope=new PublicOwnGroupPolicy.Scope(task,ExplicitReadOnlyContract.ownerSha(selected.choice),generation,android.os.Process.myUid(),selected.target,created,expires,boot);
            live=new PublicOwnGroupPolicy.LiveLease(scopeOwner,scope);
            byte[] random=new byte[32];new SecureRandom().nextBytes(random);StringBuilder n=new StringBuilder();for(byte b:random)n.append(String.format(java.util.Locale.ROOT,"%02x",b&255));nonce=n.toString();
            MobiMindPrivateFiles.writeNew(new File(directory,"cleanup.key"),nonce.getBytes(StandardCharsets.US_ASCII));save(true);
        }
        JSONObject record()throws Exception{return new JSONObject().put("schema",ExplicitReadOnlyContract.SCHEMA).put("capability",ExplicitProfileTarget.CAPABILITY)
                .put("task_id",task).put("generation",generation).put("owner_uid",android.os.Process.myUid()).put("boot_count",boot)
                .put("created_elapsed_ms",created).put("expires_elapsed_ms",expires).put("choice_wire",selected.choice.wire())
                .put("target_wire",selected.target.wire()).put("target_sha256",selected.target.sha256)
                .put("scope_wire",scope.wire()).put("scope_sha256",scope.sha256).put("state",state)
                .put("spawn_attempted",spawned).put("launch_attempted",launchAttempted).put("display_id",display)
                .put("last_response",last==null?JSONObject.NULL:new JSONObject(last.toString()))
                .put("retained_nonce_sha256",ExplicitReadOnlyContract.sha(nonce.getBytes(StandardCharsets.US_ASCII)));}
        synchronized void save(boolean fresh)throws Exception{
            files.unchanged(app);byte[] bytes=record().toString().getBytes(StandardCharsets.UTF_8);new ExplicitReadOnlyContract.Lease(bytes,android.os.Process.myUid());
            if(fresh){MobiMindPrivateFiles.writeNew(journal,bytes);return;}
            ExplicitReadOnlyContract.Lease before=pending(app);if(!generation.equals(before.generation)||!task.equals(before.task))throw new IllegalStateException("只读会话归属已变化");
            File tmp=new File(files.path,ExplicitReadOnlyContract.JOURNAL+"."+UUID.randomUUID().toString()+".pending");
            MobiMindPrivateFiles.writeNew(tmp,bytes);Os.rename(tmp.getPath(),journal.getPath());MobiMindPrivateFiles.syncDirectory(files.path);
        }
        void requireReadActive(){
            requireCurrentReservation(reservation);
            if(closing||!"ACTIVE".equals(state)||reservation.isCancellationRequested()||SystemClock.elapsedRealtime()>=expires)
                throw new IllegalStateException("所选应用只读会话已停止或过期");
        }
        void start()throws Exception{
            requireCurrentReservation(reservation);
            File apk=new File(app.getApplicationInfo().sourceDir).getCanonicalFile();if(!apk.isFile())throw new IllegalStateException("当前安装不可核验");
            String command="CLASSPATH="+quote(apk.getPath())+" /system/bin/app_process / org.trillionnium.hepta.background.BackgroundDisplayBroker"
                    +" --socket "+quote("hepta-bg-"+generation)+" --owner-uid "+android.os.Process.myUid()+" --generation "+quote(generation)
                    +" --allowed-packages "+quote(selected.target.packageName)+" --explicit-profile-target-v2 "+quote(selected.target.wire())
                    +" --public-own-group-scope "+quote(scope.wire())+" --retained-cleanup-token-sha256 "+quote(ExplicitReadOnlyContract.sha(nonce.getBytes(StandardCharsets.US_ASCII)))
                    +" --ttl-ms "+ExplicitReadOnlyContract.TTL_MS+" --expires-elapsed-ms "+expires;
            requireCurrentReservation(reservation);
            state="STARTING";spawned=true;save(false);requireCurrentReservation(reservation);
            broker=new ProcessBuilder("su","-c",command).redirectErrorStream(true).start();
            drain=new Thread(()->{Exception drainFailure=null;try(InputStream in=broker.getInputStream()){byte[] b=new byte[8192];int n;
                while((n=in.read(b))!=-1)synchronized(output){if(output.size()+n<=2097152)output.write(b,0,n);else overflow=true;}outputEof=true;
            }catch(Exception error){outputFailed=true;drainFailure=error;}finally{publishFinalBrokerOutput(drainFailure);}},"hepta-explicit-broker-output");drain.setDaemon(true);drain.start();
            long until=SystemClock.elapsedRealtime()+4500;
            while(true){
                if(reservation.isCancellationRequested())throw new IllegalStateException("只读任务已停止");
                try{rpc("create",-1,-1,Math.min(expires,SystemClock.elapsedRealtime()+3000),false);break;}
                catch(BackgroundSession.ConnectionUnavailable noWrite){if(SystemClock.elapsedRealtime()>=until)throw noWrite;Thread.sleep(80);}
            }
            requireReadActive();save(false);launchAttempted=true;save(false);
            rpc("launch",-1,-1,Math.min(expires,SystemClock.elapsedRealtime()+7000),false);save(false);
        }
        WindowOwnership window(int id,int task,long deadline)throws Exception{
            requireReadActive();JSONObject reply=rpc("window",id,task,deadline,false);
            WindowOwnership proof=contactsPlan==null?WindowOwnership.fromWire(reply.getString("window_ownership_wire"),selected.target):
                    WindowOwnership.fromContactsWire(reply.getString("window_ownership_wire"),contactsPlan,scope);
            proof.requireMatches(contactsPlan==null?selected.target:contactsPlan.logical,generation,display,id,task,SystemClock.elapsedRealtime());return proof;
        }
        JSONObject rpc(String operation,int window,int task,long deadline,boolean closingCall)throws Exception{
            if(!closingCall)requireCurrentReservation(reservation);
            long now=SystemClock.elapsedRealtime();if(deadline<=now||deadline>now+10000)throw new IllegalStateException("只读请求截止时间不合法");
            JSONObject request=new JSONObject().put("version",BrokerProtocol.EXPLICIT_PROFILE_READONLY_VERSION).put("op",operation)
                    .put("request_id",UUID.randomUUID().toString()).put("generation",generation).put("deadline_elapsed_ms",deadline)
                    .put("target_sha256",selected.target.sha256).put("display_scope_sha256",scope.sha256);
            if("launch".equals(operation)||"window".equals(operation))request.put("package",selected.target.packageName);
            if("window".equals(operation))request.put("window_id",window).put("task_id",task);
            BrokerProtocol.Request.parse(request.toString().getBytes(StandardCharsets.UTF_8));
            BackgroundSession.RootRpcReply result=BackgroundSession.exchangeWithPeer("hepta-bg-"+generation,generation,request,
                    (int)Math.min(10500,deadline-now+500),closingCall?null:reservation::isCancellationRequested);
            JSONObject reply=result.response;ExplicitProfileTarget actual=ExplicitProfileTarget.fromWire(reply.getString("profile_target_wire"));
            if(!selected.target.same(actual))throw new IllegalStateException("只读响应安装身份发生变化");
            if(reply.has("readonly_launch_plan")){
                ContactsReadOnlyPlan declared=ContactsReadOnlyPlan.fromEvidence(reply.getJSONObject("readonly_launch_plan"),selected.target);
                if(contactsPlan!=null&&!contactsPlan.sha256.equals(declared.sha256))throw new IllegalStateException("只读应用跳转声明已变化");
                contactsPlan=declared;
            }else if(contactsPlan!=null||ContactsReadOnlyPlan.applies(selected.target)&&Boolean.TRUE.equals(reply.get("ok"))&&"ACTIVE".equals(reply.get("state")))
                throw new IllegalStateException("缺少原通讯录只读应用跳转声明");
            int id=ExplicitReadOnlyContract.integer(reply,"display_id");String next=reply.getString("state");
            if(display>1&&id!=display)throw new IllegalStateException("只读响应屏幕身份发生变化");
            if("ACTIVE".equals(next)&&Boolean.TRUE.equals(reply.get("ok"))){
                if(id<=1||closing||closingCall||reply.getLong("expires_elapsed_ms")!=expires
                        ||!Boolean.TRUE.equals(reply.get("profile_current_identity_verified"))
                        ||!Boolean.FALSE.equals(reply.get("public_scope_admission_retired"))||!Boolean.FALSE.equals(reply.get("public_scope_closing")))
                    throw new IllegalStateException("只读响应租约不可使用");
                PublicOwnGroupPolicy.Readback proof=PublicOwnGroupPolicy.Readback.fromWire(reply.getString("public_own_group_readback_wire"),scope);
                PublicOwnGroupPolicy.AppDisplay appDisplay=appDisplay(id);if(proof.display.displayId!=id)throw new IllegalStateException("只读实际屏幕不一致");
                live.registerRootRpc(scopeOwner,proof,result.peerUid,request.getString("request_id"),result.began,SystemClock.elapsedRealtime(),appDisplay);
            }
            last=new JSONObject(reply.toString());state=next;if(id>1)display=id;
            if(!closingCall&&!Boolean.TRUE.equals(reply.get("ok")))throw new IllegalStateException("后台只读请求未通过："+reply.optString("error"));
            return reply;
        }
        PublicOwnGroupPolicy.AppDisplay appDisplay(int id)throws Exception{
            long before=SystemClock.elapsedRealtime();DisplayManager m=(DisplayManager)app.getSystemService(Context.DISPLAY_SERVICE);Display d=m==null?null:m.getDisplay(id);
            if(id<=1||d==null||!d.isValid()||d.getDisplayId()!=id||!("hepta-bg-"+generation).equals(d.getName()))throw new IllegalStateException("所选应用后台屏幕身份不一致");
            return new PublicOwnGroupPolicy.AppDisplay(id,d.getName(),d.getFlags(),d.isValid(),before,SystemClock.elapsedRealtime());
        }
        boolean displayAbsent(){DisplayManager m=(DisplayManager)app.getSystemService(Context.DISPLAY_SERVICE);if(m==null)return false;
            Display[] ds=m.getDisplays();if(ds==null)return false;for(Display d:ds)if(d==null||d.getDisplayId()==display||("hepta-bg-"+generation).equals(d.getName()))return false;return true;}
        void rememberFirstFailure(Exception failure,String message){
            if(firstFailureEvidence!=null)return;
            firstFailureMessage=message;firstFailureElapsed=SystemClock.elapsedRealtime();
            firstFailureEvidence=ExplicitReadOnlyErrorEvidence.capture(failure);
        }
        JSONObject diagnosticIdentity()throws Exception{
            return ExplicitReadOnlyErrorEvidence.identity(task,generation,selected.target.sha256,scope.sha256,
                    boot,created,expires).put("observed_elapsed_ms",SystemClock.elapsedRealtime());
        }
        void publishFailureEvidence(String name,Exception publicationFailure){
            try{
                JSONObject evidence=diagnosticIdentity().put("schema","hepta.explicit-readonly-error-evidence.v1")
                        .put("reported_display_id",display).put("spawn_attempted",spawned)
                        .put("launch_attempted",launchAttempted).put("last_response_observed",last!=null).put("reported_state",state)
                        .put("first_error_message",ExplicitReadOnlyErrorEvidence.message(firstFailureMessage))
                        .put("first_error_message_truncated",firstFailureMessage!=null&&firstFailureMessage.length()>2048)
                        .put("first_error",ExplicitReadOnlyErrorEvidence.object(firstFailureEvidence))
                        .put("first_error_observed_elapsed_ms",firstFailureEvidence==null?JSONObject.NULL:firstFailureElapsed)
                        .put("close_error_message",ExplicitReadOnlyErrorEvidence.message(closeFailureMessage))
                        .put("close_error_message_truncated",closeFailureMessage!=null&&closeFailureMessage.length()>2048)
                        .put("close_error",ExplicitReadOnlyErrorEvidence.object(closeFailureEvidence))
                        .put("close_error_observed_elapsed_ms",closeFailureEvidence==null?JSONObject.NULL:closeFailureElapsed)
                        .put("publication_error",publicationFailure==null?JSONObject.NULL:
                                ExplicitReadOnlyErrorEvidence.object(ExplicitReadOnlyErrorEvidence.capture(publicationFailure)))
                        .put("terminal_error_precedence","first_error_then_close_error")
                        .put("terminal_output_file","broker-output.txt")
                        .put("terminal_output_is_snapshot",true).put("output_eof_at_observation",outputEof)
                        .put("old_terminal_fields_changed",false);
                ExplicitReadOnlyErrorEvidence.write(directory,name,evidence);
            }catch(Exception diagnosticFailure){ExplicitReadOnlyErrorEvidence.unavailable(diagnosticFailure);}
        }
        void publishFinalBrokerOutput(Exception drainFailure){
            try{
                byte[] finalBytes;synchronized(output){finalBytes=output.toByteArray();}
                JSONObject evidence=diagnosticIdentity().put("schema","hepta.explicit-readonly-broker-stream-end.v1")
                        .put("stream_eof",outputEof).put("stream_read_failed",outputFailed).put("stream_overflow",overflow)
                        .put("retained_bytes",finalBytes.length).put("retained_bytes_sha256",ExplicitReadOnlyContract.sha(finalBytes))
                        .put("complete_stream",outputEof&&!outputFailed&&!overflow)
                        .put("process_exit_observed",false).put("stream_end_is_process_exit_proof",false)
                        .put("stream_error",drainFailure==null?JSONObject.NULL:
                                ExplicitReadOnlyErrorEvidence.object(ExplicitReadOnlyErrorEvidence.capture(drainFailure)))
                        .put("terminal_snapshot_rewritten",false);
                ExplicitReadOnlyErrorEvidence.writeFinalOutput(directory,finalBytes,evidence);
            }catch(Exception diagnosticFailure){ExplicitReadOnlyErrorEvidence.unavailable(diagnosticFailure);}
        }
        boolean closeAndPublish(JSONObject observed,String failure)throws Exception{
            closing=true;live.retire(scopeOwner);boolean known=false,exit=false;String error=failure;JSONObject cleanup=null;
            if(firstFailureMessage==null)firstFailureMessage=failure;
            try{
                if(!spawned){state="RELEASED";known=true;exit=true;}
                else{
                    JSONObject reply=last;
                    if(reply==null||!"RELEASED".equals(reply.opt("state")))reply=rpc("close",-1,-1,Math.min(expires,SystemClock.elapsedRealtime()+4000),true);
                    if(reply!=null&&Boolean.TRUE.equals(reply.get("ok"))&&"RELEASED".equals(reply.get("state"))&&displayAbsent()){
                        cleanup=contactsPlan==null?BackgroundSession.checkedProfileCleanup(reply,selected.target,scope,generation,display,launchAttempted)
                                :BackgroundSession.checkedContactsReadOnlyCleanup(reply,contactsPlan,scope,generation,display,launchAttempted);known=true;
                    }
                    if(broker!=null)exit=broker.waitFor(2000,TimeUnit.MILLISECONDS);
                    known=known&&exit;
                }
            }catch(Exception refused){known=false;closeFailureMessage=HeptaAccessibilityService.message(refused);
                closeFailureElapsed=SystemClock.elapsedRealtime();closeFailureEvidence=ExplicitReadOnlyErrorEvidence.capture(refused);
                if(error==null)error=closeFailureMessage;}
            state=known?"RELEASED":"CLEANUP_UNKNOWN";save(false);
            if(drain!=null)drain.join(200);byte[] brokerBytes;synchronized(output){brokerBytes=output.toByteArray();}
            MobiMindPrivateFiles.writeNew(new File(directory,"broker-output.txt"),brokerBytes);
            JSONObject terminal=new JSONObject().put("schema","hepta.explicit-readonly-terminal.v2").put("task_id",task).put("generation",generation)
                    .put("target_sha256",selected.target.sha256).put("scope_sha256",scope.sha256).put("cleanup_known",known)
                    .put("broker_exit_observed",exit).put("broker_output_eof",outputEof).put("broker_output_overflow",overflow)
                    .put("broker_output_read_failed",outputFailed).put("broker_output_sha256",ExplicitReadOnlyContract.sha(brokerBytes))
                    .put("initial_view_captured",observed!=null).put("ax_complete",observed!=null&&observed.optBoolean("ax_complete",false))
                    .put("business_goal_verified",false).put("model_inference_performed",false).put("physical_input_count",0)
                    .put("cleanup",cleanup==null?JSONObject.NULL:cleanup).put("error",error==null?JSONObject.NULL:error);
            MobiMindPrivateFiles.writeNew(new File(directory,"RESULT.json"),terminal.toString().getBytes(StandardCharsets.UTF_8));
            publishFailureEvidence("error-evidence.v1.json",null);
            if(known){ExplicitReadOnlyContract.Lease current=pending(app);if(!generation.equals(current.generation))throw new IllegalStateException("只读终结记录不属于当前租约");
                MobiMindPrivateFiles.writeNew(new File(directory,"final-journal.json"),current.bytes());Os.remove(journal.getPath());MobiMindPrivateFiles.syncDirectory(files.path);}
            return known;
        }
    }
    private static String quote(String value){return "'"+value.replace("'","'\\''")+"'";}
}
