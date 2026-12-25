# 自洽 renewal / 边界反馈：显式残差稳定性与二阶条件闭合

日期：2026-12-19，America/New_York。范围：有限时域、确定性群体反馈、冷启动、固定正 reset gap 与固定正不应期。本文新增的是 **从联合方程残差到 J / 边界 / 重建密度的显式界，以及一个适当联合配置法的二阶误差推导**。新科学面板在冻结、发布后另行运行；本稿本身不是运行结果。

## 1. 已有内容与真实缺口

已核对 `causal_network/feedback_continuum/{FIRST_PASSAGE_ZH,FEEDBACK_THEORY_ZH,GAUSSIAN_HISTORY_ZH,INDEPENDENT_REVIEW_ZH}.md`。已有结果包括：有界速度确定性边界的首达第二类 Volterra 方程；正不应期 renewal 的有限延迟展开；有限权重 tanh 控制器的逐段收缩、有限时域存在唯一性和权重局部 C¹；全 Gaussian 历史表示。本文不把这些已有结论计作新适定性发现。

本目录 `THEORY_ZH.md` 的二阶密度重建给定 J、b 的节点，而没有证明反馈求解器也提供二阶准确的节点。旧 `moving_boundary.py` 对分段仿射边界使用精确段内 killed kernel 加有限空间求积；`causal_network/model.py:rollout` 则由旧 b/J 消息执行 `next_b = b + dt * velocity * tanh(drive)`。这是显式 Euler 控制器。一般光滑非仿射解上，它通常有 O(h) 全局边界误差，有限空间与旧 reset 释放还有各自误差。因此不能给旧实现接上新密度重建后直接宣称整体二阶。

## 2. 方程和允许的函数类

先写单节点；有限节点网络取下列常数的最大值和控制器矩阵绝对行和即可。固定 T>0、σ>0、x₀>0、xᵣ>0、r>0、μ∈R、同一 b₀，设

\[
b(t)=b_0+\int_0^tw(a)da,\quad |w|\le v,\quad
d_b(t,s)=b(t)-b(s)-\mu(t-s),\quad c_\sigma=(\sigma\sqrt{2\pi})^{-1}.
\]

令 \(q_\sigma(a,z)=c_\sigma a^{-1/2}e^{-z^2/(2\sigma^2a)}\)，以及

\[
K_b(t,s)=\frac{d_b(t,s)}{t-s}q_\sigma(t-s,d_b(t,s)),\qquad
g_x^u(t;b)=\frac{x-d_b(t,u)}{t-u}q_\sigma(t-u,x-d_b(t,u)).
\]

对角处 g 的连续延拓为零；K 必须按可积弱奇核处理。定义

\[
H(J,w)(t)=g_{x_0}^0(t;b)+\int_0^tK_b(t,s)J(s)ds
+\int_0^{(t-r)_+}J(s)g_{x_r}^{s+r}(t;b)ds.
\tag{1}
\]

已有精确 renewal 解满足 J=H(J,w)，且 w=F(t,b,J)。F 有界于 [-v,v]，在所讨论的域中满足

\[
|F(t,b,J)-F(t,\widetilde b,\widetilde J)|
\le L_b|b-\widetilde b|+L_J|J-\widetilde J|.                 \tag{2}
\]

例如原 tanh 控制器在非负 J 上可取 \(L_b=v|W^b|/s\)、\(L_J=v|W^J|\)。若近似解允许 J≥−η、0<η<1，则第二个常数改为 \(v|W^J|/(1-\eta)^2\)，原公式 J/(1+J) 没有被替换。真实概率解仍然非负；数值配置解的非负性不是本文自动保证的结论。

比较一条精确解与近似曲线 \((\widehat J,\widehat w)\)，两者边界均由速度积分，初值相同，且均满足共同速度界。要求已知

\[
\|\widehat J\|_\infty\le M_J,\qquad
\int_0^T|\widehat J(s)|ds\le A_J.                              \tag{3}
\]

下面的稳定性不要求 \(J,w\in C^2\)，只需连续且满足这些界。正 margin、正扩散及有界速度使 \(g_{x_r}\) 的统一界 Gᵣ、两种 g 的距离导数界 C₀、Cᵣ 有限。可直接使用原 `FIRST_PASSAGE_ZH.md` 式 (7)、(9)；新 `coupled_renewal.kernel_constants` 逐式实现它们，取 M=v+|μ|。这些保守上界可能很大。

## 3. 新的全时域加权残差界

定义 Bielecki 范数 \(\|f\|_\lambda=\sup_{0\le t\le T}e^{-\lambda t}|f(t)|\)，λ>0。用真积分定义残差

\[
R_J=\widehat J-H(\widehat J,\widehat w),\qquad
R_w=\widehat w-F(t,\widehat b,\widehat J),\qquad
\eta_J=\|R_J\|_\lambda,\quad\eta_w=\|R_w\|_\lambda.
\tag{4}
\]

令 \(E_J=\|\widehat J-J\|_\lambda\)、\(E_w=\|\widehat w-w\|_\lambda\)。有

