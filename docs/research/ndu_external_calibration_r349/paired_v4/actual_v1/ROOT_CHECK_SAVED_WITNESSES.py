#!/usr/bin/env python3
"""Independently verify saved V4 witnesses and compare complete existing outputs."""
from fractions import Fraction as Q
from pathlib import Path
import csv
import hashlib
import io
import json

OLD = Path("/tmp/ndu_r349_local_paired_actual_282018_v3")
NEW = Path("/tmp/ndu_r349_local_paired_actual_282018_v4")
OUT = Path("/tmp/ndu_r349_paired_v4_root_282018")
OUT.mkdir(mode=0o700, exist_ok=False)
checks, rows, records, roots = [], [], [], []
sqrt_count = 0
def check(name, value):
    checks.append({"name": name, "passed": bool(value)})
    if not value:
        raise ValueError(name)
def rat(x):
    return Q(int(x["numerator"]), int(x["denominator"]))
def pair(x):
    return tuple(rat(a) for a in x)
def wire(x):
    return {"numerator": str(x.numerator), "denominator": str(x.denominator)}
def pin(b):
    return {"bytes": len(b), "sha256": hashlib.sha256(b).hexdigest()}
def compact(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n"
def walk(x, location):
    global sqrt_count
    if isinstance(x, dict):
        if "rectangle" in x and "normalized_weight0" in x:
            rec = x["rectangle"]
            old_w, new_w = pair(x["normalized_weight0"]), pair(rec["weight0_intersection"])
            raw_w = pair(rec["raw_weight0_enclosure"])
            check(location + "/weights_intersection",
                  new_w == (max(Q(0), old_w[0], raw_w[0]), min(Q(1), old_w[1], raw_w[1])))
            check(location + "/weights_order", 0 <= new_w[0] <= new_w[1] <= 1)
            check(location + "/inverse_dominance",
                  pair(rec["inverse"])[0] >= pair(x["normalized"])[0] and
                  pair(rec["inverse"])[1] <= pair(x["normalized"])[1])
            check(location + "/returned_intersection", pair(rec["returned_intersection"]) ==
                  (max(pair(x["V3_returned_interval"])[0], pair(rec["inverse"])[0]),
                   min(pair(x["V3_returned_interval"])[1], pair(rec["inverse"])[1])))
            for side, p_expected, d_expected in (
                ("lower_corner", rat(x["probability"][0]), rat(rec["d_range"][1])),
                ("upper_corner", rat(x["probability"][1]), rat(rec["d_range"][0]))):
                c = rec[side]
                p, d, beta, t = (rat(c[k]) for k in ("p", "d", "beta", "t"))
                check(location + "/" + side + "/binding", p == p_expected and d == d_expected
                      and beta == Q(1, 4) and rat(c["h"]) == 1 and t == p * (1-p))
                if c["exact_zero_product"]:
                    check(location + "/" + side + "/zero", (t == 0 or d == 0 or beta == 0)
                          and c["sqrt"] is None and pair(c["weight_enclosure"]) == (p, p))
                else:
                    s = c["sqrt"]
                    k, upper, scale = int(s["lower_word"]), int(s["upper_word"]), 1 << 160
                    rad = rat(s["radicand"])
                    check(location + "/" + side + "/radicand", rad == 1 + t*d*d and 1 <= rad <= Q(5,4))
                    check(location + "/" + side + "/squared_witness",
                          s["denominator_power_of_two"] == 160 and upper == k+1 and k > 0
                          and k*k*rad.denominator <= rad.numerator*scale*scale
                          < upper*upper*rad.denominator)
                    phi = tuple(sorted((d/Q(k,scale), d/Q(upper,scale))))
                    check(location + "/" + side + "/signed_quotient", pair(c["phi_enclosure"]) == phi)
                    check(location + "/" + side + "/weight_endpoint",
                          pair(c["weight_enclosure"]) == (p-beta*t*phi[1], p-beta*t*phi[0]))
                    sqrt_count += 1
            check(location + "/raw_corner_binding", raw_w ==
                  (pair(rec["lower_corner"]["weight_enclosure"])[0], pair(rec["upper_corner"]["weight_enclosure"])[1]))
            records.append({"location": location,
                            "strict": pair(rec["returned_intersection"]) != pair(x["V3_returned_interval"])})
        for k, value in x.items():
            walk(value, location + "/" + k)
    elif isinstance(x, list):
        for i, value in enumerate(x):
            walk(value, location + "/" + str(i))

result_raw = (NEW/"RESULT.json").read_bytes()
check("RESULT_identity", pin(result_raw) == {"bytes":10032,"sha256":"d8c9d543d03b4070686673896cc5f41ea6d2a2a1b0b71549ef695fb165c98f13"})
result = json.loads(result_raw)
check("complete", result["complete"] and result["bound_rows_complete"] and result["first_error"] is None
      and not result["late_errors"] and not result["adopt"])
check("no_new_scientific_entries", all(x == 0 for x in result["calls"].values()))
for name, expected in result["output_snapshot"].items():
    check("output_pin/" + name, pin((NEW/name).read_bytes()) ==
          {k: expected[k] for k in ("bytes", "sha256")})
truth = {(x["seed"], x["n"]): x for x in json.loads((NEW/"SAVED_TRUTH_AUDIT.json").read_bytes())}
shared = json.loads(Path("/tmp/ndu_r349_e0_identifiability_peer_282018_v1/SHARED_LAW_RESULT.json").read_bytes())
check("shared_law_result_identity", pin(Path("/tmp/ndu_r349_e0_identifiability_peer_282018_v1/SHARED_LAW_RESULT.json").read_bytes()) ==
      {"bytes":189919,"sha256":"fee2699d1bbe381addc9112d6a0f4cfeec9ef4995370d01c2e6403c82c3db3a5"})
check("shared_law_full_graph_identity", shared["complete"] and shared["all_passed"] and
      all(x["graphs"] == shared["pooled_transfer"]["rows"][0]["graphs"]
          for x in shared["pooled_transfer"]["rows"]))
for seed, n in ((39001,64),(39001,4096),(39002,64),(39002,4096)):
    name = f"BOUND_{seed}_{n}.json"
    a, b = json.loads((OLD/name).read_bytes()), json.loads((NEW/name).read_bytes())
    tag = f"{seed}/{n}"
    check(tag + "/policy_event", a["policies"] == b["policies"] and not b["new_event_or_true_law_counts_used"]
          and not b["conditional_inconsistency"])
    check(tag + "/law_probabilities", a["probability_sets"] == b["probability_sets"])
    for kind, actions in (("candidate", ("quality", "STOP", "cheap")),
                          ("baseline", ("quality", "quality", "quality"))):
        check(tag + "/reachable_policy/" + kind,
              tuple(b["policies"][kind][s] for s in ("root.1", "after.1.0", "after.1.1")) == actions)
    for key in a["values"]:
        av,bv=pair(a["values"][key]["value"]),pair(b["values"][key]["value"])
        check(tag+"/value/"+key, av[0] <= bv[0] <= bv[1] <= av[1])
    for key in a["paired_differences"]:
        av,bv=pair(a["paired_differences"][key]["difference"]),pair(b["paired_differences"][key]["difference"])
        check(tag+"/difference/"+key, av[0] <= bv[0] <= bv[1] <= av[1])
    for root in ("root.0","root.1"):
        r=b["roots"][root]
        lower=rat(r["combined_lower"])
        old=rat(a["roots"][root]["combined_lower"])
        true=pair(truth[seed,n]["roots"][root]["original_true_difference"])
        check(tag+"/"+root+"/lower", lower == max(rat(r[k]) for k in ("old_C10","local_lower","paired_lower"))
              and lower >= old and lower <= true[0] and r["strictly_positive"] == (lower > 0)
              and not r["adopt"] and r["old_C10"] == a["roots"][root]["old_C10"])
        row={"seed":seed,"n":n,"root":root,"V3_lower":wire(old),"V4_lower":wire(lower),
             "truth_difference":[wire(v) for v in true],"V4_positive":lower>0,"adopt":False}
        rows.append(row)
        if root=="root.1":
            previous=next(x for x in shared["pooled_transfer"]["rows"] if (x["seed"],x["n"])==(seed,n))
            check(tag+"/previous_bound_binding", previous["original_combined_lower"]==a["roots"][root]["combined_lower"])
            roots.append((lower,seed,n))
    walk(b,tag)
check("52_saved_propagations", len(records)==52)
check("20_saved_sqrt_witnesses", sqrt_count==20)
check("work_call_binding", result["work"]["labels"]["rectangle_sqrt_prepaid"]==32*sqrt_count
      and result["work"]["labels"]["rectangle_endpoint_prepaid"]==32*len(records))
best=max(roots)
check("pooled_V4_is_positive", best[0]>0)
report={"schema":"hepta.r349.v4.saved-witness-root-review.v1","complete":True,
        "checks":checks,"propagations":len(records),"strictly_tighter_propagations":sum(x["strict"] for x in records),
        "sqrt_witnesses":sqrt_count,"rows":rows,"new_NDU_or_sqrt_evaluations":0,
        "shared_law_V4_pooled_lower":wire(best[0]),"pooled_from":{"seed":best[1],"n":best[2]},
        "pooled_scope":"same original all-four-batch E0 and identical reachable root.1 policies; uses n4096 evidence",
        "pooled_positive_rows":4,"standalone_n64_claim":False,"adopt":False,
        "work":result["work"],"execution_elapsed_seconds":result["elapsed_seconds"]}
(OUT/"ROOT_ACTUAL_REVIEW.json").write_text(compact(report),encoding="utf-8")
buf=io.StringIO()
writer=csv.writer(buf)
writer.writerow(("seed","n","root","V3_lower_n","V3_lower_d","V4_lower_n","V4_lower_d","V4_display","positive","adopt"))
for r in rows:
    writer.writerow((r["seed"],r["n"],r["root"],r["V3_lower"]["numerator"],r["V3_lower"]["denominator"],
                     r["V4_lower"]["numerator"],r["V4_lower"]["denominator"],
                     format(float(rat(r["V4_lower"])),".17g"),r["V4_positive"],False))
(OUT/"EIGHT_ROOTS_EXACT.csv").write_text(buf.getvalue(),encoding="utf-8",newline="")
files=[]
for path in sorted(NEW.iterdir()):
    if not path.is_file():
        raise ValueError("unexpected actual member")
    data=path.read_bytes()
    files.append({"filename":path.name,**pin(data),"content":data.decode("utf-8")})
bundle={"schema":"hepta.r349.v4.original-actual-bundle.v1","files":files,"root_review":report}
data=compact(bundle)
(OUT/"ACTUAL_BUNDLE.json").write_text(data,encoding="utf-8")
print(compact({"complete":True,"checks":len(checks),"propagations":len(records),
               "strictly_tighter_propagations":sum(x["strict"] for x in records),"sqrt_witnesses":sqrt_count,
               "positive":sum(x["V4_positive"] for x in rows),"pooled_positive":4,
               "pooled_display":format(float(best[0]),".17g"),"bundle":pin(data.encode()),
               "rows":[{"seed":r["seed"],"n":r["n"],"root":r["root"],
                        "V4_display":format(float(rat(r["V4_lower"])),".17g")} for r in rows]}),end="")
