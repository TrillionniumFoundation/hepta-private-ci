# HCSN 固定模型跟进：一步路径障碍、被动块收缩与可达域

2026-12-13，America/New_York。本报告绑定原有模型、物理系数和状态更新，不重新训练、不读取新任务，不修改原 96 个失败候选。本轮新增的是具体矩阵的整数证书及固定参数下的状态域推导；已有的 age/reset、路径范数、被动子族与块范数理论均明确引用。

## 1. 三个结论及各自范围

1. **原两条路径在全单纯形放宽 self-family 上不能靠继续调整正权重解决。** 同一真实实数参考的被动点 `u=0` 已有精确下界证书，证明这两条路径的任何正权重都不能使一步范数因子小于或等于 1。结论不再限于旧 uniform fallback、65536 权重比例或原 q 网格。
2. **这个障碍不是固定被动算子不稳定。** 对同一个固定 `A(0)`，严格验证了 `||A(0)^16||_(TV,Z) <= 1999/2000`。由已有块范数构造可实例化一个共同的一步范数。它只覆盖固定 clamped-drive 被动转移，不覆盖真实 nonlinear self-feedback 轨迹的 Jacobian 乘积或时变输入。
3. **纯 age 顶点并不是必须保留的真实初态可达点。** 对固定模型全部 `u∈[-30,30]`，可证明含真实初态的凸不变域 `m_active>=9/25, age1<=2/5`。这提供下一次状态域收紧的合法依据，但本轮没有证明该较小域上的 self-family 收缩。

这三项分别是一个数学候选族的排除、一个单固定算子的正证书、一个状态不变集。它们都不是生产 FP32 执行认证、全 HCSN 稳定性或任务净收益。

## 2. 精确模型与源码身份

原模型来自 [`951e6f06b6b5a0595a3714df7767426f8e71c546`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/951e6f06b6b5a0595a3714df7767426f8e71c546)：

- [`dynamic_network/model.py`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/951e6f06b6b5a0595a3714df7767426f8e71c546/qualification/hcsn_continuation_20261205/dynamic_network/model.py)，Git blob `63dba78acc3178977c90627c2fd671896a35d0a5`。源码固定 grid=26、delay=2、8 Cells、5 输入；初态为 `(reset,0,0)`。
- [`deployment_precision/backend.py`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/951e6f06b6b5a0595a3714df7767426f8e71c546/qualification/hcsn_continuation_20261205/dynamic_network/deployment_precision/backend.py)，blob `46cf2c980f9017da7ea00bd606e6543fb7e4654f`，SHA-256 `fe8013f7d6a6d70f3c087ebd869d79fbbf533dd852ce287f5d9f1183853ab696`。`step32` 的实际顺序是求解 active 部分，再加 age0 的 reset 质量、移动 age1、把底部逃逸写到末 age。

本轮固定承载头 [`5824e1a5f23f7d7e735dd3bec8f9b6db2514ee4b`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/5824e1a5f23f7d7e735dd3bec8f9b6db2514ee4b) 的 [`TABLES.json`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5824e1a5f23f7d7e735dd3bec8f9b6db2514ee4b/qualification/decentralized_learning_20261206/hcsn_interval_gain/export-attempt-01/TABLES.json) 是 24,535 字节，blob `0993ee42752389f1f44ce81e382726c85e4392ec`，SHA-256 `536c3e2b41e06e343e5eb0afd28a5dda042bee7aa08afc9686e230d076fb1c79`。十二份 parent 只含六份不同 recurrence，每份八个 self block；本轮检查保留其原字节与去重关系，不换父体。

