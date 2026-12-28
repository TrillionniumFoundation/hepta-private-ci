package org.trillionnium.hepta.local;

import java.lang.reflect.Field;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;

/** Actual production rejection methods on host JVM; skips Android constructors.
 * No Binder/UI/process/model operation is simulated. Device cleanup remains untested here.
 */
public final class LegacyRetirementBoundaryTest {
    private static int checks;
    interface Action { void run() throws Exception; }
    private static void reject(String reason,Action action)throws Exception {
        try{action.run();throw new AssertionError("retired entry accepted");}
        catch(InvocationTargetException wrapped){
            Throwable error=wrapped.getCause();
            if(!(error instanceof IllegalStateException)||!reason.equals(error.getMessage()))
                throw new AssertionError("wrong rejection",error);
        }
        catch(IllegalStateException error){
            if(!reason.equals(error.getMessage()))throw new AssertionError("wrong rejection",error);
        }
        checks++;
    }
    private static Object allocate(Class<?> type)throws Exception{
        Class<?> unsafe=Class.forName("sun.misc.Unsafe");
        Field field=unsafe.getDeclaredField("theUnsafe");field.setAccessible(true);
        return unsafe.getMethod("allocateInstance",Class.class).invoke(field.get(null),type);
    }
    public static void main(String[] args)throws Exception{
        reject("LEGACY_LITERT_BIND_RETIRED_HCSN_ONLY",()->LiteRt021Service.requireCleanupBinding(false));
        LiteRt021Service.requireCleanupBinding(true);checks++;
        for(int operation:new int[]{LiteRt021Contract.PREPARE,LiteRt021Contract.GENERATE,0,-1,5,Integer.MAX_VALUE})
            reject("LEGACY_LITERT_INFERENCE_RETIRED_HCSN_ONLY",()->LiteRt021Service.requireCleanupOperation(operation));
        for(int operation:new int[]{LiteRt021Contract.CANCEL,LiteRt021Contract.CLOSE}){
            LiteRt021Service.requireCleanupOperation(operation);checks++;
        }
        LiteRt021Service service=(LiteRt021Service)allocate(LiteRt021Service.class);
        Method execute=LiteRt021Service.class.getDeclaredMethod("execute",int.class,String.class,org.json.JSONObject.class);
        execute.setAccessible(true);
        for(int operation:new int[]{LiteRt021Contract.PREPARE,LiteRt021Contract.GENERATE,LiteRt021Contract.CANCEL,0})
            reject("LEGACY_LITERT_INFERENCE_RETIRED_HCSN_ONLY",()->execute.invoke(service,operation,null,null));
        LocalModelEngine engine=(LocalModelEngine)allocate(LocalModelEngine.class);
        for(int context:new int[]{2048,4096,8192,-1})
            reject("LEGACY_MODEL_ONLY_SERVICE_RETIRED_HCSN_ONLY",()->engine.reserveModelOnlyService("0123456789abcdef0123456789abcdef",context));
        LocalModelReceiveProvider provider=(LocalModelReceiveProvider)allocate(LocalModelReceiveProvider.class);
        Method begin=LocalModelReceiveProvider.class.getDeclaredMethod("begin",String.class,int.class,LocalModelImportAsset.class);
        begin.setAccessible(true);
        for(String token:new String[]{null,"0123456789abcdef0123456789abcdef","old-receiver-token"})
            reject("LEGACY_MODEL_IMPORT_RETIRED_HCSN_ONLY",()->begin.invoke(provider,token,2000,null));
        System.out.println("{\"pass\":true,\"checks\":"+checks+",\"scope\":\"actual_production_rejection_methods_host_JVM_no_Android_Binder_UI_or_model_execution\"}");
    }
}
