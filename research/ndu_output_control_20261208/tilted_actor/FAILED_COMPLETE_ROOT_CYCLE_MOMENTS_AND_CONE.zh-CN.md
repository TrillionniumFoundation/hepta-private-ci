# 失败完整根 cycle：矩公式、递归矩锥与限定协方差比较

本文把已经证明的一般 stopped-cycle 控制变量接到完整 recursive Bernoulli query。新内容是该 query 的矩锥归纳，以及据此得到的**限定协方差支配**；不是再次发明 cycle 无偏性，也不是 native 运行或优化收益证据。原 catalog、旧成功根、fresh-outer 和训练源码均不改。

## 1. 完整根的共同 law

在一次梯度估计内冻结 encoder、生成器、初始数据类质量、条件 terminal law、固定 STOP 边界，以及与 actor 参数 φ 无关的 flow 系数。只有离散原策略 πφ 可变；共同合法支持、微分交换和矩存在条件沿用完整查询树证明。每次 proposal 的 score 在提案前 filtration 下条件均值为零。全部真实 proposal 按 DFS 的可预测执行顺序计入，包含内部失败子树和重试。

一次独立完整 data root 返回 `(A,S,L)`：A∈{0,1} 是条件 query 的最后 bit，S 是本根的完整 actor score 向量，L 是本根的完整工作。类抽取无 actor score。定义

\[
q=EA>0,\quad ES=0,\quad d=E[AS]=\nabla_\phi q,\quad
V=E[(1-A)SS^\top],\quad W=E[ASS^\top],\quad T=V+W.
\tag{1}
\]

S 的一阶身份需要完整树和正确条件 law；它不是对 native codec 或生成器参数的全梯度。L 可以与 A、S 相关。不同完整根必须在同一 φ 下独立 fresh 生成，不能跨参数更新混成 iid 序列。

令 J 为首次 A=1 的完整根序号。原成功根后端输出 `G_success=−S_J`。取已知 cycle 接口 `D=(A−1)S`，则 `ED=d`，新 cycle 输出

\[
\boxed{G_{cycle}=-\sum_{j=1}^{J}D_j
=\sum_{j<J}S_j
=G_{success}+\sum_{j\le J}S_j.}
\tag{2}
\]

因此只保留先前**失败完整 roots** 的整树 score，最后成功根的 score 正好消去。不能与同一成功树内部的失败 child 混淆：后者仍属于相应 S_j 的完整定义。两个后端执行同样的原完整根直到同一次成功，所以实际工作逐样本相同。

## 2. 精确一、二阶矩

对任意满足 (1) 的根 law，在二阶可积时，独立新根的 renewal 给

\[
EG_{cycle}=-d/q,\qquad
E[G_{cycle}G_{cycle}^\top]=V/q+2dd^\top/q^2,\qquad
\boxed{\operatorname{Cov}(G_{cycle})=V/q+dd^\top/q^2.}
\tag{3}
\]

例如写 `G=−D+(1−A)G'`，其中 G' 与当前完整根独立。`E[(1−A)D]=d`，故二阶交叉项为 `−d(EG)^T−(EG)d^T=2dd^T/q`；不能遗漏该项或把根成本与接受独立化。

原成功根的协方差为

\[
\operatorname{Cov}(G_{success})=W/q-dd^\top/q^2.
\tag{4}
\]

**仅 q≥1/2 不推出 (3) 小于 (4)。** 例如 `P(A=1,S=1)=3/4`、`P(A=0,S=−3)=1/4`，有 ES=0、q=3/4、d=3/4。它可由 Bernoulli actor `p_φ=sigmoid(log3+4φ)` 在 φ=0 实现。成功根输出恒为 −1、方差 0；cycle 为 `−3 N_fail`，均值 −1、方差 4。这个一般黑箱根不满足下面的 leaf-floor 递归构造，不能用它否定后者的额外结构；也不能把后者的结论外推到这个反例。

## 3. 带失败权重的矩锥

对一个返回 bit B、完整 score Z 的条件 query，记

\[
C=EB,\quad EZ=0,\quad d_C=E[BZ],\quad T_C=E[ZZ^\top],\quad
J_C=E[(B-1/2)ZZ^\top].
\]

待证不变量是

\[
\boxed{\mathcal M_C:={\small\begin{pmatrix}
C-1/2&d_C^\top\\d_C&J_C
\end{pmatrix}}\succeq0.}
\tag{5}
\]

虽然 B−1/2 可为负，(5) 对任意联合 law 并不自动成立。C>1/2 时，它等价于 `J_C⪰d_Cd_C^T/(C−1/2)`；C=1/2 时，PSD 要求 d_C=0 和 J_C⪰0。

### 3.1 Leaf 与固定 STOP 基底

在 actor 无关的合法 terminal state，leaf 先完整抽取 φ 无关的条件数据/媒体，再返回 Bernoulli(X)，逐样本 X∈[1/2,1]。该 query 没有 actor proposal，所以 Z=0，C=EX≥1/2，(5) 成立。固定 STOP 可作同样的边界；learned STOP 或 leaf/生成器直接依赖 φ 时不属于此基底。

