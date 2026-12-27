# 不变中心区间：固定绝对 reset 群体 QVI 网络的全时间适定性

本稿是 [QVI_MEANFIELD_RESET_ZH.md](theory_dynamic_v1/QVI_MEANFIELD_RESET_ZH.md) 的独立理论扩展。它通过更改控制方程，把该稿的有限时间正 reset-gap 前提变为所有时间、所有有限控制权重都满足的不变量。原来的 `qvi_meanfield_v1` 数值源码和冻结资格协议保持原义；它们尚未实现或验证本稿的新方程。

这里的“全时间”指：每个有限时间窗都有唯一确定性群体解，且这些解一致拼接为 `[0,∞)` 上的解。它不表示长时稳定、遍历、全局最优或训练收敛，也不要求把一个有限计算运行很久。

## 1. 固定物理模型与新的控制方程

有限 m 个 cell。每个 cell 固定 `μ∈R, σ>0, ρ>0, r>0, a>0, K>0, H∈R`；活动时 `dX=μdt+σdW`，首次达到确定性边界 b(t) 记一次事件，等待固定 r 后从固定绝对位置 H 释放。等待期间没有第二次事件，群体控制状态持续演化。冷启动的绝对位置 Y₀ 有限，并且 `Y₀>b(0)`；初始全部 active。

记 stationary reset-QVI 边界为 `b=𝓑(c)`。由 [QUASISTATIC_QVI_BOUNDARY_ZH.md](QUASISTATIC_QVI_BOUNDARY_ZH.md) 的逆边界公式，令

\[
\lambda=\frac{\mu+\sqrt{\mu^2+2\sigma^2\rho}}{\sigma^2},\quad
q=e^{-\rho r},\quad \varepsilon=1-q,
\]
\[
\mathcal C(b)=b+\frac\mu\rho+\frac1\lambda+
\frac{\rho K}{a\varepsilon}
-\frac{q}{\lambda\varepsilon}
\left[y+e^{-y}-1\right],\qquad y=\lambda(H-b)_+.
\tag{1}
\]

𝒞 是 𝓑 的严格递增逆函数；`ε≤𝓑′≤1`。为每 cell 预先选择固定 `δ>0`，设置

\[
c_+=\mathcal C(H-\delta),\qquad
c_-<c_+,\qquad D=c_+-c_->0.
\tag{2}
\]

上下限与物理参数在本稿的控制权重训练中固定，不是随任意梯度步无约束移动的参数。初始 `c₀∈(c₋,c₊)`，L>0。定义

\[
s(c)=\frac{4(c-c_-)(c_+-c)}{D^2},
\]
\[
F_i(t)=\beta_i-w_{C,i}\mathsf C_i(t)+w_{P,i}\mathsf P_i(t)
+\sum_j W_{ij}b_j(t)+(Uu(t))_i,
\]
\[
\boxed{\dot c_i=L_i s_i(c_i)\tanh F_i,\qquad b_i=\mathcal B_i(c_i).}
\tag{3}
\]

u 为确定性、局部连续输入；所有控制权重有限。`w_C,w_P≥0` 保留双通道的恢复/触发方向。数学适定性也适用于有限的有符号通道权重。𝘊、𝘗 是本 cell 完整 active 概率律的 Call/Risk 期望，使用前稿的首达、延迟 renewal 与 Gaussian 历史公式，不采用两矩闭合。跨 cell 仍只通过 b_j；隐变量和内部概率律不直接传到别的 cell。

## 2. 不变量必须覆盖全部候选路径

令 logistic 函数 `S₀(z)=1/(1+exp(−z))`，定义

\[
z=\log\frac{c-c_-}{c_+-c},\qquad
c=S(z):=c_-+D S_0(z),\qquad
\nu=\frac{4L}{D}.
\]

在开区间内，`S′(z)=D S₀(z)(1−S₀(z))=Ds(c)/4`，故 (3) 与

\[
\boxed{\dot z_i=\nu_i\tanh F_i,\qquad c_i=S_i(z_i)}
\tag{4}
\]

严格等价。任何候选隐速度 `w_i∈L∞, |w_i|≤ν_i`，经 `z=z₀+∫w` 和 S 转换后，都满足

\[
z_0-\nu t\le z(t)\le z_0+\nu t,\qquad
c_-<c(t)<c_+,\qquad |\dot c(t)|\le L.
\tag{5}
\]

这是对整个候选空间成立的先验性质；没有先假定自洽解存在，也没有把越界候选事后裁剪。因 𝓑 单调且 1-Lipschitz，

