# 94a8 checkpoint：实际冻结图与 Hepta Neuron 组件边界

观察日期：2026-12-17。此记录只描述已恢复的原 checkpoint 和已逐 SHA 验证的代码，不把另一套 cfd resident 的配置身份当成此图的部署证明。没有修改生产模型、训练进程或交易服务，没有执行新的模型 forward、优化或 quality evaluation。

## 绑定身份

| 对象 | SHA-256 |
|---|---|
| source adapter，9,988 B | 94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0 |
| configured parent adapter，9,572 B | 52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73 |
| 原 budget m1，9,988 B | b108884bf1d49f80108be2beb8125babba8a38221735f2cf22a723e7d2bf625b |
| common.py | 09367ede4c900fba2116e3dfdfe857dce63aa717e773b63f91051a1bc1191e7f |
| model.py | 64bfa801f4d98c795f64d76fedea70c377b5b9225a26d73c426893e5338be29d |
| resident_model.py | 5d4c0dc65fd5b765f4f01e949220854a352ef5cb2e984e5551d2470ec4f34cdb |
| financial_value_profile.py | 780a2bc4bb2954105bfe06fbae40903e4940e10325ab5f250b3cf4fb80672018 |
| 原完整 profile_snapshot.npz | 50ec76539118f5e666b58d4387616c8a85261660a396d06ee915b8a3e153254e |
| 原 4 个已使用训练态缓存 | 5488195934446041204128ac980b75dbe1a17e8a3133065b531cfc71674c9331 |
| 从原 snapshot 逐字提取的 parent scorer.1 前四行 | 34626e8002429816a0ed25d62edb1598867660fe81e0cce4092f5d35dedc22d4 |

完整 profile 是旧实验留存的 Torch CPU capture，不是本次重新运行模型得到。新提取仅解包 NPY 的既有 F32 字节，原 parent 四行 shape=[4,768]、12,288 B。完整 source/parent A1/B1、A3/B3 均已恢复；两者 B1 的 8 个标量及 B3 的 1 个标量全部有限且非零。此事实本身不构成所有允许 factor gauges 的数值范围界。

## 闭合的冻结模型调用图

`TradingDecisionCell.forward` 直接调用已加载的 `DecisionModel`。该模型由 mmBERT encoder、qtype embedding、两层 typed transformer head、marker gather、scorer 和 ACT head 组成。scorer 是 LayerNorm(768) → Linear(768,768) → GELU → Linear(768,1)，产生每个 marker 的 PRICE logit，再将无效 marker 掩为 −1e4。

ACT 不是独立于 PRICE 的常量支路。common.py 的实际数据依赖为：

1. `p = softmax(logits.detach())`；
2. 取 `top1`、`top1−top2`、归一化 entropy 和 `k/255`；
3. 将这四项与 `h[:,0]` 的 768 维 pooled representation 拼接；
4. 执行 Linear(772,256) → GELU → Linear(256,2)。

`detach()` 阻断反向梯度，不阻断前向数值依赖。因此 PRICE raw-logit argmax 不变，不推出概率不变，也不推出 ACT 输出、ACT 决策或 NDU 不变。实际 ACT 标签是 frozen-parent answer correctness：ACT=0，ESCALATE=1；其名称与实现都不是 BUY/SELL 或 Call/Put 双通道。

## 所请求的六个组件与此 checkpoint 的对应关系

| 研究组件 | 此已审图中实际对应 | 当前可编辑性与缺口 |
|---|---|---|
| 状态表示 | encoder + typed head + marker hidden + scorer 的 LayerNorm/中间表示 | 当前 adapter 只触及 scorer.1 的前四行；encoder、typed head、LayerNorm 全冻结。不能把四行头部编辑称为对全部状态表示的修复。 |
| First-Passage / Reset | 此闭合 forward 没有显式 first-passage 或 reset 算子 | 需要另核外部标签、市场过程与 policy/replay 调用；不能在此六张量 adapter 中虚构对应参数。 |
| Call / Put 双通道 | PRICE marker logits 与 ACT/ESCALATE 两类输出 | ACT 两类语义不同；不能把 ACT B/A 张量当 Call/Put 权重。 |
| Belief | 通用 hidden representation；没有此图内显式解析 belief 更新节点 | 不等同于 Hepta Neuron 解析 belief 算子；整合边界需另证。 |
| Continuation Q | 此图输出 PRICE logits 与 ACT logits | 没有显式 continuation-Q value head 或 Bellman continuation operator。 |
| NDU 价值控制 | 此图的 ACT loss 是 correctness CE；另有独立 financial value profile 文件 | 单凭其文件存在不能证明被此 forward 或当前生产调用；NDU 的定义、控制器和端到端收益必须在外部研究/策略路径核验。 |

这些“没有”只针对上述逐 SHA 审阅的闭合模型图与训练 mask，不声称整个 HeptaTrader 系统没有相应外部策略或研究实现。

## 真正的参数化与浮点边界

scorer.1：A1=[2,768]、B1=[4,2]，仅 rows 0..3；scorer.3：A3=[1,768]、B3=[1,1]。ACT 最终层只在 cols 0..63 加 rank-one adapter，A=[1,64]、B=[2,1]，两输出为 ACT/ESCALATE。不存在额外 alpha/scale 乘子；源码直接使用 B@A。

实际 forward 是 `base(x) + linear(linear(x,A),B)`（scorer.1 用 index_add 到四行），而 norm_report 用 F32 合并矩阵 `base.weight+B@A` 后，以 configured-parent 的完整矩阵为中心，F64 计算每层 0.005 和全局 0.0025 的 AND 门。有效矩阵范数与 factor 中间幅值不是同一个约束。保持 B@A 不变的 gauge 变化仍可改变 unmerged F32 中间量；不能由实数合并算子的外包或实际 parent 四行恢复，直接推出整个可训练 factor profile 的 FP32 不变。

## 已恢复缓存能支持什么

4 态 NPZ 含 post_ln_z、parent_hidden [4,7,768]，source_hidden_first4 [4,7,4]，base 四行 weight/bias、base output weight/bias、parent/source logits/probs [4,7]。这是已经用于旧实验的训练态，既不是新 holdout，也不含完整质量标签或 NDU 轨迹。

它**不含** pooled h、act_head.0 的 weight/bias、ACT logits。完整 profile NPZ 仅有八个矩阵/向量：parent/source 的三个可训练层有效矩阵，及 base_output/bias；没有补足上述 ACT 输入。故当前仅能核对 PRICE 头部的旧缓存算术、实际 merged 父球心与 factor 身份，不能据此重新报告 ACT 质量或真实交易收益。

## 当前部署身份的后续核对

本轮后续已把当前进程角色、wrapper/original 配置、guard 的 import 路径验证、resident_launch 与 resident_train 调用链对应起来，见 CURRENT_SERVICE_MAP.md 和 SOURCE_BINDINGS.json。trainer/evaluator 入口仍绑定旧 08082 代码，cfd 是 feed/shadow-source 入口；cfd 中另有 model.py=bd6aaa54…、resident_model.py=92757976… 文件，不证明 feed 执行该模型。此处保留冻结 checkpoint 与当前服务的身份区分，也不以守护进程存在冒充当前 optimizer 正在运算或生产模型已加载到内存。

候选目录的当前 metadata 检查发现 114 个 adapter 文件，按 adapter mtime 最近的一项仍为 94a8…；这只证明该已知候选根目录的本次库存结果，不等同于“114 次累计训练”，也不证明当前新输入已执行优化。
