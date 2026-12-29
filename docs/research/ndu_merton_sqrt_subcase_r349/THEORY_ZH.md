# 固定局部 jet 下的线性收益—平方根风险解析子问题

状态：独立 SOURCE_ONLY 数学增量。未运行候选、求解器、数值参考、模型、H 或普通 Git ref。前一连续极限包及其 24 式保持不变。

## 0. 严格限定的优化对象

研究
\[
 J(w)=b^\top w-\beta\{\sqrt{1+w^\top Qw}-1\},\qquad
 \beta\ge0,\quad Q=Q^\top\succeq0.                    \tag{M1}
\]
这里 b、Q、β 是同一物理状态、同一公开条件 law 和同一固定 value jet 产生的系数。漂移的线性收益和已声明的线性费用须全部进入 b；不依赖 w 的项可以留在报告中而不影响本子问题的 argmax。

只有在控制引起的生成元 Hessian 项不依赖 w，或已经明确改成移除该项的另一局部 profile 时，原 HJB 的局部优化才可归到 (M1)。通常
\[
 \tfrac12\operatorname{tr}(\sigma(w)\sigma(w)^\top D^2V)
\]
依赖 w，不能删除。若 \(\sigma(w)=\sum_iw_i\sigma_i\)，则 \(Q_{ij}=(\sigma_i^\top DV)^\top(\sigma_j^\top DV)\)，必须保留全部交叉项。存在固定噪声偏置时风险一般是 \(\sqrt{1+\|a+Gw\|^2}\)，也不直接等于 (M1)。

若 ρ、λ、clock 或费用规则随 w 改变，相关项也必须保留；只有被证明为常数或线性的部分才可分别略去或并入 b。若把本式用作离散 backup 的右端优化，各控制还必须共用同一个递增 H；控制依赖的 H_w^{-1} 一般不能按同一 argmax 转换。

“类 Merton”只描述局部解析分配结构；本稿没有给原多阶段网络、真实多模态生成器或受控扩散的全局解析解。

## 1. 无约束、Q 正定：完整分类

先设 Q≻0、β>0，令
\[
 q=b^\top Q^{-1}b,\quad r=q/\beta^2,\quad
 x=Q^{1/2}w,\quad c=Q^{-1/2}b.
\]
则 \(\|c\|^2=q\)。对固定 \(\|x\|=t\)，Cauchy–Schwarz 给 \(c^\top x\le\sqrt q\,t\)，且 b≠0 时取同向等号。问题归为
\[
 f(t)=\sqrt q\,t-\beta(\sqrt{1+t^2}-1),\qquad t\ge0,
\]
\[
 f'(t)=\sqrt q-\frac{\beta t}{\sqrt{1+t^2}},\qquad
 f''(t)=-\frac{\beta}{(1+t^2)^{3/2}}<0.
\]

### 1.1 q<β²：唯一有限解

若 b=0，则唯一解 w*=0、值为0。其余 q<β² 时解一阶方程得
\[
 \boxed{w^*=\frac{Q^{-1}b}{\sqrt{\beta^2-q}},\qquad
 V^*=\beta-\sqrt{\beta^2-q}.}                          \tag{M2}
\]
该式也覆盖 b=0。严格凹性保证唯一性。

### 1.2 q=β²、β>0：上确界为 β，但不取得

此时 b≠0。对有限 t，
\[
 f(t)=\beta[1+t-\sqrt{1+t^2}]<\beta,
\]
而 t→∞ 时 f(t)→β。故 supremum=β，不存在有限最大化点。返回一个很大的 w 并非找到最优解；若原任务要求有限预算，该无约束序列本来就不合法。

### 1.3 q>β²：无界

沿 c 方向 \(f(t)=(\sqrt q-\beta)t+\beta+o(1)\to+\infty\)。不能将二次替代模型的有限解当原风险问题的解。

### 1.4 β=0 必须单列

此时 J(w)=bᵀw，与 Q 无关。无约束域上：

- b=0：最优值0，所有 w 都最优；
- b≠0：上确界为 +∞。

