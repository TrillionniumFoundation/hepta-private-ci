# R372 端点 law 更新 E1–E7 与 v2：独立审阅

## 1. 原件与状态

已全文读取 /workspace/scratch/282018167c22/ndu_r372_probability_endpoint/ 的理论、有限差异补丁、v2 求解器、菜单生成器、完整菜单、执行器、owner 和实际原件 freeze。没有导入或执行候选，没有重求根。

主要身份：

| 文件 | 字节 | SHA256 |
|---|---:|---|
| SOURCE_FREEZE.json | 1192 | fdd0e288e3003ed1cf17edf09cd30836009ecfc8b1ffc27f2249c30d3d3fbafc |
| ENDPOINT_LAW_UPDATE_ZH.md | 7327 | 55441def413058c421e997f7815d6949f7bdd92fcac8009d394394bd9146f6fa |
| probability_interval_v2.py | 7557 | 97ac934fe3d3b5e9e3f1b58a27cf881d312a710dc2d9995f1931448a6faedafc |
| BRACKET_DELTA.patch | 1726 | 4a049f5d23f3009637c5a448fe78c0039a6eabbd8f14f717a15a965b257b95ba |
| MENU.json | 12612 | dc7409e07e6a5a48f1be50b26c8adb77f59e65979bc92ac39fc6ff4ed84bf111 |
| run_frozen_checks.py | 11368 | 4d0e040028093c39536b9d439813cf0d82d83ac483e99082e7067d753babd3c5 |
| execute_once.py | 7176 | 36a72b6c747cee7be4d57dab6c0a8bdce7da0c5ef7f41479ba82326acedc6d2d |
| prepare_menu.py | 3691 | 66189e403ac7403911ae3de2babdc0ce8a2681f25a30501a3c9ea92fc18142a7 |
| ACTUAL_RESULT_FREEZE.json | 1037 | 507991cbedcdf6d1b2acab7a680014cf10322f9a9b3a15e07bd5cb34a20ee08c |

同包 simplex_differential.py 为先前已完整审阅的 5886 B / bb7ea00bb15be3f284ddcbc59a7e0f0ebf2b2079fdbde2db15c096660a31dade。

实际读取 RESULT.json 得 204518 B / 96dc663b492bc7ed3884af1ee0f39322a7c9a8140e7e7394e108ef2eba2540ec；其结构为 52 rows、8 endpoint_rows、549 条已记录检查及 started=completed=52。这是身份/结构观察，不是本审阅者的独立算术 PASS。

独立保存审计器已开始写源码，但环境随后返回 exec-server transport closed 并转 offline；最后的身份接合补丁未完成，审计器没有运行。不得把 Root 报告的 549/0 改写成本审阅者的新执行结果。

## 2. E1–E4 的独立核对

χ_p(q)=Σq_i²/p_i−1 在归一 p,q 域上联合凸；Ψ 在散度非负域凸且非减。对固定 simplex q 作部分极小保凸，所以 E1 成立。域内 χ≥0，不能把 Ψ 在负实数上的延拓细节误套成概率域外结论。

原稿也给出的“组合 p、组合 q”证明直接控制可行域：χ 的联合凸性保持二次球可行，随后 Ψ 的凸单调性给出目标上界，得到正确的凸性方向。

E2 是旧点的切向支持超平面，b_i=−κu_i²/2 可加公共常数；Σdp=0 必须保留。它不声明 θ→pθ 凸，也不声明递归/outer inverse 复合后仍对全部概率凸。

E3 把差拆成新 p 下的 payoff 变化及旧 payoff 下的 law 变化，再接固定-p 全局强凸对偶界，顺序和概率指标正确。中间必须是 q*(p₁,Y₀)，不能替换成旧 q*(p₀,Y₀)。

E4 中 qhat 必须在 p₁ 对应的球内可行，ε 必须控制该 qhat 自身 gap。primal_U−L 可用，U−L 一般不够；sqrt 上端用来扣误差。law 梯度区间要按实际 dp 的符号取乘积下端。确定费用单列扣除，随机费用进入同一原子 Y，均与目标一致。

对记录 Y 的两个端点误差，风险节点的 1-Lipschitz 确可扣 E₀+E₁；这要求 E4 的全部旧梯度/中间 qhat/新 payoff 都接合同一份记录值。p 的误差及 outer h 误差仍需另计。本文没有发现 E1–E4 的阻断式错误。

## 3. E5–E7 与完整 v2 改动

最优 q 的 stationarity 等价于在同一 simplex 最小化 χ_p(q)/2+κq·Y。以 p 作可行比较方向，得到 χ≤κ sqrt(vχ)，故 χ≤κ²v，再代入 χ=Δ(β²−κ²) 得 E5。它允许 q_i=0，不需要 p_min 数值下界。

H₁(t)≤t−minY，且 H₁=1/κ≥1/β，给 E7 左端 minY+1/β。H₁(t)≥t−μ，结合 E5 得 E7 右端 μ+sqrt(1+v/Δ)/β。β>0 必要；退化/零 β 由原分支处理。

因此 v2 的 lower 永远严格高于 minY，任何正 p 都有 H₁(lower)>0；这改进了 v1 在极端粗精度下可能停在 H₁=0 的失败条件。它没有改变目标或扩大迭代预算。

原未截断解非负时，全局 t*=μ+sqrt(1+v/Δ)/β 成立，sqrt 区间可直接给 root 区间。若 sqrt 区间宽除以 β 仍大于 root tolerance，v2 仍会二分；不能一般化为所有 β>0 都零二分。固定菜单的 beta/precision 满足其已冻结 shortcut 检查，这一范围清楚。

