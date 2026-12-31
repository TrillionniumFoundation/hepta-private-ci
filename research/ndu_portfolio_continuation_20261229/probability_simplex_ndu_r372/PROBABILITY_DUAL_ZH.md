# NDU 风险的概率对偶与全空间单调扩展

状态：原创推导修订 v2；完整独立复核已指出并补齐 §6 的配置前件，强凸训练下界另见独立补充。本文给出数学证明与可实现公式；没有模型训练、原生执行或外部算力运行记录。原 NDU 在本页明确给出的区域内保持逐值一致；区域外的扩展是新的目标，不能称为原公式的无条件等价重写。

## 1. 有限条件情景与原单步量

固定一个状态、动作和冻结参数。情景概率 \(p_i>0\)，\(i=1,\dots,n\)，\(\sum_i p_i=1\)。零质量情景可先删除。概率可以依状态、动作和冻结模型，但在本次 continuation-value 比较中固定；不能把依赖当前待比较价值的概率偷偷当作固定概率。

令
\[
 \mu=\sum_i p_iY_i,\qquad v=\sum_i p_i(Y_i-\mu)^2,\qquad \Delta>0,\ \beta\ge0,
\]
\[
 F_\Delta(Y)=\mu-\beta\Delta\left(\sqrt{1+v/\Delta}-1\right).
\]
运行奖励及偏好隐式逆 \(h_\Delta^{-1}\) 在此量之外加入。记加权内积 \(\langle a,b\rangle_p=\sum_i p_i a_i b_i\)、范数 \(\|a\|_p^2=\langle a,a\rangle_p\) 和零均值子空间 \(H_0=\{w:\langle w,1\rangle_p=0\}\)。

当 \(\beta=0\)，全部结论退化为名义期望；后续含 \(1/\beta\) 的公式仅用于 \(\beta>0\)。\(n=1\) 时 \(v=0\)、\(F_\Delta=Y_1\)，没有概率单调性步长限制。

## 2. 精确凸对偶

**命题 1。** 若 \(\beta>0\)，则
\[
 F_\Delta(Y)=\min_{\substack{w\in H_0\\\|w\|_p\le\beta\sqrt{\Delta}}}
 \left\{\langle 1-w,Y\rangle_p+
 \beta\Delta\left(1-\sqrt{1-\frac{\|w\|_p^2}{\beta^2\Delta}}\right)\right\}. \tag{1}
\]
唯一极小者为
\[
 w_i^*=\frac{\beta(Y_i-\mu)}{\sqrt{1+v/\Delta}}. \tag{2}
\]
它严格处于范数球内部；常值 \(Y\) 时 \(w^*=0\)。

**证明。** 令 \(X=Y-\mu1\)。对固定 \(r=\|w\|_p\)，Cauchy–Schwarz 给
\(-\langle w,X\rangle_p\ge-r\sqrt v\)，当 \(v>0\) 时唯一取等方向为 \(w=rX/\sqrt v\)。因此只需最小化
\[
 \mu-r\sqrt v+\beta\Delta\left(1-\sqrt{1-r^2/(\beta^2\Delta)}\right),
 \quad 0\le r\le\beta\sqrt\Delta .
\]
其内部导数为
\[
 -\sqrt v+\frac{r}{\beta\sqrt{1-r^2/(\beta^2\Delta)}}.
\]
该导数严格递增，在右端趋于正无穷，零点为
\(r_*=\beta\sqrt v/\sqrt{1+v/\Delta}<\beta\sqrt\Delta\)。
代回即得到 (1) 与 (2)。若 \(v=0\)，非负惩罚仅在 \(r=0\) 取零。证毕。

令 \(q_i=p_i(1-w_i)\)，则 \(\sum_iq_i=1\) 且
\[
 \|w\|_p^2=\sum_i\frac{(q_i-p_i)^2}{p_i}=:D_{\chi^2}(q\|p).
\]
但 (1) 的 \(q\) 在一般参数下允许负分量，因此一般不能将 (1) 直接称为最不利概率分布。

## 3. 原公式全空间单调性的精确判据

