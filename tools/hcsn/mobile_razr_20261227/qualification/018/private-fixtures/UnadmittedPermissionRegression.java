package org.trillionnium.hepta.background;
import java.nio.file.*;import java.nio.charset.StandardCharsets;import java.util.*;import java.util.concurrent.Callable;import org.json.*;
/** Actual original Flight017 files; synthetic current-process arguments, no phone claim. */
public final class UnadmittedPermissionRegression {
 static final String[] N={"RESULT.json","RESOURCE-RESULT.json","BROKER-DRAIN.json","broker-output-stream.txt","GENERAL-PERMISSION-START.json","GENERAL-PERMISSION-RESULT.json"};
 static final String[] H={"723dd72609628c3d04d0a2b2aca83c159898ca78414d4203d25560ace825e9e4","6c4aee782657e6e2ed46e8224bf433d7c8cc1808de739a0f0c789ee66c7f308a","770963d226bbb9d363d0c0812ab89f1aeb263d03c95dd581e6b785387ce15751","15ce66172d147fda0a4b724f8366946dfbdaba049a672b18a741196bd425c2fe","e938756009c38096b90e1452fa602f7b819e415d1a33ca3bcf1770a98dea5ecb","f92c9de77e37715292a6da098a54e819f9f500b80f7d09d3286db9dc18abfc52"};
 static final String S=N[4],T=N[5];static final long NOW=749486600L;
 static GeneralAppContract.Lease lease;static String runtime,profile;static JSONArray rows=new JSONArray();
 static void need(boolean v,String why){if(!v)throw new AssertionError(why);}
 static byte[] enc(JSONObject j){return j.toString().getBytes(StandardCharsets.UTF_8);}
 static JSONObject obj(byte[] b)throws Exception{return new JSONObject(new String(b,StandardCharsets.UTF_8));}
 static Map<String,byte[]> copy(Map<String,byte[]> m){Map<String,byte[]> o=new LinkedHashMap<>();for(String n:N)o.put(n,m.get(n).clone());return o;}
 static GeneralAppCompletedRecovery.Originals originals(final Map<String,byte[]> f){return new GeneralAppCompletedRecovery.Originals(){public byte[] read(String n,int bound)throws Exception{byte[] b=f.get(n);need(b!=null&&b.length<=bound,"file bound "+n);return b.clone();}};}
 static GeneralAppCompletedRecovery.Origin capture(Map<String,byte[]> f,boolean retired,boolean cancel,boolean visual,boolean permission,boolean exit,Integer code,boolean eof,boolean overflow,boolean failed,boolean drain,long now)throws Exception{
  return GeneralAppCompletedRecovery.capture(lease,runtime,profile,lease.boot,now,retired,cancel,visual,permission,exit,code,eof,overflow,failed,drain,true,originals(f));
 }
 static GeneralAppCompletedRecovery.Origin capture(Map<String,byte[]> f)throws Exception{return capture(f,true,true,true,true,true,0,true,false,false,true,NOW);}
 static void check(String id,boolean accepted,String message,Callable<GeneralAppCompletedRecovery.Origin> work)throws Exception{
  Exception failure=null;GeneralAppCompletedRecovery.Origin o=null;try{o=work.call();}catch(Exception e){failure=e;}
  need(accepted==(failure==null),id+": "+(failure==null?"unexpected acceptance":failure));
  if(message!=null&&failure!=null)need(failure.toString().contains(message),id+": "+failure);
  if(o!=null){JSONObject j=o.json();need(j.getBoolean("independent_current_absence_required")&&!j.getBoolean("provides_cleanup_proof")&&!j.getBoolean("grants_action_authority")&&!j.getBoolean("historical_cleanup_rewritten"),"authority "+id);}
  rows.put(new JSONObject().put("id",id).put("expected_accept",accepted).put("pass",true).put("rejection",failure==null?JSONObject.NULL:failure.toString()));
 }
 static Map<String,byte[]> change(Map<String,byte[]> m,String name,String key,Object value)throws Exception{
  Map<String,byte[]> o=copy(m);JSONObject j=obj(o.get(name));j.put(key,value);o.put(name,enc(j));return o;
 }
 static void bad(Map<String,byte[]> m,String name,String key,Object value)throws Exception{
  final Map<String,byte[]> f=change(m,name,key,value);check(name+"/"+key+"/"+String.valueOf(value),false,null,()->capture(f));
 }
 static void nestedBad(Map<String,byte[]> m,String name,String child,String key,Object value)throws Exception{
  final Map<String,byte[]> f=copy(m);JSONObject j=obj(f.get(name));j.getJSONObject(child).put(key,value);f.put(name,enc(j));check(name+"/"+child+"/"+key,false,null,()->capture(f));
 }
 public static void main(String[] a)throws Exception{
  need(a.length==3,"mode fixture-directory output-json");boolean candidate="candidate".equals(a[0]);need(candidate||"baseline".equals(a[0]),"mode");
  Path dir=Paths.get(a[1]);byte[] journal=Files.readAllBytes(dir.resolve("ORIGINAL-JOURNAL.json"));need(GeneralAppContract.sha(journal).equals("ca1cbce4f8ae1ef11461a5900d3d04de592c6f0349e728fe6ecc560d426a7de5"),"journal pin");
  lease=new GeneralAppContract.Lease(journal,10481);final Map<String,byte[]> f=new LinkedHashMap<>();for(int i=0;i<N.length;i++){byte[] b=Files.readAllBytes(dir.resolve(N[i]));need(GeneralAppContract.sha(b).equals(H[i]),"raw pin "+N[i]);f.put(N[i],b);}
  JSONObject task=obj(f.get(N[0]));runtime=task.getString("runtime_generation");profile=task.getString("model_profile");
  need(!task.getBoolean("goal_verified")&&!task.getBoolean("cleanup_known")&&!obj(f.get(N[1])).getBoolean("broker_exit_observed"),"historical false preserved");
  need(obj(f.get(N[2])).getBoolean("process_exit_observed")&&obj(f.get(N[2])).getInt("exit_code")==0,"actual drain exit");
  check("actual_unadmitted_retired_failure_with_synthetic_current_origin",candidate,candidate?null:"GENERAL_COMPLETED_FLAG_RUNTIME_HANDOFF_OBSERVED",()->capture(f));
  if(candidate){
   for(String name:new String[]{S,T})for(String key:new String[]{"task_id","generation","owner_sha256","authorization_sha256","owner_goal_sha256","target_sha256","scope_sha256","preparation_id","start_attempt_id","start_attempt_request_sha256"})bad(f,name,key,"wrong-identity");
   for(String key:new String[]{"preparation_completed","worker_admitted","runtime_handoff_observed","serialized_evidence_is_authority","permission_grant_supported","business_model_used","business_success_claimed","grants_action_authority"})bad(f,T,key,true);
   for(String key:new String[]{"worker_drained","retired"})bad(f,T,key,false);
   for(String key:new String[]{"worker","runtime_handoff_initial","runtime_handoff_latest"})bad(f,T,key,new JSONObject());
   bad(f,T,"worker_admitted","false");bad(f,T,"runtime_handoff_observed","false");
   bad(f,T,"error",JSONObject.NULL);bad(f,T,"error","");
   for(String key:new String[]{"runtime_handoff_observed","serialized_evidence_is_authority","controller_locator_is_authority","business_model_used","permission_grant_supported","automatic_retry"})bad(f,S,key,true);
   bad(f,S,"root_handoff_is_pending",false);
   bad(f,S,"schema","hepta.general-app-permission-start.v1");bad(f,T,"schema","hepta.general-app-permission-terminal.v1");
   bad(f,S,"extra_action_authority",true);bad(f,T,"extra_action_authority",true);
   bad(f,S,"controller_runtime_handoff","different");bad(f,T,"controller_runtime_handoff","different");
   bad(f,S,"started_elapsed_ms",lease.created-1);bad(f,S,"deadline_elapsed_ms",lease.expires+1);
   bad(f,T,"started_elapsed_ms",lease.created-1);bad(f,T,"deadline_elapsed_ms",lease.expires+1);bad(f,T,"finished_elapsed_ms",NOW+1);
   bad(f,S,"controller_ui_locator",obj(f.get(S)).getString("controller_ui_locator").replace("|10481|","|10482|"));
   bad(f,S,"controller_ui_locator",obj(f.get(S)).getString("controller_ui_locator").replace("|979|","|980|"));
   for(String key:new String[]{"owner_rewritten","grants_tool_authority","query_executed","business_verified"})nestedBad(f,S,"owner_goal",key,true);
   for(String key:new String[]{"schema","kind","package_name","owner_sha256","contract_sha256"})nestedBad(f,S,"owner_goal",key,"wrong");
   final Map<String,byte[]> missing=copy(f);JSONObject x=obj(missing.get(T));x.remove("worker");missing.put(T,enc(x));check("missing_explicit_null_worker",false,null,()->capture(missing));
   bad(f,N[0],"physical_input_count",1);
   nestedBad(f,N[1],"model_cleanup","cleanup_known",false);bad(f,N[2],"exit_code",1);
   check("current_operation_not_retired",false,null,()->capture(f,false,true,true,true,true,0,true,false,false,true,NOW));
   check("current_cancellation_not_drained",false,null,()->capture(f,true,false,true,true,true,0,true,false,false,true,NOW));
   check("current_visual_not_drained",false,null,()->capture(f,true,true,false,true,true,0,true,false,false,true,NOW));
   check("current_permission_not_drained",false,null,()->capture(f,true,true,true,false,true,0,true,false,false,true,NOW));
   check("current_process_not_exited",false,null,()->capture(f,true,true,true,true,false,null,true,false,false,true,NOW));
   check("current_process_nonzero_exit",false,null,()->capture(f,true,true,true,true,true,70,true,false,false,true,NOW));
   check("current_output_not_eof",false,null,()->capture(f,true,true,true,true,true,0,false,false,false,true,NOW));
   check("current_output_overflow",false,null,()->capture(f,true,true,true,true,true,0,true,true,false,true,NOW));
   check("current_output_failed",false,null,()->capture(f,true,true,true,true,true,0,true,false,true,true,NOW));
   check("current_drain_unfinished",false,null,()->capture(f,true,true,true,true,true,0,true,false,false,false,NOW));
   final GeneralAppCompletedRecovery.Origin accepted=capture(f);
   for(String name:N){final Map<String,byte[]> changed=copy(f);byte[] b=changed.get(name);changed.put(name,Arrays.copyOf(b,b.length+1));check("raw_SHA_changed_after_capture/"+name,false,null,()->GeneralAppCompletedRecovery.read(accepted.bytes(),lease,lease.boot,NOW,originals(changed)));}
   for(String key:new String[]{"provides_cleanup_proof","grants_action_authority","historical_cleanup_rewritten"}){final JSONObject j=accepted.json();j.put(key,true);check("origin/"+key,false,null,()->GeneralAppCompletedRecovery.read(enc(j),lease,lease.boot,NOW,originals(f)));}
   final JSONObject noAbsence=accepted.json();noAbsence.put("independent_current_absence_required",false);check("current_absence_cannot_be_bypassed",false,null,()->GeneralAppCompletedRecovery.read(enc(noAbsence),lease,lease.boot,NOW,originals(f)));
   JSONObject pins=accepted.json().getJSONObject("original_files");for(int i=0;i<N.length;i++)need(H[i].equals(pins.getJSONObject(N[i]).getString("sha256")),"original SHA not retained "+N[i]);
  }
  for(int i=0;i<N.length;i++)need(H[i].equals(GeneralAppContract.sha(f.get(N[i]))),"raw original mutated");
  JSONObject result=new JSONObject().put("schema","hepta.completed-unadmitted-permission.host-regression.v1").put("pass",true).put("mode",a[0]).put("case_count",rows.length()).put("cases",rows).put("producer_class_source",GeneralAppCompletedRecovery.class.getProtectionDomain().getCodeSource().getLocation().toString()).put("actual_raw_originals",true).put("current_origin_arguments_synthetic",true).put("actual_phone_recovery_qualified",false).put("original_failure_and_resource_false_preserved",true).put("independent_current_absence_required",true).put("business_success_claimed",false).put("phone_calls",0);
  Files.write(Paths.get(a[2]),(result.toString(2)+"\n").getBytes(StandardCharsets.UTF_8),StandardOpenOption.CREATE_NEW);System.out.println(result.toString());
 }
}
