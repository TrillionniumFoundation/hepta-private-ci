"""Verify transferred source ACT capture and its complete ACT effective matrix."""
import hashlib,io,json,pathlib,sys
import numpy as np
cfg=json.loads(sys.argv[1]);root=pathlib.Path(cfg["directory"])
H=lambda b:hashlib.sha256(b).hexdigest()
def save(name,raw):
 p=root/name
 if p.exists():
  if p.read_bytes()!=raw:raise RuntimeError("EXISTING_OUTPUT_CHANGED")
 else:
  with p.open("xb") as f:f.write(raw)
  p.chmod(0o600)
parts=[]
for item in cfg["transport"]["chunks"]:
 raw=(root/"transfer_chunks"/("chunk-%02d.bin"%item["index"])).read_bytes()
 assert len(raw)==item["bytes"] and H(raw)==item["sha256"]
 parts.append(raw)
payload=b"".join(parts)
assert len(payload)==cfg["transport"]["bytes"] and H(payload)==cfg["transport"]["sha256"]
receipt=json.loads(cfg["result_text"])
assert H(cfg["result_text"].encode())=="173d7b63b5f72a1401cd1d1d3954f73202468c27c6e6687991c4232e8b8e0203"
assert receipt["accepted_capture"] and receipt["model_forward_count"]==receipt["attempted_model_forwards"]==4
assert H(payload)==receipt["snapshot_sha256"]
with np.load(io.BytesIO(payload),allow_pickle=False) as z:
 assert set(z.files)==set(receipt["arrays"]) and len(z.files)==33
 arrays={k:np.array(z[k],copy=True) for k in z.files}
for name,a in arrays.items():
 pin=receipt["arrays"][name]
 assert list(a.shape)==pin["shape"] and str(a.dtype)==pin["dtype"] and H(a.tobytes())==pin["raw_c_order_sha256"]
 assert np.isfinite(a).all()
audit=json.loads(cfg["factor_audit_text"])
for name,pin in audit["tensors"].items():
 assert H(arrays["source_factor__"+name].tobytes())==pin["payload_sha256"]
 assert H(arrays["parent_factor__"+name].tobytes())==pin["complete_parent_payload_sha256"]
assert np.all(arrays["parent_factor__model.act_head.2.B"]==0)
A=arrays["source_factor__model.act_head.2.A"];B=arrays["source_factor__model.act_head.2.B"]
assert A.dtype==B.dtype==np.float32 and A.shape==(1,64) and B.shape==(2,1) and np.count_nonzero(B)==2
P=arrays["act_final_base_weight"].copy();M=P.copy();M[:,:64]+=B@A
ref=json.loads(cfg["norm_reference_text"])
assert H(P.tobytes())==ref["arrays"]["parent_act_head_2"]["sha256"]
assert H(M.tobytes())==ref["arrays"]["source_act_head_2"]["sha256"]
def integers(a):
 result=[]
 for word in a.astype("<f4",copy=False).reshape(-1).view("<u4"):
  w=int(word);e=(w>>23)&255;f=w&0x7fffff
  assert e!=255
  x=f if e==0 else ((1<<23)|f)<<(e-1)
  result.append(-x if w>>31 else x)
 return result
p=integers(P);m=integers(M)
q=sum(x*x for x in p);n=sum((x-y)**2 for x,y in zip(m,p))
prior=ref["exact_squared_norms"]["act_head.2"]
assert q==int(prior["denominator_scaled_2p298"]) and n==int(prior["numerator_scaled_2p298"])
allq=sum(int(v["denominator_scaled_2p298"]) for v in ref["exact_squared_norms"].values())
alln=sum(int(v["numerator_scaled_2p298"]) for v in ref["exact_squared_norms"].values())
report={"schema":"wsp.r22.source_ACT_actual_capture_verification.v1",
 "snapshot_sha256":H(payload),"snapshot_bytes":len(payload),"arrays_exact_verified":len(arrays),
 "source_all_six_factor_payloads_match_original_adapter":True,
 "parent_all_six_factor_payloads_match_prior_actual_parent_capture":True,
 "source_ACT_B_nonzero_count":int(np.count_nonzero(B)),
 "parent_ACT_B_zero":True,"parent_full_ACT_matrix_sha256":H(P.tobytes()),
 "source_full_ACT_matrix_sha256":H(M.tobytes()),
 "old_Torch_capture_source_ACT_matrix_exact_bytes_matched":True,
 "current_ACT_squared_difference_integer_2p298":str(n),"current_parent_ACT_squared_norm_integer_2p298":str(q),
 "exact_ACT_profile_pass":bool(40000*n<=q),
 "ACT_relative_norm_display":float(np.sqrt(float(n)/float(q))),
 "whole_profile_recheck":{"other_two_layers":"Previously captured full matrices under same source/parent/base identities; not recaptured in this verification",
 "all_three_per_layer_pass":all(40000*int(v["numerator_scaled_2p298"])<=int(v["denominator_scaled_2p298"]) for v in ref["exact_squared_norms"].values()),
 "exact_global_pass":bool(160000*alln<=allq),
 "global_relative_norm_display":float(np.sqrt(float(alln)/float(allq))),
 "old_full_norm_result_sha256":ref["source_sha256"]},
 "new_encoder_model_forward_count":0,"optimizer_steps":0,
 "candidate_or_production_edit":False,"numpy":np.__version__}
save("source_act_snapshot_4.npz",payload)
save("ACTUAL_RESULT.json",cfg["result_text"].encode())
save("source_ACT_merged.f32",M.tobytes());save("parent_ACT_merged.f32",P.tobytes())
save("VERIFICATION.json",(json.dumps(report,sort_keys=True,indent=2)+"\n").encode())
print(json.dumps(report,sort_keys=True))
