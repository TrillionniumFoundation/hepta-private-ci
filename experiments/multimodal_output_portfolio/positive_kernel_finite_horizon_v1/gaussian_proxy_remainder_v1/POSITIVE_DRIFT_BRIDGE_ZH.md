# 正漂移 inf–sup 到 direct radial 的独立显式桥

本片沿 THEORY_ZH.md 的固定 d、m、b、Σ、Gaussian law 和 H。最强的桥仅需 u∈C_b²；一般 entropic 比较仍使用主稿的 C_b⁴。没有运行新的标量或多维案例。

## 1. 预先固定控制域，并覆盖实际 Z_h

选定非空紧集 A⊂R^m、B_L={β∈R^m:||β||≤L}。A 在所有比较中不随 u 改变；它包含全体被比较 continuation 的实际
\[
 Z_h=\Sigma^\top{\mathbb E}\nabla u(X_h).
\]
一个可检查的充分条件是事先固定 A 为半径 R_A≥sM_1 的闭球。仅检查当前点的 z_0∈A、而不控制实际 Z_h，不足以直接使用下面的有限 h 等式。

定义
\[
 Q_\beta={\mathbb E}u(X_h+h\Sigma\beta),
\]
\[
 S_P=\inf_{\alpha\in A}\sup_{\beta\in B_L}
       \{Q_\beta+h[H(\alpha)-\beta\cdot\alpha]\}.
\tag{B1}
\]
此处 α、β 是新正核路线的数学博弈控制，不是现有四模态预算份额或旧 actor。inf–sup 的顺序固定，不交换它们。

由于 H 是 L-Lipschitz，对每个 z∈A 有
\[
 \inf_{\alpha\in A}\sup_{\beta\in B_L}
 [H(\alpha)+\beta\cdot(z-\alpha)]
 =\inf_{\alpha\in A}[H(\alpha)+L\|z-\alpha\|]=H(z).
\tag{B2}
\]
下界来自 Lipschitz，取 α=z 得上界。控制集合保持固定；证明中用一个可行 α 并不意味着执行时根据 u 改写集合。

## 2. 不用两次生成元展开的二阶桥

在每个实际随机点 X_h，对位移 hΣβ 用带积分余项的 Taylor 公式：
\[
 Q_\beta-Q_0-h\beta\cdot Z_h
 =h^2{\mathbb E}\int_0^1(1-t)
  D^2u(X_h+th\Sigma\beta)[\Sigma\beta,\Sigma\beta]\,dt.
\tag{B3}
\]
线性项用的是完整 Gaussian 的精确 Stein 恒等式。故统一地
\[
 |Q_\beta-Q_0-h\beta\cdot Z_h|
 \le K_{\rm bridge}h^2,\qquad
 K_{\rm bridge}=\tfrac12s^2L^2M_2.
\tag{B4}
\]
对同一集合上的两个 payoff 表，先取 sup 再 inf 的结果之差不超过两个表的统一差。用 (B2) 把线性化表的值识别为 Q_0+hH(Z_h)=S_D，立即得
\[
 \boxed{|S_P-S_D|\le\tfrac12s^2L^2M_2\,h^2.}
\tag{B5}
\]
这个常数不含 M_3、M_4 或物理漂移 B；它不是把两个粗一致性界相加。只要全域二阶界和实际 Z_h 的覆盖成立，(B5) 对任意 h>0 都成立。其作为“小步二阶”界的用途不意味着有限 h 两算子相同。

若只有一般非空紧 A、未覆盖 Z_h，令 d_h=dist(Z_h,A)，同一证明给出
\[
 -K_{\rm bridge}h^2
 \le S_P-S_D
 \le K_{\rm bridge}h^2+2hLd_h.
\tag{B6}
\]
覆盖误差不能遗漏。若另证 z_0∈A，则 d_h≤K_Zh，可得到较松的二阶上界；本片主要接口选择更明确的全 R 球覆盖。

非恒定仿射 u 可在其独立的 Gaussian 可积域内令 M_2=0，得到精确桥；但这不证明仿射类在 F_h^{-1}、outer max 或多步递归下闭合。

## 3. 有限网格和算法平滑分开记账

令 A_Δ⊂A 是 δ_a 欧氏网格，B_Δ⊂B_L 是 δ_b 欧氏网格，sup_{α∈A}||α||≤R_A、||Z_h||≤R，且 Z_h∈A。对完整积分的网格值
\[
 S_{P,\Delta}=\min_{\alpha\in A_\Delta}\max_{\beta\in B_\Delta}
    [Q_\beta+h(H(\alpha)-\beta\cdot\alpha)]
\]
有
\[
 -K_{\rm bridge}h^2-h\delta_b(R+R_A)
 \le S_{P,\Delta}-S_D
 \le K_{\rm bridge}h^2+2hL\delta_a.
\tag{B7}
\]
证明：β 网格对线性支持函数的不足最多 δ_b||Z_h−α||；H(α)+L||Z_h−α||≥H(Z_h) 给左界。选离 Z_h 至多 δ_a 的 α 网格点，H 与支持函数各损失至多 Lδ_a，给右界。最后使用 (B4) 的统一余项。

可据此使用绝对 score 误差
\[
 \delta_{\rm grid}=h\max\{\delta_b(R+R_A),\,2L\delta_a\}.
\tag{B8}
\]
若不用真实覆盖，右侧另加 2hL dist(Z_h,A)。完整积分的正性保序不依赖覆盖，覆盖是与原 H 比较的条件。

