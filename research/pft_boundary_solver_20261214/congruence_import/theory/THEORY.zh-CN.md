# 有界整数合同变换准入：非 SDD Gram 的 PSD 核验

状态：理论与静态接口设计；本目录尚未运行科学资格。本稿以现有 Q24 ridge 目标为对象，不改原目标、正则、先验、原坐标或候选采用权限。首版只核验 Gram 的半正定性；只核验正则化 Hessian 正定的另一条路线留在独立附录。

## 1. 具体缺口与源码范围

现有 HeadSddMomentsV1 要求原坐标的 Gram 对称对角占优（SDD）。该充分条件可用有界整数核验，但会拒绝一些真实、甚至秩一的 Gram。本文增加一个提案者给出的、可由接收者完整核验的整数矩阵 C，并检查

\[
B=CGC^\mathsf T
\tag{1}
\]

是否弱 SDD。C 的可逆性与式 (1) 的计算均不用浮点。准入后，编译器仍直接用原 G、原 RHS 和原先验求解；C 不是模型特征变换，也不是训练得到的权重。

校准源码为 hepta-private-ci 固定提交 68f24751def55429f989be6befd1f2459b89d24f 的 head_learning_contract.rs、head_sdd_moments.rs、head_ridge.rs、cell_head.rs。逐文件 SHA、路径和行号写入 SOURCE_SCOPE.json。root 草稿 congruence-work/head_congruence_moments.rs 另记为未冻结草稿，不能把它的存在等同编译执行成功。

本工作是经典合同变换、平方和与强凸残差界在已有有限整数协议上的应用。下文给出完整证明，不以未读取的文献替代证明，也不宣称新的通用 LLM 权重恢复算法。

## 2. 与真实代码一致的有限域

令

\[
Q=2^{24},\quad M=8Q=2^{27},\quad K=2^{20}.
\]

每个 action 的参数向量包含最后一个 bias 坐标。使用 d 表示包含 bias 的维度、a 表示 action 数、n 表示声明样本数、ell 表示正则的 Q24 整数词：

\[
2\le d\le65,\quad1\le a\le16,\quad1\le n\le2^{16},
\quad 1\le\ell\le2^{32}-1.
\tag{2}
\]

ell 的上限来自现有 u32 字段，现有编译器只将零正则作为 InvalidRegularization 拒绝；不能把某个实验用的 lambda=1/16 当通用上限。

保留现有声明矩入口的必要条件：

- contract 摘要、feature_width、action_ids、代次和各语义摘要有效。
- sample IDs 非零、互异，计数 n 不超过 65536。集合互异本身不证明 owner 分配或来源真实。
- G 为完整 row-major 对称矩阵；RHS 的每个 action 独占连续 d 个词。
- 对所有元素可保守使用 |Gij|、|b_i|≤L=nM²≤2^70。
- bias 索引为 d−1；Gbb=nQ²，任一 bias 交叉项和 RHS 的 bias 项受 nMQ 约束且被 Q 整除。
- prior 和候选参数词均受 |p_i|≤M 约束。

同现有入口，这些是必要幅度和格点条件。它们与 G PSD 合在一起仍不保证存在给定 n 个有界 Q24 样本，更不保证 RHS 与某组共同目标行联合可实现。

见证 C 为 d×d 的 row-major i32 矩阵，满足

\[
C_{ij}=0\quad(i<j),\qquad
1\le |C_{ii}|\le K,\qquad
|C_{ij}|\le K.
\tag{3}
\]

允许负对角，不必另做规范化。由下三角非零对角可知 C 可逆。无需显式计算 det(C)：它的乘积最多涉及 65 个 2^20，可能超出 i128，而判断每个对角非零已经足够。

## 3. 弱 SDD 的平方和证明及合同变换

对称实矩阵 B 的各行 margin 定义为

\[
\mu_i=B_{ii}-\sum_{j\ne i}|B_{ij}|.
\]

