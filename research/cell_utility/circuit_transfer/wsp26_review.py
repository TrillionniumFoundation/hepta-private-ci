"""Cross-bind three WSP publications, exact expected shortfall and native roundtrip counters."""
from fractions import Fraction as F
from hashlib import sha1,sha256
import json
from pathlib import Path
import sys

import wsp24_review as m24
import wsp25_review as m25
from wsp24_review import require

MAIN="da9e4800954dba524804a4e5ad93ca60c29af66e"
MANIFEST="31a8c3f90915051d49238a96b9b239a6d9e3eadeaa2f51ee2fce5c2ae37eac4e"
INDEX="d7b7b269e9c7605e0d04d6fb7440b41ae9d2dc4c24e32ee6ec3846a0e137ee07"
ACTOR="e6_selected_actor_distribution_local_event_v2/public_actual_q1/"
ARCHIVE="e6_fresh_holdout_archive_prepare_v1/public_q1/"
NATIVE="native_bias3_owned_roundtrip_context_recovery_v3/public_actual_q1/"


def artifacts(root):
    raw=(root/"MILESTONE_26_PUBLICATION.json").read_bytes()
    require(sha256(raw).hexdigest()==MANIFEST,"publication")
    rows=json.loads(raw)["files"]
    info={v["path"]:v for v in rows}
    text="".join(f"{info[k]['git_blob']} {k}\n" for k in sorted(info))
    require(len(info)==len(rows)==53 and sha256(text.encode()).hexdigest()==INDEX,"paths")
    def get(where,name="PUBLIC_RESULT.json"):
        p=where+name
        entry=info[p]
        raw=(root/p).read_bytes()
        require(len(raw)==entry["bytes"] and sha256(raw).hexdigest()==entry["sha256"] and
                sha1(b"blob %d\0"%len(raw)+raw).hexdigest()==entry["git_blob"],"public artifact")
        return json.loads(raw)
    return get


def verify_tail(row,alpha=F(1,20)):
    m={k:F(x) for k,x in row.items()}
    p,h=m["tail_mass_strict"],m["tail_mass_weak"]
    require(0<alpha<1 and 0<=p<=alpha<=h<=1 and h>p,"threshold")
    atom=h-p
    take=(alpha-p)/atom
    require(p+take*atom==alpha and 0<=take<=1,"cut")
    require(m["hinge"]>=0 and m["eta"]+m["hinge"]/alpha==m["risk"],"expected shortfall")
    require(m["mean"]-m["risk"]/4-m["calls"]/100==m["J"],"objective")
    # Replacing alpha with h (or p) changes the conditional average in a discrete tail.
    extra={"cut_atom":atom,"take_fraction":take,"needed_mass":alpha-p,
           "all_equal_atom_bias":m["hinge"]*(1/h-1/alpha)}
    if p>0:
        extra["exclude_equal_atom_bias"]=m["hinge"]*(1/p-1/alpha)
    return m,extra


def distribution(record,point):
    c=record["counts"]
    require(record["passed"] and record["arithmetic_passed"] and
            record["all_world_joint_PMF_equal_to_retained_event_PMFS"] and
            record["pooled_exact_mean_risk_calls_J_equal_to_preselected_cell"] and
            record["source_and_inputs_after_equal"] and not record["after_errors"],"distribution")
    require(record["saved_world_payload_count"]==record["new_independent_root_forward_calls"]==
            c["actual_selected_root_pmfs"]==c["independent_selected_root_forward_attempts"]==
            c["independent_selected_root_forward_returns"]==128,"population")
    require(c["actual_Actor_action_rows_consumed"]==1386 and c["actual_Actor_action_changes"]==160
            and c["actual_selected_positive_decisions"]<=c["actual_Actor_action_rows_consumed"],"actions")
    require(all(record[k]==0 for k in ("new_Actor_calls","new_model_calls","new_TEST_queries",
            "checkpoint_writes","new_worlds","new_candidate_selections","new_fit_calls")) and
            record["decision"] is None and not record["production_eligible"],"scope")
    m,extras=verify_tail(record["metrics_exact_saved_strings"])
    require(tuple(m[k] for k in m24.METRICS)==point,"same frozen point")
    return dict(roots=128,changed=160,positive_rows=1386,
                empirical={k:m25.display((x,x)) for k,x in {**m,**extras}.items()},
                original_pmf_read_here=False)


