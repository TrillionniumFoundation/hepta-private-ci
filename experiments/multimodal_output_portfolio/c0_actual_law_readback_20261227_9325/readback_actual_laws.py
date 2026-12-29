"""Read-only exact rational check of frozen actual C0 records; no scientific replay."""
from pathlib import Path
from collections import OrderedDict
from fractions import Fraction as F
import hashlib, json, math, os, resource, struct, sys, zipfile, zlib
ARCHIVE=Path("/home/qian-qi/work/ndu-supervised-once-93254713-20261227-v1/actual_v1.original.zip")
ARCHIVE_PIN={"bytes":287466778,"sha256":"694eef8f238212e8aebf9f01ffce19d0bcf838c51f36e9a6d1d83db3691cf75a"}
SOURCE=Path("/home/qian-qi/work/ndu-four-modal-generation-training-29c21622-20261226-v2r2/source")
SOURCE_SHA="128951c08f6d2bb6d4127ec041bd16feb087842b118dd6054710c7884a126ec0"
READBACK=Path("/home/qian-qi/work/ndu-supervised-once-readback-93254713-20261227-v1/RESULT.json")
READBACK_PIN={"bytes":3212,"sha256":"e6367b163d9a0c0fb2b6ca6cf1470775af299f73bedc62f2c687d193e585b08b"}
EXPECTED_SCALARS=32
def pin(path):
 h=hashlib.sha256();count=0
 with Path(path).open("rb") as f:
  for raw in iter(lambda:f.read(1<<20),b""):count+=len(raw);h.update(raw)
 return {"bytes":count,"sha256":h.hexdigest()}
def canonical(v):
 return json.dumps(v,sort_keys=True,separators=(",",":"),allow_nan=False).encode("ascii")
def word(v):
 assert type(v) is float and math.isfinite(v)
 return struct.pack(">d",v).hex()
def from_word(v):
 assert type(v) is str and len(v)==16 and all(c in "0123456789abcdef" for c in v)
 x=struct.unpack(">d",bytes.fromhex(v))[0];assert word(x)==v
 return F.from_float(x)
