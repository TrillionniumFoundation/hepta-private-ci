"""Read public PFG arithmetic receipts and independently bound the terminal equations."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha1,sha256
import json
from pathlib import Path
import sys

from prefix import HERE,require
from terminal_box import UNRESOLVED,decision,enumerate_boxes,margin

BASE = "research/wsp_continuation_20261226_e044/"


def receipts(root):
    manifest = json.loads((HERE/"main_files18.json").read_bytes())
    for name,digest in manifest.items():
        data = (root/name).read_bytes()
        require(sha1(b"blob %d\0"%len(data)+data).hexdigest()==digest,"identity")
    path = root/BASE/"literature/independent_reviews_r2/fwsp_e6_recipe/qualification_q1/RESULT.json"
    raw = path.read_bytes()
    record = json.loads(raw)
    cases = record["cases"]
    require(record["completed"] is True and record["case_count"]==len(cases)==14
            and all(record[k]==0 for k in ("model_forward_calls","world_generations",
                                           "training_fits","native_calls")),"scope")
    require(all(r["maximum_absolute_error"]<=2**-52 for r in cases[:3])
            and all(r["status"].startswith("abstain") for r in cases[3:6])
            and all(r["rejected"] is True for r in cases[6:11]),"controls")
    for row in cases[11:]:
        require(0<F(row["requested_norm_squared"])<=F(row["radius_squared"])
                and row["passed"] and not row["certifies_effective_saved_delta"],"radius")
    return dict(objects=len(manifest),pfg_checks=len(cases),pfg_result=sha256(raw).hexdigest(),
                saved_parameter_verification=False,new_forward_calls=0,new_worlds=0)


def assess(s=8):
    totals = {k:Counter() for k in range(4)}
    for a,b,l,h,mask,winner in enumerate_boxes(s):
        args = a,b,l,h,mask,s
        exact = decision(*args)
        loose = margin(*args,12)
        sharp = margin(*args,5)
        require(exact==winner and loose in (UNRESOLVED,exact)
                and sharp in (UNRESOLVED,exact) and loose in (UNRESOLVED,sharp),"decision")
        row = totals[mask]
        row["cases"] += 1
        row["action_"+str(exact)] += 1
        row["old"] += int(loose!=UNRESOLVED)
        row["sharp"] += int(sharp!=UNRESOLVED)
        row["box"] += int(exact!=UNRESOLVED)
    return dict(scale=s,points=(s+1)*(6*s+1),by_mask=totals,
                total=sum(v["cases"] for v in totals.values()),probability_constant=12,
                charge_offset_constant=5)


if __name__=="__main__":
    print(json.dumps(dict(source=receipts(Path(sys.argv[1])),terminal=assess()),
                     sort_keys=True,indent=2))
