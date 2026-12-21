# 真实独立进程采用：结果、失败保留与原件补充核验

## 结论

**三个新增 Rust 目标各自实际通过；原 v2 驱动整体仍为 exit 1。冻结的只读补充核验随后确认：唯一未声明的变化是本次新任务产生的一条合法任务启动记录，模型来源与激活原件保持不变。必要的 Agentd fix 和 fmt 均 exit 0，之后没有再次运行测试。**

本轮支持“同一受控逻辑时钟域内，独立进程恢复原已发布、已选择、已激活的 temporal 来源，让新 AuthBus 任务实际评分并正常提交”的有限工程结论。七类细胞总体科学收益、统计独立任务泛化、生产部署、整 Agent 稳定性及真正 RSI 均未由本夹具证明。

所有原始失败、owner/journal、SQLite、输入、日志和修正边界一并保留。原驱动失败没有改写成成功。[原 v2 失败](receipts/V2_DRIVER_FAILURE.json)、[原第三阶段 delta](receipts/V2_AFTER_STAGE_3.json)、[独立原件核验](receipts/READONLY_RECONCILIATION_RESULT.json)、[fix/fmt 结果](receipts/FINALIZATION_RESULT.json)。

## 实际运行及调用次数

| 阶段 | 实际 test PID | child exit | 真实训练 | quality scorer | 新 task scorer | 阶段秒 |
|---|---:|---:|---:|---:|---:|---:|
| v1 warm | 2889907 | 0 | 1 | 1 | 0 | 204.973764 |
| v2 warm | 2902485 | 0 | 1 | 1 | 0 | 132.118925 |
| v2 missing frontier | 2902630 | 0 | 0 | 0 | 0 | 1.211283 |
| v2 cold adoption | 2902753 | 0 | 0 | 0 | 1 | 2.427620 |

阶段耗时包括编译、启动和 nextest 外围开销，JUnit testcase 时间在 [COSTS.json](COSTS.json) 单列。每个目标实际运行一次，无 nextest retry。v1 第一次 warm 与 v2 第二次 warm 分别计入成本；没有第三次 warm，没有重跑既有 25 项套件。

v2 warm 从真实训练、Completed、原 candidate bytes、原 publication ACK，经固定有限质量检查与原选择/激活流程，保留真实 owner 数据并退出。Missing-frontier 在独立进程使用隔离 activation 副本移除 frontier，实际训练、source restore、paired-head evaluate、task scorer、publication、selector signature、lease issue 均为 0，返回拒绝。[拒绝原件](receipts/V2_REFUSAL_RESULT.json)。

Cold 第三个进程恢复原来源、原公开信任/签名和原 activation lease/frontier。在真实 AuthBus 接收 run.capture.3，重新捕获输入，执行一次实际 task scorer，再经普通任务角色完成正常 durable policy commit。原 holdout 是 run.capture.2。另重新计算一行原 paired evaluation，baseline/candidate head 各 evaluate 一次。新 selector signature、activation lease、ModelUpdate authority 调用均为 0；selector 私钥未传入。原 artifact owner 的 successful/rejected/terminal-replay 均为 0；64 个受保护原件内容不变。没有 effect dispatch，没有安装 production config。[实际计数与提交](receipts/V2_COLD_RESULT.json)、[评分前 admission](receipts/V2_COLD_NEXT_TASK_ADMISSION.json)。

第三个 run ID 不等于统计独立的新任务族；本夹具只有有限固定的 read/wait 语义。bundle view 明确采用可信 host 对原 volatile CAS 记录的重建，这仍是研究 host 边界。

## 三次收集或前置失败均保留

### v1：调用者给错 JUnit 路径

实际 warm 已通过。调用者把 --junit 指向外置 CARGO_TARGET_DIR/nextest/local/junit.xml，本仓库 wrapper 实际写在独立工作树的 codex-rs/target/nextest/local/junit.xml。驱动因 FileNotFoundError 退出，后两项没有运行。独立读取找到了真实 fresh JUnit：晚于 STARTED，恰有一个成功目标，无 failure/error/skipped。