def save(path,v):
 raw=(json.dumps(v,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
 with Path(path).open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
 assert Path(path).read_bytes()==raw
 return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def run(output):
 resource.setrlimit(resource.RLIMIT_AS,(1<<30,1<<30))
 resource.setrlimit(resource.RLIMIT_CPU,(180,240))
 out=Path(output);out.mkdir(exist_ok=False)
 assert pin(ARCHIVE)==ARCHIVE_PIN and pin(READBACK)==READBACK_PIN
 assert json.loads(READBACK.read_bytes()).get("passed") is True
 manifest_raw=(SOURCE/"SOURCE_MANIFEST.json").read_bytes()
 assert hashlib.sha256(manifest_raw).hexdigest()==SOURCE_SHA
 for name,expected in json.loads(manifest_raw)["files"].items():assert pin(SOURCE/name)==expected
 for name in ("vendor","core","research","runner"):sys.path.insert(0,str(SOURCE/name))
 import numpy as np
 from mm4_typed import GraphView
 requests,returns,evidence=[],[],[]
 cache=OrderedDict();cached_bytes=0
 with zipfile.ZipFile(ARCHIVE) as z:
  assert len(z.infolist())==len(set(z.namelist()))
  index=json.loads(z.read("evidence/INDEX.json"))
  def blob(p):
   nonlocal cached_bytes
   digest=p["sha256"]
   if digest in cache:cache.move_to_end(digest);return cache[digest]
   compressed=z.read("evidence/blobs/"+digest+".zlib")
   assert {"bytes":len(compressed),"sha256":hashlib.sha256(compressed).hexdigest()}==p["compressed"]
   raw=zlib.decompress(compressed)
   assert len(raw)==p["bytes"] and hashlib.sha256(raw).hexdigest()==digest
   cache[digest]=raw;cached_bytes+=len(raw)
   while cached_bytes>64<<20 and len(cache)>1:
    _,old=cache.popitem(last=False);cached_bytes-=len(old)
   return raw
  def part(p):
   v=json.loads(blob(p))
   return {"schema":v["schema"],"logical_id":v["logical_id"],"part":v["part"],
    "nodes_jsonl":blob(v["nodes_jsonl"]),
    "arrays":tuple(np.frombuffer(blob(a["raw"]),dtype=a["dtype"]).reshape(a["shape"]) for a in v["arrays"]),
    "byte_values":tuple(blob(a) for a in v["byte_values"])}
  for expected in index["entries"]:
   if expected["label"]!="native_original":continue
   raw=z.read("evidence/entries/"+expected["name"])
   assert len(raw)==expected["bytes"] and hashlib.sha256(raw).hexdigest()==expected["sha256"]
   entry=json.loads(raw);assert entry["label"]==expected["label"]
   graph=entry["graph"];graph["parts"]=tuple(graph["parts"]);view=GraphView(graph,part)
   try:view.validate();v=view.materialize()
   finally:view.close()
   if v.get("operation")!="native_c0_scalar":continue
   phase=v["phase"];assert phase in ("request","returned")
   key=v["conditioning_digest"] if phase=="request" else v["step"]["conditioning_digest"]
   table=requests if phase=="request" else returns
   assert len(evidence)%2==(0 if phase=="request" else 1)
   table.append(v)
   evidence.append({"entry_sequence":entry["sequence"],"entry_pin":expected,"conditioning_digest":key,"phase":phase})
 assert len(requests)==len(returns)==EXPECTED_SCALARS
 rows=[]
 for ordinal,(before,after) in enumerate(zip(requests,returns,strict=True)):
  key=before["conditioning_digest"];binding=before["conditioning"];step=after["step"]
  assert step["conditioning_digest"]==key
  assert hashlib.sha256(canonical(binding)).hexdigest()==key
  assert binding["duration_micros"]==1000000 and binding["clock_scope"]=="h1_model_reference_not_QVI_or_wall"
  assert tuple(map(word,before["coefficients"]))==tuple(map(word,step["coefficients"]))
  assert tuple(map(word,step["increments"]))==tuple(binding["increment_words"])
  assert after["old_closed_step_reused"] is False and after["covariance_forced_to_one"] is False
  raw_weights=tuple(map(from_word,binding["raw_weight_words"]))
  increments=tuple(map(from_word,binding["increment_words"]))
  assert len(raw_weights)==len(increments)==2 and min(raw_weights)>0
  total=sum(raw_weights,F());weights=tuple(w/total for w in raw_weights)
  assert sum(weights,F())==1
  rho,kappa,amplitude=tuple(F.from_float(x) for x in before["coefficients"])
  assert rho>0 and kappa>=0 and amplitude>=0
  h=F(binding["duration_micros"],1000000);d=increments[1]-increments[0]
  assert h>0 and d!=0
  margin=27*min(weights)**2*d**2-16*(h*amplitude)**2
  law={"weights":tuple(str(x) for x in weights),"increments":tuple(str(x) for x in increments),"h":str(h)}
  operator=dict(law,rho=str(rho),kappa=str(kappa),amplitude=str(amplitude))
  rows.append({"actual_ordinal":ordinal,"conditioning_digest":key,"node_identity":binding["node_identity"],
   "tree_identity":binding["tree_identity"],"action":binding["action"],
   "raw_weight_words":binding["raw_weight_words"],"increment_words":binding["increment_words"],
   "coefficient_words":tuple(map(word,before["coefficients"])),
   "raw_weight_total_exact":str(total),"raw_weights_were_exactly_unit_mass":total==1,
   "normalized_weights_exact":tuple(str(x) for x in weights),"increment_difference_exact":str(d),
   "h_exact":str(h),"rho_exact":str(rho),"kappa_exact":str(kappa),"amplitude_exact":str(amplitude),
   "squared_condition_difference_exact":str(margin),"strict_global_monotonicity_passed":margin>0,
   "sup_norm_Lipschitz_upper_exact":str(1/(1+h*rho)),
   "law_identity":hashlib.sha256(canonical(law)).hexdigest(),
   "fixed_operator_identity":hashlib.sha256(canonical(operator)).hexdigest()})
 all_rows_pin=save(out/"ALL_ACTUAL_LAWS.json",{"rows":rows,"source_entries":evidence})
 minimum=min(rows,key=lambda r:F(r["squared_condition_difference_exact"]))
 result={"schema":"ndu.c0.actual-saved-law.global-monotonicity.v1",
  "passed":all(r["strict_global_monotonicity_passed"] for r in rows),
  "source_archive":{"path":str(ARCHIVE),**ARCHIVE_PIN},
  "prior_independent_readback":{"path":str(READBACK),**READBACK_PIN},
  "original_source_manifest_sha256":SOURCE_SHA,
  "actual_scalar_records":len(rows),"paired_scalar_entries":len(evidence),
  "distinct_normalized_laws_and_h":len({r["law_identity"] for r in rows}),
  "distinct_fixed_operators":len({r["fixed_operator_identity"] for r in rows}),
  "raw_weight_totals_not_exactly_one":sum(not r["raw_weights_were_exactly_unit_mass"] for r in rows),
  "minimum_squared_condition_difference_exact":minimum["squared_condition_difference_exact"],
  "minimum_difference_float_for_display_only":float(F(minimum["squared_condition_difference_exact"])),
  "minimum_conditioning_digest":minimum["conditioning_digest"],"minimum_law_identity":minimum["law_identity"],
  "maximum_sup_norm_Lipschitz_upper_exact":str(max(F(r["sup_norm_Lipschitz_upper_exact"]) for r in rows)),
  "all_actual_laws":{"path":str(out/"ALL_ACTUAL_LAWS.json"),**all_rows_pin},
  "reference_semantics":"Exactly normalized positive raw binary64 weights and exact binary64 increment/coefficient words, regarded as real operands",
  "comparison_requires_same_law_coefficients_h_and_increments":True,
  "native_F64_computation_globally_interval_validated":False,
  "existing_native_box_or_profile_changed":False,
  "global_concavity_or_optimal_policy_proved":False,
  "new_native_model_codec_optimizer_encoder_FD_DP_calls":0,"N7_private_target_reads":0,
  "original_private_target_source_reads":0,"live_class_restoration":False,
  "archive_integrity_IO_includes_hashing_original_closed_archive":True}
 assert pin(ARCHIVE)==ARCHIVE_PIN
 result_pin=save(out/"RESULT.json",result)
 print(json.dumps({"result":result,"result_pin":result_pin},sort_keys=True),flush=True)
 if not result["passed"]:raise SystemExit("Exact global condition failed; all rows retained, no adaptation")
if __name__=="__main__":
 assert len(sys.argv)==2
 run(sys.argv[1])
