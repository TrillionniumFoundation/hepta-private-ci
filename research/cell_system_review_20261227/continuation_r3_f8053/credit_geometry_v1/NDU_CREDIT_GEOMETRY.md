# NDU 观测、局部信用与完整参数反向之间的数学接口

基线：`22314480f689a5a986ea2bcd7c6f73f85e4c487c`。这是本轮新增的推导及实现决策。完整 HIA 反向资格实验与普通学习写入集成的实际执行结果须分别附加，本文不代替这些结果。

## 1. 当前实现的语义

当前 `plasticity.rs` 对原始 checkpoint 的 Q24 eligibility 求有界历史均值，将 eligibility 和独立 modulator 分别投影到注册参数组，再相乘、逐组截断、按全局 L1 上限同比缩放。实现允许 1–8 个 modulator 维度、最多 256 个参数组；它生成无权限的充分统计，最终参数工件由 learning owner 处理。[S1]

三个对象必须各自保留身份：原始 checkpoint 与 NDU owner 提供的真实观测及其时序、授权、目标绑定；从观测构造的更新方向；以完整模型、相同目标和相同参数坐标定义的导数或有限步收益。

当前 HIA full-credit 协议定义有限窗口、固定参数、均方误差目标的完整连续反向，包含 37,212 个参数坐标、初态与输入的导数，以 Q40 实现。普通 Sparse checkpoint 的 Q24 eligibility 不会因数值格式转换就变成这一模型的导数。这一区分来自实际接口语义。[S1,S2]

## 2. 固定观测下的信用几何

令模型参数为 \(\theta\in\mathbb R^P\)，同一冻结目标为可微损失 \(L(\theta)\)，记 \(g=\nabla L(\theta)\)。采用最大化 NDU 的约定时，在此令 \(L=-J\)，并显式保留符号约定。

令 \(e\in\mathbb R^d\) 为已固定的 eligibility，\(E\in\mathbb R^{G\times d}\) 为组投影，\(B\in\mathbb R^{G\times k}\) 为 modulator 广播矩阵。若当前参数工件把组增量线性实现为 \(C\in\mathbb R^{P\times G}\)，则截断和量化前的实际参数增量为

\[
d=\eta A m,\qquad A=C\operatorname{diag}(Ee)B.
\]

这里的 \(C\) 必须由真实工件映射给出；只有组名称或 digest 时不能假定它是单位矩阵。若映射非线性，上式仅是其局部一阶形式，有限步分析须计入映射余项。

### 命题一：观测真实与方向下降各需条件

固定 \(A\) 后，严格的一阶下降需要 \(g^TAm<0\)。观测 receipt、独立 owner 和目标身份能约束来源；真实效用差本身不能推出这个内积为负。这不否认策略梯度等标量反馈方法：那些方法还需要信用估计、采样分布、基线或无偏性等额外条件。

### 命题二：可检查的有条件下降构造

取 \(m=-A^Tg\)。假设 \(L\) 的梯度在整个更新线段上为 \(\beta\)-Lipschitz，则

\[
\begin{aligned}
L(\theta-\eta AA^Tg)-L(\theta)
&\le-\eta\lVert A^Tg\rVert^2+\frac{\beta\eta^2}{2}\lVert AA^Tg\rVert^2\\
&\le-\eta\left(1-\frac{\beta\eta\lVert A\rVert_2^2}{2}\right)\lVert A^Tg\rVert^2.
\end{aligned}
\]

证明：对实际增量应用光滑函数的二次上界，再用 \(\lVert AA^Tg\rVert\le\lVert A\rVert_2\lVert A^Tg\rVert\)。因此当 \(A^Tg\ne0\)、\(0<\eta<2/(\beta\lVert A\rVert_2^2)\) 时严格下降。

若 modulator 须在 \([-1,1]^k\)，可取 \(s=\max(1,\lVert A^Tg\rVert_\infty)\)，使用 \(m=-A^Tg/s\)，并把有效步长替换为 \(\eta/s\)。这是使用完整导数的校准构造；真实 NDU 读数没有自动获得这一性质。

### 命题三：瞬时调制秩与细胞数量无等号

