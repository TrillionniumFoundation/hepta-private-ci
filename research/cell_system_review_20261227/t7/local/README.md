# T7：完整结果、独立核验与实际成本

执行前源码冻结在 `d03960646fbb1b00f2a7a54b13c453dc74e1c603`。
唯一实际执行为本地受限 Linux child：exit 0、无超时、35 个源文件未改变。
HeptaRuntime 的 Colab/Kaggle 资源选择过程见 [RESOURCE_SELECTION.json](RESOURCE_SELECTION.json)：
两个 Colab 计划因占用被拒绝，一个因现有 runtime 不属于本任务而拒绝，
三个 Kaggle readiness 均为 HTTP_ERROR。没有接管既有 runtime 或重复未知执行。
本次没有新增云端科学执行。

## 完整原始数据

- [t7_local_raw_results.tar.gz](t7_local_raw_results.tar.gz)：395,807 字节，
  SHA256 `c9c9388edc57fe4f103e741309e25ca2347248d08c224566399afde37cb70f2b`。
- [ARCHIVE.json](ARCHIVE.json)：18 个成员、源冻结身份与打包说明。
- [RESULT.json](RESULT.json)：全部 24 族及三种方法的原始结果。
- [EXECUTION.json](EXECUTION.json)：原 runner 的实际时间、限额和结束状态。
- [package_local_results.py](package_local_results.py)：只读收集全部原始文件，
  增加两个明确标识的源副本和逐成员摘要；不生成模型样本或云端回执。

所有 72 个 fit 和原生 journal 在 assessment 生成之前完成保存。
每个 fit 最多 48 候选、全实验最多 6,912 次 scalar native 调用。
实际为 2,229 候选、4,458 次原生调用，integer oracle 不一致数为 0。
初值、种子、数据规则、接受阈值和原生 image 均与事前方案一致。

| 方法 | 接受／拒绝 | 原生调用 | 未用候选上限 | fit CPU 秒 | 平均 assessment 增益 |
|---|---:|---:|---:|---:|---:|
| fixed_unconditional | 1,152／0 | 2,304 | 0 | 16.329904 | 9.187117238123e-7 |
| fixed_monotone_gate | 176／24 | 400 | 952 | 2.993008 | 9.227956767197e-7 |
| monotone_backtracking | 205／672 | 1,754 | 275 | 11.933067 | 9.235647076788e-7 |

全部 24 族都触发“拒绝后缩步继续接受”，并满足原机制判据。
自适应相对固定门、无门固定步长的 assessment 比较均为 24 胜、0 负、0 平；
对应平均差值为 `7.69030959085464e-10` 与 `4.852983866542685e-9`。
差值正号经过独立有向区间确认。完整目录不构成未知真实任务总体的随机样本。

无门固定步长保留 496 次按原阈值记录的接受后下降和 960 次接受态二周期命中。
两个门控方法的接受态下降、重复和二周期均为 0。
自适应提出过 136 个按原阈值记录的下降候选；所有拒绝和真实耗时完整保留。

## 独立复核

[完整审查](review/hepta-cell-222d-t7-results-review.md)包括全部族、所有对照、
算法与实际计费的核对。数值与类型两项检查绑定同一原始归档，组合结果通过：

- 独立 80 位 Decimal 向外算术与双偏导模型：409,008 项断言、9,300 项区间
  包含、13,734 项普通浮点评分／梯度诊断、2,229 个候选和 4,458 个整数 oracle。
- 381 次实际门控接受均独立满足正方向条件及 Armijo 加精确十进制 `1e-12`。
- 8,916 个 intent/return events 中的 53,496 个字段严格要求整数及 signed-i64
  范围，明确拒绝 bool。额外固定负例也按计划检查。
- 数值复核 CPU 12.269438 秒、wall 12.327919 秒，2,505 个唯一保存 world／参数
  状态；类型检查另用 CPU 0.086096 秒、wall 0.088217 秒。
- 没有导入原 fit/generator/evaluator，没有重新训练、调用 native 或抽取数据。

完整审查 JSON 以确定性 gzip 保存为
[hepta-cell-222d-t7-results-review.json.gz](review/hepta-cell-222d-t7-results-review.json.gz)，
解压后为 2,233,107 字节，SHA256
`1583a74d4579395802147aa6f5dcbcf84ccfee8e8c9e0bc3bd9593f6764de241`。
审查文档中的原 `.json` 名称指解压后的原文件。
[交付清单](review/ARCHIVE_MANIFEST.json)保留各审查源、原计划、执行模式补充、
固定预检、类型检查和组合记录的身份。
原数值检查器 v1/v2 的 `.py` 以 `.py.gz` 原样保存，解压后恢复原执行字节，
不进行源码格式归一化。复现命令显式给出解压后的脚本和计划路径。

## 成本与停止语义

相同最大候选预算下，自适应使用固定门的 **4.385 倍原生调用**，fit CPU 约
3.987 倍。额外平均 assessment 收益只相当于固定门平均总增益的约 0.08334%。
若仅按每次 scalar native 调用收取线性成本，要让该额外收益覆盖调用差额，
单价必须低于约 `1.3631e-11` 个本构造 NDU 单位；这只是保存数据上的条件换算，
不是经济定价或完整生命周期收益证明。

原 runner 记录的 child CPU 为 31.852348 秒、外层 wall 为 32.326832 秒。
child 内部研究计时为 CPU 31.684985 秒、wall 32.104779 秒。
每 fit 计时不包含随后 completed-fit summary 的 fsync，child 总计时包含该成本。
独立复核、打包和绘图成本未伪装成训练成本。

24 个自适应终点的 tied 导数区间都排除零；最后的一格候选都严格改善，
其改善范围约 `4.28e-23` 至 `2.07e-18`，全部小于接受 floor。
因此“最小步拒绝”不等于精确驻点、一格最优或已证明的全局最优。
后续以强凹余量界研究更早停止，作为单独的只读后验分析保存，不能改写本轮终点。

![All retained family effects and actual costs](../../figures/t7_precision_and_cost.png)

[SVG](../../figures/t7_precision_and_cost.svg)、[完整绘图源值](../../figures/T7_SOURCE_VALUES.json)、
[绘图程序](../../plot_t7_results.py)。图表只读取原始归档，没有模型求值。

## 适用范围与复现

这是已知有限 Bellman 模型的一维绑定策略机制实验，jitter 只有三个支持点；
训练与 assessment 出现重复 world 是分布本身的性质。原 NDU forward/gradient
仍在 host 执行，native 只承担冻结的 Q32 标量更新。没有新生产 agentd adoption、
完整 HIA 训练、独立任务托管、七族分化效果或 RSI 的证据。
T6 的全部平局和评估退化、T4/T5 的不利比较仍保留。

只读核验与另行复现命令见 [REPRODUCE.md](../../REPRODUCE.md#independently-recheck-the-saved-t7-result)。
