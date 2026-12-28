# 真正 QVI 边界接入因果概率流：有限网络的数学接口

日期：2026-12-19。对应新增实现 [`qvi_dynamic_v1/qvi_dynamic.py`](qvi_dynamic_v1/qvi_dynamic.py)。固定物理参数的单元 QVI 解、原有限概率核及其不应期队列均为继承结果；本稿处理它们的**新组合**，并把原双细胞接口扩展到任意有限节点数。连续固定绝对 reset 模型另见 [`QVI_MEANFIELD_RESET_ZH.md`](theory_dynamic_v1/QVI_MEANFIELD_RESET_ZH.md)，两种动力学分别记账。

## 1. 单元边界与实际时间顺序

第 i 个单元的已知物理量为 μ_i、σ_i>0、ρ_i>0、a_i>0、K_i≥0、r_i>0、H_i。记

\[
\lambda_i=\frac{\mu_i+\sqrt{\mu_i^2+2\sigma_i^2\rho_i}}{\sigma_i^2},
\quad q_i=e^{-\rho_i r_i},\quad \varepsilon_i=1-q_i>0.
\]

用 \(\mathcal B_i(c)\) 表示该单元 stationary reset-QVI 的真实最优阈值。它由继承的两 regime 解给出，逆映射是

\[
\mathcal C_i(b)=b+\mu_i/\rho_i+1/\lambda_i+
\frac{\rho_iK_i}{a_i\varepsilon_i}
-\frac{q_i}{\lambda_i\varepsilon_i}
F\big(\lambda_i(H_i-b)_+\big),\qquad F(z)=z+e^{-z}-1.
\tag{1}
\]

\(\mathcal B_i\) 在全实轴 C¹、严格递增，且

\[
\varepsilon_i\le \mathcal B_i'(c)
=\frac{\varepsilon_i}{1-q_i e^{-\lambda_i(H_i-\mathcal B_i(c))_+}}\le1.
\tag{2}
\]

在 \(\mathcal B_i(c)=H_i\) 处，一阶导数的两侧极限均为 1。二阶导数一般跳变，因此普通一阶 BP 可以通过该接缝，通用二阶光滑优化假设不自动成立。

每 cell 的有限状态 \(x_i=(p_i,z_i)\) 包含 active 格点和整数不应期队列，非负且总质量为 1。为避免与局部反馈矩阵 Z 混淆，下文只在需要时将队列单独记为 z_i。固定读出 m=Lx；每个读出行明确属于一个 cell，且只支撑该 cell。Z、H 的行只能读取所属 cell 的读出。同步递推为

\[
\begin{aligned}
m_n&=Lx_n,\\
I_n&=u_n+Wb_n+Zm_n,\\
c_n&=\beta+Hm_n,\\
x_{i,n+1}&=T_i(I_{i,n},w_{C,i},w_{P,i})x_{i,n},\\
b_{i,n+1}&=\mathcal B_i(c_{i,n}).
\end{aligned}
\tag{3}
\]

所有右端都读旧 x_n、b_n。没有 alpha 插值、tanh 替代边界或同一步代数求解。b_0 是显式初始消息；它不被假设为由 x_0 或当前拟合参数计算。n≥1 的每个新消息都是真实单元 QVI 的解，对应上一时刻的中心 c_(n−1)。一份消息不会自动成为整个网络任务的最优停止边界。

有限核的 Call/Risk 特征使用同一 λ_i 和 a_i/ρ_i：

\[
C_i(s)=\frac{a_i}{\rho_i\lambda_i}F(\lambda_i s),\qquad
P_i(s)=(1+\lambda_i s)e^{-\lambda_i s},\quad s\ge0.
\tag{4}
\]

有限核的扩散及整数队列的 r_i 也与记录的物理量对应；其 sigmoid 状态依赖漂移、上端反射及固定**相对 margin** reset 仍是设计的动力学。它们没有变成定义 (1) 的固定 μ_i、固定绝对 H_i Brownian 控制过程。P_i 是平滑 Risk 特征；它不是任意反馈过程的真实 default 概率。训练通过只能证明 (3) 的有限模型具有相应训练结果。

## 2. 全时间状态域与有限时适定性

