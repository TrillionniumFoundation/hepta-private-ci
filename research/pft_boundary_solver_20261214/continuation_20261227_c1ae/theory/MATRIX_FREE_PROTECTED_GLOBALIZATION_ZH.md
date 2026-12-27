# 全模型共享参数场：矩阵自由算子、非线性保护与可验证全局化

日期：2026-12-27。本文是新增数学推导与算法合同，没有执行训练、增加科学样本或修改已冻结结果。这里的“全局化”指从合格初始点保障下降并收敛到一阶驻点；达到指定边界还需要本文明确给出的可达性条件，不能将其读成任意深网的全局最优或原始权重恢复定理。

## 1. 本文补什么，以及哪些内容已经存在

既有工作已解决固定特征读出头的加权伪逆、保护零空间、协方差度量、硬保留可行性与固定中心化正则。具体来源是父提交 9c6a95edc220021af828db888ba555263b9cc29f 的 [协方差保护头](../../continuation_20261222/shared_field_generalization_0bf8_v1/theory/COVARIANCE_WEIGHTED_PROTECTED_HEAD_ZH.md)、[硬保留与稳健解释](../../continuation_20261222/shared_field_generalization_0bf8_v1/theory/COVARIANCE_ROBUSTNESS_AND_HARD_RETENTION_ZH.md)、[中心化与正则口径](../../continuation_20261222/shared_field_generalization_0bf8_v1/theory/CENTERED_FEATURE_BIAS_REGULARIZATION_ZH.md)。这些不是本次新增结果。

本轮先前的 [非线性证明](../nonlinear/NONLINEAR_SHARED_BOUNDARY_THEORY.md) 已给出两层 tanh 参数族的整球曲率界和局部 Newton 闭合；其三例拥有 27 个存储参数，但分别只允许 2、3、4 个固定干预坐标。本文不扩大那三例的实验结论。新增内容是：在任意明确、可微的全参数训练映射上，组合有效域和导数界；通过矩阵自由算子构造共享更新；对非线性保护做实际法向校正；证明带保护的下降和条件式边界闭合；给出确定性拒绝与通信账目。

矩阵自由 Hessian 乘积、Gauss–Newton/Krylov 与流形线搜索都是已有方法 [S3–S5]。本文不对这些方法或零空间线性代数主张首创；所做工作是把所需条件、误差和终止身份接入当前 PFT 及共享 owner 语义。

## 2. 保留 PFT 的训练时间和信息条件

当前权威 PFT 来源是 hepta-papers 的 journal/jmlr 提交 da4625531ec6f317aaf05e4e8b8f50040b47a3b4，入口为 source/main.tex [S1]。其状态和观察是

\[
X_k=(\mathcal U_k,M_k,\mathcal C_k),\qquad
X_{k+1}=\Psi_k(X_k,\mathcal T_k,\xi_{k+1}),\qquad
Y_k^h=\frac{H_k(X_k)-H_k(\bar x_k)}{\sqrt h}.
\]

令 \(a\in\mathbb R^p\) 为所有 owner 共同优化的同一组坐标。可以取全部可编辑模型权重，也可以取一个训练窗口内全部允许动作的坐标。这里不预设低秩 \(B\)，但允许固定的物理度量或已声明的结构约束。两种合法实例是：

1. 从固定 checkpoint 出发的全权重编辑，连同明确的优化器记忆保留、重置或迁移规则构成初态 \(X_0(a)\)。
2. 从固定完整状态出发，采用同一可微动作族 \(\mathcal T_k(X_k,a)\) 的训练 rollout。各任务可以有不同状态，但共享同一个 \(a\) 和事先规定的动作函数；不得为每个已知答案事后单独自由选择控制。

所有比较须绑定初态、样本权重、数据版本、训练窗口、随机数实现、优化器规则和目标。以下确定性定理适用于固定实现路径或固定有限样本平均。若采样律随动作变化，必须给出可微重参数化并把它计入 \(\Psi\)，或采用另行证明的估计器；每次刷新 minibatch 后直接沿用同一个确定性线搜索证明是不成立的。

定义目标观察 \(F(a)\in\mathbb R^r\)、保护观察 \(C(a)\in\mathbb R^q\)，它们由完整 rollout 的指定训练时刻构造；保护整个窗口时可堆叠各检查时刻。固定 \(c=C(a_0)\)，可行集为

\[
\mathcal M=\{a:C(a)=c\}.
\]

保护这些行仅保证这些行，不等于保护所有未来输入。硬 argmax 可转成固定严格 margin 的充分约束或在候选实际回放中检查；跨越 argmax、top-k、量化、离散路由边界时，不得套用本文的光滑等式约束定理。

目标 \(f(a)\) 可以是固定终端损失、运行成本及固定正则之和。提示和答案决定损失的目标；终端伴随仍是 \(p_N=\nabla_{X_N}\Phi(X_N)\)，不会由答案字符串直接给出。原 PFT 的单步参数动作是 \(h\sqrt h\,B a\)，场归一化是 \(1/\sqrt h\)，因此同一物理一步的场 Jacobian 是 \(hJ_HB\)。参数努力、执行时间和外部质量的单位仍须分别记录 [S1,S2]。

## 3. 可组合导数界与真实的矩阵自由计算

### 命题 1：组合有效域内的界

设 \(h\) 与 \(g\) 在声明的整域内可微，导数范数上界分别为 \(M_h,M_g\)，Jacobian 的 Lipschitz 常数为 \(L_h,L_g\)。域须包含证明所用线段，且 \(h\) 的像和相关线段均留在 \(g\) 的有效域。则

\[
M_{g\circ h}\le M_gM_h,\qquad
L_{g\circ h}\le L_gM_h^2+M_gL_h. \tag{1}
\]

