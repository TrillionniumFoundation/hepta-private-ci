# 匹配扩散 FBSDE 的独立复算：动态能量、伴随鞅与误差组合

## 1. 已有成果、复算定位与独有检查

初始工作以 Git 父提交 5a2bee2f68a8856541198d034a680ea313cf9aad 的 [SHARED_KERNEL_FIELD_ZH.md](../shared_kernel_field_v2/SHARED_KERNEL_FIELD_ZH.md) 为基准。随后已只读核对 ROG 现场尚未进入该 Git 提交的 [matched_noise_fbsde_v1/PROOF_ZH.md](../matched_noise_fbsde_v1/PROOF_ZH.md)、配套脚本及独立静态审阅。它们已经推导匹配扩散指数变换、Gaussian 终端倾斜、乘子方差导数、FBSDE、零噪声界和高维成本。因此本目录定位为**独立复算与动态验证**，不把相同匹配噪声子问题再次计为新增理论闭合。

现场原证明 SHA-256 为 0cce785eb2a0c18a6e981aa985dbf2b9b76ca4844c40038cade715d7323f662e；原脚本为 9744e4357fe7461ebf3b4188d48e98f59e1f78918de53bdf4ce542250c7b93ba；独立静态审阅为 799d5e23bd8d0aed145eabc1011fa6c73d7b2b7d0cb684343c53e5490588f08e。该次读取是三个独立文件版本，不宣称为原子文件系统快照，也不从静态审阅推断当前是否已执行原数值协议。

| 项目 | 现场已有成果 | 本目录作用 |
|---|---|---|
| 指数变换、终端 Gibbs 法则、唯一边界乘子 | 原证明第2–4节已有 | 独立重推与另一实现复核 |
| 固定乘子的小噪声值函数收敛 | 原证明第5节已有显式 O(ε) 界 | 独立检查，并明确边界根收敛条件 |
| 非精确 mode 的补偿、固定样本界、二次解析基准 | 原证明与原脚本已有更完整处理 | 不取代或重复宣称这些成果 |
| 动态控制能量与伴随鞅 | 原脚本验证终端值函数和导数，未见 bridge 路径能量积分 | 用精确条件 bridge 律独立积分控制能量，并验证伴随鞅均值 |
| 终端均值/协方差 score 恒等式 | 原脚本采用终端损失导数与有限差分 | 另核对 Gaussian score 形式的梯度/Hessian |
| 候选策略误差与多 owner 组合 | 原证明以 Itô 最优性论证为基础 | 显式写出平方性能差与交叉项；属于经典论证的具体推论 |

两实现的求积变换不同：现场脚本使用带 mode 残差补偿的 Bregman 权重；本脚本用曲率 Gaussian proposal 及完整密度比，不把浮点 mode 当作精确驻点，也不宣称权重总是不超过1。原有文件及结果没有被修改或删除。

指数变换和 path-integral control 本身也是已发表方法。下面保留自包含推导以便核对实现，实验仅用1、2个二分类 gauge 坐标，没有训练或安装大模型。

## 2. 模型与必要的匹配条件

设 n 个中心的共享核矩阵 Γ≻0，词表大小 m≥2。去掉每行共同平移的 softmax gauge 后，使用正交基表示 logits 增量，向量坐标 x∈R^D，D=n(m−1)。行优先向量化的控制度量为

\[
G=\Gamma\otimes I_{m-1}\succ0,\qquad J(x)=\tfrac12x^\top G^{-1}x.
\]

固定完整词表交叉熵 L(x) 光滑、凸、非负，具有有界梯度与 Hessian；允许各中心有标签计数。backbone、中心、Γ、父 logits 与计数均已给定。取 ε>0、T>0，并规定

\[
dX_t=u_tdt+\sqrt\varepsilon G^{1/2}dB_t,\quad X_0=0,\qquad
C(u)=\tfrac12\mathbb E\int_0^T u_t^\top G^{-1}u_tdt .
\tag{1}
\]

控制是相应 Brownian 滤过下的平方可积适应过程。关键条件为

\[
\Sigma\Sigma^\top=\varepsilon G .
\tag{2}
\]

这不是任意 SGD 噪声、训练动力学或 FBSDE 自动具备的结构。Γ 退化时必须先限制到真实可实现像空间，不能直接套用本文的逆与满维 Gaussian 密度。终端边界是 E L(X_T)≤α；X_T 随机，未要求每个样本都满足 L(X_T)≤α。

## 3. 精确积分解与 FBSDE

