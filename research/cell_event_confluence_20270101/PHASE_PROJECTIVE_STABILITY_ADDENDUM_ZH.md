# Phase：合法正时间后继事件的条件射影收缩

日期：2027-01-01。性质：**新增的实数算术证明**，不是 Rust/HIA 执行资格。本文不修改[已接受的 TV 扩张证明](PHASE_SENSITIVITY_REVIEW_ZH.md)，没有运行数值实验、参数扫描或二进制测试。

## 1. 结论和适用条件

**当前 Phase 的实数 Taylor32 传播，在合法的严格正后继时距上，在 Hilbert 射影距离中严格收缩；共同的正似然和归一化精确保持该距离。** 因而 TV 单步扩张与此结论可以同时成立。

结论比较两个严格正的四相位概率向量，要求同一冻结模型、同一后继时距、同一组传感器观测。只考察保存的 posterior；forecast 与 Q24 读出不是被证明的状态空间。状态验证允许零分量，不能把所有通过数值验证的状态都视为具有有限 Hilbert 距离。精确语义下，从均匀初态与合法正似然生成的可达轨迹严格正；任意非零非负先验经过一次严格正传播也进入正锥内部。[S1]

“实数 Taylor32”指把固定源码的算术解释为精确实数，**保留 32 项截断、循环平方和 `x>=40` 的均匀 cutoff**，而不是用精确 CTMC 指数替换源码。固定源为 `c163eab353dd98356bfe4a7c7d5dd99355f91943` 的 `codex-rs/hepta-neuron/src/phase_belief_cell.rs`，Git blob `bc3725afb1c61390913a7df9aafb7b0d2d975569`。[S1]

## 2. 共同似然与归一化是等距映射

对严格正向量定义

\[
d_H(p,q)=\max_j\log\frac{p_j}{q_j}-\min_j\log\frac{p_j}{q_j}.
\]

它在正射线上是度量，在正概率单纯形上也成为度量。若 `g_j>0` 且 `B_g(p)_j=p_jg_j/Z_p`、`Z_p=sum_j p_jg_j`，则

\[
\log\frac{B_g(p)_j}{B_g(q)_j}
=\log\frac{p_j}{q_j}+\log\frac{Z_q}{Z_p}.
\]

最后一项与 `j` 无关，取最大值减最小值后消失，故

\[
\boxed{d_H(B_g(p),B_g(q))=d_H(p,q).}
\]

单独对两个向量各自归一化也是同一理由。当前 0、1 或 2 路观测的共同联合似然都严格正：选中权重至少为 `epsilon=2^-24`，未选中传感器贡献因子 1。此处不需要把 TV 证明中的似然比乘入射影收缩常数。若两条轨迹使用不同的 `g`，等距结论不再适用。[S1]

## 3. 有限正矩阵的精确系数：自含证明

对逐项严格正的矩阵 `P`，按行向量约定定义

\[
\kappa(P)=\max_{i,k,j,\ell}
\frac{P_{ij}P_{k\ell}}{P_{i\ell}P_{kj}},\qquad
\Delta(P)=\log\kappa(P),
\]

\[
\boxed{\theta(P)=\tanh\!\left(\frac{\Delta(P)}4\right)
=\frac{\sqrt{\kappa(P)}-1}{\sqrt{\kappa(P)}+1}<1.}
\]

这个 `theta` 是所有严格正向量上最小的全局 Hilbert Lipschitz 常数：`d_H(pP,qP)<=theta(P)d_H(p,q)`。

首先，`(pP)_j/(pP)_ell` 是各个 `P_ij/P_iell` 的加权平均，输出间的每个交比不超过上述四指标最大值。让两个正输入分别逼近实现最大值的两条坐标射线，又得到相等的直径上确界。因此输出射影直径确为 `Delta(P)`。

为直接证明距离界，令 `u_i=log(p_i/q_i)`，沿路径 `x_i(t)=q_i exp(tu_i)`、`0<=t<=1` 插值。则

\[
\frac{d}{dt}\log(x(t)P)_j=\sum_i\pi_i^{(j,t)}u_i,
\qquad
\pi_i^{(j,t)}=\frac{x_i(t)P_{ij}}{\sum_kx_k(t)P_{kj}}.
\]

两个输出坐标 `j,ell` 的权重比最大值与最小值之比为
`R=max_i(P_ij/P_iell)/min_i(P_ij/P_iell)<=kappa(P)`。对两个概率分布，设比值在 `[a,b]`、以分母分布加权的均值为 1；凸函数 `(r-1)_+` 的端点弦界给出

