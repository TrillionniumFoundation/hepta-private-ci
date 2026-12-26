# Native observation → Memory / Replay：实际结果

## 已实现和验证的行为

本切片在 `codex-hepta-infer-worker-host` 内复用原私有 `NativeObservedTurnV1`，增加宿主显式调用的 `save_for_replay`。它先把实际捕获的完整 request、terminal、output 三份 bytes 与完整 intent/AppServer binding 编成一个不超过 65,536 bytes 的 canonical 文档；超限拒绝，不截断，也不会先 append Source 或 Memory。

编码通过后，调用原 SQLite Source 和 Memory 保存入口，绑定实际 Memory ID、revision 与原 citation。Owner 冷读只返回 `NativeStoredTurnV1`。Consumer 另外获得原 owner 显式签发的精确 Replay grant 后，`admit_replay` 及每次读取都重新进入原 current grant/Memory 校验。不从 JSON 重建 live observation，也不把 public hash 的自洽重算当成新的物理执行证明。

默认运行路径不会自动保存、分享、签名或授权。宿主仍须选择实际 current store，处理请求中 additional context 等上游来源的权限。两次原有持久化操作没有被包装成新的跨 Source/Memory 原子事务：若 Source append 后 Memory 失败，可能留下未分享的 Source，但不会产生 Replay grant。

## 精确输入身份

| 对象 | 身份 |
| --- | --- |
| 真实基线提交 | `61361a05ab7e5f57e301d2472ac258a83ff66c62` |
| 完整共同基线树 | `56200b8084bbf7c3db77c147102a39553fc69ccb` |
| Desktop 执行 checkout 的 synthetic HEAD | `80f312f6a7861fb322c48a112d1450eaa3b7c8f0`，树与真实基线相等；不是 61361 的提交身份 |
| 通过测试及最终 fix/fmt 的完整源码树 | `2e77f19bed3e5a4b8c5c7d23d6ac62c1dd7e8881` |
| 完整 source identity 条目数 | 11,782 |
| 完整输入摘要，测试前后与 final 后一致 | `57f62b04633175ff198b772ad3dbf37eb1a2c6fb49f9e2795ba88c25dc01b2e7` |
| 冻结 formatted 8 源清单 SHA-256 | `09b744b5176e68b0ee69ab8df293c17788c9e18f711e04288f5f529aadd0d9c6` |

本次源差异只有 8 个文件：Cargo.toml/Cargo.lock 两项、原 native app-server 注册与两处测试接线，以及新的 Memory 桥、文档编码和测试三个 sibling 模块。逐文件 Git blob、长度和 SHA-256 见 `QUALIFIED_SOURCE_AND_TESTS.json`。事后说明、归档与分片是发布附加材料，没有被计入当时的 11,782 项输入。

## 实际命令结果

| 原命令范围 | 结果与命令墙钟 | 原作业 |
| --- | --- | --- |
| 单次 `just bazel-lock-update` | exit 0；33.071 秒 | `1a243ce4ab9-e37d-ca11` |
| initial `just fmt`，未编译 | exit 0；0.835 秒 | `1a243df5364-e37d-cb74` |
| 精确五个用例，原 `just test` | 5 passed；0 selected failed/skipped/retried；418.139 秒 | `1a243f9d363-e37d-ccb6` |
| 最终 `just fix -p codex-hepta-infer-worker-host --offline --locked --allow-staged` | exit 0；186.994 秒 | `1a244028cdb-e37d-cd3a` |
| 最终 `just fmt --base HEAD` | exit 0；0.399 秒 | 同一 final 作业 |

测试使用 `--lib --offline --locked --retries 0 --test-threads 1` 与五个完整名称的精确表达式。另有 **116 个范围外用例被过滤**；这里没有宣称整个 worker package 或 workspace 通过。原 JUnit 的 suite elapsed 是 8.381 秒，五条具体 testcase 的时间见下表。命令墙钟包含编译；这些数字不能当作模型训练速度或 BP 对比。

| 实际 testcase（前缀为 `native_app_server::tests::`） | 时间 | 实际区分的行为 |
| --- | --- | --- |
| `memory_tests::native_memory_preserves_full_input_terminal_output_and_cold_replay` | 0.734 秒 | 三份原 payload 逐字保留、精确 Memory/citation、真实 SQLite 冷读、显式 Replay |
| `memory_tests::native_replay_requires_exact_owner_consumer_scope_revision_and_current_grant` | 1.392 秒 | owner、store、consumer/workspace、purpose、参数 scope、revision、policy 撤销均需匹配 |
| `memory_tests::cold_native_memory_rejects_self_consistent_wrong_owner_source_and_withdrawn_revision` | 0.787 秒 | 重算 public hash 后仍拒绝错 owner/源原文/输入绑定；旧 revision、更正、tombstone 区分 |
| `memory_tests::native_memory_whole_document_limit_precedes_both_persistent_appends` | 0.699 秒 | 原 payload 总长未超限但 JSON 展开超限时，两个持久化入口都未发生 |
| `real_agentd_worker_accepts_fresh_context_and_rejects_final_use_tombstone` | 4.765 秒 | 原真实 Agentd/App Server 路径产出的同一个 captured 对象进入新 Memory round trip；原 FinalUse tombstone 行为保留 |

