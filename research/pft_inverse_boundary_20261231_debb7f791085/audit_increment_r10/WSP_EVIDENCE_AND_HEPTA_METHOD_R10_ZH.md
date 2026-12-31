# Weight-Space Programming 一手证据与 Hepta 方法衔接

核查日期：2026-12-31，America/New_York。本文件为研发审计补充。作者博客和 arXiv 稿按其实际状态标明；不据此替换待投稿论文的刊出文献要求。

## 一手证据

**原始 WSP 作者报告。** Takehi 等2026-11-02博客展示直接读写权重，在Qwen3.5-0.8B定位循环行为后作局部编辑，报告MATH-500从7.9%到48.1%。语言模型实验允许有预算的forward反馈；对较少循环的Gemma未得到确立的能力提升。这支持研究可诊断机制和修改程序，没有建立任意输入/答案构造全模型的结论。[S1]

**跨任务经验研究。** Hu等arXiv:2611.09382考察16条编辑轨迹、七类任务和两个规模，6条最终保留原权重；开发反馈与留出评估分开，实际存储为BF16，支持集限于Transformer block。作者提醒，相同请求数不等于相同计算成本。[S2]

**可重用程序。** WeightCode的arXiv:2611.25476v2保留构造更新的程序，在其他兼容网络上重新测量并构造更新。主协议允许前向统计和闭式计算，排除若干标签驱动求解及有限差分优化；三个有限差分探索会话另列。其无梯度合同与Hepta带目标约束优化的合同应分别比较。[S3]

以上均为作者报告，本轮未加载其模型或复现其数值结果。

## 从 input/output 到参数构造

已知输入x和期望输出y首先定义输出约束F(theta,x)=y。若观测映射不单射，逆像包含多个参数。FBSDE边界还需明确状态、系数、先验、滤过、成本和参数化；在系数未知时，单有一条过程的端点并不提供全部参数信息。

Hepta现有直接解具有清楚对象：固定特征affine编辑、单读出结构风险和带保护条件的有限凸问题。它们使用原权重、特征、编辑位置、目标与先验，提供可执行的参数构造。端点数据唯一识别历史权重和选出一个满足目标的最优更新，是不同的数学命题。

当前固定证据索引：83c311a的单读出闭式解/inexact PDHG；a70d423的精确affine实际解；31f4fe4e的F32后处理；f7d5baa的真实邻域必要条件；4d6c7774的联合raw保持推导。[R1–R5]

## Hepta cell 应交付什么

| 对象 | 作用 |
|---|---|
| 父模型、张量轴和特征身份 | 确保候选使用预期坐标系 |
| 可重新执行的构造程序 | 换兼容父模型时重新估计方向 |
| 目标与保护条件 | 定义允许的行为变化 |
| 实际存储后的候选 | 核对F32/BF16落地结果 |
| 独立接受与回滚记录 | 把候选筛选接入持久状态 |

这是针对Hepta的设计判断。cell可以并行诊断、构造不同支持集候选、计算局部统计；合并仍须验证同一父版本下的联合约束。局部更新各自通过，不保证求和或平均后通过。单进程串行分块也不能提供多运营商性能证据。

保护点一旦参与搜索，应转为开发约束。新独立留出在候选冻结后评估，失败与弃用候选及其成本完整保留。当前64点联合问题负责分析和修复已曝光失败，不产生fresh holdout证据。

## 最有价值的下一计算

当前F32候选在旧32保护点通过，在另外32个已曝光点的raw门全部未通过。精确affine最优点舍入后，384个存储字与原候选完全相同；重复它的forward不会检验一个新候选。[R2–R4]

新联合问题固定同一teacher位移和范数预算，同时约束64点。对偶下界为

q(Lambda,Z)=<Lambda,T>-epsilon||Z||_1-half||Lambda A^T-ZB^T||_F^2。

浮点搜索只提出乘子；独立有理核验器从原F32位模式重建问题。2q>N才排除原预算；搜索未跨门仍为未决定。可行上界必须直接检查完整更新。原始“答案正确”可另用明确的margin/概率条件表达，但不得悄悄替换本次T。

## HIA与效率

raw-F64 bank4已完成原始输入资格和实际对照，完整路径中位时间约为rowwise的1.51倍和1.45倍；31份来源、结果及成本文件在86bc5043。[R6] 新优化应减少主循环与边界开销，保持原问题、原输出字节及完整成本口径。源码操作数下降只能支持选择优化候选，实际加速需要测量。

一次接受编辑的成本定义为：

C_total=C_editor+C_features+C_search+C_verification+C_storage+C_communication+C_failed。

分别报告实际token、CPU/GPU时间、原始特征获取、网络字节和失败重试。缓存特征的增量成本与首次取得成本分别列出。不同设备的wall和并发等待不直接相加为总算力。

基线至少包括同目标解析固定程序、固定家族搜索、允许时的梯度方法和LLM构造程序。标签、forward、支持集与保护要求不同的比较先明示合同差异。高效去中心化训练仍需多运营商实测：版本一致性、异步冲突、真实通信、跨来源保持及长期收益。

## 来源

[S1] 作者博客，已读实验8及后续失败对照：
https://rikiyat.github.io/blog/weight-space-programming/

[S2] Hu等，arXiv预印本2611.09382v1，已读方法、划分及主要结果：
https://arxiv.org/html/2611.09382v1

[S3] Li等，arXiv预印本2611.25476v2，已读§3.1与附录A.1、A.11相关条款：
https://arxiv.org/html/2611.25476v2

[R1] https://github.com/TrillionniumFoundation/hepta-private-ci/commit/83c311a025fcfb37aa81a824a32546154538db07
[R2] https://github.com/TrillionniumFoundation/hepta-private-ci/commit/a70d423807d68f5ef85ccedc47e8e273e2614922
[R3] https://github.com/TrillionniumFoundation/hepta-private-ci/commit/31f4fe4efcc7a23cd67945cfb1c379ea2855d2c1
[R4] https://github.com/TrillionniumFoundation/hepta-private-ci/commit/f7d5baa217a870ac586a21b01e50467656fed4a4
[R5] https://github.com/TrillionniumFoundation/hepta-private-ci/commit/4d6c7774fa62fb3316d41deef416318e7cb2e2b8
[R6] https://github.com/TrillionniumFoundation/hepta-private-ci/commit/86bc5043cd22515b948acf56a21f9746a5d9fddc
