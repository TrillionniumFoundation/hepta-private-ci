# q=0 / 极小 q 的停止时刻矩风险通道：实现前备忘

**当前是数学与协议设计，科学运行数为 0。** 新目录不修改已冻结的 SmoothRisk。
模型仍是固定确定性连续折线边界、常数 σ>0、有限 T>0；q≥0 是固定配置。
来源是本轮推导与独立核对，不声称文献首创、内生反馈边界结论或可行金融合约。
全局性质依赖 [已有 TP2 证明](../MOVING_BOUNDARY_C1_CHANNEL_THEORY.md) 和
[严格生存导数证明](../c1_margin_edit/THEORY_ZH.md)。

## 1. 直接定义 q=0

设 X_t=x+∫₀ᵗa(s)ds+σW_t，a=μ−b'，τ 为首次到零时刻，S_t=Pr(τ>t)，F=1−S_T，A_t=S_t'(0+)>0。
定义 ψ_q(t)=(1−e^(−qt))/q（q>0），ψ₀(t)=t，以及

\[
L_q(x)=E[\psi_q(\tau)1_{\tau\le T}]
=\int_0^T e^{-qt}[S_t(x)-S_T(x)]dt,\qquad
C_q=L_q'(0+)=\int_0^T e^{-qt}(A_t-A_T)dt>0.\tag{1}
\]

第一式由 Tonelli 得到；入口可积支配 A_t=O(t^(−1/2)+1) 允许求导。
严格正性来自每个 t<T 的 A_t>A_T。
q>0 时 F−G_q=qL_q、B_q=A_T+qC_q，因此原精确风险通道为

\[
\boxed{P_q=F+(A_T/C_q)L_q.}\tag{2}
\]

式 (2) 在 q=0 直接有效，不计算 F−G、不除以 q 或 1−k。
旧 q>0 数值资格不自动覆盖这个新实现。

## 2. q=0 的范围、严格单调与接触

令 U_q=L_q/S_T=∫e^(−qt)(S_t/S_T−1)dt。
TP2 给 U_q 随 x 递减，严格性给 0<U_q(x)<U_q(0+)=C_q/A_T（x>0）。
于是 1−P_q=S_T(1−A_T U_q/C_q)>0，同时 P_q≥F>0。
S_T'>0、U_q'≤0 给

\[
-P_q'=S_T'(1-A_TU_q/C_q)-(A_T/C_q)S_TU_q'>0.\tag{3}
\]

L_q≤ψ_q(T)F 保证 x→∞ 时 P_q→0。
F(0+)=1、L_q(0+)=0、F'(0+)=−A_T、L_q'(0+)=C_q，因此 P_q'(0+)=0；
在 x≤0 延拓为 1 后，精确模型是 C¹。
首段漂移 a₀ 与边界 reward 的 ψ_q'(0)=1 给

\[
F''(0+)=2a_0A_T/\sigma^2,\quad
L_q''(0+)=-2(1+a_0C_q)/\sigma^2,\quad
P_q''(0+)=-2A_T/(\sigma^2C_q).\tag{4}
\]

这些不是有限空间截断/浮点程序的全域性质。

## 3. 累计矩与正入口传播

单段长度 h、漂移 a 的首达密度为

\[
f_a(t;y)=\frac{y}{\sigma\sqrt{2\pi t^3}}
e^{-(y+at)^2/(2\sigma^2t)}.
\]

令 H 为局部 hit 概率，M_q=E[ψ_q(τ)1_{τ≤h}]。
ψ_q(t_i+u)=ψ_q(t_i)+e^(−qt_i)ψ_q(u)，故第 i 段的累计 L 贡献是

\[
\int\rho_i(y)[\psi_q(t_i)H(y)+e^{-qt_i}M_q(y)]dy.\tag{5}
\]

首段是 x 点源、t₀=0；之后以原 killed kernel 推进未吸收密度。
入口密度为

