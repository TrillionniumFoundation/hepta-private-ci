# C6：同 owner 后台拟合与 readout 并行的有限实现

## 交付结论

本轮完成固定原始 g1 anchor、实际已采用 g2 readout、候选 g3 的 detached fit 切片。新接口把计算所有权从实际 registered owner 的 `&mut` 借用中移出；同一 owner 在实际 blocking worker 已进入而拟合 Future 未结束时可以执行 readout。计算完成后必须重新通过当前 owner、双来源闭包、模型/epoch/CAS 和日志历史前缀检查，才返回原有 Fitted 候选。后续仍通过 C4 发布和 C5 实际签名选择/采用，不把数值计算、publication ACK 或 metadata 当作采用。

功能资格由两轮真实正常命令组成：**V1 全目标 84 PASS / 1 FAIL / 4 helper skipped；修正该失败用例中的 owner 身份假设后，V2 定向 1 PASS / 88 skipped**。两轮覆盖 85 个不同用例的最后通过记录；这不是单次 85 PASS。V1 与 V2 的六个生产文件逐字相同，V2 仅改变一个负例的真实 owner 构造。随后限定 Clippy 和格式化 exit 0，最终源码的机械变化单独留存。

本实现不开放 g4，不提供跨进程资源配额、整个 Cell 的安装、多机训练、性能增益或 foundation model 形成证明。

## 1. 固定源码与安装边界

| 身份 | 值 |
| --- | --- |
| C345 原 whole / codex | `2d6a8a440bc65764d6386013a894352fbaff4ca1` / `57dd37d2332a8b84b07bc8e54da2ff95d7887ecc` |
| 五项依赖 after 合成后的 baseline whole / codex | `7d77e41ff7fd861d9ab8ba02d2ab8183b3fcf5c0` / `8006f2bae3ad16ccbaa6396b8f65db856a09c2d4` |
| 本地验证 baseline commit | `ce0e30833cc27785fefb6b71adf2fd1c54a55541`，仅为精确快照，不声称上游祖先 |
| 最终 whole / codex | `978a4f1e6a9b3b2cfeb49ce4326472493fb66f04` / `41ad1330a70f779c4076d122af4e04ab439872fb` |
| 最终完整源码清单 | 13,632 paths；216,286,214 bytes；SHA256 `468e5d4c84e6046337aaa1333aae0b006b5042d2e3e9140fcf7b9259fae1d7d8` |
| 完整安装补丁 | 48,093 bytes；SHA256 `81582e349beefffc7d20988cec5b5a52806b22bef160b87cd3e82c6861fd0aaf` |

[最终冻结记录](final-source-v1/FREEZE.json)逐项绑定八份 after 原字、Git blob、模式和长度；[完整清单](final-source-v1/FULL_SOURCE_MANIFEST.json)覆盖整个源码树。完整补丁为 [INSTALL.patch](final-source-v1/INSTALL.patch)。另提供互不重叠、可顺序安装的 [生产接口阶段](final-source-v1/stage1-production.patch)和[真实 owner 测试阶段](final-source-v1/stage2-tests.patch)：前者 388 行增删，后者 750 行新增，便于按仓库变更规模要求审阅。最终新生产模块 359 行。

Cargo workspace manifest/lock、Bazel lock、package.json、pnpm-lock，以及保留 C1 tracing-subscriber dev edge 的 Agentd manifest 均与合成 baseline 相同，见[依赖身份](final-source-v1/DEPENDENCY_PINS_UNCHANGED.json)。未修改 publisher 或任何原 C345、依赖封包。

## 2. 三阶段接口和实际权力边界

实现位于 [shared_ridge_readout_detached.rs](final-source-v1/after/codex-rs/hepta-agentd/src/shared_ridge_readout_detached.rs)。

