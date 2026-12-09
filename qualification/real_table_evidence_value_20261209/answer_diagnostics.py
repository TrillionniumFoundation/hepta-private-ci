"""Describe observed logits without fitting any parameter on protected answers."""
from collections import Counter
from pathlib import Path
import json
import statistics
import sys

raw, scores, report = map(Path,sys.argv[1:])
obs=[json.loads(x) for x in (raw/"observations.jsonl").read_text().splitlines()]
per=json.loads((scores/"per_case.json").read_text())
head=json.loads((scores/"trained_value_head.json").read_text())
stats={}
for key in ("initial","gate","after"):
    phases=[r[key] for r in obs]
    stats[key]={"choices":dict(Counter(s["choice"] for s in phases)),
        "unrestricted_tokens":dict(Counter(s["unrestricted_top_text"] for s in phases)),
        "unique_contexts":len({s["context_sha256"] for s in phases}),
        "unique_restricted_logit_vectors":len({tuple(s["scores"]) for s in phases}),
        "chosen_probability_min":min(max(s["probabilities"]) for s in phases),
        "chosen_probability_max":max(max(s["probabilities"]) for s in phases)}
def margin(s):
    return s[0]-max(s[1:])
def distribution(x):
    return {"min":min(x),"median":statistics.median(x),"mean":statistics.mean(x),"max":max(x)}
coverage={}
for count in (2,3,4):
    panel=[r for r in obs if r["split"]=="test" and len(r["initial_tool"]["rows"])==count]
    m0=[margin(r["initial"]["scores"]) for r in panel];m1=[margin(r["after"]["scores"]) for r in panel]
    coverage[count]={"n":len(panel),"A_margin_initial":distribution(m0),"A_margin_after":distribution(m1),
       "paired_change":distribution([y-x for x,y in zip(m0,m1)]),"reduced_margin":sum(y<x for x,y in zip(m0,m1))}
res={"phases":stats,"training_gain_counts":dict(Counter(r["realized_gain"] for r in per if r["split"]=="train")),
     "head_parameters_all_zero":head["intercept"]==0 and not any(head["weights"]),"A_margin_by_visibility_test":coverage,
     "any_answer_changed":sum(r["initial"]!=r["after"] for r in per)}
(scores/"answer_support.json").write_text(json.dumps(res,indent=2,sort_keys=True)+"\n")
if (stats["initial"]["choices"]=={"A":80} and stats["after"]["choices"]=={"A":80}
        and stats["gate"]["choices"]=={"S":80} and res["head_parameters_all_zero"]):
    first=report.read_text().split("\n",2)
    p=("**这批题里，多查一次没有纠正任何回答。** 80 道题的初答和追加后回答全部选 A，普通模型在 80 次查阅决策中全部选 S。"
       "每个阶段都有 80 个不同的提示和 80 组不同的原始受限 logits，完整词表的首选也全部如此。"
       "32 个训练收益标签全为零，拟合的截距和 13 个权重都为零。固定八读预算下，学习头的并列分数完全由预登记哈希打破。"
       "在这套固定提示与模型上，换查阅排序无法增加正确数。")
    report.write_text(first[0]+"\n\n"+p+"\n\n"+first[2])
    with report.open("a") as f:
        f.write("\n\n## A 的领先分数是否随证据改变\n\n这里直接用原始下一 token 分数的 A 减去最佳其余候选，逐题比较追加前后。没有拟合或新增模型调用。\n\n| 初始行数 | 题数 | 初答 A 领先中位数 | 追加后中位数 | 逐题变化中位数 | 领先缩小题数 |\n| --- | ---: | ---: | ---: | ---: | ---: |\n")
        for count in (4,3,2):
            z=coverage[count]
            f.write(f'| {count} | {z["n"]} | {z["A_margin_initial"]["median"]:.3f} | {z["A_margin_after"]["median"]:.3f} | {z["paired_change"]["median"]:+.3f} | {z["reduced_margin"]} |\n')
        f.write("\nA 始终是提示中的第一个答案标签。原题打乱了行号对应的选项，未打乱 A/B/C/D 标签本身的展示顺序，无法据此区分首位偏好与字母 A 偏好。\n")
print(json.dumps(res))
