"""Check a multiple-choice primal/dual certificate exactly, using only Python."""
from collections import Counter
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import sys


def read(p):
    return json.loads(p.read_bytes(), parse_float=F)


def value(record):
    return F(record["exact"])


def check(rows_file, certificate_file, frozen_file):
    data, cert, predictions = map(read, [rows_file, certificate_file, frozen_file])
    assert hashlib.sha256(rows_file.read_bytes()).hexdigest() == cert["table_sha256"]
    assert len(data) == len(cert["choices"]) == len(predictions) == 560
    eta, nu = map(value,cert["risk_and_credit_dual_prices"])
    assert min(eta,nu) >= 0
    totals = {k: [F(),F(),F()] for k in ["candidate", "reference", "encoder", "mask", "fixed"]}
    comparison = {k: {"agree":0,"agree_mass":F()} for k in ["encoder","mask","fixed"]}
    counts = Counter()
    mass = F()
    lower = F()
    for row, approved, frozen in zip(data, cert["choices"], predictions, strict=True):
        assert 0 <= approved < 9 and row["group"] == frozen["group"] and row["public_sha256"] == frozen["public_sha256"]
        p = F(*map(int,row["prior"]))
        mass += p
        options = [[F(opt[k]) for k in ("W","R","C")] for opt in row["options"]]
        lower += p*min(w+eta*r+nu*c for w,r,c in options)
        counts[approved] += 1
        choices = {"candidate":approved,"reference":4,**{k:frozen["choices"][k] for k in comparison}}
        for k,a in choices.items():
            for j in range(3):
                totals[k][j] += p*options[a][j]
            if k in comparison and a == approved:
                comparison[k]["agree"] += 1
                comparison[k]["agree_mass"] += p
    assert mass == 1
    baseline = totals["reference"]
    lower -= eta*baseline[1]+nu*baseline[2]
    assert baseline == list(map(value,cert["baseline"]))
    v = totals["candidate"]
    assert v == list(map(value,cert["candidate_W_R_C"]))
    assert v[1] <= baseline[1] and v[2] <= baseline[2]
    assert lower == value(cert["global_inverse_lower"]) and v[0]-lower == value(cert["global_inverse_gap"])
    assert [1/v[0],1/lower] == list(map(value,cert["global_utility_interval"]))
    seen_gain = 1/totals["encoder"][0] - 1/baseline[0]
    hindsight_gain = 1/v[0] - 1/baseline[0]
    return {"exact_primal_dual_and_feasibility":True, "groups":len(data),
            "candidate_choices":[counts[i] for i in range(9)],
            "exact_primal_dual_inverse_gap":str(v[0]-lower),
            "encoder_share_of_feasible_retrospective_gain":float(seen_gain/hindsight_gain),
            "same_option_as_candidate":{k:{"groups":v["agree"],"prior":float(v["agree_mass"])} for k,v in comparison.items()},
            "unseen_source":"Out-of-fold learner assessed on earlier four seed streams per held-out group. The candidate optimizer sees all 5040 group-option scores in this table."}


if __name__ == "__main__":
    rows,cert,predictions,out = map(Path,sys.argv[1:])
    r=check(rows,cert,predictions)
    with out.open("x") as f:
        json.dump(r,f,indent=2,sort_keys=True)
        f.write("\n")
    print(r)
