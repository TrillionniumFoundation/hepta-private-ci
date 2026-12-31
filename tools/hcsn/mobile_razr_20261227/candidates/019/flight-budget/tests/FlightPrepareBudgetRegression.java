package org.trillionnium.hepta.local;

import java.lang.reflect.*;
import java.net.SocketTimeoutException;
import java.util.*;
import org.json.JSONObject;
import org.trillionnium.hepta.background.GeneralAppPermissionRequest;

/** Actual final-JAR helper, transport deadline and response-deadline checks. */
public final class FlightPrepareBudgetRegression {
    static final List<String> checks=new ArrayList<String>();
    interface Attempt {void run() throws Exception;}
    static void need(boolean b,String s){if(!b)throw new AssertionError(s);checks.add(s);}
    static Object call(Method m,Object... a)throws Exception{
        try{return m.invoke(null,a);}catch(InvocationTargetException e){Throwable t=e.getCause();if(t instanceof Exception)throw (Exception)t;if(t instanceof Error)throw (Error)t;throw e;}
    }
    static void reject(String s,Attempt a)throws Exception{
        boolean rejected=false;try{a.run();}catch(IllegalStateException|java.io.IOException e){rejected=true;}
        need(rejected,s);
    }
    static Map<String,Object> request(long started,long outer,long deadline){
        Map<String,Object> m=new LinkedHashMap<String,Object>();
        m.put("version",7L);m.put("op","prepare_state");
        m.put("request_id","10000000-0000-4000-8000-000000000001");
        m.put("generation","10000000-0000-4000-8000-000000000002");
        m.put("preparation_id","10000000-0000-4000-8000-000000000003");
        m.put("package","ctrip.android.view");m.put("owner_task_id","11111111111111111111111111111111");
        String h="1111111111111111111111111111111111111111111111111111111111111111";
        for(String key:new String[]{"target_sha256","display_scope_sha256","owner_sha256","authorization_sha256","owner_goal_sha256"})m.put(key,h);
        m.put("preparation_started_elapsed_ms",started);m.put("preparation_deadline_elapsed_ms",outer);m.put("deadline_elapsed_ms",deadline);return m;
    }
    static void parserReject(Method parse,String name,Map<String,Object> map)throws Exception{
        boolean rejected=false;try{call(parse,map);}catch(Exception e){
            if(!e.getClass().getName().equals("org.trillionnium.hepta.background.BrokerProtocol$Refusal"))throw e;
            need("GENERAL_PERMISSION_DEADLINE".equals(e.getMessage()),name+" exact original refusal");rejected=true;
        }need(rejected,name);
    }
    public static void main(String[] args)throws Exception{
        String p="ctrip.android.view";
        need(GeneralAppPrepareRequestBudget.firstRequestCeilingMillis(p,10)==12000,"new Ctrip first-request ceiling");
        for(String pkg:new String[]{"com.jingdong.app.mall","com.philkes.notallyx","ctrip.android.view.other","CTRIP.ANDROID.VIEW","",null}){
            need(GeneralAppPrepareRequestBudget.firstRequestCeilingMillis(pkg,10)==9500,"other package caller remains 9500: "+pkg);
            need(GeneralAppPrepareRequestBudget.prepareCapMillis(pkg,10,1000,22500,40000)==9500,"other package effective cap remains 9500: "+pkg);
            need(GeneralAppPrepareRequestBudget.socketCeilingMillis("prepare",pkg,10)==10000,"other package socket ceiling remains 10000: "+pkg);
        }
        for(int user:new int[]{-1,0,1,11,Integer.MAX_VALUE}){
            need(GeneralAppPrepareRequestBudget.firstRequestCeilingMillis(p,user)==9500,"other user caller unchanged: "+user);
            need(GeneralAppPrepareRequestBudget.prepareCapMillis(p,user,1000,22500,40000)==9500,"other user effective cap unchanged: "+user);
        }
        for(String op:new String[]{"prepare_state","prepare_done","permission_window","Prepare",null})
            need(GeneralAppPrepareRequestBudget.socketCeilingMillis(op,p,10)==10000,"other operation socket ceiling unchanged: "+op);
        need(GeneralAppPrepareRequestBudget.socketCeilingMillis("prepare",p,10)==12500,"Ctrip new ceiling includes only original 500ms margin");
        long now=100000;
        for(long remaining:new long[]{6001,6500,9000,15000,17900,18000,21500}){
            long outer=now+remaining;long cap=GeneralAppPrepareRequestBudget.prepareCapMillis(p,10,now,outer,outer+5000);
            need(cap==Math.min(12000,remaining-6000),"exact bounded allocation: "+remaining);
            need(cap>0&&cap<=12000&&outer-(now+cap)>=6000,"follow-up reserve retained: "+remaining);
            long leaseCap=GeneralAppPrepareRequestBudget.prepareCapMillis(p,10,now,outer+5000,outer);
            need(leaseCap==cap,"earlier resource expiry binds allocation: "+remaining);
        }
        for(long remaining:new long[]{-1,0,1,5999,6000}){
            final long rem=remaining;reject("insufficient original remainder refuses before request construction: "+remaining,
                ()->GeneralAppPrepareRequestBudget.prepareCapMillis(p,10,now,now+rem,now+50000));
        }
        reject("expired resource refuses new request",()->GeneralAppPrepareRequestBudget.prepareCapMillis(p,10,now,now+21500,now));
        reject("negative clock refuses",()->GeneralAppPrepareRequestBudget.prepareCapMillis(p,10,-1,21500,50000));
        long nearMax=Long.MAX_VALUE-18000;
        need(GeneralAppPrepareRequestBudget.prepareCapMillis(p,10,nearMax,Long.MAX_VALUE,Long.MAX_VALUE)==12000,"allocation does not overflow near Long.MAX_VALUE");
        long observedStart=760711603L,originalDeadline=760721097L,observedFailure=760721124L,outer=760729482L;
        long revisedCap=GeneralAppPrepareRequestBudget.prepareCapMillis(p,10,observedStart,outer,outer+50000L);
        need(observedFailure-originalDeadline==27,"original Flight018 27ms lateness remains recorded failure");
        need(revisedCap==11879&&observedStart+revisedCap==760723482L,"recorded input timings yield a new bounded allocation");
        need(outer-(observedStart+revisedCap)==6000,"recorded allocation preserves 6000ms reserve");
        need(observedFailure<observedStart+revisedCap,"recorded failure timestamp alone fits new allocation; not business success");

        Method remaining=BackgroundSession.class.getDeclaredMethod("remainingActionTimeout",JSONObject.class,int.class,HeptaAccessibilityService.Cancellation.class);
        remaining.setAccessible(true);
        final boolean[] cancelled={false};HeptaAccessibilityService.Cancellation cancellation=()->cancelled[0];
        final JSONObject wire=new JSONObject().put("deadline_elapsed_ms",112000L);
        android.os.SystemClock.value=100000L;
        need(((Integer)call(remaining,wire,12500,cancellation))==12000,"actual unchanged transport uses new request remainder, not hidden 10000ms cap");
        android.os.SystemClock.value=111999L;
        need(((Integer)call(remaining,wire,12500,cancellation))==1,"actual transport remains clamped to last millisecond");
        android.os.SystemClock.value=112000L;
        reject("actual transport rejects original request deadline",()->call(remaining,wire,12500,cancellation));
        android.os.SystemClock.value=100000L;cancelled[0]=true;
        reject("actual transport rejects cancellation",()->call(remaining,wire,12500,cancellation));
        cancelled[0]=false;
        need(((Integer)call(remaining,wire,7000,cancellation))==7000,"actual transport retains smaller follow-up timeout");
        Method returned=GeneralAppResource.class.getDeclaredMethod("requireWindowReadReturn",long.class,long.class);returned.setAccessible(true);
        call(returned,111999L,112000L);checks.add("actual original return guard accepts strictly before deadline");
        reject("actual original return guard rejects exact deadline",()->call(returned,112000L,112000L));
        reject("actual original return guard rejects late response",()->call(returned,112001L,112000L));
        reject("original Flight018 response stays rejected",()->call(returned,observedFailure,originalDeadline));

        Method parse=GeneralAppPermissionRequest.class.getDeclaredMethod("fromFields",Map.class);parse.setAccessible(true);
        GeneralAppPermissionRequest r=(GeneralAppPermissionRequest)call(parse,request(100000,121500,112000));
        need(r.deadline==112000&&r.preparationDeadline==121500,"actual protocol accepts bounded 12000ms wire and preserves 21500ms outer; operation fixture is prepare_state");
        parserReject(parse,"actual protocol rejects extended outer",request(100000,121501,112000));
        parserReject(parse,"actual protocol rejects request past outer",request(100000,121500,121501));
        parserReject(parse,"actual protocol rejects request at preparation start",request(100000,121500,100000));
        JSONObject result=new JSONObject().put("pass",true).put("check_count",checks.size()).put("checks",checks)
            .put("budget_class_source",GeneralAppPrepareRequestBudget.class.getProtectionDomain().getCodeSource().getLocation().toString())
            .put("transport_class_source",BackgroundSession.class.getProtectionDomain().getCodeSource().getLocation().toString())
            .put("resource_class_source",GeneralAppResource.class.getProtectionDomain().getCodeSource().getLocation().toString())
            .put("phone_calls",0).put("socket_calls",0).put("synthetic_clock_and_request_fields",true)
            .put("original_phone_failure_rewritten",false).put("business_success_demonstrated",false);
        System.out.println(result.toString());
    }
}
