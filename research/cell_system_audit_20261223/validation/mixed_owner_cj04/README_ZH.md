> 下文原始证据相对路径均位于同目录的 `evidence.tar.gz`，原研究记录原件也在该归档中。

# CJ04：Sparse 与持久 MEM 共用 owner

## 结论与发布身份

本片已贯通真实 `prepare → durable admit → 原生返回验证 → commit → cold reopen`。同一个 `CellOwnerJournalV1` 的文件锁、全局记录序号、独立 witness 和容量预留，同时承载既有 Sparse 状态与持久 first/latest MEM pair。这补齐了一个真实异构状态边界，不等于七个谱系全部接入，也不构成任务收益或 RSI 证据。

父代理发布回执：修复分支头 `8e2af71d0399ab66a8505cb26529a4353899bae7`，tree `f1b3b09f2c639ae4b06bf8d835a8468e87ed93bf`。父代理复核六个既有文件的 parent blob、十三个新增路径不存在及十九个最终 blob，再分六个小提交发布。组合资格只归属于最终组合；中间未接线提交不称独立通过。本记录未声称发布后的 GitHub CI 已完成。

最终源包 `FINAL_SOURCE.tar.gz` 为 39,733 字节，SHA256 `2150ddf7358641439583121b928a1313be22618fe114abfb15cbd24d7f6752d9`。十九个文件的 SHA256、新 Git blob、原 Git blob 在 FINAL_SOURCE_MANIFEST.json（归档内 `FINAL_SOURCE_MANIFEST.json`），取回后逐项核对。源包核查（归档内 `FINAL_SOURCE_COLLECTION_CHECK.json`）

## 状态、版本与共同预算合同

旧 `open` 和 V1 readback 保持 CJ03-only，未静默升级旧文件。新 `open_heterogeneous` 要求 CJ04，头部绑定有序 typed partition 表，包括状态种类、完整 scope、定义摘要、初始 source frontier 和 writer epoch。MEM 定义再绑定 width-one HIA ABI、共享库摘要和两个 register generation。改变顺序、种类或定义无法重解释旧文件。

操作键延续 `(完整 CellScopeV1, operation_id)`。裸 ID 可以跨 scope 重复，同一 scope 不能同时归属 Sparse/MEM。不同 partition 可以同时 pending，其后续 record 预留统一计算：MEM 一个；Sparse 的已知/未知 host queue cost 分别一个/两个。CJ04 恢复和历史扫描共用纯 `check_replayed_capacity`，逐 frame 检查记录数和最坏 frame 字节余量。

恢复先证明独立 witness 指向的完整历史仍存在，再裁掉未见证半帧。完整但丢失确认的 commit 从原字节恢复并补齐 witness，不重复原生执行。Sparse 历史视图验证完整 MEM 后缀，旧 Sparse-only readback 明确拒绝 CJ04。

新 pair codec 是显式 `HPTAMP01`，共 160 字节，包含两个完整 68 字节 register frame。原生成功返回完整 88 字节，包括 read-valid/read-epoch、下一 checkpoint 和 readout。成功状态及每个返回字节均必须符合原 ABI；提交复制的是实际返回 checkpoint，纯参考只负责判定。

| 宏动作 | 原生步骤 | 调用数 |
|---|---|---:|
| H | READ first、READ latest | 2 |
| W(v) | first 空时 WRITE；RESET/WRITE latest；READ 两槽 | 4，加 first 空时 1 |
| R | RESET 两槽；READ 两槽 | 4 |

occupied-zero 与空槽分离。整宏先检查所有后续微步，包括较后微步的计数耗尽，再执行第一通原生调用。任一微步错误均不能部分提交。

在当前 source epoch 内，宏数为 M，reset 数 R = first.epoch − 1，write 数 W = latest.epoch − first.epoch，首次写入数为 F。状态检查包含 first.revision = M + R + F、latest.revision = M + R + 2W 及范围、presence、generation、sequence、canonical-zero 约束。这些是固定 profile 的必要恒等式，不能替代历史或执行来源证明。source-frontier reset 增加 owner writer epoch 并创建局部初态，与 MEM R 动作不同。

durable admission 返回外部不可构造、不可克隆的一次性 token。错误返回保留 pending，checkpoint 不前进。当前没有自动 abort、重派发或 durable post-native result mailbox；pending 时 frontier reset 也被拒绝。“原生返回在 commit 前丢失”仍然是明确阻塞状态。

## 真实原生资格与独立核查

出口为 `examples/mem_pair_journal.rs`。Python 桥调用固定库的真实 f0，检查独立缓冲区、输入不变和 guard，原始返回逐条保存。Sparse 使用既有真实状态转移及明确声明的 bounded model fixture，不记为真实模型推理。

| 独立 OS 进程阶段 | 实际 HIA 调用 | 结果 |
|---|---:|---|
| live | 22 | 两次 Sparse commit、六次 MEM 宏，共享 16 个 journal frame |
| cold | 0 | 用不存在的 bridge/library 路径恢复两个状态及八个 receipt |
| reject | 1 | 保存实际原帧后显式注入 host 单字节错误；只有 admission、零 commit |
| reject-cold | 0 | 原 pending 恢复，拒绝重新 prepare 和 frontier reset |

