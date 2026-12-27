# 有界、秩感知的 nuisance 消元 GN：局部权重更新定理

本文只作数据无关推导，不新增优化器、实验、资格设置或源代码修改。矩阵、正则化和信赖域参数均为本次局部子问题的给定量，本文不选择其数值。

**结论：** 对固定线性化和保留原样的分块二次正则化，无活跃 nuisance bounds 时，可以精确消去每行 20 维 nuisance，得到五维共享权重二次问题；秩亏不妨碍消元。有活跃 bounds 时仍可得到五维外层值函数，但一般需要有界内层最小二乘或正确的活跃集，不能统一替换成一次 5×5 线性求解。实际下降还需要可行的联合方向及对原始非线性 loss 的验收。

## 1. 对象、坐标和假设

记

\[
z=(\theta,\eta_1,\ldots,\eta_N),\quad
\theta\in\mathbb R^5,\quad \eta_i\in\mathbb R^{20},
\qquad
F(z)=\frac12\sum_{i=1}^{N}\|r_i(\theta,\eta_i)\|^2 .
\]

这里使用已经归一化的观察残差。若第 i 行有 m_i 个观察条目、M 为总数，则

\[
r_i=\frac{\operatorname{vec}(E_i-Y_i)}{s\sqrt M},
\qquad M=\sum_i m_i,\quad s=\text{loss scale}.
\]

对同一个联合目标的所有行，分母都是同一个 s sqrt(M)。单行独立校准是另一目标，使用该行自己的总条目数，不能把两种归一化混用。

在当前点定义

\[
A_i=\partial_\theta r_i\in\mathbb R^{m_i\times5},\qquad
D_i=\partial_{\eta_i}r_i\in\mathbb R^{m_i\times20}.
\]

全 Jacobian 为共享 A 列加 block-diagonal D 列。三个训练行时是 65 列；每个固定权重校准仍是独立的 20 维问题。

原参数域是有限 box

\[
\mathcal C=[\ell,u],\qquad
\mathcal B_z=\{d:\ell-z\le d\le u-z\}.
\]

不改变原 logits、两个自由 b0 坐标或其 bounds。b0[2] 的既有省略与每块 softmax 的锚定沿用原模型，不是本消元新增的规范固定。

局部分析要求当前 z 属于模型有效域中的一个邻域 U，且实际使用的有限残差映射在 U 上为 C1。所有前向、root 和一阶导数调用必须有效；无穷、未收敛或导数未定义的点不进入以下定理。box 的边界点允许存在，只要模型在该点附近有 C1 延拓，或等价地沿所用可行线段满足本证明需要的一阶展开。

[初始消息 gauge 结果](../qvi_unknown_state_v1/INITIAL_MESSAGE_GAUGE_ZH.md) 在严格链、Z=0、相应转移可逆、初态/准入内部等条件下给出每行至少两维 nuisance 零方向。因此在这些条件下

\[
\rho_i:=\operatorname{rank}D_i\le18.
\]

本文使用实际秩 rho_i，不假定它处处恰好为 18，更不把这项局部结果解释成全局删除两个 b0 自由度的许可。

## 2. 定理一：无正则化的精确秩感知消元

固定当前 r、A、D，考虑线性残差模型

\[
L(p,v)=\frac12\sum_i\|r_i+A_i p+D_i v_i\|^2 .
\]

取只包含正奇异值的紧 SVD：

\[
D_i=U_i\Sigma_i V_i^{\mathsf T},\qquad
P_i=I-U_iU_i^{\mathsf T},\qquad
D_i^\dagger=V_i\Sigma_i^{-1}U_i^{\mathsf T}.
\]

若 rho_i=0，U_i 为空，P_i=I，D_i 的伪逆为零。令 N_i 的列构成 ker(D_i) 的正交基。

### 定理

对任意固定 p，所有无界 nuisance 最小解为

\[
\boxed{v_i(p)=-D_i^\dagger(r_i+A_i p)+N_i w_i.}
\]

最小值恰为

\[
\bar L(p)=\frac12\sum_i\|P_i(r_i+A_i p)\|^2.
\]

记 bar(A) 和 bar(r) 为 P_i A_i、P_i r_i 的逐行堆叠，则

