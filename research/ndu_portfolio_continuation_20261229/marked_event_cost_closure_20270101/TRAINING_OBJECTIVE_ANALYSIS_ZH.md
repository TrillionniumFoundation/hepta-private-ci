# 当前全局 NDU 训练目标：等价性、风险诊断与动态接线条件

日期：2027-01-01（America/New_York）。本审阅固定训练证据基线为 `8403ecd72bcc57559ac3b1a6cea24184d46dd1c1`；第 7 节另读并发提交 `6680ca55b54b64c4a5c3dc96f127eb514fe099ef`，不回写基线判断。本文是现有训练的数学与源码审阅，以及已公开标量的独立重算；新增模型调用、权重加载、训练更新和私有数据读取均为 0。

## 1. 审阅结论与证据范围

现有四臂实验完成了真实 HCSN 参数更新，但优化对象是单层、固定两任务混合分布的风险调整分数。单层求根 `U=H^{-1}(F_beta)` 不改变同一可行集上的最优参数集合；当前方向实现又显式采用 `D∇U=∇F`，并在 F 上回溯。因此，不能把这次更新解释为 rho/lambda 带来的独立递归效用机制。beta 仍改变 F 及其梯度，不能把整个 NDU 风险项说成被消除。

依据为[原训练读报](../natural_inputs/global_ndu_training_round_v1/README_ZH.md)、[原 RESULT](../natural_inputs/global_ndu_training_round_v1/actual/results/RESULT.json)、[本轮公开标量读回](OBSERVED_TRAINING_READBACK.json)与[冻结科学源码恢复说明](../natural_inputs/global_ndu_training_round_v1/SOURCE_RESTORE.md)。原 RESULT 的 SHA256 为 `d0ee406e8cf6815687c17364471b66a2acc812c700e134a5f590fa4dcb9dc080`。源码由 `research/source-snapshots/INDEX.json` 中 `global-ndu-training-round-v1` 条目绑定；以下审阅实际读取了对应 Git blob，没有把恢复目录的缺失误判为缺少原实现。

| 冻结文件 | 实际读取的 Git blob | 与结论有关的实现 |
| --- | --- | --- |
| training_update_utils.py | `a906e1a8a9a38a63fdd4a61498610ba55988af9a` | 先将 gradient_u 乘 denominator 得 gradient_f，再按参数组归一化方向 |
| training_updates.py | `1200279374cac9897298dc594b0dd40d8a08d98f` | 完整 128 原子取 cotangent；同参数世代分块重放；以候选和当前 rhs 的差作 F 回溯门 |
| METHOD_AND_PROOFS_V1_ZH.md | `8d6a299634e1537610955ba53c43a036583faec6` | 已有单层等价性与完整 law 反传推导；本文将它们应用于本次诊断，不作为新定理 |

每个 split 有 64 图像与 64 语音，互为独立任务数据，不是同一语义 context 的配对多模态输出。每原子权重 p_i=1/128；图像分数为 `−0.25−image MSE`，语音分数为 `−0.25−0.5×waveform MSE`。固定系数指定了任务尺度与偏好，尚不能解释为已经学到的跨模态语义效用。四臂各六次实际更新；两种架构中的 NDU 臂在 validation/test 共同 U 上均略低于对应 mean 臂，全部终态语音 MSE 仍差于静音和训练均值语音。原有质量负结果保持。[原读报 §2—3](../natural_inputs/global_ndu_training_round_v1/README_ZH.md)

## 2. 单层求根与实际训练方向的等价性

令固定 profile 下

\[
H(u)=(1+\rho)u+\lambda\log\cosh u,\quad
F_\beta(\theta)=\mu_\theta-\beta(\sqrt{1+v_\theta}-1),\quad
U(\theta)=H^{-1}(F_\beta(\theta)).
\]

