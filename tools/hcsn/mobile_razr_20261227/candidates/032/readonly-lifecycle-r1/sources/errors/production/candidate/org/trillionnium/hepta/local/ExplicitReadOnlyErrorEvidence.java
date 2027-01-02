package org.trillionnium.hepta.local;

import android.util.Log;
import java.io.File;
import java.nio.charset.StandardCharsets;
import java.util.IdentityHashMap;
import org.json.JSONArray;
import org.json.JSONObject;

/** Bounded diagnostic sidecars. These records do not admit an action, release a
 * resource, retire a journal, or replace the original strict v2 terminal. */
final class ExplicitReadOnlyErrorEvidence {
    private ExplicitReadOnlyErrorEvidence(){}
    static String capture(Exception failure){
        try{return cause(failure,new IdentityHashMap<Throwable,Boolean>(),new int[]{8}).toString();}
        catch(Exception unavailable){return "{\"diagnostic_capture_failed\":true}";}
    }
    private static JSONObject cause(Throwable failure,IdentityHashMap<Throwable,Boolean> seen,int[] remaining)throws Exception{
        JSONObject value=new JSONObject();
        if(failure==null)return value.put("absent",true);
        value.put("class",bounded(failure.getClass().getName(),512));
        if(seen.put(failure,Boolean.TRUE)!=null)return value.put("cycle",true);
        if(remaining[0]--<=0)return value.put("cause_budget_exhausted",true);
        String message=failure.getMessage();
        value.put("message",message==null?JSONObject.NULL:bounded(message,2048));
        value.put("message_truncated",message!=null&&message.length()>2048);
        StackTraceElement[] stack=failure.getStackTrace();JSONArray frames=new JSONArray();
        for(int i=0;i<stack.length&&i<24;i++)frames.put(bounded(String.valueOf(stack[i]),512));
        value.put("stack",frames).put("stack_truncated",stack.length>24);
        Throwable next=failure.getCause();value.put("cause",next==null?JSONObject.NULL:cause(next,seen,remaining));
        Throwable[] suppressed=failure.getSuppressed();JSONArray secondary=new JSONArray();
        for(int i=0;i<suppressed.length&&i<4;i++)secondary.put(cause(suppressed[i],seen,remaining));
        return value.put("suppressed",secondary).put("suppressed_truncated",suppressed.length>4);
    }
    private static String bounded(String text,int maximum){return text.length()<=maximum?text:text.substring(0,maximum);}
    static Object message(String text){return text==null?JSONObject.NULL:bounded(text,2048);}
    static Object object(String value)throws Exception{return value==null?JSONObject.NULL:new JSONObject(value);}
    static JSONObject identity(String task,String generation,String target,String scope,int boot,long created,long expires)throws Exception{
        return new JSONObject().put("task_id",task).put("generation",generation).put("target_sha256",target)
                .put("scope_sha256",scope).put("boot_count",boot).put("created_elapsed_ms",created)
                .put("original_expires_elapsed_ms",expires).put("provides_cleanup_proof",false)
                .put("grants_action_authority",false).put("business_admission_restored",false)
                .put("business_deadline_extended",false).put("original_lease_extended",false)
                .put("journal_retired",false).put("automatic_retry",false).put("model_inference_performed",false);
    }
    static void write(File directory,String name,JSONObject evidence){
        try{
            if(!"error-evidence.v1.json".equals(name)&&!"finalizer-error-evidence.v1.json".equals(name))
                throw new IllegalArgumentException("fixed explicit-readonly diagnostic filename required");
            byte[] bytes=evidence.toString().getBytes(StandardCharsets.UTF_8);
            if(bytes.length>262144)throw new IllegalStateException("bounded explicit-readonly diagnostic required");
            MobiMindPrivateFiles.writeNew(new File(directory,name),bytes);
        }catch(Exception failure){unavailable(failure);}
    }
    static void writeFinalOutput(File directory,byte[] bytes,JSONObject evidence){
        try{
            if(bytes==null||bytes.length>2097152)throw new IllegalStateException("original broker output bound required");
            byte[] receipt=evidence.toString().getBytes(StandardCharsets.UTF_8);
            if(receipt.length>262144)throw new IllegalStateException("bounded broker stream receipt required");
            MobiMindPrivateFiles.writeNew(new File(directory,"broker-output-final.txt"),bytes);
            MobiMindPrivateFiles.writeNew(new File(directory,"broker-output-final.v1.json"),receipt);
        }catch(Exception failure){unavailable(failure);}
    }
    static void unavailable(Exception failure){
        try{Log.w("HeptaExplicitReadOnly","Diagnostic sidecar publication failed",failure);}
        catch(RuntimeException loggingUnavailable){/* Neither failure may replace the original task error. */}
    }
}
