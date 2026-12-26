# 完整路径概率、块度量和跨 owner 保持：全局 Gram 等价与实际边界

2026-12-20（America/New_York）。本文接续固定来源 `b12e9b095e5771634c8f8bd7c1760d0710b72b40` 及本轮恢复的 `path_probability_floor.py`（SHA256 `22c3bd99789fe503bb687e6a42cecd43c1cb499cef6b2be5d0867bd527ceca57`）。仅推导固定 backbone、固定前缀与线性 untied head 的问题，没有执行或重算模型。

标准投影、最小范数代表、Schur 补、凸对偶和 Woodbury 恒等式均为已有工具；这里审查它们对同一个项目目标、物理参数所有者与当前实现的适用性，不主张通用定理优先权。

## 1. 先确认已经有什么

| 已有来源 | 已成立或已实现的对象 | 本文不能另称新结果的部分 |
|---|---|---|
| probability_boundary/PROBABILITY_BOUNDARY_THEORY_ZH.md §6–8 | 一般 SPD Q、全局保持投影、参数列 Gram 可加、固定线性边界及 FBSDE 子问题 | Gamma_Q、全局 Schur 补、参数块回拉 |
| target_gram_margin/THEORY_ZH.md | Q=I 的物理参数列残差 Gram、目标空间 margin QP、原坐标复核和数字载荷 | 单位度量目标 Gram 降维、两个 owner 代数模拟 |
| physical_target_gram/README_ZH.md | case_03、两物理 owner、三阶段、完整满秩和 stdlib 执行协议 | 已注册的实际运输和 margin 求解合同 |
| covariance_margin/THEORY_ZH.md | Q=I+kappa R^T R/m，集中白化和参考 KL 上界 | 协方差度量的意义和集中式求解 |
| 已恢复 path_probability_floor.py | 一般 Q 的 Cholesky、全局 P 零空间、目标行空间 SVD、完整路径 NLL 的联合凸求解 | 本文的集中消元已经存在；当前概率 solver 本来就使用 r*k 个变量 |

本轮具体补充是：把任意块 SPD 度量、全路径非线性概率条件和全局 Gram/owner 回拉写成同一个等价问题；把新原空间对偶诊断分解给 owners；列明秩亏、共享 U、通信与强基线的限制。下文的低秩稠密度量扩展只是数学实施路径，未宣称源码或物理执行已经支持。

## 2. 固定对象

有 n 个物理参数 owner，第 j 个持有 d_j 个参数特征列，d=sum d_j。令

\[
H=[H_1,\ldots,H_n]\in\mathbb R^{T\times d},\quad
P=[P_1,\ldots,P_n]\in\mathbb R^{m\times d},\quad
Q=\operatorname{diag}(Q_1,\ldots,Q_n),\quad Q_j\succ0.
\]

H 的 T 行为全部正确 target prefix 的固定隐藏特征，P 为跨 owner 共享的 m 行保护特征。U_j 为 d_j×k，U 为其纵向拼接；k 个可写 token 列共同使用同一组 U_j。每个 owner 的列范围、行顺序、父 checkpoint、prefix、S 与 Q_j 身份必须相同且固定。

父 logits Z 有完整词表 V 个坐标，可写集合 S 含全部 target，冻结补集非空。令 W=HU，完整路径 NLL 为

\[
\ell(W)=\sum_{t=1}^T
\left[\operatorname{LSE}\{Z_t+\operatorname{Embed}_S(W_t)\}
-Z_{t,y_t}-W_{t,s(y_t)}\right].
\]

冻结补集可在每行精确压缩成一个 log-mass；其归一化概率不能当成常数。不同可写列在 softmax 分母中耦合，不能独立逐列解 k 个概率问题。

研究同一个问题

\[
\min_U \frac12\operatorname{tr}(U^T Q U),\qquad
PU=0,\qquad \ell(HU)\le a,\quad a=-\log\rho.
\tag{1}
\]

rho∈(0,1)，包括 EOS 的目标路径、sampling/temperature/stop 语义需固定。这里的输入文本决定隐藏特征；它不是权重训练过程的初值。

## 3. 全局保护投影和参数列可加性

定义

\[
K_{HH}=\sum_j H_jQ_j^{-1}H_j^T,\quad
K_{HP}=\sum_j H_jQ_j^{-1}P_j^T,\quad
K_{PP}=\sum_j P_jQ_j^{-1}P_j^T.
\]

即使 P 行冗余，仍有 range(K_PH)⊆range(K_PP)：写 K_PP=Pbar Pbar^T、K_PH=Pbar Hbar^T，其中 Pbar=P Q^(−1/2)，即可由 range(Pbar Pbar^T)=range(Pbar) 得到。

令

\[
\Gamma=Q^{-1}-Q^{-1}P^T K_{PP}^{\dagger}P Q^{-1},
\qquad G=H\Gamma H^T=K_{HH}-K_{HP}K_{PP}^{\dagger}K_{PH}.
\tag{2}
\]