几何计算复用同头 [`source_v2/verify.py`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5824e1a5f23f7d7e735dd3bec8f9b6db2514ee4b/qualification/decentralized_learning_20261206/hcsn_signed_self_certificate/source_v2/verify.py)，blob `194f2842efdfaa66d9a665e1e8768ddbf1945f20`；输入解析用 [`contract.py`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5824e1a5f23f7d7e735dd3bec8f9b6db2514ee4b/qualification/decentralized_learning_20261206/hcsn_signed_self_certificate/source_v2/contract.py)，blob `f4a1c48a3420d8e19fcfb2b5a5bfb32ca6e88637`。它们使用 integers/Fraction、192-bit dyadic 向外包络，不调用 NumPy、LP 或模型 forward。新的检查器独立实现 prefix 投影、下矩阵证书和整数矩阵幂，没有把复用的 geometry 冒充第二套独立几何实现。

### 2.1 实数参考与实际 FP32 的区别

这里把封存的 binary32 系数位值解释为精确实数，之后使用连续 Bernoulli、精确实数除法和 resolvent。**没有在每个中间算子后再次 round32。** 原 `backend.py` 的实际 FP32 分支、舍入、tanh、Thomas 及质量漂移没有由本证书认证。区间与已证明范围相交不是对模型矩阵重新归一化。

### 2.2 原状态更新及守恒的解析证明

写 `s=(p,a0,a1)∈Δ28`，其中 active `p` 为 26 维。reset `r` 只在 index 2、7、12 为 `1/4,1/2,1/4`。令 `h=dt>0`，Q 的对角为 `-(up+down)`，下对角为 `up[:-1]`，上对角为 `down[1:]`，顶端 up25=0；唯一逃逸为 down0。原实数参考为

\[
R(u)=(I-hQ(u))^{-1},\quad f(u)^T=h\,down_0(u)e_0^TR(u),
\]

\[
A(u)=\begin{pmatrix}R(u)&r&0\\0^T&0&1\\f(u)^T&0&0\end{pmatrix}.
\]

Bernoulli `B(z)=z/(exp(z)-1)` 按连续延拓在全部有限 z 上为正，因此 rates 非负。对任意有限退出率上界 Λ，`Q+ΛI>=0` 且每列和不超过 Λ；`h(Q+ΛI)/(1+hΛ)` 的诱导 l1 范数严格小于 1。Neumann 级数给出 `R>=0`，且 `R>=I/(1+hΛ)`。

Q 的列和精确为 `-down0*e0^T`，所以

\[
1^T(I-hQ)=1^T+h\,down_0e_0^T
\quad\Longrightarrow\quad 1^TR+f^T=1^T.
\]

reset 的总质量恰为 1，age1 列是一个精确单位列。因此 `A>=0`、`1^TA=1^T`，并保持 `Z={z:1^Tz=0}`。这是符号恒等式及非负逆的证明；有限区间列和包含 1 只是必要一致性检查，不能替代它。

## 3. age 方向 19 和 8 是已有结论

旧 [`PATH_AGE_RESET_NECESSARY_CONDITION.md`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5824e1a5f23f7d7e735dd3bec8f9b6db2514ee4b/qualification/decentralized_learning_20261206/hcsn_signed_self_certificate/PATH_AGE_RESET_NECESSARY_CONDITION.md) 已证明：两个 age 的特征行相同，因此 `z=e27-e26` 的 self-feedback 项为零，`Jz=e26-r`。原 v1 路径还有任意正权重的解析障碍；执行前已换成下列 v2 路径，不能把这个旧发现算成本轮新增。

固定排列 π 的范数是

\[
N_w(z)=\sum_{i=0}^{26}w_i\left|\sum_{j=0}^i z_{\pi_j}\right|,\qquad w_i>0.
\]

| 原 v2 路径 | age 方向输入范数 | 输出范数 | uniform 比值 |
|---|---|---|---:|
| path0 `(0,…,27)` | `w26` | `Σ_(2..6)w/4 + 3Σ_(7..11)w/4 + Σ_(12..25)w` | 19 |
| path1 `(27,26,0,…,25)` | `w0` | `Σ_(1..3)w + 3Σ_(4..8)w/4 + Σ_(9..13)w/4` | 8 |

