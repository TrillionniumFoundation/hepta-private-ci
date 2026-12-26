# 固定 HAR affine head：强凸性、BVLS 缩放与真实定点损失界

**状态：独立理论补充候选。** 不修改 DESIGN_FREEZE_V2、七臂算法、阈值或既有执行协议；本片只读原源码和文档，新增 import、资格、正式数据读取、Reader/native、训练均为0。以下是满足原输入/参数/舍入/来源合同后的条件结论。

## 1. 固定特征与目标

固定一个 seed、本代真实 parent \(p\) 及训练集。令 \(Q=2^{24}\)、\(\Delta=Q^{-1}\)，只有 V12、local12、bias 共25项可塑：
\[
 K=[-1,1]^{24}\times[1/4,3/4],\qquad K_\Delta=K\cap\Delta\mathbb Z^{25}.
 \tag{1}
\]
每窗16×12，Q/K、mask、坐标和归一化固定。原 Reader 从整数 q/k 算出的 \(W_{ik}\) 依赖输入及固定 Q/K，不依赖待学 \(\theta\)。令
\[
 a_{ik}={W_{ik}\over\sum_{r\le i}W_{ir}},\quad
 \mu_i=\sum_{k\le i}a_{ik}x_k,\quad
 \phi=\left({1\over32}\sum_i\mu_i,{1\over32}\sum_i x_i,1\right),\quad
 f_\theta=\phi^\top\theta .
 \tag{2}
\]
这是原整数 W 的有理数归一化，不是 softmax。原域保证 W>0，
\(\|\phi_v\|_1,\|\phi_l\|_1\le1/8\)，因而
\[
 \|\phi\|_2^2\le33/32,\qquad f_\theta\in[0,1]\quad(\theta\in K).
 \tag{3}
\]
区间保证不等于统计校准。实际整数 Reader 只在 \(K_\Delta\) 上定义；不能把实数 K 上的 surrogate 与整数程序混为一谈。这沿用原 architecture 窄审的明确修正。[S1,S5,S7,S9]

对固定 N 个样本（全代256或batch16），共同目标为
\[
 F(\theta)={1\over2N}\|\Phi\theta-y\|^2+
           {\lambda\over2}\|\theta-p\|^2,\quad\lambda=1/1024.
 \tag{4}
\]
bias 同样参与正则；p 在本代固定，不随当前 batch 改变。[S1,S2]

## 2. 连续 box ridge 的存在、唯一性和 KKT

\[
 g(\theta)={\Phi^\top(\Phi\theta-y)\over N}+\lambda(\theta-p),\quad
 H={\Phi^\top\Phi\over N}+\lambda I,\quad
 \mu I\preceq H\preceq LI,\quad
 \mu=1/1024,\ L\le1057/1024 .
 \tag{5}
\]
证明：对单位 u，\(u^\top\Phi^\top\Phi u/N\le N^{-1}\sum_i\|\phi_i\|^2\le33/32\)。
完整 \(\lambda I_{25}\) 给出严格正下界，不要求 Φ 满列秩。

K 非空、紧且凸，F 连续，所以存在最小点；\(\mu>0\) 强凸使
\(\theta_*=\arg\min_KF\) 唯一。H 的条件数至多1057。每代的数据和 parent 可能改变，
所以该唯一性不表示各代共享一个最小点，也不证明轮换 batch 的总目标单调。

box 最优条件为：下界坐标 \(g_j(\theta_*)\ge0\)，上界坐标 \(g_j(\theta_*)\le0\)，
内部坐标 \(g_j(\theta_*)=0\)。一般不能直接 clip 无约束 ridge 解来替代 box 最优点：
非对角 H 会耦合坐标。原代码调用 BVLS，没有作此替换。[S1,S2,S3,S8]

## 3. 281×25 BVLS 实际目标的缩放正确

原 fit_box 把 exact Fraction φ 一次转成 binary64 \(\widetilde\Phi\)，构造
\[
 A=\begin{bmatrix}\widetilde\Phi/16\\I_{25}/32\end{bmatrix},\quad
 d=\begin{bmatrix}y/16\\p/32\end{bmatrix}.
\]
SciPy 源码目标是 \(\frac12\|A\theta-d\|^2\)，所以
\[
 \frac12\|A\theta-d\|^2
 =\frac1{512}\|\widetilde\Phi\theta-y\|^2+
  \frac1{2048}\|\theta-p\|^2.
 \tag{6}
\]
N=256、sqrt(N)=16、sqrt(λ)=1/32，全都对齐。没有漏掉 N、重复乘1/2或把 λ
当作 sqrt(λ)。额外25行是正则，不是增加了25个标签样本。独立 gradient/objective
重算也分别使用 \(1/N,\lambda\) 和 \(1/(2N),\lambda/2\)。[S3,S4,S8]

