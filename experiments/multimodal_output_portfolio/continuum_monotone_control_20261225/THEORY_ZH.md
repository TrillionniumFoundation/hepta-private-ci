# 具有比较原理的连续 NDU 控制：一个可验证的单调离散方案

状态：新的数学方案与证明草案；没有执行新数值实验，也没有替换既有 `h1/eta4/floor1_16/cap40` 实现。它接续已读连续时间一致性审计，解决“明确选择一个连续生成元以后，怎样构造稳定的控制备份并量化求解误差”这个问题。全文仅处理一个 Brownian 驱动；状态可以是多维。实际 Hepta 400 状态的连续尺度、目标条件律学习与神经网络均匀近似误差仍须另外建立。

## 1. 新 profile 的明确选择

固定时间范围 T、动作集合 A、状态 x。动作可以是多模态计算份额、生成器参数化控制或一次可执行操作的选择，但其物理转移必须事先给定。使用

\[
f(t,x,y,z,a)=-r(t,x,a)y-k(t,x,a)y^3-\alpha(t,x,a)\tanh^2z-\ell(t,x,a).
\]

r、k、α 为有限非负率，ℓ 为有界运行费用率；它们都是当前父状态可测的固定函数。假定其与受控漂移 b、扩散向量 σ 连续，满足以下证明所需的一致界。特别地，不能在看到后继值以后重新改变这些系数。

这选择的是连续时间风险函数 tanh²z。它对应旧一致性审计中的 B 族；保留旧 tanh 参数而仅缩放折现会产生另一生成元，不能混用两者的结论。运行费用按 hℓ 缩放；一次性的 decoder/Emit 费用属于停止收益 g 的定义。旧 cap40 中每次固定 18 单位操作费保留在旧有限计算模型中，本方案没有把其免费化或改成新的实验定价。

对 p∈[ε,1−ε]、ε>0，记 q=1−p，后继值 v−、v+。定义唯一实数 y=I_h(v−,v+) 为

\[
(1+hr)y+hk y^3=qv_-+pv_+-h\alpha\tanh^2\left(\sqrt{pq}\frac{v_+-v_-}{\sqrt h}\right).
\tag{1}
\]

费用备份为 Q_h=I_h−hℓ。p 可以依赖 t,x,a，但必须是实际执行的、与该动作的二点转移相匹配的概率。原核固定正参数下界不能被复用于所有 h；这个 profile 的系数准入要单独实现。

## 2. 全局单调性与非扩张性

令 z=√(pq)(v+−v−)/√h，D=1+hr+3hk y²。左侧严格递增且趋于正负无穷，所以对任意有限后继值都有唯一实根，D≥1。隐式求导给出

\[
\partial_{v_-}I_h=\frac{q+2\alpha\sqrt{hpq}\tanh z\,\operatorname{sech}^2z}{D},\qquad
\partial_{v_+}I_h=\frac{p-2\alpha\sqrt{hpq}\tanh z\,\operatorname{sech}^2z}{D}.
\tag{2}
\]

若 2α√(hpq)≤min(p,q)，两偏导非负。使用 α≤α_max、√(pq)≤1/2，一个保守的一致步长条件是

\[
h\le \left(\frac{\varepsilon}{2\alpha_{\max}}\right)^2,
\tag{3}
\]

其中 α_max=0 时无需此约束。在 (3) 下风险项对每个概率权重的扰动不超过 ε/2，留有正的符号裕量。这里用了 |tanh z·sech²z|≤1；更紧的界可以放宽步长，但本证明不依赖更紧的常数。

偏导之和恰为 1/D≤1/(1+hr)≤1。因此对任意两组有限后继值，沿连接线积分得到

\[
|I_h(v)-I_h(w)|\le \frac{\|v-w\|_\infty}{1+hr}.
\tag{4}
\]

费用不依赖后继值，所以 Q_h 保持同样性质。非负、总和为一的空间插值保持单调性与 sup 范数非扩张性；动作上确界和与停止收益 g 取最大值也保持这两项性质。由此得到整个控制备份的稳定传播性质。r 随 h 缩放时此系数趋向一，不能引用旧固定 h=1 的收缩常数来掩盖长时域误差累积。

该证明针对固定父节点的系数和概率；如果一个实现让 p、r、k 或 α 直接读待求的 v，则 (2) 少了导数项，本结论不适用。固定神经映射读当前状态可以符合这个条件，读任意候选未来值则需要另证。

## 3. 有限时域稳定界

为以下稳定性界，令 |g|≤G、|ℓ|≤L、0≤α≤α_max。第五节的连续极限还要求 g 在闭合时间—状态域有界一致连续；用于离散停止的 g_h 局部一致趋向 g，且终端与空间边界数据兼容。稳定性不等于障碍项的一致性，两项条件分别使用。由左侧奇、严格递增且斜率至少一，(1) 的实根满足

\[
|I_h(v)|\le |qv_-+pv_+-h\alpha\tanh^2z|
\le\|v\|_\infty+h\alpha_{\max}.
\]

