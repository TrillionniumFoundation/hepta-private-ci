# R12：Cell 选择到有限文件读取的宿主绑定

## 具体闭合的接口

`ReadActionProfileV1` 是一个 Unix 文件读取适配器：宿主交入自己已批准并打开的普通文件、资源标识、有限字节范围和已批准的 Cell definition digest。它从实际 `CellStateOwnerV1` 读取已经提交的完整决策，生成不可修改的 `ReadActionProposalV1`。真正的读取分支由这条决策的 selected candidate 决定，调用方不能再传入“实际执行哪一个动作”的回调。

| Cell candidate ID | 宿主实际执行 |
| --- | --- |
| `read-first-line` | 从批准范围的起点逐字节读取，到首个换行或范围结束 |
| `read-all-lines` | 从批准范围起点读到范围结束 |
| `abstain` | 返回空观测，不调用文件 `read_at` |

范围最长为 64 KiB，使用绝对偏移 `read_at`，保持同一个打开文件描述的共享游标不变。首行路径没有缓冲预读，不能为了取得首行而提前读取范围内的后续行。空范围与弃权会产生零字节完成回执，这不表示发生过字节读取。有限字节数不构成底层文件系统调用的墙钟时间上界。

生产文件 `read_action.rs` 负责绑定及执行；`read_action_protocol.rs` 负责不透明 proposal、receipt 和结果类型。公开集成测试从导出的 API 调用这条路径。正常 Agentd/Codex 启动路径尚未自动选择或启用这个 profile；它需要既有宿主明确配置资源和最终使用授权。它的回执是本地文件动作事实，不能作为 Codex 模型 terminal output 提交。

## 保持原有的唯一写者和最终使用授权

Cell 的决策必须保持 `AuthorityPosture::DENY_ALL`。profile 只接受恰好三个约定候选组成的完整策略、合法概率总量、未被屏蔽的选中项；迟到的非弃权决策被拒绝。Cell 状态和决策仍由原 `CellStateOwnerV1` 保存。

执行始终调用传入的同一个 `DurableOperationStore`：

1. 精确读取 Cell 当前 snapshot 和原提交 receipt。
2. 核对原 durable claim、proposal intent 和 executor generation。
3. 调用现有 `authorize_dispatch`，保留签名、scope、nonce、撤销、租约和 fence 检查。
4. 由该 store 的 `execute_authorized` 进入固定宿主闭包，在文件动作之前再次核对 Cell 和文件身份/范围。
5. 读取实际字节，并调用原操作 owner 的 dispatch/ack 写回。

适配器不创建 grant、不保存签名私钥、不改变控制面的资源准入，也不让 Cell 给自己授权。测试凭据只存在于 qualification fixture。`hepta-operations` 本来已经是 Agentd 的测试依赖；本次将同一个 workspace 依赖移动到正常依赖，复用已存在的操作账本实现。

## 身份、代际与文件变化

profile 的语义 digest 包含宿主资源 ID、Cell definition digest、文件 device/inode 和批准范围起止；proposal 还绑定原 Cell 操作摘要、语义请求、scope、source frontier、writer epoch、revision、checkpoint 和实际选中的 candidate ID。宿主资源 ID 应标识获准的逻辑资源，不能把 inode 号码当作跨主机、跨重启或历史内容的证明。私有实例标识另外阻止在进程内把一份 proposal 移交给另一个 profile/文件句柄。

**操作执行者 generation 只用于 fencing，不进入语义 digest。** 这与 `DurableOperationIntentV1` 的现有契约一致：同一个 Cell 决策、同一个文件资源和范围，在执行者代际变化后仍对应同一个逻辑 operation，未知结果才可按原身份查询。Cell 的 `writer_epoch` 是另一概念：原 owner 在 source reset 时更换它并清空 checkpoint；旧决策不能据此取得一个新的动作身份继续执行。

打开的文件描述符固定了对象而没有冻结内容：