若所有 mu_i≥0，则对任意 x，

\[
x^\mathsf TBx
=\sum_i\mu_i x_i^2
 +\sum_{i<j}|B_{ij}|
       \bigl(x_i+\operatorname{sgn}(B_{ij})x_j\bigr)^2
\ge0.
\tag{4}
\]

当 Bij=0 时相应项为零，符号任取不影响结论。式 (4) 展开后，对角系数为 mu_i+Σj≠i|Bij|=Bii，交叉项为 2Bij xi xj，因而是恒等式。这也包括零 margin、零行和奇异 B；首版不能把弱门擅自改成严格大于零。

**命题 1（准入充分性）。** 若 G 对称，C 满足式 (3)，且式 (1) 的精确整数结果弱 SDD，则 G PSD。

证明：对任意 v 取 x=C^−T v。于是

\[
v^\mathsf TGv=x^\mathsf TCGC^\mathsf Tx=x^\mathsf TBx\ge0.
\]

没有用到 C 的浮点逆、数值秩或近似最小特征值。反过来，若 G PSD，则任意 C 所得 B 都 PSD，但不保证 B SDD；所以失败只能表示这个见证不充分，不能从失败推出 G 有负特征值。

## 4. 两次矩阵乘法的 i128 全过程界

按先 U=CG、再 B=UCᵀ 的顺序计算。每次乘加的绝对部分和均被下面的绝对和控制：

\[
|U_{ij}|,\ \sum_{k\in I}|C_{ik}G_{kj}|
 \le dKL\le65\,2^{90}<2^{97},
\tag{5}
\]

\[
|B_{ij}|,\ \sum_{k\in I}|U_{ik}C_{jk}|
 \le d^2K^2L\le4225\,2^{110}<2^{123}.
\tag{6}
\]

I 可以是循环的任意已处理索引集。单次乘法分别受 K L 和 d K² L 约束，因此不出现“最终答案小、途中取消前已溢出”的漏洞。i128 有符号范围足以容纳所有合法域内的矩阵乘加，且每个 B 元素远离 i128::MIN。实现仍保留 checked_mul/checked_add；前置条件意外失效时返回错误。

G 的对称性应在变换之前核验。精确整数计算自然保证 B 对称；可以算全矩阵，也可以只算一半并镜像。不能接收提案者声称的 B 而省略 CGCᵀ 的完整重算。

### 4.1 完整绝对行和超出 i128 的反例

逐元素界小于 2^123 不代表 64 项绝对值之和小于 2^127。安全门应维护剩余对角预算：

    remaining = B[i,i]
    如果 remaining < 0：拒绝
    对每个 j != i：
        magnitude = abs(B[i,j])
        如果 magnitude > remaining：拒绝
        remaining -= magnitude
    本行 margin = remaining

该顺序与 mu_i≥0 等价：若完整和超过对角，总会在第一个累计超额处拒绝；若完整和不超过对角，所有中间 remaining 都非负，最后精确等于 mu_i。比较后 magnitude≤remaining<2^123，转回 i128 和减法安全。等号应被接受，因此比较是 >，不是 ≥。

**合法域中的手推范围反例，尚未运行。** 取 d=65、n=2^16，64 个 feature 词均为 M=8Q，最后 bias 为 Q；所有 n 行相同。令 C 为 K 乘以下三角全一矩阵，合法且可逆。写 v=(8Q,…,8Q,Q)，则 G=n vvᵀ 是真实 Gram。令 w=Cv，

\[
w_i=8(i+1)KQ\quad(0\le i<64),\qquad w_{64}=513KQ.
\]

B=nwwᵀ 的最后一行满足

\[
B_{64,64}=263169\,2^{104}<2^{123},
\]

\[
\sum_{j<64}|B_{64,j}|
=8\,536\,320\,2^{104}>2^{127}.
\tag{7}
\]

