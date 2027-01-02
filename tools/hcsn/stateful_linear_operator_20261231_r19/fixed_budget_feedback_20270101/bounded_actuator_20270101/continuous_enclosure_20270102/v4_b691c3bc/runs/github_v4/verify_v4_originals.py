"""Independent readback of immutable V4 originals; no solver or trajectory rerun."""
import base64
import gzip
import hashlib
import io
import json
from fractions import Fraction
from pathlib import Path
import sys
import numpy as np

P=Path(sys.argv[1])
payload=json.loads(P.read_text())
raw={}
checks=[]
def check(name, condition):
    checks.append({"name":name,"passed":bool(condition)})
    if not condition:
        raise AssertionError(name)
def F(value):
    return Fraction(value)
def pair(value):
    return tuple(map(F,value))
def identity(data):
    return {"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest(),
      "git_blob":hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()}
for f in payload["files"]:
    b=base64.b64decode(f["content_base64"],validate=False)
    m=identity(b)
    check("raw identity "+f["path"],all(m[k]==f[k] for k in m))
    check("unique raw "+f["path"], f["path"] not in raw)
    raw[f["path"]]=b
check("32 originals",len(raw)==32)
check("raw byte total",sum(map(len,raw.values()))==payload["manifest"]["bytes"]==2243350)
protocol=json.loads(payload["v4_protocol"])
panel=json.loads(raw["PANEL_RESULT.json"])
manifest=json.loads(raw["PANEL_CELLS_MANIFEST.json"])
receipt=json.loads(raw["CI_RUN_RECEIPT.json"])
attestation=json.loads(raw["CI_INPUT_ATTESTATION.json"])
reuse=json.loads(raw["REUSE_RESULT.json"])
progress=json.loads(raw["PANEL_PROGRESS.json"])
partial=json.loads(raw["PANEL_PARTIAL.json"])
check("complete panel",panel["complete_validated_coverage"] and not panel["errors"])
check("17 raw blocks",len(manifest["parts"])==17 and manifest["complete"])
with np.load(io.BytesIO(raw["RECONSTRUCTION.npz"]),allow_pickle=False) as npz:
    times=[Fraction(float(v)) for v in npz["times"]]
    positions=[Fraction(float(v)) for v in npz["positions"]]
factors=protocol["space_subdivisions"]
expected_keys=[(i,a,j,b) for i in range(len(times)-1) for a in range(2)
               for j,n in enumerate(factors) for b in range(n)]
records=[]
for i,m in enumerate(manifest["parts"]):
    b=raw[m["name"]]
    check("manifest identity "+str(i),all(identity(b)[k]==m[k] for k in identity(b)))
    r=json.loads(gzip.decompress(b))
    check("contiguous part "+str(i),m["first_record"]==len(records) and
        m["last_record_exclusive"]==len(records)+len(r) and len(r)==m["record_count"]==152)
    records+=r
check("all exact cell keys",[(r["time_cell"],r["time_subcell"],r["space_cell"],r["space_subcell"])
    for r in records]==expected_keys)
check("2584 complete unique cells",len(records)==len(set(expected_keys))==panel["completed_cells"]==2584)
for k,(r,(i,a,j,b)) in enumerate(zip(records,expected_keys)):
    n=factors[j]
    check("cell geometry "+str(k),
        pair(r["remaining"])==(times[i]+(times[i+1]-times[i])*a/2,
                              times[i]+(times[i+1]-times[i])*(a+1)/2) and
        pair(r["space"])==(positions[j]+(positions[j+1]-positions[j])*b/n,
                          positions[j]+(positions[j+1]-positions[j])*(b+1)/n))
    lo,hi=pair(r["policy_interval"])
    check("admitted cell policy "+str(k),0<=lo<=hi<=1 and
        F(r["action_overlap"]["lower"])==lo and F(r["action_overlap"]["upper"])==hi)
    check("ordered cell bounds "+str(k),all(F(v[0])<=F(v[1]) for v in r["bounds"].values())
        and F(r["reference_occupation_upper"])>=0)
