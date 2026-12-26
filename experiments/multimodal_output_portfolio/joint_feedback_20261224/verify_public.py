"""Public consistency and reproducibility checks. No network or original media required."""
from collections import Counter
from fractions import Fraction
from math import comb, isclose
from pathlib import Path
import json
import shutil
import subprocess
import sys
import tempfile
import numpy as np
from count16 import ALL, EXTREME, best_local
from native_policy import ELF
from prepare import AFTER, sha
from saved import check

ROOT = Path(__file__).resolve().parent
TALLY = Counter()


def data(name):
    return json.loads((ROOT/(name+".json")).read_bytes())


def require(ok,what):
    check(ok,what)
    TALLY[what] += 1


def same(a,b):
    require(isclose(a,b,abs_tol=1e-13,rel_tol=1e-13),"arithmetic")


def inventory():
    for n,files in (("inventory",18340),("current-inventory",18326)):
        r = data(n)
        t = r["total"]
        for k in t:
            require(sum(v.get(k,0) for v in r["by_root"].values())==t[k],"inventory")
        require(files==t["files"]==t["opaque"]+t["text"] and
                r["unique_blobs"]<=files,"inventory")


def kernels():
    h = data("hia-results")
    require(ELF==h["sorted"]["elf"] and all(s=="proved" for _,s in h["sorted"]["verification"]),
            "native evidence")
    require(h["comparison"]["same_artifact"] and not h["comparison"]["net_benefit"] and
            ["lowering_refinement","unsupported"] in h["full_sort"]["verification"], "non-adoption")
    with tempfile.TemporaryDirectory() as t:
        p = Path(t)
        for n in ("hia_source.py","sorted_hia.py"):
            shutil.copyfile(ROOT/n,p/n)
            subprocess.run([sys.executable,n],cwd=p,check=True)
        for a,b,w in [("full_sort","allocate.hia","workload.json"),
                      ("sorted","sample.hia","sorted_workload.json")]:
            require(sha((ROOT/b).read_bytes())==h[a]["source"]==sha((p/b).read_bytes()),
                    "source regeneration")
            require(sha((p/w).read_bytes())==h[a]["workload"] and
                    len(json.loads((p/w).read_bytes())["cases"])==420,"workload")
        for n in ("cost","objective"):
            require(sha((p/(n+".json")).read_bytes())==h[n+"_sha256"],"workload")
    require(len(ALL)==1320 and len(EXTREME)==50 and set(EXTREME)<=set(ALL),"actions")
    rng = np.random.default_rng(1248)
    z = rng.integers(0,2**32,size=(512,5),dtype=np.int64)
    require(np.array_equal((np.array(ALL)@z.T).min(0),
                           [np.dot(best_local(v),v) for v in z]),"actions")
    r = data("timing")
    require(r["source"]==sha((ROOT/"bench_sample.c").read_bytes()) and
            r["artifact"]==ELF and r["errors"]==0,"timing")
    for k in ("presorted","host_sort"):
        c = r[k]
        raw = c["raw_ns_per_draw"]
        for n,v in raw.items():
            require(len(v)==30 and min(v)>0,"timing")
            same(np.median(v),c["ns"][n]["median"])
            if n!="hia":
                same(np.median(np.array(raw["hia"])/v),c["hia_over_c"][n]["median"])


def outcomes():
    d = data("transfer")
    t = d["run"]
    require(t["trees"]==64 and t["payloads"]==64*76 and t["leaves"]==64*73 and
            t["shared_output_checks"]==32 and t["participant_counts"]==[8,8], "factorial")
    require(not d["byte_parity"] and all(v["changed_probability"]==0
            for v in d["cross_backend"].values()),"backend audit")
    r = data("evaluation")
    fit = r["run"]["optimizer"]
    require(r["run"]["editable"]==115 and fit["all_pairs"]==len(ALL)**2 and
            fit["two"]["count"]==len(EXTREME)**2,"head search")
    for key in ("shared","two"):
        require(int(fit[key]["gap_partition_lower_units"])>0 and
                fit[key]["pair"]==[[1,2,2,1,10]]*2,"head search")
    for cohort in ("train","evaluation"):
        x = d[cohort]
        a = x["actual"]
        v,w,u,b = (a[k]["pooled"] for k in ("00","01","10","11"))
        e = x["effects"]["pooled"]
        same(b-v,x["update"]["delta"]["pooled"])
        same(e["actor"],(w-v+b-u)/2)
        same(e["generator"],(u-v+b-w)/2)
        same(e["interaction"],b-u-w+v)
        p = r[cohort]["policies"]
        same(b,p["original"]["pooled"])
        same(p["edited"]["pooled"]-b,r[cohort]["edited_minus_original"]["delta"]["pooled"])
    p = r["evaluation"]["policies"]
    require(p["edited"]["pooled"]<=p["bounded"]["pooled"]<=p["floor"]["pooled"]<
            p["emit"]["pooled"]<=p["free"]["pooled"],"floor dominance")
    require(not d["evaluation"]["update"]["passed"] and
            not r["evaluation"]["edited_minus_original"]["passed"],"quality failures")


