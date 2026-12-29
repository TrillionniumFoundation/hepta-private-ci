# LEARN-241 · 首次提交后的进程重开

**[已验证]** 独立开发机、两个受控文件日志及各自的文件见证。新用例先成功写入一个 V2 Memory 槽，然后只退出本测试自己创建的进程。重开时以原始持久化对象和调用方原计划为输入。未获选择时不继续。重新选择后，只向仍空的 Sparse 槽执行一次。两槽均已提交后再开，返回 Complete，未再次编码或派发。随后真实调用已有继续和退役接口，复核下一请求与历史读取。仅测试合成输入，沿用记录端口，权能保持 DENY_ALL。

## 受测版本

| 项目 | 标识 |
|---|---|
| 已发布父本 | cbd4479155b0f4764e1f4eb461e457acc359763e，由项目方提供提交映射 |
| 236 树 | f8dd8759ea8eb4f6b4f87538db07ed143267f8ef |
| 草稿树 | 6d06d47f16741ed0ebc31a5e0dfca23ea246cde8 |
| 实际受测树 | 3e6da5f116b04301ac0480bc17b8f6dd3f9ba1d7 |
| initialization.patch | 19,260 字节，SHA-256 b565299d587bc7616de751e8b8276be95f52faf2ecb3ebaad2f10dfcb220c712 |
| Cargo 锁定依赖 | 三项 Chain 库均为 878b8f9bbdd03b642ff9745283126232fa83210e，离线解析 1,533 包 |

五份可提交源码全部在 codex-rs/hepta-neuron/src/，对象与路径见 target.json。正式库增加 CellFrontierLinkV1 的 initialize_one_if_selected 方法及 CellInitializationProgressV1 类型，在 cell_population.rs 和 lib.rs 公开导出。现有协调、V1/V2 编码、学习提案和主机默认调用不变。旧 successor 测试只多注册一个测试模块。public_api.rs 是树外的编译探针，确认下游可从公共路径显式调用该方法。

## 接口合同及局部推导

**[已实现]** 仅接受已固定的首步完整计划，顺序与全部消费端槽位一致。来源需全部当前。每个已提交槽必须是修订 1 且有检查点，须通过当前见证及完整语义请求复核。其余槽须全部为修订 0 且无检查点。消费端若有未完成的推理入账则返回 InferencePending。首次启动与重新打开必须指向同一对原始独占 owner 和对应独立见证。主机保管真实授权、版本选择、未提交的计划后缀、时钟与预算，控制端负责当次租约和期限。

**[理论可行]** 在上述稳定前提下，设 n 为计划长度，k 为已见证的精确首提交前缀长度。一次成功的显式选择只在 k 小于 n 时进入第 k 槽的原生 step，成功后该槽从修订 0 到修订 1，下一次从日志重新算得 k+1。k 等于 n 时不调用选择和执行端，直接报告 Complete。丢失上次调用返回值不改变 k。后续正常执行使修订超过 1 时，初始化返回 Hold。提案、外部批准及权重布署不适用这条推导。遇到未决或不确定持久化应由原 owner 恢复或查询原回执。在没有可确认终态时保持未决。

## 分母与状态

| 新用例 | 启动数 | 主断言 |
|---|---:|---|
| resume | 13 | 第一槽独立落盘，拒选不变，再次选择只写第二槽，重开不重复执行。继续、推进、消费、停用、退役和历史查验 |
| retired | 4 | 第一槽提交后来源被撤销。重开后不能执行第二槽或普通下一步，状态保持 Hold |
| pending | 4 | 第一槽提交，第二槽由已有 deferred 接口仅记入待处理。重开仍为 InferencePending，无重复派发 |

21 次进程启动的计量来自定向用例的父测试输出。四次提交后测试子进程调用 process::exit(0)，在进程仍持有 owner 时结束。父测试校验专用阶段标记、退出状态和本次未返回 Rust 测试汇总，未向后续进程传递业务回执、槽号或 owner。其余 17 次各有一条成功的子进程测试汇总。六次只读阶段比较整个夹具目录前后文件名与字节。所有上述细节由已固定的测试源码断言支持，归档保存父测试标记。没有对现有服务、其他作业或进程发送信号。

**[已验证]** 原生整包 377/377，7 个目标，零跳过、零重试，逐测试目标和完整名称与既有 374 项对齐。定向 23/23，另跳 333 项库测试，已包含在整包中。227 协调器旧用例、236 V2 后继原例以及上游 15 项 V2 与类型历史测试均保留。定向输出另有 220、224、236 的 11、13、9 步复验。消费值 10,824,010 受 Rust 断言与整数复算支持，日志没有另行导出原检查点。未重复计数上述阶段或子进程。

