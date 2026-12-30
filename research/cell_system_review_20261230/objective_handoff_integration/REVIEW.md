# ObjectiveStart 最小材料交接：独立静态审阅

审查日期：2026-12-30。审查者：`cell_neuroscience`。基线：`76c27c9f4eaaef35b37c26a02ce45646fe375446`。Donor：`0cc431a7592f3a6c322dce02d26cbe3b7a8ff785`。范围由 [PORT_IDENTITY.json](PORT_IDENTITY.json) 的 9 个 Agentd 文件限定。

## 1. 结论

**未发现这次最小移植的实现阻断问题。** 它将已认证、已持久发布并读回的 ObjectiveStart 完整结构化材料，借用交给既有 host-owned provider，并在进入原 runner 前拒绝 provider 返回的目标材料替换。原有 Production、半配置、currentness 和 runner 后续准入顺序保留。

**这是公共 Rust trait 的源码兼容性变更。** `build` 增加必需的第三个显式参数（不计 `self`）。本仓库基线没有该 trait 的实现或跨 crate 调用需要迁移；外部宿主实现仍需更新签名，不能宣称源码向后兼容。crate 的 `publish=false` 不消除其他源码消费者的迁移责任。

本次只读比较基线、donor 与工作树，检查调用点和测试源码，未修改生产或测试文件，未运行 Cargo/Bazel、测试、模型或实验。静态未发现遗漏不等于本次完成了全 workspace 编译。本报告也不把材料交接称为已安装默认 provider、已实现学习闭环或已完成七 owner 的真实成功执行。

## 2. 移植身份与范围

环境掉线前已逐文件读取工作树、基线与 donor 并核对清单。恢复后再次只读计算 9 个文件的长度及 SHA-256，全部与当前清单一致，不依赖恢复中的 Git 对象库。

- 除 `lib.rs` 外，8 个文件逐字节等于指定 donor。
- `lib.rs` 相对基线只有 `pub use objective_runtime::AgentdCanonicalObjectiveMaterialV1;`，未混入 donor 的 model-pin 导出。
- `intelligence_product.rs` 的增量仅是 `#[cfg(test)]` 下导出未准备好的 fixture；对应测试文件只增加 fixture 构造帮助函数。
- 生产语义增量集中在新材料类型、provider 参数和 ObjectiveStart/state 交接。配置默认值、运行器实现、权限文件安装、模型 pin 和学习运行时没有随此次移植改动。
- 初次清单中两个新文件的 `base_blob` 曾写成不存在的 `ref:path` 字面量；恢复后已确认当前清单将它们改为 `null`。该身份表达问题已经修正，代码字节未因此改变。

## 3. 认证、持久发布、借用及调用顺序

依据 [objective_runtime.rs](../../../codex-rs/hepta-agentd/src/objective_runtime.rs) 的 `ObjectiveRuntimeHost::submit` 与 [state.rs](../../../codex-rs/hepta-agentd/src/state.rs) 的 `start_canonical_intelligence`：

1. 原有 readiness、期限、签名及作用域校验先运行。Envelope 在认证后解析；profile 来自 owner-local 冻结文件；context 的 revision、当前时刻、profile digest 和授权来源由宿主构造。
2. 在原互斥区内做 replay admission、调用 `compile_and_publish_objective_run_v1`、从同一个 durable journal 读回完整 `RunStartRecordV1` 并更新序号前沿。互斥区结束后才进入七 owner 准备路径，没有把锁跨 `await` 持有。
3. 发布后再次检查 readiness 与当前 trust。可选 objective observation 保留原位置；只有 `Compiled` 分支创建新材料包装并交给 canonical 路径，`ExplicitAbstain` 分支不调用 provider。
4. `start_canonical_intelligence` 先执行原 serving-profile gate 和完整配置检查，再检查当前 RunStart，然后验证材料与 record 一致，才调用 provider。
5. Provider 返回后先逐字段比较 objective envelope/profile/context，再执行原 `invocation.validate`。通过后仍由原 `runner.prepare_for_run_start` 执行准备。
6. 原有 runner 后 currentness、intuition authentication、两次提交前 currentness、run/context attachment 及 `finish_canonical_admission` 的收据处理顺序均保留。

这条调用链中新增材料不会自行创建运行器、获取权威文件、授权效果或选择模型版本。其发布对象与 admission 必须继续是 `DENY_ALL`。

## 4. 材料不可替换的边界

[objective_canonical_input.rs](../../../codex-rs/hepta-agentd/src/objective_canonical_input.rs) 的包装只有私有字段，借用 envelope、profile、context、publication 与 record。构造函数 `pub(super)` 位于 `objective_runtime::canonical_input` 子模块，限于 ObjectiveRuntime 模块边界；没有外部公开构造器或反序列化入口。对外 getter 仅给共享引用。

`require_record` 检查完整 record 相等、RunStart snapshot、admission binding、compiled disposition、deny-all posture、profile digest、context revision/profile 选择、source/intent identity、授权适配器与记录 issuer 的关系、规范目标语义字节、ObjectiveFunction digest 以及非零 publication identity。这些检查发生在 provider 之前。

`require_inputs` 对 provider 返回的三份 objective 输入使用结构化 `PartialEq` 完整比较，因此不能只保留旧 digest 而替换 locale、profile revision 或 context 时刻。它发生在 invocation 校验与 runner 之前。允许 provider 把借用值 clone 成相等的 owned 输入；其他 owner 及 intuition 的输入仍须满足既有权威来源合同。

这里交接的是**解析后的完整结构化原料**，不是原始 JSON 文本字节，也不是把 provider 其他任意输出全部认定可信。签名和 durable publication 的保证仍由原路径承担。