因此简单 i128 累加绝对行和会溢出，而以上逐减门会正常拒绝，不需宽整数。就最后一行而言，处理前 10 个交叉项后 remaining=37449·2^104，第 11 项为 45144·2^104，故此时已足够拒绝。完整逐行实现也可能更早在其他行拒绝，这不影响论证。

## 5. 原 ridge 目标与误差界完全复用

原编译器定义

\[
\delta=n\ell Q>0,\quad H=G+\delta I,\quad h=Qb+\delta p_0.
\tag{8}
\]

这里 G、b 都是 Q48 整数统计，p0 是 Q24 prior，h 的尺度是 Q72。对应每个 action 的原目标，是均方线性残差加 lambda=ell/Q 的近端项，且 bias 也正则化。

命题 1 给出 G PSD，因而 H≽delta I。其唯一无约束二次最优点 p*=H^−1h 不必在参数范围内；现有编译器另行拒绝越界候选、误差预算超额或 trust-region 超额，不声称求解受限盒最优点。

对任意实际输出整数候选 p，令 r=Hp−h，R=max_i|r_i|。由谱下界和范数关系，

\[
\|p-p^*\|_2
\le{\|r\|_2\over\delta}
\le{\sqrt d\,R\over\delta}
\le{dR\over\delta}.
\tag{9}
\]

因此现有整数上界

\[
E=\left\lceil{dR\over\delta}\right\rceil
\tag{10}
\]

仍严格成立。E 与 p 的单位均为 Q24 整数词。式 (10) 不是用 transformed margin 替代原坐标 curvature，也不要求使用 C 解线性系统。

数值 Cholesky 仅提供候选。若浮点过程产生不合格候选，精确 residual/范围门拒绝；若过程返回 NumericallyUnresolved，不可改正则、修补特征值或换成另一个目标来宣称本次通过。

### 5.1 非 SDD 原 G 对 residual 的新保守界

此前原 G 自身 SDD 时可用更紧的行和界；新增类型不能沿用那个较紧值。用本域的一般逐元素界：

\[
\delta<2^{72},\quad |h_i|\le QL+\delta M
             \le2^{94}+2^{99}<2^{100},
\]

\[
|r_i|
\le dLM+2\delta M+QL
\le65\,2^{97}+2\,2^{99}+2^{94}<2^{104}.
\tag{11}
\]

同一个绝对和也包围从 −h_i 开始逐项累加 H_ij p_j 的任何中间部分和。故所有 residual 运算适合 i128，且 dR<2^111 适合 u128。式 (10) 不需要 U256 或任意精度依赖。

全 action trust-region 平方词差满足

\[
\sum_{a,i}(p_{ai}-p_{0,ai})^2
\le16\cdot65\cdot(2M)^2
=1040\,2^{56}<2^{67},
\tag{12}
\]

也适合现有 u128。放大 C 并未放大原参数范围。

## 6. 明确的成功工作例：原非 SDD、变换后允许奇异

取 n=1，真实 feature/bias 行为 (2Q,Q)，目标词为 3Q/4。于是

\[
G/Q^2=\begin{pmatrix}4&2\\2&1\end{pmatrix},
\quad b/Q^2=(3/2,3/4)^\mathsf T.
\]

原 G 第二行 margin=−Q²，现有 SDD 入口拒绝。选

\[
C=\begin{pmatrix}1&0\\-1&2\end{pmatrix},
\quad CGC^\mathsf T/Q^2=\operatorname{diag}(4,0).
\tag{13}
\]

新弱门接受零 margin，正确保留秩一 PSD 情形。

令 prior/Q=(1/4,−1/2)、ell=Q/16，则

\[
H/Q^2=\begin{pmatrix}65/16&2\\2&17/16\end{pmatrix},
\quad h/Q^3=(97/64,23/32)^\mathsf T,
\quad p^*/Q=(59/108,-19/54)^\mathsf T.
\]

