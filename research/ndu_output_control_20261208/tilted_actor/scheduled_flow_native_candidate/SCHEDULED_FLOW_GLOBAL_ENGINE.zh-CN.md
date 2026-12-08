# 逐层正流计划的独立 global actor engine

本候选把已证明的一般 β factory 接成独立的纯 callback 程序。它不修改旧 `610deeb3…` 条件 engine、`1d1a11e7…` global engine 或当前 catalog 源码，不创建 native/provider 任务。正确性仍以原条件核、正确 observed-information posterior、fresh innovations 和固定 actor 参数为前提；纯 engine 无法替调用者证明这些条件。

## 1. 固定目标与公开接口

预先声明完整确定列表 `(β₀,…,β_(H−1))`，`0<β_t≤1`、H≤64。它对同层所有状态/动作共同，且不依赖 actor 参数或生成结果。内容递推、虚拟数据根分别为

\[
U_t=1-\beta_t+\frac{\beta_t}{q_t},\quad
q_t=E_{\pi_\phi K}[1/U_{t+1}],\qquad
U_*^{-1}=\sum_xp_x/U_0(x).
\]

终端完整 query 返回 `X=1/G∈[1/2,1]`；允许再对正确条件随机媒体/target 积分。生成器、初态、边界、data law 及 flow 均冻结，只研究 actor 的 `∇φ log U_*`。单输出 `G=1+k` 仍是偏好控制目标，没有因此获得 proper-distribution 保证。

`ScheduledGlobalSampler(betas=..., primitive_cap=..., callbacks...).sample_global()` 从 beta 列表取得 H，避免另外传一个可冲突的 horizon。程序复制列表为 tuple，每个开始事件保存实际 binary64 beta 及其 hex 表示。remaining=h 对应 `betas[H−h]`；leaf 和虚拟根不借用任何内容层系数。

| callback | 必须提供的语义 |
|---|---|
| `public_root(call_id)` | 原 data-class law、不可变初态；返回新模块 `PublicRoot(state,identity)`，无 actor token |
| `proposal(state,call_id,outer)` | 原 πK 的 fresh 条件提案，不改父 state；返回新 `Proposal`，仅 outer 带 token |
| `leaf_probability(state,call_id)` | 完整原 emission/codec/posterior/评分，返回 reciprocal X；全部实际工作计费 |
| `coin(p,call_id,role)` | 对声明 p 的 fresh coin，须支持每个 β∈(0,1]；任何非 Boolean/不可能结果失败 |
| `terminal(state)` | actor 无关的固定边界 Boolean predicate；这里没有新增 learned STOP 规则 |
| `emit(event)` | 不过滤的完整事件与失败前缀；记录失败同样传播 |

现有 native `f1734a9…` coin 接口只允许 `[1/2,1]`，**不能直接支撑 β<1/2**。新 callback/协议须显式扩展并独立资格。新 PublicRoot/Proposal 也不是旧包的同一 Python 类型；保持版本边界，不以 monkeypatch、拦截 `_coin` 或改旧模块全局变量实现新偏好。

## 2. 内部 factory、外部 race 与 global root

内部查询在原父状态反复抽一个 proposal，并以 remaining−1 递归查询 child。child 返回 1 就返回 1；child 返回 0 后，以本层 β 返回 0，否则从原父状态重试。设 child 边缘率为 q，则 renewal 给出

\[
C=q+(1-q)(1-\beta)C
=\frac{q}{\beta+(1-\beta)q}=1/U.
\]

外部一行初始 phase=race。每次 proposal 之前，只要仍在 race，就以本层 β 进入 alive；随后无论哪个 phase 都抽原 proposal 与 fresh child coin。child=0 保持当前 phase 重试；child=1 时 race→kill，alive→返回 edge。其返回 `(a,s')` 的质量为

