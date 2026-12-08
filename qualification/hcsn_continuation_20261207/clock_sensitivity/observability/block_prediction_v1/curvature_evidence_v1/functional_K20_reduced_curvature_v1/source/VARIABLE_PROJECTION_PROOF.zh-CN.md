# 固定目标的 variable projection：真实曲率与 75 维水平空间

这是对原 K20 目标的数学推导，不产生新候选、求解器运行或 future 结果。
实验依据是 `K20_RESULTS.zh-CN.md`：最终给定 B 的 A/C 梯度接近数值精度，
H 的 B 梯度仍明显存在。目标是判断交替求解慢是否与可诊断的局部耦合、
曲率或条件数有关；不是预先断言 Newton 会提高任务收益。

消去线性参数是已有 variable projection 方法，源于 Golub–Pereyra，
不是 Hepta 自动演化出的改进算子。O'Leary–Rust 区分完整残差 Jacobian
与省略项的近似；Borges 讨论 full-Newton。以下公式专门从本项目冻结目标
推导，保留原单位、mesh 与函数系数罚项。[1–3]

## 1. 完全相同的目标和维数

固定 d=28、k=3、P=8、o=4、n=512、m=256、κ=10、λ=1e−4。
Z_p 是原 fast 状态除共同 TRAIN 通道 RMS 后的 n×28 矩阵；S 为原两维
slow 状态。ΔZ_p、ΔS 是原两 dt 视图之差。目标 Y 使用原 q 单位，
所有尺度保持冻结。L_p=diag(d_p/c)，L_s=diag(d_s)，均严格正对角。

\[
 E=\sum_{p=1}^8 Z_pBA_p+SC-Y,\qquad
 E_m=\sum_{p=1}^8\Delta Z_pBA_p+\Delta SC,
\]
\[
 J(B,A,C)=\frac{\|E\|_F^2}{n}
  +\frac{\kappa\|E_m\|_F^2}{m}
  +\lambda\sum_p\|L_pBA_p\|_F^2
  +\lambda\|L_sC\|_F^2.
\]

将 A_1,…,A_8,C 纵向堆为 U∈R^(26×4)，u=vec_C(U)∈R^104；
b=vec_C(B)∈R^84。这里 vec_C 固定为行优先；后续 Kronecker 次序据此确定。
增广残差矩阵有 512+256+224+2=994 行、4 列：

\[
 r=\operatorname{vec}_C\begin{bmatrix}
 E/\sqrt n\\ \sqrt{\kappa/m}E_m\\
 \sqrt\lambda L_1BA_1\\\vdots\\\sqrt\lambda L_8BA_8\\
 \sqrt\lambda L_sC
 \end{bmatrix}\in\mathbb R^{3976},\qquad J=r^Tr.
\]

固定 B 时 r=G(B)u−t，G=a(B)⊗I_4，a 为原 A-block 的 994×26 增广设计。
这里的 t 只在数据行非零。诊断可以直接用已封完整残差，不重新解码标签。
标签所导出的残差运算仍计入监督计算。

若 B 满列秩，λ>0 且全部 L 正，则仅 penalty 子块已使 a 满列秩：
L_pBA_p=0 推出每个 A_p=0，L_sC=0 推出 C=0。
因此 K=GᵀG 正定，u*(B) 唯一，在满秩邻域平滑。λ>0 只保证这个
线性子问题的唯一性，不保证后面的非线性约化 Hessian 正定。

## 2. 真正的二阶交叉项

令 F=∂r/∂b∈R^(3976×84)，G=∂r/∂u∈R^(3976×104)。
对 D∈R^(28×3)，F vec_C(D) 的数据、mesh、fast penalty 分别为
ΣZ_pDA_p/√n、√(κ/m)ΣΔZ_pDA_p、√λ L_pDA_p；slow penalty 为零。
对 δu=(E_1,…,E_8,K_s)，Gδu 用 B E_p 与 S K_s 代入同一增广形式。

r 关于 b 或 u 单独均线性，但关于二者有双线性交叉项。
定义 M_{ij}=⟨r, ∂²r/(∂b_i∂u_j)⟩，M∈R^(84×104)。
它不是可随意丢弃的常量罚项。可直接用原残差写为

\[
 T_p=\frac{Z_p^TE}{n}+\frac{\kappa\Delta Z_p^TE_m}{m}
      +\lambda L_p^2BA_p\in\mathbb R^{28\times4},
\]
\[
 M_{(d,j),(p,\ell,o)}=\delta_{j\ell}(T_p)_{d,o},
 \qquad M_{\text{slow columns}}=0.
\]

其中 penalty 残差参与 T_p；数据误差小并不允许略掉 λ 项。
这也复现原解析梯度：G_Ap=2BᵀT_p，G_B=2ΣT_p A_pᵀ。

