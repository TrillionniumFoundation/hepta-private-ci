"""Check published evidence with rational arithmetic. No upstream scripts imported."""
import ast
from fractions import Fraction as F
import json
from pathlib import Path
import subprocess
import sys

from .milestone24 import ROOT, pin, need, metrics
from .milestone25 import HEAD as PREV
from . import milestone25
from . import milestone24

HEAD = "da9e4800954dba524804a4e5ad93ca60c29af66e"
NAME = "MILESTONE_26_PUBLICATION.json"
HERE = Path(__file__).parent
KEYS = ("mean","calls","risk","J")


def records(root):
    def git(*args):
        return subprocess.check_output(["git","--no-lazy-fetch","-C",str(root),*args])
    need(git("cat-file","commit",HEAD).splitlines()[1]==b"parent "+PREV.encode())
    changed = {}
    for record in git("diff-tree","-r","--no-renames",PREV,HEAD).decode().splitlines():
        _,_,_,oid,mode,path = record.split()
        need(mode in ("M","A") and path.startswith(ROOT))
        changed[path[len(ROOT):]] = oid
    manifest = json.loads(git("cat-file","blob",changed.pop(NAME)))
    need(not manifest["new_scientific_execution_during_publication"])
    need(not manifest["checkpoint_or_individual_TRAIN_inputs_included"])
    need(len(changed)==len(manifest["files"])==53 and
         {r["path"] for r in manifest["files"]}==set(changed))
    seen,py,total = {},0,0
    for row in manifest["files"]:
        k = row["path"]
        need(row["git_blob"]==changed[k])
        raw = git("cat-file","blob",changed[k])
        need(pin(raw)==dict(bytes=row["bytes"],sha256=row["sha256"]))
        total += len(raw)
        if k.endswith(".py"):
            need(pin(raw)==row["original"])
            ast.parse(raw.decode(),filename=k)
            py += 1
        if k.endswith(".json"):
            seen[k] = raw
    need(py==manifest["python_AST_files"]==16)
    def get(suffix):
        body, = (v for k,v in seen.items() if k==suffix+".json")
        return json.loads(body)
    return get,dict(entries=len(changed),python=py,bytes=total)


