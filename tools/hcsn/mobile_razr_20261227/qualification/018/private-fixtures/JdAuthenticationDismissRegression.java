package org.trillionnium.hepta.local;
import java.lang.reflect.*;
import java.nio.file.*;
import java.nio.charset.StandardCharsets;
import java.util.*;
import org.json.*;
import org.trillionnium.hepta.background.*;
/** Actual policy parsers + actual new selector, using the retained task's fixture.
 * No Android input, live ownership claim, model forward or auth operation. */
public final class JdAuthenticationDismissRegression {
 static final JSONArray checks=new JSONArray();static JSONObject original,owner;
 static void check(String n,boolean b)throws Exception {checks.put(new JSONObject().put("name",n).put("pass",b));if(!b)throw new AssertionError(n);}
 static Object alloc(Class<?> c)throws Exception{Class<?> u=Class.forName("sun.misc.Unsafe");Field f=u.getDeclaredField("theUnsafe");f.setAccessible(true);return u.getMethod("allocateInstance",Class.class).invoke(f.get(null),c);}
 static void set(Object o,String n,Object v)throws Exception{for(Class<?> c=o.getClass();c!=null;c=c.getSuperclass())try{Field f=c.getDeclaredField(n);f.setAccessible(true);f.set(o,v);return;}catch(NoSuchFieldException ignored){}throw new NoSuchFieldException(n);}
 static JSONObject read(Path p)throws Exception{return new JSONObject(new String(Files.readAllBytes(p),StandardCharsets.UTF_8));}
 static GeneralAppObservation.Node node(JSONObject j)throws Exception {
  GeneralAppObservation.Node n=(GeneralAppObservation.Node)alloc(GeneralAppObservation.Node.class);
  for(String k:new String[]{"id","path","parent","text","description","hint","resource"})set(n,k,j.optString(k));
  set(n,"clazz",j.getString("class"));set(n,"window",j.getInt("window"));
  for(String k:new String[]{"visible","enabled","clickable","editable","password","checkable","scrollable"})set(n,k,j.getBoolean(k));
  Set<Integer> actions=new TreeSet<>();JSONArray a=j.getJSONArray("actions");for(int i=0;i<a.length();i++)actions.add(a.getInt(i));set(n,"actions",actions);return n;
 }
 static final class F {
  GeneralAppHcsnJdQuery.Request request;GeneralAppObservation view;GeneralAppObservation.Graph graph;
  GeneralAppObservation.Node close;Map<String,GeneralAppObservation.Node> all,clicks;GeneralAppActionPolicy.ReadOnlyLogin read;GeneralAppActionPolicy.AuthenticationSurface auth;
  String text;JSONArray windows,nodes;int display,window,task;String graphSha;
  F()throws Exception{
   JSONObject o=new JSONObject(original.toString());text=owner.getString("owner");windows=o.getJSONArray("window_set");nodes=o.getJSONArray("nodes");
   display=o.getInt("display_id");window=o.getInt("window_id");task=o.getInt("task_id_android");graphSha=o.getString("graph_sha256");
   ProfileInstallation target=ExplicitProfileTarget.fromWire(owner.getString("target_wire"));
   read=GeneralAppActionPolicy.ReadOnlyLogin.inspect(true,text,o.getString("owner_sha256"),o.getString("package"),display,window,task,windows,nodes,graphSha);
   auth=GeneralAppActionPolicy.AuthenticationSurface.inspect(text,o.getString("owner_sha256"),o.getString("task_id"),o.getString("generation"),o.getString("authorization_sha256"),target,display,window,task,windows,nodes,graphSha);
   GeneralAppSession.Run run=(GeneralAppSession.Run)alloc(GeneralAppSession.Run.class);set(run,"task",o.getString("task_id"));
   GeneralAppResource resource=(GeneralAppResource)alloc(GeneralAppResource.class);set(resource,"generation",o.getString("generation"));set(resource,"display",display);
   request=(GeneralAppHcsnJdQuery.Request)alloc(GeneralAppHcsnJdQuery.Request.class);set(request,"run",run);set(request,"resource",resource);
   set(request,"owner",GeneralAppJdReadOnlyRequest.parseSearch(text,o.getString("package")));set(request,"targetSha",target.sha256);set(request,"authorizationSha",o.getString("authorization_sha256"));
   all=new LinkedHashMap<>();for(int i=0;i<nodes.length();i++){GeneralAppObservation.Node n=node(nodes.getJSONObject(i));all.put(n.id,n);}
   close=all.get("n2");clicks=new LinkedHashMap<>();JSONArray ids=o.getJSONArray("click_nodes");for(int i=0;i<ids.length();i++)clicks.put(ids.getString(i),all.get(ids.getString(i)));
   GeneralAppWindowSet ws=(GeneralAppWindowSet)alloc(GeneralAppWindowSet.class);set(ws,"sha256",o.getString("window_set_sha256"));
   GeneralAppObservation.Window w=(GeneralAppObservation.Window)alloc(GeneralAppObservation.Window.class);set(w,"id",window);set(w,"display",display);set(w,"task",task);set(w,"set",ws);
   graph=(GeneralAppObservation.Graph)alloc(GeneralAppObservation.Graph.class);set(graph,"run",run);set(graph,"window",w);set(graph,"nodes",all);set(graph,"sha256",graphSha);
   view=(GeneralAppObservation)alloc(GeneralAppObservation.class);set(view,"run",run);set(view,"graph",graph);set(view,"readOnlyLogin",read);set(view,"authenticationSurface",auth);set(view,"clicks",clicks);set(view,"evidence",o);
   Map<String,String> risks=new HashMap<>();JSONObject policy=o.getJSONObject("action_policy");for(Iterator<String> it=policy.keys();it.hasNext();){String k=it.next();risks.put(k,policy.getString(k));}set(view,"risks",risks);
  }
  boolean accepts(GeneralAppObservation.Node n)throws Exception{
   Method m=request.getClass().getDeclaredMethod("authenticationDismissNode",GeneralAppObservation.class,GeneralAppObservation.Node.class);m.setAccessible(true);
   return(Boolean)m.invoke(request,view,n);
  }
 }
 static void positive()throws Exception{
  F f=new F();check("actual original policy parsers identify authentication",f.read.active&&f.auth.active);
  check("existing readonly policy already allows close",f.read.policy("n2","click",GeneralAppActionPolicy.Verdict.ALLOW)==GeneralAppActionPolicy.Verdict.ALLOW);
  check("existing ordinary policy already allows close",f.auth.policy("n2","click",GeneralAppActionPolicy.Verdict.ALLOW)==GeneralAppActionPolicy.Verdict.ALLOW);
  GeneralAppObservation.requireFinalReadOnlyAction(true,f.text,original.getString("owner_sha256"),original.getString("package"),f.display,f.window,f.task,f.windows,f.nodes,f.graphSha,"n2","click",GeneralAppActionPolicy.Verdict.ALLOW);
  check("original final readonly inspection allows exact close",true);
  check("actual new selector admits the same current node",f.accepts(f.close));
  for(GeneralAppObservation.Node n:f.all.values())if(n!=f.close)check("other original node refused "+n.id,!f.accepts(n));
  JSONArray denied=f.read.evidence().getJSONArray("denied_authentication_nodes");
  for(int i=0;i<denied.length();i++){
   String id=denied.getString(i);
   check("credential/auth node click denied "+id,blocked(f.read.policy(id,"click",GeneralAppActionPolicy.Verdict.ALLOW)));
   check("credential/auth node type denied "+id,blocked(f.read.policy(id,"type",GeneralAppActionPolicy.Verdict.ALLOW)));
  }
  Class<?> kind=Class.forName("org.trillionnium.hepta.local.GeneralAppHcsnJdQuery$Kind");Object auth=Enum.valueOf((Class)kind,"DISMISS_AUTHENTICATION");Field head=kind.getDeclaredField("head");head.setAccessible(true);
  check("new role only numeric click head21",head.getInt(auth)==21);
  check("old role ordinals retained",((Enum)Enum.valueOf((Class)kind,"OPEN_SEARCH")).ordinal()==1&&((Enum)Enum.valueOf((Class)kind,"TYPE_QUERY")).ordinal()==2&&((Enum)Enum.valueOf((Class)kind,"SEARCH")).ordinal()==3);
 }
 static boolean blocked(GeneralAppActionPolicy.Verdict v){return v!=GeneralAppActionPolicy.Verdict.ALLOW&&v!=GeneralAppActionPolicy.Verdict.CONFIRM;}
 static void negative()throws Exception {
  for(String field:new String[]{"visible","enabled","clickable","editable","password","checkable"}){
   F f=new F();set(f.close,field,field.equals("editable")||field.equals("password")||field.equals("checkable"));check("node flag "+field+" refused",!f.accepts(f.close));
  }
  for(String field:new String[]{"resource","description","clazz","text","hint"}){
   F f=new F();set(f.close,field,"登录");check("node semantic "+field+" refused",!f.accepts(f.close));
  }
  for(String mode:new String[]{"foreign-object","not-clickable-map","wrong-window","closed","no-click-action","text-action","read-inactive","not-readonly","auth-inactive","read-dismiss-empty","read-dismiss-ambiguous","auth-dismiss-empty","auth-dismiss-ambiguous","denied-close"}){
   F f=new F();GeneralAppObservation.Node n=f.close;
   if(mode.equals("foreign-object"))n=node(f.nodes.getJSONObject(1));
   if(mode.equals("not-clickable-map"))f.clicks.clear();
   if(mode.equals("wrong-window"))set(n,"window",f.window+1);
   if(mode.equals("closed"))set(f.graph,"closed",true);
   if(mode.equals("no-click-action"))set(n,"actions",new TreeSet<Integer>());
   if(mode.equals("text-action"))set(n,"actions",new TreeSet<Integer>(Arrays.asList(16,2097152)));
   if(mode.equals("read-inactive"))set(f.read,"active",false);
   if(mode.equals("not-readonly"))set(f.read,"readOnly",false);
   if(mode.equals("auth-inactive"))set(f.auth,"active",false);
   if(mode.equals("read-dismiss-empty"))set(f.read,"dismiss",Collections.emptySet());
   if(mode.equals("auth-dismiss-empty"))set(f.auth,"dismiss",Collections.emptySet());
   if(mode.equals("read-dismiss-ambiguous"))set(f.read,"dismiss",new TreeSet<String>(Arrays.asList("n2","n10")));
   if(mode.equals("auth-dismiss-ambiguous"))set(f.auth,"dismiss",new TreeSet<String>(Arrays.asList("n2","n10")));
   if(mode.equals("denied-close"))set(f.read,"denied",Collections.singleton("n2"));
   check(mode+" refused",!f.accepts(n));
  }
  for(String field:new String[]{"owner","graph","windows"}){
   F f=new F();set(f.read,field,"changed");check("readonly policy "+field+" mismatch refused",!f.accepts(f.close));
  }
  for(String field:new String[]{"owner","graph","windows","task","generation","authorization","target","pkg"}){
   F f=new F();set(f.auth,field,"changed");check("ordinary policy "+field+" mismatch refused",!f.accepts(f.close));
  }
  for(String field:new String[]{"display","window","androidTask"}){
   F f=new F();set(f.auth,field,0);check("ordinary policy "+field+" mismatch refused",!f.accepts(f.close));
  }
 }
 static void presentation()throws Exception {
  String code="HCSN_JD_CURRENT_EXPLICIT_LOGIN_CLOSE_UNAVAILABLE";
  String message="京东后台工作配置停在登录页，无法继续访客搜索。";
  check("exact failure code has bounded readable mapping",message.equals(GeneralAppHcsnJdQuery.failureMessage(code)));
  check("unrelated identity errors retain their original code",GeneralAppHcsnJdQuery.failureMessage("HCSN_JD_REAL_OWNED_AX_OBSERVATION")==null);
  check("success has no login error",GeneralAppHcsnJdQuery.failureCode(null)==null&&GeneralAppHcsnJdQuery.failureMessage(null)==null);
  Method need=GeneralAppHcsnJdQuery.class.getDeclaredMethod("need",boolean.class,String.class);need.setAccessible(true);
  try{need.invoke(null,false,"CURRENT_EXPLICIT_LOGIN_CLOSE_UNAVAILABLE");throw new AssertionError("missing refusal");}
  catch(InvocationTargetException e){check("actual exception retains code and readable explanation",e.getCause() instanceof IllegalStateException&&(code+"\n"+message).equals(e.getCause().getMessage()));}
  check("structured error code excludes presentation",code.equals(GeneralAppHcsnJdQuery.failureCode(code+"\n"+message)));
 }
 public static void main(String[] args)throws Exception {
  Path p=Paths.get(args[0]);original=read(p.resolve("ORIGINAL-OBSERVATION.json"));owner=read(p.resolve("TASK-OWNER.json"));
  positive();negative();presentation();
  System.out.println(new JSONObject().put("pass",true).put("checks",checks).put("check_count",checks.length()).put("production_class_source",GeneralAppHcsnJdQuery.class.getProtectionDomain().getCodeSource().getLocation().toString()).put("policy_class_source",GeneralAppActionPolicy.class.getProtectionDomain().getCodeSource().getLocation().toString()).put("phone_calls",0).put("input_or_authentication_performed",false).put("phone_success_claimed",false));
 }
}