## 5. 幂等重试与 currentness

新包装在每次经过认证的提交中构造，不从一个 RunStart digest 推测或恢复缺失的原始材料。原 `require_replay_admission` 与 journal 幂等行为保留；材料仍引用本次受信任调用中读回的完整记录。

准确的幂等范围是：相同请求的重试复用 durable publication，不重复写 journal；**provider 仍可以在重试时再次被调用**。新测试也明确观察到两次 provider 调用。不能把这一移植描述为 provider/七 owner 工作恰好执行一次，或把借用包装称为独立持久化的七 owner handoff。

重试 context 的 `now_unix_micros` 可以刷新，持久记录及其 publication identity 保持原有语义。新测试仅允许该时刻和 `IdempotentReplay` disposition 的预期变化，并要求 journal 字节不变。错误生成代次、未经签署的请求变化及 trust 撤销在 provider 前被拒绝。

`require_current_run_start` 仍检查当前 readiness、Fleet generation/fence 与当前信任下的持久认证；runner 返回之后及最终 runtime mutation 前的重复检查没有删除。启动 reconcile 仍在 canonical 组合存在时等待经过认证的 ObjectiveStart 重试，而不把 journal 记录直接降级到 compatibility 路径。此次没有新增自动恢复 owner 材料的持久协议。

## 6. 默认配置、半配置与 Production

| 情形 | 静态观察 |
|---|---|
| Development 下 policy / runner / provider 全无 | 原 gate 之后返回 `None`，保留既有 compatibility 流程；没有制造 provider。 |
| 仅 runner 或仅 provider，或组合不完整 | 进入原 `canonical_composition_required` 拒绝，不能悄悄 fallback。 |
| Production 无合格 product host | `require_intuition_host_configuration` 位于任何早退之前，仍拒绝；即使 runner/provider 都存在也不能代替 product host。 |
| 已有完整、合法组合 | 新增材料绑定检查后进入原 runner；其余 owner、authority 与 policy 检查不变。 |

新测试在两个半配置场景和 Production 缺 host 场景中都要求 provider 未收到调用、run 未被准入。全部默认配置字段及 CLI 入口不在此次改动范围内。

## 7. 公共 trait 与跨 crate 静态检查

分别检查了基线所有已跟踪 `*.rs` 文件（`git grep`）和当前工作树 Rust 文件（`rg`）：

- 基线中 `AgentdIntelligenceInvocationProviderV1` 仅出现在 Agentd 的 trait 定义、lib re-export、config/state 的 trait-object 字段与 setter/getter；没有 `impl`，也没有其他 crate 的符号引用。
- `start_canonical_intelligence` 的唯一生产调用点是 `ObjectiveRuntimeHost::submit`，已传入新材料。
- Provider 的生产 `build` 调用在 state 边界，已增加第三个显式参数。
- 当前工作树的实现只有新测试中的 `ObservingProvider` 与 `SubstitutingProvider` 两种，三项 async 测试共享它们；没有发现未迁移的仓库内实现或跨 crate 调用。
- 新类型在 objective runtime 和 crate root 正确 re-export。签名保留对象安全的借用参数形式，不需要调用者伪造材料。Cargo 已依赖所用 objective/intelligence/learning-ledger crate，没有引入新 crate 依赖。
- 新 Rust 源文件通过模块声明接入；已读 Agentd Bazel 文件中的显式 qualification target 使用 `src/**/*.rs`。本次未运行 Bazel，不能据此报告所有构建变体已通过。

对仓库外宿主的兼容要求应在变更说明中写明：实现 `build` 时接收 `&AgentdCanonicalObjectiveMaterialV1<'_>`，从中读取/clone 三份准确 objective 材料，再按原合同构造其余 owner 输入。保留 `V1` 名称不表示旧两参实现无需修改。既有 wire 请求类型和序列化协议不因这个 Rust trait 参数而自动升级。

## 8. 三项新测试的证明范围

| 测试 | 静态确认的断言 | 不应扩大解释为 |
|---|---|---|
| `canonical_objective_handoff_uses_real_publication_and_exact_retry_stays_unready` | 真实签署控制路径/WAL 的材料对应；相同请求重试 journal 不变；未签替换、错误生成代次及撤销被拒绝；provider 主动返回 NOT_READY，run 仍不存在。 | 七 owner 已准备成功、默认 provider 已安装或生产请求闭环成功。 |
| `canonical_objective_handoff_keeps_half_configuration_and_production_closed` | Runner-only、provider-only、Production 缺 host 均在 provider 前拒绝。 | 新增了完整 Production 配置。 |
| `canonical_objective_handoff_rejects_provider_returned_substitution_before_runner` | 分别改变 envelope locale、profile revision、context 时刻，命中替换拒绝；没有创建 authority 文件或 run。 | 验证了任意其他 owner 输入、所有并发故障或模型执行正确性。 |

未准备好的 fixture 帮助函数仅在 `cfg(test)` 下导出；测试没有用它制造一个已准备/已准入的产品结果。此次静态审阅确认的是上述有限回归设计与生产边界一致，不是这些测试在本次审阅中的执行记录。

## 9. 对项目 blocker 的准确影响

本次关闭的是 **ObjectiveStart 已有 canonical provider 入口缺少完整 host-admitted objective 材料的交接缺口**，并在该入口新增防止返回材料被替换的校验。默认 provider 安装、其余 owner 的真实资源装配、真实任务评价、下一任务消费、持续学习及 HCSN 内核持久化均不由这九个文件自动完成。

可以在保留上述兼容说明与证据范围的前提下继续原验证/提交流程。本审阅不要求重复已经执行的测试。
