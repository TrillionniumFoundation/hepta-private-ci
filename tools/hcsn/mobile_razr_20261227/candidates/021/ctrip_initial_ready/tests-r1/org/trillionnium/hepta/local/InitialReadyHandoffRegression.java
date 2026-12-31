package org.trillionnium.hepta.local;
import java.lang.reflect.*;
import java.nio.file.*;
import java.nio.charset.StandardCharsets;
import java.util.*;
import org.json.JSONObject;
import org.trillionnium.hepta.background.*;
/** Actual candidate helper and patched Work wrappers. Only Android currentness
 * and original I/O are HOST ports. Historical JSON is never current authority. */
public final class InitialReadyHandoffRegression {
 static final List<String> checks=new ArrayList<String>();
 interface Action { void run()throws Exception; }
 static void yes(boolean ok,String name){if(!ok)throw new AssertionError(name);checks.add(name);}
 static Throwable cause(Throwable e){while(e instanceof InvocationTargetException)e=((InvocationTargetException)e).getCause();return e;}
 static void no(String name,String code,Action a)throws Exception{
  try{a.run();}catch(Throwable e){e=cause(e);if(e instanceof AssertionError)throw (AssertionError)e;
   yes(e instanceof Exception&&(code==null||String.valueOf(e.getMessage()).contains(code)),name+" / "+e.getClass().getSimpleName()+": "+e.getMessage());return;}
  throw new AssertionError("accepted "+name);
 }
 static Object blank(Class<?> c)throws Exception{Class<?> u=Class.forName("sun.misc.Unsafe");Field f=u.getDeclaredField("theUnsafe");f.setAccessible(true);return u.getMethod("allocateInstance",Class.class).invoke(f.get(null),c);}
 static Field field(Object o,String n)throws Exception{Field f=o.getClass().getDeclaredField(n);f.setAccessible(true);return f;}
 static void set(Object o,String n,Object v)throws Exception{field(o,n).set(o,v);}
 static Object get(Object o,String n)throws Exception{return field(o,n).get(o);}
 static Object child(Object o,String n)throws Exception{Object v=blank(field(o,n).getType());set(o,n,v);return v;}
 static GeneralAppContract.Lease lease;static JSONObject original,start;static long received,firstDeadline,outer;
 static JSONObject request(String op,String id)throws Exception{
  JSONObject q=new JSONObject().put("version",7).put("op",op).put("request_id",id).put("generation",lease.generation)
    .put("deadline_elapsed_ms",op.equals("prepare")?firstDeadline:outer).put("package",lease.target.packageName)
    .put("target_sha256",lease.target.sha256).put("display_scope_sha256",lease.scope.sha256).put("owner_task_id",lease.task)
    .put("owner_sha256",lease.scope.ownerSha256).put("authorization_sha256",lease.authorizationSha256)
    .put("owner_goal_sha256",start.getString("owner_goal_sha256")).put("preparation_id",start.getString("preparation_id"))
    .put("preparation_started_elapsed_ms",start.getLong("started_elapsed_ms")).put("preparation_deadline_elapsed_ms",outer)
    .put("controller_runtime_handoff",GeneralAppPermissionRequest.RUNTIME_HANDOFF);
  if(op.equals("prepare"))q.put("controller_ui_locator",start.getString("controller_ui_locator"));return q;
 }
 static final class F {
  final GeneralAppResource r;final GeneralAppPermissionPreparation p;final GeneralAppSession.Run run;
  final Object worker;final JSONObject reply,q;final BackgroundSession.RootRpcReply rpc;
  F()throws Exception{
   InitialReadyHostPorts.reset();android.os.SystemClock.value=received;android.os.Looper.onMain=false;
   r=(GeneralAppResource)blank(GeneralAppResource.class);p=(GeneralAppPermissionPreparation)blank(GeneralAppPermissionPreparation.class);
   run=(GeneralAppSession.Run)blank(GeneralAppSession.Run.class);
   set(r,"owner",run);set(r,"task",lease.task);set(r,"generation",lease.generation);set(r,"scope",lease.scope);
   set(r,"expires",lease.expires);set(r,"state","ACTIVE");set(r,"spawned",true);set(r,"launchAttempted",true);set(r,"display",1010);
   Object selected=child(r,"selected");set(selected,"target",lease.target);
   Object intent=child(r,"intent");set(intent,"ownerSha256",lease.scope.ownerSha256);
   set(r,"authorizationSha256",lease.authorizationSha256);
   set(p,"run",run);set(p,"resource",r);set(p,"id",start.getString("preparation_id"));
   set(p,"started",start.getLong("started_elapsed_ms"));set(p,"deadline",outer);
   Object goal=child(p,"goal");set(goal,"contractSha256",start.getString("owner_goal_sha256"));
   Object startCap=child(p,"start");set(startCap,"runtimeHandoff",true);
   set(p,"runtimeHandoffInitial",new JSONObject());set(p,"runtimeHandoffLatest",new JSONObject());
   set(run,"permissionPreparation",p);set(run,"resource",r);set(run,"selected",selected);
   worker=blank(Class.forName("org.trillionnium.hepta.local.ProfilePermissionUiSession$Work"));
   set(worker,"general",p);set(worker,"deadline",outer);set(p,"worker",worker);set(p,"workerAdmitted",true);
   reply=new JSONObject(original.toString());set(r,"last",new JSONObject(reply.toString()));
   q=request("prepare",reply.getString("request_id"));
   Constructor<BackgroundSession.RootRpcReply> c=BackgroundSession.RootRpcReply.class.getDeclaredConstructor(JSONObject.class,int.class,long.class);c.setAccessible(true);
   rpc=c.newInstance(reply,0,received-11250);
  }
  void offer()throws Exception{GeneralAppInitialReadyHandoff.returned(r,p,"prepare",rpc,q,reply);}
  String initial()throws Exception{return GeneralAppInitialReadyHandoff.initial(p,worker,outer);}
  String confirmation()throws Exception{return GeneralAppInitialReadyHandoff.confirmation(p,worker,outer);}
  Object capability(){return p.initialReadyHandoff;}
  String work(String name)throws Exception{Method m=worker.getClass().getDeclaredMethod(name);m.setAccessible(true);return (String)m.invoke(worker);}
 }
 public static void main(String[]args)throws Exception{
  byte[] bytes=Files.readAllBytes(Paths.get(args[0]));lease=new GeneralAppContract.Lease(bytes,10481);
  JSONObject journal=new JSONObject(new String(bytes,StandardCharsets.UTF_8));
  original=journal.getJSONObject("last_response");start=new JSONObject(new String(Files.readAllBytes(Paths.get(args[1])),StandardCharsets.UTF_8));
  received=786850566L;firstDeadline=786851271L;outer=start.getLong("deadline_elapsed_ms");
  yes(original.getBoolean("ok")&&original.getBoolean("dispatched")&&"APP_READY".equals(original.getString("profile_permission_preparation_state")),"real020 first prepare succeeded; failed task not relabelled");
  String immutable=original.toString();
  F f=new F();f.offer();yes(f.capability()!=null,"actual returned hook creates private live scheduling custody");
  yes("APP_READY".equals(f.initial())&&"APP_READY".equals(f.confirmation()),"same Work obtains two read scheduling handoffs once");
  yes(InitialReadyHostPorts.activeCalls>=3&&InitialReadyHostPorts.currentCalls>=3,"original active/currentness ports reached at each handoff");
  GeneralAppInitialReadyHandoff.beforeRequest(f.p,"prepare_done");
  yes(((Integer)get(f.capability(),"phase"))==3,"only original prepare_done advances phase");
  JSONObject done=request("prepare_done",UUID.randomUUID().toString());
  GeneralAppInitialReadyHandoff.returned(f.r,f.p,"prepare_done",f.rpc,done,f.reply);
  yes(done.getString("request_id").equals(get(f.capability(),"confirmationRequest")),"new confirmation UUID recorded without granting completion");
  yes(f.confirmation()==null,"later transition uses original complete read path");
  no("initial replay","INITIAL_HANDOFF_REPLAY",()->f.initial());

  F noCap=new F();yes(noCap.initial()==null&&noCap.confirmation()==null,"no live capability preserves original reads");
  F wrappers=new F();wrappers.offer();yes("APP_READY".equals(wrappers.work("initialReadyOrPermission")),"actual patched Work initial wrapper");
  yes("APP_READY".equals(wrappers.work("initialConfirmationState")),"actual patched Work confirmation wrapper");
  yes(InitialReadyHostPorts.originalReads==0,"eligible wrappers omit only original redundant state reads");
  F fallback=new F();yes("WAITING".equals(fallback.work("initialReadyOrPermission"))&&"WAITING".equals(fallback.work("initialConfirmationState")),"original wrappers fallback when no custody");
  yes(InitialReadyHostPorts.originalReads==2,"both original read callsites remain on fallback");

  F ordering=new F();ordering.offer();no("confirmation before initial","CONFIRM_HANDOFF_ORDER",()->ordering.confirmation());
  F doubled=new F();doubled.offer();doubled.initial();doubled.confirmation();no("confirmation repeated before request","CONFIRM_HANDOFF_ORDER",()->doubled.confirmation());
  F duplicate=new F();duplicate.offer();no("duplicate actual initial reply","DUPLICATE_INITIAL_REPLY",()->duplicate.offer());
  F copy=new F();no("serialized response cannot replace original RootRpcReply object","ACTUAL_PREPARE_REPLY",()->GeneralAppInitialReadyHandoff.returned(copy.r,copy.p,"prepare",copy.rpc,copy.q,new JSONObject(copy.reply.toString())));
  F mutate=new F();mutate.offer();mutate.reply.put("unexpected",true);no("post-capture response mutation","NO_LONGER_INITIAL",()->mutate.initial());
  F replaced=new F();replaced.offer();set(replaced.r,"last",new JSONObject());no("resource latest response changed","NO_LONGER_INITIAL",()->replaced.initial());
  F wrong=new F();wrong.offer();no("different Work rejected","CAPTURED_WORKER_REQUIRED",()->GeneralAppInitialReadyHandoff.initial(wrong.p,new Object(),outer));
  F missing=new F();missing.offer();set(missing.p,"workerAdmitted",false);no("unadmitted Work rejected","CAPTURED_WORKER_REQUIRED",()->missing.initial());
  F drained=new F();drained.offer();set(drained.p,"workerDrained",true);no("drained Work rejected","CAPTURED_WORKER_REQUIRED",()->drained.initial());
  F retired=new F();retired.offer();set(retired.p,"retired",true);no("retired Work rejected","CAPTURED_WORKER_REQUIRED",()->retired.initial());
  F old=new F();old.offer();set(old.run,"permissionPreparation",null);no("superseded preparation rejected","OWNER_CHANGED",()->old.initial());
  F otherOwner=new F();otherOwner.offer();set(otherOwner.r,"owner",blank(GeneralAppSession.Run.class));no("different original Run rejected","OWNER_CHANGED",()->otherOwner.initial());
  F otherResource=new F();otherResource.offer();set(otherResource.p,"resource",blank(GeneralAppResource.class));no("different resource rejected","OWNER_CHANGED",()->otherResource.initial());
  F model=new F();model.offer();set(model.run,"modelRounds",1);no("model round already ran","NO_LONGER_INITIAL",()->model.initial());
  F effect=new F();effect.offer();set(effect.run,"actions",1);no("input attempt already ran","NO_LONGER_INITIAL",()->effect.initial());
  F activeModel=new F();activeModel.offer();set(activeModel.run,"inModelCall",true);no("inflight model call","NO_LONGER_INITIAL",()->activeModel.initial());
  F cancelled=new F();cancelled.offer();InitialReadyHostPorts.current=false;no("currentness cancellation remains authoritative","HOST_CURRENT_REFUSED",()->cancelled.initial());
  F inactive=new F();inactive.offer();InitialReadyHostPorts.active=false;no("active resource refusal remains authoritative","HOST_ACTIVE_REFUSED",()->inactive.initial());
  F main=new F();main.offer();android.os.Looper.onMain=true;no("main thread cannot consume","WORKER_REQUIRED",()->main.initial());android.os.Looper.onMain=false;
  F otherThread=new F();otherThread.offer();otherThread.initial();final Throwable[] e={null};
  Thread t=new Thread(()->{try{otherThread.confirmation();}catch(Throwable x){e[0]=x;}});t.start();t.join();
  yes(e[0]!=null&&String.valueOf(e[0].getMessage()).contains("CONFIRM_WORKER_CHANGED"),"confirmation requires original Work thread");
  F beforeThread=new F();beforeThread.offer();beforeThread.initial();beforeThread.confirmation();e[0]=null;
  Thread t2=new Thread(()->{try{GeneralAppInitialReadyHandoff.beforeRequest(beforeThread.p,"prepare_done");}catch(Throwable x){e[0]=x;}});t2.start();t2.join();
  yes(e[0]!=null&&String.valueOf(e[0].getMessage()).contains("CONFIRM_THREAD"),"new request remains on original worker thread");

  for(String op:new String[]{"prepare_state","permission_window","prepare","close"}){
   F inter=new F();inter.offer();GeneralAppInitialReadyHandoff.beforeRequest(inter.p,op);
   no("intervening "+op+" retires initial scheduling","INITIAL_HANDOFF_REPLAY",()->inter.initial());
   yes(inter.confirmation()==null,"intervening "+op+" preserves ordinary confirmation reads");
  }
  F earlyDone=new F();earlyDone.offer();GeneralAppInitialReadyHandoff.beforeRequest(earlyDone.p,"prepare_done");
  yes(((Integer)get(earlyDone.capability(),"phase"))==4,"unclaimed prepare_done cannot use custody");
  F exact=new F();exact.offer();android.os.SystemClock.value=outer;no("original21.5s exact expiry","NO_LONGER_INITIAL",()->exact.initial());
  F late=new F();late.offer();android.os.SystemClock.value=outer+1;no("original21.5s late expiry","NO_LONGER_INITIAL",()->late.initial());
  F reverse=new F();reverse.offer();android.os.SystemClock.value=received-1;no("clock retreat","NO_LONGER_INITIAL",()->reverse.initial());
  F widen=new F();widen.offer();no("worker deadline cannot exceed original preparation","NO_LONGER_INITIAL",()->GeneralAppInitialReadyHandoff.initial(widen.p,widen.worker,outer+1));
  F changed=new F();changed.offer();set(changed.p,"deadline",outer+1);no("original preparation deadline mutation","OWNER_CHANGED",()->changed.initial());
  F expiredFirst=new F();expiredFirst.offer();android.os.SystemClock.value=firstDeadline+1;
  yes("APP_READY".equals(expiredFirst.initial())&&"APP_READY".equals(expiredFirst.confirmation()),"completed first RPC may schedule new confirmation within unchanged outer deadline");
  yes(((Long)get(expiredFirst.capability(),"firstDeadline"))==firstDeadline,"original request deadline remains immutable");
  F atOffer=new F();android.os.SystemClock.value=firstDeadline;no("initial reply arriving at original RPC deadline","CLOCK_OR_EFFECT",()->atOffer.offer());
  F gateOnly=new F();set(get(gateOnly.p,"start"),"runtimeHandoff",false);gateOnly.offer();yes(gateOnly.capability()==null,"non-handoff preparation unchanged");
  F waiting=new F();waiting.reply.put("profile_permission_preparation_state","WAITING");waiting.offer();yes(waiting.capability()==null,"WAITING original full polling remains");
  F permission=new F();permission.reply.put("profile_permission_preparation_state","PERMISSION_PENDING");permission.offer();yes(permission.capability()==null,"permission path retains original full policy");
  F closed=new F();set(closed.r,"closing",true);no("closed resource cannot offer","ACTUAL_PREPARE_REPLY",()->closed.offer());
  F badGeneration=new F();badGeneration.q.put("generation",UUID.randomUUID().toString());no("request generation differs","PREPARATION_BINDING",()->badGeneration.offer());
  F badScope=new F();badScope.q.put("display_scope_sha256",String.join("",Collections.nCopies(64,"0")));no("request scope differs","PREPARATION_BINDING",()->badScope.offer());
  F staleTask=new F();staleTask.q.put("owner_task_id",String.join("",Collections.nCopies(32,"0")));no("request task differs","PREPARATION_BINDING",()->staleTask.offer());
  yes(GeneralAppInitialReadyHandoff.class.getDeclaredConstructors().length==1&&Modifier.isPrivate(GeneralAppInitialReadyHandoff.class.getDeclaredConstructors()[0].getModifiers()),"no public scheduling-capability constructor");
  yes(immutable.equals(original.toString()),"real020 original response bytes unchanged");
  System.out.println(new JSONObject().put("pass",true).put("checks",checks.size()).put("results",checks)
    .put("actual_helper_source",GeneralAppInitialReadyHandoff.class.getProtectionDomain().getCodeSource().getLocation().toString())
    .put("fixture_ports","Only underlying Android currentness and original I/O are explicit HOST ports; helper and new Work custody methods execute unchanged")
    .put("synthetic_host_clock_and_owner",true).put("history_is_current_authority",false).put("phone_operations",0).put("real020_business_failure_rewritten",false));
 }
}
