#!/usr/bin/env python3
"""Only reads saved bytes and scalar records. No model, gradient, fit, or search."""
import pathlib,json,hashlib,struct,math,csv
ROOT=pathlib.Path(__file__).resolve().parent
OUT=ROOT/"analysis"
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text())
def exact(p,n,h):
    if p.is_symlink() or not p.is_file() or p.stat().st_size!=n or sha(p)!=h:
        raise RuntimeError("saved input changed: "+str(p))
def put(name,obj):
    with (OUT/name).open("x") as f:json.dump(obj,f,indent=2,ensure_ascii=False);f.write("\n")
def main():
    if OUT.exists():raise RuntimeError("create-only analysis output")
    raw=ROOT/"training"
    man=read(raw/"MANIFEST.json")
    for r in man["files"]:exact(raw/r["path"],r["bytes"],r["sha256"])
    direct=ROOT/"direct-reference"
    source_pins=read(direct/"COPIED_SOURCE_MANIFEST.json")
    for r in source_pins["files"]:exact(direct/r["path"],r["bytes"],r["sha256"])
    td=raw/"training-t-v1";native=read(td/"science/RESULT.json");managed=read(td/"RESULT.json")
    if managed["status"]!="COMPLETE" or native["status"]!="COMPLETE" or managed["native_result"]!=native:
        raise RuntimeError("not exact completed T")
    if [native[k] for k in ("forward_completed","original166_forwards","vjp_completed","reverse_steps")]!=[800,0,768,61440]:
        raise RuntimeError("T counts")
    src=ROOT/"candidate-v2/source";initial=(src/"inputs/INITIAL166.f64le").read_bytes()
    if len(initial)!=166*8:raise RuntimeError("initializer")
    roster_bytes=(src/"inputs/samples.u32le").read_bytes()
    roster=[struct.unpack_from("<II",roster_bytes,8*j) for j in range(32)]
    if len(roster_bytes)!=256 or any(i!=(37*j+17)%1000 for j,(i,_) in enumerate(roster)):
        raise RuntimeError("roster")
    mutable32=set(range(24,28))|set(range(36,44))|set(range(48,68))
    if len(mutable32)!=32:raise RuntimeError("support")
    frozen=[i for i in range(166) if i not in mutable32]
    param_files=sorted((td/"science").glob("PARAMETERS_*.f64le"))
    grad_files=sorted((td/"science").glob("GRADIENT_UPDATE_*.json"))
    if [p.name for p in param_files]!=[f"PARAMETERS_{i:02}.f64le" for i in range(25)]:
        raise RuntimeError("all 25 parameter files required")
    if [p.name for p in grad_files]!=[f"GRADIENT_UPDATE_{i:02}.json" for i in range(24)]:
        raise RuntimeError("all 24 gradient files required")
    model_pins=[]
    for p in param_files:
        b=p.read_bytes()
        if len(b)!=226*8:raise RuntimeError("parameter shape")
        vals=struct.unpack("<226d",b)
        if not all(math.isfinite(v) for v in vals) or any(vals[i]<1e-8 for i in range(36,44)):
            raise RuntimeError("finite/gain constraint")
        if any(b[8*i:8*i+8]!=initial[8*i:8*i+8] for i in frozen):
            raise RuntimeError("frozen134 changed")
        model_pins.append({"path":p.name,"bytes":len(b),"sha256":sha(p)})
    for p in grad_files:
        g=read(p)
        if len(g)!=4 or any(len(row)!=23 for row in g) or not all(math.isfinite(v) for row in g for v in row):
            raise RuntimeError("gradient shape/finiteness")
    if param_files[0].read_bytes()!=(direct/"native/EMBEDDED226.f64le").read_bytes():
        raise RuntimeError("not same original embedded226")
    if initial!=(direct/"native/BASELINE166.f64le").read_bytes():
        raise RuntimeError("not same original166")
    events=[json.loads(l) for l in (td/"science/EVENTS.jsonl").read_text().splitlines()]
    panels=[e for e in events if e.get("kind")=="pre_update_panel"]
    samples=[e for e in events if e.get("kind")=="training_sample"]
    endpoints=[e for e in events if e.get("kind")=="endpoint_prediction"]
    if [e["update"] for e in panels]!=list(range(24)) or len(samples)!=768 or len(endpoints)!=32:
        raise RuntimeError("saved record coverage")
    for u in range(24):
        rows=[e for e in samples if e["update"]==u]
        if [(e["position"],e["label"]) for e in rows]!=roster:raise RuntimeError("panel order")
        total=0.0
        for e in rows:total+=e["ce"]
        if total/32.0!=panels[u]["mean_ce"]:raise RuntimeError("panel saved CE sum")
    if [(e["position"],e["label"]) for e in endpoints]!=roster:raise RuntimeError("endpoint order")
    end=read(td/"science/ENDPOINT.json");total=0.0
    for e in endpoints:total+=e["ce"]
    if total/32.0!=end["mean_ce"] or sum(e["predicted"]==e["label"] for e in endpoints)!=end["correct"]:
        raise RuntimeError("endpoint scalar readback")
    base_rows=samples[:32];old=read(direct/"native/RESULT.json")
    pairs=[]
    for j,((idx,label),b,t) in enumerate(zip(roster,base_rows,endpoints)):
        ob=read(direct/f"native/baseline/sample_{j:02}/PREDICTION.json")
        od=read(direct/f"native/edited/sample_{j:02}/PREDICTION.json")
        if (ob["sample"],ob["label"])!=(idx,label) or (od["sample"],od["label"])!=(idx,label):
            raise RuntimeError("direct saved roster")
        if b["ce"]!=ob["ce"]:raise RuntimeError("baseline saved CE differs")
        pairs.append({"roster_position":j,"fit_position":idx,"label":label,
                      "baseline_ce":b["ce"],"bp24_ce":t["ce"],"direct_ce":od["ce"],
                      "bp24_minus_baseline":t["ce"]-b["ce"],"direct_minus_baseline":od["ce"]-b["ce"],
                      "bp24_minus_direct":t["ce"]-od["ce"],"bp24_correct":t["predicted"]==label,
                      "direct_correct":od["correct"]})
    if panels[0]["mean_ce"]!=old["baseline_mean_ce"]:raise RuntimeError("aggregate baseline")
    curve=[{"parameter_step":e["update"],"mean_ce":e["mean_ce"],"correct":e["correct"],
            "recorded_elapsed_seconds":e["elapsed_seconds"],"record_type":"pre_update_panel_after_full_gradient_batch"}
           for e in panels]
    curve.append({"parameter_step":24,"mean_ce":end["mean_ce"],"correct":end["correct"],
                  "recorded_elapsed_seconds":native["wall_seconds_before_result_write"],"record_type":"fixed_endpoint"})
    out={"schema":"native226.saved-training-comparison.v1","scope":"same exposed32, same226/92 support; different objectives; fixed endpoint24",
         "baseline":{"mean_ce":panels[0]["mean_ce"],"correct":panels[0]["correct"]},
         "bp24":{"mean_ce":end["mean_ce"],"correct":end["correct"]},
         "fixed_direct":{"mean_ce":old["edited_mean_ce"],"correct":old["edited_correct"]},
         "bp24_minus_baseline_ce":end["mean_ce"]-panels[0]["mean_ce"],
         "fixed_direct_minus_baseline_ce":old["edited_mean_ce"]-panels[0]["mean_ce"],
         "bp24_minus_fixed_direct_ce":end["mean_ce"]-old["edited_mean_ce"],
         "paired_ce_counts":{"bp24_vs_baseline":{"lower":sum(p["bp24_minus_baseline"]<0 for p in pairs),"equal":sum(p["bp24_minus_baseline"]==0 for p in pairs),"higher":sum(p["bp24_minus_baseline"]>0 for p in pairs)},
                             "bp24_vs_direct":{"lower":sum(p["bp24_minus_direct"]<0 for p in pairs),"equal":sum(p["bp24_minus_direct"]==0 for p in pairs),"higher":sum(p["bp24_minus_direct"]>0 for p in pairs)}},
         "all25_saved_mean_ce_strictly_decreasing":all(a["mean_ce"]>b["mean_ce"] for a,b in zip(curve,curve[1:])),
         "frozen134_bit_equal_all25":True,"all25_gain_floors_valid":True,"all24_gradient_shapes_finite":True,
         "initial226_byte_equal_direct_embedding":True,"parameter_files":25,"gradient_files":24,
         "native_counts":native,"managed_cost":{"wall_seconds_child":managed["wall_seconds_child"],"cpu_user_seconds_child":managed["cpu_user_seconds_child"],"cpu_system_seconds_child":managed["cpu_system_seconds_child"],"children_peak_rss_kib":managed["children_peak_rss_kib"],"children_peak_rss_kib_before_native":managed["children_peak_rss_kib_before_native"]},
         "fresh_confirmation":False,"same_objective_claim":False,"speedup_claim":False,
         "new_model_calls":0,"new_gradient_calls":0,"new_solvers":0}
    OUT.mkdir();put("SUMMARY.json",out);put("MODEL_PINS.json",model_pins);put("CURVE.json",curve);put("PAIRED_EXAMPLES.json",pairs)
    with (OUT/"CURVE.csv").open("x",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(curve[0]));w.writeheader();w.writerows(curve)
    with (OUT/"PAIRED_EXAMPLES.csv").open("x",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(pairs[0]));w.writeheader();w.writerows(pairs)
    print(json.dumps(out))
if __name__=="__main__":main()
