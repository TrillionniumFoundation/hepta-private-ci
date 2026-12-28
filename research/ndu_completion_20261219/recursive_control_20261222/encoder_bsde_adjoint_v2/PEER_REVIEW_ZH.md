# Encoder→BSDE 参数伴随独立全文审阅

状态：source-only；未执行回归、H、编译、模型、BSDE 数值求解或原585/201入口。
审阅对象：blob 94e13dad12158f383b8726d080b7864eb4dc0db8，13746 B，SHA256 f3d6a4e89a3a4b49867d39032537af725b190d22151e73a6ded7e9a09c84f8be。全文253行已读；本报告不把正文引用的外部论文冒作已全文复审。

## 1. 结论与最小修订

式(3)–(12)的符号、encoder 初值项、Γ 乘积、状态伴随 p/q、Riccati A/B 对应均成立。式(13)保留了标量、Markov、足够光滑与合法控制拼接等前件，并正确区分固定共享 θ 类与无约束反馈最优类。

需要把 §3 的充分条件写得更明确：第一，所需鞅必须相对选定的 W 可表示；仅声明 W 在公共过滤下仍是 Brownian 不足。原 §2 已提醒联合表示问题，此处是把该前提落到可用的定理条件，而非认定原稿允许忽略额外噪声。第二，把差商的统一 S4/H4 界、收敛范数与 Z 二阶余项使用的时间范数明确分开。第三，明确 g_J 对状态与参数联合 C²。随包提供仅修改 §3 的完整后继文本与可逆补丁；原正文保留。

未发现需要改变伴随公式、原 Riccati 算式、HJB 控制类或当前工程源的错误。本审阅不证明当前神经模型具备这些光滑性、过滤、状态充分性或统计前件。

## 2. 公共过滤与可表示性

采用满足通常条件的固定过滤，所有随机系数须适应/渐进可测，随机积分的被积过程可预测。一条直接充分条件是相对初始 σ-域 F0 的 Brownian 可预测表示性质：每个平方可积鞅均可写为 M_t=M_0+∫H_s dW_s。例如固定初始信息加上 W 的增广自然过滤，并保持 W 相对 F0 的 Brownian 性质。也可用较弱但已证明的“本稿 primal、tangent、状态伴随所需鞅均可表示”条件。

反例说明这不是仅有四阶矩即可补出的结论。令 W、B 为独立 Brownian，公共过滤同时包含两者，但式(2)只允许 W 项。设
\[
 dX_t=B_tdt,\quad X_0=0,\quad f=0,\quad g(X)=X.
\]
随机适应系数 b(t,x)=B_t 的状态/参数导数为零，原点数据有所有有限阶矩，g 的一阶导数为1、二阶为0。但
\[
 U_t=\int_0^tB_sds+(T-t)B_t,\qquad dU_t=(T-t)dB_t.
\]
此非零正交鞅不能写成 Z dW。若原问题已把 B 并入共同驱动，或系数被限制为已证明可由 W 表示的子过滤数据，反例当然被排除。不能凭“W 仍是 Brownian”把 B 删掉。

真实跳跃、额外公开完成信息、θ 依赖信息划分或未表示噪声必须保留原项或另立 profile。条件期望始终是同一实际公共 F0；没有把非平凡 F0 换成无条件平均。

## 3. S4/H4 微分与乘积的可积性

采用
\[
 \|Y\|_{S^p}^p=E\sup_{t\le T}|Y_t|^p,\qquad
 \|Z\|_{H^p}^p=E\left(\int_0^T|Z_t|^2dt\right)^{p/2}.
\]
在 §3 的统一有界一、二阶导数及原点四阶矩条件下，原始扰动 δX、δU 的 S4 范数及 δZ 的 H4 范数为 O(|ε|)，故对应差商有统一界。驱动展开中 Z 的二阶余项 rε 满足
\[
 |r_\varepsilon|\le C|\varepsilon|\,|\Delta_\varepsilon Z|^2,\quad
 E\left(\int_0^T|r_\varepsilon|dt\right)^2
 \le C\varepsilon^2 E\left(\int_0^T|\Delta_\varepsilon Z|^2dt\right)^2\to0.
\]
这是 BSDE 稳定性使用的 L²(Ω;L¹(dt)) 驱动误差；H4 不表示 E∫|Z|⁴dt 有限，也不应这样推断。x、U 与交叉余项用 S4、H4 和有限 T 控制；SDE 的 diffusion 余项用 E∫|ΔX|⁴dt 控制。

