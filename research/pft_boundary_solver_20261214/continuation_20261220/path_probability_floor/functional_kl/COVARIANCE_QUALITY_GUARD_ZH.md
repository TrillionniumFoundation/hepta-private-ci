# 从有限校准到分布损失：协方差约束、可达性与分片实现

## 0. 问题和证据状态

本文是独立解析推导，不含新的模型、求解器或合成运行。已完成的四 κ 实际实验见 ../../functional_kl_actual_v1/actual_runs_v1/RESULTS.json，Git 原件 bd3a200e152143ea5f9b9841d02c474433c3dd2b，已由提交 d52f0f09aff3f870cef65df256a3fa09281ee139 发布。该固定实验中 κ=10 的旧64行校准 KL 为0.00677965535794597，新32行 KL 为0.49434759856804333，新面板平均 NLL 增量为0.6276838530848439，超过预定0.01阈值。该结果说明原有限校准目标没有实现该面板的损失约束；这些数值本身不识别造成退化的具体特征方向。

这32行自首次固定检验后属于已暴露开发数据。本文不把它们重新称为未见测试，也不根据它们挑选 κ。以下人口分布结论需明示的分布、特征范数及采样假设；TinyShakespeare 相邻固定片段并不自动满足独立同分布假设。

## 1. 固定特征读出的精确模型

令 h(x)∈R^d 为固定父模型特征，z₀(x)∈R^V 为有限父 logits，p₀(x)=softmax(z₀(x))。可写词表 S 有 q 个元素；E_S:R^q→R^V 为补零等距嵌入。更新 U∈R^{d×q} 后

\[
 \delta(x)=E_S U^\top h(x),\qquad
 z_U(x)=z_0(x)+\delta(x),\qquad p_U=\operatorname{softmax}(z_U).
\tag{1}
\]

这是精确实数线性读出模型。浮点真实前向的剩余误差在第8节单独处理。输入标签 Y 可为任意分布；定义

\[
 \Delta\ell_U(x,Y)=-\log p_U(Y\mid x)+\log p_0(Y\mid x),
 \quad C=\mathbb E[h h^\top].
\tag{2}
\]

假设 C 有限。以下有限词表下逐点损失差均有限，并可由二阶矩界推出可积；即使两项人口交叉熵分别无限，也可讨论这个可积的损失差。若用“两项交叉熵的差”记号，则另外要求其各自有限，避免∞−∞。

## 2. 全标签适用的损失差界

对任何标签 y，logit 空间的梯度为 p−e_y，故

\[
 \|p-e_y\|_2^2=(1-p_y)^2+\sum_{i\ne y}p_i^2
 \le 2(1-p_y)^2\le2.
\]

沿从 z₀ 到 z₀+δ 的线段积分，得到

\[
 |\Delta\ell_U(x,y)|\le\sqrt2\,\|U^\top h(x)\|_2.
\tag{3}
\]

因此 Cauchy–Schwarz 给出

\[
 \big|\mathbb E\Delta\ell_U\big|
 \le\mathbb E|\Delta\ell_U|
 \le\sqrt{2\,\operatorname{tr}(U^\top C U)}.
\tag{4}
\]

该界对标签分布没有校准假设。已知 C 时，充分条件

\[
 \operatorname{tr}(U^\top C U)\le\varepsilon^2/2
\tag{5}
\]

保证人口平均 NLL 增量至多 ε，实际上也控制其绝对值。它是保守的充分条件，不能把违反(5)解释为必然发生质量退化。

## 3. 更小的 KL 界与标签偏差项

记 A(z)=log∑exp(z_i)。对任意 v，其 Hessian 二次型是离散变量 v_i 的方差。方差至多取值范围平方的1/4，而

\[
 (\max_i v_i-\min_i v_i)^2\le2\|v\|_2^2.
\]

故0≼∇²A≼I/2。带积分余项的二阶展开给出

\[
 D_{\rm KL}(p_0\|p_U)
 =A(z_0+\delta)-A(z_0)-p_0^\top\delta
 \le\tfrac14\|\delta\|_2^2.
\tag{6}
\]

逐点标签损失的精确关系为

\[
 \Delta\ell_U
 =D_{\rm KL}(p_0\|p_U)-(e_Y-p_0)^\top\delta.
\tag{7}
\]

令

\[
 B=\mathbb E[h(e_{Y,S}-p_{0,S})^\top]\in R^{d\times q},
\]

则

\[
 \mathbb E\Delta\ell_U
 =\mathbb E D_{\rm KL}(p_0\|p_U)-\operatorname{tr}(U^\top B)
 \le\tfrac14\operatorname{tr}(U^\top C U)-\operatorname{tr}(U^\top B).
\tag{8}
\]