**命题 2。** 对固定至少两个正质量情景、\(\beta>0\)，下列三条件等价：

1. \(F_\Delta\) 对所有有限 \(Y\in\mathbb R^n\) 逐坐标单调不减。
2. (1) 的整个零均值范数球映射成非负概率。
3. 对每个 \(i\)，
\[
 \beta^2\Delta\frac{1-p_i}{p_i}\le1,
 \quad\text{即}\quad
 \Delta\le\frac{p_{\min}}{\beta^2(1-p_{\min})}. \tag{3}
\]

**概率几何。** 对零均值 \(w\)，
\[
 p_iw_i=-\sum_{j\ne i}p_jw_j
 \ \Longrightarrow\
 \|w\|_p^2\ge\frac{p_i}{1-p_i}w_i^2.
\]
故球内 \(w_i\le\beta\sqrt{\Delta(1-p_i)/p_i}\)。这个上界可取到：其余分量统一取
\(w_j=-p_iw_i/(1-p_i)\)。所以全球均有 \(w_i\le1\) 当且仅当 (3)。

**充分性。** (3) 下，(1) 是非负概率下线性期望加与 \(Y\) 无关的惩罚的下确界，因此单调。也可直接求导：
\[
 \frac{\partial F_\Delta}{\partial Y_i}
 =p_i\left[1-\frac{\beta(Y_i-\mu)}{\sqrt{1+v/\Delta}}\right].
\]
由 \(v\ge p_i(Y_i-\mu)^2/(1-p_i)\) 得导数非负。

**必要性。** 若某一 \(p=p_i\) 违反 (3)，令 \(Y_i=M>0\)、其余为零。此时
\[
 \frac{\partial F_\Delta}{\partial Y_i}
 =p\left[1-\frac{\beta(1-p)M}
 {\sqrt{1+p(1-p)M^2/\Delta}}\right].
\]
只要
\[
 M^2>\frac{\Delta}{(1-p)\{\beta^2\Delta(1-p)-p\}},
\]
该导数严格负，故存在有序输入的效用逆序。必要性成立。

例如 \(p=(1/4,3/4),\ \beta=\Delta=1,\ Y=(4,0)\) 时导数第一分量为 \(-1/8\)。更直接地，
\[
 F_1(2,0)=\frac{3-\sqrt7}{2}>0=F_1(4,0).
\]
这是真实的单调性反例，不能用标量隐式根的唯一性来消除。

对等权 \(2d\) 个噪声分支，(3) 是 \(\beta^2\Delta(2d-1)\le1\)。这是噪声离散维度的步长成本；不是插值网格节点数量。正插值先形成每个噪声分支的 \(Y_i\)，不要求插值节点权重有相同的正下界。

## 4. 强制概率非负的单调扩展

定义新量
\[
 \widetilde F_\Delta(Y)=
 \min_{\substack{q_i\ge0,\ \sum_iq_i=1\\D_{\chi^2}(q\|p)\le\beta^2\Delta}}
 \left\{\sum_iq_iY_i+
 \beta\Delta\left(1-\sqrt{1-\frac{D_{\chi^2}(q\|p)}{\beta^2\Delta}}\right)\right\}. \tag{4}
\]
\(\beta=0\) 定义为 \(\mu\)。

**命题 3。** 任意 \(\Delta>0,\beta\ge0,p_i>0\) 下：

- 极小值取得；\(\beta>0\) 时极小概率唯一。
- \(\widetilde F_\Delta\) 单调、凹、平移等变且在 \(\ell^\infty\) 范数下 1-Lipschitz。
- \(\min_iY_i\le\widetilde F_\Delta(Y)\le\mu\le\max_iY_i\)。
- \(\widetilde F_\Delta(Y)\ge F_\Delta(Y)\)。
- 当且仅当原唯一最优 \(q_i^*=p_i[1-\beta(Y_i-\mu)/\sqrt{1+v/\Delta}]\) 全部非负时，\(\widetilde F_\Delta(Y)=F_\Delta(Y)\)。因此 (3) 保证所有 \(Y\) 上逐值相等，但某个特定 \(Y\) 的相等条件可以更宽。

