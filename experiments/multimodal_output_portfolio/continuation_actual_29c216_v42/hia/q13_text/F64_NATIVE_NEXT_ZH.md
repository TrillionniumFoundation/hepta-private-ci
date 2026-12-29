# 下一项真正 F64 接入：实际 ABI、生命周期与最小缺口

本表来自58b6固定源码的 `native_c0_client.py`、`modal_native_adapter.py`、`native_weighted_adapter.py`，以及原42文件 Rust build_seed 中的 `ndu-finite-law-numeric.rs`、weighted moments、finite-law sensitivity、covariance。它描述已有 **Rust** 接口，不把它重命名成HIA。

## 已有6 F64 → 13 F64 LINEARIZE

Python 调用为 `linearize(conditioning_digest, q, p, xm, xp, ym, yp)`。六个有限binary64均以完整16位小写hex字编码（网络文本按原BE IEEE word规则）；JSON Number不能替代原字。固定schema `ndu.native-c0.numeric.v1`。

| 顺序 | 输入含义 |
|---|---|
| 0,1 | 原 raw weight q,p；固定wire门要求 q 与 F64(1−p)原字一致、p∈[1/16,15/16] |
| 2,3 | x_minus<0、x_plus>0 的原increment |
| 4,5 | 已有child/terminal费坐标中的 y_minus,y_plus∈[-.35,1] |

返回十三个F64依次为：mean_increment、mean_utility、covariance、cross_moment、z、normalized_weight_minus、normalized_weight_plus、maximum_weight、scaled_total_weight、normalization_residual、condition_estimate、increment_eigenvalue_lower_estimate、maximum_relative_residual。

同时返回原handle、request/law/estimate/receipt digests、conditioning、input words、duration_micros=1,000,000、Increment convention、DENY_ALL。原数值profile是d=u=1、最小increment eigenvalue0.5、最大condition2、sample绝对值4、|Z|≤2、relative residual≤1e−12。wire FixedInteriorLaw 是实质门，不能只给相似的 p/q 近似或把观测拒绝换为成功。

## 同一tape + 2 F64 seed → 8 F64 VJP

Python 为 `vjp(primal, mean_bar, z_bar)`。它要求primal是本client实际issued的完整原记录，wire使用原handle与原primal request SHA，加两个有限F64 seed；不能由调用方拼一个factor/mean/Z结构替代。返回依次：

1. weight_minus；2. increment_minus；3. utility_minus；4. weight_plus；5. increment_plus；6. utility_plus；7. duration_seconds；8. maximum_relative_linear_residual。

原law/estimate与seed digests必须闭合。Increment convention的duration sensitivity为零，但它仍是正式返回字段，不应删去或作为另一个不可见近似。该反传是原实表达式的有限数值敏感性，不是IEEE执行程序的分段常值导数。

原worker按HELLO→LINEARIZE/VJP→QUIT运行，数值输入、完整原wire返回先保留再断言；请求SHA不含LF，返回SHA含LF。固定命令上限4096、contexts上限1024、每命令I/O5s、进程总60s、CPU20/25s、AS128MiB；worker实际完整binary SHA也核前后。handle保存在原进程BTreeMap到QUIT/进程失败；worker允许同一primal多次VJP，不能把上层GC某次consume-once逻辑误写成worker“一次就销毁”。任意 ERR/终止/未知不能换新key自动重放。

## HIA应先实现的最小算子闭包

当前保留的 Hepta e8e4620c `hia_opcodes.py` 仅列integer/bool/unit/resources，`hia_program_native.py` 类型与算术也只覆盖这些类型；原borrowed-byte ABI能够运载F64原字，**不等于已经有F64加乘除/求根**。不能用u64乘法处理IEEE编码并称F64。

若目标是保持原Rust finite-law行为，最小第一步应是固定d=u=1、两atom、Increment profile的两个native kernel，而不是把整个400state一次移植。仍需：

