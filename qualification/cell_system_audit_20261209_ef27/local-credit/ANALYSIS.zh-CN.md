# Hepta 局部信用：确定性信息秩、延迟配对与实际数值路径

研究日期：2026-12-09。固定 main：`7b19b2269f57776d464d0f5364dd601a2765ba2b`；固定集成树：`3ade4c445f1994baae54ef4988320e32a5e3a98a`。这里的“固定”不表示最新远程 HEAD。

## 1. 已经得到的结论

**Hepta 有保留真实来源、重新核验来源、计算局部三因子更新和按动作配对延迟反馈的代码；这些并不等于普通执行已经获得正确的连续信用。** 此次可以精确说明三个不同问题：

1. 对固定本地状态、线性压缩、精确逐样本梯度，存在一个充要条件：被通信丢弃的方向必须也对目标梯度无影响。仅比较调制通道数与参数数，不能判断学习是否可能。
2. 正式动态 owner resolver 消费的是“当前 checkpoint 的一个 eligibility 分量”及“选定 NDU 向量的一个线性投影”。两个合法历史可以在这个数值投影上相同，而对指定旧动作需要不同的信用。完整历史原件仍有区别，本例不要求其摘要相同；这不是哈希碰撞，也不是全系统信息已经不可恢复。
3. 现有时间对齐实现保留了 action/source/checkpoint 的配对，并且 `Routed` 已能区分一个均值标量会混淆的二方向标签例子。它是可以继续接通的基础。其只读、可选 preview 路径和正式参数 proposal 路径必须分别核验，不能把前者的计算结果当成后者已经自动运行。

本研究没有修改产品代码、学习数值、权限或实验验收项，没有执行 Rust、模型 forward、训练或远端任务。`EXACT_ALGEBRA.json` 是有理数证明条件的核验结果，不是原生行为测试结果。19 个源文件、两个固定版本，共 38 个源身份已重新核对。主要数值文件在两个版本中逐字节相同；`sparse.rs` 的集成增量是 frontier 检查提取和测试模块，数值递推没有变化；`state.rs` 的包装函数行号发生变化。[S01–S19]

## 2. 先把三条实际路径分开

### 2.1 可显式安装的正式 owner / proposal 路径

`load_plasticity_process_bootstrap_v1` 读取有 digest 绑定的 descriptor，重开 NDU projection journal 和 neuron journal，再建立 `PlasticityDynamicOwnerEvidenceResolverV1`。调制向量来自 descriptor 的 `modulator_values_raw_q32`；其数值摘要必须等于该 objective/subject 当前选中的 NDU projection。它不是任意调制数字可以直接通过的接口。[S05:207–321；S06:276–410]

这个 resolver 的 `modulator_values` 是构造时固定的私有 `Vec`，实现中没有 refresh 方法。`current_modulator` 会重新核对当前 selection 是否仍与该固定向量一致；如果切换到了不同的 projection，它会拒绝，而不是从新 outcome 计算或解码一个新向量。这是明确的冻结来源边界，尚不是一个自动更新的连续调制器。[S05:188–203、307–350]

运行时的边界是：

| 层 | 真实消费或检查 | 尚不能据此宣称的事情 |
|---|---|---|
| `PlasticityRuntimeHandleV1::propose_parameter` | 将已构造的 request 放入有界队列 | 没有在这里从普通 terminal outcome 推导梯度 |
| `PlasticityRuntimeOwnerV1::run` | 检查 admission ready，调用 `propose_agentd_plasticity_v1` | 接收命令不等于普通决策路径已经产生命令 |
| `propose_agentd_plasticity_v1` | 重新解析 artifact/ledger/owner frontiers，与已签 admission 严格比较 | 身份一致不等于数值是某个 loss 的精确导数 |
| `current_modulator` | 检查旧 journal 前缀仍保留，选定 projection 与向量摘要一致 | 没有从此次具体 action 的 terminal outcome 重新生成向量 |
| `current_eligibility` | 读取 journal 当前 checkpoint，确认保留 acknowledged anchor，返回当前 trace | 没有按某个旧 action ID 取它当时的 trace |
| `resolve_parameter_signal` | 按 `eligibility_index` 取分量，按 `modulator_weights` 投影；逐项重算 signal 摘要 | 没有验证该局部 trace 等于模型对目标参数的 Jacobian |
| `generate_parameter_candidates_v3` | 乘 eligibility、modulator、learning rate、scale，限幅及信赖域过滤 | 有界候选搜索没有自动证明梯度正确、任务收益或采纳 |