Gamma 对称半正定，P Gamma=0，Gamma Q Gamma=Gamma。它是 Q 度量的全局保持算子，绝不是把每个 P_j 的局部零空间单独拼接。

**简单反例。** 两个标量 owner，H=[1,0]、P=[1,1]、Q=diag(q_1,q_2)。全局保持允许 U_1=w、U_2=−w，任何目标增量 w 都可达，最小能量为 (q_1+q_2)w²/2，G=1/(q_1+q_2)。各 owner 单独要求 P_j U_j=0 却只能得到 U=0，丢掉了全部跨块抵消方向。

## 4. 任意输出可行集上的最小能量代表

对任何 PU=0 的 U，W=HU 的每列属于 range(G)。反过来，若 W 的各列属于 range(G)，则

\[
U_{\min}(W)=\Gamma H^T G^\dagger W
\tag{3}
\]

满足 PU=0、HU=W，并且是这些约束下唯一的最小 Q 能量解，能量为

\[
E_{\min}(W)=\frac12\operatorname{tr}(W^T G^\dagger W).
\tag{4}
\]

**证明。** 取 Q=C C^T，X=C^T U，令 Pi 为 ker(P C^(−T)) 的正交投影，R=H C^(−T) Pi。PU=0 等价于 X∈range(Pi)，且 W=R X、G=R R^T。把 X 正交投影到 range(R^T) 不改变 W，只减小平方范数。该空间内唯一满足 RX=W 的点为 R^T G† W；回拉得 (3)。任意其它点与该点之差在 ker(R)，两者正交，因此能量分解为最小能量加正的余项。式 (4) 随之成立。

此结论不仅针对线性等式。它适用于任意只依赖 W 的输出约束，包括当前凸路径 NLL 条件。因此 (1) 精确等价于

\[
\min_{\text{columns}(W)\subseteq\operatorname{range}(G)}
\frac12\operatorname{tr}(W^T G^\dagger W)
\quad\text{s.t.}\quad\ell(W)\le a.
\tag{5}
\]

这是一条标准代表定理的具体用法，不是从文本端点识别全模型历史权重的定理。

## 5. r*k 变量的联合概率问题与分块回拉

把 G 的全部正特征值写成 G=E Lambda E^T，其中 r=rank(G)、E^T E=I_r、Lambda≻0。置

\[
A=E\Lambda^{1/2},\qquad
F=\Gamma H^T E\Lambda^{-1/2},\qquad
W=AV,\quad U=FV.
\tag{6}
\]

则 PF=0、HF=A、F^T Q F=I_r。问题精确等价于

\[
\min_{V\in\mathbb R^{r\times k}}\frac12\|V\|_F^2
\quad\text{s.t.}\quad \ell(AV)\le a.
\tag{7}
\]

只要可行，闭凸可行集合与强制趋于无穷的严格凸目标给出唯一的 V 和 U。这里的唯一性来自额外选定的 Q、保护集合、可写 head 和最小能量原则；符合目标文本的所有原始权重远非唯一。

用任意 W∈range(G) 形成

\[
\alpha=G^\dagger W=E\Lambda^{-1/2}V,\qquad
\beta=K_{PP}^\dagger K_{PH}\alpha.
\]

每个 owner 只需回拉

\[
U_j=Q_j^{-1}(H_j^T\alpha-P_j^T\beta).
\tag{8}
\]

由 range(K_PH)⊆range(K_PP)，有 sum_j P_j U_j=0。各个 P_j U_j 通常不为零；接口若要求每个 owner 独立返回零保持残差，就实现了错误的更强约束。

### 与已有 path_probability_floor.py 的逐项对应

现有 `prepare_problem` 已执行 Q=C C^T、white_h=H C^(−T)、white_p=P C^(−T)，对 white_p 做全局 SVD 得到零空间 N，再对 white_h N 做目标行空间 SVD 得到右基 R。其 `lift=C^(−T) N R` 与 (6) 的 F 具有相同列空间和 Q 正交性；两者至多相差一个 r×r 正交坐标变换。

现有 `reduced_hidden=H@lift`、`grouped_loss_gradient`、`solve_probability_floor` 已用 r*k 变量联合优化，且保留完整冻结词表的 log-mass。其 Q 并不限于块对角，集中计算已支持一般 SPD。本文提供的是无需集中 d×d 零空间基的参数 owner 实施形式，不能把 (7) 再报成当前概率 solver 的新降维。

对于同一 case_03，T=33、m=16、d=128、k=28、r=33 时，当前概率 solver 本来就是 33×28=924 个变量。旧 margin 的 112×28=3136 是另一实现的比较对象；从 3136 降到 924 的 70.54% 不能冒充相对于现有概率 solver 的改进。算法内部的浮点求和次序会变化，不能由精确算术等价推断 F32 写回字节或所有数值接受条件相同。

### 内层、外层与成本仍然存在

对标量 mu≥0，

