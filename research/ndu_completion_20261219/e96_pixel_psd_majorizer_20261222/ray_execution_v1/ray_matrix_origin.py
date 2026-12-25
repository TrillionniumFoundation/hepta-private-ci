"""Original full saved-MAC/old64 admission and row iterator, without LP imports."""
import json
from vertex_lp_fields import ORDER
from vertex_lp_work import need
from vertex_lp_check import same


def pin(plan, role):
    return {k:plan["pins"][role][k] for k in ("bytes","sha256")}


def origin(reader, plan):
    need(plan["schema"]=="hepta.robust-vertex-LP.actual-inputs.v1"
         and plan["seeds"]==[7103,8207,9301] and plan["epsilon"]==[1,512]
         and plan["eta"]==5 and plan["coordinate_order"]==list(ORDER),
         "same_actual_matrix_plan")
    manifest, actual, order, h = (reader.json(k) for k in
        ("actual_manifest","actual_result","actual_order","prior_H_public"))
    need(manifest["schema"]=="hepta.e96.saved-MAC-vertices.files.v1",
         "same_completed_saved_MAC_stage")
    for role, relative in plan["actual_member_map"].items():
        need(same(manifest["files"][relative],pin(plan,role)), "same_actual_member")
    need(h["job_id"]=="1a2a8704931-d253-1d370"
         and h["request_digest"]=="12c8f7ca7f27617c4c60789f5e966fa25378a0fee6a4a9c1d6e7f6a1824892cb"
         and type(h["exit_code"]) is int and h["exit_code"]==0
         and h["state"]=="succeeded" and h["timed_out"] is h["cancelled"] is False
         and all(h[k] is True for k in ("output_complete","output_durable",
               "terminal_publication_confirmed","stdout_eof","stderr_eof"))
         and h["stdout_bytes"]==1222 and h["stderr_bytes"]==0 and h["stderr"]=="",
         "same_real_successful_MAC_H_projection")
    terminal = json.loads(h["stdout"])
    need(terminal["passed"] is True and terminal["original_sources_unchanged"] is True
         and all(terminal["manifest"][k]==pin(plan,"actual_manifest")[k] for k in ("bytes","sha256"))
         and all(terminal["result"][k]==pin(plan,"actual_result")[k] for k in ("bytes","sha256")),
         "same_actual_stdout_result_binding")
    science = actual["science"]
    need(actual["passed"] is True and actual["failure"] is None
         and actual["source_before_after_equal"] is actual["runtime_before_after_equal"] is True
         and same(actual["inputs"]["before"],actual["inputs"]["after"])
         and same(science["inputs"]["before"],science["inputs"]["after"])
         and actual["inputs"]["before"]["actual_order"]==pin(plan,"actual_order")
         and science["passed"] is True and science["new_forward_calls"]==0
         and science["new_AD_calls"]==science["new_LP_solves"]==0
         and science["actual_qplus_gradient_claimed"] is False
         and science["current_only_training_inputs"] is True
         and science["unexposed_holdout_evaluated"] is False, "complete_prior_lineage")
    identifiers = order["ids"]
    need(type(identifiers) is list and len(identifiers)==len(set(identifiers))==512
         and all(type(i) is int for i in identifiers) and order["indices"]==list(range(512))
         and order["unexposed_holdout"] is False, "same_512_retained_IDs")
    need([v["seed"] for v in science["trials"]]==plan["seeds"], "same_complete_three_seeds")
    for seed, trial in zip(plan["seeds"],science["trials"],strict=True):
        saved = reader.json(str(seed)+"/summary")
        need(same(saved,trial) and saved["complete"] is True
             and saved["coordinate_order"]==list(ORDER)
             and saved["complete_rows"]==512 and saved["complete_vertex_records"]==2049
             and saved["constraints"]==2048 and saved["uniform_root_objectives"]==1
             and saved["original_projection_exact"] is saved["original_cost_extension_exact"] is True
             and saved["old_words"]["exact"] is True
             and saved["old_words"]["old_64_gradient_words"]==98304
             and saved["old_words"]["old_moment_words"]==1536
             and saved["old_words"]["old_leaf_words"]==655360,
             "old64_gradient_leaf_moment_and_MAC_lineage_preserved")
    return identifiers


def records(stream):
    for unused in range(2049):
        yield stream.next()
    stream.finish()

