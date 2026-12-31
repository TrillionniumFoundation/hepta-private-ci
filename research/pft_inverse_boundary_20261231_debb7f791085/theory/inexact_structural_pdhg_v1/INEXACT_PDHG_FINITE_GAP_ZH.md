# 结构 PDHG 的投影、通信与浮点误差：有限迭代界

## 1. 结论与基线

本稿在固定父模型、固定特征/LayerNorm、固定坐标分区和同一线性算子下，给出三个结果：

1. 对任意有限 N，用实际迭代点到有界测试域的距离及逐步误差上界，得到 restricted primal-dual gap 的有效上界，不预先假定迭代全局有界。
2. 若另有可核的统一轨迹包络和固定每步误差界，则上界为 C/N 加误差地板。固定 F64 本身不保证误差地板为零。
3. 若向量误差范数与下述 ε-次梯度缺陷分别可求和，且存在鞍点，则先从能量式推导迭代有界，再证明全序列收敛。不是先假定有界来证明它。

基线为固定提交 [9355d04a](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9355d04a20fb01f4f409273512d180acd25a046a/research/pft_inverse_boundary_20261231_debb7f791085/theory/decentralized_structural_solver_v1/DECENTRALIZED_STRUCTURAL_PDHG_ZH.md) 的精确稿，全文 16702 B，SHA256 aff6741ea84c35e062b143aa84f9ae1a4b1c3e486af69ff072c1e91c2cbe9b6e。旧精确稿、并行独立 peer 和已有 4096 步有限资格均不修改、不重跑。本稿没有新 solver、模型、native 或网络调用，也没有声称当前实现已产生下面要求的误差核验量。

记 x=W，z=(y,Y)，L=(A,B)，
\[
\phi(z)=I_{\mathcal D}(y)+\sigma_C(Y),\qquad
\mathscr L(x,z)=\langle Lx,z\rangle-\phi(z).
\]
所有范数采用原欧氏/Frobenius 几何。固定 τ,σ>0，并取一个已证明的常数 0≤ρ<1，满足
\[
\sqrt{\tau\sigma}\|L\|\le\rho<1. \tag{1}
\]
可由原稿的平方和 U_L 向外选取 ρ；不要求数值 SVD。原点/行号/outside、目标在编辑集合内、公共副本不重复计权等原合同仍适用。若另加物理 Frobenius 球或裁剪域，必须把它作为新问题/新 proximal 明确处理；下面的原始更新仍对应 primal G=0。

## 2. 有误差更新的精确含义

令 x^{-1}=x^0，\bar x^n=2x^n-x^{n-1}。每步要求实际存储状态有限，z^{n+1}∈dom φ，并存在可验证的 p_{n+1},d_{n+1} 和 ε_{n+1}≥0，使
\[
p_{n+1}=\frac{x^n-x^{n+1}}{\tau}-L^*z^{n+1}, \tag{2}
\]
\[
q_{n+1}=\frac{z^n-z^{n+1}}{\sigma}+L\bar x^n+d_{n+1}
\ \in\partial_{\varepsilon_{n+1}}\phi(z^{n+1}). \tag{3}
\]
定义为
\[
q\in\partial_\varepsilon\phi(v)
\iff
\phi(u)\ge\phi(v)+\langle q,u-v\rangle-\varepsilon
\quad\text{对所有 }u.
\]
因此 ε 的单位和作用是次梯度不等式的缺陷；它不是“投影坐标差”“二分区间宽度”或 proximal 子问题目标误差的同义词。尤其 y 不在 D 内或 Y 不在支持函数有效域时，φ(z)=+∞，不能用一个小 ε 掩盖。

p 包括真实伴随乘法/通信/舍入偏差；d 包括真实前向乘法偏差和投影最优性残差。若各项使用不同父版本或不同算子，必须先把偏差严格计入相对于同一冻结 L 的残差；仅有相同数组形状不够。

## 3. 带误差的单步能量式

