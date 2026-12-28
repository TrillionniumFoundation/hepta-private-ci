package org.trillionnium.hepta.local;

import android.app.Application;
import android.app.ActivityManager;
import android.app.Service;
import android.content.Intent;
import android.os.*;
import java.io.File;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicBoolean;
import org.json.JSONObject;

/** Private model-only process. No Activity, accessibility, shell, network or app tools. */
public final class LiteRt021Service extends Service {
    private final Object lock=new Object();
    private final ExecutorService serial=Executors.newSingleThreadExecutor();
    private final ThreadPoolExecutor callbacks=new ThreadPoolExecutor(1,1,0L,TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<Runnable>(4),new ThreadFactory(){public Thread newThread(Runnable task){
                Thread value=new Thread(task,"litert021-callback");value.setDaemon(true);return value;
            }},new ThreadPoolExecutor.AbortPolicy());
    private final Handler main=new Handler(Looper.getMainLooper());
    private final AtomicBoolean stopQueued=new AtomicBoolean();
    private volatile LiteRt021Assets.Module module;
    private String task,worker;
    private long taskDeadline,cleanupDeadline;
    static final String CLEANUP_ACTION="org.trillionnium.hepta.local.LITERT021_CLEANUP_ONLY";
    private IBinder client;
    private boolean preparing,ready,requestPending,modelOnlyQualification,closeQueued;
    private volatile boolean cleanupOnly;
    private volatile boolean closing;
    private volatile String activeRequest;
    private volatile LiteRt021MemoryPolicy.Sample memorySample;
    private final IBinder.DeathRecipient clientDeath=new IBinder.DeathRecipient(){public void binderDied(){stopProcess(1500);}};
    private final Runnable kill=new Runnable(){public void run(){android.os.Process.killProcess(android.os.Process.myPid());}};
    private final Runnable watchdog=new Runnable(){public void run(){
        long effectiveDeadline=cleanupOnly?cleanupDeadline:taskDeadline;
        if(effectiveDeadline>0&&SystemClock.elapsedRealtime()>=effectiveDeadline){stopProcess(500);return;}
        if(task!=null&&!closing&&!memoryHealthy())return;
        main.postDelayed(this,250);
    }};
    @Override public void onCreate(){
        super.onCreate();
        if(!(getPackageName()+LiteRt021Contract.PROCESS_SUFFIX).equals(Application.getProcessName()))
            throw new IllegalStateException("LiteRT must run only in its exact private process");
        main.post(watchdog);
    }
    @Override public IBinder onBind(Intent intent){
        synchronized(lock){
            LiteRt021Contract.require(intent!=null,"explicit service binding required");
            String t=LiteRt021Contract.id(intent.getStringExtra("task_id"));
            String w=LiteRt021Contract.id(intent.getStringExtra("worker_generation"));
            long deadline=intent.getLongExtra("task_deadline_elapsed_ms",0),now=SystemClock.elapsedRealtime();
            boolean qualification=intent.getBooleanExtra("model_only_qualification",false);
            boolean cleanup=intent.getBooleanExtra("cleanup_only",false);
            requireCleanupBinding(cleanup);
            LiteRt021Contract.require(cleanup==CLEANUP_ACTION.equals(intent.getAction()),
                    "cleanup-only binding requires its distinct fixed action");
            LiteRt021Contract.require(!t.equals(w),"distinct original task and worker generation required");
            if(task!=null)LiteRt021Contract.require(task.equals(t)&&worker.equals(w)&&taskDeadline==deadline
                    &&modelOnlyQualification==qualification,"service already belongs to another task");
            if(cleanup){
                LiteRt021Contract.require(!preparing&&!ready&&!requestPending&&module==null&&activeRequest==null,
                        "cleanup-only rebind requires no model request ever admitted");
                long until=intent.getLongExtra("cleanup_deadline_elapsed_ms",0);
                LiteRt021Contract.require(deadline>0&&deadline<=now+900000L
                        &&until>now&&until-now<=17000L,"original task deadline and independent bounded cleanup deadline required");
                if(cleanupOnly)LiteRt021Contract.require(cleanupDeadline==until,"cleanup deadline cannot be renewed");
                if(task==null){task=t;worker=w;taskDeadline=deadline;modelOnlyQualification=qualification;}
                cleanupDeadline=until;
                cleanupOnly=true;
                closing=true;
            }else{
                LiteRt021Contract.require(!cleanupOnly&&!closing&&deadline>now&&deadline-now<=900000,
                        "original bounded task deadline required");
                if(task==null){task=t;worker=w;taskDeadline=deadline;modelOnlyQualification=qualification;}
            }
            return binder;
        }
    }
    private final Binder binder=new Binder(){
        @Override protected boolean onTransact(int code,Parcel data,Parcel reply,int flags)throws RemoteException{
            if(code==INTERFACE_TRANSACTION){if(reply!=null)reply.writeString(LiteRt021Contract.DESCRIPTOR);return true;}
            if(code<LiteRt021Contract.PREPARE||code>LiteRt021Contract.CLOSE)return super.onTransact(code,data,reply,flags);
            if(Binder.getCallingUid()!=getApplicationInfo().uid)throw new SecurityException("same-UID private model caller required");
            data.enforceInterface(LiteRt021Contract.DESCRIPTOR);
            String raw=data.readString();IBinder callback=data.readStrongBinder();
            JSONObject value=null;
            try{
                value=LiteRt021Contract.decode(raw);LiteRt021Contract.owner(value,task,worker);
                requireCleanupOperation(code);
                synchronized(lock){
                    if(cleanupOnly)LiteRt021Contract.require(code==LiteRt021Contract.CLOSE
                            &&SystemClock.elapsedRealtime()<cleanupDeadline,
                            "cleanup-only worker accepts CLOSE before its separate deadline");
                }
                String request=LiteRt021Contract.id(value.getString("request_id"));
                synchronized(lock){
                    LiteRt021Contract.require(callback!=null,"client result binder required");
                    if(client==null){client=callback;client.linkToDeath(clientDeath,0);}
                    else LiteRt021Contract.require(client.equals(callback),"client binding changed");
                }
                if(code==LiteRt021Contract.CANCEL){stopProcess(2000);return true;}
                final JSONObject body=value.getJSONObject("body");
                final String id=request;
                if(code==LiteRt021Contract.CLOSE){
                    synchronized(lock){LiteRt021Contract.require(!closeQueued,"CLOSE already queued");closeQueued=true;closing=true;}
                    cancelModule();
                    serial.execute(new Runnable(){public void run(){closeModule(id);}});
                    return true;
                }
                synchronized(lock){
                    LiteRt021Contract.require(!cleanupOnly&&!closing&&SystemClock.elapsedRealtime()<taskDeadline,"worker task is closing or expired");
                    if(code==LiteRt021Contract.PREPARE){LiteRt021Contract.require(!preparing&&!ready,"model prepare was already issued");preparing=true;}
                    else{LiteRt021Contract.require(ready&&!requestPending,"worker is not ready or has a pending request");requestPending=true;}
                }
                final int operation=code;
                serial.execute(new Runnable(){public void run(){execute(operation,id,body);}});
            }catch(Throwable failure){
                String id=value==null?null:value.optString("request_id",null);
                stopProcess(2000);
                if(id!=null&&id.matches("[0-9a-f]{32}"))sendFailure(id,failure);
            }
            return true;
        }
    };
    static void requireCleanupBinding(boolean cleanup){
        if(!cleanup)throw new IllegalStateException("LEGACY_LITERT_BIND_RETIRED_HCSN_ONLY");
    }
    static void requireCleanupOperation(int operation){
        if(operation!=LiteRt021Contract.CANCEL&&operation!=LiteRt021Contract.CLOSE)
            throw new IllegalStateException("LEGACY_LITERT_INFERENCE_RETIRED_HCSN_ONLY");
    }
    private void execute(int operation,String request,JSONObject body){
        throw new IllegalStateException("LEGACY_LITERT_INFERENCE_RETIRED_HCSN_ONLY");
    }
    private void closeModule(String request){
        JSONObject result=new JSONObject();
        try{
            LiteRt021Assets.Module actual=module;
            result=actual==null?new JSONObject().put("engine_close_returned",true).put("model_never_initialized",true)
                    :LiteRt021Contract.decode(actual.invoke(actual.close,null));
        }catch(Throwable error){try{result.put("engine_close_returned",false).put("error",error.toString());}catch(Exception ignored){}}
        send("closed",request,result);
        // Caller unbinds after receiving this receipt, then observes this exact binder's death.
        // Business retains its original deadline; cleanup-only has a separate <=17s watchdog.
    }
    private void sendFailure(String request,Throwable failure){
        try{send("failed",request,new JSONObject().put("status","failed").put("error",String.valueOf(failure))
                .put("inference_completed",false));}catch(Exception ignored){}
    }
    private void send(String kind,String request,JSONObject result){
        try{
            JSONObject message=LiteRt021Contract.message(kind,task,worker,request,result)
                    .put("pid",android.os.Process.myPid()).put("uid",android.os.Process.myUid())
                    .put("worker_process",Application.getProcessName()).put("runtime","litert_lm").put("sdk_version",LiteRt021Pins.SDK_VERSION)
                    .put("module_sha256",LiteRt021Pins.MODULE_SHA256)
                    .put("model_only_qualification",modelOnlyQualification).put("cleanup_only",cleanupOnly)
                    .put("task_deadline_elapsed_ms",taskDeadline)
                    .put("cleanup_deadline_elapsed_ms",cleanupOnly?cleanupDeadline:JSONObject.NULL)
                    .put("memory_guard",memorySample==null?JSONObject.NULL:memorySample.json());
            final String raw=message.toString();LiteRt021Contract.bytes(raw,LiteRt021Contract.WIRE_LIMIT);
            final IBinder target; synchronized(lock){target=client;}
            if(target==null){stopProcess(500);return;}
            // Never block worker main/watchdog or the model executor on outbound IPC.
            callbacks.execute(new Runnable(){public void run(){deliver(target,raw);}});
        }catch(Throwable failure){stopProcess(500);}
    }
    private void deliver(IBinder target,String raw){
        Parcel data=Parcel.obtain(),reply=Parcel.obtain();
        final Runnable timedOut=new Runnable(){public void run(){android.os.Process.killProcess(android.os.Process.myPid());}};
        boolean timer=false;
        try{
            LiteRt021Contract.require(Looper.myLooper()!=Looper.getMainLooper()&&!Thread.holdsLock(lock),
                    "callback delivery cannot hold service lock or main looper");
            timer=main.postDelayed(timedOut,LiteRt021Callback.MAX_REPLY_MILLIS);
            if(!timer){android.os.Process.killProcess(android.os.Process.myPid());return;}
            data.writeInterfaceToken(LiteRt021Contract.CALLBACK);data.writeString(raw);
            if(!target.transact(LiteRt021Contract.RESULT,data,reply,0))throw new RemoteException("result callback transaction rejected");
            int outcome=LiteRt021Callback.readAcknowledgement(reply);
            if(outcome==LiteRt021Callback.REJECTED)stopProcess(500);
            // IGNORED only acknowledges a stale/duplicate result; it is never model success.
        }catch(Throwable failure){stopProcess(500);}
        finally{if(timer)main.removeCallbacks(timedOut);reply.recycle();data.recycle();}
    }
    private boolean memoryHealthy(){
        LiteRt021MemoryPolicy.Sample observed;
        try{
            ActivityManager manager=(ActivityManager)getSystemService(ACTIVITY_SERVICE);
            if(manager==null)throw new IllegalStateException("ActivityManager unavailable");
            ActivityManager.MemoryInfo info=new ActivityManager.MemoryInfo();manager.getMemoryInfo(info);
            observed=new LiteRt021MemoryPolicy.Sample(true,info.lowMemory,info.availMem,info.threshold,info.totalMem,SystemClock.elapsedRealtime());
        }catch(Throwable unknown){
            observed=new LiteRt021MemoryPolicy.Sample(false,false,-1,-1,-1,SystemClock.elapsedRealtime());
        }
        memorySample=observed;
        if(!observed.cancel)return true;
        String request=activeRequest;
        // Exit is armed before a diagnostic callback can wait for an acknowledgement.
        stopProcess(500);
        if(request!=null)sendFailure(request,new IllegalStateException(observed.reason));
        return false;
    }
    private void cancelModule(){
        if(!stopQueued.compareAndSet(false,true))return;
        Thread cancel=new Thread(new Runnable(){public void run(){LiteRt021Assets.Module actual=module;if(actual!=null)actual.cancel();}},"litert021-cancel");
        cancel.setDaemon(true);cancel.start();
    }
    private void stopProcess(long delay){
        synchronized(lock){closing=true;}
        main.postDelayed(kill,Math.min(2000,Math.max(0,delay)));
        cancelModule();
    }
    @Override public boolean onUnbind(Intent intent){
        synchronized(lock){
            // Actions have independent binding records. A late ordinary unbind must
            // not abort an already bound close handshake for this same generation.
            if(cleanupOnly&&intent!=null&&!intent.getBooleanExtra("cleanup_only",false)
                    &&task.equals(intent.getStringExtra("task_id"))
                    &&worker.equals(intent.getStringExtra("worker_generation")))return false;
        }
        stopProcess(500);return false;
    }
    @Override public void onDestroy(){stopProcess(500);serial.shutdown();callbacks.shutdownNow();super.onDestroy();}
}
