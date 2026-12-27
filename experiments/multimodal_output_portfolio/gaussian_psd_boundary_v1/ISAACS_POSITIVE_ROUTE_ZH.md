# 保留原径向 Hamiltonian 的另一条正核路线

本附注不改变固定八案，不增加运行，也不替换现有 native C0。它与条件 entropic 路线不同：后者改变风险生成元；本片通过增加一对数学控制，保留小步 Hamiltonian。

## 1. Lipschitz 的 inf–sup 表示

令 H(z)=-νtanh²‖z‖，ν≥0。由 max_{s∈[0,1]}2s(1-s²)=4/(3√3)，H 全局 L=4ν/(3√3) Lipschitz。对 ν>0，
\[
 H(z)=\inf_{\alpha\in\mathbb R^m}
       \sup_{\|v\|\le L}\{v\cdot z+H(\alpha)-v\cdot\alpha\}. \tag{1}
\]
内层是 H(α)+L‖z-α‖。Lipschitz 性使它不小于 H(z)，取 α=z 达到相等。ν=0 时两边恒0。

若事前固定紧集 A 含所需的全部 z，则可把外层限制为 α∈A。不能把 A 设成一个没有证据覆盖真实 z 的小集合后仍声称精确表示。一般 z∉A 时只得到
\[
 0\le H_A(z)-H(z)\le2L\,\mathrm{dist}(z,A)
\]
（取最近点；A非空紧致）。这里的 inf–sup 次序不可随意交换；H 并无所需全局凹凸结构保证一般 minimax 等价。

## 2. 正 Gaussian 漂移核

固定 A、B={v:‖v‖≤L}，定义
\[
 {\cal G}_hu(x)=
 \inf_{\alpha\in A}\sup_{v\in B}
 \left\{\mathbb E\,u(x+hb_{\rm phys}+h\Sigma v+\sqrt h\Sigma\xi)
       +h[H(\alpha)-v\cdot\alpha+\ell]\right\}. \tag{2}
\]
再用 F_h^{-1}({\cal G}_hu) 后扣 c_h，费用保持原声明位置。

每个 (α,v) 项是固定正概率核加固定现金项，因此对有界可测 u 全域单调、1-Lipschitz。对同一固定控制域取 sup、inf 保持这两条性质；F_h^{-1} 后的 Lipschitz 常数≤1/(1+βh)。这不依赖尾部截断或有限支持 CFL。

**限制：** A、B 和现金项必须在 u 的比较中保持不变。若用当前估计梯度或网络输出自适应改变控制域，不能忽略该依赖而沿用比较/反传结论。这些 α、v 是引入的数学博弈控制，不是现有四模态资源份额或原 actor 参数。

## 3. 小步一致性，而非有限 h 等价

若 u∈C_b⁴、b_phys、Σ、A、B 有统一界，则对所有 α,v，
\[
 \mathbb E u(x+hb_{\rm phys}+h\Sigma v+\sqrt h\Sigma\xi)
 =u+h[b_{\rm phys}\cdot\nabla u+\tfrac12C:\nabla^2u
             +v\cdot\Sigma^\top\nabla u]+O(h^2), \tag{3}
\]
余项在控制域上一致。若 z=Σᵀ∇u(x)∈A，(1)–(3) 给出
\[
 {\cal G}_hu=u+h[b_{\rm phys}\cdot\nabla u+\tfrac12C:\nabla^2u
                   +H(\Sigma^\top\nabla u)+\ell]+O(h^2).
\]
外层产生同样的 -βu-κu³；若 c_h=hk，再产生 -k。它保留原径向 tanh² Hamiltonian 的一致极限，不等于有限 h 的 Q−νh tanh²‖E[uξ]/√h‖。

梯度覆盖可以由独立证明的 ‖Σ‖≤S、‖∇u‖≤M 推得 A 取半径 SM 的球。该保证针对经典精确解或明确函数类；不因数值函数取了 max 就自动有同一梯度界。固定控制域下的单调稳定性加统一经典局部残差可给通常有限时域 O(h) 误差；没有证明一般粘性解或硬 decoder 光滑性。

## 4. 有限网格误差与费用

令 A_Δ⊂A 是 ε_a 网格，B_Δ⊂B 是 ε_b 网格，‖z‖≤R_z、‖α‖≤R_A。纯 Hamiltonian 网格值满足
\[
 -\epsilon_b(R_z+R_A)
 \le H_\Delta(z)-H(z)
 \le2L\epsilon_a.
\]
右界来自 α→H(α)+L‖z-α‖ 的 2L-Lipschitz 性；左界来自线性函数在 B 网格上取 sup 的误差。采用两项之和作绝对误差界亦成立。

在有限 h 完整核层面，若 ‖∇u‖≤M，v 网格误差≤hε_b(‖Σ‖M+R_A)，α 网格误差≤2hLε_a。再加积分/求根实际误差后才能作执行证书。若这些网格量为 O(h)，经典全局一阶精度仍可保留；固定粗网格一般仅一致于离散控制近似。

真正执行时需要评估 |A_Δ|×|B_Δ| 个正核项（可利用 α 只影响现金项的结构优化，但须实际证明复用身份）。这不是原2m-child算子的免费替换；操作数、积分次数、返回保全及费用都需另定义，不可沿用旧 native 计数。

## 5. 策略切换与反向范围

有限网格、唯一活跃 α/v 且各分支可微时，可以用相应活跃分支链式导数。平局处一般只有方向导数/广义梯度；有限分支的方向导数按外层活跃 min、内层活跃 max 的顺序处理，不能把固定最小 index 分支梯度宣称为所有方向的真实导数。连续控制则还需相应 Danskin/包络条件；本片未实现通用可微博弈求解器。

## 6. 与负尾反例的严格对照

沿主稿 u0(t)=1/2+(3/8)sin t、u1=u0+(1/8)exp(-(t-6)²/2)，h=Σ=ν=1。二者全局梯度界≤1/2，故可事前取 A=[-1/2,1/2]。对任意 v∈[-L,L]，正漂移 Gaussian 核的增量恰为
\[
 \delta(v)=\frac1{8\sqrt2}\exp(-(6-v)^2/4)
 \ge\frac1{8\sqrt2}\exp(-(6+L)^2/4)>0.
\]
这一共同正下界穿过 sup_v、inf_α 仍成立，再经严格增的 F_h^{-1} 仍严格增。原显式径向 Q−R(Z) 在同一 u0≤u1 下反而严格下降。因此正路线确实修复全函数比较，但也直接说明两者在 h=1 并不等价。此处是解析对照，未增加第九个资格案例或运行新积分。