所以“q=β² 时不取得”必须附 β>0；β=0、b=0 是明确例外。β<0 不属于声明风险域，本稿不将它解释为风险规避问题。

## 2. Q 奇异：先检验 range，再使用伪逆

设 Q≥0，可取正交分解 \(w=w_R+w_N\)，其中 \(w_N\in\ker Q\)。若 b 在 \(\ker Q\) 上有非零投影 b_N，沿 \(w=t b_N\) 风险为0、线性收益为 \(t\|b_N\|^2\)，对任何 β≥0 都无界。

因此无约束有限值的必要条件是
\[
 b\perp\ker Q,\quad\text{即 } b\in\operatorname{Range}Q. \tag{M3}
\]
不能只算伪逆 q 而略去这条检查。例：Q=diag(1,0)、b=(0,1)、β=1 时，\(b^\top Q^\dagger b=0\)，但沿第二坐标收益无界。

当 β>0 且 (M3) 成立，令 \(q=b^\top Q^\dagger b\)。在正特征子空间复用上一节：

- q<β²：值仍为 \(\beta-\sqrt{\beta^2-q}\)，全部最大化点为
  \[
  w^*=\frac{Q^\dagger b}{\sqrt{\beta^2-q}}+v,\quad v\in\ker Q.
  \tag{M4}
  \]
- q=β²>0：上确界 β，不由有限 w 取得；
- q>β²：无界。

Q=0、b=0 时风险恒为0，所有 w 最优；(M4) 的 nullspace 形式也表达了这个退化情况。β=0 仍按 §1.4 分类。

若 Q 不是半正定，(M1) 可能在部分 w 上根本没有实数值，也不再是这里的凸风险结构；不能以伪逆、裁剪负特征值或只检查当前点的根号非负来继承本稿结论。

## 3. 紧凸预算域：存在、KKT 与完整支持 gap

令 K 非空、紧、凸；真实约束直接作用于 w，不能先求无约束解再默默修改它。J 连续且凹，所以最大值取得。β>0、Q≻0 时严格凹，最大化点唯一；PSD 或 β=0 时一般不保证唯一。无约束问题无界并不意味着紧预算问题无界。

写
\[
 s(w)=\sqrt{1+w^\top Qw},\quad
 g(w)=\nabla J(w)=b-\frac{\beta Qw}{s(w)}.              \tag{M5}
\]
由于 s≥1，即使 Q 奇异或 w=0 也没有除零。定义
\(N_K(w)=\{n:n^\top(v-w)\le0,\ \forall v\in K\}\)。凹优化的一阶充要条件为
\[
 w^*\in K,\qquad g(w^*)\in N_K(w^*).                  \tag{M6}
\]
对多面体 \(K=\{w\ge0,Aw\le d\}\)，正规锥表示给出
\[
 b-\beta Qw/s=A^\top\lambda-\nu,\quad
 \lambda,\nu\ge0,\quad
 \lambda^\top(d-Aw)=0,\quad \nu^\top w=0,              \tag{M7}
\]
连同真实可行性。一般非线性约束要另查其正规锥／约束资格，不能只照抄乘子式。

对任意可行 w，完整 support gap 是
\[
 \Gamma_K(w)=\sup_{v\in K}g(w)^\top(v-w)\ge0,\qquad
 0\le V_K^*-J(w)\le\Gamma_K(w).                       \tag{M8}
\]
若 \(K_B=\{w\ge0,\mathbf1^\top w\le B\}\)、B≥0，则
\[
 \Gamma_{K_B}(w)=B\max(0,g_1,\ldots,g_d)-g^\top w.      \tag{M9}
\]
二控制时它恰对应三个全部合法顶点；不能删掉原点或只算当前 support 内的顶点。机器实现需同时包围带正负方向的内积，而不是把所有坐标一律替成梯度上端。