\[
e(h;y)=\partial_xK_a(h;0,y)
=\frac{2y}{\sigma^2h}\frac{e^{-(y-ah)^2/(2\sigma^2h)}}{\sqrt{2\pi\sigma^2h}}>0.
\]

A_T 由入口密度和末段 survival 正积分得到；C_q 是首段 M 的入口导数加后续式 (5) 的正入口贡献。
不能用 stopped 分支的零 autograd 梯度替代入口导数。

## 4. 直接 u 求积的问题

写 t=u²、φ(z)=(1−e^(−z))/z、φ(0)=1，有

\[
M_q=\frac{2x}{\sigma\sqrt{2\pi}}
\int_0^{\sqrt h}\phi(qu^2)e^{-(x+au^2)^2/(2\sigma^2u^2)}du,\tag{6}
\]

\[
c_q:=M_q'(0+)=\frac{2}{\sigma\sqrt{2\pi}}
\int_0^{\sqrt h}e^{-a^2u^2/(2\sigma^2)}\phi(qu^2)du>0.\tag{7}
\]

入口积分光滑。但有限正 u 节点在 a=q=0 时只产生 x、x³等项，丢失真实 M₀ 的 −x²/σ²。
因此固定 u 求积不自动保留近接触二阶项。

## 5. 解析平直矩加光滑修正

令 b=a²/(2σ²)、z=x/(σ√h)，标准正态密度/分布为 ϕ_N、Φ_N。

\[
M_{\rm flat}=\frac{2x\sqrt h}{\sigma}[\varphi_N(z)-z\Phi_N(-z)]
=xh A_{\rm affine}(-x/h,\sigma,h).\tag{8}
\]

后一式可复用已验证的稳定负漂移入口斜率，避免远尾两项相减。
精确恒等式为

\[
M_q=e^{-ax/\sigma^2}[M_{\rm flat}+D_q],\qquad
D_q=\frac{2x}{\sigma\sqrt{2\pi}}\int_0^{\sqrt h}
e^{-x^2/(2\sigma^2u^2)}[e^{-bu^2}\phi(qu^2)-1]du\le0.\tag{9}
\]

方括号 O(u²)，所以 D_q''(0+)=0；M_flat''(0+)=−2/σ²。
连同外层 tilt，恢复 M_q''(0+)=[−2−2a c_q]/σ²。
累计贡献与 C 仍是正积分；**局部实现包含受控负修正，不能称所有求和项均为正。**

φ−1 在 0≤z≤1/8 用 10 项级数 Σₙ₌₁¹⁰(−1)ⁿzⁿ/(n+1)!，余项不超过 z¹¹/12!<2.5e−19。
其余 z 用 `expm1`。方括号按 `expm1(-bt)+exp(-bt)*(phi(qt)-1)` 求值。
q=0 直接使用 φ=1、φ−1=0，不能保留 inactive 0/0 表达式。

### 连续界与有限求积必须区分

若 r=(b+q)h，则 e^(−r)≤e^(−bt)φ(qt)≤1，故连续积分满足

\[
-(1-e^{-r})M_{\rm flat}\le D_q\le0,
\quad M_{\rm flat}+D_q\ge e^{-r}M_{\rm flat}.
\]

r≤2 给连续分量相减条件数≤2e²−1≈13.78；另取 |ax/σ²|≤32 控制外层指数。
**这个 13.78 界不能直接用于有限 Gauss 修正 D_h**：解析 M_flat 不等于同节点的 Q_flat。
实现须另外记录并检查 α_h=|D_h|/M_flat<1 及 κ_h=(1+α_h)/(1−α_h)。
拟固定 α_h≤0.9（κ_h≤19）作为独立门，并保留 Q_flat/M_flat 诊断。
M_flat 非正/非有限、矩非正/非有限、参数域或实际消减门失败均明确拒绝，不裁剪。
这些门不替代空间/时间求积误差验证，也不构成全域相对误差保证。

## 6. 全参数链及整体有限网格接触

固定 q/时间/求积规则时

