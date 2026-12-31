package org.trillionnium.hepta.local;
import java.nio.file.*;
import java.nio.charset.StandardCharsets;
import java.lang.reflect.*;
import java.util.*;
import org.json.*;
import org.trillionnium.hepta.background.*;
/** HOST-only real observation fixtures and explicitly synthetic submission receipts.
 * No phone call, AccessibilityNodeInfo input, broker or GPU inference is executed. */
public final class JdObservedFormRegression {
 static JSONObject fixture,before,typed,one,two;
 static GeneralAppTarget selectedTarget;
 static Method submitMethod;
 static final JSONArray checks=new JSONArray();
 static final String MID="11111111222233334444555555555555";
 static final String AID="11111111-2222-4333-8444-555555555555";
 static final String TEXT="手机支架";
 static final Object unsafe;static final Method allocate;
 static {try{Class<?> c=Class.forName("sun.misc.Unsafe");Field f=c.getDeclaredField("theUnsafe");f.setAccessible(true);unsafe=f.get(null);allocate=c.getMethod("allocateInstance",Class.class);}catch(Exception e){throw new ExceptionInInitializerError(e);}}
 interface Mutation{void apply(JSONObject current)throws Exception;}
 interface Work{void run()throws Exception;}
 static Object alloc(Class<?> c)throws Exception{return allocate.invoke(unsafe,c);}
 static Field field(Class<?> c,String n)throws Exception{for(;c!=null;c=c.getSuperclass())try{Field f=c.getDeclaredField(n);f.setAccessible(true);return f;}catch(NoSuchFieldException e){}throw new NoSuchFieldException(n);}
 static void set(Object o,String n,Object v)throws Exception{field(o.getClass(),n).set(o,v);}
 static Object get(Object o,String n)throws Exception{return field(o.getClass(),n).get(o);}
 static Object invoke(Object o,Class<?> c,String n,Class<?>[] ts,Object...vs)throws Exception{
  Method m=c.getDeclaredMethod(n,ts);m.setAccessible(true);
  try{return m.invoke(o,vs);}catch(InvocationTargetException e){Throwable t=e.getCause();if(t instanceof Exception)throw (Exception)t;throw(Error)t;}
 }
 static JSONObject copy(JSONObject o)throws Exception{return new JSONObject(o.toString());}
 static JSONObject row(JSONObject o,String path)throws Exception{JSONArray a=o.getJSONArray("nodes");for(int i=0;i<a.length();i++){JSONObject n=a.getJSONObject(i);if(path.equals(n.getString("path")))return n;}throw new AssertionError("fixture path "+path);}
 static String id(JSONObject o,String path)throws Exception{return row(o,path).getString("id");}
 static void ok(String name,boolean v)throws Exception{if(!v)throw new AssertionError(name);checks.put(new JSONObject().put("name",name).put("pass",true));}
 static void deny(String name,String code,Work action)throws Exception{
  Throwable problem=null;try{action.run();}catch(Throwable t){problem=t;}
  ok(name,problem!=null&&problem.getMessage()!=null&&problem.getMessage().contains(code));
 }
 static JSONObject click(JSONObject current,String nodeId)throws Exception{
  JSONObject n=null;JSONArray list=current.getJSONArray("nodes");for(int i=0;i<list.length();i++)if(nodeId.equals(list.getJSONObject(i).getString("id")))n=list.getJSONObject(i);
  if(n==null)throw new AssertionError("missing clicked test node");
  long ended=current.getLong("finished_elapsed_ms");
  JSONObject r=new JSONObject().put("schema","hepta.general-app-action-attempt.v1").put("attempt_id",AID).put("model_run_id",MID)
    .put("action","click").put("observation_id",current.getString("observation_id"))
    .put("source_graph_sha256",current.getString("graph_sha256")).put("graph_sha256",current.getString("graph_sha256"))
    .put("source_window_set_sha256",current.getString("window_set_sha256")).put("proposed_node_id",nodeId).put("node_id",nodeId)
    .put("node_path",n.getString("path")).put("dispatch_attempted",true).put("accepted",true).put("physical_input",false)
    .put("requires_human_confirmation",false).put("finished_elapsed_ms",ended+30)
    .put("test_fixture","SYNTHETIC_HOST_RECEIPT_NOT_DEVICE_EVIDENCE");
  for(String key:new String[]{"task_id","generation","owner_sha256","authorization_sha256","target_sha256"})r.put(key,current.getString(key));
  for(String key:new String[]{"display_id","window_id","task_id_android"})r.put(key,current.getInt(key));
  JSONObject read=new JSONObject().put("schema","hepta.general-app-final-input-read.v1").put("complete",true).put("proof_renewed",false)
    .put("input_or_model_replayed",false).put("graph_reads",1).put("prepared_node_id",nodeId).put("current_node_id",nodeId)
    .put("current_node_path",n.getString("path")).put("started_elapsed_ms",ended+1).put("finished_elapsed_ms",ended+10)
    .put("read_deadline_elapsed_ms",ended+1000).put("expected_graph_sha256",current.getString("graph_sha256"))
    .put("graph_sha256",current.getString("graph_sha256")).put("expected_window_set_sha256",current.getString("window_set_sha256"))
    .put("window_set_sha256",current.getString("window_set_sha256"));
  for(String key:new String[]{"display_id","window_id","task_id_android"})read.put(key,current.getInt(key));
  return r.put("final_input_read",read);
 }
 static JSONObject submit(JSONObject current,String nodeId)throws Exception{
  try{return(JSONObject)submitMethod.invoke(null,fixture.getString("owner"),TEXT,before,typed,current,click(current,nodeId));}
  catch(InvocationTargetException e){Throwable t=e.getCause();if(t instanceof Exception)throw(Exception)t;throw(Error)t;}
 }
 static void rejectForm(String name,Mutation mutation)throws Exception{
  JSONObject c=copy(one);mutation.apply(c);
  String query="n6",submit="n9";
  ok(name+" helper rejects",!GeneralAppJdSearchForm.observedHeader(c,query,submit,TEXT));
  ok(name+" original boolean cannot bypass",!GeneralAppJdSearchForm.controlsAllowed(c,query,submit,TEXT,true));
  Throwable denied=null;try{submit(c,submit);}catch(Throwable e){denied=e;}
  ok(name+" production submit rejects",denied!=null);
 }
 static GeneralAppReadTaskResult.Progress progress()throws Exception{
  GeneralAppReadTaskResult.Progress p=new GeneralAppReadTaskResult.Progress(fixture.getString("task"),fixture.getString("owner"),before.getString("owner_sha256"));
  p.bindSelected(selectedTarget,selectedTarget.installation,before.getString("generation"),before.getString("authorization_sha256"),before.getInt("display_id"),before.getJSONObject("literal_read_result").getLong("original_deadline_elapsed_ms"));
  p.accepted(before,typed,TEXT);return p;
 }
 static void consumer(boolean candidate)throws Exception{
  for(JSONObject c:new JSONObject[]{one,two}){
   String button=id(c,"0/1/3");
   if(candidate){
    JSONObject accepted=submit(c,button);
    ok("actual consumer binds only current submit "+c.getString("observation_id"),button.equals(accepted.getString("submit_node_id"))
      &&id(c,"0/1/0").equals(accepted.getString("query_node_id"))&&typed.getString("attempt_id").equals(accepted.getString("query_attempt_id"))
      &&!accepted.getBoolean("grants_action_authority")&&!accepted.getBoolean("result_surface_verified"));
   }else deny("readback-only production rejects auxiliary controls "+c.getString("observation_id"),"JD_QUERY_OTHER_FORM_CONTROL",()->submit(c,button));
  }
  GeneralAppReadTaskResult.Progress p=progress();JSONObject receipt=click(one,id(one,"0/1/3"));p.accepted(one,receipt,"");
  JSONObject fresh=copy(one);long returned=receipt.getLong("finished_elapsed_ms");
  fresh.put("observation_id","22222222333333334444555555555555").put("started_elapsed_ms",returned+1).put("finished_elapsed_ms",returned+20);
  JSONObject result=p.inspect(fresh,returned+25,false);
  JSONObject state=result.getJSONObject("literal_postcondition").getJSONObject("jd_query_progress");
  ok("actual Progress synthetic accepted submit binding",state.getBoolean("submit_accepted_and_bound")==candidate
    &&state.getBoolean("fresh_current_read_after_submit")==candidate);
  ok("actual Progress never synthesizes search result",!result.getBoolean("verified")&&!state.getBoolean("result_surface_verified"));
  deny("original Progress rejects repeat receipt","GENERAL_READ_RETURN_BINDING",()->p.accepted(one,receipt,""));
 }
 static final class Admission {
  final GeneralAppSession.Run run=(GeneralAppSession.Run)alloc(GeneralAppSession.Run.class);
  final GeneralAppResource resource=(GeneralAppResource)alloc(GeneralAppResource.class);
  final GeneralAppHcsnJdQuery.Request request=(GeneralAppHcsnJdQuery.Request)alloc(GeneralAppHcsnJdQuery.Request.class);
  final GeneralAppObservation view=(GeneralAppObservation)alloc(GeneralAppObservation.class);
  final LocalInference.CurrentTask task=(LocalInference.CurrentTask)alloc(LocalInference.CurrentTask.class);
  final Class<?> selectedClass=Class.forName("org.trillionnium.hepta.local.GeneralAppHcsnJdQuery$Selected");
  final Object selected=alloc(selectedClass),choice=alloc(Class.forName("org.trillionnium.hepta.local.GeneralAppHcsnJdQuery$Choice"));
  final ActionDecision action;
  final long now=one.getLong("finished_elapsed_ms")+100;
  final long work=before.getJSONObject("literal_read_result").getLong("original_deadline_elapsed_ms");
  Admission()throws Exception{
   action=ActionDecision.parse(new JSONObject().put("action","click").put("observation_id",one.getString("observation_id"))
      .put("package","com.jingdong.app.mall").put("node_label","搜索").put("node_id",id(one,"0/1/3")).toString(),ActionDecision.EXPLICIT_READ_ACTION_SCHEMA);
   Class<?> kind=Class.forName("org.trillionnium.hepta.local.GeneralAppHcsnJdQuery$Kind");Object search=null;for(Object e:kind.getEnumConstants())if("SEARCH".equals(e.toString()))search=e;
   set(choice,"kind",search);set(selected,"choice",choice);set(selected,"source",view);set(selected,"action",action);set(selected,"modelRunId",MID);
   set(selected,"deadline",one.getLong("finished_elapsed_ms")+1500);
   set(view,"run",run);set(view,"started",one.getLong("started_elapsed_ms"));set(view,"completed",one.getLong("finished_elapsed_ms"));
   set(resource,"expires",work+30000);set(run,"resource",resource);set(run,"hcsnJdRequest",request);
   set(task,"taskDeadlineElapsedMillis",work);set(request,"originalTask",task);set(request,"resource",resource);
   set(request,"run",run);set(request,"thread",Thread.currentThread());set(request,"pending",selected);android.os.SystemClock.now=now;
  }
  void admit(long at)throws Exception{invoke(request,request.getClass(),"admitDispatch",new Class<?>[]{selectedClass,long.class},selected,at);}
  void guard(GeneralAppObservation source,ActionDecision action,String model)throws Exception{invoke(request,request.getClass(),"requireOriginState",new Class<?>[]{GeneralAppObservation.class,ActionDecision.class,String.class,boolean.class},source,action,model,true);}
 }
 static void authority()throws Exception{
  Admission a=new Admission();a.admit(a.now);long limit=(Long)get(a.request,"dispatchPreparationDeadline");a.guard(a.view,a.action,MID);
  ok("original dispatch deadline remains bounded",limit>a.now&&limit<=a.work&&limit<=(Long)get(a.resource,"expires"));
  deny("original dispatch cannot admit selection twice","ONE_CURRENT_TYPED_DISPATCH",()->a.admit(a.now));
  ActionDecision clear=ActionDecision.parse(new JSONObject().put("action","click").put("observation_id",one.getString("observation_id"))
    .put("package","com.jingdong.app.mall").put("node_label","清除").put("node_id",id(one,"0/1/1")).toString(),ActionDecision.EXPLICIT_READ_ACTION_SCHEMA);
  deny("unselected clear action fails original live origin","LIVE_TYPED_PROPOSAL_ORIGIN",()->a.guard(a.view,clear,MID));
  ActionDecision photo=ActionDecision.parse(new JSONObject().put("action","click").put("observation_id",one.getString("observation_id"))
    .put("package","com.jingdong.app.mall").put("node_label","拍照购").put("node_id",id(one,"0/1/2")).toString(),ActionDecision.EXPLICIT_READ_ACTION_SCHEMA);
  deny("unselected photo action fails original live origin","LIVE_TYPED_PROPOSAL_ORIGIN",()->a.guard(a.view,photo,MID));
  deny("different model fails original live origin","LIVE_TYPED_PROPOSAL_ORIGIN",()->a.guard(a.view,a.action,"22222222333333334444555555555555"));
  GeneralAppObservation copy=(GeneralAppObservation)alloc(GeneralAppObservation.class);set(copy,"run",a.run);
  deny("serialized view copy is not live source","LIVE_TYPED_PROPOSAL_ORIGIN",()->a.guard(copy,a.action,MID));
  android.os.SystemClock.now=limit;deny("original dispatch deadline expires","DISPATCH_PREPARATION_EXPIRED",()->a.guard(a.view,a.action,MID));
  Admission late=new Admission();deny("expired model selection cannot be admitted","ONE_CURRENT_TYPED_DISPATCH",()->late.admit((Long)get(late.selected,"deadline")));
  GeneralAppSession.DispatchGate gate=new GeneralAppSession.DispatchGate();GeneralAppSession.DispatchClaim claim=gate.claim(AID);int[] callbacks={0};
  ok("original single claim invokes one synthetic callback",claim.invoke(()->{callbacks[0]++;return true;})&&callbacks[0]==1);
  deny("original consumed claim rejects replay","already consumed",()->claim.invoke(()->{callbacks[0]++;return true;}));
  ok("no second synthetic callback",callbacks[0]==1);
 }
 public static void main(String[] args)throws Exception{
  fixture=new JSONObject(new String(Files.readAllBytes(Paths.get(args[0])),StandardCharsets.UTF_8));JSONObject values=fixture.getJSONObject("values");
  before=values.getJSONObject("before");typed=values.getJSONObject("returned");one=values.getJSONObject("after1");two=values.getJSONObject("after2");
  selectedTarget=GeneralAppTarget.fromWire(new JSONObject(new String(Files.readAllBytes(Paths.get(args[2])),StandardCharsets.UTF_8)).getString("choice_wire"));
  Class<?> jd=Class.forName("org.trillionnium.hepta.local.GeneralAppReadTaskResult$JdSearch");
  submitMethod=jd.getDeclaredMethod("submit",String.class,String.class,JSONObject.class,JSONObject.class,JSONObject.class,JSONObject.class);submitMethod.setAccessible(true);
  boolean candidate="candidate".equals(args[1]);consumer(candidate);
  if(candidate){
   for(JSONObject c:new JSONObject[]{one,two}){
    String original=c.toString();
    ok("actual complete observed form "+c.getString("observation_id"),GeneralAppJdSearchForm.observedHeader(c,id(c,"0/1/0"),id(c,"0/1/3"),TEXT));
    ok("current form permits only original search candidate "+c.getString("observation_id"),GeneralAppJdSearchForm.controlsAllowed(c,id(c,"0/1/0"),id(c,"0/1/3"),TEXT,false));
    ok("form recognition leaves evidence immutable",original.equals(c.toString()));
    ok("clear never becomes search candidate",!GeneralAppJdSearchForm.observedHeader(c,id(c,"0/1/0"),id(c,"0/1/1"),TEXT));
    ok("photo never becomes search candidate",!GeneralAppJdSearchForm.observedHeader(c,id(c,"0/1/0"),id(c,"0/1/2"),TEXT));
   }
   deny("production consumer rejects clear click","JD_QUERY_ORDINARY_SUBMIT",()->submit(one,id(one,"0/1/1")));
   deny("production consumer rejects photo click","JD_QUERY_ORDINARY_SUBMIT",()->submit(one,id(one,"0/1/2")));
   rejectForm("clear semantic changed",c->row(c,"0/1/1").put("description","付款"));
   rejectForm("photo semantic changed",c->row(c,"0/1/2").put("description","确认购买"));
   rejectForm("clear resource changed",c->row(c,"0/1/1").put("resource","unknown"));
   rejectForm("photo resource changed",c->row(c,"0/1/2").put("resource","unknown"));
   rejectForm("clear class changed",c->row(c,"0/1/1").put("class","android.widget.Button"));
   rejectForm("photo class changed",c->row(c,"0/1/2").put("class","android.widget.Button"));
   rejectForm("clear text added",c->row(c,"0/1/1").put("text","unknown"));
   rejectForm("photo text added",c->row(c,"0/1/2").put("text","unknown"));
   rejectForm("clear hint added",c->row(c,"0/1/1").put("hint","unknown"));
   rejectForm("photo hint added",c->row(c,"0/1/2").put("hint","unknown"));
   rejectForm("clear disabled",c->row(c,"0/1/1").put("enabled",false));
   rejectForm("photo hidden",c->row(c,"0/1/2").put("visible",false));
   rejectForm("clear editable",c->row(c,"0/1/1").put("editable",true));
   rejectForm("photo editable",c->row(c,"0/1/2").put("editable",true));
   rejectForm("clear password",c->row(c,"0/1/1").put("password",true));
   rejectForm("photo focused",c->row(c,"0/1/2").put("focused",true));
   rejectForm("clear selected",c->row(c,"0/1/1").put("selected",true));
   rejectForm("photo checkable",c->row(c,"0/1/2").put("checkable",true));
   rejectForm("clear action added",c->row(c,"0/1/1").getJSONArray("actions").put(2097152));
   rejectForm("photo action removed",c->row(c,"0/1/2").put("actions",new JSONArray().put(16)));
   rejectForm("clear duplicate action",c->row(c,"0/1/1").getJSONArray("actions").put(16));
   rejectForm("photo child added",c->row(c,"0/1/2").put("children",1));
   rejectForm("clear wrong policy",c->c.getJSONObject("action_policy").put(id(c,"0/1/1"),"human_confirmation_required"));
   rejectForm("photo wrong policy",c->c.getJSONObject("action_policy").put(id(c,"0/1/2"),"ordinary_local_navigation"));
   rejectForm("search wrong policy",c->c.getJSONObject("action_policy").put(id(c,"0/1/3"),"human_confirmation_required"));
   rejectForm("query wrong policy",c->c.getJSONObject("action_policy").put(id(c,"0/1/0"),"ordinary_local_navigation"));
   rejectForm("clear moved after photo",c->row(c,"0/1/1").put("bounds",new JSONArray().put(1000).put(134).put(1090).put(230)));
   rejectForm("photo outside form",c->row(c,"0/1/2").put("bounds",new JSONArray().put(0).put(0).put(100).put(100)));
   rejectForm("unknown form child",c->{JSONObject n=copy(row(c,"0/1/1"));n.put("id","n1000").put("path","0/1/4");c.getJSONArray("nodes").put(n);});
   rejectForm("unknown form grandchild",c->{JSONObject n=copy(row(c,"0/1/1"));n.put("id","n1000").put("parent",id(c,"0/1/2")).put("path","0/1/2/0");c.getJSONArray("nodes").put(n);});
   rejectForm("extra form child count",c->row(c,"0/1").put("children",5));
   rejectForm("form resource changed",c->row(c,"0/1").put("resource","unknown"));
   rejectForm("form clickable",c->row(c,"0/1").put("clickable",true));
   rejectForm("both auxiliary click flags removed",c->{row(c,"0/1/1").put("clickable",false);row(c,"0/1/2").put("clickable",false);});
   rejectForm("query literal changed",c->row(c,"0/1/0").put("text","different"));
   rejectForm("query description changed",c->row(c,"0/1/0").put("description","different"));
   rejectForm("search semantic changed",c->row(c,"0/1/3").put("text","下单"));
   rejectForm("search resource changed",c->row(c,"0/1/3").put("resource","unknown"));
   rejectForm("search not offered",c->{JSONArray a=new JSONArray();for(int i=0;i<c.getJSONArray("click_nodes").length();i++){String x=c.getJSONArray("click_nodes").getString(i);if(!id(c,"0/1/3").equals(x))a.put(x);}c.put("click_nodes",a);});
   rejectForm("auth page",c->c.getJSONObject("ordinary_authentication_surface_restriction").put("authentication_page",true));
   rejectForm("authentication owner changed",c->c.getJSONObject("ordinary_authentication_surface_restriction").put("owner_sha256","foreign"));
   rejectForm("physical display",c->c.put("display_id",0));
   rejectForm("incomplete observation",c->c.put("complete",false));
   rejectForm("physical input evidence",c->c.put("physical_input_count",1));
   JSONObject outside=copy(one);outside.put("target_sha256","outside");
   ok("new adapter grants no extension for unknown installation",!GeneralAppJdSearchForm.observedHeader(outside,"n6","n9",TEXT)&&!GeneralAppJdSearchForm.controlsAllowed(outside,"n6","n9",TEXT,false));
   ok("unrelated installation retains only preexisting pure form rule",GeneralAppJdSearchForm.controlsAllowed(outside,"n6","n9",TEXT,true));
   authority();
  }
  System.out.println(new JSONObject().put("schema","hepta.jd022.observed-form-regression.v1").put("pass",true).put("mode",args[1])
   .put("check_count",checks.length()).put("checks",checks).put("phone_calls",0).put("synthetic_host_receipts_only",true)
   .put("device_e2e_qualified",false).put("current_device_task_success_rewritten",false).put("search_result_claimed",false)
   .put("full_live_searchButtons_path_executed",false));
 }
}
