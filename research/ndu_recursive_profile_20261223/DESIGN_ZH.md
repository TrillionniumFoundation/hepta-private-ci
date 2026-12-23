# 从终端 CE 到递归 NDU：风险时钟、状态与线性目标的准入

**现有自然输出 portfolio 的严格接受门和 occupation LP，验证的是风险参数 1、无中间奖励、终端一次结算的 entropic CE。它们没有验证一般 recursive NDU。** 下一步应先固定递归偏好合同，再决定能否复用终端指数矩 LP；不能仅把函数改名为 NDU。

本文及同目录源码是独立的前瞻接口候选。不更改已冻结的生成器、32 步监督轨迹、两步 joint 提案、a16 原件准入或已发布求解器；没有读取新的自然目标/结果，没有执行本候选、CE 后端或新训练。不主张新数学定理。

## 1. 查重后的具体增量

旧 c114 的 [递归审阅 §4–6](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c11481263abbf48c01b4b5ae5c928df5b2810f0b/research/ndu_completion_20261219/continuation_theory/RECURSIVE_PORTFOLIO_REVIEW_20261220_ZH.md) 已给出隐式 CE-feedback、导数分母和固定初始风险下的折扣风险时钟。现有 [生成器梯度](../ndu_continuation_20261223/NDU_GENERATOR_GRADIENT_ZH.md)、[quality §7](../ndu_natural_phase_20261223/QUALITY_FEASIBILITY_AND_TRAINING_ZH.md) 及 [solver DESIGN §9](../ndu_natural_portfolio_solver_20261223/DESIGN_ZH.md) 已明确一般递归与终端指数 LP 的区别。

本候选只补四个可检查的接线点：

1. 将隐式仿射 continuation driver 整理为显式参数 profile，逐边检查有效风险时钟。
2. 给出仍在正 count16 格式内的精确非仿射反例，阻止把普通物理 occupancy 当作任意递归效用的线性目标。
3. 区分时钟兼容、累计奖励增广、当前 eta1 数值域与原件准入；不能由一个 passed 字段替代。
4. 提供不可变类型/分类器、仿射区间映射与前瞻手算资格源码；另给有理公共表到有限整数 ABI 的精确准入，不启动采样。

原始 NDU 的外部条件、可控制偏好状态及仿射期望 driver，见 [NDU_SEMANTIC_BRIDGE](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c11481263abbf48c01b4b5ae5c928df5b2810f0b/research/ndu_completion_20261219/continuation_theory/NDU_SEMANTIC_BRIDGE_ZH.md)。偏好状态演化、参数更新和效用 continuation 是不同对象。

## 2. 状态、物理过程与偏好递归

固定生成参数 \(\theta\)，令 \(S_t\) 包含完整公开历史、已序列化输出缓存、合法动作及剩余物理预算、需要的 Hepta 膜/适应状态、公开偏好状态和时钟。若条件核还依赖隐藏来源，则另保留由公开历史决定的后验信息状态。目标标签、隐藏 context/sign 不得成为 actor 特征。

动作核必须联合保留奖励与后继：
\[
K_\theta(e\mid S_t,a),\quad(r_e,S_{t+1,e},\beta_e,\mathrm{cost}_e).
\tag{1}
\]
不可分别平均奖励和后继，也不可将枚举质量当 iid 样本。物理 budget 与效用费不同；原 terminal reward 已含完整费用，新增 running fee 会改变目标，不能重复扣费。

Hepta 的内生生成位置可以写成
\[
z_0=E_\theta(x_{\rm text},x_{\rm audio},x_{\rm image},x_{\rm video}),\quad
(z_{t+1},o_{t+1})=\Phi_\theta(z_t,o_{\le t},a_t,\xi_t,\Delta t).
\tag{2}
\]
\(z\) 是内部生成状态，不是已证明等价的金融财富。当前已实现初态 phase 映射及真实离散 VJP，后续 natural advance 仍沿原 MLP；不能说持续反馈 phase 或 first-passage/reset 已执行。式(2)的持续版本必须逐步保留实际 forward trace，并让 continuation cotangent 穿过全部已执行步骤。

