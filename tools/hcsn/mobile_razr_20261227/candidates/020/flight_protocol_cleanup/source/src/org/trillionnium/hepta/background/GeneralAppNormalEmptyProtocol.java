package org.trillionnium.hepta.background;

import java.io.IOException;
import java.util.Arrays;
import java.util.HashSet;
import org.json.JSONArray;
import org.json.JSONObject;

/** Read-only normal-close metadata validation. It never supplies cleanup or input authority. */
public final class GeneralAppNormalEmptyProtocol {
 private GeneralAppNormalEmptyProtocol() { }
 static void need(boolean b,String s)throws IOException{if(!b)throw new IOException(s);}
 static String s(JSONObject o,String k)throws Exception{return PublicProfileBusinessAbsenceRecovery.string(o,k);}
 static long n(JSONObject o,String k)throws Exception{return PublicProfileBusinessAbsenceRecovery.number(o,k);}
 static void keys(JSONObject o,String... k)throws Exception{PublicProfileBusinessAbsenceRecovery.keys(o,k);}
 static void no(JSONObject o,String... keys)throws Exception{for(String k:keys)need(Boolean.FALSE.equals(o.get(k)),"NORMAL_EMPTY_FALSE_FLAG:"+k);}
 static void yes(JSONObject o,String... keys)throws Exception{for(String k:keys)need(Boolean.TRUE.equals(o.get(k)),"NORMAL_EMPTY_TRUE_FLAG:"+k);}

 /** The old42 fields are still required. Both extra fields are explicitly validated below. */
 public static void requireFields(JSONObject response,String[] original)throws Exception{
  need(original.length==42&&new HashSet<String>(Arrays.asList(original)).size()==42,"NORMAL_EMPTY_ORIGINAL_FIELDS");
  String[] extended=Arrays.copyOf(original,44);extended[42]="public_display_activation";extended[43]="general_retained_empty_finalization";
  keys(response,extended);
  need(GeneralAppEmptyFinalization.CAPABILITY.equals(s(response,GeneralAppEmptyFinalization.FIELD)),"NORMAL_EMPTY_CAPABILITY");
  JSONObject a=response.getJSONObject("public_display_activation");
  keys(a,"schema","generation","scope_sha256","outcome","actual_scoped_wake_calls","global_or_default_wake","journal_required","original_lease_verified","business_success","resource_absence_proven");
  need("hepta.public-own-group.activation.v1".equals(s(a,"schema"))
      &&s(response,"generation").equals(s(a,"generation"))
      &&s(response,"display_scope_sha256").equals(s(a,"scope_sha256"))
      &&"ALREADY_ON_NO_ACTIVATION".equals(s(a,"outcome"))&&n(a,"actual_scoped_wake_calls")==0,
      "NORMAL_EMPTY_ACTIVATION_DOMAIN");
  no(a,"global_or_default_wake","journal_required","original_lease_verified","business_success","resource_absence_proven");
 }

 /** Only the specific closing census lifetime event is recognized; other failures remain refusals. */
 public static void requirePolicyDiagnostics(JSONObject response)throws Exception{
  JSONObject d=response.getJSONObject("public_policy_diagnostics");
  keys(d,"schema","first_failure","first_failure_source_locations","diagnostics_grant_authority","provides_cleanup_proof");
  need("hepta.public-policy-diagnostics.v1".equals(s(d,"schema")),"NORMAL_EMPTY_POLICY_SCHEMA");
  no(d,"diagnostics_grant_authority","provides_cleanup_proof");
  if(d.get("first_failure")==JSONObject.NULL){need(d.get("first_failure_source_locations")==JSONObject.NULL,"NORMAL_EMPTY_NO_FAILURE_SOURCE");return;}
  JSONObject f=d.getJSONObject("first_failure");
  keys(f,"phase","observed_elapsed_ms","exception_class","cause_class","reflection_wrapper_count","category","framework_read_failure_code","profile_policy_refusal_code","profile_refusal_code","monitor_read");
  need("TASK_LOCATION_CENSUS".equals(s(f,"phase"))&&"java.lang.IllegalArgumentException".equals(s(f,"exception_class"))
      &&"java.lang.IllegalArgumentException".equals(s(f,"cause_class"))&&n(f,"reflection_wrapper_count")==0
      &&"FRAMEWORK_ARGUMENT_REJECTED".equals(s(f,"category"))
      &&"PROFILE_MONITOR_LIFETIME_CHANGED".equals(s(f,"profile_policy_refusal_code"))
      &&f.get("framework_read_failure_code")==JSONObject.NULL&&f.get("profile_refusal_code")==JSONObject.NULL,
      "NORMAL_EMPTY_UNRECOGNIZED_POLICY_FAILURE");
  JSONObject m=f.getJSONObject("monitor_read");
  keys(m,"schema","started_elapsed_ms","previous_check_elapsed_ms","fixed_deadline_elapsed_ms","lease_deadline_elapsed_ms","authenticated_request_deadline_at_start","authenticated_request_bounds_census_deadline","maximum_read_ms","maximum_successful_check_gap_ms","live_observation_scope_claimed","deadline_refreshed","grants_action_or_cleanup_authority");
  need("hepta.general-profile-policy-monitor-read.v1".equals(s(m,"schema"))&&n(m,"maximum_read_ms")==4000&&n(m,"maximum_successful_check_gap_ms")==4500,"NORMAL_EMPTY_MONITOR_SCHEMA");
  yes(m,"authenticated_request_bounds_census_deadline","live_observation_scope_claimed");no(m,"deadline_refreshed","grants_action_or_cleanup_authority");
  JSONObject locations=d.getJSONObject("first_failure_source_locations");
  keys(locations,"schema","frames","frame_limit","scan_limit_per_exception","frame_limit_reached","scan_truncated","source_frame_read_failed","compiled_source_methods_only","raw_stack_recorded","exception_messages_recorded","file_paths_recorded","grants_authority");
  need("hepta.broker-operation-source-locations.v1".equals(s(locations,"schema"))&&n(locations,"frame_limit")==4&&n(locations,"scan_limit_per_exception")==32,"NORMAL_EMPTY_SOURCE_SCHEMA");
  yes(locations,"frame_limit_reached","compiled_source_methods_only");no(locations,"scan_truncated","source_frame_read_failed","raw_stack_recorded","exception_messages_recorded","file_paths_recorded","grants_authority");
  JSONArray frames=locations.getJSONArray("frames");need(frames.length()==4,"NORMAL_EMPTY_SOURCE_COUNT");
  String[] classes={"ProfileTaskPolicy","ProfileTaskPolicy$MonitorRead","PublicRetiredForeignObservation$Read","PublicRetiredForeignObservation$Read"};
  String[] methods={"need","requireFresh","<init>","<init>"};
  for(int i=0;i<4;i++){
   JSONObject frame=frames.getJSONObject(i);keys(frame,"class","method","line","exception_role");
   need(("org.trillionnium.hepta.background."+classes[i]).equals(s(frame,"class"))&&methods[i].equals(s(frame,"method"))
       &&n(frame,"line")>0&&n(frame,"line")<100000&&"last_bounded_cause".equals(s(frame,"exception_role")),"NORMAL_EMPTY_SOURCE_FRAME");
  }
 }