\[
\boxed{\mathcal B(c_-)<b(t)<H-\delta,\quad
H-b(t)>\delta,\quad |\dot b(t)|\le L.}
\tag{6}
\]

这些界不依赖 W、β、通道权重或输入振幅。任意有限 T 还给出到中心端点的显式距离：

\[
c(t)-c_-\ge\frac{D}{1+e^{-z_0+\nu T}},\qquad
c_+-c(t)\ge\frac{D}{1+e^{z_0+\nu T}},\quad 0\le t\le T.
\tag{7}
\]

因 `𝓑′≥ε`，更有 `H−b(t)≥δ+εD/(1+exp(z₀+νT))`。它允许 c 在无限时间渐近接近端点，但不会在任何有限时间到达端点。闭区间端点初值也有固定 c 的解；logit 坐标不覆盖这些端点，本稿的参数可微性定理使用严格内部初值。

把任意 c 速度盒原样用于旧证明，会容许越过 c₊ 的候选，不能仅凭 (3) 的最终不变性消除这个循环。本稿改用 (4) 的隐速度盒，正是为使正 gap 成为局部求解前的统一假设。

## 3. 确切群体过程、质量与有限矩

对任何上述候选边界，释放位置恒为 H，出生 gap 在固定区间 `[δ,H−𝓑(c₋)]`。初始 gap 为正。前稿的首达密度 `f_y^u` 和延迟 renewal 给出非负连续事件密度 J，且逐路径事件数及其期望满足

\[
N(T)\le n_T:=1+\lfloor T/r\rfloor,\qquad
\int_0^T J(t)dt\le n_T.
\tag{8}
\]

固定 r>0 排除有限时间的事件积聚。active 概率与过去 r 时间的事件概率仍满足

\[
M_0(t)+\int_{(t-r)_+}^{t}J(s)ds=1.
\tag{9}
\]

概率正性来自实际 killed/released cohort 的构造，不能由 Gaussian 源项相减的任意离散近似自动推得。

Call 无界，因此只说 tanh 有界还不足以证明其输入定义良好。令 A(t−) 为可预测的活动指示，取活动时钟下的鞅

\[
M(t)=\sigma\int_0^t A(s-)dW_s,\qquad
\langle M\rangle_t\le\sigma^2t.
\]

在当前活动区间，X 从 Y₀ 或最近释放的 H 出发，漂移累计不超过 `|μ|T`，鞅增量不超过 `2 sup_{s≤T}|M(s)|`。因此逐路径有

\[
\sup_{t\le T,\,\mathrm{active}}|X(t)|
\le R+|\mu|T+2\sup_{s\le T}|M(s)|,
\quad R=\max(|Y_0|,|H|).
\]

Doob 的 L² 不等式和 Itô 等距给出

\[
\mathbb E\sup_{s\le T}|M(s)|
\le 2\sqrt{\mathbb E|M(T)|^2}\le2\sigma\sqrt T,
\]
\[
\boxed{\mathbb E\sup_{t\le T,\,\mathrm{active}}|X(t)|
\le R+|\mu|T+4\sigma\sqrt T.}
\tag{10}
\]

这不要求活动时长确定，也没有把停止时间后的 Brownian 增量误当作独立于事件的无条件 Gaussian。若初态为有界分布，并与初始边界有统一正距离，R 可换成其支持界，首达源对初态积分即可。只有有限一阶矩、却在边界处累积质量的初态不由本稿的连续密度定理自动覆盖。

令 `g=a/ρ`、`B_* = max(|𝓑(c₋)|,|H−δ|)`。活动 margin ξ=X−b>0 的两个函数为

\[
C(\xi)=\frac g\lambda(e^{-\lambda\xi}-1+\lambda\xi),\qquad
P(\xi)=(1+\lambda\xi)e^{-\lambda\xi}.
\]

直接有 `0≤C(ξ)≤gξ`、`0≤P(ξ)≤1`，从而

\[
0\le\mathsf P(t)\le M_0(t)\le1,
\]
\[
\boxed{0\le\mathsf C(t)
\le g\,[R+|\mu|T+4\sigma\sqrt T+B_*],\quad t\le T.}
\tag{11}
\]

所以有限时间上的所有驱动项有限；u 的局部连续性保证每个紧时间窗上也有有限输入上界。这些是有限 T 的估计，允许随 T 增长，不声称 Call 矩在无限时间一致有界。

## 4. 用旧局部定理构造新方程的统一延拓步长

