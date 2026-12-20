# 已观察候选的内部完成接口：实现与验证边界

## 本轮实现

本轮在研究基线 `aa7b639acd3b3708f004fc6ee0c9791af3797a39` 上实现显式选择的 `CompleteLocalCandidate` 内部语义。实际 Rust 入口是 `GenerationWorkerSessionV1::prepare_local_candidate_completion` 与 `complete_local_candidate`；持久 owner 提供 `prepare_local_candidate`、`commit_local_candidate` 与 `local_candidate`。旧 V1 `execute` 在 Emit 时继续原有生成语义。默认启动、CLI、Agentd 和原生 AppServer 没有自动切换到此接口。

停止价值必须对应所执行的动作。使用本接口的可信 host 应当让当前有限模型的 Emit 价值表示“封存本次实际观察的候选”，并在候选或其价值信息变化时更新状态。仅用字段 mask 代替内容质量，或者把重新生成的条件分布价值误记为已有候选价值，仍会产生错误的停止策略。本轮闭合内部执行和耐久恢复语义，不宣称已训练出可靠的内容质量模型。

## 数据来源和绑定

worker 只在实际 refinement 执行成功并取得验证回执后保存私有 `last_candidate`。构造 session 时提供的 observation digest 不会凭空变为 candidate；缺少实际回执、缺少 owner 的完成态 source record、字节不匹配或当前决策不是 Emit，都会失败。两个新完成函数均没有 driver 参数，不能以另一次模型调用补造候选。

prepare 要求同一个固定 host validator 对已有执行明确返回 `Completed`。保存的绑定覆盖 run、principal、session、decision version、任务、validator profile、模型及完整已载入 model manifest 身份、worker generation、原 request/reservation/payload/revision/terminal observation、原 consumed tokens/usage units 和 exact output digest。原 request 的 `semantic_digest` 在此显式接口中必须等于固定任务 digest。

`profile_digest` 是固定 validator digest；decision digest 绑定可信 host 的具体决策、观察状态、预算、价值的浮点位模式与动作。它不是整个 NDU 数学模型的序列化身份，也不是对模型学习质量的证明。owner 验证实际 source settlement 与 output 的一致性；本接口不会从 caller 自报字段创造新的外部发布权限。

## 耐久状态和故障处理

新增专用 `local-candidate-completion-v1|` 事件，与已有 owner 共用同一 journal、文件锁、同步写入、容量限制和损坏尾部拒绝语义。Prepare 保存完整原始 bytes，Commit 只确认此前的 exact preparation。新的公开 record 明确区分 `Prepared` 与 `Committed`，不伪造普通 inference settlement 或 `NativeRunOutput`。

每个 Prepared 记录预留 1,024 bytes 的后续 Commit 空间。Prepare 同时保留既有 capture 的待响应空间及原生 dispatch/output 的 headroom；通用 append 也计入尚未完成的 local commit reserve。重复查询和已提交的相同请求返回原内容；身份漂移或不同字节失败。对可能已经发生的 owner IO 或写入不确定性，live session 停为 `Indeterminate`，不能回到正常生成路径重试。

冷启动 owner 可以读取完整 Prepared record，并提交该 exact preparation，或取回已经 Committed 的回执。这是 owner 层恢复；没有声称重建全部 live session、solver、随机状态或策略训练状态。原 journal 的损坏尾部仍被拒绝，另一个 writer 仍受同一锁限制。

raw bytes 上限是 16 KiB，Unix 下 prepare 还要求 journal 为 owner-only 权限；超限明确失败，不截断。更大图像、声音、视频或外部发布需要单独的不可变 artifact-reference 与权限协议，不由本次实现隐式代替。

## 成本语义

原 source 的 `consumed_tokens` 和 `usage_units` 被原样绑定、保留，prepare/commit 不创建新的 inference request。有限模型对 Emit 的 `cost_units` 仍在控制器中扣除一次；测试中的剩余预算为零来自初始 3 单位、refinement 2 单位、Emit 1 单位的模型配置。预算单位不等于 GPU 秒。

本轮没有独立测量真实 seal IO 的耗时、CPU 或能耗，报告应记为未测，不能填零。测试验证“无额外模型调用”与“来源成本不丢失”，不构成端到端推理加速或成本优势实验。

