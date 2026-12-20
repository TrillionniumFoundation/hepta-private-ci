# Merton 型配置结构：独立静态审阅

## 1. 审阅对象与结论

已全文只读审阅 ROOT 的 ndu_allocation_merton_structure_v1/THEORY_ZH.md：

- 8779 B。
- SHA256：5f56810396682eeeaa0fdfc5636c9777e0a7f6c6579e932d2f4d56767c2e25cb。
- 正常 immutable Git blob：0f36fe87f33368619266c7379ee579bb172ce78b。
- 本地全文/身份读取：3e5684、b6043d，exit 0；正常 create/full-fetch 逐字相等。
- 审阅模式：代数、维度、符号和适用条件；没有模型、求解器、科学测试、H、AST/import/compile 或 ref mutation。

结论：稿件 (1)–(6) 的主要公式在其固定 continuation、固定 profile、Itô 扩散和局部二次结构假设下正确。尤其分类概率 CE 的 Hessian、M 中的系数 2、sigma0 交叉项的系数和 KKT 的正负号都成立。没有据此发现一个需要推翻核心结构的数学反例。

一处应明确的用语是第 2.1 节的“最大值 max_i v_i”：这是 CE 的最大值。NDU 节点的最大值为 F^{-1}(max_i v_i)，二者最大点相同，数值一般不同。建议以第 8 节所列短补充固定此区别，同时明确“可行方向”是整个可行集合的差空间。

以下给出独立推导和边界。原稿未修改；这份审阅不能当作已训练成功或已求得共享参数全局最优的回执。

## 2. 分类概率与同时组合确为不同问题

固定实数 v_i、alpha≥0、p∈单纯形，写

\[
C(p)=p^\top v-\alpha p^\top(v\odot v)+\alpha(p^\top v)^2.
\]

其 ambient Hessian 为 2 alpha vv^T。限制到单纯形切空间
T={d:1^T d=0} 后仍为非负二次型
2 alpha (v^T d)^2。这里不是负协方差 Hessian。

因为 variance≥0，C(p)≤p^T v≤max_i v_i；在最大 v_i 的纯动作处取等。固定且严格递增的同一个 F^{-1} 保留 argmax，但

\[
\max_p C(p)=\max_i v_i,\qquad
\max_p F^{-1}(C(p))=F^{-1}(\max_i v_i).
\]

除非 F 在该点恰等于恒等映射，两者分数不相等。在非空紧多面体 P 上，连续凸 C 的一个最大点可取顶点：任意 p 的顶点凸组合及凸性给 C(p)≤某个顶点值。这只是在固定 v、固定 F、直接 p 控制下的存在结论。

它不推出以下命题：C 关于 softmax logits 或共同 theta 凸；原递归图中依赖内层 policy 的 v_i 固定；所有节点各自最优顶点能由同一 theta 实现；有下界概率/非线性质量可行集时仍可纯选动作。原稿已提醒共享可实现性，此边界应继续保留。

同时聚合则先固定一个共同条件 law 的随机向量 R。令其 mu、Sigma 在本次 pi 优化时不随 pi 改变：

\[
C_{\rm agg}(\pi)=\pi^\top\mu-\alpha\pi^\top\Sigma\pi,\qquad
\nabla_\pi^2 C_{\rm agg}=-2\alpha\Sigma\preceq0.
\]

若增加 allocation 本身改变 R 的 law，则 mu(pi)、Sigma(pi) 也变化，不能再无条件沿用这个 Hessian。原稿“同一条件分布”的文字应理解为这个固定-law 前提。它与第 4 节显式写出受控动力学的情形不矛盾。

随机时间分片的 relaxed generator 与同时叠加同一 Brownian 噪声幅度的协方差不同。这个区分成立；实际测到各模态单独 covariance 还不能识别它们在共同噪声下的交叉协方差。

## 3. HJB 风险项和 Taylor 极限

在 Itô 约定下，A=σσ^T，给定足够光滑 V，有

\[
E[V(t+h,s_{t+h})]
=V+h[\partial_tV+b\cdot\nabla V+\tfrac12\operatorname{tr}(AD^2V)]+o(h),
\]
\[
\operatorname{Var}(V(t+h,s_{t+h}))
=h\,\nabla V^\top A\nabla V+o(h).
\]

代入 F_h(V)=V+h(beta V+eta V³)，消去 V 再除 h，得到稿件 (3)，risk 系数确为 -alpha，因而写成 trace 二次型时 M=D²V-2 alpha vv^T。没有少一个 2，也没有多一个 h。

将控制最优与 h→0 的极限交换需要相应 remainder 对可选控制一致，即局部
sup_a |remainder_a(h)|/h→0；只有“每个固定控制单独成立”的点态展开不够。稿件的局部一致性前提应按这个统一含义使用。共同有界值域、alpha 的单调范围和实际 rate RHS 仍须独立成立。

