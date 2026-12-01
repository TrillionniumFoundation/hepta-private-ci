"""Descriptive aggregation of already saved exact scalar fields; no residual recomputation."""
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import resource
import time

BASE=Path("/tmp/hepta_public_ptq_weight_only_local_20261201_v1/owner/science")
DEST=Path("/tmp/hepta_public_ptq_envelope_20261201_v1/readback")
ARMS=("RTN","P2_STORED","DET_CONV","DET_CONV_FC")
LAYERS=("conv1","conv2","conv3","conv4","fc")
KINDS={"ideal":"ideal_q_times_scale_minus_w","native_F32":"native_F32_dequantized_minus_w"}
PRED={"ideal":"ideal_all_h_relative_to_RTN","native_F32":"native_all_h_relative_to_RTN"}
COEFF={"ideal":"ideal_residual_coefficients","native_F32":"native_residual_coefficients"}
def pin(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def frac(x):
    v=Fraction(int(x["numerator"]),int(x["denominator"]))
    if {"numerator":str(v.numerator),"denominator":str(v.denominator)}!=x:raise ValueError("stored canonical scalar")
    return v
def record(v):return {"numerator":str(v.numerator),"denominator":str(v.denominator),"display":float(v)}
def need(x,why):
    if not x:raise ValueError(why)
def main():
    cpu=time.process_time();wall=time.monotonic()
    resource.setrlimit(resource.RLIMIT_CPU,(10,11));resource.setrlimit(resource.RLIMIT_AS,(536870912,536870912))
    resource.setrlimit(resource.RLIMIT_FSIZE,(2097152,2097152))
    b=(BASE/"RETURNED_ARTIFACTS.jsonl").read_bytes()
    need(pin(b)=={"bytes":18140617,"sha256":"93b21cb30b75a4c4526ed6dbf56218dce619b3fc0c8678dba3712889593cca6c"},"saved complete journal")
    rows={r["name"]:r["returned"] for r in map(json.loads,b.splitlines())}
    need(len(rows)==8893,"saved record count")
    summary={}
    for arm in ARMS:
        by_layer={}
        for layer in LAYERS:
            by_layer[layer]={}
            names=[n for n in rows if n.startswith("EXACT_"+layer+"_") and n.endswith("_"+arm)]
            for kind,field in KINDS.items():
                d={"groups":0,"sum_absolute_group_bias":Fraction(0),"global_weight_l1":Fraction(0),
                    "global_weight_squared_l2":Fraction(0),"all_real_h_contraction_groups":0,
                    "changed_residual_all_real_h_contraction_groups":0,"residual_unchanged_groups":0,
                    "group_bias_smaller":0,"group_bias_equal":0,"group_bias_larger":0,
                    "l1_smaller":0,"l1_equal":0,"l1_larger":0,
                    "squared_l2_smaller":0,"squared_l2_equal":0,"squared_l2_larger":0}
                for name in names:
                    r=rows[name];base=rows["EXACT_"+layer+"_"+str(r["group"])+"_RTN"]
                    vals={k:frac(r[field][k]) for k in ("sum","l1","squared_l2")}
                    ref={k:frac(base[field][k]) for k in ("sum","l1","squared_l2")}
                    d["groups"]+=1;d["sum_absolute_group_bias"]+=abs(vals["sum"])
                    d["global_weight_l1"]+=vals["l1"];d["global_weight_squared_l2"]+=vals["squared_l2"]
                    unchanged=r[COEFF[kind]]==base[COEFF[kind]]
                    d["residual_unchanged_groups"]+=int(unchanged)
                    c=r[PRED[kind]]["contracts_all_real_inputs"]
                    d["all_real_h_contraction_groups"]+=int(c)
                    d["changed_residual_all_real_h_contraction_groups"]+=int(c and not unchanged)
                    for key,left,right in (("group_bias",abs(vals["sum"]),abs(ref["sum"])),
                                            ("l1",vals["l1"],ref["l1"]),("squared_l2",vals["squared_l2"],ref["squared_l2"])):
                        d[key+("_smaller" if left<right else "_larger" if left>right else "_equal")]+=1
                for k in ("sum_absolute_group_bias","global_weight_l1","global_weight_squared_l2"):d[k]=record(d[k])
                by_layer[layer][kind]=d
        totals={}
        for kind in KINDS:
            d={}
            for key in by_layer["conv1"][kind]:
                if key in ("sum_absolute_group_bias","global_weight_l1","global_weight_squared_l2"):
                    value=sum((frac({k:v for k,v in by_layer[layer][kind][key].items() if k!="display"}) for layer in LAYERS),Fraction(0))
                    d[key]=record(value)
                else:d[key]=sum(by_layer[layer][kind][key] for layer in LAYERS)
            need(d["groups"]==2210,"fixed all group count")
            totals[kind]=d
        summary[arm]={"protection":rows["PROTECTION_"+arm],"layers":by_layer,"totals":totals}
    out={"schema":"hepta.ptq.saved-scalar-description.v1","status":"COMPLETE_DESCRIPTIVE_SUMMARY",
       "source_journal":pin(b),"arms":summary,"original_edit_report":rows["P2_RETURNED"]["edit_report"],
       "observed_numeric":rows["NUMERIC_BEFORE"],"source_census":rows["AUDIT_RETURNED"]["census"],
       "model_forward":0,"dataset_reads":0,"quantizer_calls":0,"residuals_recomputed":0,
       "new_endpoint_or_selection":False,"relative_comparison_reference":"All groups against fixed stored RTN, all four arms retained.",
       "meaning":"Exact sums and comparisons use previously saved Fraction scalar fields. Coefficient lists are compared for equality only. No AXPY, quantizer, dequantization or residual is recomputed.",
       "limits":"Group weight-error diagnostics do not establish classifier accuracy, all-layer/whole-network contraction, reachable-input quality or Hepta/NDU gain. Different per-group lambdas can change cross-group cancellation. Display fields are approximate.",
       "author_numeric_capsule_reproduced":False,
       "summary_cpu_before_write":time.process_time()-cpu,"summary_wall_before_write":time.monotonic()-wall,
       "unmeasured_tail":"saved-scalar summary final write and interpreter exit; separate from original science"}
    raw=(json.dumps(out,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    with (DEST/"SAVED_SCALAR_SUMMARY.json").open("xb") as f:
        import os
        f.write(raw);f.flush();os.fsync(f.fileno())
    print(json.dumps({"summary":pin(raw),"cpu":out["summary_cpu_before_write"],"wall":out["summary_wall_before_write"],
        "totals":{a:summary[a]["totals"] for a in ARMS},"edit_report":out["original_edit_report"]},sort_keys=True))
if __name__=="__main__":main()