原 v1 模型、owner 与第一次训练均真实存在，连同完整来源工作树封存。v2 使用新工作树、evidence/runtime 和正确参数；没有覆盖 v1，也没有修改 Rust 或 fixed quality rule。[v1 分析](receipts/V1_FAILURE_ANALYSIS.json)、[实际进程](receipts/V1_WARM_PROCESS.json)、[JUnit](receipts/V1_WARM_JUNIT.xml)。

### v2：mutation 表漏列普通新任务启动 journal

三个 Rust 目标均 exit 0。原 PROCESS_EVIDENCE.py 只事先列出普通新任务可更新的 SQLite、sidecar 和 replay checkpoint；实际新任务还必须经 DurableRunStartJournal 追加 objective-run-start-v1/journal.bin。

原 delta 有三个内容变化：两个已声明 SHM 和这一条未声明 journal。journal 从 **7,726 B 增为 11,553 B**，驱动第三项后严格比较 exit 1。原 mutation 表及失败 delta 原样保留，没有使用路径通配豁免。[第二阶段 delta](receipts/V2_AFTER_STAGE_2.json)、[第三阶段 delta](receipts/V2_AFTER_STAGE_3.json)。

### Finalization preflight：生成 JUnit 曾被当成源码

第一次 finalization wrapper 在 fix 启动前发现旧完整工作树携带的 JUnit 更新，前置断言 exit 1。**没有 fix.STARTED，没有运行 fix/fmt。** 新 collector 将该具体生成文件单独归类，并要求它逐字等于封存 stage3 JUnit。

该文件不属于 755 项 prepared source pins；755 项仍先逐项严格核验，并全部并入 fix/fmt 前后比较集合，即使未来有 prepared 输入落在 target，也不会被排除。没有借忽略 target 跳过任何冻结输入。[原前置失败](receipts/PREVIOUS_FINALIZATION_PREFLIGHT_FAILURE.json)、[源码/产物边界](receipts/SOURCE_VS_TEST_ARTIFACT_SCOPE.json)。

## 原件补充核验的精确条件

校验器先冻结 47 项直接输入与源码，再执行一次；原驱动及 fixture 不改。[合同](journal_reconciliation/CONTRACT_ZH.md)、[冻结身份](journal_reconciliation/SOURCE_FREEZE.json)、[Rust](journal_reconciliation/verify_journal.rs)、[驱动](journal_reconciliation/VERIFY.py)。

它使用实际测试产生的原公共 codex_hepta_learning_ledger 与 codex_hepta_objective 库，并要求：

- Before 来自退出 warm 后封存的原 journal，after 是退出 cold 后的原件。File::open 只读 FD 经原 DurableRunStartJournal::recover；before 自身恢复真实 head，after 必须满足该 acknowledged anchor。不能从 after 反推旧 anchor。
- 完整帧扫描要求精确落在文件尾。旧 7,726 B 必须逐字为完整前缀；前两完整 decoded 记录相同；总记录数严格 2→3；无 conflict；唯一新增为 run.capture.3 / objective:3 / ingress sequence 3。
- Owner ID 来自先前 warm export，profile 来自先前 warm snapshot，使用原公共 profile decoder/digest 恢复并与当前 profile 逐字一致。核 owner binding、subject scope、spawn/run generation fence、profile ID/revision/digest、runtime body、snapshot 相关输入、Compiled 与 DENY_ALL。
- 完整新增 payload 的 record digest、chain 必须等于真实 cold capture；继续核 objective observation、capture checkpoint、task admission、scored request objective、实际 PID。完整 record digest 覆盖全部 snapshot/admission payload，没有仅凭一个自报 objective digest 判定。
- 复核前后 84 个观测原件的内容及 metadata 完全不变。再调用原 compare 仍得到完全相同的失败 delta，保证补充核验不改历史结果。

这不是完整 predecision codec 的重新资格，也没有重新发出 AuthBus 认证或验证当下签名有效期。历史认证来自原已通过的真实 cold 进程。后验工具不授予权限，不打开 SQLite，不训练、不评分、不执行 effect。

独立编译与只读恢复均实际 exit 0；新增 agent 测试、训练、task scorer 均为 0。命令、直接 rlib 和校验器二进制身份保留。[实测结果](receipts/READONLY_RECONCILIATION_RESULT.json)。另一 agent 的交叉审阅严格限定为 PASS_STATIC_REVIEW_ONLY，不算另一轮执行。

