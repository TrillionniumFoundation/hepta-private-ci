# 延迟信用、状态维度与参数版本：继续闭合 LEARN 的数学缺口

本记录区分三件事：已经有原生证据的历史输入读取；论文支持的候选学习机制；这里独立推导的有限状态、误差和参数版本条件。本文不宣称新的模型收益，也不把数学例子计入训练或原生测试数量。

## 1. 新结果解决了哪一层

Neuron 历史输入候选已经通过 7 项具体门和完整 468 项包测试。其读取接口绑定原 input、checkpoint、runtime owner、当前 witness，并限制当前保留段和最多 1024 条回放记录。这使得读取真实历史数值状态有了可审实现；接口实际绑定的是原输入，Action/Decision 的正式因果配对仍要在上游接通。它返回的 authority 是 DENY_ALL。[S1]

真实历史数值仍然不等于某个目标的导数。原 sparse 递推逐分量计算衰减 trace 加 `drive × activation`，再做 L1 径向投影；其注释把语义限定为 diagonal local-head sufficient statistics。[S2] 时间重建误差与梯度误差必须分开验收。

## 2. 近期研究中值得吸收的具体机制

| 原始研究 | 本次核到的范围 | 对 Hepta 的具体作用 |
|---|---|---|
| Cascading eligibility traces，ICLR 2026 | 已读正式论文的方法和讨论。串联状态把响应峰移向反馈延迟；增加状态可改善其任务表现，但梯度对齐未完全恢复，主要实验是前馈网络 | 可作延迟平滑/近似对照，不能替代原 action 的精确 journal 来源，也不能直接称为 RNN 的完整梯度 [P1] |
| STPx e-prop，2026-11-30 预印本 | 已核 arXiv 原始摘要，全文入口本次未成功取得。摘要区分读出已有短期突触记忆和学习写入该记忆，新增 outgoing synaptic-state 敏感度路径 | 对每个新增内部状态逐项检查导数路径；先复核全文和实际方程，再考虑引入，不凭摘要的任务数字宣告优于当前实现 [P2] |
| Dendritic computation bridges neuroscience and foundation models，2026 | 已读正式全文的状态结构与限制。作者简化生物动力学以保留并行计算；输入相关状态转移及稀疏/分块结构是可计算部分 | 干细胞模板可包含结构化内部状态。内部 compartment 数、外部实例数、七种功能角色是不同维度 [P3] |
| COLA，ICML 2026 | 已核正式会议摘要；本次未取得正文，近似误差假设尚未复核 | 保留为临界动力学候选。O(H) 辅助状态摘要不等于当前 Hepta 已有全局精确信用，不能直接替换生产学习规则 [P4] |

以上都是机制候选或范围限定，均不是 Hepta 已完成的实验。下面是独立推导，不归于这些论文。

## 3. 有限状态不能无条件精确恢复任意旧事件

令一个线性 trace 更新为

\[
z_t=A z_{t-1}+B u_t,\qquad z_t\in\mathbb R^m.
\]

固定更早的初态，最近 D 个标量输入形成向量 \(v=(u_t,u_{t-1},\ldots,u_{t-D+1})\)。当前状态中与这段历史有关的部分是

\[
z_t-z_t^{\rm initial}=H_Dv,\qquad H_D=[B,AB,\ldots,A^{D-1}B].
\]

如果仅凭这个状态，要对所有可能历史精确回答这 D 个位置中的任意一个，映射必须为单射。因此 \(\operatorname{rank}H_D=D\)，必有 **m≥D**。当 m<D 时，选非零 \(w\in\ker H_D\)，两段相差 w 的历史产生相同状态，却至少有一个旧事件不同。输入状态完全相同，任意确定性 nonlinear decoder 也不能补回缺失的区别。在允许历史包含开集时，可以把差异缩小到任意小幅度，因而这不是依赖无界数值的反例。

一个精确有理数例子是两个指数 trace 观察最近三个事件：

\[
H_3=\begin{bmatrix}1&1/2&1/4\\1&1/4&1/16\end{bmatrix},\quad
v_A=(1/8,0,1)^T,\quad v_B=(0,3/4,0)^T.
\]

