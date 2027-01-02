package org.trillionnium.hepta.background;
import java.lang.reflect.*;import java.nio.file.*;import java.nio.charset.StandardCharsets;import java.util.*;import org.json.JSONObject;
/** Actual BrokerProtocol parser/Sequence and new custody helper. Owner/controller
 * tokens are explicit opaque HOST fixtures; no Android ownership is synthesized. */
public final class ReadyConfirmationRegression {
 static final List<String> checks=new ArrayList<String>();interface Action{void run()throws Exception;}
 static void yes(boolean ok,String n){if(!ok)throw new AssertionError(n);checks.add(n);}
 static void no(String n,String code,Action a)throws Exception{try{a.run();}catch(BrokerProtocol.Refusal e){yes(code==null||e.getMessage().contains(code),n+" / "+e.getMessage());return;}throw new AssertionError("accepted "+n);}
 static GeneralAppContract.Lease l;static JSONObject start;static long outer,received=786850566L,firstDeadline=786851271L;
 static BrokerProtocol.Config config()throws Exception{
  Constructor<BrokerProtocol.Config> c=BrokerProtocol.Config.class.getDeclaredConstructor(String.class,int.class,String.class,Set.class,long.class,long.class,ProfileInstallation.class,PublicOwnGroupPolicy.Scope.class,String.class,boolean.class);c.setAccessible(true);
  return c.newInstance("hepta-host-first-ready-fixture",l.ownerUid,l.generation,Collections.singleton(l.target.packageName),l.expires-l.created,l.expires,l.target,l.scope,String.join("",Collections.nCopies(64,"1")),true);
 }
 static JSONObject fields(String op,long d)throws Exception{
  JSONObject q=new JSONObject().put("version",7).put("op",op).put("request_id",UUID.randomUUID().toString()).put("generation",l.generation).put("deadline_elapsed_ms",d)
   .put("package",l.target.packageName).put("target_sha256",l.target.sha256).put("display_scope_sha256",l.scope.sha256).put("owner_task_id",l.task)
   .put("owner_sha256",l.scope.ownerSha256).put("authorization_sha256",l.authorizationSha256).put("owner_goal_sha256",start.getString("owner_goal_sha256"))
   .put("preparation_id",start.getString("preparation_id")).put("preparation_started_elapsed_ms",start.getLong("started_elapsed_ms"))
   .put("preparation_deadline_elapsed_ms",outer).put("controller_runtime_handoff",GeneralAppPermissionRequest.RUNTIME_HANDOFF);
  if(op.equals("prepare"))q.put("controller_ui_locator",start.getString("controller_ui_locator"));
  if(op.equals("permission_window"))q.put("window_id",3).put("task_id",3860);return q;
 }
 static BrokerProtocol.Request parse(JSONObject q)throws Exception{return BrokerProtocol.Request.parse(q.toString().getBytes(StandardCharsets.UTF_8));}
 static final class F {
  Object broker=new Object(),owner=new Object(),controller=new Object();BrokerProtocol.Config c=config();
  BrokerProtocol.Request first=parse(fields("prepare",firstDeadline)),next=parse(fields("prepare_done",outer));
  GeneralAppPermissionRequest.Sequence sequence=new GeneralAppPermissionRequest.Sequence(first.generalPermission,c,received-11250);
  GeneralAppReadyConfirmation cap;
  F()throws Exception{}
  void offer()throws Exception{cap=GeneralAppReadyConfirmation.offer(broker,c,sequence,first,owner,controller,16215,1010,true,"APP_READY",false,true,false,true,true,received);}
  boolean claim()throws Exception{return claim(received+10);}
  boolean claim(long now)throws Exception{
   sequence.require(next.generalPermission,c,now,true);cap.beforeRequest(next);
   return cap.claim(broker,c,sequence,next,owner,controller,16215,1010,true,"APP_READY",false,false,false,false,now);
  }
 }
 public static void main(String[]args)throws Exception{
  l=new GeneralAppContract.Lease(Files.readAllBytes(Paths.get(args[0])),10481);
  start=new JSONObject(new String(Files.readAllBytes(Paths.get(args[1])),StandardCharsets.UTF_8));outer=start.getLong("deadline_elapsed_ms");
  F f=new F();f.offer();yes(f.cap!=null&&f.claim(),"original live sequence hands off immediately to fresh confirmed operation");
  yes(!f.claim(),"spent capability cannot omit another original read");
  no("original Sequence rejects retired preparation","PREPARATION_RETIRED",()->f.sequence.require(f.next.generalPermission,f.c,received+11,false));
  yes(GeneralAppReadyConfirmation.class.getDeclaredConstructors().length==1&&Modifier.isPrivate(GeneralAppReadyConfirmation.class.getDeclaredConstructors()[0].getModifiers()),"no public/deserializing broker capability constructor");
  for(String op:new String[]{"prepare_state","permission_window","prepare","close"}){
   F x=new F();x.offer();BrokerProtocol.Request inter=op.equals("close")?null:parse(fields(op,firstDeadline));
   x.cap.beforeRequest(inter);yes(!x.claim(),"intervening "+op+" keeps original full read path");
  }
  F wrongBroker=new F();wrongBroker.offer();wrongBroker.broker=new Object();no("different broker","EXACT_NEXT_CONFIRMATION",()->wrongBroker.claim());
  F wrongOwner=new F();wrongOwner.offer();wrongOwner.owner=new Object();no("different retained owner","EXACT_NEXT_CONFIRMATION",()->wrongOwner.claim());
  F wrongController=new F();wrongController.offer();wrongController.controller=new Object();no("different controller","EXACT_NEXT_CONFIRMATION",()->wrongController.claim());
  F wrongConfig=new F();wrongConfig.offer();wrongConfig.c=config();no("equivalent deserialized config not original object","EXACT_NEXT_CONFIRMATION",()->wrongConfig.claim());
  F wrongSequence=new F();wrongSequence.offer();wrongSequence.sequence=new GeneralAppPermissionRequest.Sequence(wrongSequence.first.generalPermission,wrongSequence.c,received-11250);no("new Sequence not original object","EXACT_NEXT_CONFIRMATION",()->wrongSequence.claim());
  for(int index=0;index<6;index++){
   F x=new F();x.offer();final int n=index;
   no("changed live control tuple "+n,"EXACT_NEXT_CONFIRMATION",()->x.cap.claim(x.broker,x.c,x.sequence,x.next,x.owner,x.controller,n==0?16216:16215,n==1?1009:1010,n!=2,n==3?"WAITING":"APP_READY",n==4,n==5,false,false,received+1));
   yes(!x.claim(),"failed claim irreversibly retires tuple "+n);
  }
  F inFlight=new F();inFlight.offer();no("inflight effect excludes handoff","EXACT_NEXT_CONFIRMATION",()->inFlight.cap.claim(inFlight.broker,inFlight.c,inFlight.sequence,inFlight.next,inFlight.owner,inFlight.controller,16215,1010,true,"APP_READY",false,false,true,false,received+1));
  F deferred=new F();deferred.offer();no("permission transition excludes initial handoff","EXACT_NEXT_CONFIRMATION",()->deferred.cap.claim(deferred.broker,deferred.c,deferred.sequence,deferred.next,deferred.owner,deferred.controller,16215,1010,true,"APP_READY",false,false,false,true,received+1));
  for(String key:new String[]{"preparation_id","owner_goal_sha256","authorization_sha256"}){
   F x=new F();x.offer();JSONObject q=fields("prepare_done",outer);q.put(key,key.equals("preparation_id")?UUID.randomUUID().toString():String.join("",Collections.nCopies(64,"2")));x.next=parse(q);
   no("original sequence rejects "+key,"SEQUENCE_CHANGED",()->x.claim());
  }
  F newId=new F();newId.offer();JSONObject reused=fields("prepare_done",outer);reused.put("request_id",newId.first.generalPermission.requestId);newId.next=parse(reused);
  no("same request UUID cannot become confirmation","PREPARATION_CHANGED",()->newId.claim());
  F first=new F();first.offer();first.next=first.first;no("original request cannot be reused as done","PREPARATION_RETIRED",()->first.claim());
  F clock=new F();clock.offer();no("clock retreat from successful receipt","CONFIRM_DEADLINE",()->clock.claim(received-1));
  F exact=new F();exact.offer();no("exact original outer deadline","PREPARATION_EXPIRED",()->exact.claim(outer));
  F late=new F();late.offer();no("after original outer deadline","PREPARATION_EXPIRED",()->late.claim(outer+1));
  F firstExpired=new F();firstExpired.offer();yes(firstExpired.claim(firstDeadline+1),"new operation may have fresh own request window within unchanged outer preparation");
  F lateOffer=new F();no("old first request cannot offer after its deadline","OFFER_DEADLINE",()->GeneralAppReadyConfirmation.offer(lateOffer.broker,lateOffer.c,lateOffer.sequence,lateOffer.first,lateOffer.owner,lateOffer.controller,16215,1010,true,"APP_READY",false,true,false,true,true,firstDeadline));
  for(int n=0;n<7;n++){
   F x=new F();GeneralAppReadyConfirmation cap=GeneralAppReadyConfirmation.offer(x.broker,x.c,x.sequence,x.first,x.owner,x.controller,16215,1010,n!=0,n==1?"WAITING":"APP_READY",n==2,n!=3,n==4,n!=5,n!=6,received);
   yes(cap==null,"original noneligible prepare path "+n+" remains unchanged");
  }
  F noHandoff=new F();JSONObject q=fields("prepare",firstDeadline);q.remove("controller_runtime_handoff");BrokerProtocol.Request legacy=parse(q);
  yes(GeneralAppReadyConfirmation.offer(noHandoff.broker,noHandoff.c,noHandoff.sequence,legacy,noHandoff.owner,noHandoff.controller,16215,1010,true,"APP_READY",false,true,false,true,true,received)==null,"legacy preparation not optimized");
  long remaining=outer-received;
  yes(remaining==6705,"historical first prepare leaves6705ms of original total");
  yes(786857340L>outer,"original020 prepare_state failure was after unchanged total deadline");
  yes(remaining>firstDeadline-received,"remaining outer preparation differs from705ms firstRPC reserve");
  yes(firstExpired.first.deadline==firstDeadline&&firstExpired.next.generalPermission.preparationDeadline==outer,"old and new request deadlines remain distinct immutable values");
  System.out.println(new JSONObject().put("pass",true).put("checks",checks.size()).put("results",checks)
   .put("actual_helper_source",GeneralAppReadyConfirmation.class.getProtectionDomain().getCodeSource().getLocation().toString())
   .put("actual_parser_source",BrokerProtocol.Request.class.getProtectionDomain().getCodeSource().getLocation().toString())
   .put("synthetic_clock_and_opaque_owner_fixture",true).put("phone_operations",0).put("actual021_phone_timing_verified",false)
   .put("historical020_failure_rewritten",false).put("input_calls",0));
 }
}
