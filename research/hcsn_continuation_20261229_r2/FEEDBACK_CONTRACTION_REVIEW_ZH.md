# 随机反馈收缩充分门的独立审阅

审阅者：四状态联合反馈模块代理。方式：只读核对推导与实现，不重复资格计算。结论：在正文声明的有限细胞、真实率上下界、逐坐标影响界，以及比较两模型时对应细胞恢复率相同等前提下，未发现所列收缩、扰动或计数推导错误。新增再生段也成立：本有限 Markov 模型的唯一平稳 law 不要求小反馈，正余量仍提供更有用的定量速率。该结论不把输入的外部率界自动变成已经证明的事实。

审阅版本：

| 对象 | SHA256 |
|---|---|
| `FEEDBACK_CONTRACTION_ZH.md`，含再生段的完整审阅版本 | `3449821ebfa4c85fc83a59232ed5475b70b4d808f21c47425ddcad9210fe9aa2` |
| `tools/hcsn/feedback_contraction_20261229_r2/gate.py` | `90d55ed675c5d796022175456e0ce54ace28d8b93e964a66e369d748ef730072` |

## 1. 影响矩阵必须使用列方向

$L_{ij}$ 表示改变 ready 坐标 $j$ 对细胞 $i$ hazard 的影响。因此对 $z_i=\mathbb E|R_i-\widetilde R_i|$，同步标记耦合给出

$$z'\le(-D+L)z,\qquad D_{ii}=\rho_i+\ell_i.$$

左乘正权重后，第 $j$ 个分量的系数为

$$[w^T(-D+L)]_j=-w_j(\rho_j+\ell_j)+\sum_iw_iL_{ij}.$$

故充分门确为

$$\gamma=\min_j\left(\rho_j+\ell_j-\frac{\sum_iw_iL_{ij}}{w_j}\right)>0.$$

`compile_margin` 的 `matrix[i][j]`、求和索引和除以 `w[j]` 均与此一致；把行和代入一般不能成立。`table_bounds` 明确检验 hazard 不依赖自己的 ready 位，且按实际翻转第 $j$ 位计算影响界，与耦合推导匹配。

$\rho(D^{-1}L)<1$ 时，$(D-L)^{-1}\ge0$ 且对角元为正，因此 $w=(D-L)^{-T}\mathbf1$ 严格为正，并满足 $w^T(D-L)=\mathbf1^T$。正文给出的 $\gamma=\min_j1/w_j$ 正确。有限状态存在平稳 law；正余量下的 $W_1$ 收缩排除多个不同平稳 law，不需要额外假设不可约性。

## 2. 编辑扰动为何只需要一个 epsilon

设 $\sup_r|h_i(r)-\widetilde h_i(r)|\le\epsilon_i$，令 $d_i=|r_i-s_i|$。在一个固定成对状态中，分三种互斥情形：

1. $r_i\ne s_i$：恢复消除分歧。ready 一侧若属于编辑后模型，其发放率至少为 $\ell_i-\epsilon_i$；若属于原模型，下界更强。分歧漂移至多 $-(\rho_i+\ell_i)d_i+\epsilon_i d_i$。
2. $r_i=s_i=1$：未匹配发放新增分歧，其率不超过 $\sum_jL_{ij}d_j+\epsilon_i$。
3. $r_i=s_i=0$：不新增分歧。

前两情形不会同时发生，故 epsilon 项是

$$\epsilon_i\bigl(d_i+\mathbf1_{\{r_i=s_i=1\}}\bigr)\le\epsilon_i,$$

而不是必须付出 $2\epsilon_i$。扩大非负的影响项后可得逐状态漂移界，再取期望得到

$$z'\le(-D+L)z+\epsilon.$$

由此得到正文的 $W_1$ 扰动界。相同恢复率是该式的前提；若编辑了恢复率，还需要增加相应扰动项。相对原平稳 law 的偏移界不自动赋予编辑后网络同一收缩率；正文要求用编辑后的界重验充分门是必要的范围限定。

## 3. count gain 的方向与使用范围

实际发放强度为 $r_i h_i(r)$，不能只比较 $h_i$。同一 hazard 函数下有

$$|r_i h_i(r)-s_i h_i(s)|
\le H_i|r_i-s_i|+\sum_jL_{ij}|r_j-s_j|.$$

对 $i$ 求和后，第 $j$ 个分歧坐标的系数是 $H_j+\sum_iL_{ij}$。故

$$K=\max_j\frac{H_j+\sum_iL_{ij}}{w_j}$$

与 `count_gain` 的代码一致。在共同提议与标记耦合下，计数差绝对值至多是未匹配发放事件数；其期望是强度差绝对值的时间积分。初始计数相同，因此

