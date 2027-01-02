package org.trillionnium.hepta.background;
import java.lang.reflect.*;import java.nio.charset.StandardCharsets;import java.util.*;import java.util.function.LongSupplier;
import org.json.*;import sun.misc.Unsafe;
/** HOST-only data/framework fixtures; all policy/request/lease/custody classes come from the actual merged JAR. */
class ExplicitUnlaunchedTestBase032 {
 static int checks,refusals;static List<String> names=new ArrayList<>();
 interface Action{void run()throws Exception;}
 static void check(boolean value,String name){checks++;if(!value)throw new AssertionError(name);names.add(name);}
 static void reject(String name,Action call)throws Exception{try{call.run();throw new AssertionError("accepted "+name);}catch(Exception refused){checks++;refusals++;names.add(name+":"+refused.getMessage());}}
 static final Unsafe U;static{try{Field f=Unsafe.class.getDeclaredField("theUnsafe");f.setAccessible(true);U=(Unsafe)f.get(null);}catch(Exception e){throw new ExceptionInInitializerError(e);}}
 static void set(Object o,String name,Object value)throws Exception{Field f=o.getClass().getDeclaredField(name);f.setAccessible(true);f.set(o,value);}
 static Object get(Object o,String name)throws Exception{Field f=o.getClass().getDeclaredField(name);f.setAccessible(true);return f.get(o);}
 static Object call(Object o,String name,Class<?>[] types,Object...args)throws Exception{
  Method m=o.getClass().getDeclaredMethod(name,types);m.setAccessible(true);
  try{return m.invoke(o,args);}catch(InvocationTargetException e){Throwable t=e.getTargetException();if(t instanceof Exception)throw (Exception)t;if(t instanceof Error)throw (Error)t;throw e;}}
 static String repeat(char c,int n){char[] a=new char[n];Arrays.fill(a,c);return new String(a);}
 static final String GEN="00000000-0000-4000-8000-000000000032",RID="11111111-1111-4111-8111-111111111132",TASK=repeat('d',32),NONCE=repeat('c',64);
 static final int UID=10481,DISPLAY=1055;static final long CREATED=1000,EXPIRES=91000,BEGAN=94001;
 static final class Clock implements LongSupplier{long now=BEGAN;public long getAsLong(){return now;}}
 static final class Setup {
  final Clock clock=new Clock();final ExplicitProfileTarget target;final ExplicitProfileChoice choice;final PublicOwnGroupPolicy.Scope scope;
  final BrokerProtocol.Config config;final JSONObject wire;final BrokerProtocol.RetainedCleanupRequest request;
  Setup()throws Exception{
   ProfileIdentity p=new ProfileIdentity(10,10,0,ProfileIdentity.MANAGED);
   target=new ExplicitProfileTarget(p,1010108,"com.google.android.calculator","com.google.android.calculator/com.android.calculator2.Calculator",1,Collections.singletonMap("base",repeat('a',64)),Collections.singleton(repeat('b',64)));
   choice=new ExplicitProfileChoice(p,target.fullUid,target.packageName,target.component,1,"Calculator HOST fixture");
   scope=new PublicOwnGroupPolicy.Scope(TASK,ExplicitReadOnlyContract.ownerSha(choice),GEN,UID,target,CREATED,EXPIRES,17);
   config=BrokerProtocol.Config.parse(new String[]{"--socket","hepta-bg-"+GEN,"--owner-uid",""+UID,"--generation",GEN,"--allowed-packages",target.packageName,"--ttl-ms","90000","--expires-elapsed-ms",""+EXPIRES,"--explicit-profile-target-v2",target.wire(),"--public-own-group-scope",scope.wire(),"--retained-cleanup-token-sha256",ProfileIdentity.sha(NONCE)});
   wire=new JSONObject().put("version",2).put("op","cleanup_retained_explicit_readonly").put("request_id",RID).put("generation",GEN).put("task_id",TASK).put("display_scope_sha256",scope.sha256).put("profile_target_sha256",target.sha256).put("nonce",NONCE).put("started_elapsed_ms",BEGAN).put("deadline_elapsed_ms",BEGAN+10000);request=parse(wire);
  }
  ExplicitReadOnlyContract.Lease lease(int display)throws Exception{
   JSONObject j=new JSONObject().put("schema",ExplicitReadOnlyContract.SCHEMA).put("capability",ExplicitProfileTarget.CAPABILITY).put("task_id",TASK).put("generation",GEN).put("owner_uid",UID).put("boot_count",17).put("created_elapsed_ms",CREATED).put("expires_elapsed_ms",EXPIRES).put("choice_wire",choice.wire()).put("target_wire",target.wire()).put("target_sha256",target.sha256).put("scope_wire",scope.wire()).put("scope_sha256",scope.sha256).put("state","CLEANUP_UNKNOWN").put("spawn_attempted",true).put("launch_attempted",false).put("display_id",display).put("last_response",JSONObject.NULL).put("retained_nonce_sha256",ProfileIdentity.sha(NONCE));
   return new ExplicitReadOnlyContract.Lease(j.toString().getBytes(StandardCharsets.UTF_8),UID);
  }
 }
 static BrokerProtocol.RetainedCleanupRequest parse(JSONObject j)throws Exception{return BrokerProtocol.RetainedCleanupRequest.parse(j.toString().getBytes(StandardCharsets.UTF_8));}
 static BrokerProtocol.Config changedConfig(Setup s,boolean general,ProfileInstallation target,PublicOwnGroupPolicy.Scope scope,String token)throws Exception{
  Constructor<BrokerProtocol.Config> c=BrokerProtocol.Config.class.getDeclaredConstructor(String.class,int.class,String.class,Set.class,long.class,long.class,ProfileInstallation.class,PublicOwnGroupPolicy.Scope.class,String.class,boolean.class);c.setAccessible(true);
  return c.newInstance("hepta-bg-"+GEN,UID,GEN,Collections.singleton(s.target.packageName),90000L,EXPIRES,target,scope,token,general);
 }
 static JSONObject physical()throws Exception{
  JSONObject facts=new JSONObject();for(int id:new int[]{0,1})facts.put(""+id,new JSONObject().put("display_id",id).put("unique_id",id==0?"local:100":"local:101").put("type",1).put("state",2).put("rotation",0).put("width",id==0?1080:720).put("height",id==0?2400:1066));
  return new JSONObject().put("schema","hepta.general-app-physical-observation.v1").put("before",facts).put("after",new JSONObject(facts.toString())).put("presentation_deltas",new JSONObject());
 }
 static void report(String mode)throws Exception{System.out.println(new JSONObject().put("schema","hepta.032.actual-class-host-test.v1").put("mode",mode).put("passed",true).put("checks",checks).put("expected_refusals",refusals).put("names",new JSONArray(names)).put("framework_census_fixture",true).put("phone_operations",0).put("old_phone_owner_resolved",false));}
}
