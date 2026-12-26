# 保护版两 token 边界：实际图表和数据

图表仅使用九份SHA固定的实际JSON，完整比较原v1与新保护版，全部16行保持原索引。不执行模型或新的科学求解。原v1第12行top1失败保留；新保护版实际greedy为[285,0]，16行top1全保持，完整词表最大漂移2.86102294921875e-6，最大绝对ΔNLL为7.862197293206918e-8。

## 图1：完整输出和保护

`protected_two_token_outcomes.png`及同名SVG含四幅图：A为两个版本真实两步完整词表margin与固定0.5门；B逐行保留top1状态，突出旧row12的13→285；C为新保护版每行完整50304词表的最大logit漂移与固定1e-5门；D保留全部16行有符号NLL变化，用symlog轴，±1e-9内线性。D虚线是新保护协议的±2e-5一致性门，没有给旧实验补写新gate。

## 图2：安装残差与成本

`protected_two_token_numerics_and_cost.png`及同名SVG展示F64提案和RN32有效增量的总/目标/保护等式残差、两次实际提案范数和新实验四种嵌套计时。安装残差增加完整呈现，实际目标与保护门仍独立通过。范数是观测值，本图没有追加求解或验证真实数组上的投影能量恒等式。

0.306202735秒是F64全词表参考读出+Gram+solve阶段，不是纯18×18 solve计时。main 11.696433977秒截止末次主JSON序列化前，launcher 12.605401056秒，outer 12.889155113秒。这些范围嵌套，不能相加。首次启动意图记录physical v7仍活跃，因而不能用于训练加速或旧新版速度比。

## 数据与复核范围

- `PLOT_DATA.json`：九份来源SHA、完整对照数值、逐行数据、计数、状态和计时口径。
- `run_comparison.csv`：旧v1与保护版并列指标。
- `protection_rows.csv`：全部16行标签、top1、NLL、旧winner margin、EOS和保护logit漂移。
- `target_steps.csv`：两个版本共四次实际greedy决定的竞争logit与margin。
- `timing_scopes.csv`：嵌套时间和不可作速度比较标记。
- `AUTHOR_RECOMPUTATION.json`：作者JSON身份、聚合代数、恢复和计数检查；未读取NPZ独立重算。
- `FIGURE_MANIFEST.json`：图、数据、脚本及来源的精确SHA与字节数。

这些上下文均为此前曝光的calibration，不提供fresh holdout、旧连续log-prob目标达成、全LLM最优或历史权重恢复结论。独立实际数组复核在其单独署名材料中报告，本图不冒称已完成该项复核。
