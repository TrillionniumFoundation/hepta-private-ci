# 候选产出后由新进程恢复：现有合同与未验证窗口

这是只读源码分析，没有故障注入、进程中断、新 patch/restore、HIA 调用、模型推理或 CI 重跑。已成功的 v2 结果与源文件保持原样。本报告不补授跨进程恢复或崩溃恢复资格。

## 可行性与当前边界

**原生 artifact restore 按持久工件 ID 和 manifest 工作，不依赖旧 stdio 进程的内存。** 因此，在同一已有 state、合格的 Linux binary/config 和真实候选 ID 均可重新鉴定的条件下，新 stdio 进程从源码合同上具备恢复能力。实际 v2 则在同一个原生进程内完成 patch 与 restore；它没有执行这个跨进程场景。

旧 binary 对应 `2d6af0fc259986e2a048c1fc783b800fe987805f`，完整 binary SHA 为 `ac9ff7670a861deb3fe1f88c41df8f3bb0f391c43441c83477f618c8ea350664`。本次检查的 `weight_artifact.rs` / `weight_tensor.rs` 与该旧版本原件字节相同，其既有来源绑定保留在 `native_linux_checkpoint_artifact_chain/source_binding.json`。另读的 `weight_guard_journal.rs` 与 `runtime/effect_owner_fence.rs` 固定为 `0d1ca654…`，只用来分析现有正式源码的合同，不能推导旧完整 binary 已执行这些新版路径。

### 现有 v2 harness 不是可恢复程序

`replay_engine.py::run` 使用 `OUTPUT.mkdir(exist_ok=False)`；`Journal`、RPC 原回执及结果写入全部使用独占创建。重新运行同一 harness 会在既有 output 目录处拒绝，而不是从阶段日志继续。它没有恢复入口，也没有读取旧 `pending_mutation` 或 HIA 累计状态的逻辑。不得删除/重命名旧结果来让同一协议“重新执行”，更不得改写已冻结的 v2 科学结果。

`native_transport.py::Stdio.pending_mutation` 是进程内变量。每种 mutation 每次对象只允许调用一次；这一点限制本次流程，却不是跨进程的 exactly-once 记录。新建一个 Stdio 对象会得到新的计数与空 pending 状态。未来恢复合同必须从持久 intent 与实际工件重新决定下一步，而不是依赖新对象的默认值。

## 1. 原生工件层已经有的性质

`src/mcp/weight_artifact.rs::restore_with_state` 重新读取指定 patch 的私有 manifest，验证其 kind，再把记录的 replacement/expected 字节互换，并从候选工件读取实际数据。最终目标完整 SHA 必须等于 manifest 中的原父源 SHA。恢复源是候选工件，不要求旧 Python 或旧 MCP 进程保留模型、tensor 或 patch 内存。

`read_manifest_metadata` 验证 manifest schema、artifact ID、source/target SHA 及 `id_for(manifest)`；`read_manifest` 又重读完整 model 字节、检查全 SHA 和 descriptor 元数据。`apply_with_roots` 对 store 使用跨进程 `flock`，对工件和 manifest 同步后，以 Linux `renameat2(RENAME_NOREPLACE)` 发布，并同步父 store。已有相同 request 会经源/patch/目标重新核验后复用。

这些性质允许提出新的受限恢复协议，但不等于本报告运行过它。必须分别区别：

- **同进程恢复**：已由 v2 实际完成。
- **旧进程正常 EOF 后，新进程按 ID 恢复**：源码支持此用法，本次未执行；即使后续成功也只是受控进程交接。
- **协调器被杀、RPC 回应丢失、主机断电或文件系统恢复**：涉及不同中断窗口与持久化条件，不能从前两项继承资格。

`id_for` 的身份包含 manifest 的 `source_path` 等字段。把同一 child 字节放进另一个目录，再发一次“相同值”的 patch，不保证得到同一个工件身份。恢复应使用原实际 ID、原 state 和原 request 绑定，不能通过另建任务目录重新产生一个看似相同的候选来替代原候选恢复。