在任意固定 (b,u) 上，联合 Hessian 的各块是

\[
 H_{bb}=2F^TF,\quad H_{uu}=2G^TG=2K,\quad
 H_{bu}=2(F^TG+M),\quad H_{ub}=H_{bu}^T.
\]

这里没有纯 b 或纯 u 的 residual 二阶项，因为相应映射确实线性；
混合块必须保留 M。这与把整个联合模型直接做 Gauss–Newton 不同。

## 3. 消去最优读出的真实 Hessian

定义 f(B)=min_(A,C)J(B,A,C)，下式均在 u=u*(B) 处成立。
一阶条件 Gᵀr=0。对它隐式求导可得

\[
 \frac{\partial u^*}{\partial b}
   =-K^{-1}(G^TF+M^T),\qquad \nabla_b f=2F^Tr.
\]

因此真实约化 Hessian 是

\[
 \boxed{H_f=2F^TF-2(F^TG+M)K^{-1}(G^TF+M^T)}.
\]

即 H_bb−H_bu H_uu^−1 H_ub 的 Schur 补；系数 2 与 1/2 不能混用。
实现不用显式 normal-equation inverse；下一节给 QR 等价表达。
该矩阵可以不定，且任一局部谱都不是全局最优或未来风险证据。

### 三种容易被混为一谈的矩阵

设 P=GK^−1Gᵀ，F_⊥=(I−P)F。完整约化残差 Jacobian 为

\[
 J_r=F_\perp-GK^{-1}M^T.
\]

1. 联合 Gauss–Newton 后再消元：H_jointGN=2F_⊥ᵀF_⊥。
2. 完整约化残差的 Gauss–Newton：
   H_reducedGN=2J_rᵀJ_r=2F_⊥ᵀF_⊥+2MK^−1Mᵀ。
3. 真正 H_f：

\[
 H_f=H_{\rm jointGN}
 -2\{F^TGK^{-1}M^T+MK^{-1}G^TF+MK^{-1}M^T\}.
\]

前两者正半定，第三者未必。M=0 时三者相等；即使数据残差不大，
penalty 残差和 K 的条件数也会放大差异，不能提前套“小残差”结论。

## 4. GL(3) gauge：非驻点的 ambient 负曲率陷阱

对任意可逆 3×3 矩阵 V，BA_p=(BV)(V^−1A_p)，C 不变，故
f(BV)=f(B)。对所有 V 微分得到 BᵀG_B=0。
在尚未消去 u 的有限精度参数上，只能使用完整恒等式
BᵀG_B=ΣG_Ap A_pᵀ；原 A 梯度并非机器严格零。

更强的梯度变换是 G_B(BV)=G_B(B)V^−T。令 V=I+tK_0：

\[
 \boxed{H_f[ B K_0 ]=-G_B K_0^T}.
\]

因此非驻点 G_B≠0 时，9 个 GL gauge 方向不必是 ambient Hessian
的零向量。纯 vertical 二次型为零，但 horizontal–vertical 交叉项可非零；
ambient 84 维 Hessian 可因此出现负特征值。不能据其负谱宣称目标存在
有意义的逃离鞍点方向，更不能宣称已找到更优候选。只有联合驻点才会
由上述式子得到这些 vertical 方向的零作用。

## 5. 固定局部 chart 与移动水平空间

在 BᵀB=I 的代表上，水平方向为 BᵀD=0。令 Q_⊥∈R^(28×25)
为其正交补，D=Q_⊥X，X∈R^(25×3)，共 75 维；
T=Q_⊥⊗I_3∈R^(84×75) 是行优先向量化的正交映射。

固定当前 B,Q_⊥ 的局部图 φ(X)=f(B+Q_⊥X)。任何附近 X 均可 QR
或 polar 正交化，且由 GL 不变性 φ 不变。polar 曲线的二阶加速度
−B XᵀX 是 vertical，与 G_B 的配对为零。因此在原点

\[
 g_h=T^T\operatorname{vec}_C(G_B),\qquad
 \boxed{H_h=T^TH_fT\in\mathbb R^{75\times75}}.
\]

这个等式不是忽视 moving projector。设 P_B=I−BBᵀ，投影梯度的导数是

\[
 D(P_BG_B)[D]=P_BH_f[D]-D B^TG_B-BD^TG_B.
\]

再投影到水平空间，最后一项消失；中间项仅在精确 BᵀG_B=0 时消失。
所以真实 reduced 问题的 Grassmann Hessian 是 P_B H_f[D]。
若拿未充分消去 u 的点，不能把其非零 BᵀG_B 直接抹掉。
诊断须报告原 A/C 正规方程残差与 gauge 误差，保留近似终点边界。