标量情况下，只要 B_Δ 含 −L、L，任意线性支持函数的最大值已经精确，可把 (B7) 的 β 支持不足记为0。此时不是声称非线性 Q_β 的最大点一定在端点；它仍由共同 K_bridge h² 控制。一般维数的固定有限球面网格不具有这个自动性质。若其支持不足为固定非零量，(B8) 通常是 O(h)，不能宣称 O(h²)。足够条件是 δ_a、δ_b=O(h)，或提供更强的实际支持函数误差证书。

若对有限表先用未归一化 inner softmax 温度 θ_b>0，再用 outer softmin 温度 θ_a>0，Na、Nb 分别为固定非空网格大小，则
\[
 -\theta_a\log N_a
 \le S_{\rm soft}-S_{P,\Delta}
 \le\theta_b\log N_b.
\tag{B9}
\]
所以绝对误差是两侧量的最大值，不必把它们无条件相加。Na,Nb≥2 且采用已声明的算法温度 θ_a=h²/(100log Na)、θ_b=h²/(100log Nb) 时，此项≤h²/100。单点集合须单独取零平滑误差，不能除以 log1。算法平滑没有修改 entropic 风险参数 τ；F64 的下溢/积分误差不在实数 (B9) 内。


## 4. 正核的比较性质与 direct 的区别

对所有有界可测 u≤v，每个固定 (α,β) 都有 Q_β(u)≤Q_β(v)。同一集合上的 inf、sup 以及相同 additive payoff 保序。平移一个共同常数同样穿过完整正核和 inf–sup。因此 S_P、其固定有限网格版本均全域单调、sup-norm 1-Lipschitz；该结论不要求 u 光滑。

entropic S_E 也满足这些性质。共同外层 F_h^{-1} 把 Lipschitz 常数缩为不超过 1/(1+hρ)，固定后置费用不影响 continuation 灵敏度。

直接 S_D 在完整 Gaussian 下已有有界光滑负尾反例，并不自动保序。(B5) 是光滑类上的近似桥，不能将 S_P 的全函数比较性转移成 S_D 的精确比较性。若把 S_P 当误差传播的参照，就必须明确其新的固定控制问题；不能仍声称参照是未变的旧 direct 算子。

## 5. 同维正交协变，不扩大为任意因子或固定网格不变

本片始终固定 d×m 因子和 m 维噪声坐标。可以额外证明如下精确同维关系：取正交 O∈R^(m×m)，同时改成
\[
 \Sigma'=\Sigma O,\quad \alpha'=O^\top\alpha,\quad
 \beta'=O^\top\beta,\quad A'=O^\top A,\quad B'=O^\top B.
\]
Gaussian 旋转不变、Σ'β'=Σβ、H(α')=H(α)、β'·α'=β·α，故 (B1) 的两个值完全相同。有限网格也必须按同一 O 变换全部点，才能用这个逐项证明。

对于球形连续 A、B，旋转后的集合与原集合相同；对于固定未旋转的有限网格，一般没有这种精确等式。这里不声称任意不同列数的 Σ 因子分解、添加零噪声坐标或任意未联动网格的有限 h 算子都相同。常数使用 s、tr C 并不证明这些额外不变性。

Q 和 entropic 的完整 Gaussian 分布仅由均值、C 确定；本片没有因此忽略正漂移博弈的固定噪声坐标与域。若另一个因子/网格满足独立条件，只可先据各自一致性证明其共同连续生成元，不能把有限 h 的值直接等同。当前已有标量 R01 sign 实验也不替代多维解析或数值资格。

## 6. 固定求积与固定 Monte Carlo 不享有自动 Stein 恒等式

若用固定正归一词 (w_i,ξ_i) 定义
\[
 \widehat Q_\beta=\sum_iw_i u(X_i+h\Sigma\beta),\quad
 \widehat Z_{\rm moment}=h^{-1/2}\sum_iw_i u(X_i)\xi_i,
\]
位移 Taylor 的线性项实际是
\[
 \widetilde Z_{\rm grad}
 =\Sigma^\top\sum_iw_i\nabla u(X_i),
\]
一般不等于 \widehat Z_moment。因此复制 (B5) 时至少还需
\[
 hL\|\widehat Z_{\rm moment}-\widetilde Z_{\rm grad}\|
\tag{B10}
\]
和相应控制域覆盖。没有这个差的证书，固定点积分不能直接沿用完整 Gaussian 二阶桥。

例如标量两点 ξ=±1、w=1/2、x=b=0、Σ=1、u(y)=sin y，有
\[
 \widehat Z_{\rm moment}=\sin(\sqrt h)/\sqrt h,\qquad
 \widetilde Z_{\rm grad}=\cos(\sqrt h),
\]
它们通常不同。若固定样本的加权 ξ 均值非零，即使 u 是常数，moment 还会多出 u Σ_iw_iξ_i/√h，而梯度版本恒0。配对/矩匹配可能改善特定余项，但须另证，不由“Gaussian 采样”四字自动成立。

如采用独立完整积分证书：

- direct 的均值和 moment 误差可合成为 ε_Q+hLε_Z；
- positive 的统一 max_β |Q̂_β−Q_β|≤ε_P 穿过 inf–sup 后仍为 ε_P；
- entropic 若 A=P_he^{-u/τ} 与 Â 都≥a_min>0，则 score 差≤τ|Â−A|/a_min；若只证 A≥a_0、|Â−A|≤ε_A<a_0，可用 τε_A/(a_0−ε_A)。

这些是新的积分误差项，不是 (B5) 的余项。F64 下溢、舍入和固定样本路径对 Σ 的导数也需独立处理；完整积分的 Price 弱梯度不能冒称固定样本计算图的精确梯度。