源证据：[old-version artifact implementation](https://github.com/TrillionniumFoundation/hepta-runtime/blob/2d6af0fc259986e2a048c1fc783b800fe987805f/src/mcp/weight_artifact.rs)。

## 2. 应明确区分的中断窗口

| 窗口 | 磁盘上可能已经存在的事实 | 新进程不能作的推断 | 恢复合同需要的判据 |
|---|---|---|---|
| dispatch 记录之后、完整 RPC 送出之前 | 私有 exact request；`patch_dispatched` 事件 | 事件名不证明服务端收到或提交候选 | 保留 unknown；先观察原 owner，按原精确 request 对账 |
| 原生 rename/同步之后、RPC 回复保存之前 | 原生 store 内已提交候选；外层可能仅有 dispatch | 没有回复不等于没有工件；不能另起不同请求“补做” | 保留请求与 owner；使用已支持的同请求 reconciliation 恢复真实 ID，而非猜 ID |
| RPC 已保存、candidate 验证之前 | 一份 RPC envelope，可能成功也可能错误 | `id` 匹配或收到回应不代表效果已确定、工件已认证 | 验证 tool receipt、manifest、实际字节、源与候选承诺，再升级状态 |
| candidate 已认证、质量决定尚未完成 | 真实候选 ID 与 SHA；可能只有部分 HIA 事件 | 不得把缺失决定解释为接受，也不能声称已有 status 0 | 预先定义“中断即拒绝恢复”或“重新执行固定历史数值核”之一，明确不同来源与计数 |
| 已有质量拒绝、restore 回应未保存 | 已确认拒绝，恢复工件可能已发布 | 不能直接认定恢复失败或重复发不同 artifact ID | 使用原候选 ID 对原恢复效果对账，重新鉴定恢复完整 SHA |
| restore 完成、最终 RESULT 尚未提交 | 恢复工件可能真实存在，旧 RESULT 可能缺失 | 不能用“没有最终 JSON”否定工件，也不能仅凭事件文本宣称字节正确 | 重新读取原生工件及 manifest，保存独立恢复完成记录；原残缺记录保留 |

这里的“同请求 reconciliation”是现有原生 API 明确的语义，而不是自动执行许可。本轮没有发出此调用。新的协议应把它与重新科学评估、重新 patch、重新拟合分别计数。

## 3. 源码中具体需要保留的风险

### 回应接收与效果确定不是同一件事

`native_transport.py::rpc` 在收到相同 JSON-RPC id 后先保存 envelope，然后清空 `pending_mutation`，最后由 `tool_value` 检查错误与 receipt。若服务端在效果可能已发生后返回错误，外层 `FAIL_OR_BLOCKED` 不证明零效果。原生 artifact 路径中，rename、store 同步、随后 readback 是不同阶段；其一失败可能仍留下已发布对象。

这不推翻实际 v2 的成功：v2 得到了完整成功 receipt，并核验了所有工件。它说明未来恢复器需要分别记录“请求送出”“收到回应”“效果经鉴定”，不能只用 pending 变量决定可否重复动作。v1 的 parser 前置拒绝有自己明确的源码与错误证据，不可将该特定无候选情形推广到所有 native error。

### 外层事件文件不是原生事务日志的替代品

`replay_support.py::save` 与 `Journal.event` 对文件内容调用 `fsync`；源中没有对新建 OUTPUT 目录及其新目录项显式同步。它适合保留这次有限进程执行证据，但不足以从源码直接宣布断电后所有名字与最后一条事件都持久存在。append 中断也可能留下不完整尾行。任何未来 reader 必须有严格边界和尾部处理，不能把损坏 JSON 视为完成或忽略不一致历史。

原生 store 的发布则独立执行文件、stage 目录、rename 后父 store 的同步。两种持久性不能混为一谈，也不能将 native 工件已提交自动提升为外层质量决定已提交。

### 所有权与残留进程

v2 的 `same_config_processes` 是两次 `/proc` 观察，不是占有整个生命周期的跨进程独占锁。`start_new_session=True` 与正常清理只涉及自己创建的进程组；如果协调器突然消失，不能假设所有子进程已经退出。新进程必须先确认原 owner 的真实终态/所属进程组，不能按某个可复用 PID 或配置字符串杀掉未知进程。

原生 artifact `flock` 串行化单次 store 操作，不能同时承担“整个质量事务唯一 owner”的职责。`0d1` 的 `effect_owner_fence.rs` 又是可选的 owner 转换准入：未配置时保持 legacy；已配置时通过共享锁阻止 owner 转换，并不代表每个同 owner 请求串行化。当前只读审计没有查询部署环境、启用 fence 或变更 owner；不能以源码存在就宣称其配置与恢复资格已闭合。

### 部分 stage、限额与环境

进程硬中断可能留下 `.pending-*` stage。`find_reusable` 跳过这些名字，quota 仍计入目录/字节；源中没有为该恢复任务自动清理旧 stage 的后台协议。长期残留可能导致明确的配额拒绝。不能为通过恢复测试删除未知来源工件或更改配额。

新进程还需要重新鉴定原 binary/config、原 state/workspace、输入文件、私有 mode/owner，以及 parser 的硬限额兼容。v2 的 FSIZE soft 16 MiB / hard 64 MiB 修正保留了 parser 自身 64 MiB 硬限额。后续恢复不得提高不兼容的外部 hard limit，也不得继承“上一次资源条件通过”的结论。

## 4. 最小恢复合同应该是什么

建议新增独立的**恢复入口及协议**，保留 v2 原包不变。它只接受预先冻结的 intent/source identity 和已鉴定的原候选 ID；所有新状态通过独立、有界、版本化的私有记录表达，并绑定原记录的 SHA。新进程不从 caller 提供的 HIA correct count 或 event 文本直接生成通过。

对于已确定 candidate 但未确定质量的中断，应在协议中提前选择恢复语义：

1. **保守中断拒绝**：无接受可能，直接按真实候选 ID 生成恢复工件；回执写“中断后拒绝恢复”，不伪称 HIA 已返回拒绝。
2. **历史质量重放继续**：重新验证已知三行 fixture 和固定 ELF，重新从初始状态调用核，再按实际 status 选择恢复；新增 ABI 调用必须计数，仍是已知结果的集成重放，不是新科学收益。

两者都不能自动部署接受结果，也不把两项混称同一质量协议。若 intent、原 owner、工件、质量来源或恢复状态不完整，返回明确 unverified，并保留原证据。

正式线性 guard 已有一种可参考的保守语义：`weight_guard_journal.rs::evaluate` 看到既有 intent 却无 completion 时进入 `interrupted_recovery`，重新执行完整 guard 后强制拒绝，并按真实候选 ID `force_restore`；旧完成记录也必须重新认证，不能缓存通过。它没有被 v2 外部 harness 调用，且不能用于把 A3 线性代理冒充完整 PRICE。新 PRICE 恢复器需要自己的类型、来源与语义版本，具体接入差距见相邻 `native_price_gate_integration_gap` 包。

本次到此为源码合同分析。跨新进程执行、RPC 丢失、不同中断点以及断电持久性均没有新增实验回执；不能在报告中写成已经恢复成功。
