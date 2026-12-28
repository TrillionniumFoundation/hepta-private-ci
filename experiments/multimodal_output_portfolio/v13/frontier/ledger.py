"""Independent exact reprice of the *historical* gate, from exported intervals."""
import argparse
from collections import Counter
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import tarfile

SHA = "9c1630ab4f5c74cfe62e577b5f50df89e02de607fbf76524340fd9c6fc2ca0e9"


def check(ok, item):
    if not ok:
        raise ValueError(f"Inconsistent {item}")


def reprice(rows, plan, gate, alpha):
    # Downward rounding of each component is required before the next bet.
    is_ndu = gate == "ndu"
    offset = (F(plan["rr_cap_bias"]) + F(plan["minimum_ndu_improvement"])
              if is_ndu else -F(plan["risk_cap"]))
    bound = (F(plan["difference_bounds"][1]) if is_ndu
             else 1+F(plan["uniform_QQ_upper"])) + offset
    bets = [F(x)/bound for x in plan["bet_fractions"]]
    weights = list(map(F, plan["mixture_weights"]))
    scale = 1 << plan["capital_bits"]
    units = [scale] * len(bets)
    crossing, total = None, F()
    values = []
    for i,row in enumerate(rows, 1):
        ar = row["arithmetic"]
        x = F(ar["difference" if is_ndu else "candidate_proper_risk"]["upper"])
        values.append(x)
        if crossing is None:
            for j,b in enumerate(bets):
                factor = 1 - b * (x + offset)
                check(factor >= 0, "bet domain")
                units[j] = (units[j] * factor.numerator) // factor.denominator
            total = sum(w * v for w,v in zip(weights,units,strict=True)) / scale
            if total * alpha >= 1:
                crossing = i
        log = row[gate+"_capital"]
        check(log["blocks"] == (crossing or i), "block count")
        check(log["lambdas"] == list(map(str,bets)), "bet sizes")
        check(log["component_lower"] == [str(F(v,scale)) for v in units], "components")
        check(log["mixture_lower"] == str(total), "mixture")
        check(row[gate+"_crossed"] == (crossing is not None), "stopping time")
    return dict(first_crossing=crossing, observed_count=len(rows), threshold=str(1/alpha),
                lower_capital=str(total), descriptive_all_block_upper_mean=float(sum(values)/len(values)),
                unique_increments=len(set(values)))


def audit(path):
    check(hashlib.sha256(path.read_bytes()).hexdigest() == SHA, "historical archive")
    with tarfile.open(path) as archive:
        def read(name):
            return json.load(archive.extractfile("output/gate/"+name+".json"))
        frozen = read("FREEZE")
        decision = read("DECISION")
        count = decision["completed_input_blocks"]
        rows = [read(f"block-{i:07d}/OBSERVATION") for i in range(1,count+1)]
    check(decision["alpha_candidate_ndu_risk"] == frozen["alpha_candidate_ndu_risk"], "alpha")
    pop = Counter(row["arithmetic"]["same_public_sha256"] for row in rows)
    result = {"source_sha256":SHA, "distinct_public_hashes":len(pop),
              "max_count_per_public":max(pop.values()), "rows":len(rows),
              "registered_proposal_sha256":decision["selected_model_sha256"]}
    for gate,alpha in zip(("ndu","risk"),frozen["alpha_candidate_ndu_risk"][1:],strict=True):
        result[gate] = reprice(rows,frozen["plan"],gate,F(alpha))
        check(decision[gate+"_capital"] == rows[-1][gate+"_capital"],"terminal")
    check(max(result[g]["first_crossing"] for g in ("ndu","risk")) == count and
          decision["accepted"] and decision["status"]=="admitted_both_conditions","decision")
    return result


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("archive",type=Path)
    print(json.dumps(audit(parser.parse_args().archive),sort_keys=True,indent=2))