对固定 λ≥0，罚问题值函数为

\[
\mathcal V_\lambda(t,x)=\inf_u
\mathbb E_{t,x}\left[\tfrac12\int_t^T u_s^\top G^{-1}u_sds+\lambda L(X_T)\right].
\]

其 HJB 及终端条件为

\[
\partial_t\mathcal V+\tfrac\varepsilon2\operatorname{tr}(GD^2\mathcal V)
-\tfrac12\nabla\mathcal V^\top G\nabla\mathcal V=0,\qquad
\mathcal V(T,x)=\lambda L(x).
\tag{3}
\]

令 Ψ=exp(−V/ε)。代入 D²V=−εD²Ψ/Ψ+ε∇Ψ∇Ψᵀ/Ψ²，两项二次梯度抵消，剩下线性后向热方程。因此

\[
\Psi_\lambda(t,x)=
\mathbb E\exp\!\left[-\frac\lambda\varepsilon
L\!\left(x+\sqrt\varepsilon G^{1/2}B_{T-t}\right)\right],\qquad
\mathcal V_\lambda=-\varepsilon\log\Psi_\lambda .
\tag{4}
\]

这仍是 D 维积分；显式表示不代表高维求值成本已解决。L≥0 给 0<Ψ≤1。有界梯度允许微分积分：

\[
\nabla\mathcal V_\lambda=\lambda\mathbb E_Q[\nabla L(Y)],
\qquad u^*(t,x)=-G\nabla\mathcal V_\lambda(t,x),
\tag{5}
\]

其中 Q 是 Y∼N(x,ε(T−t)G) 按 exp(−λL(Y)/ε) 重加权的概率分布。反馈有界，有限时域内平方可积，指数鞅可积条件亦满足。第7节的平方恒等式直接验证其最优性。

令 τ=T−t>0，Gaussian 分部积分还给出两组可交叉核对的公式：

\[
\nabla\mathcal V=\frac{G^{-1}(x-\mathbb E_QY)}\tau,\qquad
D^2\mathcal V=\lambda\mathbb E_QD^2L
-\frac{\lambda^2}{\varepsilon}\operatorname{Cov}_Q(\nabla L),
\tag{6}
\]
\[
D^2\mathcal V=\frac{G^{-1}}\tau
-\frac{G^{-1}\operatorname{Cov}_Q(Y)G^{-1}}{\varepsilon\tau^2}.
\tag{7}
\]

沿最优过程，P_t=∇V(t,X_t) 满足 dP_t=Z_t dB_t、P_T=λ∇L(X_T)，且 dX_t=−GP_tdt+√εG^{1/2}dB_t。这是本研究[共享核场推导](../shared_kernel_field_v2/SHARED_KERNEL_FIELD_ZH.md)所定义 FBSDE 的匹配扩散子类；尚未证明与 hepta-papers 的真实优化器或强耦合系数族等同，具体变量对应见[论文来源审计](../../audit_20261221_0bf8/PFT_PAPER_SOURCE_ALIGNMENT_ZH.md)。伴随是终端损失梯度的条件期望，已知 token 不会直接提供其数值。

若真实协方差 Q≠εG，却仍套式(4)，其真实 HJB 残差为

\[
\tfrac12\operatorname{tr}[(Q-\varepsilon G)D^2\mathcal V].
\tag{8}
\]

实验明确改变协方差并检查这一残差。

## 4. 终端法则与唯一的期望边界乘子

记 μ₀=N(0,εTG)、Z(λ)=E_{μ₀}exp(−λL/ε)。最优终端法则为

\[
\frac{d\mu_\lambda}{d\mu_0}(x)
=\frac{\exp[-\lambda L(x)/\varepsilon]}{Z(\lambda)}.
\tag{9}
\]

Doob 热核变换给出整条最优路径：相对零漂移路径的密度仅依赖终端，正是式(9)。因此给定终端后，中间状态仍服从原扩散的 Brownian bridge 条件律。

设 F(λ)=−εlogZ(λ)、ℓ(λ)=E_{μλ}L。微分归一化积分：

\[
F'(\lambda)=\ell(\lambda),\qquad
\ell'(\lambda)=-\frac{\operatorname{Var}_{\mu_\lambda}(L)}\varepsilon .
\tag{10}
\]

若 L 非常数，Gaussian 全支撑且有限 λ 的重加权处处正，方差严格正，故 ℓ 严格递减。令 L_inf=inf L，则 ℓ(λ)→L_inf：每个邻近最小值的开集有正 Gaussian 质量，高出固定间隔的损失被指数压低；交叉熵至多线性增长，积分有限。