四个新增单元用例使用原 capture 模块的 authored transport fixture，经原 private publish/take 路径产生类型。第五项实际运行原 Agentd/App Server 和 source-built Codex CLI fixture；Responses 服务仍是原 mock，不是外部教师模型或真实用户轨迹。新增 helper 仅使用同一个已有 captured 对象，原 provider 单请求断言仍通过，没有为 Memory 检查增加第二次 provider 请求。

原始 JUnit SHA-256：`30723f2fc010e46401df96c23fcc0c72bd36caf835f1eb203845ec1730b50de1`。测试 receipt：`ca63fcd4080cdcacd6f1d4d63801e540aac7698454b739ec4a122039ced10be1`。最终 receipt：`472cd91195f6432c66c93d7b94e244c1569810c05cae9e181357fe45f10ed904`。实际原 durable job 均为 succeeded/exit 0，完整日志未截断。原测试 receipt 当时将 final fix/fmt 标为 pending；最终 receipt 在上述原命令完成后闭合该项，没有重写较早的记录。

最终 fix/fmt 的 `changed_source_paths` 为空，完整输入摘要、8 源内容、Git mode、完整源码树和 CLI bytes 均保持一致。按照仓库规则，最终 fix/fmt 后没有重跑测试。

## 独立 CLI 版本和依赖锁

Physical fixture 使用 `/home/qian-qi/hepta-cell-history-3f50-cold-target/debug/codex`，563,911,592 bytes，SHA-256 `b4e7070b4ac49f402fa5d11c326ed74ede2484460449da60d2f911cf5b039784`。原成功 source build 作业为 `1a243e0cbe3-e37d-cb8b`；其 receipt `c245df4ffae158556ff3672ebb5ee93412c63e22aec2cf5ee125d601dec1d850`、原 controller、终态和 10,337 项输入清单均已保留。原完整输入摘要为 `652ab2c60a85ccb949bd7a509fa5545f4de25bf3a6ddf65bcf5a932611a70529`；本次只读核查独立重算该摘要，并把实际 artifact 与原成功回执绑定。

该 CLI 来自另一个已固定的源码版本，不是本候选 61361/2e77 的完整 CLI build。原 integration API 允许独立固定的 source-built CLI：App Server 库由本候选编译，hidden exec/fs helpers 来自该 CLI。没有修改这个要求或用测试 harness 冒充 CLI。测试前后及 final 后 CLI SHA 完全相同。此前不同输入的 CLI 失败没有被本切片继承为成功资格，本次也没有额外构建 500 MB CLI。

新增直接依赖只有既已传递可达的内部 `codex-hepta-memory` 与测试用 `codex-hepta-paths`，没有新增第三方版本。实际 `just bazel-lock-update` 成功后，`MODULE.bazel.lock` 前后 SHA-256 都为 `366b2121f31377b8262528a3afb8d0168b56b4f5d23b61d8eb2af2242a7f60a1`，没有需要提交的锁差异，也没有人为制造差异。

## 资源与产物范围

Rust 测试及最终 scoped fix/fmt 采用 2 CPU、4 GiB 的实际 cgroup 上限。五项测试作业的进程内存 peak 达到配置的 4 GiB，memory.max 事件 1,321 次，OOM 与 OOM-kill 均为 0；不能把它写成“全过程低于内存上限”。Final 作业 peak 为 2,291,142,656 bytes。没有 GPU、真实用户数据采集或外部付费模型请求。共享 Cargo target 在两个作业明确终态后交接给下一阶段，不并行修改同一 target。

封存任务只读取已结束作业的保存原件，4.513 秒完成；没有 Cargo、模型或 target 操作。archive 共 1,946,712 bytes、59 个 regular-file 成员，内部清单 SHA-256 为 `454dc42e0961000ad11288f1b2bcbb7eea8312ad3d6c3ad53d8541696dc60554`。完全相同的 source before/after/final 三份清单和 CLI before/after 清单都先逐字核对，再各只保留一份原件，避免重复归档。发布分片可按 `native-evidence/PARTS.json` 重组。

## 仍未由此切片闭合

Replay 是原有精确 purpose/parameter-scope 使用权，不是任意模型训练、ModelUpdate 或重新分享的通行证。本桥没有解释训练目标、自动创建 SourceSet 行、完成 first-Decision 关系、保护后续 Cell 参数采用或完成生产 FinalUse。当前 cold API 返回 Stored 历史材料，无法制造新的物理 observation。

三份完整 payload 仍不等于所有 token/tool 增量或所有上游来源的授权链；最早决策前的输入预约与后置签名是独立协议。测试使用的原 legacy `CognitiveStore::open` 不具备独立 current-cut rollback witness。需要该保证的宿主必须继续使用既有受保护的恢复/当前 owner 流程。冷读和 current grant 检查也不能删除已经合法导出的 bytes。

用户 A→B 的隐藏留出有用性、全部费用/资源成本、模型采用与撤销传播、Chain 真实 reward/settlement 消费、以及长期形成 foundation model 的能力证据，都仍需独立的真实材料和 owner 接线。本次五个测试只对上述明确的桥接行为提供证据。