固定 cell i 的局部行 \(A_i=(HL)_{i,:}\)，这里只取本 cell 的状态列。因 x_i 位于单位单纯形，中心具有精确的凸组合包络

\[
c_i^-:=\beta_i+\min_j A_{i,j}\le c_{i,n}\le
c_i^+:=\beta_i+\max_j A_{i,j}.
\tag{5}
\]

该界不依赖 W、输入或时间，且作为整个单纯形上的界是紧的。故 n≥1 时

\[
\mathcal B_i(c_i^-)\le b_{i,n}\le\mathcal B_i(c_i^+).
\tag{6}
\]

实际 API 还要求每步中心落在声明的 `center_limit` 内，并检查标量解的有限性；若 (5) 两端满足这一中心域，则中心检查在所有后续时间自动保持。这个充分条件不取代浮点标量求解器自身的数值准入，也不能把范围很大的物理参数称为已统一验证。

原核将相对漂移速度限制在 \([v_{\min,i},v_{\max,i}]\)。统一 CFL

\[
\Delta t\left(\frac{\sigma_i^2}{h_i^2}+\frac{v_{\max,i}}{h_i}\right)\le1
\tag{7}
\]

使每个 T_i 非负且列和为 1，包括吸收进队列、队列移动和 reset 释放。由归纳得到 x_i,n≥0、1ᵀx_i,n=1。每步先由已知旧状态得到唯一有限中心，再由单调双射 \(\mathcal B_i\) 得唯一边界，最后执行唯一有限矩阵更新。因此在实数模型、固定有限参数和有限外部输入下，(3) 在任意有限步数上存在且唯一。

这里不需要 \(\|W\|<1\)：W 没有进入同一步固定点方程。这个事实不意味着任意 W 都有长期稳定性或良好训练条件数。输入趋于极端时，浮点域、logistic 饱和和数值求解仍须单独检查。实现不使用质量归一化或负值裁剪掩盖误差。

## 3. 完整切向与反向链

