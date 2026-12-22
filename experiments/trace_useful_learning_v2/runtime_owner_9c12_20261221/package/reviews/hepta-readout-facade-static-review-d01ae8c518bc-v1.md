# §9C.2：真实 g2 readout 接口独立静审

## 结论和分工

本分工完整读取实际 `shared_ridge_readout.rs` 与 `shared_ridge_readout_types.rs`，核对新接口如何消费真实模型、传递原 owner、处理取消和区分历史与当前资格。在下列精确字节中，未发现 readout 接口层的阻断问题。`complete` 确实调用真实 artifact owner 加载的 `CellHeadV1::evaluate`，不是仅记录模型摘要。

这不是完整持久 owner 通过：文件身份、journal/witness 恢复与状态机由 joint_review 并行审核。本分工没有启动 Rust 编译、功能测试或模型实验。未开放 g3 fit／publish／adopt 是既定分阶段范围，不能由此片推断完整 g3 采用、canonical CNS 或全 Cell runtime 已完成。

## 原件身份

冻结候选为 main `/private/tmp/hepta-ridge-runtime-owner-d01ae8c518bc/candidate-9c2-core-v1/`；六文件 manifest 的原字副本在本目录，1,302 字节，SHA256 `dabc15e42e9ec18fb7932793ba0d7fef23c522701bf9987f7ed42ea2d6125ac0`。

第一次冻结路径读取 timeout，未得到源码。随后从同任务 live source 成功读取两份实际文件，其长度和 SHA256 与冻结清单逐项相等；本目录 `source/` 保存原字并再次核对。没有把读取 timeout 记作功能失败或通过。

| 文件 | 字节 | SHA256 |
|---|---:|---|
| `shared_ridge_readout.rs` | 10,699 | `5f2164dc64bdab602d5b25b9b371c61ff1a92fb3fa7ac0bdda701033003d6864` |
| `shared_ridge_readout_types.rs` | 3,538 | `c971617ee4e82d586614076dffd71021d5c0a43eefb9b564258834eeab1fd2a1` |

原 host、parent、scope 依赖沿相邻 `core-v2/` 已读第二版；固定协议在根目录 `PROTOCOL_9C1_9C2_V1.original.md`。没有修改原 authorization verifier 或数值 solver。

## 实际模型与输入执行

`open_ridge_readout_slot_v1`（第 32 行起）按值接收真实 `CurrentPublishedRidgeParent`，先取走 loaded consumer，要求 parent 与 host 的 Memory Arc 相同，并调用原 `check_ridge_parent_current`。模型 binding 来自该真实 parent：Cell、g2 artifact／manifest／payload／head、精确 parent／g1 objective、schema 宽度、运行 g2 source frontier。

已审 C1 的 `parent_binding` 要求真实 head 为 g2、anchor/genesis 为 g1，绑定原 consumer/workspace、Ledger/trust/principal、profile、λ 和 ordered schema。此接口不是任意 generation 的通用安装。

`begin`（第 105 行起）检查 expected version 和 pending，取走 parent/loaded 后读取当前 owners，使用 profile 验证 features，再追加持久 Begin。这里没有 head forward。

`complete`（第 126 行起）要求 ticket 的 binding、epoch、pending anchor、operation ID、request digest 匹配。它先检查实际 owners，经 `loaded.with_head` 取得实际 head，执行 `profile.features_for_head` 和 `head.evaluate`，再检查真实来源与 artifact owner，成功才追加 Complete 和返回输出。执行的不是仅供 binding 的 parent.head 克隆。来源后检查失败会丢弃新输出，保留 pending 历史供恢复处理。

输出是 native CellHeadOutputV1，不授予工具效果、CellCircuit effects、完整 bundle 或 population runtime 切换权限。

## 取消、错误与已提交历史

begin、complete、readback、advance_epoch 的实际异步使用路径均在首次 await 前 take parent 和 loaded，完整成功后才恢复；已进入这些路径的 Future 被取消会关闭 consumer。complete 的错误 ticket 也在 take 之后拒绝。

begin/advance_epoch 在 take 前对 pending 或 stale expected 做同步准入拒绝。这些拒绝不等于已经开始异步使用，不应虚构它们已消费 parent。open 按值拥有新 parent，错误或取消丢弃它。若 bootstrap/epoch 已提交而后检查失败，open 返回 CommittedUnavailable 和既有 receipt；不会把已提交历史改称未提交。

从未 poll 的 async Future 尚未执行函数体；进程崩溃也不执行 Rust Drop。跨进程恢复资格需由实际 journal/witness 与测试承担。

## 回读与 epoch

History::recover 只返回历史 binding、epoch、receipts，不给出输出或 loaded consumer。来源撤回后的历史可读不构成当前使用许可。

readback（第 150 行起）前后重新读取实际 owners，要求 operation 下 request ID 和全部 features 相等，只返回已 completion 的原输出；不调用 head.evaluate。保存输出的结构有效性须由 journal/state 解码重放保证。

version 是观察量；binding/epoch/anchor 字段不公开构造。advance_epoch 是同模型 writer fence，pending 时拒绝，不是 g3 参数采用。重开处理 residual pending、推进 epoch、保留完整 completion 的代码路径，不等于已经执行 A/B 子进程资格。

## Memory、时间与容量

进程内用 Arc::ptr_eq 约束实际 Memory 组合。持久 memory_owner_domain 是原生 owner_agent_id 与 CognitiveStore::path() 的 namespace 摘要，不提供 Memory 文件 inode/descriptor 身份，也不独立证明同路径数据库未回滚。重开仍须重新读取当前 grants，沿原 CognitiveStore 打开／恢复假设。

文字需要一处校准：源文件开头称 Memory/Artifact/Ledger 都使用 caller fixed-time now；实际 Ledger/artifact 接收此 now，Memory shared-experience 读取使用 Memory 内部墙钟。代码没有统一三者时钟；应保留直接 owner 前后观测范围，不宣称跨存储原子时刻或原子撤回。

运行 g2 frontier 来自实际 parent.row_sources；C1 的 dual-authorized training closure frontier 仍是独立字段，没有在本接口中合并。

host 提供 journal/witness 的原生 File handles 和有限容量，不从 sidecar 解码任意路径。begin 在准入前 reserve 三条记录，覆盖 Begin、完成或 abort、后续恢复 epoch；bootstrap/重开也 reserve，epoch checked_add。有限容量可以拒绝后续工作，不是无限持久运行。

## 并行审阅接口

已向 joint_review 明确交叉核对两点：storage pair 如何进入实际 checkpoint/CAS，以及 recovered Complete 输出的维度和数值边界。对方反馈：binding_digest 本身只为模型 binding，但 header 包含 PairLease digest/容量/binding，所有 frame anchor 又绑定 header_digest，因此完整 Version/complete pending anchor 才形成文件对约束；不能把单独 binding 字段称完整 storage identity。输出范围与 native head 的一致性仍由其继续核查。本分工不把这段转述算作自己再次全文审过三个持久模块。

最终应合并两份独立报告、实际测试和最终源身份后给出完整 owner 结论。