\[
f_\mu(V)=\tfrac12\|V\|_F^2+\mu[\ell(AV)-a]
\]

至少 1 强凸，唯一内层极小点。完整 softmax 协方差的谱范数至多 1/2，因此

\[
I\preceq\nabla^2 f_\mu
\preceq [1+\tfrac{\mu}{2}\|A\|_2^2]I.
\tag{9}
\]

这给出内层条件数的一个上界；大 mu 可能使它很差，并不保证 L-BFGS 在固定步数内达到精度。外层仍需寻找符合原始可行性、互补性和 gap 的 mu。严格可行时有限维凸强对偶成立；边界只在无穷参数处可达时，不能用通常的 Slater 结论或有限乘子假定。现有有限 bracket/bisection 失败只能报告预算内未找到合格解。

## 6. 避免两个大 Gram 相减的块 SPD 残差构造

对 Q_j=C_j C_j^T，定义

\[
\bar H_j=H_j C_j^{-T},\qquad
\bar P_j=P_j C_j^{-T},\qquad
B=K_{HP}K_{PP}^\dagger,\qquad
R_j=\bar H_j-B\bar P_j.
\]

由伪逆范围关系，

\[
G=\sum_j R_jR_j^T,\qquad
\sum_j\bar P_jR_j^T=0.
\tag{10}
\]

这正是已有单位度量残差 Gram 的加权形式。它避开 K_HH−K_HP K_PP† K_PH 的直接大数相减，但局部 R_j 本身仍有减法误差。

求出同一个 V 后，广播 T×k 的 C_out=E Lambda^(−1/2)V，各 owner 计算

\[
U_j=C_j^{-T}R_j^T C_{\rm out}.
\tag{11}
\]

不需要形成全局 F；sum_j U_j^T Q_j U_j=V^T V、sum_j H_j U_j=AV、sum_j P_j U_j=0。

数学证明不能替代数值秩资格。Gram 平方奇异值和条件数；直接将旧 P 的 SVD 相对阈值搬到 PP^T 特征值上会改变模型。若使用数值零模式，必须保留白化后的原特征作用 witness、正谱拒绝带、全局范围兼容性及原 H/P/U 回算。非对角 Q_j 的三角求解误差也需记录。原特征 witness 是诊断；普通 F64 谱和残差并非严格区间证明。

## 7. 秩亏、不可行与多个样本共享参数

总有 r≤min(T,d−rank(P))。r=0 时所有允许更新都保持目标 logits，只有父路径已经满足 ell(0)≤a 才可接受零更新。r=T 时每行可独立把自己的 target logit 加大：对任意 a>0 存在有限严格可行点。r<T 时仍可能可行，单看秩不能判定。

令

\[
\ell_{\inf}=\inf_{\mathrm{columns}(W)\subseteq\mathrm{range}(G)}\ell(W).
\]

若 a>ell_inf，按下确界定义存在严格可行的有限 W；若 a<ell_inf，不可行；a=ell_inf 则需要判断下确界是否由有限 W 达到。有限标准 softmax 对单一 token 的概率不能等于 1。既有求解器的乘子上限、迭代上限、数值秩拒绝或 line-search 失败均不证明 a<ell_inf。

一个有用但有限的不可行见证是：若一组行拥有**完全相同**的 H 行和完整父 logits Z 行，却要求不同 target，这些行的概率向量必相同。组内 N 个目标的经验分布 q 给出

\[
\sum_{t\in\mathrm{group}}-\log p_{y_t}
=N H(q)+N D_{\rm KL}(q\|p)\ge N H(q).
\tag{12}
\]

这里 H(q) 是离散熵，不是隐藏矩阵。冻结补集非空且 q 在补集上为零时，有限 logits 的 p 在补集上仍为正，故等号不能由有限参数达到。这个下界本身不证明其它行或共享参数允许逼近该下确界。不能把近似相同的特征、不同 prefix 或只有 argmax 相同的父分布强行归为同一组。

多个独立样本的正确 prefix 可纵向拼接到 H、Z，但始终共享同一个 U。若要求每条路径 s 满足概率 rho_s，应保留向量约束 ell_s(H_s U)≤a_s，并用各自 mu_s≥0。一个总约束 sum_s ell_s≤A 只给整个路径概率乘积的下界，不自动满足每条预定的 rho_s。逐样本求 U_s 后平均不会保留这些约束。

参数列 owner 与样本行 owner 是不同划分。本文的 sum_j H_j Q_j^-1 H_j^T 要求每个 owner 的 T 行和 m 行对齐、持有不同参数列；样本行分片不能直接使用该公式。数据拥有者与参数拥有者均存在时，需要另外定义哪一端生成 H/P、如何对齐和传输，而不是只更换 owner 名称。

## 8. 原空间对偶下界可以分解，不能只验证数值零空间

记 D=∇_W ell(W)、W=HU。对任意 mu≥0 及任意有限 m×k 矩阵 zeta，定义

\[
R_j^{\rm stat}=Q_jU_j+\mu H_j^T D+P_j^T\zeta.
\]

