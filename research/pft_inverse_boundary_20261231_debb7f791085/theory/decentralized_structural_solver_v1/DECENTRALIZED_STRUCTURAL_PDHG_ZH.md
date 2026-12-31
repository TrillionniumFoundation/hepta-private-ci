# 结构保持头编辑的分布式原对偶求解

## 1. 结果与成立范围

本文继续固定父模型、最后 LayerNorm、未共享输出头及真实未编辑词表行的编辑问题。权重和特征坐标分片，端点与保护条件通过归约共同约束，结构风险通过行对锥共同约束。在精确算术、同步完整参与及可行性条件下，下面证明全部迭代收敛，以及有界测试集上的 O(1/N) 原对偶间隙。

算法采用已有 Chambolle–Pock 原对偶框架；本稿给出此处结构编辑问题的算子、显式投影、分片通信和完整证明实例。当前为解析结果，未执行 solver、模型前向、梯度训练或网络基准，也未宣称分布式更快。它构造给定父模型中的编辑，不由 input/output 唯一恢复历史全模型参数。

沿用已推送的[结构 minimax 稿](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f54e5b9591ab161fefc7f462a88c2d933437fb66/research/pft_inverse_boundary_20261231_debb7f791085/theory/structural_retention_minimax_v1/PROTECTED_LAYERNORM_MINIMAX_ZH.md)。记特征维数 d、编辑行数 k，P=I−11ᵀ/d，Γ=diag(γ)，β 为固定 LayerNorm 参数。W∈R^(k×d) 为相对同一父版本的累计增量。对 p=(i,j)，0≤j<i≤k，令 a_p=e_i−e_j，其中 e_0=0，行对数 J=k(k+1)/2。已证结构振幅为
\[
R(W)=\max_p\{|\beta^\top W^\top a_p|+\sqrt d\|P\Gamma W^\top a_p\|_2\}.
\tag{1}
\]

令 X=[K,H]∈R^(d×M)，M=m+n。固定端点时 C={T}，T=[0,D]；完整词表 margin 时，C 是保护列为零、目标列满足固定父 logits 导出的 margin 的闭凸多面体。统一问题为
\[
\min_W R(W)\quad\text{s.t.}\quad WX\in C.
\tag{2}
\]
假设问题可行，所用特征属于可见空间 U=span{β}+ran(ΓP)。前稿给出原、对偶最优值取得，从而这里鞍点存在。实际浮点特征若无法证明属于 U，应采用已证明的扩大支持集合，或独立证明本问题鞍点存在。

## 2. 线性算子与对偶域

定义
\[
(\mathcal AW)_p=(\beta^\top W^\top a_p,\sqrt d P\Gamma W^\top a_p),\qquad
\mathcal BW=WX.
\tag{3}
\]
对 z=((b_p,v_p))_p 定义 F(z)=max_p(|b_p|+||v_p||₂)。单块范数的对偶是 max(|s|,||u||)，最大块范数的对偶是这些块对偶范数之和。因此
\[
F^*=I_{\mathcal D},\qquad
\mathcal D=\{((s_p,u_p))_p:\sum_p\max(|s_p|,\|u_p\|_2)\le1\}.
\tag{4}
\]
直接证明：在 D 内，逐块 Cauchy–Schwarz 控制内积不超过 F。若块对偶范数之和超过1，在每块取同一幅度并沿取得块对偶范数的标量或向量方向，内积超过该幅度；放大幅度得到共轭正无穷。D 紧、凸、含零，且其中 ||(s,u)||₂≤√2。

令 σ_C(Y)=sup_(Z∈C)〈Y,Z〉。它是适当闭凸支持函数，可取正无穷，0 在有效域。记 z=(y,Y)、L=(A,B)、φ(z)=I_D(y)+σ_C(Y)，鞍点函数为
\[
\mathscr L(W,z)=\langle\mathcal LW,z\rangle-\phi(z).
\tag{5}
\]
对偶最大化 −σ_C(Y)，满足 y∈D、A*y+YXᵀ=0。固定端点时 σ_C(Y)=〈Y,T〉，将乘子改号即回到前稿端点对偶。伴随为
\[
\mathcal A^*y=\sum_pa_p(s_p\beta+\sqrt d\Gamma P u_p)^\top,\qquad
\mathcal B^*Y=YX^\top.
\tag{6}
\]
Γ 与 P 的顺序不能交换。

## 3. 显式投影

### 3.1 D 的欧氏投影

