# Batch25 全文件审阅：数值契约、策略消费者与权重恢复边界

本批读完固定 `9b849ab60cb26677831b3fcac409317093e9585e` 的 50 个原路径：492,474 字节、13,943 行，30 个实现文件和 20 个测试或测试支持文件。112 个完整可见段覆盖每个文件全行；五个截断段全部零信用，另五个原范围补读段完成替代。所有原 blob 都通过正常 Git 全文获取与本地原字节校验。详情见 SOURCE_IDENTITIES、READ_SEGMENTS、REJECTED_READ_SEGMENTS、SOURCE_READ_NOTES 及阅读矩阵。

**本批确认了数值 profile 转换、role metric 判定和真实策略/队列 owner 接口；同时明确了这些接口距离全模态 NDU 训练闭环的边界。** 新增一个普通类型契约一致性缺口 F25-01，给出最小修复与窄回归设计，尚未修改生产代码或执行测试。

## 1. 覆盖与版本

本批开始时正式基线为 1,143 / 1,145；冻结前 ROOT 已独立接受 Batch24，正式固定树 **1,193**，正式 dd25 **1,195**。两份正常回执为 `aa75e7ccb2131778b1bff5611094af7548958bdc`（5e7e37 / 1,374 checks）和 `80be78142282e46e41629fedd0be5ca38d6abb6c`（a39885 / 166 checks）。历史候选进度与首次元数据验算保留不改；最终以前述已接受并集去重。加本批之后，固定树候选 1,243、dd25 同 blob 候选 1,245，新增五十仍等待 ROOT 核验。下批原身份范围已准备，不把下载完成当成读取完成。

固定树共有 12,636 个文件。按候选并集计算，仍有 11,393 个未覆盖路径；其中实现 3,509、测试/测试支持 1,684、example 43。Hepta 范围尚有实现 248、测试/测试支持 255、example 10。**这不是全仓审计完成。** 本批原路径没有落入 dd25 的四个变更 leaf；同 blob 转移候选使用完整原树变化证明，未自动继承变更 blob 的信用。

## 2. F25-01：四字段声明，只有两个执行 shared-mode 校验

