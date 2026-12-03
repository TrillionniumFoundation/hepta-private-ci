# Weight-Space Programming：2026-12-03 UTC 的原始来源增量核查

观察时间：2026-12-03 00:51:31 UTC。只读检索与源码检查；新作者模型复现、Hepta 前向、参数更新与云提交均为 0。本文件不覆盖、更换此前复现所用的任何仓库快照。

## 新定位并核实的论文

[Neural Engineering with Weight-Space Programming: Efficient Tabular Predictors Built by LLMs](https://arxiv.org/abs/2612.01168)，Janis Zenkner、Christian Bartelt、Markus Herre、Mihail Birsan。官方 v1 提交时间为 2026-12-01 07:25:14 UTC。摘要称 CoreTab，正文称 CoreWSP；本记录保留作者的命名差异。[官方全文](https://arxiv.org/html/2612.01168v1) 标为 CC BY 4.0。

**Primary-paper facts, compact audit:** The agent constructs preprocessing and sparse ReLU networks from training data, rather than repairing a fixed pretrained checkpoint. Its maximum twenty development rounds precede a locked test evaluation. The same-architecture Adam control uses three seeds, learning rate 0.001, up to 20,000 steps, development early stopping, and an additional fixed-sparsity variant. The paper reports construction of 120 networks taking 80.5 hours, 26.1 million output tokens and $1,224 at list price; median construction is about forty minutes and $11. Its limitations contrast that with about 2.3 seconds of gradient training for a distilled student. Reported inference speedups therefore do not measure cheaper construction. Author code was not located in the checked paper links and bounded author/title searches. This is a literature audit, not an implementation or benchmark replication.

### 对当前研究的含义（本分支推论）

应比较的总资源量是构建、验证以及后续部署之和：C_total = C_build + C_verify + N·C_infer。同质量、同成本单位下，只有推理差额随 N 积累足够大，才可能抵消更高的构建成本。跨 CPU/GPU 的时间比不能直接代入这个总成本比较，Agent 推理的资源也不能被记成零。

允许重写表示和架构的构造问题，与当前固定表示、共享 Q 权重和原参数球的编辑问题不同。外部论文的正结果不取消 Hepta 的原保护域约束；其训练对照也不替代我们自己的同半径 SCAN 对照。后续若取得作者完整模型、特征配方及 split 身份，才具备复现该具体基准的必要输入。图中经过舍入的示例权重不足以恢复原实验。

## 原有关键来源的版本与可用性复核

| 来源 | 当前核实身份 | 本轮能确认的范围 |
|---|---|---|
| [FWSP](https://arxiv.org/abs/2611.34612) | v2，2026-11-27 13:43:16 UTC | 官方 abs 的版本未变。作者给出的 `synsis/weight_space_programming` commits API 本次仍返回 404；本次没有取得作者实现，不能因此断言它从未存在。 |
| [Moreira/Lumburovska OpenWSP](https://arxiv.org/abs/2611.36676) | v1，2026-11-26 21:59:49 UTC | [官方 repo](https://github.com/MoreiraP12/OpenWSP) HEAD 仍是 `e2e6ba0828730b006d80764fe922c226f7729013`，2026-11-30 21:35:03 UTC；releases 返回空列表。与上一轮已审完整 tree/README 的身份相同，未取得新的 fine-tune 权重或 Agent harness。 |
| [Edits Without Abilities](https://arxiv.org/abs/2611.39858) | v1，2026-11-29 16:47:59 UTC | 论文仍不是“12 月 1 日 v2”。[作者代码](https://github.com/misraj-ai/wsp-vlm) 的最新提交 `0f800bf2bb292cef4040d00bb440da5da5e86e21` 是 2026-12-01 10:57:28 UTC；提交说明与实际 diff 表明其新增 Baseer/Qwen2.5-VL 配置和盲测/样本选择设施。代码变动不等同于论文新增的实验结果。 |

## 必须区分的同名仓库

`MoreiraP12/OpenWSP` 是上述 152-task benchmark；[openwsp/openwsp](https://github.com/openwsp/openwsp) 自称独立复现 Sparks，最新提交是 `8d09276736034f6874bb40e7019247c9541a5551`，2026-11-04。后者的 harness 不能作为前者已经发布 Agent harness 的证据。

检索还出现另一个同名 `avivhadar33/coretab`，未取得它与上述 CoreWSP 作者的绑定证据，故不把它作为新论文的官方实现，也不改用它来冒充复现。

## 来源与证据边界

完整原始 API 响应、官方 arXiv 读取结果及受限检索结果保留在 raw/；SOURCE_STATUS.json 给出精确 URL、提交、版本与本轮动作范围。搜索结果中的镜像、聚合站和相似名称只用于发现线索，论文事实以官方 arXiv 为准，版本/代码状态以作者仓库 API 为准。

本次有限检索不能证明不存在任何更晚论文、其他 mirror 或私有发布。本次已经定位新的原始论文，之后没有为获取正结果替换既有科学输入、重跑旧实验或调用模型。
