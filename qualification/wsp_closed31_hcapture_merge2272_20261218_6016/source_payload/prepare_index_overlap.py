"""Read-only index/label audit before any new31 Actor capture; no model import."""
from pathlib import Path
import gzip,hashlib,io,json,os,resource,time
os.environ["OPENBLAS_NUM_THREADS"]="1"
os.environ["OMP_NUM_THREADS"]="1"
import numpy as np
START=time.monotonic();CPU=time.process_time()
ROOT=Path(__file__).resolve().parent
WORK=ROOT.parents[1]
OLD=WORK/"research_tmp/fresh128_closed854_hcapture_20261218_v1"
V3=WORK/"research_tmp/closed3_forced_wait_viability_20261218_v3/verified_originals/v3"
LEDGER=[]
def sha(b):return hashlib.sha256(b).hexdigest()
def canonical(x):return json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
def read(path,n,h):
    b=path.read_bytes();assert (len(b),sha(b))==(n,h),(path,len(b),sha(b))
    LEDGER.append({"path":str(path),"bytes":n,"sha256":h});return b
def obj(path,n,h):return json.loads(read(path,n,h))
selector=obj(OLD/"imported_selector/SELECTOR_FROZEN.json",206669,"9f628be4be25ebc2f578f7935942639d131e6b91c16077fc05b6c35921b8ad82")
cap=obj(OLD/"critical_originals/output/RESULT.json",2429,"18c201c9e023a4cc2fcb6dd1fc8a8b273dde027ec010053646026e1bee83dcbe")
proposal=obj(V3/"output/ALL_PROPOSALS_FROZEN.json",6069,"043875ea5b773b54cc317d66dfa03c9be5bcfc6154acbdc41b989de55c6e6f05")
result=obj(V3/"output/RESULT.json",5691,"b49cf454845704bed9d101f6df074a6d49a3db91f7f2e431933de9522a4406f3")
protocol=obj(V3/"source_payload/PROTOCOL_FROZEN.json",17228,"71d1565c5d619537abf899183c957b2e2622382508e27417c61565c9f27f8d69")
cp=cap["combined2241_inputs"]
raw=read(OLD/"critical_originals/output"/cp["path"],cp["bytes"],cp["sha256"])
with np.load(io.BytesIO(raw),allow_pickle=False) as z:old={k:z[k] for k in z.files}
specs={"hidden49":((2241,49),"<f8"),"BP4_q":((2241,6),"<f8"),"masks":((2241,6),"|b1"),
"desired_actions":((2241,),"|u1"),"world_indices":((2241,),"<i4"),"local_states":((2241,),"<i4"),
"global_ids":((2241,),"<i8"),"domain":((2241,),"|u1"),"reference_head":((4,49),"<f8"),
"old1387_target_position":((),"<i8")}
assert set(old)==set(specs)
assert all(old[k].shape==shape and old[k].dtype==np.dtype(dt) for k,(shape,dt) in specs.items())
assert old["domain"].tolist()==[0]*1387+[1]*854
keys=[tuple(map(int,x)) for x in zip(old["domain"],old["world_indices"],old["local_states"])]
assert len(set(keys))==2241
refs=[];offsets={};offset=0
for i in range(1387):
 refs.append({"domain":"design161","world_index":int(old["world_indices"][i]),"state":int(old["local_states"][i]),"global_state":int(old["global_ids"][i])})
for wi,w in enumerate(selector["worlds"]):
 assert w["world"]==selector["world_order"][wi];offsets[w["world"]]=offset
 for row in w["required_rows"]:
  i=len(refs);s=row["state"]
  assert keys[i]==(1,wi,s) and int(old["global_ids"][i])==offset+s
  assert int(old["desired_actions"][i])==row["action"]
  assert sum(1<<a for a,b in enumerate(old["masks"][i]) if b)==row["legal_mask"]
  refs.append({"domain":"fresh128","world":w["world"],"world_index":wi,"state":s,"global_state":offset+s,"source_policy":w["source_policy"]})
 offset+=w["states"]
