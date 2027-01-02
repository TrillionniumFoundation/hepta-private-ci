package org.trillionnium.hepta.local;
import java.lang.reflect.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;
import org.json.*;
import org.trillionnium.hepta.background.*;
import org.trillionnium.hepta.hcsn.HcsnModel;

/** Actual production pure methods with explicitly HOST-created live identity
 * tokens. Actual phone JSON supplies state/geometry; it grants no input here. */
public final class JdPreparedHomeRegression {
 static final JSONArray checks=new JSONArray();
 static final Object unsafe;static final Method allocate;
 static final String MID="11111111222233334444555555555555";
 static JSONObject firstSource,firstPrepared,secondSource,secondPrepared;
 static{try{Class<?> c=Class.forName("sun.misc.Unsafe");Field f=c.getDeclaredField("theUnsafe");f.setAccessible(true);
  unsafe=f.get(null);allocate=c.getMethod("allocateInstance",Class.class);
 }catch(Exception e){throw new ExceptionInInitializerError(e);}}
 interface Work{void run()throws Exception;}
 static Object alloc(Class<?> c)throws Exception{return allocate.invoke(unsafe,c);}
 static Field field(Class<?> c,String name)throws Exception{
  for(;c!=null;c=c.getSuperclass())try{Field f=c.getDeclaredField(name);f.setAccessible(true);return f;}catch(NoSuchFieldException e){}
  throw new NoSuchFieldException(name);
 }
 static void set(Object o,String n,Object v)throws Exception{field(o.getClass(),n).set(o,v);}
 static Object get(Object o,String n)throws Exception{return field(o.getClass(),n).get(o);}
 static Object invoke(Object o,Class<?> c,String name,Class<?>[] types,Object...args)throws Exception{
  Method m=c.getDeclaredMethod(name,types);m.setAccessible(true);
  try{return m.invoke(o,args);}catch(InvocationTargetException e){Throwable t=e.getCause();if(t instanceof Exception)throw(Exception)t;throw(Error)t;}
 }
 static void ok(String name,boolean pass)throws Exception{checks.put(new JSONObject().put("name",name).put("pass",pass));if(!pass)throw new AssertionError(name);}
 static void deny(String name,String code,Work w)throws Exception{
  Throwable t=null;try{w.run();}catch(Throwable e){t=e;}
  ok(name,t!=null&&t.getMessage()!=null&&t.getMessage().contains(code));
 }
 static JSONObject read(Path p,String expected)throws Exception{
  byte[] b=Files.readAllBytes(p);if(!MobiMindContract.sha(b).equals(expected))throw new AssertionError("original SHA "+p.getFileName());
  return new JSONObject(new String(b,StandardCharsets.UTF_8));
 }
 static GeneralAppHcsnJdPreparedInput.Lease lease(Object owner,Object source,Object before,Object after)throws Exception{
  JSONObject a=firstPrepared.getJSONObject("window_after"),b=firstPrepared.getJSONObject("window_before");
  return new GeneralAppHcsnJdPreparedInput.Lease(owner,source,before,after,786608770L,786624770L,
    firstPrepared.getLong("finished_elapsed_ms"),787138955L,787168955L,
    a.getLong("observed_elapsed_ms"),a.getLong("expires_elapsed_ms"),b.getLong("expires_elapsed_ms"));
 }
 static void custody()throws Exception{
  Object o=new Object(),s=new Object(),b=new Object(),a=new Object(),action=new Object();
  long now=firstPrepared.getLong("finished_elapsed_ms")+10;
  GeneralAppHcsnJdPreparedInput.Lease p=lease(o,s,b,a);
  ok("original first 16s and stricter proof deadline retained",p.deadline==786624770L&&p.inputDeadline==786619973L);
  p.prepared(o,s,b,a,now);p.select(o,s,b,a,action,MID,now);
  ok("ordinary later window cannot renew preparation",p.bound(o,s,b,a,action,MID,now,now+16000)==p.inputDeadline);
  ok("an earlier caller deadline still clamps",p.bound(o,s,b,a,action,MID,now,now+1500)==now+1500);
  deny("select twice","PREPARATION_ALREADY_SELECTED",()->p.select(o,s,b,a,action,MID,now));
  deny("same bytes cannot replace source reference","SAME_LIVE_PREPARATION",()->p.bound(o,new Object(),b,a,action,MID,now,now+16000));
  deny("foreign owner reference","SAME_LIVE_PREPARATION",()->p.bound(new Object(),s,b,a,action,MID,now,now+16000));
  deny("copied before proof reference","SAME_LIVE_PREPARATION",()->p.bound(o,s,new Object(),a,action,MID,now,now+16000));
  deny("copied after proof reference","SAME_LIVE_PREPARATION",()->p.bound(o,s,b,new Object(),action,MID,now,now+16000));
  deny("copied action reference","CURRENT_TYPED_SELECTION_IDENTITY",()->p.bound(o,s,b,a,new Object(),MID,now,now+16000));
  deny("foreign model UUID","CURRENT_TYPED_SELECTION_IDENTITY",()->p.bound(o,s,b,a,action,"22222222333344445555666666666666",now,now+16000));
  deny("proof expiry equality","ORIGINAL_PREPARATION_EXPIRED",()->p.bound(o,s,b,a,action,MID,p.inputDeadline,p.deadline));
  deny("proof cannot cover old time","ORIGINAL_PREPARATION_EXPIRED",()->p.bound(o,s,b,a,action,MID,p.proofObserved-1,p.deadline));
  Throwable[] foreign={null};Thread t=new Thread(()->{try{p.consume(o,s,b,a,action,MID,now,p.inputDeadline);}catch(Throwable e){foreign[0]=e;}});t.start();t.join();
  ok("foreign thread cannot consume live custody",foreign[0] instanceof IllegalStateException);
  p.consume(o,s,b,a,action,MID,now,p.inputDeadline);p.readCurrent(o,s,b,a,action,MID,now+1);
  deny("one complete AX preparation read only","ONE_PREPARED_AX_READ",()->p.consume(o,s,b,a,action,MID,now+1,p.inputDeadline));
  deny("consumed preparation cannot be rebound","PREPARATION_BEFORE_CONSUMPTION",()->p.bound(o,s,b,a,action,MID,now+1,p.deadline));
  p.retire();deny("retired capability cannot be used","SAME_LIVE_PREPARATION",()->p.readCurrent(o,s,b,a,action,MID,now+2));
  deny("17s preparation prohibited","ORIGINAL_PREPARATION_CLOCK",()->new GeneralAppHcsnJdPreparedInput.Lease(o,s,b,a,0,17000,8000,100000,100000,5000,15000,14000));
  deny("task ceiling","ORIGINAL_PREPARATION_CLOCK",()->new GeneralAppHcsnJdPreparedInput.Lease(o,s,b,a,0,16000,8000,15999,100000,5000,15000,14000));
  deny("lease ceiling","ORIGINAL_PREPARATION_CLOCK",()->new GeneralAppHcsnJdPreparedInput.Lease(o,s,b,a,0,16000,8000,100000,15999,5000,15000,14000));
  deny("expired before bracket","ORIGINAL_PROOF_ALREADY_EXPIRED",()->new GeneralAppHcsnJdPreparedInput.Lease(o,s,b,a,0,16000,8000,100000,100000,5000,15000,8000));
  GeneralAppHcsnJdPreparedInput.Lease shortScope=new GeneralAppHcsnJdPreparedInput.Lease(o,s,b,a,0,9000,8000,100000,100000,5000,15000,14000);
  shortScope.select(o,s,b,a,action,MID,8100);
  deny("original 16s-or-shorter scope never renews","ORIGINAL_PREPARATION_EXPIRED",()->shortScope.consume(o,s,b,a,action,MID,9000,15000));
 }