overlap=[]
for i,old in enumerate(payload["v3_overlap"]):
    old_bytes=base64.b64decode(old["content_base64"])
    new_bytes=raw[old["path"]]
    old_json_bytes=gzip.decompress(old_bytes)
    new_json_bytes=gzip.decompress(new_bytes)
    a=json.loads(old_json_bytes);b=json.loads(new_json_bytes)
    check("V3 exact overlapping records "+str(i),a==b)
    overlap.append({"path":old["path"],"records":len(a),
       "compressed_bytes_equal":old_bytes==new_bytes,
       "decompressed_bytes_equal":old_json_bytes==new_json_bytes,
       "decoded_records_equal":a==b,"v3_identity":identity(old_bytes),
       "v4_identity":identity(new_bytes)})
check("V3 all 1368 records recovered unchanged",sum(x["records"] for x in overlap)==1368)
initial=json.loads(gzip.decompress(raw["PANEL_INITIAL_CELLS.json.gz"]))
check("176 complete initial trace keys",[(r["parent_space_cell"],r["space_subcell"]) for r in initial]
    ==[(j,b) for j in range(22) for b in range(8)])
for z,r in enumerate(initial):
    j,b=r["parent_space_cell"],r["space_subcell"]
    check("initial geometry "+str(z),pair(r["space"])==(
       positions[j]+(positions[j+1]-positions[j])*b/8,
       positions[j]+(positions[j+1]-positions[j])*(b+1)/8))
    check("initial ordered bounds "+str(z),all(F(v[0])<=F(v[1])
       for v in list(r["traces"].values())+list(r["true_short_window"].values())))
check("initial record identity",all(identity(raw["PANEL_INITIAL_CELLS.json.gz"])[k]
      ==panel["initial_cell_records"][k] for k in identity(raw["PANEL_INITIAL_CELLS.json.gz"])))
check("34 slabs",len(panel["blocks"])==34)
for i,b in enumerate(panel["blocks"]):
    p,a=divmod(i,2)
    check("slab "+str(i),b["index"]==i and b["parent_time_cell"]==p and b["time_subcell"]==a and
       pair(b["physical_time"])==(times[-1]-(times[p]+(times[p+1]-times[p])*(a+1)/2),
                                times[-1]-(times[p]+(times[p+1]-times[p])*a/2)))
for k,v in panel["residual_errors"].items():
    check("exact residual sum "+k,sum((F(b["transported"][k]) for b in panel["blocks"]),F(0))==F(v))
root={k:F(v) for k,v in panel["reconstructed_root"].items()}
init={k:F(v) for k,v in panel["initial_errors"].items()}
res={k:F(v) for k,v in panel["residual_errors"].items()}
boundary={k:F(v) for k,v in panel["boundary_errors"].items()}
far={k:F(v) for k,v in panel["far_terms"].items()}
c=F(float(0.1));dual=F(float(1.2));T=F(float(0.75))
D=F(float(0.5));lam=F(float(0.8));U=F(1);r=lam/(4*D);k=c+dual
check("fixed original dual",F(panel["fixed_dual"])==dual)
epsilon=F(float(0.35))
check("fixed original epsilon",F(panel["epsilon"])==epsilon)
check("far exact product",far["risk_upper"]==far["exit_upper"]*far["return_upper"])
check("far stopped energy upper",far["energy_upper"]==r*U*U*T*far["exit_upper"])
q=(root["risk"]-init["risk_minus"]-res["risk_minus"]-boundary["risk"],
   root["risk"]+init["risk_plus"]+res["risk_plus"]+boundary["risk"]+far["risk_upper"])
e=(root["energy"]-init["energy_minus"]-res["energy_minus"]-boundary["energy"],
   root["energy"]+init["energy_plus"]+res["energy_plus"]+boundary["energy"]+far["energy_upper"])
