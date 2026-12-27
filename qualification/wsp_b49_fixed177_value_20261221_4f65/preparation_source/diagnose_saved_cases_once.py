"""Post-hoc explanation of the fixed four extreme cases, using saved outputs only."""
import gzip,hashlib,json,math,os,resource,struct,sys,time,traceback
from fractions import Fraction as F
from pathlib import Path
ROOT=Path(__file__).resolve().parent;sys.path.insert(0,str(ROOT/"source"))
from value_io import need,checked_file,canonical
from contract import ARMS,LAWS,PAIRS,load_models,load_inputs
from durability import sync_directory
def write_json(path,value):
 raw=canonical(value)+b"\n"
 with path.open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
 sync_directory(path.parent)
def fword(x):
 need(type(x) in (int,float) and math.isfinite(x),"finite stored numeric word")
 y=float(x);need(type(x) is not int or int(y)==x,"exact stored integer lift");return F(y)
def packed(x):return {"exact":str(x),"float_for_display":float(x)}
def score_regions(mask,c,j):
 regions={}
 for action in ([j] if j is not None else [])+[a for a in (4,5) if mask[a]]:
  lo,hi=F(-1),F(1);lc=hc=True;bounds=[]
  if action==j:
   if mask[4]:bounds.append(("lo",-c,True))
   if mask[5]:bounds.append(("hi",c,True))
  elif action==4:
   if j is not None:bounds.append(("hi",-c,False))
   if mask[5]:bounds.append(("hi",F(0),True))
  else:
   if j is not None:bounds.append(("lo",c,False))
   if mask[4]:bounds.append(("lo",F(0),False))
  for side,v,closed in bounds:
   if side=="lo":
    if v>lo:lo,lc=v,closed
    elif v==lo:lc=lc and closed
   else:
    if v<hi:hi,hc=v,closed
    elif v==hi:hc=hc and closed
  regions[action]={"lower":lo,"upper":hi,"lower_closed":lc,"upper_closed":hc,
                   "nonempty_score_relaxation":lo<hi or (lo==hi and lc and hc)}
 return regions
def inside(v,r):
 return (v>r["lower"] or (v==r["lower"] and r["lower_closed"])) and (v<r["upper"] or (v==r["upper"] and r["upper_closed"]))