给定 ((s_p⁰,u_p⁰))，令 A_p=|s_p⁰|、B_p=||u_p⁰||。若 Σmax(A_p,B_p)≤1，输入已可行。否则引入 q_p≥0、Σq_p≤1。固定 q 后最佳点是
\[
s_p=\operatorname{clip}(s_p^0,-q_p,q_p),\qquad
u_p=\min(1,q_p/B_p)u_p^0,
\tag{7}
\]
其中 B_p=0 时直接取 u_p=0。剩余问题为
\[
\min_{q\ge0,\sum q\le1}\frac12\sum_p\{(A_p-q_p)_+^2+(B_p-q_p)_+^2\}.
\tag{8}
\]
KKT 条件给共同正乘子 λ，使 Σq_p(λ)=1。令 a=max(A_p,B_p)、b=min(A_p,B_p)，则
\[
q_p(\lambda)=
\begin{cases}
a-\lambda,&0\le\lambda\le a-b,\\
(a+b-\lambda)/2,&a-b\le\lambda\le a+b,\\
0,&\lambda\ge a+b.
\end{cases}
\tag{9}
\]
函数连续非增；总和为1时至少一块斜率严格为负，所以 λ 唯一。可按至多2J个断点排序，定位根所在区间后解线性方程，或按预先固定容差二分。平方根与投影舍入另行处理；下面的定理采用精确投影。每块不能各自使用完整预算1。

### 3.2 约束支持函数的 proximal

Moreau 恒等式给
\[
\operatorname{prox}_{\sigma\sigma_C}(V)=V-\sigma\Pi_C(V/\sigma).
\tag{10}
\]
固定端点时 Π_C(V)=T。margin 时保护列投影为0；每个目标列独立投影到
\[
z_y\ge b_0,\qquad z_y-z_j\ge b_j\quad(j\ne y).
\tag{11}
\]
固定 s=z_y 后，z_j=min(v_j,s−b_j)。令 c_j=v_j+b_j，一维目标为
\[
\tfrac12(s-v_y)^2+\tfrac12\sum_{j\ne y}(c_j-s)_+^2,\qquad s\ge b_0.
\tag{12}
\]
其导数 s−v_y−Σ(c_j−s)_+ 连续严格递增；唯一无约束根 s₀ 用排序后的分段线性方程求出，最终 s=max(b₀,s₀)。这里保留全部编辑 token 的竞争及真实 outside 最大 logit。每轮投影依赖 k；首次提取完整词表 outside 最大值的成本仍须计入。

## 4. 不形成大 Gram 的步长界

令 C₀=ββᵀ+dΓPΓ，L_k=Σ_pa_pa_pᵀ=(k+1)I_k−11ᵀ。其最大特征值 κ=1（k=1），或 κ=k+1（k≥2）。有
\[
\|\mathcal L\|^2=\lambda_{\max}(\kappa C_0+XX^\top).
\tag{13}
\]
证明：||AW||²=tr(L_k WC₀Wᵀ)，||BW||²=tr(WXXᵀWᵀ)。对 L_k 作行空间正交对角化，各权重行贡献 λ_iC₀+XXᵀ 的 Rayleigh 商。C₀ 半正定，最大值在最大 λ_i 取得。

无需计算特征值，可用
\[
\|\mathcal L\|^2\le U_L
=\kappa\{\|\beta\|^2+(d-1)\|\gamma\|^2\}+\|X\|_F^2.
\tag{14}
\]
因为 tr(ΓPΓ)=(1−1/d)||γ||²。右侧只需一次各 owner 平方和归约。用向外有效上界选 τ,σ>0 满足 τσU_L<1；界松会缩小步长、增加迭代成本。U_L=0 时 A=B=0：0∈C 则零编辑最优，否则不可行，无须迭代。

## 5. 迭代

选 W⁰、y⁰=Y⁰=0，W⁻¹=W⁰、W̄⁰=W⁰。每轮执行
\[
y^{n+1}=\Pi_{\mathcal D}(y^n+\sigma\mathcal A\bar W^n),
\tag{15}
\]
\[
V^n=Y^n+\sigma\bar W^nX,\qquad
Y^{n+1}=V^n-\sigma\Pi_C(V^n/\sigma),
\tag{16}
\]
\[
W^{n+1}=W^n-\tau(\mathcal A^*y^{n+1}+Y^{n+1}X^\top),\qquad
\bar W^{n+1}=2W^{n+1}-W^n.
\tag{17}
\]
这是固定特征上的凸一阶优化，不调用模型主体 BP；已知线性算子及其伴随仍有计算成本，也不构成有限次全模型解析恢复。

