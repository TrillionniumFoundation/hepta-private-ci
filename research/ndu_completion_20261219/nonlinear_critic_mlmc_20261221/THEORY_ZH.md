# 非线性续值的随机化去偏与硬预算截断

SOURCE ONLY；本目录尚未执行资格。以下是既有随机多层 Monte Carlo 原理在 NDU 条件梯度接口上的明确实例化，不宣称该一般原理为原创。

## M1：联合条件矩接口

固定离散历史 H 和基础噪声；其中连续状态 hθ 的参数链仍 live。把 hθ 代入后写原目标为 Vθ=f(θ,H,μθ)，μθ=E[Zθ|H]。只有原目标确有该表示时才适用，不能随意把期望收益改为“期望的非线性效用”。

假定能得到条件 iid 联合样本 W=(Z,G)，其中 E G=Dθμ。G 已包含 live encoder/state、载荷直接导数及完整离散 score。固定合法正支持下，可取 G=DθZ+(Z−c(H))Dθlog qθ(A|H)，A 可表示完整后代轨迹，c 在动作前确定。Z 和 G 在同一 W 内可相关；不同 W 的条件独立性必须成立。共享随机前缀应先条件化并另处理其 score。

欲估梯度为 Fθ(EW)，其中 Fθ(m,n)=Dθf(θ,H,m)+∂mf(θ,H,m)n。以下固定 θ，简写 F；所有向量范数均为 Euclidean 范数。假定 F 在包含 W 凸支撑域及 EW 的开邻域上属于 C²，且该凸域上的二阶双线性映射满足 ||D²F(x)[u,v]||≤M||u||||v||。记 m₂=E||W−EW||²、m₄=E||W−EW||⁴<∞。小训练 MSE、各 critic 单独无偏或有限样本未溢出，不能代替这些条件。

在 EW 处的二阶展开给出 ||F(W)||≤||F(EW)||+||DF(EW)||·||W−EW||+M||W−EW||²/2。因此上述四阶矩条件也保证 E||Δ₀||²<∞；M4 中的层零项是有限量。

## M2：耦合差与显式矩界

层 ℓ 使用 Nℓ=2^ℓ 份 W。Δ₀=F(W₁)；ℓ≥1 时将同一 fine 批分为两半，均值 A、B，定义 Δℓ=F((A+B)/2)−(F(A)+F(B))/2。令 tℓ=E F(平均 Nℓ 份 W)，则 EΔℓ=tℓ−tℓ−1。

在 C=(A+B)/2 处对正负方向作二阶 Taylor 展开，线性项抵消，||Δℓ||≤M||A−B||²/8。令 X=W−EW、m=Nℓ/2、Yᵢ=Xᵢ−X′ᵢ。独立零均值向量的四阶展开给出

\[
E\|Y\|^4=2m_4+2m_2^2+4\operatorname{tr}((\operatorname{Cov}X)^2)\le8m_4,
\]

\[
E\|\sum_{i=1}^{m}Y_i\|^4
\le mE\|Y\|^4+3m(m-1)(E\|Y\|^2)^2
\le(12m^2-4m)m_4\le12m^2m_4.
\]

这里 `tr((Cov X)^2)≤(tr(Cov X))²=m₂²≤m₄`。因此

\[
E\|\Delta_\ell\|^2\le 3M^2m_4/(4N_\ell^2),\qquad \ell\ge1.
\tag{M2}
\]

另在 EW 处展开 F，样本均值的一阶误差期望为零，故

\[
\|t_\ell-F(EW)\|\le Mm_2/(2N_\ell).\tag{M3}
\]

M2 给出 Σ E||Δℓ||<∞，M3 给出 tℓ→F(EW)，于是 Σ EΔℓ=F(EW)。同一 fine/coarse 耦合是二阶衰减的必要构造条件；仅有期望 telescoping 不够。

## M3：随机单层与成本

独立抽取 L，pℓ=(1−r)r^ℓ，1/4<r<1/2，输出 Y=ΔL/pL。绝对可积性允许换序，得到

\[
EY=F(EW),\quad E[2^L]=(1-r)/(1-2r),
\]

\[
E\|Y\|^2\le\frac1{1-r}\left(E\|\Delta_0\|^2+
\frac{3M^2m_4}{4(4r-1)}\right).\tag{M4}
\]

第二矩直接用 `Σ E||Δℓ||²/pℓ`；每份 Y 只选一层，不要求不同层复制之间独立。带符号校正量不得裁成零后仍宣称相同无偏性。r=3/8 时期望 W 调用数为 5/2，未包括 W 自身的完整后代生成/梯度成本、三个 F 评估、随机层生成、通信和保存。

L 几乎处处有限，但 2^L 没有确定有限上界。若 M=0，F 为 affine，所有正层校正恰为零；常规单样本估计已经足够，增加随机层可以增加成本和方差。

## M4：硬截断明确改变估计对象

