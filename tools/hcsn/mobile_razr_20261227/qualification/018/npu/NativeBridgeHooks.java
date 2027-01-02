package org.trillionnium.hepta.local;
import android.os.Process;
import android.os.SystemClock;
import java.lang.reflect.Method;
import java.util.Arrays;
import java.util.concurrent.CountDownLatch;
import org.json.JSONObject;
import org.trillionnium.hepta.hcsn.HcsnQnnNative;
import org.trillionnium.hepta.hcsn.RetireDrainReceiptQualification;

/** HOST-only synthetic JNI transport; excluded from the final candidate JAR. */
public final class NativeBridgeHooks {
    static volatile int calls,strictAllocations,retireAllocations,stepCalls,cancelCalls,closeCalls,owner;
    static long callId=2,taskDeadline=5000;
    static String fault;static Runnable after;static float[] lastFeatures,lastParent;
    static CountDownLatch cancelEntered,cancelRelease;
    static void reset(){calls=strictAllocations=retireAllocations=stepCalls=cancelCalls=closeCalls=0;callId=2;taskDeadline=5000;owner=Process.myTid();
        fault=null;after=null;cancelEntered=cancelRelease=null;SystemClock.now=1000;android.os.Looper.onMain=false;}
    static JSONObject fixture(String name,Class<?>[] types,Object... args)throws Exception{
        Method m=RetireDrainReceiptQualification.class.getDeclaredMethod(name,types);m.setAccessible(true);return (JSONObject)m.invoke(null,args);
    }
    static JSONObject bind(JSONObject obj,long id,long deadline)throws Exception{return obj.put("handle_id",id).put("call_id",callId)
        .put("uid",Process.myUid()).put("euid",Process.myUid()).put("pid",Process.myPid()).put("owner_tid",owner).put("caller_tid",Process.myTid())
        .put("task_deadline_ms",taskDeadline).put("operation_deadline_ms",deadline).put("started_ms",SystemClock.now).put("finished_ms",SystemClock.now);}
    static void alter(JSONObject obj)throws Exception{
        if("schema".equals(fault))obj.put("schema","hepta.hcsn-qnn-native.v1");
        if("provider".equals(fault))obj.put("provider","qnn-htp-private-2.37");
        if("uid".equals(fault))obj.put("uid",10482);
        if("deadline".equals(fault))obj.put("operation_deadline_ms",6000);
        if("replay".equals(fault))obj.put("call_id",1);
        if("old_bracket".equals(fault))obj.put("started_ms",999);
        if("future_bracket".equals(fault))obj.put("finished_ms",1001);
        if("failed".equals(fault))obj.put("passed",false).put("error","HOST fixture failure");
        if(after!=null)after.run();
    }
    public static long allocate(boolean retire){calls++;if(retire)retireAllocations++;else strictAllocations++;return 7;}
    public static String open(long id,long deadline)throws Exception{calls++;JSONObject x=fixture("open",new Class<?>[]{java.io.File.class},new java.io.File("/tmp"));bind(x,id,deadline);alter(x);return x.toString();}
    public static HcsnQnnNative.NativeStep step(long id,float[] input,float[] parent,long deadline)throws Exception{
        calls++;stepCalls++;lastFeatures=input;lastParent=parent;float[] values=new float[92];Arrays.fill(values,0,64,.25f);values[64]=-.125f;
        JSONObject x=fixture("step",new Class<?>[]{float[].class,float[].class,float[].class},input,parent,values);bind(x,id,deadline);
        if("tensor".equals(fault))x.put("parent_f32_le_hex","00");alter(x);return new HcsnQnnNative.NativeStep(values,x.toString());
    }
    public static String cancel(long id)throws Exception{
        calls++;cancelCalls++;if(cancelEntered!=null){cancelEntered.countDown();cancelRelease.await();}
        JSONObject x=fixture("cancel",new Class<?>[]{boolean.class},false);bind(x,id,2000);
        x.put("cancel_started_ms",SystemClock.now).put("cancel_finished_ms",SystemClock.now);
        if("cancel_unreturned".equals(fault))x.put("qnn_call_returned",false);
        if("cancel_abort".equals(fault))x.put("in_flight_abort_evidence",true);
        if("cancel_old_bracket".equals(fault))x.put("cancel_started_ms",999);alter(x);return x.toString();
    }
    public static String close(long id)throws Exception{
        calls++;closeCalls++;JSONObject x=fixture("close",new Class<?>[0]);bind(x,id,2000);
        if("close_unreleased".equals(fault))x.getJSONObject("cleanup").put("all_released",false);
        if("close_signal".equals(fault))x.getJSONObject("cleanup").getJSONObject("resources").put("signal",0);
        alter(x);return x.toString();
    }
}