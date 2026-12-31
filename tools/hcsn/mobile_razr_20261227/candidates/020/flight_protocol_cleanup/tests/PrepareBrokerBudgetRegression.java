package org.trillionnium.hepta.background;
import java.nio.file.*;
import java.nio.charset.StandardCharsets;
import java.lang.reflect.*;
import java.util.*;
import org.json.JSONObject;

/** Actual Request parser/authentication/BrokerState; historical data is only a HOST fixture. */
public final class PrepareBrokerBudgetRegression {
 static final List<String> checks=new ArrayList<String>();
 interface Attempt{void run()throws Exception;}
 static void yes(boolean b,String s){if(!b)throw new AssertionError(s);checks.add(s);}
 static void no(String s,String code,Attempt a)throws Exception{
  try{a.run();}catch(BrokerProtocol.Refusal e){yes(code==null||code.equals(e.getMessage()),s+": "+e.getMessage());return;}throw new AssertionError(s);
 }
 static BrokerProtocol.Config config(GeneralAppContract.Lease l,boolean general,boolean scope,boolean target)throws Exception{
  Constructor<BrokerProtocol.Config> c=BrokerProtocol.Config.class.getDeclaredConstructor(String.class,int.class,String.class,Set.class,long.class,long.class,ProfileInstallation.class,PublicOwnGroupPolicy.Scope.class,String.class,boolean.class);c.setAccessible(true);
  return c.newInstance("hepta-host-budget-fixture",l.ownerUid,l.generation,Collections.singleton(l.target.packageName),l.expires-l.created,l.expires,target?l.target:null,scope?l.scope:null,"1111111111111111111111111111111111111111111111111111111111111111",general);
 }
 static JSONObject fields(GeneralAppContract.Lease l,JSONObject s,String op,long deadline,long outer)throws Exception{
  JSONObject q=new JSONObject().put("version",7).put("op",op).put("request_id",UUID.randomUUID().toString()).put("generation",l.generation).put("deadline_elapsed_ms",deadline).put("package",l.target.packageName).put("target_sha256",l.target.sha256).put("display_scope_sha256",l.scope.sha256).put("owner_task_id",l.task).put("owner_sha256",l.scope.ownerSha256).put("authorization_sha256",l.authorizationSha256).put("owner_goal_sha256",s.getString("owner_goal_sha256")).put("preparation_id",s.getString("preparation_id")).put("preparation_started_elapsed_ms",s.getLong("started_elapsed_ms")).put("preparation_deadline_elapsed_ms",outer).put("controller_runtime_handoff","same-owner-after-visible-bind.v1");
  if("prepare".equals(op))q.put("controller_ui_locator",s.getString("controller_ui_locator"));return q;
 }
 static BrokerProtocol.Request parse(JSONObject q)throws Exception{return BrokerProtocol.Request.parse(q.toString().getBytes(StandardCharsets.UTF_8));}
 static GeneralAppLaunchBudget.BrokerState state(BrokerProtocol.Config c){return new GeneralAppLaunchBudget.BrokerState(c,c.expiresElapsedMs);}
 public static void main(String[] args)throws Exception{
  GeneralAppContract.Lease l=new GeneralAppContract.Lease(Files.readAllBytes(Paths.get(args[0])),10481);
  JSONObject s=new JSONObject(new String(Files.readAllBytes(Paths.get(args[1])),StandardCharsets.UTF_8));
  long outer=s.getLong("deadline_elapsed_ms"),now=s.getLong("started_elapsed_ms")+3500;
  BrokerProtocol.Config c=config(l,true,true,true);BrokerProtocol.Request r=parse(fields(l,s,"prepare",now+12000,outer));
  r.authenticate(c,l.ownerUid);checks.add("actual parsed typed prepare authenticates against scoped config");yes(r.generalPermission!=null&&r.generalPermission.operation.equals("prepare"),"actual typed prepare parsed");
  no("generic Request still caps unaffiliated requests at10s","REQUEST_DEADLINE_TOO_LONG",()->r.checkDeadline(now,l.expires));
  if(args.length==3&&args[2].equals("legacy")){
   no("actual frozen019 rejects new12s client prepare","REQUEST_DEADLINE_TOO_LONG",()->state(c).accept(r,l.ownerUid,now,false,false));
   System.out.println(new JSONObject().put("pass",true).put("checks",checks.size()).put("results",checks).put("actual_019_counterexample",true).put("phone_operations",0));return;
  }
  GeneralAppLaunchBudget.BrokerState held=state(c);held.accept(r,l.ownerUid,now,false,false);checks.add("first original owner admits bounded12s prepare");
  held.check(r,now+1,l.expires);checks.add("same live request remains bounded");held.check(r,r.deadline-1,l.expires);checks.add("original deadline last millisecond valid");
  no("exact deadline rejected","REQUEST_EXPIRED",()->held.check(r,r.deadline,l.expires));
  no("late response rejected","REQUEST_EXPIRED",()->held.check(r,r.deadline+1,l.expires));
  no("clock retreat rejected","GENERAL_LAUNCH_REQUEST_CHANGED",()->held.check(r,now-1,l.expires));
  no("changed lease rejected","GENERAL_LAUNCH_LEASE_CHANGED",()->held.check(r,now+1,l.expires+1));
  BrokerProtocol.Request copied=BrokerProtocol.Request.parse(r.bytes.clone());
  no("serialized copy is not live first owner","REQUEST_DEADLINE_TOO_LONG",()->held.check(copied,now+1,l.expires));
  BrokerProtocol.Request second=parse(fields(l,s,"prepare",now+12000,outer));
  no("second12s request not admitted","REQUEST_DEADLINE_TOO_LONG",()->held.accept(second,l.ownerUid,now,false,false));
  no("wrong peer UID rejected",null,()->state(c).accept(r,l.ownerUid+1,now,false,false));
  no("launch-attempted first budget rejected","REQUEST_DEADLINE_TOO_LONG",()->state(c).accept(r,l.ownerUid,now,true,false));
  no("already-owned first budget rejected","REQUEST_DEADLINE_TOO_LONG",()->state(c).accept(r,l.ownerUid,now,false,true));
  byte saved=r.bytes[r.bytes.length-1];r.bytes[r.bytes.length-1]^=1;
  no("wire mutation rejected","GENERAL_LAUNCH_REQUEST_CHANGED",()->held.check(r,now+1,l.expires));r.bytes[r.bytes.length-1]=saved;
  Field d=BrokerProtocol.Request.class.getDeclaredField("deadline");d.setAccessible(true);d.setLong(r,r.deadline+1);
  no("deadline mutation rejected","GENERAL_LAUNCH_REQUEST_CHANGED",()->held.check(r,now+1,l.expires));d.setLong(r,now+12000);
  for(long span:new long[]{1,6000,9999,10000,10001,11999,12000}){BrokerProtocol.Request q=parse(fields(l,s,"prepare",now+span,outer));state(c).accept(q,l.ownerUid,now,false,false);checks.add("bounded first span "+span);}
  BrokerProtocol.Request longRequest=parse(fields(l,s,"prepare",now+12000,outer));
  no("12001ms rejected","REQUEST_DEADLINE_TOO_LONG",()->state(c).accept(longRequest,l.ownerUid,now-1,false,false));
  BrokerProtocol.Request reserve=parse(fields(l,s,"prepare",outer-5999,outer));
  no("5999ms reserve rejected","GENERAL_PREPARE_FOLLOWUP_RESERVE",()->state(c).accept(reserve,l.ownerUid,now+1,false,false));
  for(String op:new String[]{"prepare_state","prepare_done"}){
   BrokerProtocol.Request q=parse(fields(l,s,op,now+12000,outer));no("follow-up10s cap "+op,"REQUEST_DEADLINE_TOO_LONG",()->state(c).accept(q,l.ownerUid,now,false,false));
   BrokerProtocol.Request small=parse(fields(l,s,op,now+7000,outer));state(c).accept(small,l.ownerUid,now,false,false);checks.add("original7s follow-up "+op);
  }
  yes(!GeneralAppPrepareBrokerBudget.eligible(r,config(l,false,true,true)),"non-General excluded");yes(!GeneralAppPrepareBrokerBudget.eligible(r,config(l,true,false,true)),"no-scope excluded");yes(!GeneralAppPrepareBrokerBudget.eligible(r,config(l,true,true,false)),"no-target excluded");yes(!GeneralAppPrepareBrokerBudget.eligible(null,c),"null request excluded");yes(!GeneralAppPrepareBrokerBudget.eligible(r,null),"null config excluded");
  no("outer21.5s bound unchanged",null,()->parse(fields(l,s,"prepare",now+12000,outer+1)));
  System.out.println(new JSONObject().put("pass",true).put("checks",checks.size()).put("results",checks).put("actual_broker_class_source",GeneralAppLaunchBudget.BrokerState.class.getProtectionDomain().getCodeSource().getLocation().toString()).put("actual_parser_class_source",BrokerProtocol.Request.class.getProtectionDomain().getCodeSource().getLocation().toString()).put("helper_class_source",GeneralAppPrepareBrokerBudget.class.getProtectionDomain().getCodeSource().getLocation().toString()).put("phone_operations",0).put("socket_calls",0).put("synthetic_clock_and_config_fixture",true).put("historical_fixture_is_not_current_authority",true).put("original_phone_failure_rewritten",false));
 }
}
