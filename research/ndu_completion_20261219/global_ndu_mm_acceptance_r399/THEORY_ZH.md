# 全局终值 NDU 的条件 MM 接受门与有限辅助尺度

状态：SOURCE_ONLY。未 import、AST、调用、执行新候选；未调用模型、优化器、H、provider 或旧资格。本文是既有双参数恒等式的接口化后继，不计为新的变分恒等式。

## 1. 同一目标，允许两条执行律不同

固定 b>=0、delta>0，对任一有界终值 Y 定义

    J(Y) = mu - b delta (sqrt(1 + v/delta) - 1),
    mu = E Y, q = E Y^2, v = q - mu^2.

旧策略和新策略可以有不同参数、执行律和终值分布。它们必须使用同一外部输入总体、终值/费用定义、时间范围、b、delta 与单位。实际费用应在各自 Y 中完整计入；“同一费用合同”不表示两边实际费用相等。此核不适用于将 H36 嵌套递归目标直接替成总体终值目标的比较。

令 rho=(eta,lambda)，lambda>0，并定义既有辅助值

    G(Y;rho) = mu - b/(2 lambda) (q - 2 eta mu + eta^2)
               + b delta - b delta/2 (lambda + 1/lambda).

固定同一个 rho 后，独立于策略的后三项相消，因此

    G1-G0 = (1+b eta/lambda)(mu1-mu0)
             - b/(2 lambda)(q1-q0).                       (1)

均值系数可能为负；不能无条件取均值差的下端。实现分别计算两个端点乘积后取 min/max。该式不需要两个策略具有相同执行律，也不要求 bD<=1。后者是另一些单调传播/输出组合结论的前件，不是这个代数式的前件。

## 2. 真正的旧锚定误差

写 lambda_* = sqrt(1+v/delta)。原完整恒等式为

    J(Y)-G(Y;rho)
      = b/(2 lambda) ((eta-mu)^2 + delta(lambda-lambda_*)^2) >= 0. (2)

所以对于任意固定 rho，

    J1-J0 >= G1-G0 - A0,                                  (3)

其中 A0 是旧策略在实际旧执行律下的 (2)。无需上界新策略的 A1，因为 A1>=0。

输入区间分别覆盖待比较的参考/代理矩。若 |G_i(actual)-G_i(surrogate)|<=e_i，则由 (1) 得到参考差区间 [l,u] 后，

    J1(actual)-J0(actual) >= l-e0-e1-A0bar.                (4)

两个 e_i 的作用仅是 G 值误差；它们不自动给出实际旧均值或实际旧方差的误差。因此接口另要求 baseline_actual_mean、baseline_actual_variance 与 baseline_root。不能用代理均值/方差冒充实际锚定量；代理等于实际时也须由调用者明确绑定。

若实际旧均值位于 [mlo,mhi]，实际旧方差位于 [vlo,vhi]，且 1<=slo<=shi 满足

    slo^2 <= 1+vlo/delta,   shi^2 >= 1+vhi/delta,

则 lambda_* 属于 [slo,shi]。令

    dmu=max(|eta-mlo|,|eta-mhi|),
    dlambda=max(|lambda-slo|,|lambda-shi|),

即有

    A0bar = b/(2 lambda) (dmu^2 + delta dlambda^2).         (5)

代码不用 sqrt/isqrt：只核输入根区间的两个平方不等式。实际方差区间及共同支持的真实性仍是外部前件；平方核验只证明所给区间之间的关系。

## 3. 严格接受与失败含义

接口要求显式非负 e0、e1、gamma，给出

    lower = l-e0-e1-A0bar.

只有 lower>gamma 才返回 CONDITIONALLY_CERTIFIED。等于阈值不接受。NOT_CERTIFIED 包括实际可能改善而界太宽、真实下降、误差过大等情况；它不等于下降证明。结构/位宽/域不合法则抛出异常并保留已完成前缀。

返回值不更新参数、不激活策略、不登记预算，不确认实际统计覆盖、真实账本或共享模型绑定。十六进制身份标签只是对声明合同的等同性检查；必须由外层绑定器验证那些文件和实际来源。

一个精确接触手算例：旧 Y=-1/2、新 Y=-1/4 均确定，b=1/2、delta=1、rho=(-1/2,1)，两边误差为零。此时 A0=0、辅助差为 15/64、真实 J 差为 1/4。阈值 0 可通过，阈值恰为 15/64 则因严格比较而不通过。这里是纸面检查，不是候选运行记录。

随机数据自适应选择时，(4) 所需覆盖必须在实际选择族/时刻上同时有效，或有恰当的可预测失败预算。在每轮条件失败概率至多 zeta_k 的条件下，总失败概率至多 E[sum zeta_k]；若逐路径 sum zeta_k<=alpha，则至多 alpha。一个观察后选择的随机预算实值不自动是无条件概率上界。

## 4. lambda<=64 与 lambda_*<=64 是两件事

旧入口 embedding_value 约束辅助 lambda 属于 [1,64]，其点值和恒等式 (2) 对该区间每点都成立，无需 lambda_*<=64。