证明：在 \(Dg(h(a))Dh(a)-Dg(h(b))Dh(b)\) 中加减 \(Dg(h(b))Dh(a)\)，分别用两个 Lipschitz 界即可。对训练更新使用增广映射
\(\widetilde\Psi_k(X,a)=(\Psi_k(X,\mathcal T_k(X,a),\xi_{k+1}),a)\)；
其界为 \(m_k,\ell_k\) 时，

\[
M_{k+1}\le m_kM_k,\qquad
L_{k+1}\le \ell_kM_k^2+m_kL_k. \tag{2}
\]

固定初态的 \(a\mapsto(X_0,a)\) 有 \(M_0=1,L_0=0\)；若 \(X_0\) 随编辑变化，须把其导数一并纳入初始界。末端再组合 \(H\)，并乘上原场尺度。并列输出的界可取 \(M=(\sum_iM_i^2)^{1/2}\)、\(L=(\sum_iL_i^2)^{1/2}\)；残差映射 \(x+g(x)\) 可取 \(M\le1+M_g,L\le L_g\)。

该规则适用于可验证的整域，不把有限 HVP 探针当作全域曲率证明。深层乘积可能使界非常保守，甚至不能满足准入条件；这应报告为有效域证据不足，不能删掉大常数。优化器更新本身含训练梯度时，对它求导需要训练损失的 Hessian 作用，进一步的 Lipschitz 界可能需要更高阶光滑性。

### 训练 rollout 的 JVP 与 VJP

记 \(A_k=D_X\Psi_k\)、\(B_k=D_a\Psi_k\)，其中动作和采样的导数已按合同并入。一个方向 \(v\) 的前向切线为

\[
u_0=D_aX_0\,v,\qquad
u_{k+1}=A_ku_k+B_kv,\qquad
Jv=D H_N(X_N)u_N/\sqrt h, \tag{3}
\]

其中 \(J=DF(a)\)，为简洁省略参考常数及多检查点的求和。给定末端向量 \(w\)，反向作用为

\[
z_N=D H_N(X_N)^Tw/\sqrt h,\quad z_k=A_k^Tz_{k+1},\quad
J^Tw=(D_aX_0)^Tz_0+\sum_k B_k^Tz_{k+1}. \tag{4}
\]

运行成本在对应时刻加入伴随源项。式 (3)–(4) 可以用自动微分实现，无需存储 \(r\times p\) 的完整 \(J\)，但明确需要导数、模型前向和训练更新的微分。参数、优化器状态、若干 \(p\) 维 Krylov 向量以及激活仍占内存；对训练时间反传还需保存或重新计算轨迹。这里不能称为“无导数”。

取正定搜索度量

\[
\mathsf A=J^TWJ+\lambda R+\eta I,\qquad W\succeq0,\quad R\succeq0.
\tag{5}
\]

这里 \(\lambda\ge0\)。令 \(\|W\|\le w\)、\(\|J\|\le M_J\)、\(r_{\min}I\preceq R\preceq r_{\max}I\)，则
\(mI\preceq\mathsf A\preceq MI\)，其中可取

\[
m=\lambda r_{\min}+\eta>0,\qquad
M=wM_J^2+\lambda r_{\max}+\eta. \tag{6}
\]

\(\lambda\) 若属于任务正则，必须固定；\(\eta\) 只是求解阻尼，改变它不改变真实 \(f\)。更一般的 \(f\) 也可使用式 (5) 作搜索度量，但 \(g=\nabla f\) 必须是真实固定目标的梯度，不能以某个低维 field 的梯度冒充。

对于固定 \(W\) 的平方残差，真实 Hessian 还含
\[
\nabla^2\tfrac12\|F-t\|_W^2
=J^TWJ+\sum_i[W(F-t)]_i\nabla^2F_i. \tag{7}
\]
后一项可能不定。本文 SPD/CG 论证针对式 (5)，不自动适用于任意真实 HVP。交叉熵可采用 logits 的 Jacobian 和协方差作用
\(Sv=p\odot v-p(p^Tv)\)，无需建立完整词表平方矩阵；这仍需全局正确的 softmax 归一化。

## 4. 保护切空间与必须补上的非线性校正

在可行点 \(a\)，记 \(D=DC(a)\)。假设 \(D\) 满行秩且
\(\sigma_{\min}(D)\ge\gamma>0\)。定义

\[
P=I-D^T(DD^T)^{-1}D,\qquad K=D^T(DD^T)^{-1}. \tag{8}
\]

\(P\) 是到 \(\ker D\) 的正交投影，\(DK=I,\ \|K\|\le1/\gamma\)。\(q=0\) 时满行秩要求视为空条件，直接取 \(P=I\)、回缩 \(a+s\)，无需保护求解；后续取 \(L_C=c_R=0\)，涉及 \(1/L_C\) 的步长上限视为无穷。

### 命题 2：可以复核的非精确下降方向

若 \(Ps=s\)，且投影线性方程的真实残差满足

\[
t_s=P(\mathsf As+g),\qquad
\|t_s\|\le\zeta m\|s\|,\qquad 0\le\zeta<1,
\tag{9}
\]

则

\[
g^Ts\le-(1-\zeta)m\|s\|^2,\qquad
\|Pg\|\le(M+\zeta m)\|s\|,\qquad
\|s\|\le\frac{\|Pg\|}{(1-\zeta)m}. \tag{10}
\]

证明：将式 (9) 与 \(s\) 内积，利用 \(Ps=s\) 和式 (6) 得第一式；由 \(Pg=t_s-P\mathsf As\) 得第二式，再对第一式用 Cauchy–Schwarz 得第三式。可用切空间上的 CG，或矩阵自由 KKT 求解后复核式 (9)。KKT 矩阵通常不定，不得直接套用 SPD CG 定理。

