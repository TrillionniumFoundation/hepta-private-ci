package org.trillionnium.hepta.local;

import android.content.Context;
import android.os.Looper;
import android.os.Process;
import android.os.SystemClock;
import org.json.JSONObject;
import org.trillionnium.hepta.hcsn.HcsnModel;
import org.trillionnium.hepta.hcsn.HcsnQnnNative;
import org.trillionnium.hepta.hcsn.HcsnQnnRetireDrainReceipts;
import org.trillionnium.hepta.hcsn.hia.HiaCheckedRetireDrainNpuProvider;

/** Native numerical provider owned by the existing App model-task witness.
 * Every successful result keeps its same-call receipt; no fallback or state commit. */
final class HcsnQnnRetireDrainAppProvider implements HiaCheckedRetireDrainNpuProvider.NativeEngine {
    private final HiaCheckedRetireDrainNpuProvider.CurrentTask original;
    private final HcsnModel model;
    private final String expectedApkSha256;
    private final long taskDeadline;
    private final Thread owner=Thread.currentThread();
    private final int ownerTid=Process.myTid(),uid=Process.myUid(),pid=Process.myPid();
    private final Object cleanupLock=new Object();
    private volatile long handle;
    private volatile boolean cancelled,cleanupKnown=true;
    private boolean openAttempted,allocationAttempted,opened,closeAttempted;
    private volatile long lastAcceptedCall;
    private boolean cancelAttempted,cancelValidated;
    private HcsnQnnAppArtifacts artifacts;
    private volatile String openReceipt,cancelReceipt,cleanupReceipt,lastStepReceipt;

