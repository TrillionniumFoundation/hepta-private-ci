package org.trillionnium.hepta.local;

import org.json.JSONArray;
import org.json.JSONObject;

/** Fresh JD query/AX evidence, kept separate from unqualified product proof.
 * This revision has no success path until real result-card semantics qualify. */
final class GeneralAppHcsnJdResult {
    private GeneralAppHcsnJdResult(){}
    static JSONObject collect(GeneralAppSession.Run run,GeneralAppObservation view,
            JSONObject querySource,JSONObject queryReturn,JSONObject submitSource,JSONObject submitReturn)throws Exception{
        need(run!=null&&view!=null&&view.run==run&&run.resource!=null,"LIVE_VIEW");
        run.requireCurrent();run.resource.requireReadActive();view.graph.requireWindowCurrent();
        need(Boolean.TRUE.equals(view.evidence.opt("complete"))&&view.graph.window.display==run.resource.display
                &&run.resource.display>1&&run.task.equals(view.evidence.optString("task_id"))
                &&run.intent.ownerSha256.equals(view.evidence.optString("owner_sha256"))
                &&run.resource.generation.equals(view.evidence.optString("generation"))
                &&run.resource.target().sha256.equals(view.evidence.optString("target_sha256"))
                &&GeneralAppHcsnJdQuery.PACKAGE.equals(view.evidence.optString("package")),"CURRENT_SCOPE");
        JSONObject progress=view.readResult.optJSONObject("jd_query_progress");
        need(progress!=null&&"hepta.jd-read-query-progress.v1".equals(progress.optString("schema"))
                &&Boolean.TRUE.equals(progress.opt("literal_query_edit_accepted"))
                &&Boolean.TRUE.equals(progress.opt("submit_accepted_and_bound"))
                &&Boolean.TRUE.equals(progress.opt("fresh_current_read_after_submit")),"ORIGINAL_QUERY_CHAIN_REQUIRED");
        JSONObject submit=progress.getJSONObject("submit");
        need(queryReturn.getString("attempt_id").equals(progress.getString("query_attempt_id"))
                &&querySource.getString("observation_id").equals(progress.getString("query_source_observation_id"))
                &&querySource.getString("graph_sha256").equals(progress.getString("query_source_graph_sha256"))
                &&submitReturn.getString("attempt_id").equals(submit.getString("attempt_id"))
                &&submitSource.getString("observation_id").equals(submit.getString("source_observation_id"))
                &&submitSource.getString("graph_sha256").equals(submit.getString("source_graph_sha256"))
                &&view.started>=submitReturn.getLong("finished_elapsed_ms"),"ACTUAL_DISPATCH_JOIN");
        JSONArray literals=new JSONArray(),nodes=view.evidence.getJSONArray("nodes");boolean truncated=false;
        for(int i=0;i<nodes.length();i++){
            JSONObject row=nodes.getJSONObject(i);
            if(!Boolean.TRUE.equals(row.opt("visible"))||row.optBoolean("password")||row.optBoolean("editable")
                    ||row.optInt("window",-1)!=view.graph.window.id)continue;
            String text=row.optString("text"),description=row.optString("description");
            if(text.isEmpty()&&description.isEmpty())continue;
            if(text.length()>256||description.length()>256){truncated=true;continue;}
            if(literals.length()>=64){truncated=true;break;}
            literals.put(new JSONObject().put("node_id",row.getString("id")).put("path",row.getString("path"))
                    .put("resource",row.optString("resource")).put("text",text).put("description",description));
        }
        return new JSONObject().put("schema","hepta.hcsn-jd-result-candidate.v1")
                .put("task_id",run.task).put("owner_sha256",run.intent.ownerSha256)
                .put("generation",run.resource.generation).put("display_id",run.resource.display)
                .put("target_sha256",run.resource.target().sha256).put("observation_id",view.id)
                .put("graph_sha256",view.graph.sha256).put("actual_query_progress",new JSONObject(progress.toString()))
                .put("accepted_query_dispatch_joined",true).put("fresh_ax_read_after_submit",true)
                .put("literal_ax_fields",literals).put("literal_fields_truncated",truncated)
                .put("literal_fields_are_product_results",false).put("product_price_attribution_verified",false)
                .put("original_result_verified",view.readResult.optBoolean("verified"))
                .put("independent_product_result_verified",false).put("business_success_claimed",false)
                .put("grants_action_authority",false).put("status","partial")
                .put("reason","jd_result_card_semantics_not_device_qualified")
                .put("missing_requirements",new JSONArray().put("current query bound to a real search-result container")
                        .put("product identity and displayed price grouped within the same observed card")
                        .put("history, recommendations, advertisements and loading surfaces excluded")
                        .put("real-device positive and negative result fixtures for the pinned installation"));
    }
    private static void need(boolean ok,String why){if(!ok)throw new IllegalStateException("HCSN_JD_RESULT_"+why);}
}
