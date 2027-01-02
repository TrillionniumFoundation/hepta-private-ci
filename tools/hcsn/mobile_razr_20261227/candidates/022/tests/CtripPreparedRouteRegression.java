package org.trillionnium.hepta.local;
import java.lang.reflect.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;
import org.json.*;
import org.trillionnium.hepta.background.*;
import org.trillionnium.hepta.hcsn.HcsnModel;

/** HOST-only production pure methods and explicit live-reference fixtures.
 * Original phone JSON is evidence, never reconstructed input authority. */
public final class CtripPreparedRouteRegression {
 static final JSONArray checks=new JSONArray();
 static final Object unsafe;static final Method allocate;
 static final String MID="11111111222233334444555555555555";
 static JSONObject source,prepared,routing,result;static long deadline,now;
 static{try{Class<?> c=Class.forName("sun.misc.Unsafe");Field f=c.getDeclaredField("theUnsafe");f.setAccessible(true);
  unsafe=f.get(null);allocate=c.getMethod("allocateInstance",Class.class);
 }catch(Exception e){throw new ExceptionInInitializerError(e);}}
 interface Work{void run()throws Exception;}
 static Object alloc(Class<?> c)throws Exception{return allocate.invoke(unsafe,c);}
 static Field field(Class<?> c,String n)throws Exception{
  for(;c!=null;c=c.getSuperclass())try{Field f=c.getDeclaredField(n);f.setAccessible(true);return f;}catch(NoSuchFieldException e){}
  throw new NoSuchFieldException(n);
 }
 static void set(Object o,String n,Object v)throws Exception{field(o.getClass(),n).set(o,v);}
 static Object get(Object o,String n)throws Exception{return field(o.getClass(),n).get(o);}
 static Object invoke(Object o,String n,Class<?>[] types,Object...args)throws Exception{
  Method m=o.getClass().getDeclaredMethod(n,types);m.setAccessible(true);
  try{return m.invoke(o,args);}catch(InvocationTargetException e){Throwable t=e.getCause();if(t instanceof Exception)throw(Exception)t;throw(Error)t;}
 }
 static void ok(String n,boolean pass)throws Exception{checks.put(new JSONObject().put("name",n).put("pass",pass));if(!pass)throw new AssertionError(n);}
 static void deny(String name,String code,Work w)throws Exception{
  Throwable t=null;try{w.run();}catch(Throwable e){t=e;}
  ok(name,t!=null&&t.getMessage()!=null&&t.getMessage().contains(code));
 }
 static JSONObject read(Path p,String h)throws Exception{
  byte[] b=Files.readAllBytes(p);if(!MobiMindContract.sha(b).equals(h))throw new AssertionError("original SHA "+p);
  return new JSONObject(new String(b,StandardCharsets.UTF_8));
 }
 static GeneralAppHcsnFlightPreparedInput.Lease lease(Object o,Object s,Object b,Object a)throws Exception{
  JSONObject after=prepared.getJSONObject("window_after"),before=prepared.getJSONObject("window_before");
  return new GeneralAppHcsnFlightPreparedInput.Lease(o,s,b,a,797578644L,deadline,prepared.getLong("finished_elapsed_ms"),
    798114990L,798144990L,after.getLong("observed_elapsed_ms"),after.getLong("expires_elapsed_ms"),before.getLong("expires_elapsed_ms"));
 }
 static void originalFailure()throws Exception{
  JSONArray events=routing.getJSONObject("hcsn_policy").getJSONArray("events");
  long numerical=-1;int selects=0;
  for(int i=0;i<events.length();i++){JSONObject e=events.getJSONObject(i);
   if(source.getString("observation_id").equals(e.optString("observation_id"))&&e.optBoolean("selected")){
    numerical=e.getLong("original_deadline_elapsed_ms");selects++;
   }
  }
  ok("one original routed selected branch",selects==1);
  ok("original 1500ms selection bound",numerical==797579883L&&numerical==source.getLong("finished_elapsed_ms")+1500);
  ok("actual full preparation ends 4644ms after selection",prepared.getLong("finished_elapsed_ms")-numerical==4644);
  ok("original task failed at private origin guard","HCSN_SEARCH_LIVE_PRIVATE_ROUTING_ORIGIN_REQUIRED".equals(routing.getString("error")));
  ok("original failure was before verified input",routing.getJSONObject("hcsn_policy").getInt("independently_verified_inputs")==0);
  ok("actual four numerical forwards are not successful input",routing.getJSONObject("hcsn_policy").getInt("actual_gpu_forward_calls")==4
    &&routing.getJSONObject("hcsn_policy").getInt("phase_decisions")==2&&!routing.getBoolean("route_form_verified"));
  ok("routing lease had not expired",prepared.getLong("finished_elapsed_ms")<routing.getLong("routing_deadline_elapsed_ms"));
  ok("old and prepared graph hashes are equal",source.getString("graph_sha256").equals(prepared.getString("graph_sha256")));
  ok("same original owned window/task",source.getInt("window_id")==prepared.getInt("window_id")
    &&source.getInt("task_id_android")==prepared.getInt("task_id_android")&&prepared.getInt("display_id")==1015);
  deadline=GeneralAppObservation.actionPreparationDeadline(797578644L,source.getLong("started_elapsed_ms"),798114990L,798144990L);
  ok("original actual action budget remains 16000ms",deadline==797594644L);
  ok("work ceiling retained",GeneralAppObservation.actionPreparationDeadline(1000,1000,3000,10000)==3000);
  ok("lease ceiling retained",GeneralAppObservation.actionPreparationDeadline(1000,1000,10000,3000)==3000);
  deny("cannot start with less than original preparation reserve","PREPARATION_BUDGET",
    ()->GeneralAppObservation.actionPreparationDeadline(1000,1000,2499,10000));
  deny("old planning frame still rejected","PREPARATION_CLOCK_OR_FRAME",
    ()->GeneralAppObservation.actionPreparationDeadline(91000,1000,200000,200000));
  now=prepared.getLong("finished_elapsed_ms")+100;
  ok("a new prepared-frame selection still has exactly 1500ms",prepared.getLong("finished_elapsed_ms")+1500==797586027L);
  ok("the old selected branch remains expired at new selection time",now>=numerical);
 }
 static void custody()throws Exception{
  Object o=new Object(),s=new Object(),b=new Object(),a=new Object(),action=new Object();
  GeneralAppHcsnFlightPreparedInput.Lease p=lease(o,s,b,a);
  long expected=Math.min(deadline,Math.min(prepared.getJSONObject("window_before").getLong("expires_elapsed_ms"),
    prepared.getJSONObject("window_after").getLong("expires_elapsed_ms")));
  ok("retains original preparation and both proof ceilings",p.inputDeadline==expected&&p.deadline==deadline);
  p.prepared(o,s,b,a,now);p.select(o,s,b,a,action,MID,now);
  ok("a later caller window cannot renew proof/preparation",p.bound(o,s,b,a,action,MID,now,now+16000)==expected);
  ok("an earlier input ceiling is honored",p.bound(o,s,b,a,action,MID,now,now+100)==now+100);
  deny("selection cannot be reused","PREPARATION_ALREADY_SELECTED",()->p.select(o,s,b,a,action,MID,now));
  deny("copy source is not a live source","SAME_LIVE_PREPARATION",()->p.bound(o,new Object(),b,a,action,MID,now,deadline));
  deny("foreign Request","SAME_LIVE_PREPARATION",()->p.bound(new Object(),s,b,a,action,MID,now,deadline));
  deny("serialized before proof cannot replace original","SAME_LIVE_PREPARATION",()->p.bound(o,s,new Object(),a,action,MID,now,deadline));
  deny("serialized after proof cannot replace original","SAME_LIVE_PREPARATION",()->p.bound(o,s,b,new Object(),action,MID,now,deadline));
  deny("copied ActionDecision","CURRENT_TYPED_SELECTION_IDENTITY",()->p.bound(o,s,b,a,new Object(),MID,now,deadline));
  deny("foreign model round","CURRENT_TYPED_SELECTION_IDENTITY",()->p.bound(o,s,b,a,action,"22222222333344445555666666666666",now,deadline));
  deny("proof exact expiry","ORIGINAL_PREPARATION_EXPIRED",()->p.bound(o,s,b,a,action,MID,p.inputDeadline,deadline));
  deny("clock rollback","ORIGINAL_PREPARATION_EXPIRED",()->p.bound(o,s,b,a,action,MID,p.proofObserved-1,deadline));
  Throwable[] fail={null};Thread thread=new Thread(()->{try{p.consume(o,s,b,a,action,MID,now,p.inputDeadline);}catch(Throwable e){fail[0]=e;}});
  thread.start();thread.join();ok("foreign thread cannot consume",fail[0] instanceof IllegalStateException);
  p.consume(o,s,b,a,action,MID,now,p.inputDeadline);p.readCurrent(o,s,b,a,action,MID,now+1);
  deny("a second complete AX read cannot consume again","ONE_PREPARED_AX_READ",()->p.consume(o,s,b,a,action,MID,now+1,p.inputDeadline));
  deny("consumed preparation cannot restart","PREPARATION_BEFORE_CONSUMPTION",()->p.bound(o,s,b,a,action,MID,now+1,deadline));
  p.retire();deny("retired output cannot be used","SAME_LIVE_PREPARATION",()->p.readCurrent(o,s,b,a,action,MID,now+2));
  deny("same proof object cannot form a bracket","LIVE_PREPARATION_IDENTITIES",()->lease(o,s,a,a));
  deny("17000ms budget forbidden","ORIGINAL_PREPARATION_CLOCK",()->new GeneralAppHcsnFlightPreparedInput.Lease(o,s,b,a,0,17000,8000,100000,100000,5000,15000,14000));
  deny("task bound cannot grow","ORIGINAL_PREPARATION_CLOCK",()->new GeneralAppHcsnFlightPreparedInput.Lease(o,s,b,a,0,16000,8000,15999,100000,5000,15000,14000));
  deny("lease bound cannot grow","ORIGINAL_PREPARATION_CLOCK",()->new GeneralAppHcsnFlightPreparedInput.Lease(o,s,b,a,0,16000,8000,100000,15999,5000,15000,14000));
  deny("expired earlier proof rejected","ORIGINAL_PROOF_ALREADY_EXPIRED",()->new GeneralAppHcsnFlightPreparedInput.Lease(o,s,b,a,0,16000,8000,100000,100000,5000,15000,8000));
  GeneralAppHcsnFlightPreparedInput.Lease q=new GeneralAppHcsnFlightPreparedInput.Lease(o,s,b,a,0,9000,8000,100000,100000,5000,15000,14000);
  q.select(o,s,b,a,action,MID,8100);
  deny("original shorter recovery scope cannot restart","ORIGINAL_PREPARATION_EXPIRED",()->q.consume(o,s,b,a,action,MID,9000,15000));
 }
 static GeneralAppHcsnFlightRoute.Plan plan(JSONObject evidence,String role,String phase,String label,String field,String literal)throws Exception{
  JSONObject node=null;JSONArray nodes=evidence.getJSONArray("nodes");
  for(int i=0;i<nodes.length();i++)if("n19".equals(nodes.getJSONObject(i).getString("id")))node=nodes.getJSONObject(i);
  Constructor<?> c=GeneralAppHcsnFlightRoute.Plan.class.getDeclaredConstructor(GeneralAppHcsnFlightRoute.Role.class,String.class,String.class,String.class,JSONObject.class,String.class,JSONObject.class);c.setAccessible(true);
  return (GeneralAppHcsnFlightRoute.Plan)c.newInstance(GeneralAppHcsnFlightRoute.Role.valueOf(role),phase,field,literal,node,label,evidence);
 }
 static void roles()throws Exception{
  GeneralAppHcsnFlightRoute.Plan a=plan(source,"PRE_FORM","flight_home","机票","",""),b=plan(prepared,"PRE_FORM","flight_home","机票","","");
  ok("same finite role from a new original complete frame",GeneralAppHcsnFlightPreparedInput.sameRole(a,b));
  ok("same Plan object rejected",!GeneralAppHcsnFlightPreparedInput.sameRole(a,a));
  ok("null route rejected",!GeneralAppHcsnFlightPreparedInput.sameRole(a,null));
  ok("changed role rejected",!GeneralAppHcsnFlightPreparedInput.sameRole(a,plan(prepared,"OPEN_CITY","flight_home","机票","","")));
  ok("changed finite phase rejected",!GeneralAppHcsnFlightPreparedInput.sameRole(a,plan(prepared,"PRE_FORM","dismiss_ad","机票","","")));
  ok("changed label rejected",!GeneralAppHcsnFlightPreparedInput.sameRole(a,plan(prepared,"PRE_FORM","flight_home","其他","","")));
  ok("changed owner field rejected",!GeneralAppHcsnFlightPreparedInput.sameRole(a,plan(prepared,"PRE_FORM","flight_home","机票","to","")));
  ok("changed owner literal rejected",!GeneralAppHcsnFlightPreparedInput.sameRole(a,plan(prepared,"PRE_FORM","flight_home","机票","","异地")));
  ok("same observation may not be relabeled fresh",!GeneralAppHcsnFlightPreparedInput.sameRole(a,plan(source,"PRE_FORM","flight_home","机票","","")));
  ok("FORM_READY cannot authorize input",!GeneralAppHcsnFlightPreparedInput.sameRole(plan(source,"FORM_READY","form","机票","",""),plan(prepared,"FORM_READY","form","机票","","")));
 }
 static final class Fixture {
  final GeneralAppSession.Run run=(GeneralAppSession.Run)alloc(GeneralAppSession.Run.class);
  final GeneralAppHcsnSearchProposal.Request request=(GeneralAppHcsnSearchProposal.Request)alloc(GeneralAppHcsnSearchProposal.Request.class);
  final GeneralAppHcsnFlightPreparedInput preparation=(GeneralAppHcsnFlightPreparedInput)alloc(GeneralAppHcsnFlightPreparedInput.class);
  final GeneralAppObservation view=(GeneralAppObservation)alloc(GeneralAppObservation.class),anchor=(GeneralAppObservation)alloc(GeneralAppObservation.class);
  final GeneralAppSession.DispatchGate gate=new GeneralAppSession.DispatchGate();
  final Class<?> routedClass=Class.forName("org.trillionnium.hepta.local.GeneralAppHcsnSearchProposal$Routed");
  final Object routed=alloc(routedClass);
  final GeneralAppHcsnFlightRoute.Plan p=plan(prepared,"PRE_FORM","flight_home","机票","","");
  Fixture()throws Exception{
   set(request,"run",run);set(request,"thread",Thread.currentThread());set(request,"routedPreparation",preparation);
   set(request,"routedPending",routed);set(request,"routedDispatchInFlight",true);
   set(request,"phaseDecisions",2);set(request,"forwardCalls",4);set(request,"routedInputs",1);
   float[] state=HcsnModel.initialState();set(request,"state",state);
   set(run,"modelRounds",2);set(run,"consumedAttempts",new HashSet<String>());
   set(routed,"source",view);set(routed,"plan",p);
   set(preparation,"request",request);set(preparation,"source",view);set(preparation,"anchor",anchor);set(preparation,"plan",p);
   set(preparation,"boundary",gate.unclaimedBoundary());set(preparation,"stateSha",HcsnModel.floatHash(state));
   set(preparation,"decisions",1);set(preparation,"forwards",2);set(preparation,"modelRounds",1);
  }
  boolean current()throws Exception{return (Boolean)invoke(request,"preparedRoutedProgressCurrent",new Class<?>[]{routedClass},routed);}
 }
 static void progress()throws Exception{
  ok("actual Request prepared progress accepts unchanged live prefix",new Fixture().current());
  String[] names={"actions","modelRounds"};for(String n:names){Fixture f=new Fixture();set(f.run,n,((Number)get(f.run,n)).intValue()+1);ok("changed run "+n+" rejected",!f.current());}
  for(String n:new String[]{"verifiedInputs","phaseDecisions","forwardCalls","routedInputs"}){
   Fixture f=new Fixture();set(f.request,n,((Number)get(f.request,n)).intValue()+1);ok("changed request "+n+" rejected",!f.current());
  }
  Fixture consumed=new Fixture();((Set<String>)get(consumed.run,"consumedAttempts")).add("consumed");ok("consumed attempt prefix rejected",!consumed.current());
  Fixture changed=new Fixture();((float[])get(changed.request,"state"))[0]=.125f;ok("changed recurrent parent rejected",!changed.current());
  Fixture cancelled=new Fixture();set(cancelled.request,"cancelled",true);ok("cancelled request rejected",!cancelled.current());
  Fixture stopped=new Fixture();set(stopped.request,"routedDispatchInFlight",false);ok("dispatch not in flight rejected",!stopped.current());
  Fixture returned=new Fixture();set(returned.request,"routedReceipt",new JSONObject());ok("old returned receipt rejected",!returned.current());
  Fixture pending=new Fixture();set(pending.request,"routedPending",alloc(pending.routedClass));ok("foreign selected record rejected",!pending.current());
  Fixture sourceCopy=new Fixture();set(sourceCopy.routed,"source",alloc(GeneralAppObservation.class));ok("same contents cannot replace selected live source",!sourceCopy.current());
  Fixture planCopy=new Fixture();set(planCopy.routed,"plan",plan(prepared,"PRE_FORM","flight_home","机票","",""));ok("same Plan data cannot replace selected live Plan",!planCopy.current());
  Fixture ownerCopy=new Fixture();set(ownerCopy.preparation,"request",alloc(GeneralAppHcsnSearchProposal.Request.class));ok("foreign prepared Request rejected",!ownerCopy.current());
  Fixture anchorAlias=new Fixture();set(anchorAlias.preparation,"anchor",anchorAlias.view);ok("anchor/source alias rejected",!anchorAlias.current());
  Fixture thread=new Fixture();boolean[] result={true};Thread t=new Thread(()->{try{result[0]=thread.current();}catch(Exception e){throw new RuntimeException(e);}});t.start();t.join();
  ok("wrong thread rejected by actual progress",!result[0]);
  Fixture claim=new Fixture();GeneralAppSession.DispatchClaim q=claim.gate.claim("11111111-2222-4333-8444-555555555555");
  ok("claimed gate invalidates prepared prefix",!claim.current());int[] calls={0};
  ok("original gate invokes once",q.invoke(()->{calls[0]++;return true;})&&calls[0]==1);
  deny("original gate cannot replay", "already consumed",()->q.invoke(()->{calls[0]++;return true;}));
  ok("no callback from denied replay",calls[0]==1);
 }
 public static void main(String[] args)throws Exception{
  if(args.length!=2)throw new IllegalArgumentException("actual JAR / pinned originals directory");
  Path jar=Paths.get(args[0]).toRealPath(),raw=Paths.get(args[1]).toRealPath();
  for(Class<?> c:new Class<?>[]{GeneralAppHcsnFlightPreparedInput.class,GeneralAppHcsnSearchProposal.class,
    GeneralAppObservation.class,GeneralAppHcsnFlightRoute.class,GeneralAppSession.DispatchGate.class}){
   ok("actual class source "+c.getSimpleName(),Paths.get(c.getProtectionDomain().getCodeSource().getLocation().toURI()).toRealPath().equals(jar));
  }
  source=read(raw.resolve("020.json"),"a85b816594860fc843d69b25f9a345b7ebb654e33d70bb5cf1b3c20fbbdd7e18");
  prepared=read(raw.resolve("019.json"),"bf0e50e02ea0537947e55bd50fec5f899c674b74ad3f7a6392780c10a74d6826");
  routing=read(raw.resolve("016.json"),"ca5dd20a9f6c52d65118c933710bfe32a376747067c0232cd5c9e040c9cbab65");
  originalFailure();custody();roles();progress();
  System.out.println(new JSONObject().put("schema","hepta.ctrip021.prepared-route.host-regression.v1")
    .put("pass",true).put("check_count",checks.length()).put("checks",checks).put("production_class_source","file:"+jar)
    .put("phone_calls",0).put("model_calls",0).put("full_android_capture_executed",false)
    .put("live_identity_tokens","explicit HOST fixtures; original JSON supplies clock/state evidence only")
    .put("original_failure_preserved",true).put("device_acceptance","NOT_RUN"));
 }
}
