# Hepta 多模态输出组合与全局 NDU：仓库审计、数学模型和执行结果

审计日期：2026-12-18（America/New_York）。本报告区分主线源码、研究分支的既有结果、本轮新增修改和本轮重新执行的验证。所有“最优”结论都指明它优化的模型、策略类、信息集和资源范围。

## 1. 主要判断

**这个方向可行。适合 Hepta 的数学对象是“受资源约束的多模态联合生成过程，以及它的递归效用最优控制”。** Encoder 给生成系统提供初始信息状态；多模态神经算子推进输出；控制器根据实际生成反馈调整计算分配、生成动作和停止时机；全局 NDU 评价完整轨迹，并为共享生成参数、局部 neuron/cell 参数和控制策略提供训练目标。

现有仓库已经有相当多的相关基础：递归效用、条件协方差与 Z 回归、固定点数值、生成反馈状态机、有限联合控制、真实 encoder 的特征实验，以及固定媒体 codec 上的联合训练。现有实现还没有完成可学习 encoder、自然媒体 decoder、全局递归控制和实际生产 CellUpdate 的完整四模态训练闭环。

本轮已在以固定 main 为基线的 PR 分支中修复两项会污染 NDU 估计的数值问题，新增有限联合控制研究 API 与真实反馈 owner 测试，并补齐 CI 调用策略检查。这些改动已发布，尚未合入受保护 main。173 项 NDU 原生测试全部通过，固定 450722de 的 blocking-ci、v8-canary 和 architecture convergence 最终也均已 success。研究方面完成共同噪声/资源时钟的解析与 Colab 采样对照，接续实际凸 critic 结果做均值、均值加方差两轮冻结对照，并证明连续风险区间的真实策略损失：原值 0.25，均值边界后约 0.22446/0.11172，均值与方差边界后约 0.0036892/0.00515445。结果同时保留所有拟合目标上升与非零策略损失。一般 NDU 参数敏感度和有界联合 law 的误差传递也已完成独立互审。接续工作已完成 264 次实际 CE 求解对照及完整原件核验，发布完整来源的多行 critic、参数冷加载、历史预测和来源分离的留出评价源码；其中后续 Cell 集成代码仍待固定版本的原生门。

## 2. 审计对象与覆盖

初始主线盘点与递归研究来源见下表。进一步远端复核发现 main 前进到 45f4d808197b04a6a68ba4b2ac3d6f0c80944573，其第一父提交正是原 14454；完整树差量仅为四个 worker 文件、73 行增加与 9 行删除。已逐段读完：text、single feature、batch 和 shared V3 的内存观测保留已加载驻留量与 driver 观测的较大值，V3 在摘要前规范化；新增两项并扩展一项测试。文件总数、Cargo manifest 与模块文档没有变化。本轮尚未把该主线修复记为已有 A/F 固定门的执行内容。先前受控生成前沿 e65be614366869213b4d49268a9af89b0e90114b 相对 09c 新增 5 个提交、127 个研究文件。最新再次读取的前沿为 a355b451d226d24c01d508362ee91f64a92d9437：e65→a355 又有 15 个提交、746 个变化文件，研究目录之外恰为两项共享终局测试 fixture 文件及一个固定源工作流；新增研究原件包含自然视频组装、环境恢复与连续内层分配结果。已补读独立计算时钟、平方根内层分配、严格整数贪心证明及其实际参考源码/报告，并核对环境恢复和自然视频来源接收的当前范围。A 的原生记录继续绑定原 ad3f 源码；最终四包门将使用已冻结的 L1 提交 956a8b50，继承 I 的读取后时钟修正、J/K 的完整来源与多行拟合，并加入多来源参数发布和文件冷加载。未执行的中间候选没有独立通过记录，新增研究材料也不计作 Rust 执行结果。

| 对象 | 固定提交 | 主要用途 |
|---|---|---|
| 初始 main 审计快照 | 14454b96147fb56f24b9ac83fc61c0b08a2cc6d7 | 全仓文件、模块注册表、现行开发文档和 NDU 主线 |
| research/ndu-recursive-multistep-20261218-81f0 | 9a87046655d881b34b52817bd753d9cffdc3b17a | 多步递归控制、风险时钟、critic、真实特征实验 |
| research/ndu-controlled-generation-20261213 | f430cbd333d46f53f505372a935e78e062937b0c | 受控生成、联合 law、owner 接线、四媒体有限训练 |

下述受控生成分支在工作期间先前进到 843c1a7a、00da7b1316e0db5ba2db218314d1d927231971ec，再到 09c83d7406bae8e0b063f4b094f0c233a5d60326。已补审 F32WordCell core（302 行）和 tests（279 行）：它把保留的 F32 原字、状态与 mask 接到现有 Cell 推理 owner。00da 到 09c 的 11 个提交涉及 341 个文件，其中 333 个是实验/原件归档，源码涉及 7 个 neuron 文件，另有一份 CI workflow。实质新增行为是在 control 返回后、Cell owner 写入或读取 pending 失败时保留原始 control 结果和冻结请求的 OwnerAfterControl 错误。它与本轮完整 control 结果持久化互补；getter 和新错误字段已通过实际三方合并核对。下文既有实验继续引用原固定提交，不把其他固定源码的旧测试转算到新布局。

固定 00da 来源中的[受控生成状态](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/00da7b1316e0db5ba2db218314d1d927231971ec/experiments/multimodal_output_portfolio/control/CURRENT_STATUS_20261214_ZH.md)记录：真实四模态 first12 前向已有实际结果；完整 64-bank、自然输入组装和四模态训练仍开放。私有 owner 的 391 项测试通过后 fix 超时；另一次持久化工程在 test 编译阶段失败，已提交一行修复而未完成修后门。这些是该分支的固定来源记录，本轮没有重新运行这些整包门或独立收齐其全部大原件。

初始 14454 固定树包含 **12,595 个受版本管理文件、176,181,489 字节 Git blob 内容和 239 个 Cargo manifest**。完整盘点覆盖 40 个注册模块及其技术文档和源码根；本轮深入逐段审阅集中在 NDU、条件矩、系数转换、递归效用、生成反馈、控制求解和两条研究前沿。文件枚举与模块覆盖不等于已经逐行证明所有 12,595 个文件正确。

执行主线文档验证得到：

~~~text
python3 scripts/hepta-docs.py verify --profile development
PASS_HEPTA_DEVELOPMENT_DOCS_V8
~~~

验证器列出 40 个模块、205 项契约、58 项协议、67 个数据域、91 个工作包、40 份技术指南。工作包注册状态为：

| 注册状态 | 数量 |
|---|---:|
| source_implemented | 25 |
| source_implemented_execution_pending | 20 |
| source_implemented_semantic_review_pending | 2 |
| planned | 43 |
| blocked_external | 1 |

这些状态适合定位研发工作，不能据此计算一个“全系统完成百分比”。主线模块注册信息仍明确显示：默认 learning loop 未建立，部分 inference 和 Neuron daemon 生命周期尚未产品组合，NDU 的已组合路径主要是显式、只读或受配置控制的消费路径。

主线快照中没有 .hia 源文件；HIA 的相关实现和实验位于其他仓库、分支及资格工作中。这个计数只描述该主线快照。

主要来源：

- [主线开发规范](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/14454b96147fb56f24b9ac83fc61c0b08a2cc6d7/docs/DEVELOPMENT.md)
- [NDU FBSDE 规范](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/14454b96147fb56f24b9ac83fc61c0b08a2cc6d7/docs/learning/NDU_FBSDE_SPEC.md)
- [递归研究前沿](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/9a87046655d881b34b52817bd753d9cffdc3b17a/experiments/multimodal_output_portfolio/control_20261214/multistep_20261218)
- [受控生成研究前沿](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f430cbd333d46f53f505372a935e78e062937b0c/experiments/multimodal_output_portfolio/control/continuation_20261217)

## 3. 从 encoder 初值到全局 NDU

### 3.1 初值应包含什么

令输入为 \(x=(x^{text},x^{audio},x^{image},x^{video})\)，可用性掩码为 \(M\)。一个可实施的初值是

\[
h_0=E_\phi(x,M),\qquad
S_0=(h_0,Y_0,P_0,B_0,\mathcal I_0),\qquad
Y_0=I_\beta(h_0,\xi_0).
\]

这里 \(Y\) 是当前联合生成状态，\(P\) 是偏好/需求状态，\(B\) 是剩余资源，\(\mathcal I\) 是控制需要的信息。随机初值 \(\xi_0\) 和后续创新使同一输入可以产生多个合法输出。确定性编码可以作为条件，却不会单独产生非退化条件输出分布。

Encoder 的输出维数和 cosine 对齐不能证明控制充分性。一种可核验的充分条件是：相同编码状态保留同一合法动作、停止、预算可行集和终端评价，并对每个合法动作及相关 continuation 函数保留同一条件递归算子。用联合 law 建立条件时，需要下一充分信息状态、完整费用、持续时间与终端完成结果；一般依赖 Z 的 driver 还需要 innovation 的联合配对与坐标解释。压缩丢掉决策信息时，应保留缓存、历史或 belief state。

更精确地，令 \(\Phi_n\) 把当前可观测信息状态压缩为 H_n，\(T_{n,a}\) 为固定生成参数下的递归算子。若合法动作和终端目标保持一致，且对所有相关 continuation 函数 f，
\[
T_{n,a}(f\circ\Phi_{n+1})(s)
=\overline T_{n,a}f(\Phi_n(s)),
\]
则有限时域 Bellman 归纳给出 \(V_n=\overline V_n\circ\Phi_n\)，压缩状态上的最优反馈可在原问题中达到同一值。这个结论要求可拼接控制类和原问题的动态规划条件；固定共享参数的神经策略类另作评价。

若在相同合法动作和所需有界函数类上，单步算子压缩误差统一至多 \(\epsilon_n\)、终端误差至多 \(\epsilon_N\)，continuation 的 sup 范数传播系数为 \(\bar d_n\)，则从 \(\Delta_N=\epsilon_N\) 逆推 \(\Delta_n=\epsilon_n+\bar d_n\Delta_{n+1}\) 即控制值误差；提升后的压缩最优策略损失至多 \(2\Delta_n\)。这将 encoder 选择与最终控制损失直接连接。一个双输入反例也说明：两种输入若需要相反动作、却被编码为同一状态，任意只依赖该编码的策略平均成功率只能为 1/2，完整输入策略则为 1。更精确的后续求解不能恢复已被删除且反馈也未提供的信息。

完整归纳、联合 law 条件、近似压缩界和反例见 [ENCODER_CONTROL_SUFFICIENCY_ZH.md](ENCODER_CONTROL_SUFFICIENCY_ZH.md)。

