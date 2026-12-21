# 固定 48 方向上的单次 LP 恢复与原单位精确证据

本稿是新方法的静态设计。它不报告一次已经执行的 LP，也不改变任何已冻结实验。作者未执行求解器、模型、VJP、范数核、codec 或接收器。唯一运行和 Git ref 调度者仍为 ROOT。

## 1. 实质问题与固定数据范围

上一轮 signed-κ / norm2d 作业完成了三个真实端点；独立接收任务 `1a29679c42e-d253-1d07` 正常结束，进行了 23,279,212 项检查。保存的结论是 PARTIAL_RESTORATION，λ=1 是部分恢复点，θF 仍为空。原 96 行中它通过 79 行，不能进入以共同可行 θF 为前提的两个目标臂。这个事实来自独立 RESULT 和 ROOT 完整接收，不是本文件新做的数值计算。

独立 MODEL 的当前代理证据为：原单位候选弹性量约 7.4558771e−8，原点弹性量约 1.0328160e−6，精确弱对偶下界为 0。它只把代理最优值夹在 [0,t_required]，并未证明该方向族能让弹性量为零，也未证明不能。旧 16×16 次有限投影轨迹不能替代一个有明确 primal/dual 证据的 LP 求解。

本包只读取四份不可变数据：

| 角色 | Git blob |
|---|---|
| 原 FINITE_PROPOSAL | f6703b2dcfb8f9592165a01cf5dba377d5579034 |
| 原完整 ARTIFACT_MANIFEST | 70fcff8aa485390980c8b97c2df6e5314d7c8801 |
| 独立 REPRESENTED_MODEL | 213df7a02549dcc06d3a8b9fe6c709e6f8d98714 |
| 独立 RESULT | a24e93d04a6525ab573894288d92e66f618429d2 |

四份数据的 SHA256、字节数和实际源路径全部写入 INPUT。执行时仅打开新任务的平面副本。原绝对路径只保存来源身份。原 proposal 位于原 manifest；独立 RESULT 指向同一 manifest，并逐字绑定独立 MODEL。新程序重新检查这一数据链，重新计算旧系数的 96 个原单位线性变化，不重跑旧 Hildreth。

重要边界：独立接收已经证明了“保存 A 的模型重建”以及真实端点的相应事实，但没有重新计算 48 条 VJP、全 Gram 或原范数核。本包仍把这个固定 A 当作已接收的数据对象，不把它扩大成精确真实 codec Jacobian。

## 2. 原问题、上取整问题与保留的策略类

记原始基点为 θ0，48 个已固定方向为 B_j。保护的 adapter 与 text-head 四块先作投影，随后在该投影后的方向上计算尺度和全部收缩；本包不重新改变这一顺序、不改变任何列尺度。系数 c 满足

\[
\|c\|_1\le1,\qquad D=\sum_{j=1}^{48}c_jB_j.
\]

该限制与原 headroom、名义 L2 半径 127/1024 的证明一起提供名义方向控制。F64 顺序组合、box4 投影和 F32 RNE 后的实际总编辑半径仍必须在后续独立验收中满足 \(\|\theta-\theta_0\|_2\le1/8\)。名义方向族的命题不替代真实参数字节门。

每个 i 是 law-major 的 3 律 × 8 个 train context × 4 个模态，共 96 行。原始阈值 κ_i 不变；d_i=κ_i−Q_i(θ0) 是带符号缺口。它允许在已有余量内下降，不恢复被取消的额外 \(A_i c\ge0\) 门。text 的 24 行仍保留，原固定数据满足 Q_i=κ_i=1、A_i=0。

A 的 48×48 个 binary64 词被解释成精确有理数。continuous/fine 的对应代理行共享已有连续 VJP；legacy 对应既有固定 Hamilton proposal 行。这是原代理模型的定义，不是新的三律导数等价定理。定义

\[
P_d=\min_{\|c\|_1\le1,\;t\ge0}
 \left\{t:A_i c+t\ge d_i,\quad i=1,\ldots,96\right\}.
\]

保存的 \(\bar d_i\) 是大于等于 d_i 的最小 binary64 数；新源用相邻浮点数和精确 Fraction 核实这一点。数值求解器实际使用 \(P_{\bar d}\)。令
\(t_0=\max(0,\max_i d_i)\)、\(\bar t_0=\max(0,\max_i\bar d_i)\)。
c=0 是两个问题各自的可行上界。数值 LP 加上 \(t\le\bar t_0\)，不改变其最优值；不把 \(\bar t_0\) 当作 exact-d 问题的原 t0。

若 \(\epsilon_d=\max_i(\bar d_i-d_i)\)，则

\[
P_d\le P_{\bar d}\le P_d+\epsilon_d.
\]

第一不等式来自约束单调性。第二个来自：对同一 c，所需最小弹性量至多增加 \(\epsilon_d\)；在紧系数球上取最优即可。若限制 t 的上界，c=0 本身保证不会因为这一比较使最优值丢失。程序仍分别输出两个区间与原单位 flags，不用这个极小转换误差掩盖真实媒体误差。