    private HcsnQnnRetireDrainAppProvider(HiaCheckedRetireDrainNpuProvider.CurrentTask original,HcsnModel model,long taskDeadline,String expectedApkSha256) {
        if(original==null||model==null||!HcsnQnnRetireDrainReceipts.CHECKPOINT.equals(model.sha256)||taskDeadline<=0)
            throw new IllegalArgumentException("original task and exact edited HCSN checkpoint required");
        if(expectedApkSha256==null||!expectedApkSha256.matches("[0-9a-f]{64}"))
            throw new IllegalArgumentException("exact opted-in APK SHA required");
        this.original=original;this.model=model;this.taskDeadline=taskDeadline;this.expectedApkSha256=expectedApkSha256;
    }
    static HcsnQnnRetireDrainAppProvider createDiagnostic(HiaCheckedRetireDrainNpuProvider.CurrentTask original,
            HcsnModel model,long taskDeadline,String expectedApkSha256) {
        if(original==null||original.parentIdentity()==null||original.boundTaskId()==null
                ||!original.boundTaskId().matches("[0-9a-f]{32}"))
            throw new IllegalArgumentException("explicit original retire-and-drain diagnostic task required");
        return new HcsnQnnRetireDrainAppProvider(original,model,taskDeadline,expectedApkSha256);
    }
    private void requireArtifacts() {
        need(artifacts!=null&&HiaCheckedRetireDrainNpuProvider.NATIVE_LIBRARY_SHA256.equals(
                artifacts.identity.nativeLibrarySha256),"exact retire-and-drain JNI build required");
        need(expectedApkSha256.equals(artifacts.apkSha256),"explicit diagnostic targets a different installed APK");
    }
    private static void need(boolean value,String why){if(!value)throw new IllegalStateException("App NPU: "+why);}
    private void owner(){need(Thread.currentThread()==owner&&Process.myTid()==ownerTid,"original owner thread required");}
    private void current(long deadline)throws Exception {
        owner();need(!cancelled&&!closeAttempted&&deadline>0&&deadline<=taskDeadline
                &&SystemClock.elapsedRealtime()<deadline,"original task or operation deadline retired");
        original.requireCurrent(deadline);
        if(artifacts!=null){requireArtifacts();artifacts.unchanged();}
        need(!cancelled&&SystemClock.elapsedRealtime()<deadline,"original task retired during verification");
    }
    private IllegalStateException linkage(LinkageError failure) {
        return new IllegalStateException("App QNN native linkage failure; original task cannot retry",failure);
    }
    public HiaCheckedRetireDrainNpuProvider.Identity identity() {
        requireArtifacts();return new HiaCheckedRetireDrainNpuProvider.Identity(
                artifacts.identity.nativeLibrarySha256,artifacts.identity.artifactManifestSha256);
    }
    private JSONObject result(String raw,String kind,long id,long deadline,long before,long returned)throws Exception {
        JSONObject receipt=HcsnQnnRetireDrainReceipts.common(raw,kind,id,uid,pid,ownerTid,Process.myTid(),
                taskDeadline,deadline,true);
        need(HcsnQnnRetireDrainReceipts.integer(receipt,"started_ms")>=before
                &&HcsnQnnRetireDrainReceipts.integer(receipt,"finished_ms")<=returned,
                "native receipt not bracketed by this actual Java call");
        need(HcsnQnnRetireDrainReceipts.integer(receipt,"call_id")>lastAcceptedCall,"native call replay or reordering");
        return receipt;
    }
    void open(Context context,long deadline)throws Exception {
        current(deadline);need(!openAttempted,"native initialization cannot repeat");openAttempted=true;
        artifacts=HcsnQnnAppArtifacts.prepare(context,original,deadline);current(deadline);
        need(expectedApkSha256.equals(artifacts.apkSha256),"explicit diagnostic targets a different installed APK");
        HcsnQnnAppArtifacts.loadJni(artifacts);current(deadline);
        allocationAttempted=true;cleanupKnown=false;
        long id;
        try{id=HcsnQnnNative.nativeAllocateRetireAndDrain(artifacts.nativeDirectory.getAbsolutePath(),
                artifacts.dspDirectory.getAbsolutePath(),model.weightsCopy(),model.sha256,1,uid,taskDeadline);}
        catch(LinkageError failure){throw linkage(failure);}
        need(id>0,"native allocation did not return an opaque owner");handle=id;
        current(deadline);long began=SystemClock.elapsedRealtime();
        try{openReceipt=HcsnQnnNative.nativeOpen(id,deadline);}
        catch(LinkageError failure){throw linkage(failure);}
        long returned=SystemClock.elapsedRealtime();
        JSONObject receipt=result(openReceipt,"open",id,deadline,began,returned);
        HcsnQnnRetireDrainReceipts.opened(receipt,artifacts.nativeDirectory);current(deadline);
        lastAcceptedCall=HcsnQnnRetireDrainReceipts.integer(receipt,"call_id");opened=true;
    }
    public HcsnQnnNative.NativeStep step(float[] input,float[] parent,long deadline)throws Exception {
        current(deadline);need(opened&&handle>0,"native graph not ready");
        float[] originalInput=input.clone(),originalParent=parent.clone();
        lastStepReceipt=null;
        long id=handle,began=SystemClock.elapsedRealtime();HcsnQnnNative.NativeStep value;
        try{value=HcsnQnnNative.nativeStep(id,originalInput,originalParent,deadline);}
        catch(LinkageError failure){throw linkage(failure);}
        long returned=SystemClock.elapsedRealtime();
        need(value!=null,"same-call native result absent");lastStepReceipt=value.evidenceJson;
        JSONObject receipt=result(value.evidenceJson,"step",id,deadline,began,returned);
        HcsnQnnRetireDrainReceipts.stepped(receipt,originalInput,originalParent,value.values);current(deadline);
        lastAcceptedCall=HcsnQnnRetireDrainReceipts.integer(receipt,"call_id");
        return new HcsnQnnNative.NativeStep(value.values,value.evidenceJson);
    }
    /** Original GeneralAppSession cancellation worker only; never the UI looper. */
    void cancel()throws Exception {
        cancelled=true;
        need(Looper.myLooper()!=Looper.getMainLooper(),"native cancellation must not run on the UI looper");
        synchronized(cleanupLock){
            long id=handle;if(id==0||cleanupKnown)return;
            if(cancelAttempted){need(cancelValidated,"original native cancellation remains unvalidated");return;}
            cancelAttempted=true;long began=SystemClock.elapsedRealtime();
            try{cancelReceipt=HcsnQnnNative.nativeCancel(id);}
            catch(LinkageError failure){throw linkage(failure);}
            long returned=SystemClock.elapsedRealtime();
            JSONObject receipt=HcsnQnnRetireDrainReceipts.common(cancelReceipt,"cancel",id,uid,pid,ownerTid,Process.myTid(),
                    taskDeadline,0,false);
            HcsnQnnRetireDrainReceipts.cancelled(receipt);
            need(HcsnQnnRetireDrainReceipts.integer(receipt,"cancel_started_ms")>=began
                    &&HcsnQnnRetireDrainReceipts.integer(receipt,"cancel_finished_ms")<=returned
                    &&HcsnQnnRetireDrainReceipts.integer(receipt,"call_id")>=lastAcceptedCall,
                    "cancel receipt not bracketed by its original call");
            cancelValidated=true;
        }
    }
    /** The original owner waits behind any existing cancel call; open/step never hold this lock. */
    void close()throws Exception {
        owner();cancelled=true;
        synchronized(cleanupLock){
            if(cleanupKnown)return;
            need(!closeAttempted,"failed native cleanup remains unknown");closeAttempted=true;
            long id=handle;need(allocationAttempted&&id>0,"native allocation cleanup remains unknown");
            long began=SystemClock.elapsedRealtime();
            try{cleanupReceipt=HcsnQnnNative.nativeClose(id);}
            catch(LinkageError failure){throw linkage(failure);}
            long returned=SystemClock.elapsedRealtime();
            JSONObject receipt=HcsnQnnRetireDrainReceipts.common(cleanupReceipt,"close",id,uid,pid,ownerTid,Process.myTid(),
                    taskDeadline,0,false);
            HcsnQnnRetireDrainReceipts.closed(receipt);
            need(HcsnQnnRetireDrainReceipts.integer(receipt,"started_ms")>=began
                    &&HcsnQnnRetireDrainReceipts.integer(receipt,"finished_ms")<=returned
                    &&HcsnQnnRetireDrainReceipts.integer(receipt,"call_id")>=lastAcceptedCall,
                    "close receipt not bracketed by its original call");
            handle=0;cleanupKnown=true;
        }
    }
    boolean allocationAttempted(){return allocationAttempted;}
    boolean cleanupKnown(){return cleanupKnown;}
    String openReceipt(){return openReceipt;}
    String cancelReceipt(){return cancelReceipt;}
    String cleanupReceipt(){return cleanupReceipt;}
    String lastStepReceipt(){return lastStepReceipt;}
    HcsnQnnAppArtifacts artifacts(){return artifacts;}
}
