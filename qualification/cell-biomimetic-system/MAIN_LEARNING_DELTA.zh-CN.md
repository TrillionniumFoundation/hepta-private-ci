# 最新 main：学习迭代、兼容 bundle 与 NDU

本报告固定读取 main `7f467abbd6d64bf4c939010d2f0863499f3fd09c`，比较基线为
`7c2c37af4de526e2e8372eb06b54ccb6bb0fafb6`。覆盖 58 个增量文件中的 16 个：
learning-artifacts、NDU 和 intelligence 对应增量。这里读取 Git 对象，不把研究分支中的旧 Rust 文件当成最新主线。
清单见 [MAIN_SOURCE_INVENTORY.json](MAIN_SOURCE_INVENTORY.json)。本次进行了静态源码、测试语义与调用点审阅，未执行此 main 的 Cargo 测试。

**主线新增了具有实质约束的学习协议核心，但尚未发现它进入 agentd 产品启动路径。**
应分别记录协议实现、真实工作执行和产品接线，不能把其中一项替代另外两项。

## 1. 七阶段学习状态机

[`LearningIterationCoordinatorV1`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-learning-artifacts/src/learning_iteration.rs)
具有 Experience、Dataset、Training、Evaluation、Proposal、Selection、NextUse 七阶段。
它验证已有 owner 的 observation，本身没有启动训练或外部任务的执行权限。

| 已有约束 | 固定源码中的实际行为 |
| --- | --- |
| 评价协议预冻结 | evaluation_profile 非零并写入初始摘要；训练 lineage 和评价回执必须匹配 |
| 数据来源 | dataset 引用原 experience，训练引用记录的数据快照与原 bundle |
| 候选版本 | artifact ID 改变，generation 恰为下一代，rollback 与 source bundle 一致 |
| 角色关系 | trainer、evaluator、selector 互异；next-use observer 不等于 trainer 或 selector |
| NoUpdate | 保留原 bundle，仍必须完成 selection 和后继任务使用，不能提前宣告生命周期完成 |
| 后继作用域 | 相同 principal/agent/cell、不同 source run，并绑定选择、步骤、状态回执 |
| 重放与恢复 | 相同末条回执可在过期后读回；恢复按顺序重验，失败不改变快照 |

上述角色限制验证的是 ID 关系，实际凭证独立性仍需原 owner 保证。重放也不能检测合法旧快照被截短重用；源码明确要求持久 owner 另行认证当前头。
[`learning_iteration_digest.rs`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-learning-artifacts/src/learning_iteration_digest.rs)
把 owner 集合、作用域、原 artifact、评价 profile、envelope 和五项学习预算一起绑定；阶段字节包含前驱和对应 observation 身份。
这种摘要绑定不认证签名，也不证明引用的数据或工作实际存在。

保留旧模型的 `RetainedModelNextUse` 与采用新模型的 `NextUse` 分别要求 task-owner publication 和 state-cutover receipt，使用不同编码 tag。
相应测试检查互换、分区/选择错误和旧签名字节向量；旧 tag 保持不变。这是后续消费语义的实质改进。

## 2. 中周期更新范围

[`FrozenLearningScopeV2`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-learning-artifacts/src/learning_iteration_scope.rs)
冻结原请求、owner 集合、scope 与 update-rule 摘要。

| 范围 | 可变部分 | 必须保留 |
| --- | --- | --- |
| Cell | cell adapter、heads、calibration、composition | base、organ adapter、公共编码/数值/输出/状态语义 |
| Organ | organ adapter、heads、calibration、composition | base、cell adapter、公共编码/数值/输出/状态语义 |
| BaseRelease | 中周期接口返回 SlowReleaseRequired | 由单独慢周期发布路径处理 |