def audit(root,checkpoint):
    material,manifest = milestone24.material(root)
    prior = milestone24.review((material,manifest),checkpoint)
    need(prior==json.loads((HERE/"milestone24.json").read_bytes()))
    m25 = milestone25.review(root,checkpoint)
    need(m25==json.loads((HERE/"milestone25.json").read_bytes()))
    before = milestone25.records(root)[0]("actual_public_v1/PUBLIC_RESULT")
    get,summary = records(root)
    pack = get("e6_fresh_holdout_archive_prepare_v1/public_q1/PUBLIC_RESULT")
    need(pack["pins"]["original_scientific_result"]==before["original_result"])
    need(pack["metadata_archive_passed"] and not pack["new_scientific_calls"] and
         not pack["quality_decision_changed"] and not pack["production_eligible"])
    need(pack["member_count_including_manifest"]==1+pack["payload_count"]==8383)
    subtotal = sum(pack[k+"_payloads"] for k in ("source_package","original_input","original_run"))
    gap = pack["payload_count"]-subtotal
    # The three visible subtotals are not declared to be exhaustive.
    need(gap==77 and pack["original_science_registry_checks"]==2*pack["original_science_registry_entries"])
    chunks = pack["local_readback"]["chunk_count"]
    need(chunks==(pack["archive"]["bytes"]+65535)//65536==205)
    event = get("e6_selected_actor_distribution_local_event_v2/public_actual_q1/PUBLIC_RESULT")
    counts = event["counts"]
    need(counts["actual_Actor_action_rows_consumed"]==prior["upstream"]["positive_physical_rows_joined"])
    need(counts["action_words_decoded"]==counts["physical_states_parsed"]==57635)
    need(event["new_independent_root_forward_calls"]==counts["independent_selected_root_forward_returns"]==
         counts["independent_selected_root_forward_attempts"]==counts["actual_selected_root_pmfs"]==128)
    need(event["passed"] and event["arithmetic_passed"] and event["all_world_joint_PMF_equal_to_retained_event_PMFS"])
    need(not any(event["new_"+k] for k in ("worlds","TEST_queries","model_calls","Actor_calls","candidate_selections")))
    z = {k:F(v) for k,v in event["metrics_exact_saved_strings"].items()}
    need(z["tail_mass_strict"]<=F(1,20)<=z["tail_mass_weak"] and z["risk"]==z["eta"]+20*z["hinge"])
    path = milestone24.RADIUS+"run_q1/RESULT.json"
    original = json.loads(material[path])["selection"]["selected"]["cell"]
    for k,v in metrics(original).items():
        need(z[k]==v)
    folder = "native_bias3_owned_roundtrip_context_recovery_v3/public_actual_q1/"
    native,back = get(folder+"PUBLIC_RESULT"),get(folder+"READBACK_EVIDENCE")
    other = json.loads((HERE.parent/"budget159/stopping/main24/owned/results.json").read_bytes())
    kernel = native["kernel"]
    q = other["qualification"]
    need((kernel["image"],kernel["source_sha256"],kernel["core_sha256"])==(q["elf"],q["source"],q["core"]))
    owned = native["actual_owned"]
    link = native["candidate_identity"]
    need(link["frontier_result"]==prior["selection_original"])
    need(owned["forward_candidate_bytes"]==prior["rebuilt"]["candidate"]==m25["candidate"]==
         link["candidate4"]==before["candidate_identity"])
    need(owned["restored_parent_bytes"]==prior["rebuilt"]["original"])
    for direction,identity in (("forward","forward_candidate_bytes"),("inverse","restored_parent_bytes")):
        buf = other["service"]["buffers"][direction][2]
        need(dict(bytes=buf["byte_length"],sha256=buf["sha256"])==owned[identity])
    need(native["passed"] and native["previous_failure"]["preserved"] and owned["complete32_restore_passed"])
    need(owned["forward_status"]==owned["inverse_status"]==owned["active_leases_after"]==0)
    need(owned["cleanup_confirmed"] and owned["owner_closed"] and owned["pending_invocations_after"]==[])
    run = native["observed_counts"]
    need(run["actual_owned_native_executions"]==run["owned_request_intents"]==run["completed_owned_records"]==
         owned["confirmed_native_returns"]==2)
    need(run["total_new_native_executions"]==run["borrowed_guard_native_executions"]+2==4)
    need(not any(run[k] for k in ("PMF","TEST","checkpoint_writes","model","oracle")))
    need(not any(native["authority"][k] for k in ("quality_evaluated","production_adoption","production_eligible")))
    gate = native["source_and_gate"]
    need(back["original_evidence"]==native["original_evidence"] and back["all_original_run_bytes_equal_gate_and_capture"])
    need(back["complete_bytes"]==gate["complete_output_bytes"]==3486905)
    need(back["complete_file_count"]==gate["complete_output_files"]==
         back["newly_transferred_original_member_count"]+back["reused_original_archive_member_count"]==179)
    return dict(head=HEAD,source=summary,archive_members=pack["member_count_including_manifest"],
                original=before["original_result"],activation=counts["actual_Actor_action_changes"],
                matched_training={k:float(v) for k,v in z.items()},independent_root_forwards=128,
                matched_kernel=kernel,matched_bias=link["candidate4"],owned=run["actual_owned_native_executions"],
                original_run_files=back["complete_file_count"],fresh_samples=0,visible_subtotal=subtotal,arithmetic_gap=gap,
                raw_archive_checked=False,
                independent_cloud_replay=False,production=False)


if __name__=="__main__":
    print(json.dumps(audit(Path(sys.argv[1]),Path(sys.argv[2]).read_bytes()),indent=2,sort_keys=True))
