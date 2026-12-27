# 有限步 NDU 回归如何连接连续时间控制方向

日期：2026-12-27。本附录继续 [噪声方向识别](NDU_NOISE_AND_PARAMETER_CONTROL_ZH.md) 与 [随机 LQ 边界推导](STOCHASTIC_LQ_BOUNDARY_AND_WEIGHTS_ZH.md)，给出总体回归、Itô 系数、估计误差和控制方向之间的关系。没有新增模型运行、参数候选或样本。

现有 NDU 合同求解条件增量协方差方程。条件分组、数据和矩阵定义明确时，有限步回归本身就是合法目标。以下推导说明何时可以进一步将它解释为连续时间敏感度；不修改原有限步合同，也不假定真实 critic 已满足这些条件。[回归合同](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0ee2e903989acacb471fdb183b163f6d6208fd88/codex-rs/hepta-ndu/COVARIANCE_REGRESSION.md)；[学习边界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0ee2e903989acacb471fdb183b163f6d6208fd88/docs/learning/NDU_FBSDE_SPEC.md)。

## 1. 概率对象与有限步总体回归

固定同一滤过、状态、策略和控制。令 W 为 q 维标准 Brownian motion，t 和 h>0 确定，ℓ 维过程满足

\[
dY_s=-f_s\,ds+Z_s\,dW_s,\quad
Y_t\in\mathcal F_t,\quad Z_s\in\mathbb R^{\ell\times q}.
\tag{1}
\]

假定 f、Z 适应/可预测，所有积分和条件二阶矩存在。若还含其他 martingale，只在其与 W 强正交时可省略交叉项；跳跃驱动需要另建版本。记 E_t=E[·|𝓕_t]、ΔW=W_{t+h}−W_t、ΔY=Y_{t+h}−Y_t。定义

\[
Z_t^{(h)}=\operatorname{Cov}_t(\Delta Y,\Delta W)
\operatorname{Cov}_t(\Delta W)^{-1}
=h^{-1}E_t[\Delta Y\Delta W^\top].
\tag{2}
\]

最后的等号使用 E_tΔW=0、Cov_t(ΔW)=hI；总体条件中心化不改变它，有限样本中心化仍会改变估计。若实际 driver 不是标准 Brownian 增量，须建立其坐标、协方差与滤过，不能直接使用 hI。

## 2. 精确连接与时间误差

条件 Itô 交叉等距给出 E_t[(∫Z_s dW_s)ΔWᵀ]=∫E_tZ_s ds。又因 f_s 适应，未来增量 W_{t+h}−W_s 的条件均值为零，故 E_t[f_sΔWᵀ]=E_t[f_s(W_s−W_t)ᵀ]。当 f_t、Z_t 有明确的 𝓕_t 可测版本时，

\[
\boxed{Z_t^{(h)}-Z_t
=h^{-1}\int_t^{t+h}E_t[Z_s-Z_t]ds
-h^{-1}\int_t^{t+h}E_t[(f_s-f_t)(W_s-W_t)^\top]ds.}
\tag{3}
\]

这同时包含时间平均与适应漂移偏差。把响应替换成 ΔY+∫f_s ds，可消去后者，但仍只得到 Z 的条件时间平均；必须取得或控制整个路径积分。仅加 h f_t 不改变总体交叉协方差，不能普遍消去漂移偏差。

用 Frobenius 范数和条件 L² 范数 ||U||₂,t=(E_t||U||²)¹ᐟ²。若

\[
\|Z_s-Z_t\|_{2,t}\le L_Z(s-t)^\alpha,\quad
\|f_s-f_t\|_{2,t}\le L_f(s-t)^\beta,
\]

其中 α>0、β≥0，常数为有限的 𝓕_t 可测上界，则条件 Cauchy–Schwarz 和 E_t||W_s−W_t||²=q(s−t) 给出

\[
\boxed{\|Z_t^{(h)}-Z_t\|_F
\le \frac{L_Zh^\alpha}{\alpha+1}
+\frac{\sqrt q L_fh^{\beta+1/2}}{\beta+3/2}.}
\tag{4}
\]

证明是分别积分两个幂次后除以 h。适应性允许使用 W_s−W_t 的方差，因此常数优于逐项使用完整 ΔW_h。

α=β=1/2 时得到 O(√h)+O(h)。若另有 Z_s=Z_t+∫A_r dr+一个平方可积 martingale，且 ||E_tA_r||_F≤M_A，则时间平均项可改为 M_Ah/2；与 β=1/2 合并得到

