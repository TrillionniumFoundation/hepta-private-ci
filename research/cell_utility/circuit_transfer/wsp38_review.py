"""Reconcile pinned mainline v6 receipts without evaluating or editing a checkpoint."""
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys
from pfg38_run import PROTOCOL

PIN = {
    "result/PIPELINE_RESULT":"0c81838688e407ffae08bcb42d6ecf2be0d6eb900942a93a3791f28a5202862f",
    "ALL20_RAW_SUMMARY":"44029db77b432ec1b653e0e1a3028f0b030f7e003a6fa243e825ec5e829fcdb8",
    "independent_audit/v6_direct_dual_q1":"e3dc748b13e3a2dc18456bc819bc6e620522026aacde36904819e80c3204f8ed",
    "independent_audit/v6_saved_evidence_q1":"558d8015be0b5fef486ada6c7ab1db277c9928ad7d7a686b63dee9744fa890b9"
}


def check(ok,msg):
    if not ok:
        raise ValueError(msg)


def metric(x):
    v = F(x["mean"])-F(x["cvar"])/4-F(x["calls"])/100
    check(v==F(x["J"]),"utility")
    return v


def pfg(data):
    a = data["cases"]
    check(data["protocol"]["sha256"]==PROTOCOL and data["completed"]
          and len(a)==data["case_count"]==14,"PFG cases")
    check([row["exact_raw"] for row in a[:3]]==[["1/2","1/2"],["0","2/3","3/4"],
                                                 ["0","2/3","0","4/5"]],"PFG direction")
    check(all(row["status"].startswith("abstain_") for row in a[3:6]) and
          all(row["rejected"] for row in a[6:11]),"PFG declines")
    for k,r in zip((8,4,2),a[11:]):
        check(F(r["requested_norm_squared"])==3*F(r["radius_squared"])/(k*k)
              and r["passed"] and not r["certifies_effective_saved_delta"],"radius")
    return max(r["maximum_absolute_error"] for r in a[:3])


def summarize(root):
    def read(key,receipt=None):
        buf = (root/(key+".json")).read_bytes()
        h = sha256(buf).hexdigest()
        if receipt is None:
            check(h==PIN[key],"pin "+key)
        else:
            check(receipt==dict(bytes=len(buf),sha256=h),"identity "+key)
        return json.loads(buf)
    chain = read("result/PIPELINE_RESULT")
    summary = read("ALL20_RAW_SUMMARY")
    dual = read("independent_audit/v6_direct_dual_q1")
    audited = read("independent_audit/v6_saved_evidence_q1")
    check(chain["stages_completed"]==27 and chain["status"]=="exact_no_difference"
          and audited["passed"] and dual["passed"],"final status")
    end = read("result/NO_DIFFERENCE_TERMINAL",chain["result_identity"])
    check(not end["test_worlds_generated"] and not end["test_entropy_generated"]
          and not end["production_adoption"] and not end["population_quality_gain_claimed"],"claims")
    m = read("result/FULL_MATERIALIZATION",end["materialization"])
    seal = read("result/CANDIDATES_SEALED",end["seal"])
    train = read("result/TRAIN_VALIDATION",seal["training_validation"])
    comp = read("result/COMPILED",seal["compiled"])
    check(all(comp[key]==w for key,w in summary["compile"].items()),"compile")
    check(seal["fit_receipts"]==train["fit_receipts"] and m["seal"]==end["seal"],"chain")
    check(seal["selected"]==summary["selected"] and len(seal["selected"])==5
          and set(seal["selected"].values())=={"e6"},"selection")
    check(m["base"]["bytes"]==172222 and all(row["edit"]["edited"]==m["base"]
          for row in m["full_checkpoints"].values()) and set(seal["selected"])<=m["full_checkpoints"].keys(),"alias")
    rows = {v["label"]:v for v in summary["rows"]}
    check(rows.keys()==seal["fit_receipts"].keys() and len(rows)==20,"roster")
    stats = {}
    gaps = {}
    for label,row in rows.items():
        receipt = seal["fit_receipts"][label]
        t = read("result/FIT_"+label,receipt)
        check(t["protocol"]["sha256"]=="ea3981b2befb5bf46ccaa443816633bf0468cc3be8c42e09bf357df32fada875"
              and t["label"]==label and t["compiled"]==seal["compiled"],"fit protocol")
        check(t["candidate"]==seal["candidate_entries"][label]==train["candidate_entries"][label],"candidate")
        saved = t["candidate"]["edit"]
        check(saved["protected_network_words"]==row["protected_4177_word_receipt"]
              and saved["protected_network_words"]["bytes"]==4177*8 and saved["editable_coordinates"]==147
              and F(saved["actual_norm_squared"])==F(row["saved_norm_squared_exact"])<=F(saved["radius_squared"]),
              "radius or protection")
        cert = t["realized_certificate"]
        gap = F(cert["objective"])-F(cert["lower_bound"])
        check(0<=gap==F(cert["gap_upper_bound"]) and cert["feasible"],"convex gap")
        if label in dual["candidates"]:
            v = dual["candidates"][label]
            check(v["fit"]==receipt and v["constraints"]==5742 and v["gap"]==cert["gap_upper_bound"]
                  and v["primal"]==cert["objective"] and v["dual"]==cert["lower_bound"],"reported dual")
            gaps[label] = float(gap)
        ok = {}
        details = {}
        for name,source in (("train",train),("selection",seal)):
            pair = source["summaries"][label]
            gain = metric(pair["candidate"])-metric(pair["baseline"])
            check(gain==F(pair["actual_J_gain"])==F(row[name+"_J_gain_exact"])
                  and row[name+"_gates"]==source["gates"][label],"gain")
            bad,reach = pair["unsafe_all_states"],pair["unsafe_reachable_states"]
            check(bad==row[name+"_unsafe_all_states"] and reach==row[name+"_unsafe_reachable_states"]
                  and pair["safe_all_states"]==(bad==0) and pair["safe_reachable_states"]==(reach==0),"safety")
            ok[name] = not bad and gain>0
            details[name] = [float(gain),bad,reach]
        check(not ok["selection"] and ok["train"]==seal["gates"][label]["train_safe_and_improves"],"gate")
        family = stats.setdefault(row["family"],dict(solver=0.,stage=0.,nonzero=0,training_pass=0,
                                                    selection_pass=0,anchors={}))
        edit = saved["changed_saved_coordinates"]>0
        check(edit==(row["anchor"]!="repair"),"anchor")
        family["nonzero"] += edit
        family["training_pass"] += int(ok["train"])
        family["selection_pass"] += int(ok["selection"])
        family["anchors"][row["anchor"]] = details
        if edit:
            check(t["optimizer"]["CPU_seconds"]==row["solver_CPU_seconds"]
                  and t["CPU_seconds"]==row["fit_stage_CPU_seconds"],"CPU")
            family["solver"] += t["optimizer"]["CPU_seconds"]
            family["stage"] += t["CPU_seconds"]
    speed = {ref:{k:stats[ref][k]/stats["direct"][k] for k in ("solver","stage")}
             for ref in ("adam","apg")}
    check(len(gaps)==3,"dual scope")
    return dict(qualifying_gains=stats,cpu_ratio_to_direct=speed,main_gap=gaps,selection_worlds=seal["counts"]["worlds_prepared"],
                test_worlds=end["test_worlds_generated"],fallbacks=len(seal["selected"]),
                pfg_max_error=pfg(json.loads(Path(__file__).with_name("pfg38_result.json").read_bytes())))


if __name__=="__main__":
    print(json.dumps(summarize(Path(sys.argv[1])),sort_keys=True,indent=2))
