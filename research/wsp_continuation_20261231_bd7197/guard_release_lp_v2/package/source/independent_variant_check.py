"""Independent saved-domain change and LP check; never imports the proposer."""
import hashlib
import json
from fractions import Fraction
from .original_lp_check import Check, need

RELEASES = {
 "PAIR_RELEASE375": (24220046,24220047,24220104,24220105),
 "WRONG22_RELAX357": (24220006,24220007,24220046,24220047,24220064,24220065,
 24220076,24220077,24220090,24220091,24220104,24220105,24220112,24220113,
 24220120,24220121,24420020,24420021,24420042,24420043,24420104,24420105)}
ORIGINAL_INPUTS = {
 "domain": (771029,"3b075bc9b6d7465d97627c7b191fadef89410ae53649c31b41890a38df74c22e"),
 "truth": (189963,"d1a8c70a8602d5ca262b63b427494da912d712a6489dda40513ee9072948de66"),
 "check": (487837,"edad7019c68a1220762173e4009a4e1a4f3ebdc1155da218c0c2152a1302d3b0")}

def _q(obj,check):
    need(type(obj) is dict and set(obj)=={"numerator","denominator"},"INDEPENDENT_RATIONAL_SCHEMA")
    n,d=obj["numerator"],obj["denominator"]
    need(type(n) is str and type(d) is str and 0<len(n)<=10000 and 0<len(d)<=10000,"INPUT_TEXT_BOUND")
    a=n[1:] if n.startswith("-") else n
    need(a and a.isascii() and a.isdecimal() and d.isascii() and d.isdecimal(),"INPUT_ASCII")
    ni,di=int(n),int(d)
    need(di>0 and str(ni)==n and str(di)==d and abs(ni).bit_length()<=32768 and
         di.bit_length()<=32768,"INPUT_INTEGER_BOUND")
    value=check.q(Fraction(ni,di),True)
    need(str(value.numerator)==n and str(value.denominator)==d,"REDUCED_RATIONAL")
    check.mark("independent_saved_rational_decodes")
    return value

def _pairs(items):
    out={}
    for k,v in items:
        need(k not in out,"INDEPENDENT_DUPLICATE_JSON_KEY")
        out[k]=v
    return out

def _no_float(value):
    raise ValueError("INDEPENDENT_UNEXPECTED_JSON_FLOAT")