B 有限，因为标签偏差向量有界且 h 有一阶矩。如果真实条件标签分布恰为 p₀，则 B=0；这只是充分条件，某个 U 的偏差内积也可能因其他原因为零。只有已知该偏差项时，才能用(8)给出相应更紧的标签损失约束。低校准 KL 本身不提供 B=0，也不控制校准集外的 C。

## 4. 一个无需数值实验的零校准 KL 反例

取 d=2、V=2、S={1}、父 logits 恒为(0,0)，校准特征为 e₁，可写更新 U=(0,b)ᵀ。对任意 b，校准 logits 不变、KL 精确为0。目标特征 e₂ 要求类别1概率至少 ρ>1/2，则 b≥log(ρ/(1−ρ))。

考虑不同输入，其特征为 e₁+e₂，真实标签为类别0；相同更新导致

\[
 \Delta\ell=\log(1+e^b)-\log2
 \ge-\log(1-\rho)-\log2.
\tag{9}
\]

ρ=.95 时右端精确为 log10。校准点、目标点、转移点的特征不同；该有限模型直接表明，甚至精确零校准 KL 也不推出集外标签损失保持。这里的构造不是对真实四 κ 失败机理的实证归因。

## 5. 明示采样假设下的统一协方差上界

现在额外假设父模型/特征映射先固定，h₁,…,h_n 是目标输入分布的独立同分布样本，且有事前有效的全分布界 ‖h‖₂≤L，其中0<L<∞。经验协方差为

\[
 \widehat C=n^{-1}\sum_{i=1}^n h_i h_i^\top.
\]

δ_conf∈(0,1) 为失败概率，定义

\[
 \eta_n=L^2\min\left\{1,
 \sqrt{\frac{2(d\log9+\log(2/\delta_{\rm conf}))}{n}}\right\},
 \qquad Q_n=\widehat C+\eta_n I.
\tag{10}
\]

则至少以概率1−δ_conf，有

\[
 \|C-\widehat C\|_{\rm op}\le\eta_n,\qquad C\preceq Q_n.
\tag{11}
\]

证明：对固定单位向量 v，(vᵀh_i)²∈[0,L²]；标量 Hoeffding 不等式给出

\[
 \Pr(|v^\top(\widehat C-C)v|\ge t)
 \le2\exp(-2nt^2/L^4).
\]

单位球存在基数至多9^d的1/4网：取极大1/4分离集，半径1/8的不交球均包含于半径9/8球中，体积比给出9^d，极大性给出覆盖。对任意对称矩阵 M，取实现 ‖M‖op 的单位向量及最近网点，由双线性差的三角界有

\[
 \|M\|_{\rm op}\le2\max_{v\ {\rm in\ net}}|v^\top Mv|.
\]

对全部网点使用 union bound，并取 t=L²√[(d log9+log(2/δ_conf))/(2n)]，即得未截断的(10)。另外0≼C,Ĉ≼L²I，故其差的算子范数确定地不超过 L²，得到截断版本。

事件(11)对所有 U 同时成立，因此在同一批锚点上选择 U 不需额外逐 U union bound。它不允许在看过锚点后任意改变 backbone 后继续沿用原 C 事件，也不把时间相邻、存在依赖的文本窗口当作 IID。L 不能用有限样本中的最大特征范数直接替代，除非另外证明该最大值提供有效的人口界。

结合(4)，在事件(11)上

\[
 \operatorname{tr}(U^\top Q_nU)\le\varepsilon^2/2
 \quad\Longrightarrow\quad
 |\mathbb E\Delta\ell_U|\le\varepsilon.
\tag{12}
\]

这是带明确假设的统一结论；高维、小样本和严格 ε 会使其很保守。

## 6. 边界可达性与质量保护的显式冲突检查

令 L_path(U) 为有限目标轨迹的完整词表 NLL 之和，α=−logρ，保护约束为 PU=0。取任意已知 Q≻0，例如 Q_n，设

\[
 \Gamma=L_{\rm path}(0)-\alpha>0,\quad
 G_0=\nabla L_{\rm path}(0).
\]

令 N 的列为 ker(PQ^{-1/2}) 的标准正交基。任意保护可行 U 写作 U=Q^{-1/2}NV。定义

\[
 \gamma=\|N^\top Q^{-1/2}G_0\|_F.
\tag{13}
\]

完整词表线性读出路径损失凸，故

\[
 L_{\rm path}(U)\ge L_{\rm path}(0)+\langle G_0,U\rangle.
\]

若 L_path(U)≤α，则

\[
 \Gamma\le-\langle N^\top Q^{-1/2}G_0,V\rangle
 \le\gamma\|V\|_F.
\tag{14}
\]

若 γ=0，保护子空间内父点已经是该凸损失的极小点，Γ>0时路径约束不可达。若 γ>0，任何目标可行解满足