由 ell 的一阶凸下界与 Q 强凸性，

\[
\begin{aligned}
B_{\rm eq}
={}&E(U)+\mu[\ell(W)-a]+\langle\zeta,PU\rangle\\
&-\tfrac12\sum_j\|C_j^{-1}R_j^{\rm stat}\|_F^2
\ \le\ E^\star_{\rm eq}.
\end{aligned}
\tag{13}
\]

该式不依赖任何数值零空间、目标秩或是否精确解出内层。即使检查点 U 不可行，(13) 仍是精确算术下的合法下界。关键是不得漏掉 <zeta,PU>：小 PU 乘上大 zeta 可能不是小数。

把二次项展开，所有涉及 U 的能量和保持项消去，得到更便于分布式检查的恒等式：

\[
B_{\rm eq}
=\mu[\ell(W)-a-\langle D,W\rangle]
-\frac12\sum_j
\|\mu\bar H_j^T D+\bar P_j^T\zeta\|_F^2.
\tag{14}
\]

**独立证明。** 对任意候选 X，ell(HX)≥ell(W)+<D,HX−W>。在整个 X 空间精确最小化

\[
\tfrac12\operatorname{tr}(X^TQX)
+\mu[\ell(W)-a+\langle D,HX-W\rangle]
+\langle\zeta,PX\rangle
\]

即得 (14)；对满足 ell(HX)≤a、PX=0 的 X，此表达式不大于 E(X)。这同时说明不需要把检查点 U 限制在近似零空间中。

对 zeta 的最优选择可用

\[
\zeta_\star=-\mu K_{PP}^{\dagger}K_{PH}D
\]

加上任意 ker(K_PP) 分量表示，代回得到平方项 mu² tr(D^T G D)。但任何近似 zeta 也合法，只影响下界紧度。数值程序若用有消去误差的 G 直接替代原 owner 正平方和，不能仅凭代数恒等式宣称浮点下界仍严格有效。

若实际问题允许 ||PU||_infinity≤epsilon，逐元素同一界，则该容差问题的下界为

\[
B_{\rm tol}=B_{\rm eq}-\epsilon\|\zeta\|_1.
\tag{15}
\]

对于逐元素不同 epsilon_ic，减去 sum_ic epsilon_ic |zeta_ic|。只有候选 U 真正满足所讨论的全部原始约束，E(U) 才是该问题的上界；PU 很小但非零时，不能将 E(U)−B_eq 冒充精确等式问题的可认证 gap。

### 可实现的 owner 检查轮

先从各 owner 的原 H_j U_j 得到同一个 W，再由完整原词表计算 ell(W)、D。下发 D（T×k）与 zeta（m×k）；每端返回式 (14) 的一个非负平方范数。该轮不重新求解模型或每个 token 的权重；它在整个 Q 参数空间验证一个对偶函数下界。

若采用一次上传完整 [H;P] 的 Q Gram，协调器在代数上也能从该 Gram 计算二次项，但可能有浮点相减。若使用现有残差 Gram 协议并且未保留 K_HH，则不能假装已有足够的独立原空间统计。增加一个原 owner 范数轮是一条明确的实现路线。

本轮已恢复的 `original_space_dual.py` 是集中式同类原空间诊断；它并未实现上述分布式轮。所有现有普通 F64 gap 都需保留“浮点诊断”标签。严格机器验证需要定向舍入/区间界和因素分解误差控制，本附节没有交付该闭合。

## 9. 此概率约束对应的终端伴随条件

在 [0,1] 上设置 dU_t=v_t dt、U_0=0，运行代价为 integral tr(v_t^T Q v_t)/2，终端限制为 P U_1=0、ell(HU_1)≤a。对固定 U_1，Cauchy–Schwarz 给出运行能量至少 E(U_1)，常控制 v_t=U_1 达到等号。

在适用 KKT/强对偶的条件下，端点的伴随量为

\[
Y_1=\mu H^T\nabla\ell(HU_1)+P^T\zeta,\qquad
dY_t=0,\qquad Qv_t+Y_t=0.
\tag{16}
\]

消去伴随和保护乘子得

\[
U=-\mu\Gamma H^TD,\qquad W=-\mu G D,\qquad
\mu[\ell(W)-a]=0.
\tag{17}
\]

D 依赖最终概率，mu 也须求解。因此目标文本虽已知，Y_1 并未预先给定；它由当前损失、Q、保持条件与最优乘子共同确定。式 (17) 是非线性凸 KKT 系统，不是把答案当作线性 boundary 后一次倒矩阵就完成的通用权重求解。随机扩散、可变 backbone、所有 Transformer 权重的非线性耦合不包含在此确定性特例内。

## 10. 通信、算力及真正该比较的基线

令 N=T+m。若使用原始合并 Gram，每个 owner 上传 N(N+1)/2 个实数，下发 alpha、beta 共 Nk 个数；若必须回到原 H/P 核验，还需每 owner 上传 Nk+1 个数（HU、PU 和能量）。这是假设协议明确采用上三角编码的逻辑数字量，尚无新物理运行。

