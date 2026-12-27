# 主分支 8ff72549 增量审计：联合模型对七类细胞的实际贡献

## 范围与基线

本次读取 `17568f4011b1947a3731dbc764689244b6ef0ac5` 到 `8ff72549f6972c29fa4466e1b77be918ad353b83` 的十个新增提交。GitHub compare 返回 62 个变化路径，其中 9 个 Rust 文件；变化集中在 `hepta-bellman-operator` 和 `experiments/multimodal_output_portfolio/native_joint_20261223`。这批提交没有修改本轮 Agentd、Neuron、WorkerHost 的细胞消费源码，不能因此把本轮分支上的闭环实现记作 main 已有功能。

读取并固定了 24 个源码、文档和既有日志，合计 201872 字节，逐个核对 Git blob 身份。新增加的三个生产模块、其测试、数据集接线与测试、模块导出以及核心数学和集成文档已完成静态复核。源码身份见 [SOURCE_IDENTITY.json](SOURCE_IDENTITY.json)，变化清单和阅读范围见 [SCOPE.json](SCOPE.json)。没有在这次增量检查中重新执行 Rust 或科学实验；下文的历史执行数字均来自该固定提交已经发布的记录。

固定来源：[被审阅主分支](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/8ff72549f6972c29fa4466e1b77be918ad353b83)。

## 已实现的三个原语

| 原语 | 源码中已成立的行为 | 对细胞架构的意义 |
|---|---|---|
| 不可变联合经验模型 | 按 `(next_state, exact outcome)` 合并，保留整数计数、逐样本来源和确定次序；最多 16384 行、每状态动作 1024 原子；未知状态动作拒绝 | PRED 可以向 CTRL 提供收益与后继的配对关系，避免非线性效用下丢失相关性 |
| 冻结正风险 entropic backup | 固定 eta、完整后继 continuation 和净即时收益合同；按 `count/N` 求值，未用 Q32 投影替代真实经验质量；稳定中心化、`exp_m1/ln_1p`、质量下溢拒绝 | 为一个明确的风险敏感 profile 提供数值估值及冻结律下 continuation 敏感度 |
| 完整有序动作表 | 1..=64 唯一动作；先检查 `3 × Σatoms` 的整表结构预算，随后完整求值；任一不支持、缺值、数值或取消错误导致整表失败 | CTRL 可消费同一模型和 target 下的完整估值，不因逐动作预算复用而隐式超出整表结构上限 |

公开 prediction 是 detached inspection 值；修改其字段不会修改私有模型。新模型适配器复用了既有 frozen dataset 的 evidence membership；这项检查限定为证据集合的一致性，调用者填入的收益和状态语义仍由数据 owner 负责。所有三个接口均保持 synthetic / DENY_ALL，不直接选择或执行产品动作。

相关来源：[联合模型](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8ff72549f6972c29fa4466e1b77be918ad353b83/codex-rs/hepta-bellman-operator/src/joint_world_model.rs)、[估值](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8ff72549f6972c29fa4466e1b77be918ad353b83/codex-rs/hepta-bellman-operator/src/joint_entropic.rs)、[完整动作表](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8ff72549f6972c29fa4466e1b77be918ad353b83/codex-rs/hepta-bellman-operator/src/joint_action_table.rs)。

## 静态复核结论与剩余限制

1. 联合配对保留是必要的功能增量。相同收益边际与后继边际可以形成不同的总 payoff，进而在 STOP 与继续之间给出不同选择；原线性期望接口不应被重命名成这个非线性接口。新增测试覆盖配对改变、计数投影差异与共享 successor 的梯度求和。
2. 整表预算预检按所有动作原子数累计，消除了“每个动作单独通过，但整轮预算不够”的问题。该计数明确排除 clone、来源遍历和摘要计算；它不是运行时延、MAC 或跨表累计成本。把它接入 cell 的可用性与调度预算仍需外部 owner 处理。
3. 正 eta 的经验浮点结果不自带总体或数值误差界，`numerical_error_bound` 和 `population_error_bound` 都是 `None`。源码对有限值、指数和正规化正质量的拒绝有具体测试；这些检查不能代替完整的浮点区间分析或总体校准。
4. 冻结 target 绑定输入身份，并不证明它与当前模型、时域、奖励单位及 owner 状态在语义上兼容。系统接线必须检查这组关系。实际 refinement 完成前，预测后继不能提交成真实后继。
5. 已有 MP1 模态顺序为 text/audio/image/video，E64 输入顺序为 text/image/audio/video。采用显式名称映射后才可交换向量；仅按数组索引复制会交换图像与音频。潜变量摘要也没有包含预算、phase、目标及剩余动作义务。
6. frozen evidence membership、完整候选表和数值稳定性分别处理自己的问题，没有因此补全真实 decoder、四模态训练、普通 Agentd provider、独立 evaluator 或未来时间窗口的自主改进。