## 真实验证记录

在独立 Desktop checkout `/home/qian-qi/hepta-candidate-seal-cbdf-20261220/worktree` 使用已核实的 Rust `1.96.0 (ac68faa20 2026-05-25)`、`just test` 和现有 nextest local profile。没有改动共享远端 checkout，也没有修改 Cargo.lock 或依赖。

| 阶段 | 实际结果 | 保留证据 |
| --- | --- | --- |
| V1 scoped build/test | exit 101；新测试中 `assert_eq` 宏歧义导致 E0659，未执行测试 | `validation/TEST_V1.stderr.log`、原 source dispatch payload |
| V2 两个 crate 的 scoped suite | exit 100；285 tests run：281 passed、3 failed、1 timed out、1 skipped | `validation/TEST_V2.stderr.log`、status、完整失败段落 |
| V2 新增 candidate 用例 | 7 / 7 PASS，已包含在上述 281 中 | 同一原始 V2 日志，不另记一轮实验 |
| WAL 单例复核 | 相同 local 60 秒 watchdog；单线程、0 重试，测试本身 50.308 秒 PASS | `validation/WAL_SINGLE_LOCAL60.stderr.log`、request/launch/status |
| CLI 前置构建 | exit 0；Cargo dev profile 13m 57s | `validation/CLI_PREREQUISITE.stderr.log`、request/launch/status |
| 三个 native 用例的定向复核 | exit 100；2 PASS、1 FAIL，58.992 秒 | `validation/NATIVE3_RECHECK.stderr.log`、request/launch/status |
| CLI lossless 诊断单例 | 12.990 秒 PASS；全部原断言及超时保留，未复现前次失败 | `validation/NATIVE_CLI_DIAGNOSTIC*`；临时诊断测试源码已恢复原 SHA |
| 定向 clippy 修复 | exit 0；7m 39s，仅删除新测试的一次冗余克隆 | `validation/CLIPPY_FIX*` |
| 仓库 scoped 格式化 | exit 0；stdout/stderr 均为空，未执行新测试 | `validation/FMT*` |
| 最终只读源码核验 | exit 0；基线 aa7、7 个任务文件、Cargo.lock 不变、CLI 测试恢复、git diff --check 通过 | `validation/FINAL_SOURCE_AUDIT*` |

V2 三个失败均是既有 native 集成门：其中 `real_agentd_worker_accepts_fresh_context_and_rejects_final_use_tombstone` 明确报告缺少 `target/debug/codex`；另外两个用例在调用同一个 `cargo_bin("codex")` 前先装载了期望 3 / 2 个请求的 mock，退出时报告收到 0 个请求。源码顺序支持共同缺失前置的解释，补建 CLI 后，两条 library native 用例分别在 22.103 秒、5.193 秒通过；CLI integration 用例仍在 31.690 秒因非 Completed 报告失败，故缺失前置不能解释全部后续失败。其原 worker timeout 为 15,000 ms、外层 child wait 为 40 秒、authority accept 为 30 秒；不能仅凭总用时归因。

随后只在 isolated checkout 为原 CLI 测试增加 child wait 后的 lossless stderr 诊断，原全部行为断言、请求、provider mock、15 秒 worker/40 秒 child/60 秒 nextest 限制均保留。该新单例 12.990 秒通过，首次和重开各返回同一 1,717-byte stdout，均 Completed、两步、剩余预算零；两个 4,420-byte journal 也逐字相同。该次新成功没有复现前次失败；前次 child stdout/journal 已随临时 fixture 清理，不能用新成功的数据补造前次 stop_reason 或把根因定为 deadline/trust。临时诊断文件已以原 SHA 恢复，新增 7 个任务源码从未因诊断改动。完整原失败和新成功分别保留。

WAL 的原两次 60 秒超时保留为原 suite 的失败；单例通过说明在这一次隔离执行中，既有 watchdog 内完成了真实容量填充、重开和零 backend 调用断言。它不抹除原超时，也不表示全 suite 已经完整通过。没有放宽 timeout、跳过 native 集成门或把 ordinal `(284/285)` 当成 284 个通过。

