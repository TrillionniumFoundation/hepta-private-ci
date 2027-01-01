# 预定活动时钟：独立数值资格参考 v1

本目录冻结 25 个输入案例、独立参考源码和首次运行前的比较协议。当前仅完成 AST、JSON、文件字节及 SHA-256 核对；没有导入参考模块，没有调用模型、Gaussian 函数、积分器或候选实现。科学结果必须由后续实际运行另行记录，不能从本文件推断通过。

适用域是 `scheduled_clock_new/THEORY_ZH.md` 的确定性正分段常数活动时钟、固定正扩散系数、固定 reset 与物理不应期，以及单个活动位置或已有年龄初态。该资格不覆盖反馈时钟、状态依赖时钟、随机控制、原 R17 模型或全 HCSN 集成。

## 1. 独立性及实际依赖

本参考的作者只读了上述数学稿和冻结 R19 v4 源码，没有阅读 `scheduled_clock.py`。非恒定时钟的首达 CDF、首达密度、吸收核、更新积分、积分分段及计数缓存均在本目录独立实现，不调用候选产生 oracle。

两侧使用同一更新方程，以及由 Fubini 得到的事件窗口概率公式。这是已披露的共同数学来源，不能称为独立数学定理证明。实现独立性来自不同的函数与求积代码；常时钟还由先前冻结的完整 Gaussian 有限和检验一般更新积分。候选和常时钟参考可以分别加载同一冻结 R19 字节；这种情形不构成独立底层算术。

常时钟依赖是 R19 v4 原件的逐字节副本 `r19_transient_reference.py`，原件来自：

`runtime_compute_new/public/r19_colab_v4/frozen_source/tools/hcsn/stateful_linear_operator_20261231_r19/transient_reference.py`

其 SHA-256 为 `06c42cb344ffdb3e682c413ce5abf0943c6682006170e14b42abdbe3fe4a3363`。这个依赖自身使用 SciPy 的 Gaussian 特殊函数；非恒定分支使用 `math.erfc/exp/expm1` 和 NumPy 固定 Gauss–Legendre 节点，不使用该依赖的数值核。非恒定分支的直接 CDF 公式适用于本预注册小面板，未宣称它具有 R19 在大参数范围内的稳定性保护。

## 2. 固定 API 与数据顺序

入口为 `independent_clock_reference.run_reference(case, order)`。`case` 从 `CASES.json` 原样读取。时钟的 `starts` 是绝对时间断点，第一段须覆盖 `start`；`time` 是持续时间；所有 `targets.event_times` 都是从同一个 `start` 出发的经过时间。事件密度的查询不把初态重新放到该查询时刻。

一个完整输入形状如下，数值与冻结面板一致：

```json
{"id":"two_event_fast_then_slow","reference":"legendre",
 "beta":0.5,"diffusion":0.32,"reset":0.8,"refractory":1.0,
 "starts":[0.0,0.5],"rates":[2.0,0.5],"kind":"active",
 "coordinate":0.4,"time":1.5,"start":0.0,
 "targets":{"active":[0.16,0.48,0.8,1.2],"age":[0.0,0.2,0.6,0.9],
 "tail_numbers":[1,2,3,4],"event_times":[0.0,0.375,1.125,1.5]}}
```

返回对象包含 `id, method, quadrature_order, complete_event_bound, atoms, active_mass, age_mass, tails, moments, active_density, age_density, event_density, total_operational_time, first_activity_operational_time, counters`。

列表形状固定为 `tails=[{number,value}]`、`active_density=[{y,value}]`、`age_density=[{z,value}]`、`event_density=[{number,time,value}]`。事件行按照 **number 外层、event_times 内层** 排列。`moments` 的两个键是 `mean`、`second_moment`。这些结构中的 `value` 在实际运行后才产生，本目录没有预填候选结果。

`atoms` 为 `[]` 或唯一单位原子 `[{"kind":"active"|"refractory","coordinate":float,"mass":1.0}]`。零时间活动态保留其位置；已有年龄且尚未退出时位置是实际年龄加持续时间；恰好退出时是 reset 位置的活动原子。原子不计入连续密度，已有年龄对应的旧事件不计入新计数窗口。

## 3. 常时钟完整参考

当速度恒为 \(\rho\) 时，构造

\[
\texttt{ConstantClockModel}(\beta,D,1/\rho,a,h),
\quad
\texttt{TransientLaw}(\text{model},\text{kind},\text{coordinate},T,
\texttt{max\_terms}=8).
\]

直接调用冻结依赖的 `active_mass`、`age_mass`、`active_density`、`age_density`、`count_tail` 和 `count_moments`。`atoms` 及完整层数也取该 law。对第 n 个新事件的密度，则调用同一依赖的 `passage_density(model, x_*+(n-1)*a, t-sigma-(n-1)*h)`；不在支持域内时为零。

这保留全部 Gaussian 有限和。常时钟只调用一次参考（传入 order=96，但返回 `quadrature_order=null`）；重复调用同一闭式不能被统计为 48/96 收敛试验。其计数器只记录本适配层的 R19 公共 API 调用次数及 passage-density 调用次数，不伪装成该依赖内部算术次数。

## 4. 非恒定参考的独立积分

所有绝对断点及起点先转成其实际 binary64 值的精确 `Fraction`，随后精确相减，得到相对断点。求 \(A(s,t)\) 时对相对区间的有理段长与实际浮点速率做精确积分，最后转换为浮点。代码从不先形成浮点绝对终点 `start+time`。