\[
E_J\le\eta_J+A_\lambda E_J+B_\lambda E_w,\qquad
E_w\le\eta_w+(L_b/\lambda)E_w+L_JE_J,                      \tag{5}
\]

其中可明确取

\[
\boxed{A_\lambda=Mc_\sigma\sqrt{\pi/\lambda}
                  +G_r e^{-\lambda r}/\lambda,}
\quad
\boxed{B_\lambda=(C_0+C_rA_J)/\lambda
                  +2c_\sigma M_J\sqrt{\pi/\lambda}.}          \tag{6}
\]

**推导。** 将 H 的差分写为核乘 ΔJ 加核的变化乘 \(\widehat J\)。\(|K|\le Mc_\sigma(t-s)^{-1/2}\) 和 \(|g_r|\le G_r\) 给出 Aλ。初始 g 的变化不超过 \(C_0\int_0^t|\Delta w(a)|da\)。共享核使用原式 (10)：

\[
|\Delta K_b(t,s)|\le c_\sigma(t-s)^{-3/2}\int_s^t|\Delta w(a)|da.
\]

先交换两个时间积分，再取范数，而不是先取边界高度的 sup：

\[
\int_0^t(t-s)^{-3/2}\int_s^t|\Delta w(a)|da\,ds
=2\int_0^t[(t-a)^{-1/2}-t^{-1/2}]|\Delta w(a)|da.
\]

于是共享核项的系数为 \(2c_\sigma M_J\sqrt{\pi/\lambda}\)。reset 项的核变化至多 \(C_r\int_{s+r}^t|\Delta w(a)|da\)；交换积分后用 (3)，其系数至多 \(C_rA_J/\lambda\)。最后 \(\|\Delta b\|_\lambda\le E_w/\lambda\)，与 (2) 合成 (5)。这里保留了全部旧边界历史，并没有把反馈只当作当前节点的局部函数。

若

\[
A_\lambda<1,\qquad
D_\lambda:=1-L_b/\lambda-\frac{L_JB_\lambda}{1-A_\lambda}>0,
\tag{7}
\]

则

\[
\boxed{E_w\le\frac{\eta_w+L_J\eta_J/(1-A_\lambda)}{D_\lambda},
\quad E_J\le\frac{\eta_J+B_\lambda E_w}{1-A_\lambda},
\quad E_b\le E_w/\lambda.}                                   \tag{8}
\]

普通 sup 误差各自至多乘 \(e^{\lambda T}\)。Aλ、Bλ 在 λ→∞ 时趋零，故对固定有限参数、权重与候选界，总能选一个有限 λ 满足 (7)。**这提供有限时域稳定性，不提供长时间不爆炸、经济实用的常数或训练收敛保证。** 只知道节点残差或几个检查点很小，不能把它当作 (4) 的整个连续区间 sup 上界。

## 4. 一个真正可得到二阶的联合配置法

取网格最大步长 h，Pₕ 为连续分段线性插值。未知为 \((J_h,w_h)\)，而 \(b_h=b_0+\int_0^tw_h\) 是连续分段二次函数。配置方程为

\[
J_h=P_hH(J_h,w_h),\qquad w_h=P_hF(t,b_h,J_h).                \tag{9}
\]

r 保持原实数值，reset 积分按网格与平移网格的并集分格，不取整。K 的最后一格经 age=u² 消去逆平方根因子，再积分整个格；不能把对角核填成普通有限值。

以下是**带明确正则性条件的定理**。设真实连续解 \((J_*,w_*)\in C^2\times C^2\)，并在所讨论的域中有共同的 (2)、(3) 及速度界。选 κ>0，使

\[
q=\max\{A_\lambda+B_\lambda/\kappa,\ L_b/\lambda+\kappa L_J\}<1.
\tag{10}
\]

例如 Lⱼ>0 时可取 \(\kappa=\sqrt{B_\lambda/L_J}\)，再增大 λ。对子块范数 \(\|(J,w)\|_X=\max(\|J\|_\lambda,\kappa\|w\|_\lambda)\)，联合连续映射的 Lipschitz 系数至多 q，且 \(\|P_h\|_\lambda\le e^{\lambda h}\)。所以 \(q_h=e^{\lambda h}q<1\) 时，离散映射仍收缩。

具体工作空间取以真实解为中心的 X 闭球与速度闭盒 \(\|w\|_\infty\le v\) 的交集，这是完整度量空间。Mⱼ、Aⱼ 选择留有严格余量，闭球足够小，使其中 J>−η 且满足 (3)。F 的输出属于 [-v,v]，线性插值是凸组合，因此离散映射保留速度盒。

定义 \(C_*=(1/8)\max(\|J_*''\|_\infty,\kappa\|w_*''\|_\infty)\)。把真实解代入离散映射的缺陷恰为 \((P_h-I)(J_*,w_*)\)，其 X 范数至多 \(C_*h^2\)。对固定足够小的邻域半径 ρ，若 \(C_*h^2\le(1-q_h)\rho\)，映射也保留该闭球并收缩，从而存在唯一邻域内配置解，且