若 β>0、Q≻0，且在 K 上已证 \(w^\top Qw\le A\)，则
\[
 -D^2J(w)=\beta\left(\frac Qs-\frac{Qww^\top Q}{s^3}\right)
 \succeq \frac{\beta}{(1+A)^{3/2}}Q
 \succeq\mu_K I,\qquad
 \mu_K=\frac{\beta\lambda_{\min}(Q)}{(1+A)^{3/2}}>0.    \tag{M10}
\]
证明用 \((v^\top Qw)^2\le(v^\top Qv)(w^\top Qw)\)。再由强反单调和 (M6)，令 d=w*−w，
\[
 g(w)^\top d\ge\mu_K\|d\|^2+g(w^*)^\top d
 \ge\mu_K\|d\|^2.
\]
故
\[
 \|w-w^*\|^2\le\Gamma_K(w)/\mu_K.                     \tag{M11}
\]
这里无需额外因子2；但若只有一个目标值 gap 上界而非 support gap，通常只能用 \(\|w-w^*\|^2\le2\,gap/\mu_K\)。PSD 没有正 Euclidean μ 时仍有 (M8)，不能填一个正距离常数。

### 3.1 一个预算 simplex 的活动集解析式

对 β>0、Q≻0、B>0，设非空正坐标集合为 S。预算乘子 λ 满足
\[
 w_S=\frac{Q_{SS}^{-1}(b_S-\lambda\mathbf1)}
 {\sqrt{\beta^2-(b_S-\lambda\mathbf1)^\top
 Q_{SS}^{-1}(b_S-\lambda\mathbf1)}},\qquad w_{S^c}=0.  \tag{M12}
\]
必须验证分母严格正、w_S>0、总预算及全部 inactive 梯度 \(g_i\le\lambda\)。非活动预算要求 λ=0；预算恰好饱和的接缝也可有 λ=0，不能因此拒绝。它仍须通过全部条件。

若预算活动，令
\[
 U=\mathbf1^\top Q_{SS}^{-1}\mathbf1>0,\quad
 V=\mathbf1^\top Q_{SS}^{-1}b_S,\quad
 W=b_S^\top Q_{SS}^{-1}b_S,\quad
 D=\beta^2-W+V^2/U.
\]
由 \(\mathbf1^\top w_S=B\)，有限内点支撑要求 D>0，并有
\[
 \Delta=\sqrt{\frac{UD}{U+B^2}},\qquad
 \lambda=\frac{V-B\Delta}{U},\qquad
 w_S=\frac{Q_{SS}^{-1}(b_S-\lambda\mathbf1)}{\Delta}.   \tag{M13}
\]
推导：令 t=V−λU>0，则分母平方为 D−t²/U，预算式给 t=B√(D−t²/U)，解得 t=BΔ。结果还必须 λ≥0，并通过 (M7) 的所有坐标检查；否则该 support 不是解。空支撑 w=0、B=0 和 β=0 另按原条件处理。在固定小维数可有限枚举 support，但此处只给解析设计，没有执行枚举或发布 solver。

不能使用逐坐标裁剪代替这些门。例：Q=[[2,1],[1,2]]、b=(1,0)、β=2、B=1。无约束解为 \((2,-1)/\sqrt{30}\)；裁剪后为 \((2/\sqrt{30},0)\)。真正 simplex 最优解为 \((1/\sqrt{14},0)\)：其第一梯度为0、第二梯度为−1/2，预算不活动，故满足 KKT。二者不同，且都有限可行。这个反例完全是精确代数。

## 4. 凸对偶与可核 primal–dual gap

取任意实因子 L，使 Q=LᵀL；它是数学分解，未声称已有原生 factorization。定义
\[
 \psi_\beta(z)=\beta(\sqrt{1+\|z\|^2}-1).
\]
其凸共轭为
\[
 \psi_\beta^*(v)=
 \begin{cases}
 \beta-\sqrt{\beta^2-\|v\|^2},&\|v\|\le\beta,\\
 +\infty,&\|v\|>\beta.
 \end{cases}                                         \tag{M14}
\]
β=0 时本式表示只在 v=0 取0。β>0 的证明同 §1 的一维径向化；边界 \(\|v\|=\beta\) 的共轭值 β 是不取得的 supremum，仍是合法共轭值。

