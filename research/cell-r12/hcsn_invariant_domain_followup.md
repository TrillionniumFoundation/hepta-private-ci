# HCSN 不变域跟进：真实初态仍排除两条原路径范数

2026-12-13，America/New_York。本文只新增一次有界数学检查，原 [固定被动点证书与不变域报告](hcsn_certificate_followup.md) 及其四份配套文件保持冻结。

## 1. 结论

**把完整单纯形收紧为已证明的不变域 K，仍不能使原两条 path-weighted l1 范数满足统一的一步 Jacobian 收缩条件。** 不需要扫描 K 的 104 个顶点：真实初始化状态 `s0=(reset,0,0)` 已位于 K；在独立放宽的 `u=0` 处，六个不同 recurrence、每个八个 Cell 的全部 48 份 self Jacobian、两种路径，共 **96/96** 个点矩阵均得到严格整数反证。

对每个点矩阵，本轮构造 `0<=L<=|P J(0,s0) B|` 及非零 `v>=0`，逐项验证

\[
Lv\ge\frac{101}{100}v.
\]

因此各个矩阵都不存在任何正路径权重 w 使 `|PJB|^T w<=q w` 且 q≤1。这比只否定一组有限权重强，但**范围仍是这两种坐标下、在完整零质量线性空间 Z 上要求的加权 l1 矩阵条件**。本文没有证明真实输入能在初始化时产生 u=0，没有宣称真实轨迹不稳定，也没有排除其他范数或多步方法。

## 2. 与前一批结果的关系

前一批负证书使用全单纯形中的纯 age 顶点。随后证明

\[
\mathcal K=\{s\in\Delta_{28}:m_{\rm active}\ge9/25,\ a_1\le2/5\}
\]

包含初态并对全部允许实数驱动前向不变，因而纯 age 顶点不属于 K。仅有旧负证书，不能判断 K 是否解除路径障碍。

本轮改用真实初态，完整保留 self-feedback Jacobian 项，补上这个具体缺口。K 的不变性没有被否定；失败的是继续在 K 上使用原两条路径、为其寻找统一正权重的一步充分条件。前一批固定被动 `A(0)^16` 的正证书也仍成立，不能被这里的 self Jacobian 反证抹去。

## 3. 固定来源、状态与实际 Jacobian