def conditional():
    r,g = data("restoration"),data("governed")
    for split in ("train","evaluation"):
        p,q = r[split]["policies"],g[split]["policies"]
        same(p["conditional"]["pooled"],q["old"]["pooled"])
        same(p["static"]["pooled"],q["fixed"]["pooled"])
        same(q["guarded"]["pooled"],q["rerun"]["pooled"])
    s,c = data("splits"),data("components")
    n = comb(16,8)
    require(s["folds"]==c["folds"]==n and s["evaluations"]==8*n and
            s["possible_terminals"]==n*16*73,"fold counts")
    for space in ("stochastic","expanded"):
        x = s[space]
        for k,v in x["contrasts"].items():
            require(v["wins"]+v["ties"]+v["losses"]==n,"fold counts")
            a,b = k.split("_minus_")
            same(x["mean_fold"][a]-x["mean_fold"][b],v["mean"])
        same(c[space]["mean_fold"]["both"]["gain"],x["mean_fold"]["local"])
        for v in c[space]["feature_effects"].values():
            same(v["coverage"]+v["embedding"],v["total"])
    a = data("allocation")
    require(a["subproblems"]==264 and a["max_continuous_gap"]<3e-8,"allocation")
    same(a["results"]["full_fee"]["policies"]["local"]["pooled"],
         r["evaluation"]["policies"]["static"]["pooled"])
    for b in data("bounds").values():
        require(b["total_observations"]==b["all_actions_dominated"]==16 and
                b["comparisons"]==112==sum(m["strict"] for m in b["masks"]),"price bounds")
        for m in b["masks"]:
            margin = Fraction(m["exact_margin"])
            ratio = Fraction(m["exact_price_bound"])
            require(margin>0 and 0<=ratio<1,"price bounds")
            same(float(margin),m["minimum_stop_margin"])
            same(float(ratio),m["maximum_price_bound"])


def masking():
    s,d,l = data("selector"),data("delivery-results"),data("lazy-results")
    for group,label,name in (("train","training","mask-train"),("evaluation","evaluation","mask-results")):
        a = data(name)
        for k,row in a["full_and_subsets"].items():
            same(row["pooled"],s[label][k]["pooled"])
        require(len(a["full_and_subsets"])==15 and a["initial_invariance"]==112,"mask")
        for v in s["root_tv_"+group].values():
            require(v["represented"]["changed"]==8 and v["integer"]["changed"]==0,"mask")
        cur = d[group]
        for k in ("original","retain","legal"):
            t = cur[k]
            same(t["completion"],1-t["failure_numerator"]/t["denominator"])
        same(cur["retain"]["fee"],cur["original"]["fee"])
        require(cur["retain"]["completion"]==cur["legal"]["completion"]==1,"delivery")
        caps = l["caps"][group]
        same(caps["72"]["pooled"],cur["retain"]["pooled_nonrefused"])
        for cap,row in caps.items():
            require(33<=row["fee"]*256<=int(cap) and row["failed"]==0,"caps")
    require(l["check_counts"]["rank_walks"]==240*1024 and l["errors"]==0 and
            l["selected_train_cap"]==int(max(l["caps"]["train"],key=lambda k:
                 l["caps"]["train"][k]["pooled"])),"lazy inference")


def training():
    d = data("dynamic-results")
    require(d["checkpoint"]==AFTER and d["martingale"]["solves"]==64*9*3 and
            d["martingale"]["reconstruction"]<1e-12,"joint training")
    for row in d["fit"].values():
        require(len(row["steps"])==6 and len(row["changed"])==18 and
                min(row["changed"].values())>0 and min(row["max_feature_gradient"])>0,
                "joint training")
    s = data("screen-results")
    for k in ("train","evaluation"):
        arms = d[k]["arms"]
        same(arms["initial"]["actual"]["pooled"],data("transfer")[k]["actual"]["11"]["pooled"])
        for label,c in d[k]["comparisons"].items():
            b,a = label.split("_minus_")
            same(arms[b]["budget"]-arms[a]["budget"],c["budget_delta"])
            same(arms[b]["actual"]["pooled"]-arms[a]["actual"]["pooled"],c["delta"]["pooled"])
        for m in ("counted","immediate"):
            x = s[k][m]
            for arm in ("budget","neutral"):
                same(x[arm]["actual"]["pooled"]-x["base"]["pooled"],x[arm]["change"]["delta"]["pooled"])
                for idx,n in enumerate(("text","image","audio","video","gross")):
                    same(x[arm]["exact"][idx],x[arm]["change"]["delta"][n])


