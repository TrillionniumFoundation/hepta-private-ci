"""Append the prespecified coverage uncertainty and measured offline costs."""
import json,sys
from pathlib import Path
s=Path(sys.argv[1])
f=Path(sys.argv[2])
def read(p):return json.loads((s/p).read_text())
intervals=read("coverage_uncertainty.json")["cohorts"]
hold=read("summary.json")["test"]
cost=read("empirical_cost_breakdown.json")
audit=read("independent_output_audit.json")
budget=read("uniform_budget_reference.json")
lines=["","## 重呈现和补充数值的逐题不确定性","","区间使用各组内题目作配对重采样，保留每题追加前后的联合结果。样本量为 8 的组在罕见伤害上分辨率很低。若整组没有观察到一种变化，经验自助区间可能退化为零；单表小组无法排除以后遇到这种情况。","",
       "| 首视图行数 | 题数 | 净准确率变化 [95%] | 错变对比例 [95%] | 对变错比例 [95%] |",
       "| --- | ---: | ---: | ---: | ---: |"]
for key in ["4","3","2"]:
   r=intervals[key]
   def fmt(n):
      x=r[n];a,b=x["ci95_conditional_paired_percentile"]
      return f'{x["observed_fraction"]:.1%} [{a:.1%}, {b:.1%}]'
   lines.append(f'| {key} | {r["n"]} | {fmt("net_delta")} | {fmt("corrected")} | {fmt("harmed")} |')
lines+=["","## 首次学习与在线使用的实际代价",""]
train=cost["all_actual_materialization"]["train"]
phases=train["stages"]
lines.append(f'32 道训练题的监督信号使用 {sum(x["forwards"] for x in phases.values())} 次前向、{sum(x["input_tokens"] for x in phases.values()):,} 个输入 token、{train["actual_sql_calls"]} 次证据读取。三个阶段记录的前向时间合计 {sum(x["observed_forward_s"] for x in phases.values()):.3f} 秒。固定阈值策略和八次预算策略复用同一组训练标签、同一个拟合头。验证和保留集没有向该头提供训练样本。')
for ref in ["budget_missing","budget_ordinary"]:
    d=cost["counterfactual_minimum_cost_delta"]["budget_value minus "+ref]
    name={"budget_missing":"缺行规则","budget_ordinary":"普通模型"}[ref]
    lines.append(f'同为 8 次追加读取，学习头相对{name}多答对 {d["correct_delta"]:+d} 题，最少前向差为 {d["model_forwards"]:+d} 次，输入 token 差为 {d["input_tokens"]:+d} 个，以本次逐段计时相减的前向时间差为 {d["sum_observed_forward_s"]:+.3f} 秒。')
lines+=["","均匀无放回选择 8 道题时，按已观测的两份回答精确枚举同一批次的可能数。"
       + f'全体 {budget["possible_subsets"]:,} 种子集的期望净纠正数为 {budget["uniform_expected_net_corrections"]:+.2f}，能预知两份答案正确性时的最高净纠正数为 {budget["fully_informed_upper_bound"]:+d}。固定哈希给出其中一个事先选好的子集。',"",
       "## 受限回答与完整词表","","| 阶段 | 32 题中完整词表第一名就是受限答案 | 受限集合平均概率质量 |","| --- | ---: | ---: |"]
for label,stage in [("首次回答","initial"),("查阅决策","gate"),("追加后回答","after")]:
    e=audit["heldout_constrained_tokens"][stage]
    lines.append(f'| {label} | {e["unrestricted_argmax_equals_selected_label"]} | {e["restricted_set_mean_probability_mass"]:.3f} |')
lines+=["","即使完整词表第一名不是允许的字母，冻结规则仍会在该题的允许集合中选出得分最高者。上表衡量约束对本模型实际输出的影响。四选一答案也是科研任务的一部分。"]
f.write_text(f.read_text()+"\n".join(lines)+"\n")