另一正交补 Q_⊥O 只使 H_h 正交合同变换，谱不变。跨不同 B 比较梯度时，
重新生成的 Q_⊥ 通常旋转，必须 transport；不能对不同 chart 的 75 维坐标
直接相减当 Hessian。本次只在每个原 K20 终点计算，不沿路径换点或做差分。

## 6. 用 QR 计算，不平方条件数来解方程

令 a=Q_aR_a 为薄 QR；\bar Q=Q_a⊗I_4，\bar R=R_a⊗I_4，
G=\bar Q\bar R。定义 C_F=\bar QᵀF、D_M=M\bar R^−1；
通过解 \bar Rᵀ D_Mᵀ=Mᵀ 得到 D_M，不显式求逆。

\[
 F_\perp=F-\bar Q C_F,\quad
 H_{\rm jointGN}=2F_\perp^TF_\perp,
\]
\[
 H_{\rm reducedGN}=H_{\rm jointGN}+2D_MD_M^T,
\]
\[
 H_f=H_{\rm jointGN}
   -2(C_F^TD_M^T+D_MC_F+D_MD_M^T).
\]

同时 J_r=F_⊥−\bar Q D_Mᵀ，可独立交叉检查 reducedGN=2J_rᵀJ_r。
Schur 式的另一个可审核实现为
2FᵀF−2(C_Fᵀ+D_M)(C_F+D_Mᵀ)。两式差值只用于数值一致性检查，
不是更改目标或为不定矩阵裁剪特征值。

## 7. 已保存 A/C 只是数值近似最优

设原终点为 \hat u，e=Gᵀr(\hat u)。在精确算术下

\[
 \|\hat u-u^*\|_2\le \|e\|_2/\sigma_{\min}(G)^2.
\]

该界用原 residual/gradient 与设计谱，只估计误差，不产生新的 u*。
数值计算的 σ_min 与 e 本身不带区间认证，须同时报告而不称机器严格界。
若要给曲率污染一个保守量级，令

\[
 L^2=ok\{\sum_p\|Z_p\|_F^2/n
 +\kappa\sum_p\|\Delta Z_p\|_F^2/m
 +\lambda\sum_p\|L_p\|_F^2\}.
\]

这是 Σ_i‖∂G/∂b_i‖_F²。取 ε_u 为上界，则
ε_F=Lε_u，ε_M=L‖G‖₂ε_u，ε_N=ε_F‖G‖₂+ε_M，
N=FᵀG+M，得到原点 exact-Hessian 差的保守上界

\[
 \varepsilon_H\le
 2(2\|\hat F\|_2\varepsilon_F+\varepsilon_F^2)
 +\frac{2}{\sigma_{\min}(G)^2}
  (2\|\hat N\|_2\varepsilon_N+\varepsilon_N^2).
\]

可以用 Frobenius 范数上界替代两个算子范数，减少诊断分解。
这个界可能很宽；若宽过待解释的特征值，应明确其符号未获得稳健认证，
不重新拟合线性块、调 λ 或挑更有利的误差标准来制造正定结论。

## 8. 能与不能支持的结论

H_h 的谱、残差修正大小、梯度在谱方向上的分量，可区分局部强耦合/
病态方向与近似曲率遗漏。它们只是给后续可预注册求解器设计提供依据。
非驻点的任何正谱都不是收敛证明；负谱不是已经采用的下降步骤；
rank3 模型的局部最优、全局最优、任务风险及新 future 效益彼此不同。
普通模型必须使用同一完整诊断和将来同一优化程序/总成本。

## 一手文献（检索核对 2026-12-08）

1. Golub, G. H. & Pereyra, V. (1973), *The Differentiation of Pseudo-Inverses
   and Nonlinear Least Squares Problems Whose Variables Separate*, SIAM J.
   Numerical Analysis 10(2), 413–432. DOI: https://doi.org/10.1137/0710036 。
   出版方摘要说明分离线性参数与固定秩邻域导数；未将其泛化为全局最优保证。
2. O'Leary, D. P. & Rust, B. W., *Variable Projection for Nonlinear Least Squares
   Problems*, 作者稿 https://www.cs.umd.edu/~oleary/software/varpro.pdf ，
   DOI: https://doi.org/10.1007/s10589-012-9492-9 。本报告使用作者稿的
   variable projection/Jacobian 区分；不依赖 NIST 网页不一致的期刊栏。
3. Borges, C. F. (2009), *A full-Newton approach to separable nonlinear least
   squares problems and its application to discrete least squares rational
   approximation*, ETNA 35, 57–68，出版方
   https://etna.ricam.oeaw.ac.at/volumes/2001-2010/vol35/abstract.php?pages=57-68 。
   其算例收益不构成 Hepta 目标的实测收益。
