# Native 来源有效窗口：真实等待与 CURRENT 后检查

日期：2026-12-30。状态：源码已固定发布，静态复核与隔离格式观察已完成；下列新增 Rust 回归尚待统一原生队列执行。没有把格式化、编译或 fixture 推导记为测试通过。

## 固定源码链

| 分支 / 提交 | 内容 |
| --- | --- |
| `e9920642b2f2acb6fed9d1dcb1d0e13771635294` | 原统一验证基线 |
| `142e3d80f716a198ea599f694c72fe1a64c5d086` | Native writer 等待后与原 shared consumer 的来源窗口实现 |
| `860c21fb92f73ba69bd4e1155cc4fc30a3e2dc07` | 上述实现的两项真实 Native 竞争锁回归；branch `fix/native-replay-source-window-20261230-b949` |
| `54224a3b7469933c4a0364fe5ba2ae11d5956504` | CellHead 无法表达的多 artifact 前驱在实际消费处拒绝；两个 owner/cold-load 回归 |
| `47b09f2bad27206a91bafb4b6885181c6b03a97f` | HCSN Pen CURRENT 后与输出前窗口检查；三项真实 owner 路径的受控时间回归；branch `fix/cellhead-pen-current-use-20261230-b949` |

860 tree 为 `2f2fda031320b7924ef1ce94d598cd89300e4500`；47b tree 为 `b6e23b8f9e2195ace3b7903fc38cb49e68ff670c`。两个分支均从固定 parent 创建，使用 `force:false` 与精确 expected SHA 更新，发布后逐文件固定 SHA 读回相等。后续与其他并发补丁的组合源由总验证队列另行冻结，不把这里的旧树冒充最终组合树。

## 1. 原有时间语义

