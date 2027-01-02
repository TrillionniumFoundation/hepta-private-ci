package org.trillionnium.hepta.background;

import org.json.JSONObject;
import static org.trillionnium.hepta.background.GeneralAppNeverEffectiveOrigin.*;

/** Exact historical HTP316 pre-native cleanup. Does not infer current absence,
 * grant an action, recreate a native owner or change the failed business result.
 * Model calls use the original Run thread; the terminal separately proves the
 * cancellation worker and visual callbacks drained. No independent model-process
 * exit is invented for this in-process adapter. */
public final class GeneralAppHcsnPreNativeEvidence {
    public static final String CLEANUP_FILE="HCSN-LEASED-HTP-CLEANUP.json";
    public static final String CONFIG_FILE="HCSN-RUNTIME-CONFIG.json";
    public static final String DOMAIN="hcsn_htp316_pre_native_wm_identity_refusal_before_listen";
    public static final String FAILURE="RETIRED_FOREIGN_WM_WINDOW_UID_PACKAGE";
    public static final String REFUSAL="org.trillionnium.hepta.background.ProfileTaskPolicy$Refusal";
    public static final String PROFILE="hepta-leased-stem-htp-fp32-f64-state316-notally";
    private static final String STEM="101fee84aec8868f4c41004f77f78ed385d3bb5a3ed3991c1ca101bc38107fc6";
    private static final String HEAD="936d8e414eb284d1b53c3e85ef5f18238e7de266ce8da7f852c05f07970d0929";
    private static final String FEATURE="hepta.phone-neutral32-owned-notally.v1";
    private static final String STATE="hepta.leased-stem-state-owner.316f64.v1";
    private static final String BACKEND="QNN237-HTP-custom-scalar-FP32";
    private GeneralAppHcsnPreNativeEvidence(){}

