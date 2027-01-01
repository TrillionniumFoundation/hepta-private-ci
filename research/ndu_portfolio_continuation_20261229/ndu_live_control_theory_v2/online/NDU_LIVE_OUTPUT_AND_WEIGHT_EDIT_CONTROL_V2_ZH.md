# 全局 NDU 的在线组合控制与权重编辑训练 V2

状态：研究推导与接口稿，待独立复核；没有新的科学执行。本文不改变已封存的实验结论、owner 状态或运行预算。

## 1. 三个不同的控制量

encoder → forward 初值 → 全局 NDU → 动态最优输出组合可以定义成受控生成过程，但需要区分：

- 生成资源分配：推进哪个 Hepta cell、执行什么动作、使用多少预算、何时停止。
- 输出组合：同一任务下选候选，或在具有明确混合语义的同一模态 decoder 中组合候选。
- 参数编辑：在允许的编辑集合内选择权重变更，支付编辑、验证和可能回滚的实际费用。

像素、声音采样、文本 token 和视频帧不能直接视为可相加的同一种资产。跨模态组合的共同量应是任务效用、资源和条件风险。现有 image/speech renderer 只解决同模态数值混合，不自动定义四模态共同效用。

初值可写为
\[
s_0=E_\theta(x,\mathrm{task},\mathrm{available\ modalities},
\mathrm{initial\ owner\ state}).
\]
状态还需要 latent、cell 隐状态、已返回观测、部分输出、剩余资源、时钟、owner frontier 和参数版本。如果这些量不足以决定条件转移，就需要历史或 belief 状态；encoder 本身不证明 Markov 充分性。推理动作必须对真实可见信息可测；训练 target、未来质量和未返回工具结果不属于当前推理观测。

## 2. Cell 动力学、reset 和交付

一个候选连续模型为受控扩散
\[
dS_t=b_\theta(S_t,a_t)dt+\sigma_\theta(S_t,a_t)dW_t,
\]
并在 cell 事件时 reset 到 \(R_\theta(S_{t-},a_t,\xi_t)\)。对有限强度跳跃，生成元增加
\[
\int[V(t,R_\theta(s,a,\xi))-V(t,s)]\nu_\theta(d\xi\mid s,a).
\]
补偿小跳跃的表示还需要相应梯度补偿项。物理时间、模型时间和收费时间应分别定义。离散 runtime 宜先实现有限事件条件转移，再检验其连续近似。reset 的频率、资源和信息条件也进入转移；连续模型须显式采用非爆炸假设，并由实际模型另行验证。统一的每次 reset 正费用下界加有限可支付资源帽，是排除无限次 reset 的一个充分条件；仅有单次费用严格为正并不足够。

可停止系统的价值形式为
\[
\max\{G_\psi(t,s)-V(t,s),\;
\partial_tV+\sup_{a\in A(s)}
[\mathcal L_\theta^aV+f_\psi(t,s,a,V,\sigma_\theta^\top\nabla V)]\}=0.
\]
这是动态规划、正则性与比较条件成立时的表述，尚不是当前 HCSN 的实现结论。预算耗尽或 owner 终止时，必须使用定义好的交付/失败边界。

## 3. NDU 和类 Merton 局部组合

对固定可行控制，可定义递归效用
\[
dY_t=-f_\psi(t,S_t,a_t,Y_t,Z_t)dt+Z_t\,dW_t,\quad
Y_\tau=G_\psi(\tau,S_\tau).
\]
这条写法对应纯扩散。随机 reset 的完整 BSDE 还应加入补偿跳跃鞅项 \(\int U_t(\xi)\widetilde N(dt,d\xi)\)；下面的示例 driver 不依赖 \(U\)，跳跃贡献通过生成元处理。
一个模型选择为
\[
f_\psi=r_\psi-c_\beta-\rho Y-\lambda\log\cosh Y
-\tfrac\gamma2\|Z\|^2,
\quad \rho>\lambda\ge0,\ \gamma\ge0.
\]
含二次 \(Z\) 项时，存在性、可积性和比较条件不能直接沿用全局 Lipschitz BSDE 结论。下一节的有限推导采用不含该项的明确递归算子。

\(c_\beta\) 必须使用统一效用单位，例如实际资源向量 \(C\) 的 \(\beta^\top C\) 加明确定义的时延代价。Work 是逻辑预约账，不等于货币价格或用户满意度。改变效用与费用的相对尺度会改变最优组合。

在固定状态和正确价值函数下，如果 \(\pi\) 对漂移和扩散线性、费用满足相应条件，Hamiltonian 的组合部分可写成
\[
H(\pi)=a^\top\pi-\tfrac12\pi^\top R\pi,
\quad \pi\ge0,\quad\mathbf1^\top\pi=1,\quad c^\top\pi\le B.
\]
\(a\) 包含价值梯度、任务收益和边际费用；\(R\) 包含价值曲率和风险项。一般不能直接把经验输出 covariance 当成 \(R\)。

