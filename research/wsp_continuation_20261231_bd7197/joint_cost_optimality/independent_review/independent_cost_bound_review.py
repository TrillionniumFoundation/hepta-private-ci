"""Independent exact audit of saved cost certificates. Standard library only."""
from pathlib import Path
from fractions import Fraction as Q
import ast, datetime, gzip, hashlib, io, json, math, os, resource, struct, time, zipfile

ROOT = Path("/tmp/wsp-bd7197-publication/hepta-private-ci/research/wsp_continuation_20261231_bd7197/joint_cost_optimality")
JOINT = Path("/tmp/wsp-bd719729-joint-delivery/research_export")
BUNDLE = Path("/tmp/wsp-bd719729-joint-delivery/JOINT_POSITIVE_FULL_SCIENTIFIC_EVIDENCE.zip")
OUT = Path(__file__).resolve().parent
ORIGINALS = {
"TASK_EDIT_RESULTS.zip":"7d03df964ae56ff132114e5fba45355f45c3fed0d90791f373cd9bb21486f5c9",
"REACHABILITY_V1.zip":"e7a002482412bcfe0174d25d32dae52f4523d4a99126ca61a990e9f13a1d8680",
"POSTERIOR_REACHABILITY_V1.zip":"19307dbe9abad7dfecdfb759d32b4a977bc0682eba7f4ef6c414d0bab682309d",
}
def digest(raw): return hashlib.sha256(raw).hexdigest()
def checked(path,expected):
 raw=path.read_bytes()
 assert digest(raw)==expected,(str(path),digest(raw))
 return raw
def read_npy(archive,key):
 raw=archive.read(key+".npy")
 assert raw[:6]==b"\x93NUMPY" and raw[6] in (1,2,3)
 nbytes=2 if raw[6]==1 else 4
 start=8+nbytes
 header_n=int.from_bytes(raw[8:start],"little")
 head=ast.literal_eval(raw[start:start+header_n].decode("utf8" if raw[6]==3 else "latin1"))
 assert head["fortran_order"] is False
 shape=head["shape"]; assert len(shape)==2 and head["descr"] in ("<f4","<f8")
 values=struct.unpack("<"+str(shape[0]*shape[1])+("f" if head["descr"]=="<f4" else "d"),raw[start+header_n:])
 assert all(math.isfinite(v) for v in values)
 return [tuple(Q(v) for v in values[i*shape[1]:(i+1)*shape[1]]) for i in range(shape[0])]