定义终端 V_N=g(T,·)，以及反向控制递推

\[
V_n(x)=\max\left\{g(t_n,x),\sup_{a\in A_h(t_n,x)}Q_h^a[V_{n+1}](x)\right\}.
\tag{5}
\]

空的可行动作集解释为必须 Emit。对 Nh=T，直接归纳得

\[
\|V_n\|_\infty\le G+(T-t_n)(\alpha_{\max}+L).
\tag{6}
\]

这个界不依赖网格层数，也不需要 r 的严格正下界。停止节点取最大值不会破坏界；对固定动作策略同样成立。在这个有限区间上，y 的三次项具有一致有限导数，因此局部 Lipschitz 与一致性证明不需要声称三次函数在整个实线上全局 Lipschitz。

## 4. 物理转移、Z 归一化及局部一致性

新前向参考必须用与 p 匹配的创新

\[
\xi_-=-\sqrt{p/q},\quad \xi_+=\sqrt{q/p},\qquad
x_\pm=x+h b(t,x,a)+\sqrt h\,\sigma(t,x,a)\xi_\pm.
\tag{7}
\]

Eξ=0、Eξ²=1，且 p∈[ε,1−ε] 给出一致有界的创新幅度。对足够光滑的测试函数 φ，取 v±=φ(t+h,x±)。一致有界系数与导数给出

\[
qv_-+pv_+=\varphi+h\left(\varphi_t+b\cdot\nabla\varphi+
\tfrac12\operatorname{tr}(\sigma\sigma^\top D^2\varphi)\right)+O(h^{3/2}),
\]

\[
\sqrt{pq}\frac{v_+-v_-}{\sqrt h}=\sigma^\top\nabla\varphi+O(\sqrt h).
\]

将它们代入 (1)，利用其逆函数斜率≤1，先得 y−φ=O(h)，再回代得

\[
\frac{Q_h^a[\varphi]-\varphi}{h}\longrightarrow
\varphi_t+b\cdot\nabla\varphi+
\tfrac12\operatorname{tr}(\sigma\sigma^\top D^2\varphi)
-r\varphi-k\varphi^3-\alpha\tanh^2(\sigma^\top\nabla\varphi)-\ell.
\tag{8}
\]

取 supremum 的一致性需要对 a 一致的展开，并要求离散动作集逼近完整可行动作集；仅对几个动作逐点测试不足以替代这项条件。对线性正插值，其对 C² 测试函数的误差是 O(Δx²)，故 Δx²/h→0 是一个足够的插值一致性条件。更一般地要求该误差为 o(h)。原400状态、16个固定tick及固定创新offset并没有因此自动满足 (7)。

## 5. 连续最优停止方程与条件收敛

对应的障碍方程写成

\[
\min\left\{V-g,
-V_t-\sup_a\left[b\cdot\nabla V+
\tfrac12\operatorname{tr}(\sigma\sigma^\top D^2V)
-rV-kV^3-\alpha\tanh^2(\sigma^\top\nabla V)-\ell\right]\right\}=0.
\tag{9}
\]

为避免把不同边界问题混在一起，先考虑周期空间或已明确给定边界合同的有界域。假设：(i) g 有界一致连续，离散障碍 g_h 局部一致趋向 g，并与终端／空间边界数据兼容；(ii) (9) 连同所选终端／空间边界条件具有 bounded upper-semicontinuous subsolution 与 lower-semicontinuous supersolution 的比较原理；(iii) 该离散方案在相同边界满足相应一致性和数据趋近；(iv) 动作与插值采用上一节的一致逼近。式 (8) 负责 continuation 一致性，条件 (i) 另外保证 min 障碍算子的内部一致性；比较原理不能替代 g 的连续性。则在 (3) 下，(5) 的稳定界、单调性及一致性满足 Barles–Souganidis 型收敛条件，V_h 局部一致趋向该边界问题唯一的连续 viscosity solution。

证明方法是对有界 V_h 取上、下半松弛极限。在局部测试函数接触点，单调性使邻近离散值可被测试函数与趋零常数替代；(8) 给出 subsolution／supersolution 不等式。边界一致性给出同一边界数据；比较原理把上极限压到下极限，而定义总给出反向不等式。两者相等且连续，于是得局部一致收敛。这里明确依赖比较原理；仅证明一步一致或展示高精度表格，不能省去它。

资源状态可扩成 (x,B)。另行假定费用率 c 对相应变量连续、在动作上满足一致界 0≤c≤c_max，并假定资源依赖的可行动作集满足内点一致逼近所需条件。每步 B′=B−h c(t,x,B,a)，只允许 B≥hc。非负 c 使 0≤B′≤B≤B_max；若允许负费用，这一不变域和向内边界结论便不成立。内点生成元多出 −c V_B。B=0 按合同强制 Emit，即使存在 c=0 的动作；B=B_max 是向内的状态约束边界。这个扩展需要针对该退化边界另行确认比较原理与边界一致性；本文没有把周期空间的条件结论自动当作资源边界证明。若 c≥c_min>0，则任何轨迹的剩余持续时间≤B/c_min，提供构造 B↓0 边界屏障的具体起点。多分量资源与剩余风险承诺也必须明确各自的状态演化。