\[
dP=dF+(A/C)dL+(L/C)dA-(AL/C^2)dC.\tag{10}
\]

A/C 随完整路径、μ、σ 变化，不可 detach。
Torch 使用 absolute initial，故 x=initial−b₀；b₀ 的 NumPy FD 必须同步改变 margin。

保留原 F_flux，不偷偷换成 1−S_terminal。记 m_h=1−F_h−S_h，实际归一化为 A、C，则

\[
r_0=P_h'(0+)=-m_h'(0+)+[A-S_h'(0+)]
+(A/C)[L_h'(0+)-C].\tag{11}
\]

协议记录 m_h、每折点入口 signed mass jump、F_h'(0+)、S_h'(0+)、A、
C_positive、hybrid L_h'(0+) 及 r₀，不能把 stopped 零梯度当作右侧接触验证。
若 A 与 S 的入口传播一致，中间项为零；C 的两种入口计算仍需保留其匹配缺陷。
固定求积的实函数表达还满足

\[
P_h''(0+)=-2A/(\sigma^2C)-2a_0r_0/\sigma^2.\tag{12}
\]

这是诊断关系，不是浮点精确等式或连续模型误差证书。
令 χ_h=A/(σ²C)+a₀r₀/σ²。当 r₀≠0 时，原始 (1−P_h)/x² 的预测为 χ_h−r₀/x，
而 −P_h'/(2x) 的预测为 χ_h−r₀/(2x)，不能要求两者都趋同一个有限常数。
另保存校正诊断 (1−P_h+r₀x)/x² 和 −(P_h'−r₀)/(2x)，二者才趋 χ_h；
这里只校正诊断，不改变算子输出、梯度或原始证据。
正式面板在预定正 margin 窗口测右值、梯度及 (1−P)/x²、−P'/(2x)，并进行空间/时间两级精化。

## 7. 独立解析参考

单段 a≠0、q=0 时

\[
M_0=\frac{x}{a}\left[e^{-2ax/\sigma^2}\Phi_N\left(\frac{ah-x}{\sigma\sqrt h}\right)
-\Phi_N\left(\frac{-ah-x}{\sigma\sqrt h}\right)\right],
\quad c_0=\frac{\operatorname{erf}(|a|\sqrt h/(\sigma\sqrt2))}{|a|}.
\]

a=0 使用式 (8) 与 c₀=√(2h/π)/σ。上式只作 100/140 位独立参照，不作为小 a 的 FP64 实现。
q>0 用高精度解析 F/G 的 (F−G)/q 和 (B−A)/q 作独立参照；高精度消减路线与待测 FP64 hybrid 不同。
平直 q=0 时 C₀=A_T T，且

\[
P_0=2[(1-z^2)\Phi_N(-z)+z\varphi_N(z)],\quad
P_0'=-4z\Phi_N(-z)/(\sigma\sqrt T),\quad z=x/(\sigma\sqrt T).
\]

对 ε=qT/2<1，ψ_q(t)/t∈[1−ε,1]；正入口测度也给 C_q/C₀∈[1−ε,1]。
故精确模型 |P_q−P₀|≤ε/(1−ε)。数值验证另留明确误差，不假设 P 对 q 的单调方向。

## 8. 拟定接口与范围

新 NumPy 标量 MomentRiskChannel 在冻结路径下复用归一化，evaluate 接受 margin。
新 CPU FP64 TorchMomentRiskChannel 接受 boundary、absolute initial、μ、σ，并保留完整归一化图。
返回 F_flux、S_terminal、L、P、A、C 以及质量、局部消减和入口接触诊断。
stopped 行 P=F=1、L=S=0，值梯度为零；跳过的归一化使用 evaluated=False 哨兵。
拟用 C/(T A)≥1e−8 代替人为随 q 消失的 1−k 门；A、C、A/C 必须有限且严格为正。
所有声明仍限已验证配置和固定分支，非随机内生边界、全网训练或金融合约证明。