以上均有实际实现；不应因 registry 的状态标签而称其“无代码”。同时，在固定集成树的 `codex-rs/hepta-agentd/src` 调用搜索中，`submit_parameter_plasticity_v1` 只发现定义，未发现非测试调用；`AgentdLearningPlasticityProducerV1` 是对已构造 request 的转发。这个搜索不能排除仓库外的公开 handle 使用者，但不足以证明普通 outcome→新调制向量→已签 proposal 已自动接通。完整查询原文保存在 `SOURCE_CALLSITE_QUERIES.json`，其中内联 `cfg(test)` 命中也保留。[S07:725–762；S08:79–96、270–312；S09:32–39；S10:257；S11:188–265]

`append_outcome_credit_v2` 确实把 terminal Outcome 和 CreditBatch 绑定到同一个 run/episode/active Decision，并处理先提交 outcome、后提交 credit 的部分成功。它的职责是持久事实闭合；没有在这里求导或生成上述 NDU 调制向量。不能把账本的 Credit 字段与数值学习信号直接等同。[S18:78–182]

### 2.2 `accumulate_plasticity` 的研究数值接口

这个函数首先对整个 eligibility history 求逐分量平均，再投影到每组，与一个 independent modulator 投影相乘。history digest 仍包含各 checkpoint 和原始数值，因而“算术平均相同”不意味着返回 receipt 全部相同。[S02:156–252、254–297、381–389]

在两个固定源树中，`IndependentModulatorV1` 的字段私有，公开方法只有 getter；其构造和 `accumulate_plasticity` 调用只找到测试位置。没有找到由真实观察原件构造该类型的非测试工厂。不能把这个接口的 averaging 法则说成上述动态 owner 正在使用的同一实现。它是一个现存但接入不同的数值组件。[S02:79–95；调用查询原文]

### 2.3 时间对齐的冻结 preview 路径

`TemporalEligibilityActionV1` 和 `TemporalFeedbackV1` 带 action、owner scope、model、generation、source receipt、action checkpoint 和 sequence。数值循环先按 action ID 查原 trace，检查来源一致，再计算延迟衰减、分组调制、eligibility 乘积并求和；不会先把所有 action trace 平均掉。[S03:47–76、253–392]

`objective_frozen_credit::propose` 已经把已签请求中的两方向 drive、概率和观察标签变成实际 sparse checkpoint trace，再进入 `Routed`。但它需要可选的 `frozen-credit-preview` feature，默认 feature 不含它；未启用时携带该字段的请求会明确被拒绝。这个 preview 的签名证明请求来源，不能替代独立反馈 owner 对科学事实的证明；返回值保持 `DENY_ALL`，没有权重采纳含义。[S12:33–186；S13:209–225；S14:13–23]

`real_time_credit` 又是一个独立的原生只读 comparator：有 clock-domain/boot 身份、action/outcome/available 时间、group-map digest、四个时间常数。它的注释明确不提供 owner attestation 或 adoption。不能只因为这份文件存在，就说普通细胞的数值状态已经随真实经过时间演化。[S04:1–3、27–39、142–168、185–278]

## 3. 确定性线性压缩的精确充要条件

以下是本报告的数学推导。它不依赖某个生物术语，也不把“神经调质低维”直接解释为智能上限。

固定一个细胞在一次更新前已经拥有的全部允许侧信息 \(E\)：参数、输入、局部状态、eligibility、已知任务条件、此前通信等。让未知信用量 \(c\) 在一个实线性子空间 \(U\) 中变化。假设希望恢复的精确单步梯度为

\[
g=A_Ec,
\]

而这次通信只保留一个线性压缩

\[
y=B_Ec\in\mathbb R^k.
\]

此处 \(A_E,B_E\) 在比较不同 \(c\) 时固定。decoder 可以是任意确定性函数，不要求线性。

**定理。** 存在 \(f_E\)，使所有 \(c\in U\) 均满足 \(f_E(B_Ec)=A_Ec\)，当且仅当

\[
\ker(B_E|_U)\subseteq\ker(A_E|_U).
\tag{1}
\]

这也等价于存在一个在 \(B_E(U)\) 上的线性算子 \(L_E\)，使

\[
A_E|_U=L_E(B_E|_U).
\tag{2}
\]

**必要性。** 若 \(v\in U\) 且 \(B_Ev=0\)，decoder 对 \(v\) 与 \(0\) 看到相同输入，所以 \(A_Ev=A_E0=0\)。

