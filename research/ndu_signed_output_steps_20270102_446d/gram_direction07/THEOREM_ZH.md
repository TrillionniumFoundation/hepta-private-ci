# M02 共同参数方向的 Gram 降维、Frank–Wolfe 间隙与近似误差门

## 结论与执行状态

16 个共同方向角点可以经逐样本外积的 Gram 矩阵降维，在 16 维概率单纯形上构造一个共享头方向。最小范数问题采用 \(f(C)=\|C\|_F^2/2\)，其 Frank–Wolfe 间隙为 \(r-\gamma\)，既上界目标次优差，又允许将“近似最优”与“严格共同正方向”分开验收。严格正方向只需可靠的 gamma 下界为正，不要求求到精确最优。

本稿是完整条件证明和静态设计。没有读取 H、目标或权重数值，没有构造 Gram 数值、求解、拟合、运行模型或 H/Cloud，没有修改既有候选或执行器。它独立于已经失败的旧 gelsd 单头构造；旧失败不改名、不重试。一般 Frank–Wolfe 方法及 gap 证书属于既有方法，本文不将其作为新发现。[1]

## 1. 形状、目标归一化和角点

有 N 个固定开发样本，来源 g 有 \(N_g>0\) 个样本；第 i 行有效长度 \(n_i>0\)，有效坐标集为 J_i。定义：

\[
\phi_i=(H_i,1)\in\mathbb R^d,\qquad
v_{ij}=\begin{cases}t_{ij}/n_i,&j\in J_i,\\0,&j\notin J_i.\end{cases}
\]

令 \(\Phi\in\mathbb R^{N\times d}\) 的第 i 行为 \(\phi_i^\top\)，
\(T\in\mathbb R^{N\times J}\) 的第 i 行为 \(v_i^\top\)。
**T 是按每行有效长度归一化且 mask 外为零的目标矩阵，不是原始 t。**

沿用零头质量
\(Y_{0i}=-1/4-\sum_{j\in J_i}t_{ij}^2/(2n_i)\)，
语音 mass m、\(0\le\beta\le1/4\)，及已证明的 mu/theta 外包。四来源各四角点，共 k=1,…,16。角点 k 对应来源 g(k) 与 \((\mu_k,\theta_k)\)，定义：

\[
a_{ki}=\frac m{N_{g(k)}}\mathbf1_{i\in g(k)}
(1+\theta_k\mu_k-\theta_kY_{0i}),\qquad
V_k=\sum_i a_{ki}\phi_i v_i^\top.
\]

A 为 16×N 的系数矩阵 \((a_{ki})\)。V_k 是 d×J 的共享头方向，最后一行对应 bias。这里要求旧、新比较的输入、目标、有效掩码、来源权重及零头基线完全相同；原非零 checkpoint 不可代换为零头而删除旧端误差。

## 2. Gram 恒等式及一次组装

逐样本外积 \(X_i=\phi_i v_i^\top\) 满足：

\[
\langle X_i,X_j\rangle_F
=(\phi_i^\top\phi_j)(v_i^\top v_j)=K_{ij}.
\]

所以 K 是这些外积的 Gram 矩阵，对称半正定。展开求和：

\[
\boxed{G_{k\ell}=\langle V_k,V_\ell\rangle_F
=\sum_{i,j}a_{ki}K_{ij}a_{\ell j},\quad G=AKA^\top.}
\]

G 同样对称半正定；不要求其可逆，也不假定 H 或任何设计矩阵满秩。

对 \(\lambda\in\Delta_{16}=\{\lambda\ge0,\sum_k\lambda_k=1\}\)，令：

\[
C=\sum_k\lambda_kV_k,\qquad b=A^\top\lambda.
\]

直接交换求和得到：

\[
\boxed{C=\sum_i b_i\phi_iv_i^\top=\Phi^\top\operatorname{diag}(b)T.}
\]

因此可在小 Gram 上完成方向搜索，最后一次组装 d×J 的头；不需要每步显式存放全部16个 V_k。准确的参数映射仍是 \(W_{jk}=C_{kj}\)、\(b^{\rm head}_j=C_{d,j}\)，这里 head bias 与样本权重向量 b 是不同对象。

