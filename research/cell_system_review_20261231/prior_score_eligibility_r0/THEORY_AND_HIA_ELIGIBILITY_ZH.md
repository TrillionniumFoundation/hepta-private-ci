# PRED 先验学习信号：解析导数、因果分支及历史重复计数

本件接续已发布的 prior-only state migration 参考。这里补的是可逐项检查的学习信号，不把后验推断、参数学习和 owner adoption 合并成一个动作。源代码、协议在第一次执行前冻结；本件的运行只使用有理数，没有随机样本、HIA 调用、权重训练或业务接纳。

## 1. 一个固定模型中的精确恒等式

设参数原子为 \(\theta_i=(p_i,h_i)\)，发射与转移规律固定。先验采用严格正的 softmax 权重 \(\pi_i(a)=\exp(a_i)/\sum_j\exp(a_j)\)。对已观察历史 \(H\)，定义 \(L_i(H)=P(H\mid\theta_i)\)、\(Z_a(H)=\sum_i\pi_i(a)L_i(H)\) 与参数后验 \(m_i(H)=\pi_i(a)L_i(H)/Z_a(H)\)。假定相关历史和下一观察的模型概率为正。

对下一观察 \(y\) 的负对数似然 \(\ell(a;H,y)=-\log[Z_a(Hy)/Z_a(H)]\)，有

\[
\frac{\partial\log Z_a(H)}{\partial a_i}=m_i(H)-\pi_i(a),\qquad
g_i:=\frac{\partial\ell}{\partial a_i}=m_i(H)-m_i(Hy).
\]

证明直接对有限和求导，使用 \(\partial_{a_i}\pi_j=\pi_j(1_{i=j}-\pi_i)\)，再相减两个历史的对数证据。计算中保留历史对参数后验的依赖，没有把旧后验作 stop-gradient 常量。固定动力学、相同参数坐标、相同模型和真实相邻历史是前提。源码的结构检查只能验证模型与 cursor，不能证明输入确实来自同一 owner 或同一反馈。

因此 \(\sum_i g_i=0\)、\(\|g\|_\infty\le1\)、\(\|g\|_1\le2\)。在**模型自身**的下一观察分布下，条件期望为零，因为 \(\sum_y P(y\mid H)m_i(Hy)=m_i(H)\)。真实环境可能不服从该模型；这个等式不能用来断言真实数据上的学习信号均值为零、校准已经正确，或更新能够提升全局 NDU。

这是解析梯度，不需要穿过整个组织执行反向传播。它仍然是梯度，不能称为“无梯度权重理解”，也不覆盖 p/h 动力学参数编辑。

## 2. 反馈前就能准备两个分支

对于本参考的二元观察，在反馈前可由原 joint state 计算两组 \((q_y,g_y)\)，其中 \(q_y=P(y\mid H)\)。计算只枚举可能观察；它不选择真实标签、不消费 cursor，也不更改原 state。反馈到达后，只允许根据有来源的实际观察选择对应分支。

`predictive_score_branches` 只读反馈前状态，不调用 `advance`。验证程序随后独立调用实际 `advance`，核对两种观察产生的后验差与预先计算的分支逐项一致。这给未来 action-time eligibility 记录提供一个因果接口：记录两个候选分支及各自概率，延迟反馈选择其中之一。它不授权候选记录自行证明标签真实。

对长期延迟反馈，应读取该动作当时的原 checkpoint；不能把后续已经消费其他观察的状态当作本次 before。原操作 ID、观察 ID、模型/坐标/先验版本、action-time checkpoint 与原 commit head、反馈出现时间及重复消费防护都需要原 owner 核对。当前研究参考没有实现这些业务权限。

## 3. 定点边界及一个真实出现的舍入残差

令 \(Q=2^{24}\)，逐坐标采用 ties-to-even 舍入 \(\widehat g_i=\operatorname{RNE}(Qg_i)\)。有

\[
|\widehat g_i/Q-g_i|\le\frac1{2Q},\quad
|\sum_i\widehat g_i|\le d/2,\quad
\sum_i|\widehat g_i|\le2Q+d/2.
\]

精确导数的零和不意味着各坐标单独舍入后仍是整数零和。本次在历史 \((-1,+1)\)、下一观察 \(+1\) 实际出现

\[
g=(5009,4719,-3559,-6169)/376213,
\]

其 Q24 值为 `(223376, 210444, -158714, -275107)`，和为 `-1`。原值与残差均保存在完整结果中，没有事后改成零。四维全部案例的最大绝对整数和为 1；这里证明给出的上界是 2，两者不能混写。

如果后续原生协议要求整数严格零和，应另外选择并验证守恒舍入规则；不能沿用独立 RNE 的半个 LSB 误差界又暗中修改某个分量。直接接受有界舍入残差、记录量化规则也是可选接口，但它与后续 clipping、trust region 和 logit 表示必须一起定义。

## 4. 把同一历史的 posterior 装成 prior 会发生什么

把 \(m_i(H)\) 作为新先验，同时保留历史 \(H\) 并执行正确的 prior-only state migration，将得到

\[
m_i^{\rm new}(H)=\frac{\pi_i L_i(H)^2}{\sum_j\pi_jL_j(H)^2}.
\]

这是同一参数似然的平方。它不是通常的下一次贝叶斯观察，也不等于在隐状态连续演化中把整段观察序列再 append 一遍。此时，新先验在同一历史上的证据满足

\[
Z_{\rm new}(H)-Z_{\rm old}(H)
=\frac{\operatorname{Var}_{i\sim\pi}[L_i(H)]}{Z_{\rm old}(H)}\ge0.
\]

