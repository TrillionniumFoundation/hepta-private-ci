# 从 NDU 仿射实现到一般递归输出组合：策略改进、全局验证与 HIA 接口

2026-12-22，America/New_York。本文给出本轮独立推导及其适用条件。现有 131 参数程序绑定 NDU OR 主稿的仿射 driver；[一般 Neural Foundations 原稿](https://github.com/TrillionniumFoundation/NDU/blob/b01d868a33c232981bac6a239258ae0561780a30/papers/Neural_foundations__ECTA_/source/ECTA.tex)已经允许续值非线性，不能将整个 NDU 定义缩成仿射情形。这里将控制接口从已实现子族推广到明确条件下的一般递归目标；Z 相关 driver 是进一步声明的范围，不改写旧实验目标。本文回答局部组合选择何时改善全局效用、何时达到该控制模型的全局最优，以及整数选择器应接收什么量。

最近只读核对的 NDU/main 为 b01d868a33c232981bac6a239258ae0561780a30；其 [OR main.tex](https://github.com/TrillionniumFoundation/NDU/blob/b01d868a33c232981bac6a239258ae0561780a30/main.tex)仍与本程序原绑定 bd656d6 相同 Git blob 98301c23dd448e8d80d0db60d12581e4c8a5c52d。核对的是目标及相关理论接口，不声称完成两篇论文的全部语义审阅。

## 1. 前向状态、共同目标与控制

令 S 包含 encoder 初态、生成 latent、必要历史或充分 belief、偏好 u、资源、时钟、完成掩码和已提交输出。权重与服务版本在一次比较内固定。连续段模型为
\[
dS_t=b(t,S_t,a_t)\,dt+\Sigma(t,S_t,a_t)\,dW_t,\qquad a_t\in A(t,S_t).
\tag{R1}
\]
a 包含生成组合与形成控制 ν；ν 与神经权重 ω 分别记录。编码未被证明充分时应保留相应历史，不能仅凭 embedding 假定 Markov 性。

固定共同终点 T、终端评价 Φ、可行集和物理条件律。标量递归效用为
\[
dY_t=-g(t,S_t,a_t,Y_t,Z_t)\,dt+Z_t^\top dW_t,\qquad Y_T=\Phi(S_T),\qquad J^a=E_P[Y_0^a].
\tag{R2}
\]
原始仿射 NDU 取 g=f−λL−δY，形成控制通过前向 u 影响状态和 Φ。终局熵 CE 与二次 Z driver 各有自己的目标及适定性条件，指标不可互换。

提前提交后，将输出、评价状态及提交标志延拓到共同 T，并采用符合原目标的吸收动力学。停止生成的费用可为零；原 driver 中仍适用的折扣或递归项须继续计算。离散 token、硬 reset 和跳跃由第 6 节的一步算子处理，不能直接套用仅含扩散的 Itô 证明。

## 2. 精确 Hamiltonian 残差

对光滑 v，定义
\[
H_a[v]=b_a^\top\nabla v+\tfrac12\operatorname{tr}(\Sigma_a\Sigma_a^\top D^2v)
+g(t,s,a,v,\Sigma_a^\top\nabla v).
\tag{R3}
\]
每个候选使用自己的 Σa；动作改变噪声传播时，driver 中的 Z 也要变化。

设基准 F 为确定性可行 Markov 反馈，真实价值 VF∈C1,2，且
\[
\partial_tV^F+H_F[V^F]=0,\qquad V^F(T,\cdot)=\Phi.
\tag{R4}
\]
F 在新政策 π 全部可达状态上仍有定义且可行。沿 π 自己的轨迹，置
\[
r_t=\partial_tV^F(t,S_t^\pi)+H_{\pi_t}[V^F](t,S_t^\pi)
=H_{\pi_t}[V^F]-H_F[V^F].
\tag{R5}
\]
局部优势需使用新动作的动力学、共同目标及基准的真实 continuation；decoder 的局部分数不自动等于 r。

假设 SDE/BSDE 存在所需适应解，随机积分的被积过程采用可预测版本；g 对 (Y,Z) 连续可微且 |gY|≤LY、||∇Zg||≤LZ。另要求下述换测度后积分可积、随机积分为真鞅；直接的充分条件为 E_Q∫Γ|r|dt<∞、E_Q∫Γ²||ΔZ||²dt<∞。这些是定理条件，不能用平均训练损失替代。

**命题 1（递归性能差）。** 对共同初态，
\[
Y_0^\pi-Y_0^F=E_{Q^\pi}[\int_0^T\Gamma_t r_t\,dt\mid\mathcal F_0],
\qquad J^\pi-J^F=E_{Q^\pi}\int_0^T\Gamma_t r_t\,dt,\qquad \Gamma_t>0.
\tag{R6}
\]
Qπ 由 π 及其 BSDE 解确定，通常不同于物理测度 P；它不是任意训练采样分布。

**证明。** 令 Ybar=VF(t,Sπ)、Zbar=ΣπT∇VF、Δ=Yπ−Ybar、ΔZ=Zπ−Zbar。Itô 公式给出
\[
d\Delta=-\{g(t,S^\pi,\pi,Y^\pi,Z^\pi)-g(t,S^\pi,\pi,\bar Y,\bar Z)+r\}dt+\Delta Z^\top dW,
\quad\Delta_T=0.
\]
对 (Y,Z) 两点间线段积分，设
\[
A_t=\int_0^1g_Y(t,S_t^\pi,\pi_t,\bar Y_t+\theta\Delta_t,\bar Z_t+\theta\Delta Z_t)d\theta,
\quad
C_t=\int_0^1\nabla_Zg(t,S_t^\pi,\pi_t,\bar Y_t+\theta\Delta_t,\bar Z_t+\theta\Delta Z_t)d\theta.
\]
则 dΔ=−(AΔ+C·ΔZ+r)dt+ΔZ·dW。C 有界、T 有限，故
\[
\frac{dQ^\pi}{dP}=\exp\{\int_0^T C_t^\top dW_t-\tfrac12\int_0^T\|C_t\|^2dt\}
\]
为真鞅密度，WQ=W−∫Cdt 是 Qπ 下的 Brownian motion。取 Γt=exp(∫0t Asds)，得到 d(ΓΔ)=−Γr dt+ΓΔZ·dWQ。积分并取期望，利用 ΔT=0 得 (R6)。随机初态先条件于共同初始信息再积分。证毕。

由于密度满足 E_P[dQπ/dP|F0]=1，Qπ 与 P 在初始信息上的限制相同，故条件式积分后得到 J 的式子。若 r≥0 在新政策占用的 dt×P 几乎处处成立，则条件价值及全局效用不降。r>0 的集合有正 dt×P 测度时，J 严格提高；要在每个初始信息分支都严格提高，还须各分支有相应正条件占用。若仅有 r≥−η，η≥0 为常数，则
\[
J^\pi-J^F\ge-\eta K_{L_Y}(T),\qquad
K_L(T)=\begin{cases}(e^{LT}-1)/L,&L>0,\\T,&L=0.\end{cases}
\tag{R7}
\]

原仿射 driver 给出 A=−δ、C=0、Qπ=P、Γ=e−δt，期望中的轨迹仍为 Sπ，恢复原目标的折扣性能差。二次 Z driver 的 ∇Zg 通常不有界；必须另建 BMO、指数矩或局部化条件，不能把本证明视为任意二次 BSDE 的覆盖。随机基准的合同按第 6 节另述。

## 3. 全局最优控制的光滑验证

**命题 2。** 假设每个被比较的可行政策都产生所需 SDE/BSDE 解，且对该政策与 v* 的差满足上述可积及真鞅条件。若 v*∈C1,2 满足
\[
\partial_tv^*+\sup_{a\in A(t,s)}H_a[v^*]=0,\qquad v^*(T,\cdot)=\Phi,
\tag{R8}
\]
并有达到上确界、产生上述可行闭环解的可测 a*，则对所有被比较的 π 有 Y0π≤v*(0,S0) 几乎处处，Jπ≤E_P[v*(0,S0)]，而 a* 两式均取等号。有限状态域还须满足相同边界、吸收或退出条件。

**证明。** 用 v* 代替命题 1 的 VF，直接定义 r=∂tv*+Hπ[v*]。线性化和终端相消不需要事先假设 v* 已是某政策的价值。每个 π 使用其自己的 Qπ；由 (R8)，r≤0，条件期望给 Y0π−v*(0,S0)≤0，再对初始信息积分。达到上确界时 r=0，等号成立。证毕。

这是已定义控制模型内的全局结论。光滑解、完整可行菜单和精确最大化是实质条件。有限菜单不要求 H 凹；连续菜单还需极值与可测选择条件。非凸 actor 训练或小 HJB 残差没有自动给出这些对象。只有 viscosity 解时，须另用对应的比较、动态规划和验证理论。

Merton 类比在此是“状态动力学—资源约束—价值方程—动态选择”。生成的互补性、条件律及完成责任需要自己的模型，不能直接搬入金融财富方程及特定效用族闭式解。

## 4. 近似 Hamiltonian 和整数采用裕量

设所有候选（包括完整基准）同时满足
\[
|\widehat H_a-H_a[V^F]|\le\epsilon_H.
\tag{R9}
\]
只在 Hhat_a−Hhat_F≥2εH 时采用新动作，否则保留 F，则 r≥0，进而 (R6) 保证全局不降。候选和基准的误差各扣一次；εH 必须在选择后仍同时有效，不能来自仅平均 MSE。

若 g、动力学精确，Hhat_a=H_a[Vhat]，且 |Vhat−VF|≤e0、||∇Vhat−∇VF||≤e1、||D²Vhat−D²VF||F≤e2 同时成立，则
\[
\max_a|\widehat H_a-H_a[V^F]|\le E_H
:=B_b e_1+\tfrac12 B_Ae_2+L_Ye_0+L_ZB_\Sigma e_1.
\tag{R10}
\]
Bb、BA、BΣ 分别界住 ||b||、||ΣΣT||F、||Σ||op；因此可取 εH=EH，或取更大的有效界。模型、数值积分及费用误差还须加入其有效上界后再取 εH。不能反向要求 εH≤EH 后任意选一个小裕量。价值误差 e0 小，不代表其梯度与 Hessian 准确。这里比较同一真实 VF 的 H 差，时间导数相消；若把未知的基准 PDE 残差直接设零，需另外控制该残差。

所有分数使用共同平移 B、正尺度 S，令 qa=floor(S(Hhat_a+B))。无裁剪、溢出且单位/版本一致时，
\[
q_a-q_F\ge m,\quad m=\lceil2S\epsilon_H+1\rceil
\ \Longrightarrow\
H_a[V^F]-H_F[V^F]\ge(m-1)/S-2\epsilon_H\ge0.
\tag{R11}
\]
这由 floor 余数处于 [0,1) 直接推出。实现端须可靠地上界 εH 并计算 ceil，避免浮点向下舍入把阈值缩小。m 无法表示为 u64 时，调用者保留基准，不能饱和成更小阈值。

HIA value_select 可执行三个可行候选、给定基准、共同单位整数分数和采用裕量的有界选择。它不生成 (R9) 的误差界。连续 H 的单位为效用/时间，离散 Q 为整个决策区间的效用，两类分数须明确标注。720 例分两批 360 例的原生执行状态以其实际记录为准，本文不把未确认上传或执行计为验证通过。

## 5. 复用旧 Z 的解析反例

取 dX=σdW，σ∈{1,2}，Φ(XT)=XT，g=Z−(1/2)1{σ=2}，T>0。固定控制的精确解为 Yt=Xt+[σ−(1/2)1{σ=2}](T−t)、Zt=σ。
以 σF=2 为基准，VF=x+(3/2)(T−t)；改用 σ=1 的真实效用变化为 −T/2。

正确候选 H=1，基准 H=3/2，残差为 −1/2。若将旧 ZF=2 带入候选 driver，候选“分数”变成 2，错误报告 +1/2 的优势。本例 g 的导数有界，Gaussian 终值满足所需积分条件。错误来自候选条件律与 Z 不一致。原始 NDU 固定扩散子族不产生这一特定错误；扩展到动作相关噪声时需要显式防止它。

## 6. 离散 token、随机时长与非线性一步算子

有限阶段中，Tn,a 将后继效用函数映射成当前完整一步递归效用，包含动作时长、费用、生成结果和信息更新。各 Tn,a 对后继效用单调，共同 VN=Φ。若 VnF=Tn,F Vn+1F，且每个可达历史上
\[
T_{n,\pi_n}V_{n+1}^F\ge V_n^F,
\tag{R12}
\]
则 Vnπ≥VnF。证明由相同 VN 起步，用 Tn,π Vn+1π ≥ Tn,π Vn+1F ≥ VnF 反向归纳，不需可微 token。

如果算子在共同函数域的 sup 范数下为 γn-Lipschitz，域包含比较函数及证明所需的常数下移（例如全部有界函数空间），局部不等式至多差 ηn，且 γn、ηn 是全状态有效界，则
\[
V_0^\pi-V_0^F\ge-\sum_{n=0}^{N-1}\eta_n\prod_{j=0}^{n-1}\gamma_j.
\tag{R13}
\]
由 en=ηn+γn en+1、eN=0 得出。时长折扣与质量相关时应保留联合条件核，γn 不能无依据写成独立平均折扣。

随机基准的聚合顺序由模型与随机数的可见时序决定。例如一步熵 CE、κ=1、零费用，未提前揭示的等概率终值 0 和 2 的效用为 −log[(1+e−2)/2]，逐动作效用平均为 1，两者不同。若 profile 明确定义 TπV=ΣaπaTaV，平均则是该模型的正确规则；不能从“续值非线性”一概推断可平均或不可平均。NDU 最新[操作相关持续时间推导](https://github.com/TrillionniumFoundation/NDU/blob/b01d868a33c232981bac6a239258ae0561780a30/research/ndu_weight_rl_20261214/learning_control_core_20261222_be15/OPERATION_DEPENDENT_POLICY_THEORY.md)采用先求各操作效用再混合，并区分公共聚合器置于混合之后的另一模型。执行端应给完整基准条件核评分，并按已固定合同处理随机化；原仿射随机 incumbent 规则不能直接移用于其它 profile。

## 7. 训练与推理的对接

推理固定用户评价、资源价格及权重版本。encoder 给初态与必要信息，生成器给动作条件律，critic 提供 VF 或一步算子，控制器在资源和完成约束下比较 continuation，HIA 执行明确的算术与选择。近似数据下，(R9) 的适用域与裕量决定何时可采用新动作。

训练分别优化生成质量、表示、continuation 和形成控制，并报告原目标、固定外部质量和全部成本。encoder/decoder 更新后，旧条件律和误差界可能失效，需重建同版本比较。原仿射反向梯度资格支持该程序的训练闭环；它没有自动证明新 driver 或神经权重空间的全局最优。

形成控制可能在输出不变时提高内生 NDU。外部质量责任须保持独立，使用预先固定的语义指标或约束。无约束联动偏好参数、评价权重与政策权重会改变问题，内部数值增长不能替代用户要求的内容进步。

## 原始文献与本轮推导

- Robert C. Merton (1971), “Optimum consumption and portfolio rules in a continuous-time model,” Journal of Economic Theory 3(4), 373–413. [DOI](https://doi.org/10.1016/0022-0531(71)90038-X)，[原文](https://www.sfu.ca/~kkasa/Merton_71.pdf)。引用连续时间组合控制与动态规划背景。
- Darrell Duffie and Larry G. Epstein (1992), “Stochastic Differential Utility,” Econometrica 60(2), 353–394. [作者原文](https://people.bu.edu/lepstein/files-research/SDU1992.pdf)。引用递归效用及时间一致性背景。
- Étienne Pardoux and Shige Peng (1990), “Adapted solution of a backward stochastic differential equation,” Systems & Control Letters 14(1), 55–61. [DOI](https://doi.org/10.1016/0167-6911(90)90082-6)。引用 BSDE 适应解研究背景。
- (R6)–(R13) 在本文件条件下逐步推导，并对接本项目控制及整数执行接口；不将基础比较和验证思想宣称为新的通用随机控制定理。模型效果另由实际实验评价。