固定 \(A\) 后，对所有非零梯度都存在严格的一阶下降方向，当且仅当 \(\operatorname{rank}(A)=P\)。秩不足时，存在非零 \(g\in\ker A^T\)，所有可生成方向的一阶收益均为零；满行秩时，命题二给出所需方向。

因此 \(A^Tg=0\) 只表示当前可生成子空间中的驻点，不能推出 \(g=0\)，并且 \(\operatorname{rank}(A)\le\min(P,G,k)\)。当前最多 8 维 modulator 对固定观测的方向空间有明确限制。[S1] 这不等于整个系统只能学习 8 个方向：\(e,E,B,C\) 可随状态、任务和学习阶段变化，多次更新的联合方向空间可以扩大。它也不能推出必须增加到某个细胞种类数。七类功能分工、细胞实例数量、树突分支数、调制通道数和参数组数量是不同设计变量。

### 精确反例

取 \(L(\theta)=\tfrac12\lVert\theta-(1,-1)^T\rVert^2\)，\(\theta=0\)，以及 \(A=(1,1)^T\)。对任意标量 \(m\) 与实数步长 \(\eta\)，

\[
L(\eta mA)=1+\eta^2m^2\ge L(0)=1.
\]

这是固定 eligibility、固定广播子空间的反例。即使标量来自真实、独立的效用观测，也不能使该子空间内的更新下降。改变 eligibility 的符号结构、广播矩阵或组映射后，反例的前提便已改变。

## 3. 实际 Q24/Q40 更新的适用条件

设实际增量为 \(\widehat d=-\eta AA^Tg+q\)，且实现分析给出 \(\lVert q\rVert\le\delta\)。同一光滑性条件下，

\[
\Delta L\le-\eta\lVert A^Tg\rVert^2+\lVert g\rVert\delta
+\frac{\beta}{2}\left(\eta\lVert AA^Tg\rVert+\delta\right)^2.
\]

这给出量化误差被下降裕量覆盖的充分条件。\(\delta\) 必须覆盖全部乘除截断、广播与组映射误差，以及采用时的约束变换，不能只按最后一次舍入估算。

当前实现先逐组截断，再做全局 L1 同比缩放。[S1] 该操作并不自动具备欧氏投影的性质；一般方向对齐的证明也不能直接用于截断后的增量。应针对实际 \(\widehat d\) 计算 \(g^T\widehat d\)、有限步损失及约束是否成立。若采用凸可行集上的标准投影梯度路线，须另证实际代码执行的就是该投影。

完整反向模型中，输入、输出和 head bias 的原生 admission 固定为零，协议仍报告其环境空间导数。[S2] 今后的参数更新必须在真实可行坐标上实现；环境空间导数非零不等于当前 profile 允许写入该坐标。

## 4. 对 stem 与七类细胞的直接实现决策

继续复用共同生命周期、状态提交、资源边界、原 owner 和恢复语义。计算核及信用语义需独立版本化。现有 `CellDefinitionV2` 已绑定角色、参数工件、state schema、port ABI、owner 和目标，可作为接入点；新增接口应复用这些实际身份。[S3]

下一项信用绑定至少须覆盖：参数工件及坐标布局、计算核版本、状态与 reset 语义、目标及最大化/最小化约定、窗口与平均方式、eligibility/完整导数的类型、参数组到工件的映射、量化与缩放、真实可行更新域。这是尚待实现的契约要求，不是已经存在的新权限。

| 功能族 | 这一推导要求的下一项验证 |
|---|---|
| PERC | 表征误差经真实 encoder 与输入坐标回传；跨模态尺度不能只靠名称对齐 |
| MEM | 写入、检索与参数固化分开计成本；reset 或遗忘边界明确截断哪些信用路径 |
| PRED | 预测损失与长期 NDU 的对应关系单独校准，避免把可预测性当成效用 |
| CTRL | 实际决策所用价值/策略目标与 NDU 绑定，验证方向和收益 |
| VERIFY | 在独立未来样本上判断候选，保留评价来源，避免候选自评形成循环 |
| ACT | 建议与有权限的执行提交保持原边界；目标包含实际行动成本和失败结果 |
| LEARN | 用完整导数校准局部信用，记录更新方向、保留能力与资源成本，再提出候选 |

