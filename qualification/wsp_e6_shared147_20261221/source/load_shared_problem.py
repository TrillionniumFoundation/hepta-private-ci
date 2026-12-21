"""Load completed common results. No compiler or model forward is called."""
import base64,gzip,hashlib,json,struct,zipfile
from fractions import Fraction as F
from io import BytesIO
import shared_rows
import shared_q147_codec as rational_codec
COMMON_KEY="wsp601614-q147-same939b-common-20261220-v1"
COMMON_PROTOCOL_SHA="aec32c81a007527c84c1f239de873da597aa5032d743207ecadbbfca3aaa0cab"
ROLES={"old_H49":"SHARED_H_OLD.f64le","fresh_H49":"SHARED_H_NEW.f64le",
 "fresh_gids":"SHARED_NEW_GROUP_IDS.i32le","identities":"SHARED_ROW_IDENTITIES.i32le",
 "rhs":"SHARED_RHS.f64le","fixed_words":"SHARED_PARAMETERS.f64le"}
def need(ok,message):
 if not ok:raise ValueError(message)
def pin(raw):return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def frac(x):return F.from_float(float(x))
def dot(a,b):
 need(len(a)==len(b),"complete exact dot")
 return sum((x*y for x,y in zip(a,b)),F(0))
def checked_json(item):
 raw=base64.b64decode(item["base64"],validate=True)
 need(pin(raw)=={k:item[k] for k in ("bytes","sha256")},"complete upstream raw JSON")
 return json.loads(raw)
def head(np,model):
 n=model["network"]
 need(len(n["w2"])==len(n["b2"])==4 and all(len(x)==48 for x in n["w2"]),"original4x49 head")
 a=np.asarray([row+[bias] for row,bias in zip(n["w2"],n["b2"])],dtype="<f8").reshape(196)
 need(np.isfinite(a).all(),"finite original head");return a

def add(count,name,amount=1):
 count[name]=count.get(name,0)+amount