当可行域非空，\(R\succeq0\) 时这是凹最大化；\(R\succ0\) 时可行域上的解唯一。KKT 条件是
\[
R\pi-a+\eta\mathbf1+\mu c-\xi=0,\quad
\mu,\xi\ge0,\quad\mu(c^\top\pi-B)=0,\quad\xi_i\pi_i=0.
\]
仅有和为一的等式约束且内部解可行时，
\[
\pi^*=R^{-1}(a-\eta\mathbf1),\quad
\eta=\frac{\mathbf1^\top R^{-1}a-1}{\mathbf1^\top R^{-1}\mathbf1}.
\]
负分量或激活预算约束要求求相应约束解。\(R\) 不正定、cell 选择离散、reset 非线性等情形，不具有这条简单闭式解。局部组合只有配合正确 continuation value，才是全局策略的一部分。

## 4. 有限 NDU 策略改进定理

固定有限时域 \(n=0,\ldots,N\)、可观测状态、非空可行动作和终值。取同一有界闭区间 \(I=[\ell,u]\)，第 \(n\) 层的域是所有逐点落在 \(I\) 内、对可见信息可测的价值函数构成的完整函数盒 \(\mathcal B_n\)。要求下文每个合法动作的 \(T_n^a\) 在 \(\mathcal B_{n+1}\) 上有定义并返回 \(I\)，各策略值仍属于对应函数盒；\(\mathcal R_n^a\) 的单调性和 sup 范数 1-Lipschitz 性均在整个 \(\mathcal B_{n+1}\) 上成立。令
\[
h_n(y)=(1+\rho\Delta_n)y+\lambda\Delta_n\log\cosh y,
\quad C_n=[1+(\rho-\lambda)\Delta_n]^{-1},\quad\Delta_n\ge0.
\]
由 \(h'_n(y)\ge1+(\rho-\lambda)\Delta_n>0\)，逆映射单调且 \(C_n\)-Lipschitz。

每个动作对应单调、sup 范数 1-Lipschitz 的条件 continuation 算子 \(\mathcal R_n^a\)。它可以是已知条件概率下的期望，或具有上述性质的明确风险算子。定义
\[
T_n^av(s)=h_n^{-1}(\mathcal R_n^av(s)-k_n(s,a)),\qquad
V_n^\pi=T_n^{\pi_n}V_{n+1}^\pi.
\]
这里 \(k_n\) 是该步累计成本减累计即时奖励，使用统一效用单位；不要求其非负。所有费用、编辑、失败和停止边界均进入同一个算子。

**定理。** 假设在全部相关可达状态和可行动作上，
\[
|\widehat Q_n(s,a)-T_n^aV_{n+1}^{\pi}(s)|\le\delta_n,
\]
且新策略满足
\[
\widehat Q_n(s,\pi'_n(s))\ge
\sup_{a\in A_n(s)}\widehat Q_n(s,a)-\varepsilon_n,
\quad\delta_n,\varepsilon_n\ge0.
\]
则
\[
V_0^{\pi'}(s_0)\ge V_0^\pi(s_0)-
\sum_{n=0}^{N-1}\left(\prod_{j=0}^{n-1}C_j\right)
(2\delta_n+\varepsilon_n).
\]
空乘积为一。误差和优化残差为零时，得到逐状态非劣改进。

**证明。** 因为旧策略动作也可行，新策略针对旧 continuation 的单步价值满足
\[
T_n^{\pi'_n}V_{n+1}^\pi
\ge V_n^\pi-2\delta_n-\varepsilon_n.
\]
若后继策略的最坏价值损失为 \(e_{n+1}\)，取 \(w=\max\{V_{n+1}^{\pi},V_{n+1}^{\pi'}\}\)。完整函数盒保证 \(w\) 仍在域中；且 \(\|w-V_{n+1}^{\pi'}\|_\infty\le e_{n+1}\)、\(w\ge V_{n+1}^{\pi}\)。先用 Lipschitz 性比较 \(w\) 与 \(V_{n+1}^{\pi'}\)，再用单调性比较 \(w\) 与 \(V_{n+1}^{\pi}\)，得到
\[
V_n^{\pi'}\ge
V_n^\pi-2\delta_n-\varepsilon_n-C_ne_{n+1}.
\]
从相同终值 \(e_N=0\) 逆向归纳并展开即得。这里要求共同域上的误差上界；有限验证集的平均误差不构成这一条件。

如果另有真实初始单步改进下界
\[
T_0^{\pi'_0}V_1^\pi(s_0)-V_0^\pi(s_0)\ge d_0,
\]
则 \(V_0^{\pi'}-V_0^\pi\ge d_0-C_0e_1\)。只有右端严格为正，才能由这些界推出严格净效用改进。报告必须给出这些界的数据域、费用与不确定性，不能用拟合损失下降替代。

## 5. 权重编辑进入同一控制问题

把参数版本放进状态、把编辑放进动作：
\[
(s_n,\theta_n)\xrightarrow{e_n,a_n}(s_{n+1},\theta_{n+1}),
\qquad\theta_{n+1}=\mathcal E(\theta_n,e_n).
\]
若编辑后动力学、验证成本、失败、回滚和保留费用都属于固定的扩展状态转移，上一节的改进定理适用。提案可以由梯度、搜索、局部模型或 agent 产生；定理不要求使用 BP。

该结论不证明任意全模型非凸优化的全局收敛。评价后替换整个转移模型或 utility predictor 会使旧误差界失效。仅有同一 input/output 也不足以唯一识别完整参数场和条件转移律。

可执行的 WSP 回路应保存：原参数版本、编辑范围、实际前向结果、同批对照任务、完整成本、critic/模型误差的适用域，以及成功或失败时的最终参数状态。失败费用和结果继续保留；不能重置 run、换 holdout 或删除失败分支来制造改进结论。

## 6. 当前实现连接与验证顺序

已发布提交 https://github.com/TrillionniumFoundation/hepta-private-ci/commit/2168905c4e3fe5c844bf66a08cbe7ec5bf5fb8fe 包含已审 source families 和四套原始 ordinary 的 30 项通过结果。完整 envelope 的原测试在内存中检查完整图 Journal；交付的 ordinary 原件没有宣称包含整份图 Journal。

新的 bank → 单次完整 envelope → attained path → 原精确 renderer 已有 33 模块源码预览。其逻辑 Work 固定部分为 96,904,614，另计两次 owner blob 声明帽的五倍。零起点、100,000,000 总 Work 时，两次声明帽合计最多 619,077 字节。这是新路线的准入条件，不是已观测序列化大小，也不是从 torch.save 直接证明的实物上界。实际超帽会留下已收费与已 commit 的状态并失败。

这条路线是 bank 关闭后的条件算术。在线生成还需连接：

1. 第一次 owner 副作用之前固定任务目标、可见信息、费用单位和动态动作。
2. 以 active owner 的真实剩余资源和 frontier 为状态，逐次实际调用后更新，失败费用继续存在。
3. 从合法训练数据学习不可观察最终质量的条件预测；target 不进入线上状态。
4. 在同任务数据上检验模态质量、相关性和跨步转移。独立 image/speech 样本不建立四模态共同任务联合律。
5. 将最新 Stem 的真实状态布局与旧 32×2 研究实现逐字段对接。
6. 分别报告 readout 拟合、有限权重编辑、控制器改进和 foundation model 训练效果。

HIA 可承担受限数值核、精确状态转移、动作/内存检查及编辑执行。当前 HIA dyadic renderer V2 的源码和独立算术已接受，有限 VM/native 验证仍在准备。HIA 的作用必须用实际编译、执行、总成本和输出一致性验证；不能由源码审阅推断性能收益。

## 7. 文献与本稿推导的范围

- Merton, “Lifetime Portfolio Selection under Uncertainty: The Continuous-Time Case,” Review of Economics and Statistics 51(3), 247–257, 1969. https://doi.org/10.2307/1926560 。本文使用动态分配结构，不把生成输出视为可交易财富。
- Duffie and Epstein, “Stochastic Differential Utility,” Econometrica 60(2), 353–394, 1992. 原文：https://www.kellogg.northwestern.edu/faculty/skiadas/research/Papers/sdu_Econca92.pdf 。递归效用是跨时间建模的出发点。
- He and Xiong, “Rollover Risk and Credit Risk,” Journal of Finance 67(2), 391–430, 2012. 原文：https://zhiguohe.net/wp-content/uploads/2023/12/The-Journal-of-Finance-2012-HE-Rollover-Risk-and-Credit-Risk.pdf 。金融模型到 cell reset 的映射需要独立验证。

第4节是对已定义有限算子的直接误差推导，第3节是条件成立时的 Hamiltonian 计算，第6节是尚须实际完成的连接工作。它们不替代完整生成系统的实验。

关联已审记录：四套实际测试 ROOT 接受 114664f65d4215b66309f968550873a759b058f2 与 44b3c28c4581462ee4e7630e382fd7d470309d58；新组合源码预览 6357ae695dc3b16afa0bf508ee9ea6aa5711b005 及 ROOT 复核 f19cc16dc73be283748a7eb152ef1b75b67a0ae8；HIA 源码交付包 f71f4f57123add60b4f7a7c00d4060ee03f97d69。