仅有 \(Ds=0\) 仍不够：取 \(C(x,y)=x^2+y^2\)、\(a=(1,0)\)、\(s=(0,t)\)，则 \(Ds=0\)，但 \(C(a+s)=1+t^2\)。既有固定特征保护头的线性零空间在本文的非线性情况下只提供切线，不能直接提供有限步硬保留。

### 定理 1：显式法向校正及其收敛半径

假设 \(DC\) 在 \(a\) 附近有效管域内为 \(L_C\)-Lipschitz。对切向 \(s\)，记 \(\tau=\|s\|\)，并要求

\[
\tau\le\gamma/(4L_C),\qquad
\{a+d:\|d\|\le5\tau/4\}\ \text{位于有效域内}. \tag{11}
\]

\(L_C=0\) 时约束局部仿射，直接取法向校正为零。否则，固定本次的 \(K\)，从 \(z_0=0\) 开始

\[
z_{j+1}=z_j-\big[C(a+s+Kz_j)-c\big]. \tag{12}
\]

它收敛到唯一的局部校正 \(z_*\)，且

\[
\|z_*\|\le L_C\tau^2,\quad
\|Kz_*\|\le c_R\tau^2,\quad c_R=L_C/\gamma,\quad
C(a+s+Kz_*)=c. \tag{13}
\]

每一次真实约束回放的残差满足
\[
\|C(a+s+Kz_j)-c\|
\le2^{-j}\|C(a+s)-c\|
\le 2^{-j}L_C\tau^2/2. \tag{14}
\]

证明：令 \(G(z)=C(a+s+Kz)-c\)，在球 \(\|z\|\le L_C\tau^2\) 上，
\[
\|DG(z)-I\|
\le (L_C/\gamma)(\tau+L_C\tau^2/\gamma)\le5/16.
\]
又由 \(Ds=0\) 得 \(\|G(0)\|\le L_C\tau^2/2\)。映射 \(z-G(z)\) 将该球映入自身，且收缩系数至多 \(5/16<1/2\)。压缩映射定理给出存在、唯一和式 (13)；相邻迭代差就是 \(-G(z_j)\)，给出式 (14)。所有校正点离 \(a\) 至多 \(5\tau/4\)，所以有效域在证明中自洽。

记该精确回缩为 \(\mathcal R_a(s)=a+s+Kz_*\)。一般非线性情况下，有限浮点迭代只证明声明容差内的保护；除非有结构性精确回缩，不能把有限步式 (12) 宣称为精确实数等式。

## 5. 有保护的全局化定理及其准确结论

### 定理 2：下降、全程有效和一阶收敛

设初始可行次水平集
\(\mathcal S=\{a\in\mathcal M:f(a)\le f(a_0)\}\) 紧，且其半径 \(\delta>0\) 管域留在同一光滑 profile 中。该管域内 \(\nabla f\) 为 \(L_f\)-Lipschitz、\(\|\nabla f\|\le G_f\)，\(DC\) 为 \(L_C\)-Lipschitz；可行集上 \(\sigma_{\min}(DC)\ge\gamma>0\)。度量有统一有限界 \(0<mI\preceq\mathsf A_k\preceq MI\)，每步满足式 (9)，并使用定理 1 的精确回缩。

固定 \(\zeta\in[0,1)\)、Armijo 系数 \(c_A\in(0,1)\)、回退比 \(\beta\in(0,1)\)。令

\[
0<\tau_0\le\min\{4\delta/5,\gamma/(4L_C)\},\qquad
c_R=L_C/\gamma,
\]
\[
C_f=G_fc_R+\tfrac12L_f(1+c_R\tau_0)^2,\qquad
S_{\max}=G_f/[(1-\zeta)m]. \tag{15}
\]

从 \(\alpha=1\) 依次乘 \(\beta\)，要求 \(\alpha\|s\|\le\tau_0\) 并接受

\[
f(\mathcal R_a(\alpha s))
\le f(a)+c_A\alpha g^Ts. \tag{16}
\]

若 \(Pg\ne0\)，回退必在有限次后接受，且接受步长至少为

\[
\alpha_{\min}
=\beta\min\left\{1,\,
\frac{(1-c_A)(1-\zeta)m}{C_f},\,
\frac{\tau_0}{S_{\max}}\right\}>0. \tag{17}
\]

分母为零时相应上限视为无穷；若 \(G_f=0\)，已是一阶驻点。每次接受后保持在 \(\mathcal S\)，并有

\[
f(a_k)-f(a_{k+1})\ge d\|P_kg_k\|^2,\qquad
d=\frac{c_A\alpha_{\min}(1-\zeta)m}{(M+\zeta m)^2}>0. \tag{18}
\]

于是无限接受序列满足 \(\|P_kg_k\|\to0\)，每个聚点是等式约束的一阶驻点；且

\[
\min_{0\le k<K}\|P_kg_k\|^2
\le\frac{f(a_0)-\inf_{\mathcal S}f}{dK}. \tag{19}
\]

证明：回缩的法向余项满足 \(\|n\|\le c_R\alpha^2\|s\|^2\)。对真实 \(f\) 作 Taylor 估计得
\[
f(a+\alpha s+n)\le f(a)+\alpha g^Ts+C_f\alpha^2\|s\|^2.
\]
式 (10) 说明，当 \(\alpha\le(1-c_A)(1-\zeta)m/C_f\) 时满足 Armijo；又 \(\|s\|\le S_{\max}\)，得到式 (17)。回缩保持可行，下降保持次水平集，因此所有统一界可以归纳应用。结合式 (10) 得式 (18)。将式 (18) 求和得式 (19) 和投影梯度收敛，满行秩保证 \(P(a)\) 连续，从而聚点满足一阶条件。