式(6)以“所存 binary64 数本身作为精确实数”解释；它不表示 \(\widetilde\Phi=\Phi\)，
也不表示浮点线性代数零误差。lsq_solver="exact" 指 dense QR/SVD 路径，不是有理数精确解。
identity 正则块仍使这个浮点输入定义的实数二次目标唯一强凸。

转换误差可单独表达。bias 特征1精确，定义
\[
 a=\max_i\sum_{j=1}^{24}|\widetilde\phi_{ij}-\phi_{ij}|,\quad
 \varepsilon_\Phi=a+\tfrac12a^2 .
\]
由于 \(|(\widetilde\phi_i-\phi_i)^\top\theta|\le a\) 且 \(|f_i-y_i|\le1\)，
\[
 \sup_{\theta\in K}|\widetilde F(\theta)-F(\theta)|\le\varepsilon_\Phi.
 \tag{7}
\]
这是可由原 Fraction 和实际 binary64 hex 精确定义的界，本片未读取正式矩阵，不填未计算的 a。
若另证通常 binary64 相对舍入界且无下溢，可进一步用 \(a\le2^{-55}\)；
主结论不依赖这个可选平台假设。

原 projected-gradient \(10^{-8}\)、primal \(10^{-12}\)、solver tol \(10^{-10}\)
是数值接纳规则，不能写成“目标误差≤10^-8”的严格差距上界。独立 math.fsum 与
34人工案例也不是所有正式矩阵的全局舍入证明。500 是原主循环参数，BVLS 初始化另计
至多25次；不能据此声称全部内层 lstsq 调用≤500。**未发现原目标缩放错误。**

## 4. Reader 与 surrogate 的误差，以及完整 Brier 换算

对同一合法 \(\theta\in K_\Delta\)，value/local dot 各舍入≤Δ/2。
非负归一权重不放大 value 误差，relation 再 nearest-even，故 relation 总误差≤Δ。
mixed 的整数除2采用 toward-zero，其新增误差≤Δ/2，因此每行误差≤5Δ/4；
最终均值 nearest-even 再加Δ/2。原域内 clamp 全不活跃，得到
\[
 |s_Q-f_\theta|\le\kappa,\quad \kappa=7\Delta/4.
 \tag{8}
\]
令 \(F_Q\) 用真实 Reader 分数代替式(4)中的 f，保留同一正则。因
\(s_Q,f,y\in[0,1]\)，半平方损失在该域上是1-Lipschitz：
\[
 |F_Q(\theta)-F(\theta)|\le\kappa\quad(\theta\in K_\Delta).
\]
所以对任意两个合法参数点 u,v，
\[
 |[F_Q(u)-F_Q(v)]-[F(u)-F(v)]|\le2\kappa=7\Delta/2.
 \tag{9}
\]
完整 Brier 没有1/2：单点目标误差≤2κ，两模型差的误差≤4κ=7Δ。
点态统一界也适用于预先固定、非负且和为1的 subject-class macro 权重；
但它只是同一数据集同一参数的连续/定点对照，不能把训练最优性转移到 V/E。

对本代 parent p，真实训练 Brier \(B_Q\) 有
\[
 B_Q(u)-B_Q(p)
 \le 2[F(u)-F(p)]+4\kappa-\lambda\|u-p\|^2.
 \tag{10}
\]
这里明确扣掉正则变化。原采用阈值1/512仍用于完整 Brier，不因证明使用半平方而改变。
[S1,S2,S5,S7]

## 5. 理想连续最优点量化后的严格界

以下不是声称实际 SciPy 返回精确最优点。

令 \(q_*=\Pi_{K_\Delta}\theta_*\)，\(\delta=q_*-\theta_*\)，采用原逐坐标 nearest-even
和 box 端点截断。有 \(\|\delta\|^2\le25\Delta^2/4\)。每个 box 端点都在 Q24 网格：
边界坐标量化后不变；内部坐标的最优梯度为0。因此
\(g(\theta_*)^\top\delta=0\)，而二次展开给出
\[
 0\le F(q_*)-F(\theta_*)
 =\tfrac12\delta^\top H\delta
 \le25L\Delta^2/8.
 \tag{11}
\]
这个 \(O(\Delta^2)\) 依赖“精确 box 最优点 + 矩形端点对齐网格”，不能直接套给任意近似 x。