\[
H_0=\bar A^{\mathsf T}\bar A
 =\sum_i A_i^{\mathsf T}P_i A_i,\qquad
h_0=\bar A^{\mathsf T}\bar r
 =\sum_i A_i^{\mathsf T}P_i r_i .
\]

若 rank(bar(A))=5，则共享步唯一：

\[
\boxed{p_*=-H_0^{-1}h_0.}
\]

若 H_0 奇异，仍存在最小解，全部共享解可写为

\[
p_*=-\bar A^\dagger\bar r+\ker(\bar A).
\]

这里伪逆表达式是数学描述；数值求解可以直接对五列 bar(A) 作 QR/SVD，避免为了方便而显式形成逆矩阵。

### 证明

令 a_i=r_i+A_i p。正交分解给出

\[
\|a_i+D_i v_i\|^2
=\|P_i a_i\|^2+
 \|U_i^{\mathsf T}a_i+\Sigma_iV_i^{\mathsf T}v_i\|^2.
\]

第二项恰在 V_i^T v_i=-Sigma_i^{-1} U_i^T a_i 时为零；其余自由度就是 ker(D_i)。故得到消元式与最小值。对剩余五维最小二乘求解即得共享步。由于 h_0 属于 Range(H_0)，奇异情形不会产生不相容正规方程。证毕。

### 联合秩与六个合法零方向

列变换把全 Jacobian 的共享列变成 P_i A_i，其余列仍为 D_i。两类列空间正交，因此

\[
\boxed{\operatorname{rank}J=\sum_i\rho_i+\operatorname{rank}\bar A,}
\]

\[
\dim\ker J=\sum_i(20-\rho_i)+(5-\operatorname{rank}\bar A).
\]

三个 rho_i=18 且 rank(bar(A))=5 时，rank(J)=59，nullity=6；这与五个共享方向在局部线性化中可区分完全兼容。它不是非线性全局权重唯一性或恢复真权重的证明。

无界模型的总预测残差下降还可分解为

\[
L(0,0)-\min L
=\frac12\sum_i\|U_i^{\mathsf T}r_i\|^2
 +\frac12 h_0^{\mathsf T}H_0^\dagger h_0.
\]

第一项是 nuisance 调整的线性收益，第二项才是消去 nuisance 后的共享步收益。第二项为零时仍可能存在有用的 nuisance-only 更新。

### 重要区别：这不自动选出联合最小范数解

先选最小范数 p，再选每行最小范数 v_i，保证残差最小，却一般不等于 -J^\dagger r。

若 bar(A) 满五列秩，则 p 已唯一，逐行最小范数恢复确实给出联合 Euclidean 最小范数解；下面的差别发生在仍有共享自由度或采用不同范数约定时。

代数例子：L(p,v)=(1+p+v)^2/2。行投影为零，逐层最小范数选择 p=0、v=-1；联合最小范数选择 p=v=-1/2。两者残差相同、范数不同。这只是代数反例，没有生成实验数据。

若需要保留联合 Euclidean 最小范数约定，应在残差最小的共享仿射集合上再求

\[
\min_{p\in\arg\min\bar L}
\left\{\|p\|^2+\sum_i\|D_i^\dagger(r_i+A_i p)\|^2\right\},
\]

并取 nuisance 零空间分量为零。也可取联合 isotropic damping 的正参数趋零极限。直接对 H_0 作一次伪逆不能替代这个 tie-breaking 条件。

## 3. 定理二：保留既定分块正则化的精确 Schur

给定对称半正定矩阵 R_theta、R_i，局部模型为

\[
m_R(p,v)=L(p,v)+\frac12p^{\mathsf T}R_\theta p
                    +\frac12\sum_i v_i^{\mathsf T}R_i v_i.
\]

这些矩阵固定在本次线性化点，不暗中改成单位阵或另选数值。设

\[
G_i=D_i^{\mathsf T}D_i+R_i.
\]

### 定理

若 ker(D_i) 与 ker(R_i) 的交只有零，则 G_i 正定，且

\[
v_i^R(p)=-G_i^{-1}D_i^{\mathsf T}(r_i+A_i p),\qquad
S_i=I-D_iG_i^{-1}D_i^{\mathsf T}.
\]

精确消元后为

