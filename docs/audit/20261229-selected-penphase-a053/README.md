# Selected PenPhase 原生 owner 闭环交付

日期：2026-12-29，America/New_York。交付范围是既有 `SharedTerminalRuntimeOwnerV1` 中显式选择的 HCSNPD01/PenPhase 加载与后续使用。本文件不把它记为普通产品自动采用、0.1B 模型集成或分布式训练完成。

## 结果与可发布来源

实现已完成；固定源码上的十二项原生 actor 测试全部通过，其中五项为本次新增，七项为原 PenPhase 控制。另有 267 项未执行。仓库要求的定向 `just fix` 和 `just fmt` 均以 0 退出。修复、格式化后的九个拟发布源码文件逐个读回，与实际通过测试的字节完全相同。没有在 fix/fmt 后重跑测试。

| 项目 | 固定身份或结果 |
|---|---|
| 仓库 | `TrillionniumFoundation/hepta-private-ci` |
| 基线 commit | `b46b15eb8009597e4dda0f06fd6603537869bed5` |
| 基线 tree | `ffe9a3ccd20aa854107941954ede7a2dab4b53f8` |
| 发布补丁 | `candidate-publish.patch`，36,420 字节 |
| 发布补丁 SHA-256 | `7264eae1daa5cdfe9a4c5d70ed8c63ee4251e35c85db50058c1bababfd5f7cd3` |
| 原生测试 job | `1a2c098b436-49c7-12dff`，desktop，exit 0 |
| fix/fmt job | `1a2c0b28991-49c7-13188`，desktop，exit 0 |
| 原生测试结果 | `12 tests run: 12 passed (1 slow), 267 skipped` |
| 发布范围 | 本次独立 review 分支中的九个源码文件；远端提交、tree 和逐字读回另存于发布回执 |

`candidate-publish.patch` 与 `candidate-tested-v2.patch` 完全相同。完整修复产物 `candidate-final.patch` 的 SHA-256 是 `734394192f7104d7ee6cf548fcfae1642d1c5d49cb2aa979ebcacf22b8b27dbe`，它额外包含无关的 `compaction_checkpoint_host.rs` 两处 `|error| error.into_inner()` 改为 `std::sync::PoisonError::into_inner`。这两处只保留在 `evidence/fix-attempt-01/EXCLUDED_UNRELATED_FIX.patch`，不纳入九文件发布。远端原工作树和完整工具输出保留，不能直接把完整十文件 diff 当成本交付。

九个文件的原始 Git blob、发布 Git blob、完整 SHA-256、大小和远端读回版本都在 `FINAL_PUBLISH_MANIFEST.json`。六个更新文件与三个新增文件如下：

| 文件（均位于 `codex-rs/hepta-agentd/src/`） | 内容 | fix/fmt 后身份 |
|---|---|---|
| `hcsn_pen_model.rs` | 复用真实加载与数值模型，在最后来源 await 后接入受检回调；旧接口保持原语义 | 与已测字节相同 |
| `hcsn_pen_selection.rs`（新增） | 保存独立签发的 selection，使用现有 verifier 验证真实 CURRENT，输出 selection digest 与 exact generation | 与已测字节相同 |
| `shared_terminal_pen_selection.rs`（新增） | 在既有 actor 内执行 selected load/use，沿用 opaque handle、容量、readiness 和失败关闭 | 与已测字节相同 |
| `shared_terminal_runtime.rs` | selected 与 legacy 分离的 resident variant，bootstrap verifier 与分派 | 与已测字节相同 |
| `shared_terminal_runtime_protocol.rs` | 进程内 typed request/reply 与排队前边界 | 与已测字节相同 |
| `lib.rs` | 私有模块与最小公开 prediction 类型 | 与已测字节相同 |
| `hcsn_pen_runtime_tests.rs` | 新控制模块声明 | 与已测字节相同 |
| `hcsn_pen_selection_tests.rs`（新增） | 五项真实 actor 控制 | 与已测字节相同 |
| `shared_terminal_runtime_test_support.rs` | 复用既有签名夹具的 crate 内可见性 | 与已测字节相同 |

补丁总计新增 715 行、删除 4 行，包含新增控制测试。没有 Cargo 依赖、lockfile、daemon main、服务配置或权限修改。

## 闭合了哪一段

原 owner 现在可由 bootstrap 显式安装独立 selector verifier，接纳 `LoadSelectedPenPhase`，并通过 `PredictSelectedPenPhase` 使用已选择的确切 artifact generation。请求不能提交新的 verifier 或更换 trust。接线使用既有 `LearningArtifactOwnerService`、`ArtifactSelectionVerifierV1` 和 `RevalidatingCandidate`，没有另造授权 owner。