由此得到 X、U 差商的 S2 收敛和 Z 差商的 H2 收敛。线性 tangent 本身有 S4/H4 界；这与声称差商在 S4/H4 收敛不同，后者不由这里展示的余项估计直接给出。

有界 α、β 使 Γ 具有所需有限阶 sup 矩。例如
\[
 E\int_0^T\Gamma_t^2|B_t|^2dt
 \le (E\sup\Gamma^4)^{1/2}
      \left[E\left(\int|B|^2dt\right)^2\right]^{1/2}<\infty.
\]
ΓAβ 项同理由 S4×S4 和有限 T 控制。因此 ΓA 的随机积分是平方可积真鞅，条件期望为零，不只是未说明的局部鞅。这里 B 是 utility tangent 的噪声系数，不是 §2 反例的 Brownian 名字。

## 4. 两层伴随逐项接合

式(4)的 β·B 前有负号；dΓ=Γαdt+ΓβdW 给协变差 +Γβ·Bdt，故
\[
 d(\Gamma A)=-\Gamma c\,dt+\Gamma(B+A\beta)dW.
\]
式(6)的 terminal 项与积分项均为正号。Γ 有 α 漂移，一般不是概率密度；物理风险不得换成 Γ 加权频率。

式(7)的 p 是已含 Γ 的未归一化状态伴随。其漂移不应再额外加 Γβ 或 βq 项。p_T=Γ_Tg_x，线性方程在上述条件下有 p∈S4、q∈H4。对 pᵀR 作乘积，b_x 与 σ_x 项抵消，得到
\[
 d(p^\top R)=\left[p^\top b_\theta[v]+
 \sum_k(q^k)^\top\sigma_\theta^k[v]-\Gamma f_xR\right]dt+dM.
\]
pR 的随机积分同样由四阶矩控制。代入式(6)得到式(8)，包括不可删除的 p0ᵀDθe[v]。若改用 p/Γ，必须重新推导其方程，不能把其形式混入当前式(7)。

同一参数出现于 encoder、drift、diffusion、generator、terminal 时，所有 credit 累加到该 θ。p、q、Γ 是当前点的伴随权重；一阶 VJP 不再额外对这些权重求导而重复计数。固定 base noise 的 pathwise law 导数也不能无分工地再加完整 score。

## 5. Riccati、单位与控制类

写 D=4−(E−1)m，则 F=4Em/D。直接微分得到
\[
 \partial_d F=aF(1+F/4),\quad
 F_m=16E/D^2,\quad F_{\log E}=4Em(4+m)/D^2.
\]
逆服务长度与正时间 dU=−fdt 的符号相符。m=0 时 Γ=E，m=−4 时 Γ=1/E；u=0 时 clock credit 为 m(4+m)/4，通常非零。它是 logE 连续坐标导数，不是对原整数 duration 或量化代码的导数。

f=aU(1+U/4) 的全空间一阶导数并非有界，因此不能脱离 §3 的局部域说明直接援引其全局条件。对该确定服务原子，U 留在 [−4,0]，a 有界，可使用事先声明、在该域一致的光滑有界延拓，或直接用本段 ODE 与显式解证明。原稿已经允许这种域内处理，未要求改变 canonical 算式。

每段 held P、u、无新费用/披露等必须在同一实际公共信息下成立。随机 Done 或额外信号不能用终点 law 隐去；费用按其原位置扣一次。独立风险仍走物理 law。

共享 θ 的方向导数只服务同一参数类。即使所有方向导数正确，也不推出全局最优、无约束 Bellman 最优或任意节点拼接。式(13)的连续验证需要其原光滑 Markov/公共控制/合法拼接前件；离散输出、非光滑赢家、停止边界和跳跃不能自动纳入。本审阅不把 BSDE 的 Z 或新 q 当成完整模型参数梯度。

