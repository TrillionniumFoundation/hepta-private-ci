"""Build descriptive public tables and figures from the frozen Fresh128 result."""
from pathlib import Path
import csv,hashlib,json,shutil
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
ROOT=Path("/tmp/wsp77_fresh128")
OUT=Path("/workspace/scratch/77ebb15844ef/fresh128_results_public")
raw=(ROOT/"run/RESULT.json").read_bytes()
assert hashlib.sha256(raw).hexdigest()=="f3b00a9fc5bf584fab96abdb621de413664f5b4473ac3e23892cc8120853f17a"
r=json.loads(raw);assert r["status"]=="COMPLETED"
OUT.mkdir(exist_ok=False)
for name,path in [
    ("RESULT.json",ROOT/"run/RESULT.json"),
    ("EXECUTION_RECEIPT.json",ROOT/"EXECUTION_RECEIPT.json"),
    ("SAMPLING_RECEIPT.json",ROOT/"run/SAMPLING_RECEIPT.json"),
    ("ENTROPY_IDENTITY.json",ROOT/"run/ENTROPY_COMPLETE.json"),
    ("NUMERIC_PROFILE_BEFORE_ENTROPY.json",ROOT/"run/NUMERIC_PROFILE_BEFORE_ENTROPY.json"),
    ("REMOTE_FREEZE_READBACK.json",Path("/workspace/scratch/77ebb15844ef/publication/16_fresh128_protocol_remote_verification.json")),
]:
    shutil.copyfile(path,OUT/name)
review=Path("/tmp/wsp77_fresh128_independent_result_review")
target=OUT/"independent_review";target.mkdir()
for name in ["README_ZH.md","verify_retained_results.py","INDEPENDENT_RESULT_REVIEW.json","EXECUTION_REVIEW.json","REVIEW_ATTEMPT_V1_SCHEMA_ERROR.json","verify_retained_results_v1_schema_error.py","MANIFEST.json"]:
    shutil.copyfile(review/name,target/name)
labels={"charge_zero":"删除 W1 费用列","charge_zero_plus_new_belief":"费用列删除 + 新 Belief","charge_zero_plus_new_q":"费用列删除 + 新 Q","repair_full":"完整修复","prior_frozen_exact":"原冻结解析解","prior_frozen_gradient":"原冻结 2,048 步梯度解"}
order=["charge_zero","charge_zero_plus_new_belief","charge_zero_plus_new_q","repair_full","prior_frozen_exact","prior_frozen_gradient"]
rows=[]
for domain in ["iid","ood"]:
    for arm in ["parent"]+order:
        a=r["summary"][domain]["arms"][arm]
        for law in ["independent","learned"]:
            z=a["laws"][law]
            rows.append({"domain":domain,"arm":arm,"law":law,"n_worlds":z["n_worlds"],"root_mean_delta":z["mean"],"paired_standard_error_descriptive":z["paired_standard_error_descriptive"],"root_harmed_worlds":z["negative_worlds"],"root_unchanged_worlds":z["zero_worlds"],"root_improved_worlds":z["positive_worlds"],"state_harm_count":z["all_state_negative_count"],"state_improvement_count":z["all_state_positive_count"],"worlds_with_any_state_harm_in_either_law":a["any_law_any_state_regression_worlds"],"mean_world_brier":z["mean_world_brier"],"mean_world_logloss":z["mean_world_logloss"],"predeclared_primary_endpoint":arm=="repair_full","exact_primary_gate_pass":z.get("exact_hoeffding_positive",""),"primary_lcb":z.get("lcb_dyadic_outer_lower","")})
with (OUT/"Fresh128_Aggregate_Results_20261217.csv").open("w",newline="") as f:
    w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