对任意测试 x 和 z∈dom φ，沿用
\[
G_{n+1}(x,z)=\mathscr L(x^{n+1},z)-\mathscr L(x,z^{n+1}),
\]
\[
E_n=\frac{\|x^n-x\|^2}{2\tau}+\frac{\|z^n-z\|^2}{2\sigma},
\quad
c_n=\langle L(x^n-x^{n-1}),z-z^n\rangle,
\]
\[
V_n=E_n-c_n+\frac{\rho}{2\tau}\|x^n-x^{n-1}\|^2. \tag{4}
\]
由 (1) 和 Young 不等式，
\[
V_n\ge\frac{\|x^n-x\|^2}{2\tau}
+\frac{1-\rho}{2\sigma}\|z^n-z\|^2\ge0. \tag{5}
\]

把 (2)(3) 代入次梯度不等式，原稿的单步式精确增加
\[
e_{n+1}(x,z)=
\langle p_{n+1},x-x^{n+1}\rangle+
\langle d_{n+1},z^{n+1}-z\rangle+\varepsilon_{n+1}. \tag{6}
\]
具体地，primal 项为
\[
\langle L^*z^{n+1},x^{n+1}-x\rangle
=\Big\langle\frac{x^n-x^{n+1}}{\tau},x^{n+1}-x\Big\rangle
+\langle p_{n+1},x-x^{n+1}\rangle.
\]
dual 项由 (3) 给出另一个内积及 ε。其余交叉项仍为
\[
c_{n+1}-c_n+\langle L\Delta x_n,\Delta z_{n+1}\rangle
\le c_{n+1}-c_n+
\frac{\rho}{2\tau}\|\Delta x_n\|^2+
\frac{\rho}{2\sigma}\|\Delta z_{n+1}\|^2.
\]
故
\[
G_{n+1}(x,z)\le V_n-V_{n+1}
-(1-\rho)\left(
\frac{\|\Delta x_{n+1}\|^2}{2\tau}
+\frac{\|\Delta z_{n+1}\|^2}{2\sigma}\right)
+e_{n+1}(x,z). \tag{7}
\]
这里没有假设 e 非负；后续只使用它的有效上界。

## 4. 有限 N：不用未证明的迭代全局界

固定非空有界测试域 B_x 与 B_z⊂dom φ，记
\[
D^x_j=\sup_{x\in B_x}\|x^j-x\|,\qquad
D^z_j=\sup_{z\in B_z}\|z^j-z\|,
\]
\[
C_B=\sup_{x\in B_x,z\in B_z}
\left(\frac{\|x^0-x\|^2}{2\tau}+\frac{\|z^0-z\|^2}{2\sigma}\right).
\]
给出真实误差上界 \|p_j\|≤a_j、\|d_j\|≤b_j、ε_j≤e_j。定义对实际存储点的数学平均
\(\hat x_N=N^{-1}\sum_{j=1}^N x^j,\hat z_N=N^{-1}\sum_{j=1}^N z^j\)。
由 V_0=E_0、(5)(7) 求和及 Jensen，
\[
\boxed{\quad
\mathcal G_{B_x,B_z}(\hat x_N,\hat z_N)
\le \frac{C_B+\sum_{j=1}^N(a_jD^x_j+b_jD^z_j+e_j)}{N},
\quad} \tag{8}
\]
其中
\[
\mathcal G_{B_x,B_z}(u,v)
=\sup_{x\in B_x,z\in B_z}\{\mathscr L(u,z)-\mathscr L(x,v)\}.
\]
这是有限 N 的确定性不等式。该部分甚至不要求已知存在鞍点；只需所有实际状态及 (1)–(3) 有效。若测试域包含鞍点，restricted gap 非负；仅取一个鞍点作为测试域时，它仍可能对非鞍点为零。因此小 restricted gap 不自动证明全局 gap、硬约束可行或模型质量。

D_j 是可在有限运行后核对的量，不是未经证明的统一常数。若测试域在以 x_c,z_c 为中心、半径 R_x,R_z 的球内，可用
\[
D^x_j\le\|x^j-x_c\|+R_x,\qquad
D^z_j\le\|z^j-z_c\|+R_z. \tag{9}
\]
这些范数可向外核验。迭代若增长，界会随之变差；不能把测试域有界误读成实际迭代也被该球约束。