当 \(\lambda\ge0\)、\(1+\rho-\lambda>0\) 时，\(H'(u)=1+\rho+\lambda\tanh u>0\)，且 H 为实数到实数的严格递增双射。故对任意两个同域参数，\(U(\theta_1)\ge U(\theta_2)\) 当且仅当 \(F_\beta(\theta_1)\ge F_\beta(\theta_2)\)。在共同可行集 \(\Theta\) 上：

\[
\operatorname*{argmax}_{\theta\in\Theta}U(\theta)
=\operatorname*{argmax}_{\theta\in\Theta}F_\beta(\theta).
\tag{1}
\]

这不要求神经网络目标凸，也不证明最大值存在、有限训练收敛或求得全局最优。如果改变 rho/lambda 同时改变根的合法域、可行集或其他门，不能跨这些不同问题直接使用 (1)。本次固定 rho=.02、lambda=.005，D=1.02+.005 tanh(U)>1.015。在可微点、固定 profile 下，隐式微分给出

\[
\nabla_\theta U=\frac{\nabla_\theta F_\beta}{D},\qquad
D\nabla_\theta U=\nabla_\theta F_\beta.
\tag{2}
\]

冻结实现用 (2) 构造每个参数组的方向 `g_F×max(1,||theta_group||)/max(||g_F||,1e−8)`，候选步长为 \(2^{-6-j}\)、j=0,…,5；Armijo 门比较 F 增量与 `1e−4×eta×slope+8e−12`。在相同初始化、beta、可行门和精确实数运算下，这条更新轨迹不依赖用哪个满足上述条件的 rho/lambda 来表示同一个 F。有限精度求根与舍入差别不构成独立效用机制。直接对 U 用其他优化器时，步长、正则化和数值门可能不同；这里不将代码特定结论泛化到所有算法。若把 rho/lambda 本身设为可训练参数，(2) 也必须加入它们对 H 的直接导数。

多时段递归不会被同一论证整体消去。例如固定概率下 \(U_0=H_0^{-1}(\Phi_\beta(V_1))\)、\(V_{1j}=H_1^{-1}(F_j(\theta))\)，则

\[
D_0\nabla U_0=\sum_j a_j\,D_{1j}^{-1}\nabla F_j,
\qquad a_j=\frac{\partial\Phi_\beta}{\partial V_{1j}}.
\tag{3}
\]

不同状态的 D_1j 及依赖 V_1 的 a_j 一般不同；乘一个根节点 D_0 不能将它们全部消去。为使 (3) 具有实际意义，需要真实条件分支与对应的继续价值，而不只是把同一终态评分重复套壳。

## 3. 有限 law 的完整 cotangent

取合法有限分布 p_i≥0、Σp_i=1，结果 y_i，\(\mu=\sum_i p_i y_i\)、\(v=\sum_i p_i(y_i-\mu)^2\)、\(s=\sqrt{1+v}\)。固定 beta，并沿概率单纯形切向变化 Σdp_i=0，有

\[
dF_\beta=\sum_i p_i\left[1-\beta\frac{y_i-\mu}{s}\right]dy_i
 +\sum_i\left[y_i-\frac{\beta}{2s}(y_i-\mu)^2\right]dp_i,
\quad dU=\frac{dF_\beta}{D}.
\tag{4}
\]

证明只需代入 \(d\mu=\sum p_i dy_i+\sum y_i dp_i\) 与 \(dv=2\sum p_i(y_i-\mu)dy_i+\sum(y_i-\mu)^2dp_i\)。概率 cotangent 可以整体加任意常数，因为 Σdp_i=0。

当前固定 128 原子训练只有 (4) 第一项，系数为 \(p_i r_i\)，其中 \(r_i=1-\beta(y_i-\mu)/s\)，且 \(\sum_i p_i r_i=1\)。完整 law 先算 cotangent、再同世代分块重放的实现正好对应这一项；它不是小批量 NDU 的平均。若未来控制或模型改变转移概率，必须覆盖第二项或使用数学上等价、已核条件的路径重参数化/概率梯度估计。仅对固定样本 y_i 反传并不会自动学到动作如何改变未来条件 law。

## 4. 全方差分解与最终点诊断

令 M 为模态/任务标签。精确恒等式为

\[
\operatorname{Var}(Y)
=E[\operatorname{Var}(Y\mid M)]+\operatorname{Var}(E[Y\mid M]).
\tag{5}
\]

本次两个等权任务因此满足 \(v=(\sigma_I^2+\sigma_S^2)/2+(\mu_I-\mu_S)^2/4\)。这区分任务内部的样本差异与两个任务分数均值的差异。再以动作前完整可用信息 C 条件化，同样有 \(\operatorname{Var}(Y)=E[\operatorname{Var}(Y\mid C)]+\operatorname{Var}(E[Y\mid C])\)。只有前一项表达同一条件信息下仍存在的未来不确定性；从不同输入/任务汇成的无条件散布不能直接代替该条件风险。更不能由两份不配对数据恢复同一 context 下多个输出的联合依赖。

下表由固定原 RESULT 的 128 个公开 continuation 值独立重算。它们与本次读回一致；表中因子统一按共同评价 beta=.1，百分数表示 \(100(r_i-1)\)。

| 最终点 | 最小因子偏离 1 | 最大因子偏离 1 | 任务均值差贡献 / 总方差 |
| --- | ---: | ---: | ---: |
| original_ndu / train | −0.340558% | +1.376252% | 70.781849% |
| original_ndu / validation | −0.325664% | +1.139875% | 74.988537% |
| original_ndu / test | −0.320737% | +1.343635% | 72.623622% |
| context_ndu / train | −0.349758% | +1.294423% | 73.114023% |
| context_ndu / validation | −0.339041% | +1.160747% | 77.615443% |
| context_ndu / test | −0.331219% | +1.388273% | 74.014447% |

全部四臂、三个 split 的 12 个最终点上，因子范围为 **0.9965024177800582—1.0138827293508208**，即 **−0.349758% 至 +1.388273%**；任务均值差占总方差约 **70.768493%—77.615443%**。因此“约 1% 量级的标量重权”成立，“全部扰动不超过 1%”不成立。这是当前分数单位、模态系数和样本上的诊断，不是跨任务的一般结论。[读回原值](OBSERVED_TRAINING_READBACK.json)

独立重算的 48 个标量诊断与读回最大绝对差为 2.220446049250313e−16；12 个全方差分解的最大残差为 1.734723475976807e−18。使用 Python stdlib binary64，不作向外舍入证明。这次读取没有重算模型、梯度或训练，也没有重新执行原独立审计。

必须保留以下限制：mean 臂实际训练 beta=0，其训练 r_i 恒为 1；读回对它们列出的 beta=.1 因子仅是共同评价诊断。表格只覆盖最终点，不能声称六次实际梯度点全部满足该范围。小的权重变化也不直接给出同样小的相对梯度变化：若 \(|r_i-1|\le\varepsilon\)，可得

\[
\|\nabla F_\beta-\nabla\mu\|
\le\varepsilon\sum_i p_i\|\nabla y_i\|,
\tag{6}
\]

但右边通常不能换成 \(\varepsilon\|\nabla\mu\|\)，因为样本梯度可能相消；参数组归一化与离散回溯接受也可能放大路径差别。当前诊断不能因果归因 NDU 臂为何略差、语音为何恶化，不能把风险项宣称为无效，也不能据此保证扩大 beta 有益。

## 5. 保留原目标的对照，与改变目标的实验

| 实验问题 | 必须固定或明确变化的对象 | 合法结论边界 |
| --- | --- | --- |
| 验证单层表示等价性 | 相同 F_beta、初始化、law、可行域；比较直接 ∇F 与 D∇U | 检查数值实现差异；不把 rho/lambda 的求根重表示当新偏好 |
| 优化原目标更有效 | 固定 beta=.1 和评分/样本定义，比较方向、归一化或步长算法，并统一计量实际工作 | 可判断同一目标下的优化质量与成本；候选被拒绝仍计费 |
| beta=0 与 beta=.1 对照 | 明确训练目标已不同，保留共同 U 和逐模态评价 | 当前四臂已提供这一有限对照；不能改称同目标算法比较 |
| 加逐模态质量约束 | 明确新增 \(L_m(\theta)\le\tau_m\)，阈值、比较集与预算事先固定 | 这是更小可行集上的新问题；可行性、代价与收益都需验证 |

例如在原 F_beta 上加语音和图像上限，得到 \(\max_\theta F_\beta(\theta)\) subject to \(L_{speech}\le\tau_{speech}\)、\(L_{image}\le\tau_{image}\)。它准确表达“组合改善不能靠某一模态超出允许退化”，但不能把旧实验事后判作这个新目标的优化结果。软惩罚、改变模态权重、扩大 beta 或加入资源成本也都应分别记录目标变化。更换目标不保证可行、泛化或优于原方法；任何新结果须保留原负结果、开发留出已访问事实、预先冻结的比较与实际总成本。[既有质量与成本定义](../natural_inputs/global_ndu_training_round_v1/README_ZH.md)

## 6. 走向真正动态 NDU 必须新增的观测和价值路径

现有结果证明“自然数据误差→完整有限 law cotangent→真实 HCSN 更新”已接通。要训练用户提出的动态多输出组合，至少需要把以下对象放进同一可核轨迹，而不是只更换终态损失名称。

1. **动作前条件信息与共同任务。** 记录共同 context、编码状态、已生成内容、可用观察时刻和剩余预算。对部分可观测任务明确历史或 belief 的语义。需要配对语义任务或明确联合生成实验，才可检验同一条件信息下文字、语音、图像、视频的收益与冲突。
2. **合法动作与条件 law。** 动作定义为可实际执行的模态/解码器/计算分配/停止选择；为每个合法动作提供下一状态、联合输出评分、事件 fee、持续时间和终止的条件分布。真实采样、模型拟合或精确生成 law 分别标注；重复不同输入的横截面评分不等于同一动作前条件下的随机分支。校准须覆盖控制器实际访问区域。
3. **逐时段继续价值。** 保留终端评价与各中间状态的 V_k、条件分支、动作和费用，用已经选定的离散/连续 NDU 时钟定义递推；本目录的 marked-event 公式只在其声明条件下适用。控制重规划使用相同条件递归，而非每步重新最大化不同无条件混合方差。HCSN 内部有很多计算步，本身不证明已经优化这种多时段效用。
4. **跨路径训练与实际执行闭合。** 梯度须覆盖 (4) 的相关项及 (3) 的中间价值链，终端质量规则应独立于被评控制器；记录实际状态→选择→执行→反馈，区分训练估计与推理策略。硬预算须进入状态和可行集，不能仅由期望费用替代。学习、搜索、失败试探、通信、存储和部署转换的成本需要同一比较口径。

HIA 可以承载已经明确的条件 law、状态转换、cotangent 或策略执行内核，并让类型、内存、时钟和结果码成为可核合同；它不会替代缺失的联合 law、训练数据或质量证据。当前单层等价性不否定动态目标的可能性，而是指出下一次训练必须在哪些可观测对象上与现有四臂实验产生实质区别。

## 7. 并发 Cell 提交的限定增量

已通过 GitHub 按提交读取 [6680ca5 的 CURRENT_CELL_SYSTEM_STATUS_ZH.md §11](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6680ca55b54b64c4a5c3dc96f127eb514fe099ef/research/cell_system_review_20261231/CURRENT_CELL_SYSTEM_STATUS_ZH.md)，文件 blob 为 `81327b7bf2d55a5ac45af5b6cecb9daf823caaf3`。它增加了固定 D5 连续 HMM 到 Gaussian 模型的 law/完整字节映射、风险边界门和条件 Q16 同格证明。这些结果提供了一个可落实条件 law 与动作数值语义的有限实例，不能继续把该方向概括成“完全没有条件分布”。

同一摘要明确保留关键边界：7 份模型 fixture 的映射没有执行 native 或采用；1,705 个 Q16 动作的同格证明依赖声明的误差和转换条件；旧 frame offset136 是消费第 t 个观察之前的预测，不能当作已看完 t 步后的下一动作前预测。新的只读 forecast 当时仍处于静态冻结，官方解析/编译/VM/native 和 owner 采用均为 0；完整成本资格与 owner 采用次数也为 0。因而它收窄了有限预测模型映射的缺口，但尚未补齐第 6 节的真实 observation→forecast→action→下一任务使用链，也没有改变本次独立两任务训练缺少共同多模态条件 law 的结论。上述是该并发提交的状态核对，不是重跑其科学或工程资格。
