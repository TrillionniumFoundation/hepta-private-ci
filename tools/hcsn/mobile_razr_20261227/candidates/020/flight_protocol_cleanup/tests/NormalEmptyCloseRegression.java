package org.trillionnium.hepta.local;

import java.lang.reflect.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;
import org.json.*;
import org.trillionnium.hepta.background.*;

/** Historical response bytes plus explicitly synthetic HOST peer/clock/resource ports.
 * The actual private NormalCleanupReply constructor, claim, normal parser and retire execute.
 * These tests do not create a phone authority or rewrite the historical failed RESULT. */
public final class NormalEmptyCloseRegression {
 static final List<String> checks=new ArrayList<String>();
 interface Attempt {void run()throws Exception;}
 interface Change {void apply(JSONObject o)throws Exception;}
 static void yes(boolean b,String s){if(!b)throw new AssertionError(s);checks.add(s);}
 static Throwable cause(Throwable t){while(t instanceof InvocationTargetException)t=((InvocationTargetException)t).getCause();return t;}
 static void reject(String s,Attempt a)throws Exception{
  try{a.run();}catch(Exception e){Throwable t=cause(e);if(t instanceof AssertionError)throw (AssertionError)t;yes(t instanceof Exception,s+": "+t.getClass().getSimpleName()+"/"+t.getMessage());return;}throw new AssertionError("accepted "+s);
 }
 static Object blank(Class<?> c)throws Exception{
  Class<?> u=Class.forName("sun.misc.Unsafe");Field f=u.getDeclaredField("theUnsafe");f.setAccessible(true);
  return u.getMethod("allocateInstance",Class.class).invoke(f.get(null),c);
 }
 static void set(Object o,String n,Object v)throws Exception{Field f=o.getClass().getDeclaredField(n);f.setAccessible(true);f.set(o,v);}
 static Object get(Object o,String n)throws Exception{Field f=o.getClass().getDeclaredField(n);f.setAccessible(true);return f.get(o);}
 static GeneralAppContract.Lease lease;
 static JSONObject original;
 static long began,deadline,received;
 static JSONObject copy()throws Exception{return new JSONObject(original.toString());}
 static void originalParser(JSONObject o)throws Exception{
  ReleasedUndispatchedProfileOrigin.requireClosedResponse(o,lease.target,lease.generation,999,"hepta-bg-"+lease.generation,lease.expires,lease.scope.sha256);
 }
 static final class Fixture {
  final GeneralAppResource r;final GeneralAppResource.NormalCleanupReply cap;final JSONObject raw;
  Fixture(JSONObject raw)throws Exception{this(raw,0,began,deadline,received);}
  Fixture(JSONObject raw,int peer,long start,long limit,long end)throws Exception{
   this.raw=raw;
   GeneralAppPreferences.Selection selected=(GeneralAppPreferences.Selection)blank(GeneralAppPreferences.Selection.class);set(selected,"target",lease.target);
   r=(GeneralAppResource)blank(GeneralAppResource.class);
   set(r,"selected",selected);set(r,"task",lease.task);set(r,"generation",lease.generation);set(r,"created",lease.created);set(r,"expires",lease.expires);set(r,"scope",lease.scope);
   set(r,"closing",true);set(r,"spawned",true);set(r,"launchAttempted",true);set(r,"display",999);set(r,"state","RELEASED");
   JSONObject request=new JSONObject().put("op","close").put("request_id",raw.getString("request_id")).put("generation",lease.generation).put("deadline_elapsed_ms",limit).put("display_scope_sha256",lease.scope.sha256).put("target_sha256",lease.target.sha256);
   Constructor<BackgroundSession.RootRpcReply> rpc=BackgroundSession.RootRpcReply.class.getDeclaredConstructor(JSONObject.class,int.class,long.class);rpc.setAccessible(true);
   BackgroundSession.RootRpcReply root=rpc.newInstance(raw,peer,start);android.os.SystemClock.value=end;
   Constructor<GeneralAppResource.NormalCleanupReply> c=GeneralAppResource.NormalCleanupReply.class.getDeclaredConstructor(GeneralAppResource.class,BackgroundSession.RootRpcReply.class,JSONObject.class,JSONObject.class);c.setAccessible(true);
   cap=c.newInstance(r,root,request,raw);set(r,"normalCleanupReply",cap);
  }
  JSONObject consume()throws Exception{return BackgroundSession.checkedGeneralProfileCleanup(raw,lease.target,lease.scope,lease.generation,999,true,cap);}
 }
 static void bad(String label,Change c)throws Exception{JSONObject raw=copy();c.apply(raw);reject(label,()->new Fixture(raw).consume());}
 public static void main(String[] args)throws Exception{
  byte[] journal=Files.readAllBytes(Paths.get(args[0]));lease=new GeneralAppContract.Lease(journal,10481);
  original=new JSONObject(new String(journal,StandardCharsets.UTF_8)).getJSONObject("last_response");
  deadline=original.getJSONObject("public_policy_diagnostics").getJSONObject("first_failure").getJSONObject("monitor_read").getLong("authenticated_request_deadline_at_start");began=deadline-7000;
  received=original.getJSONObject("public_profile_recent_history").getLong("current_elapsed_ms")+1;
  String immutable=original.toString();
  reject("original019 recovery parser still rejects extra normal fields",()->originalParser(copy()));
  if(args.length==2&&args[1].equals("legacy")){
   reject("original019 authenticated normal path rejects exact raw response",()->new Fixture(copy()).consume());
   System.out.println(new JSONObject().put("pass",true).put("checks",checks.size()).put("results",checks).put("original_019_counterexample",true).put("phone_operations",0));return;
  }
  Fixture f=new Fixture(copy());JSONObject cleanup=f.consume();
  yes(cleanup.getBoolean("cleanup_known")&&cleanup.getBoolean("live_tasks_absent")&&cleanup.getBoolean("recents_tasks_absent"),"actual normal path validates original empty live/recents cleanup");
  yes(cleanup!=f.raw.getJSONObject("profile_cleanup"),"original returned cleanup remains a separate validated copy");
  yes(Boolean.TRUE.equals(get(f.cap,"retired")),"actual original finally retires successful cap");
  reject("same live cap cannot be reused",()->f.consume());
  Fixture rawCopy=new Fixture(copy());reject("serialized equivalent response is not original root object",()->BackgroundSession.checkedGeneralProfileCleanup(new JSONObject(rawCopy.raw.toString()),lease.target,lease.scope,lease.generation,999,true,rawCopy.cap));
  Fixture mutated=new Fixture(copy());mutated.raw.put("new_field",true);reject("response changed after root receipt rejected",()->mutated.consume());
  Fixture wrongCurrent=new Fixture(copy());set(wrongCurrent.r,"normalCleanupReply",null);reject("stale cap is not current resource origin",()->wrongCurrent.consume());
  Fixture closed=new Fixture(copy());set(closed.r,"closing",false);reject("closing cannot be re-opened",()->closed.consume());
  Fixture wrongState=new Fixture(copy());set(wrongState.r,"state","ACTIVE");reject("active resource cannot use empty terminal route",()->wrongState.consume());
  Fixture wrongThread=new Fixture(copy());final Throwable[] failure={null};Thread t=new Thread(()->{try{wrongThread.consume();}catch(Throwable e){failure[0]=e;}});t.start();t.join();yes(failure[0] instanceof Exception,"different thread cannot claim normal receipt");
  reject("non-root peer cannot create normal capability",()->new Fixture(copy(),10481,began,deadline,received));
  reject("response at exact original RPC deadline rejected",()->new Fixture(copy(),0,began,deadline,deadline));
  reject("response beyond original RPC deadline rejected",()->new Fixture(copy(),0,began,deadline,deadline+1));
  reject("clock reversal rejected",()->new Fixture(copy(),0,began,deadline,began-1));
  reject("RPC cannot outlive lease",()->new Fixture(copy(),0,began,lease.expires+1,received));
  reject("raw historical JSON without live cap remains refused",()->BackgroundSession.checkedProfileCleanup(copy(),lease.target,lease.scope,lease.generation,999,true));
  Fixture notClaimed=new Fixture(copy());reject("router cannot consume unclaimed cap",()->GeneralAppNormalEmptyClose.requireClosedResponse(notClaimed.raw,lease.target,lease.generation,999,"hepta-bg-"+lease.generation,lease.expires,lease.scope.sha256,notClaimed.cap));
  bad("unknown top field",o->o.put("unreviewed",true));
  bad("missing capability marker",o->o.remove(GeneralAppEmptyFinalization.FIELD));
  bad("wrong capability version",o->o.put(GeneralAppEmptyFinalization.FIELD,"unknown"));
  bad("missing activation metadata",o->o.remove("public_display_activation"));
  bad("global wake refused",o->o.getJSONObject("public_display_activation").put("global_or_default_wake",true));
  bad("scoped wake domain not implemented here",o->o.getJSONObject("public_display_activation").put("actual_scoped_wake_calls",1));
  bad("activation identity differs",o->o.getJSONObject("public_display_activation").put("generation",UUID.randomUUID().toString()));
  bad("unknown policy refusal",o->o.getJSONObject("public_policy_diagnostics").getJSONObject("first_failure").put("profile_policy_refusal_code","PROFILE_MONITOR_READ_DEADLINE"));
  bad("unrelated diagnostic phase",o->o.getJSONObject("public_policy_diagnostics").getJSONObject("first_failure").put("phase","INITIALIZATION_READ"));
  bad("failure exception differs",o->o.getJSONObject("public_policy_diagnostics").getJSONObject("first_failure").put("exception_class","java.lang.SecurityException"));
  bad("failure source not exact closing method",o->o.getJSONObject("public_policy_diagnostics").getJSONObject("first_failure_source_locations").getJSONArray("frames").getJSONObject(2).put("method","observe"));
  bad("diagnostic cannot supply cleanup proof",o->o.getJSONObject("public_policy_diagnostics").put("provides_cleanup_proof",true));
  bad("monitor starts before original close",o->o.getJSONObject("public_policy_diagnostics").getJSONObject("first_failure").getJSONObject("monitor_read").put("started_elapsed_ms",began-1));
  bad("failure after retirement not same event",o->o.getJSONObject("public_policy_diagnostics").getJSONObject("first_failure").put("observed_elapsed_ms",o.getJSONObject("public_surface_detach").getLong("began_elapsed_ms")+1));
  bad("monitor RPC deadline different",o->o.getJSONObject("public_policy_diagnostics").getJSONObject("first_failure").getJSONObject("monitor_read").put("authenticated_request_deadline_at_start",deadline+1));
  bad("monitor fixed deadline extended",o->o.getJSONObject("public_policy_diagnostics").getJSONObject("first_failure").getJSONObject("monitor_read").put("fixed_deadline_elapsed_ms",deadline));
  bad("monitor lease different",o->o.getJSONObject("public_policy_diagnostics").getJSONObject("first_failure").getJSONObject("monitor_read").put("lease_deadline_elapsed_ms",lease.expires+1));
  bad("surface shutdown not returned",o->o.getJSONObject("public_surface_detach").put("api_returned",false));
  bad("worker not finished",o->o.getJSONObject("public_surface_detach").put("worker_finished",false));
  bad("surface retirement before original close",o->o.getJSONObject("public_surface_detach").put("began_elapsed_ms",began-1));
  bad("surface retirement after receipt",o->o.getJSONObject("public_surface_detach").put("ended_elapsed_ms",received+1));
  bad("profile history predates retirement",o->o.getJSONObject("public_profile_recent_history").put("current_elapsed_ms",o.getJSONObject("public_surface_detach").getLong("ended_elapsed_ms")-1));
  bad("cleanup history after receipt",o->o.getJSONObject("profile_cleanup").getJSONObject("public_foreign_recent_history").put("current_elapsed_ms",received+1));
  bad("history digest mismatch",o->o.getJSONObject("public_profile_recent_history").put("current_protected_history_sha256","0000000000000000000000000000000000000000000000000000000000000000"));
  bad("foreign tasks not preserved",o->o.getJSONObject("profile_cleanup").put("foreign_tasks_present",true));
  bad("identity unknown still refused",o->o.getJSONObject("profile_cleanup").put("identity_unknown",true));
  bad("live task absence unknown",o->o.getJSONObject("profile_cleanup").put("live_tasks_absent",false));
  bad("recent task absence unknown",o->o.getJSONObject("profile_cleanup").put("recents_tasks_absent",false));
  bad("owned task cannot select empty route",o->o.getJSONObject("profile_cleanup").put("owned_tasks",new JSONArray().put(new JSONObject())));
  bad("original operation failure retained",o->o.getJSONObject("operation_failure_diagnostics").put("first_failure",new JSONObject()));
  bad("original cleanup failure retained",o->o.getJSONObject("profile_cleanup_diagnostics").put("first_failure",new JSONObject()));
  bad("prepared business is outside unstarted close",o->o.put("profile_permission_preparation_state","APP_READY"));
  bad("retained custody not released",o->o.put("profile_custody_retained",true));
  bad("dispatched business not empty-unstarted",o->o.put("dispatched",true));
  JSONObject noFailure=copy();noFailure.getJSONObject("public_policy_diagnostics").put("first_failure",JSONObject.NULL).put("first_failure_source_locations",JSONObject.NULL);
  new Fixture(noFailure).consume();checks.add("no policy failure with both NULL fields remains accepted synthetic alternative");
  Fixture refusal=new Fixture(copy());refusal.raw.getJSONObject("profile_cleanup").put("identity_unknown",true);reject("later raw change rejected",()->refusal.consume());
  JSONObject unknown=copy();unknown.getJSONObject("profile_cleanup").put("identity_unknown",true);Fixture strictFailure=new Fixture(unknown);reject("claimed parser rejection preserved",()->strictFailure.consume());yes(Boolean.TRUE.equals(get(strictFailure.cap,"retired")),"actual finally retires failed parser cap");
  yes(immutable.equals(original.toString()),"original historical response unchanged");
  System.out.println(new JSONObject().put("pass",true).put("checks",checks.size()).put("results",checks).put("actual_session_class_source",BackgroundSession.class.getProtectionDomain().getCodeSource().getLocation().toString()).put("actual_reply_class_source",GeneralAppResource.NormalCleanupReply.class.getProtectionDomain().getCodeSource().getLocation().toString()).put("actual_origin_class_source",ReleasedUndispatchedProfileOrigin.class.getProtectionDomain().getCodeSource().getLocation().toString()).put("synthetic_host_clock_peer_resource",true).put("historical_response_is_current_authority",false).put("historical_business_failure_rewritten",false).put("phone_operations",0).put("socket_calls",0));
 }
}
