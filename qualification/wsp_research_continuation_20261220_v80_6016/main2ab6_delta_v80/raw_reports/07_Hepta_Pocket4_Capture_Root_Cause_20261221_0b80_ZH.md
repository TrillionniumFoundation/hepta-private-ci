# Pocket4 行情采集不可用：只读根因链与恢复边界

## 结论

**本次已把 `CAPTURE_UNAVAILABLE` 从采集器错误收窄到 execution 启动恢复失败；没有修复、重启或绕过任何保护。** 2026-12-21 22:17:33（America/New_York）的实际观察为：`/run/user/1000/heptatrader/tools.sock` 不存在；gateway 日志反复报告 `TOOL_GATEWAY_EXECUTION_EVENT_READINESS_TIMEOUT:connect failed`；execution 反复报告 `IB_FX_CASH_RESTART_CATCHUP_EXECUTION_INVALID` 并退出。启动 hold 仍为 ENGAGED / BLOCK_RISK_INCREASE_ONLY。这条链解释了当前为何拿不到新的权威行情，不能说明是哪一笔恢复事件有误，也不是模型质量提升或可安全启动交易的证据。[E1]

```mermaid
flowchart TD
  A["Execution 恢复校验拒绝"] --> B["Gateway 事件就绪超时"]
  B --> C["tools.sock 不存在"]
  C --> D["采集器 Unix 连接失败"]
  D --> E["没有新的权威行情窗口"]
```

模型仍处于原 candidate `8fe51f354c8a75001b0948c3588cab7d62dcb54c90f932f32e7bf9eb1505bf5a`、adapter `94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0` 的已保存身份范围。19:52 的训练状态是 guard 运行、ADMITTED/RUNNING 都为 0、COMPLETED 114/FAILED 2；这个计数不表示 114 个连续累积的训练阶段。原 future observations 为 0，旧验证窗已过期，不能用已曝光 480 或原 552 尾部结果代替未采集的未来窗口。[E0]

## 1. 两个时刻的失败证据必须分开

19:52 状态记录的原 segment 已按 version 固定读取前缀。精确恢复的是 HEADER seq0 加 FAILURE seq1..42，共 43 个记录、31,631 B，SHA `f54cb257079239836fc2f20b10c15442ca7e925e1f1f37616510b68dd79995ac`。42 次均 exit 4、`SOCKET_CONNECT_FAILED`、stdout 为空、stderr 长 22 字符且摘要相同。collector 只保存了 stderr 摘要和诊断码，没有原 errno；因此不能把新观察到的 ENOENT 反填为这 42 次的实际 errno。早期临时文件名 `HISTORICAL_FIRST42.jsonl` 实际是 HEADER+41 次失败，已明确保留并由正确 43 条文件取代计数用途，未改原文件。[E2]

22:09 现采集状态在另一个 segment 为 242 FAILURE、0 QUOTE。22:17 窄范围只读观察的 `lstat(tools.sock)` 为 ENOENT，`/proc/net/unix` 中该精确路径 0 条。execution 与 events socket 的存在不等于应用就绪；4098 条相同 execution 路径记录也不能据此推成 4098 个进程或已证明资源泄漏。[E1,E3]

本次没有主动连接 socket，没有运行 `heptatrader native`、发起报价或 broker 请求。所述错误来自已有日志，状态来自只读 systemctl/proc 文件与固定源。[E1]

## 2. 实际采集入口和运行身份

当前 feed/collector 的实际进程目录为 release `cfd9bff500eac0332dfcba2d51db254ed48c419291ca55bbb909b3266c53ee71`。其中 `shadow_source.py` SHA `d129a9520bbd9779e51d1174668e9dc949aa4ee4f48cd2e724c926596c3621c6` 与历史 segment HEADER 的 collector pin 完全一致；`resident_feed.py` SHA `8a4f2bcf460c82cbf7045edbe8e4770e7a543a00f53609c7b68deaee18f12e1c`。collector 每次请求经 operator CLI 向 Unix tool gateway 调用 `market.get_quote`，只有真实 IB、authoritative、未过期、有效当前订阅且正 bid/ask 的结果才写 QUOTE；失败不能补假时间戳或前值替代。[E4]

CLI 的已解析真实 operator release manifest SHA 为 `559a7aa9022e8305bfb6d3397c417db7858cecc9cb4546f5f99c91a33b8bbd5d`；native 使用当前 runtime 目录下的 `heptatrader/tools.sock`。固定 native client 源码显示新客户端先做 `system.tools.list` discovery，之后才实际发 market 请求；传输失败可能发生在 discovery 之前，不能将它描述为 IB 行情服务器已返回错误。[E5,S1]

`UnixToolClient::Call` 在 AF_UNIX socket 建立后，只要 `ConnectUnixSocket` 失败就发 `SOCKET_CONNECT_FAILED`；enum 中 4 是 transport/protocol 类。该通用 reason 不区分不存在、拒绝、超时等底层 errno。[S1]