## 3. 新 γ 与正行尺度：相同可行集，不是相同有限轨迹

新参数化固定为

\[
\gamma_{\rm LP}=\operatorname{ceil\_pow2}(\bar t_0),\quad t=\gamma_{\rm LP}\tau,
\]

零情形约定 γ=1。非零情形有 \(1/2<\tau_0=\bar t_0/\gamma_{\rm LP}\le1\)。这与旧 γ=max(原 t0,最大 A 元素) 的规则不同，避免旧 τ0 可能非常小的问题；本稿不据此承诺数值算法收敛速度。

使用 \(c=u^+-u^-\)，97 个变量依次为 48 个 u+、48 个 u− 和 τ。保留原 195 个行位置：

- 96 个质量位置；
- 96 个非负系数部分；
- 1 个 \(\sum(u^++u^-)\le1\)；
- 1 个 τ≥0；
- 1 个 τ≤τ0。

当且仅当 \(\bar d_i\le-\|A_i\|_\infty\)，质量行在 L1 球与非负 t 上冗余。因为 \(A_i c\ge-\|A_i\|_\infty\)，该条件足以保证质量不等式。冗余位置在数值系统中保留零行；它的原 A、d、κ、law、context、modality 仍全部进入有理审计。不能删除 A=0、d>0 的行。

对每个完整 97 维行 G_i，选最小正二次幂 s_i≥\(\|G_i\|_\infty\)，零行取 1，再除以 s_i。source 逐字核对所有除法均精确可表示，不允许用浮点近似的“几乎相等”替代换元。所有数值矩阵项及 RHS 的绝对值不超过 1。负 RHS 的范围来自未被筛掉时 \(-\bar d_i<\|A_i\|_\infty\)，正 RHS 来自 \(\bar d_i\le\bar t_0\)。

正行尺度不改变交集。它也不单独改变精确算术下 Hildreth 的同序 primal 轨迹；本方法的有限轨迹改变来自新坐标和新的求解算法。本包只调用一次 HiGHS-ds，不把它称为旧有限投影的逐步等价重放。

## 4. 数值求解的精确合同

本包针对官方 SciPy 1.17.0，两份 Python wrapper 的完整 SHA256 在源码中固定。采用 highs-ds，一次调用；time_limit=4 秒、maxiter=10000、threads=1、parallel=False、presolve=True。primal 与 dual feasibility tolerance 均为 1e−10，small_matrix_value=1e−12。steepest-devex 是该 API 接收的固定选项，不声称库内部使用与名称完全一致的独立手写实现。

SciPy 的 parallel 参数必须是 bool；其 wrapper 将 False 转为 HiGHS 的字符串 off。直接传字符串 off 会被该 wrapper 警告并改用默认，因此新源禁止这种写法。threads、parallel、small_matrix_value 会先出现“passed verbatim”的外层 OptimizeWarning；程序保留全部警告，只有精确的预期提示可使数值向量进入候选准入。其他 invalid/default 警告不被悄悄忽略。

HiGHS 会把绝对值不大于 small_matrix_value 的矩阵项当成零。程序因此对完整 195×97 个已缩放元素逐项记录所有非零小项，包括 τ 列；不会仅检查原 A。C++ 的此类日志未必进入 Python warnings，disp=False 也可能关闭日志，所以没有警告不能证明没有删项。源码从不自行删除这些非零项，始终保存完整交付矩阵。

数值 status=0/success 只表示库的数值终态。SciPy 的固定 LP wrapper 在非 Optimal 时返回 x=None，本包不臆造一个 time-limit incumbent，也不自动换算法或增加时间。无合格向量时输出明确 NO_NUMERICAL_CANDIDATE，系数文件为空；旧参考上界只标成旧参考，不冒充新求解成功。

## 5. 原始单位 primal 检查

对合格数值向量先取前 96 个非负部分，精确求和，除以 max(1,sum)，再逐个向下舍入成 binary64。保存每个目标、下端和下一 binary64 端点。随后形成 48 个实际保存的差值，并重新检查这些差值的精确 L1≤1。

对清理后的实际 c，逐行有理计算

\[
t_{\rm req}(d,c)=\max(0,\max_i[d_i-A_i c]).
\]

这给出一个带弹性量的可行 primal 点。除非 \(t_{\rm req}=0\)，它不是零弹性模型约束可行性。即使该值很小，也不能当作真实 codec 门通过。

分别保存：

1. 原 exact-d 的 \(t_{\rm req}\le t_0\) flag；
2. upper-F64 RHS 的 \(\bar t_{\rm req}\le\bar t_0\) flag；
3. 原点、旧接收系数、新系数的各自上界；
4. 原数值 97 维向量在完整 195 行的精确残差。

后两类数值/primal 问题分开：清理操作可改变质量残差，库返回的原向量也可能在完整矩阵上微小不可行。只有保存的精确重算决定证据。两个 proxy flags 均不短路后续三个真实端点的完整验收。