原始 NDU 的偏好规则控制也应保留。冻结外部评价目标、utility 函数族与比较尺度，并不意味着禁止偏好状态演化或禁止带调整代价的偏好控制。必须区分运行时可控偏好、生成/策略权重，以及外部评价的定义。定义依据包括[原 NDU 仓库固定 TeX](https://github.com/TrillionniumFoundation/NDU/blob/f44cdee08c20f5883f1bd8588245f11301326dd5/papers/Neural_foundations__ECTA_/source/ECTA.tex)。

### 3.2 优化对象

控制可以写成 \(a_t=(u_t,r_t,s_t,\vartheta_t)\)，其中 \(u_t\) 是模态/神经算子的资源分配，\(r_t\) 是生成或 refinement 动作，\(s_t\) 是继续/停止，\(\vartheta_t\) 是准许的偏好调整。权重参数 \(\Theta\) 决定 encoder、状态核、decoder 和 policy；一次推理中的已选权重保持固定，训练生成新的候选权重。

一个 Brownian 特例为

\[
dS_t=b_\Theta(S_t,a_t)\,dt+\Sigma_\Theta(S_t,a_t)\,dW_t,
\]
\[
dU_t=-g_\psi(t,S_t,a_t,U_t,Z_t)\,dt+Z_t^\top dW_t,
\qquad U_T=G(Y_T,\text{外部目标}).
\]

目标是 \(\sup_{\pi,\Theta}U_0^{\pi,\Theta}\)，并同时满足实际资源、合法动作、终端输出和模型接口约束。优化仅限预先声明的共享参数与策略类；若 Θ 已包含 policy 权重，则 π=π_Θ，不能额外采用逐状态自由 Bellman 策略。跨任务训练还应固定任务分布并评价同一 Θ 的聚合初始效用。离散 token、事件和工具反馈需要相应的跳跃/离散转移模型；不能因表达形式方便就把所有输出当作连续扩散。

停止应以停止时刻 \(\tau\le T\) 或等价的吸收状态单独建模。上面的扩散描述继续生成的区域；停止时采用实际完成输出的终端评价，并结算最终费用。必需媒体尚未完成时，STOP 可能不属于合法动作。一个普通漂移参数不能代替这些边界与完成规则。

“全局”意味着多输出联合质量、时间对齐、互补性、错误联动和全部成本进入同一轨迹目标。例如文字正确而配音相反、视频与声音错位，都可能使联合质量显著下降。分别优化四个 head 的边缘分数，通常不足以恢复这个联合目标。

### 3.3 与 Merton 问题的对应

| Merton 对象 | Hepta 中可用的对应 |
|---|---|
| 资产持仓 | 对多个实际生成过程的同时分配或可执行计算配置 |
| 财富状态 | 联合生成状态、已产生质量、剩余资源和信息状态 |
| 收益与风险 | 条件质量改善、联合错误、生成创新和资源随机性 |
| 消费/终端财富 | 过程输出、终端完整媒体及用户任务结果 |
| 动态再平衡 | 根据实际生成反馈调整模态和 neuron/cell 计算 |

这个对应提供控制结构。文本、音频、图像和视频并不天然是可加、可替代、可卖空的金融资产；实际生成动作和可行域必须独立建立。

只随机抽取一个 head 的混合策略与同时生成多路输出也不同。线性期望目标下，单纯随机混合并不会自动获得分散化收益；风险与互补性来自实际联合生成 law 和联合评价。

## 4. 共同噪声、资源时钟与可解控制核

### 4.1 三种操作对应三种模型

若第 m 个私有生成过程按资源时钟 \(\tau_m(t)=\int_0^t u_m(s)ds\) 推进，在合适适应性条件下，私有扩散的物理时间强度是 \(\sqrt{u_m}\sigma_m\)，其协方差贡献为 \(u_m Q_m\)。把它写成 \(u_m\sigma_m\) 会错误地产生 \(u_m^2 Q_m\)。

进一步假设私有 driver 相互独立且与共同 driver 正交，共同因子的暴露增益对份额线性。在同一物理时钟下定义

\[
C(u)=\sum_m u_m C_m,\qquad
A_{\mathrm{sim}}(u)=\sum_m u_m Q_m+C(u)C(u)^\top.
\]

如果执行器是在不同时间段切换到不同模式，则相应理想快速切换/时间平均模型的局部协方差为

\[
A_{\mathrm{switch}}(u)=\sum_m u_m(Q_m+C_mC_m^\top).
\]

这是冻结同一状态后的局部 generator。常系数固定份额时，它也给出相应平均模型的有限时间协方差；状态依赖或自适应真实切换还需实际转移或平均化条件。真实二元切换器的瞬时费用若不同，不能直接把分数份额模型的最优点称为可执行解。

当 \(u_m\ge0,\sum_m u_m=1\) 时，两者之差满足

\[
A_{\mathrm{switch}}-A_{\mathrm{sim}}
=\sum_m u_m(C_m-\bar C)(C_m-\bar C)^\top\succeq0,\quad
\bar C=\sum_m u_m C_m.
\]

因此两个系统可以在所有单一模态端点具有完全相同的协方差，却在混合配置下产生不同风险和不同最优分配。这项模型识别不能只靠每个 head 各跑一次单独实验。

同一个 Brownian 路径的不同时间缩放也不能直接当作共同 filtration 下的两个 Brownian driver。以 \(W_t,W_{2t}\) 为例，联合过去包含整个 \(W\) 到 \(2t\) 的路径；当 \(0<h\le t\) 时，慢分量的 \(W_{t+h}-W_t\) 已经可知，条件均值不是零。重用随机 seed 不能替代正确的联合噪声与信息模型。

这里 A 是 forward 状态的瞬时协方差率。若回归 driver 是原始标准 Brownian 增量，其协方差仍为 \(\Delta t I\)，变化的是状态扩散和 Z；若 driver 是输出残差，在冻结系数与固定份额时其协方差为 \(\Delta t A(u)\)，一般连续模型中仅为局部首阶式。采用它作 BSDE driver 还需核对鞅表示、支持子空间和正交残差。

### 4.2 HJB 和局部组合优化

固定生成参数，在支持动态规划、可按当前信息拼接的 admissible 控制类上，若充分状态为 Markov、标量递归效用具有所需比较性质且值函数足够光滑，一般 NDU 的继续方程为
\[
0=V_t+\sup_a\left\{
b_\Theta^\top\nabla V+\tfrac12\operatorname{tr}(A_\Theta D^2V)
+g_\psi(t,S,a,V,\Sigma_\Theta^\top\nabla V)
\right\}.
\]
这给出 forward 生成器、全局 NDU 和动态 output allocation 的直接关系。固定共享参数的神经策略类通常不具备逐状态拼接闭包，须使用该类的实际优化结果，或明确把上述自由反馈值当作更大策略类的上界。

在同样条件下，固定风险参数 \(\rho>0\) 的标量 entropic 特例 \(g=r-c-\rho\|Z\|^2/2\) 的平滑值函数在继续区域满足

\[
0=V_t+\sup_a\left\{
r-c+b^\top\nabla V+
\frac12\operatorname{tr}\!\left[
A\left(D^2V-\rho\nabla V\nabla V^\top\right)
\right]\right\}.
\]

定义有效曲率 \(K=D^2V-\rho\nabla V\nabla V^\top\)。当漂移与其余净收益对分配仿射、私有协方差与共同因子增益分别对分配线性、剩余费用为正定二次调整项，并且 K 在相关方向负半定时，可以得到小规模的凹二次控制问题：

\[
\max_{u\in\mathcal U(B)}
\left\{q^\top u-\frac12u^\top H u\right\}.
\]

内点无约束解是 \(H^{-1}q\)；在非空闭凸的预算与非负集合上可用 KKT/活跃集求唯一凸二次优化解。二元激活或数量约束还需要固定离散模式后的有限比较或适用的混合整数控制，KKT 本身不足以求整个非凸集合的全局最优。先求无约束解、把负分量裁零再归一化，一般不等于约束最优解。

这是能够落到 HIA 有界数值核中的一个控制子问题。一般 learned NDU driver、非凸 decoder、离散动作或未知联合 law 不自动继承这个闭式解。

在允许合法停止、策略类可按当前信息拼接且满足动态规划与光滑验证条件时，继续区域和停止区域由相应障碍问题衔接：
\[
\max\{G_{\rm stop}(t,S)-V,\quad V_t+
\sup_{a\in\mathcal A_{\rm cont}(t,S)}\mathcal H^a[V]\}=0.
\]
其中 \(G_{\rm stop}\) 包含实际媒体完成、序列化和费用。STOP 不合法的状态只使用继续方程；worker 返回或数值迭代结束本身不构成合法终端。

### 4.3 本轮共同噪声诊断

本轮在采样前固定了两通道高斯模型、六个条件、seed 20261218 和每条件 65,536 个样本。原冻结提交为 df14809f；实际成功执行的 v2 源与协议在 [2433677a](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/2433677a75b87d8627fc5666cdbf994b59f556f9/experiments/multimodal_output_portfolio/common_clock_covariance)。首轮在 JSON 写出时遇到 NumPy Boolean 类型错误，原件保留；第二轮只将该值转成 Python bool，模型、seed、样本量和判据保持原定义。

解析结果：

| 真正执行模型 | 最优第 1 通道比例 | 最优 CE | 使用另一模型最优比例造成的 CE 损失 |
|---|---:|---:|---:|
| 同时共同因子 | 457/860 ≈ 0.53139535 | 70389/344000 ≈ 0.20461919 | 81/215 ≈ 0.37674419 |
| 声明的时间平均分数分配 | 19/20 = 0.95 | −2137/8000 = −0.267125 | 243/9245 ≈ 0.02628448 |

这是指定高斯模型下完整常数分配类的解析解。它说明选错资源时钟会改变控制决策和价值；自然媒体生成器是否符合任一 law，需要实际条件轨迹校准。

已由普通 hepta-runtime Colab 完成并收回原件。实际产生 393,216 个固定条件增量；六个 99% 联合方差区间全部覆盖声明模型的真值。中点协方差减去两端平均的 contrast 结果如下：

| 模型 | 观测 contrast | 由六个方差区间推出的联合区间 | 解释 |
|---|---:|---:|---|
| 同时共同因子 | −0.999950020990 | [−1.023916702984, −0.976641579681] | 覆盖 −1，排除仿射协方差的 0 |
| 时间平均切换 | 0.000876145294 | [−0.043989987498, 0.045742854830] | 覆盖 0 |

区间由 Gaussian 假设下的 Laurent–Massart 界和六条件 union bound 构造；它检验本次模拟 law，不证明自然 decoder 满足 Gaussian 假设。独立标准库复核对 58 项数值/有理恒等式/原件绑定检查全部通过，没有重新抽样。

实际 science wall 0.275023 秒、user CPU 0.18747 秒、system CPU 0.04001 秒、峰值 RSS 42,052 KiB；512 MiB 是 address-space 限额，不是实测内存占用。Python 3.13.18、NumPy 2.4.6，无安装。成功交付 ZIP SHA-256 为 3850277eb4531015230c5a47a5a9c174b24511838f17738488909ba7eadf8eef。成功版本仅一次科学派发；此前版本的序列化失败单独保留。

这项实验直接说明：分别校准四个生成 head 仍可能漏掉资源混合后的共同风险。全局 NDU 控制需要真实联合 law，而不能仅拼接单模态均值和方差。

### 4.4 固定模型中，对适应控制也能给出完整解析解

在固定时域、固定风险、常系数技术、紧的逐时可行域且没有额外终端预算或切换摩擦时，令净回报
\[
R_T=x+\int_0^T b(u_t)dt+\int_0^T\sigma(u_t)^\top dW_t,\qquad
h(u)=b(u)-\rho\|\sigma(u)\|^2/2.
\]
有界扩散使对应的指数随机积分为真鞅。于是
\[
\sup_{u\ {\rm 渐进可测}}\mathrm{CE}_\rho(R_T)
=x+T\max_u h(u).
\]
常值最大化控制达到上界；h 在可行集上有唯一最大点时，所有最优适应控制在 \(dt\times dP\) 意义下几乎处处等于这个常值。上表两份分配的份额集合为凸集，h 严格凹，满足这个唯一性条件。因此它们在各自声明的模型内也解决了适应控制问题。证明没有改变采样范围，完整条件见[适应控制推导](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6c2bcabb964adb6ebca2d44d41003dd0b80af93d/experiments/multimodal_output_portfolio/common_clock_covariance/COMMON_CLOCK_ADAPTED_CONTROL_ZH.md)。

这个结论要求执行器实现相同的可行域和费用。若实际只能取两个顶点，并按瞬时顶点收取原二次费用，最优值变为 −107/400，策略是持续使用第一通道；不能直接执行平均模型的 95% 瞬时分配。增加免费 STOP 也会改变原负值模型的最优解。

### 4.5 独立计算时钟下，内部最优分配也可能退化到单通道

对独立 operational 创新，正确的墙钟协方差是 \(A_q=\sum_iq_iB_iB_i^\top\)。在 drift、运行收益都对速率线性、driver 为标量 entropic 且仅受等式 simplex 约束时，局部 Hamiltonian 对 q 也是线性的。最优值是 \(R\max_i h_i\)，最大系数唯一时瞬时解全部分给该通道。这说明“全模态组合”本身不保证每一时刻都有内部混合解；跨模态完成需求、联合反馈、真实拥塞费用或相关创新会改变实际问题，必须在原可行域与原费用下分析。

另一个可解子类来自 affine-z driver，在固定局部状态和真实值函数导数下得到 \(F(q)=\sum_i h_iq_i+\sum_i d_i\sqrt{q_i}\)。若 \(d_i>0\)、\(\sum_iq_i=R>0\)，唯一内点解满足 \(q_i=d_i^2/[4(\nu-h_i)^2]\)，且 \(\nu>\max_i h_i\) 由总和确定。对 \(d_i\ge0\) 的等式整数格点，递减边际的前沿贪心可求格点最优；区间比较产生的每步误差按交换证明累加。存在负 d 时不具有该保证。完整固定域与证明见 [e65 前沿推导](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e65be614366869213b4d49268a9af89b0e90114b/experiments/multimodal_output_portfolio/control/continuation_20261217/SEPARABLE_SQRT_GRID_ALLOCATION_ZH.md)。

该前沿的原实际报告记录：4 通道、N=64、16 组输入、12 项域拒绝、766,480 个独立格点参考枚举和 6,575 项内部检查；报告与源码 SHA256 相符。本轮读取并复核了源码、报告和 manifest 的数量/身份，没有重新运行或读取其全部 19 叶输出，原前沿仍明确有 18 叶持久化接收待补。这一结果限定于有界数值内核；自然多模态训练及 HIA 执行状态保持独立。

## 5. 训练如何与推理接起来

### 5.1 两层优化及信息边界

令生成权重为 \(\Theta_{\rm gen}\)，策略权重为 \(\omega\)。固定生成器后，内层在声明的策略类 \(\Omega\) 内优化分配、refine 和停止：
\[
V^{\Theta_{\rm gen}}=\sup_{\omega\in\Omega}U_0^{\Theta_{\rm gen},\omega}.
\]
实际有限求解器或学习 policy 的近似程度另行记录。外层更新 encoder、前向状态核、decoder 和策略参数，提高同一完整目标下的初始递归效用。也可把全部参数合为 \(\Theta=(\Theta_{\rm gen},\omega)\) 联合优化。若外层希望省略最优策略对生成权重的响应导数，需要额外的精确稳定内层最优与 envelope 条件，不能从“交替训练”本身推出。

若终端 entropic 目标写成

\[
\mathcal Z(\Theta)=\mathbb E_\Theta[e^{-\eta R_\Theta(\tau)}],
\qquad J(\Theta)=-\eta^{-1}\log\mathcal Z(\Theta),
\]

这里 \(\eta\) 在此特例中固定，不随生成参数或偏好控制改变。在共同参考测度下，密度导数须具有可积的 \(\nabla_\Theta p_\Theta=p_\Theta s_\Theta\) score 表示，并满足交换求导与积分的支配条件；例如可采用参数邻域内固定、严格正的共同 support。基点新增概率质量不能被该点的普通 score 忽略。在这些条件下，

\[
\nabla_\Theta\mathcal Z
=\mathbb E_\Theta\!\left[
e^{-\eta R_\Theta}
\left(\nabla_\Theta\log p_\Theta(\tau)
-\eta\,\partial_\Theta R_\Theta(\tau)\right)
\right].
\]

这里的 score 必须包括全部参数相关的生成、动作和反馈条件 law。重参数化部分采用路径导数；未重参数化部分保留 score。不能对同一随机节点重复计算两种完整导数。

物理时间 t、资源时钟 \(\tau_m\) 和风险状态也应分开。对当前已知的 \(D\ge0\)，有 \(\mathrm{CE}_\eta(DX)=D\,\mathrm{CE}_{\eta D}(X)\)；随机 D 必须保留在完整联合转移中。若将 \(\eta D\) 送入下一步 actor，D 必须在下一次决策前已经观测，下一状态也须充分描述该观察历史下的未来 law。隐藏 D 只能按适用的 belief/历史模型处理，不能让策略读取它。风险状态 \(\eta D\) 不是物理时间，也不等同于原始 NDU 中可控的偏好规则。若风险参数本身受控或随训练参数变化，需要完整计入相应状态和导数。

训练用的终端目标、最终误差或未来噪声不能提前进入推理 actor 的状态。Critic 应交叉拟合或冻结，评价按照原始来源和时间划分，避免同一轨迹的相关片段分别进入训练和测试。

### 5.2 Z 回归不是权重梯度

令 \(\mu_m=E[m\mid\mathcal F]\)、\(\mu_U=E[U\mid\mathcal F]\)。本小节的行向量 \(Z_{\rm row}\) 是所声明驱动增量坐标下的一步条件线性回归系数。它对连续 BSDE 瞬时敏感度的解释还需驱动坐标匹配、时间离散化与回归一致性条件。主线条件矩契约为

\[
\Sigma=E[(m-\mu_m)(m-\mu_m)^\top\mid\mathcal F],\quad
B=E[(U-\mu_U)(m-\mu_m)^\top\mid\mathcal F],\quad
Z_{\rm row}\Sigma=B.
\]

若记录 covariance rate \(Q=\Sigma/\Delta t\)，则求解 \(Z_{\rm row}Q=B/\Delta t\)。这里的回归量描述 utility 对所记录驱动创新的一步线性响应，不能直接当作 \(dU_0/d\Theta\)。参数学习还需要正确的前向导数、伴随或 likelihood-ratio 估计。 一步回归的有限步长差异、非零风险的 Gaussian 等式和路径重参数化的解析例子见 [NDU_SCOPE_COUNTEREXAMPLES_ZH.md](NDU_SCOPE_COUNTEREXAMPLES_ZH.md)。

### 5.3 Entropic critic 不能默认使用普通 MSE

普通平方损失的总体最优预测是条件均值，通常不是 entropic certainty equivalent。现有最新研究已构造以下凸损失：

\[
\ell_\eta(v,x)=
\frac{\exp(\eta(v-x))-1-\eta(v-x)}{\eta^2},
\quad
\ell_0(v,x)=\tfrac12(v-x)^2.
\]

当 \(\eta>0\) 时，一阶条件为 \(E[e^{\eta(v-X)}]=1\)，因此唯一标量最优点是 \(-\eta^{-1}\log E[e^{-\eta X}]\)。当 \(\eta=0\) 时，一阶条件为 \(E[v-X]=0\)，最优点是均值。固定线性特征加 ridge 可以得到强凸参数拟合和由梯度残差导出的参数误差界；神经网络的非凸联合参数训练不自动拥有同一全局强凸性质。

本轮发现原固定身份的 Colab 科学任务已执行成功，未重复提交；按原身份收件后，ZIP CRC、55 成员、54 manifest 文件和 19 冻结源均通过核验。实际 329 cases、599 numeric checks、675 Boolean checks、4 fits 完成，0 failed records；wall 11.3589 秒、CPU 8.7455 秒、峰值 RSS 42,868 KiB。两个 neutral 拟合的最大网格 policy regret 为 0；两个 entropic 拟合均仍有 0.25 regret，最大风险分支预测误差分别约 0.522967、0.355552。求解精度通过不等于 critic/actor 已最优；本实验未优化 backbone 或训练自然媒体样本。交付 ZIP SHA-256：50fc485811fddbbe378beadd5fe85c7703b21effb4d1d1dac91d5ced03181807。

本轮进一步对旧 critic 原 IEEE 系数作精确 Fraction/Bernstein 分析：两组多项式在整个风险区间 [0,2] 都选择 safe，最小动作分数差分别大于 0.22635 和 0.08737。真实正切换点约为 0.165529801283347264917599326526；η=0 的均值为 risky 0.75、safe 0.5。因此预算 2 下连续全区间最大 regret 精确为 1/4，预算 1 下为零。问题包含截距缺少 CE_0=E[X] 边界和拟合/正则化偏差，不是 Newton 未收敛；原四个拟合不足以唯一拆分各偏差贡献。

针对缺失边界，本轮固定四组对照，在相同 96 个完整训练 rows 上比较原参数化与均值锚定：
\[
q_a(\eta)=\mu_a+\sum_{j=1}^3\beta_{aj}(\eta/2)^j,\qquad
(\mu_{\rm safe},\mu_{\rm risky})=(1/2,3/4).
\]
均值完全来自原训练 law，未使用额外评价标签。固定两种 ridge 与原求解器，Colab 实际结果为：

| 参数化 | Ridge | 原 33 点最大 regret | 固定 4097 点最大 regret | 零风险 regret |
|---|---:|---:|---:|---:|
| 原参数化 | 1/64 | 0.250000 | 0.250000 | 0.25 |
| 均值锚定 | 1/64 | 0.206409 | 0.223833 | 0 |
| 原参数化 | 1/256 | 0.250000 | 0.250000 | 0.25 |
| 均值锚定 | 1/256 | 0.032101 | 0.111622 | 0 |

全部四个 fit 完成并通过声明的数值核验；原 baseline 系数逐个浮点值复现。均值锚定修复了零风险边界，正风险下仍会延迟切换动作。原 33 点网格明显低估 1/256 的峰值，4097 点也不自动成为连续区间上界。

随后独立 Fraction/Sturm 审查处理了整个连续区间、全部比较根和舍入不确定带。两个 mean-anchor 实数策略的 sup regret 严格位于 [0.22445829317765261745, 0.22445829317766195067]、[0.11172334708512667977, 0.11172334708513664797]；预测切换点分别约 0.32615923、0.24323634，高于真实切换点约 0.16552980。条件 binary64 评分界与这些值的差约为 \(10^{-11}\)，并提供实际可表示输入的下界见证。完整[全区间分析和逐点读回](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd4d24467e829c2a0701c08de59a0d64a0c5d2b0/experiments/multimodal_output_portfolio/ce_mean_anchor_v2/independent/ce_anchor_continuous_review.md)已推 GitHub。

原完整 ridge 目标分别上升 0.023399695315417746 和 0.006817715865487406；固定 anchor 的正则化常数已保留。这说明更准确地优化一个无边界约束的拟合目标，不必给出更好的控制决策。四组共 26 次 Newton 更新；科学 wall 2.530022642 秒、CPU 2.144616 秒、峰值 RSS 43,424 KiB。独立收件复核覆盖 35 个 ZIP 成员、9 个冻结文件、82 条 TRACE 和 98,328 个保存的 GRID 标量，没有重新拟合或抽样。

完整数据已推[均值锚定实际结果](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/5ab53dad1ef1d9b80f0bf8b576545c7df12beec5/experiments/multimodal_output_portfolio/ce_mean_anchor_v2)。该结果仍限固定、风险无关的终端 law。对 \(X_\eta=r+D V_{\rm child}(s',\eta D)\)，必须冻结 policy 与 child-target 版本，并使用实际 \(E[X_0]\)，不能把不同风险的目标混合成零风险均值。

第三轮进一步使用同一完整训练 law 的方差，并在运行前冻结源码、协议、比较组和判据：
\[
q_a(\eta)=\mu_a-\tfrac12\eta v_a+
\beta_{a2}(\eta/2)^2+\beta_{a3}(\eta/2)^3,\qquad
(v_{\rm safe},v_{\rm risky})=(0,49/16).
\]
对有界、风险无关的固定 law，\(\mathrm{CE}_0=E[X]\) 且
\(\partial_\eta\mathrm{CE}_\eta|_0=-\operatorname{Var}(X)/2\)。
因此固定的斜率来自目标自身的边界导数。它不使用另一个评价集的动作标签；固定系数的完整 ridge 常数 \(2609\lambda/512\) 保留在原八系数目标中。

普通 Colab 在冻结提交 [03c0f01d](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/03c0f01d6ebd195be1efaf845d5ac9868e4b8a35/experiments/multimodal_output_portfolio/ce_moment_anchor_v3) 上一次派发完成四个 fit。均值对照逐个浮点系数复现第二轮，方差边界得到以下实际结果：

| 参数化 | Ridge | 原 33 点最大 regret | 4097 点最大 regret | 密集网格错选数 |
|---|---:|---:|---:|---:|
| 均值锚定 | 1/64 | 0.20640858 | 0.22383339 | 328 |
| 均值与方差锚定 | 1/64 | 0 | 0.00358144 | 5 |
| 均值锚定 | 1/256 | 0.03210063 | 0.11162195 | 159 |
| 均值与方差锚定 | 1/256 | 0 | 0.00501424 | 7 |

原 33 点网格遗漏了两组剩余错误，不能据此宣称零 regret。较弱 ridge 的剩余策略损失反而更大；完整拟合目标相对均值对照分别上升 0.05620400394174141、0.01037262320381327。这些结果都随原件保留。边界结构改善控制决策，并不意味着它降低原无此约束的拟合目标。

独立审阅器随后直接使用保存的 IEEE 系数，对整个 \(\eta\in[0,2]\) 做 Fraction/Sturm 根隔离、真实 CE 的有理区间求值和条件浮点评分包络。结果是：

| Ridge | 实数评分策略连续 sup regret 的严格区间 | 预测切换点 |
|---|---|---|
| 1/64 | [0.00368919728364573108, 0.00368919728365615826] | [0.16804218074766197332, 0.16804218074766907876] |
| 1/256 | [0.00515444979607001664, 0.00515444979608043862] | [0.16904090221017042949, 0.16904090221017753493] |

真实切换点仍约为 0.1655298012833473，预测仍略晚。条件 binary64 的 sup 界分别为 [0.00368919727624239945, 0.00368919729105944917] 和 [0.00515444978849320204, 0.00515444980365721251]；正下界分别有可表示输入见证。两组比较多项式在后半区间各有一个导数根，审阅器处理了全部根，并未假设比较多项式全域单调。已有均值对照的连续界逐项复现。完整[第三轮连续区间证明、GRID 读回和源码核对](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/d7f162d385d5bdf400d90e7aae6dd929c9cbe2d9/experiments/multimodal_output_portfolio/ce_moment_anchor_v3/independent)已推 GitHub，入口源与协议另由 root 按冻结 SHA 直接读取 GitHub 内容核对。

第三轮 science wall 3.337432401 秒、user CPU 2.756327 秒、system CPU 0.053088 秒、峰值 RSS 43,856 KiB。独立收件复核覆盖 36 个 ZIP 成员、10 个冻结文件、78 条 TRACE、98,328 个 GRID 标量；四个 fit 的数值核验全部通过。没有重新拟合、重新抽样或重复科学派发。交付 ZIP SHA-256 为 17d1efd660beda4034340119a92b8b9be13928d1ab1d4616788cc4f93eb1a035。高精度参考梯度仍只是数值残差核验，未给出形式化梯度误差 \(e_g\) 的上界；连续策略分析直接针对已保存系数，逻辑上不需要把它们先认定为精确拟合最优点。

推广到多步回报时，方差边界必须使用完整联合回报。固定 policy、充分信息状态和联合转移 \((r,D,S')\) 后，
\[
\mu=E[r+D\mu'],\qquad
v=\operatorname{Var}(r+D\mu')+E[D^2v'].
\]
随机成本、随机折扣及其与下一状态的相关性均在这个联合 law 内。若采用总回报的 entropic 目标，下一步风险为 \(\eta D\)，一阶导数中的 continuation 项随 \(D^2\) 缩放。固定风险的 nested CE 是另一个递归目标，不能沿用该总回报公式。若 policy、law 或目标本身依风险改变，则还要加入它们的导数；一般 NDU 的边界按 §5.6 求解。

### 5.4 映射到 Hepta Neuron 的实际训练/推理循环

建议沿现有模块分工实现，而不再建立平行的控制与存储系统：

| 现有模块 | 在联合生成中的职责 |
|---|---|
| neuron.runtime / intuition.policy | 共享状态核、局部 cell 输出与可执行生成动作 |
| inference.control / inference.worker | 调用实际 encoder/decoder，返回输出和执行账 |
| utility.ndu | 递归效用、联合条件矩、当前控制目标 |
| intelligence.control | 合法动作、全局预算与状态反馈组合 |
| learning.operator / learning.ledger | 同一轨迹的 critic、策略及共享参数更新数据 |
| learning.artifacts / learning.plasticity | 完整候选 checkpoint、版本采用、回滚与后续评价 |

一次完整循环应当执行：从原媒体和 presence mask 建立状态；调用选定 encoder；根据当前联合状态与剩余预算求可行动作；实际执行对应 cell/decoder；序列化并读取真实输出；结算成本并更新状态；继续或完成全部必要媒体；用外部目标评价整条轨迹；更新候选模型并在独立数据上比较。该表是针对现有模块的实现映射，不表示上述生产调用链已经全部连接。

局部 cell 可以使用全局 continuation 的条件优势或适用的伴随信用，但不能各自定义互不相容的优化目标。分布式训练还须绑定共享基模型版本、数据来源、参数组和训练成本，保持全局目标的可比较性。

### 5.5 把各项误差落实到最终价值

在有界 entropic outcome 范围宽度为 R、共同 outcome 空间的联合 law 总变差不超过 δ 时，本轮独立推导和复核了
\[
|\mathrm{CE}_\eta^P(X)-\mathrm{CE}_\eta^Q(X)|
\le \frac1\eta\log\!\left(1+\delta(e^{\eta R}-1)\right),
\]
零风险极限为 δR。它要求有界 outcome，不能直接套到未截断 Gaussian 回报。若折扣逐路径不超过 \(\bar d_h\)，值误差逐层满足 \(E_h\le L_h+\bar d_h E_{h+1}\)。

当 critic 对真实最优 Q 的 uniform 误差为 e_h，动作求解距估计最大值不超过 τ_h，在相同合法动作、终端规则和可逐时拼接的策略类下，每层策略损失至多 \(2e_h+\tau_h\)，再按折扣乘积累积。有限网格误差、训练梯度残差和自然任务总体误差不能互相替代。完整证明与假设见[联合 law 和策略误差预算](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6c2bcabb964adb6ebca2d44d41003dd0b80af93d/experiments/multimodal_output_portfolio/common_clock_covariance/JOINT_LAW_ERROR_BUDGET_ZH.md)。

### 5.6 一般 NDU 的边界由敏感度方程决定

为使边界校准覆盖一般 driver，本轮补完了标量 NDU 参数敏感度的推导和独立互审。先固定 forward law、policy、过滤和初始输入信息，令参数为 \(\rho\)，沿基点解定义
\[
a_t=g_y,\qquad b_t=g_z,\qquad c_t=g_\rho,\qquad
K_t=\partial_\rho U_t,\quad L_t=\partial_\rho Z_t.
\]
在解映射可微、差商可通过积分、\(a,b\) 有界且所列 \(p>2\) 过程可积条件下，
\[
dK_t=-(a_tK_t+b_t^\top L_t+c_t)dt+L_t^\top dW_t,\quad
K_T=\partial_\rho\xi.
\]
取 \(dQ/dP=\mathcal E(\int b^\top dW)_T\)、
\(\Gamma_t=\exp(\int_0^ta_sds)\)，直接计算得到
\[
K_t=\Gamma_t^{-1}E^Q\!\left[
\Gamma_T\partial_\rho\xi+\int_t^T\Gamma_sc_sds
\;\middle|\;\mathcal F_t\right].
\]
符号、真鞅、Q 下可积性和初始条件均已核准。对已有输入，\(\mathcal F_0\) 通常非平凡，不能把条件敏感度随意替换成跨输入的普通均值。

因此一般 driver 可按基点值与基点导数构造
\[
q_\psi(\rho,s)=u_0(s)+(\rho-\rho_0)k_0(s)
+(\rho-\rho_0)^2h_\psi(\rho,s),
\]
其中 \(h_\psi\) 在基点邻域局部有界。估计边界时需要继续传播估计误差。对 \(g=r-\rho\|Z\|^2/2\)，在 \(\rho_0=0\)、r 和终端均不依赖 \(\rho\)，且满足所需可积与可微条件的固定 law 下，\(k_0\) 可化为给定初始信息的总回报负半方差；其他基点一般应使用敏感度方程计算。随机运行效用必须与终端合成总回报后一起求方差。

encoder 或 forward 参数变化时，源项还需 \(g_s\partial_\rho S\) 和终端状态导数。若使用 likelihood-ratio/score 表示路径 law 的导数，需要合适的共同支配密度与可积 score 条件；改变 diffusion 可能使该表示失效。同一随机驱动下的路径重参数化则应另行核验 forward tangent 与交换求导条件。最优 policy 的参数导数还需要 envelope 条件。耦合向量效用一般不能用一个标量 Q 变换消掉所有 Z 项。

完整[一般 NDU 参数敏感度推导](GENERAL_NDU_SENSITIVITY_ZH.md)在本交付中保留原公式并明确求导方法的适用条件；其参数可微性的相关原始理论来源是 Ankirchner、Imkeller、dos Reis（2007），而这里的有界系数敏感度表示在文内直接验证。此项为纯推导，没有改变第三轮冻结实验或追加拟合。

### 5.7 从 critic 总体训练误差到单步动作损失

对固定 target law，令 \(q^*=\mathrm{CE}_\eta(X\mid H,a)\)、\(\delta=q-q^*\)。本轮进一步完成了 proper CE loss 的精确总体 excess 恒等式：
\[
\mathcal E_\eta(H,a)
=\frac{e^{\eta\delta}-1-\eta\delta}{\eta^2}
=\delta^2\int_0^1(1-t)e^{\eta t\delta}\,dt.
\]
零风险时该量为 \(\delta^2/2\)。若 \(|\delta|\le B\)、\(0\le\eta\le\eta_{\max}\)，则 \(\mathcal E_\eta\ge e^{-\eta_{\max}B}\delta^2/2\)。因此 uniform 条件 excess 不超过 ε 时，单步近似 greedy 的价值损失不超过 \(2\sqrt{2e^{\eta_{\max}B}\epsilon}+\tau\)。若只控制按动作权重 ν 平均的总体风险，需要每个合法动作都有 \(\nu(a\mid H)\ge\nu_{\min}>0\)，均值损失界中的 ε 相应替换为 \(\epsilon/\nu_{\min}\)。部署状态分布的密度比至多 C 时，再以 Cε 替换 ε。

此处单步损失以同一固定 target law 的 \(q^*\) 为比较对象。将其解释为 §5.5 的真实动态控制损失，还需目标对应相同受控 law 与真实最优 continuation；近似 target、行为 continuation 和 law 识别误差另计。

这一步明确连接了训练目标和动作质量，也明确了当前数据尚需建立的覆盖与统计条件。受限参数类的 approximation gap、正则代价、经验优化误差和泛化误差必须分别保留；实际 ridge 残差不能直接当作总体 excess。证明还给出统一经验风险偏差假设下的正则比较不等式。完整推导见 [CE_POPULATION_POLICY_GAP_ZH.md](CE_POPULATION_POLICY_GAP_ZH.md)，未改变任何冻结实验或增加拟合。

### 5.8 多样本风险训练需要保留哪些信息

现有 masked learner 的数值充分统计足以描述它声明的均值 ridge 问题，却不足以恢复非零风险 CE。一个精确反例是固定同一 action、零普通 feature 和单位 bias：A 的八个标签为四个 −1、四个 +1；B 为一个 −2、六个 0、一个 +2。两者 N、Gram、RHS 和 target square 完全相同，但对 η>0，

\[
M_A=\cosh\eta,\qquad M_B=\tfrac12(1+\cosh^2\eta),\qquad
M_B-M_A=\tfrac12(\cosh\eta-1)^2>0.
\]

因此 \(CE_B<CE_A\)。加入相同正 ridge 和 prior 后，两者的唯一实数最优 critic 仍严格不同。相同的是数值矩；当前统计另含 sample ID 与 row digest，完整摘要并不相同。这没有提出哈希碰撞，也不表示可以忽略原标签承诺。结论是：原矩合并接口不能独自实现非零风险目标，必须能合法重读原行或获得对当前候选参数重新计算的指数和量。

对固定候选 θ、固定 target y、固定 η>0、权重 \(w_i\ge0\) 和一个 action，令 \(r_i=x_i^\top\theta-y_i\)。分布式评估可以返回 \(S_0=\sum_iw_i e^{\eta r_i}\)、\(S_1=\sum_iw_i e^{\eta r_i}x_i\)、\(S_2=\sum_iw_i e^{\eta r_i}x_ix_i^\top\)，以及 \(T_x=\sum_iw_ix_i\)、\(T_y=\sum_iw_iy_i\)、\(W=\sum_iw_i>0\)。它们给出同一经验目标的完整值、梯度和 Hessian，其中

\[
\nabla J=(S_1-T_x)/(\eta W)+\lambda(\theta-p),\qquad
\nabla^2J=S_2/W+\lambda I\succeq\lambda I.
\]

每个 shard 必须绑定同一 cohort、candidate 字节、target law、eta、单位和预先声明的互不重叠 sample 集；改变 θ 后须重新计算，ridge 合并后只加一次。数学可加与浮点逐位精确是不同要求；小 η 的消去、指数溢出和有符号求和误差需单独处理。λ>0 的梯度残差界只适用于该固定 target 的无约束实数经验问题，并须计入梯度计算误差，不能拿旧均值 ridge 的整数残差替代。

当前终局来源也缺少递归训练必需的 typed 联合 transition：原 Decision 到实际下一状态的关联、同次观测的 r/D/下一状态、完成与预算时钟、以及冻结 continuation artifact/target policy。满足信息条件时目标可写成 \(y=r+D\overline U(S',\eta D)\)；当前 terminal scalar 与 latency 不能推造这些事实。完整来源审计、反例与可合并评估契约见 [NONZERO_CE_COHORT_CONTRACT_ZH.md](NONZERO_CE_COHORT_CONTRACT_ZH.md)。本节新增解析与接口结论，没有新增风险 critic 运行结果。

### 5.9 固定特征 critic 可以怎样直接编辑参数

对每个有 N≥1 条固定样本的动作，令 X 的行是含 bias 的特征，p 是固定 prior，残差 r=xᵀθ−y，ℓη(r)=(exp(ηr)−1−ηr)/η²。这里取 §5.3 proper CE loss 作为残差函数的共轭；其在 v≥−1/η 上为 ℓη*(v)=[(1+ηv)log(1+ηv)−ηv]/η²，端点连续延拓。η>0、λ>0、unit weights 的无约束实数经验目标有唯一最优解，可转为 N 个样本坐标的对偶：

\[
D(v)=\frac1N\sum_i[v_i(Xp-y)_i-\ell_\eta^*(v_i)]-\frac{\|X^\top v\|^2}{2\lambda N^2},
\qquad\theta_*=p-\frac{X^\top v_*}{\lambda N}.
\]

完成平方与逐样本共轭等式直接证明最优值相等；最优参数编辑位于实际样本向量张成空间。固定 encoder 时，这个 critic 子问题不需要穿过 encoder 做反向传播。对偶维度 N 未必小于参数维度 d；原行重读、求解、通信与量化的成本仍须实测。

N=1 时令 α=||x||²/λ、r0=xᵀp−y，问题只剩严格单调标量方程 z+α·expm1(z)=ηr0，唯一根介于 0 与 ηr0 之间。η→0 严格回到 G 的单行 ridge 连续解。正风险标量求根尚未进入部署核；单个经验样本的 CE 恒为该标签，不能据此声称已识别条件随机风险。

对任意实数 θ 和 dual 可行 v，参数误差不超过 sqrt(2[J(θ)−D(v)]/λ)；实际计算须使用严格的 primal 上界与 dual 下界。分布式节点可合并向量 Σx_iv_i 及局部共轭项，但必须先合并向量再计算平方范数，保留跨节点内积。完整推导见 [CE_FIXED_FEATURE_DUAL_EDIT_ZH.md](CE_FIXED_FEATURE_DUAL_EDIT_ZH.md)，经独立同行复核；没有新增拟合或加速测量。学习 encoder、decoder、forward law 或参数依赖 bootstrap target 时，仍须处理它们各自的训练与递归估计。

固定提交 [cbbf94e6](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/cbbf94e6bba3c47519a57044092e7d4fee0e388a) 的 CE 参数编辑对比已在普通 hepta-runtime Colab 实际完成。65 个参数、N∈{1,8,64}、η∈{1/2,1}，同一 loss、prior 和停止精度，对比解析全批梯度、dense Newton、Woodbury Newton 与样本空间 dual Newton。六种确定性输入、四种方法、各 11 次重复的全部 264 次拟合均已开始、完成、收敛并通过冻结 80 位参考值检查；没有 abort 或补跑，原始开始/结束日志保留全部 528 条记录。

下表单位为毫秒，各方法为 11 次 wall time 中位数。每格先按这 11 次观测的中位数选出较快的 primal 方法，再按相同 repeat 身份计算 dual / 该方法的逐次比值；最后一列报告这些配对比值的中位数及最小/最大值，不是两个方法中位数相除，也不在每次重复后改换比较方法。六格选中的 primal 方法均为 Woodbury。

| N | η | 梯度下降 | dense Newton | Woodbury | dual | 配对 dual/最快 primal |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 0.5 | 8.991538 | 1.456380 | 0.997059 | 0.864396 | 0.928485 (0.602909–1.270954) |
| 1 | 1 | 9.465962 | 1.782686 | 1.090082 | 0.869773 | 0.808851 (0.523401–1.646117) |
| 8 | 0.5 | 4.006779 | 1.421996 | 1.086544 | 1.272157 | 1.159257 (0.535982–1.455467) |
| 8 | 1 | 5.092845 | 1.492680 | 1.018520 | 1.198701 | 1.144598 (0.760753–1.873399) |
| 64 | 0.5 | 4.823180 | 1.340975 | 1.261773 | 1.926330 | 1.503708 (1.377565–2.356462) |
| 64 | 1 | 4.714013 | 1.640698 | 1.589438 | 3.072216 | 1.863267 (1.054605–2.985356) |

Dual 在六格中都快于梯度下降，但仅在 N=1 的中位数上快于 Woodbury，且这两格的重复范围跨过 1；N=8、64 时反而更慢。这支持按 N、特征维数和结构选择求解器，不支持宣称 dual 普遍更快。这里的梯度是固定 affine critic 的解析梯度，不能称为测量了完整大模型 BP 被替代后的加速。

![固定特征 CE 求解的实际计时与逐次配对比值](CE_DUAL_EDIT_TIMING_20261218.png)

图保留全部 264 个已保存 fit 的 wall time；右图每格显示 11 个配对点和中位数，横线是观测范围，不是置信区间。这些是六组固定数据上的计时重复，不能解释为新增独立数据集。完整绘图数据和源身份见 [计时数据](CE_DUAL_EDIT_TIMING_20261218_DATA.json)，可用 [原件绘图脚本](generate_ce_timing_figure.py) 从原 ZIP 重建；绘图没有运行优化器或采样。

每次求解计入实际 Gram 等准备开销；import、参考值和输出归档由整次过程计时另行覆盖。原 science 进程 wall 5.297293 秒、CPU 2.485720 秒、峰值 RSS 54,632 KiB；264 次中只有 24 个不同的最终参数向量/参考身份，其余是计时重复。记录含 4,664 个 trace 行。部分亚毫秒 CPU 差读为零，原不适用的 CPU 配对比值保持不适用，没有补造精度或删除首轮。

完整原 ZIP 为 1,140,803 字节，SHA256 d76dcbd2ce8d698a7e69885b18bfc5fedf62869aab53336f440842dd5f639f0a。实际收取 verifier 完成 21/21 ZIP CRC、20/20 manifest 文件 hash、冻结 source/bundle 以及完整 attempts 与 results 字段核对。根另从 Mac 按同一文件版本收回 18 段并重算完整 ZIP SHA，再独立读取原 results 与 attempts 的 Git blob，逐条比对 264 个唯一身份、4,752 个原始字段、4,664 个 trace 行以及六格配对计时；这一步只读取原件，没有重新拟合或采样。

原数据完整保存在 [CE_DUAL_EDIT_DELIVERY.zip](runtime_evidence/CE_DUAL_EDIT_DELIVERY.zip)，[完整归档及 journal 核对](runtime_evidence/CE_DUAL_EDIT_COMPLETE_ARCHIVE_AND_JOURNAL_VERIFICATION.json) 与 [根独立 journal 核对](runtime_evidence/CE_DUAL_EDIT_ORIGINAL_JOURNAL_ROOT_READBACK.json) 分别记录验证范围。早先根 Decimal reader 曾因近零 dual gap 的开方误差放大而在比较派生距离界时失败；修正只传播该派生开方量的误差，未放宽原 objective、gradient、gap 检查或更改任何 fit。[初始失败](ce_dual_saved_vector_root_review_20261219.json)、[诊断](ce_dual_decimal_comparison_diagnostic.json)、[精确修正差量](ce_dual_reader_conditioning_fix.patch)、[最终 reader](review_ce_dual_saved_vectors.py) 与 [100 位复核结果](ce_dual_saved_vector_root_review_20261219_v2.json) 现已从恢复的 workspace 按原 hash 收齐。此前 [公式 peer](ce_dual_saved_vector_runtime_formula_peer_20261219.json) 的未齐备绑定保留为历史；[恢复绑定附录](ce_dual_saved_vector_runtime_recovered_bindings_20261219.json) 补齐原身份。它们是保存数值的高精度一致性检查，未另作严格区间证明。

### 5.10 多样本 critic 的统计误差还依赖什么

完整来源记录解决了数据身份，有限样本泛化还需要抽样条件。固定 encoder、prior、行为与 target law、风险率 η 和 ridge λ 后，假设每个动作 a 有 n_a≥1 个独立同分布 episode；总体支持满足 |x_j|≤b_aj、R_a²=Σ_j b_aj²，并在正则总体最优点 θ_a^λ 上有 |xᵀθ_a^λ−Y|≤B_a。令 cη(B)=(exp(ηB)−1)/η，η=0 时取 B。把 Hoeffding 只用于这个与本批样本无关的总体最优点，再利用经验目标的 λ 强凸性，可得

\[
\|\widehat\theta_a-\theta_a^\lambda\|_2
\le \frac{c_\eta(B_a)R_a}{\lambda_a}
\sqrt{\frac{2\log(2d_a/\delta_a)}{n_a}}
\]

以至少 1−Σ_aδ_a 的条件概率同时成立。动作集合与置信预算应预先固定，或仅依赖所条件化的动作分配序列/计数；n_a=0 的动作不在结论内。这条证明无需覆盖整个参数域。它比较同一正则总体 critic，表示误差、ridge 偏差、标签/特征误差和部署数值误差仍有各自来源；已针对实际 Q24 参数验证的误差界不能重复加一次参数舍入。

完整推导还给出总体目标的 Hessian 路径界，以及表示、正则与统计/数值误差的风险上界，见 [CE_FINITE_SAMPLE_REGULARIZED_CRITIC_ZH.md](CE_FINITE_SAMPLE_REGULARIZED_CRITIC_ZH.md)。两次独立数学复核通过，没有新增拟合或采样。K 的签名、唯一 episode ID 和当前来源检查本身不证明 iid、逐状态动作覆盖或全局 NDU 改善。

### 5.11 自适应轨迹：先证明统一事件，再代入随机最优点

实际 cell 的动作、特征和下一次条件标签 law 会依赖历史，不能把数据依赖的正则最优点当作固定参数套用 iid 集中界。本轮补齐了可预测选择下的统一梯度证明：批次开始时固定 encoder、prior、风险率、正则、支持界与置信预算；每个标签揭示前固定其 action、feature 和纳入规则。比较对象是各次原始条件核下的平均风险最优点 bar θ，它可以随机。

若 prior 中心参数球半径为 S、其中残差界为 B、特征二范数界为 R，固定 ε 网格与逐动作、逐计数预算 δ_a,k，则对所有合法时刻、计数 k>0 同时有

\[
\|\widehat\theta_{a,t}-\overline\theta_{a,t}\|_2
\le\frac1\lambda\left[
 c_\eta(B)R\sqrt{\frac{2\{d\log(1+2S/\varepsilon)+\log(2d/\delta_{a,k})\}}k}
 +2R^2e^{\eta B}\varepsilon\right].
\]

证明在确定网格点建立条件指数超鞅，通过第 k 次选择的停止时刻、bounded stopping 与 Fatou 保留“第 k 次可能永远不发生”的情况，再扩展到整个参数球。统一事件因此允许代入随机 bar θ；把 δ_a,k 分配到全部计数后也允许合法的随机停止。统计目标仍是行为轨迹已经选过的那些时点的平均条件风险，尚不是未来自然分布或换策略后的价值。

另一个精确反例说明数据来源有效不等于抽样有效：η=0、x=1、p=0，原标签独立等概率取 ±1；若事后只保留 +1，经验正则解恒为 1/(1+λ)，不会随保留行数增大趋于原条件最优点零。因此 Memory 撤回、标签更正和按完成顺序挑选延迟任务，都要重新核对真实信息顺序与选择机制。完整证明与采集接口要求见 [ADAPTIVE_CE_CRITIC_MARTINGALE_ZH.md](ADAPTIVE_CE_CRITIC_MARTINGALE_ZH.md)，已独立数学复核；没有增加科学采样。

### 5.12 连续编辑必须保持同一个训练目标

当前 eta=0 learner 使用按每个动作样本数归一化的平方损失与固定 prior 正则。令 A_n=Σxxᵀ+nλI。当新增 m 条样本 B 时，同一目标的精确参数变化为

\[
\theta_{n+m}-\theta_n=(A_n+\sum_Bxx^\top+m\lambda I)^{-1}
\left[\sum_Bx(y-x^\top\theta_n)-m\lambda(\theta_n-p)\right].
\]

新增记录同时改变 Gram 与正则的未归一化系数；只做秩一 Gram 更新会解错目标。例如 bias-only、标签 0 和 2、λ=1、p=0，正确两样本解为 1/2，漏掉正则平移会得到 2/3。撤回 m<n 条记录则有对应的负 Gram、负 mλI 及反向 prior 项；固定 x、n、p 的标签更正可以复用原矩阵分解。把上次解自动变成新 prior 会定义另一串近端目标，不能宣称与固定 prior 批量解等价。

推导还保留了原 Q24 部署残差检查：M=G_raw+nPQI，B=Qh_raw+nPQp_raw，任意实际参数整数 w 相对连续 raw 坐标解 w_* 的距离最多为 ||Mw−B||₁/(nPQ)，换回真实参数单位再除 Q。完整更新、撤回、标签更正和 Woodbury 成本讨论见 [MEAN_RIDGE_STREAMING_EDIT_ZH.md](MEAN_RIDGE_STREAMING_EDIT_ZH.md)，与固定 L 的原求解源码逐项对应并经独立复核。本文尚未增加增量求解器或速度测量。

### 5.13 一般递归 NDU 怎样变成可编辑的监督目标

固定真实 forward law、policy、信息过滤、终端量和 driver 后，仅改变一个用于估计价值的 critic 参数 \(w\)，不会改变该固定系统的真实 \(U_0\)。因此“优化 critic 权重”首先是估计问题；要改善真实效用，还需把估计结果用于控制，或者改变生成参数并处理相应 forward/driver/terminal 敏感度。§5.6 的切线方程适用于后者，不能把 critic 的回归导数直接称为真实效用对生成参数的导数。

对标量方程
\[
dU_s=-g(s,U_s,Z_s)\,ds+Z_s^\top dW_s,\qquad U_T=\xi,
\]
在冻结基点 \((\bar U,\bar Z)\) 处取
\[
a_s=g_y(s,\bar U_s,\bar Z_s),\quad
b_s=g_z(s,\bar U_s,\bar Z_s),\quad
c_s=g(s,\bar U_s,\bar Z_s)-a_s\bar U_s-b_s^\top\bar Z_s.
\]
冻结基点适应于同一过滤，积分系数取可预测版本。线性化方程为
\[
dV_s=-(a_sV_s+b_s^\top Z_s^V+c_s)\,ds+(Z_s^V)^\top dW_s,\qquad V_T=\xi.
\]
在可积性和随机积分真鞅条件成立时，\(V_t\) 等于下列路径目标的条件均值：
\[
\Lambda_{t,s}=\exp\!\left(
\int_t^s(a_r-\tfrac12\|b_r\|^2)dr+\int_t^s b_r^\top dW_r
\right),\qquad
T_t^{\rm lin}=\Lambda_{t,T}\xi+
\int_t^T\Lambda_{t,s}c_s\,ds,\qquad
V_t=E[T_t^{\rm lin}\mid\mathcal F_t].
\]
证明直接来自 \(d(\Lambda_{t,s}V_s)\) 的乘积公式：两个 \(b^\top Z^V\) 项抵消，剩下 \(-\Lambda c\,ds\) 和零条件均值的鞅增量。目标平方可积时，条件均值就是平方损失的总体最优预测；冻结该目标和特征后，可使用前述 ridge 参数编辑；受限 affine head 仍有相应表示、参数类投影和正则误差。这里的平方损失拟合的是已经变换的线性化路径目标，而不是把原始终端量直接当作任意 NDU 的 MSE 标签。

令 \(r_s=g(s,U_s,Z_s)-a_sU_s-b_s^\top Z_s-c_s\)。同一终端下，
\[
U_t-V_t=E\!\left[\int_t^T\Lambda_{t,s}r_s\,ds
\mid\mathcal F_t\right].
\]
若终端也被近似成 \(\Xi\)，需再加
\(E[\Lambda_{t,T}(\xi-\Xi)\mid\mathcal F_t]\)。
若 driver 对 \((y,z)\) 的梯度是 \(L_g\)-Lipschitz，则
\[
|r_s|\le \tfrac{L_g}{2}
\bigl(|U_s-\bar U_s|^2+\|Z_s-\bar Z_s\|^2\bigr).
\]
这给出冻结局部目标的误差项；没有 \(\bar Z\)、路径增量或真鞅条件时，公式本身不会生成缺失的数据。driver 本来就是同一仿射式且终端未变，是精确性的充分条件。

只知道终端的边际分布仍不够。例如同一 Brownian 过滤下，固定 \(g=\kappa z\)、\(0<\kappa T<\pi\)，取 \(\xi_\sigma=\sigma\sin W_T\)、\(\sigma\in\{-1,1\}\)。两个终端具有完全相同的边际分布，而直接代入 Itô 公式得
\[
U_t^\sigma=\sigma e^{-(T-t)/2}
\sin\!\bigl(W_t+\kappa(T-t)\bigr),
\]
故两个 \(U_0^\sigma\) 符号相反。driver 对路径噪声的作用和终端的耦合不能被终端直方图替代。

上述目标也不自动满足现有 Q24 标签的 \([-8,8]\) 域：即使 \(b\) 有界，指数鞅通常没有确定的逐路径上界。例如，当 \(b=0\)、\(|a|\le A\)、\(|c|\le C\)、\(|\xi|\le M\)、剩余时长 \(\Delta\)，有直接的
\(|T_t^{\rm lin}|\le e^{A\Delta}(M+C\Delta)\)。
Entropic 子类可使用其自身指数变换，但未来总回报必须是 \(\xi+\int_t^T r_sds\)，已付成本应留在状态或既有效用中，不能在每次 continuation 又收一遍。

本节是从已审阅推导重新写成的综合说明。随后工作区恢复，[一般目标完整推导](GENERAL_NDU_PARAMETER_EDIT_CONTRACT_ZH.md) 与 [仿射递归目标原稿](AFFINE_Y_RECURSIVE_TARGET_COLLECTION_ZH.md) 均已按先前 SHA 原样恢复并交付；新综合段仍作为独立版本保留。 [一般参数编辑独立复核](general_ndu_parameter_edit_runtime_peer_20261219.json) 和 [Affine-y 独立复核](affine_y_recursive_target_runtime_peer_20261219.json) 分别标明原稿身份，[综合段 peer](general_affine_ndu_synthesis_peer_review_20261219.json) 则只绑定新综合说明。

### 5.14 先把仿射递归目标接到真实生成片段

一个可实施的子域是 \(g(s,U,Z)=a_sU+c_s\)、\(a_s\le0\)、\(g_z=0\)。设 \(N<\infty\)，各 \(\tau_i\) 是同一过滤下有界、有序的停止时刻，\(\tau_N=T\) 为终端 \(\xi\) 所属时点，系数与目标满足上述可积条件。对真实连续区间 \([\tau_i,\tau_{i+1}]\)，定义
\[
D_i=\exp\!\left(\int_{\tau_i}^{\tau_{i+1}}a_sds\right),\qquad
B_i=\int_{\tau_i}^{\tau_{i+1}}
\exp\!\left(\int_{\tau_i}^{s}a_rdr\right)c_sds.
\]
完整路径目标满足 \(T_i=B_i+D_iT_{i+1}\)、终点 \(T_N=\xi\)。由于本段 \(B_i,D_i\) 在下一时点可测，条件期望与塔性质给出
\[
U_{\tau_i}=E[B_i+D_iU_{\tau_{i+1}}\mid\mathcal F_{\tau_i}].
\]
若本段 \(a=-\delta,c=\kappa\) 常数、真实时长 \(\Delta_i\)，则
\(D_i=e^{-\delta\Delta_i}\)，
\(B_i=\kappa(1-e^{-\delta\Delta_i})/\delta\)；\(\delta=0\) 时连续取 \(\kappa\Delta_i\)。

当终端界为 \(M\)、\(|c|\le C\)、真实剩余 horizon 不超过 \(H\) 时，完整路径 \(|T_i|\le M+CH\)。这不能自动保证任意 bootstrap \(B_i+D_i\bar U_{\tau_{i+1}}\) 在同一范围；必须同时给 continuation 的剩余 horizon 界和估计误差。现有 bounded discount 的离散投影核也不能通过裁剪 \(D>1\) 来代表正 \(a\) 的原问题。

下一实现需要实际 producer 保存原 Decision/action、开始与结束观察、同一时钟域及 epoch、费用单位与缺失状态、终局或真实 successor、冻结 driver/continuation 身份，并沿原签署和更正链保留来源。已有终局 cohort 把每个 Decision 绑定到唯一 episode 和当前 terminal Outcome，尚不能当作多步 transition。自然媒体完整树的总进程时间也不能除以叶数来补出路径时长。

针对这些具体接口，已完成 [19 个固定源码的 Segment producer 审计](AFFINE_Y_SEGMENT_PRODUCER_SOURCE_AUDIT_ZH.md)。实际接点是现有 native 的真实发送和 correlated terminal 观察，以及原 durable capture/Observer/ACK 链；当前仍缺四模态选中路径 worker、真实逐段时钟/费用和 successor 接线。该项是后续代码工作的明确边界，不是已经执行的新采集实验。

## 6. 本轮代码修改与验证

### 6.1 修复原始坐标被重复白化变换

条件矩求解输出的 Z 已在原始 increment 坐标中，旧 coefficient profile 路径却允许按白化 head 再做一次转换。例如真实 \([3,-1]\)、\(L=\operatorname{diag}(2,4)\) 可以被错误变成 \([1.5,-0.25]\)。

提交 [515b0aa1](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/515b0aa11e9fc00855edc0f3fa1549185749d651) 在 admission 和 projection 两处要求这个回归路径使用 OriginalIncrement，保留独立白化 head 的合法转换。测试覆盖错误 profile、已绑定错误 profile、独立白化转换，以及实际条件样本经过回归和 Q24 投影的 increment/rate 两种约定。

### 6.2 修复大公共偏移下的条件矩误差

合法输入

\[
x=10^{11}+[0,1,2]2^{-16},\qquad U=3(x-10^{11})
\]

的真实回归斜率为 3。旧在线累计在绝对坐标中更新均值时丢失微小变化，得到 2.5；求解残差仍可以为零，因此只检查线性求解器不足以发现错误。

提交 [17a398b9](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/17a398b95a9275586da36f25ab9a152ee9a36ab1) 改为相对首个样本累计 centered moments，最后恢复报告均值。Population divisor n、duration/rate 约定和输入边界保持原义。新增测试检查大偏移、不同时长、两种 covariance 约定、合法极值与非法输入。

两项修改在 [PR #8627](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8627)。

### 6.3 引入有限联合生成控制

提交 [74145935](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/74145935e6322ef17ca3c82a28fef257a9d787ef) 将既有研究 solver 接入公共 API，支持固定有限模型上的 ExpectedValue 和 nested entropic profile。

它在每条正概率实现路径上保留可负担的即时 emission，求解多步 refinement，并限制状态、动作、预算、horizon 和总计算量。它拥有自身的模型副本，查询不能换掉求解时的 transition law。

新增独立完整策略枚举覆盖 2 种 utility × 3 个 horizon × 4 个 budget，共 24 个配置。集成测试实际调用 FeedbackGenerationSessionV1，验证先扣费、等待反馈、旧 snapshot 失效和完整输出封存。

另一个回归明确保留 solver 严格大于比较与 owner 的 \(10^{-12}\) improvement margin。在收益差 \(5\times10^{-13}\) 时，它们实际选择不同动作；测试记录这个差异而非强行消除。在相同模型、正确状态映射、单一固定费用 refine、同一预算终端语义，并且两个决策过程消费同一冻结模型的最优 continuation 分数 \(Q^*\)、唯一决策差异来自该 margin 时，比较容差导致的 H 步价值差最多为 \(H\times10^{-12}\)，另计浮点误差。该结论利用 ExpectedValue 和固定 entropic CE 的 sup 范数非扩张性；若 continuation 来自近似 critic，需另计其 uniform 误差。

该功能在叠加于数值修复的 [PR #8628](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8628)，没有新增依赖。它优化的是有限模型及即时 emission reserve 的策略子集，尚未派发神经 decoder。

原生 Mac 验证：对 74145935 加实际 rustfmt 输出运行 just test --locked -p codex-hepta-ndu，7 个 binaries、173 tests 全部通过、0 skipped；随后 just fix --locked -p codex-hepta-ndu exit 0。Cargo.lock 前后 SHA 不变。格式化使用 just fmt --base 14454b96147fb56f24b9ac83fc61c0b08a2cc6d7，发布后的相同源码内容为提交 450722deee992bad518b357eb00d172372e5f2d7。数值修复分支同步格式提交为 8950f70ae581370acfe871c2b9362a26f1146231。此前第一项修复另有 163 tests 通过，不能与最终 173 项相加。GitHub required CI 的状态另行记录。

### 6.4 CI 接线

自动聚合 CI 已能通过 Cargo/nextest 与 Bazel 的现有发现规则执行新增 unit/integration tests。历史计划中的两个缺失 workflow 名称不构成当前 required checks，未将其重新启用。

当前新 integration 需要显式 EvaluationPolicy，但现有 hepta-ndu-source-policy.py 之前只在手动深度 workflow 中运行。本轮将它接入 blocking-ci 的现有 Python 检查块，并修正一处过时的触发方式说明，保留 pending 状态。两文件最小修改已推 [PR #8629](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8629)，commit 1daa5ae41ed434d804f451a11fcc9a1042adb849；既有 fan-in 测试 9/9、readiness semantics 11/11、source policy 与 JSON 解析通过。

### 6.5 把真实 feature worker 接到可恢复的 control owner

源码审计发现，已有通用 control journal 仅保存输出摘要，而 Cell 恢复需要原始完整 feature receipt。于是推理成功后、Cell 尚未完成 commit 就崩溃的情况，不能靠摘要恢复 drive/prediction 或原资源费用。本轮直接扩展现有 owner 的日志与同一 writer/fsync 机制，冻结完整 typed request、runtime tuple、reservation/assignment 绑定，并在派发前预留响应日志容量。只有原 owner session 产生的不可复制 permit 能保存实际观测；重启读回不能重新产生派发许可。取消意图在后续物理成功或通用 Completed settlement 后仍保留。

host adapter 连接实际 DurableInferenceControl 和已加载 InferenceWorker，分别校验 typed request digest、worker payload digest、独立 lease、worker generation、完整模型/设备 runtime tuple，以及 Unix 毫秒和 Cell 单调微秒两个时钟域。持久化 Begin 后重新取时钟并检查全部 deadline，防止 fsync 等待耗尽期限。对 worker 实际返回且通过校验的 typed receipt，将其状态及原资源观测持久化后再返回 Cell；没有可验证 receipt 的错误保持 pending，不补造结果或费用。恢复只读原结果，不增加一次新计算或重新计时。原 reservation 的 token 使用仍需原 owner 的真实独立观测，本适配器没有伪造零 token settlement。

核心日志为 [9f4ad6bc](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/9f4ad6bcaab8490e34bab366e4d8c4778d0a5595)，host/Cell 接线为 [ad3fbbbf](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/ad3fbbbf8233abb0c7ccb3d937155619ede50adc)，均基于固定 09c 前沿。源级互审和 diff 检查已通过，新增 9 个核心用例和 6 个 host 集成用例。固定 00da neuron 基线已真实通过 314 项测试（含 5 项 F32WordCell），0 skipped，工作树与 Cargo.lock 未变化；它验证 00da，不替代新 adapter 的测试。新候选使用独立 COW 依赖缓存及独立 target，格式化 exit 0；首个离线门在编译前因缺少锁定的 assert-json-diff 2.0.2 而退出，随后在同一独立缓存中通过原生 Cargo 按锁文件下载缺项并进入三 crate 编译。随后 A 已完成首次测试执行：563 passed、1 failed、1 skipped；15 项新增核心/host 用例实际通过，唯一失败来自既有 app-server fixture 缺少同源码 CLI。该整包门尚未通过，原始负结果与后续依赖恢复见 §11。

该实现针对现有 legacy control/worker profile。真实计算测试使用的 gated CPU driver 保持私有 qualification 后端；FinalUse 生产授权、生产 gated worker 的模型加载、Agentd 启动路由及完整 CellUpdate 仍是各自的后续实现。未知 pending 保持不重新派发，完整 liveness/reconciliation 不由一次成功读回测试代替。

### 6.6 已选 action 的数据不能冒充全部 action 监督

在固定 09c 源码上继续追踪，owner terminal 数据能从真实 Decision/Outcome 配对取得已选 action 的 terminal scalar。当前 terminal operator 按固定 sensor/action 计算均值；joint 版本可计算逐 action 经验 entropic CE，却把 continuation 固定为零。它们都没有从输入 feature 回归一般全局 NDU。

原 HeadStatisticsV1 每行需要完整 A 维 action target，且只有 Gram/RHS，没有参数求解器。真实被选 action 的 scalar 不能复制到全部 action，也不能把未观察 action 的 target 填零。本轮 §6.7 已补显式 action mask、逐 action 统计、有界参数求解和实际 Q24 部署检查。真实 owner 数据接线已由 §6.9 补入未来新 Decision 的 Cell 来源关系；§6.10 的数值 freezer 已在源码中把原 frozen features 与同一 episode 的有效 terminal Outcome 联结，仍需完成原生验证。单纯 evidence digest 成员关系不能证明标签语义。

维度也必须明确：当前统计 feature 上限 64、action 上限 16；CellHead 有 A 个 action 行外加 value/uncertainty 两行；gated worker 则需要各 state_width 行的 drive/prediction。F32WordCell 输入最高 512 维，不能不经声明就套入 64 维统计。实际训练 elapsed/steps/memory 的缺项也不能填零。这些具体缺口决定了真实 learner 的接口和实现顺序。

本轮补充 [MASKED_NDU_TARGETS_ZH.md](MASKED_NDU_TARGETS_ZH.md)，给出被选动作的 proper CE loss、行为策略与目标策略的区别、全局 continuation 的误差传播、零风险 ridge 的整数正规方程，以及量化后参数误差界。另以候选真实递归算子作用于旧 continuation 的条件，区分“参数数值求解正确”与“实际全局 NDU 改善”。这些推导已按不同章节完成独立互审。

### 6.7 已发布的历史数据读取与真实 masked 参数求解

历史数据接口 [24cac9c2](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/24cac9c2131a8455b5b7b19b6069c836dc847f0d) 新增 witnessed_admission_history，直接从原 Cell journal 读回 commit 实际消费的完整 frozen model request，包括派发时的全部 Q24 特征整数。它复用完整后缀验证、最终 witness 与游标恢复；完整 admission、前后 checkpoint 及 commit 材料一起计入 1 MiB source-material 上限，最多 64 个明确查询。旧日志未知 queue 保持 None，没有新日志格式或写入。这些返回值是可信 host 的历史观测；共享或训练仍需当前 Memory Replay 用途、来源关系和撤回状态校验，历史 witness 不授予训练权限。源级审查完成，3 个新流程用例及 2 个扩展用例等待联合原生门。

masked learner [f9f91976](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/f9f91976e15bb6af025e7192cab313d1747ae842) 实现了参数求解：每个 action 独立累积 N、G、h，对非重叠 sample identity 精确合并，以原 head 为 prior 求 ridge，bias 也纳入正则。浮点 Cholesky 只用于产生候选；ties-to-even 量化后的 Q24 参数通过 checked i128 残差检验。

令 Q=2^24、lambda=P/Q>0，部署参数原字为 \(\widehat t\)，则
\[
R=(G+NPQ I)\widehat t-Qh-NPQ t_0,\qquad
\|\widehat t-t^*\|_2\le\frac{\|R\|_1}{NPQ}.
\]
Gram 只能由已验证数值行或不相交合并产生，保持半正定；向上取整、范围和所有整数算术均检查。未观察 action、value/uncertainty 两行和 abstain threshold 原样保留。6 个确定性用例包括非零 prior、多 action 手算解、重复样本拒绝、量化误差阈值，以及原 F32 API 的 43 维真实布局数值绑定与 512 维布局明确拒绝。

这是固定特征、eta=0、CellHead action-row ABI 的真实数值学习核。它的残差界针对当前经验 ridge 参数，运行时输出域仍由原 CellHead.evaluate 检查；该数值核不认证 owner 来源，也不自动采用新 head；§6.9 的新 adapter 另行验证 Cell 与 Ledger 的 typed 来源关系。历史数据块与 learner 的 lib 导出已实际三方合并，联合候选固定为 f9f91976，包含前述 control/worker 接线；该候选的原生编译/测试待执行。

### 6.8 参数字节的编码与固定摘要加载

求解后的 CellHead 现已增加明确版本的 canonical payload codec 和 pinned loader，发布于 [PR #8637](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8637)，固定候选 c5980584ac67f2196539859da9d4329ad6492d0b，包含此前 history 和 masked learner。完整 payload SHA 与原 semantic head digest 分开，外部 pin 还绑定 cell、generation、encoder 和 shape。加载先检查整体长度和完整字节摘要，再检查形状及精确剩余长度，最后调用原 CellHead 构造器恢复参数与范围约束。现有 caps 对应最大 590,196 字节；未知版本、截断和尾随字节均拒绝。

实现和测试经过两次独立源码审查，root 按原 canonical 公式重新构造 208 字节 fixture，核对两个黄金摘要。六个新回归调用真实 CellHead.evaluate 检查恢复后的结果、generation/encoder/cell/width 绑定，以及负 uncertainty 和输出越界。C 已被包含新 Agentd adapter 的 D 集成候选覆盖；未单独执行的 B/C 门不重复计数。参数字节 codec 复用已有 artifact owner/pinned reader 的职责边界，§6.11 已补实际 publication 与当前 registry 用途校验的宿主源码；head 采用仍需继续接线。

### 6.9 新 Decision 与原 Cell、当前 Memory 的真实来源关联

[PR #8638](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8638) 的集成源码 3994a5ddf1d99d011b9bb7cd0481eae6f4110a41 叠加于 C。从真实 witnessed Cell commit 及原语义输入生成的有界 manifest，保存完整 preimage、journal header、commit anchor、definition、typed model request 和 feature commitment。它经现有 Memory 写入权限成为新的 revision；冷读由当前 Memory owner 提供原引用。

prepare/append 使用现有 Replay host 和唯一 LedgerWriter，将原 Memory support 与 Cell manifest 一同纳入新 Decision support，由原 Generator 签署。policy、conditioning snapshot、propensity 原样保留；一次 one-hot 结果不被推为行为概率 1。late-abstain 和实际费用保持原值。只读 observation 核对当前 Memory、准确 frozen dataset、原 Generator 身份与 Cell history；最后一次 Memory await 后再次校验 Ledger 关系。已知提交后的来源错误保留 AppendReceipt，witness 不确定错误完整传播，不自动重派或重试。

五条回归覆盖冷重开与撤回、签名域错配、late-abstain、真实 witness 写入失败，以及合法旧 Decision/Replay 签名不能证明新 Cell 关系。journal、witness、Memory、Ed25519 和 Ledger 使用真实实现，数值控制输出是明确的 qualification fixture。root 与独立 peer 完整审查通过；D 四 package 原生门待执行。多 owner 的逐次当前观测不等于原子快照，后续 fit/publication/use 仍须重读。terminal scalar 数值行已由 §6.10 补齐；daemon composition、一般递归 NDU target 和实际 head 采用仍需继续接线。

### 6.10 签署终局 Outcome 到独立 critic 候选

[PR #8639](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8639) 已发布 d8a26c1aac33956999375a1846f766b493e242ca，在 D 之上新增四文件、661 行。freeze 直接读取当前三个 owner，将原 Cell 完整 feature、实际 selected action、原 Decision 和当前唯一有效的同 episode Terminal Outcome 关联。Replay 参数 scope 精确绑定 critic 契约、行为策略、运行快照与 delay；候选动作 ID 采用契约中的明确行序。旧许可下换 prior 或改动作顺序会被拒绝。

原签署 Q32 Outcome 保留，先检查原值处于 [-8,8]，再按最近偶数规则量化到 Q24，每标签误差至多 \(2^{-25}\) 实数单位。缺失、Pending、Censored、单位或 delay 不匹配不生成训练标签。更正或重新 freeze 保持同一 Decision 样本 ID，旧新标签不能在统计合并中重复累计；更正后需按当前有效记录重建相应统计。

这项量化已经连接到最终数值误差：固定特征、prior 和 λ>0，标签误差 Δ 导致实数 ridge 参数误差至多 \(\Delta/(2\sqrt\lambda)\)。对每个已拟合动作行，若整数核返回该行的 raw L2 参数误差界为 E_word（原通用路径使用残差界，§6.12 的单样本路径使用直接误差界）、Q=\(2^{24}\)，成功的原 head.evaluate 中，该动作对应的 scalar 预测相对原 Q32 标签实数 ridge 预测的误差至多 \(\|x_{\rm aug}\|_2[\Delta/(2\sqrt\lambda)+E_{\rm word}/Q]+1/Q\)。最后一项来自当前 evaluate 的统一向零截断；它不是 ties-to-even。完整证明和源级缩放核对见 [TERMINAL_LABEL_RIDGE_ERROR_ZH.md](TERMINAL_LABEL_RIDGE_ERROR_ZH.md)。这是固定经验问题的数值界。

fit 前后重新检查 owner 当前来源，分别保存数值结果、后检查结果和实测数值阶段 wall elapsed。七个测试源码接通真实 owner、masked ridge、payload 和 CellHead.evaluate，包括独立 critic generation 7→8 与行为 Cell generation 1 的分离。Root 和 theory 全文互审通过，原生 gate 待执行。这是 η=0 的已选动作终局均值 critic；实际参数发布源码已补入 §6.11；采用及一般 NDU continuation 训练继续按各自接口推进。

### 6.11 完整 critic 权重的持久发布、文件重开和当前评价

[PR #8640](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8640) 已发布 2fe0a484856dfb70c5bd750607aeb7150ed88b49，六文件、755 行。有效 E fit 的完整 canonical payload 通过现有 artifact owner 发布；manifest 绑定原 dataset、Outcome、完整签署 Replay 关系、Memory revision/support、prior、统计和 fit。实际持久 ACK 与来源检查结果分别保留：ACK 后来源失效仍返回原 ACK，未完成发布仍保持原 recovery fence。

加载入口使用独立保留的 exact spec，重开实际 registry snapshot 与 payload 文件，参数由原 head codec 解码。每次只读评价都复核当前来源、dataset withdrawal 和 registry，来源或当前视图失败会关闭句柄。完整 I/O 之后重新取真实时钟，沿原接口复核 Memory、dataset producer、Generator evidence、manifest 和 retained registry，再同步调用原 head.evaluate。没有把这些顺序观测称为跨 owner 原子快照。

八项用例源码覆盖完整 head 冷读、写入前错配、真实撤回与更正、ACK 后 I/O 错误、发布恢复状态、缓存关闭、相关/无关 dataset withdrawal，以及原凭证到期边界。到期测试保留同一原签署 records，在有效时刻与原端点检查，不等待、不重签、不增加 fit。两轮独立源码审阅通过；原生门仍待执行。host 还须保留或恢复原 profile、dataset receipt 与签署声明，因此此项完成的是权重文件重开接口，完整 daemon 来源恢复和 policy adoption 仍需后续接线。

### 6.12 单样本 critic 的全整数闭式结构

当前 E 所选动作只有一条已观测训练样本。把 bias 纳入特征后，对正则化的经验目标，唯一无约束最优解可直接写为

\[
\theta_* = \theta_0+\frac{x(y-x^\top\theta_0)}{\lambda+\|x\|^2}.
\]

进一步用 Q24 原字表达后，最优参数是具有共同正分母的精确有理数，可用整数商余数做正负 ties-to-even 舍入。逐坐标半格界给整个 raw 参数向量的 L2 误差至多 \(\sqrt d/2\)，在 d≤65 时，其最小整数上界不超过 5。完整声明域的中间量适合 checked i128；head 参数域仍单独检查，不能裁剪越界解并沿用同一最优性结论。

独立 Fraction 核验实际完成 3,645 个固定二维组合、24 个 65 维边界组合和 5 个半格规则检查。134,205 个矩阵项、12,495 条正规方程逐项精确验证；12 个参数越界组合全部保留。1,980 个组合的直接误差界严格小于原通用残差界，四个参数域内组合的原残差上界超过既有最大配置，而直接界不超过 4。这比较的是同一闭式舍入候选的两种有效误差界，尚未比较实际 Rust Cholesky 输出或运行时间。

推导见 [SINGLE_ROW_RIDGE_CLOSED_FORM_ZH.md](SINGLE_ROW_RIDGE_CLOSED_FORM_ZH.md)，其源码状态固定于 E；后续 G 的实际接口与验收方法见 [单样本实现说明](SINGLE_ROW_RIDGE_IMPLEMENTATION_G_ZH.md)。专用实现已发布在 [PR #8642](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8642)，固定 G 提交 615a755b6e1764e6462b50c30fb3b2a5f6dc72c2。它先恢复并检查完整单样本 Gram、RHS、target square、bias 整除和原参数域，再进行精确整数求解。仍保留真实 residual_l1，新增显式误差方法并用 v2 fit 摘要绑定；N>1 保留原数值与验收算式，历史 fit 不重写。六项新增回归源码覆盖负半格、零预算、65 维原见证、可达的最大整数界 5、越界拒绝及 N0/N1/N2 整头保持。双重代码审阅通过，尚未执行 Rust；已有 F 结果和科学实验不改记为新算法。产生闭式提案为 O(d)，现有统计与完整结构检查仍有 O(d²) 工作；这不构成完整大模型训练的加速结论。

### 6.13 主线新驻留量修复与当前集成来源

[PR #8641](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8641) 发布 d1e19908696c216ed5ef5582af746630ab9e1690，在 F 上集成主线 14454→45f4 的完整四文件树差量。两位审阅者分别从三个精确 Git tree 重新合并，四项均无冲突且候选字节一致。text、single feature、batch 和 shared 观测保留已加载内存下限；共享 V3 先规范化再计算摘要。现有 gated CPU F32 用例已返回 handle 的实际驻留量，源级判断其预期不变。此提交只声明这四文件修复的集成，不声明整个 main 祖先已合并。G 以 H 为父包含该修复；当前最终 L 继续继承 K/J/I/G，四包原生门将验证其实际组合。

### 6.14 从单条 Decision 到完整训练批次

进一步读取固定 G 的实际 Ledger 实现发现，普通 dataset freeze 按同一 objective 的全部活动 episode 构造完整记录集；plan 中的 inclusion digest 不执行任意子集筛选。D 的来源 observation、E 的数值冻结和 F 的 publication 则沿用一条 Decision。累积第二条有效数据后，新 dataset 已不能当作单行继续训练。这是持续学习的数据接线阻塞；裁切 receipt 或静默丢行会改变原始训练问题。

[PR #8644](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8644) 已发布 J 提交 397c25864d2a8ec44657b0e8f7e09fb77a0c18a0：一个保留的 Cell owner/definition、多个 Decision、逐项原签署 binding 指定的 Memory policy，以及原始完整 Dataset receipt。六文件增加 711 行、删除 12 行；先核完整键集，再解析并去重来源，使用一次原 witnessed Cell history 读取。历史材料与完整序列化 Memory/grant 材料分别限 1 MiB，最多 64 条 Decision、4096 条 dataset records。所有 Memory await 和最后 Ledger I/O 之后取同一实际时间，核原 source、dataset producer 与 Generator 时窗。

七项测试源码使用真实 Cell/witness 文件、Memory、Ledger 和签名，覆盖不同来源与冷重开、共享来源及旧摘要、缺失/替换/签名错配、更正与实际 grant revision/撤回、原有效期端点和两类容量。容量测试已按实际 Ledger 上限修正：32 个 Decision 与 32 个 Outcome，合法候选集合下的历史材料保守下界为 1,118,696 字节。root 和独立 peer 全文审阅通过，旧公开类型/构造/payload 与成功摘要聚合字节也已精确比较；原生门仍待执行。J 阶段产出完整合法来源集合；多行 terminal 数值冻结随后由 §6.16 的 K 实现，采用仍需独立接线。

后续共同训练还须独立核对 feature/action/prior、behavior/run/units/delay 与每个 episode 的唯一当前 Terminal Outcome。来源集合合法本身不产生共同训练 scope。更正后的 Outcome 仍使用原 Decision sample ID，不能作为第二个样本累计；不同 ID 也不自动证明统计独立。

线上采用另有明确缺口：现有 CellHead route 未接入 Agentd 生产选择，原 ranker 消费 Policy/TabularPayload，而 F 发布的是 Parameters/CellHead。独立 selection 的记录要求真实 OperatorAccepted 前态，F 尚未产生独立评价、shadow、canary 与该前态。下一步应先做真实来源分离的 heldout 预测比较，再接原 scorer/selection 合同；预测平方误差不冒充策略价值。完整接口定位见 [CELL_CRITIC_CONTROL_AND_HELDOUT_REVIEW_ZH.md](CELL_CRITIC_CONTROL_AND_HELDOUT_REVIEW_ZH.md)。

### 6.15 独立来源观察和标签冻结的最后时钟

[PR #8643](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8643) 已发布 I 提交 ab53b0f22becd70f1f8098d5fbaab6b093384f9d，两文件增加 9 行、删除 2 行。旧 D 的独立 observation 和 E 的 freeze 在最后一次 Ledger 读取前取时间；较慢读取可能使之后的校验仍沿用旧时刻。现在先完成原 owner 读取，再取实际 authbus 时间，以该时刻校验原 Memory、完整 dataset producer 与 Generator 关系。E 的 Outcome 时间和 frozen_at 同样采用读取后的时刻；revalidate 及 fit 前后检查随之修正。

两轮独立调用与摘要审查确认：原 API、签名域、关系摘要、数值公式、量化和历史 receipt 保持原定义，F 仍保留自己的最后检查。该修复不把顺序观测称为跨 owner 原子撤回快照。原生格式化、测试与 fix 尚未执行；A 的运行源没有改变，下一固定四包门已准备为继承该修复的 L1。

### 6.16 完整来源到多样本终局 critic 拟合

[PR #8645](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8645) 已发布 K 提交 ed46971f1e801163c826a292248b16f5324362d1，五文件增加 559 行。K 从 J 的完整 owner 来源集合派生所有数值行，逐项核对原 mean-head scope、feature/encoder/action 顺序契约、behavior/run、单位与 delay；每条 Decision 都必须有唯一当前 Terminal Outcome。任一待定、删失、缺失、歧义或越界标签都会拒绝整个批次。

私有 Arc 保留完整来源与历史一次；修订后的标签沿用原 Decision sample ID。拟合前后重新读取当前来源，复用原 masked ridge 的逐动作归一化、N=0 行和辅助行保留，并分别保存数值结果与拟合后来源校验结果。重核比较原历史项，允许无关的合法 Cell 尾部推进。原 F 的单行发布域和 ABI 保持不变，多行发布由下一独立 L 提交接入。

七项回归源码覆盖真实两 Decision/两 Memory/完整 Dataset、两种预先批准的 action 行顺序、整批拒绝、数值失败留存、更正、第二源撤回、有效期端点及实际 late-abstain。N=2 用例独立核对设计矩阵行 (1,1/2,1)、(−1,1/2,1)，标签 (1,2)，λ=1、prior=0 的解 (−1/4,1/3,2/3)，并核对完整 payload 与辅助行。两次独立源码复核及 diff 检查通过；这些是待运行的测试源码，未记作已执行测试。

### 6.17 完整 cohort 的参数发布与真实冷加载

[PR #8646](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8646) 已发布 L 提交 f736b280ced10b7ccdbf2df616cae32ebc12649d，七文件增加 766 行。独立 cohort 发布域绑定完整 Dataset、全部原始记录、每条 Decision/Outcome、历史 Cell receipt、当前 Memory 版本、原签署关系与 masked 统计量；签署关系按 Decision ID 关联，调用方排列不改变身份。读取时钟和之后无关的 Cell head 推进不进入历史身份。

发布使用原 artifact owner、实际 canonical 参数文件与原 durable ACK。来源失效发生在 ACK 之后时，返回原 ACK 和当前不可用原因；ACK 前的 owner 故障保留原 operation recovery fence。加载使用真实 snapshot/payload File、独立预留摘要、当前 registry 与 Dataset withdrawal 检查；评价前再次读取整个 cohort，并在最后 Ledger I/O 后采实际时间。来源或 currentness 错误永久关闭缓存；单纯的数值 batch 错误保留仍然有效的缓存。

八项用例源码覆盖两源发布后真实重开、签署顺序、第二源更正/撤回、ACK 后命名 I/O 故障、真实 payload 故障与 recovery fence、独立 pin/文件错误、withdrawal 和不同原始有效期。根审查修复了 K validator 的参数类型和复用 fixture 所需父模块类型导入；作者、根审查及独立 peer 的七文件 SHA 一致，Git 远端 blob 已逐项核对。F 的四个源码/测试文件与 E/K 原 fixture 保持原字节。原生门尚未执行；当前冷加载仍需要 host 保留的 provenance 输入，未实现整个 daemon 的来源恢复，也没有自动取得行为采用资格。

### 6.18 修复真实来源工作区的 Fleet 重开

[PR #8647](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8647) 在 L 上加入上游两个 fixture 文件的精确修复，固定提交 956a8b507ccd01921ff3516f84fb9bd109b0afe5。原 source AgentId 先通过 Fleet 正常注册，创建独立 sibling workspace、manifest 与生命周期，再打开真实 CognitiveStore；原来直接创建 Memory 子目录可能留下不完整 owner，导致全库重开失败。

新增测试用真实 FleetRegistry 冷重开，核对全快照、两个 owner、Memory 路径、consumer Running/source Stopped 以及两个工作区不嵌套。两文件在 L 中的原字节与上游 5fb0eb7c 的父提交相同，整合结果逐字节等于上游；独立审查与根回读均通过，差量为 61 行增加、1 行删除。原 F/K/L helpers 未变化。该修复的原生测试仍待执行，与另行发生的 macOS 套接字路径过长、target 丢失保持分别记录。

### 6.19 历史特征预测保持原 live Cell 的语义

已发布 [M0 / PR #8648](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8648)，固定提交 fb846cd2。它把原 checked affine arithmetic 作为两类入口共用的数值核，并新增对已经存在的 Q24 特征进行历史预测的纯接口。该接口检查 encoder 身份、宽度、输入/输出范围和非负 uncertainty，保留 Q48 向零截断；预测摘要使用独立域，记录实际 head generation、参数和特征身份。

原 live evaluate 的 generation/admission 规则和原 action digest 保持不变。用 generation 8 候选评价 generation 7 的历史数据时，不伪造 generation 8 的实际 Cell 执行，也不更改原 query。四项新用例覆盖 live 数值与旧摘要一致、generation 区分、符号截断/边界及非法输出。五文件差量 254 增加、14 删除，源码审阅与远端核对完成；原生编译和测试仍待执行。

### 6.20 完整来源分离的 prior/candidate 留出评价

已发布 [M1 / PR #8650](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8650)，固定提交 19550fd5，父版本是 M0。它读取真实发布并冷加载的 candidate，要求完整训练 cohort、完整留出 cohort 和准确的原始 prior。两个数据源都沿原 Cell、Memory、Decision、Outcome、Replay 和当前使用时窗重验；Decision ID、事件摘要、episode 和实际 Cell commit anchor 的重叠都会被拒绝。这里的来源分离不被宣称为统计独立。

评价使用实际被选择动作的目标与 M0 checked kernel。误差累加采用 checked u128 的 Q48 平方和，报告总数、总误差和按原 contract 动作顺序的分组；样本数为零的动作没有虚构 MSE。报告绑定训练/留出 dataset、profile、prior/candidate 参数 payload、每行原 Decision/Outcome/commit/feature 和预测摘要，并保持无部署权限的描述性语义。

候选缓存先取出；来源、绑定、撤回、发布或时窗错误关闭句柄。纯预测范围或算术错误会在完成所有最后来源、发布和实际时钟复验后才恢复缓存，从而允许随后合法样本继续使用。最后一次 I/O 后同时检查两批原凭据的时窗，避免只核训练源而遗漏较短的留出有效期。

七项用例覆盖原始 prior 与实际 candidate 的 Q48 比较、contract 顺序与空动作、各类来源重叠、原参数身份、两侧撤回与 Outcome 更正、实际文件读错、纯数值错误后的缓存恢复，以及较短留出窗口。N=2 的数值断言从真实冷加载参数计算，而不是把另一求解器的浮点黄金值当成实际部署输出。

九个最终文件经作者、独立 peer 和根审阅；原文件恢复、三处最终修正及六个继承文件的差异均逐字核对。GitHub 回读为 668 增加、1 删除，九个 blob/SHA256 与冻结文件一致。新增代码未执行 fit、encoder、Cell transition 或行为采用；这是 eta=0 selected-action 的描述性留出指标。原生测试尚未运行，尚无基于真实后续留出数据的收益结果。详见 [M1 发布回执](CELL_TERMINAL_HELDOUT_METRIC_M1_PUBLICATION_RECEIPT.json)、[独立 peer](cell_terminal_cohort_metric_M1_peer_review_20261218.json) 和 [根审阅](cell_terminal_cohort_metric_M1_root_review_20261219.json)。

M1 的固定源随后完成真实原 formatter：job 1a28d10ade4-774e-79ff 对相对 L1 的 14 份 M0/M1 Rust 文件运行原 just fmt 与 just fmt --check，均 exit 0；11 份发生 import/排版改变，3 份逐字不变。格式子提交 [9e805eb6](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/9e805eb6b5023146ef9e5dea0bcee605cc33fd11) 已推到原 PR #8650，父版本精确为 19550fd5。完整原件 ZIP 为 136,750 字节，SHA256 ca020c9a5fd4f5b6ad4e33dfd1889fc968ffff4fdfb007072a7413c5a4943f7c；根验证全部 before/after 字节身份，并在独立临时目录应用完整 187,371 字节 patch，14 份结果与原工具输出逐字一致。格式化展开了既有紧凑行，因此该 child 为机械 2,124 增加 / 724 删除；原 M1 实现的 668 / 1 数量与原审阅保持不变。生产模块仍低于 500 行目标，501 行的独立 tests 属于原规则明确排除的测试文件。编译和七项新增 fixture 仍未实际执行。见[格式化原件](runtime_evidence/m1_original_formatter_v1_delivery.zip)、[根核验](m1_original_formatter_root_review.json)与[发布回执](M1_FORMAT_PUBLICATION_RECEIPT.json)。

### 6.21 实际宿主发送到关联终局的前瞻时长

已发布 [PR #8652](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8652)：实现提交 5532c4e3 以固定 L1 为父，随后原 formatter 的格式子提交为 f24a18f814175fd2b8ce8a3f7b8047d7ef00c5fe。新的 run_with_duration 与 run_intelligence_with_duration 在原 settled output 旁返回独立的 live 时长观察。开始点位于原 FinalUse.enter 成功后、宿主 submission 前；结束点只在原 opaque event 已通过请求终局关联后取得。两点来自同一次 live 调用的 std::time::Instant，并核对原 connection、request digest、thread、turn 和 correlation。

已测得值采用私有字段，没有反序列化或外部时间戳构造入口；缺少起点、缺少相关终局、来源不符、时间逆序和整数溢出分别保持 Unknown，合法的零时长则保留。它记录宿主观察区间，不能当成远端 GPU 执行时间或账单。取消、owner loss 以及原失败状态不会被时长转换为成功；原 settle/publish 返回错误时，新接口继续传播同一错误。

旧 run 和 run_intelligence 使用 Disabled sampler，不增加时钟采样或摘要计算。原 NativeRunOutput、journal、序列化和 ACK 没有变更，cold reopen/reconciliation 返回原结果与时长未知，不重新派发物理请求。根独立移除精确新增 API、参数和两处 hook 后，两个生产父文件都逐字恢复固定 L1 原件。

原实现六文件为 427 增加、9 删除；新增四项 unit 用例，并扩展三个已有 fixture，用于检查真实 Agentd/AppServer/同源码 CLI fixture 的 fresh 来源绑定、外层实际时长包络、drop/reopen 原结果保持以及 provider 仍只请求一次。作者、独立 peer 与根审阅完成，六个远端文件和 commit/tree/parent 已逐字核对。测试源码尚未取得实际 Rust 执行结果。

原本地 just fmt 因工具缺失返回 127；随后 Mac 的实际原 formatter 已完成。固定工具链 Rust 1.96 的 rustfmt 本体、PATH 解析、原 justfile/format.py/config/manifest 和六份输入均逐字绑定，原 just fmt 与 just fmt --check 均 exit 0。最终 v2 job 为 1a28d082fdf-774e-799f，完整 75,186 字节 ZIP 的 SHA256 为 1a6c35034e3b1cdb3341b08cb46552b94498e3a9d53cd44f866a622f2ff9ec45。首个已完成 v1 和补齐实际 PATH 断言的 v2 原件同时保留，六份 postimage 及格式 patch 逐字一致。根完整审阅 23,065 字节 patch，仅有 import 整理与原 rustfmt 排版；格式子提交的六份 Git blob、SHA256、单父和 tree 全部读回一致。最终 PR 相对 L1 为 556 增加、9 删除。

这次是固定文件的实际格式化，未运行编译、CLI 或原生测试，不能代替固定源码门。接口仍未持久化时长，也没有构成完整 Segment、费用 profile、successor 或 Observer 标签。详见 [原实现发布回执](NATIVE_TURN_DURATION_V1_PUBLICATION_RECEIPT.json)、[独立代码审阅](native_turn_duration_v1_code_peer_review.json)、[原实现根审阅](native_turn_duration_v1_root_review.json)、[格式化完整原件](runtime_evidence/native_duration_formatter_v2_delivery.zip)、[格式化根审阅](native_duration_formatter_root_review.json) 与 [格式子提交回执](NATIVE_DURATION_FORMAT_PUBLICATION_RECEIPT.json)。

### 6.22 从真实宿主时长到递归目标的完整误差界

新的[桥接推导](duration_affine_target_error_bridge_zh.md)把上一节 live 观测与原 affine-y 目标、实际 Q32 递归核及 Q24 标签转换逐项对齐。它沿用既有 affine-y 表示，增加真实时间窗口、信息滤过、单位、离散费用和数值误差的明确条件。最终文档 SHA256 为 c1b7cc659ba9dfd47b511e28d32873a79683331cee2fe6a2918bf7b066e7e435；作者、独立数学 peer、独立来源接口 peer 和根均已审阅。

常系数段 \(g(y)=c-\delta y,\ \delta\ge0\) 有
\[
D=e^{-\delta\Delta},\qquad
B=c\int_0^\Delta e^{-\delta s}\,ds,\qquad
T=B+D\,T_{\rm next}.
\]
本文给出 duration/系数区间到 \(D,B\) 的包络和导数界，以及带显式余项的指数与积分多项式方案。模型时钟定义为整数纳秒除以 \(10^9\) 时，这个有理数的表示精确；若声称实际物理秒，则仍需要校准区间。两种解释的单位、目标和误差不能混用。

将输入/数值误差记为 \(\epsilon_B,\epsilon_D\)，真实 continuation 界为 \(M_{i+1}\)，原 Q32 最近偶数乘法的半格为 \(2^{-33}\)，实际投影偏移为 \(p_i\)，逐路径误差满足
\[
e_i\le\widehat D_i e_{i+1}
+\epsilon_{B,i}+M_{i+1}\epsilon_{D,i}+2^{-33}+p_i .
\]
若另已证明真实值在投影区间内，可由非扩张性去掉 \(p_i\)。完整路径按折扣乘积累积；只有实际证明严格折扣才可使用收缩界。最终 Q24 导出另加一次 \(2^{-25}\)，没有把每个递归步骤误写成 Q24。事件费用、原输入域和 checked 运算仍要逐项成立。

时间边界尤其影响用户提出的 encoder 初值。若初值定义在早于宿主采样的 Decision 时点，完整目标应为 \(B_{\rm pre}+D_{\rm pre}T_{\rm host}\)，此前编码/排队/计算费用与折扣不能由后面的宿主 duration 补齐。若效用来自模型停止后的实际反馈，还需要真实成熟终点与尾段；遗漏正折扣尾段会产生严格非零的目标差异，增加时钟精度不能修复。Actor 可见信息与更大物理滤过也须分别声明，隐藏 evaluator target 不能成为可用控制信息。

源码接口审查确认三个可精确匹配的键：原 operation、Codex request digest 和 terminal correlation。未来组合必须在同一次 duration-enabled 执行后复用原 capture；当前 with_learning 仍走 Disabled 的旧调用。公开 ACK、历史 Outcome 查询或 prepared commit 句柄均不能代替当前 owner 对有效 terminal/Memory/原 native 关系的读取。最小下一实现是只读当前来源验证加 live 单终局组合；持久化、successor 和多步 selected path 继续需要实际 producer。详见[数学 peer](duration_affine_target_error_bridge_runtime_peer.json)、[来源接口 peer](native_duration_terminal_join_peer_review.json)与[根审阅](duration_affine_target_error_bridge_root_review.json)。

## 7. 已有研究结果怎样影响当前决策

### 7.1 四媒体有限联合训练有正结果

受控生成最新分支保存了普通 hepta-compute Colab 的实际首跑和独立纯文件复核：4 轮共 262,144 条路径，3 次接受更新、1 次 hold，两个共享随机参数从 \((5/8,1/2)\) 更新到 \((3/4,3/4)\)。完整联合 partition 从 \(33/64\) 降到 \(55/128\)。

相同最终生成器、相同两次生成预算下，最佳 static partition 为 \(29/64\)。该实验固定 \(\eta=\ln2\)，CE 为 \(-\log_2 Z\)。扣除事先固定的反馈逻辑费用 \(1/64\)，净 CE 改善有严格有理下界 \(67/1856>0\)；浮点点值约为 0.06099628。两参数受限类已到其 box 最优点，更大完整反馈菜单仍可达到 \(Z=25/64\)，因此还存在 \(\log_2(11/10)\) 的类间 CE 差，不能把受限共享参数最优称为完整策略类全局最优。

源实际使用八份有限规范媒体：文本、PNG、PCM WAV、RIFF/DIB AVI 的各两种原件。每次 emission 复制真实 payload，接收端核对完整字节并返回已解析 bit，反馈策略读取实际收到的第一输出。前端 XOR、codec、模态 pair 均固定，只训练两个随机参数，尚未学习 encoder、任意媒体 decoder、STOP 或模态分配。逻辑费用也不是 GPU 秒或云账单。

本轮另从四轮归档计数做独立 Fraction 复核，重建全部样本梯度、解析梯度、投影、误差门和 partition，并枚举四种 static command pair；结果一致。原 Hessian 在冻结 box 的无穷范数上界为 7/8，小于协议使用的 L=1。误差事件约束整个梯度向量，因而同批选出的候选方向仍满足确定性下降界。没有重新采样或运行原训练。

这个结果支持“完整联合 law 和实际输出反馈可以带来可核的有限机制收益”。它不支持“已经训练出四模态 foundation model”。

来源：[原实际结果与复核包](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f430cbd333d46f53f505372a935e78e062937b0c/experiments/multimodal_output_portfolio/control/continuation_20261217/tiny_multimodal_joint_20261218_v1)。

### 7.2 真实特征实验也有需要保留的负结果

递归前沿记录了实际 encoder/feature reconstruction 和 refinement 的实验。在既定费用下，多项学习 critic 的所有决策都选择 FINISH；新增质量比较中有 36/48 项质量改善，却没有一项在原费用合同下改善净回报。相同 16 NFE 的部分方法在 MSE 上改善，同时 cosine 略降。

这些结果提示当前瓶颈可能是可用动作的边际质量、完整费用、decoder 能力或信息状态，而非“控制器没有足够复杂”。继续增加 Bellman 层数不会创造原动作菜单中不存在的正净效用动作。

原始结果应按同预算和同评价目标保留。改变费用、目标或动作菜单可以作为新的实验，但要明确新的假设，不能覆盖原负结果。

来源：[递归前沿实际交付汇总及所链接原件](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9a87046655d881b34b52817bd753d9cffdc3b17a/experiments/multimodal_output_portfolio/control_20261214/multistep_20261218/CURRENT_DELIVERY_ZH.md)。

### 7.3 最新自然媒体神经试验已经有完整源码

对 [a355b451](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/a355b451d226d24c01d508362ee91f64a92d9437) 声明的九份冻结源，我重新完整读取 100,065 字节并核对每个 Git blob 与 SHA256。其中两份控制脚本仅由明确 Git blob 引用，当前 tree 没有同名路径，已从连接器按原 SHA 读取并保留原字节，没有把相近路径代作原件。

| 环节 | 实际冻结实现 |
|---|---|
| 输入与初值 | 四类独立 768 维固定 encoder 向量，经四个可训练 adapter block 形成 16 维初值；本试验四模态 presence mask 均为 1 |
| 自然任务 | 固定 16 位不同参与者的 EPIC 片段；恢复遮挡文字、图像中心块、音频中段与视频中间帧；按参与者固定 8 条 train、8 条 eval |
| 共享前向过程 | 神经状态核读取已产生的实际 bytes 解码反馈、剩余 refine 预算与动作；actor 不接收 target/evaluator |
| 四输出头 | 64 位置字节文字头、32×32 RGB、1 秒 16 kHz PCM、4 帧 32×32 AVI；共 827,123 个训练参数 |
| 控制与效用 | 最多两次 refine，四模态 refine 加 STOP 五种动作；联合分数为平均质量与最差模态质量的均衡组合，减固定 fee，取 eta=1 的有限 law CE |
| 四个对照 | joint gated、joint ungated、static gated、factorized gated，共用初始化，各保留四个完整参数 proposal |
| 接受与评价 | proposal 使用平滑 surrogate 的实际 autograd；提交依据真实序列化输出的严格有限 law CE 区间，所有训练完成后才使用 eval target |

每个实际树含 73 个叶、76 次输出序列化/解码和 9 次 actor 查询；每条 context 的 dyadic 权重总数为 1024，八 context 的 law 总数为 8192。Q32 每个 payoff 舍入误差至多 2^-33，paired CE 接受门因此保留 2^-32 的未量化裕度。完整 proposal、接受/拒绝记录、checkpoint 和选定代表媒体的存储已有明确源码；代表媒体按概率与来源次序选取，不按 target 得分挑选结果。

模型输出来自实际可训练神经 head，任务来自受损自然媒体；这仍是冻结大 encoder、短输出、有限控制深度和声明 fee 单位下的小规模恢复试验。没有据此宣称 foundation encoder 训练、自然总体改善或完整模型全局最优。proposal 明确使用 BP，当前 CE critic 的直接编辑结论不能替代这段 decoder/状态核训练。

最新 V13 来源已有视频组装原件和 39 个 wheel 的环境恢复记录。本轮继续只读追到原 P job 1a28cab7734-774e-765c 的真实终态：desktop 上 failed / exit 1，非超时，stdout 完整，stderr 为零。原 result 明确 decoded_contexts=0、encoder_forwards=0、complete=false、accepted=false；第一个 context 为 P03_26。失败位置是固定 epic_media_windows.py 第 107 行：对 PyAV 19.1.0 的 side_data 直接迭代得到 Type key，再取 s.type 抛 AttributeError。它是源码/API 不兼容，不是可以当作基础设施异常重复运行的科学结果。

原 result 已记录 16 个视频的事前完整 hash；停止前形成六份元数据文件、222,086 字节，原进程 CPU 18.0253 秒、whole-process wall 18.530837 秒、peak RSS 87,011,328 字节。这些是原 producer 的资源记录，本轮未重算外层总开销，也没有据此声称自然 encoder 或 decoder 训练已执行。固定 source、原 start/terminal/stdout/stderr/result、新环境 receipt/runtime_lock 共 15 原件已封入 [完整失败包](runtime_evidence/NATURAL16_P4_ORIGINAL_FAILURE.zip)，根重新核过全部成员 SHA、字节与 ZIP CRC；归档 SHA256 为 6b727cafcab83be61607eeceb4ab6fdaece1a9c70a9177127f191611153ddea6。

安装恢复成功仍不等于旧训练准入已通过：原 runtime_lock 的 SHA d42873ef…不变，新成功安装 receipt 为 fd1e3610…，训练脚本却仍精确要求旧 1d388151… receipt。修订须核真实安装结果、工具解释器/RECORD 与包内容、版本图、原输入和 lock，再形成新的冻结来源，不能只把一个 SHA 改成相等。后续修复和小范围解码诊断使用独立版本，原失败包不变。本节只确定这一个固定 P 作业，不断言其他独立的新 P/E64 作业不存在；完整 64 encoder forwards、295 文件 bank 和训练终态仍需原件验收。详见 [P4 真实失败与准入核查](NATURAL16_P4_FAILURE_READBACK_SUMMARY.json)及 [九源审查](controlled_natural16_root_source_review_20261219.json)。

### 7.4 相关 Weight-Space Programming 复现已经能支持哪些结论

本轮还读取 hepta-runtime 固定提交 [8d2cb616](https://github.com/TrillionniumFoundation/hepta-runtime/tree/8d2cb6168d03ab03a3a0fc525342efef29c478e8/experiments/weight/toolkit_reproduction_20261217_77ebb) 的完整源码、协议、摘要和 manifest。该研究固定小型 SwiGLU 的 gate、down projection 和编辑方向 \(v\)，令 \(\Delta W_u=uv^\top\)。输出变化在这个受限子空间内恰好为
\[
\Delta y(x)=A(x)u,\qquad
A(x)=(v^\top x)W_d\,\operatorname{diag}(\operatorname{SiLU}(W_gx)).
\]
这是可以直接做 ridge 的精确有限参数关系，并非对任意层、任意更新量的线性近似结论。

原实验为 24 个种子、每个 arm 八个 validation 候选。公开摘要保留 upstream rank-one、无背景保护、exact ridge、Adam 256 和 Adam 2048 的 test 目标：分别约 0.184589、0.185626、0.160044、0.158999、0.167648；对应 test retention 失败为 0、0、2、3、2/24。Exact ridge 与 Adam 256 的配对目标差（Adam 减 exact）约 -0.001045，标准误约 0.001254，因此尚不能据此断定 exact 的质量优于 Adam。

计时从已构造的设计矩阵之后开始，未计完整模型、特征、H/b 构造、候选选择或全部数据成本；upstream 与无保护的计时还是两个调用合在一起再平分，不能当作各自独立测量。两类方法的正则网格也不逐候选相同：closed form 实际加 \(10^{-12}\) 稳定项，Adam 另用声明的学习率/正则组合。候选数相同只说明搜索预算的一部分相同。分布偏移试验改变正例分布、复用原背景集，也不是完整联合 OOD。

这项来源审计支持把精确可编辑的子空间作为 Hepta 局部参数更新机制继续开发。其原 3.66 MB 复现归档本轮未重新读取、也未重新执行；本节不把仓库摘要扩充成新的独立全模型速度测量。完整限定和固定 source pins 见 [WSP 根源码审阅](wsp_source_root_review_20261219.json)。

## 8. HIA 的用途与实现顺序

HIA 对该方向有实际用途，优先落点是明确、可界定的小型控制核：

1. 资源预算、停止、路径可行性和反馈状态机；
2. 固定 profile 的递归 utility、联合 law 聚合、定点转换和误差处理；
3. 小型凸 allocation、活跃集、局部 neuron 算子及可审阅的调用接口；
4. 条件矩与求解核在明确浮点或定点域中的实现。

学习更新有意改变模型输出；编译优化则要忠实执行所声明的模型语义。策略变好不要求与旧策略行为相同，编译器也不能通过偷偷更换参数来“证明”实现更优。两类接受条件应分别作用于参数更新和实现变换。

全 encoder/decoder 训练还需要张量、精度、设备、自动微分/替代梯度、算子覆盖和实际性能。现有 HIA 标量核或预算验证结果不会自动扩展为这些能力。合理工程路线是保持上层模型和目标清楚，将适合的控制核逐个迁入 HIA，逐步用实际设备数据验证收益。

本轮另外实际读取已安装 HIA catalog 和 direct backend：当前 x86-64 标量入口及 8/16/32/64 位整数指令适合预算控制。masked learner 合法 Gram 项可达 2^70，而其量化残差的 L1 上界小于 2^111，因此 i128 不能直接降为 i64；需要保留原算术或验证多字实现。已经编写一个先比较再做 checked subtraction 的 HIA emission-reserve 核及 15 个冻结边界案例。原请求先遇到 SSH timeout，进一步观察得到原 job 目录缺失、同一 request key 仍为 unknown；原请求保留，尚未取得 Core/native 执行结果。具体范围证明、目录身份和原执行状态见 [HIA_NDU_ARITHMETIC_ZH.md](HIA_NDU_ARITHMETIC_ZH.md)；这是一项实际推进中的接口工作。

本任务相关分支的 HIA 边界来源：[HIA 与 NDU 训练合同审阅](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f430cbd333d46f53f505372a935e78e062937b0c/experiments/multimodal_output_portfolio/control/continuation_20261217/HIA_NDU_TRAINING_BOUNDARY_20261218_ZH.md)。该文所固定的上游提交只代表其审阅时的来源，不代表本轮更新了所有设备安装。

## 9. 距原始目标的剩余工作

| 工作 | 当前可核进度 | 达成原目标还需要什么 |
|---|---|---|
| 正确的 NDU 条件矩与坐标 | 本轮两项源码修复、回归用例、独立有理算术 | 见本轮原生执行记录 |
| 有限联合动态控制 | solver 已移植，路径预算与真实 owner 测试已补 | 接实际生成器、正确状态映射与实测成本 |
| 资源时钟与共同因子 | 本轮解析模型与固定采样诊断 | 自然模型的条件 joint law 识别和校准 |
| 完整训练批次 | 多来源 cohort、全批终局标签、masked 拟合、参数发布/真实冷加载，以及 prior/candidate 来源分离留出评价源码已发布 | 固定源原生门、实际后续留出数据、同预算收益比较 |
| 递归 critic | 既有凸目标、264 次 CE 编辑对照；一般/仿射目标、时间窗口与全路径定点误差推导；实际宿主时长源与 formatter 已发布 | 非零风险部署核、时长原生门、实际 profile/当前 terminal、持久 Segment/费用/successor、冻结 continuation |
| 四媒体联合学习机制 | 有限 codec、两个共享参数的实际正结果 | 可学习的多模态神经 decoder 与 encoder |
| 自然任务 | 九份神经训练源已核；固定 P 实际因 PyAV API 失败，0 decoded / 0 encoder，原件完整 | 修复解码与真实安装准入，再完成 P/E64/bank、全部输出与同预算对照 |
| 端到端收益 | 多项原费用下结果无净收益 | 同样预算下稳定改善自然任务联合质量，完整计费 |
| 生产更新闭环 | selected-action learner、owner 参数发布与文件重开源码已补 | 固定源原生门、daemon 来源恢复、checkpoint 采用、取消/回滚和后续独立评价 |
| HIA 完整承载 | 有界控制核与独立上游工作 | 张量、设备、训练语义和端到端成本验证 |

最有信息量的下一轮自然任务，应从真实输入生成真正由神经 head 计算的媒体，而不是再增加有限模板；同一初始化比较 joint feedback、static、factorized objective 和无控制基线。数据、输出质量目标、信息集、费用单位、训练/评估来源划分和每个 arm 的候选预算要在看结果前固定。

最新前沿已给出冻结大 encoder、共享 adapter/状态核、四个低分辨率媒体 head、实际 bytes 反馈和联合接受规则的可执行冻结源码，九份源文件已逐字读取并核对 Git blob/SHA；详见 §7.3。剩余工作已推进到实际 P/E64/bank/训练原件和全部资源账的验收，不能继续把它笼统记为只有设计，也不能用源码存在替代执行完成。

## 10. 与公开研究的关系

Transfusion（ICLR 2025）已展示一个 transformer 联合处理离散文本与连续图像生成，支持“共用状态与模态专属编码/解码”的可行性。RecA（ICLR 2026）用模型自身理解 embeddings 做图像重建，支持研究 encoder 表示怎样进入生成初值和条件。VGG-Flow（NeurIPS 2025）已将 HJB/value-gradient guidance 用于 flow matching 对齐，因此仅仅把生成写成最优控制不是本项目独有的新贡献。

Hepta 更有价值的研究点是把以下内容组成可执行且有实测收益的整体：跨模态联合 law、递归效用、实际资源时钟、输出反馈、内生偏好控制、神经参数更新和 cell 组织。要用对照实验分别验证每项贡献，避免把一个传统最优控制特例重新命名成全部框架。

公开主要来源：

1. R. C. Merton (1969), *Lifetime Portfolio Selection under Uncertainty: The Continuous-Time Case*, The Review of Economics and Statistics 51(3), 247–257. DOI: [10.2307/1926560](https://doi.org/10.2307/1926560).
2. D. Duffie and L. G. Epstein (1992), *Stochastic Differential Utility*, Econometrica 60(2), 353–394. [作者公开论文](https://www.darrellduffie.com/uploads/1/4/8/0/148007615/duffieepstein1992.pdf).
3. C. Zhou et al. (2025), *Transfusion: Predict the Next Token and Diffuse Images with One Multi-Modal Model*. [ICLR 正式论文集](https://proceedings.iclr.cc/paper_files/paper/2025/hash/12678c3948153f4bc391f51e2082bd6e-Abstract-Conference.html).
4. Z. Liu et al. (2025), *Value Gradient Guidance for Flow Matching Alignment*. [NeurIPS 正式论文集](https://proceedings.neurips.cc/paper_files/paper/2025/hash/10b7e27c8eb9571fbbd2ae6a9f8c3855-Abstract-Conference.html).
5. J. Xie et al. (2026), *Reconstruction Alignment Improves Unified Multimodal Models*. [ICLR 正式论文集](https://proceedings.iclr.cc/paper_files/paper/2026/hash/c34ddd05eb089991f06f3c5dc36836e0-Abstract-Conference.html).
6. B. Laurent and P. Massart (2000), *Adaptive estimation of a quadratic functional by model selection*, Annals of Statistics 28(5), 1302–1338. DOI: [10.1214/aos/1015957395](https://doi.org/10.1214/aos/1015957395).
7. W. Hoeffding (1963), *Probability Inequalities for Sums of Bounded Random Variables*, Journal of the American Statistical Association 58(301), 13–30. DOI: [10.1080/01621459.1963.10500830](https://doi.org/10.1080/01621459.1963.10500830). 用于后续独立有界样本的边界矩误差；本轮完整有限 law 不伪装成独立采样训练。
8. S. Ankirchner, P. Imkeller and G. dos Reis (2007), *Classical and Variational Differentiability of BSDEs with Quadratic Growth*, Electronic Journal of Probability 12, 1418–1453. DOI: [10.1214/EJP.v12-462](https://doi.org/10.1214/EJP.v12-462).

NDU 本身的具体定义另以仓库论文来源和固定原始 TeX 为准；本报告没有把 abstract 的存在当作全部定理的独立复核，也没有将本轮 Gaussian/entropic 特例扩大为所有 NDU。

## 11. GitHub 交付与当前工程门

| PR | 已发布工作 | 已完成的验证 |
|---|---|---|
| [#8627](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8627) | NDU 回归坐标与大偏移条件矩修复 | 包含在最终 173 项原生测试中，just fix 通过 |
| [#8628](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8628) | 有限联合控制与真实反馈 owner 集成 | 24 个独立完整策略枚举配置，原生测试通过 |
| [#8629](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8629) | 自动 CI 的 NDU caller policy 接线 | source guard、9 项 fan-in、11 项 readiness 检查通过 |
| [#8630](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8630) | 共同噪声/时钟、原 Colab 结果与控制证明 | 6 条件采样、58 项独立复核，适应控制与误差推导互审 |
| [#8631](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8631) | critic 边界两轮实际对照、连续区间证明、一般 NDU 敏感度 | 全部冻结 fit/trace/array 核对；全风险区间有理分析 |
| [#8632](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8632) | 原 control owner 的完整 feature 观测持久化 | 源码互审与 diff 检查通过，原生验证待完成，draft |
| [#8633](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8633) | 真实 worker/Cell adapter 和只读恢复 | 源码互审与实际三方合并通过，原生验证待完成，draft |
| [#8634](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8634) | 已提交 Cell 的原始 admission/feature 历史读取 | 3 个新流程与 2 个扩展用例，源码互审通过，原生待执行 |
| [#8635](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8635) | selected-action masked ridge 与 Q24 残差界 | 6 个确定性回归、数学与源码互审通过，原生待执行 |
| [#8637](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8637) | 完整 CellHead 参数字节与外部固定摘要加载 | 六个真实 evaluate/容量/编码用例，独立字节黄金值与源码互审，原生待执行 |
| [#8638](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8638) | 新 Decision 与当前 Memory/原 Cell 的真实关联 | 五个真实 owner 流程用例及签名域互审，原生待执行 |
| [#8639](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8639) | 签署终局 Outcome、精确 Replay scope 与 selected-action critic fit | 七个 owner/数值/payload 流程用例和双重源码审阅，原生待执行 |
| [#8640](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8640) | 完整参数 owner 发布、实际文件重开和当前来源评价 | 八项用例源码、双重审阅与 final-clock 修正，原生待执行 |
| [#8641](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8641) | 主线四文件驻留内存下限修复集成 | 两次独立三方逐字核对，原生待执行 |
| [#8642](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8642) | 单样本精确 ridge 与直接舍入误差界 | 3,669 个精确算术输入、六项新增原生测试源码、两次代码审阅，原生待执行 |
| [#8643](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8643) | 来源 observation 与终局冻结在最后 Ledger 读取后取实际时间 | 两文件小修、独立调用/摘要审阅，原生待执行 |
| [#8644](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8644) | 完整多 Decision、多 Memory 来源的 Cell cohort | 七项真实 owner 测试源码、两次独立审阅、旧摘要逐字兼容，原生待执行 |
| [#8645](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8645) | 全批终局标签、稳定样本身份与多行 masked critic fit | 七项真实 owner 用例源码、独立 N=2 解与两次审阅，原生待执行 |
| [#8646](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8646) | 多来源参数发布、真实文件冷加载与当前只读评价 | 八项真实 owner 用例源码、三方审阅及七个远端 blob 核对，原生待执行 |
| [#8647](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8647) | 真实 source Fleet 注册与双工作区冷重开 fixture | 上游两文件精确整合、独立审阅与远端 blob 核对，原生待执行 |
| [#8648](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8648) | 共享 checked affine 核的历史预测与原 live 语义兼容 | 四项新增用例、独立摘要核对和源码互审，原生待执行 |
| [#8650](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8650) | 完整来源分离的 prior/candidate 留出指标 | 七项新增用例源码、原 formatter/check 实际通过、14文件逐字回读，原生待执行 |
| [#8651](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8651) | 固定 L1 四包普通 GitHub Actions 原生门 | 首跑在工具探测失败；PATH 修正已发布，新固定源门已排队 |
| [#8652](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8652) | 实际 live 宿主时长及冷重开 Unknown | 六文件三方审阅、原 formatter/check 实际通过与远端回读，原生待执行 |

#8628 叠加在 #8627 上；#8629–#8631 以 main 为基线。#8632 以受控生成分支为基线，#8633–#8635 依次叠加，#8637 接在 #8635 后；#8638–#8648 再按表中顺序叠加，#8650 接在 #8648 后。当前表中共 24 个 PR：前五个非 draft，后十九个保留 draft 等待对应原生门。#8651 的 gate controller 和 #8652 的 duration 源码均独立以 L1 为父版本；它们不改动 M0/M1，也未把后者纳入固定 L1 的测试来源。尚未合入受保护 main。

固定 450722de 的实际最终状态已经推进：v8-canary run 50421615451、architecture convergence run 50421615481、blocking-ci run 50421615545 均 completed/success，blocking-ci 的四个 native shard 与最后 CI required job 155641105470 也全部 success。原始完整状态见 [450722 最终 CI 回读](workflow_required_success_450722_20261219.json)。该结果只属于这个早期集成来源。另一个固定候选 L1 的 run 50448386938，在 2026-12-19 06:15:51 UTC 的读取中，scope 和 blob policy 两项 queued，codespell 已 in_progress，没有原生执行记录；不能把它当成四包门完成，也不能由前一来源通过推断后续 Cell 源码通过。GitHub mergeable 字段会暂态变化，单次 false 不作为实际冲突证据。

F32WordCell adapter 的实际 A 验证绑定 ad3fbbbf 与原 just fmt 补丁 caef828234975abe0623803f8cb4579648a59b780782bcd6ae46a16f3a7f90d0。首次三包测试为 563 passed、1 failed、1 skipped，15 项新增 core/host 用例通过，唯一失败是既有 fixture 找不到同源码 CLI。随后 CLI 构建曾因私有 proc-macro2 源目录消失而退出 101；原 rustc 1.96.0 本体存在，未据此更换编译器。相应 93 件与 116 件负结果分别保留。

正常恢复依赖后，同源码 CLI 构建实际 exit 0，包含恢复耗时 5400.760473 秒，610,677,800 字节，可执行文件 SHA256 为 7746cd718d1d18100dce59d0440516fece04bb5e8be0aa9671be76ac4070754d。绑定该实际 CLI 后，三包测试再次执行：564 tests run、563 passed、1 failed、1 skipped，exit 100；唯一失败已变为 macOS Unix socket 的“path must be shorter than SUN_LEN”。测试命令含准备耗时 583.436989 秒，nextest 本体 49.239 秒。fix 未启动，不能把 CLI 成功或新增用例成功当成整包门成功。这次完整归档 139 件文件、654,904 字节 ZIP（SHA256 b51955a4a7fa01205f1dacf52c68153980f1636d169f97069e68bc082bfa26ac）已由根逐项核对。

短 TMPDIR 后续尝试在开始任何测试前发现同一私有 target 已不存在，tests_started=false；checkout 与依赖缓存仍在，不能描述为整个工作目录消失。该次 8 件原件、24,673 字节 ZIP（SHA256 add714d789851d25ade9145a2e0b0543d4945bdb6b4fdb3c045fc8fb01df81dc）也已核对。源码、原驱动和 launcher 的只读检查没有找到能解释 target 消失的清理路径，原因仍未知。目前没有 A 原生任务在运行，未再次盲目重建 CLI。

固定四包测试来源仍是 L1 956a8b50，继承完整来源、终局多行拟合、参数发布/冷加载、精确单样本求解与最后读取时钟，并补齐双 owner Fleet fixture。[#8651](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8651) 的首个 controller 为 bb6d8bea；其 [run 50454115020](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/50454115020) 已在 2026-12-19 06:50:38 UTC 以 failure 完成。实际安装器已把 just 放入任务的 CARGO_HOME/bin，但该目录没有进入后续 PATH，driver 的版本探测抛出 FileNotFoundError。fmt、metadata、CLI、test、fix 五阶段全部 not_dispatched，源码和 Cargo.lock 未变；这次没有任何原生测试执行。完整 8 件原件的 9,775 字节 ZIP、132,324 字节原 job log、最终 job 状态与逐项核对结果均保留，详见[失败根审阅](L1_NATIVE_FIRST_FAILURE_ROOT_REVIEW.json)及[原始归档](runtime_evidence/L1_NATIVE_FIRST_FAILURE_50454115020.zip)。

已发布两行修正 a28c3e38e5f2044713af36f941fe043825ffe8a8，在初始化中把同一 task_cargo/bin 追加到 GITHUB_PATH；源码、driver、工具版本、测试和限制均保持原值。逆删这两行逐字恢复原 workflow；YAML、全部十个 shell 片段、独立 peer 与远端文件/单父/tree 核对完成。新 push 自动触发 [run 50457442651](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/50457442651)，发布时为 queued，尚无编译或测试结论。详见[修正发布回执](L1_NATIVE_PATH_FIX_PUBLICATION_RECEIPT.json)和[独立 peer](l1_native_cargo_path_fix_peer.json)。

该 workflow 单独完整检出固定 L1，并保留原 source/tree/lock 身份、同源 CLI 构建及 artifact owner 核验、四个明确 package 的原 just test/just fix、原 nextest profile 和执行限制。格式检查失败会留下非通过结果；若源码仍未改变，则继续收取诊断，任何源码变化、缺失 JUnit 或异常中断均不能变成通过。短 task-owned TMPDIR 在执行前建立，完整阶段记录与原 stdout/stderr、lock、patch、JUnit 保留。两文件共 436 行，YAML/Python/shell 语法检查及三方源码审阅完成；来源与原件见 [门发布回执](FIXED_L1_NATIVE_GATE_PUBLICATION_RECEIPT.json) 和 [根审阅](fixed_l1_native_gate_root_review_20261219.json)。A 与 L1 分别记录，M0、M1 和后续 duration 各自的固定源门仍需要完成。

计算提供方按实际安装核查。普通 hepta-runtime Colab 已承担本轮科学实验；其只读环境盘点实际完成并释放资源，所查实例没有 rustc/cargo/just/nextest/rustfmt/clippy，也没有列出的 Rustup/Cargo 缓存。ROG 上实际 hepta-compute 入口固定到 v13 release，四个安装文件与 runtime-files manifest 已核；其中 Colab 源码限制 262,144 字节、任务 wall 上限 600 秒，且不支持 private_input_manifest/显式网络/input refs。没有为 Rust 编译更改这些限制，也没有把 GitHub main 当作已安装版本。详见 [实际安装契约](runtime_evidence/NATIVE_L1_COLAB_INSTALLED_CONTRACT_READBACK.json)。

原 Mac supervisor 的确切 request 未启用 engine_scratch_protocol，相关清理路径只针对 Linux 原 job 的 engine-scratch；该路径不能解释此 Mac 任务 target 丢失，原因仍未知。Kaggle 的早先三项检查返回 HTTP_ERROR，后续只读 evaluate 管理记录仍未取得确定的原历史结果；没有据此派发科学或原生任务。当前 Rust 执行路径需在符合原工具和测试约束的环境中完成，不把 provider 可用等同于完整四包可运行。

本轮 workspace 执行器曾离线，M1 沿已保存的完整源码读取记录和 Git 原始 blob 完成逐字核对与发布。执行器恢复后，两份数学原稿、source/root reviews、旧数值 reader 的失败与成功结果及原发布回执均已按先前 SHA 原样读取，没有从摘要重造。上一固定 9c 报告与完整证据包已实际替换 Library 原文件为第 5 / 第 4 版，原 IDs 不变，保存后的文件属性和 SHA 已核对。当前增量在独立目录组装，按明确文件清单与新的 Git 身份核验，再更新同一 Library 文件；上传完成只按实际回执记录。

## 12. 后续原生终局读取与整数系数增量

本节增量在固定6b06a04b报告之后形成；前文各工程门与自然试验继续按其原固定时点理解。自然E64与后继训练的新原件正在独立验收，随后更新完整进度。

### 12.1 当前真实终局读取已发布和格式化

新增接口直接读取真实Ledger、Memory和run owner：完整当前frontier必须已被witness确认，精确record/episode的Outcome仍在活动集合，原Decision、Outcome和relation三份签名各自仍有效，来源版本、单位、成熟时刻和独立角色保持原规则。所有I/O完成后才取实际最终时钟。历史ACK始终保留其历史含义；返回对象私有构造、不可反序列化、DENY_ALL并带检查时刻，读取不追加、不修复witness。

语义实现8dd48951以f24a18f8为父，12文件599+/1−；三方已审，七个已有文件的逆向差分逐字还原父版。九项真实owner回归定义涵盖更正/冷重开、Outcome或Decision撤销、未确认尾段、缺失效用、Memory变化、三个单独过期签名及入队边界，尚未编译执行。

原formatter作业1a28d2ce55c-774e-7af6实际完成just fmt和just fmt --check，均exit0。47件原件、12份前后像与完整patch应用结果独立核验；八份确切格式化后像已推20b8dbcb8daf7a9dcbc134212bfde3085855e1eb，[PR #8653](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8653)。当前总差分1088+/74−包含机械排版，不扩大原语义验证声明。依据为[源审阅](native_current_terminal_stage1_source_review.json)、[独立peer](native_current_terminal_stage1_code_peer.json)、[根审阅](native_current_terminal_stage1_root_source_review.json)和[格式化发布回执](NATIVE_CURRENT_TERMINAL_FORMATTER_PUBLICATION_RECEIPT.json)。下次固定原生门必须包含learning-ledger；同次执行的时长/耐久捕获组合正在另行实现。

### 12.2 有界整数系数核与完整数值原件

已实现纯整数参考核：
\[
t=n/10^9,\quad D=e^{-\delta t},\quad H=\int_0^t e^{-\delta s}\,ds,\quad B=cH.
\]
输入为整数纳秒及精确Q32参数，声明域\(0\le t\le600,\ 0\le\delta\le8,\ |c|\le8\)，超域返回错误。最少缩放\(k\le14\)使\(\delta t/2^k\le1/2\)，有向Q56奇偶Taylor区间随后按\(D'=D^2,\ H'=H(1+D)\)倍增。每轮使用同一旧D/H；有符号floor/ceil和最近偶数Q32输出均明确。完整声明域的中间值严格小于\(2^{123}\)，可移植为checked i128。

独立200位Decimal reader实际完成1,120输入、224时间/率组合、4,480单步目标误差检查、12项非法输入及六项有符号ties-even，全部通过。最大122bit和观测区间宽度只描述这些输入；全域字宽结论来自单独证明。0.226382秒仅是本地数学检查耗时，未读取实际设备时钟、执行训练或HIA。

若continuation本身为精确Q32且绝对值不超过M，单步未投影误差至多
\[
\epsilon_B+M\epsilon_D+2^{-33};
\]
若continuation另有近似误差，还需加实际非负\(\widehat D\epsilon_{\rm cont}\)。B可到±4800，因此真实adapter仍须遵守旧递归instant/terminal/bounds；没有放宽原±8标签域。HIA当前u64接口也不能直接承载128位中间乘积。

[源码](affine_integer_reference/affine_q56_reference.py)、[独立reader](affine_integer_reference/verify_affine_q56_reference.py)、[完整推导](affine_integer_reference/AFFINE_Q56_INTEGER_BOUNDS_ZH.md)、[独立peer](affine_q56_integer_independent_peer.json)与[原始数值包](runtime_evidence/AFFINE_Q56_ORIGINAL_NUMERIC_RUN.zip)一同保留。包内全部1,120向量及执行时原稿不改；后来仅澄清continuation条件和严格字宽表述，[三行说明与差量](affine_integer_reference/AFFINE_Q56_PROOF_CLARIFICATION.json)明确代码与数值未重跑。Rust移植正在按现有fixed/recursive原接口独立实施。

### 12.3 PyAV修正和原E64版本分开核验

旧canonical assembly_v2的一行side_data修正及manifest已推[PR #8654](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8654)，提交27025a1e，以完整切片保留次序及重复类型；三文件、逆向差分和远端原字核验通过。它与独立v11实际使用.values()的来源不同，不能借v11成功宣称该切片源已执行。

本任务一次单媒体诊断曾launch_unknown，现已正常retire_unobserved且禁止未来启动；历史是否执行仍未知，没有全机quiescence或效果回滚结论，也没有重放请求。详见[发布回执](PYAV19_SOURCE_REPAIR_PUBLICATION_RECEIPT.json)、[原源与未知派发归档](runtime_evidence/NATURAL16_PYAV19_SOURCE_AND_UNKNOWN_DISPATCH_V2.zip)及[正常退役原件](NATURAL16_PYAV19_RETIRE_UNOBSERVED.original.json)。

研究3f02的原E result和接收契约已由根全文核验：64forward、16packets、294项清单加result共295件/2,767,770字节，accepted=false为该编码阶段契约的设计值，训练/自然质量/组合收益字段均false。[根原件检查](UPSTREAM_E64_ORIGINAL_RESULT_ROOT_REVIEW.json)只证明此次列明的结构检查。后续d583已公开全部bank及训练后继记录，本任务继续按新原件更新，绝不把旧P4失败当成所有后来P/E的状态。