- 完整F64LE位载入/存储、有限/符号/绝对值/max/比较；明确NaN、Inf、signed-zero、subnormal、rounding-mode与overflow处理。
- F64 add/sub/mul/div；保留原anchored/compensated sum顺序及raw mass normalization。不能把已归一化条件p+q≈1当成免除raw-weight链的理由。
- 与原general factor路径一致的scaled Cholesky、sqrt与两个三角solve，以及condition/eigenvalue/residual诊断。d=1可以设计独立代数简化，但必须作为另版数值语义；不能未比较便声称word-compatible。原factor代码实际执行sqrt，即使某些合法d=1点其数学值为1。
- 同点tape输入/输出的实际native owner：factor、scale、原atom/source/law/estimate words、profile/conditioning。HIA buffer可装这些词，但必须有原生或host-owned不可变handle与epoch/source检查，不让调用者改factor后仅复用digest文本。

原Rust之外的hash/JSON/durable ACK/生命周期可以暂保留host。第一次替换只在原 `NativeClient.linearize/vjp` 数字计算背后选择真实HIA producer；它仍应提供同一十三/八字段、全字原件、实际normal、异常类型、factor绑定。不能删diagnostics来把一个简化商式包装成原协议。

### 实数层校核公式（不替代原F64运算顺序）

令原mass w_i、S=Σw_i、π_i=w_i/S，a_i=x_i−E[x]、b_i=y_i−E[y]，C=Σπa²、B=Σπab、Z=B/C。只对mean_y与Z给seed μ、ζ时，令 K=ζ/C、A=−ZK，则

\[
\bar x_i=\pi_i(2Aa_i+Kb_i),\qquad
\bar y_i=\pi_i(Ka_i+\mu),
\]

\[
t_i=Aa_i^2+Ka_ib_i+\mu b_i,\qquad
\bar w_i=(t_i-\sum_j\pi_jt_j)/S.
\]

这给重写的独立数学oracle；原实现用保留factor与原scaled weight路径计算，需另外证实数值关系。p被构造为一个action的条件probability，当前host还有 q=1−p 与 xm/xp(p) 链：probability_plus bar包括正负weight差及两increment导数，不能只返回一个normalized p的偏导。

## 下一层host算术，不能漏算

原 `modal_native_adapter` 在Python构造xm=−sqrt(p/q)、xp=sqrt(q/p)，由前八boundary形成ψ、rho/kappa/A；tanh²饱和risk、cubic隐式root、denominator及系数bars仍在host。outside current fee减一次；child中的terminal费用早已扣除，不能原生迁移时重复扣。其full_state first8的ψbar已包含系数链；392零仅为本局部分支。上游QVI child carry、raw/flow/generator/readout各支还会给全部400维加值。

`gc_objective` 的四action与context CE、`gc_cells.pullback` 的normalization/raw-log双路径，和 `gc_reverse` 的kernel-probability/critic/policy链均不在Rust六→十三里面。完整F64 HIA训练至少还需exp/log或明确批准的有界同语义近似、tanh/sigmoid/soft CE、固定算术顺序的dense/GEMV、QVI16tick forward/完整tape/reverse。没有这些，不能以“有VJP”总结成全图训练已原生。

## 400-state 与 HeptaNeuron 生产 ABI

当前HCSN布局 `HCSNQ001/F64/boundary8-active8x40-age8x8-escape8`，C-order共400个F64、3200B/row。需要保留batch/owner/source identity、boundary范围、非负mass、每cell active+age+escape≈1的原门；VJP必须同shape同layout，不能只传16维head feature或前8ψ。

已读固定main0b508的 `NeuronModelPort.execute` 是Q24请求/receipt边界，包含generation、encoder/head/weights/input identities、feature vector；output含drive、prediction及真实runtime/量化/device/source digests。其cell representation当前1..256宽，部分input门512。400-state不能静默塞入现有≤256的cell representation或把F64当Q24字。新registry/schema与状态映射必须显式版本化；实际owner/lease/revoke最终使用门仍须保留。

最短可审实施顺序是：先固定两atom F64 LINEARIZE+同tape VJP的真实HIA实现和原13/8字段回归；再把原adapter数学逐项迁移；最后引入明确F64/400-state运行时接口与实际producer选择。每一步实际同一科学workload、全原件和成本单列。本文本Q13 kernel只占真实head的一小块，不计作上述F64阶段已完成。