lines=["# Fresh128：固定权重的新世界检验与模块消融","",
"日期：2026-12-17，America/New_York。**新候选在设计集上的完整保值没有推广到全部新世界状态。** 本轮七个固定模型各在 64 IID 与 64 OOD 世界上执行一次完整前向、两种 law 的完整状态价值。四项事先声明的均值检验全部未通过；不执行模型准入或部署。","",
"## 1. 独立测试身份","",
"最终协议与完整输入恢复后逐字不变。Git 提交 [492e9db9](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/492e9db98c21d35bdf0c85c3bd7fc6fac93474ba) 的 29 项源码/协议/审查/附录在 17:49:00 UTC 回读通过；唯一熵读取为 17:49:15.516561 UTC。128 个接受世界均未命中固定的 3,440 个已知签名，各域 64 次提议接受 64 个；没有替换样本、重抽或依据测试调整权重。哈希证明输入身份，独立随机性仍是对系统随机源的明确假设。","",
"最终科学计算完成 56,097 个完整状态、392,679 次原 Actor 前向、256 张验证后的 law 图、1,792 次全图价值计算和 785,358 次状态值更新。科学 CPU 100.779 秒，外层实际等待 101.692 秒，exit 0，没有超时。新测试使用本地 CPU fallback，未声称由 Colab 执行。","",
"## 2. 完整修复的四个主要端点","",
"下表每项均是 64 个 world 的配对起始价值差。标准误仅描述样本；正式判据使用已冻结、带精确向外包络的 Hoeffding 下界。","",
"| 分布 | law | 平均差 | 配对标准误 | 起始退步/不变/改善世界 | 状态退步数 | 正式下界 |",
"|---|---|---:|---:|---:|---:|---:|"]
for d in ["iid","ood"]:
    for l in ["independent","learned"]:
        z=r["summary"][d]["arms"]["repair_full"]["laws"][l]
        lines.append(f"| {d.upper()} | {l} | {z['mean']:+.10f} | {z['paired_standard_error_descriptive']:.10f} | {z['negative_worlds']}/{z['zero_worlds']}/{z['positive_worlds']} | {z['all_state_negative_count']} | {z['lcb_dyadic_outer_lower']:+.9f} |")
lines += ["","四端点各分配 α=1/128，联合错误预算上界 1/32。IID、OOD 的任一 law 任一状态回退世界分别为 **45/64、32/64**。这和 root 回退计数不同：一次策略在起始状态保持不变，仍可在其他完整可达状态上受损。","",
"正的样本均值与未通过正式检验可以同时成立。这里没有证明总体收益为零，也没有获得正总体收益的预声明保证。两种 law 共用 world，因此不能把它们或同一 world 内的状态当作额外独立样本。","",
"## 3. 冻结消融与参考模型","",
"下表展示 independent law。完整精确值与 learned law 结果保存在 RESULT.json 和 CSV。","",
"| 固定模型 | IID 均值 ± 标准误 | OOD 均值 ± 标准误 | IID/OOD 起始回退世界 | IID/OOD 存在状态回退的世界 |",
"|---|---:|---:|---:|---:|"]
for arm in order:
    ai=r["summary"]["iid"]["arms"][arm];ao=r["summary"]["ood"]["arms"][arm];i=ai["laws"]["independent"];o=ao["laws"]["independent"]
    lines.append(f"| {labels[arm]} | {i['mean']:+.8f} ± {i['paired_standard_error_descriptive']:.8f} | {o['mean']:+.8f} ± {o['paired_standard_error_descriptive']:.8f} | {i['negative_worlds']}/{o['negative_worlds']} | {ai['any_law_any_state_regression_worlds']}/{ao['any_law_any_state_regression_worlds']} |")