但把 J 写成这个受限区间上的最大值、或者在受限入口上宣称精确接触 A0=0，需要 lambda_*<=64（以及实际所用精确数可表示）。原 outer_grid_bound 已显式要求

    lambda_max^2 >= 1+(U-L)^2/(4 delta).

它对不能覆盖全盒的格点域拒绝。没有理由修改这个原门或将未知 lambda_* 截成 64。

本新 MM 接口保持辅助 scale<=64，但 baseline_root 上端不设 64 门；它可合法覆盖 64 之外的实际最优尺度，并由 (5) 扣完整旧间隙。过大有理数仍可能因继承的 256-bit 计算门拒绝，此时不能用截根或 float 回退取得通过。

## 5. 若另行允许截断，必须单列损失

对一个固定实际分布，eta 可以取真实均值，尺度只能在 [1,Lambda]，Lambda>=1。函数 (lambda-lambda_*)^2/lambda 在 lambda<lambda_* 严格递减，因此受限最大点为 min(lambda_*,Lambda)，其精确损失为

    J - max_{eta,1<=lambda<=Lambda} G
      = b delta/(2 Lambda) (lambda_*-Lambda)_+^2.         (6)

若 Y 属于共同 [L,U]，D=U-L，则 v<=D^2/4。对 s>=Lambda>=1 有 (s-Lambda)^2<=s^2-1，于是

    truncation_loss <= b v/(2 Lambda) <= b D^2/(8 Lambda). (7)

finite_scale_truncation_bound 若平方覆盖成立返回 0，否则返回 (7)。这是单独受限最大化的保守误差项，不证明受限解已取得，不替换原 outer_grid_bound，也不证明最优内层策略已取得。

若 MM 的 A0bar 已覆盖实际 lambda_* 与所用 lambda 的全部差异，则截断影响已经包含在 (5)，不能再把同一误差扣第二次。反之，仅声明 scale<=64 不允许把 A0bar 设零。

## 6. 小 delta 的完整反例

取 b=1/2、delta=2^-20、盒 [-1,0]。旧 Y 等概率取 -1 与 0；新 Y 恒为 -1025/2048。共同辅助 eta=-1/2、lambda=64。

旧 mu=-1/2、v=1/4，故 lambda_*=sqrt(262145)>64。由 (1)，

    Gnew-Gold = 524287/2^30 > 0.

但直接化简实际差得到

    Jnew-Jold = (sqrt(262145)-1025)/2^21 < 0,

因为 262145<1025^2。以“有限尺度已接触”省略 A0 会错误接受。

无须算根即可提供 [512,513]：512^2=262144<262145<263169=513^2。
(5) 给 A0bar=201601/2^28，所以修正下界

    524287/2^30 - 201601/2^28 = -282117/2^30 < 0.

新门拒绝该错误改进声明。这里所有值是纸面精确算术；未执行候选。

## 7. 费用不能由共同身份标签消失

取同一确定旧 Y=-1/2，新质量值 -7/16；如果额外执行费为 1/8，新实际净 Y=-9/16，真实 J 差为 -1/16。若误用未收费质量，差会被写成 +1/16。

b=1/2、delta=1、旧精确接触 rho=(-1/2,1) 时，漏费的辅助差是 63/1024，真实净值辅助差是 -65/1024。合同名称相同不挽救缺费；调用者必须把已付新开销置于新 Y，或提供覆盖它的有效误差项。随机费用一般会同时改变一阶与二阶矩，不能只从末端均值减一个未证明的常数。

## 8. 不能推出的结论

本接口仅在给定分布/误差/锚定前件下给出一次标量改进的充分条件。它不证明当前 encoder 校准、训练/测试总体泛化、预算可行、共享神经策略对历史拼接封闭，或 H36 递归目标改善。即使每次 J 严格增加且 J 有上界，也只保证标量值收敛，不保证权重收敛或全局最优。实际部署、训练回滚和费用核对仍由各自已有机制决定。

## 9. 精确来源

旧完整双参数正文：MM peer packet 19fc44f26dcb98d96b470e5befaa02e2e04aaf92 内 reference/GLOBAL_NDU_TWO_PARAMETER_CONTROL_V2_ZH.md，11613 B，SHA256 e0e38a1f948e3fdb29cbad8fdefb5e7be2a05f571c43f804a1d2fe6b0779cc40。

旧核 global_ndu_embedding.py：Git blob b3d01288a41cc1e590d05aea0f3e41819787d51d，7665 B，SHA256 32a6ee97fa5073e332711003953eaeb74aee3085c917d5d4fe542bd910af4ae8。
其 SOURCE_CONTRACT.md：1744f1de30120cec21f504272281534060cd1751，3858 B，82d262e024f7d4ec7210a4352858feb1d3027ca19e1dcb05608b0b809bf1566e。

既有 MM 推论原文 d5ee512c8d436903a82106d760d695ecceca8b16 与独审/两措辞修订均在上述 19fc44 包中全文保留。本次不修改这些旧源。

唯一运行依赖 joint_moment_state.py：Git 3c2d038ab8e04e325b7bf0341f4e84f1ebf34e32，11423 B，SHA256 1287a5be501790bb2409adc2c90a96637917ff242bdcc7b8eb0910a7c60141db。使用其原字 Work，256-bit 结果门与 8192-operation 门不改。

