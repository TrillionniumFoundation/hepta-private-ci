"""Cached real-operator bounds only; no model module, training or optimization."""
import argparse,hashlib,io,json,math,struct,time
from fractions import Fraction
from pathlib import Path
import numpy as np
PINS={"snapshot":"5488195934446041204128ac980b75dbe1a17e8a3133065b531cfc71674c9331","source":"94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0","parent":"52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73","budget":"dad27765159a3cf52d84ccb9f84bd5058302124bd1dd24bfa891d4db3ca93d55"}
def sha(b):return hashlib.sha256(b).hexdigest()
def pinned(p,d):
 b=p.read_bytes()
 if sha(b)!=d:raise ValueError("Input identity: "+p.name)
 return b
def tensors(b):
 n=struct.unpack("<Q",b[:8])[0];out={}
 for k,m in json.loads(b[8:8+n]).items():
  if k=="__metadata__":continue
  lo,hi=m["data_offsets"]
  if m["dtype"]!="F32" or not 0<=lo<=hi<=len(b)-8-n:raise ValueError("Layout")
  out[k]=np.frombuffer(b,"<f4",(hi-lo)//4,8+n+lo).reshape(m["shape"]).copy()
  if not np.isfinite(out[k]).all():raise ValueError("Nonfinite")
 return out
def norm(a):return float(np.linalg.norm(a))
def gelu(a):return np.vectorize(lambda v:.5*v*(1+math.erf(v/math.sqrt(2))),otypes=[float])(a)
def analyze(private,budget_path):
 start=time.monotonic();raw=pinned(private/"training_snapshot_4.npz",PINS["snapshot"])
 pinned(private/"source_adapter.safetensors",PINS["source"])
 parent=tensors(pinned(private/"parent_adapter.safetensors",PINS["parent"]))
 budget=json.loads(pinned(budget_path,PINS["budget"]))
 with np.load(io.BytesIO(raw),allow_pickle=False)as f:a={k:f[k].copy()for k in f.files}
 shapes={"post_ln_z":(4,7,768),"parent_hidden":(4,7,768),"source_hidden_first4":(4,7,4),"base_first4_weight":(4,768),"base_first4_bias":(4,),"base_output_weight":(1,768),"base_output_bias":(1,),"source_logits":(4,7)}
 for k,s in shapes.items():
  if a[k].shape!=s or a[k].dtype!=np.float32 or not np.isfinite(a[k]).all():raise ValueError("Snapshot "+k)
 x=a["post_ln_z"].astype(float);b1=a["base_first4_bias"].astype(float);base1=a["base_first4_weight"].astype(float)
 B1=parent["model.scorer.1.B"].astype(float);A1=parent["model.scorer.1.A"].astype(float)
 if B1.shape!=(4,2)or A1.shape!=(2,768):raise ValueError("First-layer shape")
 Pbar=base1+B1@A1;B3=parent["model.scorer.3.B"];A3=parent["model.scorer.3.A"]
 if B3.shape!=(1,1)or A3.shape!=(1,768):raise ValueError("Output shape")
 p32=np.asarray(a["base_output_weight"]+B3@A3,dtype="<f4");output_hash=sha(p32.tobytes())
 if output_hash!=budget["capture"]["arrays"]["parent_scorer_3"]["sha256"]:raise ValueError("Actual parent output")
 if sha(a["base_output_weight"].tobytes())!=budget["capture"]["arrays"]["base_output"]["sha256"]:raise ValueError("Base output")
 p=p32.ravel().astype(float);ex=budget["capture"]["exact_squared_norms"]
 den={k:int(v["denominator_scaled_2p298"])for k,v in ex.items()};num={k:int(v["numerator_scaled_2p298"])for k,v in ex.items()}
 S2=1<<298
 remaining=Fraction(sum(den.values()),160000)
 if remaining<0:return {"schema":"hepta.wsp.profile-reachability.result.v1","feasible_global_outer_relaxation":False,"reason":"Fixed-layer/global necessary constraint failed"}
 r1sq=min(Fraction(den["scorer.1"],40000),remaining)/S2;r3sq=min(Fraction(den["scorer.3"],40000),remaining)/S2
 r1,r3=math.sqrt(float(r1sq)),math.sqrt(float(r3sq))
 u,eta=2.0**-24,2.0**-149;gamma2=2*u/(1-2*u);C=norm(np.abs(B1)@np.abs(A1));nroot=math.sqrt(3072)
 padding=u*norm(base1)+(u+(1+u)*gamma2)*C+(1+u)*3*nroot*eta+.5*nroot*eta
 r=r1+padding;L,M=1.25,1.;pre=x@Pbar.T+b1;first4=gelu(pre)
 h=a["parent_hidden"].astype(float);residual=first4-h[:,:,:4];h[:,:,:4]=first4
 q=norm(p[:4]);winners=a["source_logits"].argmax(axis=1)
 names=("output_only_reference","hidden_only_reference","joint_triangle","joint_shared")
 totals={k:{"positive_all_winner_slacks":0,"positive_pair_slacks":0}for k in names};rows=[];ratios=[]
 for i in range(4):
  center=np.zeros((7,7));bounds={k:np.zeros((7,7))for k in names};tt=[];ts=[];cross=[]
  for j in range(7):
   for k in range(j+1,7):
    dx=x[i,j]-x[i,k];dh=h[i,j]-h[i,k];ajak=Pbar@dx
    tri=L*r*(norm(x[i,j])+norm(x[i,k]))
    shared=r*(L*norm(dx)+M*float(np.abs(ajak).max())*min(norm(x[i,j]),norm(x[i,k])))
    tight=min(tri,shared);out=r3*norm(dh);val=float(p@dh)
    values=(out,q*tight,out+(q+r3)*tri,out+(q+r3)*tight)
    center[j,k]=val;center[k,j]=-val
    for name,v in zip(names,values,strict=True):bounds[name][j,k]=bounds[name][k,j]=v
    tt.append(tri);ts.append(tight);cross.append(r3*tight)
    if tri>0:ratios.append(tight/tri)
  w=int(winners[i]);other=[k for k in range(7)if k!=w];detail={}
  for name in names:
   slack=center[w,other]-bounds[name][w,other];positive=bool(np.all(slack>0))
   pc=sum(abs(center[j,k])>bounds[name][j,k]for j in range(7)for k in range(j+1,7))
   totals[name]["positive_all_winner_slacks"]+=int(positive);totals[name]["positive_pair_slacks"]+=int(pc)
   detail[name]={"all_six_winner_slacks_positive_numeric_only":positive,"minimum_winner_margin_slack":float(slack.min()),"nonpositive_challenger_slacks":int(np.count_nonzero(slack<=0)),"positive_pair_slacks":int(pc),"max_pair_halfwidth":float(bounds[name].max())}
  rows.append({"training_snapshot_ordinal":i+1,"saved_winner_index":w,"minimum_center_margin_for_saved_winner":float(center[w,other].min()),"max_triangle_hidden_bound":max(tt),"max_shared_hidden_bound":max(ts),"max_retained_cross_term":max(cross),"floating_diagnostics":detail})
 return {
 "schema":"hepta.wsp.profile-reachability.result.v1",
 "protocol_sha256":sha((Path(__file__).parent/"PROTOCOL_ACT_RELAXED.json").read_bytes()),"code_sha256":sha(Path(__file__).read_bytes()),"pins":PINS,
 "scope":"ACT norm consumption relaxed to zero; raw PRICE on four already-used training states, floating real-operator diagnostic, not an ACT or FP32 certificate.",
 "feasible_global_outer_relaxation":True,"global_remaining_scaled":{"numerator":str(remaining.numerator),"denominator":str(remaining.denominator)},
 "parent_exact_squared_norms":ex,"ACT_family":"ACT_may_return_to_parent","fixed_ACT_consumption_scaled":"0","ACT_outputs_evaluated":False,
 "radii":{"hidden_layer_only":math.sqrt(float(Fraction(den["scorer.1"],40000*S2))),"output_layer_only":math.sqrt(float(Fraction(den["scorer.3"],40000*S2))),"global_marginal":math.sqrt(float(remaining/S2)),"r1":r1,"r3":r3,"parent_w1_center_padding":padding,"effective_outer_r1":r,
 "r1_squared_exact":{"numerator":str(r1sq.numerator),"denominator":str(r1sq.denominator)},"r3_squared_exact":{"numerator":str(r3sq.numerator),"denominator":str(r3sq.denominator)}},
 "reference":{"output_parent_actual_capture_hash_match":True,"output_parent_sha256":output_hash,"parent_first4_merged_words_available":False,"parent_first4_bit_identity_claimed":False,"parent_first4_reference":"real algebraic base+Bparent*Aparent evaluated in binary64","parent_w1_padding_requires":"RN-even finite 2-term FP32 matmul and add, no overflow, gradual underflow, FTZ/DAZ off; numerical evaluation not outward rounded","other_764_channels":"fixed cached F32 constants","output_first4_norm":q,"parent_first4_analytic_vs_cached_max_abs":float(np.abs(residual).max()),"observed_residual_used_as_uniform_error_bound":False},
 "all_84_pairs":True,"rows":rows,"totals":totals,"shared_over_triangle_ratio":{"minimum":min(ratios),"maximum":max(ratios)},
 "exact_theorem_separate_from_floating_result":True,"numerical_outward_rounding":False,"certified_actual_fp32_stability_count":None,"certified_exact_family_numeric_stability_count":None,
 "output_only_control_is_same_reference_not_prior_source_H_certificate":True,"source_winner_from_saved_cache":True,"all_samples_were_training":True,"label_or_accuracy_or_ndu_evaluated":False,
 "candidate_created":False,"optimization_run":False,"network_calls":0,"encoder_or_layernorm_replayed":False,"model_module_called":False,"analytic_gelu_coordinates":112,
 "numpy":np.__version__,"seconds":time.monotonic()-start,
 "interpretation":"Nonpositive outer-bound slacks do not establish a feasible shared rank-2 edit or improved behavior."}
if __name__=="__main__":
 ap=argparse.ArgumentParser();ap.add_argument("private",type=Path);ap.add_argument("budget_result",type=Path);ap.add_argument("output",type=Path);args=ap.parse_args()
 if args.output.exists():raise FileExistsError("Create-only result")
 result=analyze(args.private,args.budget_result)
 with args.output.open("x")as f:json.dump(result,f,sort_keys=True,indent=2,allow_nan=False);f.write("\n")
 print(json.dumps({"complete":True,"result_sha256":sha(args.output.read_bytes()),"totals":result.get("totals"),"seconds":result.get("seconds")}))