有限网格上的真实 \(F_Q\) 有最小点 \(z_Q\)；这里只用它作比较，不搜索它。
由 \(F(\theta_*)\le F(z_Q)\) 和式(9)的两端误差：
\[
 0\le F_Q(q_*)-\min_{K_\Delta}F_Q
 \le25L\Delta^2/8+2\kappa.
 \tag{12}
\]
这不证明实际离散目标强凸、可微或最小点唯一，也不把量化 BVLS 当成离散全局 oracle。

### 对实际近似解，必须另记数值误差

原 raw x 允许最多 \(10^{-12}\) primal 误差。仅为分析定义
\(\bar x=\Pi_Kx\)；不改变“先核 raw x，再唯一量化”的原代码。
端点对齐网格保证原 candidate \(u=\Pi_{K_\Delta}x=\Pi_{K_\Delta}\bar x\)。

若另有严格有效的
\(\widetilde F(\bar x)-\min_K\widetilde F\le\varepsilon_{\rm solve}\)，令
\[
 \rho=5\Delta/2,\quad G=\sqrt{33/32}+\lambda\sqrt{385}/2 .
\]
K 的直径为 \(\sqrt{385}/2\)，故在 K 内 \(\|\nabla F\|\le G\)。
由式(7)、smoothness 和两个 Reader 端点误差可得
\[
 F_Q(u)-\min_{K_\Delta}F_Q
 \le\varepsilon_{\rm solve}+2\varepsilon_\Phi
     +G\rho+\tfrac L2\rho^2+2\kappa .
 \tag{13}
\]
未将浮点 KKT tolerance 偷换成 \(\varepsilon_{\rm solve}\)；现有数值门未生成这种
对所有正式矩阵成立的严格最优性界。

还可直接给合法候选一个数学上界。先对任意 \(u\in K\)，用原 exact rational
\(g=\nabla F(u)\)，定义
\[
 z=\Pi_K(u-g/\mu),\qquad
 C_\mu(u)=g^\top(u-z)-\tfrac\mu2\|u-z\|^2,\quad\mu=\lambda .
\]
强凸下界
\(F(v)\ge F(u)+g^\top(v-u)+\mu\|v-u\|^2/2\) 在 K 上由 z 最小化，
比较可行点 u 还给 \(C_\mu(u)\ge0\)。因此
\[
 0\le F(u)-\min_KF\le C_\mu(u).
\]
**仅当 \(u\in K_\Delta\)** 时才能进一步应用 Reader 界：
\[
 F_Q(u)-\min_{K_\Delta}F_Q\le C_\mu(u)+2\kappa.
 \tag{14}
\]
z 是强凸下界的辅助点，不是新增候选、更新或学习臂。若原 Fraction φ、labels 和
candidate 已合法保留，可以离线精确计算该差距上界；本片只推导，未实现/执行，
也未增加或改变原 solver 接纳门。

## 6. 原 HIA 有限编辑界与解释边界

原近似 gradient 界为
\[
 \varepsilon_g=
 [\tfrac74\sqrt{33/32}+\sqrt{39}/2+15/2]\Delta .
\]
在原 \(\eta=1/2\) 离散投影中，当前 θ 自身是候选点，故
\(\widehat g^\top d\le-\|d\|^2/(2\eta)\)。不能无条件套用连续凸投影的 \(1/\eta\)。
结合 smoothness、gradient 误差和两个 Reader 端点误差：
\[
 F_{Q,B}(\theta+d)-F_{Q,B}(\theta)
 \le-\tfrac{991}{2048}\|d\|^2+\varepsilon_g\|d\|+7\Delta/2.
 \tag{15}
\]
原 RNE/toward-zero 分工、系数和因子2一致。右侧严格小于0才是该固定 batch 的
严格下降充分条件；不满足并不证明没有改善，更不是更换 seed、回滚或调步长的许可。
[S1,S9]

准确率不对分数连续。同一 θ 在 \(|f_\theta-1/2|>\kappa\) 时，Reader 与 surrogate
才保证分类一致；macro accuracy 差至多是落入该 margin 带内的预定权重之和。
所以平方损失或式(12)不替代原 BA 实测门。训练全例均值和 V/E subject-class macro
本来是不同冻结指标，不应混称同一个最优目标。

本模型是固定 causal attention 构成的 temporal features 上的25维 readout。
学习改变其线性组合和 bias，不学习 Q/K、距离规则、encoder、跨 cell 路由，
也没有16行以外的 recurrent state。无需 reverse pass 依赖对 θ 的 affine 特例，
不是普遍时序信用分配或表征学习已解决。

HAR 标签是当前窗口的活动类别，没有 forecast origin / target horizon；
本片不能称未来预测世界模型。两代真实采用/next-use可支持有限参数改进链，
但固定算法的两次运行不等于改进器自身被学习，更不证明一般 RSI 或全 Hepta 稳定性。

