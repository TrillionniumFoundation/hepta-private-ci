# 真实有限 catalog 与正流 NDU actor：接口草案

状态：只完成源码与 AST 检查，尚未运行 Torch、构造 catalog、采样任何神经路径或派发 provider。既有 dynamic root-success、proper-pair 和 temporal 研究的封存源不变。

## 所要关闭的缺口

此前 fixed-terminal root-success 计算的是完整数据 law 下的一个终值目标。这里另建有限条件世界：按模型实际可见的完整公开输入分组，精确保留原 case 质量，再以 fresh 条件 target 和真实媒体构造每次叶查询。由根代理的新 virtual-root engine 组合成两个或更多内容层的正即时效用递归。

目标为：内容层 $i=\beta=1/2$，终端 $G=1+k(Y,T)$，虚拟数据根 $i=0,\beta=1$。它是明确的偏好控制目标，不能声称严格 proper 分布学习。对真实 canonical text/media 先计算 $1/(1+k)$；本首版不做 text RB，也不复用 proper-pair 的先平均 kernel 接口。

## 两个新模块与不变量

`finite_public_catalog_v1.py` 对每个完整 qualification case 调用原 source 与 tensor_task。它保存 target、实际 public tensor、完整 typed bytes 和源 receipt。编码包含完整 key、dtype、shape、坐标顺序以及数值字节；正负零也保持原样。Hash 只找到候选桶，完整字节相等才合组，实际 hash 冲突拒绝而不静默合并。

每 case 原质量为 $1/N$。同 public 下有多个 case 时，按这些原 case 等质量抽 posterior member；重复 target 保留其所有 case 质量。类顺序仅由完整 public bytes 排序，生成 state 和 seed 不包含 source/member/target identity。目录里真实碰撞及混合 posterior 数量必须在执行后报告，草案不假定它们存在。

`native_catalog_callbacks_v1.py` 只给 engine 提供原生回调，使用固定 sampled generator、完整 full_public state 和 last-layer actor。模型、actor first layer、critic 都冻结；只有 actor last layer可构建诊断梯度图，0 optimizer。每条 content transition 使用全新 action/core owned streams，每次 leaf 使用全新 emission/posterior-target streams，接受 coin 又用独立 owned stream。所有流绑定 study/estimate/global call ID、role 和公开输入 identity，不绑定 private target/member 或评分。

| 回调 | 读取 | 返回与保存 |
|---|---|---|
| `sample_public_root(call_id)` | 原 class 质量、public tensors | 新 engine 的 PublicRoot 包含不可变 Prefix，虚拟根无 actor token、没有 private member draw |
| `proposal(prefix,call_id,outer)` | 完整 native prefix、固定 unit credits、fresh action/core streams | 原 610de Proposal；只在 outer 时返回 detached actor score token；原 policy、解析 score、trace、state、RNG 全保留 |
| `leaf_probability(prefix,call_id)` | 终态输出 law；生成完成后评分器读取 posterior | 真实采样 text 与 PNG/PCM/APNG/readback、fresh target、kernel、reciprocal、所有原件和成本 |
| `coin(p,call_id,role)` | 已记录 binary64 概率、独立 acceptance stream | 原 exact binary-rational threshold coin 与完整 RNG 状态；不声称 finite PRNG 严格独立 |
| `terminal(prefix)` | depth 与固定 horizon | 仅固定边界；无 learned STOP、verify 或外部 target feedback |
| `emit(event)` | engine 全事件 | 连续 sequence 原样保存，不丢 inner/rejected 成本 |

Root 已实现 `GlobalDataRootSampler(...).sample_global(horizon)`，其 virtual class draw、全部内部 oracle 与接受 class 后的 fresh 内容 outer 使用同一 primitive counter。当前 native 草稿已绑定新 `1d1a11e7…` PublicRoot 类型，并保留旧 `610deeb3…` Proposal；这两个接口没有混为同一模块。实际 native 资格仍未执行。

## 原始记录与费用

Catalog 独立保存每 case 的完整原输入与源构造记录，并报告实际 constructor 数量。每个估计独立保存全部 `EVENTS`、`STREAMS`、`QUERIES` 和 `COINS`，包括未被采用的 proposal、内部 oracle 查询和失败 prefix。query ID 在所有 root/content/leaf 间唯一；RNG 使用键 `(call_id,role)` 不允许复用。所有 content state 的前后完整 digest 守卫确保 branch query 没有修改原 prefix。

Engine primitive 计数与 native 成本分列：class draw、encode、content proposal、actor score、autograd、实际 core 调用及完成次数、leaf/emission、posterior target、codec、实际四媒体文件、kernel 和 coin。虚拟根也有 encode 成本；不能把它当零成本或把内部 accepted future 免费复用成最终 future。真实 CPU/wall 仅记 ledger，actor 的 observed clocks 固定，防止 private scoring 时间成为信息通道。

`seal_trace()` 只证明 callback 原件与模型/RNG未改；总资格仍须检查 engine outcome、单一全局 cap、全部原件、原 provider ledger 和 outer-only 梯度。

## 建议最小人口，待根代理定稿

建议先固定 source IDs 0..15 与全部 15 个非空 modality subset，构成 240 个完整 qualification cases；全部枚举，不按目标或结果筛选。此建议尚未运行，也未成为正式协议。若另选较小 catalog，同样必须完整预声明并保持原每 case 权重。

原生资格建议四个已有祖先、每祖先两个独立估计，固定 H2，每估计一个总 primitive cap R64，0 optimizer。每次估计最多 64 次 class/content/leaf 合计调用，最坏媒体文件数 256（不是预期次数）；每 ancestor 两估计的完整上界分别登记。具体 R、horizon、seed、runtime 和任务资源须在执行前封存。现有三研究的 native 通过不能代替新 oracle、virtual root 或正流 actor 资格。

必要准入包括：完整实际 catalog/质量；原公开输入分组；每个未复用的未来 stream；原 state 不变；真实 media/text/readback 与先 reciprocal 后积分；outer score 的解析与 autograd 对照；完整 inner/rejected/virtual primitive 计量；模型/flags/None accumulated gradients/global Torch RNG 不变。新的 sampler hard cap 给出声明的截断估计量及其相对原目标梯度的偏差界；尚未证明它本身是某个 scalar 目标的梯度，不沿用 whole-root N cap 的共同缩放、同最优点或 ΦN 结论。普通异常必须保留并失败，不能改称数学 cap。

样本数仅供接线、条件 law 与有限运算资格；不估总体方差、不证明性能改进、不打开 TRAIN/DEV/TEST，也不声称已找到全局最优多模态策略。