**[未解决 / 纯概念]** 第一槽已提交而第二槽从未提交时，来源先退役，现有 reconcile_one 不替主机销毁未初始化槽。本次在该情形保持停用。无断电、文件系统丢失、帧内中断、推理终态缺失后的成功读回、双机原子提交、真实客户授权、训练或收益证明。Complete 仅表明首步已提交，资格与依赖当前性仍需逐次核验。

## 离线复算与存量证据

    sha256sum -c SHA256SUMS
    python3 -IBO verify.py | cmp - verified.json
    python3 -IBO tests.py

所有 zb64 按 Base64、zlib、JSON 顺序解码。entries 和 base 保存目录祖先图及父树的原始改动文件。submitted 是格式化前输入，formatted-b 是实际回传源码。v2 为父树相关参考源，CLI 单列核对。before 是 236 整包全名记录。checks-b、complete-b 和 receipt.json 保存其余投影。可重算草稿与验收树、文件及差异、输出长度、完整命令、逐测试名称和进程标记。路径、运行 ID 和部分依赖诊断摘录已脱敏，原始整件 SHA-256 仅按同源回执核对，不可由脱敏副本重新导出。二进制仅留摘要及长度。离线复核不调用主机。

实测采用独立磁盘副本和独立构建目录。未使用共享内存目录和其他目标缓存。源码按 230、234、236、受测树逐级重建并按索引检查全部物化文件。目标索引 23,253 条，物化 23,016，保留 research 与 experiments 下 237 个仅索引项。它们未参与原文核对。受测树及锁与 CLI 共核四次。九个子命令和外层均成功，构建、严格包内与常规含依赖 Clippy、rustfmt 通过。just fmt 额外改动四件历史 bridge 格式，仅在临时副本恢复，编译前已还原。just fix 没有差异。保留 imbl 补丁未使用、依赖 len_without_is_empty 和稳定 rustfmt 不采用 imports_granularity 的提示。未运行 Bazel。

本地离线校验器首次自测沿用旧分母，未能对新摘要制造预期的不一致。改为从 377 项的汇总中删除一项后，8 个自测均通过。该修订不影响原生回执。

## 原生复验

在干净、独立的 236 索引副本根目录运行，需要配好与原锁一致的私有离线依赖缓存。指定绝对路径 `BUNDLE` 和 `PRIVATE` 分别为本包和独立工作目录。外部编译单元只验证接口可被其他 crate 调用。以下复现测试与 lint，整库格式工具可能改写无关文件，未包含其写入步骤。

```bash
set -eu
test "$(git write-tree --missing-ok)" = f8dd8759ea8eb4f6b4f87538db07ed143267f8ef
git apply --check --index "$BUNDLE/initialization.patch"
git apply --index "$BUNDLE/initialization.patch"
test "$(git write-tree --missing-ok)" = 3e6da5f116b04301ac0480bc17b8f6dd3f9ba1d7
export CARGO_HOME="$PRIVATE/cargo" CARGO_TARGET_DIR="$PRIVATE/artifacts"
export CARGO_NET_OFFLINE=true CARGO_BUILD_JOBS=2 NEXTEST_TEST_THREADS=1
export CARGO_INCREMENTAL=0 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0
export RUSTUP_TOOLCHAIN=1.96.0 GIT_NO_LAZY_FETCH=1 GIT_ALLOW_PROTOCOL=file
cd codex-rs
cargo build --locked --offline -p codex-hepta-neuron --lib
rustc --edition=2024 --crate-name hepta_link_consumer --crate-type=lib --emit=metadata \
  --extern "codex_hepta_neuron=$CARGO_TARGET_DIR/debug/libcodex_hepta_neuron.rlib" \
  -L "dependency=$CARGO_TARGET_DIR/debug/deps" -D warnings \
  -o "$PRIVATE/consumer.rmeta" "$BUNDLE/public_api.rs"
just test --locked --retries 0 -p codex-hepta-neuron --lib --success-output final -E 'test(/^cell_journal::tests::temporal::mixed::/) | test(/^cell_journal::tests::temporal::v2::/) | test(=cell_journal::tests::temporal::typed_trace_cold_reopen_replays_without_model_and_next_encoder_consumes_state) | test(=cell::tests::updates_are_next_generation_bounded_candidates_and_do_not_mutate_live_state)'
just test --locked --retries 0 -p codex-hepta-neuron
just clippy --locked -p codex-hepta-neuron --no-deps -- -D warnings
just clippy --locked -p codex-hepta-neuron
rustfmt --check --edition 2024 hepta-neuron/src/{cell_population,cell_population_coordination,cell_temporal_v2_initialization_tests,cell_temporal_v2_successor_tests,lib}.rs
```
