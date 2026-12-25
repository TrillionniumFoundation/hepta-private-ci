# 有限预算下的递归 NDU 梯度估计与可验收更新

本节把已经推导的局部非线性梯度、递归 critic 误差传播和有限算力约束接起来。结论分别约束估计量、一次参数更新和一串更新；它们使用同一个明确的 NDU 目标。下面的公式是推导结果，尚不代表真实多模态模型已经完成训练。

## 1. 共同目标、随机对象和成本

令 \(\mathcal F_t\) 包含本轮新采样开始以前的状态、参数 \(w_t\)、固定 critic、可用预算及全部历史。全文中的条件矩都相对于 \(\mathcal F_t\)。原输入的 encoder 参数、连续生成参数和离散控制策略参数均属于 \(w_t\)；离散事件对参数的依赖必须通过完整联合事件的 score 或已证明等价的路径导数进入 \(G\)。

先考虑一个合法的局部随机向量 \(W=(Z,G)\)，其极限目标为
\[
\widetilde g=F(\mathbb EW),\qquad
F(m,n)=D_wf+n f_m .
\]
这里 \(D_w f\) 是固定 \(m\) 时的显式偏导，\(G\) 必须使 \(\mathbb EG=D_w\mathbb EZ\)。不能用“无偏 child value”直接替代非线性函数的无偏输入；也不能把普通终端支付的均值称为递归 NDU。

令 \(t_\ell=\mathbb E F(\bar W_{2^\ell})\)，并采用同一组 fine 样本的两个半组形成耦合细粗层修正
\[
\Delta_0=F(W_1),\qquad
\Delta_\ell=F((A_\ell+B_\ell)/2)
-\{F(A_\ell)+F(B_\ell)\}/2,\quad \ell\ge1 .
\]
其中两个半组条件独立且同分布，每个半组含 \(2^{\ell-1}\) 个样本。于是 \(\mathbb E\Delta_\ell=t_\ell-t_{\ell-1}\)。不同 level 的实现若共享随机数，必须另计跨 level 协方差；后面的分层独立配置不采用这种共享。

沿用 [非线性 critic MLMC 推导](../nonlinear_critic_mlmc_20261221/THEORY_ZH.md) 的条件：\(F\) 在支持集凸包的开邻域二阶可微，Hessian 算子范数不超过 \(M\)，\(m_2=\mathbb E\|W-\mathbb EW\|^2\)、\(m_4=\mathbb E\|W-\mathbb EW\|^4\) 有限。则
\[
\|t_K-\widetilde g\|\le b_K:=Mm_2/2^{K+1},
\quad
\mathbb E\|\Delta_\ell\|^2\le D\,4^{-\ell},
\quad D=3M^2m_4/4,\quad\ell\ge1.
\]
上述常数可以依赖 \(\mathcal F_t\)，但须在用于验收的新 batch 采样前确定且有效。

“inner calls”只计一次 \(W\) 生成，level \(\ell\) 计 \(c_\ell=2^\ell\)，两个半组复用 fine 的同批样本。它不包含 tensor 计算、非线性变换、层抽样、内存、调度和工具成本。要讨论实际延迟，必须再测量真实实现。

## 2. 正确的条件截断及其精确效率关系

取 \(p_\ell=(1-r)r^\ell\)，\(1/4<r<1/2\)。无穷单层随机化 \(\Delta_L/p_L\) 的有限期望成本不提供逐次硬预算。实现硬上限时，固定 \(K\)，并定义
\[
a=\sum_{\ell=0}^Kp_\ell=1-r^{K+1},\quad
\mu=t_K,\quad
S=\sum_{\ell=0}^K\frac{\mathbb E\|\Delta_\ell\|^2}{p_\ell},
\quad C=\sum_{\ell=0}^Kp_\ell2^\ell.
\]

**零尾截断。** 从原几何律抽取 \(L\)；若 \(L>K\)，直接返回零，不生成 inner 样本；否则返回 \(Z_0=\Delta_L/p_L\)。其均值为 \(\mu\)，二阶矩为 \(S\)，期望 inner calls 为 \(C\)，每次最多 \(2^K\)。