def verify_original_records(raw_inputs,prepared,check):
    docs={}
    for key,(size,digest) in ORIGINAL_INPUTS.items():
        raw=raw_inputs[key]
        need(type(raw) is bytes and len(raw)==size and hashlib.sha256(raw).hexdigest()==digest,
             "INDEPENDENT_ORIGINAL_RAW_"+key)
        docs[key]=json.loads(raw,object_pairs_hook=_pairs,parse_float=_no_float,parse_constant=_no_float)
        check.mark("independent_complete_JSON_parses")
        check.mark("independent_complete_JSON_bytes",len(raw))
    rows=prepared["original_rows"]
    need(type(rows) is tuple and len(rows)==409,"INDEPENDENT_ORIGINAL409")
    domain,truth,saved=docs["domain"],docs["truth"],docs["check"]
    need(domain["schema"]=="hepta.primary12.domain.v1" and len(domain["rows"])==379,"DOMAIN_SCHEMA")
    for i,item in enumerate(domain["rows"]):
        expected={"name":item["name"],"constant":_q(item["constant"],check),
          "coefficients":tuple(_q(v,check) for v in item["coefficients"])+(Fraction(),),"origin":item["origin"]}
        need(len(expected["coefficients"])==13 and rows[i]==expected,"ALL_ORIGINAL_DOMAIN_ROW_VALUES")
        check.mark("original_domain_rows_identity_checked")
    costs=tuple(_q(x,check) for x in domain["cost"]);old_cost=_q(domain["old_cost"],check)
    need(len(costs)==12 and all(x>0 for x in costs) and 0<=old_cost<=4,"ORIGINAL_COST")
    need(costs==prepared["costs"] and old_cost==prepared["old_cost"],"COST_AGREEMENT")
    words=tuple(domain["original_old24_words"])
    need(len(words)==48 and all(type(v) is int and 0<=v<2**32 for v in words)
         and words==prepared["old48_words"],"UNCHANGED_OLD48_WORD_BINDING")
    zero=Fraction()
    for j in range(12):
        r=rows[j];basis=tuple(Fraction(int(k==j)) for k in range(12))+(zero,)
        need(r["name"]=="a_nonnegative_"+str(j) and r["constant"]==0 and r["coefficients"]==basis
             and r["origin"]=={"kind":"NONNEGATIVE_PRIMARY_TYPE","coordinate":j},"TWELVE_NONNEGATIVE")
    r=rows[12]
    need(r["name"]=="original_parent_budget" and r["constant"]==4-old_cost
         and r["coefficients"]==tuple(-v for v in costs)+(zero,)
         and r["origin"]=={"kind":"ORIGINAL_PARENT_L1_BUDGET","budget":4},"ORIGINAL_PARENT_BUDGET4")
    indices=set();ids=set();roles={}
    for r in rows[13:367]:
        o=r["origin"];rid=o["row_id"];index=o["original_index"];sign=o["sign"];role=o["role"]
        need(o["kind"]=="ORIGINAL_PROTECTED_TRAIN_ROW" and type(rid) is int and
             type(index) is int and 0<=index<384 and type(sign) is int and sign in (-1,1)
             and role in ("selected_static_truth","correct_static_old_sign","dynamic_old_sign") and index not in indices and
             rid not in ids and r["name"]=="protected_"+str(rid),"ORIGINAL354_ROLE_SIGN_INDEX_MAP")
        indices.add(index);ids.add(rid);roles[role]=roles.get(role,0)+1
    need(roles=={"selected_static_truth":8,"correct_static_old_sign":90,"dynamic_old_sign":256},"ORIGINAL8_PLUS90_PLUS256")
    maximum=Fraction((2**24-1)*2**105)
    for j,r in enumerate(rows[367:379]):
        need(r["name"]=="finite_halfword_max_"+str(j) and r["constant"]==maximum
             and r["coefficients"]==tuple(Fraction(-int(k==j)) for k in range(12))+(zero,)
             and r["origin"]=={"kind":"FINITE_F32_HALFWORD_HULL","coordinate":j},"TWELVE_FINITE_HULL")
    need(type(truth) is list and len(truth)==30,"INDEPENDENT_THIRTY_TRUTHS")
    ti=[]
    for k,item in enumerate(truth):
        index,rid,y=item["original_index"],item["row_id"],item["label"]
        need(type(index) is int and 0<=index<384 and type(rid) is int and type(y) is int
             and y in (-1,1),"INDEPENDENT_TRUTH_METADATA")
        bias=_q(item["bias"],check);linear=tuple(_q(x,check) for x in item["linear"])
        expected={"name":"truth_"+str(rid),"constant":check.times(Fraction(y),bias),
          "coefficients":tuple(check.times(Fraction(y),x) for x in linear)+(Fraction(-1),),
          "origin":{"kind":"UNPROTECTED_TRAIN_TRUTH","model":"IDEAL","row_id":rid,
                    "original_index":index,"label":y}}
        need(len(linear)==12 and rows[379+k]==expected,"ORIGINAL_IDEAL_TRUTH_VALUES")
        ti.append(index);check.mark("original_truth_row_values_checked")
    need(len(set(ti))==30 and indices.isdisjoint(ti) and indices|set(ti)==set(range(384)),
         "SAME_ORIGINAL354_PLUS30_PARTITION")
    need(saved["status"]=="EXACT_LP_OPTIMUM_VERIFIED" and saved["optimality_verified"] is True,
         "ORIGINAL_COMPLETED_CHECK_RECORD")
    point=tuple(_q(v,check) for v in saved["point"])
    slacks=tuple(_q(v,check) for v in saved["all_slacks"])
    upper=_q(saved["dual_upper_bound"],check)
    dual=tuple((s["index"],_q(s["multiplier"],check)) for s in saved["positive_dual_support"])
    need(len(point)==13 and len(slacks)==409 and point==prepared["anchor"] and
         slacks==prepared["original_saved_slacks"] and upper==prepared["original_upper"]==point[-1]<0,
         "EXACT_ORIGINAL_RECORD_AND_FIXED_START")
    need(prepared["original_proposal"]=={"status":"OPTIMUM_PROPOSED","point":point,"dual":dual},
         "EXACT_ORIGINAL_DUAL_REUSE")
    check.mark("original_domain_checks_returned")
    return {"schema":"hepta.train30.release-original-record-check.v1","domain_rows":379,
      "truth_rows":30,"old48_words_unchanged":True,"budget_nonnegative_hull_checked":True,
      "protected_roles":roles,"same354_plus30_partition":True,
      "raw_feature_guard_generation_recomputed":False,"actual_backend_qualified":False,
      "counts":dict(check.counts)}

