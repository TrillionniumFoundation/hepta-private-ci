# 当前已发布 CellHead 的受检父本读取

## 已闭合的范围

在原始训练日志、原始 Memory Replay 和 Artifact CURRENT 仍有效时，`CellHeadPublishedShadowV1::with_current_parent` 为一个同步、有限的数值回调提供同一 Cell 的已发布父本；它不会自行颁发新的 ModelUpdate、发布、策略选择或采用权限。失败即关闭本次加载的实例，回调已进入后的结果与后置检查错误同时保留。

新增请求同时固定父本 payload、action binding 和冻结的 successor work digest。每次读取在 admission 落盘前后检查原始 Memory 来源及当前 Artifact 签名、frontier、完整祖先和撤回状态，且不跨 CURRENT 变化复用 admission。新的父本读取计数与 shadow 推理计数分开。

集成回归真正运行了首次授权拟合与 gen2 发布、暖读取、原日志/独立 witness/Artifact owner 的冷恢复，再从同一 gen2 做第二批 2 行的纯数值拟合得到 gen3。错误父本、错误 binding、零 work digest、实际祖先数据集撤回均在回调前拒绝；第三次时钟检查故障在回调后保留 outcome 并关闭缓存。

## 原生验证与来源

`just test --locked --offline -p codex-hepta-agentd --test cell_head_parent_continuity --test-threads 1 --retries 0`：1/1 通过，测试 4.271 秒；Nextest run `4385f223-3759-4914-8b0b-65f7e4882248`。这是一次特定回归，不是全仓测试。

Rust 1.96.0，aarch64-apple-darwin。测试前整个 codex-rs 基线树与上游 `19abea1ce8eada2716361c87f8113f1af3b7c227` 完全相同；本地投影仅 .github 和 qualification 不同。实际测试源码树为 `f92c4da2b5b56b89f9792234228db60a2b1323c8`。完整源码和逐文件身份见 source-identities.json；不得把测试投影写成上游完整树测试。

`just fix --locked --offline -p codex-hepta-agentd`、`just fmt` 均返回 0。fix 对两个旧文件产生的无关修改已精确恢复；最终仅 5 个本补丁 Rust 文件改变。依 AGENTS 要求，格式化后没有再次运行测试；测试时与格式化后文件摘要分别保留。

## 失败与计数

attempt-01 因旧 target 目录不存在，缓存复制失败，未编译/拟合；attempt-02 完成原生库编译但新测试引用未声明 pretty_assertions，编译失败，未拟合。删除该导入，未增加依赖。
attempt-03 首次拟合和暖读取成功，冷恢复误用旧配置时钟，实际被 Host(SignerContext) 拒绝；修正为恢复时真实时钟。
attempt-04 暖/冷读取成功；第二批有负 activation，原编码器正确拒绝，尚未进入第二次拟合；改为预先冻结的非负向量和对应 work 摘要。
attempt-05 通过。全部调试尝试合计重复运行首次合成拟合 3 次，成功第二批数值拟合 1 次；不是 3 个独立质量样本。未调用 provider。

## 计时口径

成功回归中数值 fit receipt 为 186041 ns（solver 108500 ns、freeze 39666 ns）。parent wrapper 为 133914250 ns，包含数值 fit、admission fsync 和前后 CURRENT/来源/时钟围栏，不含更外层 Memory Replay admission。二者不能相加，也不能据此推出通用倍数加速；仅为 2 行、14 维固定 fixture 的单次观测。

## 尚未闭合

第二批是纯数值 probe，未颁发第二批 ModelUpdate，未由正式 journal 接纳，未发布 gen3，未采用。gen3 的 value/uncertainty 参数保留，不代表旧任务 action 能力保持。真实用户 A→B 跨任务收益、B 实际使用同候选、神经回路生长、PoUW 结算均未由此回归证明。

当前 operator 仍以 `new_operator_parent` 重建 gen1，且 CLI 没有原生 Artifact 发布/父本恢复接线。旧批和新批 Memory purpose 绑定不同父本/代次，现有 CurrentCut 回调持有 mutex 和 SQLite BEGIN IMMEDIATE；不能在旧回调内异步重入新 owner。持续训练下一步需要受保护的双来源/双 purpose 组合，并保持每份原许可，不得把这次 scoped read 当成该授权。

所有例证用过的祖先数据集在回归末尾已真实撤回，Memory grant 也有短有效期。artifacts 中的 bytes 仅供历史数值重放；它们不表示当前仍可被采用或结算。

## Stage 4 补充：冷恢复范围

本阶段重开了原 journal/witness 与 Artifact owner 文件，但仍保留内存中的
PublishedCellHeadArtifactV1；不能据此声称该对象消失后的完整进程冷恢复。
后继 publication_ack_recovery_20261207_5ff3 已验证不保留旧 Published 值、
从实际 ACK 在新作用域重建；Artifact CLI 独立进程恢复另行验证。