**条件截断。** 从有限律 \(q_\ell=p_\ell/a\) 抽取 \(L\)，返回
\[
Z_c=\frac{a\Delta_L}{p_L}.
\]
因而
\[
\mathbb EZ_c=\sum_{\ell=0}^K(p_\ell/a)(a\mathbb E\Delta_\ell/p_\ell)=\mu,
\qquad
\mathbb E\|Z_c\|^2=aS,\qquad C_c=C/a .
\]
缺少前面的 \(a\) 会将均值变成 \(\mu/a\)；已有保存反例保留了这个错误，不能把它当作正确条件截断的结果。

设 \(V_0=S-\|\mu\|^2\)，\(V_c=aS-\|\mu\|^2\)，即协方差迹。直接消去 \(S\) 得到
\[
C V_0-(C/a)V_c=C\|\mu\|^2(1/a-1)\ge0. \tag{1}
\]
当 \(\mu\ne0\) 时严格大于零。这比较的是同一有限目标、相同 inner-call 口径下两个随机估计量的“方差乘期望调用”；它没有证明其中任一个优于固定 \(N=2^K\) 的 plug-in，也没有消除 \(b_K\)。

若每次估计器调用都额外付出相同、固定开销 \(h\ge0\)，则
\[
(h+C)V_0-(h+C/a)V_c
=h(1-a)S+C\|\mu\|^2(1/a-1)\ge0. \tag{2}
\]
若两种实现的开销不同，式 (2) 不适用。对于 \(n\) 个独立估计器均值，方差恰为 \(V/n\)，期望成本恰为 \(nC\)；固定总预算下的整数样本数和随机实际成本还须单独处理。

对于本次固定的 \(K=4,r=3/8\)，\(a=32525/32768\)，\(C=3905/2048\)，\(C_c=12496/6505\)，每次至多 16 inner calls。三种估计器的十五个已有有限律比较由 [保存数据后处理协议](../nonlinear_critic_mlmc_saved_cost_20261221/PROTOCOL_ZH.md) 固定，包含不占优的全部结果。

## 3. 不随机选 level 的确定预算分层配置

在硬预算下，可以对每个 \(\ell=0,\ldots,K\) 独立生成 \(n_\ell\ge1\) 组修正，并计算
\[
\widehat g_{\rm strat}=\sum_{\ell=0}^K
\frac1{n_\ell}\sum_{j=1}^{n_\ell}\Delta_{\ell j}.
\]
在 level 内、level 间均条件独立时，目标为同一个 \(t_K\)，协方差迹和调用数为
\[
V_{\rm strat}=\sum_{\ell=0}^K v_\ell/n_\ell,\qquad
B_{\rm strat}=\sum_{\ell=0}^K n_\ell c_\ell,
\quad v_\ell=\mathbb E\|\Delta_\ell-\mathbb E\Delta_\ell\|^2.
\]
\(B_{\rm strat}\) 是确定数。生成每个修正仍使用其内部 fine/coarse 耦合；level 间独立没有破坏内部耦合。

若用已证明的上界 \(\bar v_\ell\ge v_\ell\) 规划，令
\[
A_K=\sum_{\ell=0}^K\sqrt{\bar v_\ell c_\ell}.
\]
对连续正实数 \(n_\ell\)，Cauchy–Schwarz 给出
\[
\Big(\sum_\ell\bar v_\ell/n_\ell\Big)
\Big(\sum_\ell n_\ell c_\ell\Big)\ge A_K^2,
\]
当所有配置坐标的 \(\bar v_\ell>0\) 时，等号在 \(n_\ell\propto\sqrt{\bar v_\ell/c_\ell}\) 时成立。若存在零方差坐标，该等号配置仅适用于正方差坐标；强制所有 \(n_\ell>0\) 时，整体下界未必可达到。下面的整数上界仍覆盖零方差坐标。若指定方差预算 \(\nu>0\)、\(A_K>0\)，取
\[
n_\ell=\max\left\{1,
\left\lceil\frac{A_K}{\nu}\sqrt{\bar v_\ell/c_\ell}\right\rceil\right\}.
\]
逐项代入并求和可得
\[
V_{\rm strat}\le\nu,\qquad
B_{\rm strat}\le A_K^2/\nu+\sum_{\ell=0}^Kc_\ell
=A_K^2/\nu+2^{K+1}-1. \tag{3}
\]
零方差 level 取一次；只有已经证明方差为零时才能这样使用零上界，不能依据小样本“恰好相同”。若 \(A_K=0\)，每层取一次，方差为零。