- 路径被替换后继续读取原描述符所指的文件；另一 inode/profile 不能替代原 proposal。
- 同一 inode 的内容在选择之后发生变化，回执反映实际读取到的新字节。选择之前的内容未因此得到证明。
- 范围以外的增长不扩大读取权限。读取前已经缩短到不足批准范围则拒绝派发；读取开始后的 EOF 或 I/O 错误是已经进入动作的失败事实，保留实际读得的部分字节。
- 多次 `read_at` 可能跨越并发写入，结果不保证来自同一时刻的文件内容快照。

`ReadActionSourceStateV1::{Current, Changed, Unavailable}` 只描述读取后的 Cell snapshot/receipt 核对结果。`Current` 不证明文件内容稳定；`Changed` 或 `Unavailable` 不能把已经发生的读取改写成“未执行”。

## 取消、未知写回与重放

适配器只有在 `read_selected` 之前才返回 `DispatchEffect::NotDispatched`。进入固定文件动作以后，即使读取失败、Cell 在读后变化，也用新事实回执结算，不返回未执行。

若实际动作已完成，而操作账本的 dispatch/ack 写回返回错误，调用者得到 `ObservedUnsettled { receipt, reason }`，其中包含原 intent、实际字节和事实摘要。该值只覆盖方法正常返回的写回错误路径；整个 future 被取消或进程退出时，这些内存字节可能丢失。现有 operation owner 仍保留原逻辑身份和 Dispatching/Dispatched/Indeterminate 状态，但不保证保存明文输出。这里没有新增一份输出 journal，也没有宣称解决全部跨进程事实恢复。

恢复使用原 `scope_id + operation_id`。同身份再次 `prepare_intent` 是 `AlreadyPresent`；`claim_next` 仅从 queued/prepared 取得可执行 claim。原未知项不能因为换成更高 generation 而成为另一个待执行项，过期回收也不会把不确定的已派发动作变回 queued。调用者只能查询/协调原 owner；profile 本身没有重试文件动作的循环。

若在最终授权进入之后、实际字节读取之前被 Cell/文件绑定检查拒绝，现有 store 可记录 NotDispatched 并回到准备状态；被使用的授权 nonce 并不会重新变得可用。任何下一次真实派发仍需要原权限体系重新准入。

## 实际 qualification 范围

`tests/read_action_profile.rs` 使用真实 `prepare_cell_step → infer_cell → decide_cell → commit_cell_step`、真实 `CellPartitionOwnerV1`、真实普通文件、SQLite 操作账本和 `FinalUseAuthority`。特征 backend 是有界、补零到合法五维的 fixture；保持现有 sparse kernel 的至少五维、最多 20% 活动比例等约束，没有修改模型门槛。此处不是 HIA 模型效能实验。

测试的三个实际输出是 `header\n`、`header\nanswer=42\n` 和空字节。Generator 在读取前把原选中项和 proposal 摘要提交到学习账本；独立角色/密钥的 fixture Observer 在读取后只依据真实返回字节和完成状态打分，并签名追加 Outcome。结果预期为 0、1、0。这证明了这一有限读取任务的动作—输出—观察绑定，不能证明真人独立评分、部署收益、策略学习改善或 RSI。

| 回归 | 实际检查 |
| --- | --- |
| 三候选执行与 Observer | 宿主从真实 Cell selection 选分支；范围、游标、dispatch 摘要、实际字节评分、独立角色签名 |
| 文件身份与新事实 | 同 inode 写入、路径替换、不同 inode 和不同范围、实际新输出 |
| 代际身份 | executor generation 7/8 的逻辑身份及 final-use binding 完全相同，`owner_generation` 字段不同 |
| 撤销与源 reset | 真撤销表更新及 canonical Cell reset 拒绝派发，操作账本保持未执行 |
| 读取失败边界 | 读取前截断拒绝；打开只写描述符导致真实读取失败，仍结算为派发事实 |
| 入读前/读后变化 | owner contract fixture 分别改变第二次和第三次 snapshot，区分拒绝与已读事实 |
| 写回丢失 | 读后关闭真实 SQL pool，保留 Observation；重开按原身份查到 Dispatching；两代均无新 claim |