### 3.2 一个原 proposal 加完整 child query

给定当前 state，先从原 πφK 抽动作和 child state，当前 proposal score 记 a，Ea=0。给定该 proposal，child 的完整 `(B,Z_child)` 服从自己的 law，且 `E[Z_child|proposal]=0`。令一次完整 attempt 的 score 为 `Y=a+Z_child`。

条件于 proposal，定义矩阵 `L_a=[[1,0],[a,I]]`。有精确身份

\[
E[(B-1/2)(1,Y)(1,Y)^\top\mid proposal]
=L_a\mathcal M_{child}L_a^\top\succeq0.
\tag{6}
\]

再对原 proposal law 混合仍为 PSD。其右下块完整包含
`(C_child−1/2)aa^T+a d_child^T+d_child a^T+J_child`。
又因 EY=0，矩阵的非对角块恰为 `E[BY]`。因此原 proposal 与 φ 相关的概率，以及完整 child query 的未来 actor score，都已纳入，不是只对最终成功 spine 求导。

### 3.3 完整失败重试：不能漏掉的交叉项

一次 attempt 记为 `(B,Y)`，用 q、d、T、V、J 表示其矩：`EY=0`、`V=E[(1−B)YY^T]`、`J=T/2−V`，且 (5) 成立。当前节点的固定 `β∈(0,1]`，失败后以 β 返回 0、以 c=1−β fresh 重试。设

\[
D=\beta+cq.
\]

完整节点的 bit、score 及矩加撇号。独立 future 的 renewal 精确给

\[
C'=q/D,\qquad d'=\beta d/D^2,\qquad T'=T/D,
\]
\[
\boxed{V'=\beta V/D^2+2c\beta dd^\top/D^3,\qquad
J'=\beta J/D^2+cqT/(2D^2)-2c\beta dd^\top/D^3.}
\tag{7}
\]

证明 V' 时，失败 continuation 的两侧均值分别为 `E[(1−B)Y]=−d` 与 `E[(1−B')Z']=−d'`，所以交叉项为 **正** `c(dd'^T+d'd^T)`。完整递推是
`D V'=[β+c(1−C')]V+c(dd'^T+d'd^T)`，其中 `β+c(1−C')=β/D`。式 (7) 正是解该随机长度递推的结果。

当 δ=q−1/2>0，令 γ=q−D/2>0。直接展开并化简得到

\[
\begin{aligned}
J'-\frac{d'd'^\top}{C'-1/2}
={}&\frac{\beta}{D^2}\left(J-\frac{dd^\top}{\delta}\right)
+\frac{cq}{2D^2}T\\
&+\frac{\beta c(1-c/2)q(1-q)}{D^3\delta\gamma}dd^\top
\succeq0.
\end{aligned}
\tag{8}
\]

最后一项的代数来源是 `(1−cq)γ−βδ=c(1−c/2)q(1−q)`。三个矩阵项均 PSD。q=1/2 时，输入锥强制 d=0，(7) 直接给 J'⪰0；q=1 和 β=1 也由原式覆盖，不需除以零。

由 leaf、proposal 合同变换、完整重试三步，有限深度归纳证明 (5)。φ 无关的数据类质量的混合也保持 PSD，所以同一不变量到达 global data root。该证明允许给定 state 上固定的 φ 无关 β；本轮原生资格仍仅使用已封存的 fixed-half 实现。

## 4. 这个结构给出的限定支配

对满足 (5) 的完整 global root，记 `J_root=(W−V)/2`。由 (3)–(4)，

\[
\operatorname{Cov}(G_{cycle})-\operatorname{Cov}(G_{success})
=-2J_{root}/q+2dd^\top/q^2\preceq0.
\tag{9}
\]

q>1/2 时用 `J_root⪰dd^T/(q−1/2)⪰dd^T/q`；q=1/2 时 d=0。因而对**相同合法 recursive root law、相同完整根停止规则、相同冻结 actor 参数**，失败完整根 cycle 的协方差在 PSD 意义下不大于原 raw 成功根后端。两个后端的工作逐样本相同，所以这里没有隐藏额外 normalizer 或成本。

此结论不比较 fresh-outer、其他已加 baseline 的估计器、不同目标、同时训练 generator 的全梯度，也不保证 strict 改善、好的相对误差或 native 机器实现的精确协方差。下一节的 primitive cap 也不能直接继承 (9)。

## 5. Whole-root N cap 的精确边界

只限制最多 N 个完整 iid roots，令 `r=1−q`、`c_N=(1−r^N)/q`。实际 cycle 必须是

\[
G_N=\sum_{j\le J\wedge N}(1-A_j)S_j.
\]

**若 N 个都失败，仍返回这 N 个失败 root 的 score 和，不能改成零。** 精确矩为