## 6. 完整的收敛证明

以下使用向量化内积，x=W，z=(y,Y)，L=(A,B)。设 ρ=√(τσ)||L||<1。更新可写为
\[
(z^n-z^{n+1})/\sigma+L(2x^n-x^{n-1})\in\partial\phi(z^{n+1}),\qquad
(x^n-x^{n+1})/\tau=L^*z^{n+1}.
\tag{18}
\]
对任意测试点 x、z∈dom φ，定义
\[
G_{n+1}(x,z)=\mathscr L(x^{n+1},z)-\mathscr L(x,z^{n+1}),\quad
E_n=\frac{\|x^n-x\|^2}{2\tau}+\frac{\|z^n-z\|^2}{2\sigma},
\]
\[
\Delta x_n=x^n-x^{n-1},\quad \Delta z_{n+1}=z^{n+1}-z^n,\quad
c_n=\langle L\Delta x_n,z-z^n\rangle .
\tag{19}
\]
由式(18)的次梯度不等式和 2〈a−b,b−c〉=||a−c||²−||a−b||²−||b−c||²，逐项得到
\[
G_{n+1}\le E_n-E_{n+1}
-\frac{\|\Delta x_{n+1}\|^2}{2\tau}
-\frac{\|\Delta z_{n+1}\|^2}{2\sigma}
+\langle L(\Delta x_{n+1}-\Delta x_n),z-z^{n+1}\rangle.
\tag{20}
\]
最后一项等于
\[
c_{n+1}-c_n+\langle L\Delta x_n,\Delta z_{n+1}\rangle
\le c_{n+1}-c_n+
\frac{\rho}{2\tau}\|\Delta x_n\|^2+
\frac{\rho}{2\sigma}\|\Delta z_{n+1}\|^2.
\tag{21}
\]
定义
\[
V_n=E_n-c_n+\frac{\rho}{2\tau}\|\Delta x_n\|^2.
\tag{22}
\]
Cauchy–Schwarz 和同一 Young 不等式给
\[
V_n\ge\frac{\|x^n-x\|^2}{2\tau}
+(1-\rho)\frac{\|z^n-z\|^2}{2\sigma}\ge0.
\tag{23}
\]
结合(20)–(22)：
\[
G_{n+1}\le V_n-V_{n+1}
-(1-\rho)\left\{\frac{\|\Delta x_{n+1}\|^2}{2\tau}
+\frac{\|\Delta z_{n+1}\|^2}{2\sigma}\right\}.
\tag{24}
\]
Δx₀=0，所以 V₀=E₀。求和并利用 V_N≥0：
\[
\sum_{n=1}^N G_n(x,z)\le
\frac{\|x^0-x\|^2}{2\tau}+\frac{\|z^0-z\|^2}{2\sigma}.
\tag{25}
\]
设平均点 x̂_N=N⁻¹Σxⁿ、ẑ_N=N⁻¹Σzⁿ。鞍点函数对 x 凸、对 z 凹，Jensen 不等式给
\[
\mathscr L(\hat x_N,z)-\mathscr L(x,\hat z_N)
\le\frac1N\left\{\frac{\|x^0-x\|^2}{2\tau}
+\frac{\|z^0-z\|^2}{2\sigma}\right\}.
\tag{26}
\]
对任意有界测试集合 B_x、B_z⊂dom φ，取右侧常数的上确界，得到相应 restricted gap 的 O(1/N) 界。Y 的完整有效域可能无界；不能把此结论替换成未经限制的有限全局 gap，也不能直接声称有限 N 的 x̂_N 已满足硬约束。

**全部迭代收敛。** 对任意鞍点 (x*,z*)，G_n(x*,z*)≥0。式(24)使 V_n 单调不增，并使 Σ||Δx_n||²、Σ||Δz_n||² 有限；式(23)保证迭代有界。有限维下取收敛子列，其相邻项和外推项因差分趋零而有同一极限 (x†,z†)。式(18)和闭凸函数次微分的闭图性给
\[
Lx^\dagger\in\partial\phi(z^\dagger),\qquad L^*z^\dagger=0,
\]
所以该极限是鞍点。再以此鞍点作测试点，V_n 有极限；差分趋零、迭代有界使 c_n 和式(22)中的最后一项趋零，故 E_n 有极限。沿已选子列 E_n→0，于是全序列 E_n→0。这证明 (xⁿ,zⁿ) 整体收敛到该鞍点，而非只证明存在一个好的子列。