| 阶段 | 实际行为 | 允许同 owner execute 的窗口 |
| --- | --- | --- |
| `prepare_detached_descendant_readout_fit_v1` | 短暂独占真实 owner，检查 fresh registered version、当前 g2/no pending、真实域与来源，捕获原 g1、当前 g2、统计/λ和原始计时器，返回不透明 owned work | prepare 完成、parent 已恢复之后 |
| `DetachedRidgeReadoutFitV1::compute` | `spawn_blocking` 只接收真实快照的统计、g1/g2 head、λ、预算和 owned permit；没有 slot、Ledger 或 artifact owner 引用进入数值闭包 | 是；Future 不持有 owner 的 `&mut` |
| `complete_detached_descendant_readout_fit_v1` | 重新短暂独占当前 owner，验证实际模型/epoch/CAS、capture 历史前缀、双 scope/祖先 manifests、数值 snapshot digest **及 bytes**、λ，再构造既有 Fitted | complete 结束后 |

prepare/complete 不是无锁操作，也不承诺它们的 await 不暂时阻塞同 owner。需要释放独占的是 queue/compute/result holding 窗口。

真实模型身份与每次推理的日志位置分开：普通 readout 允许 journal tail 前进，但 capture 必须仍是实际已验证历史前缀；advance_epoch、冷重开改变的 epoch、外来注册域/文件对、实际另一 g3 采用不能被当作普通 tail 增长。复用的前缀检查在 [shared_ridge_readout_publication.rs](final-source-v1/after/codex-rs/hepta-agentd/src/shared_ridge_readout_publication.rs)。C4/C5 的当前来源和签名 selection 检查保留。

原 `NoParameterChange` 仍携带可消费回收的完整固定 anchor 状态，已有 exact members/moments 不因本次没有参数变化而丢失。这里没有把旧 grant 变成下一次调用的授权，下一次 prepare 仍重读真实 owners。

## 3. 并发资源、取消和时间预算

单个进程中的配额表只接受已经验证的真实注册 namespace digest，内部为 Weak<Semaphore>；owned permit 保持其 Arc 存活。一个 namespace 同时最多一个尚未结束的 detached 数值工作。旧 registered 同步 fit 也取同一 permit，不能从旧入口绕过该界。permit 不是 owner 构造器，不授予训练或采用权限。

未启动 work 被丢弃时释放预留；blocking worker 开始后，permit 由实际计算闭包持有至退出或 unwind。**丢弃 Future/JoinHandle 不等于 CPU 停止，也不会立即释放仍运行 worker 的配额。** 取消计算不返回候选；slot 仍可推理。成功计算返回后 CPU-job permit 已释放，所以完成但未提交的结果对象不在这个单 worker 界内；它们以后仍受 CAS、当前性和 deadline 拒绝。这个界不是跨进程配额，不是整个 prepare→complete 生命周期的单对象锁，也不是全局 RSS 限制或持久 fit-once 调度。

prepare/complete 取出 parent 后的错误或取消沿既有关闭语义处理，不留下可继续使用的半验证 consumer。早期非法预算、Busy、stale CAS 不会凭空增加历史；计算阶段取消本身不改 durable history。具体实现和六个真实测试见[生产模块](final-source-v1/after/codex-rs/hepta-agentd/src/shared_ridge_readout_detached.rs)及[测试模块](final-source-v1/after/codex-rs/hepta-agentd/tests/support/shared_ridge_detached_fit.rs)。

私有单调 Instant 在 prepare 的 owner 检查之前创建，覆盖 prepare、调用方持有 work、blocking pool queue、数值 solve、调用方持有 result、complete 的 owner 检查。调用方传入新的当前时间不会重置它。solve 前、solve 后及 complete 检查拒绝超时，但不提供抢占式 CPU 截断。numeric_elapsed_micros 包含在 validated_operation_elapsed_micros 内，不能相加当作总成本。

既有 2 MiB 限制只覆盖约定的数值 backing storage；retained input、分配器、线程/OS 开销及 RSS 不由该数字表示。