 static List<GeneralAppAxTargetContinuity.Entry> entries(JSONObject ax,Map<String,Object> identities)throws Exception{
  List<GeneralAppAxTargetContinuity.Entry> out=new ArrayList<>();JSONArray nodes=ax.getJSONArray("nodes");
  for(int i=0;i<nodes.length();i++){
   JSONObject node=new JSONObject(nodes.getJSONObject(i).toString());String id=node.getString("id"),parent=node.getString("parent"),path=node.getString("path");int children=node.getInt("children");
   Object identity=identities.get(path);if(identity==null){identity=new Object();identities.put(path,identity);}
   node.remove("id");node.remove("parent");node.remove("path");String state=node.toString();node.remove("children");
   out.add(new GeneralAppAxTargetContinuity.Entry(id,parent,path,children,identity,state,node.toString()));
  }return out;
 }
 static JSONObject node(JSONObject ax,String id)throws Exception{
  JSONArray nodes=ax.getJSONArray("nodes");for(int i=0;i<nodes.length();i++)if(nodes.getJSONObject(i).getString("id").equals(id))return nodes.getJSONObject(i);
  throw new AssertionError("node "+id);
 }
 static void realDrift()throws Exception{
  for(int pair=0;pair<2;pair++){
   final JSONObject src=pair==0?firstSource:secondSource,dst=pair==0?firstPrepared:secondPrepared;
   Map<String,Object> ids=new HashMap<>();final List<GeneralAppAxTargetContinuity.Entry> a=entries(src,ids),b=entries(dst,ids);
   final String label="actual020 drift "+pair;
   ok(label+" same window/display/task",src.getInt("window_id")==dst.getInt("window_id")&&src.getInt("display_id")==1008
     &&dst.getInt("display_id")==1008&&src.getInt("task_id_android")==dst.getInt("task_id_android"));
   deny(label+" still rejected by untouched production comparator","TARGET_STATE_CHANGED",()->GeneralAppAxTargetContinuity.currentTarget(a,b,"n63"));
   List<GeneralAppAxTargetContinuity.Entry> secondFresh=entries(dst,ids);
   ok(label+" new proposal on already prepared graph retains target continuity",
       "n63".equals(GeneralAppAxTargetContinuity.currentTarget(b,secondFresh,"n63")));
   Map<String,Object> foreignIds=new HashMap<>(ids);foreignIds.put("0/11/0/1",new Object());
   List<GeneralAppAxTargetContinuity.Entry> foreign=entries(dst,foreignIds);
   deny(label+" equal JSON with foreign target identity still rejected","GENERAL_APP_AX_CONTINUITY",()->GeneralAppAxTargetContinuity.currentTarget(b,foreign,"n63"));
   JSONObject moved=new JSONObject(dst.toString());node(moved,"n63").getJSONArray("bounds").put(2,node(moved,"n63").getJSONArray("bounds").getInt(2)+1);
   List<GeneralAppAxTargetContinuity.Entry> movedEntries=entries(moved,ids);
   deny(label+" drift after model selection still rejected","TARGET_STATE_CHANGED",()->GeneralAppAxTargetContinuity.currentTarget(b,movedEntries,"n63"));
   long before=dst.getJSONObject("window_before").getLong("expires_elapsed_ms")-dst.getLong("finished_elapsed_ms");
   ok(label+" original proof has time for new bounded selection without renewal",before>1500);
  }
  ok("actual first width 441 to 531",node(firstSource,"n63").getJSONArray("bounds").getInt(2)==441&&node(firstPrepared,"n63").getJSONArray("bounds").getInt(2)==531);
  ok("actual second width 354 to 316",node(secondSource,"n63").getJSONArray("bounds").getInt(2)==354&&node(secondPrepared,"n63").getJSONArray("bounds").getInt(2)==316);
 }
 static GeneralAppObservation.Graph graph(GeneralAppSession.Run run,JSONObject ax)throws Exception{
  GeneralAppWindowSet set=(GeneralAppWindowSet)alloc(GeneralAppWindowSet.class);
  set(set,"sha256",ax.getString("window_set_sha256"));set(set,"canonical",ax.getString("window_set_sha256"));
  set(set,"selectedId",ax.getInt("window_id"));set(set,"display",ax.getInt("display_id"));set(set,"task",ax.getInt("task_id_android"));
  GeneralAppObservation.Window window=new GeneralAppObservation.Window(null,null,set);
  return new GeneralAppObservation.Graph(run,window);
 }
 static void continuityWindow()throws Exception{
  GeneralAppSession.Run r=(GeneralAppSession.Run)alloc(GeneralAppSession.Run.class);
  GeneralAppObservation.Graph a=graph(r,firstPrepared),b=graph(r,firstPrepared);
  Class<?>[] types={GeneralAppObservation.Graph.class,GeneralAppObservation.Graph.class,String.class};
  invoke(null,GeneralAppObservation.class,"requireAxWindowContinuity",types,a,b,"TEST");
  ok("actual original window guard admits distinct current same-domain graphs",true);
  deny("same Graph alias prohibited","GENERAL_APP_AX_GRAPH_CUSTODY",()->invoke(null,GeneralAppObservation.class,"requireAxWindowContinuity",types,a,a,"TEST"));
  set(b.window,"display",1);deny("physical display substitution","TEST",()->invoke(null,GeneralAppObservation.class,"requireAxWindowContinuity",types,a,b,"TEST"));set(b.window,"display",1008);
  set(b.window,"id",3773);deny("cross window substitution","TEST",()->invoke(null,GeneralAppObservation.class,"requireAxWindowContinuity",types,a,b,"TEST"));set(b.window,"id",3772);
  set(b.window,"task",3860);deny("cross Android task substitution","TEST",()->invoke(null,GeneralAppObservation.class,"requireAxWindowContinuity",types,a,b,"TEST"));set(b.window,"task",3859);
  set(b.window.set,"sha256","foreign");deny("window inventory mutation","TEST",()->invoke(null,GeneralAppObservation.class,"requireAxWindowContinuity",types,a,b,"TEST"));
  set(b.window.set,"sha256",firstPrepared.getString("window_set_sha256"));
  set(b,"run",alloc(GeneralAppSession.Run.class));deny("different Run prohibited","GRAPH_CUSTODY",()->invoke(null,GeneralAppObservation.class,"requireAxWindowContinuity",types,a,b,"TEST"));set(b,"run",r);
  b.closed=true;deny("closed graph prohibited","GRAPH_CUSTODY",()->invoke(null,GeneralAppObservation.class,"requireAxWindowContinuity",types,a,b,"TEST"));
 }