它们分别是 19 和 8，不能写成分数 19/8。若只检查这一行，path0 取 w26=20、其余为 1，path1 取 w0=9、其余为 1，就分别得到 19/20、8/9；所以旧 uniform witness 本身没有排除所有非均匀权重。本轮下面的完整点矩阵证书才填补这一缺口。

## 4. 新负证书：两种路径的所有正权重都被固定点排除

令 P 为路径前 27 个 prefix，B 的第 j 列为 `e_(πj)-e_(π(j+1))`。在 Z 上 `BP=I`，并且 `PB=I27`。因此 T=P A(0) B 是同一个被动线性算子在零质量坐标中的表示。

旧 [`HCSN_SIGNED_STRUCTURE_AND_FINITE_HORIZON.zh-CN.md`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5824e1a5f23f7d7e735dd3bec8f9b6db2514ee4b/qualification/decentralized_learning_20261206/hcsn_signed_self_certificate/HCSN_SIGNED_STRUCTURE_AND_FINITE_HORIZON.zh-CN.md) 已指出

\[
J(u,s)=A(u)+g(u)[A'(u)s]c^T,\qquad A'(u)e_{26}=0.
\]

所以原声明的独立放宽域 `u∈[-30,30],s∈Δ28` 包含 `u=0,s=e26`，此点的 J=A(0) 与 48 份 self 权重无关。这是已有 passive-family 必要条件；本轮新增的是该点的严格数值反证。

对每条路径，记 **M=|P A(0) B|**。这是实际固定实数参考变换矩阵的逐项绝对值，并非旧回路分析里先把 feedback 放大得到的保守 upper-gain M2。加权 l1 的一步条件恰为 `M^T w<=q w`。

从 192-bit 向外区间取得 `|Tij|` 的下界，再向下量化到分母 `10^6`，得到 `0<=L<=M`。浮点仅提名以下非负、非零整数 v；通过判断只使用整数和 Fraction。

| 路径 | v 的正支持数 | `min_(vi>0) (Lv)i/vi` 的精确值 | 验证门槛 |
|---|---:|---|---|
| path0 | 27 | `13860072333/13283000000`，约 1.0434444 | `Lv >= (101/100)v` |
| path1 | 14 | `41377004983/34610200000`，约 1.1955148 | `Lv >= (101/100)v` |

v 是反证用的右向量，不是待找的路径权重 w。其余 v 分量为零并不影响反证：若 `w>0` 且 `M^Tw<=q w`，则

\[
\tfrac{101}{100}w^Tv\le w^TLv\le w^TMv=(M^Tw)^Tv\le q w^Tv.
\]

因为 `w^Tv>0`，必有 `q>=101/100>1`。故在这两条固定路径上，不存在任何正 w 使 q≤1，更不用说旧 `q_cert=1-2^-24`。不需要 LP 的 infeasible 状态，也不依赖原 q 网格和权重上限。

**排除范围严格限定为原放宽域的零质量坐标路径范数。** `s=e26` 不是已证明从 `(r,0,0)` 可达的状态；不能把全 Δ 上的反证外推成实际物理轨迹不收缩或不稳定。M 的谱半径不是 A 的谱半径，取绝对值丢弃的抵消也不代表真实动态发生同样放大。

## 5. 新正证书：同一个固定被动 A(0) 的 16 步 TV 收缩

先对保留符号的 `T^k` 做有限浮点提名，只检查 k=2、4、8、16。两条路径的 `|T^k|` 均未提名出正对角权重收缩；这是开发诊断，没有被升格为这些幂的严格不可行证明。随后检查固定被动算子的简单 TV 范数，选定 k=16、预定严格门槛 `1999/2000` 后执行整数验证。

令 S=2^192，Z1 是原 A 区间的非负下端点整数。连续四次计算

\[
Z_{2k}=\lfloor Z_kZ_k/S\rfloor
\]

得到 `0<=Z16/S<=A(0)^16`。这里只对非负 A 的下界作矩阵幂，**没有计算 `|T|^16` 来替代 `|T^16|`**。

对列随机矩阵 C，零质量 TV 诱导范数为

\[
\delta(C)=\tfrac12\max_{a,b}\|Ce_a-Ce_b\|_1
=1-\min_{a,b}\sum_i\min(C_{ia},C_{ib}).
\]

全部 378 个不同列对的下界重叠均大于 1/2000。最小对为 `(6,25)`，其精确下界为

\[
\frac{3572471146416983834051501129329916247606221057790680333}
{6277101735386680763835789423207666416102355444464034512896}
\approx0.0005691274886110975.
\]

因此 `||A(0)^16||_(TV,Z)<=1999/2000<1`。这是具体固定矩阵的严格正证书，不依赖浮点最大值。

### 5.1 复用已有块范数理论，得到一个明确的共同范数

旧 [`HCSN_SIGNED_SELF_METRIC_01.zh-CN.md`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5824e1a5f23f7d7e735dd3bec8f9b6db2514ee4b/qualification/decentralized_learning_20261206/hcsn_interval_gain/HCSN_SIGNED_SELF_METRIC_01.zh-CN.md) 已给块收缩构造。对本次 singleton A=A(0)，取 `rho=39999/40000`，有

\[
\rho^{16}\ge1-16/40000=2499/2500>1999/2000.
\]

实例化

\[
N_*(z)=\max_{0\le j<16}\rho^{-j}\,TV(A^jz).
\]

对 j<15 的项移位，对末项使用 16 步界，即得 `N_*(Az)<=rho*N_*(z)`。由于 A 为列随机矩阵，`TV(z)<=N_*(z)<=rho^-15*TV(z)`，上界约为 `1.0003750750106262`。

也可把 `(z,Az,…,A^15z)` 看作受一致性约束的冗余 lift，使用加权 block-max 范数；无需宣称原程序已经维护这份增广状态。这里是已有理论在同一真实固定 A 的实例化，不是新的一般定理，也不是 HIA 新执行。

它解释了一步路径范数失败与被动系统收缩为何能同时成立。**A(0)^16 不等于带自反馈网络沿真实状态序列的 J15…J0，也不等于任意 A(u15)…A(u0)。** 更不能把 singleton 的 N* 当作所有 u、参数版本或迁移的共同范数。

## 6. 新的具体不变域：无需用观察轨迹猜可达范围

对连续 Bernoulli，有 `B(x)<=1+max(0,-x)` 及 `B(p)+B(-p)<=2+|p|`。在固定饱和驱动 `|u|<=30` 内，所有 active 列的总退出率有精确有理上界

\[
\Lambda=\frac{2D}{dx^2}+\frac{\max_j|reference-force_j|}{dx}
+\frac{30D}{dx\,top}.
\]

使用原 binary32 位值的精确有理解释，本轮得到

\[
\frac1{1+h\Lambda}
=\frac{982252207044787437568}{1634288358978562811459}
>\frac35.
\]

由前述 Neumann 下界，R 的每列 active 留存质量至少 c=3/5。设 m=1^Tp，则原转移满足

\[
m'\ge c m+a0,\qquad a0'=a1,\qquad a1'\le(1-c)m.
\]

定义

\[
\mathcal K=\{(p,a0,a1)\in\Delta_{28}:m\ge9/25,\ a1\le2/5\}.
\]

初态 `(r,0,0)` 属于 K。若 s∈K，则 `m'>=c(m+a0)=c(1-a1)>=c²=9/25`，并且 `a1'<=(1-c)m<=2/5`，因此 K 对全部允许 u 前向不变。K 非空且凸；证明不使用样本最小值、标签或重新训练，也没有更换 reset/物理参数。

该性质适用于固定模型的实数参考状态更新，即使驱动由原 self/cross 网络产生，只要原 `30*tanh(raw/30)` 和其余固定结构不变。它不认证实际 FP32 的质量漂移、迁移/reset 新协议或改变物理参数的版本。

K 严格排除 age 顶点，表明全 Δ 的一步路径反证不能直接宣称真实可达域也无证书。下一次如研究 K 上的 signed self-family，可保留 u 的完整区间，并在 K 的 104 个顶点检查 s：aggregate `(m,a1)` 四个顶点为 `(9/25,0),(1,0),(3/5,2/5),(9/25,2/5)`，各把 active 质量放在 26 个网格坐标之一。J 对 s 仿射，故这是合法的有限顶点化；u 的连续域仍须严格覆盖。本轮没有执行这一新搜索，也没有声称它一定通过。

## 7. 执行、复核与尚未完成的工作

完整检查器、原 A 区间、两份下矩阵/整数向量、全部整数余量、16 步下矩阵、378 个重叠及有理常数分别见 [hcsn_certificate_followup.py](hcsn_certificate_followup.py) 与 [hcsn_certificate_followup.json](hcsn_certificate_followup.json)。源码重建需要包含上述冻结对象的 Git 仓库，输出采用 create-only：

```sh
python3 research/cell-r12/hcsn_certificate_followup.py \
  --git-repo /path/to/repository \
  --output /path/to/new-proof.json
```

本轮使用了三个短 NumPy 提名诊断；随后是同一 u=0 点的整数包络与可移植检查器核对。它们不是独立任务样本。没有新增 LP、网络 forward、fit、episode、HIA/VM 运行或云任务。几何核心复用旧整数实现；另一审阅者从保留 A 区间独立重算 P/B、两 L、四次矩阵平方、378 对重叠及 lift 系数，没有重跑模型。格式与最终文件身份随源码冻结记录，不能将它们写成新的神经能力成绩。

### 7.1 写入故障与完整恢复运行

增加不变域字段后的第一次输出在 JSON 写入时遭遇 `ENOSPC` 并以 exit 1 结束；随后原临时工作树消失。这份部分写入不构成通过证据。更早、尚未加入不变域的成功输出 SHA-256 为 `47c85f23c282d1a493b5b3eb382e2946a163bbb5aa5a54a32825881b0bfd251b`；这里只保留其历史已观测身份，不声称原文件仍存在。

从已推送头 `11efbf2d7eca1b159e6a9268c5ce8345e3366f9a` 恢复工作树及冻结历史对象后，重新执行了一次完整检查器。该 **recovery run** 的退出码为 0，完整 JSON SHA-256 为 `4061aa3af09a82d56cde0804f50fbf4e15fcb76083b39282bf78ef474a3d6450`，检查器 SHA-256 为 `27316a6c1124d976cb1bce27286db03219a978bf18acd84ae2a5e97c5d343411`。本次仅一次 geometry 求值，自身 CPU `0.453722542 s`、内部墙钟 `0.470602995 s`；未计子进程 CPU，也不冒充包含提名、早期核对、源码获取和独立审阅的全部成本。

命令、退出状态、标准输出、故障区分与最终格式回执见 [hcsn_certificate_recovery_receipt.json](hcsn_certificate_recovery_receipt.json)。[独立审阅](hcsn_certificate_independent_review.md) 另外记录了从已保存区间重算整数证书的成本，以及恢复后首次核对不变域常数的成本。

数学结果目前可关闭两个窄问题：原两种完整路径族不能靠继续调 q/w 解决全 Δ 目标；同一个固定被动 A 的多步正证书并非空。它还给出了无需经验挑选的真实初态不变域。**尚缺 K 上的真实 signed self-family 界、任意时变驱动/投递的乘积界、完整跨 Cell 图、FP32 误差与质量方向、参数/拓扑迁移绑定以及独立任务净收益。** 旧 96 失败与全部质量负结果保持原样。