    /** Selection only. Full tuple, terminal, raw receipt and config checks follow. */
    public static boolean candidate(GeneralAppContract.Lease lease)throws Exception{
        if(lease==null)return false;
        JSONObject m=lease.json().optJSONObject("model_cleanup");
        return m!=null&&Boolean.FALSE.equals(m.opt("process_started"))
                &&Boolean.TRUE.equals(m.opt("cleanup_known"))&&Boolean.TRUE.equals(m.opt("receipt_valid"))
                &&Boolean.FALSE.equals(m.opt("process_exit_observed"))&&m.opt("exit_code")==JSONObject.NULL;
    }
    public static String workerGeneration(GeneralAppContract.Lease lease)throws Exception{
        JSONObject m=lease.json().getJSONObject("model_cleanup");requireTuple(m,lease);return s(m,"generation");
    }
    static void requireTuple(JSONObject m,GeneralAppContract.Lease lease)throws Exception{
        GeneralAppContract.keys(m,"cleanup_known","process_started","process_exit_observed","exit_code",
                "generation","task_id","receipt_valid","receipt_sha256");
        flag(m,"cleanup_known",true);flag(m,"receipt_valid",true);flag(m,"process_started",false);
        flag(m,"process_exit_observed",false);nil(m,"exit_code");
        need(lease.task.equals(s(m,"task_id"))&&s(m,"generation").matches("[0-9a-f]{32}")
                &&ProfileIdentity.hash(s(m,"receipt_sha256")),"GENERAL_HCSN_PRE_NATIVE_TUPLE");
    }
    /** Accept a config copy only when it is the exact original runtime bytes named
     * by the immutable cleanup receipt. The caller freezes these bytes in its new
     * recovery attempt before capturing the origin; later current config changes
     * cannot substitute for this historical input. */
    public static void requireConfiguration(GeneralAppContract.Lease lease,byte[] cleanup,byte[] config)throws Exception{
        JSONObject m=lease.json().getJSONObject("model_cleanup");requireTuple(m,lease);
        need(cleanup!=null&&cleanup.length>0&&cleanup.length<=GeneralAppContract.MAX_JOURNAL
                &&s(m,"receipt_sha256").equals(GeneralAppContract.sha(cleanup)),"GENERAL_HCSN_PRE_NATIVE_RECEIPT_SHA");
        JSONObject raw=GeneralAppContract.object(cleanup);
        need(config!=null&&config.length>0&&config.length<=GeneralAppContract.MAX_JOURNAL
                &&s(raw,"runtime_config_sha256").equals(GeneralAppContract.sha(config)),"GENERAL_HCSN_PRE_NATIVE_CONFIG_SHA");
        JSONObject c=GeneralAppContract.object(config);
        GeneralAppContract.keys(c,"schema","model_profile","compute","stem_payload_sha256","phone_head_sha256",
                "phone_head_revision","feature_abi","state_abi","input_values","state_values","state_scalar",
                "original_outputs","phone_outputs","worker_threads","workflow_scope","backend","sdk_build",
                "artifact_manifest_schema","cancellation");
        eq(c,"schema","hepta.local-runtime.leased-stem-htp316.v1");eq(c,"model_profile",PROFILE);
        eq(c,"compute","npu");eq(c,"stem_payload_sha256",STEM);eq(c,"phone_head_sha256",HEAD);
        eq(c,"phone_head_revision","masked-independent-r2");eq(c,"feature_abi",FEATURE);eq(c,"state_abi",STATE);
        eq(c,"state_scalar","f64");eq(c,"workflow_scope","owned-notally-only");eq(c,"backend",BACKEND);
        eq(c,"sdk_build","v2.37.0.250724175447_124859");eq(c,"artifact_manifest_schema","hepta.leased316-htp-app-artifacts.v1");
        eq(c,"cancellation","original-owner-retire-and-drain");
        need(n(c,"input_values")==32&&n(c,"state_values")==316&&n(c,"original_outputs")==28
                &&n(c,"phone_outputs")==28&&n(c,"worker_threads")==1,"GENERAL_HCSN_PRE_NATIVE_CONFIG_ABI");
    }
    static void require(GeneralAppContract.Lease lease,JSONObject task,JSONObject close,
            byte[] cleanup,byte[] config,long observed)throws Exception{
        requireConfiguration(lease,cleanup,config);
        JSONObject raw=GeneralAppContract.object(cleanup),m=lease.json().getJSONObject("model_cleanup");
        GeneralAppContract.keys(raw,"schema","task_id","worker_generation","runtime_generation","runtime_config_sha256",
                "model_profile","architecture","stem_sha256","phone_head_sha256","feature_abi","state_abi","input_features",
                "state_values","state_scalar","original_output_heads","independent_phone_output_heads","compute","backend",
                "dense_scalar","state_arithmetic","cpu_dense_fallback","npu_configuration_selected","legacy_state64_used",
                "hardware_precision_observed","deadline_guarantees_call_return","external_model_used","old_llm_used",
                "process_started","created_android_window","grants_action_authority","owner_thread_id","hia316_loaded",
                "hia316_library_sha256","hia316_code_sha256","runtime_binding_sha256","last_cleanup_error",
                "native_receipt_journal","native_hardware_counts_inferred_from_model_forwards","stage",
                "initialization_attempted","ready_observed","native_cleanup_known","process_exit_observed",
                "model_slot_release_permitted_by_cleanup","ended_elapsed_ms");
        eq(raw,"schema","hepta.leased-stem-htp-owned-model-evidence.v1");
        eq(raw,"task_id",lease.task);eq(raw,"worker_generation",s(m,"generation"));
        eq(raw,"runtime_generation",s(task,"runtime_generation"));eq(raw,"model_profile",PROFILE);eq(task,"model_profile",PROFILE);
        eq(raw,"architecture","hepta.leased-stem.2x64-state316-f64.v1");
        eq(raw,"stem_sha256",STEM);eq(raw,"phone_head_sha256",HEAD);eq(raw,"feature_abi",FEATURE);eq(raw,"state_abi",STATE);
        eq(raw,"state_scalar","f64");eq(raw,"compute","npu");eq(raw,"backend",BACKEND);eq(raw,"dense_scalar","f32");
        eq(raw,"state_arithmetic","Java StrictMath f64");eq(raw,"stage","htp_owned_cleanup_completed");
        eq(raw,"native_receipt_journal","HTP-<native-call-sequence>-<operation>.json");
        need(n(raw,"input_features")==32&&n(raw,"state_values")==316&&n(raw,"original_output_heads")==28
                &&n(raw,"independent_phone_output_heads")==28&&n(raw,"owner_thread_id")>0,"GENERAL_HCSN_PRE_NATIVE_ABI");
        for(String k:new String[]{"cpu_dense_fallback","legacy_state64_used","hardware_precision_observed",
                "deadline_guarantees_call_return","external_model_used","old_llm_used","process_started",
                "created_android_window","grants_action_authority","hia316_loaded",
                "native_hardware_counts_inferred_from_model_forwards","initialization_attempted","ready_observed",
                "process_exit_observed"})flag(raw,k,false);
        for(String k:new String[]{"npu_configuration_selected","native_cleanup_known","model_slot_release_permitted_by_cleanup"})flag(raw,k,true);
        for(String k:new String[]{"hia316_library_sha256","hia316_code_sha256","runtime_binding_sha256","last_cleanup_error"})nil(raw,k);
        need(n(raw,"ended_elapsed_ms")>=lease.created&&n(raw,"ended_elapsed_ms")>=n(close,"finished_elapsed_ms")
                &&n(raw,"ended_elapsed_ms")<=observed,"GENERAL_HCSN_PRE_NATIVE_CLEANUP_CLOCK");
        // Exact closed keys above reject an actual holder, model/owner, dense
        // driver, accepted calls, completed native events, HIA calls or commits.
        for(String k:new String[]{"tool_workflow_complete","model_reported_complete","goal_verified","cancellation_worker_failed"})flag(task,k,false);
        for(String k:new String[]{"cancellation_worker_drained","visual_capture_drained"})flag(task,k,true);
        need(n(task,"model_rounds")==0&&n(task,"action_attempts")==0&&n(task,"routing_model_requests")==0
                &&task.getJSONArray("steps").length()==0&&task.getJSONArray("grounding_rejections").length()==0,
                "GENERAL_HCSN_PRE_NATIVE_NO_MODEL_OR_APP_EFFECT");
        for(String k:new String[]{"application_selection","model_preparation","calculator_tool_workflow","moto_notes_tool_workflow",
                "notally_tool_workflow","product_search_tool_workflow","hcsn_jd_query_workflow","hcsn_flight_preparation",
                "product_detail_tool_workflow","flight_city_tool_workflow","calendar_date_tool","flight_query_tool_workflow",
                "calendar_read_grant","model_summary"})nil(task,k);
        need(same(m,task.getJSONObject("model_cleanup")),"GENERAL_HCSN_PRE_NATIVE_TERMINAL_TUPLE");
    }
    private static void eq(JSONObject object,String key,String expected)throws Exception{
        need(expected.equals(s(object,key)),"GENERAL_HCSN_PRE_NATIVE_FIELD_"+key);
    }
}
