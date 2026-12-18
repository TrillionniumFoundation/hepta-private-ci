# 跨模型理论与实现合同交叉审阅

## 结论与实际审阅范围

本次未发现已声明范围内、需要改写冻结数学公式的交叉矛盾。一般递归 NDU、固定 η 的 entropic 子类、共同信息状态、联合模型/策略改进与 JointAtom 参考接口可以一致地连接；但这些连接仍有明确的条件，不能把分项验收相加成全神经、全模态或一般 BSDE 已实现。

本文是 control_theory 对跨文档合同的复核，其中若干文档/参考源由本人编写；不冒称它们获得了第二个独立实现。已有独立审阅身份另列于 source pins。全文读 [A,E,C,I,J]、[R] 的证明/协议/核心及实际结果，核对 [O] 四源与已完整审阅版本逐字相同；[R] 比较程序本次只复核相关调用段。补读 [N] 的原采样循环。没有 AST、import、目标求值、数值重算、模型、RNG、H、CI 或 ref 操作。

来源编号与完整 commit/path/blob 见配套 cross_model_theory_source_pins.json；这里的结论只覆盖这些固定对象，不把上游论文引用或源码目录枚举当成本次重新全文审计。

## 1. 同名量与算子的位置必须区分

| 数学对象 | 语义与排序 | 不可直接替代的对象 |
|---|---|---|
| V、Y、U | 指定递归目标的标量值，通常最大化 | 不是任意 learned score 的可比数值 |
| 正 partition \(\mathcal P=E[e^{-\eta R}]\) | 固定 η、固定净回报目标；最小化 | 不是 BSDE 的 Z；也不是 value 单位的 q |
| \(-\mathcal P\) | 严格递增表示变换，可最大化 | 不能与正 partition 混用方向 |
| \(Z^{\rm BSDE}\) | 鞅/驱动噪声系数；平滑情形为 \(\sigma^\top\nabla V\) | 不等于网络参数梯度或正 partition 回归值 |
| [I] 的编码状态 \(Z_k\) | 信息压缩坐标 | 与前两种 Z 都没有仅凭名称建立的关系 |

[A,C,E] 已明确上述主要区别；[I] 使用 Z 表示 latent 是局部记号，不构成公式错误。真实接线仍须绑定 quantity kind、坐标/单位、时间和 operator/profile 身份；仅共同 shape 或一个名为 Z 的字段不足以转换。