\[
\|Z_t^{(h)}-Z_t\|_F\le\tfrac12(M_A+\sqrt q L_f)h.
\tag{5}
\]

这些正则性不能由一对文本端点或协方差线性系统的数值残差自动建立。

## 3. 解析例

### 多项式过程

取 X_s=x+W_s−W_t、Y_s=X_s³。Itô 公式给出 Z_s=3X_s²、f_s=−3X_s。Gaussian 矩直接给出 Z_t^{(h)}=3x²+3h，而 Z_t=3x²。式 (3) 的平均 Z 项与漂移项各贡献 3h/2。这是总体计算，没有统计估计或线性求解误差。完整路径 driver 校正只消去后一项；加 h f_t 则不改变二者。

### 已知随机 LQ 最优过程

取 da=u ds+σdW，运行成本 ρu²/2、终端成本 λ(a_T−d)²/2，ρ,λ>0。沿前附录的最优控制，

\[
u_s=-p_s/\rho,\quad dp_s=P_s\sigma\,dW_s,\quad
P_s=\frac{\rho\lambda}{\rho+\lambda(T-s)}.
\]

Y_s=v(s,a_s) 为最优剩余成本时，f_s=p_s²/(2ρ)、Z_s=p_sσ。p 是 Gaussian martingale，所以 E_tZ_s=Z_t，但漂移协方差仍可能非零。由 p_s=p_t+∫P_rσdW_r 和三阶中心矩为零，

\[
E_t[f_s(W_s-W_t)]
=\frac{p_t\sigma}{\rho}\int_t^sP_rdr.
\]

令 0<h≤T−t、B=ρ+λ(T−t−h)>0、ξ=λh/B。交换并计算积分，

\[
\int_t^{t+h}(t+h-r)P_rdr
=\rho\left[h-\frac B\lambda\log(1+\xi)\right],
\quad
\boxed{Z_t^{(h)}=Z_t\frac{\log(1+\xi)}{\xi}.}
\tag{6}
\]

因子在 ξ>0 时严格位于 (0,1)，展开为 1−ξ/2+O(ξ²)；Z_t=0 时二者同为零。即使最优 FBSDE 与总体协方差都准确已知，原有限步回归仍可能不同于瞬时系数。这里能解析修正依赖完整已知 LQ 模型，不能直接移植到未知网络。

## 4. 回归、ridge 与 critic 误差

### 协方差矩阵扰动

对任意明确条件分组，设 Σ≻0、B=Z^{(h)}Σ、Σ̂=Σ+E_Σ、B̂=B+E_B，实际求解 Ẑ=B̂(Σ̂+λI)⁻¹，λ≥0。设 E_Σ 对称、s=λ_min(Σ)、e_Σ=||E_Σ||op，且 s−e_Σ+λ>0。则

\[
\widehat Z-Z^{(h)}
=(E_B-Z^{(h)}E_\Sigma-\lambda Z^{(h)})
(\Sigma+E_\Sigma+\lambda I)^{-1},
\]
\[
\boxed{\|\widehat Z-Z^{(h)}\|_F
\le\frac{\|E_B\|_F+\|Z^{(h)}\|_F(e_\Sigma+\lambda)}
{s-e_\Sigma+\lambda}.}
\tag{7}
\]

证明为直接相减及最小特征值扰动界。如果另有数值线性残差 R_lin=B̂−Ẑ(Σ̂+λI)，把 ||R_lin||_F 加入分子。小线性残差不能控制未知 E_B、E_Σ 或式 (3) 的时间偏差。

精确 Brownian 情形 Σ=hI、E_B=E_Σ=0 时，ridge 恰给 Ẑ=h/(h+λ) Z^{(h)}。如果目标是连续时间无 ridge 的 Z_t，固定 λ>0 再令 h→0 会把系数压向零；一般须 λ/h→0，并同时控制时间、采样和 critic 误差。如果产品选择的本来就是有限步正则化目标，应保留其目标与偏差，不必把它误写成另一量。

### 响应误差与独立样本方差

若实际响应为 ΔY+ε_h，driver 协方差仍为 hI，则引入的总体偏差满足

\[
\left\|h^{-1}E_t[\varepsilon_h\Delta W^\top]\right\|_F
\le\frac{\sqrt q}{\sqrt h}\|\varepsilon_h\|_{2,t}.
\tag{8}
\]