此处 W 应是标准 Brownian 向量，或噪声相关结构已吸收入 sigma。若坚持使用 covariance 为 Omega dt 的未白化驱动，A 应为 sigma Omega sigma^T，对应第 4 节的 trace 项也要带 Omega。不能一边按相关坐标估计 S_i，一边把 Omega 默认为单位阵。

完成掩码、动作模式等离散状态不能直接做连续 Hessian；应把它们作为 mode 索引，在每个 mode 的连续状态上求梯度与 Hessian，跨 mode 的行为另由 jump/边界核表达。这是把草稿用于真实混合状态时需要明确的域。

稀有 reset、随机 terminal mark 或 STOP 不自动消失。一般跳跃还会贡献
lambda E[Delta-alpha Delta²]，其中 Delta 是完整的后继值增量；若它依赖 pi，控制问题未必仍为二次式。稿件 (4) 的局部 QP 适用于所声明的纯扩散结构，不能顺便覆盖任意非局部重置或停止障碍。

这一推导只证明平滑测试函数下的一致性。稳定性、比较原理、适当边界、viscosity 唯一性、网格/策略近似收敛与神经参数全局优化均未由此推出。原稿已经保留这一限定，应继续保留。

## 4. 独立展开 d 与 G

令状态连续维度为 n，控制维度为 m，共同噪声维度为 k：
v∈R^n，M∈R^{n×n} 对称，sigma0 与 S_i∈R^{n×k}，
B∈R^{n×m}，C∈R^{m×m} 对称。

对 sigma(pi)=sigma0+Σ_i pi_i S_i，

\[
\tfrac12\operatorname{tr}(\sigma(\pi)^\top M\sigma(\pi))
=\tfrac12\operatorname{tr}(\sigma_0^\top M\sigma_0)
+\sum_i\pi_i\operatorname{tr}(\sigma_0^\top MS_i)
+\tfrac12\sum_{ij}\pi_i\pi_jK_{ij},
\]

\[
K_{ij}=\operatorname{tr}(S_i^\top MS_j)=K_{ji}.
\]

结合 r(pi)=r0+r1^T pi-(1/2)pi^T C pi 与 b(pi)=b0+B pi，控制部分恰为

\[
f(\pi)=d^\top\pi-\tfrac12\pi^\top G\pi,\quad
d_i=(r_1)_i+B_i^\top v+\operatorname{tr}(\sigma_0^\top MS_i),\quad
G=C-K.
\]

常数 beta V、eta V³、r0、b0 和 sigma0 的纯二次项不影响这个固定点的局部 argmax。若 beta、eta、dt 或 profile 也由 pi 控制，它们不能作为常数删掉；本稿并未声称涵盖那种扩展。

一个容易检查的充分条件是 C 半正定、M 半负定。对任意 z，

\[
z^\top Kz=\operatorname{tr}(S(z)^\top MS(z))\le0,\qquad
S(z)=\sum_i z_iS_i,
\]

故 G=C-K 半正定。V 对连续状态凹且 alpha≥0 会给 M半负定，但不能预设神经生成任务的 V 必然凹。这个条件只是足够条件；真正需检查的是实际可行差空间上的 G。

## 5. KKT 符号与全局充分性

设非空凸可行多面体 P。为了保证 f 在整个 P 上凹，需要

\[
d^\top Gd\ge0
\quad\text{对所有 } d\in\operatorname{lin}(P-P).
\]

对完整单纯形，这个空间是 1 的正交补。仅在某个边界候选点的可行切锥里检查符号，不能自动代替整个差空间的凹性。原稿“可行方向”建议写成这个精确定义。

在单纯形上稿件 KKT

\[
d-G\pi-\nu\mathbf1+\xi=0,\quad
\xi\ge0,\quad\pi\ge0,\quad
\xi_i\pi_i=0,\quad \mathbf1^\top\pi=1
\]

的符号正确。零 allocation 动作满足 marginal gradient≤nu，正 allocation 动作满足等号。

在上述凹性下，它们足以证明全局最优。对任意可行 pi'，令 delta=pi'-pi*：