lines += ["","新完整修复比单独删除费用列大幅减少状态损害，但它仍有回退。新 Belief 与新 Q 的作用依赖完整动作选择，不能用单个 head 的拟合误差代替端到端效用。","",
"原冻结解析解和梯度解的本轮聚合策略价值一致。它们在此前相同可编辑空间、反馈和配置预算内求解同一个目标；本轮未重新训练。新修复使用不同的约束目标和设计数据，因此新修复与这两个参考模型的比较保持描述性，不作为匹配预算下优于训练的结论。","",
"在费用列已删除的背景上，B×Q 的效用交互定义为 V(full)−V(B)−V(Q)+V(charge_zero)。其均值分别为 IID independent +0.0006671069、learned +0.0009165056；OOD independent +0.0018761850、learned +0.0031061589。这些是已冻结的次要描述指标，没有追加正式显著性结论。","",
"## 4. 校准与证据","",
"完整修复的 world 等权 Brier 四项均略优于 parent；这不足以排除动作和长期价值损害。保留所有世界、完整状态、两种 law 和全部七个模型，未删除任何不利结果。","",
"独立审阅重新核对 128 个外层档案、640 个内部成员、原始无损 Fraction 值、全部主要统计量和 B×Q 均值。review 只读原数据，没有 Actor、优化、抽样或实验重跑。","",
"完整私有包包含源码、七个模型、熵、全部原图/前向/精确值、执行回执等 336 个成员，24,756,948 字节，SHA-256 fbb3bdd25f13dac45b2c2db8907d0cb640affe2a1de5250b35625fce5b4b2548，已保存 Library。公开内容只含协议、方法、身份和聚合结果。","",
"![Frozen Fresh128 comparisons](Fresh128_Results_20261217.svg)","",
"图中误差线是一个配对标准误，只作描述；下方条形是任一 law 存在任一状态回退的 world 数。它们不是预声明置信下界。"]
(OUT/"Fresh128_Results_20261217_ZH.md").write_text("\n".join(lines)+"\n")
english=["Charge column zero","Zero + new Belief","Zero + new Q","Full repair","Frozen exact","Frozen gradient"]
y=np.arange(len(order));colors={"independent":"#2466a8","learned":"#d86b22"}
fig,axes=plt.subplots(2,2,figsize=(13.5,8.2),sharey="row")
for j,d in enumerate(["iid","ood"]):
    ax=axes[0,j]
    for law,off in [("independent",-.12),("learned",.12)]:
        z=[r["summary"][d]["arms"][a]["laws"][law] for a in order]
        ax.errorbar([x["mean"] for x in z],y+off,xerr=[x["paired_standard_error_descriptive"] for x in z],fmt="o",capsize=3,color=colors[law],label=law,markersize=5)
    ax.axvline(0,color="#666",lw=.8);ax.set_title(d.upper()+" · start-state value difference",fontsize=12);ax.set_yticks(y,english);ax.invert_yaxis();ax.grid(axis="x",alpha=.18);ax.set_xlabel("Mean ± 1 paired standard error (descriptive)")
    ax.legend(loc="lower right",fontsize=9)
    ax=axes[1,j];counts=[r["summary"][d]["arms"][a]["any_law_any_state_regression_worlds"] for a in order]
    ax.barh(y,counts,color=["#809bb5"]*3+["#205f95"]+["#aaa"]*2,height=.62)
    for yi,c in zip(y,counts):ax.text(c+.6,yi,str(c),va="center",fontsize=10)
    ax.set_xlim(0,70);ax.set_yticks(y,english);ax.invert_yaxis();ax.grid(axis="x",alpha=.18);ax.set_title(d.upper()+" · worlds with any state regression",fontsize=12);ax.set_xlabel("Count out of 64 worlds, either law")
fig.suptitle("Fresh128 · frozen models, complete policies and retained failures",fontsize=15,y=.99)
fig.text(.5,.012,"64 independent worlds per domain. Four predeclared primary tests failed. Repair and prior references use different design objectives.",ha="center",fontsize=9)
fig.tight_layout(rect=(0,.045,1,.96))
fig.savefig(OUT/"Fresh128_Results_20261217.png",dpi=180)
fig.savefig(OUT/"Fresh128_Results_20261217.svg")
plt.close(fig)
print(json.dumps({"public_directory":str(OUT),"files":len([p for p in OUT.rglob("*") if p.is_file()]),"report_sha256":hashlib.sha256((OUT/"Fresh128_Results_20261217_ZH.md").read_bytes()).hexdigest()}))