### 4.1 当前结构问题的更具体形式

取 B_x={W:\|W\|_F≤R_W}，B_z=D×({Y∈dom σ_C:\|Y\|_F≤R_Y})。实际 y^j 必须严格在 D 内。无 ν 扩展时，D 的欧氏半径≤√2，所以 dual 误差分为 d_j=(d^y_j,d^Y_j) 后，
\[
|\langle d_j,z^j-z\rangle|
\le 2\sqrt2\,\|d^y_j\|
+(\|Y^j\|_F+R_Y)\|d^Y_j\|_F. \tag{10}
\]
ν 扩展含三种对偶分量，√2 改成 √3。公共 scalar/矩阵副本只计一次，其复制数量不改变这些范数。

初始化 z^0=0 时，
\[
C_B\le \frac{(\|W^0\|_F+R_W)^2}{2\tau}
+\frac{2+R_Y^2}{2\sigma}, \tag{11}
\]
ν 扩展中的 2 改为 3。R_W/R_Y 是测试域定义；若没有独立证据，不能说该域包含原问题所有鞍点。

### 4.2 实际平均也有舍入

(8) 的平均是在实数意义下对实际存储点求平均。若输出的是另一次 F64 平均 \(\tilde x,\tilde z\)，须证明它仍处于所需 domain，并另核
\(\|\tilde x-\hat x\|\le\omega_x\)、\(\|\tilde z-\hat z\|\le\omega_z\) 和
\(\phi(\tilde z)-\phi(\hat z)\le\omega_\phi\)。
对以零为中心半径 R_x,R_z 的测试域，(8) 右侧再加
\[
\|L\|(R_z\omega_x+R_x\omega_z)+\omega_\phi. \tag{12}
\]
固定端点 C={T} 时可用 \(\omega_\phi\le\|T\|_F\|\tilde Y-\hat Y\|_F\)。本稿所述 margin 集合也有共同支持点：每个目标列取 z_y=b_0、z_j=b_0-b_j，保护列取零；在正确支持函数 domain 内，σ_C 就是与该点的内积，因而同样可界定。无 domain 核验时不能调用该公式。

## 5. 如何给 ε 和 d 一个可复查的含义

对任何 proper closed convex φ，有 Fenchel 判据
\[
\phi(v)+\phi^*(q)-\langle q,v\rangle\le\varepsilon
\ \Longrightarrow\ q\in\partial_\varepsilon\phi(v). \tag{13}
\]
本问题
\[
\phi^*(q_y,q_Y)=F(q_y)+I_C(q_Y),\quad
F(q_y)=\max_p(|q_{s,p}|+\|q_{u,p}\|).
\]
ν 扩展时 F 再增加一个欧氏范数，其余 Fenchel 论证不变。

因此可以选择一个精确可行的 c∈C，严格验证 y∈D、Y∈dom σ_C，任取 q_y，并用
\[
\varepsilon=
F(q_y)-\langle q_y,y\rangle+
\sigma_C(Y)-\langle c,Y\rangle\ge0,\quad q=(q_y,c). \tag{14}
\]
再定义
\[
d=q-\left(\frac{z^{j-1}-z^j}{\sigma}+L\bar x^{j-1}\right).
\]
(14) 的两项分别非负，来自两组 Fenchel 不等式。向上包围其和、向上包围 d 的范数即可进入 (8)。这是一条充分核验接口，并未声称它的界总是很紧或没有计算成本。

固定端点时 c=T，第二项精确为零。margin 时，对每个目标列须实际验证 Y_j≥0(j≠y)、−Σ_iY_i≥0，然后使用原稿已证的支持函数公式；用一个满足所有 margin 的 c 才能应用 (14)。不能在 Y 不属于该有效域时仅报告一个有限支持值。

若近似投影输出 y 稍微超出 D，可先做有依据的收缩，再对最终存储值重新核验 D 成员条件；修复改变的残差仍进入 (2)(3)。对 Y 的 domain 修复同理。二分根容差、一个成功的 projection 函数返回码，均不替代上述成员和缺陷核验。