固定任意有限 T 和过去已解历史。记 `Γ_i(z)=𝓑_i(S_i(z))`。整个中心区间位于正 gap 分支，𝓑 光滑；沿用前稿 `0≤𝓑″≤K_B=λq/ε`。logistic 的一、二阶导数绝对值均不超过 1/4，因此

\[
|\Gamma_i'|\le A_i:=D_i/4,\qquad
|\Gamma_i''|\le Q_i:=K_{B,i}D_i^2/16+D_i/4.
\tag{12}
\]

令两条候选隐速度在 `[0,t₀]` 相同，在后续长度 h 的区间上差至多 d。则

\[
|\Delta b_i(t)|\le A_i h d,\qquad
|\Delta\dot b_i(t)|\le A_{i,h}d,
\quad A_{i,h}:=A_i+Q_i\nu_i h.
\tag{13}
\]

此外 `|Δ(b_i(t)−b_i(s))|≤min(t−s,h)A_{i,h}d`。这正是前稿首达核与弱观测扰动估计所需的增量结构。

为明确 uniformity，令 `M_i=|μ_i|+L_i`、`k_i=1/(σ_i√(2π))`。对初始和 reset cohorts，在固定正出生 gap、速度界与 T 下取前稿的统一密度界 F_y、非积分源距离导数界 G′_y。首达估计可逐字替换为

