"""Attribute only existing frozen wall-time fields. No new timing/native/Gram run."""
import argparse,hashlib,json,statistics
from pathlib import Path
PINS={"QUALIFICATION_AND_COST_RESULT.json":"5c853db5104f61231e68baaa9fc6a79436ced082eea66fc658d429ca1a133157",
      "NATIVE_CALL_WINDOWS.json":"dab25e66a7e99eaea850ecbe9f1b439407019c7b66abd0244b0aefc13d96729f"}
def main():
    p=argparse.ArgumentParser();p.add_argument("--directory",type=Path,default=Path(__file__).resolve().parent.parent);p.add_argument("--output",type=Path,required=True);args=p.parse_args()
    data={}
    for name,sha in PINS.items():
        raw=(args.directory/name).read_bytes()
        if hashlib.sha256(raw).hexdigest()!=sha:raise ValueError("frozen saved-data identity differs")
        data[name]=json.loads(raw)
    result=data["QUALIFICATION_AND_COST_RESULT.json"];calls=data["NATIVE_CALL_WINDOWS.json"]["calls"]
    if len(calls)!=48 or [c["index"] for c in calls]!=list(range(1,49)):raise ValueError("saved call roster")
    records=[]
    for parent in result["parents"]:
        selected=[x for x in parent["samples"] if x["algorithm"]=="native_bridge"]
        if len(selected)!=4:raise ValueError("fixed measured repetitions")
        rows=[]
        for sample in selected:
            label="measurement/%s/%s"%(parent["parent"],sample["repetition"])
            group=[c for c in calls if c["label"]==label]
            if len(group)!=3 or any(c["packed_status"]!=0 for c in group):raise ValueError("saved triple binding")
            ffi=sum(c["native_wall_ns"] for c in group)
            host=sample["path_wall_ns"]-ffi;serialization=sample["serialization_wall_ns"];total=sample["including_serialization_wall_ns"]
            if min(ffi,host,serialization,total)<0 or ffi+host+serialization!=total:raise ValueError("additive original wall windows")
            rows.append({"repetition":sample["repetition"],"ffi_wall_ns":ffi,"unseparated_host_path_wall_ns":host,"serialization_wall_ns":serialization,"total_wall_ns":total})
        fields=("ffi_wall_ns","unseparated_host_path_wall_ns","serialization_wall_ns","total_wall_ns")
        totals={k:sum(x[k] for x in rows) for k in fields};medians={k:statistics.median(x[k] for x in rows) for k in fields}
        alternatives={name:statistics.median(x["including_serialization_wall_ns"] for x in parent["samples"] if x["algorithm"]==name) for name in ("python_rowwise","python_columnsum")}
        best=min(alternatives,key=alternatives.get)
        if best!=parent["best_predeclared_python_baseline"]:raise ValueError("original baseline selection differs")
        records.append({"parent":parent["parent"],"samples":rows,"aggregate_wall_ns":totals,
            "shares_from_aggregate":{k:totals[k]/totals["total_wall_ns"] for k in fields[:-1]},
            "median_wall_ns":medians,"best_predeclared_python_baseline":best,"best_python_total_median_ns":alternatives[best],
            "observed_FFI_median_over_best_python_total":medians["ffi_wall_ns"]/alternatives[best],
            "optimistic_non_FFI_removal_ratio_of_medians":medians["total_wall_ns"]/medians["ffi_wall_ns"],
            "optimistic_non_FFI_removal_ratio_of_aggregate":totals["total_wall_ns"]/totals["ffi_wall_ns"]})
    report={"schema":"pft.hia-trigram-existing-wall-attribution.v1","source_pins":PINS,"records":records,
        "posthoc_attribution_of_predeclared_samples":True,"new_native_invocations":0,"new_Gram_evaluations":0,"new_timing_samples":0,
        "ffi_scope":"ctypes call boundary plus the native body; no instruction-level split",
        "host_scope":"Everything in path_wall except recorded FFI windows. No separate encode/decode/compose timers were captured.",
        "clock_caution":"Short CPU fields may be zero or quantized. This attribution only uses stored wall clocks.",
        "counterfactual_scope":"Arithmetic conditional on holding the observed FFI durations unchanged; not a new speedup measurement.",
        "median_caution":"Separate component medians need not add. Per-sample identities and aggregate shares do add."}
    raw=(json.dumps(report,sort_keys=True,indent=2)+"\n").encode()
    with args.output.open("xb") as f:f.write(raw)
    print(json.dumps({"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),"new_timing_samples":0,"new_native_invocations":0}))
if __name__=="__main__":main()