令 \(\sigma_K(c)=\max_{w\in K}c^\top w\)。紧凸 K 的对偶是
\[
 \boxed{
 V_K^*=\min_{\|v\|\le\beta}
 \left\{\sigma_K(b-L^\top v)+\beta-\sqrt{\beta^2-\|v\|^2}\right\}.
 }                                                    \tag{M15}
\]
可直接证明强对偶，无需假定内点：Fenchel 不等式给每个 v 的上界。取已存在的 primal 最优 w*，
\[
 v^*=\frac{\beta Lw^*}{s(w^*)},\qquad
 b-L^\top v^*=g(w^*)\in N_K(w^*).
\]
所以 support 在 w* 取等号；同时 v* 是 ψ 在 Lw* 的梯度，Fenchel 也取等号，遂得到 (M15) 和 dual attainment。β=0 时 v*=0，退化为线性 support 最大值，结论仍成立。

对任意 primal 可行 w 和 dual 可行 v，完整 dual gap 分解为
\[
 D_K(v)-J(w)=
 [\sigma_K(b-L^\top v)-(b-L^\top v)^\top w]
 +[\psi_\beta(Lw)+\psi_\beta^*(v)-v^\top Lw]\ge0.       \tag{M16}
\]
两项各自非负。特别地，取同一次 w 上的
\(v=\beta Lw/s(w)\)，第二项精确为零，第一项恰为
\[
 D_K(v)-J(w)=\Gamma_K(w).                              \tag{M17}
\]
因此现有完整 support-gap 门可以作为这类解析候选的最终接纳上界；只报告闭式 w 或 q<β² 并不能代替可行性和 gap。

对无约束域，support 有限当且仅当 \(L^\top v=b\)。Q≻0 时该 v 的范数平方为 q；PSD 时最小范数解存在当且仅当 b∈Range Q，其范数平方仍为 \(b^\top Q^\dagger b\)。于是 dual 也完整解释 q<、=、>β² 的三种状态：边界可有有限 dual 最优，却没有有限 primal 最大化点。

### 多面体乘子对偶

对 \(K=\{w\ge0,Aw\le d\}\)，令 \(c=b-A^\top\lambda+\nu\)。等价乘子上界为
\[
 \inf_{\lambda,\nu\ge0}
 \left\{d^\top\lambda+\beta-\sqrt{\beta^2-c^\top Q^\dagger c}\right\},
 \quad c\in\operatorname{Range}Q,\quad
 c^\top Q^\dagger c\le\beta^2.                         \tag{M18}
\]
不可删去 range 条件。由 (M7) 的最优乘子与 Fenchel 等号，非空紧多面体达到同一 primal 值。β=0 时条件强制 c=0，得到普通线性规划对偶；没有用 0 作除数。

## 5. 与二次替代的差异：值差和实际 regret 必须分开

二次替代是
\[
 J_2(w)=b^\top w-\frac\beta2w^\top Qw.
\]
对 Q≻0、β>0，其无约束解
\[
 w_2=Q^{-1}b/\beta,\qquad V_2=q/(2\beta)              \tag{M19}
\]
总是有限；这并不保证原平方根风险也有有限解。

先在原模型有限解域 r=q/β²<1 比较。由 (M2)，
\[
 w^*=\frac{w_2}{\sqrt{1-r}},\qquad
 V^*=\beta(1-\sqrt{1-r}),\quad V_2=\beta r/2.          \tag{M20}
\]
两最优值是不同目标的值，其差为
\[
 V^*-V_2=\frac{\beta r^2}{2(1+\sqrt{1-r})^2}.           \tag{M21}
\]
它不是在原目标下部署 w₂ 的 regret。后者必须把 w₂ 代回原 J：
\[
 J(w_2)=\beta(1+r-\sqrt{1+r}),
\]
\[
 \boxed{V^*-J(w_2)=
 \beta[\sqrt{1+r}-\sqrt{1-r}-r].}                     \tag{M22}
\]
令 \(S(r)=\sqrt{1+r}+\sqrt{1-r}\)，两次有理化给出
\[
 V^*-J(w_2)=
 \frac{2\beta r^3}
 {S(r)(2+S(r))(1+\sqrt{1-r^2})}.                      \tag{M23}
\]
这在 r=0 时精确为0，不需要数值展开。对事前固定 \(0\le r\le r_0<1\)，
\[
 0\le V^*-J(w_2)\le
 \frac{2\beta r^3}
 {S(r_0)(2+S(r_0))(1+\sqrt{1-r_0^2})}.
 \tag{M24}
\]
分母随 r 非增，故上界成立。小 r 时 (M21) 为 βr²/8 的首项，而原目标 regret 为 βr³/8 的首项；必须保留这两个量的区别。