由 \(\bar v_\ell=D4^{-\ell}\)（\(\ell\ge1\)）和有限 \(\bar v_0\) 可得
\[
A_K\le\sqrt{\bar v_0}+\sqrt D\sum_{\ell=1}^\infty2^{-\ell/2}
=\sqrt{\bar v_0}+\sqrt D/(\sqrt2-1).
\]
所以在这些固定常数下，采样误差方差成本为 \(O(\nu^{-1})\)，整数配置开销为 \(O(2^K)\)。具体取固定常数 \(c_b,c_v>0\)、\(0<\varepsilon\le1\)，并在 \(Mm_2>0\) 时选择
\[
K=\max\left\{0,\left\lceil\log_2\frac{Mm_2}{2c_b\varepsilon}\right\rceil\right\},
\qquad \nu=c_v\delta\varepsilon^2.
\]
当 \(Mm_2=0\) 时取 \(K=0\)。这样 \(b_K\le c_b\varepsilon\)，且 \(2^K\le\max\{1,Mm_2/(c_b\varepsilon)\}\)，因此式 (3) 的条件性理论调用上界为 \(O(\delta^{-1}\varepsilon^{-2}+\varepsilon^{-1})\)。这一成本结论依赖上述明确配置；只要求偏差足够小而任意增大 \(K\)，或仅指定 \(\nu=O(\delta\varepsilon^2)\) 却把方差预算取小得多，都不能推出同一成本上界。维数、递归深度和模型大小会进入 \(M,m_2,m_4,\bar v_0\) 与单次 oracle 成本；本式没有把这些依赖去掉。

分层方式消除了“随机抽到一个 level”引起的均值间波动，但它必须至少支付所有 level 一次。极小预算时，它可能无法启动。是否划算取决于完整 \(\{v_\ell,c_\ell\}\) 和预算，不应只比较最高层方差。

## 4. 同一个完整 NDU 的梯度误差

令 \(J(w)\) 为本轮明确的完整人口目标，\(g=\nabla J(w)\)。用 [递归 critic 误差界](../recursive_critic_bounds_20261221/THEORY_ZH.md) 或另一项完整证明，先取得
\[
\|g-\widetilde g\|\le E_{\rm critic}.
\]
这里的 \(\widetilde g\) 必须确实是前述局部或组装后估计器的极限目标。单节点局部 \(F\) 的无偏性本身不足以建立这条全局连接。组装多个节点时，必须把实际 adjoint、score、状态依赖、共享参数及节点间误差计入该界。

设新 batch 的数学估计量为 \(\widehat g\)，其均值为 \(t_K\)，且条件协方差迹有已知有效上界 \(\nu\)。向量 Chebyshev 不等式给出
\[
\Pr\{\|\widehat g-t_K\|>\sqrt{\nu/\delta_t}
\mid\mathcal F_t\}\le\delta_t,\qquad 0<\delta_t<1.
\]
对于条件截断的 \(n\) 个独立均值，可以使用 \(\nu=\bar V_c/n\)；对分层均值，使用 \(\nu=\sum_\ell\bar v_\ell/n_\ell\)。\(\bar V_c,\bar v_\ell\) 须为有效上界，保存 toy 律的确切方差不能直接移植为真实模型的界。