一般稠密实现的行 Gram 计算量为 \(O(N^2(d+J))\)，G 的两次乘法为 \(O(16N^2+16^2N)\)，最后组装为 \(O(NdJ)\)。这是算法表达式的规模估计，不是已测资源或时间；构造 K 和实际头的成本没有因 G 只有16维而消失。

## 3. 最小范数问题与可计算 gap

令 \(\mathcal V=\operatorname{conv}\{V_1,\ldots,V_{16}\}\)，求解：

\[
\min_{C\in\mathcal V}f(C),\qquad f(C)=\frac12\|C\|_F^2.
\]

紧凸集合保证最小点 C* 存在；C* 唯一，但其 lambda 表示不必唯一。定义：

\[
q=G\lambda,\quad
r=\lambda^\top G\lambda=\|C\|_F^2,\quad
\gamma(C)=\min_kq_k=\min_k\langle V_k,C\rangle_F.
\]

因为 r 是 q 各分量的 lambda 加权均值：

\[
\boxed{\operatorname{gap}=r-\gamma(C)\ge0.}
\]

又由凸性：

\[
f(C)-f(C_*)\le\langle C,C-C_*\rangle_F
\le r-\min_{S\in\mathcal V}\langle C,S\rangle_F
=r-\gamma(C).
\]

所以：

\[
\boxed{0\le f(C)-f(C_*)\le\operatorname{gap}.}
\]

该式采用 \(f=\|C\|^2/2\)。若把 f 改为 \(\|C\|^2\)，相应 FW gap 必须乘2，不能沿用当前常数。

gap 是近似最优证书，gamma 是共同方向证书。二者不同：小 gap 不自动意味着 gamma>0；任何满足 gamma>0 的可行 C 都已是严格共同方向，无需等到 gap=0。若 C*=0，最小范数解不提供严格共同方向；这只涉及所定义16角点外包的一阶条件，不是实际完整模型或其他路径不可改进的证明。

## 4. 精确 Gram 的 Frank–Wolfe 一步

选择 \(k\in\arg\min_jq_j\)，按事先固定的 tie 规则处理并列。令：

\[
D=G_{kk}-2q_k+r=\|V_k-C\|_F^2\ge0.
\]

沿凸组合线段 \(C_\eta=(1-\eta)C+\eta V_k\) 有精确恒等式：

\[
f(C_\eta)=f(C)-\eta\,\operatorname{gap}+\frac{\eta^2D}{2}.
\]

当 D>0 时，最优线段步长为：

\[
\boxed{\eta=\operatorname{clip}(\operatorname{gap}/D,0,1),\quad
\lambda_{\rm new}=(1-\eta)\lambda+\eta e_k.}
\]

若 D=0，则 V_k=C，选中角点给出 gamma=r，gap=0；可取 eta=0，不能计算 0/0。gap>0 时必有 D>0，且上式严格下降。精确可行 lambda 经过该更新仍在单纯形。

可同时更新 \(q_{\rm new}=(1-\eta)q+\eta G_{:k}\)，每步只需固定16维的选择与更新。若用浮点递推，其累积误差不是零，终态必须按下面的误差口径核验。

**eta 是凸包优化器的步长；模型方向幅度 alpha 是另一个变量。** 改 eta 不代表已经选择或验证了实际头的 alpha。

## 5. 近似 Gram 与组装误差

以下 epsilon 是对全部16×16项的已证明界，覆盖它们相对于定义中精确 G 的全部误差：

\[
|\widetilde G_{k\ell}-G_{k\ell}|\le\epsilon.
\]

它不只指某次矩阵乘法的舍入；若 A、K、归一化、mu/theta 或输入解释有误差，也必须包含。把已有浮点输入字定义为精确实数是一种明确口径，但不能悄悄换成未验证的全模型特征。

令 \(\widetilde q=\widetilde G\lambda\)，并暂按实数精确评价该乘法。由 lambda 非负且和为1：

