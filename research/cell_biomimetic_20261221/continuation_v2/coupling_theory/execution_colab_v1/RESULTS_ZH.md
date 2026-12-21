# 内生记忆门控：推导、精确核验和实际 Colab 回执

2026-12-21，新检查在 HeptaRuntime 管理的 Colab CPU 上以单次原始派发完成，exit code 0。源文件与执行前审阅后的 Git 字节一致；没有执行旧 check_bounds，没有训练模型或调用 HIA。原始归档 31,336 bytes，SHA256 为 d9b443854a34dfec68b68c742eb3ab6d3d124352f9b59bcbd82e8f73d7e18dc6。

## 推导对架构的约束

完整状态在共同无 cue 后缀上以统一 rho<1 收缩、编码固定且读出 Lipschitz 增益有统一有限上界 L_D 时，两个 cue 为 ±a 的最坏回忆误差满足

\[
e_T\geq\left[a-\frac{L_DB_a\rho^T}{2}\right]_+.
\]

B_a 是编码后两状态距离的上界。隐藏持久 bit、随时间增大的读出增益、非 Lipschitz 符号判别和重新注入 cue 都会改变前提，不能混入上述结论。实际每步量化的映射还可能有多个固定点；理想线性映射的收缩不自动成为实际格点映射的收缩。

因此，本项目的精确持久 MEM 与快速衰减状态采用不同合同是有数学理由的。MEM 的单位保持增益并未被新的门控分析消除。共同操作下可以控制 MEM→快速状态的误差；若操作由状态内生决定，还必须证明操作保持一致。

对当前合法集合，若评分误差满足 |s_hat_a-s_a|≤delta_a，参考胜者相对每个其他操作的 gap 严格大于两者误差预算之和，则操作相同。统一预算 delta 时是 top-two gap>2delta。等号、离散 payload 选择、地址、RESET 目标、时间协议和 owner 当前性都需要单独处理。

令 tau 为第一个无法验证这些前提的决策步。长度 T 的运行仅在 tau≥T 时可以沿用耦合到达 state T；失去判据不表示实际已经出错，也不允许继续套用同操作递推。对于两条整段损失均属于 [0,B]、成功路径有确定统一差界 Delta 的任务，

\[
\mathbb E|\widehat L-L|\leq\Delta+(B-\Delta)\Pr(\tau<T).
\]

如果只有随路径变化的预算，应将它保留在成功事件的期望内部。条件 hazard 的乘积界不需要各步独立，但仅有无条件边际概率时不能使用该乘积。完整前提、证明及反例在 [GATED_MEMORY_ROBUSTNESS_ZH.md](../GATED_MEMORY_ROBUSTNESS_ZH.md)。

## 实际检查

| 项目 | 实际完成 |
| --- | ---: |
| 固定 clipped decoder 达到回忆下界 | 300 个有限状态对 |
| 严格整数失效阈值及前一步 | 36 个 |
| 有限 cue 输入窗口 | 3 个 |
| 跨量化边界的接近状态对 | 16 个 |
| 实数收缩、观察时量化 | 65 步 |
| 实际量化映射的两个固定点 | 32 步 |
| 非 Lipschitz 符号读出例 | 17 个 |
| 精确评分扰动枚举 | 3,375 个 |
| 满足严格 margin 的组合 | 1,134 个，全部操作一致 |
| 不满足充分条件的组合 | 2,241 个，其中 425 个实际分歧 |
| 内生 WRITE/RESET/HOLD 轨迹 | 一条 24 步保持；另一条第 10 步首次失效后停止 |
| 相关失败及任务损失 | 两个四原子的有限概率空间 |
| 完整 trace | 510 条记录 |

这些数量不能换算为真实用户任务成功率。第二条门控轨迹是专门构造的边界反例。相同单步边际概率的两个有限空间分别产生 3/4 和 1/4 的时域失败概率；用边际概率机械套独立公式会在前者低估风险。损失拆分在两例上分别取到 25/32 和 11/32 的等号。

## 冻结、审阅和执行身份

推导和检查源在 Git 提交 7aa7237604dbcdabe4cd3fbc6fd76be53e5ef362 中固定，Colab runner 在 0e0efdf22ce2aa09664849962f0ba39124a6d764 中固定，均早于真实执行。

- proof SHA256：1f9cb123d430a720b9da7dc1eb939ab7fb7792eca7807c4b78040c595adcb197。
- checker SHA256：988796b7d43d15ab3f24ee54d8e5d71f598784f9e19969c2140bf486c9d1c8d5。
- runner SHA256：dac189fb25a3d89a23d81daeb07a2c03f8db3cc82b5f9b07c407078e0c727a19。
- cloud job：d84161b0-2295-4518-87c2-17c9276be506；submit_attempts=1。
- 数学检查 wall：49,534,710 ns；父进程 CPU：49,120,414 ns。云端科学进程约 0.327 秒，包含脚本设置与归档；以上均不是整个研究或资源创建所用时间。

独立静态审阅后补明了统一确定损失预算、hazard 的 [0,1] 范围、观察量化反例的正 rho，以及离散对应在协议更新下保持。脚本中未另行计算的 recall_error 常量字段已移除。执行前审阅和差异分别保存于上层 GATE_PRE_EXECUTION_REVIEW.json 与 GATE_REVIEW.diff。

归档取回后，8 个成员、原 manifest、4 个源文件、结果里的源 SHA、510 行 trace 和 trace 压缩字节身份均核验通过。取证步骤没有重复科学执行。可读结果见 [RESULT.json](RESULT.json)，完整有限轨迹见 [TRACE.json.gz](TRACE.json.gz)，资源及原始执行结果见 [CLOUD_JOB_COMPLETION.json](CLOUD_JOB_COMPLETION.json) 和 [ARTIFACT_VERIFICATION.json](ARTIFACT_VERIFICATION.json)。

## 资源和结论边界

本次是新的代码、新的科学任务与独立 provision key。最初未指定该 key 的 bind 被 STATE_DESTINATION_CONFLICT 阻止；使用受支持的显式 provision-key 路由后，绑定了新建的独立 CPU runtime。原 profile 没有被覆盖。原 check_bounds 的云端任务 8f779c7a-b378-450c-8d18-8b4f639b2b94 保持 UNKNOWN，此次成功不改变其状态。

执行对象是 Python Fraction 的有限数学构造。一般结论依赖文中假设和证明；本结果没有测量真实任务 hazard、学习门控质量、七族整体稳定性或 RSI。下一项已在推进的机制研究将从可观察信号学习 WRITE/RESET/HOLD，并分别记录低 margin、错误 RESET、保留损失与实际成本。