定义
\[
C_{\kappa,p}(x)=-\kappa^{-1}\log\sum_i p_i e^{-\kappa x_i},
\quad C_{0,p}(x)=\sum_i p_i x_i.
\tag{3}
\]
全局效用先混合固定 cohort 根分布，再应用声明的根聚合器。平均逐 context CE 是另一目标；下文根聚合风险记为 \(\lambda_0\)。

## 3. 可实现的 Markov recursive aggregator

在公共节点 \(s\)，固定动作策略与条件联合权重 \(p_e=\pi(a\mid s)K(e\mid s,a)\)，取
\[
X_e=r_e+\beta_eV(s'_e),\qquad
Y=C_{\kappa_s,p}(X)+h_sg(s,Y).
\tag{4}
\]
终端 continuation 为零。旧理论已证明：若 \(g(s,\cdot)\) 全局 Lipschitz 且 \(h_sL_g<1\)，式(4)在实数上有唯一固定点、对各 \(X_e\) 单调；光滑点导数分母为 \(1-h_sg_y>0\)。有界有限图、全部分支终止时，可以反向计算固定策略值。一般非线性 \(g\) 的数值根/误差需另行资格，不能借旧 eta1 terminal 区间名称。

先考虑可直接接线的仿射 driver \(g(s,Y)=f_s-\delta_sY\)，其中 \(h_s>0,\delta_s\ge0\)：
\[
V_s=c_s+\gamma_sC_{\kappa_s,p}(r_e+\beta_eV_{s'_e}),\quad
\gamma_s=\frac1{1+h_s\delta_s}>0,\quad c_s=\gamma_sh_sf_s.
\tag{5}
\]
闭式不要求 \(h_s\delta_s<1\)。分类器还允许一般正 \(\gamma_s\)，但不声称无限时域收缩。

式(4)–(5)是声明的离散递归。称其为连续 Duffie–Epstein/BSDE 的近似，还需要时间离散、一致性、稳定性、收敛、jump/reset 边界及实际动力学的证据。原 \(\kappa=0\) 仿射 NDU 与加入 \(\kappa>0\) 的风险扩展也须分别命名。

逐节点单调性允许 continuation 改善向前传播，因此采用这个合同的动态程序可以时间一致。**时变风险不自动导致时间不一致；它首先改变目标是否等于原固定终端 CE。** 中途改 profile、丢弃已承诺的全局约束预算，才是在重规划另一问题。

## 4. 有效风险时钟与精确线性化条件

假设所有相关节点 \(\kappa_s>0\)。定义
\[
\lambda_s=\kappa_s/\gamma_s,\quad
\bar r_e=c_s+\gamma_sr_e,\quad
\bar\beta_e=\gamma_s\beta_e,\quad M_s=e^{-\lambda_sV_s}.
\]
直接代入式(5)：
\[
M_s=e^{-\lambda_sc_s}\sum_e p_e e^{-\kappa_sr_e}
M_{s'_e}^{\,\kappa_s\beta_e/\lambda_{s'_e}}.
\tag{6}
\]
终端项没有后继幂。

**命题 1。** 若每个根 \(\lambda_s=\lambda_0\)，每条正质量非终端边满足
\[
\lambda_{s'}=\kappa_s\beta_e=\lambda_s\bar\beta_e,
\tag{7}
\]
则后继幂全为1。令 \(D_s=\lambda_s/\lambda_0\)，根 \(D=1\)，逐边 \(D_{s'}=D_s\bar\beta_e\)，有限展开得
\[
M_{\rm root}=E_\pi\exp\left[-\lambda_0
 \sum_{\text{已执行边 }e}D_{s(e)}\bar r_e\right].
\tag{8}
\]
证明只用指数恒等式与有限树展开。若另有 terminal \(G\)，可作为最后一条奖励边，或显式加 \(D_TG\)，不得重复支付。

对可变正数 \(m\)，\(m^\alpha\) 在整个正半轴上仿射仅当 \(\alpha=0\) 或1。本最小 profile 要求非终端 \(\beta>0\)，故只有1。式(7)是**该指数变换**逐边消除非线性幂的条件；不排除其他特殊变换或退化模型。

同一公共节点若由不同历史带来不一致的 \(D\)，不能任意赋一个时钟。若时钟由已观察动作/时间决定，可加入公开状态并拆分；若区别来自不可见来源，不能将私有标签包装成 actor 特征。完整公开历史通常已区分前者；只按相同 latent 并组会丢信息。

\(\gamma=1\) 时，式(7)就是旧风险时钟 \(\kappa_{s'}=\kappa_s\beta_e\)。固定 \(\kappa\) 而 \(\beta\ne1\) 一般不满足；固定 \(\kappa,\beta=1\) 但多层 \(\gamma\ne1\) 也一般不满足。仿射 continuation driver 不自动保留固定风险 terminal CE。

## 5. 时钟兼容后仍需区分物理 LP

| 情形 | 可用目标与未闭合条件 |
|---|---|
| 每条非终端 \(\bar r_e=0\) | 同一物理图可用终端系数 \(e^{-\lambda_0D_s\bar r_e}\) 的 occupancy LP；需新数值域准入。 |
| 中间奖励公开且可累计 | 扩展为完整公开历史/累计折扣回报，终端系数依赖累计值；再证明流守恒等价。 |
| 奖励隐藏，或公开图合并了不同累计值 | 普通后验可能不足；需要合适的风险加权未归一化信息状态，不能暴露隐藏奖励给 actor。 |
| 全部 \(\kappa=0\) 的仿射递归 | 期望折扣累计奖励可以导出另一个线性目标；不是 eta1 指数目标。 |
| 时钟不兼容或非线性 driver | 保留原递归 Bellman/隐式算子；当前固定 terminal 指数 LP 没有等价证明。 |

即使式(8)成立，已资格 exp/log 核仍有固定范围：eta1、平移1、净奖励 \([-1,1]\)。新指数参数超域时不能静默复用。混合零/正风险的变换，本最小模块明确返回不支持。

全局失败率与模态均值必须用**物理**终端质量核对，风险倾斜权重不是失败概率。动态执行这些约束应保留根时刻承诺表，或增广条件剩余风险/质量预算及可行分配；连续约束预算不是原有限 count16 表的自动等价版本。

当前数值 profile 的特殊交集：全部 \(\kappa=\gamma=1,c=0\)，非终端 reward=0、discount=1，终端 continuation=0，原净奖励范围及五动作顺序保持。分类器只确认代数条件，没有执行 archive/checkpoint/来源门，没有把新对象冒充旧 a16 类型的完整 PASS。

## 6. 正 count16 格式内的精确非仿射反例

初始公开根分布以各 \(1/2\) 选中左/右决策节点，全局根聚合风险为 \(\lambda_0=2\)。这个最外层是给定 cohort 分布的评价，不是需要执行 STOP 的动作节点。左右两个真正的决策节点均有完整五动作正 count16 格式，所有动作都终止；右节点恒得0。左节点第一个动作回报 \(\log2\)，其余四动作回报0，包括 STOP；两个节点取 \(\kappa_1=1,\gamma=1,c=0\)。记左第一个动作概率为 \(p\)。则
\[
V_L(p)=-\log(1-p/2),\qquad
M_0(p)=e^{-2V_0(p)}
=\tfrac12(1-p/2)^2+\tfrac12=1-p/2+p^2/8.
\tag{9}
\]
计数 \((k,13-k,1,1,1)\)，\(k=1,2,3\)，均合法。精确值为
\[
\begin{array}{c|ccc}
p&1/16&2/16&3/16\\\hline
M_0(p)&1985/2048&1924/2048&1865/2048
\end{array}
\]
并且
\[
\frac{M_0(1/16)+M_0(3/16)}2-M_0(2/16)=1/2048.
\tag{10}
\]
中间策略的完整物理终端 occupancy 恰是两端平均，因此不存在在该终端 occupancy 上的固定线性系数，能对这三种策略同时给出式(9)的指数矩。这是目标非等价的精确证据。

同一物理终端回报的普通固定风险2 CE，其矩是 \(1-3p/8\)；在中点为 \(61/64\)，不同于递归矩 \(481/512\)。本例两者仍可能选相同的无约束最佳动作，故不能从数值目标不等价推断每个实际策略都会反转。该例保留计数支持格式，不冒称原自然媒体/费用模型的实测。

信息何时揭示也会影响递归值：终端边际 law 都是一半0、一半 \(\log2\)。若中间公开信号已完全揭示回报，根矩为 \(5/8\)；若两个中间节点都仍保留这一半对半风险，子 CE 后根矩为 \(9/16\)。两棵**条件信息树**不同，不能只把相同 terminal 边际 law 当作一般递归目标的充分输入。这一例说明信息结构；证明固定 occupancy 非线性的是式(10)。

## 7. LP 不能平移，不等于 Bellman 不能求解

对式(5)，若 future values 已固定且没有跨状态耦合约束，最大化 \(V_s\) 等价于最小化
\[
\sum_a\pi_a(s)Q_a,\quad
Q_a=\sum_eK(e\mid s,a)e^{-\kappa_s(r_e+\beta_eV_{s'})}.
\]
保留五动作 floor 时，一动作取12、其余取1的 count16 极点仍能达到这个线性单步最小值。有限反向归纳仍可求自由公共表的最优值，即使全局 terminal LP 不适用。它不等于共享 neural 参数的最优；全局 chance/模态约束也会破坏这个逐状态独立优化。

一般非线性 \(g\) 若对 CE 输入的隐式解严格单调、且同一节点对所有动作使用同一 driver，局部动作排序同样可承接。若 driver 本身含动作、策略或不同合法支持，须重新推导。原路径 log-policy 正则的位置已有 [独立证明](../ndu_continuation_20261223/NDU_POLICY_REGULARIZATION_ZH.md)，不能直接把普通 softmax 拼到任意 NDU。

## 8. 联合训练接线与信用分配

记 \(Q=C_{\kappa,p}(X)\)，\(w_e=p_e e^{-\kappa X_e}/\sum_jp_je^{-\kappa X_j}\)。在固定支持、正概率和可微条件下，
\[
dV=dc+Q\,d\gamma+\gamma\left[
 \sum_e w_e\,dX_e-\kappa^{-1}\sum_e w_e\,d\log p_e
 +\frac{E_wX-Q}{\kappa}\,d\kappa\right],
\quad
dX_e=dr_e+\beta_e\,dV_{s'}+V_{s'}d\beta_e.
\tag{11}
\]
例如 child continuation cotangent 是 \(\gamma_sw_e\beta_e\)，不是普通物理访问质量。固定归一化 logits 的导数为
\[
\frac{\partial Q}{\partial z_e}=\frac{p_e-w_e}{\kappa}.
\]
风险中性极限分别为 \(p_e(X_e-E_pX)\) 和
\(\partial_\kappa Q|_{\kappa=0}=-\mathrm{Var}_p(X)/2\)。数值实现应使用适当的 log-sum-exp/expm1 或明确区间核，不能用两个近等量相减来宣称稳定。

这些是已有生成器梯度接口的 profile 特化：连续状态 cotangent 接实际 Hepta VJP，离散 token/动作概率接真实 score，直接偏好参数接 \(dc,d\gamma,d\kappa\)。固定输出/概率支持、导数交换条件和相同随机变量不重复计数继续适用。对式(4)的一般 \(g\)，再使用旧的隐式分母与 \(g\,dh+h\,d_\theta g|_Y\)，不能省略。

当前实际 argmax、EOS、字节量化和正整数政策在固定字的平台内使实际有限 law 局部常数。soft surrogate 的下降不证明式(11)是实际序列化目标梯度。未提交有限候选及 actual-output 严格门仍有用途，但其已证明的是所冻结 terminal CE 的接受性质；要改递归 profile，必须重建相应实际评价与接受区间。

建议后续按以下分离接口接线：

~~~python
physical_step(model_snapshot, public_state, action, physical_budget, random_source)
preference_step(preference_profile, public_state, observation, elapsed_time)
recursive_backup(profile, joint_atoms, child_value_enclosures, numerical_backend)
generator_pullback(actual_forward_trace, state_cotangent, event_score_terms)
~~~

生成/actor 侧无 target 参数；质量目标只进入离线评价/训练。改 \(\theta\) 会改变输出、核、公共并组及可行性，必须逐 checkpoint 重建，不能把一次固定图最优当联合 NN 全局最优。当前模块不实现新的连续 phase advance、神经 critic、随机 decoder、reset 或 RL 训练。

## 9. 有理连续公共表到有限整数 ABI

设一个有限公共表每行五概率为有理数、\(\pi_a\ge1/16\)，令
\[
M=\operatorname{lcm}\left(16,\{\mathrm{denominator}(\pi_{ha})\}_{h,a}\right).
\tag{12}
\]
如果 \(M\le2^{32}-16\)，则 \(n_{ha}=M\pi_{ha}\) 是整数，
\(\sum_an_{ha}=M\)、\(16n_{ha}\ge M\)。因此符合已声明的五计数 uint32 ABI 数值前提。给定真正均匀的整数 rank \(\{0,\ldots,M-1\}\)，精确阈值分区的各动作质量就是 \(\pi_{ha}\)；选择函数本身不证明随机源均匀。

本轮预定全局耦合手算表的共同 \(M=48\)：
\[
n_A=(29,3,3,3,10),\qquad n_B=(3,3,3,3,36).
\]
均匀两个根的第一动作质量为 \((29+3)/(2\cdot48)=1/3\)。M16 的相同公共表格式做不到这一聚合边界；M48 精确保留该表的全部核路径概率，因而保留其原失败/模态约束，不需重新舍入。这里不是把 M16 无解改写成原神经 actor 已实现 M48。

LCM 可能超出 ABI。新函数只检查**共同分母方案**：超界即拒绝，不取近似、不改变约束阈值；这不排除另行设计逐状态不同分母。某个单行必要分母本身超过 ABI 时，当前单次计数格式确实不能无损表示。边界机会约束不能由普通四舍五入自动保留。

此处不改 HIA 源、ABI、已冻结 workload 或资格样本，也不运行 HIA。实际编译/机器/来源、公共 actor 寻址及随机 rank 准入仍由原独立门处理；数学有理表、共享 neural 可实现性、机器执行是三层证据。

## 10. 本候选的可调用合同与前瞻资格

同目录 recursive_profile.py 不导入任何旧 solver、神经库或原件 reader。所有概率/参数是不可变 Fraction；节点、边、菜单、根表的实际 tuple/类型、正质量归一化、合法动作、严格降 rank、物理 budget、未知后继与完整可达覆盖均检查。这里只有限 horizon；非终端零 discount 虽可在数学上忽略效用后继，物理分支仍影响约束，因此最小实现明确拒绝该情况。

| API | 返回与边界 |
|---|---|
| validate(Profile) | 结构合同；law SHA 仅检查字形，不代替外部原件来源准入。 |
| implicit_affine(h,delta,f,kappa) | 精确 \(\gamma,c\)，不执行 CE 或一般隐式根。 |
| classify(Profile) | 时钟冲突、逐边幂、是否需要累计奖励增广、是否在当前 terminal 数值子域；不是优化器。 |
| affine_interval(Node,(lo,hi)) | 对外部已有效 CE enclosure 作正仿射映射；不验证后端 CE 本身。 |
| exact_integer_table(Profile,rows) | 完整五动作公共表的共同 M 无损整数候选；不编译/执行 HIA，不舍入。 |

\(c,\gamma,\kappa,\beta\) 必须由公共历史/公开偏好及固定模型合同确定；私有奖励保留在联合原子中。分类器本身不能证明调用者提供的符号键确实来自公开观测，因此 Plan 始终标记 original_artifact_admission_performed=false、recursive_utility_evaluated=false。新 Profile/Plan 与旧 a16 类型不同，禁止 monkeypatch 为旧完整 PASS。

qualify_recursive_profile.py 的前瞻协议固定 **11 组、11 个预定拒绝观察**：

1. 当前 eta1 terminal 代数子域。
2. 固定初始风险的 discount clock。
3. 常风险加 discount 的不兼容幂。
4. 仿射外层的有效风险 \(\kappa/\gamma\)。
5. 非零 running cash 必须增广。
6. 公开时钟合并冲突和显式拆分。
7. 风险中性与混合零/正风险的不同返回。
8. 隐式仿射 driver 和区间线性映射的手算。
9. 式(9)–(10)非仿射反例及信息揭示差异。
10. 共同 M48 无损表与一次 ABI 超界拒绝。
11. 十个可变容器/类型/非法动作/概率/预算/后继拒绝。

这里正风险非仿射例使用符号奖励 \(0,\log2\) 的**精确指数矩恒等式**；结构 profile fixtures 的零奖励只用于检查 clock，不宣称数值 CE 后端已经运行。隐式非线性根、梯度 FD、完整 recursive Bellman、公开状态来源和实际模型均不在这次资格范围内。

提交时只进行源字节、AST 与 readback 检查，运行次数为零。后续如果执行，须由独立外控绑定已公开 manifest/commit、保留首次 stdout/stderr/真实退出和所有 case/失败前缀；一个 QUALIFICATION.json 的成功字段不是完整执行门。资格 source 自身已设计 create-only 输出、源码前后核对与失败记录，但不声称拥有完整归档/进程保全外控。

该最小步骤能阻止当前 CE 工具被误接成一般 NDU，提供可实现的偏好参数合同和精确表部署接口。要关闭用户完整目标，仍需真实的持续 Hepta forward process、合法观察下的递归 critic/actor、全局约束提交门及跨模态语义/泛化证据；本候选没有以新的小合成通过替代这些证据。

## 可核的既有来源身份

以下读取均为仓库源码/数学文，不读取自然结果。当前文档所引旧理论并非本候选的新贡献。

| 文件与固定 ref | Git blob SHA |
|---|---|
| c11481263abbf48c01b4b5ae5c928df5b2810f0b / continuation_theory/RECURSIVE_PORTFOLIO_REVIEW_20261220_ZH.md | 2e306bc33051edd25d96ee89f4f703f878aef465 |
| 同 ref / continuation_theory/NDU_SEMANTIC_BRIDGE_ZH.md | 078856ceaf131ec9d563118dceaa37c098524ab1 |
| 40176c4a265a48374c1c59acd15684d1ace57e34 / ndu_continuation_20261223/NDU_GENERATOR_GRADIENT_ZH.md | a5c7ff409758441fc8f27a62b23e647dcfe22974 |
| 同 ref / ndu_natural_phase_20261223/QUALITY_FEASIBILITY_AND_TRAINING_ZH.md | 2c678f4a563c528911152f17b6e79a238757deb0 |
| 同 ref / ndu_natural_portfolio_solver_20261223/DESIGN_ZH.md | 50207ffe93f1571a07392ec5cf381a48a6e79893 |

所有上表路径均在 research 下；前两项位于 ndu_completion_20261219。既有理论的出处应按这些原文件及其 primary 文献引用继续追溯，不把本接口整理称作新的金融控制理论或 BP-free 训练法。

HIA 数值前提另直接核对了第三版 five-action sampler 的既有 PROTOCOL.json（4463 bytes，SHA256 b6299b69fdd74c1b7c7816b8e0df2ecd3ed4e0b63ee54befafd54152cbb847fb）和 DERIVATION_ZH.md（2723 bytes，SHA256 5fcaeece210dab065b58ceafa56e7efe8b580a899526eb46fc2bfbdb671c286e）。此引用仅绑定六个 uint32 输入、质量/整除/floor/rank 条件；不以源级推导代替其独立机器原件门。
