package org.trillionnium.hepta.local;
import java.io.IOException;
import java.lang.reflect.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;
import java.util.concurrent.atomic.AtomicBoolean;
import org.json.*;
import org.trillionnium.hepta.hcsn.HcsnModel;

/** Actual class methods and Gate; live objects/clock are explicit HOST fixtures.
 * Immutable phone bytes are checked by SHA. No full Run, capture, model or phone. */
public final class JdNewRoundRetirementRegression {
 static final String ERROR="GENERAL_APP_ACTION_GENERAL_APP_AX_CONTINUITY_TARGET_STATE_CHANGED";
 static final String ATTEMPT="57d2f100-cf35-4bb0-a5e0-b1f6ae859cc7";
 static final JSONArray checks=new JSONArray();
 static final Object unsafe;static final Method allocate;
 static JSONObject sourceRaw,failedRaw,proposal,dismissProposal,workflow,accepted;
 static boolean candidate;static long firstEarliest,firstLatest,failedFinished,observedReadCost;
 static{try{Class<?> c=Class.forName("sun.misc.Unsafe");Field f=c.getDeclaredField("theUnsafe");f.setAccessible(true);
  unsafe=f.get(null);allocate=c.getMethod("allocateInstance",Class.class);
 }catch(Exception e){throw new ExceptionInInitializerError(e);}}
 interface Work{void run()throws Exception;}
 static Object alloc(Class<?> c)throws Exception{return allocate.invoke(unsafe,c);}
 static Object alloc(String n)throws Exception{return alloc(Class.forName("org.trillionnium.hepta.local."+n));}
 static Field field(Class<?> c,String n)throws Exception{
  for(;c!=null;c=c.getSuperclass())try{Field f=c.getDeclaredField(n);f.setAccessible(true);return f;}catch(NoSuchFieldException e){}
  throw new NoSuchFieldException(n);
 }
 static void set(Object o,String n,Object v)throws Exception{field(o.getClass(),n).set(o,v);}
 static Object get(Object o,String n)throws Exception{return field(o.getClass(),n).get(o);}
 static Object call(Object o,String n,Class<?>[] ts,Object...args)throws Exception{
  Method m=o.getClass().getDeclaredMethod(n,ts);m.setAccessible(true);
  try{return m.invoke(o,args);}catch(InvocationTargetException e){if(e.getCause() instanceof Exception)throw (Exception)e.getCause();throw (Error)e.getCause();}
 }
 static void ok(String n,boolean p)throws Exception{checks.put(new JSONObject().put("name",n).put("pass",p));if(!p)throw new AssertionError(n);}
 static void deny(String n,String code,Work w)throws Exception{
  Exception e=null;try{w.run();}catch(Exception x){e=x;}ok(n,e instanceof IllegalStateException&&e.getMessage().contains(code));
 }
 static float[] floats(JSONArray a)throws Exception{float[] f=new float[a.length()];for(int i=0;i<f.length;i++)f[i]=(float)a.getDouble(i);return f;}
 static Exception stale(String s,boolean root,boolean target,boolean subtree)throws Exception{
  Constructor<?> c=Class.forName("org.trillionnium.hepta.local.GeneralAppObservation$StaleFrame")
   .getDeclaredConstructor(String.class,boolean.class,boolean.class,boolean.class,boolean.class);
  c.setAccessible(true);return (Exception)c.newInstance(s,root,false,target,subtree);
 }
 static JSONObject copy(JSONObject j)throws Exception{return new JSONObject(j.toString());}
 static JSONObject node(JSONObject v,String id)throws Exception{
  JSONArray ns=v.getJSONArray("nodes");for(int i=0;i<ns.length();i++){JSONObject n=ns.getJSONObject(i);if(id.equals(n.optString("id")))return n;}
  throw new AssertionError("original node "+id);
 }
 static ActionDecision action(String observation)throws Exception{
  JSONObject raw=proposal.getJSONObject("typed_proposal"),ordered=new JSONObject();
  for(String k:new String[]{"action","observation_id","package","node_label","node_id"})ordered.put(k,k.equals("observation_id")?observation:raw.get(k));
  return ActionDecision.parse(ordered.toString(),ActionDecision.EXPLICIT_READ_ACTION_SCHEMA);
 }
 static final class Fixture {
  final GeneralAppSession.Run run=(GeneralAppSession.Run)alloc(GeneralAppSession.Run.class);
  final GeneralAppResource resource=(GeneralAppResource)alloc(GeneralAppResource.class);
  final GeneralAppHcsnJdQuery.Request request=(GeneralAppHcsnJdQuery.Request)alloc(GeneralAppHcsnJdQuery.Request.class);
  final GeneralAppObservation source=(GeneralAppObservation)alloc(GeneralAppObservation.class);
  final GeneralAppObservation.Graph graph=(GeneralAppObservation.Graph)alloc(GeneralAppObservation.Graph.class);
  final GeneralAppObservation.Window window=(GeneralAppObservation.Window)alloc(GeneralAppObservation.Window.class);
  final GeneralAppWindowSet windows=(GeneralAppWindowSet)alloc(GeneralAppWindowSet.class);
  final LocalInference.CurrentTask task=(LocalInference.CurrentTask)alloc(LocalInference.CurrentTask.class);
  final GeneralAppSession.DispatchGate gate=new GeneralAppSession.DispatchGate();
  final GeneralAppSession.DispatchGate.UnclaimedBoundary boundary;
  final Class<?> selectedType=Class.forName("org.trillionnium.hepta.local.GeneralAppHcsnJdQuery$Selected");
  final Class<?> kindType=Class.forName("org.trillionnium.hepta.local.GeneralAppHcsnJdQuery$Kind");
  final Object selected=alloc(selectedType),choice=alloc("GeneralAppHcsnJdQuery$Choice"),original;
  final Object owner=alloc("GeneralAppJdReadOnlyRequest$Search"),intent,budget;
  final ActionDecision action=action(sourceRaw.getString("observation_id"));
  final JSONObject failed=copy(failedRaw);final float[] state;
  @SuppressWarnings({"unchecked","rawtypes"}) Object kind(String k){return Enum.valueOf((Class)kindType,k);}
  Fixture(boolean dismissed)throws Exception{
   android.os.SystemClock.now=failedFinished;
   // Explicit Java callback fixture for the already completed prefix only.
   if(dismissed)gate.claim(ATTEMPT).invoke(()->true);
   boundary=gate.unclaimedBoundary();
   set(run,"task",sourceRaw.getString("task_id"));set(run,"resource",resource);set(run,"dispatchGate",gate);
   set(run,"consumedAttempts",new HashSet<String>());set(run,"hcsnJdRequest",request);
   intent=alloc(field(run.getClass(),"intent").getType());budget=alloc(field(intent.getClass(),"budget").getType());
   set(budget,"maxRounds",40);set(intent,"budget",budget);set(run,"intent",intent);
   run.actions=dismissed?1:0;run.modelRounds=dismissed?2:1;if(dismissed)run.consumedAttempts.add(ATTEMPT);
   set(resource,"generation",sourceRaw.getString("generation"));set(resource,"display",sourceRaw.getInt("display_id"));
   set(resource,"expires",failedFinished+500000);set(task,"taskDeadlineElapsedMillis",failedFinished+400000);
   set(source,"run",run);set(source,"graph",graph);set(source,"id",sourceRaw.getString("observation_id"));
   set(source,"started",sourceRaw.getLong("started_elapsed_ms"));set(source,"completed",sourceRaw.getLong("finished_elapsed_ms"));
   set(source,"evidence",copy(sourceRaw));set(graph,"run",run);set(graph,"window",window);set(graph,"sha256",sourceRaw.getString("graph_sha256"));
   set(window,"set",windows);set(window,"id",sourceRaw.getInt("window_id"));set(window,"task",sourceRaw.getInt("task_id_android"));
   set(window,"display",sourceRaw.getInt("display_id"));set(windows,"sha256",sourceRaw.getString("window_set_sha256"));
   set(owner,"ownerSha256",sourceRaw.getString("owner_sha256"));set(choice,"kind",kind("OPEN_SEARCH"));
   set(selected,"choice",choice);set(selected,"source",source);set(selected,"action",action);
   set(selected,"modelRunId",proposal.getString("model_run_id"));set(selected,"deadline",source.completed+1500);
   set(request,"thread",Thread.currentThread());set(request,"run",run);set(request,"resource",resource);
   set(request,"originalTask",task);set(request,"owner",owner);set(request,"targetSha",sourceRaw.getString("target_sha256"));
   set(request,"authorizationSha",sourceRaw.getString("authorization_sha256"));set(request,"pending",selected);
   set(request,"decisions",dismissed?2:1);set(request,"forwards",dismissed?4:2);set(request,"verifiedInputs",dismissed?1:0);
   set(request,"authenticationDismissAttempted",dismissed);
   state=dismissed?floats(dismissProposal.getJSONObject("selected_numeric_candidate").getJSONArray("next_state")):HcsnModel.initialState();set(request,"state",state);
   if(candidate&&dismissed){set(request,"lastVerifiedEffectKind",kind("DISMISS_AUTHENTICATION"));set(request,"lastVerifiedEffectObservation",source);
    set(request,"lastVerifiedEffectAttemptId",ATTEMPT);set(request,"lastVerifiedEffectStateSha",HcsnModel.floatHash(state));}
   Class<?> hc=Class.forName("org.trillionnium.hepta.local.GeneralAppHcsnJdQuery$Request$HomeReadAttempt");
   Constructor<?> h=hc.getDeclaredConstructor(selectedType,boundary.getClass(),long.class,long.class);h.setAccessible(true);
   original=h.newInstance(selected,boundary,firstEarliest,firstEarliest+16000);set(request,"originalHomeRead",original);
  }
  boolean eligible(Exception e)throws Exception{return (Boolean)call(request,"homeNewRoundEligible",new Class<?>[]{GeneralAppObservation.class,selectedType,Exception.class},source,selected,e);}
  boolean legacy(Exception e)throws Exception{return (Boolean)call(request,"homeRecoveryEligible",new Class<?>[]{GeneralAppObservation.class,selectedType,Exception.class},source,selected,e);}
  Object retire(Exception e,long now)throws Exception{return call(request,"retireHomeSelection",new Class<?>[]{GeneralAppObservation.class,selectedType,Exception.class,long.class},source,selected,e,now);}
  boolean current(Object r)throws Exception{return (Boolean)call(request,"retiredHomeStateCurrent",new Class<?>[]{r.getClass()},r);}
  boolean prefix()throws Exception{return (Boolean)call(request,"homeVerifiedPrefixCurrent",new Class<?>[]{GeneralAppObservation.class},source);}
  void same()throws Exception{call(request,"sameHomeTask",new Class<?>[]{GeneralAppObservation.class,JSONObject.class},source,failed);}
  void admit(Object s,long now)throws Exception{call(request,"admitDispatch",new Class<?>[]{selectedType,long.class},s,now);}
 }
 static void originalFacts()throws Exception{
  JSONObject a=node(sourceRaw,"n63"),b=node(failedRaw,"n63");int differences=0;
  ok("original target own-key sets unchanged",a.length()==b.length());
  for(Iterator<String> it=a.keys();it.hasNext();){String k=it.next();if(!String.valueOf(a.get(k)).equals(String.valueOf(b.get(k)))){
   differences++;ok("original n63 change is bounds only","bounds".equals(k));}}
  ok("original n63 exactly one changed own field",differences==1);
  ok("target right bound354to441",a.getJSONArray("bounds").getInt(2)==354&&b.getJSONArray("bounds").getInt(2)==441);
  ok("original recommendation text changed",!sourceRaw.getJSONObject("jd_home_observed_roles").getString("displayed_search_bar_text")
   .equals(failedRaw.getJSONObject("jd_home_observed_roles").getString("displayed_search_bar_text")));
  ok("original phone has only verified auth dismissal",workflow.getInt("actual_gpu_forward_calls")==4&&workflow.getInt("typed_numeric_decisions")==2
   &&workflow.getInt("verified_input_effects")==1&&accepted.getBoolean("accepted")&&accepted.getBoolean("dispatch_attempted")
   &&ATTEMPT.equals(accepted.getString("attempt_id"))&&!accepted.getBoolean("physical_input"));
  ok("dismissal not mislabeled as search",!workflow.getBoolean("goal_verified")&&!workflow.getBoolean("business_success_claimed")
   &&workflow.getBoolean("numeric_branch_pending")&&!workflow.getBoolean("pending_branch_committed")&&ERROR.equals(workflow.getString("failure_code")));
  ok("only dismissal branch committed",workflow.getString("state_sha256").equals(HcsnModel.floatHash(
   floats(dismissProposal.getJSONObject("selected_numeric_candidate").getJSONArray("next_state")))));
  for(String k:new String[]{"ordinary_authentication_surface_restriction","read_only_authentication_restriction"})
   ok("original auth cleared "+k,!sourceRaw.getJSONObject(k).getBoolean("authentication_page")&&!failedRaw.getJSONObject(k).getBoolean("authentication_page"));
  ok("actual source read10972ms",sourceRaw.getLong("finished_elapsed_ms")-sourceRaw.getLong("started_elapsed_ms")==10972);
  ok("actual rejected preparation7206ms",observedReadCost==7206);
 }
 static void admission()throws Exception{
  Exception target=stale(ERROR,false,true,false);Fixture empty=new Fixture(false),f=new Fixture(true);
  ok("zero-input typed proposal retirement eligible",empty.eligible(target));ok("exact verified auth prefix eligible",f.eligible(target));
  ok("plain message cannot mint typed authority",!f.eligible(new IOException(ERROR)));
  ok("wrapped stale cannot mint authority",!f.eligible(new Exception(target)));
  ok("missing target flag refused",!f.eligible(stale(ERROR,false,false,false)));
  ok("root failure excluded",!f.eligible(stale(ERROR,true,true,false)));
  ok("other target reason excluded",!f.eligible(stale("OTHER",false,true,false)));
  ok("subtree identity failure excluded",!f.eligible(stale("GENERAL_APP_ACTION_GENERAL_APP_AX_CONTINUITY_TARGET_SUBTREE_IDENTITY_CHANGED",false,false,true)));
  Exception frame=stale("GENERAL_APP_FRAME_CHANGED_BEFORE_ACTION",false,false,false);
  ok("old recovery remains zero-input only",empty.legacy(frame)&&!f.legacy(frame));
  ok("new protocol cannot take old frame failure",!empty.eligible(frame)&&!f.eligible(frame));
  for(String k:new String[]{"homeFrameRecoveryUsed","dispatchInFlight"}){set(f.request,k,true);ok(k+" refused",!f.eligible(target));set(f.request,k,false);}
  for(String k:new String[]{"decisions","forwards","verifiedInputs"}){int old=(Integer)get(f.request,k);set(f.request,k,old+1);ok(k+" changed refused",!f.eligible(target));set(f.request,k,old);}
  f.run.modelRounds++;ok("round changes refused",!f.eligible(target));f.run.modelRounds--;
  set(f.budget,"maxRounds",2);ok("exhausted original budget refuses retirement",!f.eligible(target));set(f.budget,"maxRounds",40);
  set(f.request,"returned",new JSONObject());ok("returned proposal not unclaimed",!f.eligible(target));set(f.request,"returned",null);
  for(String k:new String[]{"dispatchPreparationStarted","dispatchPreparationDeadline","homeRecoveryDecisionDeadline"}){
   set(f.request,k,1L);ok("old live timing scope refused "+k,!f.eligible(target));set(f.request,k,0L);}
  set(f.original,"claimStamped",true);ok("claim stamp excludes retirement",!f.eligible(target));set(f.original,"claimStamped",false);
  set(f.original,"stampedAttempt",new JSONObject());ok("retained stamp excludes retirement",!f.eligible(target));set(f.original,"stampedAttempt",null);
  set(f.original,"claimSha256","foreign");ok("retained claim hash excludes retirement",!f.eligible(target));set(f.original,"claimSha256",null);
  set(f.request,"pending",null);ok("old missing pending excluded",!f.eligible(target));set(f.request,"pending",f.selected);
  for(String k:new String[]{"TYPE_QUERY","SEARCH","DISMISS_AUTHENTICATION"}){set(f.choice,"kind",f.kind(k));ok("other phase excluded "+k,!f.eligible(target));}
  set(f.choice,"kind",f.kind("OPEN_SEARCH"));
  ok("checking alone preserves state and gate",HcsnModel.floatHash(f.state).equals(workflow.getString("state_sha256"))
   &&f.run.actions==1&&f.run.consumedAttempts.size()==1&&f.boundary.unchanged());
 }
 static void prefixIdentity()throws Exception{
  Fixture f=new Fixture(true);Exception target=stale(ERROR,false,true,false);
  for(String k:new String[]{"lastVerifiedEffectKind","lastVerifiedEffectObservation","lastVerifiedEffectAttemptId","lastVerifiedEffectStateSha"}){
   Object old=get(f.request,k);set(f.request,k,null);ok("missing commit marker "+k,!f.eligible(target));set(f.request,k,old);}
  GeneralAppObservation copy=(GeneralAppObservation)alloc(GeneralAppObservation.class);
  set(copy,"id",f.source.id);set(copy,"run",f.run);set(copy,"graph",f.graph);
  set(f.request,"lastVerifiedEffectObservation",copy);ok("equal serialized ID cannot replace live effect object",!f.prefix());set(f.request,"lastVerifiedEffectObservation",f.source);
  set(f.request,"lastVerifiedEffectKind",f.kind("OPEN_SEARCH"));ok("wrong prior effect refused",!f.prefix());set(f.request,"lastVerifiedEffectKind",f.kind("DISMISS_AUTHENTICATION"));
  set(f.request,"lastVerifiedEffectAttemptId","foreign");ok("wrong consumed attempt refused",!f.prefix());set(f.request,"lastVerifiedEffectAttemptId",ATTEMPT);
  f.run.consumedAttempts.add("foreign");ok("extra consumed attempt refused",!f.prefix());f.run.consumedAttempts.remove("foreign");
  f.run.consumedAttempts.clear();ok("missing consumed prefix refused",!f.prefix());f.run.consumedAttempts.add(ATTEMPT);
  float old=f.state[0];f.state[0]=old+1;ok("unverified branch cannot replace committed state",!f.prefix());f.state[0]=old;
  f.run.actions=2;ok("extra action refused",!f.prefix());f.run.actions=1;
  set(f.graph,"closed",true);ok("closed source marker refused",!f.prefix());set(f.graph,"closed",false);
  set(f.source,"run",alloc(GeneralAppSession.Run.class));ok("foreign Run refused",!f.prefix());set(f.source,"run",f.run);
  set(f.request,"authenticationDismissAttempted",false);ok("missing attempted prefix refused",!f.prefix());set(f.request,"authenticationDismissAttempted",true);
  ok("restored exact prefix remains eligible",f.eligible(target));
 }
 static void retirementAndGate()throws Exception{
  Exception target=stale(ERROR,false,true,false);Fixture f=new Fixture(true);
  long originalDeadline=(Long)get(f.original,"deadline");Object retired=f.retire(target,failedFinished);
  ok("actual retirement clears old pending",get(f.request,"pending")==null&&get(f.request,"homeRetirement")==retired);
  ok("old objects and deadline retained",get(retired,"retired")==f.selected&&get(retired,"source")==f.source
   &&get(retired,"original")==f.original&&get(f.request,"originalHomeRead")==f.original&&(Long)get(f.original,"deadline")==originalDeadline);
  ok("retirement does not reset counters or commit branch",f.run.actions==1&&f.run.modelRounds==2&&f.run.consumedAttempts.size()==1
   &&(Integer)get(f.request,"decisions")==2&&(Integer)get(f.request,"forwards")==4&&HcsnModel.floatHash(f.state).equals(workflow.getString("state_sha256")));
  ok("old retirement precedes boundary consumption",!((AtomicBoolean)get(f.boundary,"consumed")).get()&&f.current(retired));
  deny("second retirement refused","HOME_NEW_ROUND_UNCLAIMED_RETIREMENT_REQUIRED",()->f.retire(target,failedFinished+1));
  set(f.selected,"deadline",failedFinished+1500);
  deny("old selection cannot dispatch after retirement","ONE_CURRENT_TYPED_DISPATCH",()->f.admit(f.selected,failedFinished));
  ok("same boundary transfers once",f.boundary.consume());ok("same boundary cannot transfer twice",!f.boundary.consume());
  ok("transfer has not replaced Gate or state",f.current(retired)&&f.boundary.unchanged());
  GeneralAppSession.DispatchClaim c=f.gate.claim("88888888-1111-4111-8111-111111111119");
  ok("intervening actual Gate claim invalidates custody",!f.current(retired));c.invoke(()->true);
  ok("completed claim ABA cannot restore custody",!f.current(retired));
  Fixture stopped=new Fixture(true);Object sr=stopped.retire(target,failedFinished);stopped.gate.stop();
  ok("Stop prevents transfer",!stopped.current(sr)&&!stopped.boundary.consume());
  Fixture cancelled=new Fixture(true);cancelled.request.cancel();ok("cancel before retirement refused",!cancelled.eligible(target));
  Fixture late=new Fixture(true);Object lr=late.retire(target,failedFinished);late.request.cancel();ok("late cancel invalidates new round",!late.current(lr));
  Fixture unknown=new Fixture(true);GeneralAppSession.DispatchClaim u=unknown.gate.claim("99999999-2222-4222-8222-222222222219");
  try{u.invoke(()->{throw new IOException("explicit HOST callback unknown");});}catch(IOException expected){}
  ok("unknown attempted platform result cannot retire",u.dispatchAttempted&&u.accepted==null&&!unknown.eligible(target));
  Fixture foreign=new Fixture(true);boolean[] pass={true};Throwable[] error={null};
  Thread other=new Thread(()->{try{pass[0]=foreign.eligible(target);}catch(Throwable e){error[0]=e;}});other.start();other.join();
  ok("foreign thread cannot retire old proposal",error[0]==null&&!pass[0]);
  Fixture expired=new Fixture(true);set(expired.task,"taskDeadlineElapsedMillis",failedFinished);
  deny("old task cannot be renewed","HOME_NEW_ROUND_ORIGINAL_TASK_EXPIRED",()->expired.retire(target,failedFinished));
  ok("expired retirement does not change pending",get(expired.request,"pending")==expired.selected&&get(expired.request,"homeRetirement")==null);
 }
 static void ownerJoins()throws Exception{
  Fixture f=new Fixture(true);f.same();ok("original exact owner join passes",true);
  for(String side:new String[]{"window_before","window_after"})for(String k:new String[]{"display_id","task_id","parent_task_id","user_id","user_serial","full_uid","task_token_id"}){
   JSONObject o=f.failed.getJSONObject(side);Object old=o.get(k);o.put(k,old instanceof Number?((Number)old).intValue()+1:"foreign");
   deny("owner mismatch "+side+"/"+k,"HOME_",()->f.same());o.put(k,old);}
  for(String k:new String[]{"task_id","owner_sha256","authorization_sha256","target_sha256","generation","package"}){
   Object old=f.failed.get(k);f.failed.put(k,"foreign");deny("same task mismatch "+k,"HOME_SAME_ORIGINAL_TASK",()->f.same());f.failed.put(k,old);}
  for(String k:new String[]{"ordinary_authentication_surface_restriction","read_only_authentication_restriction"}){
   JSONObject o=f.failed.getJSONObject(k);o.put("authentication_page",true);deny("auth remains prohibited "+k,"HOME_AUTHENTICATION_SURFACE",()->f.same());o.put("authentication_page",false);}
 }
 static void timing()throws Exception{
  long sourceStart=sourceRaw.getLong("started_elapsed_ms");
  long lo=GeneralAppObservation.actionPreparationDeadline(firstEarliest,sourceStart,failedFinished+400000,failedFinished+500000);
  long hi=GeneralAppObservation.actionPreparationDeadline(firstLatest,sourceStart,failedFinished+400000,failedFinished+500000);
  ok("original preparation interval bounds retained",lo==759655210L&&hi==759655671L);
  ok("original remaining at most8794ms",hi-failedFinished==8794);
  ok("two observed reads exceed old window by at least5618ms",2*observedReadCost==14412&&2*observedReadCost-(hi-failedFinished)==5618);
  Fixture f=new Fixture(true);Object retired=f.retire(stale(ERROR,false,true,false),failedFinished);f.boundary.consume();
  GeneralAppObservation fresh=(GeneralAppObservation)alloc(GeneralAppObservation.class);
  long freshDone=failedFinished+observedReadCost,admitted=freshDone+1;
  String mid="11111111111111111111111111111119",oid="22222222222222222222222222222219";
  ActionDecision a=action(oid);set(fresh,"run",f.run);set(fresh,"id",oid);set(fresh,"started",failedFinished);set(fresh,"completed",freshDone);
  Object replacement=alloc(f.selectedType);set(replacement,"source",fresh);set(replacement,"action",a);set(replacement,"modelRunId",mid);set(replacement,"deadline",freshDone+1500);
  set(f.request,"pending",replacement);set(retired,"replacement",replacement);set(f.request,"decisions",3);set(f.request,"forwards",6);f.run.modelRounds=3;
  ok("distinct HOST selection preserves retirement state",f.current(retired));
  android.os.SystemClock.now=admitted;f.admit(replacement,admitted);long deadline=(Long)get(f.request,"dispatchPreparationDeadline");
  ok("new original admission has16000ms cap",deadline==admitted+16000);
  ok("retired original deadline not extended",(Long)get(f.original,"deadline")==lo);
  android.os.SystemClock.now=admitted+observedReadCost;
  call(f.request,"requireOriginState",new Class<?>[]{GeneralAppObservation.class,ActionDecision.class,String.class,boolean.class},fresh,a,mid,true);
  ok("recorded next read fits distinct new interval only",android.os.SystemClock.now>hi&&android.os.SystemClock.now<deadline);
  android.os.SystemClock.now=deadline;
  deny("new deadline equality refuses origin","DISPATCH_PREPARATION_EXPIRED",()->call(f.request,"requireOriginState",new Class<?>[]{GeneralAppObservation.class,ActionDecision.class,String.class,boolean.class},fresh,a,mid,true));
  ok("clock fixture makes no new claim or state commit",f.boundary.unchanged()&&f.run.actions==1&&f.run.consumedAttempts.size()==1&&HcsnModel.floatHash(f.state).equals(workflow.getString("state_sha256")));
  Fixture task=new Fixture(false);set(task.selected,"deadline",firstEarliest+1500);set(task.task,"taskDeadlineElapsedMillis",firstEarliest+2000);
  android.os.SystemClock.now=firstEarliest;task.admit(task.selected,firstEarliest);ok("original task still caps admission",(Long)get(task.request,"dispatchPreparationDeadline")==firstEarliest+2000);
  Fixture lease=new Fixture(false);set(lease.selected,"deadline",firstEarliest+1500);set(lease.resource,"expires",firstEarliest+2500);
  android.os.SystemClock.now=firstEarliest;lease.admit(lease.selected,firstEarliest);ok("original lease still caps admission",(Long)get(lease.request,"dispatchPreparationDeadline")==firstEarliest+2500);
 }
 static JSONObject raw(Path p,String name,String sha)throws Exception{
  byte[] b=Files.readAllBytes(p.resolve(name));if(!MobiMindContract.sha(b).equals(sha))throw new AssertionError("original raw SHA "+name);
  return new JSONObject(new String(b,StandardCharsets.UTF_8));
 }
 public static void main(String[] args)throws Exception{
  candidate="candidate".equals(args[0]);Path p=Paths.get(args[1]);
  sourceRaw=raw(p,"after-capture-general-14.json","8bae83eea541164a96fdb8eb26346150d81e89a54dd146d5ab0a911d709bfb00");
  failedRaw=raw(p,"after-capture-general-12.json","ce170c17b4731760840c948cc0d7a654775a10f503da42c754da2feff97a9b89");
  proposal=raw(p,"after-capture-general-09.json","f44dd7b1242543861fc8991e2cf75d543fb4b3937946c0e51c3015a8cfe996d0");
  dismissProposal=raw(p,"after-capture-general-08.json","eb19ff97c2f01c34514682fe3a3adb46907dfccf1ebe09e2fbbaddba66c04aa8");
  workflow=raw(p,"after-capture-general-07.json","e87f540325f26ee68b658fa1a3755d92c3435f8e9d8cd01cb2888e618484b7f5");
  accepted=raw(p,"after-capture-general-11.json","3c1162b833c62cc2f79f01632bc2363e0afdeda47b415932b9d0b3ab281ebf4b");
  firstEarliest=sourceRaw.getLong("finished_elapsed_ms");firstLatest=failedRaw.getLong("started_elapsed_ms");
  failedFinished=failedRaw.getLong("finished_elapsed_ms");observedReadCost=failedFinished-firstLatest;
  originalFacts();
  if(candidate){admission();prefixIdentity();retirementAndGate();ownerJoins();timing();}
  else{Fixture f=new Fixture(true);ok("actual018 excludes exact typed target-state with no new input",!f.legacy(stale(ERROR,false,true,false)));
   ok("frozen018 gate and committed prefix intact",f.boundary.unchanged()&&f.run.actions==1&&f.run.consumedAttempts.size()==1);}
  System.out.println(new JSONObject().put("schema","hepta.jd019.actual-class-new-round-regression.v1").put("pass",true).put("mode",args[0])
   .put("check_count",checks.length()).put("checks",checks).put("original_phone_records_pinned",true)
   .put("live_objects_and_clock_are_explicit_HOST_fixtures",true).put("gate_callback_is_HOST_fixture",true)
   .put("full_Run_capture_or_model_executed",false).put("phone_calls",0).put("model_calls",0).put("phone_success_demonstrated",false)
   .put("producer_class_source",GeneralAppHcsnJdQuery.class.getProtectionDomain().getCodeSource().getLocation().toString())
   .put("json_class_source",JSONObject.class.getProtectionDomain().getCodeSource().getLocation().toString()));
 }
}