**证明。** 可行域是含 \(p\) 的非空紧凸集。惩罚是严格凸的加权二次距离与递增严格凸函数的复合，在整个闭球上连续；故取得唯一极小值。取非负概率线性函数的下确界，给出单调、凹和对常数平移的等变。单调与平移等变给出 1-Lipschitz。惩罚非负给出下界，以 \(q=p\) 测试给上界。与 (1) 相比只缩小可行域，故扩展值不小于原值；唯一极小者可行时等值，不可行时由紧性与唯一性严格不等。

有限 \(Y\) 的最优点不在 \(D_{\chi^2}=\beta^2\Delta\) 球面上：从球面向 \(p\) 移动比例 \(\varepsilon\)，线性项只变 \(O(\varepsilon)\)，惩罚减少量含严格正的 \(O(\sqrt\varepsilon)\)，故小 \(\varepsilon\) 改善目标。概率单纯形的面仍可活跃。证毕。

在 \(p=(1/4,3/4),\beta=\Delta=1,Y=(4,0)\) 的反例中，(4) 的解为 \(q=(0,1)\)，值为 \(1-\sqrt{2/3}\)。它明确不同于原值 0；这种改变消除了“提高一个情景价值反而降低效用”的现象。

## 5. 求解只需要一个严格单调标量根

以下 \(\beta>0\)。令
\[
 H_1(t)=\sum_i p_i(t-Y_i)_+,\qquad
 H_2(t)=\sum_i p_i(t-Y_i)_+^2,\qquad t>\min_iY_i .
\]
存在唯一 \(t_*\) 满足
\[
 \frac{H_2(t_*)+\Delta}{H_1(t_*)^2}=1+\beta^2\Delta. \tag{5}
\]
最优概率为
\[
 q_i^*=\frac{p_i(t_*-Y_i)_+}{H_1(t_*)}. \tag{6}
\]

**根的存在唯一性。** 左侧连续。每个固定活跃集合区间内，令 \(P=\sum_{Y_i<t}p_i>0\)，则 \(H_1'=P,H_2'=2H_1\)，其导数为
\[
 \frac{2\{H_1^2-P(H_2+\Delta)\}}{H_1^3}
 \le-\frac{2P\Delta}{H_1^3}<0.
\]
不等式来自加权 Cauchy–Schwarz。穿过重复值或活跃边界时函数仍连续，故全区间严格递减；左端趋于正无穷，右端趋于 1。目标 \(1+\beta^2\Delta>1\) 因而唯一可达。

**最优性。** 令 \(c=1/H_1(t_*)>0\)。由 (5) 得
\[
 D_{\chi^2}(q^*\|p)=c^2H_2-1=\Delta(\beta^2-c^2)<\beta^2\Delta.
\]
因此惩罚在此处可微，其对 \(q_i\) 的导数为
\((q_i/p_i-1)/c\)。取等式乘子 \(\lambda=1/c-t_*\)，非负约束乘子
\(\nu_i=(Y_i-t_*)_+\)。逐项满足
\[
 Y_i+\lambda+\frac{q_i^*/p_i-1}{c}-\nu_i=0,\qquad
 q_i^*\nu_i=0.
\]
凸问题 KKT 充分；唯一性给出 (6)。

**分段显式形式。** 将 \(Y_i\) 排序。对候选活跃前缀 \(A\)，记 \(P_A=\sum_Ap_i\)、加权均值 \(m_A=P_A^{-1}\sum_Ap_iY_i\)、条件方差 \(v_A=P_A^{-1}\sum_Ap_i(Y_i-m_A)^2\)。仅当
\(P_A(1+\beta^2\Delta)>1\) 时，候选根为
\[
 t_A=m_A+
 \sqrt{\frac{P_Av_A+\Delta}{P_A\{P_A(1+\beta^2\Delta)-1\}}}. \tag{7}
\]
选择满足 \(Y_i<t_A\) 的精确活跃集合；阈值上的零质量贡献可归在任一侧但必须保持同一 \(q\)。排序及累积矩之后每个候选只需一个正平方根。也可用 (5) 的严格单调性做有界区间求根。实施时必须给平方根/残差误差控制，不能把近似 active-set 归属当作精确事实。