七个新增测试覆盖：实际 bytes 且无额外模型调用；Prepared 冷重开和丢失 Commit reply；缺少观察或持久 source；各绑定漂移及变更 bytes；validator 拒绝；torn commit 与 owner 锁；owner-only 文件权限。执行器使用既有确定性 LinearDriver fixture，本轮没有真实自然语言或 GPU 模型训练。

## 对主线与下一阶段的边界

本实现直接覆盖 `GenerationWorkerSessionV1` 的同步 host 与普通 `RequestRecord` / `TerminalObservation` 来源。原生 `AppServerModelDriver::run_generation` 使用独立的 `native_record`，所以本轮不能宣称原生异步 stopping seam 已接通。原生接入需独立的 source variant、实际 capture 证明与完整模型版本绑定，不能临时伪造普通 settle 或 NativeRunOutput。

父任务先核对主线 `e793edc221216de8916d17c0db8ed7bd7458cb2d` 的 neuron feature journal，后来又核对 `2ac92f4bc93dca813b7954177371a08df951ebb1` 的 Sequence Reader artifact/runtime/provider 增量。本候选仍按 aa7 研究基线测试，不是 main 上已合并的功能。未来合并必须统一 feature、capture、local completion 的 journal 预留空间规则，不能用旧 append helper 覆盖主线的新 reserve。

源码恢复发生在本地 `/tmp` 工作树失去连续性之后。7 个已测文件从仍存活的 Desktop 隔离 checkout 完整取回，逐文件长度和 SHA-256 核验；原始 V1/V2 日志的 SHA 也逐一吻合。`*_RECOVERED.json` 明确表示重新包装的恢复记录，不冒充已经丢失的原 JSON 包装字节。V2 身份记录是测试时、格式化前的源码。随后已实际执行 `just fix -p codex-hepta-infer-core -p codex-hepta-infer-worker-host` 和 `just fmt`，两者均 exit 0。clippy 只把新测试中的一次 `bytes.clone()` 改为移动 `bytes`；其余六个任务文件在格式化前逐字未变。rustfmt 调整新模块、测试的换行和模块声明排序。遵守仓库工作流，机械 fix/fmt 后没有再执行 runtime tests；最终发布源码不能冒称与 V2 已测源码逐字相同。


## 最终发布身份与可复核性

最终 7 个 Rust 文件已从同一个 Desktop 隔离 checkout 取回，按 SHA-256、长度核验后恢复到仓库相对路径。精确路径、V2 已测 SHA、clippy 后 SHA、最终 SHA 均列在 `validation/FINAL_SOURCE_IDENTITIES.json`；`validation/TESTED_TO_FINAL.diff` 保留完整差异。完整已测 7 文件内容保留在 `validation/SOURCE_V2_FULL.json`，单独的 clippy 后测试文件保留在 `validation/SOURCE_POST_CLIPPY_TEST.json`，因此无需依赖存活的 Desktop 工作区即可复核测试源与最终源。

临时 `native_generation_cli.rs` 诊断版及完整原版文本、写入与恢复回执分别留作证据；产品修改不包含该第 8 个文件。最终只读审计确认它恢复到原 SHA `a52be8c3409758cf50a1a1c748295bf33856ae31a8282ee6eb1690b67db2f20a`，Cargo.lock 仍为原 SHA `6b84e0ff635464845fe5ce1fd95cedc72f3837bfbc3cd98c2210b3a706392997`。远端工作区另有 4 个工具写入锁文件 `.hepta-lock-*`，不纳入代码或证据发布。

`VALIDATION_SUMMARY.json` 是最终汇总；各轮完整日志和各自 request/launch/status 才是事件证据。日志、命令、源码身份与原失败均不做成功化改写。此次资格足以说明新增内部端口的七项必要行为测试通过，并且后续隔离检查分别通过 WAL 和现有 native 行为门；它没有给出一轮全部 285 用例成功的 scoped suite，也没有证明原 CLI 非 Completed 失败的根因已经排除。

本目录的 `ROOT_PUBLICATION_INDEX.json` 仅索引本次恢复可交付的 7 个 Rust 文件、报告与验证证据，排除索引自身。此前已经发布的候选停止价值反例、接口契约和原始审计文件不因本地恢复目录部分缺失而被删除或替换。父任务使用显式新增/更新列表发布，不能镜像删除远端历史证据。