其中 snapshot 漂移使用 owner contract fixture 模拟远端状态变化，不宣称注入了生产 daemon 的并发调度故障。写回失败覆盖真实数据库关闭，不等价于所有进程崩溃点的全矩阵测试。

复验命令（使用仓库指定 Rust 工具链）：

```sh
cd codex-rs
just test -p codex-hepta-agentd --test read_action_profile
```

### 实际运行与修复记录

公开集成最终一轮：**7 项通过、0 跳过**，nextest run ID 为
`365b536b-3fbf-47f1-88fb-e99a648d7013`。构建用时 53.44 s，测试用时 0.706 s。
日志：`r12-read-action-tests-valid-sparse.log`。

本次已完成的 13 份原始构建、失败、通过和格式检查日志保存在
[运行证据索引](../../research/cell-r12/runtime/stage3/index.json)。压缩文件保留原字节，索引同时记录原始与压缩后的 SHA-256。

此前保留的失败记录包括：生产依赖原为 dev-only 导致 import 失败；内部同名轻量 intent 与公开 `DurableOperationIntentV1` 名称不一致；测试使用了不存在的 `CellDefinitionV1::digest`，改为原公开 `semantic_digest`。这些是编译失败，不能算运行通过。首轮真正启动的 7 项全部在公共 fixture 的三维 sparse 配置处失败；改用五维、一个活动单元并补零后通过，原 sparse 校验与模型门槛均未更改。

只读同行复核发现并修正了 operation generation 不应改变逻辑身份的问题，并要求未知测试额外检查同身份 `AlreadyPresent` 与两代均无新 claim。上述最终一轮包括这些检查。复核者没有另行运行测试。

### Lint、格式与 Bazel 门禁

`just fix -p codex-hepta-agentd` 成功（1 min 30 s），`just fmt` 成功，`git diff --check` 干净。新路径的一处 checkpoint getter 闭包自动改成方法引用；自动触及无关 `compaction_checkpoint_host.rs` 的两处改写已精确撤回。保留现有其他模块的 lint warnings；没有为了消除它们扩大此次重构。遵守仓库约定，fix/fmt 后没有再运行测试。

Bazel 的依赖和文件接线已静态核对：Agentd `BUILD.bazel` 调用 `codex_rust_crate`；普通库用 `all_crate_deps()`，`MODULE.bazel` 的 `crate.from_cargo` 用工作区 Cargo manifest 生成普通/测试依赖分类。因而此次移动现有依赖应从 Cargo metadata 反映到普通库，不再重复加手写 `deps_extra`。`src/**/*.rs` 包含新实现；`tests/*.rs` 自动生成 `hepta-agentd-read_action_profile-test`；`tests/**` 为该测试提供两个新 support 文件，原有 `integration_compile_data_extra` 已覆盖复用的 `native_terminal_owners_test_support.rs`。

**Bazel 资格尚未完成。** 已安装仓库固定的 Bazel 9.0.0 并核对官方 SHA256，实际执行 `just bazel-lock-update`。恢复原有 `bazel/` 稀疏检出内容后，Java TLS 因运行环境的代理 CA 不在其 truststore 中失败；随后使用运行环境已有 CA 的临时 Java truststore 和正式 `--host_jvm_args` 启动参数，保留证书校验，成功越过 TLS 下载。之后依次暴露稀疏检出缺少 `patches/BUILD.bazel`、V8/LLVM 补丁和 `tools/argument-comment-lint` 的问题；补丁目录恢复后，最新失败为 `//tools/argument-comment-lint:Cargo.lock` 所在 BUILD package 未检出，仍在模块解析阶段。当前 `MODULE.bazel.lock` 与 `Cargo.lock` 均未改写，不能把本次 Cargo 集成通过等同于 Bazel 通过。

完整检出后仍需执行 `just bazel-lock-update`，确认是否产生应提交的 lock 差异，并验证公开目标 `//codex-rs/hepta-agentd:hepta-agentd-read_action_profile-test`。本次 gate 日志分别保留为 `r12-read-action-bazel-restored.log`、`r12-read-action-bazel-jvm-trust.log` 与 `r12-read-action-bazel-patches.log`。
