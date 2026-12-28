package org.trillionnium.hepta.local;

import android.content.ContentProvider;
import android.content.ContentValues;
import android.content.Context;
import android.database.Cursor;
import android.net.Uri;
import android.os.Binder;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.os.ParcelFileDescriptor;
import android.os.Process;
import android.os.SystemClock;
import android.system.ErrnoException;
import android.system.Os;
import android.system.OsConstants;
import android.system.StructPollfd;
import android.util.Log;
import java.io.FileNotFoundException;
import java.io.IOException;
import java.io.InputStream;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.FutureTask;
import org.json.JSONObject;

/** One authorized receiver for eleven retained files and 29 fixed Mini5 staging members. */
public final class LocalModelReceiveProvider extends ContentProvider {
    static final String AUTHORITY="org.trillionnium.hepta.local.model-receive";
    private final Object gate=new Object();
    private final Handler main=new Handler(Looper.getMainLooper());
    private final ExecutorService worker=Executors.newSingleThreadExecutor();
    private Session current;
    private static final class Session {
        final ModelReceiveState state;final LocalProbeApplication app;final LocalModelImportAsset asset;
        final LocalModelEngine engine;LocalModelEngine.SettingsReservation lease;
        final HeptaAccessibilityService service;
        LocalModelReceiveFile file;ParcelFileDescriptor read;volatile boolean leaseReleased;
        Session(ModelReceiveState state,LocalProbeApplication app,LocalModelEngine engine,
                LocalModelEngine.SettingsReservation lease,HeptaAccessibilityService service,LocalModelImportAsset asset){
            LocalModelReceiveFile.pins(asset);this.asset=asset;
            this.state=state;this.app=app;this.engine=engine;this.lease=lease;this.service=service;
        }
    }
    @Override public boolean onCreate(){return true;}
    private int authorized(){
        int uid=Binder.getCallingUid(),own=Process.myUid();
        if(uid!=2000&&uid!=own)throw new SecurityException("fixed model receiver caller is not allowed");
        // call() has no automatic method-specific permission check. Never clear Binder
        // identity here. Same-UID code already owns this App; shell must also hold DUMP.
        if(uid!=own)getContext().enforceCallingPermission("android.permission.DUMP","fixed model receiver requires DUMP");
        return uid;
    }
    private LocalProbeApplication app(){
        Context context=getContext().getApplicationContext();
        if(!(context instanceof LocalProbeApplication))throw new IllegalStateException("ordinary Hepta App context is required");
        return (LocalProbeApplication)context;
    }
    private static void arguments(String token,Bundle extras){
        ModelReceiveState.requireToken(token);
        if(extras!=null&&!extras.isEmpty())throw new IllegalArgumentException("receiver accepts no paths, pins, sizes or other extras");
    }
    @Override public Bundle call(String method,String arg,Bundle extras){
        final int uid=authorized();arguments(arg,extras);
        try{
            final LocalModelImportAsset selected=beginAsset(method);
            if(selected!=null)throw new IllegalStateException("LEGACY_MODEL_IMPORT_RETIRED_HCSN_ONLY");
            if("status_v1".equals(method))return receipt(status(arg,uid));
            if("cancel_v1".equals(method))return receipt(onMain(()->cancel(arg,uid)));
            throw new IllegalArgumentException("unsupported fixed receiver method");
        }catch(SecurityException|IllegalArgumentException refused){throw refused;}
        catch(Exception failure){Log.w("HeptaModelReceive","receiver call failed: "+method,failure);throw new IllegalStateException("模型接收未完成："+message(failure),failure);}
    }
    private Bundle begin(String token,int uid,LocalModelImportAsset asset)throws Exception{
        throw new IllegalStateException("LEGACY_MODEL_IMPORT_RETIRED_HCSN_ONLY");
    }
    private Session reserve(String token,int uid,LocalModelImportAsset asset)throws Exception{
        LocalModelReceiveFile.pins(asset);
        LocalProbeApplication app=app();LocalModelEngine engine=app.modelEngine();
        HeptaAccessibilityService service=HeptaAccessibilityService.connected();
        app.requireModelImportIdle(service);
        if(app.modelImport().isBusy()||app.modelSettings().isBusy())throw new IOException("normal import or settings remain active");
        // Existing main-thread admission mutex blocks imports/settings/inference while
        // authorized staging runs. This operation never changes runtime selection.
        LocalModelEngine.SettingsReservation lease=engine.reserveSettings(false);
        try{
            if(lease.previous.source==null)throw new IOException("current model configuration is unavailable");
            lease.previous.source.unchanged();
            return new Session(new ModelReceiveState(token,uid,SystemClock.elapsedRealtime()),app,engine,lease,service,asset);
        }catch(Exception failure){engine.finishSettings(lease,true);throw failure;}
    }
    private Bundle status(String token,int uid)throws Exception{
        synchronized(gate){
            if(current!=null&&current.state.token.equals(token)){current.state.requireOwner(token,uid);return snapshot(current);}
            JSONObject old=LocalModelReceiveFile.pending(app());
            if(old!=null&&token.equals(old.getString("token"))){
                if(uid!=old.getInt("caller_uid"))throw new SecurityException("receiver recovery caller differs");
                return interrupted(token,LocalModelReceiveFile.fixedAsset(old.getString("asset")));
            }
            Bundle result=base(token,LocalModelReceiveFile.ASSET);result.putString("phase","UNKNOWN");return result;
        }
    }
    private Bundle cancel(String token,int uid)throws Exception{
        synchronized(gate){
            Session session=current;
            if(session==null||!session.state.token.equals(token)){
                JSONObject old=LocalModelReceiveFile.pending(app());
                if(old==null||!token.equals(old.getString("token")))return status(token,uid);
                if(old.getInt("caller_uid")!=uid)throw new SecurityException("receiver recovery caller differs");
                if(session!=null&&!session.state.terminal())throw new IOException("another receiver session remains active");
                session=reserve(token,uid,LocalModelReceiveFile.fixedAsset(old.getString("asset")));current=session;
                try{session.file=LocalModelReceiveFile.interrupted(session.app,token,uid,session.asset);}
                catch(Exception failure){finish(session,false,failure);throw failure;}
            }
            session.state.requireOwner(token,uid);
            if("COMMITTING".equals(session.state.phase()))return snapshot(session);
            if(session.leaseReleased&&!session.state.terminal()&&!session.state.workerRunning()){
                session.app.requireModelImportIdle(HeptaAccessibilityService.connected());
                if(session.app.modelImport().isBusy()||session.app.modelSettings().isBusy())throw new IOException("normal import or settings remain active");
                session.lease=session.engine.reserveSettings(false);session.leaseReleased=false;
            }
            if(session.state.cancel()&&session.state.startCleanup())cleanupLater(session);
            return snapshot(session);
        }
    }
    private void expire(Session session){
        synchronized(gate){if(current==session&&session.state.expire(SystemClock.elapsedRealtime())&&session.state.startCleanup())cleanupLater(session);}
    }
    private void cleanupLater(Session session){
        try{worker.execute(()->finish(session,false,new IOException("receiver cancelled or unopened session expired")));}
        catch(RuntimeException rejected){
            // No I/O worker was dispatched. These callers already run on App main;
            // reconcile the bounded owned staging record and release only admission.
            finish(session,false,rejected);
        }
    }
    /** Closed method-to-asset dispatch, after the unchanged caller and nonce checks. */
    private static LocalModelImportAsset beginAsset(String method){
        if("begin_lfm3_v1".equals(method))return fixedAsset("lfm3");
        if("begin_lfm25_v1".equals(method))return fixedAsset("lfm25");
        if("begin_sico2b_model_v1".equals(method))return fixedAsset("sico2b-model");
        if("begin_sico2b_projector_v1".equals(method))return fixedAsset("sico2b-projector");
        if("begin_guiowl2b_model_v1".equals(method))return fixedAsset("guiowl2b-model");
        if("begin_guiowl2b_q8_projector_v1".equals(method))return fixedAsset("guiowl2b-q8-projector");
        if("begin_lfm3vl_model_v1".equals(method))return fixedAsset("lfm3vl-model");
        if("begin_lfm3vl_projector_v1".equals(method))return fixedAsset("lfm3vl-projector");
        if("begin_sico4b_model_v1".equals(method))return fixedAsset("sico4b-model");
        if("begin_sico4b_projector_v1".equals(method))return fixedAsset("sico4b-projector");
        if("begin_gemma4_e2b_litert021_v1".equals(method))return fixedAsset("gemma4-e2b-litert021-model");
        return Mini5StagedImportBundle.memberByBeginMethod(method);
    }
    private static LocalModelImportAsset fixedAsset(String route){
        if("lfm3".equals(route))return LocalModelReceiveFile.fixedAsset(ModelProfile.LFM3.id+"/model");
        if("lfm25".equals(route))return LocalModelReceiveFile.fixedAsset(ModelProfile.LFM25_8B_A1B.id+"/model");
        if("sico2b-model".equals(route))return LocalModelReceiveFile.fixedAsset(ModelProfile.SICO_GUI_2B.id+"/model");
        if("sico2b-projector".equals(route))return LocalModelReceiveFile.fixedAsset(ModelProfile.SICO_GUI_2B.id+"/projector");
        if("guiowl2b-model".equals(route))return LocalModelReceiveFile.fixedAsset(ModelProfile.GUI_OWL_2B_Q8.id+"/model");
        if("guiowl2b-q8-projector".equals(route))return LocalModelReceiveFile.fixedAsset(ModelProfile.GUI_OWL_2B_Q8.id+"/projector");
        if("lfm3vl-model".equals(route))return LocalModelReceiveFile.fixedAsset(ModelProfile.LFM3_VL_2B.id+"/model");
        if("lfm3vl-projector".equals(route))return LocalModelReceiveFile.fixedAsset(ModelProfile.LFM3_VL_2B.id+"/projector");
        if("sico4b-model".equals(route))return LocalModelReceiveFile.fixedAsset(ModelProfile.SICO_GUI_4B.id+"/model");
        if("sico4b-projector".equals(route))return LocalModelReceiveFile.fixedAsset(ModelProfile.SICO_GUI_4B.id+"/projector");
        if("gemma4-e2b-litert021-model".equals(route))return LocalModelReceiveFile.fixedAsset(ModelProfile.GEMMA4_E2B_LITERT021.id+"/model");
        LocalModelImportAsset mini5=Mini5StagedImportBundle.memberByRoute(route);
        if(mini5!=null)return LocalModelReceiveFile.fixedAsset(mini5.id);
        throw new IllegalArgumentException("fixed receive model route required");
    }
    private static String route(LocalModelImportAsset asset){
        LocalModelReceiveFile.pins(asset);
        if(asset==fixedAsset("lfm3"))return "lfm3";
        if(asset==fixedAsset("lfm25"))return "lfm25";
        if(asset==fixedAsset("sico2b-model"))return "sico2b-model";
        if(asset==fixedAsset("sico2b-projector"))return "sico2b-projector";
        if(asset==fixedAsset("guiowl2b-model"))return "guiowl2b-model";
        if(asset==fixedAsset("guiowl2b-q8-projector"))return "guiowl2b-q8-projector";
        if(asset==fixedAsset("lfm3vl-model"))return "lfm3vl-model";
        if(asset==fixedAsset("lfm3vl-projector"))return "lfm3vl-projector";
        if(asset==fixedAsset("sico4b-model"))return "sico4b-model";
        if(asset==fixedAsset("sico4b-projector"))return "sico4b-projector";
        if(asset==fixedAsset("gemma4-e2b-litert021-model"))return "gemma4-e2b-litert021-model";
        String mini5=Mini5StagedImportBundle.routeOf(asset);
        if(mini5!=null)return mini5;
        throw new IllegalArgumentException("fixed receive model route required");
    }
    private static void requireAsset(Session session,LocalModelImportAsset asset){
        if(session.asset!=asset)throw new SecurityException("receiver session asset differs");
    }
    private static String token(Uri uri){
        if(uri==null||!"content".equals(uri.getScheme())||!AUTHORITY.equals(uri.getAuthority())
                ||uri.getQuery()!=null||uri.getFragment()!=null||uri.getPathSegments().size()!=2)
            throw new IllegalArgumentException("fixed receive URI required");
        String route=route(fixedAsset(uri.getPathSegments().get(0)));
        String token=uri.getPathSegments().get(1);ModelReceiveState.requireToken(token);
        if(!("content://"+AUTHORITY+"/"+route+"/"+token).equals(uri.toString()))throw new IllegalArgumentException("canonical fixed receive URI required");
        return token;
    }
    @Override public ParcelFileDescriptor openFile(Uri uri,String mode)throws FileNotFoundException{
        authorized();token(uri);
        throw new FileNotFoundException("LEGACY_MODEL_IMPORT_RETIRED_HCSN_ONLY");
    }
    private void receive(Session session){
        finish(session,false,new IOException("LEGACY_MODEL_IMPORT_RETIRED_HCSN_ONLY"));
    }
    private void finish(Session session,boolean ready,Exception failure){
        boolean known=false;
        try{
            if(session.file==null&&LocalModelReceiveFile.pending(session.app)!=null)
                session.file=LocalModelReceiveFile.interrupted(session.app,session.state.token,session.state.ownerUid,session.asset);
            if(!ready&&session.file!=null)session.file.abort();
            if(session.file!=null)session.file.close();known=true;
        }catch(Exception cleanup){if(failure==null)failure=cleanup;else failure.addSuppressed(cleanup);ready=false;}
        // This method is reached only after data I/O returned, or when scheduling
        // proved no worker was started. An external cleanup error is not permission
        // to claim cleanup success, and is not a reason to hold model admission forever.
        try{
            onMain(()->{
                if(!session.leaseReleased){session.lease.requireOwned();session.lease.previous.source.unchanged();
                    session.engine.finishSettings(session.lease,true);session.leaseReleased=true;}
                return null;
            });
        }catch(Exception release){if(failure==null)failure=release;else failure.addSuppressed(release);ready=false;known=false;}
        if(failure!=null)Log.w("HeptaModelReceive","fixed receiver "+session.state.token+" incomplete",failure);
        session.state.finish(ready,known,failure==null?"":message(failure));
    }
    private static String message(Exception failure){
        String text=failure.getClass().getSimpleName()+": "+String.valueOf(failure.getMessage());
        return text.length()>400?text.substring(0,400):text;
    }
    private static Bundle receipt(Bundle b)throws Exception{
        JSONObject json=new JSONObject();for(String key:b.keySet())json.put(key,b.get(key));
        Bundle result=new Bundle();result.putString("receipt_json",json.toString());return result;
    }
    private static Bundle base(String token,LocalModelImportAsset asset){
        LocalModelReceiveFile.pins(asset);
        Bundle b=new Bundle();b.putString("schema","hepta.fixed-model-receive.v1");b.putString("token",token);
        b.putString("asset",asset.id);b.putLong("expected_bytes",asset.pin.bytes);
        b.putString("expected_sha256",asset.pin.sha256);b.putInt("app_uid",Process.myUid());b.putInt("app_pid",Process.myPid());
        b.putBoolean("ready",false);b.putBoolean("private_model_imported",false);b.putBoolean("runtime_configuration_changed",false);return b;
    }
    private static Bundle interrupted(String token,LocalModelImportAsset asset){Bundle b=base(token,asset);b.putString("phase","INTERRUPTED");b.putBoolean("cleanup_known",false);return b;}
    private static Bundle snapshot(Session s){
        synchronized(s.state){
            Bundle b=base(s.state.token,s.asset);b.putString("phase",s.state.phase());b.putBoolean("ready",s.state.ready());
            b.putBoolean("cleanup_known",s.state.terminal());b.putBoolean("stream_opened",s.state.opened());
            b.putBoolean("model_reservation_released",s.leaseReleased);
            b.putLong("received_bytes",s.state.copied());b.putLong("deadline_elapsed_ms",s.state.deadline());b.putString("error",s.state.error());
            if(s.state.ready()){b.putString("verified_sha256",s.asset.pin.sha256);b.putString("filename",s.asset.pin.filename);}
            b.putString("write_uri","content://"+AUTHORITY+"/"+route(s.asset)+"/"+s.state.token);return b;
        }
    }
    private <T>T onMain(Callable<T> work)throws Exception{
        if(Looper.myLooper()==Looper.getMainLooper())return work.call();
        FutureTask<T> future=new FutureTask<T>(work);if(!main.post(future))throw new IOException("receiver admission callback was not posted");
        boolean interrupted=false;
        try{for(;;)try{return future.get();}catch(InterruptedException retry){interrupted=true;}}
        finally{if(interrupted)Thread.currentThread().interrupt();}
    }
    private static final class ReceiveInput extends InputStream {
        final ParcelFileDescriptor pipe;final ModelReceiveState state;final StructPollfd poll=new StructPollfd();
        ReceiveInput(ParcelFileDescriptor pipe,ModelReceiveState state){this.pipe=pipe;this.state=state;poll.fd=pipe.getFileDescriptor();poll.events=(short)(OsConstants.POLLIN|OsConstants.POLLHUP);}
        @Override public int read()throws IOException{byte[] one=new byte[1];int n=read(one,0,1);return n<0?-1:one[0]&255;}
        @Override public int read(byte[] bytes,int offset,int count)throws IOException{
            if(bytes==null)throw new NullPointerException();if(offset<0||count<0||offset>bytes.length-count)throw new IndexOutOfBoundsException();if(count==0)return 0;
            for(;;){
                state.check(SystemClock.elapsedRealtime());
                try{
                    poll.revents=0;int events=Os.poll(new StructPollfd[]{poll},1000);
                    state.check(SystemClock.elapsedRealtime());if(events==0)continue;
                    if((poll.revents&OsConstants.POLLNVAL)!=0)throw new IOException("receiver pipe is invalid");
                    int n=Os.read(pipe.getFileDescriptor(),bytes,offset,count);
                    if(n==0){pipe.checkError();return -1;}return n;
                }catch(ErrnoException error){if(error.errno==OsConstants.EINTR||error.errno==OsConstants.EAGAIN)continue;throw new IOException("receiver pipe read failed",error);}
            }
        }
    }
    @Override public String getType(Uri uri){authorized();token(uri);return "application/octet-stream";}
    @Override public Cursor query(Uri uri,String[] projection,String selection,String[] args,String order){authorized();throw new UnsupportedOperationException("use fixed receiver status");}
    @Override public Uri insert(Uri uri,ContentValues values){authorized();throw new UnsupportedOperationException("fixed receiver has no insert");}
    @Override public int update(Uri uri,ContentValues values,String selection,String[] args){authorized();throw new UnsupportedOperationException("fixed receiver has no update");}
    @Override public int delete(Uri uri,String selection,String[] args){authorized();throw new UnsupportedOperationException("fixed receiver has no delete");}
}