候选必须保留冻结的 update rule。恢复快照时，所有历史 Training 都被重验；之后 NoUpdate 不放宽原范围。
但 `with_frozen_scope` 必须由实际 owner 调用。基础 `new` 保留无 scope 的旧模式，scope 本身也不在公开 snapshot 字段内，
需要外层独立保存、认证并在恢复时重新附加。默认创建 coordinator 不能理解为已经启用了中周期范围限制。
[`scope tests`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-learning-artifacts/src/learning_iteration_scope_tests.rs)
明确以旧模式可接受、附加范围后拒绝作对照。

## 3. 兼容 bundle 与状态切换

[`CellCompatibilityBundleV1`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-learning-artifacts/src/cell_bundle.rs)
绑定 base、两级 adapter、heads、组合顺序、encoder、tokenizer、normalizer、校准、numeric profile、输出 schema、状态 schema 与状态语义。
训练 lineage 另外绑定数据、规则、评价协议和回滚前驱。这已接近本轮提出的完整 Cell 身份。

状态切换计划私有封装 operation、owner、partition、前后 bundle、后继 generation 和 transition。
Preserve 要求全部计算成分相同；Reset/Migrate 要求非零目标及对应转换/资格摘要；readback 逐项核对计划、owner、分区、版本和 checkpoint。
代码没有实际执行 writer fencing、张量转换、清零或持久发布。非零 owner receipt 摘要也不等于经过认证。
应把研究原型的原子采用与 HIA 状态重置映射到现有真实 owner，再向本接口提供可认证读回。

## 4. NDU 的新增离线评价通道

[`evaluate_generation_rollout_v1`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-ndu/src/generation_rollout.rs)
接受至多 1 MiB 的规范 ASCII TSV 和 128 个 candidate；验证 objective/source/model pin、逐行 scope、唯一 candidate/support 和明确的零效果 abstain。
文本、图像、音频、视频分别以 1/2/4/8 位表示，当前要求至少两种；非 abstain 模态集合不符计硬约束违反。

它调用真实 Rust `evaluate_candidates_with_policy`，独立保留 modeled units 与测量秒数，将纳秒向上换算为 Q32 秒并分别施加上限。
utility、risk 有范围，返回值固定 `AuthorityPosture::DENY_ALL`。
这里的实际 evaluator 是评价函数，不能据此声称实际生成了多模态内容、采用了模型或执行了工具。

utility、risk、时间和支持摘要来自输入者，scope 相等不认证测量，metric manifest 摘要不验证内容。
[`8 个测试`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-ndu/src/generation_rollout_tests.rs)
覆盖模态、预算、abstain、绑定、重复支持和数字语法；fixture 的支持是固定字符串摘要，没有真实生成器输出。

## 5. 调用点、验证范围与下一步

对固定 main 全部 `codex-rs` 内容搜索，`LearningIterationCoordinatorV1`、`FrozenLearningScopeV2`、
`evaluate_generation_rollout_v1` 仅命中各自实现、导出和测试，未找到 agentd 产品调用者。
模块注释里的 owner 职责应视为接入约定。本组有 20 个新增 learning/bundle 测试函数和 8 个 NDU 测试函数；本次未运行，不能记为本轮测试通过。

`hepta-intelligence/src/evaluated_shadow_tests.rs` 此次修改将 Windows 共享锁竞争与关闭 owner 后的损坏恢复分开，
非 Windows 保留原损坏/poison 检查；这是平台测试修订，没有新增生产学习能力。

下一步可复用上述类型，把真实 experience/dataset/trainer/evaluator 回执接入冻结的 profile 与 scope，
继续走原 proposal/selection/state owner，并由另一个任务实际消费后出具 NextUse。
当前 coordinator 只核对回执报告的成本是否在单次上限内；仍需执行前预算预留、失败/UNKNOWN 成本保留与跨试验不可重置账本。
单次参数效果、状态一致性、全成本和改进器的跨任务能力应分别验收。

主线增量缩小了协议和数据结构的缺口；真实端口、可信测量、产品接线、基础模型效益和多代改进仍分别开放。
因此建议在原权威边界内渐进整合这些能力，而不是把新协议类型等同于已经完成 RSI。
