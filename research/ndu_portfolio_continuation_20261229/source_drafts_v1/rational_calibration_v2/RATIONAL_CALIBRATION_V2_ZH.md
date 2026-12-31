# 有理数置信半径与未决标签分布界 V2

状态：DRAFT_NOT_AST_OR_EXECUTED。本文给出可实现的向上包络和配套源码。当前只完成推导与文本创作；没有 Python 解析、导入、半径求值、案例、采样或模型执行。

## 1. 要闭合的实现问题

已发布的 LAW_CONSTRAINED_NDU_TRAINING_V2_ZH.md 对第 j 行的 n 次已确认抽样使用

\[
\varepsilon_{j,n}=\min\left\{1,
\sqrt{\frac{K_j\log2+\log(Nn(n+1)/\delta)}{2n}}\right\}. \tag{1}
\]

其中 N 覆盖本轮全部已声明 generation、历史和动作行，K_j 是该行的联合结果数。该结论依赖完整分析过滤族下的固定行条件律、可预测访问、已确认抽样成员及共同预算。一次正确的数值计算不能验证这些统计前提。

本模块的目标是返回严格不小于 (1) 的有理数，并把它接到任意缺失标签的补全集合。没有浮点 log、sqrt 或对数正态近似；用于根的唯一数值原语是 Python 整数 isqrt，其语义必须由实际运行环境另行核验。

## 2. 不使用浮点数的对数上界

对于 n≥1，令

\[
x=\frac{2^K N n(n+1)}{\delta}=\frac{A}{D}>1,\qquad
B=\min\{b\in\mathbb N:A\le D2^b\}. \tag{2}
\]

B 可以由 A、D 的整数位数和一次移位比较得到。设 b=max(0,bit_length(A)-bit_length(D))；若 A>D2^b 则加一。整数位数给出候选与正确值至多相差一，返回后再检查 A≤D2^B 以及 B>0 时 A>D2^{B-1}。因此 B=ceil(log_2 x)，且 log x≤B log2。

为包络 log2，取任意固定 J≥1：

\[
L_J=2\sum_{j=0}^{J-1}\frac{1}{(2j+1)3^{2j+1}}
+\frac{9}{4(2J+1)3^{2J+1}}. \tag{3}
\]

由对 [0,1/3] 上的几何级数逐项积分，

\[
\log2=2\int_0^{1/3}\frac{dt}{1-t^2}
=2\sum_{j=0}^\infty \frac{1}{(2j+1)3^{2j+1}}.
\]

尾项的分母 2j+1≥2J+1，于是

\[
0<2\sum_{j=J}^\infty\frac{1}{(2j+1)3^{2j+1}}
\le\frac{2}{2J+1}\frac{3^{-(2J+1)}}{1-1/9}
=\frac{9}{4(2J+1)3^{2J+1}}.
\]

故 log2≤L_J，全部系数都是有理数。实现固定 J=8，每次最多八个前缀项及一个尾界。作为手工核式，J=1 给 L_1=25/36，J=2 给 L_2=1123/1620；这不是已运行的 J=8 数值结果。

由 (2)–(3)：

\[
\frac{\log x}{2n}\le t:=\frac{B L_8}{2n}. \tag{4}
\]

## 3. 有理平方根的向上取整

固定 S=2^{32}。对 t=a/b≥0，先令 r=floor(sqrt(floor(aS²/b)))；它等于 floor(S sqrt(t))。若 r²b<aS² 则加一。最终检查

\[
r^2b\ge aS^2,\qquad r=0\ \text{或}\ (r-1)^2b<aS^2.
\]

因此 r=ceil(S sqrt(t))，且

\[
\sqrt t\le r/S<\sqrt t+2^{-32}. \tag{5}
\]

实现返回 \(\bar\varepsilon=\min(1,r/S)\)。若 t≥1，直接返回1。当原式 (1) 被截断为1时，包络也返回1；当原式小于1时，向上取整和最终截断仍保证 \(\bar\varepsilon\ge\varepsilon\)。n=0 时返回1，不调用 (2) 的公式。

这是有理外包络，不是原始超越数的精确值。B 的向上取整会产生额外保守性；固定 32 位 dyadic 精度还留下最多一个网格间距的加宽。因此本实现不宣称在无界 n 下半径严格趋零，也不宣称是最紧置信半径。

## 4. 任意缺失标签的精确几何

设 n≥1 个抽样成员已经确认，k_i 个结果已经揭示为类别 i，m=n-Σ_i k_i，α=m/n。未揭示结果不要求随机缺失。真实的离散经验补全集为

\[
D=\{(k+r)/n:r_i\in\mathbb Z_{\ge0},\ \sum_i r_i=m\}.
\]

记 l_i=k_i/n。采用连续凸外包络 C=conv(D)：m>0 时，各顶点 l+αe_i 都在 D 内，而 D⊆C；m=0 时两者均为单点。因此

\[
C=\{s\in\Delta_K:s_i\ge l_i\},\qquad
d(q,C)=\sum_i(l_i-q_i)_+. \tag{6}
\]

当 n=1、k=(0,0)、q=(1/2,1/2) 时，d(q,C)=0 而 d(q,D)=1/2，因此式 (6) 只对连续 C 声称精确。真实完整经验分布仍在 D⊆C 内，采用 C 的覆盖和以下误差界保持有效。

对于任何 s∈C，TV(q,s)=Σ_i(s_i-q_i)_+≥Σ_i(l_i-q_i)_+。为达到该下界，先将每个 q_i<l_i 的坐标提升至 l_i；其余坐标的总剩余容量 Σ_i(q_i-l_i)_+ 等于 d(q,C)+α，足以转移所需质量 d(q,C)。因此存在 s∈C 达到等号。