由唯一极小者与 Danskin 定理，固定 \(p,\beta,\Delta\) 时，
\[
 \nabla_Y\widetilde F_\Delta(Y)=q^*(Y).
\]
这给出非负的 continuation-value 反传权重；若训练参数同时改变 \(p\)，还须求名义分布及惩罚对参数的导数，不能只取上述梯度。

## 6. 与递归 NDU 和输出组合控制的连接

取
\[
 h_\Delta(u)=(1+\rho\Delta)u+\lambda\Delta\log\cosh u,
 \qquad \rho\ge|\lambda|.
\]
此时 \(h_\Delta(0)=0,\ h_\Delta'\ge1\)。可用
\[
 T_\Delta^aV=h_\Delta^{-1}\{\Delta r(s,a)+
      \widetilde F_\Delta(V(S_{next}^{a,1}),\ldots,V(S_{next}^{a,n}))\}.
\]
该算子对任意单步长度保持单调与非扩张。最大化动作及与 STOP 的 max 保留这些性质；有限时域价值存在与策略选择仍需有限动作或紧性/连续性/可测选择前件。对有界终端和 STOP 收益 \(G_0\)、运行收益 \(R_0\)，得到 \(\|V_k\|_\infty\le G_0+(T-t_k)R_0\)，无需小效用值域条件。

固定正下界的有限噪声求积、\(\Delta\to0\) 时，(3) 终将成立，因此 (4) 与原风险在每个连续值向量上完全一致；在同一局部一致性及误差条件下，其连续 HJB 风险项仍为
\(-\beta(\sqrt{1+\|\sigma^\top\nabla V\|^2}-1)\)。这句话只给有限差分算子的一致性接合；完整粘性收敛还需稳定性、比较原理、终端/边界和局部支撑条件。动态学习的无概率下界噪声族不能直接继承这一结论。

当同一上下文的联合收益向量 \(R_i\) 已知，配置集合 \(A\) 非空紧凸，且在配置 \(a\) 变化时 \(p,\beta,\Delta,R_i\) 均保持固定，令 \(Y_i(a)=a^\top R_i-c(a)\)，其中 \(c\) 在 \(A\) 上连续且凸。此时 (4) 对组合 \(a\) 凹；配置收益关于 \(a\) 连续凹、关于固定可行概率 \(q\) 连续凸，紧凸两侧上的极值均取得，minimax 给出凹凸鞍点。连续性和固定名义分布都是前件。

只要求凸成本不足以保证取得：在 \(A=[0,1]\)，取 \(c(a)=0\)（\(a<1\)）、\(c(1)=1\)，以及所有 \(R_i=1\)。收益在 \(a<1\) 为 \(a\)，在端点为零；上确界 1 不取得。若名义分布随配置变化，凹性也可能失败：\(R=(1,0),c=0,\beta=0,p_1(a)=1/4+a/2,p_2=1-p_1\) 时，收益为 \(a/4+a^2/2\)，严格凸。固定分布的配置子问题与改变生成 law 的动作控制须分别求解，后者仍需要 law credit 与非凸优化合同。

不同上下文拼接的边际样本仍不能识别同上下文联合 \(R_i\)；本对偶不会补出缺失的联合分布。

## 7. 实现与尚未闭合的门

优先保持已有原 NDU 的逐值一致区间；遇到原最优权重含负分量，明确切换并记录使用了新目标 (4)。可以始终求 (4) 并输出原公式相等标志。

HIA 可实现排序/累积矩、正部、加权归一、标量平方根区间和最终概率的非负/和为一检查。控制层必须同时记录 continuation 成本、实际动作执行成本、STOP/预算状态和实际参数写入。概率求解正确不等于真实多模态任务质量校准。

本页没有运行这些实现，也没有宣称所有 Hepta 模块已经接线。接下来的可核工作是：独立数学复核、冻结精确有限案例、保存完整标量根或显式根证据、实际 normal-provider 运行，以及同上下文的自然输入质量约束实验。