上述限制与该分支自己的 [INTEGRATION_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8ff72549f6972c29fa4466e1b77be918ad353b83/experiments/multimodal_output_portfolio/native_joint_20261223/INTEGRATION_ZH.md) 和 [BLOCKERS_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8ff72549f6972c29fa4466e1b77be918ad353b83/experiments/multimodal_output_portfolio/native_joint_20261223/BLOCKERS_ZH.md) 一致。本轮静态复核没有发现需要改写这些新生产模块的确定性缺陷；这不构成全域正确性证明。

## 已发布执行证据的核对

三个阶段的既有 crate 测试日志分别记录 49/49、58/58、65/65，通过数是逐阶段版本的结果，不相加成 172 个独立最终版本测试。本次读取了对应 clippy 日志，三阶段均完成并保留既有未使用 patch 警告。没有据这些日志声称整个 workspace、GitHub CI 或普通部署通过。

合成控制实验使用 41 个固定 context、每个样本量 2048 个训练重复。最终科学包来自本地 fallback；完整工程预跑和最终执行使用相同种子，七个非源码产物字节相同，不能算两次独立实验。N=512 时，报告的 empirical-joint 平均 root CE 为约 -0.161921，固定 always-STOP 为 -0.2，oracle 为约 -0.160960。动作阈值附近仍有明显错误率，不能把小平均 regret 解释为每个状态均可靠。

单独发布的 checker 记录读取 335872 行训练 counts、1343488 个 policy bits、171712 次数值比较，最大差约 1.78e-15；该 checker 没有重放随机数生成，没有认证云端身份，也没有验证自然多模态质量。本轮仅核对发布的 checker 回执和它的限制，未重新打开或复算完整科学包，不能将原结果记为本轮新增实验。

云端记录后来定位到 `public_resource_contract_mismatch`，科学子进程未启动；原 job 的 canonical release 因 active/unknown 状态被拒。其停止与释放仍未确认。本轮没有接管或改写这个其他任务的 ledger，也没有把本地结果标成 Colab 成功。

来源：[科学结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8ff72549f6972c29fa4466e1b77be918ad353b83/experiments/multimodal_output_portfolio/native_joint_20261223/cloud/RESULTS.md)、[当前范围及云端后续诊断](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8ff72549f6972c29fa4466e1b77be918ad353b83/experiments/multimodal_output_portfolio/native_joint_20261223/SCOPE.json)、[独立重建记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8ff72549f6972c29fa4466e1b77be918ad353b83/experiments/multimodal_output_portfolio/native_joint_20261223/independent/full_local_fallback_audit/audit_summary.json)。

## 对七类细胞下一步的调整

PRED 的发展应复用这个联合接口，补实际状态映射、完整语义、变化检测和独立校准；CTRL 应消费冻结且完整的估值表，同时保留实际执行 owner 与共享成本账目。VERIFY 需要把“经验估值正确”“总体误差资格”“未来实际效果”设成不同的验收问题。LEARN 应保留训练阶段的数据独立性；冻结律梯度没有包含改变采样分布、边界事件、encoder 与 decoder 的全部训练导数。

本轮 MEM 数值—持久化—Agentd 消费闭环继续使用原有 owner 与三动作 memory profile，暂不强行嫁接不同含义的 entropic reward。将来接入时，应建立一个显式版本化的 reward、state、target 和动作映射，不能把现有数值结果直接解释成任意 NDU 效用。

七类细胞的角色划分无需因这批提交增加第八种基础细胞。它补的是 PRED/CTRL 之间的模型内容和估值契约；身份、时间、可用性、effects、预算和生命周期仍应由共享的 cell 底座提供。当前优先级仍是完成可验证的真实数据流，再用独立任务和完整成本检验是否获得系统级优势。