现有残差 Gram 使用完整矩阵传输，Q=I 时已注册的计数如下；推广到块 Q 后数字形状可以相同，但白化、Q 身份和计算条件需另行注册。记 z_P=m−rank(P)、z_T=T−r。

| 阶段 | 每 owner 数字条目 |
|---|---:|
| 保持 Gram、HP Gram 与目标特征平方范数上行 | m²+Tm+1 |
| 保持零模式下发及原白化特征 witness 回传 | m z_P+z_P |
| 全局 B 下发 | Tm |
| 残差目标 Gram 与保持交叉统计上行 | T²+mT |
| 目标零模式下发及 witness 回传 | T z_T+z_T |
| 批量 C_out 下发 | Tk |
| 原 H/P 输出变化及能量上行 | (T+m)k+1 |
| 另加式 (14) 独立检查轮，如采用 | (T+m)k+1 |

每项乘 8 字节和实际 owner 数才得到 F64 逻辑载荷。最后一行是本附节提出的额外检查轮，不能计入旧协议的已发生费用。case_03 两 owner 且两个 Gram 均满秩时，前七行核心数值量 83,632 B；假设未来加入最后一行，再加 21,968 B。此表没有把 JSON、元数据、收据、请求、加密封装或重试算作零。

若特征原来集中，还需 8Nd 初始输入字节；若 Q_j 原来不在 owner，还需其身份及 Q 数据（稠密形式为 O(sum_j d_j²)）的分发；原完整父 logits 8TV、最终中央收集 U 的 8dk 均需另列。当前 case_03 的已有形状给出特征 50,176 B、父 logits 13,280,256 B、完整 U 28,672 B。这些是数组元素计数，不是实测网络流量，也不增加模型质量样本数。

### 计算量

- 稠密块 Q_j 的 Cholesky 为 O(d_j³)，对白化 N 行特征的三角求解为 O(d_j² N)；局部 Gram 为 O(d_j N²)。单位或对角 Q 无须承担稠密分解成本。
- owner 回拉包括 O(d_j N k) 矩阵乘及稠密三角求解 O(d_j² k)，原坐标核验另有 O(d_j N k)；这些按 owner 可并行但有全局依赖轮。
- 协调端的保持分解、全局投影、目标谱分解约为 O(m³+Tm²+T²m+T³)，主要存储 O(N²+Tk+rk)。
- 冻结词表 log-mass 首次压缩需要读全部 T×V logits；压缩后每次 loss/gradient 为 O(Trk+Tk)。Hessian 向量积也可按此数量级计算；L-BFGS 的历史向量额外为 O(history*rk) 存储。原始完整词表最终复核还需 O(TV) 读取，不能从统计中略去；式 (14) 的额外 owner 乘法为 O(d_j(T+m)k)。
- 设外层实际调用 I_mu 次、各内层 loss/gradient 共 I_eval 次，就报告这些实数及相应成本。理论维度下降不指定实际迭代数，也没有免除 feature forward、数据准备、回拉、F32 安装及真实评估。

### 何时可能省

d 远大于 T+m、Q 的块因子已本地缓存、owner 起初就持有参数列，并且同一 H/P/Q 被重复用于多个 rho 或同几何的损失时，Gram 可以避开中央 d×d 零空间矩阵和 d 维特征的反复汇集。几何统计可被这些同条件任务复用。其价值是参数表示和通信位置的变化，仍需测算真实墙钟时间。

### 何时不省

T 或 m 大时，N² 通信和 N³ 中央分解会过大；稠密 Q 块很大时其分解可能主导；d=128、T=33 之类小数组通常容易被网络往返和运行器开销淹没。变动 backbone 会使 H/P/Z 失效，不能无限复用旧 Gram。Q=I+kappa R^T R/m 通常跨参数 owner 耦合，不能直接忽略交叉块。

强基线应得到相同 H/P/Z、Q、冻结词表压缩和同样可用的 A/Gram 缓存。当前 L-BFGS 概率 solver 已经用 r*k 坐标；在此基线上更换 Gram 构造不减少优化维度。比较可包括同一目标下的 L-BFGS、解析 Hessian 向量积的 Newton-CG、与有限约束处理相同的直接原坐标解法。普通 CG 只直接求 SPD 线性方程；完整 softmax NLL 非二次，不能把一个线性化 CG 步称为相同问题的精确终解。

实验需同时报告不含共同特征缓存的求解时间，以及包含建立缓存/网络/安装的端到端时间；缓存重用次数须相同。两端物理执行、较小载荷和较少变量都不单独证明比强集中基线更快，也不证明全模型去中心化训练已完成。

## 11. 跨 owner 稠密协方差度量的一条条件扩展