模型及冻结表仍绑定原 upstream `951e6f06b6b5a0595a3714df7767426f8e71c546` 和 carrier `5824e1a5f23f7d7e735dd3bec8f9b6db2514ee4b`；[前一批来源说明](hcsn_certificate_followup.md#2-精确模型与源码身份) 已记录原 model/backend 的更新顺序、解析守恒和实际 FP32 边界。

| 本轮直接读取的对象 | 固定 Git blob | SHA-256 |
|---|---|---|
| `hcsn_interval_gain/export-attempt-01/TABLES.json` | `0993ee42752389f1f44ce81e382726c85e4392ec` | `536c3e2b41e06e343e5eb0afd28a5dda042bee7aa08afc9686e230d076fb1c79` |
| `hcsn_signed_self_certificate/source_v2/contract.py` | `f4a1c48a3420d8e19fcfb2b5a5bfb32ca6e88637` | `35e6bb32f5eec299f1ded9000484b76931ab3cdf2681a88ca0873c5c6f8f8e9c` |
| `hcsn_signed_self_certificate/source_v2/verify.py` | `194f2842efdfaa66d9a665e1e8768ddbf1945f20` | `909c24eb01c587e68fd8af0a754f49a8d53a6b9b45103488a876a5f717e10b4b` |

这些路径位于 carrier 的 `qualification/decentralized_learning_20261206/` 下。十二份 parent 中 frozen/program16_11 的 recurrence 逐 seed 相同，去重为六个不同 recurrence；没有把重复父体视为十二组独立参数。每个 self 系数都由原 binary32 位值的精确实数乘法重建：

\[
c_i=\sum_{k=0}^2 F_{ik}(w_{\rm self})_k.
\]

状态维数为 26 active 加两个 age。`r[2]=1/4,r[7]=1/2,r[12]=1/4`，其余 reset 分量为零。因此

\[
s_0=(r,0,0),\quad m(s_0)=1,\quad a_1(s_0)=0,\quad s_0\in\mathcal K.
\]

对 `u=0`，饱和导数因子 `g=1-(u/30)^2=1`。使用旧几何核心的一次 192-bit 向外包络，计算 A 与 A′，然后针对每个 Cell 构造完整 signed Jacobian：

\[
J(0,s_0)=A(0)+[A'(0)s_0]c^T.
\]

这里没有把 J 替换成被动 A，也没有在求和前对 feedback 项取绝对值。几何使用连续 Bernoulli 和精确实数 resolvent；系数虽来自 binary32，后续并未逐算子 round32。

## 4. 下界与反证方向

两种固定路径仍为 `π0=(0,…,27)`、`π1=(27,26,0,…,25)`。P 求前 27 个 prefix，B 的第 j 列为 `e_(πj)-e_(π(j+1))`；`PB=I27`，`BP=I` 在 Z 上成立。

先保留符号形成

\[
T=PJB=PAB+(PA's_0)(c^TB),\qquad
(c^TB)_j=c_{\pi_j}-c_{\pi_{j+1}},
\]

再对 T 的完整区间取逐项绝对值下界。下界向下量化到分母 `10^9`，记为 L。初态加权 A′、prefix、c 差分的乘法均用整数/Fraction 向外舍入；不复用原 `verify.project`，也不使用旧候选权重。

NumPy 仅在每个 signed T 的区间中点上提名 `|T|` 的 Perron 右向量，再量化为非负整数 v。源码在执行前固定检查门槛 `101/100` 和量化分母 `10^9`；每个候选仅提名一次，没有调 q、重复 LP 或增加顶点补救。通过判定只检查整数余量

\[
100(L_{\rm num}v)_i-101\cdot10^9v_i\ge0.
\]

若存在 `w>0`、`M^T w<=q w`，其中 `M=|T|`，则

\[
\frac{101}{100}w^Tv\le w^TLv\le w^TMv
=(M^Tw)^Tv\le q w^Tv.
\]

因 `w^Tv>0`，得到 q≥101/100>1。v 的部分分量为零并不破坏这一推导。L 是**实际 signed J 变换后绝对值的下界**，并非某个保守回路增益上界的下界。

本轮不把 signed J 的元素强行限制在 [0,1]。存档中 `|PJB|` 的最大元素包络上界约为 1.00183874；被动 A 的随机矩阵性质不能误用为 J 的逐项非负性或单项上限。

## 5. 全部 96 个点证书

下表范围是每份证书 `min_(vi>0)(Lv)i/vi` 的近似展示；实际判定和存档使用精确分数。每个 Cell 的两份完整 L、v、全部余量、self 三元组及 c 均保留在 [结果 JSON](hcsn_invariant_domain_followup.json)。

| recurrence seed | path0：8 个 Cell 的最小比值范围 | path1：8 个 Cell 的最小比值范围 | 严格反证通过数 |
|---|---:|---:|---:|
| 65201 | 1.043566848–1.043738538 | 1.190894342–1.196008517 | 16/16 |
| 65203 | 1.043591869–1.043748988 | 1.191917432–1.196304564 | 16/16 |
| 65209 | 1.043590156–1.043793609 | 1.189432178–1.196637356 | 16/16 |
| 65311 | 1.043561431–1.043754118 | 1.191539740–1.195933420 | 16/16 |
| 65317 | 1.043560106–1.043678243 | 1.192151483–1.196599319 | 16/16 |
| 65323 | 1.043556239–1.043730509 | 1.192075912–1.195924250 | 16/16 |

path0 的全体最小值在 `65323_cell7_path0`：

\[
\frac{6927020396606929}{6637898500000000}
\approx1.0435562394644824.
\]

path1 的全体最小值在 `65209_cell7_path1`：

\[
\frac{33304100971}{28000000000}
\approx1.1894321775357144.
\]

path0 的 48 个 v 均为 27 个正分量；path1 均为 17 个正分量。全记录最小整数余量为零，来自零支持坐标；并不削弱 q≥1.01 的严格结论。浮点谱半径提名范围分别约为 1.043556899–1.043794210 和 1.196720879–1.196915609；这些数只说明提名过程，未用作证明。

## 6. 已执行工作量与可复核性

[检查器](hcsn_invariant_domain_followup.py) 提供两个分离进程入口：

```sh
python3 research/cell-r12/hcsn_invariant_domain_followup.py run \
  --git-repo /path/to/repository --artifact /path/to/new-output.json
python3 research/cell-r12/hcsn_invariant_domain_followup.py check \
  --git-repo /path/to/repository --artifact /path/to/new-output.json
```

`run` create-only 写入完整输出。`check` 从保存的 A/A′ 包络和重新读取的原 TABLES 重建 96 份 signed 投影、下矩阵与整数余量；不 import NumPy、不运行 geometry。它是同一检查器的无浮点重算入口，不冒充第二套独立几何实现。另由独立审阅者只读核对存档与原表，见 [独立审阅](hcsn_invariant_domain_followup.independent_review.md)。

| 实际执行 | 结果 | 自身 CPU / 内部墙钟 |
|---|---|---|
| 一次新 geometry、96 次浮点提名、96 次整数判定 | exit 0；96 通过、0 未解析 | 2.461713210 s / 1.771048478 s |
| 分离 `check` 进程 | exit 0；96 份一致；NumPy 未导入、geometry=0 | 1.203795351 s / 1.208676775 s |

NumPy 提名函数累计自身 CPU 约 0.059804 秒、墙钟约 0.059670 秒，包含在第一行成本内；不得再次相加为新增独立运行。进程自身 CPU 可包含多个计算线程。成本不包括子进程 CPU、人工源码阅读和独立审阅。

没有失败的数值运行或反证未解析记录；没有新增 LP、fit、model forward、任务 episode、HIA/VM 或云请求。K 的 104 个顶点检查数为零，因为初态已经给出全部所需反证。这些 96 项是参数/范数组合，不是 96 个独立任务样本。

完整 JSON 为 1,804,811 字节，SHA-256 `1cb114688ecd71c7aa5a82cb795e251392f834b6ef50c56d3cffab6b86881860`；检查器 SHA-256 `09d7e9935550398c5ccb7577b2273c39f5bb87e35cb040b94dbb1a17aa8acc32`。A/A′ 的紧凑编码摘要为 `a639e6132e0c4e09c3b324273011d1c5a3249afd5d1318b8fc1cc913b83b0b50`。执行与最终格式记录见 [回执](hcsn_invariant_domain_followup.receipt.json)。

## 7. 可以停止的搜索与仍然开放的问题

可以停止为这 48 个固定 self block 在 `[-30,30]×K` 上继续调整原两条路径的正权重；即使逐 Cell 单独选 w，也无法越过本轮每个点矩阵的必要条件。扫描其余 K 顶点不会撤销已经成立的点反证。

不能停止的是更合适的数学目标研究。可行的后续方向需要改变范数类、考察真正的多步 Jacobian 乘积，或者推导保留真实输入与状态耦合的更小目标族；它们各自需要新的严格充分条件及实际模型绑定。仅把相同两路径的 LP 跑得更久已无意义。

这里仍有明确边界：s0 是真实初态，但 `(u=0,s=s0)` 只是原输入/状态独立放宽族中的合法点。TABLES 的 recurrence 本身没有证明给定实际 input/bias 能同时实现该组合。s0 位于 K 边界，本轮排除的是声明在完整 Z 上的统一矩阵范数条件，未证明所有该方向扰动都由真实可达状态或允许输入产生。不能据此推出实际物理轨迹不收缩、不稳定，或所有其他范数失败。

实际逐操作 FP32、跨 Cell、异步投递、参数/拓扑切换及迁移、任务净收益和 RSI 仍不在本证书范围内。