def main():
 start=time.process_time();wall=time.monotonic();method_path=ROOT/"FOUR_CASE_DIAGNOSTIC_METHOD.json"
 method=json.loads(method_path.read_bytes());need(hashlib.sha256(Path(__file__).read_bytes()).hexdigest()==method["script_sha256"],"frozen script")
 resource.setrlimit(resource.RLIMIT_CPU,(15,16));resource.setrlimit(resource.RLIMIT_AS,(536870912,536870912))
 resource.setrlimit(resource.RLIMIT_FSIZE,(4194304,4194304));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
 os.sched_setaffinity(0,{8});os.setpriority(os.PRIO_PROCESS,0,15)
 out=ROOT/"four_case_diagnostic_v1";out.mkdir(mode=0o700);sync_directory(out.parent);sync_directory(out)
 write_json(out/"CLAIM.json",{"key":method["key"],"method_sha256":hashlib.sha256(method_path.read_bytes()).hexdigest(),"no_automatic_retry":True})
 counts={"complete_model_JSON_parses":0,"world_JSON_parses":0,"saved_forward_rows_decoded":0,
  "saved_H48_rows_decoded":0,"B49_parameter_words_extracted":0,"exact_weight_difference_forms":0,
  "exact_H_weight_difference_products":0,"saved_value_Fraction_decodes":0,"all_legal_action_advantages":0,
  "reference_action_edge_products":0,"selected_future_difference_edge_products":0,
  "saved_row_argmax_recomputations":0,"stored_score_region_checks":0,"Actor_calls":0,"DP_calls":0,
  "new_native_head_calls":0,"new_parameter_candidates":0,"solver_calls":0,"training_steps":0,
  "saved_value_JSON_parses":0,"baseline_zero_advantage_checks":0,"exact_value_difference_decompositions":0}
 reports=[];errors=[];inp=None;input_pins=[];ok=False
 def file(pin):input_pins.append(pin);return checked_file(pin)
 try:
  p=json.loads(file(method["main_protocol"]));parent=json.loads(file(method["main_parent_result"]))
  for source in p["source_pins"].values():file(source)
  need(parent["scientific_completed"] is True and parent["protocol"]==method["main_protocol"],"completed same main run")
  manifest={x["path"]:x for x in parent["files_before_parent_result"]}
  def saved(name):
   m=manifest["worker/"+name];q={"path":str(ROOT/"execution_v1"/m["path"]),"bytes":m["bytes"],"sha256":m["sha256"]}
   return file(q)
  allcases=json.loads(saved("ALL_CASE_COMPARISONS.json"));by={x["case_id"]:x for x in allcases}
  summary=json.loads(saved("STRATIFIED_VALUE_SUMMARY.json"));chosen=set()
  for pairs in summary["all_exposed_177"]["laws"].values():
   for row in pairs.values():
    rootcase=row["worst_root_case_id"];chosen.add((rootcase,by[rootcase]["root"]))
    loc=row["worst_state_location"];chosen.add((loc["case_id"],loc["state_index"]))
  need([list(x) for x in sorted(chosen)]==method["selected_cases"],"fixed all-pair/two-law extremes rule")
  models=load_models(p,counts);weights={a:[fword(x) for x in models[a]["network"]["w2"][3]]+[fword(models[a]["network"]["b2"][3])] for a in ARMS}
  counts["B49_parameter_words_extracted"]=147
  inp,binding,original_cases=load_inputs(p);original_by={x["case_id"]:x for x in original_cases}
  for case_id,index in sorted(chosen):
   need(time.process_time()<12,"bounded diagnostic CPU")
   rec=by[case_id];orig=original_by[case_id];need(rec["world_input"]==orig["world"],"same world source")
   raw=inp.obj(orig["world"]["name"]);counts["world_JSON_parses"]+=1;n=rec["states"]
   need(0<=index<n and len(raw["states"])==n,"selected stored state")
   masks=raw["masks"][index];rows={};actions={};vobjects={};vcache={}
   for arm in ARMS:
    fraw=gzip.decompress(saved(rec["forward"][arm]["path"]));need(len(fraw)==n*400,"complete saved forward")
    rows[arm]=struct.unpack_from("<50d",fraw,index*400);counts["saved_forward_rows_decoded"]+=1
    act=saved(rec["actions"][arm]["path"]);need(len(act)==n,"complete saved actions");actions[arm]=act[index]
    selected=max((a for a in range(6) if masks[a]),key=lambda a:(rows[arm][a],-a))
    counts["saved_row_argmax_recomputations"]+=1;need(selected==actions[arm],"saved legal first maximum")
    for law in LAWS:
     vobjects[(arm,law)]=json.loads(gzip.decompress(saved(rec["value_artifacts"][law][arm]["path"])))
     counts["saved_value_JSON_parses"]+=1
   hraw=gzip.decompress(saved(rec["baseline_H48"]["path"]));need(len(hraw)==n*384,"complete H48")
   h=[fword(x) for x in struct.unpack_from("<48d",hraw,index*384)]+[F(1)];counts["saved_H48_rows_decoded"]+=1
   def value(arm,law,i):
    key=(arm,law,i)
    if key not in vcache:
     obj=vobjects[(arm,law)];need(obj["case_id"]==case_id and obj["arm"]==arm and obj["law"]==law and len(obj["values_exact"])==n,"saved value axes")
     vcache[key]=F(obj["values_exact"][i]);counts["saved_value_Fraction_decodes"]+=1
    return vcache[key]
   legal_base=[a for a in range(4) if masks[a]]
   j=max(legal_base,key=lambda a:(rows["baseline"][a],-a)) if legal_base else None
   c=fword(rows["baseline"][j]) if j is not None else None
   regions=score_regions(masks,c,j);forward={}
   for arm in ARMS:
    need(struct.pack("<4d",*rows[arm][:4])==struct.pack("<4d",*rows["baseline"][:4]),"same stored constant scores")
    v=fword(rows[arm][5]);need(fword(rows[arm][4])==-v,"opposite stored terminal scores")
    admitted=[a for a,r in regions.items() if inside(v,r)]
    need(admitted==[actions[arm]],"stored-score region agrees with actual action");counts["stored_score_region_checks"]+=1
    ranked=sorted((a for a in range(6) if masks[a]),key=lambda a:(-rows[arm][a],a));runner=ranked[1] if len(ranked)>1 else None
    forward[arm]={"action":actions[arm],"q":list(rows[arm][:6]),"belief":rows[arm][6],"logit":rows[arm][7],
     "runner_up_action":runner,"selection_margin":packed(fword(rows[arm][ranked[0]])-fword(rows[arm][runner])) if runner is not None else None}
   contributions={}
   for a,b in PAIRS:
    terms=[h[k]*(weights[a][k]-weights[b][k]) for k in range(49)]
    counts["exact_H_weight_difference_products"]+=49;counts["exact_weight_difference_forms"]+=1
    total=sum(terms,F(0));observed=fword(rows[a][7])-fword(rows[b][7]);order=sorted(range(49),key=lambda k:(-abs(terms[k]),k))
    contributions[a+"_minus_"+b]={"exact_linear_difference":packed(total),"stored_logit_difference":packed(observed),
     "difference_of_stored_readout_rounding_errors":packed(observed-total),"top10_coordinates":order[:10],
     "terms":[{"coordinate":k,"is_bias":k==48,"hidden_exact":str(h[k]),"weight_change_exact":str(weights[a][k]-weights[b][k]),
               "contribution":packed(terms[k])} for k in range(49)]}
   law_report={};safe_sets=[];positive_sets=[]
   for law in LAWS:
    lr=raw["raw_laws"][law];edges={};adv={};base=value("baseline",law,index)
    for action in range(6):
     if not masks[action]:continue
     if action in (0,4,5):qref=fword(lr["terminal_rewards"][index][action])
     else:
      items=lr["edges"][index][action-1];need(0<len(items)<=64,"bounded legal row")
      raw_edges=[(fword(pw),ch,fword(fee)) for pw,ch,fee in items]
      need(all(pw>=0 and fee>=0 and type(ch) is int and index<ch<n
         and raw["states"][ch]["tick"]==raw["states"][index]["tick"]+1 for pw,ch,fee in raw_edges),"original DAG row")
      total=sum((pw for pw,_,_ in raw_edges),F(0));need(total>0,"positive row mass")
      edges[action]=[(pw/total,ch,fee) for pw,ch,fee in raw_edges]
      qref=sum((pw*(value("baseline",law,ch)-fee) for pw,ch,fee in edges[action]),F(0))
      counts["reference_action_edge_products"]+=len(edges[action])
     adv[action]=qref-base;counts["all_legal_action_advantages"]+=1
    need(adv[actions["baseline"]]==0,"same-reference baseline zero advantage")
    counts["baseline_zero_advantage_checks"]+=1
    safe_sets.append({a for a,x in adv.items() if x>=0});positive_sets.append({a for a,x in adv.items() if x>0})
    choices={}
    for arm in ARMS:
     action=actions[arm];future=F(0)
     if action in edges:
      future=sum((pw*(value(arm,law,ch)-value("baseline",law,ch)) for pw,ch,_ in edges[action]),F(0))
      counts["selected_future_difference_edge_products"]+=len(edges[action])
     delta=value(arm,law,index)-base
     need(delta==adv[action]+future,"exact one-step plus candidate-future decomposition")
     counts["exact_value_difference_decompositions"]+=1
     choices[arm]={"selected_action":action,"value":packed(value(arm,law,index)),"value_delta":packed(delta),
      "reference_advantage_of_selected_action":packed(adv[action]),"candidate_future_change":packed(future)}
    law_report[law]={"baseline_value":packed(base),"all_legal_action_advantages":{str(a):packed(v) for a,v in adv.items()},
       "choices":choices,"stored_reference_posterior":lr["posterior"][index]}
   safe=set.intersection(*safe_sets);positive=set.intersection(*positive_sets)
   report={"case_id":case_id,"state_index":index,"is_root":index==rec["root"],"world_input":orig["world"],
    "public":raw["public"],"state":raw["states"][index],"mask":masks,"constant_winner":j,
    "constant_winner_score":packed(c) if c is not None else None,"stored_score_regions":regions,
    "joint_nonnegative_reference_advantage_actions":sorted(safe),"joint_strict_positive_reference_advantage_actions":sorted(positive),
    "joint_safe_score_regions":{str(a):v for a,v in regions.items() if a in safe and v["nonempty_score_relaxation"]},
    "score_relaxation_is_not_global_weight_feasibility":True,"forward":forward,
    "value_explanation":law_report,"weight_difference_explanation":contributions}
   reports.append(report)
   write_json(out/(case_id+"_"+str(index)+".json"),report)
  need(len(reports)==4 and counts["exact_H_weight_difference_products"]==588
   and counts["exact_weight_difference_forms"]==12 and counts["saved_forward_rows_decoded"]==12
   and counts["saved_H48_rows_decoded"]==4 and counts["saved_value_JSON_parses"]==24
   and counts["baseline_zero_advantage_checks"]==8 and counts["exact_value_difference_decompositions"]==24,"all fixed diagnostic work")
  need(counts["reference_action_edge_products"]<=1536 and counts["selected_future_difference_edge_products"]<=1536,"fixed edge-work bounds")
  for pin in input_pins:checked_file(pin)
  for pin in p["all_input_pins"]:checked_file(pin)
  ok=True
 except BaseException as e:errors.append({"type":type(e).__name__,"message":str(e),"traceback":traceback.format_exc()})
 finally:
  if inp is not None:inp.close()
 result={"key":method["key"],"status":"COMPLETE_POSTHOC_FOUR_CASE_DIAGNOSTIC" if ok and not errors else "FAILED_DIAGNOSTIC",
  "completed":ok and not errors,"counts":counts,"cases":reports,"errors":errors,"input_pins":input_pins,
  "CPU_seconds":time.process_time()-start,"wall_seconds":time.monotonic()-wall,
  "selection_is_posthoc_descriptive":True,"original_quality_rejections_retained":True,"deployment_admission":False}
 raw=canonical(result)+b"\n";need(len(raw)<=4194304,"bounded final diagnostic")
 with (out/"RESULT.json").open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
 sync_directory(out)
 print(json.dumps({k:result[k] for k in ("status","counts","CPU_seconds","wall_seconds")}));return 0 if result["completed"] else 1
if __name__=="__main__":raise SystemExit(main())