构建及四阶段全部退出 0，调用数来自实际 JSONL 帧数。阶段日志（归档内 `raw-evidence/NATIVE_V1/STAGES.json`） · 结果（归档内 `raw-evidence/NATIVE_V1/SUMMARY.json`）

原库 SHA256 `22eb4b16ef2102a866361c76cbbbb9d06b936dfb9b3192b4d1d084e3507844b8`；桥 SHA256 `7f7e756e5c84702ea96a10aef6588ed1b8e3712b1f37b873c7a2cc3df5cebf38`；实际 Rust binary SHA256 `93ca246da04fa6fd99473819c8605266f98e135bcf10d32aae2ac734bdf61ddf`。原 ABI 来自 commit `cbae9bf26407225452148539dc1cacf6b4ceea1c` 的 persistent-register/pair 工作。详细身份（归档内 `raw-evidence/NATIVE_V1/IDENTITY.json`）

独立脚本未 import 被测 owner、原生桥或旧风险函数，也未再调用 HIA。它从 literal register 原语核对现有 23 帧、各槽 source 链、完整返回、六个 commit 逐字节相同的 returns、最终 160 字节状态及 cold 观测。正常 journal 为 12 个 MEM record 加 4 个 Sparse record；reject 仅一条 admission。独立核查（归档内 `raw-evidence/NATIVE_V1/INDEPENDENT_CHECK.json`）

正常 22 次 f0 区间合计 270,001 ns；六个 committed host-dispatch 区间合计 486,322,412 ns，包含 Python 进程、传输及 host 校验，不包括整个 owner durable I/O。reject 的一次 f0 为 9,799 ns。这些是本次资格的实际成本，不是吞吐、端到端延迟或同预算性能优势。

## 测试、失败历史与最终字节

新增 19 个测试函数：5 个状态/返回合同、7 个共同 journal、7 个冷恢复/容量测试。覆盖全部返回字节变化、零值、版本和定义、library/status/shape、后续微步耗尽、微步 2/3/4 传输失败、同 key 冲突、同 scope 跨 kind、混合精确容量、未知 tag、错误 MEM 后缀、半帧及丢失 witness 确认。

实际过程保留失败：

1. V1 编译暴露新 `apply_record` 导入遮蔽旧 CJ03 测试 helper。修复为生产显式调用 mixed parser，并保留旧测试入口，未改旧测试语义。V1 原日志（归档内 `raw-evidence/JUST_TEST_V1.log`）
2. V2 全 crate 共 349 项，348 通过，1 个新 fixture 失败。空 journal 使旧 readback 按原合同先报 `AcknowledgedHistoryMissing`，尚未到 CJ04 头判定；原失败及 nextest 自动 retry 均保留。V2 原日志（归档内 `raw-evidence/JUST_TEST_V2.log`）
3. V3 只让该 fixture 先写一条已见证 MEM 记录，再维持 `JournalCorrupt` 精确断言；单项复核 1/1 通过，348 项没有重复。V3 单项（归档内 `raw-evidence/JUST_TEST_V3_FOCUSED.log`）

随后 `just fix -p codex-hepta-neuron`、`just fmt`、`git diff --check` 均退出 0。fix/fmt 后没有补跑测试或 native。最终相对实际资格 V3 只有三处测试 singleton-slice 借用建议和 rustfmt。实际 V3 源包、最终源包及差异均保留。lint（归档内 `raw-evidence/JUST_FIX_V1.json`） · fmt（归档内 `raw-evidence/JUST_FMT_V1.json`） · 范围（归档内 `raw-evidence/FORMAT_SCOPE_GUARD.json`）

`large_enum_variant` 的 1072/216 字节警告未被豁免。一个 Box 候选只在本地形成，未同步、未编译或执行；父代理要求优先保留实际资格 API 后已撤回。该候选原件/diff 单独保留，枚举布局留作后续性能项。

## 证据包与仍开放的范围

原始远端证据包 `RAW_EVIDENCE.tar.gz` 为 375,860 字节，SHA256 `f600e0eefb3fdbb9c6f7fa09e8bc6c55ba436d4446c91ce9e12e087aacb97f2a`，共 61 个成员，取回后逐成员核验。18,001,952 字节的实际 Rust binary 保留在 Pocket 原路径，未放入小包，其大小和摘要在 manifest。原 HIA 库、各版源、失败日志、四阶段产物、原始 journal/witness 及最终源均保留。远端包核查（归档内 `RAW_EVIDENCE_COLLECTION_CHECK.json`） · 36 份 MCP 回执（归档内 `MCP_TOOL_RECEIPTS.json`）

优先下一片是有界 durable native-result material：完整原生返回后、commit 前保存原结果，独立冷进程交回既有 commit 验证路径，零原生重执行；不生成 dispatch token。原生完成与材料持久化之间的崩溃窗口仍必须诚实保留。此项当前仅获设计任务，尚未实现或执行。

其他仍开放范围包括 Agentd 激活、PRED 等其他持久 schema、跨 cell 实际因果读集绑定、七谱系共同调度及任务级同预算消融。两种状态表示共用 owner，不能换算为两个生物谱系已产品化，更不能换算为完全 RSI。
