package org.trillionnium.hepta.local;

import android.content.Context;
import android.os.Looper;
import android.os.Process;
import android.os.SystemClock;
import org.json.JSONObject;
import org.trillionnium.hepta.hcsn.HcsnModel;
import org.trillionnium.hepta.hcsn.HcsnQnnNative;
import org.trillionnium.hepta.hcsn.HcsnQnnReceipts;
import org.trillionnium.hepta.hcsn.hia.HiaCheckedNpuProvider;

/** Native numerical provider owned by the existing App model-task witness.
 * Every successful result keeps its same-call receipt; no fallback or state commit. */
final class HcsnQnnAppProvider implements HiaCheckedNpuProvider.NativeEngine {
    private final HiaCheckedNpuProvider.CurrentTask original;
    private final HcsnModel model;
    private final String expectedApkSha256;
    private final long taskDeadline;
    private final Thread owner=Thread.currentThread();
    private final int ownerTid=Process.myTid(),uid=Process.myUid(),pid=Process.myPid();
    private final Object cleanupLock=new Object();
    private volatile long handle;
    private volatile boolean cancelled,cleanupKnown=true;
    private boolean openAttempted,allocationAttempted,opened,closeAttempted;
    private long lastAcceptedCall;
    private HcsnQnnAppArtifacts artifacts;
    private volatile String openReceipt,cancelReceipt,cleanupReceipt,lastStepReceipt;