\[
\operatorname{TV}(\mu,\nu)
\le\frac{(b-1)(1-a)}{b-a}
\le\frac{\sqrt R-1}{\sqrt R+1},\qquad b/a=R.
\]

后一最大值在 `a=1/sqrt(R), b=sqrt(R)` 达到；`R=1` 时两分布相同，按零值处理。两组加权平均之差不超过该 TV 乘 `osc(u)=max(u)-min(u)`。于是每对输出坐标的导数差绝对值不超过 `theta(P)osc(u)`，在 `[0,1]` 积分并取坐标差最大值，就得到所需 Hilbert 距离界。

最优性也可直接得到：选实现最大 `R` 的两个输出坐标，让输入权重趋近集中于比值最大、最小的两行，调整两行相对权重以实现上述端点均值。取两行间的微小对数扰动，距离比趋近 `theta(P)`；其他输入坐标通过正数极限保留在定义域内。`kappa=1` 的秩一情形直接给出常数 0。

这与 Birkhoff 原论文**第 4 节 Lemma 1、式 (9a)，第 221—222 页**的射影范数公式一致；该引理不同于同文第 3 节也编号为 Lemma 1 的度量引理。本文已核对原论文转录中的公式与证明；上述有限维证明自含，不依赖不可达的出版社 PDF。[B1]

## 4. 应用于实际 Taylor32 权重

记 `x=rate*micros/10^6`。对 `0<x<40`，令 `s` 为使 `a=x/2^s<=1/2` 的最小非负整数；当前分支至多平方 7 次。定义

\[
S_{32}(a)=\sum_{n=0}^{32}\frac{a^n}{n!},\qquad
b_r(a)=\frac{\sum_{0\le n\le32,\ n\bmod4=r}a^n/n!}{S_{32}(a)}.
\]

源码初始权重正是 `b`。每次平方执行归一化的四点循环卷积；在实数算术中质量已经为 1，归一化不改变它。因此最终

\[
w=b^{*2^s},\qquad P_{ij}=w_{(j-i)\bmod4}.
\]

`n=0,1,2,3` 的项保证四个 `b_r` 均正；卷积保持严格正性与质量 1，所以 `P` 为严格正的双随机矩阵。对这个具体矩阵，精确系数可由四个真实权重写成

\[
\kappa(P)=\max_{d,r,t\in\{0,1,2,3\}}
\frac{w_r w_{t-d}}{w_t w_{r-d}},
\]

下标均模 4。若 `m=min_r w_r`、`M=max_r w_r`，则 `kappa(P)<=(M/m)^2`。另由矩阵乘积 Lipschitz 常数的次乘性，基础循环矩阵 `C(b)` 满足 `theta(P)<=theta(C(b))^(2^s)`。可以组合成

\[
\theta(P)\le\min\!\left\{
\frac{M-m}{M+m},\ \theta(C(b))^{2^s}\right\}.
\]

这两项是上界，不是彼此相等或保证某一项总更紧。本文未计算任何新增样本的数值系数，没有代入假定的 `q=0.5`。

### 合法后继域上的严格统一界

实际 Rust 速率下界和整数后继时距下界给出

\[
a_* = \frac{\operatorname{F32}(10^{-6})}{10^6}
=\frac{8796093}{8796093022208\cdot10^6}>0.
\]

无缩放时 `a>=a_*`；发生缩放时，由 `s` 的最小性，最后 `a>1/4>a_*`。又因 `0<a<=1/2`，有 `S32(a)<=sum_(n>=0)a^n<=2`。利用 `n=0,1,2,3` 各自的一项得到

\[
b_r\ge\frac{a^3}{12}\ge\eta:=\frac{a_*^3}{12}>0
\quad(r=0,1,2,3).
\]

循环卷积不降低共同最小值：`sum_i w_i w_(k-i)>=min(w)*sum_i w_i=min(w)`。所以最终 `w_r>=eta`，且 `w_r<=1-3eta`。于是

\[
\boxed{\theta(P)\le q_*:=\frac{1-4\eta}{1-2\eta}
=1-\frac{2\eta}{1-2\eta}<1.}
\]

这是当前**全部合法严格正后继时距的实数语义**上的统一界。余量 `1-q_*` 仅为 `10^-37` 量级，远小于 binary64 的单位舍入尺度；它证明存在性，没有给出可用的工程稳定余量。

