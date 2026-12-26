# SequenceReader → Agentd 持久消费链验收

本片把真实 SequenceReader 的持久 Cell 输出接入普通 Agentd 的规范准备与评分消费路径。基线为 `8e2af71d0399ab66a8505cb26529a4353899bae7`；冻结 28 个源码、构建配置和锁文件身份，其中 MODULE.bazel.lock 与父版相同，实际 Git 改动为 27 路径（15 个既存文件、12 个新文件）。neuron/CJ04、config.rs、runtime.rs 均未改动，也没有新增 Agentd → worker-host 普通反向依赖。

## 实际验证

| 阶段 | 版本 | 结果 | job |
| --- | --- | --- | --- |
| Reader 首次编译 | V2 | exit 101，零测试执行；fixture 时钟闭包推断为 i32 | 1a2a2835308-d253-124e6 |
| Reader 集成 | V3 | 4/4 PASS，0 skipped | 1a2a28dfd04-d253-12639 |
| Agentd 定向首次编译 | V3 | exit 101，零测试执行；既有测试仍导入旧结果类型名 | 1a2a28f1104-d253-1265e |
| Agentd 定向 | V4 | 17/17 PASS，327 项按过滤或默认规则跳过 | 1a2a29214f8-d253-126b3 |
| 两个受影响 crate | V4 | 529/529 PASS，6 skipped | 1a2a296053b-d253-12737 |
| scoped just fix | 后处理 | exit 0 | 1a2a2a07a6d-d253-12844 |
| just fmt / diff-check | 最终 | 均 exit 0 | 1a2a2a53b65-d253-128c9 |

完整日志逐条计数为 Agentd 338、worker-host 191，共 529。定向用例也包含在完整测试中，不能相加后声称更多独立测试。新增行为用例是四项 Reader 集成和一项许可生命周期测试，共五项。

V1 在首次 Rust 前静态补回 FixedQ32 import，未运行 Rust。V2→V3 仅把固定时钟改为 `11_u64`；V3→V4 仅同步既有 selected-evaluation 测试的导入和返回类型名，断言与生产逻辑不变。所有失败源、完整日志和版本身份保留。

实际使用 Rust 1.96.0、单 Cargo 构建并发、两个测试线程。完整测试总耗时 636.05 秒，其中 nextest 执行 258.87 秒。最终格式化之后没有再运行 Rust 测试。Pocket4 的重 Rust / 共享 target 已在最后 formatter authoritative terminal exit 0 后正式交接；之后只有读取、静态核对和打包。

## 产品调用链

`AgentdSequenceCellOwnersV1` 显式持有原 population、Reader/provider/readout、普通 control、固定 context/step、独立打开的原 attempt 文件、资源样本、原 Cell 时钟及 scorer。`AgentdSequenceCellStageV1` 构造时核对单 Sparse 槽定义、runtime tuple、scope/NDU、observation 字节、source frontier、head 和宽度，不创建来源 admission、assignment、reservation 或效果 grant。

state 已实际使用的 `prepare_cell_for_run_start` 现在也是受检查的宿主准备 API。它绑定 record/request 的 run、objective、epoch、generation、agent authentication scope、principal 和 admission profile；返回外部不可构造、反序列化或修改字段的 `AgentdPreparedCellRunV1`，只提供只读访问。原 state 的认证、固定 scope、后置 currentness 和 V3 产品认证保持原位。

原 permit 所在 blocking worker 创建线程绑定、single-use、!Send 的 `AgentdCellStageExecutionV1`。令牌继承原 overall deadline，在该 worker 内驱动原 owner future；没有内部 timeout 丢弃仍在运行的 future。请求外层超时后，原 worker 继续持有许可，原 future 返回后拒绝晚到的成功结果。

Reader stage 实际复用 `prepare_deferred_step → dispatch_prepared_cell → recover_cell_step`：fresh expired 不派发，pending/uncertain 只读原事务，attempt 文件只移动一次。共同 `AgentdCellStepBindingV1` 保留原完整 input/template/step；finish 使用拒绝新编码的 encoder 要求同一 population 的精确 Replayed receipt，再核对当前 independently witnessed checkpoint。随后真实 scorer 产生新的 request/product，身份、候选、assignment、特征和 runtime commitment 检查继续成立。Agentd 消费返回的策略/profile，沿已有上下文与独立 evaluator 路径继续。

## 已实测的关键性质

- 真实 Rust Q24 Reader 输出 `[10_485_760, 0, 0, 0, 0]`；activation 进入实际评分，改变消费的 confidence，并在显式独立 evaluator fixture 下到达准备 Ready。
- 原文件冷重开后，checkpoint/策略及持久文件一致，执行计数仍为 1；保持真实 issuer socket 可用但没有第二次接触。
- 丢失 issuer 结果后，原 40 字节 attempt fence 和 pending 保留；冷重试不重派发、不评分、不修改原文件。
- 来源/context/definition，以及 record/scope/profile/expiry 替换在 owner 派发前拒绝。
- 真实阻塞 backend fixture：外层 timeout 后第二工作 Busy，原 backend 返回后才恢复 permit。结论限于原 owner future / 该阻塞 fixture 返回前；保守 unknown/readback 保持原含义，不代表所有外部硬件已物理停止。
- 既有 snapshot/candidate/NDU/template、固定 scope、过期恢复、generation/fence、A/B 选择和后置签名评估回归均通过。