\[
\boxed{\|(J_h,w_h)-(J_*,w_*)\|_X\le\frac{C_*h^2}{1-q_h}.}   \tag{11}
\]

证明只使用真实解的 C² 正则性；没有要求近似解的二阶导数跨格连续。概率解 J≥0，但邻域可包含小负值，须限制 J>−1；由二阶误差界不能单独推出离散强度处处非负。

实际求积和非线性求解若在节点上的加权联合范数误差分别至多 εq、εs，则连续插值还要乘 \(\|P_h\|_\lambda\le e^{\lambda h}\)，故 (11) 分子增为 \(C_*h^2+e^{\lambda h}(\varepsilon_q+\varepsilon_s)\)。保持 εq+εs=O(h²) 才能维持该结论。求积规则差、SciPy 返回值与抽样残差是诊断，当前程序没有区间算术认证，不能冒充严格的 εq 上界。

**为什么不覆盖所有有界 Lipschitz 反馈？** 既有适定性定理只给 b∈C¹、J∈C；这不自动提供这里的 J、w 的 C² 范数。一般粗糙输入或只具 Lipschitz 的 F 不能直接使用 (11)。此时 (8) 仍可用，但误差阶由实际残差决定。新资格中的仿射制造解通过已有正间距有限和显式满足全阶时间正则性；非零反馈权重不等于证明所有非仿射自洽轨迹都满足同样正则性。

## 5. 接上新 reset-source 重建后的总误差

固定 T>r，令 L=T−r。对吸收源使用 \((J(s),b(s))\)，对 reset 源使用 \((J(s),b(s+r)+x_r)\)。用包含源端点、原网格与所需平移网格的并集；Jₕ 的分段线性形状不变，对 bₕ 的节点再作线性源重建。记

\[
e_J=\|J_h-J_*\|_\infty,\quad e_b=\|b_h-b_*\|_\infty,\quad
\epsilon_c=e_b+h^2\|b_*''\|_\infty/8.
\]

由于两条 b 的速度有共同界，源位置的线性插值也有同一速度界。用 `THEORY_ZH.md` 的 B₀、B₁，整个实线上的 Gaussian 重建误差满足

\[
\boxed{\|\rho_h-\rho_*\|_\infty
\le[B_0(T)+B_0(L)]e_J+
       M_J[B_1(T)+B_1(L)]\epsilon_c+\varepsilon_{\rho,q}.}       \tag{12}
\]

初始自由 Gaussian 因相同 b₀/物理参数而抵消。精确的自由 Gaussian 分解在边界下方为零；近似重建的正负相消并不自动保持非负。全实线 L¹ 对应界把两类常数换为

\[
C_J=T+L,\qquad
C_c=\frac{2\sqrt{2/\pi}}\sigma(\sqrt T+\sqrt L).
\tag{13}
\]

因此在 (11) 的条件及求积误差同阶时，**自洽 J、边界，以及包括 reset cusp 点在内的密度值与 L¹ 误差均为 O(h²)**。这是联合数值方法的条件闭合，不能把一般反馈正则性、误差常数可计算性、全空间点值梯度或离散 VJP 一致性一并宣称闭合。Cusp 的点值参数导数问题仍按本目录原理论处理。

## 6. 现有代码究竟能检查哪些条件

| 条件 / 量 | 当前可实际检查的内容 | 尚不能由检查替代的内容 |
| --- | --- | --- |
| x₀、xᵣ、σ、r>0 与固定 r | 源码参数、拒绝条件和运行协议 | r→0 的统一常数；未知暖态 |
| 速度界 | tanh 输出界；J/w 线性插值最大值与 b 的积分语义 | 随机单条 spike 反馈边界 |
| F 的 Lipschitz 常数 | 权重绝对行和、尺度、J/(1+J) 的声明域 | 任意网络模块自动满足这些常数 |
| Mⱼ、Aⱼ | 连续分段线性 J 的节点极值与精确绝对面积可计算 | 只抽样看没有负值就证明任意求解器正性 |
| Aλ、Bλ、Dλ、q 与步长充分条件 | `stability_constants` 直接计算，保留过大常数 | 算术溢出时伪造有限界；把充分条件失败当作真实不稳定 |
| C² 正则性与导数界 | 仿射制造解可由正间距有限和验证 | 任意新反馈解的 C² 上界不能从有限采样推断 |
| 节点求解残差 | 实际原方程代回，保留每个节点、求解器状态 | 连续区间残差 sup 或严格区间求积界 |
| K / reset 求积 | age=u²、真实 r、跨全部格和移位格；独立较高阶规则复核 | 两阶规则接近不等于证明其共同误差为零 |
| 密度重建 | 所有查询、reset 附近值、弱质量与规则诊断 | 点值梯度存在、无负值、通用训练速度优势 |

新最小面板只检验两个带非零反馈权重的制造仿射解、四级网格、节点与格内误差、原物理 delay、密度重建和保守稳定常数。外部强制输入先由独立闭式目标轨迹固定；求解器仍联立计算 Jₕ/wₕ，不能把该资格称为真实任务训练、一般非仿射反馈面板、端到端 GPU/HIA 路线或所有 blocker 已关闭。