def load_problem(np,data,protocol,count,budget):
 """Decode one admitted common problem, never compile or select it again."""
 budget("shared_problem_admission",0)
 need(set(data)==set(rational_codec.SHARED_NAMES),"complete eight shared inputs")
 need(count.get("shared_problem_load_started",0)==0,"single shared-problem load")
 add(count,"shared_problem_load_started")
 common_protocol=checked_json(protocol["admitted_common_protocol"])
 need(protocol["admitted_common_protocol"]["sha256"]==COMMON_PROTOCOL_SHA,
      "same frozen upstream common protocol")
 upstream=checked_json(protocol["admitted_common_result"])
 need(common_protocol["scientific_key"]==COMMON_KEY and upstream["key"]==COMMON_KEY
      and upstream["scientific_completed"] is True and upstream["exit_code"]==0
      and upstream["status"]=="COMMON_PROBLEM_AND_LOSSLESS_CODEC_VERIFIED"
      and upstream["input_source_pins_unchanged"] is True,
      "complete successful common result required; file presence is insufficient")
 required={"common_compile_started":1,"common_compile_completed":1,
   "old_comparison_rows_compiled":19959,"new_comparison_rows_bound":10322,
   "fixed_belief_trust_checks":16404,"old_exact_constant_comparisons":11094,
   "new_exact_constant_comparisons":6022,"coefficient_codec_roundtrip_rows":13165,
   "rational_codec_values_roundtripped":38483}
 need(all(upstream["counts"].get(k)==v for k,v in required.items()),
      "all completed common predicates and codecs")
 for name in ("training_calls_started","training_updates","solver_calls","Actor_calls",
              "body_H_recomputations","belief_clip_sigmoid_calls","DP_calls",
              "new_labels","witness_selection_calls","candidate_checkpoints_created"):
  need(upstream["counts"].get(name)==0,"upstream zero forbidden work "+name)
 report=upstream["common_report"]
 expected=protocol["shared_decoder_expected"]
 need(expected["dense_A_sha256"]==report["A"]["sha256"]
      and expected["dense_rhs_sha256"]==report["rhs"]["sha256"]
      and expected["identities_canonical_sha256"]==report["identities_sha256"],
      "decoder commitments bound to actual common result")
 for role in ("q0","lower","upper"):
  need(expected["fixed_components"][role]=={k:report[role][k] for k in ("bytes","sha256")},
       "same common initial/bound words "+role)
 budget("before_shared_integer_decoder",0)
 decoded=shared_rows.decode_shared_rows({k:data[v] for k,v in ROLES.items()},expected,target="source")
 add(count,"shared_integer_decoder_calls")
 add(count,"shared_integer_decoder_rows",13165)
 add(count,"shared_integer_coefficient_word_checks",13165*147)
 add(count,"shared_integer_H_word_checks",(8202+4448)*49)
 budget("after_shared_integer_decoder",13165)
 names={"EXACT_VALUES.rationals","CONTRACT.json","OLD_GROUP_CHOICES.json",
        "COMMON_COMPILE_RESULT.json","NEW_WITNESSES_BEFORE_LP.private.json.gz",
        "NEW_FIXED_TARGET.private.json","OLD_SELECTED_TARGET.json"}
 with zipfile.ZipFile(BytesIO(data["SHARED_EXACT_CONTRACT.zip"])) as archive:
  infos=archive.infolist()
  need(len(infos)==len(names) and set(archive.namelist())==names,
       "complete fixed seven-member contract archive")
  need(sum(x.file_size for x in infos)<=64<<20 and all(not x.is_dir() for x in infos),
       "bounded contract expansion")
  members={x.filename:archive.read(x.filename) for x in infos}
 meta=json.loads(members["CONTRACT.json"])
 need(json.loads(members["COMMON_COMPILE_RESULT.json"])==report,
      "full retained common report equals independently pinned actual result")
 need(meta["schema"]=="hepta.q147.compiled-exact-contract.v1"
      and meta["old_source_pins"]==common_protocol["data_inputs"]
      and meta["source_files"]==common_protocol["source_files"]
      and meta["matrix_A_sha256"]==expected["dense_A_sha256"]
      and meta["matrix_rhs_sha256"]==expected["dense_rhs_sha256"]
      and meta["caller_must_pin_completed_compilation_result_before_reuse"] is True,
      "same upstream inputs, implementation and compiled contract")
 original={x["name"]:x for x in common_protocol["data_inputs"]}
 for name in ("NEW_WITNESSES_BEFORE_LP.private.json.gz","NEW_FIXED_TARGET.private.json",
              "OLD_SELECTED_TARGET.json"):
  need(pin(members[name])=={k:original[name][k] for k in ("bytes","sha256")},
       "full original target/witness bytes "+name)
 need(pin(data["SHARED_R3_MODEL.json.gz"])==
      {k:original["R3_MODEL.json.gz"][k] for k in ("bytes","sha256")},
      "original R3 checkpoint, not the historical edited candidate")
 ranges={"active_original_rhs":[0,13165],"old_constant_original_rhs":[13165,24259],
         "new_constant_differences":[24259,30281],"fixed_B_d":[30281,38483]}
 need(meta["rational_ranges"]==ranges and meta["identity_rows"]==13165
      and meta["identity_columns"]==["origin","original_row_id","group_index","witness","competitor"],
      "all 38483 rational roles and original row identities")
 budget("before_original_rational_decode",0)
 values=rational_codec.rationals_decode(members["EXACT_VALUES.rationals"])
 need(len(values)==38483,"all original rationals without truncation")
 add(count,"original_rational_values_decoded",len(values))
 ids=list(struct.iter_unpack("<5i",decoded["identities_words"]))
 old_ids=meta["old_constant_row_indices"];new_meta=meta["new_constant_rows"]
 need(len(old_ids)==11094 and old_ids==sorted(set(old_ids))
      and all(type(i) is int and 0<=i<19959 for i in old_ids),"old constant identities")
 new_ids=[x["row_index"] for x in new_meta]
 need(len(new_meta)==6022 and new_ids==sorted(set(new_ids))
      and all(type(i) is int and 0<=i<10322 for i in new_ids)
      and all(type(x["strict_positive"]) is bool for x in new_meta),"new constant/tie identities")
 old_active=[row[1] for row in ids if row[0]==0]
 new_active=[row[1] for row in ids if row[0]==1]
 need(len(old_active)==8865 and len(new_active)==4300
      and not set(old_active).intersection(old_ids)
      and not set(new_active).intersection(new_ids)
      and set(old_active).union(old_ids)==set(range(19959))
      and set(new_active).union(new_ids)==set(range(10322)),
      "all original active/constant rows retained exactly once")
 old_min=new_min=trust_min=None
 for i,rhs in enumerate(values[13165:24259]):
  if i%128==0:budget("recheck_saved_old_constant_predicates",i)
  need(rhs+F(1,1<<36)<=0,"original zero-Q constant retains its strict reserve")
  old_min=-rhs if old_min is None else min(old_min,-rhs)
  add(count,"saved_old_constant_predicates_checked")
 for i,(value,item) in enumerate(zip(values[24259:30281],new_meta)):
  if i%128==0:budget("recheck_saved_new_constant_predicates",i)
  need(value>0 if item["strict_positive"] else value>=0,
       "original fresh constant and first-legal tie predicate")
  new_min=value if new_min is None else min(new_min,value)
  add(count,"saved_new_constant_predicates_checked")
 for i,d in enumerate(values[30281:38483]):
  if i%128==0:budget("recheck_saved_fixed_B_trust_predicates",i)
  for slack in (1-d,1+d):
   need(slack>=0,"both original fixed-B trust predicates")
   trust_min=slack if trust_min is None else min(trust_min,slack)
   add(count,"saved_fixed_B_trust_predicates_checked")
 need(str(trust_min)==report["minimum_fixed_B_trust_slack_exact"],
      "same exact fixed-B trust minimum, with no repeated H dot")
 old_choices=json.loads(members["OLD_GROUP_CHOICES.json"])
 need(len(old_choices)==8202 and all(set(x)=={"group","members","safe","witness","legal"}
                                    for x in old_choices),"all inherited safe-action choices")
 model=json.loads(gzip.decompress(data["SHARED_R3_MODEL.json.gz"]))
 old_target=json.loads(members["OLD_SELECTED_TARGET.json"])
 need(old_target["R3_checkpoint_sha256"]==pin(data["SHARED_R3_MODEL.json.gz"])["sha256"],
      "original selected-target checkpoint binding")
 arrays={}
 fields=(("A","A_words",(13165,147)),("rhs","rhs_words",(13165,)),
         ("q0","v_words",(147,)),("lower","lower_words",(147,)),
         ("upper","upper_words",(147,)),("parent_words","parent196_words",(196,)))
 for name,raw_name,shape in fields:
  raw=decoded[raw_name]
  array=np.frombuffer(raw,dtype="<f8").reshape(shape).copy()
  need(array.tobytes()==raw and array.dtype.str=="<f8" and array.flags.c_contiguous,
       "unchanged actual array words "+name)
  arrays[name]=array
 theta0=head(np,model)
 need(theta0.tobytes()==decoded["v_words"]+decoded["fixed_B49_words"],
      "all196 actual R3 head words equal compiled fixed source words")
 add(count,"original_R3_head_word_checks",196)
 parent=list(map(frac,arrays["parent_words"]))
 delta=list(map(F,meta["delta_exact"]))
 inner_lo=list(map(F,meta["inner_lower_exact"]))
 inner_hi=list(map(F,meta["inner_upper_exact"]))
 half=F(meta["outer_box_halfside_exact"])
 need(len(delta)==len(inner_lo)==len(inner_hi)==147
      and half>0 and meta["head_radius_squared_exact"]=="16"
      and str(half)==report["outer_box_halfside_exact"],"original exact stored parameter domain")
 need(meta["parameter_layout_f64_words"]=={"q0":[0,147],"lower":[147,294],
      "upper":[294,441],"B49":[441,490],"parent196":[490,686]},"all686 fixed word roles")
 for j in range(147):
  need(delta[j]>=0 and inner_lo[j]<=frac(arrays["lower"][j])
       <=frac(arrays["q0"][j])<=frac(arrays["upper"][j])<=inner_hi[j],
       "same directed inner box with original R3 initializer; no projection")
  add(count,"saved_parameter_domain_order_checks")
 need(report["R3_inside_same_directed_inner_box"] is True,
      "upstream R3 initialization gate; no alternative initial point")
 gids=list(struct.unpack("<4448i",data["SHARED_NEW_GROUP_IDS.i32le"]))
 fixed_gate={"old_constants":11094,"new_constants":6022,"fixed_B_trust":16404,
   "original_rational_values":38483,"all_saved_scalar_predicates_passed":True,
   "new_H_dot_products":0,"new_B_dot_products":0,
   "new_log_exp_tanh_or_bound_derivations":0,
   "old_constant_minimum_original_slack_exact":str(old_min),
   "new_constant_minimum_original_slack_exact":str(new_min),
   "minimum_fixed_B_trust_slack_exact":str(trust_min),
   "constant_and_trust_inheritance_requires_all_non_Q_fields_unchanged":True}
 add(count,"shared_problem_load_completed")
 return dict(arrays,identities=ids,report=report,decoder_report=decoded["metadata"],
   model=model,theta0=theta0,parent_exact=parent,delta_exact=delta,
   inner_lower_exact=inner_lo,inner_upper_exact=inner_hi,halfside=half,
   original_active_rhs=values[:13165],fixed_gate_report=fixed_gate,
   old_constant_min=old_min,new_constant_min=new_min,
   old_constant_ids=old_ids,new_constant_ids=new_ids,
   old_H_words=data["SHARED_H_OLD.f64le"],new_H_words=data["SHARED_H_NEW.f64le"],
   new_gid_offsets={gid:392*i for i,gid in enumerate(gids)},
   fixed_B_trust_already_verified=True)
