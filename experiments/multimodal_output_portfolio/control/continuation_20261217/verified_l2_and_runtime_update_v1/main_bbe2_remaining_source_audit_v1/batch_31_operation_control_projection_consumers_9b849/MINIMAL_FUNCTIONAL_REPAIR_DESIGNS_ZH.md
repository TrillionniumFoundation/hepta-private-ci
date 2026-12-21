# B31 最小普通功能修复设计（未应用、未运行）

## 共同边界

本设计基于固定 main `9b849ab60cb26677831b3fcac409317093e9585e`。三项发现的逐文件原 blob、完整 SHA-256、引用行段见 FINDINGS.json；所有源原件只读保全。这里没有生产 postimage、补丁应用、编译、测试、SQL 或真实进程复现回执。ROOT 仍是唯一项目/H/refs 执行者。

所有设计保留原资格、owner、fence、代际、时间与 attempt 限额；已跨 dispatch 的未知结果不能被修复变成“安全重发”。控制消息和持久 receipt 不自动证明模型训练成功。未来改动必须基于实际工作分支 preimage 相同或明确逐字 delta 后应用，不把固定快照缺口自动推广至变化后的主分支。

## F31-01：exact claim 的事务内恢复

生产触点：hepta-operations/src/exact_claim.rs，复用同模块可访问的既有 recover_expired_leases_tx。不要复制另一套恢复 SQL 或变更状态表。

期望顺序：

1. 校验调用参数并打开原写事务；保持锁后读取 store clock 的现有顺序。
2. 用同一时间值执行原过期恢复函数。
3. 只查询请求的 scope/operation，并保留 Prepared、queued、eligible 条件。
4. 沿原 generation、fence、attempt、checked deadline 及 revision 更新，commit 后构造原返回类型。

恢复函数会处理既有过期状态，精确 claim 最终领取的仍仅是目标行。设计应明确恢复可能触及同 store 的其它过期项，与 claim_next 的现有语义一致；这不是允许本调用消费其它目标的 final-use token。

正常回归矩阵：

| 条件 | 预期 |
|---|---|
| 同一 store 对象，Prepared 已领租约自然到期 | claim_exact 不要求调用方另行 recover，即可领取该目标的新 fence |
| Prepared 租约尚未到期 | 返回原不可领状态，不挤占 |
| 另一 operation 同时符合条件 | 不返回或 dispatch 另一 operation |
| 已 durable dispatching/dispatched 后租约到期 | 保持 Indeterminate；无自动重新发送 |
| 旧 generation/fence 的 complete/renew | 原拒绝规则保留 |
| attempt 上限、clock 或整数失败 | 原错误与状态原子性保持 |

现有 exact_claim_tests 的“先显式 recover”回归继续保留，新增同对象路径覆盖缺口。不得通过缩短真实 timeout 或放宽 attempt 门来获得通过。完整 crate 门由 ROOT 正常 just test 决定；本文不提供已运行结论。

## F31-02：destination receipt 到来源终态的完整 typed 合同

生产触点：hepta-operations/src/durable_store.rs 的 public reconcile_destination_receipt，以及必要的私有事务 helper。public receipt/identity 类型和现有 destination store 逻辑不应换成未经验证的新版本。

期望顺序：

1. 复用 identity.validate 和已有 digest 接口，核 receipt 的自洽性与非零 outcome。
2. 在来源写事务内按完整 operation 键加载原 intent。
3. 核 destination、scope、operation、payload 与 receipt identity 相同；核 semantic_digest 属于该完整 identity。
4. 在相同事务里复用 observer generation/fence、终态冲突、幂等 history 和 tombstone 规则。
5. 任一不匹配返回现有或窄新增的 typed contract error，事务无状态变化。

如果当前 observe_terminal 自行打开事务，先提取私有 observe_terminal_tx 并保持外部 observe_terminal 行为不变；避免先在事务外读 intent，再另开事务写终态。究竟是否需要提取，应以实际工作分支代码为准，不能凭设计伪造已应用 patch。

正常回归使用两份由既有类型正确构造的普通 operation/receipt。匹配 receipt 可结算；同一 receipt 重放幂等；不同正常 destination 或 payload 对不上此 source 时保持原状态。现有目标端 observe/begin 的身份回归保留。该设计没有改访问控制、认证材料或资格，也不提供攻击/滥用流程。

已读 Automation producer 已完整构造和核身份，因此报告不能写成“当前生产错误结算已证实”。ROOT 应按 public API 一致性修复评估影响。

## F31-03：MatrixRuntime owner 与退出清理证据

生产触点：hepta-supervisor/src/matrix.rs 的 tick、spawn/adopt 后失败清理；Matrix lease 删除的恢复状态可能需要 lease.rs 和 slot/runtime 内部状态作窄扩展。不要把 agent-only ProcessLeaseRemoval 原样套在不同 identity 上。

第一阶段先解决 take 后 Err 所有权。可采用原地可变借用，或明确的 guard：正常、错误和提前返回都把尚需观察的同一 MatrixRuntime 留在 slot。若已经观察到 terminal，才把 runtime 转为具体 pending cleanup；清理错误不得把“需要观察”与“清理待完成”都丢掉。写代码时还需检查 borrow 范围，本文只给行为合同。

第二阶段处理子进程已产生的初始化失败。kill 只是请求；保持对原 process 的 owner/observer，下一轮由 ProcessDriver.poll 给 terminal 事实。不能删 lease 后忘掉可能仍存活的已知子进程，也不能仅凭 lookup 缺失把未知覆盖成成功。

第三阶段清理的见证必须绑定 agent root、Matrix process identity、generation/incarnation/binding 及确切旧 lease。只对已观察 terminal 的原 runtime 执行 unlink；unlink 成功后目录 sync 失败，保留本次 unlink 成功事实以便重试 sync。若磁盘出现不同 lease，不能把它当旧 lease 清除。保持原 restart budget、degraded 状态和 deferred AgentAction 的排程。

正常受控 driver 回归无需运行真实失控进程：

| 受控正常错误/事件 | 要保留或证明的事实 |
|---|---|
| poll/stop/kill 返回普通 Err | slot 保留同一 runtime，仍可后续观察 |
| deadline checked_add 或持久预算返回 Err | 已创建 process 不失去 owner |
| 后继 poll 给明确 exit | 才可开始原 lease 清理 |
| unlink 已成功、目录 sync 失败 | 保留具体 witness；重试只完成该清理 |
| 清理尚未结束 | 不提前 spawn replacement 或运行 deferred action |
| 正常健康/退出/重启 | 原有代际、预算和时间约束不变 |

与 F18/F26 修复只共享“owner 不因普通错误消失”的原则，不共用未经核实的 patch。下一批真实 Matrix integration、process deadline、restart budget 和 handoff 源读可补测试落点，不能预称这些测试现已覆盖本项。

## 原 gate 和交付条件

Rust 使用项目 AGENTS 要求的 just fmt 与 just test；窄 feature/test 选择需由 ROOT 在实际 workspace 查明。保留现有 timeout/retry；先完整读改动适用 AGENTS，再编写可应用 preimage/postimage。若不改 Cargo 依赖，则无理由触动 Cargo.lock 或 MODULE.bazel.lock；若确需依赖变化，按原 bazel-lock 规则另审。

本设计的测试均为未来普通功能回归，不是本批测试结果。只有 ROOT 取得实际原 gate 的正常终态、完整输出和 postimage 后，才能将修复标为验证或已部署。