\[
\widetilde L_{y,i}(h)=
\frac{G'_{y,i} A_i h+4k_i F_{y,i}\sqrt h\,A_{i,h}}
{1-2M_i k_i\sqrt h}\longrightarrow0.
\tag{14}
\]

取 `h<r_i`，renewal 的释放源 J(s) 仍全部处于相同的旧历史段，因此

\[
\|\Delta J_i\|_\infty\le
\widetilde L_{J,i}(h)d,
\qquad \widetilde L_{J,i}=\widetilde L_{Y_0,i}+n_{T,i}\widetilde L_{H,i}\to0.
\tag{15}
\]

对 Ψ_C、Ψ_P 的 Gaussian 历史读出，前稿 §4 的计算给出

\[
\|\Delta\mathsf M_{\Psi,i}\|_\infty\le
\widetilde\Lambda_{\Psi,i}(h)d,
\]
\[
\widetilde\Lambda_{\Psi,i}(h)=
(A_{0,\Psi,i}+n_{T,i}A_{H,\Psi,i})A_i h
+K_{\Psi,i}h\widetilde L_{J,i}(h)
+\bar J_i Q_{\Psi,i}(h)A_{i,h}\longrightarrow0,
\tag{16}
\]

其中 `Q_C(h)=ghT`、`Q_P(h)=2kh√T+(λ/e)hT`，其余常数沿用前稿的统一界。它们控制完整旧历史与最近时间段的影响，不是在每一段重新冷启动。

以候选 w 积分成 z、c、b，计算完整的 J、𝘊、𝘗，再代入 (4)，定义新速度映射 `𝒯_i(w)=ν_i tanh F_i`。它保持 `|w_i|≤ν_i` 的 L∞ 闭盒。由 (13)–(16)，

\[
\|\mathcal T(w)-\mathcal T(\widetilde w)\|_\infty
\le q_h\|w-\widetilde w\|_\infty,
\]
\[
q_h=\max_i\nu_i\left[
h\sum_j|W_{ij}|A_j+
|w_{C,i}|\widetilde\Lambda_{C,i}(h)+
|w_{P,i}|\widetilde\Lambda_{P,i}(h)\right]\longrightarrow0.
\tag{17}
\]

所有权重有限即足够取一个正 h，使 `h<min_i r_i`、(14) 分母为正且 `q_h<1`。无需 `||W||<1` 的全局代数收缩门。h 可以因大权重变得很小，本证明不提供便宜的求解成本。

上述常数只依赖已固定的有限 T、参数、初态与统一边界盒，不依赖延拓起点 t₀。因此同一 h 足以覆盖 `[0,T]`，不存在有限时间内步长趋零导致延拓失败的问题。Banach 定理给每一段的唯一速度，输出弱观测与连续输入又使实际速度有连续版本，得到 `z,c,b∈C¹([0,T])`。

## 5. 全时间存在唯一性定理

**定理。** 在 §1 的固定物理、正 gap 窗口、内部初态、确定性局部连续输入和有限控制权重下，方程 (3) 连同固定绝对 H 的 first-passage/renewal/完整 Gaussian 历史闭合有唯一全时间确定性群体解。每个有限时间窗上，中心与边界为 C¹，事件密度及双通道期望连续；(6)、(8)、(9)、(11) 成立。

**证明。** §2 为所有候选路径提供全时间统一正 gap 和速度界，§3 保证候选概率过程与有限矩定义良好。§4 对任意固定有限 T 给出有限次拼接构造。若 `T₂>T₁`，T₂ 上构造的解限制到 `[0,T₁]` 后仍满足同一初态、同一全部历史方程，由逐段唯一性与 T₁ 的解一致。因此这些有限时间解定义 `[0,∞)` 上的唯一解。正不应期排除有限时间无限事件，中心与边界的紧区间排除控制状态的有限时逃逸；这两个事实及统一局部步长完成延拓。证毕。

这里的群体控制由确定性的概率律闭合。各 cell 的边缘律通过确定性 b_j 相互驱动，因而无需假定个体状态之间独立来关闭矩方程。给定这个确定性控制后，可以选用独立的 Brownian 复制来表示群体；这是表示选择，不是从一个有限随机相互作用网络推导出的传播混沌定理。若 F 读取某个个体的随机瞬时状态、有限群体经验 spike 或共同随机噪声，就需要新的联合/条件概率问题，不能直接套用本定理。

## 6. 全部控制参数在紧时间窗上的 C¹ 依赖

精确定义可微参数向量为所有 cell 的

\[
\theta=(\beta,w_C,w_P,W,U,L,z_0,\eta),
\tag{18}
\]

其中若输入也训练，要求 `η↦u(·;η)` 对每个有限 T 是到 `C([0,T])` 的 C¹ 映射；不训练的项可删除。物理参数、r、窗口端点和初始绝对位置在本定理中固定。L>0、有限 z₀、正初始 gap 是开条件，所以任一点都有满足统一界的参数邻域。非负通道权重的边界可先在有限有符号权重的环境中求导，再限制合法优化方向；也可采用平滑正参数化。

在这样的局部参数邻域中，选择严格大于该邻域所有 ν 的统一隐速度上界 ν̄，并使用相应的统一速度与有限 T 常数。映射的输出落在这个扩大盒的内部，故隐函数定理可以在开邻域上应用，而不是在一个只有单侧方向的饱和盒边界上套用。Γ 在所有候选 z 上光滑且导数有界；前稿 §6 的 first-passage 与 Gaussian 历史 C¹ 论证继续成立。尤其 Risk 的 Gaussian 均值导数保留边界密度项，吸收源的变化包含 `δb(s)−δb(t)=O(t−s)`，控制其二阶余项的近对角可积性。固定绝对 reset 的源只产生终端 `−δb(t)`，不能加入相对 reset 模型的出生时 b 导数。

局部固定点满足 `||D_w𝒯||≤q_h<1`，因此隐函数定理给出

\[
D_\theta w=(I-D_w\mathcal T)^{-1}
\bigl[\partial_\theta\mathcal T+
D_{\rm history}\mathcal T\,D_\theta({\rm history})\bigr].
\tag{19}
\]

第一段的 history 项由初态决定，后续段携带此前全部历史。有限次拼接给出

\[
\theta\longmapsto(z,c,b,J,\mathsf C,\mathsf P)
\quad\text{在每个有限 }[0,T]\text{ 上局部 }C^1.
\tag{20}
\]

控制状态可取 C¹ 范数，事件密度和弱观测取 C 范数。这是所有已定义控制参数及其完整历史依赖的结论，不是只求当前时刻的局部偏导；它没有声明随机单路径首达时刻可微，也未将固定 r 或物理量偷偷加入已证明参数集。

对任意方向扰动，完整的局部链式关系为

\[
\delta c_i=S_i'(z_i)\delta z_i,\quad
\delta b_i=\mathcal B_i'(c_i)S_i'(z_i)\delta z_i,
\]
\[
\delta\dot z_i=\frac{4\delta L_i}{D_i}\tanh F_i
+\nu_i\operatorname{sech}^2(F_i)\delta F_i,
\tag{21}
\]
\[
\begin{aligned}
\delta F_i={}&\delta\beta_i-\mathsf C_i\delta w_{C,i}-w_{C,i}\delta\mathsf C_i
+\mathsf P_i\delta w_{P,i}+w_{P,i}\delta\mathsf P_i\\
&+\sum_j(\delta W_{ij}b_j+W_{ij}\delta b_j)
+(\delta U\,u+U\delta u)_i.
\end{aligned}
\tag{22}
\]

初值为 `δz(0)=δz₀`；`δJ,δ𝘊,δ𝘗` 使用前稿 (23)–(25) 的完整 Volterra/延迟导数方程。若在 c 坐标直接求导，等价地必须保留额外的 `L s′(c) tanh(F) δc` 项。漏掉这个新项会得到旧控制器的错误梯度。

每段逆算子的范数至多 `1/(1−q_h)`，但跨段还会累积 history 导数。(20) 只给每个固定 T 的有限连续敏感性，不给 `sup_{T>0}||Dθsolution||<∞`，不排除长时梯度放大或衰减。

## 7. 条件数、表达范围与数值实现的代价

令 `Z_T=|z₀|+νT`。对 `[0,T]` 上的隐变量取值，

\[
\frac{\varepsilon D}{2+2\cosh Z_T}
\le\frac{db}{dz}=\mathcal B'(S(z))D S_0(z)(1-S_0(z))
\le\frac D4.
\tag{23}
\]

因此有限 T、有限窗口内边界仍提供可微通道，但下界可随 T 指数变小。接近窗口端点时，响应系数 s(c) 和 `db/dz` 衰减；较大的 `|F|` 还使 tanh 梯度衰减。全时间正 gap 不会免费解决梯度消失，也不替代 BP、伴随或直接辨识所需的信息。

窗口把边界限制为 `[𝓑(c₋),H−δ]`，主动排除了立即循环 regime 和接缝。它是改变了模型的控制规律，不是对原非平稳方程的无损变量替换。与其内部新控制器等价的是 (3)↔(4)，不是旧 `ċ=L tanh F` 与 (3) 等价。减小 δ 扩大可用阈值范围，但首达密度及其导数的统一界会变坏；令 δ→0 不能直接保留本证明的常数。

不变量也不是任意时间离散的自动性质。在中点 `c=(c₋+c₊)/2`、固定正驱动下，过大的显式 Euler 步可以跨越 c₊。用 z 积分再映射 S 可在实数运算中保持区间，但精度、求积、概率正性与历史导数仍须独立验证。普通浮点 sigmoid 可舍入到 0 或 1，指数也可能溢出；稳定实现与输入域需要另行处理。

同样，数值计算的 c₊ 若舍入到真实 `𝒞(H−δ)` 之上，便不能原封不动宣称 gap≥δ。实际实现应使用经向外区间确认的保守上限，例如证明 `upper(𝓑(c₊))≤lower(H−δ)`，或保留显式安全余量。本稿没有以普通 float 的近似相等代替这个证明。

现有 `qvi_meanfield_v1` 的 c 速度插值、中心积分基与控制行均属于旧方程。实现 (4) 时，需以 z 速度积分后经过非线性 S 计算每一个历史节点的 c，并传递新的导数；只修改输出显示或在求解后裁剪 c 不会实现本模型。

## 8. 结论的精确边界与结构验证

本扩展证明一个固定绝对 reset、共享确定性群体反馈网络的全时间适定性、统一正 reset gap，以及明确参数集在每个紧时间窗上的 C¹ 依赖。有限权重不需额外幅值门即可维持 gap；大的权重仍会恶化短段收缩与实际计算条件。

它没有证明全网络的非平稳 QVI 最优性。每次冻结 c 的 stationary 边界仍是单元最优解，但随时间闭合后的策略是另一个问题；已有慢变性能界的完整策略比较类仍需分别满足其适定性假设。它也没有证明持续非零事件率、长时矩的一致有界、训练收敛、任务质量、对 Transformer/SNN 的优势或通用权重编辑替代 BP。

独立的 [verify_global_gap.py](theory_dynamic_v1/global_gap_v1/verify_global_gap.py) 只读取已保存 meanfield 协议中的已知物理和初态，核查逆边界窗口、恒定有界驱动下的 logit/中心方程、有限时间 gap 与导数界，并保留一个大 Euler 步越界的反例。它不运行新的自洽群体 solver，不是新的数值资格或训练实验；原始记录与来源身份单独保存在同目录 evidence 中。

这次结构检查包含三个已有物理配置、75 条恒定驱动记录，750 项记录内检查全部通过；另验证三个 Euler 越界反例。实际耗时 36.52 秒，群体 solver、优化与训练调用均为零。详细范围与结果见 [global_gap_v1/RESULTS_ZH.md](theory_dynamic_v1/global_gap_v1/RESULTS_ZH.md)。这些有限点数值检查不代替 §2–6 的全时间证明。
