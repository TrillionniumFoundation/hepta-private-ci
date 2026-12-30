# Active-set v2 独立保存核验：证明和源码对应

本包只读已经保存的有限结果，依据最终理论 `47d227d452ab182b8c5339d2bf283eb1f44acbb7bacdb1ef481bf4c5740e1273`。以下解释源码中的关系门，不是实际运行证据；原 b972 方法、结果和标签保持原样。

## 1. 全输入、全支持证书和独立矩

`asr_core.verify_bytes` 先核完整 13,600 B 固定输入的 SHA256，再解析原 JSON；`asr_inputs.document` 重核二十行顺序、全部原字段、来源和六十一坐标。原十四行和完整原输入另外保留。RESULT 或自报 pin 不能改变固定输入。

`asr_inputs.value_groups` 从保存组读取精确值和原坐标。每组同值，组间严格递增，组内坐标递增无重复，全部组恰为整个原下标集合的分割。同值不能分成两个严格递增组，故这同时核了完整并列组。`asr_support.verify_saved_prefixes` 只核已保存的每一个组前缀，不追加候选或重作支持搜索。第 k 项恰为前 k+1 个组的原下标并集；四十个前缀和一百二十七个逐坐标条件全部保留，包括不合格项。

给定非空 A，reader 的主 C 路径是

\[
P=\sum_{i\in A}p_i,\quad m=\frac{\sum_{i\in A}p_i v_i}{P},\quad
C=\frac1P\sum_{i<j,\ i,j\in A}p_i p_j(v_i-v_j)^2.
\]

展开 pairwise 和得到 `PΣp_i v_i²-(Σp_i v_i)²`，所以 C 同时等于中心二阶矩和 `S2-S1²/S0`。源码从 pairwise 和独立计算 C，再分别核完整 S0/S1/S2、中心矩和零中心一阶矩。Producer 的主路径是原矩相减；reader 不导入它。

`r=(1-P)/P`、`M=hβ²-r`、`H=h+C`、`Z=MH` 均用受界 Fraction。M≤0 仍保存全部常数和坐标 lhs，不对负 Z 求根。β=0 单独强制全支持，不套 M>0 门。

## 2. 正支持、等号边界和唯一性

正 β 候选须 M>0。令 c_i=v_i-m，则活动坐标满足

\[
q_i=p_i/P-\tau p_i c_i,\qquad \tau^2=M/H.
\]

活动 c_i≤0 时 q_i>0 自动成立；活动 c_i>0 时，q_i>0 等价于 `MP²c_i²<H`。非活动 KKT 条件等价于 c_i≥0 且 `MP²c_i²≥H`。源码先核符号，再平方，不会误接 c_i<0 的平方比较。等号只允许在非活动侧，零边界组不能混入严格正支持或拆组。

各项 `index,active,c,lhs,rhs,relation,passed` 与有序拒绝原因逐字段、逐类型相等。全部保存前缀中必须恰有一个 admissible，且它就是 selected_prefix_index。严格凸性、内球最优与 KKT 充分性依据最终理论；reader 核了该实例的完整代数前提，不调用另一个 optimizer 作为证明。

β=0 的可行集合是单点 p。所有前缀诊断仍保存，只有全支持合格，坐标 passed 为 null。值、q 和 h 导数分别为名义均值、p 和零。

## 3. Q96 根见证不重新求根

`asr_exact.square_witness` 核四字段、严格整数 bits=96，以及非负 Q96 两端。有效情况只有：同端点且平方精确等于 radicand；或相差一个 Q96 tick，且两端平方严格夹住 radicand。平方在非负轴严格递增，因此这些条件唯一确定规范 outward 区间。radicand 必须来自独立已核常数。没有 isqrt、sqrt、浮点或求根循环。

正 β 每行只核 M/H 与 MH 两个保存根。值直接用 `m+hβ-sqrt(Z)` 的反向区间，宽度至多一个 tick。β=0 只核 `h(h+C_full)` 的根供右 β 导数。固定二十例共 19×2+1=39 个根见证；不是任意问题的通用固定成本。

派生 τ 为 `[tau_root.lower,min(tau_root.upper,β)]`，是与已证 τ≤β 的交集；原始根两端完整保留，派生上端无需仍在 Q96 格上。交集为空即拒绝。

## 4. q 区间、可行 qhat 和原 candidate_q

`q_intervals` 取活动坐标的 τ 仿射像与 [0,1] 交集；非活动为零，空交集失败。q 是风险最优权重，名义生成 law 仍为 p。

`probability_witness` 用原 τ 下端构造 qhat，未 clip、未重新归一化。下端在 [0,τ*]，所以此点位于支持上 p/P 与 q* 的线段，保持概率。源码仍逐项核和为一、非负及三种精确散度：

\[
D=\sum_i(\hat q_i-p_i)^2/p_i=\sum_i\hat q_i^2/p_i-1=r+\tau_L^2 C.
\]

因为 `r+τ*²C=hβ²-hτ*²<hβ²`，正 β 的 qhat 严格球内；β=0 恰等于 p。源码核实际余量，不以文稿替代检查。原 candidate_q 另核其原注册有限导数域：正 β 严格球内、β=0 等于 p。它不替代 qhat，不参加支持选择，也不是唯一最优性证明。

## 5. 梯度区间和退化

值导数是 q；law 切向导数的固定 gauge 为 `ell_i=-(q_i/p_i)²/(2τ)`，作用域 Σdp=0。τ_L>0 时源码给出

\[
\ell_i\in[-(q_{i,U}/p_i)^2/(2\tau_L),\;-(q_{i,L}/p_i)^2/(2\tau_U)].
\]

忽略 q 与 τ 的相关性使区间保守，未把 qhat 或 q 冒充 law 梯度。β 梯度 `h(1-β/τ)` 对 τ 的导数为 hβ/τ²≥0；h 梯度 `β-τ/2-β²/(2τ)` 在 0<τ≤β 上对 τ 的导数为 `(β²/τ²-1)/2≥0`。因此直接取端点，与 producer 等价公式产生同一 Fraction 区间。

τ_L=0 时 law.values、beta.interval 和 h 全为 null，状态 Q96_TAU_LOWER_ZERO；值和 q 照常核验，没有 epsilon、升精度或除零替代。β=0 只报右侧 β 导数 `h-sqrt(h(h+C_full))`，law 的切向 gauge 为 v、h 导数为零，不声称 β 边界双侧可导。

## 6. 完整变异和实际边界

`asr_suite.check_complete` 先完整写输入和 RESULT，再独立核正例。其后逐份构造十六个注册变异；完整 INPUT/RESULT 在检查前写入，再保存实际 code、路径、消息及 JSON pointer 变动位置。只有指定的语义拒绝才算该负例通过，不能以任何异常替代。成功有 3 份正例、48 份负例和 1 份汇总，共 52 数学原件。汇总引用完整原文，不嵌套十六份 RESULT。异常保留 fsync 前缀，不把 partial 当 complete。

数学代码只读已保存 input/result 与独立 expected_source_invariants。Producer 唯一最终源身份由最终冻结包绑定；RESULT 自报 pin 不是来源授权。RUN_SAVED 在数学调用前完整核自己的 manifest/成员、根审阅、producer MF/RESULT/actual admission，并在关闭时重读所有输入和源码，核 SHA/EOF/token。

根 admission 原文保全，不在这里重放 H status、日志分页或 producer。四 root flags 必须由后续实际根审给出。本包没有 H/云调度、installer 或完整实际运输载体。未来根还须核 producer 的实际 source before/after、完整 stdout/stderr/归档及来源；当前 actual 为 null。
