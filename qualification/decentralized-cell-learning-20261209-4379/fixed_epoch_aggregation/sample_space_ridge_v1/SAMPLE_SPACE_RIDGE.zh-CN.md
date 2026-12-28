# 高维、少量固定记录的样本空间求解与连续目标误差界

## 1. 在何处值得考虑

若一个 Cell 只获准使用少量固定记录，特征却很宽，为完整特征构造并分解 \(d\times d\) 矩阵可能浪费内存。对下面的有限 SUM 二次目标，可以改在 \(n\times n\) 的样本矩阵上求解，并得到同一组最优斜率和截距。这里 \(n\) 是保留行数，\(d\) 是实际可调特征数，\(k\) 是输出数。若约束只允许 31 个 feature 坐标和一个 bias，不能拿完整 3,072 维替换实际 \(d=31\) 来夸大节省。\(n\gg d\) 时通常应优先考虑原特征空间的充分统计，尤其当来源不能共享原行时。

本节是已知线性代数恒等式在该合同下的推导和原件复核。它不改变原 backend、目标、validator、数值 profile 或任何部署权限。本文中的“精确”仅指把已保存的有限输入解释为实数或有理数后的有限问题；浮点提案、量化后系数、原生截断分数与任务效用是四个不同的判定对象。

## 2. 无开方的加权样本空间公式

取非空固定行集，\(X\in\mathbb R^{n\times d}\)、\(Y\in\mathbb R^{n\times k}\)，每行的权重 \(w_i>0\)，\(W=\operatorname{diag}(w_i)\)、\(m=\mathbf 1^\top W\mathbf 1\)。用行向量表示截距 \(b\)。目标为

\[
J(B,b)=\left\|W^{1/2}(XB+\mathbf1b-Y)\right\|_F^2+\lambda\|B\|_F^2,\qquad \lambda>0.
\]

它是 SUM，而非 MEAN；不惩罚 bias。已保存的 HCSN producer 实际权重均为 1；下述非均匀权重是数学扩展。记

\[
\mu=\mathbf1^\top WX/m,\quad \nu=\mathbf1^\top WY/m,\quad
U=X-\mathbf1\mu,\quad V=Y-\mathbf1\nu.
\]

按加权均值展开，并利用 \(\mathbf1^\top WU=\mathbf1^\top WV=0\)，得

\[
J(B,b)=\|W^{1/2}(UB-V)\|_F^2+\lambda\|B\|_F^2+m\|b+\mu B-\nu\|_2^2.
\]

对任意斜率，最优截距是 \(b(B)=\nu-\mu B\)。令 \(C=U^\top WU+\lambda I_d\)，则最优斜率满足 \(CB_*=U^\top WV\)。\(C\) 正定，无须 \(X\) 满列秩。改用

\[
K=UU^\top+\lambda W^{-1},\qquad K\alpha_*=V,
\quad B_*=U^\top\alpha_*,\qquad b_*=\nu-\mu B_*.
\]

\(K\) 也是正定的：对非零 \(v\)，\(v^\top Kv=\|U^\top v\|^2+\lambda\sum_i v_i^2/w_i>0\)。由 \(CU^\top=U^\top WK\) 直接验证斜率方程。再左乘 \(\mathbf1^\top W\) 得 \(\mathbf1^\top\alpha_*=0\)，故最优时 \(B_*=X^\top\alpha_*\)。**近似解未必满足这个零和条件**；后文一律用 \(U^\top\widehat\alpha\) 还原斜率。

代入 \(UB_*-V=-\lambda W^{-1}\alpha_*\)，最优值还有不必构造特征 Gram 的验算式

\[
J_*=\lambda\operatorname{tr}(V^\top\alpha_*).
\]

因为 \(\lambda\operatorname{tr}(\alpha_*^\top K\alpha_*)=\lambda\|U^\top\alpha_*\|_F^2+\lambda^2\operatorname{tr}(\alpha_*^\top W^{-1}\alpha_*)\)。构造 \(K\)、解方程、还原系数和此最优值公式均不需计算权重平方根；这对二进有理数独立审阅很方便。仅写公式时用到的平方根不要求在有理数程序中计算。