\[
|\widetilde q_k-q_k|
\le\sum_\ell\epsilon\lambda_\ell=\epsilon,\qquad
|\lambda^\top\widetilde G\lambda-r|\le\epsilon.
\]

min 对无穷范数为1-Lipschitz，因此设
\(\widetilde\gamma=\min_k\widetilde q_k\)、
\(\widetilde r=\lambda^\top\widetilde G\lambda\)，有：

\[
|\widetilde\gamma-\gamma|\le\epsilon,\quad
\operatorname{gap}\le\widetilde r-\widetilde\gamma+2\epsilon.
\]

这给理想可行 C 的近似最优差上界，不能把原始近似 gap 当精确 gap。近似 G 不自动半正定，负的近似 D 或 gap 也不能无记录裁成零再宣称最优。精确一步的 D 在近似公式中的误差至多4epsilon，但未知 epsilon 不提供这个证书。

若实际组装头为 \(\widehat C=C+E\)，且：

\[
\|E\|_F\le\tau,\qquad M=\max_k\|V_k\|_F,
\]

则：

\[
\begin{aligned}
\gamma(\widehat C)
&=\min_k\langle V_k,C+E\rangle_F\\
&\ge\gamma(C)-M\tau\\
&\ge\min_k(\widetilde G\lambda)_k-\epsilon-M\tau.
\end{aligned}
\]

故可用：

\[
\boxed{\underline\gamma=
\min_k(\widetilde G\lambda)_k-\epsilon-\overline M\tau}
\]

作为方向下界，只要 \(\overline M\ge M\) 已证明。若有上述 Gram 界，可取
\(\overline M=\sqrt{\max_k(\widetilde G_{kk}+\epsilon)}\)，各对角上界须与 Gkk≥0 一致，并对平方根向上取界。

另一个无需 Gram 误差证书的结构上界是：

\[
M\le\max_k\sum_i|a_{ki}|\|\phi_i\|_2\|v_i\|_2.
\]

例如全特征满足 \(\|H_i\|_\infty\le1\) 时，\(\|\phi_i\|\le\sqrt d\)、\(\|v_i\|\le1/\sqrt{n_i}\)。结合角点系数范围，可得：

\[
M\le m(1+4\beta)\sqrt d
\max_g\frac1{N_g}\sum_{i\in g}n_i^{-1/2}.
\]

本稿没有对这些式子代入任何特征、目标或权重数值。

### 5.1 机器计算还须覆盖最后的求值误差

若实际仅计算出 q_hat、r_hat，并有
\(\|q_{\rm hat}-\widetilde G\lambda\|_\infty\le\xi_q\)、
\(|r_{\rm hat}-\lambda^\top\widetilde G\lambda|\le\xi_r\)，则使用：

\[
\underline\gamma=\min_k q_{{\rm hat},k}
-\epsilon-\xi_q-\overline M\tau,
\]

\[
f(C)-f(C_*)\le
r_{\rm hat}-\min_kq_{{\rm hat},k}
+2\epsilon+\xi_r+\xi_q.
\]

缺失 epsilon、tau、xi 的证明时不能填零。lambda 也必须对应一个明确的精确单纯形点；仅检查浮点和“接近1”不等于可行性。若用已保存非负权重的精确归一化定义 lambda，组装口径须一致，其数值差异计入 tau。

gap 认证的是理想可行 C。组装后的 C_hat 未必在凸包中；若需要比较它的平方范数，只能另用：

\[
f(\widehat C)-f(C_*)\le
\operatorname{gap}+\sqrt r\,\tau+\tau^2/2.
\]

不能据此宣称 C_hat 本身具有凸包可行性，或该差一定非负。

## 6. 接入已有参数路径 L 与模型步长 alpha

对已明确的方向 C_hat，定义：

\[
r_{ij}=\phi_i^\top\widehat C_{:j},\quad
Q_i(\widehat C)=\frac1{n_i}\sum_{j\in J_i}r_{ij}^2,\quad
q_{\max}(\widehat C)=\max_g\frac1{N_g}\sum_{i\in g}Q_i.
\]