这一定理没有把无限次预算保证改写成固定有限步一定成功。固定预算耗尽可返回合格的失败状态；若只有有限容差保护或有非消失的导数误差，也不能直接声称精确渐近结论。

### 何时一阶驻点足以表示边界被求解

额外选择纯边界目标 \(f_b(a)=\tfrac12\|F(a)-t\|^2\)，并在所有可行迭代点证明

\[
J P J^T\succeq\sigma^2I_r,\qquad \sigma>0. \tag{20}
\]

则 \(\|P\nabla f_b\|\ge\sigma\|F-t\|\)，所以定理 2 给出真实边界残差趋零，并有
\[
\min_{0\le k<K}\|F(a_k)-t\|^2
\le [f_b(a_0)-\inf f_b]/(d\sigma^2K). \tag{21}
\]

这是“保护后仍有足够共同控制方向”的定量条件，要求 \(r\le p-q\)。它必须在经过的区域持续成立，不能只测初点。若目标还含原 PFT 的努力正则或运行成本，其驻点可在边界尚未归零时平衡成本，不能删除这些项后仍声称解的是同一个原任务。

反例很小：\(F(a)=a^2,t=1\)，从 \(a=0\) 出发时 \(J=g=0\)。目标可由 \(a=\pm1\) 达到，但 Gauss–Newton 在零点给零步；正确状态是“驻点且边界未解”。另取 \(F(a)=(a,a),t=(1,-1)\)，共享参数根本无法同时命中。正则化能使线性系统可逆，却不能改变这两个事实。

## 6. 与既有局部 Newton 的可组合接点

有式 (20) 时，可直接构造保护切空间的边界校正

\[
G_T=JPJ^T,\qquad
s=PJ^TG_T^{-1}(t-F(a)),\qquad a^+=\mathcal R_a(s). \tag{22}
\]

这仍是共享参数更新，且只需目标维度的 Gram。设 \(\|J\|\le M_J\)、\(DF\) 的 Lipschitz 常数为 \(L_F\)，并满足定理 1 的步长条件，则

\[
\|t-F(a^+)\|
\le \frac{A_*}{\sigma^2}\|t-F(a)\|^2,\quad
A_*=M_Jc_R+\tfrac12L_F(1+c_R\tau_0)^2. \tag{23}
\]

证明：式 (22) 给出 \(Js=t-F(a)\)、\(Ds=0\)、\(\|s\|\le\|t-F(a)\|/\sigma\)。回缩多出的 \(n\) 贡献至多 \(M_J\|n\|\)，非线性 Taylor 余项至多 \(L_F\|s+n\|^2/2\)，代入式 (13) 即得式 (23)。

如果以当前点为中心的可行半径 \(R\) 及其管域中，上述常数统一有效，初始残差范数为 \(e_0\)，并验证

\[
e_0/\sigma\le\tau_0,\quad
q_*:=A_*e_0/\sigma^2<1,\quad
\frac{(1+c_R\tau_0)e_0}{\sigma(1-q_*)}<R, \tag{24}
\]

则保护 Newton 的全部迭代留在区域内，二次收敛到同一共享参数点上的精确目标和保护边界。证明与既有局部结果一样，对残差递推并用步长总和归纳；新增的 \(c_R\) 正是非线性保护的有限步代价。未获式 (24) 资格时继续采用第 5 节的下降步，不能直接把局部二次结论外推到整个模型空间。

## 7. 不存完整 J 的具体算子及分布式成本

以下“矩阵自由”要求可计算真实 \(Jv,J^Tw,Dv,D^Tw,Rv\)。只有已知输入和答案，没有权重、计算图或相应导数接口时，并没有获得这些算子。本文也不要求显式形成 \(p\times p\) 的 \(P\)：

\[
Pv=v-D^T\operatorname{solve}(DD^T,Dv),\qquad
G_Tw=J\big(P(J^Tw)\big). \tag{25}
\]

若 \(q\) 小，可通过 \(q\) 次 \(DD^T\) 作用构造并认证 \(q\times q\) 保护 Gram，每个外层点因式分解一次，之后复用；仍不存 \(p\times q\) Jacobian。若 \(q\) 大，保护求解本身也要 Krylov，形成嵌套迭代，不能把每次 \(P\) 当成免费操作。\(R\) 也须有结构化作用接口，否则把一个稠密 \(R\) 放进式 (5) 会重新引入平方存储。

### 7.1 观察行分片：不同数据的共享参数

设有 \(N\) 个数据 owner，\(J=[J_1;\ldots;J_N]\)，且权重为声明好的块对角 \(W=\operatorname{diag}(W_i)\)。共同参数 \(a,v\) 的坐标及版本相同，则

\[
\mathsf Av=\sum_iJ_i^TW_i(J_iv)+\lambda Rv+\eta v. \tag{26}
\]

每节点一次本地 JVP、一次本地 VJP，加一次 \(p\) 维向量求和；共同正则只加一次。数据分布不同不破坏这个恒等式；独立归一化本地目标、重复记样本或混用版本则会改变所求目标。若 \(W\) 跨节点耦合，式 (26) 的局部实现不再完整，须增加相应通信。

行分片的 \(JJ^T\) 含 \(J_iJ_j^T\) 交叉块；不能只发送各自 \(J_iJ_i^T\)。其正确作用是先聚合 \(u=\sum_iJ_i^Tw_i\)，再由各 owner 返回 \(J_iu\)。保护算子同理。该基本布局通常还要求各数据 owner 具有完整模型副本或等价远程导数服务；模型分片的激活通信不在这一行向量求和中自动消失。