训练 PID 3298/evaluator 3209 的已观察运行目录是 `08082d...`，而磁盘 trainer unit 指向 `566298...`。报告使用实际 `/proc` 身份描述当时进程，未把新磁盘 unit 当成已运行代码；这是另一个尚需在任何后续实验前重新绑定的 producer 边界。[E4]

## 3. 启动拒绝的源码范围

execution 实际二进制为安装的 `sdk-9682cca-20261027/payload/bin/hepta-ib-executiond`，5,832,328 B，SHA `b18eb6e57e421803442927c0f81312d13bf5c13423f50dfd3b38c753e29b3370`，与 operator manifest 相同。该 manifest 声明源码 commit `9682ccade08f936c1ffe48952e3036d06244a684`；本次按该 commit 取得相关 Git 文件并核 blob/文件摘要。[E5,S2]

**保留来源缺口：** manifest 所列独立 build receipt 路径实际不存在，本次不能再独立证明该二进制由这些源构建。gateway 实际二进制 SHA `e17a4d871b512becaa50d0d67988e234835d3b50d5d88fbf0afd22e317d22c2a` 已核，但目录名里的 `1877b20a2947` 未被 Git API 验证为 commit（404），目录内也无 manifest。当前 main 搜到相同 readiness 错误字符串只用于定位文件，不能替代实际 gateway 构建身份。因此下述顺序是**已声明 execution 源**的解释，与当前日志一致，不冒充完全重建的 native 二进制证明。[E5]

在该源中，`Start` 先执行 `PrepareExecutionFoundation`，加载现金基线/重启 checkpoint、初始化 journal、catchup 成功后才 `StartAdapterAndBuildSnapshots`。由此该拒绝在 broker adapter 启动之前；观察到本机 4002 监听并不能改变这条恢复失败，也不能证明 broker/账户/行情就绪。[S2]

`CatchUpFxCashRestartCheckpointFromJournal` 在 user scope 下，取所有基线 `observedAtMs` 的最大值作为边界，仅重放其后、匹配 gateway agent 的 tool/broker 来源、非独立 crypto 合约的事件。日志解析失败有独立 `...JOURNAL_INVALID` 原因；现场是 `...EXECUTION_INVALID`，不能自动归因 journal 文件损坏。[S3]

### `EXECUTION_INVALID` 的具体条件

`ApplyIbPaperFxCashRestartCatchUp` 有五个返回该字符串的位置；外层还有一次派生基线不变量复查。当前日志没有分支编号，不能再收窄到下表某一行。[S3]

| 位置 | 已声明源中的拒绝条件 | 能推出什么 |
|---|---|---|
| 成交关联 | 已匹配 accepted/submission 的有效成交，其非空 venue correlation 与提交不一致 | 该关联不能用于恢复现金变化 |
| 成交方向 | BOT/SLD 规范化后方向与原提交不一致，或不是 BUY/SELL | 该变化不能安全归属原提交 |
| 现金基线 | 单条 full-quantity 成交对应的 instrument 没有可用现金基线 | 缺少该 CASH anchor |
| 累计变化 | nextDelta 非有限、绝对值超过 maxGrossPosition+1e-6，或 baselineCash+delta 非有限 | 派生变化不满足固定恢复合同 |
| 未闭合受理 | accepted 订单没有源码认可的 full completion，也没有严格零成交取消证据 | 已受理不等于已成交，缺回调不等于零成交 |
| 外层不变量 | Apply 后记录数/合约/账户/币种/有限性/时间/原 proof 格式/余额恒等式等复核失败 | 仍须拒绝；不能用上面五分支枚举代替该 guard |

源码不把多个部分成交求和当作 full completion：`event.qty < submitted.quantity` 会继续等待，只有满足该原 full-quantity 条件才加入 completed。这个实现边界可能值得单独检查，但没有现场事件证据时不能认定它就是 bug 或当前失败原因。[S3]

严格 zero-fill cancellation 要求 Cancelled/ApiCancelled、相同 command/correlation/session/account/domain/instrument/client/epoch、orderStatus callback、零成交数量和价格、允许的 remaining quantity，并且无任何关联经济成交/非零状态冲突。取消身份与矛盾有单独 `NOFILL_IDENTITY_INVALID` / `NOFILL_CONFLICT`；“没见到成交”“重启后没有回调”都不能伪造为 zero-fill。[S3]

## 4. 最小可审恢复路径

**第一步应是只读定位具体分支，不是解除 hold 或重启。** 固定源规定 journal 为 `STATE_DIRECTORY/oms-journal.jsonl`，重启记录为同目录 `ib-fx-cash-restart-attestation`；初始 HFX1 baseline 是独立授权资料。当前报告没有读取原交易/账户账本或 credential 内容，具体配置中的 STATE_DIRECTORY 尚未从环境解析绑定。[S2,S3]