二者都产生 \((3/8,3/16)^T\)，而最旧事件分别为 1 和 0。三个状态的移位寄存器则能精确保留这三项。这是抽象线性 trace 的有限反例，未构造或执行新的 Hepta sparse 历史。

对非线性有限精度状态，也有直接的计数边界：若每个待恢复事件可以独立取 K 个值，D 个事件有 \(K^D\) 种；所有可见内部状态总共仅 N 种时，精确恢复全部事件要求 \(N\ge K^D\)。必须把计数器、离散标志、摘要及可查询外存全部纳入 N；不能忽略完整 journal 后声称整个 Hepta 丢失了历史。

这一结论不排除任务相关的低秩压缩、有限误差、随机估计或使用外存。应先声明目标：保存所有旧事件、估计某个固定延迟的平滑统计、还是学习有限任务。三种目标没有同一个最小状态数，也没有同一个需要多少种细胞的答案。

## 4. 串联 trace 的时间分辨率代价

考虑归一化的 n 阶串联指数核，延迟变量 S 服从形状 n、速率 α 的 Gamma 分布。对于 n>1，把响应峰固定在 T，取 \(\alpha=(n-1)/T\)。由其矩可得

\[
\mathbb E S=\frac{nT}{n-1},\quad
\operatorname{Var}S=\frac{nT^2}{(n-1)^2},\quad
\mathbb E(S-T)^2=\frac{(n+1)T^2}{(n-1)^2}.
\]

若被延迟的信号在完整所需历史上是 L-Lipschitz，归一化卷积与精确延迟的误差满足

\[
|\mathbb E[u(t-S)]-u(t-T)|
\le L\mathbb E|S-T|
\le LT\frac{\sqrt{n+1}}{n-1}.
\]

增加状态能改善一种明确的平滑误差界；它不对任意跳变信号、任意初态边界或无界延迟保证精确恢复。若改为均值对齐，\(\alpha=n/T\)，方差为 \(T^2/n\)，但响应峰在 \(T(1-1/n)\)。峰对齐和均值对齐不同。

因此生产接口应同时保留原事件身份与时间：精确 journal 读取负责事实；多时间尺度 trace 负责已声明误差的近似。不能把多放几个衰减常数写成任意延迟问题已经消失。

## 5. Q24 的稳定性边界需要单列

在原驱动、激活和衰减系数完全相同、初始误差为零且没有触发径向投影的条件下，原递推包含两个 ties-to-even 乘法舍入，每个绝对误差至多 \(1/(2Q)\)，\(Q=2^{24}\)。相对同一输入的实数递推，逐分量误差可界为

\[
|\delta e_t|\le\frac1Q\sum_{k=0}^{t-1}\lambda^k.
\]

当 \(0\le\lambda<1\)，上界是 \((1-\lambda^t)/(Q(1-\lambda))\)；\(\lambda=1\) 则为 \(t/Q\)。任何 \(\lambda\in[0,1]\) 的最多 1024 步上界不超过 \(1/16384\)。这只是舍入误差界，不能解释成 trace 与真实 Jacobian 的误差，也不能在发生 L1 投影后直接照用。激活 top-k、阈值、状态裁剪和投影引入的结构性导数问题仍须另行定义。

若候选更新形式为 \(\eta e m\)，eligibility 与 modulator 的误差都需要进入参数步的误差预算。不能只看 Q24 trace 稳定，就把错误学习信号造成的偏差归为舍入。

## 6. 历史正确还不等于当前参数上的无偏学习

即使旧 action、输入、owner 和数值 trace 都正确，若当前参数已不同，把它直接当作当前策略的梯度仍需另一个论证。

用一维 logit 的两动作 bandit 作精确例子：动作 1 的奖励为 1、动作 0 为 0，行为策略 \(p_b=3/4\)，当前策略 \(p=1/2\)。当前目标梯度是 \(p(1-p)=1/4\)。在旧数据分布下：

| 计算 | 期望 |
|---|---:|
| 旧 reward 乘旧 score \(a-p_b\) | 3/16 |
| 旧 reward 乘新 score \(a-p\)，不重加权 | 3/8 |
| 乘正确概率比 \(\pi/\pi_b\) 和新 score | 1/4 |