## 6. 原单位弱对偶证据

数值系统为 \(-G_i x\le-h_i\)。SciPy marginal y_i 对应 τ 目标关于负缩放 RHS 的导数。对原质量行，取

\[
r_i=\frac{\max(-y_i,0)}{s_i};
\]

筛成零位置的 r_i 取 0。没有额外 γ：把 τ 目标乘 γ 恢复为 t，与 RHS 中的 \(1/\gamma\) 恰好抵消。取

\[
w_i=\frac{r_i}{\max(1,\sum_j r_j)},\quad
z=\|A^\top w\|_\infty,\quad
L_d=\max(0,w^\top d-z).
\]

有理数运算直接验证 w≥0、Σw≤1。对任何可行 c,t，

\[
w^\top d\le (A^\top w)^\top c+t\sum_iw_i
\le z+t,
\]

故 \(L_d\le P_d\)。同一 w 对 \(\bar d\) 得到独立的 \(L_{\bar d}\)。其合法性不依赖浮点求解器正确、求解器是否删过小项，也不依赖原 raw marginal 自身是可行或最优对偶。τ 上界和其他行的 marginals 不被宣称是原问题的完整最优对偶；规范化就是显式弱证据修复。

上界取原点、已经重新核过的旧系数、新系数三者中的最小合法证据。于是新包输出 [L,U] 和 U−L。仅当二者精确相等时才可称这个固定 represented model 的最优值被证明。若 L>0，只能证明当前 A、当前 48 列、当前 L1 帽下零弹性不可行；不能证明全模型、其他方向、重新线性化或多步真实生成恢复不可行。

## 7. 固定运算菜单与失败保留

有数值候选时，有理乘积菜单固定为：

| 项目 | 乘积数 |
|---|---:|
| 旧 c 的 96×48 原单位变化 | 4608 |
| raw x 的 195×97 完整数值系统残差 | 18915 |
| 新 c 的 96×48 原单位变化 | 4608 |
| \(A^\top w\) 的 48×96 项 | 4608 |
| w·d 和 w·dbar | 192 |
| 合计 | 32931 |

另有完整 2304 个保存 A 词、96 行标签、18915 项小矩阵阈值扫描、96 个定向舍入部分和逐字 dyadic 换元检查。无候选时明确少执行候选相关部分，不用零向量伪造一次成功。

数据任务固定 12 CPU 秒 /20 wall 秒；发布预算 15 CPU 秒 /25 wall 秒，CPU RLIMIT 软15硬16。真实服务固定一核 CPU0、nice15、1GiB、swap0；HiGHS 单次4秒是子预算，不是额外4秒。每件输出不超过1MiB，全部不超过4MiB。资源不足或准入错误保留完整失败前缀；没有事后加预算或换方法重跑。

## 8. 接到真实生成实验的必要步骤

本次只输出 48 个 F64 系数，绝不打开原 native VJP、checkpoint、媒体或 heldout。后续独立冻结任务必须：

- 以同一个 θ0、原 48 梯度文件与原 masked dyadic scales，按同一 F64 mul/add 顺序组合方向；
- 四保护块直接复制原字节，包含 −0；自由块按原更新、box4 与 F32 RNE；
- 在任何评价前冻结 λ=1、1/2、1/4 的三个完整 checkpoint；
- 完整生成 24 个 train 树，评价 continuous、fine64、legacy16 全部 96 κ/端点；
- 重建公开分区、实际 counts、真实媒体质量与全部原 NDU profile；不从代理改进推断这些结果；
- 保留旧独立 λ1 79/96 作为同基点的既有部分恢复对照，不重新计算它、不改变旧选择；
- 只有原实际门全部通过才有 θF；没有 θF 不进入 mean/NDU 目标臂。

这一步的方向组合和真实生成预算由另一个完整合同冻结。本 LP 包不预授权一轮不可见训练，也不以 partial improvement 代替可行性。

## 原始依据

- SciPy 1.17.0 官方 API：https://docs.scipy.org/doc/scipy-1.17.0/reference/optimize.linprog-highs-ds.html
- SciPy `v1.17.0/scipy/optimize/_linprog_highs.py`，Git 98a70ef8b1d42ca7d23e57a2a608ac336443e25f，完整源已取回，相关调用、选项与返回段已静态核对。
- SciPy `v1.17.0/scipy/optimize/_highspy/_highs_wrapper.py`，Git c88f0fb14c627b10584995fbde17f3a0e445b0cf，完整源已取回，相关调用、选项与返回段已静态核对。
- 对该标签 bundled HiGHS commit 222cce79a2bca866dbfbcd91b55da11336ae88f4 的选项和小矩阵项处理链，见独立静态 precheck Git 0d297b86ead1f2893327b6bee3085bdec39e6e1a 及 T 的追加源码审阅。它不替代 ROOT 对实际安装 wheel 的身份验收。
- 本稿的 primal/weak-dual 命题由上文直接证明；源和公式待独立 peer 完整审阅。任何实际新分数均留待真实正常运行与接收。