若实际计算向量 \(\widehat g_{\rm num}\) 还有已经证明的数值误差
\(\|\widehat g_{\rm num}-\widehat g\|\le E_{\rm num}\)，则以至少 \(1-\delta_t\) 的条件概率，
\[
\|\widehat g_{\rm num}-g\|\le
E_t:=E_{\rm critic}+b_K+\sqrt{\nu/\delta_t}+E_{\rm num}. \tag{4}
\]
在精确算术资格中 \(E_{\rm num}=0\)。原生 F64 的有限回归通过不等于取得实际训练梯度的统一 \(E_{\rm num}\)。

本式允许 \(w,K,n,\delta_t\) 按过去观测自适应，但它们以及使用的矩上界必须在本轮新数据到来前确定。看到新 batch 后不断加样直到误差门通过，需要另外的序贯有效界；直接重复使用固定样本 Chebyshev 不等式不合法。

## 5. 可执行的概率更新门

设 \(J\) 在候选线段上梯度为 \(L\)-Lipschitz。\(L\) 的适用范围应覆盖所有准许候选，允许候选 \(d\) 依赖本轮 \(\widehat g_{\rm num}\)。对于可行域 \(\mathcal C\)，要求 \(w,w+d\in\mathcal C\)，且整条线段处于该光滑范围。则
\[
J(w+d)-J(w)\ge g^\top d-\frac L2\|d\|^2
\ge\widehat g_{\rm num}^\top d-E_t\|d\|-\frac L2\|d\|^2. \tag{5}
\]
第一步由沿线段积分证明；第二步由式 (4) 和 Cauchy–Schwarz 证明。因此定义
\[
\mathcal G_t(d)=\widehat g_{\rm num}^\top d-E_t\|d\|-\frac L2\|d\|^2,
\]
只接受 \(\mathcal G_t(d)\ge\tau_t\ge0\) 的候选，就在同一误差事件上保证 \(J(w+d)-J(w)\ge\tau_t\)。

在 F64 实现中，还须为门值本身给出保守计算下界 \(\underline{\mathcal G}_t(d)\le\mathcal G_t(d)\)，并只接受 \(\underline{\mathcal G}_t(d)\ge\tau_t\)。例如，对实际表示的参数差 \(d\)，点积取可靠下界、范数及范数平方取可靠上界，并使用有效的非负 \(E_t,L\) 上界。式 (4) 的 \(E_{\rm num}\) 只控制梯度向量误差，不自动包含 dot、norm、乘法、减法和门比较的舍入误差。门的有限回归不能代替这一数值下界。

此结论对有约束投影步同样成立：先计算一个可行候选，再用式 (5) 判定；不能把无约束步长充分条件原样当作投影后的必要条件。若取无约束 \(d=\eta\widehat g_{\rm num}\)，\(\eta>0\)，且 \(\widehat g_{\rm num}\ne0\)，非负改进的充分条件为
\[
\|\widehat g_{\rm num}\|\bigl(1-L\eta/2\bigr)\ge E_t.
\]
通常选 \(0<\eta<2/L\)。若估计梯度范数小于误差半径，该充分门可能拒绝全部正步长；这表示证据不足以保证本次改进，不能称为发现下降或证明不存在有效方向。

安全接受门不要求 estimator 与候选独立。事件 \(\|\widehat g_{\rm num}-g\|\le E_t\) 同时对所有 \(d\) 提供式 (5)，因此数据依赖候选不会引入额外 union bound。若改用只对预选方向有效的标量界，再根据同一 batch 挑方向，则需要重新处理选择效应。

### 全流程失败概率

选择可预测 \(\delta_t\)，使 \(\sum_{t\ge0}\delta_t\le\delta\) 几乎处处。一个固定选择为
\[
\delta_t=\frac{\delta}{(t+1)(t+2)},\qquad t=0,1,\ldots .
\]
由条件界、tower property 和 union bound，所有轮次误差事件同时成立的概率至少为 \(1-\delta\)。因此固定同一个 \(J\) 时，全部被接受的更新都满足式 (5)；被拒绝时保持 \(w\)。这是对整次随机运行的联合概率陈述，不等于给定“本步已被接受”后再声称同一个条件概率。不要求不同轮次独立，只要求每轮所用条件矩和采样前信息的约定成立。

