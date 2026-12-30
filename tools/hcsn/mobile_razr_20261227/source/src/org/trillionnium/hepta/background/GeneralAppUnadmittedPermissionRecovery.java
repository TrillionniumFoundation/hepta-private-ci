package org.trillionnium.hepta.background;

import org.json.JSONObject;

/**
 * A failed preparation that never admitted a permission worker has no runtime
 * handoff observation to join. This decoder only recognizes that exact retired
 * state. It performs no effects and supplies no cleanup or action authority.
 *
 * Original requirePermission() still validates task/generation/target/scope,
 * owner/authorization/preparation, clocks and retired/drained flags first.
 * Original completed-origin still requires the same Resource Process exit zero,
 * immutable raw originals and independent current absence before retirement.
 */
final class GeneralAppUnadmittedPermissionRecovery {
    private GeneralAppUnadmittedPermissionRecovery() {}
    private static void need(boolean value,String code)throws Exception {
        GeneralAppContract.need(value,"GENERAL_COMPLETED_UNADMITTED_"+code);
    }
    private static String s(JSONObject value,String key)throws Exception {
        return GeneralAppContract.string(value,key);
    }
    private static long n(JSONObject value,String key)throws Exception {
        return GeneralAppContract.number(value,key);
    }
    private static void flag(JSONObject value,String key,boolean expected)throws Exception {
        need(Boolean.valueOf(expected).equals(value.get(key)),"FLAG_"+key);
    }

    static void require(JSONObject start,JSONObject terminal,GeneralAppContract.Lease lease,long observed)throws Exception {
        if(!Boolean.FALSE.equals(terminal.get("runtime_handoff_observed"))) {
            GeneralAppCompletedRecovery.requireObservedRuntimePermission(start,terminal,lease,observed);
            return;
        }
        GeneralAppContract.keys(start,"schema","task_id","generation","owner_sha256","authorization_sha256",
                "owner_goal_sha256","target_sha256","scope_sha256","preparation_id","started_elapsed_ms",
                "deadline_elapsed_ms","owner_goal","controller_ui_locator","controller_locator_is_authority",
                "business_model_used","permission_grant_supported","automatic_retry","controller_runtime_handoff",
                "start_attempt_id","start_attempt_request_sha256","runtime_handoff_observed",
                "root_handoff_is_pending","serialized_evidence_is_authority");
        GeneralAppContract.keys(terminal,"schema","task_id","generation","owner_sha256","authorization_sha256",
                "owner_goal_sha256","target_sha256","scope_sha256","preparation_id","started_elapsed_ms",
                "deadline_elapsed_ms","preparation_completed","worker_admitted","worker_drained","retired","worker",
                "permission_grant_supported","business_model_used","business_success_claimed","grants_action_authority",
                "error","finished_elapsed_ms","controller_runtime_handoff","start_attempt_id","start_attempt_request_sha256",
                "runtime_handoff_observed","runtime_handoff_initial","runtime_handoff_latest","serialized_evidence_is_authority");
        need("hepta.general-app-permission-start.runtime-handoff.v1".equals(s(start,"schema"))
                &&"hepta.general-app-permission-terminal.runtime-handoff.v1".equals(s(terminal,"schema")),"DOMAIN");
        need("same-owner-after-visible-bind.v1".equals(s(start,"controller_runtime_handoff"))
                &&s(start,"controller_runtime_handoff").equals(s(terminal,"controller_runtime_handoff"))
                &&s(start,"start_attempt_id").matches("[0-9a-f]{32}")
                &&ProfileIdentity.hash(s(start,"start_attempt_request_sha256"))
                &&s(start,"start_attempt_id").equals(s(terminal,"start_attempt_id"))
                &&s(start,"start_attempt_request_sha256").equals(s(terminal,"start_attempt_request_sha256")),"START_IDENTITY");
        flag(start,"runtime_handoff_observed",false);
        flag(start,"root_handoff_is_pending",true);
        flag(start,"serialized_evidence_is_authority",false);
        flag(terminal,"serialized_evidence_is_authority",false);
        flag(terminal,"runtime_handoff_observed",false);
        flag(terminal,"preparation_completed",false);
        flag(terminal,"worker_admitted",false);
        flag(terminal,"worker_drained",true);
        flag(terminal,"retired",true);
        need(terminal.get("worker")==JSONObject.NULL
                &&terminal.get("runtime_handoff_initial")==JSONObject.NULL
                &&terminal.get("runtime_handoff_latest")==JSONObject.NULL,"NO_WORKER_OR_HANDOFF");
        need(terminal.get("error") instanceof String&&!s(terminal,"error").isEmpty(),"ORIGINAL_FAILURE_REQUIRED");

        // Preserve the observed branch's original controller and goal bindings.
        PublicPermissionControllerUi.Locator locator=PublicPermissionControllerUi.Locator.fromWire(s(start,"controller_ui_locator"));
        need(locator.uid==lease.ownerUid&&locator.ownerSha256.equals(lease.intent.ownerSha256)
                &&locator.display!=lease.display&&locator.captured<=lease.created
                &&"ctrip.android.view".equals(lease.target.packageName)
                &&n(start,"deadline_elapsed_ms")<=lease.expires-30000L,"CONTROLLER");
        JSONObject goal=start.getJSONObject("owner_goal");
        need("hepta.native-app-owner.v1".equals(s(goal,"schema"))
                &&"native_flight_results".equals(s(goal,"kind"))
                &&lease.target.packageName.equals(s(goal,"package_name"))
                &&lease.intent.ownerSha256.equals(s(goal,"owner_sha256"))
                &&s(start,"owner_goal_sha256").equals(s(goal,"contract_sha256")),"OWNER_GOAL");
        for(String key:new String[]{"owner_rewritten","grants_tool_authority","query_executed","business_verified"})
            flag(goal,key,false);
    }
}