def verify_variant(original,rows,mapping,arm,check):
    need(arm in RELEASES and type(original) is tuple and len(original)==409,"KNOWN_RELEASE_ARM")
    removed=set(RELEASES[arm])
    expected=tuple(i for i,r in enumerate(original) if i>=379 or r["origin"].get("row_id") not in removed)
    need(type(mapping) is tuple and all(type(i) is int for i in mapping) and mapping==expected,
         "EXACT_ORIGINAL_INDEX_MAP")
    need(type(rows) is tuple and rows==tuple(original[i] for i in expected),"ALL_RETAINED_ROWS_UNCHANGED")
    nd=379-len(removed)
    need(len(rows)==nd+30 and tuple(mapping[-30:])==tuple(range(379,409)),"FIXED_ROW_COUNT_AND_TRUTHS")
    dropped=tuple(i for i in range(379) if i not in set(expected))
    need(len(dropped)==len(removed) and {original[i]["origin"].get("row_id") for i in dropped}==removed
         and all(original[i]["origin"].get("role")=="dynamic_old_sign" for i in dropped),"ONLY_FROZEN_ROWS_REMOVED")
    need(all(i in expected for i in tuple(range(13))+tuple(range(367,379))),"NO_TYPE_BUDGET_HULL_RELEASE")
    names=set()
    for i,r in enumerate(rows):
        need(type(r) is dict and set(r)=={"name","constant","coefficients","origin"},"VARIANT_ROW_SCHEMA")
        need(type(r["name"]) is str and 0<len(r["name"])<=160 and r["name"] not in names,"VARIANT_UNIQUE_NAME")
        names.add(r["name"]);check.q(r["constant"],True)
        need(type(r["coefficients"]) is tuple and len(r["coefficients"])==13,"VARIANT_DIMENSION")
        for v in r["coefficients"]:check.q(v,True)
        need(r["coefficients"][-1]==(0 if i<nd else -1),"VARIANT_DELTA_COLUMN")
    check.mark("changed_domain_checks_returned")
    check.mark("retained_row_values_identity_checked",len(rows))
    return nd,dropped