def serving():
    r,s = data("robust-results"),data("screen-results")
    v,l = data("visible-results"),data("live-results")
    require(l["pairs"]==16*73 and l["requests"]==2*l["pairs"] and not l["errors"],"serving")
    require(v["checked_coordinates"]==16*(2304+8000+6144) and
            v["checks"]==16*(51*4+57),"observations")
    for a in ("budget","neutral"):
        results = r["results"][a]
        for n in ("aggregate_pass","pathwise_including_equality"):
            both = results["both"][n]
            require(0<=both<=min(results[sp][n] for sp in ("train","evaluation")),"frontier")
        for sp in ("train","evaluation"):
            table = results[sp]["payloads"]
            m = sum(1<<i for i,x in enumerate(table)
                    if x["better"] and not x["worse"] and not x["invalid"])
            if sp=="train":
                require(m==r["choices"][a]["counted"]["mask"] and
                        (m&15)==r["choices"][a]["immediate"]["mask"],"frontier")
            possible = sum(not x["worse"] and not x["invalid"] for x in table)
            require(2**possible==results[sp]["pathwise_including_equality"],"frontier")
            for law in ("counted","immediate"):
                q = v[sp][law]
                same(q["metrics"]["base"]["pooled"],s[sp][law]["base"]["pooled"])
                same(q["metrics"]["projected_"+a]["pooled"],q["metrics"]["projected"]["pooled"])
                same(q["metrics"]["budget"]["pooled"]-q["metrics"]["base"]["pooled"],
                     l[sp][law]["ce_gain"])
                require(q["versus_base"][a]["passed"] and not any(
                    v[sp]["gates"]["projected_"+a]["accepted"]),"observations")
                rec = l[sp][law]
                same(rec["ce_gain"]*1000/rec["weighted_ms"]["extra"],rec["extra_price_using_mean"])
                low,high = rec["extra_price_pathwise"]
                require(0<low<=high and high-low<1e-12,"surcharge")
    c = data("compute")
    d = data("transfer")
    require(c["scientific_execution"]["archive_sha256"]==d["archive"]["sha256"] and
            c["scientific_execution"]["payloads"]==d["run"]["payloads"] and
            c["request"]==d["run"]["task"],"compute provenance")


def owner_and_preview():
    o,c = data("owner-results"),data("owner-calibration")
    require(o["adaptive"]==c["live_matches"]==160 and not o["errors"] and
            o["whole_requests"]==160+sum(o["committed"].values())==1328,"owner")
    require(o["tests"]==dict(succeeded=4,refused=16) and o["native_max_abs_value_error"]<1e-12,
            "owner")
    for q,v in o["results"].items():
        d = c["results"][q]
        require(sum(v["paths_by_depth"].values())==32 and sum(v["root_actions"].values())==32,
                "owner")
        require(v["structural_units"]==24*(64-v["paths_by_depth"].get("0",0)),"owner")
        same(v["policy"]["adaptive"]["pooled"],d["live_pooled"])
        same(d["selected_root_regret"]+d["remaining_second_regret"],d["full_oracle_pooled"]-d["live_pooled"])
        require(0<=d["missed_positive"]<=d["positive_actions"]<=32,"calibration")
    t = data("text-results")["results"]
    same(t["immediate"]["pooled"],o["results"]["4"]["policy"]["immediate"]["pooled"])
    same(t["oracle"]["pooled"],c["results"]["4"]["full_oracle_pooled"])
    for x in t.values():
        require(sum(x["paths_by_depth"])==32,"text interventions")
        same(x["pooled"]-t["immediate"]["pooled"],x["gain"])
    p,b,e = data("preview-results"),data("pair-results"),data("endpoint-results")
    require(b["dependency"]==p["source"]==sha((ROOT/"screen.c").read_bytes()) and
            b["source"]==sha((ROOT/"pair_screen.c").read_bytes()),"preview inputs")
    require(b["cases"]==p["inputs"]==480 and p["errors"]==b["batch_errors"]==b["screen_errors"]==0,
            "preview inputs")
    rows = p["work"]["screen"]
    require(b["rows_skips_fallbacks"]==[rows[k] for k in ("total_rows","skipped","fallback")],"preview work")
    same(rows["fraction"],rows["total_rows"]/(64*257*480))
    for t0 in (p["full_input_timing"],b["timing"]):
        vals = t0.get("raw_ns",t0.get("raw_pair_ns"))
        for k,v in vals.items():
            same(np.median(v),t0.get("medians",t0.get("median_ns"))[k])
            ratio = np.array(vals["screen"])/v if "batched" in vals else np.array(v)/vals["dense"]
            same(np.median(ratio),t0["ratios"][k])
    require(e["requests"]==e["exact"]==288,"full requests")
    same(e["gross"][1],e["gross"][2])
    same(e["model_fee"][1],e["model_fee"][2])
    for a in e["pricing"]["preview_surcharge"]:
        same(a["charged_gain"],t["raw_preview1"]["gain"])


if __name__=="__main__":
    for run in (inventory,kernels,outcomes,conditional,masking,training,serving,owner_and_preview):
        run()
    print(json.dumps(dict(checks=sum(TALLY.values()),by_group=TALLY,original_data_replayed=False),
                     sort_keys=True))