L 含 √d 时，严格残差可能含非有理系数。实际 F64 状态可当作精确 dyadic，但不能因此把 L 的所有系数当成同一 F64 值。可采用有向包围或已证明的系数近似误差，并将其计入 p/d；本稿没有新增此计算器。

## 6. 固定精度的地板，以及一种不够的误差定义

如果在所考察的 N 步中，另外已核得 D^x_j≤D_x、D^z_j≤D_z，且 a_j≤δ_x、b_j≤δ_z、e_j≤δ_ε，则
\[
\mathcal G_{B_x,B_z}(\hat x_N,\hat z_N)
\le C_B/N+D_x\delta_x+D_z\delta_z+\delta_\varepsilon. \tag{15}
\]
这是一个上界地板，不是断言真实误差必定等于该值。若 D_x/D_z 只是在当前有限前缀测得的最大值，结论也只针对该前缀；未证轨迹统一有界时不能将它写成无限运行的固定常数。若只有标量 ε 缺陷、p=d=0，则 δ_ε 地板不需要轨迹半径。

固定 F64 允许某些运算恰好精确，也可能在后期有持续的非零舍入残差。只有实际算术及输入范围给出的界才可使用；声明一个趋零的 tolerance 并不会令硬件误差自动趋零。NaN/Inf、溢出、未纳入的下溢或错误父版本不满足本稿的有限状态/冻结算子假设。

**反例：proximal 目标误差可求和，仍不保证全序列收敛。** 取 L:R→R²，Lx=(x,0)，φ≡0，x⁰=0、z⁰=0，τσ<1。始终令 xⁿ=0，并在第二个 dual 坐标每步增加 1/n。精确 proximal 本应返回 z^{n-1}，该近似点的 proximal 子问题目标误差为 1/(2σn²)，其和有限；但 zⁿ 第二坐标为调和和，发散。primal 更新仍精确，因为 L* 不看该坐标。

这里对任何有限 ε 都有 ∂_ε0={0}，所以 (3) 中的 d_n 范数必须至少为 1/(σn)，不满足下面的可求和条件。该例也可放入固定端点问题的冗余零 feature 列对应的 dual 方向。它说明不能把 proximal 目标误差平方级的收敛直接改名为本稿的 ε-次梯度条件。

## 7. 可求和误差：先导出有界，再导出收敛

现在增加鞍点 (x*,z*) 存在的假设，并要求有已证明的上界序列
\[
\sum_{j\ge1}a_j<\infty,\qquad
\sum_{j\ge1}b_j<\infty,\qquad
\sum_{j\ge1}e_j<\infty. \tag{16}
\]
这三个量分别界定 (2) 的向量残差、(3) 的向量残差、(3) 的 ε 缺陷，不是 proximal 目标误差的混合标签。

以鞍点作测试点，则 G_j(x*,z*)≥0。由 (5)，
\[
\|x^j-x^*\|\le\sqrt{2\tau V_j},\qquad
\|z^j-z^*\|\le\sqrt{\frac{2\sigma}{1-\rho}V_j}.
\]
令
\[
\alpha_j=\sqrt{2\tau}\,a_j+
\sqrt{\frac{2\sigma}{1-\rho}}\,b_j,\quad
A_N=\sum_{j=1}^N\alpha_j,\quad S_N=\sum_{j=1}^Ne_j.
\]
(7) 丢掉非负 gap 与耗散项后给
\[
V_j\le V_{j-1}+\alpha_j\sqrt{V_j}+e_j.
\]
设 \(\mathcal M_N=\max_{0\le j\le N}\sqrt{V_j}\)。对任意前缀求和，在达到最大值的位置取界：
\[
\mathcal M_N^2\le V_0+A_N\mathcal M_N+S_N,
\]
从而
\[
\boxed{\quad
\mathcal M_N\le\frac{A_N+\sqrt{A_N^2+4(V_0+S_N)}}2.
\quad} \tag{17}
\]
由 (16) 得到全局有限的 \(\mathcal M_\infty\)，这才证明了实际迭代有界；没有预先假定它。V_0 含某个鞍点距离，故此存在性界不是已计算的数值半径，除非另有鞍点范围依据。有限 N 的可核界仍可直接用 (8)(9)。

