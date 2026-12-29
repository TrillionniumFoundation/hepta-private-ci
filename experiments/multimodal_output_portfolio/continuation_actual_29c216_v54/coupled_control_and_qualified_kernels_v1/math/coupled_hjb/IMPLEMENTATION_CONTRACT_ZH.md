# 从联合状态到 NDU 备份的实现合同

## 1. 语义身份先固定

该接口的模型身份是“共同场景下同时执行的多路输出控制”。它与 c886 的 \(p_a=\sum a_mK_m\) 随机 kernel mixture 为不同模型。可以保留同一效用形式、固定质量读数和费用尺度作对照，但不能据本稿把两个不同受控转移的数值称为同一旧实验的改善。

每次运行输入应绑定：源 manifest、初态/encoder 版本、实际条件 law 版本、终端 hard readout、完整费用表、时间尺度、可行动作/路由/提交 mask、终端 reset 约定、父状态与 prefix owner。

## 2. State / action / conditional event

State 必须包含四路 latent、Hepta cell 记忆、剩余资源预算 B、已提交前缀 P、剩余 reset rank k、模型时间 t，以及未被这些项充分概括的共享外生历史。父状态所有字段必须从真实当前 parent 来，不允许每次 flow 用原始输入重新初始化并称为动态控制。

Action 至少为：

- mode = flow / Stop / reset_commit；
- alpha 为真实非负份额，归一和为一；
- route 为合法路由；
- 对 flow：实际 drift / diffusion / running resource rate / running payoff；
- 对 reset_commit：完整提交对象、资源扣除、固定费用、目的地和 k→k−1。

Conditional event 提供完整有序 joint scenarios，含 event_id、p_i、xi_i、同一 theta owner 与父状态身份。噪声均值/协方差必须为相对该条件信息集的矩，而非无条件训练统计。每个 scenario 同时生成四路下一状态，事件顺序不得按 modality 重排。

Flow 只更新连续状态坐标；本稿中的 P 必须保持。真实 codec commit 或其他 O(1) 跳变通过另一个明确的干预/跳跃合同实现。每个分支检查实际预算及状态域；不能仅检查条件均值预算。

## 3. Forward 的最小完整记录

每个 flow row 的原件至少包括：

1. 真实 parent state、theta owner、action、event law、h、beta、rho、lambda。
2. 对每个 event：共享 xi、各路原始增量、组合后的完整 next state；同一 event 内的 cross-modal 对应关系。
3. 实际预算 B_before/B_after、running resource rate、完整费用和 h 缩放方式。
4. continuation 值向量及其来源；若来自固定策略，所有 lower rank 用该策略自己的值。
5. 完整 p、均值、方差、实际 q、若有截断则完整 active set/阈值/KKT；不能用未验证的负 q 旧式代替 G+。
6. G+、running payoff、F_h 输入/输出和误差界；每个数值值域/舍入门使用实际执行格式。
7. Stop、reset 和 flow 所有合法选项，最终选择及 tie 规则，拒绝控制原件。
8. 本次成功或失败的完整来源、预算/进程记录、保存边界。

不能用四个随机 kernel 标签代替第2项。若真实份额没有改变同场景物理增量、资源使用或质量曲线，这只是 action metadata。

## 4. Reverse / training 的配对接口

固定 p 时：按 THEORY (9.1) 保存 q 乘 continuation 参数导数，以及 q 乘状态 Jacobian 的路径项。theta 同时改变实际连续份额时，其 chain rule 只计一次。

训练 p 时：另存 law 切向梯度 g 与 dp/dtheta，或 softmax 的 \(p_i(g_i-\bar g)\)；不得把 q 当作 law 梯度。截断时 q_i=0 也不能跳过该 logit 的 law 项。

Flow 返回完整 F_h′ 分母、running payoff/费用的参数项。Reset 保存 lower-rank 目的地、映射导数和固定费用导数，不加入虚构的 flow 折扣。所有模态、state、rank 共享参数的贡献写到同一个 owner；不可用互不一致的局部 theta 组合成一个“共享梯度”。

需要分别保存 fixed-policy、reselected-control 与实际部署值：对 hard argmax 不直接做普通导数。硬 decoder 没有导数时，这条 smooth path 不能凭空变成真实 hard quality 梯度；可采用明确可微生成 law 的 score 路径，但必须包含完整 recursive adjoint，并保留真实硬端点接受。

## 5. 预算、终点和费用

主合同在 T 禁止 reset，所有 rank 的 terminal 值来自同一 g_T。每次 reset 的 k 严格下降，目的地预算不负；每次 flow 的时间严格前进，所有场景预算合法。固定调用费用不得通过增加网格数摊薄或丢掉。

running fee 是 \(h c(u)\)，固定调用 fee 是离散干预费用；如果真实系统每个模型调用固定收费，应保持这种收费事实并选适当离散/impulse 模型，不能只为得到有限连续极限更改旧费表。

## 6. 训练和接受

一轮至少分开：

- 参数/策略 proposal；
- 同一目标下完整固定策略值；
- 全控制近似和其误差界；
- 真正候选 hard endpoint。

只有新部署目标下界高于旧部署目标上界才 ACCEPT。若只得到区间重叠、零净收益或费用盖过质量收益，必须 HOLD。任何“最优控制值提高”结论另需旧最优值上界，不用旧部署的低值偷换。

合成 nu 的外层 expectation、确定 encoder 初态和内部初始 G+ 是三种不同目标。接真实 encoder 必须增加状态充分性/抽象误差及数据来源合同；本包不提供这些未验证量。

## 7. 静态可判别项与必须实际执行项

静态证明可以核对：完整分支语义、费用缩放、rank 下降、符号/支持条件、解析导数、局部余项和合法参数域。

真实运行仍须取得：所有实际 next state、真实 codec/质量、实际资源收费、共享 theta 反向配对、端点值界、完整 reader 和外部法则/encoder 误差。不能只看 manifest 或几条摘要就把后者记为完成。

HIA 仅承接已经固定语义的有限算子与预算核。support2 资格不能自动涵盖新值核、梯度、连续解或多模态 generator。