### 7.2 参数列分片：低维场的可加 Gram

若 \(J=[J^{(1)},\ldots,J^{(S)}]\) 按参数 owner 分列，则

\[
JJ^T=\sum_jJ^{(j)}J^{(j)T}. \tag{27}
\]

每 owner 算 \(J^{(j)}(J^{(j)T}w)\)，归约 \(r\) 维向量，并在本地重建自己的参数块。特别地，令 \(A=W^{1/2}J\)、\(\tau>0\)，有

\[
(\tau I+A^TA)^{-1}g
=\tau^{-1}\big[g-A^T(\tau I+AA^T)^{-1}Ag\big]. \tag{28}
\]

这是小 field 的合法 dual 路线。其前提是各 \(J^{(j)}\) 及转置作用确实可计算；“拥有若干层或词表行”本身不证明局部导数无需其他层的激活、归一化或伴随。实际全网模型并行须把这些依赖计入，不能只记 \(r\) 维归约。

混合行列分块时，正确公式是
\[
(JJ^Tw)_i=\sum_jJ_{ij}\left(\sum_\ell J_{\ell j}^Tw_\ell\right). \tag{29}
\]
先在同一参数列内合并反向贡献，再在同一观察行上合并前向贡献；互相独立的本地逆一般不等于共享求解。

### 7.3 可审计的资源量

对一个无压缩、固定 ring all-reduce，\(N\) 个节点归约长度 \(p\)、每数 \(b\) 字节的向量，应用载荷总发送量为
\[
2(N-1)pb,\quad\text{每节点 }2(N-1)pb/N,
\]
共有 \(2(N-1)\) 个依赖通信阶段。这是该具体调度的成本，不是所有协议的信息下界。列分片的场 Gram 作用可把 \(p\) 换成 \(r\)，但另计模型依赖通信。Krylov 内积在分布向量布局下还需要标量归约；融合、流水线或压缩须另声明算法和误差。

例如 \(p=10^9,b=8,N=8\) 时，一个参数向量是十进制 8 GB，一次上述 ring 的全网载荷就是 112 GB，每节点 14 GB。这只是维度计算，不是网络测量。它说明“不形成完整 J”并不自动意味着 WAN 通信少。

每轮至少分别记录：目标与保护的完整前向/rollout 次数、JVP/VJP/HVP 次数、\(\mathsf A\) 作用次数、投影内层次数、法向校正回放次数、线搜索候选数、各尺寸归约次数，以及保存/重算激活的开销。行分片的额外工作内存是若干 \(p\) 维向量、本地观察和自动微分状态；列分片还需局部模型状态、观察向量及跨层消息。节省的是完整 \(rp\) 矩阵，不能声称模型与优化器内存都消失。

本轮固定读出头协议的 803 次往返、816,544 字节及尚未实施的 602 次/777,952 字节合并候选，已单独列于 [实际协议成本文件](../DISTRIBUTED_COST_MODEL_ZH.md)。其两组加法均核对成立；这里的全参数算子成本不替换该实测账目，也不把已有参数词表分片误称为不同私有数据上的全模型训练。

## 8. 病态、秩亏、误差和有限预算算法

### 8.1 可确定的准入与拒绝

对数据/目标 Gram 的秩亏，可以选择软目标的固定阻尼搜索；对硬保护约束的秩亏则不能静默做同一件事。只有证明了 \(C=T C_{\mathrm{ind}}+\mathrm{const}\) 等精确依赖关系，才能降到等价独立保护行。否则返回保护秩证据不足；改变保护集或改成软罚项是另一个明确任务。

一个实际易错点是把 \(C(a)=\mathrm{KL}(p_0\|p_a)\) 当作零值的正则等式约束：在匹配父分布处，它的梯度为零，满行秩条件立即失败。需要采用有明确等价证明的独立概率/对数几率坐标，或既有线性保护结构；不能仅把零 KL 的标量 Jacobian 加 ridge 后宣称严格保留。选择这些坐标还会影响保护维数和通信成本。

反例：\(D=[1,0]\)。若用
\[
P_\epsilon=I-D^T(DD^T+\epsilon I)^{-1}D
=\operatorname{diag}(\epsilon/(1+\epsilon),1)
\]
冒充保护投影，则对 \(v=(1,0)\) 有 \(DP_\epsilon v\ne0\)。数值可逆没有保持硬约束。

对目标 Gram 使用 \((G_T+\eta I)^{-1}\) 时，线性目标残差仍为
\[
\eta(G_T+\eta I)^{-1}(t-F).
\]
它保留 \(G_T\) 零空间中的全部目标分量。因此“求解器返回向量”和“边界可达”是两道门。局部秩亏也不能判为全局不可能，\(F(a)=a^2\) 就是反例。

在小 \(q,r\) 情形，可组装相应小 Gram 并给出带误差的谱下界。例如对称计算矩阵 \(\widehat G\) 和已证明的算子误差 \(\|\widehat G-G\|\le\epsilon_G\)，
\[
\underline\lambda=
\min_i\left(\widehat G_{ii}-\sum_{j\ne i}|\widehat G_{ij}|\right)-\epsilon_G>0
\tag{30}
\]
即给出保守的正定谱下界。失败不等于真正不正定，可以使用带舍入误差界的分解获得更强下界；但孤立 Lanczos Ritz 值或几个随机方向的正值，不是全空间最小特征值的下界。维度过大、无法建立正的谱下界或预算耗尽时，精确边界 profile 必须拒绝。