\[
\bar m_R(p)=\frac12\sum_i(r_i+A_i p)^{\mathsf T}S_i(r_i+A_i p)
             +\frac12p^{\mathsf T}R_\theta p,
\]

\[
\boxed{H_R=R_\theta+\sum_iA_i^{\mathsf T}S_iA_i,\qquad
       h_R=\sum_iA_i^{\mathsf T}S_i r_i.}
\]

H_R 正定时共享步唯一，p_*=-H_R^{-1}h_R，并由上述式恢复全部 nuisance 步。若 G_i 奇异，改用 G_i 的伪逆及 ker(G_i) 自由度，仍得到精确半正定 Schur；不应通过未声明的 jitter 强行求逆。

### 证明

逐行配方：

\[
\frac12\|a_i+D_i v_i\|^2+\frac12v_i^{\mathsf T}R_i v_i
=\frac12a_i^{\mathsf T}S_i a_i+
\frac12(v_i+G_i^{-1}D_i^{\mathsf T}a_i)^{\mathsf T}
G_i(v_i+G_i^{-1}D_i^{\mathsf T}a_i).
\]

G_i 的正定条件由

\[
v_i^{\mathsf T}G_i v_i=\|D_i v_i\|^2+v_i^{\mathsf T}R_i v_i
\]

立即得到。奇异时 ker(G_i) 包含于 ker(D_i)，所以 D_i^T a_i 与 ker(G_i) 正交，右端属于 Range(G_i)，同一配方在商空间成立。继续对 p 求导得到 H_R、h_R。证毕。

### QR/SVD 应用在什么空间

若 R_i=L_i^T L_i，应对增广矩阵和增广目标

\[
\widetilde D_i=\begin{bmatrix}D_i\\L_i\end{bmatrix},\qquad
\widetilde a_i(p)=\begin{bmatrix}r_i+A_i p\\0\end{bmatrix}
\]

作正交消元。这严格保留给定 R_i。仅对 D_i 作无正则化投影 P_i，再声称得到相同的 damped 问题，是错误的。增广列可满 20 秩，即使原 D_i 只有 18 秩。

若已有二次正则化还含 theta–eta 交叉项，可直接在完整二次模型中保留它们再作 Schur。若 nuisance 之间有跨行二次耦合，则独立逐行消元的结构一般消失。本文的简单逐行投影公式明确依赖所写出的分块结构。

### Isotropic nuisance damping 与两个不同的预测 loss

当 R_i=lambda_i I、lambda_i>0 时，

\[
S_i=P_i+U_i\operatorname{diag}
 \left(\frac{\lambda_i}{\sigma_{ij}^2+\lambda_i}\right)U_i^{\mathsf T},
\]

\[
v_i^\lambda(p)=-V_i\operatorname{diag}
 \left(\frac{\sigma_{ij}}{\sigma_{ij}^2+\lambda_i}\right)
 U_i^{\mathsf T}(r_i+A_i p).
\]

S_i 满足 \(0\preceq S_i\preceq I\)，是非扩张算子，通常不是投影；正交补上仍有特征值一，不能声称严格收缩。此时：

\[
\text{原始线性残差}=S_i a_i,\quad
\text{原始线性残差 loss}=\frac12 a_i^{\mathsf T}S_i^2 a_i,
\]

\[
\text{含 nuisance penalty 的消元值}=\frac12 a_i^{\mathsf T}S_i a_i.
\]

两者的差正是 nuisance penalty；不能把后者当成原始 residual loss 的预测值。lambda_i 增大时 nuisance 趋向被冻结；lambda_i 下降到零时 S_i 趋向 P_i。damping 可令共享矩阵可逆，却没有创造新的可辨识信息。

此外，

\[
\|v_i^\lambda(p)\|\le\frac{\|a_i(p)\|}{2\sqrt{\lambda_i}},
\]

而无阻尼最小范数步可受 1/sigma_min(D_i) 放大。上式只是尺度界，不是本文建议采用的 damping 数值。

**“改变目标”的精确含义：** step damping 改变当前线性化子问题及其 profiled 权重目标；若验收仍使用 F，它不必改变所拟合的原始非线性目标。若改为对参数本身施加 prior，例如 mu ||eta_i-eta_prior||^2/2，则真实训练目标已经改变，其局部增广 residual 应含 L_i(eta_i-eta_prior)，不能用零占位后声称等价。