一般稠密 Q 不等于 diag(Q_j)。若参考 R 跨参数 owner 的列，Q=I+kappa R^T R/m_ref 通常有跨 owner 非对角块。把它硬拆成本地 Q_j 会丢失交叉项，求解的是不同的质量约束；当前物理 case_03 用 Q=I，不受这个缺口影响。

不过若可明确写成

\[
Q=D_0+S^T S,\qquad
D_0=\operatorname{diag}(D_1,\ldots,D_n)\succ0,\qquad
S=[S_1,\ldots,S_n]\in\mathbb R^{b\times d},
\]

则标准 Woodbury 恒等式给出另一条实施路线。当前协方差例子可取 D_0=I、S=sqrt(kappa/m_ref) R。

置 A_0=[H;P]。每个 owner 上传 [A_0j;S_j] D_j^-1 [A_0j;S_j]^T 的局部统计并相加。以 K^D 表示这些未受保护的块，令 M=I_b+K_SS^D，则 M 始终 SPD，且

\[
K_{AA}^{Q}
=K_{AA}^{D}-K_{AS}^{D}M^{-1}K_{SA}^{D}.
\tag{18}
\]

由它取出 Q 度量的 HH、HP、PP 块，再应用前文的全局保持消元。若 c=[alpha;−beta]、eta=M^-1 K_SA^D c，则

\[
U_j=D_j^{-1}(A_{0j}^T c-S_j^T\eta).
\tag{19}
\]

这处理了跨 owner 的协方差交叉项。能量必须按

\[
E_Q(U)=\frac12\sum_j\operatorname{tr}(U_j^TD_jU_j)
+\frac12\left\|\sum_jS_jU_j\right\|_F^2
\]

核验，不能错误改成 sum_j ||S_j U_j||²/2。

代价是增广 Gram 具有 (T+m+b)² 规模、中央另解 b×b 系统，并增加回拉信息 eta。b 很小而 d 很大时可能有用；若 b 与 d 同量级，未必值得。式 (18) 仍有浮点消去问题。本节没有改动、注册或执行 covariance_margin/physical_target_gram 源码，不能宣称这个低秩扩展已由当前物理两 owner 实验闭合。

## 12. 提前给定 logit 误差界的稳健概率附节

本节仅为下一版可提前注册的约束提供推导。**当前 rho=.95 协议、现有目标、全部失败记录和接受阈值不变。** 不能根据某个 case 的实际 F32 短缺事后选择 eta 或 buffer，并把重跑结果当作原实验成功。

### 12.1 每 token 的确定性概率界

对正确 prefix t，令理想完整 logits 为 z_t，实际 logits 为 z_t+e_t，target 为 y_t。记

\[
\ell_t=\log\!\left(1+\sum_{v\ne y_t}e^{z_{tv}-z_{t,y_t}}\right).
\]

假设在求解前就确定并证实，对于所有完整词表竞争者，

\[
e_{tv}-e_{t,y_t}\le\eta_t\quad(v\ne y_t).
\tag{20}
\]

eta_t 是“竞争者相对 target 的 logit 误差上界”，不是 logit 数值的百分比。于是逐项取上界得

\[
\widetilde\ell_t
\le b_{\eta_t}(\ell_t)
:=\log\!\left(1+e^{\eta_t}(e^{\ell_t}-1)\right).
\tag{21}
\]

该界可取等号：所有竞争者相对 target 的误差都等于 eta_t 时成立，因此仅知道 (20) 时不能一致改进它。它对实数 eta_t 成立；以下稳健预算取 eta_t≥0。若已知 ||e_t||_infinity≤delta_t，可用 eta_t=2delta_t；若已知逐 logit 区间 e_tv∈[l_tv,u_tv]，可用更紧的逐竞争者界 eta_tv=u_tv−l_t,y。

令 p_t=exp(−ell_t)，则 (21) 也写成

\[
\widetilde\ell_t-\ell_t
\le\log\!\left[p_t+(1-p_t)e^{\eta_t}\right]
\le\eta_t.
\tag{22}
\]

高 target 概率时，精确式常比简单加 eta_t 小很多。总路径概率由同一正确 prefix 路径的条件概率乘积定义，因此

\[
\widetilde L=\sum_t\widetilde\ell_t
\le\sum_t b_{\eta_t}(\ell_t),\qquad
\widetilde{\Pr}(\text{whole target path})\ge
\exp\!\left[-\sum_t b_{\eta_t}(\ell_t)\right].
\tag{23}
\]

这个结论要求完整词表和相同 temperature、normalization、EOS/stop 语义；若 sampler 做 top-k/top-p 截断，需重新写相应概率模型，不能自动沿用完整 softmax 界。

### 12.2 两种可提前注册的 rho 内点设计

**精确稳健约束。** 对固定非负 eta_t，采用

\[
L_{\rm robust}(U)
=\sum_t\log\!\left[
1+\sum_{v\ne y_t}
\exp(z_{tv}(U)-z_{t,y_t}(U)+\eta_t)
\right]\le a.
\tag{24}
\]

