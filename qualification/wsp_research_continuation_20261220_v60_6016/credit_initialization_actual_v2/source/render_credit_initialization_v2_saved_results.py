"""After-only scalar rendering; no target import, AUC, fit, forward or preprocessing."""
import hashlib,json,struct
from fractions import Fraction
from pathlib import Path
B=Path("/workspace/scratch/601614ff46a5/neuron_corewsp_recovery_v56")
P=B/"credit_initialization_ablation_preparation_v2"
D=B/"credit_initialization_ablation_closeout_v2"
K="wsp601614-corewsp-credit-initialization-paired-20261221-v2"
E=B/"credit_initialization_ablation_execution_v2"/K
S=E/"work"/K/"scientific"
def pin(p):
    raw=p.read_bytes();return {"path":str(p),"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def read(p,expected=None):
    raw=p.read_bytes()
    if expected:assert hashlib.sha256(raw).hexdigest()==expected
    return json.loads(raw)
def word(x):return {"decimal":x,"f64le_hex":struct.pack("<d",x).hex()}
def words(x):
    if isinstance(x,float):return word(x)
    if isinstance(x,list):return [words(v) for v in x]
    if isinstance(x,dict):return {k:words(v) for k,v in x.items()}
    return x
def diff(a,b):
    q=Fraction.from_float(a)-Fraction.from_float(b)
    return {"numerator":q.numerator,"denominator":q.denominator,"display":float(q)}
r=read(S/"RESULT.json","d996533938be790e229d89f66b29a6d03efe76052d03c638204a59e1acbc3c18")
old=read(P/"producer_outputs/RESULT.json","2813d3cc3e448a61c057829b420646cdece30c51e3f110dfdae94845a24d0c77")
parent=read(E/"PROCESS_RECEIPT.json","d0d2d97d5df1863653190167d4f9e2a7114e6963b72cd837bc2199a78cdf901d")
entry=read(E/"work"/K/"ENTRY_RESULT.json")
review=read(D/"BYTE_REVIEW.json","44ca3ee863915bf62a813213c7bb0505c604c23e406c806a5b40c9fc841915fa")
assert review["scientific_completed_from_joint_receipts"] is True
assert words(r["metrics"]["R_init_0"])==words(old["metrics"]["seed_0"])
rows=[]
for label,field,index in [("fold_"+str(i),"fold_auc",i) for i in range(5)]+[("cv_auc","cv_auc",None),("pooled_auc","pooled_auc",None)]:
    def value(m):return m[field] if index is None else m[field][index]
    a=value(r["metrics"]["W_init"]);b=value(r["metrics"]["R_init_0"]);c=value(old["metrics"]["written"])
    rows.append({"row":label,"W_only_saved":word(c),"W_init_Adam":word(a),"R_init0_Adam":word(b),"Winit_minus_Rinit":diff(a,b),"Winit_minus_Wonly":diff(a,c)})
m={"schema":"credit-init-v2-existing-metrics-render-v1","key":K,
"sources":{"actual_result":pin(S/"RESULT.json"),"producer_result":pin(P/"producer_outputs/RESULT.json"),"parent":pin(E/"PROCESS_RECEIPT.json"),"entry":pin(E/"work"/K/"ENTRY_RESULT.json"),"whole_byte_review":pin(D/"BYTE_REVIEW.json")},
"comparison":rows,"R_init0_metrics_all_seven_words_equal_prior_seed0":True,
"mapping_qualification":words(r["mapping_qualification"]),"real_mapping_observations":words(r["mapping_observations"]),"fits":words(r["fits"]),"named_counts":r["counts"],"separate_mapping_counts":r["mapping_observation_control_counts"],"current_costs":words(r["costs"]),"prior_written_control_costs":words(old["costs"]),"child_wait4_rusage":parent["child_wait4_rusage"],"parent_CPU_increment":parent["parent_CPU_increment_before_receipt"],"parent_wall_increment":parent["parent_wall_increment_before_receipt"],"entry_CPU":entry["entry_CPU_seconds_before_receipt"],"entry_wall":entry["entry_wall_seconds_before_receipt"],"driver_CPU_ns":r["driver_CPU_ns_excluding_prior_qualification"],"driver_wall_ns":r["driver_wall_ns_excluding_prior_qualification"],"old_failed_and_restore_costs":parent["prior_failure_and_restoration"],"scope":r["scope"],"posthoc_arithmetic_only_saved_scalar_differences_and_word_encoding":True,"new_AUC_calls":0,"new_training_calls":0,"new_forward_calls":0,"new_statistical_fits":0}
with (D/"SAVED_METRICS_AND_COSTS.json").open("x") as f:json.dump(m,f,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False);f.write("\n")
table=["| 项目 | 原W-only | W_init+Adam | R_init_0+Adam | W_init−R_init_0 | W_init−W-only |","|---|---:|---:|---:|---:|---:|"]
for row in rows:
    label={"cv_auc":"5折平均AUC","pooled_auc":"pooled OOF AUC"}.get(row["row"],row["row"])
    table.append("| %s | %.12f | %.12f | %.12f | %+.12f | %+.12f |"%(label,row["W_only_saved"]["decimal"],row["W_init_Adam"]["decimal"],row["R_init0_Adam"]["decimal"],row["Winit_minus_Rinit"]["display"],row["Winit_minus_Wonly"]["display"]))
loss=["| fold | W_init初始BCE | W_init最终BCE | R_init_0初始BCE | R_init_0最终BCE |","|---|---:|---:|---:|---:|"]
for f in range(5):
    a=next(x for x in r["fits"] if x["fold"]==f and x["arm"]=="W_init")
    z=next(x for x in r["fits"] if x["fold"]==f and x["arm"]=="R_init_0")
    loss.append("| %d | %.12f | %.12f | %.12f | %.12f |"%(f,a["history"][0]["loss_at_preceding_iterate"],a["final_train_loss"],z["history"][0]["loss_at_preceding_iterate"],z["final_train_loss"]))
text=(B/"credit_initialization_v2_report_template.md").read_text().replace("TABLE_PLACEHOLDER","\n".join(table)).replace("LOSS_PLACEHOLDER","\n".join(loss))
with (D/"Hepta_Credit_Initialization_V2_Actual_Report_20261221_ZH.md").open("x") as f:f.write(text)
print(json.dumps({"metrics":pin(D/"SAVED_METRICS_AND_COSTS.json"),"report":pin(D/"Hepta_Credit_Initialization_V2_Actual_Report_20261221_ZH.md"),"after_only_new_AUC_training_forward":0},sort_keys=True))
