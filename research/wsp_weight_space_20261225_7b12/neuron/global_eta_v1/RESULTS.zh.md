# 真实 E6 第一世界：全 η 最优仍未通过风险预算

**完整276阈值搜索完成。全η最优与旧固定ηteacher的396个动作逐字相同；两law的根PMF也相同。** 它提高mean和研究J，但CVaR都从1.05升到1.17，不能晋升。继续调整η没有在这个世界获得新策略。

这是原第一开发世界、原初始prior的机制实验。learned reference由E6 checkpoint的转移字精确行归一化构成，不声称与旧F64路径逐字同law。没有新世界、Actor、梯度或原E6参数写入。value program属于扩展架构，不是原147/159坐标球内的head修改。

## 已完成的计算与质量

完整396个state+fee节点、437条边只构建一次概率闭包。42次多父路径posterior合并严格相等，实际执行26次33维前向矩阵传播和53次deadline概率dot。原failure/reset、fee和终止调用语义保持。

92种fee产生276个不同loss阈值。旧η先逐值复现full-horizon v3 root0真实prior的全部5个动作Fraction哈希和Q48端点。完整扫描后才选择，所有396动作策略冻结后才数值使用secondary law。每个固定策略的CVaR变分式在终局loss原子取最小，因此有限policy/η最大化可交换；全部阈值完成后得到同一单世界策略域的无约束J最优。选定策略的完整联合(reward,calls) PMF与最大支持值精确相等。

选定η为 `168614770048751371/144115188075855872`。固定严格action tie和最小η tie，没有依据secondary修改策略。

| law | 策略 | mean | CVaR95(loss) | calls | J |
|---|---|---:|---:|---:|---:|
| learned exact | E6 | 0.2136118311 | 1.05 | 7 | −0.1188881689 |
| learned exact | 固定η / 全η | 0.4755737950 | 1.17 | 7 | 0.1130737950 |
| learned exact | STOP | 0 | 0 | 1 | −0.01 |
| archived independent | E6 | 0.2360678232 | 1.05 | 7 | −0.0964321768 |
| archived independent | 固定η / 全η | 0.4773702743 | 1.17 | 7 | 0.1148702743 |
| archived independent | STOP | 0 | 0 | 1 | −0.01 |

这些是显示小数；判断用精确有理数。teacher在两law上通过mean不降、calls不增、J严格提高，但风险门失败。STOP则违反mean门。因此没有新标签通过全部四项验收。J=mean−CVaR/4−calls/100；这些是研究价格，生产计算价格unknown。

secondary使用旧归档conditional F64概率的逐行精确归一化和旧terminal posterior字，没有重新构造hidden independent core。world JSON起始时已解码；隔离保证是策略冻结前不数值使用secondary，并非物理未读或新留出集。

## 资源与独立审计

唯一Colab Tomas任务 `wsp25-7b12-global-eta-real-v1`，science submit=1。科学CPU195.69184647秒、wall214.078252391秒，其中概率闭包15.390495905 CPU秒、276阈值扫描177.128916401 CPU秒。含anchor共277个标量DP、109692个Bellman节点、402481个合法动作值和121049个概率价值乘积。

22件正式工件共2,640,743字节，按远端版本、chunk SHA和完整SHA全部恢复。原runtime在2026-12-25 12:43:54.720248 UTC正式释放。plan前本地编排错误及后续只读传输波动均留回执，没有第二次科学提交。

独立审计验证25件输入闭包、833个概率标量、276个阈值与策略、110484动作字、8个完整PMF。CVaR用loss-knot变分式重算，独立于worker的worst-tail填充；全部指标和预算门一致。审计CPU约0.507秒，新增Actor、矩阵传播、定价DP和世界均0。此前155项合成算法检查、1443编码往返值和4拒绝，以及冻结源码独审均保留。

## 后继约束及范围

父E6的CVaR精确等于最大loss `75660473739824333/72057594037927936`，每条根路径calls=7，即本状态机全域上界。父策略7个结构可达节点没有超cap终止，所有396节点的STOP都安全。

原E6在244个离开父根路径后才可能遇到的节点上有超cap终止动作，不能直接说原396字策略处处属于hard-support域。把这些离开父路径的动作补为STOP，保留全部父路径动作，得到根行为相同的完整可行延拓。这里只做结构可达性与已有PMF检查，没有新模型写入、PMF或候选优化。

下一阶段可以在更强的support-safe域构造最大mean策略，再验证严格J和secondary预算。要求每个结构可能终止loss不超过cap，比原CVaR约束更强；该域的最优不等于原CVaR可行域的全局最优，单世界也不能代替177世界pooled预算。

本阶段没有三预算占用LP、随机化策略类变化、独立泛化证据或新增原生HIA完整电路调用。没有把新解析架构的结果作为同147/159参数域、同预算Adam对照。