为未来资格预定候选 p=(9165331,−5903095)，它的精确误差词是 (1/27,−13/27)，平方误差 170/729。其 residual/Q²=(−13/16,−7/16)，式 (10) 给 E=26；预算 32 可接受。prior 词差为 (4971027,2485513)，平方和小于 Q²/4。

这些是预先推导的固定数值，不是已经运行的结果。原生浮点候选应由实际运行回读，不预先假设某个编译平台必须产出指定词；若使用这一指定候选核验，应明确它是独立算术案例。

另一个全秩例由两行 (Q,Q)、(3Q,Q) 给出：

\[
G/Q^2=\begin{pmatrix}10&4\\4&2\end{pmatrix},\quad
C=\begin{pmatrix}1&0\\-2&5\end{pmatrix},\quad
CGC^\mathsf T/Q^2=\operatorname{diag}(10,10).
\tag{14}
\]

原第二行不是 SDD，变换后严格 SDD。

## 7. 固定见证范围确实不完备

不完备不只是“浮点提案有时失败”。取真实单行 feature 词为 1、bias 为 Q：

\[
n=1,\qquad G=\begin{pmatrix}1&Q\\Q&Q^2\end{pmatrix}.
\tag{15}
\]

它满足全部幅度、bias、格点条件，且为 rank-one PSD。任取合法二维下三角

\[
C=\begin{pmatrix}a&0\\b&c\end{pmatrix},
\quad a,c\ne0,\quad |a|,|b|,|c|\le K.
\]

写 w=(a,b+cQ)。因 Q=16K，

\[
|w_2|\ge Q-K=15K>K\ge |w_1|>0.
\]

B=wwᵀ 第一行的弱 SDD 要求 w1²≥|w1w2|，等价于 |w1|≥|w2|，矛盾。因此式 (15) 在当前见证家族中根本不存在可接受 C。

放宽系数到 Q 可用 C=[[Q,0],[−Q,1]] 将 w 变为 (Q,0)，但首版不因此放宽范围。该反例说明接口应返回“见证未通过”，不返回“矩阵已证明不定”；自动提案失败也不等于数学目标无解。

## 8. 自动提出 C：可靠接收，不保证找到

对严格正定实 G，设精确 Cholesky G=L Lᵀ。理想实矩阵 C0=L^−1 使 C0 G C0ᵀ=I。对比例 s>0 逐词取最近整数 C=round(s C0)，令

\[
E=C/s-L^{-1},\quad A=EL,\quad \eta=\|A\|_2.
\]

则

\[
CGC^\mathsf T/s^2=(I+A)(I+A)^\mathsf T=I+F,
\quad\|F\|_2\le2\eta+\eta^2.
\]

每一行的绝对和不超过 sqrt(d)||F||2；所以

\[
\sqrt d(2\eta+\eta^2)<1
\tag{16}
\]

是变换后严格 SDD 的充分条件。若只考虑精确逆的舍入，

\[
\eta\le{\sqrt{d(d+1)/2}\,\|L\|_2\over2s}.
\]

还必须同时满足 C 对角非零与 |Cij|≤K。简单充分范围是 s|(L^−1)ii|>1/2 且 s max|L^−1|+1/2≤K。条件可能互不相容；有病态矩阵时不能保证存在合适 s。

实际提案使用浮点 Cholesky/逆时还有其计算误差，不能直接套用“只有舍入”的 eta 界。可靠性来自接收侧对最终整数 C 完整重算，故自动提案可以是启发式，准入判断必须精确。

奇异 G 不存在逆 Cholesky。对于有理 PSD G，可在自然顺序做精确合同消元：正 pivot 消去其下方；零 pivot 的整个对应 Schur 行必须为零，否则 PSD 性会被某个二维方向违反。递归得到有理下三角变换和非负对角，再逐行清分母可得某个整数下三角变换。这说明不设大小上限时存在这样的见证，但分母和整数系数可能很大，式 (15) 已证明固定上限的不足。

