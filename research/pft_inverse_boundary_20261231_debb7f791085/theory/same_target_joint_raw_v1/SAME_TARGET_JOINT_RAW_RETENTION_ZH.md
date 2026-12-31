# 同一教师位移与原范数预算下的联合 raw 保持

状态：纯数学推导与见证规格；2026-12-31。没有读取或求解本节定义的真实联合矩阵，没有新增模型、forward、优化器、HIA 调用或云任务。真实问题目前没有本稿产生的可行上界、联合对偶 witness 或最优值。

## 1. 固定问题，避免更换目标

已完成的[真实特征邻域分析，f7d5baa](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f7d5baa217a870ac586a21b01e50467656fed4a4/research/pft_inverse_boundary_20261231_debb7f791085/real_feature_neighborhood_v1/README_ZH.md)报告：当前候选在旧 32 个保护点通过，在另 32 个已经曝光的点全部未通过；4,608 个 pairwise 必要判定没有给出严格冲突 witness。这只说明那些必要条件没有排除所考察的可能性，不能推出 64 点共同可行。

这里保持其同一目标：另一个更新必须精确保持当前候选在 12 个 teacher 特征上的三行理想线性位移。它比“最终仍回答正确”更强，也不是此前求解使用的 wanted_D。设：

\[
 A=H_t\in\mathbb Q^{d\times12},\qquad
 B=[B_{\rm old},B_{\rm exposed}]\in\mathbb Q^{d\times64},
 \qquad D_c\in\mathbb Q^{3\times d},
\]
\[
 T=D_cA,\qquad \epsilon=\frac1{5000},\qquad
 N=\|D_c\|_F^2=
 \frac{655086278669748542289}{1180591620717411303424}. \tag{1}
\]

所有列、三条输出行及其顺序必须绑定到原保存对象。这里的 D_c 是实际存储 F32 新、旧权重分别解释为精确实数后相减的结果；不再把该差值舍入成另一个 F32。保存的有限 F32 特征同样按精确 dyadic 解释。式 (1) 的真实数据等式仍须由未来核验器验证，不能仅信任本稿抄录的 N 或一个文件 SHA。

定义

\[
 \mathcal F=\{D:DA=T,\ -\epsilon\mathbf1\le DB\le\epsilon\mathbf1\},
 \qquad
 P_*=\inf_{D\in\mathcal F}\frac12\|D\|_F^2. \tag{2}
\]

空集的值约定为 +∞。问题是是否存在 D∈F 且 \(\|D\|_F^2\le N\)。总预算可以在三行间重新分配；不能分别把每行限制在它原来的行范数内，再用这个更小集合的失败否定 (2)。

以下推导对任意有限 d,m,n,r 也成立；本次 m=12,n=64,r=3。没有假定 A 或 B 满秩。所有保护不等式都是逐元素 raw 位移门，没有用 KL、平均误差、Gram 距离或更宽阈值替换。

## 2. 可行时存在唯一最小范数解；无需严格保护内点

F 是有限维闭凸多面体。若 F 非空，选任意可行点，目标的相应闭子水平集有界，因而最小值达到。平方 Frobenius 范数严格凸，所以最优 D_* 唯一。

即使所有可行点都落在一个或多个保护边界，仍有以下 KKT 乘子。原因是多面体的法锥由等式法向量与当前活跃不等式的非负组合精确生成，不需要先找到 \(|DB|<\epsilon\) 的严格可行点。投影最优性
\(-D_*\in N_{\mathcal F}(D_*)\)
给出该表示。

