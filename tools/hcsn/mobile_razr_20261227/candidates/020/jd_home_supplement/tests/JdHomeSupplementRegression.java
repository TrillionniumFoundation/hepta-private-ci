package org.trillionnium.hepta.local;
import java.lang.reflect.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.security.MessageDigest;
import java.util.*;
import org.json.*;
import org.trillionnium.hepta.background.*;

/** Actual retained Node/Menu/Projection/Navigation classes, with HOST live-object fixtures.
 * Original phone JSON is immutable input; no input, capture, model, or full Run is executed. */
public final class JdHomeSupplementRegression {
 static final JSONArray checks=new JSONArray();
 static JSONObject owner,oldA,fresh,oldB;static boolean candidate;
 static final Object unsafe;static final Method allocator;
 static {try{Class<?> c=Class.forName("sun.misc.Unsafe");Field f=c.getDeclaredField("theUnsafe");f.setAccessible(true);unsafe=f.get(null);allocator=c.getMethod("allocateInstance",Class.class);}catch(Exception e){throw new ExceptionInInitializerError(e);}}
 interface Edit {void apply(JSONObject j)throws Exception;}
 interface Work {void run()throws Exception;}
 static Object alloc(Class<?> c)throws Exception{return allocator.invoke(unsafe,c);}
 static Field field(Class<?> c,String n)throws Exception{for(;c!=null;c=c.getSuperclass())try{Field f=c.getDeclaredField(n);f.setAccessible(true);return f;}catch(NoSuchFieldException ignored){}throw new NoSuchFieldException(n);}
 static void set(Object o,String n,Object v)throws Exception{field(o.getClass(),n).set(o,v);}
 static Object get(Object o,String n)throws Exception{return field(o.getClass(),n).get(o);}
 static void ok(String n,boolean p)throws Exception{checks.put(new JSONObject().put("name",n).put("pass",p));if(!p)throw new AssertionError(n);}
 static String sha(byte[] b)throws Exception{StringBuilder s=new StringBuilder();for(byte x:MessageDigest.getInstance("SHA-256").digest(b))s.append(String.format("%02x",x&255));return s.toString();}
 static JSONObject read(Path p,String digest)throws Exception{byte[] b=Files.readAllBytes(p);ok("original bytes pinned "+p.getFileName(),sha(b).equals(digest));return new JSONObject(new String(b,StandardCharsets.UTF_8));}
 static String repeat(String s,int n){StringBuilder b=new StringBuilder();for(int i=0;i<n;i++)b.append(s);return b.toString();}
 static String zeros(int n){return repeat("0",n);}
 static JSONObject copy(JSONObject j)throws Exception{return new JSONObject(j.toString());}
 static JSONObject node(JSONObject o,String id)throws Exception{JSONArray a=o.getJSONArray("nodes");for(int i=0;i<a.length();i++){JSONObject n=a.getJSONObject(i);if(id.equals(n.getString("id")))return n;}throw new IllegalArgumentException(id);}
 static GeneralAppObservation.Node liveNode(JSONObject j)throws Exception{
  GeneralAppObservation.Node n=(GeneralAppObservation.Node)alloc(GeneralAppObservation.Node.class);
  for(String k:new String[]{"id","path","parent","text","description","hint","resource"})set(n,k,j.getString(k));
  set(n,"clazz",j.getString("class"));set(n,"children",j.getInt("children"));set(n,"window",j.getInt("window"));
  for(String k:new String[]{"visible","enabled","clickable","editable","password","scrollable","heading","collection","focused","selected","checkable","checked"})set(n,k,j.getBoolean(k));
  set(n,"showingHintText",j.getBoolean("showing_hint_text"));
  Object rect=alloc(android.graphics.Rect.class);JSONArray bounds=j.getJSONArray("bounds");
  String[] names={"left","top","right","bottom"};for(int i=0;i<4;i++)set(rect,names[i],bounds.getInt(i));set(n,"bounds",rect);
  Set<Integer> actions=new TreeSet<>();JSONArray a=j.getJSONArray("actions");for(int i=0;i<a.length();i++)actions.add(a.getInt(i));set(n,"actions",actions);
  set(n,"fingerprint",n.json().toString());return n;
 }
 static final class F {
  final JSONObject raw;final GeneralAppSession.Run run;final GeneralAppResource resource;
  final GeneralAppObservation.Graph graph;final GeneralAppObservation.Window window;
  final Map<String,GeneralAppObservation.Node> nodes=new LinkedHashMap<>();
  final ProfileInstallation target;final Object intent,authorization,selection;
  final String text;final Set<String> offered=new TreeSet<>();
  F(JSONObject original)throws Exception{
   raw=copy(original);text=owner.getString("owner");target=ExplicitProfileTarget.fromWire(owner.getString("target_wire"));
   run=(GeneralAppSession.Run)alloc(GeneralAppSession.Run.class);resource=(GeneralAppResource)alloc(GeneralAppResource.class);
   intent=alloc(field(run.getClass(),"intent").getType());set(intent,"owner",text);set(intent,"ownerSha256",raw.getString("owner_sha256"));
   authorization=alloc(field(run.getClass(),"authorization").getType());set(authorization,"instructionSha256",raw.getString("owner_sha256"));set(authorization,"sha256",raw.getString("authorization_sha256"));
   selection=alloc(field(resource.getClass(),"selected").getType());set(selection,"target",target);set(resource,"selected",selection);
   set(resource,"task",raw.getString("task_id"));set(resource,"generation",raw.getString("generation"));set(resource,"display",raw.getInt("display_id"));
   set(run,"task",raw.getString("task_id"));set(run,"resource",resource);set(run,"intent",intent);set(run,"authorization",authorization);
   JSONArray input=raw.getJSONArray("nodes");for(int i=0;i<input.length();i++){GeneralAppObservation.Node n=liveNode(input.getJSONObject(i));if(nodes.put(n.id,n)!=null)throw new IllegalArgumentException("duplicate fixture id");}
   GeneralAppWindowSet ws=GeneralAppWindowSet.checked(raw.getJSONArray("window_set"),raw.getInt("display_id"),target.packageName);
   window=(GeneralAppObservation.Window)alloc(GeneralAppObservation.Window.class);
   set(window,"set",ws);set(window,"meta",ws.canonical);set(window,"id",raw.getInt("window_id"));set(window,"task",raw.getInt("task_id_android"));set(window,"display",raw.getInt("display_id"));
   graph=(GeneralAppObservation.Graph)alloc(GeneralAppObservation.Graph.class);set(graph,"run",run);set(graph,"window",window);set(graph,"nodes",nodes);
   set(graph,"sha256",GeneralAppContract.sha((ws.canonical+"\n"+graph.json().toString()).getBytes(StandardCharsets.UTF_8)));
   for(GeneralAppObservation.Node n:nodes.values()){
    String s=n.semantic(nodes);
    if(n.visible&&n.enabled&&!n.password&&n.clickable&&n.actions.contains(16)&&!ObservedTargetLabels.project(s).isEmpty()
      &&GeneralAppAutonomousClickMenu.keep(GeneralAppActionPolicy.Verdict.CONFIRM,n.children,s,n.text,n.description,n.hint,n.resource)
      &&GeneralAppAutonomousClickMenu.keepGrounded(GeneralAppActionPolicy.Verdict.CONFIRM,false,false,text,target.packageName,s,n.hint,n.resource,n.password,false))
      offered.add(n.id);
   }
  }
  GeneralAppObservation.Node region(){return nodes.get("n63");}
  GeneralAppJdHomeProjection projection()throws Exception{return GeneralAppJdHomeProjection.inspect(text,target,graph.json(),window.id,offered);}
  GeneralAppJdSearchBarNavigation navigation(){return GeneralAppJdSearchBarNavigation.inspect(run,graph,offered);}
 }
 static void unchangedLegacy()throws Exception{
  for(JSONObject raw:new JSONObject[]{oldA,oldB}) {
   F f=new F(raw);String label=node(raw,"n82").getString("text");
   ok("old live graph matches original "+raw.getString("observation_id"),f.graph.sha256.equals(raw.getString("graph_sha256")));
   ok("single-child semantic unchanged "+label,label.equals(f.region().semantic(f.nodes)));
   GeneralAppJdHomeProjection p=f.projection();ok("single-child original projection unchanged "+label,p!=null&&"n63".equals(p.textId)&&"n65".equals(p.buttonId)&&label.equals(p.shownText));
   ok("single-child navigation remains accepted "+label,f.navigation()!=null);
  }
 }
 static void currentLayout()throws Exception{
  F f=new F(fresh);String before=f.graph.json().toString(),finger=f.region().fingerprint,hash=f.graph.sha256;
  ok("actual fresh fixture same full original graph",hash.equals(fresh.getString("graph_sha256")));
  ok("actual original failed receipt had no home projection",!fresh.has("jd_home_observed_roles")&&!fresh.has("jd_home_text_navigation"));
  ok("actual fresh region declares two children",f.region().children==2);
  if(!candidate){
   ok("original actual Node loses ambiguous primary label",f.region().semantic(f.nodes).isEmpty());
   ok("original menu does not offer n63",!f.offered.contains("n63"));
   ok("original parser rejects two-label original graph",f.projection()==null);
   ok("original current navigation rejects original graph",f.navigation()==null);return;
  }
  String primary=node(fresh,"n82").getString("text");
  ok("actual patched Node selects primary text only",primary.equals(f.region().semantic(f.nodes)));
  ok("actual unchanged menu keeps primary region",f.offered.contains("n63"));
  GeneralAppJdHomeProjection p=f.projection();
  ok("actual patched projection recognizes exact primary region",p!=null&&"n63".equals(p.textId)&&"0/11/0/1".equals(p.textPath)&&primary.equals(p.shownText));
  ok("right button remains distinct non-editor role","n65".equals(p.buttonId)&&!p.buttonId.equals(p.textId));
  ok("typed readonly query still exact",p.search!=null&&"蓝牙耳机".equals(p.search.query)&&!p.diagnostic);
  GeneralAppJdSearchBarNavigation nav=f.navigation();
  ok("unchanged actual navigation accepts current original graph",nav!=null);
  ok("unchanged current requires original live target",nav.current(f.run,f.graph,f.region())==nav);
  ok("navigation only allows actual click",nav.allows(f.text,f.target.packageName,"click",primary,"","",false));
  ok("navigation does not grant typing",!nav.allows(f.text,f.target.packageName,"type",primary,"","",false));
  ok("original action policy admits only typed current navigation",
   GeneralAppActionPolicy.classify(f.text,f.target.packageName,"click",primary,"","",false,false,nav)==GeneralAppActionPolicy.Verdict.ALLOW);
  F last=new F(fresh);set(last.graph,"run",f.run);
  nav.requireFinal(f.run,f.graph,f.region(),last.graph,last.region());
  ok("unchanged final role guard accepts separate matching complete graph",true);
  ok("all original nodes and fingerprint retained",before.equals(f.graph.json().toString())&&finger.equals(f.region().fingerprint)&&hash.equals(f.graph.sha256));
  ok("passive secondary not offered as independent action",!f.offered.contains("n83"));
  Map<String,String> labels=new LinkedHashMap<>();for(String id:f.offered)labels.put(id,f.nodes.get(id).semantic(f.nodes));p.project(labels);
  ok("original projection labels only primary and right roles",labels.get("n63").contains(primary)&&labels.get("n65").contains("不是编辑框"));
 }
 static void mutated(String name,Edit edit)throws Exception{
  JSONObject j=copy(fresh);edit.apply(j);F f=new F(j);
  ok(name+" original projection refuses",f.projection()==null);
  ok(name+" original navigation refuses",f.navigation()==null);
 }