一般离散合同 [I,J] 为
\[
T^p v=\sum_a p_a\,E[\Phi(s,a,r,v(S'))].
\]
它包含所声明的 Euler 型 \(\Phi=y+\Delta g\)，但不是任意连续 BSDE 的自动离散化。依赖 \(Z^{\rm BSDE}\) 的 driver 还需要驱动、条件矩与离散算子合同。单调性、Lipschitz 常数及比较方向必须针对该实际算子建立。

固定 η、可分离信息时序下的 entropic 算子为
\[
T^p v=-\eta^{-1}\log\sum_a p_a E[e^{-\eta(r+v(S'))}].
\]
其 action-inclusive CE 一般不等于逐 action CE 的线性平均。外层 log、一般 driver 与 action 混合的位置均不能为了复用一个接口而移动。[C] 的指数变换还同时变换终端、innovation 与费用，不能只变换 value 再按旧方式减一次费用。

[O] 的 phi_expectation 严格只计算固定经验联合 law 上逐原子 target 的均值；entropic_partition 计算固定正 target 的均值。即使 target 表正确，它们也不自动实现期望之外的非线性操作；一般有 \(F(EY)\ne EF(Y)\)。[O] 协议已经明确这个边界，故不是新发现的错误，而是尚待消费者明确接入的操作位置。

## 2. 状态、联合核与新旧模型的共同解释

[I] 的充分性要求同一编码 fibre 上有相容的合法集、联合 \((r,Z_{k+1})\) 条件 law 和有效终端算子。均值 reward 与 next-state marginal 相同不足以替代该条件；[O] 两环境保留相同旧数值摘要却给不同非线性备份，正好针对这个信息损失。

完整可观察 history 可以直接作为非压缩控制状态。隐藏累计 reward 的问题不是“history 不允许使用”，而是纯未来 CE/ordinary belief 省略了隐藏过去权重与未来的相关性；需要 [I,C] 的风险加权信息态或相应充分条件。仅隐藏最终 G 时，可在终端用 \(E[e^{-\eta G}\mid H_H]\) 的有效完成值；不能凭该情形推出所有隐藏中间 reward 都可用普通 posterior。

[J] 联合更新 encoder/generator 时，旧 continuation 必须在新候选可达的共同状态上有定义。相同维度的新 latent 不能直接解释为旧 critic 的同一状态；encoder 初始 law/费用的变化还要纳入初始一层核。新旧 mask 可以不同，但新增动作必须有真实核与旧 continuation 的共同解释。

[J] 的残差使用新策略、新物理核以及旧 continuation：
\[
m_k=T_k^1V_{k+1}^0-V_k^0.
\]
旧 Q 的策略改进只给其中一项；联合 reward/state 核、实际 driver 实现及 terminal 漂移不能删去。其精确反例未改变外部 scorer，仍能使 old-Q 指向改善而真实联合更新退化。policy 回退为旧概率也不消除 generator 漂移；零残差回退要求相关模型、状态含义、mask 与终端一并恢复。

## 3. 误差传播与共享参数的可实现性

[E,I] 的 \(2E_0+\sum_k\tau_k\) 结论针对共同可行、可拼接的反馈类和相应一致误差域。核 TV 使用联合 law，范围宽度覆盖被比较的完整 \(r+V'\)；费用公式误差、law/相关性误差与终端误差分账。训练平均 loss、同一经验表的精确算术或有限数值门，均不能自行成为部署全域 TV 界。

\(\tau_k\) 必须相对于模型的精确最优 continuation，或执行策略自身的精确 continuation；若只有旧/近似 critic，需要另计其误差。量化、critic 近似和动作求解误差只能在声明的位置计入一次。一般单调 \(\Phi\) 则使用 [I,J] 的 Lipschitz/割线乘积传播；不能沿用 entropic 的 1-Lipschitz 常数或普通 occupancy 权重。

这些定理没有把完整反馈类换成共享 85/147 维神经参数类。逐状态 Bellman/有理赔率选择器给的是其声明类中的选择或放松；多个局部最优分布未必可由同一组共享权重同时表达。状态覆盖上的 override 可成为新执行策略，但须另说明策略类已变。参数类最优的存在性也不能从无界参数的 supremum 自动获得。

因此须分别报告模型/编码误差、数值误差、有效 continuation 的优化误差与共享类的表达差距。[J] 验证的是两个冻结候选间的全局 root 改进，不是非凸联合训练的全局最优或 SGD 收敛。

## 4. 固定评价目标与可学习 scorer 的区别

此项在现稿已有明确限制：[J] §1 固定外部 scorer、费用单位、风险/递归准则及 prompt 目标，并排除任意重写 driver 的“改进”；[C] §4 的共同标尺限制和 [I] 的外部质量接口一致。无需为此修改原定理，但实际 learner 接线必须保留这个限制。

**常数偏置命题。** 保持输出 law 和实际费用完全相同，设原完整回报为 R；若把被报告的终端评分自由改成 \(R+c\)，则固定 η 下
\[
\mathcal P(R+c)=e^{-\eta c}\mathcal P(R),\qquad
\mathrm{CE}_\eta(R+c)=\mathrm{CE}_\eta(R)+c.
\]
取任意 \(c>0\) 即可提高报告值，而输出及固定原目标 \(\mathrm{CE}_\eta(R)\) 毫无改变。证明只是把常数从期望提出；这里不宣称一般非 cash-additive driver 也有同一平移公式。

所以 critic 可以学习固定评价算子的值，不能通过改 target 定义把拟合值增加当输出质量增加。若同时训练 scorer，需要外部监督/校准与可比较标尺，并仍用同一冻结评价准则比较候选；仅内部归一化或训练 loss 下降不充分。合法的 NDU preference/valuation control 可以存在于事先固定、带明确代价和标尺的 driver family 中；它与任意免费增大评价头偏置不同，不能一概排除。

最小接线约束是：执行参数/critic 参数、允许的 preference 控制和评价 profile 分别有身份；更新后按同一被评目标出证据。若确实改变评价目标，应报告为另一目标，不能沿 [J] 的 \(T_1V^0-V^0\) 数值上升宣称原固定评价目标改进。

## 5. Terminal、STOP 与费用没有隐式完成步骤

[A,C,I,J] 一致要求：尚未生成的必需模态不算完成终端。若 STOP 后还需随机 decoder/FINISH、质量评分或费用，其真实联合完成 law 应进入 terminal kernel/有效停止值。只有实际完成并计费后，才直接使用 \(V_H=G_J\)。[O] 不猜测任何 next_state 是否 terminal，不能由 state ID 的形状填补该语义。

显式 learned STOP 若经过 policy 调用，须付该次费用；static STOP 或 forced terminal 未调用 policy 时不虚构费用。reserve 是剩余可行容量，不是第二次效用扣费。共同缓存复用须已实际支付且有相同 field/state 身份；训练 bank 的反事实输出不能当作在线免费观察。

预算势消去收费因子只在费用是同一声明势差时严格成立；独立价格、不同单位或 F64 逐次舍入不能未经误差合同当成精确有理抵消。折扣也须一致：root reward 单位与阶段 \(\eta_k=\eta_0\gamma^k\) 的对应关系不能与每层固定 η 的另一递归目标混用。[C] 已给该限制；teacher 的 \(\gamma=1\) 只是一个避开额外转换的 profile。

## 6. 两类已发布证据能说明什么

### 6.1 Recursive 等位移实际结果

[R] 原报告准入、等原概率 L2 位移、声明的共享一维机制三组实际通过。原相同 RATE 下正确与遗漏 \(g_y\) 的两次 proposal 都提高目标，且遗漏方向增益更大；后续比较完整保留该事实。原因是这个独立概率 profile 中遗漏方向为真梯度的正对角预条件，不能仅凭单步涨幅判断 adjoint 正确性。

新比较固定原 p 坐标的相同位移，保持正确 proposal 不变，用精确二次域运算得到正确方向增益严格高于归一化遗漏方向。该结论依赖原坐标、域和有限步曲率界；不排序任意 learning rate、Fisher/logit 度量或神经参数化。

新增共享 w 类使用已知梯度构造，经过共享 Jacobian 后正确方向提高、遗漏方向降低；它严格显示机制可能发生，但改变了可训练类。它不证明当前共享 85 维 learner、自然模型或任意一般 NDU 训练都呈同样表现。driver、终端评价与物理 law 在这几次比较中固定；accepted/adopted 均未据此转为 true。这里读取原结果，不重新计算这些值。

### 6.2 JointAtom 与自然网格

[O] 在发布版本中是新研究参考接口：用原 WorldModelSample 六字段、精确 count/sample_count 与完整原子 target 覆盖保留经验联合关系。旧风险中性均值/Q32摘要的原语义仍可正确使用；没有证据表明已读消费者错误地把它接成非线性 NDU，故这是未来接口缺口，不把旧 V1 定性为 bug。

hash/expected identity 验证本次 payload 一致，不能证明原数据 provenance、encoder 充分性、continuation 正确或真实总体 law。经验 atom 区间只覆盖冻结经验备份，不自动有统计置信、部署覆盖或 decoder 质量含义。本次没有读取 [O] 新实际执行回执，不把候选三组或旧分项验收写成已完成一般 NDU 后端。

[N] 原自然 36-plan 循环为每个 1/7/25-step 配置重新建立 sampler，从同一 seed 的 initial noise 与对应 context 启动。[N_flow] 明确 clone 初噪声并建立本次 steps+1 的线性 [0,1] 网格；.05 是 denominator 参数，不把该 decoder 的终点截到 .95。共同初噪声是合法耦合；这些不同 Euler 网格不是同一次积分轨迹的已付费前缀。因而跨网格的质量/成本比较不能直接充当一个在线 STOP/CONTINUE controller 的 action values。原负面 MSE 结果及不同 seed 的差异不因本审阅被改写；本页没有追加指标、选择 seed 或重新读数组计算。

## 7. 必须在真实接线处闭合的最小合同

| 接口 | 已有条件证明/参考行为 | 尚不能由当前分项结果替代的证据 |
|---|---|---|
| Encoder → state | [I] 联合 law、mask、terminal 充分条件 | 当前真实 encoder 的可达域充分性或误差证书 |
| Observation → nonlinear target | [O] 经验 joint atoms 与冻结 target | 总体 kernel 误差、外部可信 pins、外层 driver/噪声语义 |
| Critic → action solver | [E] 有效 continuation 与一次误差转换 | 所部署 critic 的版本、覆盖和误差；value/partition 单位一致 |
| Model/policy edit → improvement | [J] 新核残差及 terminal 漂移 | 更新后共同状态与真实新 law；仅 old-Q 梯度不足 |
| Decoder/STOP → terminal | [A,C] 有效完成 law 与实际费用 | 必需模态已完成、外部 scorer 和完整收费事实 |
| Statewise solver → shared learner | 完整反馈类/局部放松的证书 | 共享权重可表达性、实现误差或明确的新 override 策略类 |

最小修正建议是把这些字段和条件放在未来消费者的同一冻结执行合同中，而非修改已有算术/数学结果。尤其 operator kind 应区分 value、positive partition 与 BSDE coefficient；评价目标身份独立于可编辑参数；terminal completion 与实际成本必须显式给出。当前已读文档对这些边界大多已有文字限制，尚无理由以“统一 NDU”名义删除它们。

本审阅未发现必须重写冻结定理的代数错误；也没有把仍未闭合的接口判成已实现。历史 proof 的“候选/未执行”段与后续实际报告是不同时间层的原件，保留两者，当前状态应引用后一报告而不是回写旧证据。

## 来源索引

[A] Architecture：dd355e72db96adb67da6a912e02f1417903e31c5；[E] Error chain：53a849d137515a361fb23f2da4534b6595151963。
[C] Canonical bridge：1d197431fdf8206e484fd130f4d109c3f46ed6a5；原文阅读范围 JSON：fe65f52c1071fdf89311ca2a868bd3b66fe302db。
[I] Encoder：c6d8b4f9d456f376c14b4dfc2e0024ad5586b5a1；[J] Joint model/policy：6925356adbc596d4a3f064b65b810f79d42e5338。
[R] Matched proof：05cb214ac43b6394d4c2682a68d08befda565e02；实际 verification：9160828ff386b82bfa24bee0accc368ad2091d8e；README：22f97bc2e287c0b7170c4df68396cf3830a81043。
[O] JointAtom core/verifier/protocol/runner：9995843bae0263dca2ed302b2681c467df689867 / 7a65852076344a496ae8316e6037603d7d4a93bd / 5c4a0f12173beb74824a47f71fcac0da33d10149 / 65535669c67f6951e54d06dac968318400c0cbdd。
[N] 原自然采样器 run_quality.py：cd8c8fd0e6c9705c3bda62476b7cb953a37ecd40；[N_flow] 冻结 flow.py：1a159225ca2c8322f024a24d00e5d55afc52e662；[N_core] BaseDecoder：b673cb78e8c74f16de1de37cadb8ce0de7a5b045。本次具体复核 seed/context/steps、Euler/CFG 与 sample 调用段，精确范围见 pins。