阻尼也可事先确定：给定 \(\kappa_{\max}>1\)，由式 (6) 取
\[
\eta\ge\max\left\{0,\,
\frac{wM_J^2+\lambda r_{\max}-\kappa_{\max}\lambda r_{\min}}
{\kappa_{\max}-1}\right\},\quad
\lambda r_{\min}+\eta>0. \tag{31}
\]
可固定几何增长序列和上限，直到证实 \(M/m\le\kappa_{\max}\)。超限即拒绝，不无限增加阻尼；定理 2 需要 \(m,M\) 的统一有限界。对于固定精确 SPD 算子，CG 的能量误差上界为
\[
\|e_j\|_{\mathsf A}\le
2\left(\frac{\sqrt\kappa-1}{\sqrt\kappa+1}\right)^j
\|e_0\|_{\mathsf A}.
\]
该界约束内层线性求解，不是端到端训练加速比。

### 8.2 误差须传到真实验收

设 \(\widehat J=J+E\)、\(\|E\|\le\epsilon_J\)、\(\|\widehat W-W\|\le\epsilon_W\)。则
\[
\|\widehat J^T\widehat W\widehat J-J^TWJ\|
\le w(2M_J\epsilon_J+\epsilon_J^2)
+\epsilon_W(M_J+\epsilon_J)^2. \tag{32}
\]
直接展开并用次乘性即得。再加实际归约、舍入及线性求解误差，才能使用式 (9)。算子每次调用都改变，或 VJP 不再是同一个 JVP 的转置时，标准 CG 证明不适用；仅报告内层软件的估计 residual 不够。

有限实现可用真实函数误差包络校核 Armijo。例如已知 \(|\widehat f-f|\le\epsilon_f\)、\(\|\widehat g-g\|\le\epsilon_g\)，接受条件
\[
\widehat f(a^+)+\epsilon_f^+
\le \widehat f(a)-\epsilon_f
+c_A\alpha(\widehat g^Ts-\epsilon_g\|s\|) \tag{33}
\]
足以推出真实式 (16)。保护门为
\[
\|\widehat C(a^+)-\widehat c\|+\epsilon_C+\epsilon_c
\le\varepsilon_{\mathrm{hold}}, \tag{34}
\]
目标门同理加上目标值自身的误差。没有这些包络时，浮点残差仍可报告为数值资格，但不能升级为严格实数证明。固定非零误差通常留下残差地板；精确渐近结论需要误差按相对精度收紧或有另行证明的可求和预算。

若前一个有限精度候选只有 \(\|C(a)-c\|\le e_{\mathrm{base}}\)，它可能不在 \(\mathcal M\) 上，因而不能继承只在可行集上成立的 \(\gamma\) 下界。必须另在当前实际基点 \(a\) 假设或验证
\[
\sigma_{\min}(DC(a))\ge\gamma_a>0,\qquad
K_a=DC(a)^T[DC(a)DC(a)^T]^{-1}.
\]
本次试探步 \(\delta\) 的真实切向缺陷上界为 \(\rho_{\mathrm{tan}}\)，不能继续把初始保护残差写成纯二阶项。令
\[
E=e_{\mathrm{base}}+\rho_{\mathrm{tan}}+\tfrac12L_C\|\delta\|^2.
\]
在精确算子下，只要
\[
\frac{L_C}{\gamma_a}\left(\|\delta\|+\frac{2E}{\gamma_a}\right)\le\frac12
\]
且相应半径 \(\|\delta\|+2E/\gamma_a\) 的整球留在已证明的有效域内，式 (12) 以 \(K_a\) 为当前固定法向算子的同一证明在 \(\|z\|\le2E\) 球上仍成立，法向改动至多 \(2E/\gamma_a\)。实际浮点候选再按式 (34) 验收。这补上了前步误差的传递；只有 \(e_{\mathrm{base}}+\rho_{\mathrm{tan}}\) 也按步长平方收紧时，才能继续使用纯二阶回缩估计。

**独立审阅更正，2026-12-27。** 本扩展最初沿用了只在可行集上给出的 \(\gamma\)，现改为实际基点的独立下界 \(\gamma_a\)。小约束残差本身不足以推出该下界：例如 \(C(x)=10^{-3}+x^2-x^4,\ c=0,\ a=0\)，残差为 \(10^{-3}\)，但 \(DC(0)=0\)，不能形成右逆。该更正补全近可行扩展的假设；定理 1–2 的精确可行基点结论不变。

### 8.3 可实现的有限算法

输入合同包括初态/坐标 epoch、固定目标和保护、数值域、算子身份、谱下界、整域曲率界及其适用条件，以及外层、内层、回退和法向校正的各自上限。

1. 所有 owner 绑定相同候选版本；读取真实 \(F,C,f,g\)。先检查目标与保护是否已同时达标。
2. 验证当前域、当前实际基点的保护秩/正奇异值下界和算子的一致性；近可行点使用独立的 \(\gamma_a\)，不由约束残差小推出。按式 (31) 选择搜索阻尼。各次算子调用绑定同一候选和 query 序号。版本过期、重复缺失参与者或不相容 profile 直接拒绝。
3. 当固定目标正是 \(f_b\)、已证明式 (24) 的全部条件及其有效域，且 \(c_A<1/2,\ q_*^2\le1-2c_A\) 时，允许式 (22) 的完整保护 Newton 步。此时 \(g^Ts=-\|t-F\|^2\)，式 (23) 已保证完整步满足 Armijo。其他情况用矩阵自由投影解求 \(s\)，独立核验式 (9)、切向残差与下降条件。
4. 若投影梯度已小但目标未达标，返回 STATIONARY_UNSOLVED；不得把零步报告为恢复成功。
5. 固定序列 \(\alpha=1,\beta,\beta^2,\ldots\)。在调用式 (12) 前，精确可行基点必须先验证 \(\alpha\|s\|\le\tau_0\) 及式 (11) 的整球域条件；近可行基点必须先验证本节修正后的 \(\gamma_a\)、收缩条件和半径 \(\alpha\|s\|+2E/\gamma_a\) 的整球有效性。通过后才做法向校正，再在完整真实 rollout 上复核域、保护与式 (33)。不得仅在回放后检查是否出域。所有额外前向和通信计成本。
6. 在固定预算内接受第一个合格候选。候选身份由所有相关 owner 一致确认后发布；任何未满足门返回 REJECTED_PROFILE、REJECTED_NUMERICAL、STALE 或 BUDGET_EXHAUSTED，保留最后一个合格父状态。
7. 仅在实际非线性目标、保护和域门同时满足时返回 TARGET_MET，并记录各自容差。该状态不自动表示未见任务收益、最少训练成本或历史权重识别。