这一阶段、固定上下文的例子说明需要绑定行为策略与目标参数版本；它不是所有 recurrent 系统的现成校正公式。在真实 RNN 中，新参数可能改变隐藏状态和后续动作分布，逐动作一个比值通常不足以处理整条轨迹。零概率支持不匹配、截断 importance weights、异步参数更新也各有额外条件。

当前 owner/generation 规则可能直接拒绝跨代旧反馈，这可以保持明确边界。本节不声称已发现系统正在错误地做 off-policy 更新。它规定后续闭合时必须明确选择并落实：在同一冻结参数 epoch 内完成信用；在严格条件下做已定义的离策略校正；或把无法使用的旧反馈记为未采纳。旧 owner 原件验证成功不能自动等同于可对新参数更新。

## 7. 对七类细胞与下一步实现的影响

七个功能角色继续保留，但应按状态与学习目标分化：PERC 的即时特征误差、MEM 的写入/保留状态、PRED 的校准预测、CTRL/ACT 的行为分布、VERIFY 的判别目标、LEARN 的更新提案不能共享一个没有语义说明的 trace。某个角色是否需要新的干细胞模板，应由现有模板不能表达的状态或学习路径，以及同成本效用实验决定。

下一步接口需连接这些记录：原 input/checkpoint；真正形成动作分布的 scorer 和参数版本；完整概率分布与一次实际 draw；Decision/Action 与 terminal outcome；eligibility 的数学类别、延迟窗口和误差范围；更新目标的版本与采纳结果。当前 B2b 正在闭合前半段的真实 Neural→Q 消费，B3B 正在闭合实际 writer/currentness；它们的候选状态不等于整条链已经完成。

验收应分别回答三个问题：原事件配对是否正确；在明确可微、可穷举的小目标上，信用估计与参考导数是否一致；固定任务、固定成本、独立确认集上是否改进。第一项通过不能代替第二、第三项。CET、短期突触状态、树突 compartment 可作为有条件的新候选，但需要新的预先固定比较，不能修改当前正在执行的 PRED1 实验。

## 原始资料与本地源

- [P1] Ralambomihanta et al., *Learning From the Past with Cascading Eligibility Traces*, ICLR 2026，正式论文：https://proceedings.iclr.cc/paper_files/paper/2026/file/e647dad9086b5a4cc136e1d1926cc172-Paper-Conference.pdf 。本次具体核读方法第 3 页与讨论第 7–8 页；未复现论文实验。
- [P2] Diaz and Hesse, *Local credit assignment through short-term synaptic states in spiking networks*, arXiv:2611.41080，2026-11-30：https://arxiv.org/abs/2611.41080 。本次仅核原始摘要，全文访问失败，方法未完成独立复核。
- [P3] Yao et al., *Dendritic computation bridges neuroscience and foundation models*, Nature Communications 17, 11654 (2026)，doi:10.1038/s41467-026-77929-8，正式全文：https://pmc.ncbi.nlm.nih.gov/articles/PMC13759539/ 。只使用其状态结构与并行计算边界，不引述大模型容量数字作为 Hepta 的结果。
- [P4] Wang et al., *Global Credit Assignment via Dynamical Criticality*, ICML 2026，正式会议页：https://proceedings.mlr.press/v306/wang26be.html 。正文下载未成功，误差定理仍待核对。
- [S1] 当前 A 候选 `codex-rs/hepta-neuron/src/runtime_eligibility.rs`；基础提交 ec8844c4a4e7ad89dd8b26ecf22407c174db07db，确切输入与原生结果见本审计 followup-native 更新。
- [S2] 同候选 `codex-rs/hepta-neuron/src/sparse.rs`，数值递推未修改；源文件完整摘要另列 `SOURCE_BINDINGS.v1.json`。

`check_exact_credit_bounds.py` 仅使用标准库有理数核对有限例子与矩，不导入模型、不生成任务数据、不抽种子、不运行 Hepta kernel。其输出不能替代真实学习实验。