若 b≠0，还可在 Q 范数中给精确相对控制误差：
\[
 \frac{\|w^*-w_2\|_Q}{\|w^*\|_Q}=1-\sqrt{1-r}
 =\frac r{1+\sqrt{1-r}},
\]
\[
 \frac{\|w^*-w_2\|_Q}{\|w_2\|_Q}
 =\frac1{\sqrt{1-r}}-1.                               \tag{M25}
\]
b=0 时两点都为0，绝对误差为0，不使用 0/0 的相对式。Euclidean 上界另用真实 \(\lambda_{\min}(Q)>0\) 转换。

当 r→1，原最优控制范数发散。虽然最优值有有限极限，控制近似及浮点稳定性不再由“小风险”口号保证；r=1 仅有 supremum，r>1 原问题无界。一个实用数学前件应是事前证明 r≤r₀<1，而不是看到结果后调整 β、预算或接受阈值。

## 6. 紧预算下二次替代的可靠误差

对同一个紧凸 K、同一个 b/Q/β，假设已证
\(0\le w^\top Qw\le A\) 对全部 w∈K 成立。逐点差为
\[
 \Delta(w)=J(w)-J_2(w)
 =\frac{\beta(w^\top Qw)^2}
 {2(1+\sqrt{1+w^\top Qw})^2}\in[0,E_A],
\]
\[
 E_A=\beta\{A/2-(\sqrt{1+A}-1)\}
 =\frac{\beta A^2}{2(1+\sqrt{1+A})^2}\le\beta A^2/8.   \tag{M26}
\]
差函数关于 x=wᵀQw 的导数是 \(\tfrac12-1/(2\sqrt{1+x})\ge0\)，所以使用统一 A 合法。因此
\[
 0\le V_K^*-V_{2,K}^*\le E_A.
\]
若 w₂,K 是受限二次问题的真实最优点，则它在原目标下的 regret 满足
\[
 0\le V_K^*-J(w_{2,K})\le E_A-\Delta(w_{2,K})\le E_A. \tag{M27}
\]
这是单边模型误差，所以不需要机械加成 2E_A。若只有二次问题的已验证全局 gap γ₂，则相同证明给
\(\gamma_2+E_A-\Delta(w)\)；γ₂ 不能由未经证明的局部梯度范数代替。β=0 时两个目标完全相同，E_A=0。

还可用真实二次 KKT 给一个局部残差界。若 Q≻0、β>0，w₂ 是受限二次问题最优点，记
\[
 d_g=\nabla J(w_2)-\nabla J_2(w_2)
 =\beta Qw_2(1-1/s(w_2)).
\]
由 \(\nabla J_2(w_2)\in N_K(w_2)\)、原目标在 K 上的强凹常数 μ_K，
\[
 \|w_2-w^*\|\le\|d_g\|/\mu_K,\qquad
 V_K^*-J(w_2)\le\|d_g\|^2/(2\mu_K).                  \tag{M28}
\]
第一式由强反单调和两端 KKT 得出；第二式由
\(J(v)-J(w_2)\le d_g^\top(v-w_2)-(\mu_K/2)\|v-w_2\|^2\)
取上界得出。可与 (M27) 取 min。若 A 小，则
\(1-1/\sqrt{1+x}\le x/2\) 给
\(\|d_g\|\le\beta\|Qw_2\|A/2\)。
但 μ_K 含真实最小特征值，不能在病态 Q 或 PSD 零曲率方向上冒称小控制误差。

这类误差只比较同一有限局部目标的两种风险形式。它不消除原 PDE 的 jet 误差、条件律误差、外部目标误差或训练梯度误差。

## 7. 为什么通常的 controlled Hessian 项不能删