## 6. 独立解析回归：encoder seed、f_z 交叉项与 diffusion VJP

参考模型与 canonical Riccati 分开冻结：
\[
 X_t=\theta_e+\theta_b t+\theta_\sigma W_t,\quad
 f=\beta Z,\quad g(X)=-2+\sin X,\quad \beta\text{固定}.
\]
终值始终在 [−3,−1]。参数 θσ 是含0的开邻域内的有符号 diffusion 系数；若限制为非负 volatility，0处只保留可行单侧方向。公共过滤对全部 θ 固定并包含同一 W；不能在 σ=0 时改成退化的“仅由 X 生成”过滤。

β 固定是本回归的重要限定。若 β 也作为参数，f_β=Z 无全局有界导数，需另设增长/矩条件证明，不能直接声称仍满足本稿列出的全部有界导数条件。

此时 α=0，
\[
 \Gamma_t=e^{\beta W_t-\beta^2t/2},\qquad
 J=-2+e^{-\theta_\sigma^2T/2}
       \sin(\theta_e+\theta_bT+\beta\theta_\sigma T).
\]
Γ 是本特例的真密度；有界常值 β 满足所需指数可积性。等价测度下 W_T 的均值为 βT、方差为 T，故上述 Gaussian 特征函数推导成立。这一密度解释不外推到一般有 α 的 Γ。

在 θe=θb=θσ=0：
\[
 U_t=-2,\ Z_t=0,\quad p_t=\Gamma_t,\ q_t=\beta\Gamma_t.
\]
对 v=(ve,vb,vσ)，
\[
 R_t=ve+vb\,t+v_\sigma W_t,
\]
\[
 A_t=ve+vb\,T+v_\sigma[W_t+\beta(T-t)],\quad B_t=v_\sigma.
\]
故
\[
 A_0=ve+T\,vb+\beta T\,v_\sigma.
\]
这同时给出 encoder seed=1、drift credit=T、diffusion credit=βT。原 Z=0 而 βT 可非零，是把 Z 当参数梯度或用 Z 替代状态伴随 q 的直接反例。ΓA 的协变差精确抵消 −βB；若删此项则漂移一般不为零。

## 7. 未执行的精确源码范围

随包提供 runEncoderBsdeExactReference() 与唯一执行 cell，当前均未运行。入口仅用 BigInt 有理数及仿射形式 Itô 系数，不采 Brownian 路径、不求 exp/sin、不拟合、不调用任何外部模型或数值 BSDE 求解器。

固定 T∈{1/2,1,2}、β∈{−1,0,3/2}、四个方向 (1,0,0)、(0,1,0)、(0,0,1)、(1,−1,2)，共36行。每行11项恒等/错误变体判据，另8项 profile 声明接合与拒绝，预期记录404项检查。错误省 seed、错误用 primal Z 替 q、错误删 Γ 协变差分别有18、12、12个非零反例。此为静态设计数，绝不是404 PASS的实际结果。

精确计算核验：
1. 显式 A 的终值等于 g_xR_T；
2. tangent BSDE 漂移及 ΓA 协变差抵消；
3. ΓR 的 drift 与式(8)的 drift/diffusion credit 相同；
4. Gaussian 加权终值所用的两个已证明矩 EΓ=1、EΓW=βT 与 A0 接合；
5. 原 Z=0 不能替代 diffusion 参数梯度；
6. 声明不满足本解析特例的输入拒绝。

有限 Fraction 入口不证明 Brownian law、独立性、MRP 或真实数据来源；profile flags 只检查固定声明的一致性。连续数学中的 Gaussian 矩由本节解析证明承担，不把未模拟随机过程说成实际通过。

## 8. 接受范围

建议 Root 接受公式(3)–(12)及上述明确充分条件下的数学结论，并采用仅 §3 的最小澄清。参考入口须在完整源与预算冻结后由 Root 单次执行，失败保留已开始标志及完整检查前缀。

本报告不授予当前神经模型、HIA float opcode、随机停止模型、共享 actor 全局优化或真实端到端训练任何新资格；当前只完成全文数学审阅、源码候选和可复核回归设计。
