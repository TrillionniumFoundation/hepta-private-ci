from pathlib import Path
from fractions import Fraction
from decimal import Decimal, localcontext
import json, hashlib, stat
ROOT=Path("/private/tmp/hepta-p15-interval-sse-d01ae8c518bc-v1")
OUT=ROOT/"delivery-observation-v1"
OUT.mkdir(mode=0o700)
Q=ROOT/"qualification-mirror-v1"/"qualification-v1"
mirror=json.loads((ROOT/"qualification-mirror-v1"/"MIRROR_RESULT.json").read_bytes())
pins={x["path"]:x for x in mirror["files"]}
def read(p):
    raw=p.read_bytes()
    key="qualification-v1/"+p.relative_to(Q).as_posix()
    rec=pins[key]
    if len(raw)!=rec["bytes"] or hashlib.sha256(raw).hexdigest()!=rec["sha256"]: raise RuntimeError(key)
    return json.loads(raw),{"path":"execution/"+key,"original_main_path":str(p),"bytes":len(raw),"sha256":rec["sha256"]}
def frac(x): return Fraction(int(x["numerator"]),int(x["denominator"]))
def dec(x):
    with localcontext() as c:
        c.prec=50
        return str(Decimal(x.numerator)/Decimal(x.denominator))
faces=[]; selected=[]
for cell in [4,5,6,7]:
    for mask in range(4):
        x,pin=read(Q/"checker-output"/f"cell_{cell}"/f"mask_{mask}.json")
        w=frac(x["interval_width_exact"])
        faces.append({"cell":cell,"mask":mask,"interval_width_exact":x["interval_width_exact"],"interval_width_decimal":dec(w),"lower_exact":x["lower_exact"],"upper_exact":x["upper_exact"],"gain_feasible":x["gain_feasible"],"encloses_prior_exact_SSE":x["encloses_prior_exact_SSE"],"source":pin})
    x,pin=read(Q/"checker-output"/f"cell_{cell}"/"SELECTED_BOUND.json")
    m=frac(x["strict_interval_margin_exact"])
    selected.append({"cell":cell,"selected_mask":x["selected_mask"],"strict_interval_margin_exact":x["strict_interval_margin_exact"],"strict_interval_margin_decimal":dec(m),"selected_interval_upper_exact":x["selected_interval_upper_exact"],"old_unconstrained_lower_exact":x["old_unconstrained_lower_exact"],"strict_interval_bound":x["strict_interval_bound"],"source":pin})
control,cp=read(Q/"RESULT.json")
checker,xp=read(Q/"checker-output"/"RESULT.json")
native,np=read(Q/"native-output"/"RESULT.json")
checks=checker["checks"]
if len(checks)!=320 or not all(x["ok"] for x in checks): raise RuntimeError("saved check roster mismatch")
smallest=min(selected,key=lambda x:frac(x["strict_interval_margin_exact"]))
summary={"schema":"p15-interval-saved-width-and-margin-summary-v1","scope":"Read existing qualification outputs only. No interval, solver, target, model, or exact moment execution. Decimal strings are display conversions of saved rational fields.","new_scientific_calls":0,"faces":faces,"selected":selected,"minimum_selected_margin":{"cell":smallest["cell"],"mask":smallest["selected_mask"],"exact":smallest["strict_interval_margin_exact"],"decimal":smallest["strict_interval_margin_decimal"]},"maximum_interval_width":max(faces,key=lambda x:frac(x["interval_width_exact"])),"all_saved_checks_true":True,"saved_check_count":len(checks),"qualification_result":cp,"native_result":np,"checker_result":xp,"native_counts":native["counts"],"core_stage":control["core_stage"],"checker_stage":control["exact_reference_checker_stage"],"parent_work":control["parent_work"],"actual_resources_before_final_control":control["actual_resources_before_final_control"]}
raw=(json.dumps(summary,ensure_ascii=False,sort_keys=True,indent=2)+"\n").encode()
(OUT/"WIDTH_AND_MARGIN_SUMMARY_V1.json").write_bytes(raw)
inventory={}
for name in ["candidate-v1","candidate-v2","input-bundle-v1","control-v1","runtime-readback-v2","transport-control-v1","compile-and-binding-mirror-v1","qualification-mirror-v1"]:
    p=ROOT/name
    inventory[name]=[{"path":q.relative_to(p).as_posix(),"bytes":q.stat().st_size,"mode":oct(stat.S_IMODE(q.stat().st_mode))} for q in sorted(p.rglob("*")) if q.is_file()]
(OUT/"SOURCE_GROUP_INVENTORY_V1.json").write_text(json.dumps(inventory,ensure_ascii=False,sort_keys=True,indent=2)+"\n")
print(json.dumps({"summary":str(OUT/"WIDTH_AND_MARGIN_SUMMARY_V1.json"),"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),"widths":[[x["cell"],x["mask"],x["interval_width_decimal"]] for x in faces],"selected_margins":[[x["cell"],x["selected_mask"],x["strict_interval_margin_decimal"]] for x in selected],"minimum":summary["minimum_selected_margin"],"group_counts":{k:len(v) for k,v in inventory.items()},"runtime_and_transport_files":{k:v for k,v in inventory.items() if k in ["runtime-readback-v2","transport-control-v1"]}},ensure_ascii=False))