令 T=diag(T_i)，G 的第 i 列在本 cell 等于 \((\partial_{I_i}T_i)x_i\)，其余为零；K_w 收集局部 Call/Risk 权重导数。令 D=diag(\(\mathcal B_i'(c_i)\))。固定物理量、L 和离散几何时，

\[
\begin{aligned}
\delta m&=L\delta x,\\
\delta I&=\delta u+W\delta b+Z\delta m+(\delta W)b+(\delta Z)m,\\
\delta c&=H\delta m+(\delta H)m+\delta\beta,\\
\delta x^+&=T\delta x+G\delta I+K_w\delta w,\\
\delta b^+&=D\delta c.
\end{aligned}
\tag{8}
\]

因此状态 Jacobian 为

\[
J_n=\begin{pmatrix}T+GZL&GW\\DHL&0\end{pmatrix}.
\tag{9}
\]

事件 e_i,n 是本步吸收进队列的概率质量，时间戳为 t_(n+1)。反向时，原核使用“下一步队列末槽伴随加当前事件损失伴随”作为吸收目的地伴随，返回冻结 I 时的 \(\widetilde{\bar x}\)、\(\bar I\)、局部通道权重梯度。其余链条为

\[
\bar c=D\bar b^+,\quad
\bar x=\widetilde{\bar x}+L^{\mathsf T}(Z^{\mathsf T}\bar I+H^{\mathsf T}\bar c),
\quad \bar b=W^{\mathsf T}\bar I,
\tag{10}
\]
\[
\bar W\mathrel{+}=\bar I b^{\mathsf T},\quad
\bar Z\mathrel{+}=\bar I m^{\mathsf T},\quad
\bar H\mathrel{+}=\bar c m^{\mathsf T},\quad
\bar\beta\mathrel{+}=\bar c,\quad \bar u=\bar I.
\tag{11}
\]

共享参数按时间求和。若另加直接状态损失，应在 (10) 加相应源项。当前 API 的 terminal x/b 与全时间事件损失已足够构成一种非平凡监督目标；它不默许所有中间状态直接损失接口已经实现。物理参数、L、reset 分布或 queue 长度若变为训练变量，(8)–(11) 必须扩展。

Z/H 的禁止方向不属于模型切空间。JVP 应拒绝这些方向，返回/应用的 VJP 应投影到同一局部 mask。初态在单位单纯形上时，合法初态方向各 cell 分别和为零；数学上对环境空间给出的初态导数可用于这些方向，但质量变化不能被解释为同一个归一化模型的合法更新。

**质量梯度控制。** 对任一 cell，\(1^\mathsf TG_i=1^\mathsf TK_{w,i}=0\)。终端仅取其总质量时，对所有输入、连接、中心偏置、通道权重及初始边界的导数为零；对该 cell 初始概率的环境空间梯度为全 1。概率守恒不使整个 J 成为随机矩阵，反馈项通常具有正负元素。

## 4. 严格边界通信的因果距离

W 是唯一跨 cell 矩阵。记 j→i 当 W_ij≠0。从内部 x_j,0 到另一 cell 的唯一路径，须先经过 x_j→b_j，再经过 b_j→x_i。若图上最短距离为 d(j,i)，保持 b_0、外生输入及其他初态不变，则

\[
\partial x_{i,n}/\partial x_{j,0}=0\quad(n<2d),\qquad
\partial b_{i,n}/\partial x_{j,0}=0\quad(n<2d+1).
\tag{12}
\]

若扰动的是 b_j,0，最早可能到达远端 x_i、b_i 的时间分别为 2d−1、2d。没有有向路径时影响恒为零。证明由 (9) 非零块按时间归纳；允许的最早路径可能因某个读出、权重或局部导数为零而仍没有信号。

计算 cell 的循环顺序不能改变这一同步关系。把本步新 b 偷渡到另一 cell 的 I，会改变 (9)、(12) 和实际模型。向外部 u 填入其他 cell 的内部状态也构成未声明的通信路径。

## 5. 真实边界消息的可逆编码与表示构造

### 5.1 一个下一步边界精确编码一个本地投影

由 \(\mathcal C_i=\mathcal B_i^{-1}\)，

\[
\mathcal C_i(b_{i,n+1})-\beta_i=(HLx_n)_i.
\tag{13}
\]

这里不再需要 tanh-filter 的两时刻相减。由 (2)，逆映射的 Lipschitz 常数至多 1/ε_i：边界误差至多 e_b、连线留在可用域时，解码投影误差至多 e_b/ε_i。参数已知及数值反演准入是必要条件；ε_i 很小时边界消息仍可能难以精确解码。

一个标量不能一般地重构本地整个概率分布。历史是否局部可观测，仍需检验本地切空间上的观测 Jacobian 秩；(13) 没有消除该条件。它也只给完整状态监督下拟合 H/β 的直接线性关系，不提供任意任务标签到网络权重的闭式解。

### 5.2 真实 QVI 激活的精确两步嵌入

取某 hidden cell 的内部格点 2≤j≤N−1，p_0=e_j、queue=0，Z=0；固定正 Call/Risk 权重。设

\[
d_0=\sigma^2/(2h^2)+v_{\min}/h,\quad
\Delta v=v_{\max}-v_{\min}>0,
\quad \xi_j=w_PP_j-w_CC_j.
\]

将样本 s 只编码在 source cell 的初始边界，连接权重为 w，hidden 外生输入是样本无关偏置 u=θ−ξ_j。由原核的一步精确关系，

\[
p_{j-1,1}=\Delta t[d_0+(\Delta v/h)\operatorname{sigmoid}(w^{\mathsf T}s+\theta)].
\]

hidden 的中心读出设为 \(c_n=\beta+\gamma p_{j-1,n}\)，γ>0。取 \(\beta=c_*-\gamma\Delta t d_0\)、\(\kappa=\gamma\Delta t\Delta v/h>0\)，即得

\[
\boxed{b_{\mathrm{hidden},2}
=\varphi(w^{\mathsf T}s+\theta),\qquad
\varphi(t)=\mathcal B(c_*+\kappa\operatorname{sigmoid}(t)).}
\tag{14}
\]

source 后续是否变化不影响这条恒等式。每个 hidden 的 b_2 只使用由 source b_0 产生的 x_1，没有通过输入 u 复制样本。

取 c_*、γ 使整个区间 [β,β+γ] 留在 API 中心域内，则对任何有限 w、θ 和所有后续单纯形状态均满足该域。故中心域约束没有把 ridge 的可学习方向偷偷固定。可选区间完全位于某一 QVI regime，也可跨越 C¹ 接缝。

φ 连续、有界且严格递增，左右极限分别为 \(\mathcal B(c_*)\)、\(\mathcal B(c_*+\kappa)\)，二者不同。因而 φ 不是多项式。允许 d 个 source cell、任意有限数 hidden cell、自由连接与样本无关偏置、线性输出 head 时，(14) 将标准非多项式 ridge 网络精确嵌入 (3)。由 [Leshno、Lin、Pinkus、Schocken (1993)，Neural Networks 6(6), 861–867](https://www.sciencedirect.com/science/article/pii/S0893608005801315) 的通用逼近定理，得到对紧集上连续函数的任意一致精度逼近。

新增内容是满足真实 QVI 边界、局部读出、固定正通道与因果规则的嵌入；通用逼近定理本身是既有结果。任意宽度现在属于有限 n-cell API 的可表达配置，仍需对具体宽度、数值条件与任务性能逐项验证。

由 (2)，任意有限 t 有

\[
\varepsilon\kappa\operatorname{sigmoid}'(t)
\le\varphi'(t)\le\kappa\operatorname{sigmoid}'(t).
\tag{15}
\]

单元 QVI 边界不会额外产生零导数，但 sigmoid 仍会饱和；层间乘积也可放大或衰减。幅度差满足 \(\varepsilon\kappa\le\varphi(+\infty)-\varphi(-\infty)\le\kappa\)。小 κ/ε 会影响线性 head 所需的尺度；没有由此得到有限宽度、训练可解性或相对 Transformer 的效率优势。

## 6. 有限时间敏感度与长期稳定条件

原输入导数界给出

\[
\|G\|_1\le g:=\max_i\frac{\Delta t\Delta v_i}{2h_i}.
\]

定义 \(a=g\|ZL\|_1\)、\(b=g\|W\|_1\)、\(c=\|HL\|_1\)。由于 \(\|D\|_1\le1\)，状态扰动满足

\[
\binom{\|\delta x^+\|_1}{\|\delta b^+\|_1}
\le\begin{pmatrix}1+a&b\\c&0\end{pmatrix}
\binom{\|\delta x\|_1}{\|\delta b\|_1}.
\tag{16}
\]

对任意 τ>0，范数 \(\|\delta x\|_1+\tau\|\delta b\|_1\) 的一步增长因子可取 \(\Gamma_\tau=\max(1+a+\tau c,b/\tau)\)。于是 N 步导数有显式有限上界；输入/参数方向按相应强迫项的几何卷积估计。这个粗界通常不小于 1，不宣布长期收缩。

若需要衰减，可以沿用原严格通信理论中本地零质量切空间的多步混合与 small-gain 条件，把 tanh-filter 局部增益替换为 \(k_i=D_i h_i^{\mathsf T}L_i\)、边界记忆系数替换为 0。前提必须实际验证；每 cell 的总质量方向并不衰减。非扩张的 \(\mathcal B_i\) 只约束局部边界求解，不约束整个反馈回路。

## 7. 实现审阅与后续资格的语义

本稿已逐式审阅新增 forward、reverse、独立 jvp 的旧状态顺序、局部 mask、两通道符号及 queue/event 伴随组合。实际数值结果以冻结协议、原数组与源码身份另存；本文的推导不把测试数量当作独立任务或统计证据。

真实边界求解加入了每步、每 cell 的求根工作。完整训练成本应包含全部候选、边界求解及验证，不能只比较反向步数。最终是否快于 tanh、SNN 或 Transformer，仍取决于任务与实现。

当前 b 通过 I 改变 margin 流；绝对坐标定义为 V=b+S，故其位移含 db。固定 margin reset 也随 b 平移。如果要求固定绝对 V 动力学、边界扫过效应或固定绝对 H reset，则必须使用另行推导的连续模型；(3) 的离散梯度没有自动成为该物理模型的梯度。两者之间需要一份真正一致的离散化及值/梯度误差门。