## 7. 静审结论与逐公式来源

未发现原缩放、强凸条件或定点有限编辑式的数学错误；原“整个 K”措辞须沿已知审查
限定为 Reader 的合法 Q24 网格。新增式(11)–(14)是理论候选，严格区分理想连续解、
已证明误差界的近似解、实际浮点接纳。它们没有产生新的正式数据/模型事实或执行授权。

architecture 对式(11)–(12)和(14)已独立纸面核对，结论成立；并特别要求
Reader 部分显式 \(u\in K_\Delta\)。该澄清已写入正文。没有因此运行任何模型或测试。

来源标签支持具体定义或源码事实；新增引理的证明已在正文给出，不把它们归为
原源码已经实现的误差界计算。完整身份和来源映射见 SOURCE_REVIEW_V1.json。


- **[S1]** /home/alex/work/cell-fcf2-learn-r1-plan-20261223-v1/THEORY_ZH.md
  - 9862 B；SHA256 aab20861b218599d48f9cbb734d594a7bc10f06a426b883d7bb55f7ffac5081f
  - 原输入域、固定W、affine φ、目标、Reader/gradient误差；式(1)–(5)、(8)–(10)、(15)。
- **[S2]** /home/alex/work/cell-fcf2-learn-r1-plan-20261223-v1/ARM_CONTRACTS_V1.md
  - 7464 B；SHA256 077faac03db8108f7076c4f75a0111612bd556bb6f3b87cfb219ab5a0bf559d6
  - 本代固定parent、七臂目标、BVLS/AD/两侧更新、数值门及完整Brier阈值。
- **[S3]** /home/qian-qi/hepta-cell-fcf2-learn-baselines-20261223-v1/source-v2/box_lsq.py
  - 7018 B；SHA256 5a59b0f29dd233d9e9ff2b9c40601841427937fcd7cdc7a04946621828f9ed66
  - 真实281×25构造、raw解数值接纳、最后唯一Q24投影；式(6)、(13)适用边界。
- **[S4]** /home/qian-qi/hepta-cell-fcf2-learn-baselines-20261223-v1/source-v2/baseline_common.py
  - 3976 B；SHA256 2a9830f9020b0bac9f9fcacc25eaa239a607a860742ff2feb9b343994e708914
  - Fraction到binary64、独立梯度/目标、实际float精确有理化后量化；式(6)–(7)。
- **[S5]** /home/alex/work/cell-fcf2-learn-harness-core-20261223-v1/exact_learning.py
  - 5915 B；SHA256 f0d43b5f8f5b0da7859a6cfdb1bb1b704f3c549b1661b34e5807f3f5c7376011
  - 原W定义exact rational φ、真实score半平方+ridge；式(2)、(4)、(10)。
- **[S6]** /home/qian-qi/hepta-cell-fcf2-learn-baselines-20261223-v1/source-v2/reverse_mode.py
  - 3608 B；SHA256 84cb386fd6163193937dcce29e66a3484482d3191d71c3c2f0e0775d37797405
  - 实际autograd目标同缩放，fixed features与实际Reader分离。
- **[S7]** /home/alex/work/cell-fcf2-parameter-reader-owner-v2-20261223/codex-rs/hepta-infer-worker-host/src/model_worker_sequence_v3.rs
  - 16517 B；SHA256 1774b2d36348ef9d53b9009e36dafce2171625428ec7e1fec04f406b0ddf714b
  - 真实score_head、dot、round_div、mixed toward-zero、固定距离；式(2)、(8)–(10)。
- **[S8a]** /usr/lib/python3/dist-packages/scipy/optimize/_lsq/lsq_linear.py
  - 15052 B；SHA256 aec4c38ad2c22b8ef9833a7b5f4bd0d3b2a31e767cf7d295d76902de444da0c2
  - 实际已锁SciPy目标1/2||Ax-b||²与dense exact含义；式(6)。
- **[S8b]** /usr/lib/python3/dist-packages/scipy/optimize/_lsq/bvls.py
  - 5195 B；SHA256 eeee41f0b7d46efdd9459f030192ae0d348d45f0c40664ec9f6e5566d30cb0a9
  - 真实BVLS cost/gradient及初始化另计，不把500当所有内层调用界。
- **[S9]** /home/alex/work/cell-fcf2-learn-r1-plan-20261223-v1/ARCHITECTURE_NARROW_REVIEW_V1.md
  - 2097 B；SHA256 fe81ca14e893e9ce0b30e112115ea90d706927d9f6aee3e6d348e3393854c140
  - 已有独立网格域澄清及7Δ/4、991/2048有限编辑式检查。