每项是仿射 logits 的 log-sum-exp，故对固定 head U 仍凸。它等于在该行把理想 target baseline logit 减 eta_t 后计算 CE；可在另一个明确注册的协议中复用相同联合求解器，不改变词表集合或真实 target。逐竞争者 eta_tv 固定时同样凸。这个标签相关 baseline 是稳健 surrogate，真实结果仍须对未改写的原 Z 与实际模型核验。这里 eta 的证明来源和所覆盖的 U 区域必须先固定。

**只改总理想 NLL 预算的简化设计。** 如果所有 eta_t≤eta，则 b_eta(x) 在 x≥0 上递增且凹：

\[
b_\eta''(x)
=-\frac{e^\eta(e^\eta-1)e^x}
{[1+e^\eta(e^x-1)]^2}\le0.
\]

Jensen 不等式给出

\[
\sum_t b_{\eta_t}(\ell_t)
\le T\,b_\eta\!\left(\frac{\sum_t\ell_t}{T}\right).
\]

因此可事先定义

\[
a_{\rm inner}
=T\log\!\left[1+e^{-\eta}\left(e^{a/T}-1\right)\right],
\qquad
\rho_{\rm inner}=e^{-a_{\rm inner}}\ge\rho.
\tag{25}
\]

只要理想 sum ell_t≤a_inner，就有实际 sum ell_t_tilde≤a。对 eta>0、a>0 有 0<a_inner<a；即使粗界 a−T eta 为负，此预算仍正。式 (25) 在所有 token 都有同一 eta、只知道总理想 NLL 时是紧的总量上界，因为 ell_t 均等可使 Jensen 取等号。它不是要求每 token 恰好等分 NLL，也不改变当前最小能量概率问题的联合权重形式。

若不同 eta_t 差异很大，可以直接使用 (24)；使用 eta=max_t eta_t 的 (25) 更保守。不能为使某个已观察的实际输出过线，倒推 eta 或 a_inner。

### 12.3 F32 写回误差如何获得预先可用的 eta

先固定确切安装语义。以下仅分析某条明确规定的路径

\[
\widehat\theta
=\operatorname{RN}_{32}\!\left(
\operatorname{RN}_{64}(\theta_0+U)\right),
\tag{26}
\]

theta_0 是已存 F32 head 的精确实值，U 是提议 F64 数的精确实值，RN 为 round-to-nearest-ties-to-even。假设不溢出、保留渐进下溢，且这两次运算确实采用所写格式。若安装改为先把 U 转 F32 再相加，或者硬件启用 flush-to-zero，必须另推相应界。

设 u_32=2^-24、u_64=2^-53，最小正 subnormal 的一半分别为 s_32=2^-150、s_64=2^-1075。由每次舍入的相对/绝对统一上界

\[
|\operatorname{RN}_{p}(x)-x|\le u_p|x|+s_p
\]

逐层三角不等式得

\[
|\widehat\theta_{ic}-(\theta_{0,ic}+U_{ic})|
\le\gamma_{\rm inst}|\theta_{0,ic}+U_{ic}|+\tau_{\rm inst},
\tag{27}
\]

其中 gamma_inst=u_32+u_64+u_32*u_64，
tau_inst=(1+u_32)s_64+s_32。这些是数学实数常量；并不是声称可直接把 2^-1075 存入 F64。

若预先规定并严格满足 |U_ic|≤B_ic，就可在求解前固定

\[
r_{ic}=\gamma_{\rm inst}(|\theta_{0,ic}|+B_{ic})+\tau_{\rm inst}.
\tag{28}
\]

如果只规定 E_Q(U)≤E_max，由 Q Cauchy–Schwarz，

\[
|U_{ic}|\le
\sqrt{2E_{\max}(Q^{-1})_{ii}}.
\tag{29}
\]

在精确 PU=0 空间内还能把 (Q^-1)_ii 换成 Gamma_ii；证明是对 C^T U 及 ker(P C^-T) 的投影使用 Cauchy–Schwarz。要采用这个更紧界，就必须有 Gamma_ii 的可靠上界，不能把普通 F64 伪逆数值直接称为严格上界。若只知道解析下界 Q≽q_min I，则统一 B_ic=sqrt(2E_max/q_min) 已足够。所有能量/幅值上界均需在协议中预先规定，并在返回候选上按声明的严格程度核验；超界即拒绝该证明，不能事后扩大预算。

当隐藏行 h_t 固定且精确采用同一实值时，仅由 head 写回引起的 logit 误差满足

\[
\delta^{\rm install}_{tc}
\le\sum_i |h_{ti}|r_{ic}.
\tag{30}
\]

未改动的词表列在这个“仅写回”子模型中安装误差为零。完整词表每个竞争者可使用 eta_tv=delta_tv+delta_t,y；每 token 统一 eta_t 取这些上界的最大值。式 (28)–(30) 是“预定参数/能量区域→安装 logit 误差→(24)/(25) rho 内点”的闭合数学链条。