\[
f(\pi')-f(\pi^*)
=(d-G\pi^*)^\top\delta-\tfrac12\delta^\top G\delta
=-\xi^\top\pi'-\tfrac12\delta^\top G\delta\le0.
\]

这里用到了 complementarity 和总质量约束。对线性多面体，最优点的法锥表示也给这些必要条件；不需要把一个数值 solver 的 success 字段当作证明。

若再有 A pi≤b，stationarity 为

\[
d-G\pi-\nu\mathbf1+\xi-A^\top\lambda=0,\quad
\lambda\ge0,\quad\lambda_j(A\pi-b)_j=0.
\]

符号和 lower-quality 形式的约束应随各自方向分别确定。实际非线性 hard quality 不能仅通过这一线性局部式获得闭合；最终仍需原实际质量门。

## 6. 内点逆公式及其更一般边界

稿件假设 G 全空间正定且解内点时，G^-1 存在，1^T G^-1 1>0；解 stationarity 和等式约束得到

\[
\pi^*=G^{-1}(d-\nu\mathbf1),\qquad
\nu=\frac{\mathbf1^\top G^{-1}d-1}
{\mathbf1^\top G^{-1}\mathbf1}.
\]

公式正确。所得向量仍须实际满足 pi_i>0；否则需解正确活动集合并验证所有未激活动作的 gradient≤nu，不能简单把负坐标截为零而仍声称解了同一 QP。

如果 G 只在单纯形切空间正定，可能仍有唯一内点最优解，但 G 在全空间可以奇异，此时 (6) 不适用。可以解 bordered system

\[
\begin{bmatrix}G&\mathbf1\\\mathbf1^\top&0\end{bmatrix}
\begin{bmatrix}\pi\\\nu\end{bmatrix}
=
\begin{bmatrix}d\\1\end{bmatrix}.
\]

其可逆性由切空间正定性证明：齐次解有 1^T delta=0，左乘 delta 得 delta^T G delta=0，故 delta=0，再得 multiplier=0。这是对适用范围的补充，不是稿件全空间 PD 版本的错误。

反之，G 在可行差空间非半正定时，公式给出的驻点可为最小点或鞍点。必须保留稿件的“不能凭 inverse 得到最大值”警告。

## 7. Merton 原文和当前 shared-theta 之间的边界

本次正常读取了原始发表记录及原论文扫描：

1. Robert C. Merton, 1971, “Optimum consumption and portfolio rules in a continuous-time model”, Journal of Economic Theory 3(4), 373–413。
   https://doi.org/10.1016/0022-0531(71)90038-X
2. 原论文扫描：
   https://www.sfu.ca/~kkasa/Merton_71.pdf

其资产动力学、财富预算和效用条件是明确建模前提；原文还允许借贷/做空。这里的非负 simplex 是 Hepta allocation 的新可行集合，不应误称为论文原约束的逐字复制。以上只用于核查文献定位，(1)–(6) 对当前 NDU 的代数推导由本文独立核算，不借论文标题替它们作证明。

共同 theta 限制各个状态的控制不能独立任取。一般点态 HJB 的 sup 对应可依状态独立拼接的控制类。只有先证明每个实际 theta 的反馈及状态转移均嵌入同一个受控 kernel 和动作集合，任意反馈的 sup 才构成对原参数类的控制放宽。encoder、flow 或 decoder 的参数改变也可能改变 kernel 本身；未证明这个嵌入时，连上界关系都不能自动宣称，更不能称为原参数类的可实现 optimum。质量承诺若跨 context、跨时刻耦合，也需要充分的增广状态/承诺分配规则才能使用相应动态规划。

因此局部 QP 可以是明确假设下的 control primitive、proposal 或外松弛基准；它不是同一 theta 下所有模态和质量门的自动求解器。把 QP 输出投影/蒸馏进共享网络后仍要验证真实目标、概率实现、codec、公用分组、质量和资源。只测某个单状态 QP 的 residual 不足以声称端到端 Merton portfolio 已实现。

共同噪声也必须真正识别。分别估计每个控制的 A_i 不确定不同 S_i 的相对噪声方向，因而不确定 cross term。需要共同随机性下的联合数据或直接检验 allocation→A(pi) 的二次结构，再在独立数据上验收局部模型误差。本文没有启动任何这类新实验。

## 8. 建议给 ROOT 的最小追加澄清

不改已冻结稿件，可追加以下四条：

1. 第 2.1 节的 max_i v_i 指 CE 最大值；相同 argmax 的 NDU 最大值是 F^-1(max_i v_i)。
2. 凹 QP 条件是 G 在 lin(P-P) 上半正定；内点 inverse 公式额外要求 G 可逆并且所得控制实际在内部。若只有切空间正定，使用 bordered KKT system。
3. mu、Sigma 的 mean-variance 组合公式在固定共同 law 下成立；实际 allocation 改变 law 时须回到所给受控动力学，不能继续把它们当常数。
4. (3) 是 Itô 扩散下、控制一致 remainder 的局部一致性结果；离散 mode、jump、共享 theta 以及全局质量承诺仍须保留各自的核与可实现性条件。

这些追加能消除主要误读，不需要更改 (1)–(6) 的核心公式，也不改变任何冻结科学任务、历史分数或验收门。