再保留耗散项并求和：
\[
(1-\rho)\sum_{j\ge1}
\left(\frac{\|\Delta x_j\|^2}{2\tau}
+\frac{\|\Delta z_j\|^2}{2\sigma}\right)
\le V_0+\mathcal M_\infty A_\infty+S_\infty<\infty. \tag{18}
\]
所以相邻差趋零。有限维取收敛子列；p_j,d_j,ε_j 均趋零，外推点与该子列同极限。ε-次梯度不等式、φ 的下半连续性给极限关系
\[
Lx^\dagger\in\partial\phi(z^\dagger),\qquad L^*z^\dagger=0.
\]
这里 ε-图闭性的使用可直接验证：用任一固定 dom φ 内测试点先界定 φ(z^j) 的上方，再对次梯度不等式取极限；不会假设 φ 在边界处处连续。该子列极限是鞍点。

对这个鞍点，(7) 的误差上界总和有限。令 t_j 为这些非负上界，则 \(V_n+\sum_{j>n}t_j\) 单调不增且有下界，故 V_n 有极限。差分趋零和迭代有界使 c_n 及 (4) 的最后一项趋零，因此 E_n 有极限；沿选定子列它趋零，于是全序列 (x^n,z^n) 收敛到同一鞍点。

有界测试域的 D^x_j/D^z_j 也随之统一有界，(8) 给 O(1/N)。这只是充分条件。有限次实验不能证明所有未来误差的无限和有限；需要一个对全部未来步成立的精度/误差策略。可预先给出例如 a_j,b_j,e_j≤C/(j+1)^(1+κ)、κ>0 的严格可实现策略，但现有固定 F64 代码尚没有该保证。

## 8. 把通信、算术和近似投影接到同一误差账

令 \(\tilde f_j\) 是实际送入 dual 步的前向向量，\(\tilde g_j\) 是实际送入 primal 步的伴随向量。可以逐字节确定实际状态，再按
\[
p_j=\underbrace{\frac{x^{j-1}-x^j}{\tau}-\tilde g_j}_{\text{更新算术残差}}
+\underbrace{\tilde g_j-L^*z^j}_{\text{伴随/通信偏差}},
\]
\[
d_j=\underbrace{q_j-\left(\frac{z^{j-1}-z^j}{\sigma}+\tilde f_j\right)}_{\text{投影最优性/dual 更新残差}}
+\underbrace{\tilde f_j-L\bar x^{j-1}}_{\text{前向/外推/通信偏差}}. \tag{19}
\]
每项符号由实际存储状态定义；上界可分别求后相加。这样不要求将全部误差归到一个未经定义的“浮点 tolerance”。

对坐标列分片 \(L=[L_1,\ldots,L_s]\)，若完整收到所有一次贡献，前向归约误差可由各贡献的全局向量误差范数之和及归约舍入误差界控制。伴随结果落在互不重叠的物理坐标块时，各本地误差平方和给全局平方范数，不需要概率独立假设。公共 s/Y 副本不重复加入数学目标。

P 的均值归约/广播会影响多个坐标；对应误差必须按全部受影响坐标计算，不能只取一个 owner 的局部标量误差作为整个向量误差。稠密 Γ、缺失分块、重复贡献或更换 feature/body 都需要另行建立相对于冻结 L 的偏差界。

原稿 4J+kM 或 5J+kM 是数值 payload 账。传输误差上界、向外区间、身份/轮次、重传和独立残差检查可能增加数据和算术成本，本稿不给它们免费预算，也不把 8-byte scalar 视为通用的严格误差表示。

## 9. 迟到、异步、掉线：能用什么，尚不能用什么

这份证明要求能定义单一的实际状态序列 x^n,z^n。每次提交必须有固定父/特征/分区身份、明确逻辑轮次、每个坐标块恰好一份，以及可核对的原/伴随输入。未经建模的局部时钟状态拼接不自动满足 (2)(3)。