\[
EG_N=-c_Nd=\nabla_\phi\sum_{n=1}^{N}\frac{(1-q)^n}{n},
\]
\[
E[G_NG_N^\top]
=c_NV+\frac{2}{q}(c_N-Nr^{N-1})dd^\top.
\tag{10}
\]

二阶递推为 `M_N=V+rM_(N−1)+2c_(N−1)dd^T`，M_0=0；这是 (10) 的直接解。q=1 时按有限和定义 c_N，且 d=V=0。原 success-N 后端在未接受时归零，二阶矩为 c_NW，均值与 cycle 相同。利用 (5)，两者矩差
`−2c_NJ_root+(2/q)(c_N−Nr^(N−1))dd^T⪯0`，因此同 N 的协方差支配仍成立。

设一次完整根成本均值为 ℓ=EL。无论 L 与当前 A 如何相关，前 j−1 个根的失败事件都独立于第 j 个新根，故
`E[总成本到J∧N]=ℓc_N`，无限时为 ℓ/q。两种同 N 后端仍共享相同成本。N 个 roots 不表示确定 primitive 或墙钟预算，因为每个完整 recursive root 的工作本身无固定上界。

## 6. Fixed-half 深度下的失败成本与噪声界

本节进一步限定恰好 H 个内容层、无提前 STOP、terminal `[1,2]`。定义

\[
u_H=1+2^{-H},\quad q\ge1/u_H,\quad
S_H=H+2(1-2^{-H}),\quad R_H=2+S_H.
\]

原完整根工作满足 `E[总原K calls]≤S_H`、`E[全部root primitives]≤u_H+R_H`，包括所有失败完整根、类抽取、初始化和 terminal 工作。cycle 不增加查询，保持这些费用界。

用已证明的逻辑树 coupling，将所有 leaf 接受概率降到 1/2。只计原 K calls 的最坏失败联合 PGF 记 F_h(z)，初值 F_0=1/2，

\[
F_h(z)=\frac{zF_{h-1}(z)/2}{1-zF_{h-1}(z)/2},\qquad
\frac1{F_h(z)}=2^{h+1}z^{-h}-\sum_{j=0}^{h-1}2^jz^{-j}.
\tag{11}
\]

实际失败必伴随最坏树失败，而且实际 K 不大于最坏 K。设单个 actor proposal score 范数≤B，r_H=2^H，则

\[
\begin{aligned}
v:=\operatorname{tr}V&\le B^2 E[K_*^2;A_*=0]=B^2 f_H,\\
f_H&=F_H''(1)+F_H'(1)\\
&=\frac{(H^2+4H+14)r_H^2-(H^2+12H+16)r_H+2}{(r_H+1)^3}.
\end{aligned}
\tag{12}
\]

H=0 时 f_H=0。这里用了整树的路径范数界；未将成功/失败条件下的 score 当作零均值鞅。另一方面，原停止鞅给 `E||S||²≤B²E K`，结合 (9) 给 cycle 的线性时域界 `E||G_cycle||²≤B²S_H`。

因为 `||d||²≤(1−q)v`，式 (3)、(12) 还给

\[
\boxed{E\|G_{cycle}\|^2\le B^2\alpha_H,\qquad
\alpha_H=\min\{S_H,\ u_H(2u_H-1)f_H\}.}
\tag{13}
\]

f_H=`O(H²2^(-H))`，所以这个**绝对二阶界**随深度趋零；它不保证相对信噪比。当前 H2 的 f_H=242/125，而 `α_H=7/2`，小 H 并没有由这个界保证 strict 改善。终端 `G≡1` 时每个完整根必接受，cycle 逐样本恰为零，消去了先前反例中 raw 成功根的 H/4 噪声。

## 7. Primitive cap 与保留原研究

若另行注册总 primitive cap R，且没有完成第一次成功就把**整份 cycle**归零，则它是 `G_R=G_cycle·1{W_total≤R}`，不等于式 (10) 的 whole-root cap。两者均值一般不同，不能直接套用 (9) 的 covariance 排序，也不能声称某个共同 Φ_N 或原 q 的同 optimum。

取 n=H+1，既有全 root 工作二阶界 `E W_total²≤L_n`，其中 `a_n=4n³/3+3n²−n/3`、`L_n=a_n+8n²+16n+6`，得到

\[
E\|G_R\|^2\le B^2\alpha_H,\qquad
\|EG_R-\nabla\log U_*\|\le B\sqrt{\alpha_H L_n}/R.
\tag{14}
\]

若选择在 primitive cap 后保留此前完整失败 roots 的 score，则是另一截断算法；当前被中断的不完整根不可当作完成的 D，式 (10) 也不能直接使用。普通错误、UNKNOWN、文件不完整和墙钟失败都不自动成为数学 cap。

当前 catalog 已存 inner analytic scores，可支持未来另行声明的只读同轨迹分析，但原封存输出仍只有 fresh-outer 梯度。新 cycle 在看过数据后的任何探索、全人口缺项、paired 依赖及完整实际费用必须按真实情况标记；不修改原资格、补抽样或把解析定理写成已观察的 native 方差下降。
