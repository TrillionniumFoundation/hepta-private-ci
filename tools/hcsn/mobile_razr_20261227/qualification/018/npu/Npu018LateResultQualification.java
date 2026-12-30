package org.trillionnium.hepta.local;
import java.io.File;
import java.lang.reflect.Field;
import java.util.Arrays;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;
import org.json.JSONArray;
import org.json.JSONObject;
import org.trillionnium.hepta.hcsn.*;

/** Deterministic HOST JNI transport barrier against the actual final provider class. No QNN hardware. */
public final class Npu018LateResultQualification {
    static void check(boolean value){if(!value)throw new AssertionError();}
    static long fieldLong(Object obj,String name)throws Exception{
        Field f=obj.getClass().getDeclaredField(name);f.setAccessible(true);return f.getLong(obj);
    }
    public static void main(String[] args)throws Exception{
        RetireDrainProviderQualification.dir=new File(args[0]).getCanonicalFile();
        RetireDrainProviderQualification.model=HcsnModel.read(new File(args[1]),HcsnQnnReceipts.CHECKPOINT);
        System.load(new File(args[2]).getCanonicalPath());File finalJar=new File(args[3]).getCanonicalFile();
        check(new File(HcsnQnnRetireDrainAppProvider.class.getProtectionDomain().getCodeSource().getLocation().toURI()).getCanonicalFile().equals(finalJar));
        JSONArray rows=new JSONArray();
        for(boolean invalidCancel:new boolean[]{false,true}){
            HcsnQnnRetireDrainAppProvider provider=RetireDrainProviderQualification.ready(new RetireDrainProviderQualification.Task());
            float[] input=new float[32],parent=HcsnModel.initialState();input[31]=1;
            float[] originalInput=input.clone(),originalParent=parent.clone();
            AtomicReference<Throwable> cancelFailure=new AtomicReference<>();
            NativeBridgeHooks.cancelEntered=new CountDownLatch(1);NativeBridgeHooks.cancelRelease=new CountDownLatch(1);
            Thread cancel=new Thread(()->{try{provider.cancel();}catch(Throwable error){cancelFailure.set(error);}},"HOST explicit cancellation");
            NativeBridgeHooks.after=()->{
                NativeBridgeHooks.after=null;
                if(invalidCancel)NativeBridgeHooks.fault="cancel_unreturned";
                cancel.start();
                try{check(NativeBridgeHooks.cancelEntered.await(2,TimeUnit.SECONDS));}
                catch(InterruptedException error){throw new IllegalStateException(error);}
            };
            boolean rejected=false;
            try{
                try{provider.step(input,parent,2000);}catch(Exception expected){rejected=true;}
                check(rejected&&NativeBridgeHooks.stepCalls==1&&NativeBridgeHooks.cancelCalls==1&&NativeBridgeHooks.closeCalls==0);
                check(!provider.cleanupKnown()&&fieldLong(provider,"lastAcceptedCall")==1);
                check(Arrays.equals(input,originalInput)&&Arrays.equals(parent,originalParent));
                check(provider.lastStepReceipt()!=null);
            }finally{
                NativeBridgeHooks.cancelRelease.countDown();cancel.join(3000);
            }
            check(!cancel.isAlive());
            check(invalidCancel?(cancelFailure.get()!=null):(cancelFailure.get()==null));
            NativeBridgeHooks.fault=null;NativeBridgeHooks.after=null;
            boolean reexecute=false;try{provider.step(input,parent,2000);}catch(Exception expected){reexecute=true;}
            check(reexecute&&NativeBridgeHooks.stepCalls==1&&!provider.cleanupKnown());
            provider.close();provider.close();
            check(provider.cleanupKnown()&&NativeBridgeHooks.closeCalls==1);
            rows.put(new JSONObject().put("id",invalidCancel?"late_result_rejected_even_when_cancel_receipt_invalid":"late_result_rejected_while_original_cancel_is_in_flight")
                .put("passed",true).put("native_step_calls",1).put("cancel_calls",1).put("close_calls",1)
                .put("last_accepted_call_unchanged",true).put("input_and_parent_unchanged",true)
                .put("cleanup_unknown_until_return_and_close",true).put("same_task_reexecution_refused",true));
        }
        System.out.println(new JSONObject().put("schema","hepta.npu018.late-result-qualification.v1").put("passed",true).put("checks",rows.length()).put("records",rows)
            .put("producer_class_source",HcsnQnnRetireDrainAppProvider.class.getProtectionDomain().getCodeSource().getLocation().toString())
            .put("synthetic_platform_and_jni_transport",true).put("native_qnn_executed",false).put("app_qualified",false).put("phone_operations",0));
    }
}
