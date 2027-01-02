package org.trillionnium.hepta.local;

import android.net.Uri;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.FutureTask;
import java.util.concurrent.atomic.AtomicBoolean;

/** Application-owned offline import; a document picker never supplies a model identity or destination. */
final class LocalModelImport implements AutoCloseable {
    interface Listener {void onLocalModelImportChanged();}
    interface InputSource {InputStream open(Uri uri)throws Exception;}
    private interface SelectedSource {InputStream open()throws Exception;}
    private final LocalProbeApplication app;
    private final LocalModelEngine engine;
    private final Handler main=new Handler(Looper.getMainLooper());
    private final ExecutorService worker;
    private final InputSource source;
    private final UiActivityObservers.Subscriptions<Listener> listener=new UiActivityObservers.Subscriptions<Listener>();
    private volatile Request active;
    private volatile boolean closed;
    private volatile String state="选择手机中的模型文件，导入后离线使用。";
    private static final class Request {
        final LocalModelImportAsset asset;final SelectedSource input;
        final LocalModelEngine.SettingsReservation lease;
        final HeptaAccessibilityService service;final boolean stagingCleanup;
        final AtomicBoolean cancelled=new AtomicBoolean();
        Request(LocalModelImportAsset asset,SelectedSource input,LocalModelEngine.SettingsReservation lease,HeptaAccessibilityService service){
            this(asset,input,lease,service,false);
        }
        Request(LocalModelImportAsset asset,SelectedSource input,LocalModelEngine.SettingsReservation lease,
                HeptaAccessibilityService service,boolean stagingCleanup){
            this.asset=asset;this.input=input;this.lease=lease;this.service=service;this.stagingCleanup=stagingCleanup;
        }
    }
    LocalModelImport(LocalProbeApplication app,LocalModelEngine engine){
        this(app,engine,uri->app.getContentResolver().openInputStream(uri),Executors.newSingleThreadExecutor());
    }
    /** Test seam controls only the read-only document source and serial executor. */
    LocalModelImport(LocalProbeApplication app,LocalModelEngine engine,InputSource source,ExecutorService worker){
        this.app=app;this.engine=engine;this.source=source;this.worker=worker;
        String stagedProblem=null;
        try{LocalModelStagedSource.prepare(app);}
        catch(Exception failure){stagedProblem=HeptaAccessibilityService.message(failure);}
        try{
            File files=RuntimeConfigTransaction.contextFiles(app);
            LocalModelStagedSource.rememberCleanupFiles(app,files);
            if(LocalModelImportFile.pending(files))
                state="上次导入未完成。重新选择文件后会先清理本次导入的临时文件，已有模型会保留。";
        }
        catch(Exception unknown){state="上次导入记录需要核验；选择文件后会先检查，已有模型会保留。";}
        if(stagedProblem!=null)state+="\n"+stagedProblem;
    }
    void bind(Listener value){listener.bind(value);publish();}
    void unbind(Listener value){listener.unbind(value);}
    boolean isBusy(){return active!=null;}
    boolean isStagingCleanup(){Request request=active;return request!=null&&request.stagingCleanup;}
    String state(){return state;}
    private void mainOnly(){if(Looper.myLooper()!=Looper.getMainLooper())throw new IllegalStateException("模型导入须由手机界面发起");}
    private void publish(){listener.publish(value -> value.onLocalModelImportChanged());}
    private static void rejectLegacyModelImport(){
        throw new IllegalStateException("LEGACY_MODEL_IMPORT_RETIRED_HCSN_ONLY");
    }
    void start(String assetId,Uri uri)throws Exception{
        rejectLegacyModelImport();
        mainOnly();
        if(closed||active!=null)throw new IllegalStateException("已有模型文件正在导入");
        if(uri==null||!"content".equals(uri.getScheme()))throw new IllegalArgumentException("请选择手机文件管理器中的文件");
        LocalModelImportAsset asset=LocalModelImportAsset.named(assetId);
        if(Mini5StagedImportBundle.isBundle(asset))throw new IllegalArgumentException("MiniCPM5 完整模型包请使用“导入已传入模型”");
        startSelected(asset,()->source.open(uri));
    }
    void startStaged(String assetId)throws Exception{
        rejectLegacyModelImport();
        mainOnly();
        if(closed||active!=null)throw new IllegalStateException("已有模型文件正在导入");
        LocalModelImportAsset asset=LocalModelStagedSource.named(assetId);
        startSelected(asset,()->LocalModelStagedSource.open(app,asset));
    }
    /** Ordinary owner button only; this entry has no path, asset or token argument. */
    void startMini5StagingCleanup()throws Exception{
        mainOnly();
        if(closed||active!=null)throw new IllegalStateException("已有模型导入或清理正在进行");
        LocalModelStagedSource.requireMini5CleanupPresent(app);
        startSelected(LocalModelImportAsset.named(LocalModelImportAsset.MINI5_STAGED_BUNDLE),null,true);
    }
    private void startSelected(LocalModelImportAsset asset,SelectedSource input)throws Exception{
        startSelected(asset,input,false);
    }
    private void startSelected(LocalModelImportAsset asset,SelectedSource input,boolean stagingCleanup)throws Exception{
        if(!stagingCleanup)rejectLegacyModelImport();
        HeptaAccessibilityService service=HeptaAccessibilityService.connected();
        app.requireModelImportIdle(service);
        LocalModelEngine.SettingsReservation lease=engine.reserveSettings(false);
        if(lease.previous.source==null){engine.finishSettings(lease,true);throw new IllegalStateException(stagingCleanup?"请先修复本地模型配置，再清理文件":"请先修复本地模型配置，再导入文件");}
        Request request=new Request(asset,input,lease,service,stagingCleanup);active=request;
        state=stagingCleanup?"正在核验 MiniCPM5 已导入的 29 个模型文件…":"正在读取并核验 "+asset.label+"…";publish();
        try{worker.execute(()->{if(request.stagingCleanup)performCleanup(request);else perform(request);});}
        catch(RuntimeException rejected){
            engine.finishSettings(lease,true);active=null;
            state=stagingCleanup?"清理未开始，传入文件保持原样。":"导入未开始，请重新选择文件。";publish();throw rejected;
        }
    }
    void cancel(){
        mainOnly();Request request=active;if(request==null)return;
        request.cancelled.set(true);
        // A provider's open/read/close can block. Cancellation never releases the slot,
        // deletes a file being written, or pretends that interrupted I/O has stopped.
        state=request.stagingCleanup?"正在取消清理，等待当前文件核验和关闭；已完成的删除不会回滚…"
                :"正在取消导入，等待文件读取结束并清理临时文件…";publish();
    }
    private <T>T onMain(Callable<T> work)throws Exception{
        FutureTask<T> callback=new FutureTask<T>(work);
        if(!main.post(callback))throw new IOException("导入完成回调未送达");
        boolean interrupted=false;
        try{for(;;)try{return callback.get();}catch(InterruptedException retry){interrupted=true;}}
        finally{if(interrupted)Thread.currentThread().interrupt();}
    }
    private void requireOwner(Request request)throws Exception{
        ModelImportStream.check(()->closed||request.cancelled.get());
        request.lease.requireOwned();
        onMain(()->{
            if(closed||active!=request)throw new IOException("本次导入已结束");
            app.requireModelImportIdle(request.service);request.lease.requireOwned();return null;
        });
    }
    static void appendQuietSample(List<RecoveryQuiescence.Sample> samples,
            RecoveryQuiescence.Sample next,int uid,int pid){
        RecoveryQuiescence.confirm(samples,uid,pid);
        List<RecoveryQuiescence.Sample> candidate=new ArrayList<RecoveryQuiescence.Sample>(samples);
        if(candidate.size()==RecoveryQuiescence.MAX_SAMPLES)candidate.remove(1);
        candidate.add(next);
        RecoveryQuiescence.confirm(candidate,uid,pid);
        samples.clear();
        samples.addAll(candidate);
    }
    private void quiet(List<RecoveryQuiescence.Sample> samples)throws Exception{
        app.taskSession().requireModelSettingsJournalIdle();
        if(samples.isEmpty())samples.addAll(RecoveryProcessInventory.awaitInitial(app));
        else appendQuietSample(samples,RecoveryProcessInventory.capture(app),android.os.Process.myUid(),android.os.Process.myPid());
        app.taskSession().requireModelSettingsJournalIdle();
    }
    private void perform(Request request){
        LocalModelImportFile.Stage stage=null;boolean storageKnown=false;String message;
        List<RecoveryQuiescence.Sample> samples=new ArrayList<RecoveryQuiescence.Sample>();
        try{
            requireOwner(request);quiet(samples);
            File files=RuntimeConfigTransaction.contextFiles(app);
            LocalModelImportFile.recover(files,LocalModelImportFile::recoveryPin);
            requireOwner(request);
            ModelImportStream.Cancellation cancelled=()->closed||request.cancelled.get();
            if(Mini5StagedImportBundle.isBundle(request.asset)){
                final long[] lastUpdate={0};
                Mini5StagedImportBundle.copy(app,files,cancelled,(copied,total)->{
                    long now=SystemClock.elapsedRealtime();
                    if(now-lastUpdate[0]<500&&copied!=total)return;
                    lastUpdate[0]=now;
                    final long percent=copied*100/total;
                    main.post(()->{if(active==request&&!request.cancelled.get()){
                        state="正在导入 "+request.asset.label+" · "+percent+"%";publish();
                    }});
                },()->{
                    requireOwner(request);quiet(samples);request.lease.previous.source.unchanged();
                });
                requireOwner(request);quiet(samples);request.lease.previous.source.unchanged();
                message=request.asset.label+" 已就绪。模型选择保持不变；可在“本地模型设置”中手动选择使用。";
            }else if(request.asset.bundle){
                final long[] lastUpdate={0};
                // The provider is closed before the reservation can be released.
                try(InputStream input=request.input.open()){
                    if(input==null)throw new IOException("无法读取所选模型包");
                    LocalModelImportBundle.copy(files,input,cancelled,(copied,total)->{
                        long now=SystemClock.elapsedRealtime();
                        if(now-lastUpdate[0]<500&&copied!=total)return;
                        lastUpdate[0]=now;
                        final long percent=copied*100/total;
                        main.post(()->{if(active==request&&!request.cancelled.get()){
                            state="正在导入 "+request.asset.label+" · "+percent+"%";publish();
                        }});
                    },()->{
                        requireOwner(request);quiet(samples);request.lease.previous.source.unchanged();
                    });
                }
                requireOwner(request);quiet(samples);request.lease.previous.source.unchanged();
                message=request.asset.label+" 已就绪。模型选择保持不变；可在“本地模型设置”中手动选择使用。";
            }else if(LocalModelImportFile.ready(files,request.asset.pin,cancelled)){
                message=request.asset.label+" 已就绪，保留已有文件。";
            }else{
                stage=LocalModelImportFile.begin(files,request.asset.pin);
                final long[] lastUpdate={0};
                // Keep the same request/lease even if the provider never returns.
                try(InputStream input=request.input.open()){
                    if(input==null)throw new IOException("无法读取所选文件");
                    ModelImportStream.check(cancelled);
                    stage.copy(input,cancelled,(copied,total)->{
                        long now=SystemClock.elapsedRealtime();
                        if(now-lastUpdate[0]<500&&copied!=total)return;
                        lastUpdate[0]=now;
                        final long percent=copied*100/total;
                        main.post(()->{if(active==request&&!request.cancelled.get()){
                            state="正在导入 "+request.asset.label+" · "+percent+"%";publish();
                        }});
                    });
                }
                // Input is closed and the fixed-size hash has passed before any publication.
                requireOwner(request);quiet(samples);request.lease.previous.source.unchanged();
                stage.publish(cancelled);
                message=request.asset.label+" 已就绪。可在“本地模型设置”中选择使用。";
            }
            request.lease.previous.source.unchanged();storageKnown=true;
        }catch(Exception failure){
            message=failure instanceof ModelImportStream.Cancelled?"已取消导入，已有模型保持可用。"
                    :"导入未完成："+HeptaAccessibilityService.message(failure);
            try{
                if(stage!=null)stage.abort();
                File files=RuntimeConfigTransaction.contextFiles(app);
                if(LocalModelImportFile.pending(files))throw new IOException("导入临时文件或记录尚未清理");
                request.lease.previous.source.unchanged();storageKnown=true;
            }catch(Exception cleanup){message+="；临时文件清理尚未确认，任务继续暂停。";}
        }
        final boolean known=storageKnown;final String result=message;
        if(!known){state=result;main.post(this::publish);return;}
        try{onMain(()->{
            if(active!=request)throw new IOException("导入会话身份已变化");
            engine.finishSettings(request.lease,true);active=null;state=result;publish();return null;
        });}catch(Exception unknown){state=result+" 完成回调尚未确认，任务继续暂停。";main.post(this::publish);}
    }
    private void performCleanup(Request request){
        LocalModelStagedSource.CleanupResult outcome=null;boolean storageKnown=false;String message;
        List<RecoveryQuiescence.Sample> samples=new ArrayList<RecoveryQuiescence.Sample>();
        try{
            requireOwner(request);quiet(samples);
            File files=LocalModelStagedSource.cleanupContextFiles(app);
            // Cleanup never recovers or removes an import partial/marker.
            if(LocalModelImportFile.pending(files))throw new IOException("模型导入记录尚未完成，传入文件保持原样");
            final long[] lastUpdate={0};
            outcome=LocalModelStagedSource.cleanupMini5(app,()->closed||request.cancelled.get(),()->{
                requireOwner(request);quiet(samples);request.lease.previous.source.unchanged();
                if(LocalModelImportFile.pending(files))throw new IOException("模型导入记录已变化");
            },(phase,verified,deleted,absent)->{
                long now=SystemClock.elapsedRealtime();
                if(now-lastUpdate[0]<500&&verified!=29&&deleted+absent!=29)return;
                lastUpdate[0]=now;
                main.post(()->{if(active==request&&!request.cancelled.get()){
                    state="private".equals(phase)?"正在核验 MiniCPM5 已导入模型 · "+verified+"/29"
                            :"正在核验并清理 MiniCPM5 传入副本 · 已删除 "+deleted+"，已确认不存在 "+absent;
                    publish();
                }});
            });
            request.lease.previous.source.unchanged();storageKnown=outcome.storageKnown();
            message=outcome.completed
                    ?"MiniCPM5 传入副本清理完成：已删除 "+outcome.deleted+" 个，已确认不存在 "+outcome.absent+" 个。已导入模型和当前设置保持不变。"
                    :"清理未完成：已删除 "+outcome.deleted+" 个，已确认不存在 "+outcome.absent
                        +" 个；其余文件未继续处理。"+(outcome.error==null?"":outcome.error);
        }catch(Exception failure){
            message="清理未完成："+HeptaAccessibilityService.message(failure)
                    +"；已删除 "+(outcome==null?0:outcome.deleted)+" 个，其余文件未继续处理。";
            if(outcome==null&&failure instanceof ModelImportStream.Cancelled){
                try{request.lease.previous.source.unchanged();storageKnown=true;}
                catch(Exception unknown){message+=" 当前设置尚未确认。";}
            }
        }
        final boolean known=storageKnown;
        final String result=known?message:message+" 归属、记录或资源关闭尚未确认，任务继续暂停。";
        if(!known){state=result;main.post(this::publish);return;}
        try{onMain(()->{
            if(active!=request)throw new IOException("清理会话身份已变化");
            engine.finishSettings(request.lease,true);active=null;state=result;publish();return null;
        });}catch(Exception unknown){state=result+" 完成回调尚未确认，任务继续暂停。";main.post(this::publish);}
    }
    @Override public void close(){closed=true;Request request=active;if(request!=null)request.cancelled.set(true);worker.shutdown();}
}