本轮实际对完整 v1 源 7375 B / 6b1f15757a9e898e20fbbf073425bc6a5b1a17a7b06184977b9001c0d91107e3 与 v2 生成文本 diff，逐字等于 BRACKET_DELTA.patch。实际改动只有说明、解析初始括号/可行捷径、取消扩张和新增 root_strategy/initial_bracket 字段；旧概率/值/gap 公式保持原字节。

## 4. 菜单和失败记录

prepare_menu 从原已保存 40 例提取相同输入，新增 4 个 (p₁,Y₀) 和 8 个 (p₁,Y₁)，共 52 次。每个 nominal law 改动为 (±1/64,∓1/64)；payoff 改动为 (±1/64,±1/128)，费用变化明示为零。不是实际神经参数写入或自然质量实验。

driver 在 solve 之前记 started/current_case、返回后记 completed，保留部分 rows。最终 RESULT 写/读失败会保留主错误，尝试独立 FINAL_FAILURE，再输出结构化 summary；owner 同样区分派发尝试、终态返回、原错误和最终回执失败。先前指出的两项核心失败记录缺口已有对应修复。本轮没有触发或注入失败路径，也不重播 v1/v2。

Root 报告原 40 例总二分 2970→1535、扩张 12→0、21 例零二分（含 4 退化）。这些是待独立保存算术接合的实际计数报告；不等于 walltime 加速实验。新版对重叠旧/新区间、原可行性决定和 endpoint 下界的检查方向是保守的。

## 5. 对 E6 的独立严格收紧

原 E6 的无 floor law-Lipschitz 界成立，但可以完全去掉 1/k 放大项。设 m=minY、M=maxY、W=M−m，u_max=t−m、u_min=max(0,t−M)、s=E_p(t−Y)_+。

总有 u_max−u_min≤W，且 u_max+u_min≤2s+W。后一式分两种情形：

- t≥M 时，s=t−μ，所以 u_max+u_min=2s+2μ−m−M≤2s+W。
- t<M 时，u_min=0、u_max<W，故仍成立。

b_i=−κu_i²/2 的坐标范围因此满足

range(b)=κ(u_max²−u_min²)/2
≤κW(2s+W)/2=W+κW²/2≤W+βW²/2。

概率切向减去当前 b 区间的中点后积分，得到

|F̃(p₁,Y)−F̃(p₀,Y)|
≤(W/2+βW²/4)||p₁−p₀||₁。                 (R1)

β=0 时是均值的 W/2 界；W=0 时为零。β>0、Δ>0 固定下，此界不依赖 Δ 或 p_min，不在小 β 时产生倒数发散。沿 p 的线段仍要求合法共同支撑；闭 face 可通过连续延拓另行处理。

该统一常数也是 sharp 的：取 Y=(0,W)、p=(ε,1−ε)，ε→0。小 ε 时原未截断 q 非负，κ→β；b 的范围趋于 W+βW²/2，而同一归一二坐标扰动的 L1 长度是其单坐标幅度的两倍，故导数比趋于 R1 的常数。

这是一条新补充，不修改已冻结 E6 或 v2 实验。其直接用途是减少两个概率端点近似误差的扣项，不证明网络可达 law、critic 或原始 NDU profile 已闭合。

## 6. 后继解析活动前缀选择器的边界

活动前缀公式已存在于原 dual 稿 6fbbcdc52e249609cb6fd290b651247ef7dc4cca 及本人的既有独审中；后继实质增量是认证的排序/分组选择器和实现，不是公式首次发现。

将等值 Y 分组，活动前缀质量 P、条件均值 μ_A、条件方差 v_A 满足

t=μ_A+sqrt((P v_A+Δ)/(P(CP−1)))，C=1+β²Δ。

在下一 distinct value x 处，前缀的 H₁/H₂ 就是完整正部的 H₁/H₂；取首个 R(x)=H₂+Δ−CH₁²≤0 的前缀，可由归一商 G=(H₂+Δ)/H₁² 严格递减保证根处于该段。R 自身不必单调。

R(x)≤0 自动蕴含 CP>1，否则 Cauchy 给 R(x)>0。若没有提前命中，全支持 P=1、C>1，公式合法。R(x)=0 时根就是已知有理 x，可直接保持 exact tie；下一整组应留在严格活动集外。近似 qhat 的支持与真活动前缀需分别记录。

累计 P、ΣpY、ΣpY² 后，每组可 O(1) 评估 R(x)；完整方法仍有排序成本，不能称包含排序的总复杂度 O(n)。若 sqrt precision 低于所要求根精度，应显式检查/拒绝或使用预定合法精度规则；E7 左端可保证 H₁>0，不能凭它虚报精度合格。

尚未读取该后继 v3 的完整实现，也没有执行其菜单。不得把本段纸面条件意见当成其 actual qualification。

## 7. 尚未闭合的审计

52 条保存数据的独立算术审计仍待环境恢复。预备核验器只计划以保存根端点和保存 sqrt 区间作平方/有理数检查，核 52 个 v2 与 40 个 v1 的概率/值/gap、二分宽度记账，以及 8 个 endpoint 决定；不会导入候选或求新根。当前没有 PASS、没有补造丢失 actual。

已闭合的是 E1–E7 及 v2 有限源码改动的数学/文本审阅；新增 R1 的证明完整。动态全图、真实参数编辑、费用/预算和自然质量仍依赖对应实现与证据。