 static ProfileInstallation target(JSONObject ax)throws Exception{
  JSONObject w=ax.getJSONObject("window_after");
  ProfileInstallation t=(ProfileInstallation)alloc(ExplicitProfileTarget.class);
  Object profile=alloc(field(ProfileInstallation.class,"profile").getType());
  set(profile,"userId",w.getInt("user_id"));set(profile,"serial",w.getLong("user_serial"));
  set(t,"profile",profile);set(t,"fullUid",w.getInt("full_uid"));set(t,"sha256",w.getString("target_identity_sha256"));
  return t;
 }
 static WindowOwnership proof(ProfileInstallation t,JSONObject w)throws Exception{
  return new WindowOwnership(t,w.getString("generation"),w.getInt("display_id"),w.getInt("window_id"),
    w.getInt("task_id"),w.getInt("parent_task_id"),w.getString("task_token_id"),w.getString("proof_id"),
    w.getInt("user_id"),w.getLong("user_serial"),w.getInt("full_uid"),
    w.getLong("observed_elapsed_ms"),w.getLong("expires_elapsed_ms"));
 }
 static void originalProof()throws Exception{
  ProfileInstallation t=target(firstPrepared);JSONObject row=firstPrepared.getJSONObject("window_after");
  WindowOwnership p=proof(t,row);long now=firstPrepared.getLong("finished_elapsed_ms");
  ok("actual WindowOwnership canonical SHA matches original phone receipt",p.sha256.equals(row.getString("proof_sha256")));
  p.requireMatches(t,p.generation,p.displayId,p.windowId,p.taskId,now);
  ok("original current final proof accepts exact target",true);
  deny("proof does not accept physical display","PROFILE_WINDOW_PROOF",()->p.requireMatches(t,p.generation,0,p.windowId,p.taskId,now));
  deny("proof does not accept cross window","PROFILE_WINDOW_PROOF",()->p.requireMatches(t,p.generation,p.displayId,p.windowId+1,p.taskId,now));
  deny("proof does not accept cross task","PROFILE_WINDOW_PROOF",()->p.requireMatches(t,p.generation,p.displayId,p.windowId,p.taskId+1,now));
  deny("proof exact expiry still invalid","PROFILE_WINDOW_PROOF",()->p.requireMatches(t,p.generation,p.displayId,p.windowId,p.taskId,p.expiresElapsedMs));
  set(t,"fullUid",1010488);deny("proof wrong UID rejected","PROFILE_WINDOW_PROOF",()->p.requireMatches(t,p.generation,p.displayId,p.windowId,p.taskId,now));set(t,"fullUid",1010487);
  set(t.profile,"serial",11L);deny("proof wrong user serial rejected","PROFILE_WINDOW_PROOF",()->p.requireMatches(t,p.generation,p.displayId,p.windowId,p.taskId,now));set(t.profile,"serial",10L);
  WindowOwnership copy=proof(t,row);
  GeneralAppHcsnJdPreparedInput.Lease l=lease(t,firstPrepared,proof(t,firstPrepared.getJSONObject("window_before")),p);
  deny("equal serialized proof copy cannot replace live capability","SAME_LIVE_PREPARATION",()->l.prepared(t,firstPrepared,l.before,copy,now));
 }
 static final class Fixture {
  final GeneralAppSession.Run run=(GeneralAppSession.Run)alloc(GeneralAppSession.Run.class);
  final GeneralAppResource resource=(GeneralAppResource)alloc(GeneralAppResource.class);
  final GeneralAppHcsnJdQuery.Request request=(GeneralAppHcsnJdQuery.Request)alloc(GeneralAppHcsnJdQuery.Request.class);
  final GeneralAppObservation view=(GeneralAppObservation)alloc(GeneralAppObservation.class),anchor=(GeneralAppObservation)alloc(GeneralAppObservation.class);
  final GeneralAppHcsnJdPreparedInput prepared=(GeneralAppHcsnJdPreparedInput)alloc(GeneralAppHcsnJdPreparedInput.class);
  final LocalInference.CurrentTask task=(LocalInference.CurrentTask)alloc(LocalInference.CurrentTask.class);
  final GeneralAppSession.DispatchGate gate=new GeneralAppSession.DispatchGate();
  final Class<?> selectedType=Class.forName("org.trillionnium.hepta.local.GeneralAppHcsnJdQuery$Selected");
  final Object selected=alloc(selectedType),choice=alloc(Class.forName("org.trillionnium.hepta.local.GeneralAppHcsnJdQuery$Choice"));
  final ActionDecision action;
  final long now=firstPrepared.getLong("finished_elapsed_ms")+100;
  Fixture()throws Exception{
   JSONObject wire=new JSONObject().put("action","click").put("observation_id",firstPrepared.getString("observation_id"))
     .put("package","com.jingdong.app.mall").put("node_label","搜索").put("node_id","n63");
   action=ActionDecision.parse(wire.toString(),ActionDecision.EXPLICIT_READ_ACTION_SCHEMA);
   Class<?> kind=Class.forName("org.trillionnium.hepta.local.GeneralAppHcsnJdQuery$Kind");Object open=null;
   for(Object x:kind.getEnumConstants())if(x.toString().equals("OPEN_SEARCH"))open=x;
   set(choice,"kind",open);set(selected,"choice",choice);set(selected,"source",view);set(selected,"action",action);
   set(selected,"modelRunId",MID);set(selected,"deadline",firstPrepared.getLong("finished_elapsed_ms")+1500);
   set(view,"run",run);set(anchor,"run",run);set(view,"started",firstPrepared.getLong("started_elapsed_ms"));
   set(view,"completed",firstPrepared.getLong("finished_elapsed_ms"));set(view,"graph",graph(run,firstPrepared));set(anchor,"graph",graph(run,firstSource));
   set(resource,"expires",787168955L);set(run,"resource",resource);set(run,"dispatchGate",gate);set(run,"hcsnJdRequest",request);
   set(run,"consumedAttempts",new HashSet<String>());set(run,"modelRounds",1);
   set(task,"taskDeadlineElapsedMillis",787138955L);set(request,"originalTask",task);set(request,"resource",resource);
   set(request,"run",run);set(request,"thread",Thread.currentThread());set(request,"pending",selected);
   float[] state=HcsnModel.initialState();set(request,"state",state);set(request,"decisions",1);set(request,"forwards",2);
   set(prepared,"request",request);set(prepared,"run",run);set(prepared,"resource",resource);
   set(prepared,"anchor",anchor);set(prepared,"source",view);set(prepared,"boundary",gate.unclaimedBoundary());
   set(prepared,"stateSha",HcsnModel.floatHash(state));set(prepared,"lease",lease(request,view,new Object(),new Object()));
   set(request,"preparedHome",prepared);android.os.SystemClock.now=now;
  }
  void admit()throws Exception{invoke(request,request.getClass(),"admitDispatch",new Class<?>[]{selectedType,long.class},selected,now);}
  long end()throws Exception{return(Long)get(request,"dispatchPreparationDeadline");}
  void guard()throws Exception{invoke(request,request.getClass(),"requireOriginState",
    new Class<?>[]{GeneralAppObservation.class,ActionDecision.class,String.class,boolean.class},view,action,MID,true);}
 }
 static void actualAdmission()throws Exception{
  Fixture f=new Fixture();f.admit();
  ok("actual Request admission clamps to original prepared proof scope",f.end()==786619973L&&f.end()<f.now+16000);
  deny("actual Request cannot admit twice","ONE_CURRENT_TYPED_DISPATCH",()->f.admit());
  android.os.SystemClock.now=firstPrepared.getLong("finished_elapsed_ms")+2000;f.guard();
  ok("admitted proposal uses preparation clock without extending it",f.end()==786619973L);
  android.os.SystemClock.now=f.end();deny("actual Request guard expires at retained scope","DISPATCH_PREPARATION_EXPIRED",()->f.guard());
  Fixture changed=new Fixture();set(changed.run,"actions",1);deny("actual Request rejects changed action prefix","PREPARED_HOME_ADMISSION_SOURCE",()->changed.admit());
  Fixture reset=new Fixture();set(reset.request,"decisions",0);deny("actual Request rejects counter reset","PREPARED_HOME_ADMISSION_SOURCE",()->reset.admit());
  Fixture weights=new Fixture();float[] state=(float[])get(weights.request,"state");state[0]=.1f;
  deny("actual Request rejects changed recurrent state","PREPARED_HOME_ADMISSION_SOURCE",()->weights.admit());
  Fixture claimed=new Fixture();GeneralAppSession.DispatchClaim first=claimed.gate.claim("11111111-2222-4333-8444-555555555555");
  deny("actual gate already claimed cannot reuse preparation","PREPARED_HOME_ADMISSION_SOURCE",()->claimed.admit());
  int[] inputs={0};boolean accepted=first.invoke(()->{inputs[0]++;return true;});
  ok("original actual Gate still invokes once",accepted&&inputs[0]==1);
  deny("original actual claim rejects second invoke","already consumed",()->first.invoke(()->{inputs[0]++;return true;}));
  ok("no second callback from rejected replay",inputs[0]==1);
 }