 /** Arguments come only from the original claimed NormalCleanupReply's private in-process fields. */
 public static void requireRpcPhase(JSONObject response,long began,long deadline,long created,long expires,long received)throws Exception{
  need(created>0&&began>=created&&received>=began&&received<deadline&&deadline<=expires,"NORMAL_EMPTY_ORIGINAL_RPC_INTERVAL");
  need("RELEASED".equals(s(response,"state"))&&"close".equals(s(response,"operation"))
      &&"client_close".equals(s(response,"terminal_reason"))&&"NOT_STARTED".equals(s(response,"profile_permission_preparation_state"))
      &&n(response,"expires_elapsed_ms")==expires,"NORMAL_EMPTY_RPC_DOMAIN");
  yes(response,"public_scope_admission_retired","public_scope_closing","profile_cleanup_known");
  no(response,"dispatched","profile_custody_retained","profile_permission_preparing");
  JSONObject cleanup=response.getJSONObject("profile_cleanup");need(cleanup.getJSONArray("owned_tasks").length()==0,"NORMAL_EMPTY_OWNED_TASKS");
  yes(cleanup,"cleanup_known","live_tasks_absent","recents_tasks_absent");no(cleanup,"foreign_tasks_present","identity_unknown");
  JSONObject detach=response.getJSONObject("public_surface_detach");
  keys(detach,"schema","admission_irrevocably_retired","state","worker_claimed","late_create_worker_claimed","identity_read_completed","adapter_entered","identity_source","api_attempted","api_returned","began_elapsed_ms","ended_elapsed_ms","worker_finished","deadline_exceeded","failure_type","surface_stopped_verified","provides_task_or_display_cleanup_proof","allows_input_or_model_resumption","shutdown_depends_on_fresh_display_binder_query");
  need("hepta.public-own-group.surface-retirement.v1".equals(s(detach,"schema"))&&"API_RETURNED_UNVERIFIED".equals(s(detach,"state"))
      &&"FROZEN_FRAMEWORK_IDENTITY".equals(s(detach,"identity_source"))&&"".equals(s(detach,"failure_type")),"NORMAL_EMPTY_RETIREMENT_SCHEMA");
  yes(detach,"admission_irrevocably_retired","worker_claimed","identity_read_completed","adapter_entered","api_attempted","api_returned","worker_finished");
  no(detach,"late_create_worker_claimed","deadline_exceeded","surface_stopped_verified","provides_task_or_display_cleanup_proof","allows_input_or_model_resumption","shutdown_depends_on_fresh_display_binder_query");
  long retiredStart=n(detach,"began_elapsed_ms"),retiredEnd=n(detach,"ended_elapsed_ms");
  need(retiredStart>=began&&retiredEnd>=retiredStart&&retiredEnd<=received,"NORMAL_EMPTY_RETIREMENT_INTERVAL");
  for(JSONObject h:new JSONObject[]{cleanup.getJSONObject("public_foreign_recent_history"),response.getJSONObject("public_profile_recent_history")}){
   long read=n(h,"current_elapsed_ms");need(read>=retiredEnd&&read<=received,"NORMAL_EMPTY_FRESH_HISTORY_INTERVAL");
  }
  requirePolicyDiagnostics(response);
  JSONObject diagnostics=response.getJSONObject("public_policy_diagnostics");
  if(diagnostics.get("first_failure")!=JSONObject.NULL){
   JSONObject f=diagnostics.getJSONObject("first_failure"),m=f.getJSONObject("monitor_read");
   long started=n(m,"started_elapsed_ms"),previous=n(m,"previous_check_elapsed_ms"),observed=n(f,"observed_elapsed_ms"),fixed=n(m,"fixed_deadline_elapsed_ms");
   need(started>=began&&previous>=created&&previous<=started&&started>=0&&started<=Long.MAX_VALUE-4000
       &&observed>=started&&observed<=retiredStart&&observed<fixed
       &&n(m,"lease_deadline_elapsed_ms")==expires&&n(m,"authenticated_request_deadline_at_start")==deadline
       &&fixed==Math.min(Math.min(started+4000,deadline),expires),"NORMAL_EMPTY_POLICY_OUTSIDE_CLOSE_INTERVAL");
  }
 }
}
