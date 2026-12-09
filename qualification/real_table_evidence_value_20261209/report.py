"""Render the frozen empirical result without selecting a model from the test rows."""
from pathlib import Path
import json,sys
R=Path(__file__).resolve().parent
def main(result,score_dir,out):
 load=lambda p:json.loads(p.read_text());summary=load(score_dir/'summary.json');s=summary['test'];rows={x['id']:x for x in load(score_dir/'per_case.json')};tasks=load(R/'tasks.json');observations={x['id']:x for x in [json.loads(l) for l in (result/'observations.jsonl').read_text().splitlines()]};costs=load(result/'costs.json');env=load(result/'environment.json');test=[t for t in tasks if t['split']=='test'];head=load(score_dir/'trained_value_head.json')
 fmt=lambda v:'—' if v is None else f'{v:+.3f}'
 title=['# 多查一次原表，能否改善 Qwen3-0.6B 的回答','',f'固定模型的首次回答在 32 道保留题中答对 {s["policies"]["never"]["correct"]} 道，全部追加一次查询后答对 {s["policies"]["always"]["correct"]} 道。新查询能纠正 {s["opportunities"]} 道原错误，也使 {s["harmful_if_look"]} 道原正确回答变错。每一行保留题都对应四个未进入训练、验证集的真实观测。','',
 '## 同一保留集上的决策与成本','',
 '| 策略 | 正确/32 | 追加读取 | 纠正 | 改错 | 错答即停 | 正确仍查 | 最少前向 | 输入 token | 每次追加查询净纠正 |','| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |']
 names={'never':'直接回答','always':'全查','ordinary_model':'普通模型自行决定','missing_rows_rule':'有缺行便查','value_over_0.10':'学习头预测增益超过0.10','budget_ordinary':'8次预算 · 普通模型','budget_missing':'8次预算 · 缺行优先','budget_entropy':'8次预算 · 初答熵','budget_value':'8次预算 · 学习头','budget_hash':'8次预算 · 固定哈希'}
 for k,name in names.items():
  p=s['policies'][k];minimum=p['minimum_policy_cost'];title.append(f'| {name} | {p["correct"]} | {p["looks"]} | {p["beneficial_looks"]} | {p["harmful_looks"]} | {p["false_accept_wrong_stop"]} | {p["false_reject_correct_look"]} | {minimum["model_forwards"]} | {minimum["input_tokens"]} | {fmt(p["net_corrections_per_extra_read"])} |')
 title+=['','错答即停计入所有停止时仍错误的回答。正确仍查计入所有初答正确但决定追加查询的情况。两者还分别拆出本可纠正的错答和确实改错的查询，详见逐题记录。','',
 '## 八次预算下的配对差异','','| 学习头相对基线 | 正确率差 | 95%逐题自助区间 | 胜/负题数 |','| --- | ---: | ---: | ---: |']
 for k in ['ordinary','missing','entropy','hash']:
  a=s['contrasts']['budget_value minus budget_'+k];lo,hi=a['ci95_fixed_policy_block_bootstrap'];title.append(f'| {names["budget_"+k]} | {a["difference"]:+.1%} | [{lo:+.1%}, {hi:+.1%}] | {a["wins"]}/{a["losses"]} |')
 title+=['', '同预算的学习头与普通模型共享同一轮审议，输入完全一致。缺行和初答熵规则可以省掉审议前向。按相同前向计费时，各预算策略均使用72次前向、40次工具读取。每种策略的实际提示长度和按实测前向累加的耗时另列在 summary.json。区间固定本次所选策略，并以32道保留题为重采样单位；没有对多项比较进行家族错误修正。','',
 '## 已有全部数据与新增数据的区别','','| 初次表格 | 题数 | 初答正确 | 追加后正确 | 纠正 | 改错 |','| --- | ---: | ---: | ---: | ---: | ---: |']
 groups={}
 for label,predicate in [('四行已全',lambda n:n==4),('缺一行',lambda n:n==3),('缺两行',lambda n:n==2)]:
  subset=[rows[t['id']] for t in test if predicate(len(t['visible']))];a=sum(q['initial']==q['truth'] for q in subset);b=sum(q['after']==q['truth'] for q in subset);up=sum(q['realized_gain']==1 for q in subset);down=sum(q['realized_gain']==-1 for q in subset);groups[label]=[len(subset),a,b,up,down]
  title.append(f'| {label} | {len(subset)} | {a} | {b} | {up} | {down} |')
 title+=['','在完整组，追加读取重复展示已有数值，随后模型再次作答。在缺行组，它还提供先前未显示的观测。缺行组中的总差异同时包含这些作用。','', '## 可复核的两道题','']
 for t in [next(x for x in test if len(x['visible'])<4),next(x for x in test if len(x['visible'])==4)]:
  q=rows[t['id']];o=observations[t['id']];measured='，'.join(f'{r[0]}={r[1]}' for r in o['optional_tool']['rows']);pairs='，'.join(f'{l}={i}' for l,i in zip('ABCD',t['options']));title.append(f'- {t["id"]}，在四行中选 {t["field"]} 的{("最大值" if t["direction"]=="largest" else "最小值")}，同值取最小行号。选项 {pairs}。初次显示 {t["visible"]}。完整目标列 {measured}。初答 {q["initial"]}，追加后 {q["after"]}，SQLite 真值 {q["truth"]}。')
 title+=['','## 推理和工具的实际范围','',f'实际运行环境为 {env["device"]}、{env["dtype"]}、Transformers {env["transformers"]}。为逐题比较相同潜在结果，研究程序确实执行了 {costs["actual_forwards"]} 次语言模型前向、{costs["actual_tool_reads"]} 次只读证据查询、{costs["input_tokens"]} 个输入 token，累计选出 {costs["constrained_outputs"]} 个受限输出 token。模型头和模型本体各自的实际 hook 计数为 {costs["model_observed_hooks"]}。从本地哈希校验到研究运行结束耗时 {costs["wall_s"]:.3f} 秒，进程 CPU 时间 {costs["cpu_s"]:.3f} 秒，Linux 进程峰值 RSS {costs["linux_peak_rss_kib"]:,} KiB。云排队、分配和收取单列。没有供应商的逐查询账单。','',
 '语言感知使用固定的 Qwen 隐状态和答题分数。控制提供 S/L 的普通模型或训练得到的标量增益预测。执行使用两个固定 SQL 查询和有限答案选项。验证使用独立 SQLite 真值，仅训练阶段读取反馈。额外查询按行号返回数值，不返回获胜行。学习头使用32个训练问题，16个验证问题只作诊断。Qwen 权重固定，三个状态均以真实因果语言模型头做一次受限下一个 token 决策。这是单一公开数据表上的科研试验，任务采用新模板，不能证明七种独立模型的必要性或跨代 RSI。','',
 '数据来自公开 Palmer Penguins 表与原许可证。模型原件沿用 Hepta 已记录的 Qwen3-0.6B 修订。逐行证据、评分方式、预算和脚本位于同一资格包。 [Palmer Penguins](https://github.com/allisonhorst/palmerpenguins/blob/8957207b78d6ccd1b4654a9dd9c9041b657478ab/inst/extdata/penguins.csv) · [Qwen 模型修订](https://huggingface.co/Qwen/Qwen3-0.6B/tree/c1899de289a04d12100db370d81485cdf75e47ca)']
 out.write_text('\n'.join(title)+'\n');(score_dir/'coverage.json').write_text(json.dumps(groups,indent=2,ensure_ascii=False)+'\n')
if __name__=='__main__':main(Path(sys.argv[1]),Path(sys.argv[2]),Path(sys.argv[3]))