每个 s∈C 都可写为 l+αr，其中 r∈Δ_K（α=0 时 C 为单点），故 diam_TV C≤α。若真实行律 p 与 C 的距离不超过 ε，则紧集性保证存在 s_p∈C 满足 TV(p,s_p)≤ε。令 s_q 为 (6) 的最近点，则

\[
\operatorname{TV}(p,q)
\le\min\{1,\varepsilon+\alpha+d(q,C)\}=:\eta. \tag{7}
\]

当 d(q,C)≤ε，即 q 也位于这个置信邻域时，可进一步只使用成员条件得到较粗界 min(1,2ε+α)。本模块同时返回 (7) 和该成员界；q 不在邻域时，成员界返回 None，而 (7) 仍为条件于真实 p 覆盖的有效界。

n=0 时 C=Δ_K、α=1，所有 k_i 必须为0，返回 η=1。实现没有以 q 或已观察标签填补未决质量，没有 observed-only 归一化，也没有以缺失概率为零继续推断。

## 5. 代码合同

公开接口为 rational_calibration_v2.py 中的 confidence_radius 与 completion_law_bound。两者只使用显式参数，返回 frozen dataclass；没有文件、网络、媒体、模型、NDU 或状态提交。

| 参数 | 固定范围 |
|---|---|
| K / counts 长度 | 1至16 |
| N | 1至2^31-1，已声明行数 |
| n | 0至2^63-1，已确认抽样数 |
| δ | 严格 Fraction，0<δ<1 |
| q、ε | 严格 Fraction，0≤值≤1；q 精确和1 |
| 输入 Fraction 分子/分母 | 各不超过128位、规范形式 |
| counts | 普通 int 的 tuple；逐项0≤k_i≤n，Σ k_i≤n |
| 拒绝类型 | float、bool、list、Fraction子类、未知或越界数值 |

confidence_radius 内部的 A 小于2^301，因此 B≤301。八项 log2 包络与一次整数平方根具有固定表达式规模；补全集合计算最多16个坐标。V2 在普通 int 类型检查后立即拒绝超128位分子或分母，再执行符号、范围和 gcd 检查。超位对象由调用方预先分配的内存不属于本模块分配；模块不会先对它执行 gcd。128位输入分母在相加时可以扩大，本模块不声称所有中间量仍为128位，也不把 Fraction 运算当成恒定物理成本。

结果中的 statistical_premises_verified 和 true_law_coverage_verified 始终为 False。字段保留数学条件与外部证据的区别，不能因 API 返回一个有理数就把自然样本标成已校准。Python 私有属性恶意篡改、monkeypatch、同进程任意代码执行不属于这些纯函数的输入隔离保证。

将半径送入补全函数时，调用方必须核对同一个 K、N、n、δ、generation、历史、动作和抽样成员。当前两个基础函数没有把 origin 或 row identity 当作权限。下一层适配器必须绑定同一行；不允许拿另一行的半径和当前 counts 拼接成自然覆盖结论。

## 6. 直接送入 NDU 的接口

在 Law V2 的同一条件覆盖事件上，使用 (7) 的 η 替换点模型误差递推中的 TV 上界：

\[
D_n=\min\{M,C_0(\max_yD_{n,y}+L\eta_n+d_{c,n})\},
\quad
C_0=(1+\rho-\lambda)^{-1},\quad
L=M+\beta M^2/2.
\]

终端预测先投影至 [-M,0]，真实及预测成本非负，旧新策略和所有动作行使用共同预算；这些前提由 Law V2 给出。本模块没有计算该递推，没有取得 terminal 或 cost 误差，也没有自动接受一次训练更新。未知误差继续保持未知。

## 7. 固定手工预期与下一步资格

以下是源码审阅用的手工预期，不是实际调用结果。

| 场景 | 精确预期 |
|---|---|
| n=0，任意合法 K,N,δ | radius=1 |
| K=2,N=1,n=1,δ=1/2 | x=16，B=4；t>1，radius=1 |
| n=10，counts=(2,3,1)，q=(1/10,3/5,3/10)，ε=1/10 | α=2/5，d=1/10，η=3/5，成员界3/5 |
| n=4，counts=(1,3)，q=(1/4,3/4)，ε=1/8 | α=0，d=0，η=1/8，成员界1/4 |
| n=4，counts=(1,3)，q=(3/4,1/4)，ε=1/8 | d=1/2，η=5/8，不在邻域，成员界None |
| 所有 n 个结果未揭示 | α=1，d=0，η=1 |

实际资格应核对 B 的双侧整数不等式、dyadic 根的相邻整数不等式、全部补全几何预期及域拒绝。对照不能用候选自身输出生成预期。输入、源码与负例须在执行前固定；新运行由 Runtime 单一执行。

## 项目依据

Law V2 正文及独立数学审阅已经发布于 main 的 ecbec8d2b56780f706d6e0d5b44fc528086f6700：

- research/ndu_portfolio_continuation_20261229/theory_drafts_v1/law_constrained_ndu_training_v2/LAW_CONSTRAINED_NDU_TRAINING_V2_ZH.md，Git blob ae2c7420ad67ad4a83b8a425f5cb4f118e1e786e。
- 同目录 INDEPENDENT_MATHEMATICAL_REVIEW_V2.json，Git blob 59230369ec0fe9c7f09d8d6877f21c69de7022f6。

本文的有理包络和源码是新增推导；不把前述论文通过当成本模块已通过 AST、实现独立审阅或实际运行。