\[
M_t(a,s'|s)=\frac{\beta_t\pi(a|s)K(s'|s,a)C_{t+1}(s')}
{q_t[\beta_t+(1-\beta_t)q_t]}
=\kappa_t\frac{\pi K C_{t+1}}{q_t},
\quad\kappa_t=\frac{\beta_t}{\beta_t+(1-\beta_t)q_t}.
\]

这是两个 transient phase 的吸收概率；不需要已知 q。返回 edge 后，继续其原 child state，但前一检验用的 child future 已丢弃，下一步必须 fresh。最后只对返回的 outer edges 累加 negative actor score；所有内部、拒绝和 virtual-root token 都不加入。

虚拟根反复 fresh 抽 x 与完整 C₀(x) coin，直到成功，接受类 law 为 `p_x C₀(x)/Σp C₀`。同样丢弃接受的内部 future，再从该次原初态运行 fresh 内容 outer。既有 global-root mixture 证明因此保持 `E G=∇φ log U_*`；beta 列表作为固定偏好，不另作自动微分。

β=1 时内部 child 失败必终止，没有内部 retry；内容没有正流，reciprocal tower 展平。当前通用组合程序依然 fresh-lookahead，成本可较高。已证明的完整 root-success 后端在全 β=1 时可能更合适，不能把本程序称为所有 regime 的默认最有效训练方式。

## 3. 一个共享 cap，普通失败不可冒充它

同一 sampler 计数 `primitive = public_class_draws + content_proposals + leaf_queries`。class draw 包括初始化，leaf 包括完整原终端工作；所有 rejected root、inner tree 和 outer reject 都计入。control coin、clone、validation、所有媒体和日志另在完整实际资源账中，不因 primitive 计数较小就免费。

计数用尽时在下一 callback 之前发出唯一 owned cap signal。任何阶段 cap 都返回**整份空 gradient edge 集**；已经接受的 outer 前缀仍留在 completed count 和完整证据中。程序仅捕获自身的那个 signal；同类 foreign exception、数值错误、超时、文件错误全部传播。一个 sampler 只允许执行一次，不隐式重试。

这给无限算法的 coupled 截断 `G_R=G·1{W≤R}`。它没有一般的共同缩放或 scalar 截断目标保证；whole-root N 截断的 ΦN 结论不能迁移过来。

## 4. 不能继承固定 half 的工作和方差常数

本节先取 H≥1。仍因 `C∈[1/2,1]`，一次深度 H 条件 query 满足 `E K≤2H C`、`E W≤2(H+1)C`。令 `β_max=max β_t`、`k=2β_max/(1+β_max)≤1`，则

\[
E K_{global}\le2H+2\sum_{t=0}^{H-1}(H-t)k^t\le H(H+3),
\]
\[
E W_{global}\le2H+4+2\sum_{t=0}^{H-1}(H-t+1)k^t\le H^2+5H+4.
\]

若每个局部 actor score 范数≤B，记 `J_H=Σ_(t=1)^H(2t−1)k^t≤H²`，则 `E‖G‖²≤B²J_H`。当所有 β≤1/2 时旧 `8H`、`8H+10` 与 `10B²` 可由相同几何界恢复；只要 β_max 接近一，就不能保留这些固定常数。

如需要总 cap 的显式有限二阶偏差界，可用既有一般 β 结果，取 `c=max_t(1−β_t)`、`m=1/2`：

\[
a_n=2n^2+4c\,n(n+1)\left((2n+1)/3-1/2\right),\quad
L_n=a_n+8n^2+16n+6.
\]

根拒绝阶段的 W 二阶矩≤L_(H+1)。剩余 h 的单 outer 行二阶矩≤L_h：单尝试 `1+W_child` 的一、二阶矩和失败加权成本，放入与成功相关的 renewal 即得此式。outer 至多 H 行，所以 weighted-free Cauchy 给 `E O²≤H²L_H`。利用 fresh outer 的条件均值≤H(H+3)，总成本有

\[
E W^2\le D_H:=L_{H+1}+H^2L_H+4H(H+3)(H+2),\qquad
\|E G_R-\nabla\log U_*\|\le B\sqrt{J_HD_H}/R.
\]

这些刻意保守的 operation-count 界没有转成 native wall-time 承诺。H=0 的 actor 梯度为零；当前实现为与原 global engine 相同的辅助 law 仍完整计 root/leaf 查询，未加入额外 shortcut。

## 5. 物理时长与当前验证范围

若将偏好计划设为 `β_t=e^(−δΔ_t)`、`ΣΔ_t=T`，完整深度值宽度是 `e^(−δT)Δ_g`，可避免每步固定 half 导致的额外收缩。但这只改变偏好；原 sampled-Hepta 转移若仍固定 dt，并没有自动成为对应 Δ_t 的真实时钟核。生成器 consistency、reset/trace、训练和控制预算须另行处理。

实际仅运行两个纯数学/程序资格：

- 七条 scripted traces：全 half 与旧 global engine 的完整投影事件/调用逐项一致；β=1；mixed `(1/4,3/4)`；root 与接受一条 edge 后的 cap；foreign callback failures；H0。无随机抽样。
- 一个固定有限 law、两公开类、两个 actor 方向、三组 schedule 的 Fraction 参考。直接微分声明 utility，与独立两-phase 吸收概率及 global class tilt 的期望 score 完全相等；β=1 另枚举全部八条原完整数据路径核对 terminal tower。

原 source/result/完整 trace stdout/stderr 独立保留。没有构造 native 模型、修改 catalog、学习 beta、更新 optimizer 或调用 provider，也没有从这些有限通过声称一般 foundation-model 最优或训练收益。