取单状态局部 jet \(V_x=1,V_{xx}=-2\gamma\)，控制漂移 \(b_{\rm phys}(w)=w/2\)，扩散 σ(w)=w，β=1，其余 w 独立项略去。完整局部目标为
\[
 \mathcal H(w)=w/2-\gamma w^2-(\sqrt{1+w^2}-1).        \tag{M29}
\]
若删掉 Hessian 项，会由 (M2) 给 \(w_0=1/\sqrt3\)。但完整目标在此点的导数是
\[
 \mathcal H'(w_0)=-2\gamma/\sqrt3.
\]
γ>0 时它不是最优点；γ<0 时完整目标甚至沿大 |w| 无界，而删项模型仍有有限解。这个反例直接来自同一生成元，不是另一组随机实验。

所以能合法使用 (M1) 的例子是固定 affine value jet（Hessian 为零），或其他已经证明控制相关二阶收缩项为常数的结构。若明确另设移除 Hessian 的近似 profile，必须保存模型差异及可靠误差，不能继续称原问题已被解析求解。对偏置噪声、非线性费用或控制依赖的 law／jet，也需要从完整目标重新推导。

## 8. 可实现边界与未来接纳合同

本稿可减少一个固定小维局部 planner 的搜索，但并未执行任何速度／净收益比较。

1. 先绑定同一上下文的 b、Q、β、真实预算 K、clock、目标和 jet；Q 必须来自完整协方差，且记录实际对称／PSD／PD 证据。不能为了让公式可用而修改负特征值。
2. 无约束域先分支处理 β=0、range、q<／=／>β²。机器区间跨越 β² 时应报告边界未定，不能以近似浮点相等或扩大容差选择有利分支。
3. 只有无约束闭式点真实属于 K，才可以直接作为受限解。PSD 时还应区分整个 nullspace 最优家族与其最小范数代表，不能因后者不可行就断言 K 中没有全局最优家族成员。否则使用完整 KKT／活动集条件；固定二控制 simplex 可按 (M12)–(M13) 准备有限候选，最终仍核所有三个顶点的 support gap。
4. 所有求逆／线性方程／伪逆／平方根／点积和读写都是真实工作。已有原生叶只能在它们原 ABI 和范围内复用；本稿没有新 ABI、没有原生 factor/sqrt/求解器资格。代数式不是零成本路径。
5. 数值接纳至少需要严格可行性、原目标值及完整梯度的可靠误差包围、全 support 或 primal–dual gap 上界。若报距离，还需 μ_K 的真实正下界。不能把最优点处的局部曲率当无约束全空间的统一 μ。
6. q 接近 β² 时分母变小、控制放大，数值与物理预算均敏感。所有阈值／允许域在实际运行前冻结；失败、退化、unbounded、unattained 与拒绝结果完整保留。
7. planner 净收益还要扣真实执行时间、费用和信息变化。即使解析规划更快，也不能据本文就认定全系统 NDU 净改善。下一次实际实验应另立身份、保留原科学菜单，不能重标既有结果。
8. 该局部最优值不自动成为可微的全局训练目标。若 b/Q/β 随共享 encoder 或生成参数改变，仍需同一完整 objective 的直接导数、活动集／并列处理及已证明的 envelope 前件。

## 9. 来源与本轮执行边界

本稿 (M1)–(M29) 均为本轮纸面推导，无新数值入口。条件性对偶和误差公式由文内原式直接证明，不把它们归为历史 Merton 文献中的原多模态结论。

前驱是原 scaled-sqrt 连续极限完整稿：Git blob b5d2c3a584e5c82dd0d61cf38478a67d00894bb1，33,200 B，SHA256 32f07149d8c95d776cdff663eec5423cee34c75e7dba8589c853bfbf116ccddb；完整来源包 2c3b25fc693b19fa0f34300e305f17af2d5cf8a0。该前驱不变。

独立同行仅纸面核对 (M2)、(M22)–(M23)、(M15)–(M17) 的指定公式，未读本轮完整稿，不提升为全稿接受。0 H、0模型／采样／求根／优化／编译、0普通ref。
