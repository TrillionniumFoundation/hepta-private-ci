# LEARN-01 · 受控 Temporal 后继与 Sparse 协同回放

**本次只增加三个 Rust 测试和测试表构造参数。** 未改变默认入口、权限、生产代码、Cargo/Bazel 锁，也未提交。目标取自私仓 `research/cell_system_review_20261229/BLOCKERS.md` 的 LEARN-01。结果覆盖七槽表中的 Memory 与 Learning 两个槽，其余五槽保留在表内。原有两个 mixed 回归继续单独运行。

## 对象与范围

| 基础 | 原树 | 应用同一补丁后的树 | 本次原生运行 |
| --- | --- | --- | --- |
| 私仓 `caa241095262e045e09579f432bddcd15f311e22` | `6a2e4d0d16f4e5fb5685f8885a53eba2cc39801f` | `0b0e0161a5ee46665c97ff815ad3bea5cce6be98` | 仅重建树 |
| 加入既有 95 项变更的独立联合副本 | `ed62f18655b19db2396a84e7f7caa9297d9fb2e7` | `6020fe84ee6d449de3507cdec130cfc91ba94a25` | 两次各 7 通过、325 未选 |

补丁 `successor.patch` 共 16,159 字节，SHA-256 为 `5006412219b868488bf76a122ae48c127e8c329b9ee3c68ec44f5ba1304da3d5`。改动 `codex-rs/hepta-neuron/src/cell_mixed_journal_tests.rs`，新增相邻 `cell_mixed_successor_tests.rs`。前者保留原 run1 与默认表构造，专供新测试选择 run2 和替换 Memory 定义。后者仅由测试模块引入。两树均有同一组 25 个 typed 源对象。原 348 项的历史运行不能代入本次计数。

## 源码与证据分级

* **[已实现]** 在上述 crate 的 `cell_population.rs` 第 68、130、202、215 行，现有接口依次可按完整表打开、经原控制端口执行、用见证读取分区当前提交、显式重置来源。第 215 行接口仅处理来源失效。第 202 行接口经 `cell_journal_export.rs` 第 57 行核对原请求、当前数值状态、原决策、共享帧与独立文件见证。已被覆盖的旧提交仍可逐操作重放，但不能凭旧请求读到更新的检查点。
* **[已验证]** 新增三个用例均沿用原 `CellPopulationRunV1`、角色绑定、文件日志、独立文件见证、编码器及 `BothControls`。原有 `RecordedModel` 和 `RecordedControl` 是受控测试端口。控制端口不连接真实模型、第三方或付费服务。所有成功决策与新角色描述均检查 `DENY_ALL`。未启动训练、推理基准或任何授权程序。
* **[理论可行]** 以配对间隔作为一次性的半保留时间，可以为本测试的离散递推定义唯一的正时间常数。由 `temporal_trace.rs` 的关系 `x'=(τx+Δd)/(τ+Δ)`，在 `d=0` 时取 `τ=Δ>0` 得到连续值一半，原生整数除法向零截断。本例的 Q24 值可整除。跨槽延迟能否代表有价值的记忆跨度仍待独立证据。
* **[未解决 / 纯概念]** 私仓的 `cell_update.rs` 第 68 至 70 行仍默认 Sparse。联合父树按 Rust 文件名词法查找，`propose_cell_update` 只有该定义、`lib.rs` 第 134 行导出及 `cell_tests.rs` 第 459、471、483 行测试调用。六个关联类型或函数的文件与行号见 `read.json`。检索不等同于完备调用图。未将 Temporal 伪装成 Sparse，也未伪造信用或训练实绩。新测试没有通过通用学习所有者接收参数。异质历史查询、专用模型迁移、真实授权撤回、受控外的宿主采纳及跨任务质量仍未证明。

## 三条新增观察

1. `witnessed_mixed_delay_survives_reopen_and_only_changes_a_fresh_run` 用已提交的 Memory 时间 10 与 Sparse Plasticity 时间 40 微秒构成固定对。两次当前读要求同一日志头、共享帧、来源、原操作及各自的当前检查点。两者各有自己的分区数值摘要。按二者时间差产生测试专用二进制提案，绑定配置摘要、生成号、父端两张回执及共享锚，落盘后重新读取。接收端再次从原见证计算预期字节，并要求完整相等。旧运行无法用替换表重开。新运行仅把 Memory 生成号从 1 改到 2，时间常数从 10 改到 30，保留权重标识，全表从空检查点开始。没有复制旧状态。两个运行分别用相同驱动从 4 到 0，经过 30 微秒分别留下 1 与 2。关闭所有者、丢弃端口并重开，两边先重放旧操作，编码与分派计数为零。第 3 次 Memory 操作从刚恢复的状态取得 `[0,Q]`、`[0,2Q]`，其中 `Q=2^24`。此后再次重开及重放不增加调用。全程同一测试进程内重建所有者。
2. `same_delay_holds_and_a_superseded_sparse_peer_cannot_supply_the_pair` 在时间差仍等于原常数时保持；Sparse 后续提交后，旧查询按原生 `CommitConflict` 停止。取新合法查询也不能使旧提案成为相应的新提案。
3. `a_source_reset_separates_history_from_a_fresh_mixed_proposal` 走原 `reset_at_frontier`，写入者代次 2 持久化后重开，原检查点清空，旧提案无法由当前查询支持。Memory 单独推进来源时由测试适配器报 `StaleSource`，等 Sparse 同样重置、两者均有新提交后，即使观察间隔同为 30，旧包也不能作为新来源提案。此处只验证新包被只读适配器认回，未在新来源下再启动后继。来源重置不代表任务方撤回许可。