def check_result(original,rows,mapping,arm,proposal,baseline_upper,check):
    nd,dropped=verify_variant(original,rows,mapping,arm,check)
    need(type(proposal) is dict and proposal.get("status") in
         ("OPTIMUM_PROPOSED","INCOMPLETE_CYCLE","INCOMPLETE_ITERATION_LIMIT"),"BOUNDED_PROPOSAL_STATUS")
    point=proposal.get("point")
    need(type(point) is tuple and len(point)==13,"EXACT_13_POINT")
    for v in point:check.q(v)
    slack=tuple(check.plus(r["constant"],check.product(r["coefficients"],point)) for r in rows)
    need(all(s>=0 for s in slack),"ALL_VARIANT_PRIMAL_SLACKS")
    need(point[-1]>=baseline_upper,"FIXED_START_OBJECTIVE_NOT_DECREASED")
    check.mark("all_variant_slacks_checked",len(rows))
    full_original=[None]*379
    for i,oi in enumerate(mapping):
        if oi<379:full_original[oi]=slack[i]
    for oi in dropped:
        r=original[oi]
        full_original[oi]=check.plus(r["constant"],check.product(r["coefficients"],point))
        check.mark("released_original_guard_slacks_evaluated")
    need(all(type(s) is Fraction for s in full_original),"ALL379_ORIGINAL_SLACKS_REPORTED")
    negative=tuple(i for i,s in enumerate(full_original) if s<0)
    need(set(negative).issubset(dropped),"NO_UNDECLARED_ORIGINAL_CONSTRAINT_VIOLATION")
    out={"schema":"hepta.train30.release-independent-lp-check.v1","arm":arm,
      "point":point,"all_variant_slacks":slack,"original_index_map":mapping,
      "all_original379_slacks":tuple(full_original),"released_original_indices":dropped,
      "negative_original_indices":negative,"original379_all_feasible":not negative,
      "primal_lower_bound":point[-1],"dual_upper_bound":None,"optimality_verified":False,
      "status":proposal["status"],"positive_dual_support":(),"actual_backend_qualified":False,
      "F32_materialized":False,"minimum_IIS_claimed":False,"quality_or_NDU_claimed":False}
    if proposal["status"]!="OPTIMUM_PROPOSED":
        need(proposal.get("dual")==(),"NO_DUAL_IN_INCOMPLETE_RETURN")
        return dict(out,counts=dict(check.counts))
    sparse=proposal.get("dual")
    need(type(sparse) is tuple and len(sparse)<=13,"SPARSE_DUAL_AT_MOST13")
    weights=[Fraction() for r in rows];used=set()
    for pair in sparse:
        need(type(pair) is tuple and len(pair)==2,"DUAL_PAIR")
        i,v=pair
        need(type(i) is int and 0<=i<len(rows) and i not in used,"EXACT_UNIQUE_DUAL_INDEX")
        used.add(i);check.q(v);need(v>=0,"NONNEGATIVE_DUAL")
        weights[i]=v
    complementarity=tuple(check.times(v,s) for v,s in zip(weights,slack))
    need(all(v==0 for v in complementarity),"ALL_VARIANT_COMPLEMENTARITY")
    check.mark("complementarity_rows_checked",len(rows))
    stationary=tuple(check.plus(Fraction(int(j==12)),
      check.total(check.times(weights[i],row["coefficients"][j]) for i,row in enumerate(rows)))
      for j in range(13))
    need(all(v==0 for v in stationary),"EXACT_VARIANT_LP_STATIONARITY")
    need(check.total(weights[nd:])==1,"TRUTH_DUAL_NORMALIZATION")
    upper=check.total(check.times(v,r["constant"]) for v,r in zip(weights,rows))
    need(upper==point[-1],"EXACT_VARIANT_PRIMAL_DUAL_EQUALITY")
    support=tuple({"index":i,"original_index":mapping[i],"name":rows[i]["name"],
      "origin":rows[i]["origin"],"multiplier":v} for i,v in enumerate(weights) if v>0)
    return dict(out,status="EXACT_LP_OPTIMUM_VERIFIED",optimality_verified=True,
       dual_upper_bound=upper,positive_dual_support=support,counts=dict(check.counts))

def interpret(checked):
    exact=checked["optimality_verified"]
    lower=checked["primal_lower_bound"];upper=checked["dual_upper_bound"]
    return {"verified_strict_positive_IDEAL_feasible_point":lower>0,
      "verified_IDEAL_all_correct_closure_impossible":exact and upper<0,
      "verified_IDEAL_strict_positive_margin_impossible":exact and upper<=0,
      "zero_boundary_requires_action_convention":exact and upper==0,
      "actual_binary64_exclusion":None,"actual_backend_qualified":False,
      "original_F379_qualification":checked["original379_all_feasible"],
      "continuous_point_is_F32_field":False,"full_trajectory_NDU_evaluated":False}