TCP 能传输这些消息，不会自动保证它们属于同一算子。相同字节身份、epoch、参与者完备和归约顺序是数学对应所必需的条件；真实异构运算的误差还要进入式 (32)–(34)。本节没有修改既有 wire 协议。

## 9. 对接已有 HCSN 控制反解，而不绕开它

已读取 48de20776b0e0cd863f6112b2c2295774f020d38 的 HCSN 架构审计和隐式步原理论 [S6,S7]。已有实现已经包括三状态隐式端点、已知目标的 drive/边界反解、共享仿射控制、保留设计矩阵的零空间编辑及真实自由回放。原理论还给出了隐式步的精确离散 pullback；不应把这些说成缺失能力或本次发明。

对已设计 \(x_*,b_*\)，已有反解为
\[
t_*=(b_*-qb)/(1-q),\qquad
v_*=(v+h\epsilon x_*)/(1+h\epsilon\gamma),
\]
\[
u_*=(x_*-x)/h+\kappa x_*+A c(x_*;b_*)+B P(x_*;b_*)+v_*.
\]
边界 logit 编码要求 \(b_-<t_*<b_+\)，恢复变量 \(v_*\) 不能再独立指定。之后已有共享问题 \(X\Theta=D_{\mathrm{target}}\) 和保留零空间最小二乘应直接复用；无需为了使用本文而把可解析的局部块重新包成大型梯度优化。

真正需要本文扩展的是：编辑会改变反馈状态、特征或保护轨迹，使设计矩阵成为 \(X(\Theta)\) 时，旧冻结矩阵的零空间不再保证真实有限步保护。此时令 \(a=\operatorname{vec}\Theta\)，用完整自由 rollout 定义 \(F,C\)，并把 \(DX(\Theta)\) 和隐式状态依赖纳入式 (3)–(4)。HCSN 的内部推理状态 \((x,v,b)\) 是此计算的一部分；外层 PFT 状态仍包含权重、优化器记忆和训练 context，两套时间不能混为一谈。

### 可直接组合的 HCSN 导数和余项界