| 实际分支 | 实数状态映射 | 同一观测后的 Hilbert 系数 |
| --- | --- | --- |
| `micros=0` | 恒等传播 | 1，只有等距；Rust 首事件固定均匀先验，不是任意前态比较 |
| `0<x<40` | 正 Taylor32 循环矩阵 | 上述精确 `theta(P)<1` |
| `x>=40` | 直接返回均匀概率 | 0，与旧状态无关；仅属于当前 cutoff profile |

完整 HIA ABI 允许独立的零 elapsed；不能把 Rust 后继事件的统一严格界转授到该更宽域。forecast horizon 也可为零，而且不推进保存状态。[S1]、[S2]

## 5. 与已接受 TV 反例的关系

原反例 `p=(1/8,1/8,3/8,3/8)`、`q=(1/16,1/16,7/16,7/16)` 直接满足 `d_H(p,q)=log(7/3)`。不传播而施加共同正观测时，该距离保持 `log(7/3)`，同时 TV 可从 `1/8` 增到 `1/5`。加入原证明中合法的 1 微秒正传播后，Hilbert 距离严格降低，而已经证明的 TV 扩张仍成立。这里没有重算或重跑原参考结果。

任意共同未来的有限事件序列，两个实数轨迹满足

\[
d_H(p_n,q_n)\le\left(\prod_{t=1}^n\theta(P_t)\right)d_H(p_0,q_0).
\]

正概率向量还满足 `TV(p,q)<=tanh(d_H(p,q)/4)`，用第 3 节相同比值端点证明即可。因此射影遗忘能够控制后续 TV 的绝对差距，但不推出逐步的 TV 收缩。共同观测序列可随时间变化；结论也不要求这些时变后验收敛到一个静止固定点。

## 6. 尚未获得的执行与网络资格

**binary64 实现不是以上实数线性映射的逐字等式。** Taylor 递推、卷积累加、传播、观测乘法、归一化都包含舍入；分支比较也基于实际浮点值。即使把某次已经算出的正权重看作一个实数矩阵，其定理仍不自动覆盖随后按输入进行的浮点运算。

若未来另证某域上 `d_H(Fhat_t(p),F_t(p))<=e_t`，并保证两边严格正，三角不等式首先给出

\[
d_H(\widehat F_t(p),\widehat F_t(q))
\le\theta(P_t)d_H(p,q)+2e_t.
\]

该误差界与实际正性合同目前没有在本文完成。不能把极弱的 `q_*<1` 当作机器实现的严格收缩证书，也不能写入 owner admission 作为已经验证的常数。

本结论固定了共同输入。邻居状态改变观测、离散路由、模型切换、不同 elapsed、来源缺失与异步迟到，都会引入尚未证明的输入增益。七族网络还需要度量可兼容的跨细胞增益、调度与延迟条件；Program/Memory 的非衰减状态也不属于这个四相位正概率空间。

可进入下一阶段的理论合同是：冻结源摘要和数值模型，指定正概率域与时距区间，用四权重交比给出有余量的上界，再单独证明源顺序 binary64 残差和输入敏感度。**本附录关闭的是条件实数命题，不关闭机器数值、owner 生命周期、网络或 RSI 稳定性 blocker。**

## 参考与核对范围

- [S1] [固定 Rust 源](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c163eab353dd98356bfe4a7c7d5dd99355f91943/codex-rs/hepta-neuron/src/phase_belief_cell.rs)：权重域、后继时距、后验更新与 Taylor32/squaring/cutoff；本次只读核对 Git blob。
- [S2] [PHASE_SENSITIVITY_REVIEW_ZH.md](PHASE_SENSITIVITY_REVIEW_ZH.md) 与 [PHASE_SENSITIVITY_SOURCE.json](PHASE_SENSITIVITY_SOURCE.json)：已接受的域和 TV 反例及 HIA/Rust 范围差别；文件保持不变。
- [B1] Garrett Birkhoff, *Extensions of Jentzsch's Theorem*, Transactions of the American Mathematical Society **85**(1), 219–227 (1957), §4 Lemma 1，式 (9a)。[原论文转录镜像](https://paperzz.com/doc/7204910/extensions-of-jentzsch-s-theorem)，[DOI](https://doi.org/10.1090/S0002-9947-1957-0087058-6)。检索时 AMS/DOI 直连不可达；实际核对的是原文转录中第 221—222 页，未声称取得出版社 PDF。有限矩阵部分另给了自含证明，不依赖转录中其他 OCR 公式。