## 资格范围

准备 API 不签发或认证 RunStart，不授予 V3 Intuition admission、来源资格或效果权限。模型、来源、issuer、时钟、scorer/evaluator 材料都是明确的 fixture；Generator/Observer 产品证据没有被称为生产合格。本片没有配置默认 daemon provider，没有扩展 MEM 多槽消费。

执行的是已有 executable-bound Rust Q24 Reader，不是新编译的 HIA 模型或科学/holdout 实验。冷恢复是在同一测试进程中重开原文件，不能泛称已覆盖独立进程崩溃、断电或所有平台。

完整测试沿用已批准的原 P1 CLI fixture：1,456,851,760 B，SHA-256 `e5fef817e6a4e65aeaa8134a706d78d5fc980c549ba98241b6ebd8d1812a96aa`，路径为 `/home/alex/work/cell-fcf2-canary-target-20261223/debug/codex`。该 CLI 使用旧 Matrix 0.19.1 锁构建；本轮 Agentd/worker-host 使用冻结的新 Matrix 0.20.1 锁，没有声称新 CLI 已重新构建。

## 自动修复、最终身份和独立审查

交付范围内的 `just fix` 只删除五个未使用的测试 fixture import，其余 27 个源/锁在 fmt 前逐字节不变。范围外 compaction_checkpoint_host.rs、objective_runtime.rs 的自动改动保存了前后内容/diff，并已恢复父版。见 AUTOFIX_STATIC_REVIEW.json 和 UNRELATED_AUTOFIX.json。

最终静态独立审查为 STATIC_GO_WITH_LIMITS：28 个文件的 bytes/SHA 全部匹配；生产/导出差异仅排版、逗号和排序，binding、receipt、replay、scorer、permit、deadline 没有语义漂移。见 FINAL_STATIC_REVIEW.md，3,067 B，SHA-256 `b1444ec415ecdcfb8aff427060c953d785a457c5594993491aae27a3f61c808e`。审查没有运行测试。

- FINAL_SOURCE.json：8,329 B；SHA-256 `a372f5fa6c0cf1b13a006a6dcca07741353e32fcd0d2cfcca80461759bfb6314`。
- FINAL_SOURCE.tar.gz：378,130 B；SHA-256 `856004cea8734322c833d843c10a4c50905721ddef212ba616ce149340f0b56d`。
- POST_FORMAT.patch：78,573 B；SHA-256 `f5491c6a02f3d80d7b7439c7b1b8cd5b0a06b69f64a0bdb3284104651451a1b4`。已由本地测试 V4 与最终源重新生成并核对，未依赖对格式化的口头判断。
- Cargo.lock：SHA-256 `9351a61a3b88f79c769dfa0d399bfc4e7c5327c252142d59d1be2a6e1ae14e59`。
- MODULE.bazel.lock：SHA-256 `9f1c1cdb21c7961e290c63ef17a4297eb17925583f824878a86b38cc46a1947a`。

本地 final-source/ 是发布字节，source/ 保留测试 V4 字节。完整 cargo metadata 离线解析、just bazel-lock-update 和固定 buildifier 版本检查也成功；这不等于 Bazel 测试或远端 CI 已通过。

## 证据和重现

Pocket4 原始目录为 `/home/alex/work/cell-fcf2-sequence-agentd-evidence-20261223`。完整归档及外部回执记录大小/SHA，RAW_BUNDLE_CONTENTS.json 给出逐文件内容清单。保留冻结源、首次失败、全部 stdout/stderr、authoritative terminal 回执、修复/格式化日志、前后源码、最终 patch、静态审查和环境恢复记录。原包含私有宿主路径，按私有证据保存。

本地环境曾在本片 Rust 执行前丢失任务目录；通过保留缓存重建为明确的新草稿后远端冻结，没有冒称未记录草稿的旧身份。h 通道中断后只读核实原 freeze job，再恢复执行，没有重复启动不确定作业。

在固定 parent 上覆盖 SOURCE_V4_BEFORE_TEST.tar.gz，满足 Rust 1.96.0、nextest 和 native terminal CLI 前置后，原命令为：

```sh
just test -p codex-hepta-infer-worker-host --test sequence_agentd --test-threads 2
just test -p codex-hepta-agentd -E 'test(intelligence_product::deadline::tests) | test(intelligence_product::tests::selected_evaluation) | test(intelligence_product::tests::cell) | test(canonical_runner_uses_the_durable_running_generation_and_fence)' --test-threads 2
just test -p codex-hepta-agentd -p codex-hepta-infer-worker-host --test-threads 2
just fix -p codex-hepta-agentd -p codex-hepta-infer-worker-host
just fmt
```

本片完成的是受检查持久消费链的功能接入；生产 scorer 资格、默认 provider 安装、更多 Cell 类型及更广泛的自改进结论仍需要各自的实际证据。

## 发布记录

发布由主代理完成：fix 分支通过一次带 lease 的发布落在 commit `17d4b6a3626680597c9a4161ef5f53a132971a5f`，tree `012da4d9b9a478364a2ef6adc76a53a1f8b59abf`。主代理报告已独立核对父版 16 个 Git blob 与最终 27 个 Git blob，未覆盖未变的 MODULE.bazel.lock。本子代理没有执行 push。发布核对信息来源和边界见 PUBLICATION_ACKNOWLEDGEMENT.json。