## 4. Bounds：五维外层不等于一次五维线性求解

无界消元得到的步若已经在 B_z 中，就也是有界二次问题的最小解。无阻尼时，可在原坐标中求线性可行性

\[
\ell_i-\eta_i\le -D_i^\dagger(r_i+A_i p)+N_i w_i
                  \le u_i-\eta_i
\]

来寻找可行的同残差 nuisance 解。正定 damping 下不能任意添加 ker(D_i) 向量来修复 bounds，因为它改变 penalty；只有 ker(G_i) 中的分量免费。

一般情况下，精确五维外层是

\[
\min_{p\in[\ell_\theta-\theta,u_\theta-\theta]}
\frac12p^{\mathsf T}R_\theta p+\sum_i\phi_i(p),
\]

\[
\phi_i(p)=\min_{v_i\in[\ell_i-\eta_i,u_i-\eta_i]}
\left\{\frac12\|r_i+A_i p+D_i v_i\|^2+
       \frac12v_i^{\mathsf T}R_i v_i\right\}.
\]

它与完整有界局部问题完全等价，但 phi_i 一般是分段二次值函数；R_i 正定时内解唯一，phi_i 为 C1，活跃集变化仍可改变 Hessian。维数五没有消除每行有界内层工作。

### 固定活跃集时的精确化简

把 active nuisance 分量固定为对应 step bound c_i，剩余为 free 分量。增广最小二乘中：

\[
\widetilde a_i(p)=
\begin{bmatrix}r_i+A_i p+D_{i,C}c_i\\L_{i,C}c_i\end{bmatrix},\qquad
\widetilde D_{i,F}=
\begin{bmatrix}D_{i,F}\\L_{i,F}\end{bmatrix}.
\]

对 free 矩阵作同一秩感知消元即可；不能丢掉 R_i 的 active/free 交叉贡献。所得点还必须满足全部 free bounds，以及完整模型 gradient 的符号：

- free 分量 gradient 为零；
- lower-bound 分量 gradient 非负；
- upper-bound 分量 gradient 非正。

共享分量亦需满足同样的 KKT 条件。由于局部模型是凸二次函数，任何满足这些完整 KKT 条件的可行点就是该局部问题的全局最小解；这句话不涉及原非线性拟合的全局最小解。

未知活跃集不能靠一次无界求解再逐坐标 clipping 来一般性地恢复。原 box 经秩坐标旋转后会耦合保留坐标与零空间坐标；直接删去两个 nuisance 坐标会改变可行域。

## 5. 定理三：C1 下的有界可行下降

令

\[
g=\nabla F(z)=J^{\mathsf T}r,\qquad
R=\operatorname{diag}(R_\theta,R_1,\ldots,R_N)\succeq0,\qquad
B=J^{\mathsf T}J+R.
\]

局部模型写成

\[
m_R(d)=F(z)+g^{\mathsf T}d+\frac12d^{\mathsf T}Bd.
\]

### 定理

设 F 在当前有效邻域中为 C1，z 属于 C。令 d_* 是 m_R 在 B_z 上的任意精确最小解；也可额外加入包含零点、半径严格为正的凸二次信赖域。则：

1. 最小解存在，无需 J 或 D_i 满秩。
2. 若 z 不是 box 约束下一阶驻点，则 g^T d_*<0。
3. 存在足够小的 alpha>0，使 z+alpha d_* 同时在原 box 与模型有效域内，且 F 严格下降。
4. 任给 Armijo 常数 c 属于 (0,1)，对完整联合步作几何 backtracking 会在有限次缩步后满足

\[
F(z+\alpha d_*)\le F(z)+c\alpha g^{\mathsf T}d_*<F(z),
\]

只要每个 trial 的真实目标与可行性被正确评价。这里没有承诺 alpha=1 被接受。

### 证明

有限 box 的 step 集是非空紧凸集，且包含零；加入闭信赖域后仍如此。因此连续局部模型取得最小值。

一阶最优性对所有可行 v 给出

\[
(g+Bd_*)^{\mathsf T}(v-d_*)\ge0.
\]

取 v=0 得

\[
\boxed{g^{\mathsf T}d_*\le-d_*^{\mathsf T}Bd_*\le0.}
\]