## 源码、工具链与 finalization

冻结 source manifest：2f7421ef8c2df68ec89f6d5fa4a8294ede9568bc36f2a8d788794b46caee057a，共 690 项。父 agent 报告原源发布提交为 4ef0408d1b26b5d46bfb7ac2f00c6af5f43352f2。新完整工作树 PREPARE 后共 755 项。v2 PREPARED：30559d9419e56c09f785b922a4881787b08efa8a994566808adb801cc9252feb。新绝对路径挂载改变 prepared manifest 身份，原 Rust/质量规则字节不变。

实际工具 Rust/Cargo 1.96.0、nextest 0.9.154、just 1.58.0。复用既有 offline cargo cache，没有安装/fetch。CARGO_NET_OFFLINE 不等于 OS 网络隔离。每个 disposable 树使用独立 Git metadata，原 object storage 只作只读 alternate，原共享 metadata 未写入。

按顺序实际执行 just fix -p codex-hepta-agentd --locked --offline、just fmt，均 exit 0；其后 0 测试。11,230 项源码/外部 harness 输入参与前后比较，Cargo.lock 与共享 Git metadata 未变。

17 份差异为：15 个新增 cold 模块由 just fmt 产生；2 个原 Agentd 文件由 Clippy 删除最后使用处冗余 clone、折叠嵌套 if，随后格式化。前后 SHA、patch、最终 bytes 全保留。**原冻结、as-tested 与最终格式化版本分开存放；本交付不自动覆盖 canonical 旧文件。** [差异清单](receipts/FINALIZED_CHANGES.json)、[finalization 结果](receipts/FINALIZATION_RESULT.json)。

## 成本和解释限制

累计发生 2 次 warm export、2 条真实训练入口、2 次 warm quality scorer、1 次新 cold task scorer。四个阶段合计 340.731592 秒（含编译/进程开销），不是单独学习内核耗时或等算力科学比较。独立原件核验只作两次公共 journal 恢复，未新增训练或任务。

四次真实 testcase 为 v1 warm 加 v2 三项。没有清除失败，没有把第二次 warm 算免费，也没有报告零失败或全仓测试全通过。原 dependency/test warnings 随日志保留。

早期工具链复合观测 job 1a299c848a4-d253-4f46 的 launch_unknown 历史仍保留。后续独立只读版本/身份观察给出实际工具链证据，未将未知任务改称成功，也未据此重派 Rust 资格。

## 无损归档及重建

[ARCHIVE_PARTS.json](ARCHIVE_PARTS.json) 列出原归档总 bytes/SHA 和按序分片，每片最多 500 KiB。[ASSEMBLE.py](ASSEMBLE.py) 仅校验并拼合到新空目录，不解包、不执行、不重跑实验。

| 归档 | bytes | 成员 | SHA-256 | 分片 |
|---|---:|---:|---|---:|
| FAILURE_AND_ACTUAL_WARM_SOURCE_V1.tar.xz | 20575948 | 11347 | fce2535133a64ce12ef423f1e6244a5d8860243e013c29cac5a406c078a7a5af | 41 |
| COLD_PROCESS_RUNTIME_V2.tar.xz | 2542536 | 272 | 21a461a5cb2372f189d50cc23562013a7df379c1e022e1b70170af5674b7ba0d | 5 |
| COLD_PROCESS_FINALIZATION_V2.tar.xz | 1505464 | 62 | 203efb5c565ff72083ded7b5284e2e03544d40403eb2166e03fbdd5f2e8bbc32 | 3 |

v1 archive 包含一次完整来源工作树、第一次 warm、原 owner。后续只保留增量源码和新增运行产物，没有每阶段重复归档整个工作树。v2 runtime archive 包含实际 journal/SQLite、warm before snapshots、cold 输出、3项日志/JUnit、原失败和只读校验器二进制。finalization archive 单独保留 fix/fmt 日志、前后清单、17份最终源和 diff。

原件中的绝对路径与 identity 不因解包到别处而获得新的 owner、selector 或 activation 权限。归档不是生产恢复授权包。本报告只闭合明确的有限跨进程采用及证据收集缺口，科学收益和其它 cell/RSI 任务须继续按上层独立协议验证。
