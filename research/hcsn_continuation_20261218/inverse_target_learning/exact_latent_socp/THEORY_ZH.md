# Exact-latent SOCP：数学、有限步门与资格边界

本文是离线环境后的新实现说明。它依赖已发布 V3 的解析图表，但不修改或重跑原 V1/V2/V3。冻结时尚未执行本包的任何 conic 求解、资格或模型训练。软件通过与科学有效性分别判断。

## 1. 变量和同一个凸子问题

设 \(A,A_{\rm ref}\in\mathbb R^{m\times d}\)，输入 \(X\in\mathbb R^{d\times n}\)，保护基 \(Q\in\mathbb R^{d\times q}\) 满足 \(Q^TQ=I\)。定义

\[
P=I-QQ^T,\quad S=PX,\quad K=S^\dagger,\quad z=AX,\quad p=\operatorname{sigmoid}(z).
\]

\(p\) 是开盒归一化物理坐标，不是分类概率。类别概率下文另记为 \(\pi\)。度量由给定因子 \(L\in\mathbb R^{d\times r}\) 表示，\(M=LL^T\succeq0\)。本包不会把未知的协方差偷偷替换成单位阵，也不通过截断特征值选择度量。

SOCP 的变量是 latent 增量 \(R\in\mathbb R^{m\times n}\) 与共同 margin \(\gamma\)：

\[
\begin{aligned}
\max_{R,\gamma}\quad &\gamma\\
\text{s.t.}\quad
 &(B_{y_i}-B_j)J_{G,i}R_i\ge\gamma,\qquad j\ne y_i,\\
 &R=RKS,\\
 &\log\frac{1-p}{2-p}\le R\le\log\frac{1+p}{p},\\
 &\|(A-A_{\rm ref}+RK)L\|_F\le\rho,\\
 &\gamma\ge\gamma_{\rm floor}.
\end{aligned}
\]

所有矩阵不等式均逐元素解释。读出 \(B,b\) 固定，\(G(z)\) 是光滑图表，\(J_{G,i}\) 为当前第 \(i\) 例的解析 Jacobian。HCSN 图表复用 V3 的 two-event \(F\)，再组合逐坐标 sigmoid；没有在本包重新定义另一套 F。

实际候选为 \(A_\alpha=A+\alpha RK\)，\(\alpha\in[0,1]\)。这改变 encoder A；不是仅对固定特征解一个 ridge readout。解析 Jacobian 和约束优化均是计算成本，不应称为完全无导数或现成训练加速。

## 2. 为什么这些约束对有限步成立

### 精确半 slack