如果 z 非驻点，则存在可行方向 h 满足 g^T h<0；box 中连接 z 与一个更低一阶方向的点的短线段提供这种方向。正半径信赖域同样包含足够短的线段。对充分小的 t>0，

\[
m_R(th)-m_R(0)=t g^{\mathsf T}h+\frac12t^2h^{\mathsf T}Bh<0.
\]

故最小解满足 m_R(d_*)<m_R(0)。由于二次项非负，必有 g^T d_*<0。

对 0<=alpha<=1，box 凸性保证 z+alpha d_* 可行；局部有效邻域保证充分小 alpha 的模型调用有效。C1 给出

\[
F(z+\alpha d_*)=F(z)+\alpha g^{\mathsf T}d_*+o(\alpha).
\]

由于方向斜率严格为负，余项最终小于 (1-c) alpha (-g^T d_*)，于是成立 Armijo 不等式。几何缩步最终到达该区间。证毕。

若已经处于约束驻点，本定理不承诺非零下降步；秩亏或零空间中的移动不能凭线性模型制造下降保证。正定 B 可保证局部二次步唯一，但实际下降结论本身不要求唯一性。

### 不精确线性求解与数值方向

不精确 Schur、rank truncation 或内层活跃集求解得到的方向也可使用同一 C1 证明，只需独立确认：

- 原坐标中存在非零可行步长；
- 使用实际当前 J 计算的 g^T d 严格为负；
- 前向目标验收及模型域检查通过。

因此“rank 截断后的正规方程解了”不能替代原始斜率检查。若当前位置在 lower bound 而方向朝外，则任意正 alpha 都不可行；单纯进一步减小 damping 步长不能修复其符号。

一般方向的最大 box 步长为

\[
\alpha_{\rm box}=
\min\left\{
\min_{d_j>0}\frac{u_j-z_j}{d_j},
\min_{d_j<0}\frac{\ell_j-z_j}{d_j}\right\}.
\]

空集合的最小值取正无穷。要使用该方向，必须 alpha_box>0，并将 trial 步长限制在该范围。精确 box 子问题步已有 alpha_box>=1。

## 6. 三种下降量与正确的 backtracking 路径

对任意固定联合方向 d，原始线性残差的预测下降为

\[
\Delta_{\rm residual}(\alpha)
=-\alpha g^{\mathsf T}d-\frac12\alpha^2\|Jd\|^2.
\]

含 step penalty 的模型下降为

\[
\Delta_{\rm model}(\alpha)
=-\alpha g^{\mathsf T}d-\frac12\alpha^2
 \left(\|Jd\|^2+d^{\mathsf T}Rd\right).
\]

实际下降则为 F(z)-F(z+alpha d)，必须实际评价。三者不可混报。

无界精确解满足 Bd=-g，因此

\[
g^{\mathsf T}d=-\|Jd\|^2-d^{\mathsf T}Rd,\qquad
\Delta_{\rm model}(1)=\frac12d^{\mathsf T}Bd,
\]

\[
\Delta_{\rm residual}(1)=\frac12\|Jd\|^2+d^{\mathsf T}Rd.
\]

有界精确解则保留相应的非严格下界，由上一节 KKT 不等式直接得到。实际 full step 仍可能上升；C1 只提供小步的一阶控制。

**必须缩放完整联合方向。** 因为

\[
v_i^R(\alpha p)=-G_i^{-1}D_i^{\mathsf T}r_i
 -\alpha G_i^{-1}D_i^{\mathsf T}A_i p,
\]

它一般不等于 alpha v_i^R(p)，且 alpha 趋零时仍有非零 nuisance 位移。只缩小权重再重新 profile nuisance 不一定形成趋向当前 z 的路径，不能直接套用上面的 Armijo 证明。安全的已证明路径是 z+alpha(p,v)。

同理，消元得到的 p 单独更新、却丢掉对应 v，不一般保证 F 下降。若当前 D_i^T r_i=0 对所有行成立，则 h_0=gradient_theta F，正定无阻尼共享模型才给出一个常见的单独权重下降特例。本文的一般定理始终针对完整联合步。

数值前向若只给出带误差的目标值，应保留误差/求根失败的限制。若有已知绝对误差界 e_0、e_trial，可要求

