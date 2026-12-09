"""Render the fixed held-out effects, costs, and an a priori example per stratum."""
from pathlib import Path
import json
import sys

raw, scores, destination = map(Path, sys.argv[1:])
read=lambda p:json.loads(p.read_text())
summary=read(scores/"summary.json")["test"]
cost=read(raw/"costs.json")
env=read(raw/"environment.json")
cases=[json.loads(s) for s in (raw/"observations.jsonl").read_text().splitlines()]
observed={r["task"]["id"]:r for r in cases}
panel=[q for q in read(scores/"per_case.json") if q["split"]=="test"]
source_audit=read(scores/"independent_audit.json")
results=summary["models"]
t=lambda method,tool,policy:results[f"{method}/{tool}/{policy}"]
a=t("raw","value","never")["correct"]
v=t("raw","value","always")["correct"]
d=t("raw","difference","always")["correct"]
c=t("calibrated","value","never")["correct"]
cv=t("calibrated","value","always")["correct"]
cd=t("calibrated","difference","always")["correct"]
lines=["# 读到真实数值后，Qwen 能否正确改选国家名","",
       f"同一批 24 道保留题上，裸候选似然初答 {a}/24，看到缺失原数值后 {v}/24，看到工具计算的带符号差后 {d}/24。用同题无数值提示校准候选名称后，三项依次为 {c}/24、 {cv}/24、 {cd}/24。确定性区间中点初答为 18/24，只在 12 道未定题上读取原数值或带符号差，都能达到 24/24。","",
       "每道题比较两个真实国家在一张固定历史表中的同一个数值字段。初次看见甲国的确切值和乙国一个宽度为 5 的区间。六个可挽回的中点错误由分层构题保证。这批题衡量是否能用已经足够的证据，不估计普通查询的错误率。没有通过保留集拟合阈值或选择方法。","",
       "## 同一信息和工具下的正确数及成本","",
       "| 求解方式 | 额外工具 | 查阅 | 正确/24 | 纠正/改错 | 错停/正确仍查 | 最少模型前向 | 最少输入 token | 对初答准确率差的配对区间 |",
       "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | --- |"]
for method,title in [("deterministic","确定性数值比较"),("raw","完整国名似然"),("calibrated","同题空读校准")]:
 table=summary["deterministic"] if method=="deterministic" else results
 for tool,desc,policy in [("value","无","never"),("value","原数值","unresolved"),("difference","符号差","unresolved"),("value","原数值","always"),("difference","符号差","always")]:
  p=table[f"{method}/{tool}/{policy}"];lo,hi=p["paired_delta_ci95"]
  lines.append(f'| {title} | {desc} | {p["extra_reads"]} | {p["correct"]} | {p["helpful_look"]}/{p["harmful_look"]} | {p["stopped_wrong"]}/{p["look_on_correct"]} | {p["minimum_forwards"]} | {p["tokens_minimum"]:,} | [{lo:+.1%}, {hi:+.1%}] |')
lines+=["","每个模型前向是一个包含两个候选文本序列的批次。最少成本按结构策略已从初读区间决定是否查阅计算，采取额外读取时可直接给出最终提示。若实现要求先输出模型初答再读工具，额外阶段也要计费。逐项实际 token、前向秒数、更多计算的前向数见 summary.json。确定性规则同样支付初始与可选证据查询。全查一次对应 24 次额外 SQL，确定性规则查阅未定题对应 12 次。表中“正确仍查”是初答已正确仍查阅的数目，真实伤害另列。","",
        "## 数值次序是否改变模型的分数和选择","",
        "| 方法 | 追加内容 | 真值边距提高的题数 | 边距变化中位数 | 初始次序已确定时正确/12 | 初始次序未定时正确/12 |",
        "| --- | --- | ---: | ---: | ---: | ---: |"]