\[
 \operatorname{tr}(U^\top Q U)\ge\Gamma^2/\gamma^2.
\tag{15}
\]

所以路径、保护与保守全标签质量约束(12)同时可行的必要条件为

\[
 \Gamma^2/\gamma^2\le\varepsilon^2/2.
\tag{16}
\]

违反(16)排除的是这个特定充分质量约束下的可行性，不等于证明所有实际质量保持编辑都不存在。满足(16)也不是充分可行条件。若父路径本已满足 α，则不使用 Γ>0 的推导，U=0提供零风险可行解。

## 7. 适合参数分片的保守风险矩阵

设特征按 J 个 owner 分为 h=(h₁,…,h_J)，更新相应为 U=(U₁ᵀ,…,U_Jᵀ)ᵀ。完整协方差含交叉块；直接删除交叉块通常既不保持精确目标，也不给出固定方向的误差界。

但对每个样本，

\[
 \left\|\sum_{j=1}^J U_j^\top h_j\right\|^2
 \le J\sum_{j=1}^J\|U_j^\top h_j\|^2.
\]

因此

\[
 \widehat C\preceq J\,\operatorname{blockdiag}
 (\widehat C_{11},\ldots,\widehat C_{JJ}),\quad
 C\preceq Q_{\rm split}
 :=J\,\operatorname{blockdiag}(\widehat C_{jj})+\eta_nI
\tag{17}
\]

在同一事件(11)上成立。各 owner 可构造 Q_j=JĈ_jj+η_nI_j，得到明确的块正定风险上界。以 Q_split 加入(12)的硬质量预算时，按这个度量进行联合 H/R 投影和提升，会保持目标/校准 logits 并降低风险二次型。若能量目标也采用 Q_split，则移去联合行空间之外的分量同时降低能量，已有 DISTRIBUTED_JOINT_REDUCTION_ZH.md 的最小能量等价归约仍适用。

若保留另一个原能量度量 Q_0，上述投影只保证风险不增，未必降低原能量；不能直接据此声称原优化问题等价。应另行处理两个二次型及其乘子依赖的归约。独立审阅给出了精确符号反例。当前四 κ solver 尚未实现额外硬质量预算接口；须另行实现预算检查或带预算的优化器。若只把 Q_split 当作软能量惩罚而不检查预算，则不获得硬预算结论。

式(17)含显式 J 系数；相对于完整协方差二次型的比例损失没有普遍 J 上界，因为完整交叉项可能相消。它没有把交叉协方差精确分解掉。owner 必须对共同样本、父模型、特征坐标、归一化与样本权重使用一致身份。若对样本行分片，各 owner 贡献完整特征协方差的加权和是另一个模型，不能与此参数列分片公式混用。

## 8. 写回舍入、实际验证与下一次实验的要求

若实际 logit 增量为 δ_actual=E_SUᵀh+e(h)，则损失对 logits 的梯度一范数不超过2，因此

\[
 |\Delta\ell_{\rm actual}|
 \le\sqrt2\|U^\top h\|_2+2\|e(h)\|_\infty,
\]

\[
 |\mathbb E\Delta\ell_{\rm actual}|
 \le\sqrt{2\,\operatorname{tr}(U^\top C U)}
       +2\mathbb E\|e(h)\|_\infty.
\tag{18}
\]

U 应取实际安装的权重差；若以计划更新计算，则还要把计划到安装差造成的 logits 误差并入 e。有限实验观察的最大 e 不自动给出人口误差界。保护和目标概率还需分别检查实际前向，不能由人口 NLL 上界替代。

这组推导提供三个具体决策：

1. 先明确要保持的输入分布与可验证的覆盖假设，再决定校准/风险矩阵；有限锚点上的低 KL 不自动变成总体损失保持。
2. 先计算保守预算与目标路径的必要可行性条件，避免在空的约束集合上反复优化。
3. 参数分片可用(17)构造有来源的块 Q，保留它的保守性和完整传输/前向成本。

当前四 κ 数据仅支持其本次有限结果；本文没有执行新的质量修复、宣称收敛到原历史参数、测得训练速度优势或完成 HIA 原生训练。

## 9. 文献与推导来源

第5节使用的有界独立随机变量指数界来自 Wassily Hoeffding, “Probability Inequalities for Sums of Bounded Random Variables,” Journal of the American Statistical Association 58(301), 13–30, 1963，DOI [10.1080/01621459.1963.10500830](https://www.tandfonline.com/doi/full/10.1080/01621459.1963.10500830)。已核对正式出版页和当期目录；2012年网页上线日期不替代1963年正式发表年份。这里给出由该标量界到网覆盖、协方差、损失及分片风险约束的完整推导，不作历史首创性声明。