 static void negatives()throws Exception{
  for(String k:new String[]{"clickable","editable","password","scrollable","heading","collection","focused","selected","checkable","checked","showing_hint_text"})
   mutated("secondary "+k,j->node(j,"n83").put(k,true));
  for(String k:new String[]{"visible","enabled"})mutated("secondary "+k,j->node(j,"n83").put(k,false));
  for(int action:new int[]{16,32,2097152,4096,16908349,999999})
   mutated("secondary interaction action "+action,j->node(j,"n83").getJSONArray("actions").put(action));
  for(String k:new String[]{"description","hint","resource"})
   mutated("secondary nonempty "+k,j->node(j,"n83").put(k,"other"));
  mutated("secondary button class",j->node(j,"n83").put("class","android.widget.Button"));
  mutated("secondary declared descendants",j->node(j,"n83").put("children",1));
  mutated("secondary empty text",j->node(j,"n83").put("text",""));
  mutated("secondary control text",j->node(j,"n83").put("text","bad\ntext"));
  mutated("secondary text format control",j->node(j,"n83").put("text","bad\u202etext"));
  mutated("secondary equals primary",j->node(j,"n83").put("text",node(j,"n82").getString("text")));
  mutated("secondary wrong parent",j->node(j,"n83").put("parent","n65"));
  mutated("secondary duplicate path",j->node(j,"n83").put("path",node(j,"n82").getString("path")));
  mutated("secondary cross-window",j->node(j,"n83").put("window",j.getInt("window_id")+1));
  mutated("primary changed description",j->node(j,"n82").put("description","other"));
  mutated("primary independently clickable",j->node(j,"n82").put("clickable",true).getJSONArray("actions").put(16));
  mutated("primary no longer a leaf",j->node(j,"n82").put("children",1));
  mutated("primary and secondary overlap",j->node(j,"n83").put("bounds",new JSONArray("[300,311,493,357]")));
  mutated("secondary outside region",j->node(j,"n83").put("bounds",new JSONArray("[361,311,503,357]")));
  mutated("secondary vertically outside primary",j->node(j,"n83").put("bounds",new JSONArray("[361,280,493,357]")));
  mutated("primary region wrong ancestry",j->node(j,"n63").put("parent","n13"));
  mutated("primary region three children",j->node(j,"n63").put("children",3));
  mutated("duplicate search bar",j->{JSONObject n=copy(node(j,"n13"));n.put("id","n999").put("path","0/99");j.getJSONArray("nodes").put(n);});
  mutated("duplicate selected home",j->{JSONArray a=j.getJSONArray("nodes");for(int i=0;i<a.length();i++){JSONObject n=a.getJSONObject(i);if("首页".equals(n.getString("description"))&&n.getBoolean("selected")){JSONObject z=copy(n);z.put("id","n998").put("path","0/98");a.put(z);break;}}});
  mutated("third independent search region",j->{JSONObject n=copy(node(j,"n63"));n.put("id","n997").put("path","0/11/0/4");j.getJSONArray("nodes").put(n);node(j,"n43").put("children",5);});
  mutated("hidden descendant under supplementary leaf",j->{JSONObject n=copy(node(j,"n83"));n.put("id","n996").put("path","0/11/0/1/1/0").put("parent","n83").put("clickable",true).getJSONArray("actions").put(16);j.getJSONArray("nodes").put(n);});
  mutated("scan sibling no longer fixed role",j->node(j,"n62").put("description","支付"));
  mutated("camera sibling no longer fixed role",j->node(j,"n64").put("description","其他"));
  mutated("right search button becomes editor",j->node(j,"n65").put("editable",true));
  mutated("root anchor wrong class",j->node(j,"n1").put("class","android.view.ViewGroup"));
  mutated("cross-window observation selection",j->j.put("window_id",j.getInt("window_id")+1));
  F f=new F(fresh);
  f.offered.remove("n63");ok("missing actual primary offering refuses projection",f.projection()==null);ok("missing primary offering refuses navigation",f.navigation()==null);
  f=new F(fresh);f.offered.remove("n65");ok("missing right role refuses projection",f.projection()==null);ok("missing right role refuses navigation",f.navigation()==null);
  for(String fieldName:new String[]{"fullUid","versionCode","component","packageName","signerSha256","apkHashes"}){
   F g=new F(fresh);
   if(fieldName.equals("fullUid"))set(g.target,fieldName,1010488);
   if(fieldName.equals("versionCode"))set(g.target,fieldName,103169L);
   if(fieldName.equals("component"))set(g.target,fieldName,"com.jingdong.app.mall/Other");
   if(fieldName.equals("packageName"))set(g.target,fieldName,"other.app");
   if(fieldName.equals("signerSha256"))set(g.target,fieldName,new TreeSet<String>(Collections.singleton(zeros(64))));
   if(fieldName.equals("apkHashes")){SortedMap<String,String> x=new TreeMap<>();x.put("base",zeros(64));set(g.target,fieldName,x);}
   ok("label grants no installation authority "+fieldName,g.projection()==null&&g.navigation()==null);
  }
  for(String k:new String[]{"userId","serial"}){
   F g=new F(fresh);Object profile=get(g.target,"profile");set(profile,k,k.equals("userId")?(Object)Integer.valueOf(11):Long.valueOf(11));
   ok("profile identity remains exact "+k,g.projection()==null&&g.navigation()==null);
  }
  f=new F(fresh);ok("unrelated owner cannot obtain home role",GeneralAppJdHomeProjection.inspect("在京东立即支付",f.target,f.graph.json(),f.window.id,f.offered)==null);
  for(String which:new String[]{"resource-display","physical-display-zero","window-display","window-task","graph-run","owner-hash","authorization-owner","graph-sha","node-fingerprint"}){
   F g=new F(fresh);
   if(which.equals("resource-display"))set(g.resource,"display",g.window.display+1);
   if(which.equals("physical-display-zero")){set(g.resource,"display",0);set(g.window,"display",0);}
   if(which.equals("window-display"))set(g.window,"display",g.window.display+1);
   if(which.equals("window-task"))set(g.window,"task",g.window.task+1);
   if(which.equals("graph-run"))set(g.graph,"run",alloc(GeneralAppSession.Run.class));
   if(which.equals("owner-hash"))set(g.intent,"ownerSha256",repeat("a",64));
   if(which.equals("authorization-owner"))set(g.authorization,"instructionSha256",repeat("b",64));
   if(which.equals("graph-sha"))set(g.graph,"sha256",repeat("c",64));
   if(which.equals("node-fingerprint"))set(g.region(),"fingerprint","changed");
   ok("unchanged navigation scope rejects "+which,g.navigation()==null);
  }
  f=new F(fresh);GeneralAppJdSearchBarNavigation nav=f.navigation();
  ok("equal serialized node cannot replace current live object",nav.current(f.run,f.graph,liveNode(node(fresh,"n63")))==null);
  for(String which:new String[]{"task","generation","authorization","target"}){
   F g=new F(fresh);GeneralAppJdSearchBarNavigation n=g.navigation();
   if(which.equals("task"))set(g.run,"task",repeat("1",32));
   if(which.equals("generation"))set(g.resource,"generation","changed");
   if(which.equals("authorization"))set(g.authorization,"sha256",repeat("d",64));
   if(which.equals("target"))set(g.target,"sha256",repeat("e",64));
   ok("unchanged current scope rejects "+which,n.current(g.run,g.graph,g.region())==null);
  }
  F initial=new F(fresh);GeneralAppJdSearchBarNavigation n=initial.navigation();
  JSONObject changed=copy(fresh);node(changed,"n82").put("text","变更推荐词").put("description","变更推荐词");
  F last=new F(changed);set(last.graph,"run",initial.run);boolean denied=false;
  try{n.requireFinal(initial.run,initial.graph,initial.region(),last.graph,last.region());}
  catch(Exception e){denied=e.getMessage().contains("GENERAL_JD_SEARCH_BAR_FINAL_ROLE_CHANGED");}
  ok("unchanged final role refuses a later different primary",denied);
  JSONObject other=copy(fresh);node(other,"n13").put("resource","other.app:id/bar");F generic=new F(other);
  ok("generic unrelated ambiguous child labels remain empty",generic.region().semantic(generic.nodes).isEmpty());
  JSONObject direct=copy(fresh);node(direct,"n63").put("description","direct original label");F directF=new F(direct);
  ok("original direct label precedence unchanged","direct original label".equals(directF.region().semantic(directF.nodes)));
  ok("direct label alone grants no projection",directF.projection()==null);
 }
 public static void main(String[] args)throws Exception{
  candidate="candidate".equals(args[0]);Path d=Paths.get(args[1]);
  owner=read(d.resolve("after-capture-general-03.json"),"ecf6048c2758bdfa2a761c58a0e22cc6cc0c41ef15e6e9a6787d40e6184f6652");
  oldA=read(d.resolve("after-capture-general-14.json"),"5d95062d6948c398cd727d65ad263dacde7e5f98fe45e42a429eb0636201d6ae");
  fresh=read(d.resolve("after-capture-general-15.json"),"b06553360efb294e80c34196a412e828cb2c46c1fde92a0d8e1f9f8093770d9b");
  oldB=read(d.resolve("after-capture-general-16.json"),"efcd6be88fb7a9bb4ab5ca0d4e9b72984c98db52d4fc5e41ced5743e1a742930");
  unchangedLegacy();currentLayout();if(candidate)negatives();
  System.out.println(new JSONObject().put("pass",true).put("check_count",checks.length()).put("checks",checks)
   .put("mode",args[0]).put("node_class_source",GeneralAppObservation.Node.class.getProtectionDomain().getCodeSource().getLocation().toString())
   .put("projection_class_source",GeneralAppJdHomeProjection.class.getProtectionDomain().getCodeSource().getLocation().toString())
   .put("navigation_class_source",GeneralAppJdSearchBarNavigation.class.getProtectionDomain().getCodeSource().getLocation().toString())
   .put("phone_calls",0).put("input_or_model_calls",0).put("full_observation_constructor_executed",false).put("phone_success_claimed",false));
 }
}