例如第 r 个 owner 的前向值迟到 d_{r,n} 步，0≤d_{r,n}≤min(D,n)，且各块仍属于同一冻结算子，则其偏差为
\[
f_n=\sum_rL_r(\bar x^{\,n-d_{r,n}}_{S_r}-\bar x^n_{S_r}).
\]
因此
\[
\|f_n\|\le\sum_r\|L_r\|
\sum_{t=n-d_{r,n}+1}^n\|\Delta\bar x^t_{S_r}\|,
\quad
\Delta\bar x^t=2\Delta x^t-\Delta x^{t-1}. \tag{20}
\]
这可以计入有限 N 的误差账。若额外已证明 \(\sum_t\|\Delta\bar x^t\|<\infty\)，有限 D 可据此给该迟到误差的可求和性；伴随使用迟到 z 时需要相应的 dual 路径变化条件。

原精确证明只有相邻差平方可求和，不能推出绝对变化量可求和；更不能循环地拿尚未证明的有误差轨迹来满足它。仅有“延迟有界”“每个 owner 偶尔在线”不足以调用第7节。另有专门异步算法与步长理论时，应另立模型和证明，不能借用本稿代替。

丢失 owner 而补零会产生例如 −L_r\bar x_{S_r} 的偏差，可能不小也不可求和。若采用不完整轮次不提交的策略，逻辑迭代 N 只计完整提交；等待、失败轮次、重传仍计真实资源成本。该策略不凭空提供吞吐、可用性或抗恶意节点结论。

## 10. 下一实现所需的有限接口

| 项目 | 每步需要的对象或有效上界 | 当前状态 |
|---|---|---|
| 固定数学问题 | parent/body/feature/partition，τ、σ、ρ 的外部绑定 | 沿用原稿条件，未新增真实运行 |
| 实际状态 | x^{j-2},x^{j-1},x^j,z^{j-1},z^j 及实际外推输入 | 需要实现保存/滚动复核 |
| 原始残差 | (2) 的 p_j 范数向外界 a_j | 现有代码未提供此完整 oracle |
| 投影条件 | z^j∈dom φ，(13)/(14) 或等价充分证明 | 近似 root 容差本身不够 |
| dual 残差 | (3) 的 d_j 范数界 b_j、ε_j 界 e_j | 需要对实际通信/舍入逐步核 |
| finite gap | 测试域、D^x_j/D^z_j、累计 aD+bD+e、平均误差 | (8)(12) 是接口，不是已测结果 |
| 质量准入 | 实际候选目标、保护、结构振幅、原物理预算/native合同 | 与 restricted gap 独立 |
| 分布式成本 | 完整/失败轮次、字节、同步等待、复核与重传 | 无新测量 |

严格区间/精确归约可用于建立这些上界；HIA 的已有整数 Gram 资格不能替代投影 domain、sqrt、平均或整轮残差证明。新增实现应先冻结输入、误差表示、计数和有限正/拒绝案例。这里尚未创建或执行该资格。

## 11. 原始来源与读到的范围

Chambolle–Pock 的 [2010 作者技术稿](https://optimization-online.org/wp-content/uploads/2010/06/2646.pdf)给出原精确框架；本次读取算法及 §3.1 的相关定义和定理，不声称全文审阅 51 页或取得期刊 PDF 的字节身份。

Rasch–Chambolle 的 [arXiv:1803.10576v3](https://arxiv.org/abs/1803.10576v3)及[2020 期刊正文](https://link.springer.com/article/10.1007/s10589-020-00186-y)已有 inexact primal-dual 研究。本次实际读取公开正文的 type-2 定义、有关误差分解和下降式，以及 §3.2 的相关收敛陈述；未审整篇 40 页作者稿或全部数值实验。其 type-2 条件明确区别于 proximal 目标误差。出版元数据为 Computational Optimization and Applications 76:381–430 (2020)，DOI 10.1007/s10589-020-00186-y。

本稿 (2)–(20) 按本仓固定 G=0 的 V_n 重新逐项推导，给出结构域、实际状态、通信残差和有限核验接口。它不声称一般 inexact PDHG、可求和误差理论或 O(1/N) 为首次发现。