## 4. 实际验证与唯一失败的修正

### 正常门槛

两轮均使用 Rust 1.96.0（ac68faa20，aarch64-apple-darwin）、just 1.58.0、jobs 2、nice 15、相同独立 target、组合后的锁依赖以及仓库 normal `just test` / local Nextest profile。没有切换 timeout、retry 或平台检查来取得通过。

| 执行 | 原始 durable job | 实际结果 | 已保存耗时 |
| --- | --- | --- | --- |
| V1 完整 `decision_replay_binding` | `1a29c9ae7c6-d253-8926` | exit 100；84 PASS、1 FAIL、4 helper skipped | wrapper 594.877623125 s；Nextest 61.143 s |
| V2 仅修复失败用例 | `1a29caafb19-d253-8a44` | exit 0；1 PASS、88 skipped | wrapper 16.919589959 s；Nextest 2.542 s |
| 限定 `just fix -p codex-hepta-agentd` | `1a29cb4cf06-d253-8b1c` | exit 0 | 112.1783795 s |
| `just fmt --base <本地固定 baseline>` | `1a29cbab610-d253-8ba0` | exit 0 | 0.620929584 s |

V1 唯一失败有 Nextest 自动 TRY 1 / TRY 2 两次失败 attempt，末尾重复打印 TRY 2 摘要，不是第三次执行。V2 的 88 skipped 包括 84 个被 filter 排除的用例与 4 个 ignored helpers；不能写成 88 个 helper。原 79 个有效用例和五项新 C6 用例在 V1 通过，修复后的第六项在 V2 通过。

[首轮结果](gate-attempt1/RESULT.json)、[首轮日志](gate-attempt1/gate.log)、[定向结果](gate-attempt2/RESULT.json)、[定向日志](gate-attempt2/gate.log)和[实际 H 终态](authority/gate-attempt2.status.json)保持原字；两轮 source_changes 均为空，均没有 timeout/cancel。预算延迟测试中的 1.1 s 是受控等待，不是吞吐测量。

### 失败不是需要收紧生产身份的证据

原用例 `detached_completion_rejects_changed_sources_epoch_reopen_and_real_owner` 的 `foreign_owner` 分支创建了两个不同 TempDir 的 Ready，却沿既有 fixture 得到了相同 trusted storage_binding、trust 和确定性已签 registry 内容。既有契约并未把 artifact 根目录字符串定义为逻辑 owner 身份。因此“第二目录必定被拒绝”的断言不成立；为使它通过而增加对象地址或 TempDir 比较会损害合法冷恢复。

V2 只构造一个真实不同 storage_binding 的 PublicationFixture，使用现有 publisher 发布相同的 g1/g2 模型，实际读取并 revalidate registry view；先断言真实 receipt.binding 等于新 config 且不同于已注册域，再观察 completion 拒绝。生产身份校验没有放宽或收紧。具体差异和原错误假设保留在 [fixture repair](fixture-repair-v1/EXPLANATION.md)、[独立补充审阅](reviews/fixture-addendum/C6_FOREIGN_OWNER_FIXTURE_ADDENDUM_20261221_ZH.md)。这些测试中的 fixture signer 是可信测试输入，不能声称生产发行服务已经存在。

### JUnit 原件缺口

**首轮 native JUnit 在独立捕获前被第二轮覆盖，原件不可恢复。** 不能把后生成 XML 冒充它。本包没有重建首轮 XML；首轮完整 stdout、原 START/RESULT、自动 retry 与日志行号仍可核对。

第二轮 [native-junit.xml](gate-attempt2/native-junit.xml) 672 B，SHA256 `3ef631c962068fed15c29d50f3ea410207f500b00dc64c054318b0413adbb759`，其 UUID 与真实 run ID 相同。原生 XML 只列一个已执行用例，不包含日志中的 88 个 deselected/ignored 项。