这也符合凸对偶中的 refined Slater 条件：对定义域为全空间的凸目标和全 affine 约束，非空可行集已足够，不需要把 affine 不等式全部改为严格。[Boyd–Vandenberghe，Convex Optimization，§5.2.3](https://web.stanford.edu/~boyd/cvxbook/bv_cvxbook.pdf)说明了这一条件。这里实际使用的是上述多面体法锥论证，而不是对任意非线性约束套用该结论。

例如一维 A=B=1,T=ε 时唯一可行点是 D=ε，保护条件没有严格内点，但仍有最优点和有效乘子。

## 3. 完整 KKT 与不依赖求解器的差距恒等式

取自由乘子 \(\Lambda\in\mathbb R^{r\times m}\)，以及 \(U,V\in\mathbb R_+^{r\times n}\)。按固定符号约定：

\[
 L(D,\Lambda,U,V)=\frac12\|D\|_F^2+
 \langle\Lambda,T-DA\rangle+
 \langle U,DB-\epsilon\mathbf1\rangle+
 \langle V,-DB-\epsilon\mathbf1\rangle. \tag{3}
\]

令 Z=U−V。必要且充分的 KKT 条件是

\[
 DA=T,\quad |DB|\le\epsilon,\quad U,V\ge0, \tag{4a}
\]
\[
 D=\Lambda A^\top-ZB^\top, \tag{4b}
\]
\[
 U\odot(DB-\epsilon\mathbf1)=0,\qquad
 V\odot(-DB-\epsilon\mathbf1)=0. \tag{4c}
\]

因为 ε>0，同一位置的上下边界不能同时活跃。也可以只保留 Z，并要求：Z_ij>0 时 (DB)_ij=+ε；Z_ij<0 时 (DB)_ij=−ε。Z_ij=0 的位置只需满足 box。

对 D 最小化 (3)，再在固定 Z 下选择 \(U=Z_+,V=(-Z)_+\)，得到无额外约束的对偶：

\[
 \boxed{
 q(\Lambda,Z)=\langle\Lambda,T\rangle-\epsilon\|Z\|_1
 -\frac12\|\Lambda A^\top-ZB^\top\|_F^2,\qquad
 \sup_{\Lambda,Z}q(\Lambda,Z).} \tag{5}
\]

这里 \(\|Z\|_1=\sum_{ij}|Z_{ij}|\)，不是矩阵算子 1 范数。令 S=ΛAᵀ−ZBᵀ。对任何可行 D 与任意 Λ,Z，精确地有

\[
 \boxed{
 \frac12\|D\|_F^2-q(\Lambda,Z)=
 \frac12\|D-S\|_F^2+
 \epsilon\|Z\|_1-\langle Z,DB\rangle\ge0.} \tag{6}
\]

第一项来自配平方，第二项由逐元素 box 非负。这是无需 Slater、秩假设或数值收敛报告的弱对偶证明。可行时，第 2 节的乘子让两项同时为零，故强对偶成立且对偶最大值达到。

式 (6) 也是最优性见证：一个精确可行 D，与满足 S=D 及符号互补的 Λ,Z，共同证明全局最优。只报告一个接近零的浮点 KKT 残差不等于验证该见证。

## 4. 三种不能混淆的见证

### 4.1 原预算内可行的上界

给出精确有理 D，逐项验证

\[
 DA=T,\qquad |DB|\le\epsilon,\qquad \|D\|_F^2\le N. \tag{7}
\]

即证明本合同可行。无需证明 D 最优。若前两项成立而范数超过 N，它只是一个有限可行上界，不能判断原预算内是否可行。

### 4.2 排除原预算的联合下界

给出任意有限有理 Λ,Z，严格验证

\[
 \boxed{
 2\langle\Lambda,T\rangle-2\epsilon\|Z\|_1
 -\|\Lambda A^\top-ZB^\top\|_F^2>N.} \tag{8}
\]

由 (6)，不存在满足本合同且范数平方≤N 的更新。它不一定说明取消预算后仍无解。等号、低于 N，或浮点近似大于 N 都不足以通过这个严格拒绝门。

### 4.3 即使不限制范数也不可行的 Farkas 见证

若有有理 Λ,Z 满足

\[
 \Lambda A^\top-ZB^\top=0,\qquad
 a=\langle\Lambda,T\rangle-\epsilon\|Z\|_1>0, \tag{9}
\]

则对可行 D 本应有
\(\langle\Lambda,T\rangle=\langle Z,DB\rangle\le\epsilon\|Z\|_1\)，矛盾。
线性 Farkas 替代定理保证：F 为空时存在这种见证；有理系数允许选择有理乘子。把乘子乘任意正有理 t，(5) 变为 q=t a。因此可以选有限 t 使 (8) 对任意固定有限预算成立。

### 4.4 对本有理问题，有限见证是完备的

若 F 非空，D_* 是某个活跃 affine 面的最小范数点。对该面任意切向量 v，D_*±tv 在足够小 t 下仍满足全部非活跃约束，最优性给出 \(\langle D_*,v\rangle=0\)。把该面的线性等式去除冗余后写为 Cx=b，C 满行秩，于是

\[
 x_*=C^\top(CC^\top)^{-1}b
\]

有理。KKT 的乘子条件又是一个系数有理且非空的线性可行系统，所以也可选择有理乘子。

因此精确替代为：

- 若 P_*≤N/2，存在有限有理 (7)；
- 若 F 非空但 P_*>N/2，存在有限有理 (8)，例如最优对偶乘子；
- 若 F 为空，存在有限有理 (9)，并可缩放为 (8)。

这说明原问题有可独立核验的有限答案，不是声称 witness 已取得、分子分母很短、搜索可以在给定 CPU 内完成，或一般大规模求解没有困难。本稿没有执行 witness 搜索。

## 5. 先精确消去 12 个 teacher 等式

定义小 Gram 块

\[
 G=A^\top A,\qquad H=A^\top B,\qquad J=B^\top B. \tag{10}
\]

teacher 等式相容当且仅当
\(T(I-G^\dagger G)=0\)。若未来已经核实 T=D_cA，该相容性自动成立。以下在相容条件下定义

\[
 D_0=TG^\dagger A^\top,\qquad
 N_0=\|D_0\|_F^2=\operatorname{tr}(TG^\dagger T^\top),
\]
\[
 P=I-AG^\dagger A^\top,\qquad Q=PB,\qquad
 C=D_0B=TG^\dagger H, \tag{11}
\]
\[
 K=Q^\top Q=J-H^\top G^\dagger H\succeq0. \tag{12}
\]

D_0 是只要求 teacher 等式时的唯一最小范数更新。所有 teacher 可行解都写成 D=D_0+E，EA=0，即 E=EP。两部分正交：

\[
 \|D\|_F^2=N_0+\|E\|_F^2,\qquad DB=C+EQ. \tag{13}
\]

特别地，D_c 给出 N_0≤N，但 D_c 的保护失败不能判断剩余预算 N−N_0 是否足够修复。

固定额外位移 Y=EQ 时，可实现的必要充分条件为

\[
 Y=YK^\dagger K. \tag{14}
\]

满足时，最小范数修正与其成本为

\[
 E_Y=YK^\dagger Q^\top,\qquad
 \|E_Y\|_F^2=\operatorname{tr}(YK^\dagger Y^\top). \tag{15}
\]

任意同 Y 的其他修正都在 Q 的相应零空间多加一个正交项，故不可能更小。于是 (2) 精确等价于

\[
 \boxed{
 P_*=\frac{N_0}{2}+
 \min_{\substack{Y=YK^\dagger K\\
                 -\epsilon\mathbf1-C\le Y\le\epsilon\mathbf1-C}}
 \frac12\operatorname{tr}(YK^\dagger Y^\top).} \tag{16}
\]

这是三行、64 列的 box QP，而不是新的模型训练。K 秩亏时，(14) 不能省略；省略它会允许物理上不可实现的保护位移。只有已证明可逆时才能用普通逆代替伪逆。

退化情形 K=0 时，teacher 零空间完全不能改变这些保护点。此时 F 非空当且仅当 |C|≤ε；若成立，最优即 D_0。该分支不需要求逆。

## 6. 消去 teacher 乘子后的 64 列对偶

对固定 Z，在 (5) 中最大化 Λ。因为 H 的列属于 G 的值域且 teacher 相容，可取

\[
 \Lambda_Z=(T+ZH^\top)G^\dagger.
\]

配平方得到与 (16) 等价的对偶：

\[
 \boxed{
 P_*=\frac{N_0}{2}+
 \sup_Z\left\{\langle Z,C\rangle-\epsilon\|Z\|_1
             -\frac12\operatorname{tr}(ZKZ^\top)\right\}.} \tag{17}
\]

F 非空时最大值达到；F 为空时上式无界。任何有理 Z 都给出有效联合下界；无需先找到保护可行点。其平稳修正与保护输出为

\[
 E=-ZQ^\top,\qquad DB=C-ZK. \tag{18}
\]

若 (18) 在 box 内且 Z 与它满足第 3 节的符号互补，D_0−ZQᵀ 就是完整最优解。一般 Z 仍只给下界，不能把 (18) 自动当可行更新。

teacher 相容时，约束本身不可行也可由
\(ZK=0,\ \langle Z,C\rangle>\epsilon\|Z\|_1\)
证明：ZK=0 使 ZQᵀ=0，它给出 (9) 所需的零法向组合。这里的判定仍是精确零，不是把一个小特征值截成零。

## 7. 不必由核验器计算伪逆的版本

式 (11)–(17) 用伪逆描述数学消元；实际见证核验可以只做精确乘加。提交有理 \(\Lambda_0\in\mathbb Q^{r\times m}\) 与 \(R\in\mathbb Q^{m\times n}\)，验证

\[
 D_0=\Lambda_0A^\top,\qquad D_0A=T,\qquad
 Q=B-AR,\qquad A^\top Q=0. \tag{19}
\]

第一组证明 D_0 为 teacher 最小范数点；第二组证明 AR 是 B 在 ran(A) 上的正交投影。即使 R 或 Λ_0 不唯一，实际 D_0、Q 唯一。并有 C=D_0B=TR。

对任意 Z，取

\[
 \Lambda=\Lambda_0+ZR^\top,\qquad
 S=D_0-ZQ^\top. \tag{20}
\]

直接代入 (5) 就得到

\[
 q=\frac12\|D_0\|_F^2+\langle Z,C\rangle
   -\epsilon\|Z\|_1-\frac12\|ZQ^\top\|_F^2. \tag{21}
\]

因此所谓 Schur witness 不需要核验器信任某个 SVD 秩阈值、浮点伪逆或求解器状态。它只需验证 (19) 和所声明的有理数运算。若没有有效 (19)，仍可直接使用完整 (8)，无需阻塞在消元。

## 8. 新增 32 个保护点的增量，及不能固定旧点的原因

令 F_old 只含 teacher 与旧 32 个 box，F_joint 再加入另 32 个 box。显然 F_joint⊂F_old；可行时最小成本不会下降。若旧最优 D_old 也通过新 box，它就是联合最优；若不通过而联合可行，则唯一联合最优 D_joint 与它不同，且

\[
 \frac12\|D_{\rm joint}\|_F^2-\frac12\|D_{\rm old}\|_F^2
 \ge\frac12\|D_{\rm joint}-D_{\rm old}\|_F^2>0. \tag{22}
\]

证明是平方展开及旧可行集上的变分不等式
\(\langle D_{\rm old},D_{\rm joint}-D_{\rm old}\rangle\ge0\)。
当前 D_c 不能自动替代 D_old；它不是本稿已证明的旧 box 最优点。

若旧点要求的是精确指定值 U_old，而不是 box，可以把 [A,B_old] 与 [T,U_old] 当作新的等式系统，重复 (11)–(15)，得到新增等式位移的 Schur 增量。旧输出 U_old 必须先满足相容条件。

实际合同却允许旧输出在原 box 内变化。固定 U_old=0、固定旧最优输出，或固定 D_c 在旧点的输出，都缩小了原可行集。它们可以构造一个条件可行上界；条件子问题失败或成本过高，不能作为全局原预算不可行的证明。要保持原问题，必须同时优化全部 64 个 box，或显式对所有允许的 U_old 做外层最小化并保留相容约束。

## 9. 一个解析例子：所有单点预算通过而联合失败

以下是手算的有理构造，不是实际特征，也没有运行矩阵或 solver。保留同一 ε=1/5000，取 d=3,r=m=1,n=2：

\[
 A=e_1,\quad B=[e_1+e_2,e_1+e_3],\quad
 D_c=(2\epsilon,\epsilon,0),\quad
 T=2\epsilon,\quad N=5\epsilon^2. \tag{23}
\]

teacher 等式固定 d_1=2ε。只要求第一保护点时，最小范数行是 (2ε,−ε,0)，范数平方=5ε²；只要求第二点时是 (2ε,0,−ε)，仍为5ε²。因此每一个单点问题都能在同一总预算内可行，所有只检查相应必要条件的方法都不能排除它们。

联合时必须 d_2,d_3∈[−3ε,−ε]，故最优为
\(D_*=(2\epsilon,-\epsilon,-\epsilon)\)，范数平方=6ε²>N。
取 \(\Lambda=4\epsilon,Z=(\epsilon,\epsilon)\)，有 S=D_*，
\(q=3\epsilon^2>N/2=5\epsilon^2/2\)，得到 (8) 的精确联合 witness。

本例说明联合判据在逻辑上可以严格强于单点判据。它没有断言真实 64 点也会产生这样的 witness。

## 10. 精确核验成本与数据来源

对任意完整 witness，其二次项可由小 Gram 块计算：

\[
 \|S\|_F^2=
 \operatorname{tr}(\Lambda G\Lambda^\top)
 -2\operatorname{tr}(\Lambda HZ^\top)
 +\operatorname{tr}(ZJZ^\top). \tag{24}
\]

76 个特征的对称 Gram 有 76×77/2=2,926 个不同标量：teacher 78、交叉 768、保护 2,080。可以按 witness 的稀疏支撑只生成需要的精确内积，或直接形成 S 并累加其平方；不强制先构造整个 Gram。原始特征固定时，核验不需要模型、反向传播或优化器。

这只是算术对象规模，不能等同于已测 wall、CPU、字节或网络成本。有理分母、消元中间整数和 witness 的位长可能增长；下一执行协议必须先限制输入大小、位长、操作数、CPU、内存与输出。超过资格范围应报告未验证，不能取舍精度或悄悄放宽 ε。

只验证 Gram 文件 SHA 不足以证明它等于原特征内积。必须从已绑定的原始字节精确复算，或消费已有独立、同问题身份的精确生产者证据。不能把另一个随机投影或近似 Gram 当作 (10)。

配套 EXACT_WITNESS_INTERFACE_ZH.md 给出有限输入、见证种类、严格比较及状态语义；它是待实现规格，没有新增已通过资格。

## 11. 对原研究目标能回答什么

(7) 只能证明：在这 12 个固定 teacher、64 个已曝光保护特征、三条指定输出行、相同精确位移目标和原范数预算下，存在一个理想实数线性更新。它不自动证明该更新能以 F32 存储而不破坏约束，更不证明 native 全网络、所有输出行、未来前缀或 fresh holdout 保持。新的存储候选仍须独立评估。

(8) 排除的是同一明确目标和预算；它不排除更大预算、较弱答案目标、不同输出行、body 编辑或另一个模型。式 (9) 才排除在这些固定特征和目标下任意范数的线性更新。

整个推导也没有从原始 input 和最终 solution 唯一识别历史大模型权重。它把一个固定特征编辑子问题化为可核的有限凸问题。参数场、FBSDE 边界、跨节点局部实现及异步成本仍需各自合同。HIA 可实现精确乘加核，但本稿没有调用它或据此声明去中心化训练更高效。

## 12. 与最新仓库工作、执行记录的边界

本次已完整读取：

- 上述 f7d5baa 的真实邻域结果 README，及[31f4fe4e 的精确最优值 F32 后处理 README](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/31f4fe4efcc7a23cd67945cfb1c379ea2855d2c1/research/pft_stable_transport_20261230_9712/exact_to_f32_actual_v1/actual_result_v1/README_ZH.md)。后者指出舍入后候选逐字相同，并提出联合保持的下一步；不能把其旧目标的最优值直接移到本稿 T。
- 83c311a 新增的[单读出结构风险闭式解](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/83c311a025fcfb37aa81a824a32546154538db07/research/pft_inverse_boundary_20261231_debb7f791085/theory/single_readout_closed_form_v1/SINGLE_READOUT_STRUCTURAL_CLOSED_FORM_ZH.md)和[inexact PDHG 证明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/83c311a025fcfb37aa81a824a32546154538db07/research/pft_inverse_boundary_20261231_debb7f791085/theory/inexact_structural_pdhg_v1/INEXACT_PDHG_FINITE_GAP_ZH.md)，以及后者根端复核。它们处理结构风险/迭代误差，不替代本稿同 T、同 N 的 64 点 raw box 问题。

以上是本次避免重复的具体阅读范围，不代表新完成全仓库逐文件审计。新增结果是本合同的完整 primal/dual/Farkas 替代、rank-deficient Schur box 化、无需伪逆核验的 (19)–(21)，及精确见证接口。

当前实际结论仍为 NO_ACTUAL_GLOBAL_WITNESS_OR_UPPER_COMPUTED。原四个物理 prior 批次独立推进；其第一批已唯一正常派发、终态待原身份恢复，其余尚未派发。本稿不把云连接故障算作科学结果，也不替代或重发它们。