沿真正参数路径
\(p_{ij}(\alpha)=\tanh(\alpha r_{ij})\)，原已证明定理使用：

\[
L(\widehat C)=
\left[\frac{4(1+4\beta)}3+\frac{1024\beta}{729}\right]
m\,q_{\max}(\widehat C).
\]

若有可靠 \(\underline\gamma>0\) 和
\(L_{\rm up}\ge L(\widehat C)>0\)，选择：

\[
0<\alpha\le\underline\gamma/L_{\rm up}
\]

便有：

\[
\Delta F_{\rm ideal}\ge
\alpha\underline\gamma-\frac12\alpha^2L_{\rm up}
\ge\frac12\alpha\underline\gamma>0.
\]

因此不必得到精确最优 C*；方向与曲率的有效界即可。若报告 gamma>0 却 L_up=0，应核查证书的一致性，不能直接相除。

L 必须属于实际声明的方向 C_hat，不能将未量化 C 的 qmax 直接转授组装后的头。若 alpha 选择后还发生 F32 量化、重存储或额外缩放，须重新覆盖该阶段误差；未缩放方向的 tau 不自动覆盖最后的参数字。

实际前向、损失求值、非零原 checkpoint 与零头的差异、真实费用仍受同一输入/目标/mask/概率和 [-4,0] 质量范围下的双端转移门约束。这里没有给未知差异或费用赋零。

## 7. 无 epsilon/tau 证书时的明确替代范围

可以只把近似 Gram 和 FW 作为一个事先冻结的构造方法及诊断，不声称精确最优、精确共同 gamma 或下降证书。随后对唯一实际保存头的实际输出，使用原有精确 C/A/Q 与双端质量误差的 B 验收。

该 B 是实际输出空间 sP 的端点验收，使用其自己的 \(1+8\beta\) 曲率；它不证明整条 tanh 参数路径。实际 B 非正必须保留，不能以 Gram 诊断正号覆盖。实际 B 的固定开发结论也不自动成为新样本、全模型、费用或生产资格。

这条范围选择不需要捏造 epsilon/tau。它也不是对旧 gelsd 失败候选改阈值重试：新的直接共同方向机制须另有输入、来源、构造规则、迭代预算、最终候选数、数值精度和验收清单。

## 8. 静态实施边界与必须保存的量

未来实施须固定 A/Phi/T 的含义、mask、来源分区、精度、lambda 初值与表示、并列规则、FW停止/迭代预算、最终头数量及失败收口。构造内部迭代次数与最终提交候选数分别记录；不能将未记录的参数/步长搜索合并为一次候选。

保存 G 的构造身份、lambda、b、q/r/gamma/gap、每步 k/D/eta，以及参数步长 alpha。若声称证书，另外保存 epsilon、tau、xi、M上界及 L上界的来源和保守数值方法；否则字段明确标为未认证。实际头的存储/回读、零头基线、输出质量和最终 B 另行保存。

本稿不编写或修改另一代理的执行器，不设置任何执行资源、启动动作或自动重试。FORMULAS_AND_BOUNDARIES.json 仅记录符号规范，未知量保持 null。

## 9. 原始来源

[1] Martin Jaggi (2013), Revisiting Frank-Wolfe: Projection-Free Sparse Convex Optimization, ICML 2013, PMLR 28(1):427–435。[正式论文页面](https://proceedings.mlr.press/v28/jaggi13.html)，[正式 PDF](https://proceedings.mlr.press/v28/jaggi13.pdf)。本次直接读取 §2、式(2) 的 gap 证书与 §3、Algorithm 3 的线段搜索。本文将其专门化为平方范数凸包问题，并在正文给出所用代数证明；一般方法不作为新研究发现。

参数路径 L 与同一数据/双端条件来自已审共同参数方向原文，SHA256：
9abecff7742b87be121ab56355327aabf153ed7e17695d271ab9e354720b03c1。

本次新科学执行数为0；没有任何真实 Gram、lambda、gap、gamma、epsilon、tau、L、alpha 或模型收益数值。