这解释了一类很容易被误报为“自我改进”的现象：用同一数据拟合先验，再展示同一数据的证据增大，只是在做自适应拟合；该增大由代数即可保证，不能独立证明样本外能力提升。具体历史 `(1,1,1)` 的原证据为 `3033/16384`，增量为 `420523/16564224`，原 state 和 cursor 保持不变。这里证明了现象和范围，没有把允许的自适应拟合一概当作错误。

工程上至少需要分开三件事：单 episode 内固定模型的 posterior 更新；跨独立 episode 拟合供未来使用的 prior；同一 episode 中显式改变模型后重新定义条件预测。第三种可以研究，但候选选择、状态迁移和独立评估都必须承认模型已经改变。禁止把 in-sample 证据上涨自动变成独立 evaluator 的通过记录。

## 5. 与当前 hepta 源码的真实接口差距

审阅基线为 [57c7b86a93a38bf70923f0cdc548aec957c2a6b6](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/57c7b86a93a38bf70923f0cdc548aec957c2a6b6)。该提交的原生代码沿用之前已经核对的主线代码投影。

| 当前路径 | 已读到的行为 | 本件不能替代的工作 |
|---|---|---|
| `codex-rs/hepta-neuron/src/cell_journal_eligibility.rs` | 从原 owner 的有见证历史取得 action-time checkpoint；当前只接受 Sparse checkpoint | 新 PRED joint posterior 的 typed eligibility 与实际 kernel 对应关系 |
| `codex-rs/hepta-neuron/src/cell_journal_plasticity.rs` | 核对原动作、lineage/frontier、writer epoch 和 parent fence，再组成候选上下文 | 反馈选择分支、一次消费和实际先验编辑的原 owner 接入 |
| `codex-rs/hepta-neuron/src/plasticity.rs` | eligibility 维度上限 256；三因子投影、Q24 舍入及有界候选；结果仍为 `DENY_ALL` | 损失导数的具体语义、改变模型后的 state migration 与独立接纳 |
| `plasticity/temporal_credit.rs` 与 `real_time_credit.rs` | 时间/模型/来源绑定、冻结 cutoff、延迟反馈和候选比较已有研究接口 | 不能仅凭公开字段自称真实 outcome，不能把时钟衰减当成损失梯度 |
| `docs/modules/learning.plasticity/CURRENT_IMPLEMENTATION.md` | 已有 producer/owner 组合，非测试 `control.engineering` 自迭代上游仍未组合；生产与独立接纳标志仍未通过 | 从真实任务结果到下代任务真实使用及净收益的完整闭环 |

当前 Gaussian 参考采用 \(33\times33=1089\) 个参数节点。把每个节点的先验 logit 都映射到现有最多 256 维的 eligibility 接口，尺寸就不匹配。四原子参考通过并没有解决这个问题。不能只扩大常量后就宣称可运行、成本有界或学得更好。

一个值得先实现的有界族是固定特征 \(\phi_i\in\mathbb R^r\)，令 \(\pi_i(\kappa)\propto\pi_i^0\exp(\kappa^T\phi_i)\)。同一推导给出

\[
\nabla_\kappa\ell=E[\phi(\theta)\mid H]-E[\phi(\theta)\mid Hy].
\]

若各特征在 \([0,1]\)，每分量绝对值不超过 1，L1 不超过 r。`p,h,p*h` 是可明确审计的三维起点；它只改变该三维先验族，不等于任意 1089 维编辑。该链式法则属于本件推导，当前 R0 执行只核对四维自由先验 logit，尚未把三维族实现或测试为 HIA。

对连续 prior 的同类公式，需要共同支配测度、固定支持及允许交换微分与积分的可积控制。指数倾斜通常不是多项式密度；此前均匀 prior 下 Gauss 多项式精确性的结论不能自动沿用。有限节点模型的解析导数正确，与原连续模型积分误差受控，是两项不同的证明义务。

## 6. 下一步 HIA 开发顺序

1. 固定损失类型、先验族与坐标，先实现读取原 PRED checkpoint 的只读双分支 score；不让它接受 Sparse 的不相关 eligibility 字节。
2. 由原 action-time 记录绑定模型、历史、反馈来源和时间，使用原 owner 的一次消费规则。保留 before/after 真正相邻的校验，拒绝 model drift、零先验有限-logit误用及跨 kernel 混接。
3. 为选择的低维先验族补齐原生数值误差、支持与归一化、迁移、内存/时延和失败行为；连续 prior 另补积分资格。解析参考只能成为 oracle。
4. 用固定 episode 划分、同预算 baseline、候选搜索和评估全成本，对未来独立 episode 比较预测及任务收益。NLL 更新与 NDU 价值控制保持显式目标区分，不能任意乘一个调制信号就继承 NLL 梯度性质。
5. 独立 evaluator 通过后，仍由同一业务 owner 采用候选；检验冷启动、撤销、失败回滚和下一个真实任务的实际使用。最后再判断这一轮是否有可复制的 RSI 净增益。

## 7. 本次实际执行范围

首次且唯一一次执行为 exit 0，外层耗时 `0.7775411829970835 s`；源代码与固定依赖前后 SHA 不变。覆盖所有长度 0 至 5 的 63 条二元历史、126 个下一观察、504 个独立未归一化前向 tangent 对照、126 个反馈前分支对照及 63 个模型条件均值核对；10 项汇总检查通过。完整 `RESULT_R0.json` 为 334422 字节，SHA-256 `bf45bf8bbde8f9d82e46bca9edb433ceeefde9814b8fdb7335ccaddbba62363d`。

零随机抽样、零新独立科学样本、零 HIA 调用、零训练更新、零 owner adoption。这些数字描述已执行的有限参考；本件的理论推导有自己的前提，后续计划不计入已完成数量。
