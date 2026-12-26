"""Checks from the public records. Does not redispatch the physical or A1 worker."""
from fractions import Fraction as F
import json
from pathlib import Path
import sys

from room_data import check,digest,encode,Q as PROB
from site_bound import verify
from site_data import HERE,read
from site_native import BASE,PINS,Q
from site_pairs import ALL,FEE,build


def report(name):
    return read(HERE/("site_"+name+".json"))


def pin(k):
    return digest((HERE/k).read_bytes())


def audit(libs):
    inputs = report("pin")
    for k,h in inputs["files"].items():
        check(pin(k)==h,"sealed source")
    check(inputs["abi"]==PINS,"pinned training ABI")
    policy = report("policy")
    sample = []
    for data,n in policy["counts"]:
        sample.extend([data[:3],data[3:]]*n)
    check(json.loads(encode(build(sample,libs)))==policy,"training moments")
    index = report("forecasts")
    check(index["policy"]==pin("site_policy.json"),"fitted policy")
    out = report("score")
    a = out["purchases"]
    check(a["freeze"]==pin("site_forecasts.json") and
          out["cold"]==pin("site_cold.json"),"forecast identity")
    for k in ALL:
        r = a["scores"][k]
        reads = index["stream"][k]["reads"]
        check(r["first"]+r["second"]==reads and
              r["brier_q44"]+FEE*PROB*reads==r["cost_q44"] and
              r["cost_q44"]==sum(t["loss"][k] for t in a["states"].values()) and
              r["paid"]==r["cost_q44"]/(a["rows"]*PROB**2),"paid outcomes")
    check(a["scores"]["two"]["paid"]<a["scores"]["combined"]["paid"] and
          not a["passed"],"failure kept")
    results = report("training")
    check(inputs["exe"]==results["native"]["exe"] and
          pin("site_pin.json")==results["design"] and
          digest(encode(results["selected"]))==results["selection"],"training identity")
    old = [BASE,BASE]
    for g in results["stages"]:
        b = [r for r in results["native"]["readers"] if r["key"]==f'b{g["generation"]}-shared']
        for j,k in enumerate(("gradient","box")):
            r = g["stages"][k]
            take = r["candidate_q48"]<r["parent_q48"]
            check(r["decision"]==("Adopt" if take else "NoUpdate") and
                  r["parent"]["theta"]==old[j] and r["selected"]==r["candidate" if take else "parent"]
                  and len(b)==1 and r["selected_head"]==b[0]["heads"][2*j+int(take)],"selection")
            old[j] = r["selected"]["theta"]
    cold = report("cold")
    check(len(cold)==2 and cold[0]["native"]["readers"]==cold[1]["native"]["readers"],"cold")
    for k in cold:
        check(k["selected"]==results["selection"] and k["forecasts"]==out["reader"]["forecasts"] and
              k["native"]["readers"][0]["heads"][:2]==results["selected"]["heads"] and
              k["training"]==pin("site_training.json"),"literal head reuse")
    diagnostic = report("controls")
    reader = out["reader"]
    for k,s in reader["scores"].items():
        check(s["sum_q48"]==diagnostic["scores"][k]["q48"] and
              s["brier"]==s["sum_q48"]/(reader["n"]*Q**2),"predictive outcomes")
    check(reader["n"]==211 and diagnostic["scores"]["zero"]["q48"]==reader["positive"]*Q**2,
          "prevalence")
    audit = report("audit")
    counts = results["native"]["counts"]
    check(audit["matched"]==counts["reader_scores"]+sum(t["native"]["counts"]["reader_scores"]
                                                        for t in cold)==2802 and
          audit["compact_macs"]==384*audit["matched"] and
          audit["confirmed"]==counts["eligibility"]+counts["update"]==528,"activity")
    for row in audit["bounds"]:
        check(float(F(row["gap_numerator"],row["denominator"])+F(67,Q))==row["reader_gap"],
              "reader envelope")
    doc = report("bound")
    check(verify(doc) and doc["statistics"]["positives"]==reader["positive"],"tangent")
    print("ok site research inputs, purchase ledger, two selections per learner, C and loss bounds")


if __name__=="__main__":
    audit(Path(sys.argv[1]))