def roundtrip(record,protocol,back,original,candidate,frontier):
    c=record["observed_counts"]
    a=record["actual_owned"]
    gate=record["authority"]
    prior=record["previous_failure"]
    pins=record["candidate_identity"]
    require(record["passed"] and prior["owned_native_invocations"]==prior["active_leases"]==0
            and prior["preserved"] and record["fresh_admission"]["original_context_preserved"],"context")
    require(pins["candidate4"]==candidate==a["forward_candidate_bytes"] and
            original==a["restored_parent_bytes"] and pins["frontier_result"]==frontier,"word identities")
    require(a["complete32_restore_passed"] and a["forward_byte_gate_passed"] and
            a["forward_status"]==a["inverse_status"]==a["active_leases_after"]==0 and
            a["owner_closed"] and a["cleanup_confirmed"] and not a["pending_invocations_after"] and
            a["same_live_allocation_claim"] is protocol["same_live_allocation_roundtrip"] is False,"native")
    require(a["confirmed_native_returns"]==c["completed_owned_records"]==c["actual_owned_native_executions"]
            ==c["owned_request_intents"]==protocol["owned_native_attempts_maximum"]==2,"owned")
    require(c["borrowed_guard_native_executions"]+c["actual_owned_native_executions"]==
            c["total_new_native_executions"]==protocol["all_native_attempts_maximum"]==4,"native count")
    require(all(c[k]==protocol["execution_counts"][k]==0 for k in ("checkpoint_writes","TEST","PMF",
            "oracle","model")) and gate["decision"] is None and not gate["production_eligible"]
            and not gate["production_adoption"] and not gate["checkpoint_writer_executed"],"scope")
    require(back["complete_file_count"]==back["reused_original_archive_member_count"]+
            back["newly_transferred_original_member_count"]==179 and back["all_ZIP_CRC_and_member_SHA_checks_passed"]
            and back["all_original_run_bytes_equal_gate_and_capture"],"archive counters")
    return dict(native=4,guards=2,actual=2,bytes_per_state=32,original=original,candidate=candidate,
                repeated_in_same_allocation=False,production_writes=0,actual_private_bytes_read_here=False)


def audit(folder,prior,first):
    get=artifacts(folder)
    previous=m24.audit(first)
    one=json.loads((first/m24.ITEM).read_bytes())
    read=m25.materials(prior)
    two=read(m25.EVAL+"actual_public_v1/PUBLIC_RESULT.json")
    point=m24.readpoint(one["selection"]["selected"]["cell"])
    require(two["candidate_identity"]==previous["proposal_id_reported"],"candidate")
    stats=distribution(get(ACTOR),point)
    native=roundtrip(get(NATIVE),get(NATIVE,"PUBLIC_PROTOCOL.json")["protocol"],
                     get(NATIVE,"READBACK_EVIDENCE.json"),one["original_bias4"],
                     two["candidate_identity"],previous["original"])
    arch=get(ARCHIVE)
    require(arch["original_quality_confirmation_status"]==two["confirmation_status"]=="INCONCLUSIVE"
            and arch["pins"]["original_scientific_result"]==two["original_result"] and
            arch["metadata_archive_passed"] and not arch["quality_decision_changed"] and
            arch["scientific_modules_imported"]==arch["new_entropy"]==arch["new_scientific_calls"]==0 and
            arch["original_science_registry_checks"]==2*arch["original_science_registry_entries"]==202
            and arch["member_count_including_manifest"]==arch["payload_count"]+1==8383 and
            not arch["production_eligible"],"held outcome")
    return dict(main=MAIN,manifest=MANIFEST,inventory=INDEX,units="metric intervals x 1e-12",
                distribution=stats,roundtrip=native,quality=two["confirmation_status"],
                archive_payload_bytes=arch["payload_bytes"],production=False)


if __name__=="__main__":
    print(json.dumps(audit(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