若每轮数据分布或目标本身变化，得到的是各轮对应 \(J_t\) 的局部比较；它不能直接推出一个固定全局目标的单调序列。上述概率也不包含错误的 critic 界、错误的光滑常数、错误的模型接口或运行记录。若这些界本身只高概率成立，必须为它们单独分配失败概率并合并。

## 6. 预算选择与 Hepta 实现接口

对条件截断，给定允许总误差 \(\varepsilon>E_{\rm critic}+E_{\rm num}\)，先在有限可执行 level 集合中找满足
\(b_K<\varepsilon-E_{\rm critic}-E_{\rm num}\) 的 \(K\)。令剩余采样半径为
\(s_K=\varepsilon-E_{\rm critic}-E_{\rm num}-b_K>0\)，并取
\[
n_K=\max\{1,\lceil\bar V_c(K)/(\delta_t s_K^2)\rceil\}.
\]
随后检查硬调用预算 \(n_K2^K\le B_{\max}\)；在满足条件的方案里按完整预计成本选择。若 \(\bar V_c=0\)，取一个样本即可，但零上界需要证明。

对确定预算分层，令 \(\nu=\delta_t s_K^2\)，使用式 (3) 的整数 \(n_\ell\)，直接检查 \(\sum n_\ell2^\ell\le B_{\max}\)。两种规划都在新 batch 前完成。预算不足时应延后更新、收紧模型/critic 的实际误差或申请新的资源，不能仅降低声称的误差。

接入 Hepta 的数据流为：多模态 encoder 产生有语义约束的初始联合状态；生成与控制过程产生合法的完整事件记录；NDU 递归在同一来源、时钟、滤过和实际费用下定义 \(J\)；critic 与 MLMC 各自给出可追溯误差；候选训练更新或推理控制动作交给式 (5) 验收。训练共享参数与推理当前动作是不同的优化变量，不能用训练步通过代替推理路径质量。

HIA 可以承载固定 tensor 计算、合法动作集合、逐行采样菜单、费用记账和更新门的数值内核。它的语义与原生资格有助于确认“实际计算了哪个量”；它本身不提供 \(M,L,E_{\rm critic}\) 或多模态任务效用的真实性。本次 ordered-F64 actor 资格只覆盖已固定的算术及动作接口，仍需把实际全模型计算与式 (4) 的数值误差接起来。

## 7. 本次应验证什么

已保存十五个有限律足以核对式 (1) 的每个精确有理数和三种估计器的同目标关系；它们不验证真实模型分布。固定树 critic 资格用于核对误差传播和门的代数关系；它不估计实际模型的统一 Lipschitz 常数。二者应完整保留负结果。

下一阶段的实际模型实验必须同时记录 encoder/生成/控制参数的更新、相同总体目标下的收益与费用、有效误差上界、接受/拒绝率、真实调用和墙钟，以及冻结配置之外的独立评测。没有有效统一误差界时仍可做经验训练，但不得将经验稳定性写成式 (5) 的保证。

## 来源与推导归属

无偏随机多层化的基础来自 [Blanchet 与 Glynn, 2015](https://web.stanford.edu/~glynn/papers/2015/BlanchetG15.html)；随机梯度的多层去偏研究包括 [Shi 等, AISTATS 2021](https://proceedings.mlr.press/v130/shi21d.html)。多层嵌套期望的成本与深度需要同时考虑，可参见 [Syed 与 Wang, ICML 2023](https://proceedings.mlr.press/v202/syed23a.html)。这些文献没有给本仓库的真实模型自动提供所需假设。

本文件式 (1)–(5) 及接口组合均在上列明示条件下直接推导。没有新增数学实验、随机采样、模型权重载入或训练；相应运行结果必须由各自固定执行记录另行给出。