    HcsnQnnAppProvider(HiaCheckedNpuProvider.CurrentTask original,HcsnModel model,long taskDeadline,String expectedApkSha256) {
        if(original==null||model==null||!HcsnQnnReceipts.CHECKPOINT.equals(model.sha256)||taskDeadline<=0)
            throw new IllegalArgumentException("original task and exact edited HCSN checkpoint required");
        if(expectedApkSha256==null||!expectedApkSha256.matches("[0-9a-f]{64}"))
            throw new IllegalArgumentException("exact opted-in APK SHA required");
        this.original=original;this.model=model;this.taskDeadline=taskDeadline;this.expectedApkSha256=expectedApkSha256;
    }
    private static void need(boolean value,String why){if(!value)throw new IllegalStateException("App NPU: "+why);}
    private void owner(){need(Thread.currentThread()==owner&&Process.myTid()==ownerTid,"original owner thread required");}
    private void current(long deadline)throws Exception {
        owner();need(!cancelled&&!closeAttempted&&deadline>0&&deadline<=taskDeadline
                &&SystemClock.elapsedRealtime()<deadline,"original task or operation deadline retired");
        original.requireCurrent(deadline);
        if(artifacts!=null)artifacts.unchanged();
        need(!cancelled&&SystemClock.elapsedRealtime()<deadline,"original task retired during verification");
    }
    private IllegalStateException linkage(LinkageError failure) {
        return new IllegalStateException("App QNN native linkage failure; original task cannot retry",failure);
    }
    public HiaCheckedNpuProvider.Identity identity() {
        need(artifacts!=null,"native artifact identity has not been verified");return artifacts.identity;
    }
    private JSONObject result(String raw,String kind,long id,long deadline,long before,long returned)throws Exception {
        JSONObject receipt=HcsnQnnReceipts.common(raw,kind,id,uid,pid,ownerTid,Process.myTid(),
                taskDeadline,deadline,true);
        need(HcsnQnnReceipts.integer(receipt,"started_ms")>=before
                &&HcsnQnnReceipts.integer(receipt,"finished_ms")<=returned,
                "native receipt not bracketed by this actual Java call");
        need(HcsnQnnReceipts.integer(receipt,"call_id")>lastAcceptedCall,"native call replay or reordering");
        return receipt;
    }
    void open(Context context,long deadline)throws Exception {
        current(deadline);need(!openAttempted,"native initialization cannot repeat");openAttempted=true;
        artifacts=HcsnQnnAppArtifacts.prepare(context,original,deadline);current(deadline);
        need(expectedApkSha256.equals(artifacts.apkSha256),"one-shot selector targets a different installed APK");
        HcsnQnnAppArtifacts.loadJni(artifacts);current(deadline);
        allocationAttempted=true;cleanupKnown=false;
        long id;
        try{id=HcsnQnnNative.nativeAllocate(artifacts.nativeDirectory.getAbsolutePath(),
                artifacts.dspDirectory.getAbsolutePath(),model.weightsCopy(),model.sha256,1,uid,taskDeadline);}
        catch(LinkageError failure){throw linkage(failure);}
        need(id>0,"native allocation did not return an opaque owner");handle=id;
        current(deadline);long began=SystemClock.elapsedRealtime();
        try{openReceipt=HcsnQnnNative.nativeOpen(id,deadline);}
        catch(LinkageError failure){throw linkage(failure);}
        long returned=SystemClock.elapsedRealtime();
        JSONObject receipt=result(openReceipt,"open",id,deadline,began,returned);
        HcsnQnnReceipts.opened(receipt,artifacts.nativeDirectory);current(deadline);
        lastAcceptedCall=HcsnQnnReceipts.integer(receipt,"call_id");opened=true;
    }
    public HcsnQnnNative.NativeStep step(float[] input,float[] parent,long deadline)throws Exception {
        current(deadline);need(opened&&handle>0,"native graph not ready");
        float[] originalInput=input.clone(),originalParent=parent.clone();
        lastStepReceipt=null;
        long id=handle,began=SystemClock.elapsedRealtime();HcsnQnnNative.NativeStep value;
        try{value=HcsnQnnNative.nativeStep(id,input,parent,deadline);}
        catch(LinkageError failure){throw linkage(failure);}
        long returned=SystemClock.elapsedRealtime();
        need(value!=null,"same-call native result absent");lastStepReceipt=value.evidenceJson;
        JSONObject receipt=result(value.evidenceJson,"step",id,deadline,began,returned);
        HcsnQnnReceipts.stepped(receipt,originalInput,originalParent,value.values);current(deadline);
        lastAcceptedCall=HcsnQnnReceipts.integer(receipt,"call_id");
        return new HcsnQnnNative.NativeStep(value.values,value.evidenceJson);
    }
    /** Original GeneralAppSession cancellation worker only; never the UI looper. */
    void cancel()throws Exception {
        cancelled=true;
        need(Looper.myLooper()!=Looper.getMainLooper(),"native cancellation must not run on the UI looper");
        synchronized(cleanupLock){
            long id=handle;if(id==0||cleanupKnown)return;
            if(cancelReceipt!=null)return;
            try{cancelReceipt=HcsnQnnNative.nativeCancel(id);}
            catch(LinkageError failure){throw linkage(failure);}
            JSONObject receipt=HcsnQnnReceipts.common(cancelReceipt,"cancel",id,uid,pid,ownerTid,Process.myTid(),
                    taskDeadline,0,false);
            HcsnQnnReceipts.cancelled(receipt);
        }
    }
    /** The original owner waits behind any existing cancel call; open/step never hold this lock. */
    void close()throws Exception {
        owner();cancelled=true;
        synchronized(cleanupLock){
            if(cleanupKnown)return;
            need(!closeAttempted,"failed native cleanup remains unknown");closeAttempted=true;
            long id=handle;need(allocationAttempted&&id>0,"native allocation cleanup remains unknown");
            try{cleanupReceipt=HcsnQnnNative.nativeClose(id);}
            catch(LinkageError failure){throw linkage(failure);}
            JSONObject receipt=HcsnQnnReceipts.common(cleanupReceipt,"close",id,uid,pid,ownerTid,Process.myTid(),
                    taskDeadline,0,false);
            HcsnQnnReceipts.closed(receipt);handle=0;cleanupKnown=true;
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