$$\mathbb E\sum_i|N_i(T)-\widetilde N_i(T)|
\le\frac K\gamma(1-e^{-\gamma T})\mathbb E d_w(R_0,\widetilde R_0).$$

这里是期望界，不是逐路径的确定上界。此处无 epsilon 的计数式适用同一 $h$ 下不同初态；不能直接当作编辑前后不同 hazard 的计数界。指数计数风险也不能仅由这一阶期望界替代。

## 4. 正余量不是稳定性的必要条件

使用 `JOINT_FEEDBACK_ZH.md` 的精确两细胞例：$\rho_i=1/2$，$h_i^{(0)}=0$，$h_i^{(1)}=1$。此时 $\ell_i=0$、$L_{01}=L_{10}=1$。两个正余量要求同时满足

$$w_1/w_0<1/2,\qquad w_0/w_1<1/2,$$

两式相乘即产生矛盾，故所有正权重都无法通过该充分门。

但其真实四态生成元按 $(0,0),(1,0),(0,1),(1,1)$ 排序是

$$Q=\begin{pmatrix}
-1&0&0&0\\
1/2&-1/2&0&1\\
1/2&0&-1/2&1\\
0&1/2&1/2&-2
\end{pmatrix}.$$

$p_0'=-p_0$，$(p_1-p_2)'=-\tfrac12(p_1-p_2)$，以及 $p_3'=\tfrac12-\tfrac12p_0-\tfrac52p_3$。因此特征值为 $0,-1/2,-1,-5/2$，唯一平稳 law 为 $(0,2/5,2/5,1/5)$，任何初始 law 都趋向它。这给出了明确的“充分门不适用，但真实网络仍稳定”实例，不依赖重新运行实验。

## 5. 新增再生段无需小反馈，其条件充分

取有限 $n$、每个 $\rho_i>0$、有限上界 $H_i$ 与任意 $\Delta>0$。使用彼此独立的恢复 Poisson 提议和上界率 $H_i$ 的发放提议，状态无变化的提议可作为 ghost event；当 $H_i=0$ 时该细胞没有发放提议。事件

$$A_\Delta=\{\text{全区间没有发放提议，且每细胞至少一次恢复提议}\}$$

与初态无关，其概率确为

$$\varepsilon_\Delta=e^{-\Delta\sum_iH_i}\prod_i(1-e^{-\rho_i\Delta})\in(0,1).$$

在此事件上，任意初态在区间末端均为全 ready；故 $P_\Delta(r,\cdot)\ge\varepsilon_\Delta\delta_{\mathbf1}$。把 $P_\Delta$ 分解为共同原子与质量 $1-\varepsilon_\Delta$ 的剩余 Markov 核，直接得到 TV 收缩因子 $1-\varepsilon_\Delta$。再迭代整数个区间，并用剩余时长 Markov 核的 TV 非扩张性，得到正文的 floor 指数界。

因此该时间齐次有限模型存在唯一平稳 law，允许零发放率、可约链和瞬态。它没有证明任意连续状态、时间依赖或保留未建模历史的系统唯一平稳。共同状态在再生后永远保持相同，要求比较的是同一个 Markov 跃迁规则；不同编辑模型不能仅凭一次相遇就推断此后永久相等。

该论证也说明第 4 节强反馈例并非孤立反例。小反馈门是定量条件；全 ready 再生事件可能在大网络中极罕见，因此不能把有限模型的定性唯一性表述成可扩展的快速混合。

### 共同 inverse clock 下的界

设 $q=1-\varepsilon_\Delta$、$\gamma_\Delta=-\log q/\Delta$。对任意操作时间 $u\ge0$，

$$q^{\lfloor u/\Delta\rfloor}\le q^{-1}e^{-\gamma_\Delta u}.$$

条件化于与网络联合独立的共同 $E_t$，并用 TV 对混合的凸性，可以给出明确的系数形式

$$\|\mu Q_t-\nu Q_t\|_{\rm TV}
\le\min\{1,q^{-1}r_{\gamma_\Delta}(t)\}\,\|\mu-\nu\|_{\rm TV}.$$

这核准正文的时钟后混合界。这里 $Q_t$ 是单日期转移族，不是普通物理时间 Markov 半群；一日期不变边际也不自动意味着整个多时刻过程严格平稳。

## 审阅边界

审阅核准的是正文所声明的充分条件及其实现方向。它不证明任意神经网络代码满足输入的 $\ell,H,L$，不提供连续膜电位或任意 theta 历史反馈的联合定理，也不把稳定性等同于学习任务质量。HIA native 与大规模训练优势需要各自的真实运行证据。