若全部特征相同，则 \(U=0\)，任意标签的最优解都是 \(B_*=0,b_*=\nu\)。单记录正例只验证连接及常数解，不能据此声称已学会依据不同上下文选择不同动作。若保留集为空，\(m=0\)，无惩罚截距不唯一，必须显式进入无数据状态。

## 3. 不重新解方程的近似解误差界

设样本空间提案为 \(\widehat\alpha\)，定义

\[
F=K\widehat\alpha-V,\quad \widehat B=U^\top\widehat\alpha,
\quad \Delta b=\widehat b+\mu\widehat B-\nu,
\quad T=\sum_iw_i\|u_i\|_2^2.
\]

\(\Delta b\) 是相对**当前斜率的最佳截距**之差，不是相对 \(b_*\) 直接相减。令 \(M=W^{1/2}U\)、\(L=MM^\top+\lambda I_n\)、\(D=W^{1/2}F\)。因 \(K=W^{-1/2}LW^{-1/2}\)，有

\[
\widehat B-B_*=M^\top L^{-1}D.
\]

对中心化目标使用平方完成，超额为

\[
J(\widehat B,\widehat b)-J_*
=\operatorname{tr}\!\left[D^\top L^{-1}M(M^\top M+\lambda I)M^\top L^{-1}D\right]+m\|\Delta b\|_2^2.
\]

\(M(M^\top M+\lambda I)M^\top=MM^\top L\)，故括号中核为 \(L^{-1}MM^\top\)，在左奇异方向上的特征值恰为 \(s_i^2/(s_i^2+\lambda)\)。由于 \(s_i^2\le\|M\|_F^2=T\)，得到可直接用有限行和残差计算的界

\[
\boxed{0\le J(\widehat B,\widehat b)-J_*
\le \frac{T}{T+\lambda}\sum_i w_i\|F_i\|_2^2 + m\|\Delta b\|_2^2.}
\]

另一个有效上界是 \(\|U^\top WF\|_F^2/\lambda+m\|\Delta b\|^2\)，因为中心化连续正规残差为 \(U^\top WF\)，而 \(C\succeq\lambda I\)。两者可取较小值。第一式的前因子不是纯粹的宽松常数：当 \(M\) 秩一，且误差沿其唯一非零左奇异方向时可取等，后面的非均匀手算控制给出一个实例。

给定任意查询 \(x\)，记 \(v=x-\mu\)，由加权 Cauchy–Schwarz 可得

\[
\|x(\widehat B-B_*)+\widehat b-b_*\|_2^2
\le (J(\widehat B,\widehat b)-J_*)\left(1/m+\|v\|_2^2/\lambda\right).
\]

若 \(\Delta b=0\)，右边可去掉 \(1/m\) 项。固定轴对齐 box 上用 \(\sum_j\max\{(l_j-\mu_j)^2,(h_j-\mu_j)^2\}\) 上界 \(\|v\|^2\)。这是连续输出空间界，未包含实际设备算术或离散决策规则。

## 4. 加入和撤销不能直接截取中心化矩阵

若成员集合改变，原 \(\mu,\nu\) 通常随之变化，直接删除中心化 \(K\) 的行列并沿用旧中心值会改变目标。一个适用于真正固定行的办法是保留**未中心化**矩阵 \(L_0=XX^\top+\lambda W^{-1}\)，并使用

\[
L_0 a+\mathbf1 b=Y,\qquad \mathbf1^\top a=0,\qquad B=X^\top a.
\]

由方程得到 \(a=W(Y-XB-\mathbf1b)/\lambda\)，代回即为原带无惩罚截距的两个正规方程。设 \(q=L_0^{-1}\mathbf1\)，\(P=L_0^{-1}Y\)，则

\[
b=\frac{\mathbf1^\top P}{\mathbf1^\top q},\qquad a=P-qb,
\]

分母由正定性严格为正。也可在重建时直接重算新 \(\mu,\nu,U,V\)。以上不是要求生产显式求逆；可用数值因子求解对应右端项。