下一项可独立冻结的诊断应只读取已配置路径和固定版本的恢复资料：先白名单提取路径元数据、不导出 token/授权内容，再固定 HFX1/HFXR1 和 journal 版本；严格按同 source/agent/time/domain 筛选保留完整 lifecycle 证据。在离线副本上逐分支解释，不调用生产 runtime、broker 或订单接口。若资料跨读取发生变化、缺少完整时间窗口或超过事前大小上限，就报告无法判定；不能仅取 tail 然后把缺事件当零成交。若最终确认为原证据缺失，应沿原运营恢复合同补权威证明；不能删除 OMS、重写现金基线或增大 maxGross 来让启动通过。

**只采集路线在源码里存在，但尚未获得现场执行资格。** 已声明源的 `HEPTA_IB_PAPER_OBSERVATION_ONLY=1` 是独立 PAPER observation profile：不能绑定 trading owner，使用单独 authority 标识；adapter `readOnly=true`、order submission=false；place/cancel guard 均拒绝；跳过交易现金恢复、仍要求真实账户下载和当前 connection epoch 的 authoritative quote subscription。它仍会建立 broker 只读连接和自己的状态/IPC，不是本次已经实施的修复。[S4]

如果以后选择此路线，应保留原生产 hold/原失败，使用独立 state/IPC 与明确 owner/client 身份，先证明所有 mutation 路径被拒绝，再在单独批准的采集事件取得新窗口。不能在现有 execution.env 上直接翻开关，也不能用 observation-only 数据假称生产交易执行已恢复。当前任务边界禁止 broker 操作，因此这里只给结构与必要资格，不启动该路线。

## 5. 失败与未闭合项

本次两个过宽元数据采集脚本各因自身输出/计数上限 exit1，完整请求、stderr、终态都保留；之后缩小到精确 service/PID/socket 的独立只读观察。它们不是模型实验失败，也没有被吞掉。Symlink 文件读取拒绝、缺失 build receipt、未解析 gateway commit 均原样保留；没有把新来源伪装成旧来源。窄范围正式观察 job `1a29bc117c2-d253-7799` durable exit0，18,513 B stdout、0 stderr。[E6]

仍未闭合：具体 catchup 分支/订单证据、完整 execution/gateway source-to-binary provenance、恢复后的新权威 quote window、未曝光数据上的 parent/current 模型比较、生产端到端收益与 NDU 计价。采集恢复不能消除原 552 的 CPU/NOOP FAILED，也不能把旧 raw/calibrated 小样本结果改称 fresh。

## 证据索引

| 标识 | 本目录保存材料 |
|---|---|
| E0 | 父状态依赖 `/workspace/scratch/0b80cd98f64f/pocket4_weight_status_refresh/SNAPSHOT.private.json` SHA `f6add91f517a6fcb01c563f9d574deeef0dae218c074c16de46bbd482a6d8801`，其观察时间为 19:52:32，未重新读取 base |
| E1 | `NARROW_SOURCE_OBSERVATION.jsonl` SHA `d3e7b5b863f8844a43f1d8b2483eea398ada48c2351be40e26a4d748ff057884`；日志 message views 各完整，原 journalctl JSON envelope 只保 hash，未声称保留其原字 |
| E2 | `HISTORICAL_HEADER_AND42_FAILURES.jsonl`、`HISTORICAL_FAILURE_SUMMARY.json`、version-bound 原读取回执 |
| E3 | `bindings/input_status_2209.json` SHA `99bdf26302b99550e943d5741b0af27daf6a7a534343e0f151e39a04f51fe41b` |
| E4 | `SPECIFIC_PROC_SNAPSHOT.json`、`ACTUAL_FEED_SOURCE_RAW.json`、`FEED_UNIT_CONFIG_RAW.json`、实际 collector/feed 源 |
| E5 | operator manifest/CLI 源、二进制 info、resolved units/dropins、build receipt 缺失与 gateway ref 原失败回执 |
| E6 | 全部 `*_REQUEST.json`、`*_START_RAW.json`、`*_WAIT_RAW.json`、有偏移的 `*_READ_*` 回执；失败不覆盖 |
| S1 | 固定 commit 的 `native_tool_client.cpp`、`unix_tool_client.cpp`、`heptactl_exit_codes.h`；路径/blob/SHA 见 `SOURCE_BINDINGS.json` |
| S2 | 同 commit 的 runtime composition/config/startup；只是安装 manifest 声明源，构建独立绑定缺口见正文 |
| S3 | 同 commit 的 `ib_paper_fx_cash_restart_catchup.cpp` 与 `ib_paper_execution_runtime_state.cpp` |
| S4 | 同 commit 的 profile/startup/composition 中 observation-only 分支；未调用或测试现场路线 |

本事件合计：0 模型前向、0 encoder/训练/拟合、0 DP、0 主动 socket connect、0 broker 请求、0 生产写入；643,835,514 B base 未重读。完整私有原始材料另归档，Git 仅发布报告、精简事实和身份索引，不公开无关网络详情或账户内容。