[CASE_LEDGER_DERIVED_FROM_LOG_V1.json](CASE_LEDGER_DERIVED_FROM_LOG_V1.json) 由 [可重跑的纯日志解析器](derive_case_ledger_v1.py) 生成，schema 明确 DERIVED_FROM_LOG；每项保留原日志、原 SHA、run ID、源码 manifest 和行号。它核对两轮生产字节相同、原两次失败 attempt、唯一被替换的失败 case、第二轮原生 XML 和 85 个最后 PASS；不是独立功能测试，也不是原生 JUnit。证据缺口在 [JUNIT_REPORT_STATUS_V1.json](JUNIT_REPORT_STATUS_V1.json) 明确记录。

## 5. 六项新增功能检查的范围

1. 实际 blocking worker 已进入时，同一 registered owner 真实 execute 成功；释放 worker 后实际 fit→complete→C4 publish/coldload→C5 adopt，后续 g3 forward 的 action logits 改变。
2. 丢弃已启动 compute Future 后，新 detached prepare 和旧 registered fit 仍 Busy，直到实际 worker 退出；owner 继续 execute。随后无参数变化的结果能回收原 exact members/moments。
3. 期间旧来源或新来源撤回、epoch 变化、实际冷重开、不同文件对和真实不同 artifact 域，都不能使旧 completion 被接受。
4. 拟合等待期间实际采用另一 g3，旧计算完成后得到 RetiredG2，而非重新覆盖。
5. 真实来源 worker read 阶段取消 prepare/complete，consumer 关闭且没有新增 durable history。
6. 持有 work/worker/result 的受控延迟都计入同一预算，不能靠完成时传入新 now 来重置。

worker tracing observer 使用有界暂停来证明已经进入实际工作闭包，区别于只排队。这个证据说明生命周期与借用已分离；**没有证明数值指令和推理指令在同一时刻持续执行，更没有测训练吞吐/加速比**。

同一 namespace 旧 worker 仍运行时，重开 owner 后再发起新 prepare 并观察 Busy 的独立子场景尚未单列实测。Weak/owned permit 逻辑经过静审，但不把这项额外覆盖说成 PASS。[原独立静审](reviews/C6_INDEPENDENT_STATIC_REVIEW_20261221_ZH.md)保留这个边界。

## 6. 格式化、环境与后续限制

Clippy 去掉 C6 prefix helper 两处同类型 `.into()`；测试增加准确参数名注释；rustfmt 只格式化新生产/测试模块。Clippy 顺带改动的 compaction_checkpoint_host 两处等价 PoisonError 闭包已原字保存后恢复 baseline，不把无关改动混入本补丁。见 [限定修复说明](fix-attempt1/SCOPED_FIX_REVIEW.json)、[实际 Clippy diff](fix-attempt1/ACTUAL_FIX_DIFF.patch)、[最终相对已测 V2 的机械 diff](final-source-v1/TESTED_V2_TO_FINAL.patch)。按 AGENTS，机械 fix/fmt 后未重复功能测试；最终 diff --check exit 0。

初期曾观察 Cargo 包缓存等待，诊断保留在 [缓存记录](CACHE_LOCK_DIAGNOSTIC_V1.json)。随后原作业实际进入编译并完成；没有取消它、修改另一任务或绕过锁，也没有启动私有 CARGO_HOME 的重试。完整构建耗时含环境等待和编译，不能当纯训练时间；日志中的依赖 warning 保留，没有扩散修改无关库。

本次实际平台是 macOS / Apple Silicon；未新增 Linux、Windows 或多机门槛。测试中“原始 g1→实际 g2→g3”有限代关系和旧授权范围保持。跨进程总配额、持久数值任务恢复、g3→g4 source/owner/restore 接线、广泛任务质量以及总体训练收益仍属后续独立目标，不能由本补丁的同 owner 并行与 85 个用例推出。