所以细化时间步需要同时控制与 driver 相关的响应误差。若已证明条件正交，总体偏差可为零，但有限样本方差仍可能增加。最终答案本身没有提供这种正交性；此上界也不等于声称所有误差都必然达到该幅度。

精确方差例：q=ℓ=1，ΔY_j=zΔW_j+ε_j；ΔW_j 独立 N(0,h)，ε_j 与所有增量独立，均值零、方差 σ_ε²，各对 (ΔW_j,ε_j) 独立，z 固定。使用已知协方差 h 的矩估计

\[
\widetilde z=(nh)^{-1}\sum_{j=1}^n\Delta Y_j\Delta W_j
\]

有

\[
E\widetilde z=z,\qquad
\operatorname{Var}(\widetilde z)
=\frac1n\left(2z^2+\frac{\sigma_\varepsilon^2}{h}\right).
\tag{9}
\]

证明使用 EΔW⁴=3h²、独立性和零交叉项。它是已知总体协方差的矩估计，不是随机样本协方差逆的方差公式；也不把同一相关训练轨迹上的 n 个时点当作 n 次独立条件重放。实际队列需要自己的依赖与采样分析。

## 5. 传到参数控制方向的总误差

在前附录的可识别结构 D=GN 下，真方向为 g=Z_tN，估计为 ĝ=ẐN。若 G、N 和共同坐标准确固定，

\[
\boxed{\|\widehat g-g\|
\le\|N\|_{op}
\left(\|\widehat Z-Z_t^{(h)}\|+\|Z_t^{(h)}-Z_t\|\right).}
\tag{10}
\]

代入式 (4) 或 (5) 及 (7)，即可分账总体控制误差。若 E_B 已包含响应误差，不能又把式 (8) 当作另一项重复累计。标量成本、二次运行努力下，û=−R_u⁻¹ĝᵀ 与 u*=−R_u⁻¹gᵀ 的距离再乘 ||R_u⁻¹||op。向量 Y 时先固定所要优化的标量聚合及相应 Z 行。

如果 D 不在 G 的列空间，仍有 pᵀ(I−GG†)D 的不可观测项；本附录不消去它。估计的 G、N、保护 Jacobian 和状态分组还需要各自误差与秩稳定性。一个局部 Hamiltonian 极小值也不等于完整跨时参数学习已经实现。

## 6. 多节点可以归并的统计量

共同条件对象、共同 driver 坐标下，各节点可提交 n、s_x=Σx_j、s_y=Σy_j、Q_xx=Σx_jx_jᵀ、Q_yx=Σy_jx_jᵀ。统一加总并中心化，

\[
S_{xx}=Q_{xx}-s_xs_x^\top/n,\qquad
S_{yx}=Q_{yx}-s_ys_x^\top/n.
\tag{11}
\]

这些充分统计量可准确归并，不要求上传每条原始轨迹。和/均值的归一化、样本权重与 ridge 尺度必须一致。若只传局部中心化矩阵，还须加入组间均值项，不能简单相加。这里是等权版本，非等权要换成统一总权重。

混合不同状态 S 时，若各组 driver 均值为零且对应矩阵可逆，总体回归为

\[
Z_{\rm pool}=E[Z_S^{(h)}\Sigma_S]E[\Sigma_S]^{-1}.
\tag{12}
\]

它通常不是 E[Z_S^{(h)}]，更不是当前特定状态的 Z_t。组间 driver 均值不为零，还存在总协方差公式的组间项。多节点可以增加正确共同目标的信息量，不能修复条件分组错误、未知 driver、缺失控制方向或不同参数坐标混合。

## 7. 实现所需的明确对象

把此桥接用于实际 NDU 参数控制，需要固定：

1. 学习状态、时间步、driver 坐标、策略和条件分组。
2. 回归响应的实际含义、critic/未来回报来源与误差。
3. 声明过程上的时间正则性，以及匹配 h 的采样量、critic 精度和 ridge 尺度。
4. 共同语义下的统计量、总体矩阵、估计矩阵及真实线性残差。
5. 可识别 D=GN、固定状态掩码、保护约束内有限校正，以及实际任务收益与完整成本。

已有两宿主参数训练、真实分片消费者和 hidden 特征生成并未采集或验证这里的 NDU 条件过程。本附录完成理论连接与误差分解，不将既有功能资格改写为完整 NDU foundation 训练成功。