**充分性。** 在 \(B_E(U)\) 上定义 \(L_E(B_Ec)=A_Ec\)。若 \(B_Ec=B_Ec'\)，则 \(c-c'\) 落在左侧核中；由 (1) 得 \(A_Ec=A_Ec'\)，故定义良好。线性由定义直接得到，必要时可把 \(L_E\) 扩展到整个消息空间。

因此，必要的消息维数满足

\[
k\ge\operatorname{rank}(B_E|_U)\ge\operatorname{rank}(A_E|_U).
\tag{3}
\]

仅有秩不等式不是充分条件。正确的秩还可能压缩错了方向；必须检查 (1)。例如目标取第一坐标、消息只取第二坐标，两者秩都为 1，仍无法恢复目标。

### 3.1 必须保留的适用边界

- 若允许集合只是一般集合 \(C\)，真正条件是：任意 \(c,c'\in C\)，若 \(B_Ec=B_Ec'\)，则必须有 \(A_Ec=A_Ec'\)。不能仅凭 \(\operatorname{span}(C-C)\) 的维数，把任意 nonlinear decoder 的最小消息维数说大。
- 一个有限标签集合可用一个实数逐一编码，再由 nonlinear decoder 解码。若要从有限集合的差分 span 推出同样秩界，需额外要求 decoder 线性；或者未知信用集合在 \(U\) 中含相对开集。第 5 节明确保留了这个负控。
- 这里排除把任意多实数以不连续、无限精度方式编码进一个实数的非线性通信。对它没有给出不可能性结论。
- 若任务身份、目标 Jacobian、不同权重或旧历史会随 \(c\) 通过另一个渠道进入细胞，它们也是消息或侧信息，不能隐去。
- 多轮通信可以增加累积秩；随时间变化的 eligibility 可以改变可更新方向。单次固定状态的秩不是整个训练轨迹、模型容量或系统智能的上限。
- 取近似梯度、随机无偏估计、有限任务误差或长期平均改进，都需要不同的目标与分析，不能套用“每次精确恢复”结论。

### 3.2 为什么标量 reward 并未被这个定理否定

固定一个已知向量 \(e\)，若目标就是 \(g=eR\)，未知量只有标量 \(R\)，则目标条件秩至多为 1。参数可以有百万个，依然不需要百万维 reward。

REINFORCE 用标量 reward 与保留的 score eligibility，估计期望回报梯度；Williams 的原论文分别给出即时情形和 episodic 累积 eligibility 的结果。这里的“无偏”是对采样取期望，不是每一个已实现轨迹都给出某个确定性目标的完整 pathwise 梯度。其条件包括正确的 score、相应独立性和可微性，不能仅凭代码变量名 `eligibility` 获得这些结论。[P1]

例如在环境对 \(\theta\) 没有直接参数依赖、可交换微分与期望的通常条件下：

\[
\nabla_\theta\mathbb E[R]
=\mathbb E\!\left[R\sum_t\nabla_\theta\log\pi_\theta(a_t\mid h_t)\right].
\]

Hepta 当前 sparse 数值 trace 是带衰减的 `drive × activation`。此次没有证明它等于这个 score，也没有证明它是完整 RNN Jacobian；因此既不能声称它享有该无偏性，也不能用信息秩定理否定未来实现真正 score trace 的方案。[S01:426–447]

## 4. 连续状态的“局部 eligibility”需要是什么

以一个可微动力系统为例，设

\[
\dot h=F(h,x,\theta),\qquad z=G(h,\theta).
\]

当 \(h\) 包含所需的完整状态、\(x\) 对 \(\theta\) 没有未计入的依赖时，参数敏感度 \(S=\partial h/\partial\theta\) 满足

\[
\dot S=F_hS+F_\theta,\qquad J=G_hS+G_\theta.
\tag{4}
\]

对没有额外直接参数项的瞬时损失，精确贡献是 \(J^Tc\)，其中 \(c=\partial\ell/\partial z\)；整个时段还需积分并计入 terminal 项。将 \(J^T\) 作为 \(A_E\)，即可使用第 3 节的条件。

如果把互相影响的多个细胞切开，只保留本细胞的状态导数，而外部输入又受该细胞参数通过别的细胞影响，则 (4) 中缺失的跨边界影响必须由学习信号、敏感度或其他明确路径补回。不能直接删除它们后仍把更新称为全局精确梯度。

e-prop 的原论文给出 eligibility 与理想 learning signal 的梯度分解，同时明确理想信号含未来的间接影响，通常不能在线获得；在线规则采用可获得的近似。这个分解支持“局部 trace + 定向学习信号”的设计，但不会自动使任意三因子规则等于 BPTT。[P2]

对 Hepta，这带来一个具体的接口要求：每种可学习参数必须声明自己的 **eligibility 语义**。它可以是精确 Jacobian、score、已定义的局部近似，或有界启发式统计量，但不能只保留一个通用 `eligibility` 名称并把这些数学含义混用。`SparseCheckpoint` 的现有注释限定为 diagonal local-head sufficient statistics，应该保留这个诚实边界。[S01:259–262]

### 4.1 正式调制路径能支持的单次方向

忽略量化且在不触发饱和的实数延拓中，固定 eligibility、learning rates、scale 和 broadcast map 后，正式路径的 raw 参数步为

\[
\Delta\theta=D_EWm,
\tag{5}
\]

其中 \(D_E\) 是 eligibility 分量、learning rate、scale 形成的对角矩阵；\(m\) 长度为 \(1\ldots8\)，\(W\) 的各行来自各参数的 `modulator_weights`。因此这一次 raw 映射的秩不超过 8，也可能因零 eligibility 或重复投影更低。[S05:172–177、219–245、409–467；S11:213–233]

若想在这个固定状态上精确匹配所有 \(c\in U\) 的目标 \(A_Ec\)，至少需要目标像能够由这些方向表达；如还把 \(c\) 压为 \(m=B_Ec\)，则必须满足 \(A_E=D_EWB_E\)。这是评估某个 broadcast map 的具体问题，不是要求取消低维调制。

源码有 Q24 ties-to-even、Q32 toward-zero 算术及 clipping。式 (5) 的普通实数秩不能直接当成整个量化映射的“线性秩”；分段 clipping 后所有输出向量的线性包也可能变大。能无条件保留的是：**完全相同的数值消息经相同确定性后处理，不能重新产生已被压缩丢失的区别。** 下文选用的 dyadic 数字恰好可表示，未触发量化差异或 clipping，因而无需用浮点近似掩盖反例。[S02:348–378；S17:5–9、45–55]

## 5. 实际源接口中的二方向标签：均值会丢掉什么

这是对具体 compression 的静态反例，**不是 `Routed` 的缺陷报告，也不是一次新实验结果**。

使用 `objective_frozen_credit` 已允许的单行输入：

| 字段 | 值 |
|---|---|
| `global_training_count` | 1 |
| action / feedback / cutoff sequence | 1 / 2 / 2 |
| split | Training |
| 两个 signed drive | \((Q,Q)\) |
| probability | \((Q/4,Q/4)\) |
| 两个比较情形的 observed group | 1 或 2 |

其余身份使用每个合法请求自己的正确原件；不声称本研究制造或执行了这些 owner 原件。\(Q=2^{24}\)。源码为每个方向建立 width=5、top-k=1、无时间残留、无阈值更新的 sparse 计算，因此这两个正 drive 对应的 signed eligibility 都为 \(Q\)。这只是对明确递推公式的代数代入，没有调用 sparse kernel。[S12:46–62、87–111]

标签残差信号由源码的 `one_hot(observed_group) − probability` 给出：

\[
c^{(1)}=(3/4,-1/4),\qquad c^{(2)}=(-1/4,3/4).
\]

现有 `Scalar` comparator 先取所有组投影的平均，因此二者都变成 \(1/4\)。单行 learning rate 为 \(1/2\)，得到：

| 信号路径 | group 1 更新 | group 2 更新 |
|---|---:|---:|
| Routed，标签 1 | \(3/8\) | \(-1/8\) |
| Routed，标签 2 | \(-1/8\) | \(3/8\) |
| Scalar，任一标签 | \(1/8\) | \(1/8\) |

Q24 原始整数依次为 `(6291456, -2097152)`、`(-2097152, 6291456)` 和 `(2097152, 2097152)`。所有数值、投影 L1、输入幅度和 trust 上限均处于相应声明范围；这些运算在所用 dyadic 点精确，不依赖尾数噪声。[S03:352–387；S12:124–171]

对均值压缩 \(B=(1/2,1/2)\)，两个标签之差 \(v=(1,-1)\) 满足 \(Bv=0\)，而要求的两个方向更新仍有非零差。这准确说明均值丢掉了“该奖励哪个方向”的区别。当前正式 resolver 允许每个参数不同的投影行；采用 identity 两行即可保留这一区别，所以没有理由把全部 framework 判为不适合定向调制。[S05:172–177、436]

**有限标签负控。** 这里仅有三个离散标签时，使用另一个标量编码 \((1,2)c\) 得到 `−3/4、1/4、5/4` 三个不同值；nonlinear decoder 可以区分它们。因此本例不证明“一切标量编码都不可能”。若目标要求对连续两维信用开集保持精确线性梯度，才适用第 3 节秩至少为 2 的结论；若 decoder 也被固定为线性，则可使用有限标签差分 span 的条件。核验脚本显式验证这项负控。

## 6. 实际 sparse 历史：同一当前 trace 不等于同一旧动作信用

### 6.1 两个合法数值历史

取源码允许的 width=5、top-k=1，其他四个单元 drive 恒为 0。设置 temporal decay、activity decay、threshold rate、inhibition gain 为 0，无 inhibition edge，threshold 区间 `[0,Q]`，eligibility decay 为 \(Q/4\)。target activity 可取现有冻结 profile 的 \(Q/5\)，不会影响零 threshold rate 的构造。序号为 1、2，monotonic time 严格增加。配置宽度与稀疏比例满足生产校验，不使用 width=1 的无效小模型例外。[S01:112–160]

正 drive 下，唯一活跃单元的 activation 等于 drive；零 drive 时没有 winner。对这个单元，以真实数值单位记源码的局部贡献为 \(u_t=d_t^2\)，则

\[
e_2=\tfrac14u_1+u_2.
\]

| 历史 | \(d_1,d_2\) | \(u_1,u_2\) | 当前 \(e_2\) | 第一个动作时的 \(e_1\) |
|---|---|---|---:|---:|
| A | \((1,0)\) | \((1,0)\) | \(1/4\) | 1 |
| B | \((0,1/2)\) | \((0,1/4)\) | \(1/4\) | 0 |

所有乘积在 Q24 中精确，trace 的 L1 至多为 1，没有投影、溢出或边界 tie。两者最新 trace 相同，但 activation、原始 drive 和完整 journal 历史不同。源码确实把 predecessor 和输入绑定到 checkpoint；本研究没有计算这些虚拟历史的完整 checkpoint，也没有要求其摘要或身份相同。[S01:268–293、389–458]

### 6.2 当前正式数值消费者看到什么

对这两个各自合法的 owner 历史，选择 eligibility index 0，调制值 1，learning rate \(1/1024\)，scale 1，则动态 resolver 提供相同数值 eligibility \(1/4\)，generator 的同一 raw 数值步为 \(1/4096\)。Q32 raw 为 `1048576`。两份 evidence 摘要和 candidate 身份仍可能不同；也没有声称本研究构造了已授权的两个完整 proposal 并实际提交。[S05:352–376、409–467；S11:215–233]

若这次收到的反馈明确对应 **第一个动作**，而目标契约要求乘上该动作当时的局部 eligibility，则需要的两个贡献分别为 1 和 0。仅把相同的最新 trace 乘以同一个反馈，不能得到这两个不同的 action-specific 结果。

线性形式是：

\[
H=(1/4,1),\quad G=(1,0),\quad
v=(1,-1/4),\quad Hv=0,\quad Gv=1.
\tag{6}
\]

对于“只保留 \(H(u_1,u_2)^T\)，以后需要任意恢复首动作贡献”的压缩契约，(6) 直接违反第 3 节的条件。对实际 Hepta 则必须更谨慎：**完整日志仍可区分两段历史，摘要保留对原件的绑定；当前数值消费路径没有利用它们恢复旧动作，而不代表任何未来 decoder 都无法利用日志。** 新增按 action 找回原 trace 的路径可以消除这个具体数值别名。

同样不能把它说成现有 API 违反了已经承诺的 exact-gradient 契约：它当前声明的是 latest-checkpoint 局部信号，未声明任意 delayed action 的完整梯度。本例针对用户希望实现的连续、可追溯局部信用能力，指出还需补齐的接口语义。

### 6.3 `aggregate_eligibility` 的另一种损失

历史平均会把 `[1,0]` 和 `[0,1]` 变成同一个 `1/2`。如果随后目标是“首动作反馈 1、次动作反馈 0”，所需的配对和分别为 1 与 0，不能用平均 trace 与一个未配对信号替代。若目标本来就是同一个全局信号乘平均 trace，它又可以是正确的已定义规则。差别取决于要估计的量。

这个 observation 只适用于第 2.2 节的研究接口。完整 history digest 没有被平均，不能说它的整个 receipt 与另一个历史相同。[S02:254–297、381–389]

## 7. 延迟反馈何时可识别

### 7.1 时间标签不能替代数值信息

设未知的逐动作贡献堆叠为 \(u\)，当前保留的压缩为 \(z=Hu\)，稍后要形成的目标为 \(Gu\)。如果只允许使用这些数值，精确恢复仍要求

\[
\ker H\subseteq\ker G.
\tag{7}
\]

对一个固定衰减 trace，\(H\) 只有一行；它可以正确表示“反馈乘整条累积 trace”的既定目标，却通常不能恢复任意旧动作的单独项。如果将来可能要求所有 \(N\) 个独立动作项，则保留算子的秩需要覆盖这 \(N\) 个方向。若只需要某个低秩目标，要求会低得多。

连续时间的线性 trace 同理。令

\[
z_j(T)=\int_0^T K_j(T,s)u(s)\,ds.
\]

限制到一个有限维可允许历史基底后，它就是矩阵 \(H\)。目标积分核必须落在已保留核的行空间内。增加多个时间常数或多个 trace 可以增加秩，但不能仅因“用了指数衰减”就宣称任意延迟都可精确归因。实际噪声与定点量化还要求条件数可接受；若恢复算子为 \(L\)，误差至多可按 \(\|L\|\|\delta z\|\) 放大，满秩不等于数值稳定。

### 7.2 对 Hepta 需要逐项验证的五个条件

| 条件 | 已有源码基础 | 剩余边界 |
|---|---|---|
| 目标可定义 | 参数、组、任务、反馈种类有 typed 字段 | 明确 exact gradient、score estimator 或局部近似，避免混名 |
| 原因与结果可配对 | temporal action/source/checkpoint/generation join | 正式 latest-checkpoint owner 没有 action-specific lookup |
| 截止前确实可见 | frozen wrapper 拒绝 future；real-time comparator 过滤 available time | 数字声明本身不证明真实观察时刻，需要实际 owner 原件 |
| 数值充分且可重放 | SparseJournal、checkpoint 原始 trace；group-map digest | 不应只有一个摘要而无可用原 trace；明确保留/拒绝策略 |
| 参数语义仍一致 | model、generation、selected artifact、broadcast mapping 校验 | 细胞 split/merge、更新后旧 eligibility 不能静默用于新参数坐标 |

第 5 项并不要求所有更新期间禁止延迟反馈。可以保留原参数版本并重算，或者给出经过核验的坐标变换；但这条变换本身需要数学语义。仅更换一个 generation 标记不能证明旧梯度被正确搬运。

### 7.3 Hepta 目前的“连续时间”边界

`SparseTick` 验证 monotonic clock，但 eligibility 递推每次都乘固定 `eligibility_decay_q24`，没有用这两个 tick 的实际时间差来决定衰减。相同物理间隔内插入更多零 drive tick，会施加更多次衰减；这是离散事件时钟的规则。不能据此称它已经是按真实时间定义的连续动力学。[S01:300–337、426–447]

`real_time_credit` 则明确区分 reward discount、state response、parameter update interval 和 eligibility tau。在当前 comparator 中，eligibility lag 采用 feedback available time 减 action time，reward discount helper 采用 outcome time 减 action time；这两种时间不能混称。超过实现的尾部界会得到精确 0，过最大 lag 会记 expired，超 cutoff 不进入可见训练前缀。这是明确的有界/遗忘契约，不能当成无限延迟仍可精确恢复的证明。[S04:72–111、185–278；S03:337–354]

要转向真实时间数值状态，应先明确合同采用“事件步”还是“物理时间”，再接入已核验的 clock-domain/boot 身份和同一时间语义。不能直接把 prototype 的四个 tau 字段加到普通入口，就宣布这条链已经闭合。

## 8. 对下一步细胞架构的具体选择

这次结果支持保留现有 owner、原件、版本、冻结输入、拒绝不完整来源和参数信赖域；需要调整的是信用的数据路径与数学接口。

**第一，干细胞需要显式的可学习状态契约。** 至少区分参数、动力学状态、eligibility、反馈消息、原始观察、待结算动作。每个可学习参数组声明 eligibility 的计算语义、所需 feedback 基底和坐标版本。七类功能细胞可以复用同一套契约，但七个角色名称不决定信用通道只有七维。

**第二，按任务所需方向选择调制基底。** 初始可保留 bounded 多通道接口。对具体任务检验 \(\ker B\subseteq\ker A\)，或为已声明的近似目标测误差和方差。遇到真实遗漏方向时，扩展本地 feedback 基底、增加可验证的投影行或拆分承担不同信用语义的细胞；不要预先把所有 task residual 压成一个均值。

**第三，在执行时保存不可变、动作绑定的 trace。** 一个具体可实施的 envelope 应包含 action/run、owner scope、model/artifact/generation、checkpoint、参数/组映射和 trace 的语义版本，并能读取当时的数值原件。结果到来时，用实际 terminal owner 原件形成 feedback binding，进入现有逐 action 配对逻辑；保留最终 proposal 的全部 owner 和独立签名检查。第 6 节的历史对照是这个接缝的最小辨别例。

**第四，有界保留必须有可观察结果。** 容量不足、原 trace 过期、模型坐标变化或 feedback 超出 cutoff 时，明确拒绝这一条学习更新或按已定义近似方案记录弃用原因。普通已授权动作与可选学习保留应分开，这是正在处理的 execution handoff 修复的同一数据所有权原则；但这里不能借该修复的行为结果代替信用链的测试。

**第五，先接通一个目标，再扩大机制。** 建议第一条闭合目标采用现有两方向、原件可配对、明确冻结的局部更新；它能暴露 scalar alias 和 stale trace，范围可控。然后再加入多时间常数、细胞分裂后的信用坐标迁移及跨细胞敏感度近似。此顺序无需替换 Agentd 或另建执行主干。

这些是根据源码和本报告推导提出的下一步设计，不是已经完成的产品修改，也不承诺精确梯度会自动带来任务收益或 RSI。

## 9. 适合随后做的实际行为核验

本次只执行了 `verify_exact_credit_witnesses.py` 的精确代数与源身份检查，exit 0；38 个源版本 SHA 匹配，所有 rational 条件成立。它没有替代 Rust 实现，没有创建假的 source/receipt，也没有运行现有 Rust 测试。

如果 root 安排下一阶段的原生核验，应在独立 worktree 使用真实实现和已有 fixture：

1. 扩展 `dynamic_owner_adapters_bind_ndu_neuron_broadcast_and_exact_signal_values` 的真实 journal fixture，分别建立第 6 节的两个合法历史；确认它们原件身份不同，当前数值 eligibility 相同。随后用明确定义的 action-bound 接口取回第一个动作的 1 与 0。旧 latest-only 路径应无法满足该新增契约；不能把它伪装成原 API 已承诺的回归。
2. 在实际 `objective_frozen_credit::propose` 与 `accumulate_frozen_temporal_credit_q24` 上使用第 5 节两组合法行，核对真实 Routed 差异、Scalar 相同以及 owner/feature 边界。保留该路径为只读 preview，不将其输出包装成可采纳 proposal。
3. 如果选择实现 score 或 Jacobian eligibility，以独立数学目标的解析梯度作为 oracle；不要用重写一份现有 `drive × activation` 作为“参考实现”。至少加入跨时间、反馈延迟和模型坐标变化的反例。
4. 对事件步与物理时间的选择，只验证已声明的一种契约：物理时间路径才要求在等价时间分割下结果满足规定的误差界；离散步路径应保留其原语义，不以改变数值掩盖不同定义。

这些用例是未执行的下一步建议。此次不能报“已实现正确局部信用”“所有 blocker 闭合”或“已证明 RSI”。

## 10. 源索引与复核文件

源码链接均钉在固定集成 commit。每个文件在 main 与集成版本的 Git blob、SHA-256、字节数和实际阅读范围见 `SOURCE_MAP.json`。完整文件 hash 只声明来源身份，不伪装成该文件每一行都已在本小任务再次做语义审查。

| 编号 | 固定源码 | 本文使用位置 |
|---|---|---|
| S01 | [neuron/sparse.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3ade4c445f1994baae54ef4988320e32a5e3a98a/codex-rs/hepta-neuron/src/sparse.rs) | 112–160、259–293、300–337、389–458 |
| S02 | [neuron/plasticity.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3ade4c445f1994baae54ef4988320e32a5e3a98a/codex-rs/hepta-neuron/src/plasticity.rs) | 79–95、156–297、312–409 |
| S03 | [temporal_credit.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3ade4c445f1994baae54ef4988320e32a5e3a98a/codex-rs/hepta-neuron/src/plasticity/temporal_credit.rs) | 47–76、253–392、450–547 |
| S04 | [real_time_credit.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3ade4c445f1994baae54ef4988320e32a5e3a98a/codex-rs/hepta-neuron/src/plasticity/real_time_credit.rs) | 1–3、27–39、72–168、185–278 |
| S05 | [plasticity_owner_evidence.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3ade4c445f1994baae54ef4988320e32a5e3a98a/codex-rs/hepta-agentd/src/plasticity_owner_evidence.rs) | 172–467、652–683、1231–1288 |
| S06 | [plasticity_process_bootstrap.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3ade4c445f1994baae54ef4988320e32a5e3a98a/codex-rs/hepta-agentd/src/plasticity_process_bootstrap.rs) | 170、276–410 |
| S07 | [plasticity_host.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3ade4c445f1994baae54ef4988320e32a5e3a98a/codex-rs/hepta-agentd/src/plasticity_host.rs) | 280–318、525–600、725–762 |
| S08 | [plasticity_runtime.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3ade4c445f1994baae54ef4988320e32a5e3a98a/codex-rs/hepta-agentd/src/plasticity_runtime.rs) | 79–96、237–249、270–312 |
| S09 | [plasticity_learning_producer.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3ade4c445f1994baae54ef4988320e32a5e3a98a/codex-rs/hepta-agentd/src/plasticity_learning_producer.rs) | 18–47 |
| S10 | [agentd/state.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3ade4c445f1994baae54ef4988320e32a5e3a98a/codex-rs/hepta-agentd/src/state.rs) | 257–270 |
| S11 | [plasticity/generator_v3.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3ade4c445f1994baae54ef4988320e32a5e3a98a/codex-rs/hepta-plasticity/src/generator_v3.rs) | 27–59、188–265 |
| S12 | [objective_frozen_credit.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3ade4c445f1994baae54ef4988320e32a5e3a98a/codex-rs/hepta-agentd/src/objective_frozen_credit.rs) | 33–186 |
| S13 | [objective_runtime.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3ade4c445f1994baae54ef4988320e32a5e3a98a/codex-rs/hepta-agentd/src/objective_runtime.rs) | 170–225 |
| S14 | [agentd/Cargo.toml](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3ade4c445f1994baae54ef4988320e32a5e3a98a/codex-rs/hepta-agentd/Cargo.toml) | 13–23 |
| S15 | [objective_frozen_credit_tests.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3ade4c445f1994baae54ef4988320e32a5e3a98a/codex-rs/hepta-agentd/src/objective_frozen_credit_tests.rs) | 4–42；仅读，未执行 |
| S16 | [temporal_credit_tests.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3ade4c445f1994baae54ef4988320e32a5e3a98a/codex-rs/hepta-neuron/src/plasticity/temporal_credit_tests.rs) | 15–149；仅读，未执行 |
| S17 | [types/fixed.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3ade4c445f1994baae54ef4988320e32a5e3a98a/codex-rs/hepta-types/src/fixed.rs) | 5–9、45–55 |
| S18 | [outcome_credit_v2.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3ade4c445f1994baae54ef4988320e32a5e3a98a/codex-rs/hepta-intelligence/src/outcome_credit_v2.rs) | 78–182 |
| S19 | [intelligence/plasticity_product.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3ade4c445f1994baae54ef4988320e32a5e3a98a/codex-rs/hepta-intelligence/src/plasticity_product.rs) | 377–440 |

### Primary 文献

- **P1** Ronald J. Williams, *Simple statistical gradient-following algorithms for connectionist reinforcement learning*, Machine Learning 8, 229–256 (1992), [DOI 10.1007/BF00992696](https://doi.org/10.1007/BF00992696)。核对 Springer 原 PDF，第 5 页 Theorem 1、第 7–8 页 episodic 形式与 Theorem 2。没有用综述替代原定理。
- **P2** Guillaume Bellec 等，*A solution to the learning dilemma for recurrent networks of spiking neurons*, Nature Communications 11, 3625 (2020), [DOI 10.1038/s41467-020-17236-y](https://doi.org/10.1038/s41467-020-17236-y)。核对出版方检索正文的理想 learning signal、total/partial derivative 区别及式 (20)、(27)；直接页面/PDF open 报不可访问，这个工具边界保留在 `PRIMARY_SOURCES.json`。

### 本目录产物

- `verify_exact_credit_witnesses.py`：只用标准库、Fraction、Git 原件读取；检查核空间见证、两个标签的精确数值、有限标签负控、两历史数值别名及源 SHA。
- `EXACT_ALGEBRA.json`：该脚本一次执行的完整核验结果。
- `SOURCE_MAP.json`：19 文件 / 38 源版本的来源身份和阅读范围。
- `SOURCE_CALLSITE_QUERIES.json`：未删减的固定树调用搜索结果及范围说明。
- `PRIMARY_SOURCES.json`：原论文检索出处和访问范围。
- `MANIFEST.json`：本研究产物的字节数与 SHA-256；不修改原科学归档或既有资格清单。
