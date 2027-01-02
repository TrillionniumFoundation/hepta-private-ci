package org.trillionnium.hepta.background;
import org.json.JSONObject;

/** Validate a later owned-process exit without rewriting the earlier EOF observation.
 * Invoked only at the original read() join, after all raw-original hashes and current
 * origin retirement/exit/lease checks. This validator performs no effects or writes.
 */
public final class GeneralAppExitAfterDrain {
    private GeneralAppExitAfterDrain() {}
    private static void need(boolean value,String code)throws Exception {GeneralAppContract.need(value,"GENERAL_COMPLETED_EXIT_AFTER_DRAIN_"+code);}
    private static String s(JSONObject value,String key)throws Exception{return GeneralAppContract.string(value,key);}
    private static long n(JSONObject value,String key)throws Exception{return GeneralAppContract.number(value,key);}
    private static void flag(JSONObject value,String key,boolean expected)throws Exception {
        need(Boolean.valueOf(expected).equals(value.get(key)),"FLAG_"+key);
    }
    public static void require(JSONObject drain,GeneralAppContract.Lease lease,byte[] completeStdout,long observed,
                               JSONObject resource,JSONObject currentOrigin)throws Exception {
        if(Boolean.TRUE.equals(drain.get("process_exit_observed"))) {
            GeneralAppCompletedRecovery.requireOriginalDrain(drain,lease,completeStdout,observed);
            return;
        }
        // Preserve the complete original non-exit drain contract and raw false/null history.
        GeneralAppContract.keys(drain,"schema","task_id","generation","finished_elapsed_ms","captured_bytes",
                "captured_sha256","output_eof","output_overflow","output_read_failed","stream",
                "process_exit_observed","exit_code","exit_observation","diagnostic_only","provides_cleanup_proof");
        need(completeStdout!=null&&"hepta.general-app-broker-drain.v1".equals(s(drain,"schema"))
                &&lease.task.equals(s(drain,"task_id"))&&lease.generation.equals(s(drain,"generation"))
                &&n(drain,"finished_elapsed_ms")>=lease.created&&n(drain,"finished_elapsed_ms")<=observed
                &&n(drain,"captured_bytes")==completeStdout.length
                &&s(drain,"captured_sha256").equals(GeneralAppContract.sha(completeStdout)),"DRAIN_IDENTITY");
        flag(drain,"output_eof",true);flag(drain,"output_overflow",false);flag(drain,"output_read_failed",false);
        flag(drain,"process_exit_observed",false);flag(drain,"diagnostic_only",true);flag(drain,"provides_cleanup_proof",false);
        need(drain.get("exit_code")==JSONObject.NULL&&"nonblocking_after_drain".equals(s(drain,"exit_observation")),"HISTORICAL_NON_EXIT");
        JSONObject stream=drain.getJSONObject("stream");
        GeneralAppContract.keys(stream,"schema","file","limit_bytes","opened","bytes_written","synced","closed",
                "path_identity_checked_after_writes","drain_finished","persistence_failure","receipt_failure","diagnostic_only","provides_cleanup_proof");
        need("hepta.general-app-broker-output-stream.v1".equals(s(stream,"schema"))&&"broker-output-stream.txt".equals(s(stream,"file"))
                &&n(stream,"limit_bytes")==2097152&&n(stream,"bytes_written")==completeStdout.length
                &&stream.get("persistence_failure")==JSONObject.NULL&&stream.get("receipt_failure")==JSONObject.NULL,"STREAM_IDENTITY");
        for(String key:new String[]{"opened","synced","closed","path_identity_checked_after_writes","drain_finished","diagnostic_only"})flag(stream,key,true);
        flag(stream,"provides_cleanup_proof",false);
        // The original capture() obtains this current observation from the same Resource.broker.exitValue().
        need(currentOrigin!=null&&"hepta.general-app-completed-broker-origin.v1".equals(s(currentOrigin,"schema")),"CURRENT_ORIGIN");
        GeneralAppCompletedRecovery.identity(currentOrigin,lease);
        need(lease.journalSha256.equals(s(currentOrigin,"journal_sha256"))&&n(currentOrigin,"observed_elapsed_ms")==observed
                &&n(currentOrigin,"exit_code")==0,"CURRENT_ORIGIN_BINDING");
        for(String key:new String[]{"operation_retired","cancellation_worker_drained","visual_capture_drained","permission_worker_drained",
                "process_exit_observed","output_eof","drain_work_finished","independent_current_absence_required"})flag(currentOrigin,key,true);
        for(String key:new String[]{"output_overflow","output_read_failed","provides_cleanup_proof","historical_cleanup_rewritten","grants_action_authority"})flag(currentOrigin,key,false);
        need(resource!=null&&"hepta.general-app-resource-terminal.v1".equals(s(resource,"schema")),"RESOURCE_DOMAIN");
        GeneralAppCompletedRecovery.identity(resource,lease);
        flag(resource,"cleanup_known",false);flag(resource,"cancellation_worker_drained",true);
        for(String key:new String[]{"broker_exit_observed","broker_exit_wait_attempted","broker_output_eof","broker_output_snapshot_complete"})flag(resource,key,true);
        for(String key:new String[]{"broker_output_overflow","broker_output_read_failed","broker_output_drain_alive"})flag(resource,key,false);
        need(n(resource,"broker_exit_code")==0&&resource.get("broker_exit_observation_failure")==JSONObject.NULL
                &&resource.get("broker_exit_observation_error")==JSONObject.NULL&&resource.get("broker_output_read_error")==JSONObject.NULL
                &&n(resource,"broker_output_bytes")==completeStdout.length
                &&s(resource,"broker_output_sha256").equals(GeneralAppContract.sha(completeStdout))
                &&PublicProfileBusinessAbsenceRecovery.same(resource.getJSONObject("broker_output_stream"),stream),"RESOURCE_EXIT_AND_COMPLETE_STDOUT");
    }
}