同理，理想 PU=0 经安装后一般会变为 P E_install；其逐元素误差上界是 sum_i |P_ti| r_ic。若未来协议要求安装后保持，也要提前规定相应保证；本附节不提高当前保护容差。

### 12.4 真实 backbone/BLAS 前向误差仍是未闭合条件

只证明 (30) 不足以给真实模型完整 logits 的 delta。假设当前理想 baseline 为缓存 Z，隐藏为 h，父 head 为 theta_0（bias 若有也需纳入）。真实运行隐藏可写成 h+e_h，实际 head 为 theta_0+U+E_install，输出算术额外误差为 e_read。定义 baseline 一致性误差

\[
b_{tv}=h_t^T\theta_{0,v}-Z_{tv}.
\]

则完整误差严格分解为

\[
\widehat z_{tv}-(Z_{tv}+h_t^TU_v)
=b_{tv}+h_t^TE_{{\rm install},v}
+e_{h,t}^T(\theta_{0,v}+U_v+E_{{\rm install},v})
+e_{{\rm read},tv}.
\tag{31}
\]

若预先有 |b_tv|≤beta_tv、|e_hi|≤omega_ti、|e_read_tv|≤xi_tv，则

\[
\delta_{tv}\le
\beta_{tv}+\sum_i|h_{ti}|r_{iv}
+\sum_i\omega_{ti}(|\theta_{0,iv}|+B_{iv}+r_{iv})
+\xi_{tv}.
\tag{32}
\]

冻结列可取 B_iv=r_iv=0，但其 baseline/backbone/readout 项不能无证据置零。固定 backbone 不自动保证不同 kernel、batch、cache 或 forward 路径产生的浮点隐藏完全相同。

只有已知实际点积执行格式、舍入、归约/乘加语义和下溢条件时，才可使用对应的解析点积误差界。仅看到输出 dtype=F32，不足以把全部 BLAS 计算当成某个已指定的顺序 IEEE 点积。NVIDIA 官方数值文档说明运算结合次序、FMA 与编译选项会影响结果；Fasi 等对 V100/T4/A100 的一手研究具体研究了张量核的中间精度、舍入与 subnormal 行为。[NVIDIA, Floating Point and IEEE 754](https://docs.nvidia.com/cuda/archive/13.2.1/floating-point/index.html)；[Fasi et al., PeerJ Computer Science 7:e330, 2021](https://doi.org/10.7717/peerj-cs.330)。

本轮没有为当前实际 backbone 和 BLAS 建立 beta/omega/xi 的严格界。因此不能声称 (32) 已对实际模型得到可用数值 eta，不能声称稳健实际概率保证已闭合。普通 F64 的 ell、能量、exp/log、Gram 和 gap 评估也不是定向区间上界。下一版若要“数学保证实际 rho”而不是“实测过线”，需把这些计算及最终 (24)/(25) 的舍入界纳入验证；否则仍应将真实读取的路径概率作为实验结果，保留失败而不更改当前 .95 门槛。

## 13. 固定源码证据与交付范围

下列前三篇及协方差文档在同一已读 commit `b12e9b095e5771634c8f8bd7c1760d0710b72b40`。相对目录均为 `research/pft_boundary_solver_20261214/continuation_20261220/`。

| 来源路径 | 已核 Git blob |
|---|---|
| probability_boundary/PROBABILITY_BOUNDARY_THEORY_ZH.md | 1e48de99a9b27d80697c7d77185c77ecd366d015 |
| target_gram_margin/THEORY_ZH.md | 9c7833f2d221c22390ec1ada9983d70b84b8791e |
| physical_target_gram/README_ZH.md | 80f3ca8af8c05bbda1172a48d1b48056f3a9cc97 |
| covariance_margin/THEORY_ZH.md | f002e64f131b427f63a77371d62b71cc6ecb2471 |
| 本轮逐字恢复 path_probability_floor/path_probability_floor.py | aaa9f2a234b069dbc50c4ac6a8f26c7e28caec8d |
| 本轮逐字恢复 path_probability_floor/original_space_dual.py | aad8c6f56b4682ab70071dabdb58e7e7ec29d520 |

最后两份的原始 SHA256 分别是 `22c3bd99789fe503bb687e6a42cecd43c1cb499cef6b2be5d0867bd527ceca57` 与 `5b7bd9b2ad8637c7c4f11c5467a10567c6270efba2c7f7080f7661e54cc930da`，已在恢复时独立核对一致。它们原先是旧工作目录未提交文件，不能声称已存在于上列 b12 commit。本文只审查和推导，没有新模型执行、没有改旧协议或 ref，也没有恢复缺失的旧完整结果 JSON。

需继续闭合的工程内容是：块 Q 的协议和实现、低秩跨 owner 协方差的实际运输与全局解、原空间分布式对偶检查、同缓存强基线的端到端成本，以及拥有预先误差证明的实际 F32 概率保证。现有 Q=I margin 物理执行和当前全路径概率数组求解各自保留其真实范围，不能用本附节替代这些证据。