\[
\widehat F_{\rm trial}\le
\widehat F_0+c\alpha g^{\mathsf T}d-(e_0+e_{\rm trial}),
\]

从而推出真实 Armijo 下降。没有这样的误差界时，记录的是数值验收，不能额外声称已证明 full-roundoff 下的严格下降。根未收敛、非有限或导数不可用必须拒绝，不可用 clipping 或换分支隐藏。

## 7. Trust region：保留全部坐标的半径与乘子

考虑既定分块正定 metric \(\mathcal M\)，并保持原半径约束

\[
d^{\mathsf T}\mathcal M d\le\Delta^2.
\]

对固定的 trust-region 乘子 lambda>=0，将 R 替换为 \(R+\lambda\mathcal M\)，即可使用同一分块 Schur。要与原信赖域问题等价，还必须同时满足

\[
d^{\mathsf T}\mathcal M d\le\Delta^2,\quad
\lambda(d^{\mathsf T}\mathcal M d-\Delta^2)=0,
\]

以及 box KKT 条件。只在五个权重坐标上施加相同数值半径，会改变原联合问题。

对无 box 的凸 GN 子问题，正 lambda 配合 metric 正定使线性系统唯一；完整步的 metric 范数随 lambda 非增。证明可将 metric 白化后对半正定矩阵作谱分解，各坐标平方项均为常数除以 (特征值+lambda)^2。于是可用标量乘子搜索，但每个试值仍须组装五维 Schur、计算完整步范数，必要时恢复 nuisance。

isotropic damping 的本地 SVD 在同一线性化点可复用；一般 metric、额外二次项或 bounds 活跃集变化可能需要额外小系统分解。不能据此声称复现了某个现成 TRF 实现的全部 scaling、候选选择、反射策略或停止规则。本文没有修改当前 SciPy TRF 的配置。

## 8. 仅 C1、两 regime 和秩变化

[两 regime primitive](../../hcsn_audit_20261219/stationary_reset_qvi/two_regime_v1/two_regime.py) 区分 C1 boundary/value 通道与某些 seam 附近不提供导数的 event 通道；[boundary layer](../qvi_boundary_layer.py) 读取 boundary 的一阶导数并要求 renewal denominator 有正下界。当前有限事件流 Jacobian 是保守有限状态模型的导数，不能与该 primitive 的硬事件/renewal-count 导数混为一谈。

本定理只要求实际组合出来的 residual 为 C1。若所用通道在 regime seam 两侧的一阶导数相接，跨该 seam 不必人为禁止；若 residual 本身有 kink、事件次序变化、guard 退化或 derivative-unavailable 通道，则本 C1 定理不适用。不能由 boundary 光滑推出所有事件输出光滑。

GN 的局部模型只用一阶展开，不需要也不假定 residual 的二阶导数。对一般非零 residual，C1 的线性化误差只足以给目标的一阶余项，不能自动写成二阶小量并保证 full step。本文不宣称二次收敛。

SVD 消元是固定点上的代数结论，不要求邻域内秩恒定。若还希望无阻尼步随当前点稳定连续，则需要至少局部恒定秩、保留奇异值不趋零，以及共享求解适当的非退化性。秩变化时伪逆/投影可不连续。固定正 damping 可避免 G_i 在 nuisance gauge 上奇异，但不自动解决共享方向的欠辨识。

普通 QR 的全部 20 列 Q 不能被直接当作 rank-18 的列空间：那会误投掉两个额外 residual 方向。应使用可靠的 rank-revealing QR 或 SVD，只保留确认为 Range(D_i) 的列。浮点阈值把一个非零奇异值当零时，求解的是近似模型；阈值、被截断值及原始斜率检查应披露，本文不指定新阈值。

投影 P_i 在本次线性化内固定。它不是把真实训练目标改成 ||P_i(z)r_i(z)||^2 后仍可忽略 P_i 导数的许可；也不等于已经求得真实非线性 nuisance 最小化映射。仅 r 为 C1 也不能保证整个“求一步 GN”的映射为 C1。

## 9. 计算与储存成本：五维求解不等于五维工作

令 k=5、n=20、总观察数 M、联合列数 P=k+Nn。对当前每行观察数不小于 n 的情形：

