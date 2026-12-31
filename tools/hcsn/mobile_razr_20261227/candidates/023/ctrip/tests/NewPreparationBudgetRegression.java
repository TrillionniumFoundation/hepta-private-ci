package org.trillionnium.hepta.background;
import java.nio.file.*;
import java.nio.charset.StandardCharsets;
import java.lang.reflect.*;
import java.util.*;
import org.json.JSONObject;

/** Actual production classes; synthetic clocks and immutable saved-byte fixtures only. */
public final class NewPreparationBudgetRegression {
 static final List<String> checks=new ArrayList<String>();
 interface Attempt {void run()throws Exception;}
 static void yes(boolean ok,String name){if(!ok)throw new AssertionError(name);checks.add(name);}
 static void no(String name,Attempt a)throws Exception{
  try{a.run();}catch(BrokerProtocol.Refusal|IllegalStateException|IllegalArgumentException e){checks.add(name);return;}catch(java.io.IOException e){checks.add(name);return;}
  throw new AssertionError(name);
 }
 static Object invoke(Method m,Object target,Object...args)throws Exception{
  try{return m.invoke(target,args);}catch(InvocationTargetException x){
   Throwable t=x.getCause();if(t instanceof Exception)throw (Exception)t;if(t instanceof Error)throw (Error)t;throw x;
  }
 }
 static long client(String name,Class<?>[] types,Object...args)throws Exception{
  Method m=Class.forName("org.trillionnium.hepta.local.GeneralAppPrepareRequestBudget").getDeclaredMethod(name,types);
  m.setAccessible(true);return ((Long)invoke(m,null,args)).longValue();
 }
 static JSONObject copy(JSONObject x)throws Exception{return new JSONObject(x.toString());}
 static JSONObject wire(GeneralAppContract.Lease l,JSONObject start,String op,long deadline,long outer,boolean runtime)throws Exception{
  JSONObject v=PrepareBrokerBudgetRegression.fields(l,start,op,deadline,outer);
  if(!runtime)v.remove("controller_runtime_handoff");return v;
 }
 static BrokerProtocol.Request parse(JSONObject v)throws Exception{return PrepareBrokerBudgetRegression.parse(v);}
 static void legacy(JSONObject s,JSONObject e)throws Exception{
  s.put("schema","hepta.general-app-permission-start.v1");e.put("schema","hepta.general-app-permission-terminal.v1");
  for(String k:new String[]{"controller_runtime_handoff","start_attempt_id","start_attempt_request_sha256","runtime_handoff_observed","root_handoff_is_pending","serialized_evidence_is_authority","runtime_handoff_initial","runtime_handoff_latest"}){
   s.remove(k);e.remove(k);
  }
 }
 static Object allocate(Class<?> c)throws Exception{
  Class<?> u=Class.forName("sun.misc.Unsafe");Field f=u.getDeclaredField("theUnsafe");f.setAccessible(true);
  return u.getMethod("allocateInstance",Class.class).invoke(f.get(null),c);
 }
 static void set(Object o,String name,Object value)throws Exception{
  Class<?> c=o.getClass();for(;;){try{Field f=c.getDeclaredField(name);f.setAccessible(true);f.set(o,value);return;}catch(NoSuchFieldException e){c=c.getSuperclass();if(c==null)throw e;}}
 }
 public static void main(String[] args)throws Exception{
  GeneralAppContract.Lease l=new GeneralAppContract.Lease(Files.readAllBytes(Paths.get(args[0])),10481);
  JSONObject start=new JSONObject(new String(Files.readAllBytes(Paths.get(args[1])),StandardCharsets.UTF_8));
  JSONObject end=new JSONObject(new String(Files.readAllBytes(Paths.get(args[2])),StandardCharsets.UTF_8));
  long observed=Long.parseLong(args[3]),began=start.getLong("started_elapsed_ms"),now=began+3500,outer=began+30000;
  String pkg="ctrip.android.view";
  yes(GeneralAppPreparationEnvelopeBudget.maximumPreparationMillis(pkg,true)==30000,"new runtime envelope");
  yes(GeneralAppPreparationEnvelopeBudget.maximumPreparationMillis(pkg,false)==21500,"legacy envelope retained");
  for(String other:new String[]{"com.jingdong.app.mall","com.philkes.notallyx","CTRIP.ANDROID.VIEW","ctrip.android.view.other","",null}){
   yes(GeneralAppPreparationEnvelopeBudget.maximumPreparationMillis(other,true)==21500,"foreign package envelope "+other);
   yes(client("firstRequestCeilingMillis",new Class[]{String.class,int.class,boolean.class},other,10,true)==9500,"foreign caller cap "+other);
  }
  for(int user:new int[]{-1,0,1,11,Integer.MAX_VALUE})
   yes(client("firstRequestCeilingMillis",new Class[]{String.class,int.class,boolean.class},pkg,user,true)==9500,"foreign user cap "+user);
  yes(client("firstRequestCeilingMillis",new Class[]{String.class,int.class},pkg,10)==12000,"old caller API retained");
  yes(client("firstRequestCeilingMillis",new Class[]{String.class,int.class,boolean.class},pkg,10,false)==12000,"legacy caller retained");
  yes(client("firstRequestCeilingMillis",new Class[]{String.class,int.class,boolean.class},pkg,10,true)==18000,"new runtime caller");
  yes(client("socketCeilingMillis",new Class[]{String.class,String.class,int.class,boolean.class},"prepare",pkg,10,true)==18500,"new socket ceiling");
  for(String op:new String[]{"prepare_state","prepare_done","permission_window","Prepare","",null})
   yes(client("socketCeilingMillis",new Class[]{String.class,String.class,int.class,boolean.class},op,pkg,10,true)==10000,"other socket remains "+op);
  Class<?>[] capTypes={String.class,int.class,long.class,long.class,long.class,boolean.class};
  for(long remaining:new long[]{6001,6500,12000,18000,24000,30000}){
   long cap=client("prepareCapMillis",capTypes,pkg,10,now,now+remaining,now+40000,true);
   yes(cap==Math.min(18000,remaining-6000),"exact new allocation "+remaining);
   yes(now+remaining-(now+cap)>=6000,"original followup reserve "+remaining);
  }
  for(long remaining:new long[]{-1,0,1,5999,6000}){
   final long rem=remaining;
   no("insufficient original remainder "+remaining,()->client("prepareCapMillis",capTypes,pkg,10,now,now+rem,now+40000,true));
  }
  no("negative client clock",()->client("prepareCapMillis",capTypes,pkg,10,-1L,30000L,50000L,true));
  long near=Long.MAX_VALUE-30000;
  yes(client("prepareCapMillis",capTypes,pkg,10,near,Long.MAX_VALUE,Long.MAX_VALUE,true)==18000,"near max arithmetic");
  Class<?> resource=Class.forName("org.trillionnium.hepta.local.GeneralAppResource");
  Object fixture=allocate(resource),selection=allocate(Class.forName("org.trillionnium.hepta.local.GeneralAppPreferences$Selection"));
  set(selection,"target",l.target);set(fixture,"selected",selection);
  Class<?>[] deadlineTypes={long.class,long.class,resource,boolean.class};
  yes(client("preparationDeadlineMillis",deadlineTypes,now,now+50000,fixture,true)==now+30000,"actual new constructor helper");
  yes(client("preparationDeadlineMillis",deadlineTypes,now,now+25000,fixture,true)==now+25000,"existing work expiry clamps");
  yes(client("preparationDeadlineMillis",deadlineTypes,now,now+50000,fixture,false)==now+21500,"legacy constructor helper");
  no("expired work refuses",()->client("preparationDeadlineMillis",deadlineTypes,now,now,fixture,true));
  no("new envelope overflow refuses",()->client("preparationDeadlineMillis",deadlineTypes,Long.MAX_VALUE-29999,Long.MAX_VALUE,fixture,true));
  BrokerProtocol.Config config=PrepareBrokerBudgetRegression.config(l,true,true,true);
  BrokerProtocol.Request r=parse(wire(l,start,"prepare",now+18000,outer,true));
  r.authenticate(config,l.ownerUid);checks.add("actual runtime request authenticates");
  no("generic request cap remains ten seconds",()->r.checkDeadline(now,l.expires));
  GeneralAppLaunchBudget.BrokerState held=PrepareBrokerBudgetRegression.state(config);
  held.accept(r,l.ownerUid,now,false,false);checks.add("first authenticated runtime request admits eighteen seconds");
  held.check(r,now+1,l.expires);held.check(r,r.deadline-1,l.expires);checks.add("same live request valid through original deadline minus one");
  no("exact original request deadline refuses",()->held.check(r,r.deadline,l.expires));
  no("late original request refuses",()->held.check(r,r.deadline+1,l.expires));
  no("request clock retreat refuses",()->held.check(r,now-1,l.expires));
  no("lease change refuses",()->held.check(r,now+1,l.expires+1));
  BrokerProtocol.Request copied=BrokerProtocol.Request.parse(r.bytes.clone());
  no("serialized copy is not original live request",()->held.check(copied,now+1,l.expires));
  BrokerProtocol.Request second=parse(wire(l,start,"prepare",now+18000,outer,true));
  no("second eighteen second request refuses",()->held.accept(second,l.ownerUid,now,false,false));
  no("wrong peer refuses",()->PrepareBrokerBudgetRegression.state(config).accept(r,l.ownerUid+1,now,false,false));
  no("launch already attempted refuses first extension",()->PrepareBrokerBudgetRegression.state(config).accept(r,l.ownerUid,now,true,false));
  no("already owned refuses first extension",()->PrepareBrokerBudgetRegression.state(config).accept(r,l.ownerUid,now,false,true));
  byte saved=r.bytes[r.bytes.length-1];r.bytes[r.bytes.length-1]^=1;
  no("mutated original wire refuses",()->held.check(r,now+1,l.expires));r.bytes[r.bytes.length-1]=saved;
  Field deadline=BrokerProtocol.Request.class.getDeclaredField("deadline");deadline.setAccessible(true);
  deadline.setLong(r,r.deadline+1);no("mutated request deadline refuses",()->held.check(r,now+1,l.expires));deadline.setLong(r,now+18000);
  for(long span:new long[]{1,6000,10000,10001,12000,12001,17999,18000}){
   BrokerProtocol.Request q=parse(wire(l,start,"prepare",now+span,outer,true));
   PrepareBrokerBudgetRegression.state(config).accept(q,l.ownerUid,now,false,false);
   checks.add("new first request bounded span "+span);
  }
  BrokerProtocol.Request over=parse(wire(l,start,"prepare",now+18001,outer,true));
  no("eighteen seconds plus one refuses",()->PrepareBrokerBudgetRegression.state(config).accept(over,l.ownerUid,now,false,false));
  BrokerProtocol.Request genericOver=parse(wire(l,start,"prepare",now+20001,outer,true));
  no("original generic twenty second bound retained",()->PrepareBrokerBudgetRegression.state(config).accept(genericOver,l.ownerUid,now,false,false));
  long reserveNow=outer-24000;
  BrokerProtocol.Request reserve=parse(wire(l,start,"prepare",outer-5999,outer,true));
  no("original six second reserve refuses short remainder",()->PrepareBrokerBudgetRegression.state(config).accept(reserve,l.ownerUid,reserveNow+1,false,false));
  BrokerProtocol.Request legacyRequest=parse(wire(l,start,"prepare",now+12000,began+21500,false));
  PrepareBrokerBudgetRegression.state(config).accept(legacyRequest,l.ownerUid,now,false,false);checks.add("legacy twelve second first request remains");
  no("legacy twelve second ceiling still exact",()->PrepareBrokerBudgetRegression.state(config).accept(legacyRequest,l.ownerUid,now-1,false,false));
  no("legacy envelope twenty one point five seconds plus one refuses",()->parse(wire(l,start,"prepare",now+12000,began+21501,false)));
  no("new envelope thirty seconds plus one refuses",()->parse(wire(l,start,"prepare",now+18000,began+30001,true)));
  no("request cannot outlive preparation",()->parse(wire(l,start,"prepare",outer+1,outer,true)));
  JSONObject overflow=wire(l,start,"prepare",Long.MAX_VALUE,Long.MAX_VALUE,true);
  overflow.put("preparation_started_elapsed_ms",Long.MAX_VALUE-29999);
  no("parser new envelope overflow refuses",()->parse(overflow));
  for(String op:new String[]{"prepare_state","prepare_done"}){
   BrokerProtocol.Request q=parse(wire(l,start,op,now+10001,outer,true));
   no("followup original ten second ceiling "+op,()->PrepareBrokerBudgetRegression.state(config).accept(q,l.ownerUid,now,false,false));
   BrokerProtocol.Request small=parse(wire(l,start,op,now+7000,outer,true));
   PrepareBrokerBudgetRegression.state(config).accept(small,l.ownerUid,now,false,false);checks.add("original seven second followup "+op);
  }
  yes(!GeneralAppPrepareBrokerBudget.eligible(r,PrepareBrokerBudgetRegression.config(l,false,true,true)),"non general domain remains excluded");
  yes(!GeneralAppPrepareBrokerBudget.eligible(r,PrepareBrokerBudgetRegression.config(l,true,false,true)),"unscoped domain remains excluded");
  yes(!GeneralAppPrepareBrokerBudget.eligible(r,PrepareBrokerBudgetRegression.config(l,true,true,false)),"missing target remains excluded");
  yes(!GeneralAppPrepareBrokerBudget.eligible(null,config),"null request remains excluded");
  yes(!GeneralAppPrepareBrokerBudget.eligible(r,null),"null config remains excluded");
  GeneralAppCompletedRecovery.requirePermission(start,end,l,observed);checks.add("actual saved prehandoff failure remains valid cleanup fixture");
  JSONObject freshStart=copy(start),freshEnd=copy(end);
  freshStart.put("deadline_elapsed_ms",outer);freshEnd.put("deadline_elapsed_ms",outer);
  GeneralAppCompletedRecovery.requirePermission(freshStart,freshEnd,l,observed);checks.add("new exact thirty second failed preparation accepted only as cleanup evidence");
  JSONObject tooLongStart=copy(freshStart),tooLongEnd=copy(freshEnd);
  tooLongStart.put("deadline_elapsed_ms",outer+1);tooLongEnd.put("deadline_elapsed_ms",outer+1);
  no("recovery new maximum plus one refuses",()->GeneralAppCompletedRecovery.requirePermission(tooLongStart,tooLongEnd,l,observed));
  JSONObject mismatch=copy(freshEnd);mismatch.put("deadline_elapsed_ms",outer-1);
  no("recovery paired deadline mismatch refuses",()->GeneralAppCompletedRecovery.requirePermission(freshStart,mismatch,l,observed));
  yes(GeneralAppPreparationEnvelopeBudget.recoveryMaximumMillis(l.target,true)==30000,"owned runtime recovery uses new maximum");
  yes(GeneralAppPreparationEnvelopeBudget.recoveryMaximumMillis(l.target,false)==21500,"legacy recovery keeps original maximum");
  yes(GeneralAppPreparationEnvelopeBudget.recoveryMaximumMillis(null,true)==21500,"missing recovery target never extends");
  int originalUser=l.target.profile.userId;set(l.target.profile,"userId",0);
  yes(GeneralAppPreparationEnvelopeBudget.recoveryMaximumMillis(l.target,true)==21500,"foreign user recovery keeps original maximum");
  yes(client("preparationDeadlineMillis",deadlineTypes,now,now+50000,fixture,true)==now+21500,"foreign user constructor keeps original maximum");
  set(l.target.profile,"userId",originalUser);
  Method window=Class.forName("org.trillionnium.hepta.local.GeneralAppResource").getDeclaredMethod("requireWindowReadReturn",long.class,long.class);window.setAccessible(true);
  no("original observed late response still rejected",()->invoke(window,null,803398938L,803398886L));
  long firstEntry=803387236L,newPreparation=803383386L+30000L;
  long newFirstDeadline=firstEntry+client("prepareCapMillis",capTypes,pkg,10,firstEntry,newPreparation,l.expires,true);
  yes(newFirstDeadline-803398857L>=4000L,"new distinct preparation retains full four second monitor budget at recorded census entry");
  System.out.println(new JSONObject().put("pass",true).put("checks",checks.size()).put("results",checks)
    .put("actual_class_source",GeneralAppLaunchBudget.BrokerState.class.getProtectionDomain().getCodeSource().getLocation().toString())
    .put("phone_operations",0).put("socket_calls",0).put("synthetic_clock_and_record_fields",true)
    .put("original_phone_failure_rewritten",false).put("business_success",false));
 }
}