首达 CDF 采用

\[
G_x(v)=\Phi\!\left(\frac{\beta v-x}{\sqrt{2Dv}}\right)
+e^{\beta x/D}\Phi\!\left(\frac{-\beta v-x}{\sqrt{2Dv}}\right).
\]

首达密度和吸收核取共同理论稿的显式公式。\(\beta<0\) 时不归一化亏损首达分布，也不丢弃剩余活动质量。

更新密度 \(q_n\)、活动质量和活动密度分别按共同理论稿式 (1)、(5)、(3) 实现。只求完整有限层数

\[
N_T=1+\left\lfloor\frac{T-\sigma}{h}\right\rfloor.
\]

恰好落在支持端点时，最后一层可以恒为零；该层仍属于公式给出的完整界，不用较小截断冒充完整结果。

年龄质量独立计算事件窗口概率。给定 \(\sigma\leq L\leq T\)，第一事件为

\[
P(L<\tau_1\leq T)=G_{x_*}(A(\sigma,T))-G_{x_*}(A(\sigma,L)).
\]

对 \(n\geq2\)，条件于前一个事件 \(\tau_{n-1}=u\)，下一次活动开始于 \(u+h\)。因此由非负核的 Tonelli/Fubini 交换，

\[
P(L<\tau_n\leq T)=
\int_{\sigma+(n-2)h}^{T-h}q_{n-1}(u)
\left[G_a(A(u+h,T))-
\mathbf1_{u+h<L}G_a(A(u+h,L))\right]du.
\]

取 \(L=\max(\sigma,T-h)\)，在长度 h 的窗口内至多一个新事件，所以对所有完整层求和恰等于终态年龄质量。取 \(L=\sigma\) 得计数尾。此实现独立于活动质量，不用 `1-active_mass` 制造总质量恒等式；直接事件窗口积分也避免计算两个大计数尾再相减。

每段采用固定 48 或 96 点 Gauss–Legendre。分段位置包括所有时钟断点按整数个 h 平移后的点、支持端点 \(\sigma+jh\) 和窗口公式的 \(L-h\)。在每段 \([l,r]\)，先固定代换

\[
u=l+(r-l)\sin^2\!\left(\frac{\pi(\xi+1)}4\right),\qquad
\frac{du}{d\xi}=(r-l)\frac\pi4\cos\!\left(\frac{\pi\xi}2\right).
\]

这使 reset 位置 \(y=a\) 的活动密度中的可积平方根端点奇性被展开；目标数组明确包含 \(y=a\)，没有排除这个困难点。代换和分段在首次执行前固定，未根据结果挑选规则。权重、函数值及最后的质量均不裁剪、不归一化；数值不可表示或资源不足直接拒绝。

## 5. 面板与门限

25 案由 17 个 R19 常时钟参考、7 个独立分段参考、1 个精确年龄原子组成。前 12 个常时钟案遍历速度 \(1/2,1,2\)、正负漂移与活动/已有年龄初态；另有零时间、退出前、精确退出及大起点活动案。分段面板包含两个两事件表、一个三事件表、非零绝对起点后缀、同总时钟已有年龄反例和大起点内断点。

7 个分段案都分别调用 48 与 96，但只有两事件的两案和三事件的一案真正使用正长度积分。其余案由有限支持退化到首达 CDF 或原子，双阶输出一致只说明同一解析退化的复算一致，不能计作积分收敛证据。整个计划共 32 次参考调用。

所有数值比较采用预注册的 scaled absolute 门：

\[
|v-r|/(1+|r|)\leq2\times10^{-8}.
\]

同门用于 48/96 比较、候选对 96 点或闭式参考比较、以及独立求得两质量之和对 1 的比较。原子结构、查询坐标、事件编号、完整层数、案例身份要求精确匹配。门限是实数公式的数值资格标准，**不是严格向外误差界**。不得在首次运行失败后抬高门限、替换参考或删除案例；需要修正时保留本版全部失败前缀、输入、环境和原始输出，再单独编号新版本。

每个新参考 law 的事件层上限 8、求积节点上限 1,000,000、事件缓存条目上限 200,000。实际面板最大层数 3。预算是参考中的显式计数上限，不是全进程 CPU/内存上限；原始计数必须保存。预算不足不能截断返回。

## 6. 两个机制回归

已有年龄反例取 \(h=1,z=1/2,T=3/4\)。恒速 1 和前半段速度 1/2、后段速度 2 的总操作时间都为 3/4；实际活动期间操作时间分别为 1/4 和 1/2。因严格正距离首达密度在正时间为正，新事件概率严格不同。资格应核对相同总时钟、不同活动时钟与严格分离的首达概率，不能把累计操作时间当作完整状态。

大起点为 \(2^{53}\)，持续时间为 3。活动态回归取 \(h=8,x=a=1,\beta=0,D=1\)：恒速 1 的第一计数尾为 \(G_1(3)\)；在绝对断点 \(2^{53}+2\) 从速度 1 改为 2 的尾为 \(G_1(4)\)。这些实际检查活动等待，能暴露先作浮点 `start+time` 而把持续时间误变为 4 的缺陷。另一个大起点已有年龄原子只检查物理年龄仍增加 3，**它不能单独检出活动时钟的旧缺陷**。

`REFERENCE_MANIFEST.json` 绑定本目录的源码、案例、协议、依赖与本说明。外层实际运行闭包负责核验文件身份、环境版本、候选身份及原始结果；本参考 API 不自行宣称完成了文件哈希验证。