for method,title in [("raw","完整国名似然"),("calibrated","同题空读校准")]:
 for tool,label in [("value","原数值"),("difference","符号差")]:
  q=t(method,tool,"always")
  lines.append(f'| {title} | {label} | {q["paid_improved_truth_margin"]} | {q["paid_minus_initial_true_margin_median"]:+.4f} | {q["certain_correct"]} | {q["ambiguous_correct"]} |')
lines+=["",f'同一对候选共用同一个空读分数，因此两种方法的逐题“追加对初始”边距变化在代数上相等。独立从记录复算的最大绝对差为 {source_audit["max_calibrated_vs_raw_paired_margin_error"]:.3g}。校准改变边距相对零的位置，仍能改变哪个国家获选。使用计算工具得到带符号差时，对数值作减法的是 SQL 工具。',"",
         "## 反转显示顺序","","| 方法 | 内容 | 换序后改变选择 | 倒序正确/24 | 两序平均正确/24 |","| --- | --- | ---: | ---: | ---: |"]
for method,title in [("raw","完整国名似然"),("calibrated","同题空读校准")]:
 for stage,label in [("initial","初读"),("value","原数值"),("difference","符号差")]:
  q=summary["order_sensitivity"][method+"/"+stage]
  lines.append(f'| {title} | {label} | {q["unordered_pair_changes"]} | {q["reversed_order_correct"]} | {q["two_order_mean_correct"]} |')
lines+=["","两种顺序来自同一题，不能算成独立样本。两序平均增加一整套前向。顺序变化包含行位置、名称列举顺序，以及符号差工具文本的减数顺序。","",
"## 两个预先定义的覆盖类型","","以下各取保留集中首次出现的“区间已定”和“中点本来错误”题。",""]
for criterion in ("known","mid_wrong"):
 q=next(r for r in panel if r["stratum"]==criterion);case=observed[q["id"]]
 task=case["task"];first,x,other,lo,hi=case["reads"]["initial"]["row"]
 delta=case["reads"]["difference"]["row"][-1]/100;y=case["reads"]["value"]["row"][1]/100
 line=q["decisions"]["canonical"]["calibrated"]
 lines.append(f'- {q["id"]} 问哪个国家的值更{("高" if task["direction"]=="higher" else "低")}。{first} 为 {x/100:.2f}，{other} 位于 [{lo/100:.2f}, {hi/100:.2f})，实际值 {y:.2f}。前者减后者为 {delta:+.2f}。真值 {q["truth"]}。校准候选在初读、原数值、符号差三个条件依次选择 {line["initial"]["choice"]}、{line["value"]["choice"]}、{line["difference"]["choice"]}。')
lines+=["","## 实际运行","",f'原 Qwen3-0.6B 模型和 LM 头各完成 {cost["hooks"]["model"]}/{cost["hooks"]["head"]} 次前向，对 {cost["sequences"]} 条完整名称序列做因果 teacher forcing，共 {cost["input_tokens"]:,} 个真实输入 token（含输出名称作为 teacher-forcing 输入），其中 {cost["scored_continuation_tokens"]:,} 个续文本 token 接受评分。填充张量共有 {cost["padded_tensor_tokens"]:,} 个 token 位。真实证据查询 {cost["sql_reads"]} 次。模型阶段累计 {cost["model_ns"]/1e9:.2f} 秒。源校验、数据库构建和完整研究合计 {cost["wall_s"]:.2f} 秒，进程 CPU {cost["cpu_s"]:.2f} 秒，峰值 RSS {cost["linux_peak_rss_kib"]:,} KiB。Python {env["python"].split()[0]}，Transformers {env["transformers"]}，Torch {env["torch"]}。供应商执行与收件另列于 PROVENANCE.json。没有实际币价。',"",
"监督信号来自独立执行真值。Qwen 本体固定。这里检验的是有限候选、固定读取动作与确定性强基线，在同一张历史表的诊断集上能做到什么。"]
destination.write_text("\n".join(lines)+"\n")