加载在来源异步读取后检查 selection；使用在最后一次来源 await 后、真正数值计算前再次检查真实 CURRENT、selection、generation、期限及信任条件。检查至计算之间没有 await。输出保留原 DENY_ALL 权限，不把数值成功变成发布或外部效果授权。

每次使用先从 actor 移除驻留对象，内部再 take 已解码状态。来源撤销、选择失效、错误 family、数值拒绝、readiness 关闭或宿主 cancellation 都不会走成功重新插入路径。克隆旧 handle 不能恢复已移除的 slot。恢复必须显式重新打开文件并冷加载；过期选择不能凭驻留权重继续计算。

这是进程内状态不变量。更完整的状态说明和独立静态审阅边界在 `INVARIANTS_AND_SCOPE_ZH.md`。

## 原生验证与真实失败记录

使用固定提交的完整 `codex-rs` 工作区及真实依赖图，未使用旧的三 crate 投影。第一轮确实失败：稀疏检出缺少 `hepta-fleet` 的 `include_str!` 输入 `docs/modules/MODULES.json`，编译 exit 101，没有执行测试。原 job `1a2c077651c-49c7-128a9`、receipt 和完整 stderr 保留在 `evidence/test-attempt-01/`。

补检出同一提交中的原始文件：Git blob `e4a5965a06b0af917130bd929158e714684a91bc`，60,117 字节，SHA-256 `be10ee569a0a12c94631e0d5f25e5ee627b337369e8bccf5b75f236c98d444a5`。该编译输入已纳入 source roster 和测试前后检查，没有用空文件或替代实现绕过构建。

成功测试命令在 `source/codex-rs` 执行：

```sh
just test -p codex-hepta-agentd --lib --locked --offline \
  -E 'test(shared_terminal_runtime::pen_tests)' \
  --test-threads 1 --success-output immediate --failure-output immediate
```

工具链为 rustc 1.96.0（`ac68faa20c58cbccd01ee7208bf3b6e93a7d7f96`）、cargo 1.96.0、nextest 0.9.137、just 1.51.0。环境固定 `CARGO_BUILD_JOBS=2`、`CARGO_INCREMENTAL=0`、dev/test debug=0、offline=true，使用隔离 target；完整命令、环境、前后源码清单及二进制在原始 receipt 中。

五项新增原生测试已通过：

| 测试 | 实际覆盖与界限 |
|---|---|
| `selected_pen_actor_uses_exact_generation_and_revocation_closes_cloned_handles` | 真正 artifact generation 7、连续两次 selected 数值调用、旧接口数值对照、真实 Memory 来源撤销及克隆 handle 关闭；不是 generation 迁移 |
| `selected_pen_expiry_is_rechecked_at_next_use_and_requires_fresh_cold_load` | 实际时钟到期后 next-use 拒绝，新的独立 selection 和重新开文件后冷加载恢复；模型 generation 未变化 |
| `selected_pen_rejects_generation_or_current_identity_drift_before_residency` | 签名中的错误 generation、CURRENT witness 或 artifact 身份在驻留前拒绝 |
| `selected_pen_requests_have_no_unconfigured_or_legacy_fallback` | 未配置 selector 拒绝、legacy/selected handle 错用关闭 slot，不回退到另一个 profile |
| `selected_pen_actor_cancellation_closes_queued_and_future_requests` | 实际加载和推理后，current-thread runtime 同步排队下一请求再取消 owner，排队和后续请求关闭；没有证明已开始推理中止或效果回滚 |

原七项 PenPhase 控制也全部通过，覆盖 CURRENT 损坏、队列/容量、真实八行数值对照、来源与 dataset 撤回、manifest 到期、溢出及不匹配输入。原始输出包含 `native owner raw rows=8 max_scalar_logit_abs=0`。

测试 summary 的 119.548 秒包含夹具和刻意等待过期，构建时间还受到共享主机其他已有任务影响；均不能当作吞吐率。没有独占主机性能测量或真实用户任务收益实验。

在成功测试之后按 AGENTS 执行：

```sh
just fix -p codex-hepta-agentd --lib --locked --offline
just fmt
```

仓库 fix recipe 使用 `cargo clippy --fix --tests --allow-dirty` 并接收上述参数；这一步包含编译检查，没有运行测试。两条命令均 exit 0，日志仍包含现存警告，不能称作零警告或 `-D warnings` 检查。fmt 前后完整 diff 相同。按 AGENTS 的“Do not re-run tests after running fix or fmt”没有复跑。