于是 L_inf<α<E_{μ₀}L 时存在唯一有限 λ*>0 满足 ℓ(λ*)=α。该控制可行并满足互补条件，是原期望约束问题的唯一最优控制（按 dt×dP 几乎处处等价）。α≥E_{μ₀}L 时零控制最优；α=L_inf 的可达性须另查，不能把无限乘子当有限解。

最优能量由终端法则直接计算：

\[
C(u_\lambda)=F(\lambda)-\lambda\ell(\lambda)
=\varepsilon\operatorname{KL}(\mu_\lambda\|\mu_0)\ge0,\qquad
\frac{dC}{d\lambda}
=\frac\lambda\varepsilon\operatorname{Var}_{\mu_\lambda}(L).
\tag{11}
\]

路径 KL 等于终端 KL 的原因是最优路径密度仅依赖终端；一般控制只有数据处理不等式，不能无条件取等。

## 5. 小噪声极限与确定性参数场

式(9)的负对数包含

\[
\Phi_\lambda(x)=J(x)/T+\lambda L(x).
\tag{12}
\]

Φλ 强凸且强制，唯一极小点记 xλ。ε↓0 时，μλ 集中到 xλ，期望损失趋于 L(xλ)，F(λ)趋于 min Φλ，能量趋于 J(xλ)/T。这是强凸有限维积分的 Laplace 极限。原确定性问题具有有限正边界乘子时，由单调性及根两侧的收敛得到 λ*ε→λ*0。因而本节回复已有共享核端点优化。

为明确上述边界根推论，额外固定 L_inf<α<L(0)。写 ℓ₀(λ)=L(xλ)，隐函数定理给

\[
\ell'_0(\lambda)=
-\nabla L(x_\lambda)^\top
\left[G^{-1}/T+\lambda D^2L(x_\lambda)\right]^{-1}
\nabla L(x_\lambda)<0.
\]

若右侧为零，驻点方程给 xλ=0 且 ∇L(0)=0；凸性将推出 L(0)=L_inf，与严格边界矛盾。ℓ₀ 从 L(0) 连续递减到 L_inf，因此有唯一根 λ*₀。对每个固定 λ，前述集中给 ℓε(λ)→ℓ₀(λ)。取根左右任意两个固定正数 λ⁻<λ*₀<λ⁺，小 ε 时仍有 ℓε(λ⁻)>α>ℓε(λ⁺)。由 ℓε 的单调性，λ*ε 位于二者之间；让左右间隔趋零便得根收敛。这里没有给出根的统一速率，也未对随 ε 改变的 L、G 或 α 作此结论。

对任意式(1)控制，E X_T=∫E u_tdt。Jensen 与 Cauchy–Schwarz 给

\[
J(\mathbb E X_T)/T\le C(u),\qquad
L(\mathbb E X_T)\le\mathbb E L(X_T).
\tag{13}
\]

所以在本节凸终端、积分器及自由控制模型中，若允许直接选择确定性终端，随机控制不会降低原确定性最小能量前沿。其作用是求解已规定的有噪动力学。这不涉及非凸全网络训练。部署随机终端均值与抽取单个终端样本是不同验收对象；期望边界不能自动变成每个样本合格。

## 6. 跨 cell 何时可拆分

G 按 cell 分块对角且 L=Σ_iL_i 时，独立 Gaussian 块给 Z=∏_iZ_i、V=Σ_iV_i、ℓ=Σ_iℓ_i。owner 可以局部求积分、损失和方差，再使用共同 λ 解总边界。若各 logZ 有真实绝对误差界 δ_i，总值函数误差不超过 εΣ_iδ_i。高低阶浮点求积接近不自动构成这种真实包围。

若 G 有非零跨 cell 块，Gaussian 先验相关，Z 一般不分解。删除这些块、独立算局部反馈再相加会改变原问题。二维实验保存相关核与对角核的不同结果。真实高维稀疏积分、通信效率与陈旧更新没有由该小例解决。

## 7. 可组合控制误差的精确恒等式

对同一 G、ε、L、λ，任意平方可积适应控制 u 满足

\[
C(u)+\lambda\mathbb E^uL(X_T)-\mathcal V_\lambda(0,0)
=\frac12\mathbb E^u\int_0^T
\|u_t-u^*(t,X_t)\|_{G^{-1}}^2dt .
\tag{14}
\]