已有弱 SDD 奇异矩阵可直接取 C=I，未必需要显式零空间计算。对其他奇异矩阵，提案应保留精确退化关系；一般浮点舍入不保证这一点。不能以 epsilon 容忍、截断负特征值或修改 Gram 来使门通过。

## 9. 合并、坐标与摘要的边界

若 G1、G2 都由本类型核验 PSD，则 G1+G2 PSD。若同一个 C 使两者变换后弱 SDD，C(G1+G2)Cᵀ 仍弱 SDD，因为

\[
\mu_i(B_1+B_2)\ge\mu_i(B_1)+\mu_i(B_2)\ge0.
\tag{17}
\]

但若两片使用不同 C，不能直接取其中任一 C 声称总和仍弱 SDD。首版无 merge API 是合理的小范围选择。后续可选：给合并矩重新提交并核验一个 C；限制同 C 合并；或让一个独立受信 PSD-sum 类型保存各已核验输入与闭包证明。这三种语义不能混写。

所有统计须已经处于同一规范 feature/action/单位/归一化/代次坐标。C 仅用于 PSD 核验，不授权变换 encoder，不运输不同基底的 prior，不修复未知坐标关系。已有 affine transport 的语义检查仍是独立步骤。

root 草稿将 C 连同 contract、排序 IDs、原 G/RHS 纳入新摘要域 hepta.head-moments.congruence-psd.q48.v1 加零字节。该摘要标识这份已核验声明及其见证；同样原 G/RHS 选不同 C 可有不同摘要，却应得到同一原目标候选。摘要不代表 sample ID 的实际所有权或样本来源真实。

## 10. 为什么 H-only 不能偷偷当成 Gram PSD

取 n=1，令

\[
G/Q^2=\begin{pmatrix}0&1/8\\1/8&1\end{pmatrix}.
\]

它满足粗幅度、对称、bias 和整除条件，但 det(G/Q²)=−1/64，因此不是 Gram。若 lambda=1，则

\[
H/Q^2=\begin{pmatrix}1&1/8\\1/8&2\end{pmatrix}
\]

已经严格 SDD。验证 H SPD 可支持一个声明的正则化二次目标，却不能证明 G 来自平方损失样本。因此该路线须独立类型、绑定 ell、独立 curvature/残差语义，不能进入现有假设 G PSD 的私有 RidgeMoments 而沿用未证明的 delta 曲率。

另外，若漏掉 C 可逆性，C=diag(0,1) 可把 G=diag(−1,1) 的负方向完全抹掉。非零三角对角门是证明所必需，不只是数据格式要求。

## 11. 成本与剩余条件

直接实现做两次 d³ 精确乘加，最多 2·65³=549250 个 term；SDD 门最多 d(d−1)=4160 次绝对值/比较/减法。两块 i128 d×d 临时数组最多 135200 字节，另有输入和样本 ID 集合。这里是操作数和存储上界，不是测得的吞吐、速度提升或端到端训练成本。

本方案去除了“必须原坐标 SDD”的一部分限制。仍需分别满足：

1. 可核验的有界 C 存在且被找到；式 (15) 给出固定家族的不完备性。
2. 统计所属规范坐标、n 和 ID 分配关系真实；哈希和 ID 集合不证明这些外部事实。
3. 若声称实际样本平方损失，则需要共同有界 Q24 行与目标的来源/可实现性证据；本类型只证明声明矩的 PSD。
4. 已有浮点候选过程在给定预算下成功，且真实输出通过原坐标精确 residual、参数范围和 trust-region 门。
5. 任何真实服务采用继续由已有 owner 负责。研究编译候选不是自动采用。

这些条件与已知模型 input/output 能否识别全部权重是不同问题。当前结论仅用于明确固定表示、固定线性参数块的受限直接求解。