## 6. 机器求解误差不能被层数放大后忽略

设某次隐式求根输出 \hat y，真实代数残差为

\[
R=(1+hr)\hat y+hk\hat y^3-
\left(qv_-+pv_+-h\alpha\tanh^2z\right).
\]

中值定理给出 |\hat y−y|≤|R|/(1+hr)。若每步控制备份的统一误差≤δ_h，终端误差≤e_T，(4) 与反向归纳直接给出

\[
\|\widehat V_n-V_n\|_\infty\le e_T+(N-n)\delta_h.
\tag{10}
\]

因此固定绝对求根容差不构成任意 h→0 的收敛证明。要使额外误差消失，需要 δ_h/h→0；例如已严格控制的 O(h²) 每步误差给出 O(h) 累积误差。残差中的实数界需要可靠数值求界，普通 F64 计算得到一个很小的显示残差还不等于已证明真实残差界。

对一个神经值函数近似 \widehat V，若在所有 admissible 状态上 Bellman 残差≤δ_h，选择的实际动作（包括 Emit）相对该近似值的 greedy 缺口≤ε_h，终端误差≤e_T，则对应实际策略价值与最优离散价值满足

\[
0\le V_n-V_n^{\widehat\pi}
\le2e_T+(N-n)(2\delta_h+\varepsilon_h).
\tag{11}
\]

证明：分别将 \widehat V 与最优备份的固定点、以及所选策略备份的固定点比较。第一项的逐步误差≤δ_h，第二项≤δ_h+ε_h，两次用 (4) 归纳，再相加。该界对停止动作也成立，其后继 Lipschitz 常数为0。训练集上的平均 residual 不能替代式 (11) 所要求的统一界；这里没有给神经训练补造全局最优保证。

## 7. 对 Hepta 输出 portfolio 的实现含义

原 h=1 计算事件模型可以继续按真实固定费用执行，有自己的有限 Bellman、完整 state VJP 与硬预算。要采用本方案，则需单独的 `time_scaled_tanh_ndu` 契约，输入 h、父节点率、匹配概率、真实转移与停止收益；禁止沿用旧固定系数域而仅改文档名称。

训练应区分：估计物理／信息转移与目标条件律、拟合值函数、逼近可行动作最优，以及直接更新生成器。只有最后一步改变实际输出能力。式 (11) 能指导设置备份残差与动作求解误差预算，但不保证编码器保留了足够信息，或固定decoder有足够表达能力。

在本无额外分布约束的有限动作选择中，若策略可以选择一个确定动作，则对任意η>0，entropic动作混合不超过其中最大Q；对混合权重求最优会允许顶点解。多模态连续份额应作为动作 a 自身的一部分进入 b、σ、费用与生成转移，不能把必须正概率抽样多个动作当作已经得到内部组合最优。附加风险／多样性／可用性约束可能改变这个控制类，需写入同一合同。这里的 tanh² 风险项并非全局凸函数，因此也没有从系数非负推出全局效用凹性、神经参数优化的全局解或 Merton 型闭式组合权重。单调备份与全局凹优化是不同性质。

HIA 可用于精确预算／比较、可验证参数入口、单调算子与后续原生执行，但普通汇编实现不会自动产生 (3)、(8) 或 (11) 的保证。浮点实现仍需有正确的求根残差与误差传播条件；原两个已资格整数核不覆盖这个新数值后端。

## 参考及归属

Barles, G. and Souganidis, P. E. (1991), *Convergence of approximation schemes for fully nonlinear second order equations*, Asymptotic Analysis 4(3), 271–283，尤其 Theorem 2.1 的单调、稳定、一致与比较条件。出版者元数据与论文原文均已核对：[DOI](https://doi.org/10.3233/ASY-1991-4305)，[论文](https://benjaminmoll.com/wp-content/uploads/2021/04/barles-souganidis.pdf)。本文把该通用框架应用到式 (1)，不把通用收敛原理声明为新发现。

Duffie and Epstein (1992), *Stochastic Differential Utility*, Econometrica 60(2), 353–394，给出连续递归效用及相应 Bellman 框架：[作者全文](https://www.darrellduffie.com/uploads/1/4/8/0/148007615/duffieepstein1992.pdf)。本方案的 tanh、三次项、步长条件与显式误差界是对声明算子的直接推导，不宣称是该文已有 Hepta 模型。

仓库连接点：[已读 h=1 连续尺度审计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f7ce7811323d3bdbda9a6b543797e54e430558c8/experiments/multimodal_output_portfolio/ndu_continuum_audit_20261225_418/THEORY_ZH.md)。原稿已由独立代理逐式审查，原审查保留在 reviews/REVIEW_INITIAL.json；本版按两项发现补齐障碍连续性和非负资源率假设，并明确没有全局凹性推论。没有调用该审计实验，也没有为本方案运行数值资格。