整个证明允许秩亏和不可见方向；所需的是鞍点存在及严格步长条件，不假设权重唯一。它也没有自动覆盖掉线、异步旧消息、量化、近似投影或任意非可和算术误差。

## 7. 有限迭代的实际验收

### 7.1 对偶残差必须进入下界

有限迭代通常没有精确 A*y+YXᵀ=0。令 M=A*y。若已严格验证 y∈D，则 M 属于前稿原子集合 A₀；不能只因程序调用了投影就省略验证。可用向外上界 Q≥Σmax(|s_p|,||u_p||) 将 y 除以 max(1,Q) 得到有效成员，并重新计算残差。

固定端点时，令
\[
E=-YX^\top-M,\qquad b=-\langle Y,T\rangle .
\]
若已证明 R(W)≥c||WΠ_U||_F、c>0，则前稿残差推导给
\[
r_*\ge\frac{\max(0,b)}{1+\|E\Pi_U\|_F/c}.
\tag{27}
\]
分子向下、残差向上、c 取严格正下界，才得到有效数值下界。

margin 的每个目标列支持函数可直接核验。令乘子 Y 的分量为 Y_y、Y_j。它在该列支持函数有效域内当且仅当
\[
Y_j\ge0\ (j\ne y),\qquad \lambda_0=-\sum_iY_i\ge0.
\tag{28}
\]
令 λ_j=Y_j，则
\[
-\sigma_{C_t}(Y_t)=\lambda_0b_0+\sum_{j\ne y}\lambda_jb_j.
\tag{29}
\]
证明：可行集合的衰退方向含任意负向竞争行及共同正向移动，这给(28)的必要性；将 Y 写成约束负法向组合，得到支持函数上界，再取 z_y=b₀、z_j=b₀−b_j 同时达到它。保护列为零，对应任意 Y 的支持值为0。只有(28)被实际验证后，才能将各列式(29)相加作为 b，配合 E=−YXᵀ−M 使用(27)。

### 7.2 原可行性另验

固定端点问题在 T=TX†X 时，可在精确算术中修复任意 W 为
\[
W_{\rm f}=W+(T-WX)X^\dagger,\qquad W_{\rm f}X=T.
\tag{30}
\]
因为 WX 的每行已在 X 的行空间，乘 X†X 不改变它。修复增加的半径可用 R((T−WX)X†) 控制。伪逆、rank、实际存储和修复成本全部要计入，F32 存储也可能再次破坏精确等式。一般 margin 不能直接套用此固定端点修复。

真实候选验收应使用实际父/子 F32 字节的精确差；依次核目标、既定保护标准、结构半径及明确的原生误差合同。外推点或平均点的浮点小残差，不能冒充可行上界。完整理论中的硬零约束与实际实验预先声明的非零容差是不同对象。

## 8. 分片执行与通信量

取互不重叠且覆盖全部 d 坐标的 owner 分区 S₁,…,S_s。每个 owner 持有 W 的本地列、X 的本地行、γ/β 的本地坐标，以及各 u_p 的本地分量。s_p、Y、行号、父版本及约束合同共同一致。这里 Γ 为对角阵；一般稠密 Γ 不能不付跨块乘法成本而照搬此布局。

每轮按以下三个依赖顺序执行全局和归约，归约结果提供给全部 owner：

1. 对每个行对归约 βᵀv_p 与 1ᵀΓv_p，共2J个标量；同时归约 WX 的 kM 个标量。令 μ_p=(1ᵀΓv_p)/d，则本地 (PΓv_p)_S=Γ_Sv_(p,S)−μ_p1_S。
2. 更新投影输入后，归约每个 u_p 的本地平方和，共J个标量，以得到 B_p。共同求式(9)的 λ/q 后，本地缩放 u_p，共同截断 s_p；Y 的投影只依赖已共同持有的小矩阵。
3. 对投影后的 u_p 归约本地和，共J个标量，以构造伴随中的 P u_p。随后各 owner 本地计算式(6)、(17)。