类型把 base、organ adapter、cell adapter、head 都声明为 `CellBundleModeV1`，但是 `CellBundleInheritanceV1::validate` 只对 base 和 organ adapter 检查 SharedImmutable sibling digest 一致。head 与 cell adapter 没有对应调用；原测试只检查 base：[codex-rs/hepta-types/src/cell_split.rs:174–192](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-types/src/cell_split.rs#L174-L192)；[codex-rs/hepta-types/src/cell_split.rs:637–700](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-types/src/cell_split.rs#L637-L700)；[codex-rs/hepta-types/src/cell_split_tests.rs:238–251](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-types/src/cell_split_tests.rs#L238-L251)。

最小设计是确认这两个模式受支持后，为两字段补上现有 helper；若有意不支持，应显式拒绝。它只补齐语义计划校验，不增加权重选择或发布权力。持久化历史中若存在此前被接受的异值共享计划，需按正式兼容策略处理，不能改写证据。没有编写或执行利用行为，没有观察到部署模型实际错误，也没有把 proposed repair 记为已修复。

## 3. 有实际算术，仍需绑定数值语义

`numeric_conversion.rs` 不是空接口：它执行 checked i128 缩放、目标舍入，并输出精确误差界。注册 profile 把 scale、rounding、unit、normalization 与版本绑定；旧 FixedQ32 的 toward-zero 算术与相同 raw scale 的新 profile 不自动等价：[codex-rs/hepta-types/src/numeric_conversion.rs:1–260](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-types/src/numeric_conversion.rs#L1-L260)；[codex-rs/hepta-types/src/numeric_profile.rs:1–301](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-types/src/numeric_profile.rs#L1-L301)。

role metric policy 也执行真实阈值计算与结果重算，样本不足、失败与通过有区分；metric observation 自身并不作 acceptance。Split proposal 使用给定模板/telemetry/评价引用生成计划；它不执行 tensor 分割、学习或安装。这些实现能承载 NDU/模型的类型合同，但没有让任意原始媒体自动变成可训练 latent state：[codex-rs/hepta-types/src/cell_role_metric_policy.rs:1–358](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-types/src/cell_role_metric_policy.rs#L1-L358)；[codex-rs/hepta-types/src/cell_split_proposal.rs:1–241](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-types/src/cell_split_proposal.rs#L1-L241)。

## 4. 产品测试的真实调用与人工数据

V1/V3 intuition 产品测试调用了真实 host、prepare/commit、ledger 和 witness 代码；但是候选 utility 分别是手工原始值 7 和 17，model/scorer、calibration/OOD 身份也是测试构造。V3 的 cold reopen 验证的是一条 Decision 记录，不是更新后数值参数：[codex-rs/hepta-agentd/tests/intuition_policy_product.rs:77–178](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-agentd/tests/intuition_policy_product.rs#L77-L178)；[codex-rs/hepta-agentd/tests/intuition_policy_product_v3.rs:205–311](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-agentd/tests/intuition_policy_product_v3.rs#L205-L311)；[codex-rs/hepta-agentd/tests/intuition_policy_product_v3.rs:498–560](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-agentd/tests/intuition_policy_product_v3.rs#L498-L560)。

Prompt 的具名产品测试用 ByteTokenizer 和手工选择的 `HeuristicNoCertificate` portfolio，验证 exact registry bytes 被 stage，不是优化器最优性、provider 输出质量或模型训练：[codex-rs/hepta-agentd/src/prompt_runtime_tests.rs:37–49](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-agentd/src/prompt_runtime_tests.rs#L37-L49)；[codex-rs/hepta-agentd/src/prompt_runtime_tests.rs:676–767](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-agentd/src/prompt_runtime_tests.rs#L676-L767)。

这些测试源码是有价值的正常回归设计，本批全部未运行。不能仅凭 product、learning、checkpoint、model digest 这些名字上调进度。

## 5. 当前 owner、queue ACK 与恢复对象

Authbus ingress 在当前 owner/readiness/trust 边界处理请求，dispatch 对原队列任务提交或 reconcile。协议明确 QueueAccepted 是入队，不是任务效果完成。checkpoint 保全 owner/generation/replay witness，event buffer 是内存 observability；二者都没有数值权重：[codex-rs/hepta-agent-protocol/src/authbus.rs:1–106](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-agent-protocol/src/authbus.rs#L1-L106)；[codex-rs/hepta-agentd/src/authbus_dispatch.rs:1–334](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-agentd/src/authbus_dispatch.rs#L1-L334)；[codex-rs/hepta-agentd/src/authbus_checkpoint.rs:1–266](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-agentd/src/authbus_checkpoint.rs#L1-L266)。

prompt 的冷恢复测试保留“已派发但终态未知”的状态并阻止盲重试；post-rename ACK 丢失也不当作未发生。此类控制面闭环应保留，但不能替代训练之后的 tensor persistence/loader/forward 闭环。

## 6. 依赖复核与未升级为缺陷的两项疑问

既有 neuron split 消费者确实把原 checkpoint 的 Q24 状态按显式 partition 投影成 child payload，要求 optimizer Reset；runtime 检查 committed checkpoint、selected/candidate weights 和 generation/fence。补充区间已记录，新全文件信用为零。这保留了已有数值/状态实现的实际价值，也限制了 F25-01 的影响范围：typed plan 校验不足不等于观察到最终安装不受检查。

旧 Copy 的 schema 规则与 role 通用 Copy 不同，但已核 neuron 路径不执行 Copy，因此暂不建议改旧协议。可执行 metric policy identity 与 profile marker 的 owner 绑定仍需沿真实 adoption 消费者确认，本批不把未观察的部署状态写成缺陷。此前已有的窄 PenDigits 数值 loader、frozen-credit preview 等实现不因本批范围而被抹掉；参见 TRAINING_AND_CURRENT_VIEW_CHAIN_ZH.md 的精确原身份。

## 7. 后续工作与交付边界

真实全模态训练目标仍要在同一受许可版本链上给出 encoder 输入/特征、实际数值 forward、NDU law、对应参数更新、新参数持久化及冷加载再 forward。B25 增加的是实现边界的源码证据与一个窄契约修复设计，不增加新的科学增益结论。研究实验、严格上界、既有失败与 no-adoption 记录未修改。

下批固定 50 个未读路径、597,992 字节，以数值 neuron/checkpoint 回归和实际 inference、automation/native gateway 消费者为主。只有 ROOT 可以执行项目/科学/远端任务或写 Git refs；本包的 metadata 检查只是字节、行界、身份和集合检查，不构成测试或模型执行。