沿用原理论的固定正参数及 \(A,B\ge0\)，记
\[
q=e^{-\lambda_bh},\quad \alpha_b=1-q,\quad
D_h=1+h\epsilon\gamma,\quad
d=1+h\kappa+h^2\epsilon/D_h.
\]
令 \(\vartheta=(x,v,b,u,t)\)、\(b'=qb+\alpha_bt\)。原标量隐式方程是
\[
G(z;\vartheta)=dz+hAc(z;b')+hBP(z;b')
-x-hu+hv/D_h=0. \tag{35}
\]
原理论已给出通道全域界 \(S_P,S_{cb},S_{Pb}\)，并以
\[
m_{\mathrm{root}}=d-hBS_P>0,\qquad
F_b=A S_{cb}+B S_{Pb}
\]
证明唯一根和具体根区间。这里沿用该唯一根条件和根区间证明，不以数值采样替代全域结论。

在声明的紧管域内，再取得通道梯度的 Lipschitz 常数 \(L_c,L_P\)。原通道在两接触点联合 \(C^1\)，通常并非 \(C^2\)；只要各解析片段有统一二阶界，且梯度按原源码跨接触点连续，将线段按 \(z=b'\)、\(z=H\) 分段即可获得全域 \(C^{1,1}\) 界。这正是本文需要的条件，不要求接触点存在经典二阶导数。查表/量化版本则须另证其对应光滑性或误差，不能继承解析版本的常数。

由于 \((z,\vartheta)\mapsto(z,qb+\alpha_bt)\) 的算子范数为 1，可取
\[
L_G=h(A L_c+B L_P),\qquad
M_\vartheta^2=1+(h/D_h)^2+h^2+(hF_b)^2(q^2+\alpha_b^2).
\tag{36}
\]
对根 \(z=\psi(\vartheta)\)，隐式求导和原根下界给出
\[
M_\psi=\frac{M_\vartheta}{m_{\mathrm{root}}},\qquad
\operatorname{Lip}(D\psi)\le
\frac{L_G(1+M_\psi^2)}{m_{\mathrm{root}}}. \tag{37}
\]

证明：\(G_zD\psi+G_\vartheta=0\) 先给第一式。对两个根点相减，得到
\[
G_{z,1}(D\psi_1-D\psi_2)
=-(G_{z,1}-G_{z,2})D\psi_2-(G_{\vartheta,1}-G_{\vartheta,2}).
\]
右边的范数至多 \(L_G\sqrt{1+M_\psi^2}\) 乘两根图上点的距离；根图距离至多 \(\sqrt{1+M_\psi^2}\|\vartheta_1-\vartheta_2\|\)，即得第二式。这里要求参数间线段和对应根轨迹均留在已认证域内。

再由 \(v'=(v+h\epsilon\psi)/D_h\)、\(b'=qb+\alpha_bt\)，三状态步可取
\[
M_{\mathrm{step}}^2\le
M_\psi^2+\big[(1+h\epsilon M_\psi)/D_h\big]^2+q^2+\alpha_b^2,
\]
\[
L_{\mathrm{step}}\le
\operatorname{Lip}(D\psi)\sqrt{1+(h\epsilon/D_h)^2}. \tag{38}
\]
将这些量放进式 (2)，即可给多步自由 rollout 的 Jacobian 和余项整域界。若用 logit \(\ell\) 而非物理边界 \(t\) 作控制，再组合实际 sigmoid；如果改变 HCSN 物理系数，还要把那些参数的导数和新的根下界纳入，不能沿用固定系数常数。

数值求根也有直接出口：若实际标量残差评估误差不超过 \(\epsilon_G\)，则
\[
|\widehat z-z_*|\le
\frac{|\widehat G(\widehat z)|+\epsilon_G}{m_{\mathrm{root}}}. \tag{39}
\]
这是严格单调性与中值定理的结果，另加状态重建的舍入误差即可传给式 (34)。报告 Brent/二分“停止”不能代替该物理残差。HIA 可实现局部算子、状态读取和回放；近似场、定点格式及跨宿主归约仍须分别绑定误差合同。

## 10. 证据身份与仍未闭合的目标

本文件完成的是一组自洽的数学充分条件、反例、可复核算子和有上限的算法；未增加完整 Transformer、跨机网络或 HCSN 的新运行。已有三例非线性结果、200 步固定特征 peer 结果以及 HCSN 归档结果仍保持原身份，不被计作本文件的新验证。

这些条件指出了下一次真正的实现验收对象，而没有把未完成项隐藏为“自动可扩展”：

| 仍需取得的证据 | 本文给出的精确出口 |
|---|---|
| 全模型真实可微训练窗口 | 式 (3)–(4) 在权重、记忆、context 上的正确作用和实际成本 |
| 非线性保护的有限步有效性 | 式 (11)–(14)，或具有同等误差保证的结构性回缩 |
| 保护后目标可达且稳定 | 有效区域内式 (20) 的谱下界与式 (24) 的半径条件；正则化不替代可达性 |
| 全局化条件实际成立 | 紧的可行次水平集及其管域、统一谱/曲率界；简单裁剪到球边界不是此证明 |
| 分布式等价于同一目标 | 式 (26)–(29)、同一坐标 epoch、数值误差以及全部通信/导数成本 |
| 新任务上的净收益 | 事前固定未见任务、信息匹配的比较对象及端到端资源账目，本文的残差不提供此证据 |

在常秩的光滑解附近，联合约束 \((F,C)\) 若满行秩，局部解纤维维数为 \(p-r-q\)。因此把坐标扩到全部参数并没有增加观测信息；小 field 通常仍留下大量权重自由度。先验或最小改动准则选择一个解，不能据此识别未知历史权重。本文也没有从输入/答案反推出未知训练漂移、扩散、整个后向价值或完整 FBSDE 系数。

## 固定来源

- **S1** 当前 PFT [权威入口与复现身份](https://github.com/TrillionniumFoundation/hepta-papers/blob/da4625531ec6f317aaf05e4e8b8f50040b47a3b4/papers/LLM_theory/REPRODUCE.md)及[训练状态、场和价值定义](https://github.com/TrillionniumFoundation/hepta-papers/blob/da4625531ec6f317aaf05e4e8b8f50040b47a3b4/papers/LLM_theory/source/sections/02_framework.tex)。
- **S2** 同提交的[反馈控制与投影](https://github.com/TrillionniumFoundation/hepta-papers/blob/da4625531ec6f317aaf05e4e8b8f50040b47a3b4/papers/LLM_theory/source/sections/05_feedback_control.tex)及[参数观察几何](https://github.com/TrillionniumFoundation/hepta-papers/blob/da4625531ec6f317aaf05e4e8b8f50040b47a3b4/papers/LLM_theory/source/appendix/08_field_estimation_geometry.tex)。
- **S3** Pearlmutter, 1994, [Fast Exact Multiplication by the Hessian，作者所在大学原文档案](https://mural.maynoothuniversity.ie/id/eprint/5501/)，Neural Computation 6(1), 147–160，DOI 10.1162/neco.1994.6.1.147。
- **S4** Martens, 2010, [Deep Learning via Hessian-free Optimization，ICML 原论文](https://icml.cc/2010/papers/458.pdf)。
- **S5** Absil, Mahony, Sepulchre, 2008, [Optimization Algorithms on Matrix Manifolds，作者书页](https://sites.uclouvain.be/absil/amsbook/)及[出版方第四章](https://assets.press.princeton.edu/chapters/absil/Absil_Chap4.pdf)，用于注明回缩/线搜索的已有背景；本文常数与证明已完整列出。
- **S6** [HCSN 架构审计与已有运行](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/48de20776b0e0cd863f6112b2c2295774f020d38/research/hcsn_foundation_20261227/HCSN_PFT_AUDIT.md)，直接读取的 blob 为 00cb9391719754d8f08d8825285e67013522082b。
- **S7** [同一固定源中的隐式 HCSN 理论、根下界与真实 pullback](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/48de20776b0e0cd863f6112b2c2295774f020d38/tools/hcsn/fixed_upper_moving_implicit_edit_20261222/THEORY.md)，直接读取的 blob 为 675780fe8cd868ca7fb711a41d26ef912ccc148c。
- **S8** 既有保护、协方差和中心化内容固定于 [9c6a95edc220021af828db888ba555263b9cc29f 的理论目录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/9c6a95edc220021af828db888ba555263b9cc29f/research/pft_boundary_solver_20261214/continuation_20261222/shared_field_generalization_0bf8_v1/theory)，与本文件开头列出的三个相对链接对应。
