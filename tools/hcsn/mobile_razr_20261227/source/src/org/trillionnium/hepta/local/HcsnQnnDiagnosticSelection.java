package org.trillionnium.hepta.local;

import android.content.Context;
import android.os.Process;
import java.io.File;
import java.nio.charset.StandardCharsets;
import org.json.JSONObject;
import org.json.JSONTokener;
import org.trillionnium.hepta.hcsn.HcsnModel;
import org.trillionnium.hepta.hcsn.HcsnQnnReceipts;
import org.trillionnium.hepta.hcsn.HcsnQnnRetireDrainReceipts;
import org.trillionnium.hepta.hcsn.HcsnStep;
import org.trillionnium.hepta.hcsn.hia.HiaCheckedHcsnProvider;
import org.trillionnium.hepta.hcsn.hia.HiaCheckedNpuProvider;
import org.trillionnium.hepta.hcsn.hia.HiaCheckedRetireDrainNpuProvider;

/** Selects one explicitly opted-in diagnostic before allocation. A failed route never selects another. */
final class HcsnQnnDiagnosticSelection {
    enum Route { NONE,STRICT,RETIRE_DRAIN }
    private final Route route;
    private final HcsnQnnAppDiagnostic strict;
    private final HcsnQnnRetireDrainAppDiagnostic retire;
    private final HiaCheckedNpuProvider.CurrentTask current;
    private final LocalInference.CurrentTask exact;
    private final File oppositeSelector,oppositeRequest,evidence;
    private int comparisons;
    private HcsnQnnDiagnosticSelection(Route route,HcsnQnnAppDiagnostic strict,
            HcsnQnnRetireDrainAppDiagnostic retire,HiaCheckedNpuProvider.CurrentTask current,
            LocalInference.CurrentTask exact,File oppositeSelector,File oppositeRequest,File evidence) {
        need((route==Route.STRICT&&strict!=null&&retire==null)
                ||(route==Route.RETIRE_DRAIN&&strict==null&&retire!=null),"one immutable explicit diagnostic required");
        this.route=route;this.strict=strict;this.retire=retire;this.current=current;this.exact=exact;
        this.oppositeSelector=oppositeSelector;this.oppositeRequest=oppositeRequest;this.evidence=evidence;
    }
    private static void need(boolean value,String why){
        if(!value)throw new IllegalStateException("App NPU diagnostic selection: "+why);
    }
    /** Shared nonce ledger is checked by each original create-only claim; never choose based on a native failure. */
    static Route selectRoute(boolean strictSelector,boolean strictRequest,
            boolean retireSelector,boolean retireRequest) {
        need(!strictRequest&&!retireRequest,"orphan or repeated original task request refused");
        need(!(strictSelector&&retireSelector),"ambiguous strict and retire-and-drain opt-ins refused");
        return strictSelector?Route.STRICT:(retireSelector?Route.RETIRE_DRAIN:Route.NONE);
    }
    static HcsnQnnDiagnosticSelection admitted(Context context,LocalInference.CurrentTask exact,
            final HiaCheckedNpuProvider.CurrentTask current,HcsnModel model,File parentDirectory,
            JSONObject parent,long deadline)throws Exception {
        current.requireCurrent(deadline);
        need(exact!=null&&exact.ownerSha256.matches("[0-9a-f]{64}")
                &&exact.taskId.matches("[0-9a-f]{32}")&&exact.taskId.equals(current.boundTaskId()),
                "original task and owner required");
        File files=RuntimeConfigTransaction.contextFiles(context);
        File oldRoot=new File(files,"hcsn-npu-app-diagnostic-v1"),newRoot=new File(files,"hcsn-npu-app-diagnostic-v2");
        File oldSelector=new File(oldRoot,exact.ownerSha256+".selector.json"),oldRequest=new File(oldRoot,exact.taskId+".json");
        File newSelector=new File(newRoot,exact.ownerSha256+".selector.json"),newRequest=new File(newRoot,exact.taskId+".json");
        Route selected=selectRoute(MobiMindPrivateFiles.exists(oldSelector),MobiMindPrivateFiles.exists(oldRequest),
                MobiMindPrivateFiles.exists(newSelector),MobiMindPrivateFiles.exists(newRequest));
        current.requireCurrent(deadline);if(selected==Route.NONE)return null;
        need(parentDirectory!=null&&parentDirectory.getName().matches("[0-9a-f]{32}"),
                "original model worker generation required");
        HcsnQnnAppDiagnostic strict=null;HcsnQnnRetireDrainAppDiagnostic retire=null;
        if(selected==Route.STRICT){
            strict=HcsnQnnAppDiagnostic.admitted(context,exact,current,model,parentDirectory,parent,deadline);
        }else{
            HiaCheckedRetireDrainNpuProvider.CurrentTask sameOriginal=new HiaCheckedRetireDrainNpuProvider.CurrentTask(){
                public HiaCheckedHcsnProvider.RuntimeIdentity parentIdentity(){return current.parentIdentity();}
                public String boundTaskId(){return current.boundTaskId();}
                public void requireCurrent(long originalDeadline)throws Exception{current.requireCurrent(originalDeadline);}
            };
            retire=HcsnQnnRetireDrainAppDiagnostic.admitted(context,exact,sameOriginal,model,parentDirectory,parent,deadline);
        }
        File oppositeSelector=selected==Route.STRICT?newSelector:oldSelector;
        File oppositeRequest=selected==Route.STRICT?newRequest:oldRequest;
        File evidence=new File(new File(files,selected==Route.STRICT?"hcsn-npu-app-runs-v1":"hcsn-npu-app-runs-v2"),parentDirectory.getName());
        HcsnQnnDiagnosticSelection result=new HcsnQnnDiagnosticSelection(selected,strict,retire,current,exact,
                oppositeSelector,oppositeRequest,evidence);
        result.requireOneMode(deadline);return result;
    }
    private void requireOneMode(long deadline)throws Exception {
        current.requireCurrent(deadline);
        need(!MobiMindPrivateFiles.exists(oppositeSelector)&&!MobiMindPrivateFiles.exists(oppositeRequest),
                "opposite diagnostic mode appeared after original selection");
        current.requireCurrent(deadline);
    }
    private static JSONObject object(byte[] bytes)throws Exception {
        JSONTokener tokens=new JSONTokener(new String(bytes,StandardCharsets.UTF_8));
        Object obj=tokens.nextValue();need(obj instanceof JSONObject&&tokens.nextClean()==0,"one original evidence object required");
        return (JSONObject)obj;
    }
    /** Original bytes and their current task reference are checked only to explain an already-failed call. */
    private Exception explain(Exception original,String name) {
        try{
            File record=new File(evidence,name+".json");if(!MobiMindPrivateFiles.exists(record))return original;
            JSONObject outer=object(MobiMindPrivateFiles.read(record,65536,true).bytes);
            need(exact.taskId.equals(outer.getString("task_id")),"failure record belongs to another task");
            JSONObject parent=outer.getJSONObject("parent_gles_identity");
            need(evidence.getName().equals(parent.getString("worker_generation"))
                    &&exact.ownerSha256.equals(parent.getString("owner_sha256"))
                    &&exact.taskDeadlineElapsedMillis==HcsnQnnReceipts.integer(parent,"original_task_deadline_elapsed_ms"),
                    "failure record original identity differs");
            JSONObject ref=outer.getJSONObject("native_receipt");String nativeName=name+".native.json";
            need(nativeName.equals(ref.getString("name")),"failure native reference name differs");
            byte[] raw=MobiMindPrivateFiles.read(new File(evidence,nativeName),1024*1024,true).bytes;
            need(raw.length==HcsnQnnReceipts.integer(ref,"bytes")&&HcsnModel.hash(raw).equals(ref.getString("sha256")),
                    "failure native reference bytes differ");
            JSONObject nativeRecord=object(raw);
            need(HcsnQnnReceipts.integer(nativeRecord,"uid")==Process.myUid()
                    &&HcsnQnnReceipts.integer(nativeRecord,"pid")==Process.myPid()
                    &&HcsnQnnReceipts.integer(nativeRecord,"owner_tid")==Process.myTid()
                    &&HcsnQnnReceipts.integer(nativeRecord,"task_deadline_ms")==exact.taskDeadlineElapsedMillis,
                    "failure native process or deadline differs");
            String schema=route==Route.STRICT?"hepta.hcsn-qnn-native.v1":HcsnQnnRetireDrainReceipts.SCHEMA;
            String message=HcsnQnnFailureSummary.describe(nativeRecord,schema);
            if(message!=null)return new IllegalStateException(message+"; Java validation: "+original.getMessage(),original);
        }catch(Exception explanationFailure){original.addSuppressed(explanationFailure);}
        return original;
    }
    void open(long deadline)throws Exception {
        requireOneMode(deadline);
        try{if(route==Route.STRICT)strict.open(deadline);else retire.open(deadline);}
        catch(Exception failure){throw explain(failure,"OPEN-FAILURE");}
    }
    void compare(float[] input,float[] parent,HcsnStep selectedGpu,long deadline,boolean probe)throws Exception {
        requireOneMode(deadline);int item=++comparisons;
        try{if(route==Route.STRICT)strict.compare(input,parent,selectedGpu,deadline,probe);
            else retire.compare(input,parent,selectedGpu,deadline,probe);}
        catch(Exception failure){throw explain(failure,String.format(java.util.Locale.ROOT,"FORWARD-%06d-FAILURE",item));}
    }
    HcsnQnnAppDiagnostic strictDiagnostic(){return strict;}
    void cancel()throws Exception {if(route==Route.STRICT)strict.cancel();else retire.cancel();}
    void close()throws Exception {if(route==Route.STRICT)strict.close();else retire.close();}
    JSONObject cleanupEvidence()throws Exception {
        return route==Route.STRICT?strict.cleanupEvidence():retire.cleanupEvidence();
    }
}
