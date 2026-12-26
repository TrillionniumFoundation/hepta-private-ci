"""After-only saved JSON page/count review; no coefficient or Fraction re-evaluation."""
from pathlib import Path
from decimal import Decimal
import hashlib,json
R=Path("/tmp/wsp601614-q147-joint-exact-opposed-rows-execution-20261221-v1")
S=R/"work/scientific"
C=Path("/tmp/wsp601614-q147-exact-opposed-closeout-20261221-v1")
def load(p):return json.loads(p.read_bytes())
def pin(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
res=load(S/"RESULT.json");cost=load(S/"COST_AND_COUNTS.json");proc=load(R/"PROCESS_RECEIPT.json")
assert res["scientific_completed"] and proc["overall_passed"] and not res["errors"] and not res["denied_events"]
assert not proc["timeout"] and not proc["unknown_launch_outcome"] and proc["child_launch_attempts"]==1
counts=res["counts"];assert counts==cost["counts"]
def rows(name):
 ix=load(S/name);result=[]
 for part in ix["parts"]:
  raw=(S/part["name"]).read_bytes();lines=raw.splitlines(keepends=True)
  assert pin(raw)=={k:part[k] for k in ("bytes","sha256")} and part["complete"] and part["fsync_completed"]
  assert part["first_row"]==len(result) and len(lines)==part["completed_row_writes"]
  assert len(lines)<=ix["page_rows_max"] and len(raw)<=ix["page_bytes_max"]
  assert all(v.endswith(b"\n") and len(v)<=ix["row_bytes_max"] for v in lines)
  result.extend(json.loads(v) for v in lines)
 assert len(result)==ix["rows"]
 return result,len(ix["parts"])
groups,gp=rows("DIRECTION_GROUPS_INDEX.json");constants,cp=rows("CONSTANT_ROWS_INDEX.json")
assert len(groups)==counts["completed_groups"]==10354 and len(constants)==counts["zero_normals"]==1336
assert [g["group"] for g in groups]==list(range(10354))
assert len({g["normal_sha256"] for g in groups})==len(groups)
assert sum(g["members"] for g in groups)==counts["nonzero_unit_normals"]==17209
assert [g["first_row"] for g in groups]==sorted({g["first_row"] for g in groups})
assert [c["row"] for c in constants]==sorted({c["row"] for c in constants})
both={k:0 for k in ("O","E","D")};one={k:0 for k in both};strict={k:0 for k in both}
for g in groups:
 assert 0<=g["first_row"]<18545 and g["members"]>0 and set(g["layers"])==set(both)
 for layer,v in g["layers"].items():
  assert v["conflict"] is False
  assert all(v[k] is None or 0<=v[k]<18545 for k in ("lower_row","upper_row"))
  sides=(v["lower_row"] is not None)+(v["upper_row"] is not None);assert sides in (1,2)
  if sides==2:
   both[layer]+=1;assert v["lower_vs_upper"] in (-1,0)
   if v["lower_vs_upper"]==0:assert not v["lower_strict_OR"] and not v["upper_strict_OR"]
  else:one[layer]+=1;assert v["lower_vs_upper"] is None
  strict[layer]+=v["lower_strict_OR"]+v["upper_strict_OR"]
  if layer!="O":assert not v["lower_strict_OR"] and not v["upper_strict_OR"]
signs={k:{"negative":0,"zero":0,"positive":0} for k in both};families={}
for row in constants:
 assert 0<=row["row"]<18545 and set(row["outcomes"])==set(both)
 family=row["identity"][0];families[family]=families.get(family,0)+1
 for layer,v in row["outcomes"].items():
  assert not v["conflict"] and v["RHS_sign"] in (-1,0)
  if v["strict"]:assert v["RHS_sign"]==-1
  if layer!="O":assert v["strict"] is False
  signs[layer]["negative" if v["RHS_sign"]<0 else "zero"]+=1
assert sum(both.values())==counts["group_boundary_comparisons"]==444
assert sum(sum(v.values()) for v in signs.values())==counts["constant_sign_comparisons"]==4008
assert counts["rows_scanned"]==18545==counts["zero_normals"]+counts["nonzero_unit_normals"]
assert counts["normal_word_gates"]==18545*147
assert counts["rational_comparison_cross_products"]==2*sum(counts[k] for k in (
 "numeric_RHS_enclosure_comparisons","constant_sign_comparisons","strongest_bound_comparisons","group_boundary_comparisons"))
for k in ("actual_numeric_RHS_word_decodes","original_plus_saved_reserve_additions",
          "saved_reserve_Fraction_decodes","tau_coefficient_word_checks","numeric_RHS_enclosure_comparisons"):
 assert counts[k]==18251
assert counts["original_active_RHS_Fraction_decodes"]==13165
assert counts["new_original_RHS_Fraction_decodes"]==5086
assert counts["matrix_page_cache_loads"]==72 and counts["raw_source_row_reads"]==18545
assert counts["bound_word_identity_checks"]==296 and counts["box_RHS_word_decodes"]==294
assert counts["runtime_whole_file_checks"]==8282 and counts["runtime_whole_file_bytes"]==553528130
for k in ("new_solver_calls","new_candidates","new_RN32_calls","new_Actor_calls","new_forward_calls",
          "new_H_calls","new_B_dot_calls","new_DP_calls","new_native_calls","new_training_calls","new_reserve_products"):
 assert counts[k]==0
primary=load(S/"PRIMARY_SCAN_RESULT.json");ind=load(S/"INDEPENDENT_SUPPORTS_RESULT.json")
assert primary==res["report"]["primary_scan"] and ind==res["report"]["supports"]
assert primary["first_supports"]=={"O":None,"E":None,"D":None}
assert all(v=={"constant":0,"opposite":0} for v in primary["conflict_counts"].values())
assert all(v=={"support_found":False,"feasibility_inferred":False} for v in ind.values())
assert not any(p.name.startswith("SUPPORT_") for p in S.iterdir())
stages=cost["completed_and_partial_stages"];assert len(stages)==4 and all(v["completed"] for v in stages)
child=Decimal(str(proc["child_wait4"]["ru_utime"]))+Decimal(str(proc["child_wait4"]["ru_stime"]))
parent=Decimal(proc["parent_cpu_increment_ns_after_archive"])/Decimal(1000000000)
review={"complete_saved_group_and_constant_pages_verified":True,"groups":len(groups),"group_pages":gp,
 "nonzero_rows":17209,"constant_rows":1336,"constant_pages":cp,"constant_families":families,
 "two_sided_groups_by_layer":both,"one_sided_groups_by_layer":one,
 "strict_strongest_sides_by_layer":strict,"constant_saved_sign_histograms":signs,
 "all_saved_conflict_flags_false":True,"unit_infinity_gate_passed_nonzero_rows":17209,
 "independent_supports_actually_verified":0,"no_independent_support_raw_files_expected_or_present":True,
 "saved_count_equalities_verified":True,"counts":counts,
 "costs":{"stages":stages,"worker_CPU_ns":cost["worker_CPU_ns"],"worker_wall_ns":cost["worker_wall_ns"],
  "child_wait4":proc["child_wait4"],"child_CPU_seconds":str(child),"parent_after_archive_seconds":str(parent),
  "child_plus_parent_seconds":str(child+parent),"parent_wall_ns_after_archive":proc["parent_wall_ns_after_archive"]},
 "scope":"after-only JSON/byte metadata; no repeated matrix/Fraction interpretation or diagnosis",
 "no_support_does_not_prove_feasible":True,"original_status2_is_not_exact_infeasibility":True}
raw=(json.dumps(review,sort_keys=True,indent=2)+"\n").encode()
with (C/"SAVED_PAGES_COUNTS_AND_COST_REVIEW.json").open("xb") as f:f.write(raw)
print(json.dumps({"review":pin(raw),"groups":len(groups),"group_pages":gp,"constant_rows":len(constants),
 "constant_pages":cp,"two_sided":both,"one_sided":one,"strict_sides":strict,"signs":signs,
 "constant_families":families,"costs":review["costs"],"new_scientific_calls":0},sort_keys=True))