因此保守实现每轮三个顺序 collective，归约向量总计
\[
4J+kM\quad\text{个标量}.
\tag{31}
\]
若 u⁰=0，在精确算术中每个 u_p 始终零均值：A 的向量分量属于 ran P，式(7)按全局共同标量缩放，保持该性质。因此可省第三次归约，变为两个 collective、3J+kM 个标量。浮点系统不能仅凭理想不变量删除实际校验或误差处理。

本地主要存储是 O((k+J)d_s+d_sM+kM)，本地每轮算术为 O(Jd_s+kd_sM)，另有共同 O(J log J) 的投影断点处理和目标列投影。这里没有构造 d×d 的 Gram；它也没有消除同步等待。

对已有 k=3,d=128,m=32,n=12 的结构规模，J=6、M=44：保守归约156个标量，即 binary64 数值载荷1248 B/轮。这是数值载荷，不含请求身份、网络头、验证或重传。树形上行归约加下行广播时，全网载荷为 2(s−1) 倍：14个 owner 是32,448 B/轮。N轮至少线性增长，不能把每轮载荷当整个训练成本，也不能预先给未测得的迭代数或速度结论。

共同完整分区是数学前提。缺失 owner、重复块、父版本不一致、某轮缺消息应使该轮不提交；把缺块补零或拼接独立局部最优解会改变原问题。这里的同步诚实算术证明不自动提供异步、抗恶意节点或账本共识结论。

## 9. 原生误差扩展与 HIA 的作用

若另有有效的全范围特征误差界 ν≥0，可按前稿改用
\[
R_\nu(W)=\max_p\{|\beta^\top v_p|+\sqrt d\|P\Gamma v_p\|+\nu\|v_p\|\}.
\tag{32}
\]
只需给 A 的每个块增加 νv_p。F 的块范数变成一个绝对值加两个欧氏范数，对偶块预算是三个对偶分量范数的最大值。式(8)每块增加第三个平方截断项，q 的条件变成 Σ_(l=1)^3(a_l−q)_+=λ；仍是有限分段线性标量问题。算子平方范数中的 C₀ 换成 C₀+ν²I，平方和步长界相应增加 κdν²，保守通信增加每对一个向量范数归约，成为5J+kM个标量。

ν 的适用范围必须来自实际模型误差依据。给一个参数值不等于证明了它。原生 logit 误差及 softmax 数值问题仍按前稿独立处理；只有对整个候选族有效且固定的 η，才可将 R_ν+η 的最小化等同于 R_ν 的最小化。

HIA 可以承载有限域解析、矩阵块乘法、精确归约和明确 ABI 的数值内核。本文没有给 HIA 免费的通信、自动全程序安全或必然性能优势。当前已测 Unit9/CSE 路线的完整成本仍慢于强 Python 大整数基线；新的 raw-F64/四字银行候选另行固定输入、资格和成本，不覆盖旧结果。

## 10. 接续实现的必要验证

可直接形成新的有限实现，先验证原/伴随内积、全局锥投影 KKT、margin 投影 KKT、分片与集中式同一轮迭代，再使用前稿有解析解的 d=3 保护例比较原/对偶上下界。有限资格仅验证这些固定对象，不证明任意浮点执行。

真实 checkpoint 候选需要另行冻结：父/子实际字节、γ/β、目标与保护特征、outside 最大值、精确目标或预定容差、允许的输入范围及误差依据。旧比较样本保持已曝光的用途。随后记录迭代次数、失败、数值修复、全部首次准备和通信成本，并与获得相同缓存及数据权限的集中式强基线比较。迭代收敛定理不代替实际任务质量、序列保持、NDU 收益或多节点吞吐。

## 11. 来源与新增内容

Chambolle–Pock, “A First-Order Primal-Dual Algorithm for Convex Problems with Applications to Imaging”, Journal of Mathematical Imaging and Vision 40, 120–145 (2011), DOI [10.1007/s10851-010-0251-1](https://link.springer.com/article/10.1007/s10851-010-0251-1)。已核出版社元数据，以及[作者公开技术稿](https://optimization-online.org/wp-content/uploads/2010/06/2646.pdf)的算法和 §3.1 相关证明；该公开稿标注2010年，不能冒称本次取得了期刊全文。没有声称 PDHG 或一般 O(1/N) 定理为本项目原创。

本稿给出当前结构头编辑问题的完整适配：全局行对对偶域、单标量投影、约束投影、精确算子范数、可加步长界、逐项能量证明、有限迭代下界、分片数据布局和通信账。解析条件、数值实现资格、真实 checkpoint 质量及部署性能分别验收，当前后三者不由本文直接闭合。