| 阶段 | 主要工作 |
| --- | --- |
| 原前向与 Jacobian | 原有每行前向、QVI root、有限流和 25 列批量切向；本代数没有免除它们 |
| 每行 rank-aware QR/SVD | 总计 O(M n^2 + N n^3)，不能仅因 rank=18 就假装只付一次 18 维 oracle 的成本 |
| 投影 r 与五列 A | O(sum_i m_i rho_i (k+1))；不必显式形成 m_i×m_i 的 P_i |
| 五列目标汇总与求解 | O(M k^2+k^3)，或对投影五列直接作 QR/SVD |
| nuisance 回代 | 需恢复所有 20N 个步分量；投影系数预存后约 O(sum_i rho_i(k+n)) |
| bounds 活跃集 | 每行有界子问题、活跃集切换及 KKT 检查，次数由实际求解决定 |
| trust-region 乘子搜索 | 每个试值的 Schur、范数和可能的重分解，必须累计 |
| 实际下降验收 | 每个 trial 的真实前向与域检查，拒绝的 trial 也计数 |

当前三个 48-step、两个事件通道的训练形状是 M=288、P=65，每行局部块为 96×25。完整 dense J 有 18,720 个 double，即 149,760 字节；只存本地非零 [A_i,D_i] 共 7,200 个 double，即 57,600 字节，尚未计算 traces、因子、工作区和其他历史。

generic dense 分解的领先维度乘积 M P^2 为 1,216,800；逐行 nuisance 分解的 M n^2 为 115,200，另有每行 cubic 项、投影、共享求解和验收。这只是复杂度中的维度乘积，不是实测 FLOP、运行时间或加速比例。

对 isotropic damping，可预存 U_i^T A_i、U_i^T r_i、V_i、Sigma_i 和正交补上的五列统计量。一个乘子试值可用 O(sum_i rho_i k^2+k^3) 的小型代数重建 Schur，完整步范数也能由奇异坐标得到；这并不省掉首次 factorization、bounds 工作或真实前向。

若仍调用当前返回完整 dense J 的接口，dense 分配成本仍然存在；内存节省要求真正按行/块消费 Jacobian。直接用大 Gram 矩阵相减构造很小的 Schur 还可能有消去误差，应优先考虑正交变换和五列 QR/SVD，而非无条件形成正规方程。

固定权重的单行校准没有五个共享自由度，因此没有“65 变 5”的收益；它仍需一个有界 20 维 nuisance 求解。两次冷启动、QA、所有失败 trial、设置、持久化和后续评分也没有被本定理免除。

## 10. 可实现性边界与证据记录

未来若实现此局部步骤，至少应保留实际 ranks/奇异值诊断、所用正则化与 metric、各次 inner/乘子/活跃集工作、原始方向斜率、bounds 可行性、原始 residual 预测下降、含 penalty 的模型下降、实际目标变化及拒绝原因。此处没有新增协议数值或资格门槛。

局部精确消元和 C1 下降定理说明：在上述条件下，可以把共享方向的线性代数集中到五维，并得到一个可验收的联合局部编辑。它们不证明非凸拟合收敛到全局最小值，不证明真权重恢复，不证明新数据上的预测改善，也不提供无成本的“免 BP”训练。现有 Jacobian 本来就是导数驱动的；减少矩阵分解维数没有改变这一事实。

本文件的对象始终是已有有限残差模型。它不求解完整非平稳联合随机 QVI 或一般最优控制问题。

### 已有来源

- [fit_gn.py](fit_gn.py)：既有归一化 residual、联合/冻结参数接口和 TRF 调用。
- [block_jacobian.py](../qvi_unknown_state_v1/block_jacobian.py)：五共享列及二十 nuisance 列。
- [INITIAL_MESSAGE_GAUGE_ZH.md](../qvi_unknown_state_v1/INITIAL_MESSAGE_GAUGE_ZH.md)：两维局部 nuisance gauge 的条件。
- [two_regime.py](../../hcsn_audit_20261219/stationary_reset_qvi/two_regime_v1/two_regime.py) 与 [qvi_boundary_layer.py](../qvi_boundary_layer.py)：C1 通道、导数可用性和有限域保护。
- [THEORY_AND_SCOPE_20261221_ZH.md](../THEORY_AND_SCOPE_20261221_ZH.md)：有限模型、局部基元和完整非平稳控制问题的范围区分。