证明：对 V(t,X_t) 使用 Itô 公式，以 HJB 替换漂移，再对 uᵀG⁻¹u/2+∇Vᵀu+∇VᵀG∇V/2 配方。期望必须取在实际候选控制 u 的状态律下，不能替换成最优策略的状态分布。

对 λ*，若候选实际可行、0≤α−E^uL≤s，式(14)右侧上界为 η，则

\[
0\le C(u)-C(u^*)\le\eta+\lambda_*s .
\tag{15}
\]

若 owner 的总误差 e=Σ_ie_i，只知 a_i=E^u∫||e_i||²_{G⁻¹}dt，Minkowski 给 η≤(Σ_i√a_i)²/2。仅当各误差块在 G⁻¹ 内积下正交，才可用 η=Σ_ia_i/2；共享核一般需要交叉项。这为局部求积、通信与执行误差提供同一目标下的组合位置，没有假定实际多节点误差界已获得。

## 8. 复现与证据范围

运行：

    python3 check_matched_diffusion.py --output RESULTS.json

默认输出位于当前工作目录。只需 NumPy/SciPy，无网络、随机采样、模型或私有语料。Gauss–Hermite 以后验众数和曲率作重要性变换，避免小 ε 时直接在零均值 Gaussian 下遗漏稀有但占优的终端区。Newton、回溯、乘子括区与求根均有源码固定上限。

检查包括多 ε/λ 终端统计、64/128阶求积差、两种梯度/Hessian公式、独立有限差分 HJB、故意不匹配协方差、六个期望边界根、ε↓0、相关两cell、利用精确 bridge 条件律的路径能量积分与伴随鞅均值。路径能量另用10/18阶时间求积。

RESULTS.json 保存依赖版本、源码 SHA-256、所有数值与13项判断。它们是普通 F64 数值核对，不是向外舍入的严格积分包围，也不提供跨分布收益、物理多节点或训练提速证据。本节实数证明、浮点数值检查与已有真实模型验收各自保留其作用范围。

## 9. 已发表背景

- Kappen, H. J. (2005). Linear Theory for Control of Nonlinear Stochastic Systems. Physical Review Letters 95, 200201. https://doi.org/10.1103/PhysRevLett.95.200201
- Theodorou, E., Buchli, J., and Schaal, S. (2010). A Generalized Path Integral Control Approach to Reinforcement Learning. Journal of Machine Learning Research 11, 3137–3181. https://www.jmlr.org/papers/v11/theodorou10a.html
- Todorov, E. (2006). Linearly-solvable Markov decision problems. Advances in Neural Information Processing Systems 19. https://proceedings.neurips.cc/paper/2006/hash/d806ca13ca3449af72a1ea5aedbed26a-Abstract.html

以上文献提供匹配结构、指数变换与控制/推断关系的已发表背景。本节共享核坐标和具体公式均在正文给出推导。

## 10. 本地执行结果

最终源码 SHA-256 为 1a18389744d75d20c390ad710e127f68a84f3f383d8a8bb6ee323ff244a2fec3，与 RESULTS.json 中保存的身份一致。13项数值检查全部通过。最终本地运行耗时53.76秒，这个数值没有作为训练或硬件加速基准。

单cell使用 T=0.8、G=1.4、父 margin −0.4、目标期望 NLL α=0.2。确定性端点为1.3489983774，乘子4.6984463950，能量0.8124092064。

|ε|期望边界乘子|终端均值|最优控制能量|
|---:|---:|---:|---:|
|0.5|5.2734180847|1.4692800837|1.0477630204|
|0.2|4.9326836045|1.3985609411|0.9064981826|
|0.08|4.7928605327|1.3690731107|0.8500408068|
|0.02|4.7221419096|1.3540492711|0.8218169129|
|0.005|4.7043760748|1.3502631402|0.8147611298|
|0.001|4.6996326410|1.3492514391|0.8128795910|

六个期望 NLL 边界残差最大为2.51×10⁻¹⁴。全部比较中的高低阶求积差最大为1.28×10⁻¹³；独立有限差分 HJB 残差最大为5.54×10⁻⁸，乘子损失导数误差最大为3.92×10⁻⁹。ε=0.2、λ=1.3 时，路径积分能量与终端熵能量均约0.2489921099，两种时间求积的差异处在浮点精度范围，伴随鞅均值残差约1.11×10⁻¹⁶。

两cell相关核与删除非对角块后的值函数分别为1.8301500021与1.6841920621，明确显示核耦合会改变优化问题。此处误差均为实际浮点观测，未声明严格区间包围。