check("raw risk formula",q==pair(panel["raw_risk_interval"]))
check("raw energy formula",e==pair(panel["raw_energy_interval"]))
q=(max(F(0),q[0]),min(F(1),q[1]))
e=(max(F(0),e[0]),min(r*U*U*T,e[1]))
check("physical risk clipping",q==pair(panel["risk_interval"]))
check("physical energy clipping",e==pair(panel["energy_interval"]))
j=(c*q[0]+e[0],c*q[1]+e[1])
check("original objective formula",j==pair(panel["original_objective_interval"]))
v=F(panel["penalized_optimal_lower"])
check("selected optimal lower is residual branch",v==root["value"]-init["value_minus"]-res["value_minus"]-boundary["value"] and v>=0)
cup=min(k*q[1]+e[1],root["value"]+init["value_plus"]+res["value_plus"]+
        res["advantage"]+boundary["value"]+k*far["risk_upper"]+far["energy_upper"])
check("policy penalized upper formula",cup==F(panel["penalized_policy_upper"]))
check("penalized gap formula",cup-v==F(panel["penalized_suboptimality_upper"])>=0)
clower=max(F(0),v-dual*epsilon)
check("chance lower formula",clower==F(panel["chance_constrained_objective_lower"]))
check("feasible policy chance gap formula",j[1]-clower==F(panel["feasible_policy_chance_suboptimality_upper"]))
check("strictly passes unchanged risk threshold",q[1]<epsilon and panel["continuous_risk_verified"] and not panel["error_bound_inconclusive"])
check("no matched risk claim",panel["matched_risk_newton_gain_verified"] is False)
check("interface counts",panel["original_full_interface_checks"]==2127 and
     panel["internal_restriction_interface_checks"]==9384 and panel["full_interface_checks"]==11511)
check("postrun attestation",attestation["all_unchanged"] and attestation["source_binding_unchanged"] and
     len(attestation["files"])==12 and all(x["passed"] for x in attestation["files"]) and
     attestation["missing_declared_outputs"]==[])
check("receipt complete",receipt["complete"] and not receipt["errors"] and
      all(x["completed"] and x["returncode"]==0 for x in receipt["steps"]))
check("no new scientific solve",receipt["new_pde_solves"]==receipt["new_dual_fits"]==receipt["new_trajectory_samples"]==0)
check("CPU budget retained",receipt["child_cpu_seconds"]<120 and protocol["cpu_limit_seconds"]==120)
check("auxiliary exact checks",reuse["passed"] and not reuse["errors"] and
      reuse["executed_checks"]==reuse["successful_checks"]==1474 and reuse["exact_scalar_comparisons"]==8487)
check("partial progress complete records",partial["completed_cells"]==progress["completed_cells"]==2584 and
      progress["completed_slabs"]==34)
out={"schema":"hcsn.continuous-v4.independent-root-readback.v1",
     "source_commit":payload["source_commit"],"recovery_commit":payload["recovery_commit"],
     "passed":True,"checks_passed":len(checks),"checks":checks,
     "raw_originals":32,"raw_bytes":sum(map(len,raw.values())),"cells":len(records),
     "initial_trace_cells":len(initial),"slabs":34,"v3_overlap":overlap,
     "exact_risk_interval":[str(x) for x in q],"risk_interval_decimal":[float(x) for x in q],
     "risk_margin_exact":str(epsilon-q[1]),"risk_margin_decimal":float(epsilon-q[1]),
     "energy_interval_decimal":[float(x) for x in e],"original_objective_interval_decimal":[float(x) for x in j],
     "penalized_gap_upper_decimal":float(cup-v),"chance_gap_upper_decimal":float(j[1]-clower),
     "child_cpu_seconds":receipt["child_cpu_seconds"],"wall_seconds":receipt["elapsed_seconds"],
     "new_pde_solves":0,"new_model_calls":0,
     "scope":"Raw-byte identities, exact geometry, V3 overlap, exact final aggregation and provenance readback. No second full independent polynomial enclosure or trajectory experiment.",
     "script_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
outpath=P.parent/"V4_ROOT_READBACK.json"
outpath.write_text(json.dumps(out,indent=2)+"\n")
for name,b in raw.items():
    dest=P.parent/"v4_ci_originals"/name
    dest.parent.mkdir(parents=True,exist_ok=True)
    dest.write_bytes(b)
print(json.dumps({k:v for k,v in out.items() if k not in ["checks","v3_overlap"]},indent=2))
print(json.dumps({"overlap_summary":[{k:v for k,v in x.items() if "identity" not in k} for x in overlap]},indent=2))