这些是七个功能族的接口和研究任务。完整 HIA smoke 模型的七个四维输出 head 不能证明已经形成七个训练完成的认知模块。

## 5. 与近期计算神经科学的关系

Francioni 等在小鼠脑机接口任务中观察到与单个神经元任务作用相关的树突教学信号，并用定向扰动检验其学习作用。该结果支持把向量化信用作为可检验机制；它没有替 Hepta 给出 \(A\)、\(m\) 或下降保证。[N1]

树突计算与 attention 的对应研究为不同细胞核内部的状态和稀疏计算提供结构假设；其具体模型的上下文长度和收益须按原文设定理解，不能外推为当前 HCSN 的实测能力。[N2] 近期临界动力学研究给出跨模型观察及训练干预结果，适合作为稳定性和持续学习的可测假设，不能让所有细胞共享未经检验的临界常数。[N3] ICML 2026 的 modular-memory position paper 区分 in-context 与 in-weight 学习，为 MEM/LEARN 分工提供研究组织方式；它属于立场论文，不是 Hepta 上的实证。[N4]

## 6. 下一次方法实验的比较对象

完整反向资格实验通过后，应固定同一参数版本、数据、目标和可行更新域，再比较完整梯度、当前局部信用加标量调制、向量调制，以及用 \(-A^Tg\) 构造的校准参照。最后一种依赖完整导数，其所用信息和成本须单列。

每个候选须记录实际方向的 \(-g^T\widehat d/(\lVert g\rVert\lVert\widehat d\rVert)\)（零向量另列）、有限步目标变化、独立未来任务表现、保留能力、错误/拒绝率，以及 native、参照、评估和数据获取的全部成本。不得把重复运行、复制输出或被拒绝的候选计入新的学习成功。

这些方法比较尚未执行。已完成的 12 组端点区间分析证明的是各冻结候选在指定连续目标上的有限步关系；它不能自动验证普通 NDU 学习链、分布外收益或递归自我改进。

## 来源

- [S1] 固定提交的 [plasticity.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/22314480f689a5a986ea2bcd7c6f73f85e4c487c/codex-rs/hepta-neuron/src/plasticity.rs)，blob `e8918cea2b8eee409bbdc122c0fa4fdd42a2edca`。
- [S2] 先于科学测量推送的 [FULL_CREDIT_PROTOCOL_V1.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/22314480f689a5a986ea2bcd7c6f73f85e4c487c/research/cell_system_review_20261227/continuation_r3_f8053/temporal_full_credit_v1/protocol/FULL_CREDIT_PROTOCOL_V1.md) 及同目录的 `PREMEASUREMENT_CLARIFICATION.md`。
- [S3] 固定提交的 [cell_role.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/22314480f689a5a986ea2bcd7c6f73f85e4c487c/codex-rs/hepta-types/src/cell_role.rs)，blob `b199071fc551314263d1904c537c83bae3e5084b`。
- [N1] Francioni et al. (2026), [Vectorized instructive signals in cortical dendrites](https://www.nature.com/articles/s41586-026-10190-7), Nature 652, 1254–1263, published 25 February 2026.
- [N2] [Dendritic computation bridges neuroscience and foundation models](https://www.nature.com/articles/s41467-026-77929-8), Nature Communications 17, 11654, published 15 October 2026.
- [N3] Vock & Meisel (2026), [Critical dynamics governs deep learning, enhancing performance, enabling continual learning and mitigating model collapse](https://www.nature.com/articles/s41467-026-79645-9), Nature Communications 17, 12512, published 18 December 2026.
- [N4] Dorovatas et al. (2026), [Position: Modular Memory is the Key to Continual Learning Agents](https://proceedings.mlr.press/v306/dorovatas26a.html), ICML, PMLR 306, 169999–170016.

公式与命题为本轮在所列假设下得到的推导。代码身份及外部文献的核验记录见 `CREDIT_GEOMETRY_SOURCE_EVIDENCE.json`。