raw fix receipt 中保留一个来自先前已撤回指令的 `retest_required_if_overlay_changes: true` 描述字段。runner 没有任何测试重跑分支；没有执行重跑。原 receipt 原样保存，九文件资格来自实际同字节检查。

## 证据定位

本地交付根：`/workspace/scratch/a05362eb1284/r2/hepta-owner`。

远端持久根：`desktop:/home/qian-qi/HeptaRuntimeTasks/chain-audit-a053-hepta-owner-20261229`。源码、target、原始失败及成功日志都保留于此。实际测试 ELF 已在 fix 前复制并核对至 `test-attempt-02/test-binaries/codex_hepta_agentd-a68e494b6ad4ba51-3c1b401983fba4a2`，158,351,792 字节，SHA-256 `3c1b401983fba4a286d2a1f606309562617c0b45f7b9ee59c3fe6fcbe37e4ad3`。

| 本地证据 | SHA-256 |
|---|---|
| `evidence/SOURCE_STATE_BEFORE_TESTS_V2.json` | `bde05eb9154fef37541db8cee7289ad38ae59b465bb47af7c26027165c2c4ece` |
| `evidence/test-attempt-02/RECEIPT.json` | `46dc02e7fd45812fb77c6c65edafddf64dec45dcfdc5f7097d40b89bf46c9b09` |
| `evidence/test-attempt-02/test.stderr` | `ed44a6d869c893f14d439b4704017adb3813fd8809f4a6771a6e10d888a5de75` |
| `evidence/fix-attempt-01/RECEIPT.json` | `ddd790e5f7bb4600f238f72d1bc7d3ec32edbc30e62ab9b828e22a838a1bb64f` |
| `evidence/fix-attempt-01/fix.stderr` | `acf3f20e6144a6058bfc5ce4c0b251d1147ac76eb38337953ab869586bc03595` |

完整 stderr 均已按固定文件版本读回、逐块验 SHA，并校验拼接结果。没有截断或仅以 tail 代替完整记录。发布 manifest 与原生 receipt 各自指向其确切源码；旧失败没有被覆盖。

## 仍需独立闭合的边界

- 该模型族是 10,664 字节、24 cells、八个二维点和十 logits 的 HCSNPD01，每次请求重置数值状态。没有新训练或 0.1B event-stem/持续 session 的执行证据。
- actor、Memory 和 artifact 文件 owner 是真实实现；readiness 与独立凭据来自已有测试夹具，权重为 frozen model。不能据此声称活跃产品会话、真实训练收益、数据真实性或分布式演化。
- selected profile 为显式 load/use。旧 legacy profile 仍独立可用，没有 daemon 启动配置或普通所有请求必须选择的强制策略。
- selector trust 是 bootstrap 固定快照。当前每次 use 检查该快照中的期限和撤销条件，但没有新增动态 trust feed。
- CURRENT、Memory 撤销与 Fleet readiness 不是跨 owner 的原子锁；同期进展仍须保留协议定义的边界。
- signed selection 绑定整个 CURRENT head/witness。CURRENT 合法前进也会使旧 selection 失效，即使模型字节未变。独立 selector 刷新、新 generation 迁移与自动采用仍未实现。
- 丢弃调用者 future 不等于取消 owner。已接纳但答复丢失的调用可能已执行；没有持久推理 receipt、去重、exactly-once、自动未知请求重放或副作用回滚。
- 数值输出保留 DENY_ALL。选择不替代 canary、release、FinalUse 或外部效果授权。

## 固定 58ec 的相邻变化与最小后续范围

已只读比较 `58ec5767e888efc6ec94903ceed564d693b0e72c`。六个被更新的原文件在 b46b 与 58ec 的 Git blob 完全相同，三项新增文件可独立 review。但新树改变了相邻 readiness 与 historical credit；本轮测试不能转记为 58ec 或当前 main 的资格。

`automation_admission_ready` 的实现未变，selected actor 已使用它。新 Plasticity 与 Run admission 改为复用这一完整 gate；RunStatus/RunCancel 对账保留。独立 ledger 审阅确认 live finalize 仍先校验 allocator，提取的 canonical 函数体相同，新增 historical Credit 是只读精确 replay，没有新 actor Credit 命令。

具体证据及下一轮计划在 `latest-adjacency/SHARED_GATE_REVIEW_ZH.md` 和 `r2/confirmation/REVIEW_58EC_LEDGER_DELTA_ZH.md`。建议固定新的共同 source tuple 后，只运行 Agentd 的十二项 PenPhase、两个新增拒绝/readiness 控制和两个正常生命周期控制，预期十六项；ledger 用 historical Credit 七项加 conservation/production writer 两项，预期九项。这里的二十五项全为计划，尚未执行，不计入已通过数量。
