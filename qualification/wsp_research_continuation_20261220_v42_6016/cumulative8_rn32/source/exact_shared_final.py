"""Exact original predicates at one RN32 candidate, from admitted shared data.
No comparison recompilation, model forward, Belief dot, or value DP.
"""
import struct
from fractions import Fraction as F
import load_shared_problem as common

def check(compiled,theta,count,budget):
 budget("before_fixed_final_exact",0)
 common.need(theta.shape==(196,) and theta.dtype.str=="<f8",
             "complete stored and reloaded candidate head")
 common.need(theta[147:].tobytes()==compiled["theta0"][147:].tobytes()
             and compiled["fixed_B_trust_already_verified"]
             and compiled["fixed_gate_report"]["all_saved_scalar_predicates_passed"],
             "fixed B49 and already checked scalar gates")
 common.need(count.get("final_exact_candidate_checks_started",0)==0,
             "one final exact candidate check")
 common.add(count,"final_exact_candidate_checks_started")
 q=list(map(common.frac,theta[:147]))
 hidden_cache={};forms={};old_failed=[];new_failed=[]
 old_min=compiled["old_constant_min"];new_min=compiled["new_constant_min"]
 def qvalue(origin,gid,action):
  if action not in (1,2,3):return F(0)
  key=(origin,gid,action)
  if key not in forms:
   hkey=(origin,gid)
   if hkey not in hidden_cache:
    if origin==0:
     raw=compiled["old_H_words"];offset=392*gid
    else:
     raw=compiled["new_H_words"];offset=compiled["new_gid_offsets"][gid]
    hidden_cache[hkey]=list(map(F.from_float,struct.unpack_from("<49d",raw,offset)))
    common.add(count,"final_exact_H_words_decoded",49)
   forms[key]=common.dot(hidden_cache[hkey],q[49*(action-1):49*action])
   common.add(count,"final_Q_exact_dot_products")
   common.add(count,"final_Q_exact_dot_terms",49)
  return forms[key]
 common.need(len(compiled["identities"])==len(compiled["original_active_rhs"])==13165,
             "complete original active contract")
 for i,((origin,row_id,gid,w,u),rhs) in enumerate(zip(compiled["identities"],
                                                   compiled["original_active_rhs"])):
  if i%64==0:budget("final_original_active_comparisons",i)
  slack=qvalue(origin,gid,w)-qvalue(origin,gid,u)-rhs
  # For active rows, the original fixed positive margin already encodes ties.
  passed=slack>=0
  if origin==0:
   if not passed:old_failed.append(row_id)
   old_min=min(old_min,slack)
   common.add(count,"final_original_old_active_comparisons")
  else:
   if not passed:new_failed.append(row_id)
   new_min=min(new_min,slack)
   common.add(count,"final_original_new_active_comparisons")
  common.add(count,"final_original_active_comparisons")
 all_head=list(map(common.frac,theta))
 norm2=sum(((x-y)**2 for x,y in zip(all_head,compiled["parent_exact"])),F(0))
 common.add(count,"final_head_norm_summands",196)
 common.add(count,"final_head_radius_checks")
 common.need(count["final_original_old_active_comparisons"]==8865
             and count["final_original_new_active_comparisons"]==4300
             and count["final_original_active_comparisons"]==13165
             and count["saved_old_constant_predicates_checked"]==11094
             and count["saved_new_constant_predicates_checked"]==6022
             and count["saved_fixed_B_trust_predicates_checked"]==16404,
             "complete original coverage, including inherited constants/trust")
 common.need(count.get("final_Q_exact_dot_products",0)<=2*13165
             and count.get("final_Q_exact_dot_terms",0)<=2*13165*49,
             "predeclared cached active-form bound")
 common.add(count,"final_exact_candidate_checks_completed")
 return {"old_comparisons":19959,"new_comparisons":10322,
   "old_active_comparisons_recomputed":8865,"new_active_comparisons_recomputed":4300,
   "old_constant_predicates_reused":11094,"new_constant_predicates_reused":6022,
   "fixed_B_trust_rows_reused_without_recomputation":16404,
   "constant_and_trust_reuse_requires_all_non_Q_fields_unchanged":True,
   "all_original_constraint_checks_including_radius":46686,
   "old_failed_indices":old_failed,"new_failed_indices":new_failed,
   "old_minimum_slack_exact":str(old_min),"new_minimum_slack_exact":str(new_min),
   "full196_parent_norm_squared_exact":str(norm2),"original_parent_R4_pass":norm2<=16,
   "passed":not old_failed and not new_failed and norm2<=16,
   "active_exact_comparisons_include_original_positive_margins":True,
   "tightened_solver_feasibility_or_optimality_claimed":False,
   "actual_Actor_NDU_value_and_OOS_qualified":False,
   "no_further_candidate_or_search_authorized":True}