 public static void main(String[] args)throws Exception{
  if(args.length!=2)throw new IllegalArgumentException("actual JAR / pinned original entry");
  Path jar=Paths.get(args[0]).toRealPath(),entry=Paths.get(args[1]).toRealPath();
  String source=GeneralAppHcsnJdPreparedInput.class.getProtectionDomain().getCodeSource().getLocation().toURI().getPath();
  ok("helper loaded from actual candidate JAR",Paths.get(source).toRealPath().equals(jar));
  for(Class<?> c:new Class<?>[]{GeneralAppHcsnJdQuery.class,GeneralAppObservation.class,GeneralAppAxTargetContinuity.class,WindowOwnership.class}){
   ok("actual production source "+c.getSimpleName(),Paths.get(c.getProtectionDomain().getCodeSource().getLocation().toURI()).toRealPath().equals(jar));
  }
  firstSource=read(entry.resolve("after-capture-general-16.json"),"24999406d5d57abf12527aef68220dbf2016be8e785ae7efcf46cae14105b358");
  firstPrepared=read(entry.resolve("after-capture-general-15.json"),"980a0e3e9e700f6fa957ac797b7edd36ccad2afad47cd880c5340a8d36e11277");
  secondSource=read(entry.resolve("after-capture-general-14.json"),"667b1bf8e0e0094020129c7be6007e5c848cf716da04bc00c9e1a12892dda88a");
  secondPrepared=read(entry.resolve("after-capture-general-18.json"),"b6dc0bbae2424b15f7f937bce322de13688dd3ab582884d38490845a1ebc4708");
  custody();realDrift();continuityWindow();originalProof();actualAdmission();
  System.out.println(new JSONObject().put("schema","hepta.jd021.actual-prepared-home-regression.v1")
    .put("pass",true).put("production_class_source","file:"+jar.toString()).put("check_count",checks.length()).put("checks",checks)
    .put("phone_calls",0).put("model_calls",0).put("full_android_capture_executed",false)
    .put("live_identity_tokens","HOST fixtures; original JSON contributes state only, not input authority")
    .put("actual_original_width_pairs_rejected",2).put("device_success_demonstrated",false));
 }
}