保留行的特征、权重和正则项真正不变时，未中心化 \(L_0\) 的保留部分才是原矩阵的主子矩阵。设按保留/撤销顺序排列的旧逆为 \(\begin{psmallmatrix}E&F_0\\ F_0^\top&H\end{psmallmatrix}\)，则保留矩阵的逆是 \(E-F_0H^{-1}F_0^\top\)，不是 \(E\)。加入一组新行时，拼接矩阵 \(\begin{psmallmatrix}L_0&R\\R^\top&S\end{psmallmatrix}\)，可用正定 Schur 补 \(S-R^\top L_0^{-1}R\) 解新块。每次仍须据新成员重求截距、更新全部目标列，并对实际保留行检查残差。这里给出代数条件，没有对真实 producer 做增删部署或计时。

撤销原始输入若同时影响后续 state、feature、encoder 或其他 Cell，必须先完成依赖闭包与合法重放。跨 owner 权限、重复请求和原子采用不是矩阵性质，见 [撤销与状态依赖](../RETRACTION_AND_STATE_DEPENDENCE.zh-CN.md) 及 [实际 owner 边界](../owner_boundary_review_v1/OWNER_INTERFACE_MAP.zh-CN.md)。

## 5. 量化、截断和分类必须单列

以上 \(F\) 界直接适用于按 \(\widehat B=U^\top\widehat\alpha\) 还原的连续参数。将其再量化到 Q24 后，通常已不在这个表示中，不能把未量化的 \(F\) 界搬给实际参数。对最终系数 \((B_q,b_q)\)，可从保存的完整行直接重算连续正规残差或连续目标。若只有四舍六入五成双的量化误差界，且每项在合法范围内、没有饱和或额外浮点误差，令 \(Q=2^{24}\)、\(E_B=B_q-\widehat B\)、\(E_b=b_q-\widehat b\)，则每输出的量化前后连续分数差至多 \((1+\|x\|_1)/(2Q)\)。这里的 \(x\) 是实际 Q24 输入除以 \(Q\) 得到的实数向量。

原生 CellHead 还以有界整数累加，最终对每一分数向零截断。若所有原生乘加与范围检查成功，截断分数除以 \(Q\) 与该量化参数的连续分数之差严格小于 \(1/Q\)。故从未量化连续分数到单次原生读出，每输出最多再加上述两项；比较两个动作时要计入两边的误差，只有原 margin 严格足够时，才能推出排序不变。已采用量化、真实 score 范围和 abstain/child 规则仍须原生核验；本次样本空间程序没有执行 Q24 读出，也没有把 FP64 HCSN feature 误作 Q24 encoder 输出。

## 6. 实际成本与分布式边界

直接保存稠密行、系数和样本核，标量存储约为 \(O(nd+nk+n^2+dk)\)，还要计入候选与原件版本。构造核的经典算术量 \(O(n^2d)\)，稠密分解及多右端求解 \(O(n^3+n^2k)\)，显式还原 \(B\) 需 \(O(ndk)\)。若逐行计算残差且不保存额外大矩阵，仍需读取原行。精确有理数的分子分母可能增长，这些运算次数不是位复杂度或墙钟时间。普通特征空间则可流式累积 \(d^2+dk\) 级统计并舍弃数值行，但撤销、provenance 和复核需求可能另需保留行。

在多 owner 情形，样本核包含不同节点之间的交叉内积。只给每个节点自己的样本 Gram，不能重建这些交叉项；共享原行或内积也有额外通信与权限成本。若当前合同仅允许传加性充分统计，不能自称具备该样本空间方案的输入。本文没有把矩阵规模优势解释为端到端训练加速、隐私保证、在线收敛或模型净效用。

## 7. 冻结核验范围

预先声明两个解析控制，以及 `ordered_rankone_analysis/` 中两套各四行、七 feature、一输出的真实保存 FP64 参考域。每个数据域只做一次独立样本矩阵有理数分解与多右端回代，不调用既有特征空间程序；按每个参考域原有的四候选全集对照最优系数、最优值、直接目标与超额目标。原参数等价门仍为 FAILED。没有新模型调用、重新生成 feature、用户轨迹或任务样本。