真实 CognitiveStore 的 Replay use 是不透明对象，读取时核对当前政策、Memory 与 consumer；其窗口方法在 `now_unix_seconds >= expires_at_unix_seconds` 时拒绝，也会检查 source 的有效起止。方法不会重新读取新的撤回事件。[Memory use](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e9920642b2f2acb6fed9d1dcb1d0e13771635294/codex-rs/hepta-memory/src/shared_experience.rs#L66-L119) · [Memory 重验](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e9920642b2f2acb6fed9d1dcb1d0e13771635294/codex-rs/hepta-memory/src/shared_experience.rs#L353)

本轮添加的 `SharedTerminalClockV1::revalidate_source_time_window` 在 NativeMilliseconds 分支把最新毫秒转换为 Unix seconds 后调用原方法；Fixed 分支保留既有逻辑 fixture 时间语义，不把任意逻辑 tick 解释成 UTC。真实 Memory owner 读取仍保留。它没有签发新权限，也不改变原 artifact manifest/CURRENT 的边界比较。[clock helper](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/860c21fb92f73ba69bd4e1155cc4fc30a3e2dc07/codex-rs/hepta-agentd/src/shared_terminal_clock.rs#L24)

## 2. 860：真实 writer 等待之后的消费

原 Memory await 完成不意味着随后等待真实 Ledger writer 期间 grant 仍有效。修复使实际 runtime 的同一个 `revalidate_candidate` 在取得原 writer 后检查原 admission、重新取 Native 时间、重验 source 窗口及 ledger。原 Train/TrainBound 也在得到 writer 后、真正拟合前检查已读取来源。[runtime](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/860c21fb92f73ba69bd4e1155cc4fc30a3e2dc07/codex-rs/hepta-agentd/src/shared_terminal_runtime.rs#L239)

`AgentdSharedReplayHostV1::revalidate_with_ledger_check` 在实际 source 重读和精确比较后执行 owner callback，callback 返回后重新采样时间并验证 source。实际 publish、load 和 predict 共用这一边界。predict 另外在 CURRENT 读取后重新取时间，重验 opaque CURRENT 视图，且在数值结果返回前再次检查来源窗口；失败关闭 cache。[shared adapter](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/860c21fb92f73ba69bd4e1155cc4fc30a3e2dc07/codex-rs/hepta-agentd/src/shared_terminal_cell.rs#L403) · [callback 后窗口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/860c21fb92f73ba69bd4e1155cc4fc30a3e2dc07/codex-rs/hepta-agentd/src/shared_terminal_cell.rs#L540)

### 两项新增 Native 测试

目标：

```text
just test -p codex-hepta-agentd --lib shared_terminal_runtime::source_expiry_tests
```

| 测试末端名 | 覆盖 |
| --- | --- |
| `native_source_expiry_during_writer_wait_refuses_publish_load_and_predict` | Publish、Load、Predict 各建立实际 owner fixture，在 Memory read 已完成后持有同一真实 writer 锁直到 Replay 真实过期，要求拒绝 |
| `native_source_still_valid_after_writer_wait_allows_publish_load_and_predict` | 同样三个实际入口，writer 等待后在真实窗口内释放，要求合法完成 |

共两项测试函数、六个实际 owner 路径案例；尚未运行。fixture 使用原 Capture/Fleet/Memory/Decision/Outcome/冻结 dataset 和 TrainBound 两动作拟合，真实签名 CURRENT 与固定文件。线程仅控制同一 writer mutex，计时使用 NativeMilliseconds；过期等待有明确截止和超时。它不是人为延长 20 小时的实验，也不是吞吐或模型质量基准。[tests](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/860c21fb92f73ba69bd4e1155cc4fc30a3e2dc07/codex-rs/hepta-agentd/src/shared_terminal_source_expiry_tests.rs) · [原 owner fixture](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/860c21fb92f73ba69bd4e1155cc4fc30a3e2dc07/codex-rs/hepta-agentd/src/shared_terminal_source_expiry_test_support.rs)

失败路径检查 ledger 与 artifact registry 未新增记录；成功 predict 要求原数值及 DENY_ALL。历史 ACK 与数值权限不因检查被改写。原来就存在的 source withdrawal、signed relation 和 Native 原始 sink 回归仍应在统一验证计划中保留；它们不是本次新写测试。

## 3. 47b：HCSN Pen 的真实 CURRENT I/O 之后

HCSN 公开 `load_pen_phase` 和 `predict_pen_phase` 仍用 NativeMilliseconds。其共用内部路径接受私有时间依赖，便于精确控制边界测试；公开调用方不能借此绕过 source owner。[model implementation](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/47b09f2bad27206a91bafb4b6885181c6b03a97f/codex-rs/hepta-agentd/src/hcsn_pen_model.rs)

冷加载先重读真实 Memory source，读取真实 CURRENT 后重新采样时间，检查 opaque source window、owner readiness、current receipt 与 dataset admission。读取并解码实际 payload 后再次读取 source，第二次 CURRENT 之后也执行同样检查。predict 在移走缓存状态后重读 source，读取 CURRENT 后检查，在真正执行原 24-cell 数值模型后、返回输出前再次检查窗口；任何错误不恢复缓存状态。

新增 target：

```text
just test -p codex-hepta-agentd --lib shared_terminal_runtime::pen_tests
```

其中新子模块为 `source_window`：

| 测试末端名 | 真实路径与时间边界 |
| --- | --- |
| `pen_cold_load_rechecks_source_after_both_actual_current_reads` | 同一真实冷加载路径分别在第一个与第二个 CURRENT 读后取到精确过期时间；两案例均要求 source 拒绝，registry 不变 |
| `pen_prediction_expiry_after_current_or_numeric_use_closes_the_real_cache` | CURRENT 后或实际数值计算后取到精确过期时间；两案例不返回结果；随后使用真实仍活跃的 Memory grant 也不能复用已关闭缓存 |
| `pen_valid_source_after_current_read_preserves_actual_numeric_prediction` | 在 grant 最后一个合法毫秒完成实际 cold load 与 predict，整个输出与正常公开 Native 路径相等 |

这是三项测试函数、五个受控时间案例，使用实际 Memory、原签名 artifact owner、固定 snapshot/payload 和现有公开 PenDigits fixture。时间依赖是显式受控的，不宣称真实 wall time 已过去。24-cell 模型与测试签名均明确属于冻结 fixture，不是新增训练、采用或外部推理服务接线证明。[窗口 tests](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/47b09f2bad27206a91bafb4b6885181c6b03a97f/codex-rs/hepta-agentd/src/hcsn_pen_source_window_tests.rs) · [source lifetime fixture](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/47b09f2bad27206a91bafb4b6885181c6b03a97f/codex-rs/hepta-agentd/src/hcsn_pen_runtime_test_support.rs)

与此同一后继的 CellHead 多前驱拒绝回归目标为：

```text
just test -p codex-hepta-agentd --test cell_head_publication --test cell_head_campaign_publication
```

新增 ridge/campaign 两项真实 owner 重启冷载反例；既有合法单 artifact 前驱、多 dataset 来源与 anchor 恢复回归继续保留。[ridge tests](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/47b09f2bad27206a91bafb4b6885181c6b03a97f/codex-rs/hepta-agentd/tests/cell_head_publication.rs) · [campaign tests](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/47b09f2bad27206a91bafb4b6885181c6b03a97f/codex-rs/hepta-agentd/tests/cell_head_campaign_publication.rs)

## 4. 已完成观察与未完成验证

| 观察 | 860 | 47b |
| --- | --- | --- |
| 隔离 Mac formatter job | `1a2c7ff21e8-49c7-254c9` | `1a2c8124442-49c7-25895` |
| 原 `just fmt` | exit 0 | exit 0 |
| `git diff --check` | exit 0 | exit 0 |
| durable stdout / stderr | 31,142 / 0 bytes，完整读取 | 25,842 / 0 bytes，完整读取 |
| formatter export SHA-256 | `5968704c4afc7c509233ef01f3043d871904c350f7dbeafa6641f2df8845ffc3` | `5b5a0baa1f4926088bfa2405c6177adcdb46afbf195976cbb737bfd7eb67b170` |
| 发布后精确文件读回 | 8 / 8 相等 | 7 / 7 相等 |
| 本分支新增测试执行 | 待统一队列 | 待统一队列 |

格式目录只是保留原格式入口和固定源文件的局部工作区，不能编译完整依赖，也不属于生产源码 checkout。工具输出中的创建 baseline commit 是局部格式观察，不是仓库发布 commit。完整步骤 stdout/stderr、source bytes/lines/SHA-256、远端 Git blob 和固定提交在同目录 JSON 中记录。

最终完整工作树仍须依项目规则先 `just test`，再 scoped `just fix -p codex-hepta-agentd` 与 `just fmt`，不在后者之后重新声称前次测试针对变更后字节已通过。单队列给出实际结果后，应新增精确验证记录，不覆盖这份当时仍 pending 的观察。

## 5. 明确保留的限制

这些修复防止已经观察到的 source lease 因真实等待、文件读取或数值使用而被延长；它们不保证 Memory 重读之后发生的新撤回可被本地窗口对象发现，不创造跨 owner 原子 FinalUse。CellHead campaign 的外部 semantic/source 权限仍由真实宿主先核验。只读数值结果继续 DENY_ALL，不授予采用、工具调用、奖励或支付权限。

真正的 production adoption、V2 多边依赖消费、真实 trajectory source→semantic statistics 关联与不同 local generations 的 epoch 运行均保留未闭合状态。不能把此次有效窗口修复扩大成所有持续学习 blocker 已关闭。