对一个 \(p\in(0,1)\)，要求新坐标满足
\(p/2\le p'\le(1+p)/2\)。用单调 logit 变换，且原 \(z=\operatorname{logit}(p)\)，得到

\[
\operatorname{logit}(p/2)-z=\log\frac{1-p}{2-p},
\qquad
\operatorname{logit}((1+p)/2)-z=\log\frac{1+p}{p}.
\]

因此约束的是实际有限 latent 增量，不是物理一阶近似。这个区间包含零且凸，所以任意 \(0\le\alpha\le1\) 也满足同一半 slack 约束。精确算术中，新 \(p\) 与 \(1-p\) 各自至少保留旧值的二分之一。

实现直接检查实际 \(A_\alpha X\) 的 sigmoid，而不是用线性化物理方向代替；允许的 half_slack_tolerance 见冻结协议。因而浮点实现只支持观测到的比例 \(\ge1/2-\varepsilon\)，不能把它无条件写成多步精确 \(2^{-k}\) 保证。本包只有单次编辑资格，不声称能连续执行 8 步。

### 输入可实现性与保护

\(S^\dagger Q=0\)，因为 S 的列空间属于 Q 的正交补。因此

\[
(RK)Q=0,\qquad (RK)X=RK(PX)=RKS=R.
\]

这同时保证 training 输入上的 latent 目标可实现和全部受保护输入 \(Qc\) 保持。实现以 S 的右零空间 N 表示等式 \(RN=0\)，避免满列秩时向 conic solver 塞入数值近零的冗余等式；仍独立重算 \(R-RKS\)、\((RK)X-R\) 与 \((RK)Q\)。

数学使用真 Moore–Penrose 逆；实现使用冻结相对阈值的 SVD。实际残差及容差必须保存，不能因删去小奇异值就宣称精确等式自动成立。

### 累计范数

本约束使用相对同一个 \(A_{\rm ref}\) 的累计变化。若当前 A 和全步端点 A+RK 均在预算球内，则

\[
\|(A_\alpha-A_{\rm ref})L\|_F
\le(1-\alpha)\|(A-A_{\rm ref})L\|_F
+\alpha\|(A+RK-A_{\rm ref})L\|_F
\le\rho.
\]

实现会拒绝“当前模型已在预算外”的输入，不把可以回到球内的某个端点冒充整条路径安全。固定浮点预算残差另列；数学严格边界与数值容差不混用。L 可以表达半正定度量；预算是否具有统计含义取决于其与未来输入二阶矩的关系。

## 3. 局部下降和实际回溯

令第 i 例所有真实类对其他类的局部 margin 导数至少为 \(\gamma_i>0\)。固定读出时

\[
\frac{d\,\mathrm{CE}_i}{d\alpha}\bigg|_{\alpha=0}
=-\sum_{j\ne y_i}\pi_{ij}\frac{d(m_{y_i}-m_j)}{d\alpha}
\le-(1-\pi_{iy_i})\gamma_i.
\]

若共同 \(\gamma>0\)，可用 \(\gamma_i\ge\gamma\)。本包为数值可实现路径重算
\(dZ=(RK)X\)，用 \(J_GdZ_i\) 得到实际线性 margin 导数，再计算 Armijo 所需下降下界；不把请求 R 的导数直接当成存在残差后的真实 A 路径导数。

光滑性和严格正导数给出足够小有限步的真实 margin/CE 改善，但不保证有限浮点候选网格一定找到它。固定回溯只尝试 \(2^{-k}, k=0,\ldots,30\)，接受第一项满足全部条件的候选：

- 实际 sigmoid 的半 slack；
- 目标 latent 与实际 \(A_\alpha X\) 及 raw replay；
- 实际 protected 输入残差；
- 相对 A_ref 的真实累计度量范数；
- 每个真实 margin 严格增大；
- 每例真实 CE 严格下降；
- 平均 CE 满足固定 0.25 Armijo，只有明确的 64 eps 计量舍入余量。

所有失败、目标 latent、物理参数、权重、raw、logits、CE、margin 都保留。数值域错误不补裁剪；没有方向或网格耗尽就保留停滞。

## 4. 正方向的充分条件和失败来源

若 S 满列秩、每例 \(J_{G,i}\) 可逆、真类行可严格分离，并且当前 A 严格在预算球内，存在足够小正方向。为每例选分离向量 \(v_i\)，使
\((B_{y_i}-B_j)v_i>0\)，令 \(R_i=cJ_{G,i}^{-1}v_i\)。足够小的公共 c>0 保持半 slack 开盒和预算，且 \(KS=I\)，于是共同 gamma 正。

等范数且互异的 B 行允许 \(v_i=B_{y_i}^T\)，因为
\((B_y-B_j)B_y^T=\|B_y\|^2-B_jB_y^T>0\)。
一般 exposed 行则必须使用其分离向量，不能始终取自身行方向。

这些是充分条件。预算边界可能只允许向内方向，rank 不足可能引入目标冲突，非 exposed 真类可能没有共同 margin 增长方向。不能为了凑够若干编辑次数缩小半 slack 或改 rho。

通常 \(\gamma_{\rm floor}=0\) 且当前在预算内时，R=0、gamma=0 可行；“没有正 gamma”并不是整个程序不可行。4 个负控明确冻结 gamma_floor=0.05，让以下矛盾成为严格不可行：

1. 重复输入、相反标签要求同一个方向同时正负。
2. 输入完全位于 Q，R 必须为零。
3. 标量当前 A=rho，要求正向增大 A，却不许超预算。
4. 标量 B 的中间真类行不能同时增大对两侧类别的 margin。

另设当前预算外和 Q 非正交两个前置域拒绝，不把它们伪装成 solver 的不可行结论。预算边界向内有独立正例，避免把所有预算边界一概拒绝。

## 5. Canonical conic 形式和独立数值检查

取 \(x=[\operatorname{vec}_F(R);\gamma]\)，目标 P=0，q 最后分量 -1，使用 Clarabel 的 \(Ax+s=b\)。等式进 ZeroCone，盒和 margin 进 NonnegativeCone，预算进 SecondOrderCone：

\[
s_{\rm soc}=
\begin{bmatrix}
\rho\\
\operatorname{vec}_F((A-A_{\rm ref})L)
+((KL)^T\otimes I_m)\operatorname{vec}_F(R)
\end{bmatrix}.
\]

因此 SOC 矩阵的尾块是负的 Kronecker 映射。列主序在协议和所有数组中固定，不允许审查时换成行主序。

保存 sparse CSC 的 data/indices/indptr/shape，b、q、cone 维数以及 solver 原始 x/s/z。Solved 还需重算：

- \(Ax+s-b\) 和计算出的 \(b-Ax\)；
- primal/dual cone 归属；
- \(A^Tz+q\)；
- \(q^Tx+b^Tz\) 和 \(s^Tz\)。

PrimalInfeasible 要求保存的 dual 向量可规范化到 \(b^Tz=-1\)，且 \(A^Tz\) 和 dual cone 残差通过门。不能仅凭 status 字符串通过负控。AlmostSolved、数值失败、迭代/时间耗尽均保留为未通过，无自动换后端或重跑。

本包内检查有利于定位实现错误，后续仍需独立实现对原始保存数组审核。当前并未运行这些检查，冻结源阅读不等于已完成资格。

## 6. 资格而非经验结论

5 个标量/线性正例有预定解析最优解；第 6 个正例在固定中心和输入基向量上检查一次 HCSN 解析图表编辑及 Jacobian。没有任务数据、旧 heldout 或新超参数选择。未测量任何精度、泛化或训练速度优势。

同一个 SOCP 框架可用于一般光滑图表。半 slack 公式属于 sigmoid 坐标；实际物理含义取决于 G。算法效益必须与 HCSN 物理先验分开归因。

对于 fresh 输入，条件于全部训练/选择信息 \(\mathcal D\)，固定 \(\Delta A\) 满足

\[
\mathbb E[\|\Delta A x\|^2\mid\mathcal D]
=\operatorname{tr}(\Delta A\Sigma_{\mathcal D}\Delta A^T),
\quad
\Sigma_{\mathcal D}=\mathbb E[xx^T\mid\mathcal D].
\]

仅在 fresh x 独立于全部 D 且分布固定时，可改用无条件 Sigma。若有 \(\Sigma_{\mathcal D}\preceq M=LL^T\)，累计范数预算给出相应二阶扰动上界。固定读出时，\(\beta_B=\max_{y,j}\|B_j-B_y\|\) 和 G 的 Lipschitz 常数给出
\(\mathbb E|\Delta CE|\le\beta_BL_G\sqrt{\operatorname{tr}(\Delta A\Sigma_{\mathcal D}\Delta A^T)}\)。
这是变化上界，不证明损失改善或泛化提升；B/b 更新须另加项。

HIA 可承载解析算子、线性代数、不可变分片和成本记录。它不能凭接口补出 row-space 可行性、缺失依赖、全局优化或统计保证。