## 复跑与范围

项目预配 Rust 1.96.0、just 1.58.0、cargo-nextest，已备妥的本地依赖副本。使用独立可写检出和私有编译目录，确保 Git 索引为上述联合父树，环境变量 `PATCH` 指向本包内补丁，`PRIVATE` 指向隔离目录。下列命令从独立仓库根执行。不要应用到已封存树。

```bash
set -eu
test "$(git write-tree)" = ed62f18655b19db2396a84e7f7caa9297d9fb2e7
git apply --check "$PATCH"
git apply --index "$PATCH"
test "$(git write-tree)" = 6020fe84ee6d449de3507cdec130cfc91ba94a25
export CARGO_HOME="$PRIVATE/cargo" CARGO_TARGET_DIR="$PRIVATE/artifacts"
export CARGO_NET_OFFLINE=true CARGO_BUILD_JOBS=2 NEXTEST_TEST_THREADS=2
export CARGO_INCREMENTAL=0 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0
export RUSTUP_TOOLCHAIN=1.96.0 GIT_NO_LAZY_FETCH=1 GIT_ALLOW_PROTOCOL=file
cd codex-rs
rustfmt --check --edition 2024 hepta-neuron/src/cell_mixed_journal_tests.rs hepta-neuron/src/cell_mixed_successor_tests.rs
just test --locked --retries 0 -p codex-hepta-neuron --lib -E 'test(/^cell_journal::tests::temporal::mixed::/) | test(=cell_journal::tests::temporal::typed_trace_cold_reopen_replays_without_model_and_next_encoder_consumes_state) | test(=cell::tests::updates_are_next_generation_bounded_candidates_and_do_not_mutate_live_state)'
just clippy --locked -p codex-hepta-neuron --no-deps -- -D warnings
just clippy --locked -p codex-hepta-neuron
```

**留痕。** `prior` 首次重复传 `--no-fail-fast`，包装器本已添加该标记，退出 2，无测试。修正后旧 mixed 两项均过。第一次 `just fmt` 返回 0，但对联合树相对于历史 HEAD 的格式化还触及四个无关 bridge 文件，范围保护报错退出 1。仅在独立副本恢复这四项，逐项比对原 Git 对象，并在最终格式化中同样排除它们。早期 `lint1` 读取 Git 历史失败，未进入 lint。中间树两版各验证 6 项；`n3` 内层 6 项通过，随后依赖也纳入 `-D warnings`，因原 `hepta-infer-core/src/sequence_feature_v3.rs:385` 的 `len_without_is_empty` 退出 101。最终树 `n4` 和 `final7` 退出均为 0，包自身 `--no-deps -D warnings`、常规含依赖 Clippy、两文件 rustfmt 均为 0。常规依赖检查仍有此警告，稳定版 rustfmt 忽略仅 nightly 支持的 imports_granularity 选项，Cargo 还报告已有 imbl 补丁未用。没有宣称含依赖全严格通过。两次同树回放不增加测试分母。

## 离线复核

```bash
sha256sum -c SHA256SUMS
python3 -IBO verify.py
python3 -IBO tests.py
python3 -IBO verify.py --sources ../new211
```

前三条只用本包。最后一条可选，传包含原 25 件的根目录后额外重算逐文件字节、Git 对象与补丁原文件上下文，`verified.json` 记录此次完整路径的输出。默认以 `typed.tsv` 和 `trees.zb64` 的目录对象证明核对两棵旧树和补丁后两棵新树，重建新增文件；默认没有原文件全文，修改文件的前后对象以补丁索引及原生记录为准。`jobs.json` 是执行器状态、命令及日志摘要的受控投影，`read.json` 去除了绝对路径和运行 ID 等字段，保留原日志的长度与 SHA-256 供对照，依赖诊断还省略构建列表和源码行。离线核验不能独立重算未交付的原始日志，也不提供独立第三方见证。