def upper_decimal(q,digits=12):
 k=10**digits
 n=-((-q.numerator*k)//q.denominator)
 return str(n//k)+"."+str(n%k).zfill(digits)
def frac_out(x): return str(x)
def main():
 started=time.monotonic()
 resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456))
 resource.setrlimit(resource.RLIMIT_CPU,(45,45))
 os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
 source_raw=Path(__file__).read_bytes()
 original_result=checked(ROOT/"RESULT.json","b169b0a0b06455d1b0c212a5a47369095948878122c0e605a7791961be862904")
 cert=json.loads(original_result)
 freeze=checked(ROOT/"SOURCE_FREEZE.json","ac472c4e6765e4609523f241937ef9f9c08c9b76b744706f6eee838891675a73")
 for n,h in json.loads(freeze)["source_sha256"].items():checked(ROOT/n,h)
 bundle=checked(BUNDLE,"904d930f494f11ee570491cf90a4630dc9ee7fc85c67a90efc52fa669e5920c3")
 archives={}
 with zipfile.ZipFile(io.BytesIO(bundle)) as z:
  for n,h in ORIGINALS.items():
   raw=z.read("inputs/"+n);assert digest(raw)==h;archives[n]=zipfile.ZipFile(io.BytesIO(raw))
 def data(archive,member):return archives[archive].read(member)
 histories=[json.loads(line) for line in gzip.decompress(data("TASK_EDIT_RESULTS.zip","results/TRAIN_EPISODES.jsonl.gz")).splitlines()]
 reach=json.loads(data("REACHABILITY_V1.zip","results/RESULTS.json"))
 posterior=json.loads(data("POSTERIOR_REACHABILITY_V1.zip","results/science/RESULTS.json"))
 with zipfile.ZipFile(io.BytesIO(data("POSTERIOR_REACHABILITY_V1.zip","results/science/POSTERIOR.npz"))) as z:
  q=read_npy(z,"joint")
 with zipfile.ZipFile(io.BytesIO(data("TASK_EDIT_RESULTS.zip","results/FIELDS.npz"))) as z:
  parents={name:read_npy(z,name+"_prior") for name in ("hcsn","ewma")}
 failed_raw=checked(JOINT/"science/RESULT.json","8b8f70257b239a9d1622873a4f6ad23b81eb4961ee08f07e936cd6fb2c7b504d")
 owner_raw=checked(JOINT/"recovery_v1/actual_once/CONTINUATION_RESULT.json","aea97c41cb8f4b85c9e19b280f388a50490b6d80c5684e795d9230ade20a5cbe")
 eraw=checked(JOINT/"recovery_v1/actual_once/ewma_solver/RAW_RESULT.json","c9ae42d0b24c100f2f96e0225f8d73e1feb1fe68dadd002d2680f58abc6709b8")
 failed,owner,esaved=map(json.loads,(failed_raw,owner_raw,eraw))
 report={"schema":"hepta.joint-cost-saved-dual-independent-review.bd7197.v1","review_pass":False,
 "utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),"reviewed_result_sha256":digest(original_result),
 "reviewed_source_freeze_sha256":digest(freeze),"review_script_sha256":digest(source_raw),
 "original_archive_sha256":ORIGINALS,"exact_coefficients_reconstructed_from_original_ieee_words":True,
 "new_lp_calls":0,"new_samples":0,"new_candidate_materializations":0,"new_model_calls":0,"new_guard_calls":0,
 "proof_scope":"Original mu, 354 saved constraints, same fixed feature/q law, declared old24 plus nonnegative q12 family. Not buffered optimum, new-data quality, NDU or production.",
 "cases":{}}
 for name in ("hcsn","ewma"):
  declared=cert["cases"][name]
  plan=reach["probes"][name]
  indices,signs,margins=plan["constraint_row_indices"],plan["constraint_signs"],plan["required_margins"]
  assert len(indices)==len(set(indices))==len(signs)==len(margins)==354
  assert plan["constraint_row_ids"]==[histories[i]["row_id"] for i in indices]
  p=parents[name];assert len(p)==2 and all(len(row)==24 for row in p)
  assert all(p[0][j]==-p[1][j] for j in range(24))
  rms=[Q(v) for v in plan["rms"]]+[Q(v) for v in posterior["probes"][name]["rms"][24:]]
  assert len(rms)==48 and min(rms)>0
  cost=rms[:24]+rms[:24]+[rms[24+2*j]+rms[25+2*j] for j in range(12)]
  # Work in >= form D x >= r; lambda >= 0 and D^T lambda <= c.
  D=[];rhs=[];H=[]
  for ix,s,mu in zip(indices,signs,margins):
   assert s in (-1,1)
   h=[Q(v) for v in histories[ix]["features"][name]]
   assert len(h)==24 and len(q[ix])==24
   oldscore=sum((p[1][j]-p[0][j])*h[j] for j in range(24))
   row=[-s*v for v in h]+[s*v for v in h]+[s*(q[ix][2*j]-q[ix][2*j+1]) for j in range(12)]
   D.append(row);rhs.append(Q(mu)-s*oldscore);H.append(h)
  saved=failed["probes"]["hcsn"]["raw_solver_result"] if name=="hcsn" else esaved["raw_solver_result"]
  assert saved["status"]==0 and saved["success"] is True
  rawdual=saved["ineqlin"]["marginals"]
  assert len(rawdual)==354 and all(math.isfinite(v) for v in rawdual)
  proposal=[max(Q(0),-Q(v)) for v in rawdual]
  positive=[i for i,v in enumerate(proposal) if v]
  lhs=[sum(D[i][j]*proposal[i] for i in positive) for j in range(60)]
  violated=[j for j in range(60) if lhs[j]>cost[j]]
  alpha=min([Q(1)]+[cost[j]/lhs[j] for j in violated])
  lam=[alpha*v for v in proposal]
  assert alpha>0 and alpha<=1 and min(lam)>=0
  slacks=[cost[j]-alpha*lhs[j] for j in range(60)]
  assert min(slacks)>=0
  lower=max(Q(0),sum(lam[i]*rhs[i] for i in positive))
  assert lower>0
  assert alpha==Q(declared["dual_scale_exact"])
  assert lam==[-Q(v) for v in declared["dual_y_exact"]]
  assert lower==Q(declared["original_mu_lower_bound_exact"])
  assert len(violated)==declared["initial_exact_dual_violations"]
  assert len(positive)==declared["nonzero_saved_marginals"]
  directory=JOINT/"recovery_v1/actual_once"/(name+"_consumer")
  identity=owner["candidates"][name]
  payload=checked(directory/"CANDIDATE.f32",identity["candidate_array_sha256"])
  assert len(payload)==384
  actual=tuple(Q(v) for v in struct.unpack("<96f",payload))
  field=[actual[:48],actual[48:]]
  packed=checked(directory/"FIELDS.npz",identity["fields_archive_sha256"])
  with zipfile.ZipFile(io.BytesIO(packed)) as z:
   assert read_npy(z,name+"_joint_candidate")==[tuple(row) for row in field]
  qual=json.loads(checked(directory/"QUALIFICATION.json",identity["qualification_sha256"]))
  assert qual["status"]=="completed" and qual["accepted"] is True
  assert qual["guard_completed"] is True and qual["head_readout_rows_completed"]==354
  assert qual["original_guard_check"]["accepted"] is True
  assert all(field[0][j]==-field[1][j] for j in range(48))
  delta=[2*(field[0][j]-p[0][j]) for j in range(24)]
  anew=[field[1][24+2*j]-field[0][24+2*j] for j in range(12)]
  assert min(anew)>=0
  assert all(field[1][25+2*j]-field[0][25+2*j]==-anew[j] for j in range(12))
  x=[max(Q(0),d) for d in delta]+[max(Q(0),-d) for d in delta]+anew
  primal=[]
  for row,r,h,ix,s,mu in zip(D,rhs,H,indices,signs,margins):
   slack=sum(d*v for d,v in zip(row,x))-r
   direct=sum((field[1][j]-field[0][j])*v for j,v in enumerate(h+list(q[ix])))
   assert slack==s*direct-Q(mu)
   primal.append(slack)
  assert len(primal)==354 and min(primal)>=0
  upper=sum(c*v for c,v in zip(cost,x))
  direct_cost=sum(rms[j]*(abs(field[0][j]-(p[0][j] if j<24 else 0))+abs(field[1][j]-(p[1][j] if j<24 else 0))) for j in range(48))
  assert upper==direct_cost==Q(qual["stored_check"]["actual_two_output_absolute_cost_exact"])
  assert upper==Q(declared["stored_candidate_cost_exact"]) and lower<=upper<=4
  assert min(primal)==Q(declared["minimum_exact_stored_primal_slack"])
  assert min(slacks)==Q(declared["minimum_exact_dual_slack"])
  gap=upper-lower;relative=gap/lower
  assert gap==Q(declared["absolute_cost_gap_exact"])
  # Validate every published outward binary64 number against exact fractions.
  assert Q(declared["dual_scale_lower"])<=alpha
  assert Q(declared["original_mu_lower_bound_lower"])<=lower
  assert Q(declared["stored_candidate_cost_upper"])>=upper
  assert Q(declared["absolute_cost_gap_upper"])>=gap
  assert Q(declared["relative_gap_to_lower_upper"])>=relative
  report["cases"][name]={"actual_field_sha256":digest(payload),"dual_original_nonzero_rows":len(positive),
   "unscaled_exact_dual_violations":len(violated),"dual_scale_exact":str(alpha),"all_60_dual_constraints_pass":True,
   "all_354_actual_stored_original_mu_constraints_pass":True,"minimum_stored_primal_slack_exact":str(min(primal)),
   "actual_two_row_cost_equals_embedding":True,"budget_4_pass":True,
   "cost_lower_exact":str(lower),"actual_feasible_cost_exact":str(upper),
   "relative_gap_upper_exact":str(relative),"percent_gap_upper_decimal_12":upper_decimal(relative*100),
   "published_outward_numbers_pass":True,
   "continuous_relaxation_subset_direction":"F32/guard feasible fields embed into real LP; lower <= relaxed infimum <= F32/guard infimum <= actual field cost",
   "no_exact_optimum_or_ndu_quality_claim":True}
 report["review_pass"]=True;report["elapsed_seconds"]=time.monotonic()-started
 report["original_cost_result_unchanged"]=checked(ROOT/"RESULT.json",digest(original_result))==original_result
 report["review_script_unchanged"]=Path(__file__).read_bytes()==source_raw
 output=(json.dumps(report,indent=2,ensure_ascii=False)+"\n").encode()
 with (OUT/"INDEPENDENT_COST_BOUND_REVIEW.json").open("xb") as f:f.write(output)
 print(json.dumps({"review_pass":True,"sha256":digest(output),"bytes":len(output),
  "cases":{n:{"percent_gap_upper_decimal_12":v["percent_gap_upper_decimal_12"],"field":v["actual_field_sha256"]} for n,v in report["cases"].items()},
  "elapsed_seconds":report["elapsed_seconds"]},separators=(",",":")))
if __name__=="__main__": main()
