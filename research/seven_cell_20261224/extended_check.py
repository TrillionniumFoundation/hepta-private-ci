"""Rebuild 45 scalar modules and audit the new public records without external datasets."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from fashion import pin
from partition_native import PARTS
from trace_native import Q
from writers import ensure

HERE = Path(__file__).resolve().parent


def report(name):
    return json.loads((HERE/(name+".json")).read_bytes())


def check_tables():
    one,two = report("g1"),report("g2")
    ensure(one["evaluation"]["outcome"]=="adopt" and two["evaluation"]["outcome"]=="hold","verdict")
    ensure(pin(one)==two["parent"] and one["selected_sha256"]==two["selected_sha256"],"retained G1")
    c,d = report("fashion_cold1"),report("fashion_cold2")
    ensure(c==d and pin(c)==report("fashion_audit")["cold_pair"],"cold actions")
    ensure(c["actions"]==pin(report("actions")) and c["root"]==pin(two),"G2 decision pin")
    o = report("observed")
    a,b = o["cycles"]
    ensure(o["research_only"] and not o["ordinary_daemon"] and o["replay_equal"]
           and len(o["rejected"])==20 and a["adopted"] and not b["adopted"],"coordinator")
    ensure(a["active_bundle"]==b["active_bundle"]==b["parent_bundle"]!=b["candidate_bundle"],"chain")
    ensure([z["evaluation_reads"] for z in (a,b)]==[r["evaluation"]["full_reads"] for r in (one,two)],
           "same work")
    x,y = [report(k)["rust"] for k in ("quarter_live","quarter_replay")]
    ensure(x.pop("new_native_calls")==1 and y.pop("new_native_calls")==0 and x==y,"exact replay")
    ensure(x["uses"]==64 and x["after_q48"]==49*x["before_q48"]
           and x["delta_q48"]==3*(1<<46),"counterexample")
    check = report("quarter_faults")
    ensure(check["new_native_calls"]==0 and len(check["rejected"])==9,"retained fault tests")
    for label,n in (("trace",3498),("partition",2947)):
        doc = report(label+"_score")
        raw = (HERE/(label+"_freeze.json")).read_bytes()
        ensure(doc["freeze"]==sha256(raw).hexdigest(),"published predictions")
        passes = []
        for k,r in doc["streams"].items():
            means = r["means"]
            expected = 13 if label=="trace" else 12
            ensure(set(means)==set(r["blocks"]),"score roster")
            for name,bs in r["blocks"].items():
                ensure(len(bs)==expected and sum(bs)/(n*Q**2)==means[name],"integer score")
            if label=="trace":
                if k.endswith("_16"):
                    passes.append(all(means["shared"]<v for j,v in means.items() if j!="shared"))
                for j in ("shared","private"):
                    a = r["statistics"][j]
                    ensure(abs((means[j]-a["comparator"])*n-a["regret"])<1e-9 and
                           a["regret"]<=sum(a["parts"].values())+1e-9,"regret decomposition")
            else:
                ensure(min(PARTS,key=means.get)==r["best_fixed"],"partition ranking")
                passes.append(r["switches"]>0 and all(means["discrete"]<v for j,v in means.items()
                              if j not in PARTS[1:-1] and j!="discrete"))
        ensure(len(passes)==2 and all(passes)==doc["passed"],"success rule")


def run(compiler,root):
    def command(name,*args):
        return subprocess.check_output([sys.executable,"-B",HERE/(name+".py"),*args],cwd=root)

    def equals(target,name,*args):
        ensure(json.loads(command(name,*args))==report(target),name)
        print("ok",target,flush=True)

    equals("hia_build","build_hia",compiler,root/"base")
    for group in ("evidence","fund","trace","merge","branch","leaf","room","fold","linear","decay",
                  "niche","allocation","word","lag","crossing","cohort","prefix","batch","task_pair","repeat","history","payoff","distance"):
        equals(group+"_build","build_more",group,compiler,root/group)
    equals("fold_edges","site_compact",root/"fold")
    equals("linear_edges","linear_native",root/"linear")
    equals("energy_score","energy_verify",HERE/"energy_log.json")
    equals("decay_edges","decay_native",root/"decay")
    equals("decay_check","decay_check",root/"decay")
    equals("scale_audit","scale_recheck",root/"decay")
    equals("forecast_check","forecast_audit")
    equals("forecast_cold_check","forecast_cold")
    equals("read_score","read_score")
    equals("read_v2_score","read_score",HERE/"read_v2_log.json")
    prior,current=(report(n) for n in ("read_log","read_v2_log"))
    ensure(current["intent_format"]=="HRA2" and "intent_format" not in prior,"version")
    for key in ("csv","inputs","training"):
        ensure(prior[key]==current[key],"same inputs")
    for a,b in zip(prior["records"],current["records"],strict=True):
        ensure(a["manifest"]!=b["manifest"] and all(a[k]==b[k] for k in
               ("rows","scalar","memory","calls","files")),"same decisions")
    pins=report("read_v2_source")
    for j,b in enumerate(current["batches"]):
        ensure(b["status"]==0 and b["log"]==pins["runs"][f"readv2a/batch{j}"]["digest"],"batch pins")
    equals("handoff_checks","handoff_audit")
    new=report("handoff_source")
    for filename,pin in new["previous"].items():
        ensure(pin==pins["formatted"].get(filename,"none"),"previous read release")
    equals("iteration_review","iteration_review")
    published=command("iteration_recheck").decode().strip()
    for filename,pin in (pins["formatted"]|new["formatted"]|{"lib.rs":published}).items():
        source=HERE.parents[1]/"codex-rs"/"hepta-agentd"/"src"/filename
        ensure(sha256(source.read_bytes()).hexdigest()==pin,"published Rust source")
    equals("read_diagnostic","read_diagnostic")
    equals("bikes_results","bikes_assess",HERE,"ad500e14beaca5e253b80935d66761b3d9bbe2e472e9be7360a4c5b483e0dad8")
    equals("bikes_bound_check","bikes_bound")
    equals("niche_edges","niche_native",root/"niche",root/"leaf")
    equals("niche_results","niche_assess",root/"niche",root/"leaf",
           "340f37d4ce8b90b0b47d327bc7888b1cd24e07883b2c39169c7fe327aa8b06d3")
    equals("niche_capacity","niche_capacity")
    equals("allocation_edges","seoul_state",root/"allocation")
    equals("seoul_freeze","seoul_alloc",root/"niche",root/"leaf",root/"allocation")
    equals("seoul_results","seoul_assess",root/"niche",root/"leaf",root/"allocation",
           "53d84be1f5b074b8d6ccf3409a6669a85aa1694ff56da03384e35a091f95d086")
    equals("lag_edges","lag_native",root/"word",root/"lag")
    equals("lag_review","lag_review")
    equals("lag_boundary","lag_boundary",root/"word",root/"lag")
    equals("route_review","route_review",root/"word",root/"lag")
    equals("crossing_edges","crossing_native",root/"word",root/"lag",root/"crossing")
    equals("crossing_review","crossing_review")
    equals("crossing_diagnose","crossing_diagnose")
    equals("cohort_edges","cohort_native",root/"cohort")
    equals("cohort_review","cohort_review")
    equals("cohort_routes","cohort_routes")
    equals("prefix_edges","prefix_native",root/"prefix")
    equals("prefix_review","prefix_review")
    equals("prefix_diagnosis","prefix_diagnose")
    equals("batch_edges","batch_native",root/"batch")
    equals("batch_review","batch_review")
    equals("task_pair_edges","task_pair_native",root/"task_pair")
    equals("intent_tiny","intent_oracle",root/"task_pair")
    equals("intent_review","intent_review")
    equals("repeat_edges","repeat_native",root/"repeat")
    equals("repeat_tiny","repeat_oracle",root/"repeat")
    equals("repeat_review","repeat_review")
    equals("history_edges","history_native",root/"history")
    equals("history_review","history_review")
    equals("object_review","object_review")
    equals("payoff_edges","payoff_native",root/"payoff")
    equals("distance_edges","distance_native",root/"distance")
    equals("disc_tiny","disc_oracle",root/"base")
    equals("disc_review","disc_review")
    equals("disc_cap","disc_cap")
    equals("word_verified","niche_word",root/"word")
    equals("bikes_review","bikes_review")
    equals("e96_check","e96_review")
    print(command("site_check",root/"room").decode().strip(),flush=True)
    equals("room_edges","room_fit","edges",root/"room")
    equals("room_value","room_value")
    print(command("room_check",root/"room","all").decode().strip(),flush=True)
    equals("native_evidence","native_evidence",root/"evidence")
    equals("funding","funding",root/"fund")
    equals("fund_verification","fund_check")
    equals("trace_checks","trace_native",root/"trace")
    equals("merge_checks","partition_native",root/"merge")
    equals("action_pairs","action_check")
    lib = root/"branch"/"branch_vote.so"
    equals("branch_checks","branch_check",lib)
    equals("leaf_checks","leaf_check",lib,root/"leaf"/"leaf_update.so")
    print(command("branch_recheck","check",lib).decode().strip(),flush=True)
    equals("pending","pending",root/"base"/"credit.so")
    equals("cross_diagnostic","cross_diagnostic","check",HERE/"cross_t4.json")
    command("evidence","--numpy-reference")
    def principal(r):
        return {k:v for k,v in r.items() if k not in ("device","seconds","numpy","pytorch")}
    ensure(principal(json.loads((root/"evidence_cpu.json").read_bytes()))==
           principal(report("evidence_cpu"))==principal(report("evidence_t4")),"evidence parity")
    reviewed = report("process_audit")
    custody = reviewed.pop("custody")
    ensure(json.loads(command("process_check"))==reviewed,"independent process recovery")
    ensure(sum(a["confirmed"] for a in custody.values())==36 and
           sum(a["unconfirmed"] for a in custody.values())==1,"retained confirmations")
    check_tables()
    print("ok evidence comparison and published arithmetic, including negative decisions")


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as tmp:
        run(Path(sys.argv[1]).resolve(strict=True),Path(tmp))