固定 K，定义 Yᴷ=1{L≤K}ΔL/pL，尾事件不调用 W 并输出零。其期望、偏差及成本为

\[
EY^K=t_K,\quad\|EY^K-F(EW)\|\le Mm_2/2^{K+1},
\]

\[
E C_K=(1-r)(1-(2r)^{K+1})/(1-2r),\quad P(L>K)=r^{K+1}.
\]

r=3/8、K=4 时，E C_K=3905/2048、尾概率243/32768、W 调用数上限16。只有 W 自身也有硬成本界，整次调用才有硬成本界。截断一般有偏；affine 等特殊情形可以恰好无偏，应逐目标说明。

若改用条件层分布 qℓ=pℓ/P(L≤K)，须除以 qℓ 才得到 tK；仍除以 pℓ 会把期望额外放大为 tK/P(L≤K)。记录中应保留层分布、分母、截断与真实调用数。

若 B₂ 为 M4 的已知上界，n 份条件独立截断梯度的均值，以至少1−δ的条件概率满足误差界 `Mm₂/2^(K+1)+sqrt(B₂/(nδ))`。这是二阶矩 Markov 界：均值的随机误差二阶矩≤B₂/n，再加期望偏差。不能把第一项独自当作单次随机更新的确定误差。连续自适应更新另需条件矩及失败概率预算。

## M5：接到递归 NDU 的条件

固定ρ>0的 entropic 效用 `−log(EZ)/ρ`，其梯度变换 F(m,n)=−n/(ρm)。若 Z∈[zmin,zmax]、zmin>0、||G||≤gmax，可取

\[
M\le 2g_{max}/(\rho z_{min}^3)+2/(\rho z_{min}^2).
\]

证明来自 `D²F[(a,u),(b,v)]=−2nab/(ρm³)+(av+bu)/(ρm²)` 的双线性范数界。此式仅界定 gradient map；值与梯度拼接应重新界定联合范数。ρ若也训练，必须保留其显式导数。极小支持、接近零的分母或很大score会使常数很差，未声明裁剪会改变原结论。

递归目标可能要求 Z=exp(−ρVchild)。仅对 Vchild 无偏的 critic 不自动对 Z 无偏；逐层各自无偏也不保证联合高阶矩。因此 M1 是必须另行实现的输入合同，不是从当前近似 critic 免费获得的能力。一般 implicit driver 还需唯一根分支、分母远离零和相应光滑性；本目录不验证一般求根器。

真实模态重复样本必须保持同一历史、输出合同、模型/codec版本及完整提议变量。影响选择的被丢弃提议不能从 score 删除。训练去偏和部署硬预算分别记账；HIA可负责明确的层调度、样本复用、实际调用计数与已验证算子，本文没有测出其速度或大模型质量收益。

## M6：既有工作和深度边界

Blanchet与Glynn（2015）研究g(EX)的随机多层去偏；Shi与Cornish（AISTATS2021）研究其在深潜变量模型梯度中的应用，属于本构造的既有基础。[1–2]

READ（ICML2023）处理任意固定嵌套深度，其有限方差结果要求相应光滑性和高阶矩。原文第6页明确说明成本常数依赖深度；较弱Lipschitz结果也不自动保证有限方差。固定深度的误差阶不等于长生成序列的统一低成本。[3] Wang与Wang（JMLR2023）结合MLMC与不可直接采样分布的MCMC；其输入条件不同，不能与本文iid合同直接互换。[4]

## M7：有限资格预声明

五个gradient map（affine、quadratic、cubic、reciprocal、entropic）×三个p（1/4、1/2、3/4）×五层（0至4）。Fraction枚举binomial半批计数，另以整批binomial公式作独立每层参照，无随机抽样、模型或训练。

每组2+4+9+25+81=121个加权原子，十五组1815个；未耦合linear反例另25个。计划总计1840原子、154案例、835保存比较。有限层记录不能替代无限和证明；精确合同见PROTOCOL.md。

## 已发表一手来源

1. Blanchet, J.; Glynn, P. W. (2015). *Unbiased Monte Carlo for Optimization and Functions of Expectations via Multilevel Randomization*. Winter Simulation Conference, 3656–3667. https://web.stanford.edu/~glynn/papers/2015/BlanchetG15.html
2. Shi, Y.; Cornish, R. (2021). *On Multilevel Monte Carlo Unbiased Gradient Estimation for Deep Latent Variable Models*. AISTATS, PMLR130:3925–3933. https://proceedings.mlr.press/v130/shi21d.html
3. Syed, Y.; Wang, G. (2023). *Optimal randomized multilevel Monte Carlo for repeatedly nested expectations*. ICML, PMLR202:33343–33364. https://proceedings.mlr.press/v202/syed23a.html
4. Wang, T.; Wang, G. (2023). *Unbiased Multilevel Monte Carlo Methods for Intractable Distributions: MLMC Meets MCMC*. JMLR24(249):1–40. https://www.jmlr.org/papers/v24/22-1468.html
