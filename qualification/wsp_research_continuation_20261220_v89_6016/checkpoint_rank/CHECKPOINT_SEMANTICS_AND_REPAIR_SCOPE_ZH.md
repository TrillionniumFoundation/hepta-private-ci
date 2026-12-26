# 从真实参数包到可编辑语义：Pocket4 与解析 Neuron 的接合边界

## 当前包具体承载什么

本次只读来源为已保存且与最近 Pocket4 file_info 相同的 `94a8a227…880ee0` adapter，以及其绑定的 `model_source.py`、`resident_model_source.py` 和 Laya `common_source.py`。这份 adapter 有 6 个 F32 张量、2,379 个因子参数；它是冻结 Laya 底座上的三个局部适配器，不是把 Hepta Neuron 的六类解析状态模块逐个存成同名张量。[参数及源码绑定](PROTOCOL_FROZEN.json)、[实际秩诊断](RESULT_REPORT_ZH.md)

| 实际路径 | A / B 形状 | 修改的有效坐标 | 可直接归因的功能 |
|---|---|---|---|
| `model.scorer.1` | 2×768 / 4×2 | 原 768×768 线性层的前四行 | option marker 的局部隐藏变换，随后进入 GELU |
| `model.scorer.3` | 1×768 / 1×1 | 最后一行标量读出 | 每个 option 的标量分数 |
| `model.act_head.2` | 1×64 / 2×1 | 2×256 最后动作层的前 64 列 | ACT 与 ESCALATE 的两种输出 |

这里的两种动作明确是 ACT=0、ESCALATE=1。resident PROFILE 写明目标是冻结父答案是否正确，并把 `action_target_is_trade_permission` 设为 false。不能把它们仅因输出维数为 2 就解释成 Call/Put、BUY/SELL，或称修改这个头已经修复了金融双通道。[绑定 resident 源码身份](PROTOCOL_FROZEN.json)

current manifest 另记录 ACT 输入为 `LEGACY_RAW_CAUSAL_QUOTES_V1`，输出为 `FROZEN_TRAIN_ONLY_ACTION_TEMPERATURE_V2`。这两个训练接口的语义应与参数形状共同传入编辑任务，不能由张量名或数值大小猜测。机器可读摘要保留在 [SEMANTIC_ATLAS.json](SEMANTIC_ATLAS.json)。它是针对这份固定源码的人审映射，不是任意网络自动可解释性的实验证据。

## 为什么改 PRICE 会影响 ACT

绑定的 `DecisionModel.forward` 先产生 marker 分数，再以它们的 softmax 构造四个动作特征：top1 概率、top1−top2、归一化熵、有效选项数。四个特征与 pooled hidden 拼接，进入动作头。因此 scorer 修改会改变 ACT 的输入，即使动作头权重本身不变。

```mermaid
flowchart TD
  A["状态与选项文本"] --> B["冻结 encoder 与 typed head"]
  B --> C["marker：LayerNorm → scorer.1 → GELU → scorer.3"]
  C --> D["option logits"]
  D --> E["softmax、概率差、熵、选项数"]
  B --> F["pooled hidden"]
  E --> G["act_head.0 → GELU → act_head.2"]
  F --> G
  G --> H["ACT / ESCALATE"]
```

源码还对 logits 使用 `detach()` 后再计算这四项特征。detach 只切断该处训练梯度，不切断前向依赖。因此，“ACT 训练没有把梯度传回 scorer”与“scorer 编辑会改变 ACT 行为”可以同时成立。单独改善 PRICE 损失而未核 ACT 变化，确实存在遗漏的端到端通道；但仅从这条依赖不能推断某个具体退化样本已经由它造成。

原适配器 forward 明确执行两次线性乘法，再加到 base 输出的指定行／列，没有隐含 LoRA 缩放。因子 L2、实数 BA 的 L2、真实 F32 有效权重预算和最终动作改变是不同量。当前 profile 的预算按有效 pretrained 权重而非因子范数计算，层相对上限 0.005，全局上限 0.0025。

## 六类目标应该怎样定位

| 用户要求的模块 | 这份 checkpoint 可以直接检查的部分 | 仍须提供的语义接合 |
|---|---|---|
| 状态表示 | 文本序列、截断规则、固定 encoder/head、marker 特征和可编辑 scorer | 明确解析状态如何编码为输入；检查输入丢失或别名，再确定头编辑是否足够 |
| First-Passage / Reset | 当前三个 adapter 没有独立的已绑定 reset 参数接口 | 在实际动力学／控制器中绑定吸收、重置、费用与状态分布，不能把任意 scorer 行命名为 reset 电路 |
| Call / Put | option 分数可以服务选择任务；ACT 两输出的意义已明确 | 需要真正两通道的 payoff、共享状态、对称关系与调用位置；ACT/ESCALATE 不能代替它们 |
| Belief | logits、概率和置信特征可以观测 | 需区分判别置信、金融信念状态和 Neuron 的 49 参数 Belief 头，三者不自动等价 |
| Continuation Q | scorer 可改变当前选项排序 | 需要绑定未来转移、终止支付与 Bellman 目标；局部 option score 不自动是 continuation value |
| NDU 价值控制 | current manifest 的局部目标、原实际调用及费用能审计 | 需要注册根分布、完成要求、风险与运行成本，并把候选自身访问分布纳入端到端验证 |

上述“尚未绑定”是这份已审 adapter 接口的范围，不是对整个 HeptaTrader 仓库不存在相关模块的断言。主分支 Neuron 的 147/49/196 参数实验与 Pocket4 的 2,379 参数适配器各有真实身份，结果不能互相冒用。

## 编辑前的两个结构问题

第一是表达范围。本轮四列证明已经排除了 rank≤3 对指定 ACT/PRICE 实数层响应目标的精确实现。若坚持该子目标，应该显式使用 rank4 新族，并采用同容量训练对照；若保持现有 rank2，则目标应直接写为允许误差的实际质量约束。[严格证明及弱误差界](RESULT_REPORT_ZH.md)

第二是表示别名。设可编辑头只能看到固定表示 φ(x)。若两个输入有 φ(x₁)=φ(x₂)，那么任何确定性头 hθ 都有 hθ(φ(x₁))=hθ(φ(x₂))。要求它们输出不同的确定答案时，头部权重编辑无法同时满足。若该等价类两种标签的总概率质量为 p、q，任何单一确定答案至少错 min(p,q) 的质量。这个一般结论说明应先查表示，不证明当前 72 行存在这样的冲突；本轮未做新的碰撞搜索。

## Agent 可执行的编辑意图

每个意图应绑定底座、adapter、源码版本、profile、张量掩码、前向算序、输入及目标含义，并声明修复层级：层响应、完整输出、策略动作或根分布目标。只有对应层的测量完成，才更新该层状态。

具体到本次，HIA 的单字事务与 3,072 字工件验证处理的是隔离 rank4 参数体。原 rank2 loader 未修改，运行时的参数字往返不自动构成完整模型或 NDU 验收。以错误语义编辑得再精确，也不会自动修好目标模块。

本次输出的 atlas 可以作为后续编辑意图的静态输入；当前尚未宣称 HIA 服务已经强制执行该 atlas，也没有把分析脚本列为 HIA 原生算子。
