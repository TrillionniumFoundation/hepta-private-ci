"""Fixed comparison of three existing B49 endpoints; no parameter search."""
import copy, gzip, json
from value_io import need, checked_file, canonical, sha, Inputs
KEY = "wsp4f65-b49-existing-three-arm-fixed177-value-20261221-v1"
ARMS = ("baseline", "direct", "bp")
LAWS = ("independent", "learned")
PAIRS = (("direct", "baseline"), ("bp", "baseline"), ("direct", "bp"))
NON_B_COLUMNS = tuple(range(4)) + tuple(range(8, 50))
ROW_FIELDS = {"q": [0,6], "belief": [6,7], "logit": [7,8], "mass": [8,41], "bank": [41,50]}
EXPECTED = {
 "Actor_started":230952,"Actor_returned":230952,"Actor_completed":230952,
 "actual_Actor_instances":3,"actual_model_F64_word_bindings":12972,
 "actual_argmax_calls":531,"actual_argmax_rows":230952,
 "fixed_nonB_output_word_comparisons":7082528,"fixed_nonB_output_word_mismatches":0,
 "DP_started":1062,"DP_completed":1062,"fresh_value_passes":1062,
 "fresh_value_updates":461904,"law_graphs_validated":354,"all_action_edges_validated":166956,
 "paired_exact_value_difference_rows":461904,"new_parameter_candidates":0,"solver_calls":0,
 "training_steps":0,"new_worlds":0,"new_labels":0,"historical_forward_semantic_decodes":0,
 "historical_value_semantic_decodes":0,"native_calls":0,
 "baseline_observed_H48_rows":76984,"baseline_observed_H48_bytes":29561856}
WATCH_EXPECTED={name+suffix:(153968 if name=="prior_argmin" else 76984)
 for name in ("prior_argmin","prior_linspace","clip","exp","hidden_tanh") for suffix in ("_started","_completed")}

def validate_protocol(p):
 need(p["scientific_key"]==KEY and p["review_complete"] is True,"one reviewed key")
 need(p["arms"]==list(ARMS) and p["laws"]==list(LAWS),"fixed arm/law order")
 need(p["pairs"]==[list(x) for x in PAIRS] and p["expected_counts"]==EXPECTED,"fixed work")
 need(p["deployment_admission"] is False and p["all_worlds_already_exposed"] is True,"diagnostic only")
 need(p["historical_B49_protection_rejections_retained"] is True,"prior rejection retained")
 need(p["limits"]["child_output_bytes"]==167772160 and p["limits"]["file_bytes"]==16777216,"evidence caps")
 need(p["baseline_hidden_capture"]=="same original tanh return; H48 only; zero additional Actor/head calls","same-call observation")
 need(p["baseline_observer_expected_counts"]==WATCH_EXPECTED,"fixed baseline observation counts")

def load_models(p,counts):
 identity=json.loads(checked_file(p["identity_result"]))
 need(identity["status"]=="PASS_HISTORICAL_BP4_COMPLETE_CONTEXT_AND_EXISTING_MATCHED_ENDPOINTS"
      and identity["completed"] is True,"completed model identity")
 records={x["arm"]:x for x in identity["models"]};need(set(records)==set(ARMS),"three endpoints")
 models={}
 for arm in ARMS:
  raw=checked_file(p["models"][arm]);need(p["models"][arm]["sha256"]==records[arm]["artifact"]["sha256"],"bound gzip")
  model=json.loads(gzip.decompress(raw));counts["complete_model_JSON_parses"]=counts.get("complete_model_JSON_parses",0)+1
  need(sha(canonical(model))==records[arm]["canonical_complete_model_sha256"],"complete model identity")
  need(model["schema"]=="joint-policy-v1" and model["head_dimensions"]==[85,48,4]
       and model["public_dimensions"]==43 and model["n_grid"]==31 and model["family"]=="renewal","original Actor")
  nonnetwork={k:v for k,v in model.items() if k!="network"}
  need(sha(canonical(nonnetwork))==identity["nonnetwork_canonical_sha256"],"same nonnetwork")
  models[arm]=model
 for arm in ARMS:
  v=copy.deepcopy(models[arm]);v["network"]["w2"][3]=copy.deepcopy(models["baseline"]["network"]["w2"][3])
  v["network"]["b2"][3]=models["baseline"]["network"]["b2"][3]
  need(canonical(v)==canonical(models["baseline"]),"all non-B49 fields fixed")
 return models

def load_inputs(p):
 original=json.loads(checked_file(p["input_binding"]))
 need(original["worlds"]==177 and original["states"]==76984,"complete support")
 need(original["bundle"]["sha256"]==p["input_bundle"]["sha256"]
      and original["bundle"]["bytes"]==p["input_bundle"]["bytes"],"same archive")
 need(original["bundle"]["path"]==p["original_binding_bundle_path"],"explicit transport")
 transported=copy.deepcopy(original);transported["bundle"]["path"]=p["input_bundle"]["path"]
 inp=Inputs(transported);cp=original["cases_pin"]
 need(all(inp.pins[cp["name"]][k]==cp[k] for k in ("name","bytes","sha256")),"original case pin")
 obj=inp.obj(cp["name"]);cases=obj["cases"]
 need(obj["Fresh6_read"] is False and len(cases)==177 and sum(c["states"] for c in cases)==76984
      and len({c["case_id"] for c in cases})==177,"unique exposed cases")
 groups={}
 for rec in cases:
  need(rec["original_exposure"]=="already_exposed" and 0<rec["states"]<=1035,"exposure and extent")
  need(all(inp.pins[rec["world"]["name"]][k]==rec["world"][k] for k in ("name","bytes","sha256")),"raw world pin")
  group="/".join(rec[k] for k in ("cohort","source_group","stratum"));groups[group]=groups.get(group,0)+1
 need(groups==p["source_groups"],"all seven groups")
 return inp,original,cases