assert offset==56392 and len(refs)==2241
reconstructed=canonical({"domain_codes":{"0":"design161","1":"fresh128"},"rows":refs})+b"\n"
assert (len(reconstructed),sha(reconstructed))==(193728,"3de2167b2c9d166da9cca6f7e2522d4686810ee4a45632eba89a1f03bee61213")
assert proposal["records"]==result["records"] and result["status"]=="COMPLETE_FORCED_WAIT_BOOLEAN_DIAGNOSTIC"
assert [r["world"] for r in proposal["records"]]==["iid_43","iid_49","ood_51"]
worlds=[];new_keys=[];replacement_positions=[]
for rec in proposal["records"]:
 tag=rec["world"];wi=selector["world_order"].index(tag);item=selector["worlds"][wi]
 ids=rec["union_closure"];assert rec["root_viable"] and rec["root_forced_action"]==1
 assert item["source_policy"]=="SQ" and item["root"]==0
 assert item["union_closure"]==item["separate_fixed_law_closures"]["independent"]==item["separate_fixed_law_closures"]["learned"]==[0]
 assert item["required_rows"]==[{"state":0,"action":5,"tick":0,"legal_mask":55}]
 original_rows=[i for i,k in enumerate(keys) if k[:2]==(1,wi)]
 assert len(original_rows)==1 and keys[original_rows[0]]==(1,wi,0)
 pos=original_rows[0];replacement_positions.append(pos)
 assert old["desired_actions"][pos]==5 and old["masks"][pos,1] and old["masks"][pos,5]
 assert rec["existing_qualified_H_states"]==[0]
 assert ids==sorted(set(ids))==sorted(set(rec["separate_fixed_law_closures"]["independent"])|set(rec["separate_fixed_law_closures"]["learned"]))
 assert [r["state"] for r in rec["required_H_rows"]]==[s for s in ids if s!=0]
 pol=rec["policy_file"];policy=read(V3/"output"/pol["path"],pol["bytes"],pol["sha256"])
 wit=rec["Boolean_witness_file"];witness=json.loads(gzip.decompress(read(V3/"output"/wit["path"],wit["bytes"],wit["sha256"])))
 assert len(policy)==item["states"] and policy[0]==1
 for k in ("world","root_forced_action","root_viable","existing_qualified_H_states","required_H_rows","union_closure","separate_fixed_law_closures","policy_file"):
  assert witness[k]==rec[k],k
 added=[]
 for row in rec["required_H_rows"]:
  s=row["state"];key=(1,wi,s)
  assert key not in keys and key not in new_keys and row["world"]==tag and policy[s]==row["action"]
  assert witness["K_full"][s] and witness["eligible_masks_full"][s]&(1<<policy[s])
  added.append(dict(row,domain=1,world_index=wi,global_state=offsets[tag]+s,combined_row=2241+len(new_keys),source_policy="FORCED_WAIT_V3"))
  new_keys.append(key)
 assert witness["K_full"][0] and witness["eligible_masks_full"][0]&(1<<1)
 worlds.append({"world":tag,"world_index":wi,"split":item["split"],"index_within_split":item["index"],"states":item["states"],
  "original_signature_sha256":item["signature_sha256"],"root":0,"original_required_states":[0],
  "old_combined_root_row":pos,"old_root_target":5,"new_root_target":1,"root_H_reused":True,
  "old_root_H49_word_sha256":sha(old["hidden49"][pos].tobytes()),"old_root_q_word_sha256":sha(old["BP4_q"][pos].tobytes()),
  "new_H_rows":added,"new_union_closure":ids,"new_separate_fixed_law_closures":rec["separate_fixed_law_closures"],
  "original_world_archive":item["world_archive"],"original_INPUTS":item["original_INPUTS"],"original_FULL_FORWARD":item["original_FULL_FORWARD"],
  "proposal_policy":pol,"Boolean_witness":wit,"new_H_count":len(added)})
assert len(new_keys)==31 and len(set(new_keys))==31 and sum(len(w["new_union_closure"]) for w in worlds)==34
labels=old["desired_actions"].copy();labels[replacement_positions]=1
assert np.flatnonzero(labels!=old["desired_actions"]).tolist()==replacement_positions
plan={"schema":"hepta.closed31-capture-merge-plan.v1","old_combined2241":cp,
 "original_row_identity_bytes_reconstruction_verified":True,"original_row_identity_pin":cap["row_identities"],
 "prior_selector_sha256":LEDGER[0]["sha256"],"prior_policy_specification_sha256":selector["concatenated_world_order_uint8_policy_sha256"],
 "proposal_freeze_sha256":"043875ea5b773b54cc317d66dfa03c9be5bcfc6154acbdc41b989de55c6e6f05",
 "proposal_protocol_sha256":proposal["protocol_sha256"],
 "world_order":["iid_43","iid_49","ood_51"],"worlds":worlds,
 "replacement_combined_positions":replacement_positions,"old_rows_reused":2241,"existing_root_H_reused":3,
 "new_H_rows":31,"combined_rows":2272,"old_design_rows":1387,"fresh_rows_after_merge":885,
 "new_selected_closure_rows":34,"old_new_H_overlap":[],"all_original2241_other_fields_immutable":True,
 "old_label_vector_sha256":sha(old["desired_actions"].tobytes()),"replacement_old_prefix_label_sha256":sha(labels.tobytes()),
 "other286_worlds_retained_by_original_policy_reference":True,
 "original2241_infeasibility_theorem_unchanged":True,"shared_weight_solution_claim":False,
 "only_future_actual_Actor_rows":31,"new_H_captured_now":0}
out=ROOT/"INPUTS_AND_MERGE_PLAN_FROZEN.json"
with out.open("xb") as f:f.write(canonical(plan)+b"\n")
report={"status":"COMPLETE_READ_ONLY_OVERLAP_AND_INDEX_AUDIT","plan":{"bytes":out.stat().st_size,"sha256":sha(out.read_bytes()),"path":out.name},
 "input_files":LEDGER,"row_identity_checks":2241,"replacement_rows":replacement_positions,"new_disjoint_rows":31,
 "proposal_policy_word_checks":1222,"new_Actor":0,"new_head":0,"new_H":0,"new_support_traversal":0,
 "new_Boolean_DP":0,"new_value_DP":0,"new_solver":0,"new_worlds":0,"new_entropy":0,"new_policy_selection":0,
 "CPU_seconds":time.process_time()-CPU,"wall_seconds":time.monotonic()-START,"maxrss_KiB":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
with (ROOT/"PREPARATION_OVERLAP_RESULT.json").open("xb") as f:f.write(canonical(report)+b"\n")
print(json.dumps({k:v for k,v in report.items() if k!="input_files"},sort_keys=True))

