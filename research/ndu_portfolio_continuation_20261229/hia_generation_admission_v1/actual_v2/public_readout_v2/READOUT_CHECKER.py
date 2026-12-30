import hashlib,json,os,sys
from pathlib import Path
p=json.load(sys.stdin);root=Path(p["root"])
def pin(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def read(path,expected=None):
 b=Path(path).read_bytes()
 if expected is not None and pin(b)!=expected:raise ValueError("original identity: "+str(path))
 return b,json.loads(b)
def write(path,b):
 path=Path(path);path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
 with path.open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
 if path.read_bytes()!=b:raise ValueError("write readback")
 return dict(path=str(path),**pin(b))
def put(path,x):return write(path,(json.dumps(x,sort_keys=True,indent=2,allow_nan=False)+"\n").encode())
hist=root/"readout_history_v1"
write(hist/"READOUT_CHECKER_V1.py",p["prior_source"].encode())
put(hist/"FAILURE_AND_CORRECTION_V1.json",p["prior_failure"])
import difflib
write(hist/"READOUT_REVISION_V2.patch","".join(difflib.unified_diff(p["prior_source"].splitlines(True),p["checker_source"].splitlines(True),fromfile="READOUT_CHECKER_V1.py",tofile="READOUT_CHECKER_V2.py")).encode())
trans=root/"private_raw/cost_ledger_transfer_v1"
assert (trans/"part_02.utf8").read_bytes()==p["last_part"].encode()
ledger_raw=b"".join((trans/("part_%02d.utf8"%i)).read_bytes() for i in range(3))
assert pin(ledger_raw)["sha256"]==p["ledger_ref"]["sha256"]
ledger_path=root/"private_raw/FULL_COST_LEDGER.json"
assert ledger_path.read_bytes()==ledger_raw
ledger_pin=dict(path=str(ledger_path),**pin(ledger_raw));L=json.loads(ledger_raw)
assert L["entries_truncated"] is False
A={};pins={}
for name in ("measurements","evaluation_receipt","build_receipt","native_verification","context_manifest"):
 path=root/"retained_artifacts_v1"/(name.upper()+".json");raw,obj=read(path)
 assert pin(raw)["sha256"]==p["artifact_refs"][name]["sha256"],name
 A[name]=obj;pins[name]=dict(path=str(path),**pin(raw))
cr=p["core_text"].encode();assert pin(cr)["sha256"]==p["core_ref"]["sha256"]
core_path=root/"retained_artifacts_v1/ACTUAL_CANONICAL_CORE.json"
assert core_path.read_bytes()==cr
core_pin=dict(path=str(core_path),**pin(cr))
auth=p["authored_core"];_,authored=read(auth["path"],{k:auth[k] for k in ("bytes","sha256")})
assert authored==json.loads(cr),"exact structural Core comparison"
M,E,V,C=(A[k] for k in ("measurements","evaluation_receipt","native_verification","context_manifest"))
assert M["outcome"]==E["outcome"]=="unchanged" and M["planned_cases"]==16
assert all(x is True for x in (M["planned_workload_complete"],E["planned_workload_complete"],E["report_complete"],E["termination_confirmed"]))
assert E["adopted"] is False and E["net_optimization_benefit_proved"] is False
assert M["baseline_artifact"]==M["candidate_artifact"]==E["baseline_artifact"]==E["candidate_artifact"]
assert M["baseline_value"]==M["candidate_value"]=="13720" and M["metric"]=="artifact_bytes"
assert C["budget"]==p["context_arguments"]["budget"] and C["workload"]==M["workload"]
assert E["context"]==L["context"]==p["context"]
native_count=vm_count=native_wall=vm_wall=0;sides={}
for side in ("baseline","candidate"):
 nr=M["native_runs"][side];n=nr["normal"];r=n["report"]
 vm=M["reference_runs"][side];v=vm["report"]
 assert nr["traps"]==[] and n["started"] is True and n["returncode"]==0 and n["termination_confirmed"] is True
 assert r["complete"] is True and r["planned_cases"]==r["completed_cases"]==r["measured_calls"]==16
 assert r["repetitions"]==1 and r["warmup"]==0 and len(r["observations"])==16
 assert vm["started"] is True and vm["returncode"]==0 and vm["termination_confirmed"] is True
 assert v["complete"] is True and v["planned_cases"]==v["completed_cases"]==16 and v["native_code_executed"] is False
 assert v["repetitions"]==1 and v["warmup"]==0 and len(v["observations"])==16
 assert sum(int(x["elapsed_ns"]) for x in r["observations"])==int(nr["total_native_ns"])==int(r["total_native_ns"])
 native_count+=r["measured_calls"];vm_count+=v["completed_cases"];native_wall+=int(n["wall_ns"]);vm_wall+=int(vm["wall_ns"])
 sides[side]=dict(native_calls=r["measured_calls"],native_call_ns=nr["total_native_ns"],native_child_wall_ns=n["wall_ns"],
                 native_artifact_sha256=r["artifact_sha256"],VM_cases=v["completed_cases"],VM_child_wall_ns=vm["wall_ns"],core_sha256=v["artifact_sha256"])
assert native_wall==int(L["native_child_wall_ns"])
# Distinct observed fields: the sum of child wall times is not the parent reference wall field.
reference_reported_ns=M["reference_wall_ns"]
assert len(M["observations"])==16
rows=[]
for i,row in enumerate(M["observations"]):
 args=row["arguments"];assert len(args)==6 and all(type(x) is int and 0<=x<2**64 for x in args)
 vals=[row[k] for k in ("baseline_native","baseline_vm","candidate_native","candidate_vm")]
 assert all(x["status"]=="returned" and x["values"]==vals[0]["values"] for x in vals)
 assert row["baseline_native"]["mismatch"] is False and row["candidate_native"]["mismatch"] is False
 for side in ("baseline","candidate"):assert row[side+"_native"]==M["native_runs"][side]["normal"]["report"]["observations"][i]
 rows.append(dict(index=row["index"],function=row["function"],arguments_u64_decimal=[str(x) for x in args],
                  returned_values=vals[0]["values"],four_observations_equal=True,
                  baseline_native_ns=row["baseline_native"]["elapsed_ns"],candidate_native_ns=row["candidate_native"]["elapsed_ns"]))
proofs=p["core_proof"]["checks"]+V["checks"]
assert [x["claim"] for x in proofs]==["core_admission","encoding_check","lowering_refinement"]
assert all(x["status"]=="proved" and x["global_safety_proved"] is False for x in proofs)
ids={v["request_id"]:k for k,v in p["stages"].items()}
matched=[dict(x,stage=ids[x["request_id"]]) for x in L["entries"] if x["request_id"] in ids]
assert len(matched)==6 and {x["stage"] for x in matched}==set(p["stages"])-{"evaluate"}
scoped=[x for x in matched if x["context_id"]==p["context"]["id"]]
assert sum(int(x["wall_ns"]) for x in scoped)==int(L["context_tool_wall_ns_before_evaluation"])
assert all(x["status"]=="completed" and x["authoritative"]["state"]=="succeeded" and x["authoritative"]["exit_code"]==0 for x in p["stages"].values())
old=p["old_error_projection"];read(old["path"],{k:old[k] for k in ("bytes","sha256")})
out=root/"public_readout_v2";out.mkdir(mode=0o700)
table_pin=put(out/"CASE_OBSERVATIONS_V1.json",dict(schema="hepta.hia-independent-u64-observations.v1",source=pins["measurements"],
                  original_u64_literals_parsed_with_arbitrary_precision=True,rows=rows))
cost={k:v for k,v in L.items() if k!="entries"}
cost.update(schema="hepta.hia-independent-public-cost-projection.v1",original_full_ledger=ledger_pin,original_entries=len(L["entries"]),
 matched_request_entries=matched,unrelated_or_unscoped_history_not_published=True,
 request_matched_pre_evaluation_wall_ns=str(sum(int(x["wall_ns"]) for x in matched)),
 request_matched_worker_wall_plus_evaluation_ns=str(sum(int(x["wall_ns"]) for x in matched)+int(L["evaluation_wall_ns_through_report"])),
 nested_costs_must_not_be_added_twice=True,ledger_snapshot_does_not_include_later_collection_reads=True)
cost_pin=put(out/"COST_ACCOUNTING_PUBLIC_V1.json",cost)
proof_pin=put(out/"BOUNDED_PROOF_SCOPES_V1.json",dict(schema="hepta.hia-independent-proof-scope-projection.v1",checks=proofs,
 global_safety_proved=False,core_admission_result_is_typed_response_projection=True,native_original=pins["native_verification"]))
summary=dict(schema="hepta.hia-independent-task-actual-summary.v2",status="ACTUAL_FUNCTIONAL_QUALIFICATION_COMPLETE",passed=True,
 same_artifact_control=True,outcome="unchanged",adopted=False,optimization_improvement_claimed=False,
 context=p["context"],immutable_budget=C["budget"],stages=p["stages"],authoritative_evaluation=p["stages"]["evaluate"]["authoritative"],
 planned_cases=16,native_measurement_calls=native_count,native_measurement_processes=2,VM_reference_cases=vm_count,VM_reference_processes=2,
 VM_is_not_native=True,new_native_aggregate_scope="Unique evaluate measurements; no missing historical counts are imputed.",
 repetitions=1,warmup=0,all16_native_and_reference_values_equal=True,mismatches=0,metric=M["metric"],
 baseline_value=M["baseline_value"],candidate_value=M["candidate_value"],sides=sides,
 canonical_core_exact_structural_equality_using_arbitrary_precision_JSON=True,actual_core=core_pin,authored_core=auth,
 official_original_artifacts=pins,full_cost_ledger_private=ledger_pin,case_table=table_pin,cost_projection=cost_pin,proof_scope_projection=proof_pin,
 report_complete=True,termination_confirmed=True,VM_child_wall_sum_ns=str(vm_wall),
 reported_reference_wall_ns=reference_reported_ns,reference_wall_fields_not_assumed_equal=True,
 controller_orchestration_wall_ms=p["controller_wall_ms"],controller_wall_not_a_native_benchmark=True,
 external_costs_complete=L["external_costs_complete"],full_search_cost_complete=L["full_search_cost_complete"],net_optimization_benefit_proved=False,
 old_300s_error_retained=old,old_native_calls=None,old_completed_cases=None,old_counts_null_not_zero=True,
 original_16_case_workload_not_changed=True,later_readonly_retention_and_collection_new_native_calls=0,
 private_status_and_unrelated_cost_entries_not_published=True)
summary_pin=put(out/"ACTUAL_SUMMARY_V2.json",summary)
readout="""# HIA generation admission：独立 V2 实际读报

唯一新 context 使用900秒总预算、10秒 native、256MiB、1 candidate、model_tokens上限0。原300秒任务的 E_HIA_BUDGET 与未知调用数保留；没有修改旧 context 或补跑旧 evaluate。

## 实际结果

16个固定六u64案例在同一native产物上作baseline/candidate各一次测量，分别16调用，共32。另外各16个VM参考案例，共32；VM不算native。全部四路返回相同，无mismatch。u64原字节保留，读报用Python任意精度JSON解析；表中大整数另以十进制字符串呈现。

原 metric=artifact_bytes，baseline=candidate=13720，outcome=unchanged，没有adopt，不声称性能提升。基线native调用计时总和49,574ns、候选50,089ns；单次、0warmup且含ctypes FFI，不能作为速度胜负证据。两native子进程墙钟合计424,812,868ns，VM子进程墙钟和为1,002,514,814ns；原报告另有reference_wall_ns=1,003,749,960ns。这两个原字段不强行等同，差1,235,146ns仅记录，不猜未观察的内部归因。

## 证明与成本范围

实际 canonical Core 与 authored Core 逐结构相同。core_admission、encoding_check、独立lowering_refinement三项各自proved；完整假设和未证义务随原件保存。lowering_refinement只针对已声明的无环、无符号标量x86_64/ELF模型；未证明整个HIA语言、真实硬件/调用者/loader、全部资源或侧信道安全。

完整费用ledger包含7,470条历史记录，原1,656,461B逐字保留在private_raw。公开只投影本次6个可由request_id唯一关联的评估前请求，以及官方evaluation/子进程成本。全局未归属discovery/read成本不强行摊给本任务；external/model/discovery等未知成本仍null，full_search_cost_complete=false。嵌套native、VM、evaluation与controller墙钟不能重复相加。97.706秒控制流程含编排/轮询，不是native执行计时；后续只读收取不在已冻结ledger快照中。

本读报不把原300秒失败的case/native未知改成0，不重跑任何模型/native或16例。原工具完整回执与全局费用账保持私有；公开保留非改写测量、单项证明范围与本次安全状态投影。
"""
readout_pin=write(out/"README_ZH.md",readout.encode())
source_pin=write(out/"READOUT_CHECKER.py",p["checker_source"].encode())
receipt=put(out/"READOUT_RECEIPT_V1.json",dict(schema="hepta.hia-independent-readout-retention.v1",passed=True,
 outputs=[summary_pin,table_pin,cost_pin,proof_pin,readout_pin,source_pin],new_native_or_model_calls=0,
 raw_ledger_complete=True,raw_ledger_sha256=ledger_pin["sha256"],original_artifact_count=6,
 u64_literals_not_reserialized_in_original_measurements=True))
print(json.dumps(dict(passed=True,summary=summary_pin,case_table=table_pin,cost=cost_pin,readout=readout_pin,receipt=receipt,
 full_ledger=ledger_pin,native_measured_calls=native_count,VM_reference_cases=vm_count,new_native_calls=0)))
