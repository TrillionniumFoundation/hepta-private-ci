# 联合 world model 到 counted Riccati：源码接合审阅

本件将仓库现有不可变 JointWorldModelV1 的原始联合经验计数接入 counted Riccati 数值核。实现、八个回归源、原依赖、精确 patch 与计划已封存；Root 完整审读227行实现、290行测试源和依赖定义，并完成58项静态/身份/代数检查。当前该候选尚未编译或运行；正常 Rust 门在新的隔离继任目录执行。

## 已落实的具体行为

- 入口只接收不可变 model，内部调用原 predict_joint_transition。caller 可修改的 detached prediction 不能作为输入。
- 每个 observed atom 用 next_state 与 exact outcome 两者匹配；相同 next_state 的不同 outcome 保留为不同 atom。continuation 必须完整、唯一、按原 canonical 顺序对应。
- 原 count 和 sample_count 直接进入整数加权和；不读取 ProbabilityQ32 来替代真实经验质量，不重归一遗漏样本。
- 原 sample_id/evidence membership、model_digest、estimate_digest 和 continuation evidence 进入返回的来源绑定。
- outcome 是匹配键，接口不自动把它加到 continuation，也不在 flow 后再次扣 terminal fee。
- clock、C、duration 与 fee 沿原 counted 核的共同时钟规则验证；失败不修改 owner。
- 在克隆支持集之前，先检查并保守收取最大 copied-payload 工作量；同一个累计工作计数跨调用保留，失败不退已接受的费用。

原数据结构限制16,384 samples、1,024 joint atoms及128-byte StableId。保守复制费用是源码中使用 Rust 实际 size_of 的明确公式；成功调用的总结构工作量为 B_copy+4097+1024K+164M。它不是 CPU 指令数、实测时长或业务 utility fee。实际 owner 的费用记账仍须按已定义的成本合同接合。

## 有意义的回归源

八个测试覆盖原 joint keys/counts、detached 篡改无效、映射缺失/重复/错序/错 outcome、来源绑定、clock/C、费用不重复扣减、复制前取消/预算、跨调用累计工作、整数溢出、来源变更与全容量支持。

M=3、两次 continuation=-1、一次0的零时长参考，由独立整数除法得到 Q32 包围 [-2863311531,-2863311530]；额外非复制费用为6637结构单位。全容量向量使用1024 atoms/16384 samples、P=(-Q,-Q)、duration=9，期望指数为54Q、40项指数核、零固定点。这里是 authored expectations，不是已执行测试数。

## 保持的研究边界

完整 observed empirical support 不等于完整真实 population support。实际抽样条件、条件覆盖、连续抽象误差、公开信息下的同一后续策略、真实风险预算以及自然模型的收益仍须独立验证。receipt 保留 synthetic 与 DENY_ALL，不授予执行权限。

这解决的是现有 model 与数值核之间会丢失原联合计数的接线问题。它尚未给出自然多模态训练的端到端收益，也没有把 caller 声明的 continuation 变成已证明的最优策略。

## 正常门的适用规则

父包是 f1190f23785cfcee04a8073c855fcb9634c66ab5；实际执行以刚完成正常门的 Riccati 父源码为准，只机械接入薄 module/export 注册并记录精确差分。原 counted 数值实现与旧测试不改。

依赖来自80c6fd8e5464e23587d62ad3c16ba2122ab88f7f，其中已具备 bellman-operator/types 等依赖。本候选没有 Cargo.toml、Cargo.lock 或 BUILD 修改。因此按 AGENTS 的条件规则，运行 just test -p codex-hepta-ndu → just fix -p codex-hepta-ndu → just fmt；不额外要求 bazel-lock-update，也不在 fix/fmt 后重测。原封包合同的“Bazel/just”是旧泛称，不能解释成每次无条件跑 Bazel。

## 原件

SOURCE.envelope.json 保留 blob 008f3fc0d374a9349b221a2253d00357ee4e3bdd 的完整原字节：242319 B，SHA256 c4ab0543461440936d7ac5cd6578793eff79280ff8b4c7e73465eb07d7d2d791。22个成员均已核对 bytes/SHA；原父 counted 文件、依赖源码和可逆 patch 均在包内。ROOT_STATIC_REVIEW.json 单独记录 Root 的58项检查。计划视图保留 source-only 状态，待实际 Rust 结果另行追加。
