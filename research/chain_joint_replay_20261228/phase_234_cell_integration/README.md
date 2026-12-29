# LEARN-234 · 在共同树上复测双端 Cell 协调

**[已验证]** 新树上 `codex-hepta-neuron` 的七个 nextest 目标合计 373/373，通过 373，跳过 0，重试 0。另取其中 12 项开启成功输出，复核原 11 步和 13 步的跨进程用例。正式库可单独编译，下游编译单元从公共路径调用 `CellFrontierLinkV1::attach` 和 `progress`。没有更改新的派发入口、资格门槛、权限或默认启用行为。

## 源码身份

| 项目 | 身份 |
|---|---|
| 迁移来源 | 私仓 `8a3094c0a3bc4ab729c7f965532372b131105ee4`，旧联合树 `9f07bc10bfb2271c1e3b429d4cf1e93d669ae8bc` |
| 新上游 | `cd2470e2dd81a8bdbd3ebbc26a2d49e86093b3c7` |
| 实际补丁父树 | 230 联合索引 `b6545861b4da8a28b4b35a58fe6f2b906acb75c9`，包括已有联合改动和 population CLI 修复 |
| 受测树 | `a1d2eb92e5bf3c27d5fc936ae40a6d84cb323ec6`。按树验收，未将后续可能产生的提交算入实测。 |
| 相对 230 的补丁 | `combined.patch`，64,869 字节，SHA-256 `8bc710b2852cc8eccf65b5170b15897f6812a975786a59e714c5d7efebc99221` |
| 依赖 | Cargo 离线锁定，共解析 1,533 包。三个 Chain 包 `trnm-crypto-primitives`、`trnm-protocol`、`trnm-release-bundle` 都钉在 `878b8f9bbdd03b642ff9745283126232fa83210e`。未运行 Bazel。 |

八份可提交的完整源文件已按文件名平铺，路径均在 `codex-rs/hepta-neuron/src/`，以 `target.json` 的 `paths` 为准。`public_api.rs` 只用作外部编译探针，不属于目标树。补丁将四个历史增量合并，改四件、新增四件。除 `lib.rs` 外七件与历史末版字节相同。此次上游的十个 neuron 源路径仅有 `lib.rs` 与迁移相交。它保留 Temporal V2 的模块和类型，在新上游版本只增加三行旧接口导出。

实测采用 230 的私有隔离副本。父树索引 23,247 项，完整物化 23,010 项。目标索引 23,251 项，完整物化 23,014 项。未物化的 237 项是 `research/` 与 `experiments/` 的索引元数据。运行器在独立副本通过 `git write-tree --missing-ok` 和按索引检查所有已物化项的模式及 Git 对象，原树和目标树分别核对 1、5 次。预检只读索引独立重算父目录图。缺件未作原文复核。基线保留现有业务 CLI，原有 population 入口的稳定输出和显式拒绝两个测试均在本次 373 项中。

## 分母与作用域

| 目标 | 通过 |
|---|---:|
| neuron 库 | 352 |
| hepta-cell-population 二进制 | 2 |
| hcsn_pen_phase | 4 |
| hcsn_qvi_golden | 4 |
| hcsn_qvi_trained_predictions | 1 |
| hcsn_shadow_readout | 7 |
| plasticity_allocation_probe | 3 |

* 12 项定向测试包含迁移的 8 项和原有 4 项，未选择 340 项库内测试。完整运行已含这 12 项，未重复计数。只在定向运行取到完整的成功阶段标记。
* 其中 220 的独立进程用例核 11 个有序阶段，224 的用例核 13 个，均由各父测试逐步启动并确认子进程的精确选择和通过。224 的五个只读阶段比较夹具目录的文件名和字节。两个不同文件 owner 按显式策略协调。来源端部分重置和消费端尚未完成时不执行新请求，退役按计划每次一步，收敛后在独立测试流程接纳新来源。历史回放与当前性分别核对。受控端口保持 `DENY_ALL`。
* 另有 15 个上游 V2 及类型化历史用例。验证器从五份上游源码提取准确测试名，与整包逐条对齐，包含 V2 的数值状态、冷开、混合检查点和历史读取。原 216 学习夹具仍然用 Temporal V1 和 Sparse。没有据此推断 V2 已接入学习提案或执行角色。

**[已实现]** 227 原生协调接口继续保留。受信任的槽位、依赖关系、前沿、代次和选择检查由宿主明确提供。正式库没有新增默认调用点。**[理论可行]** 在两端独占、来源保持退役、重置成功且宿主持续推进的条件下，剩余消费后缀长度每次减少一。**[未解决 / 纯概念]** 跨机授权、双日志原子提交、写入中断恢复、真实用户采用、训练收益与生产启动均不由本次验证。受控流程使用既有测试记录端口，未发起训练、模型评测或新分片任务。

## 离线复核

```bash
sha256sum -c SHA256SUMS
python3 -IBO verify.py | cmp - verified.json
python3 -IBO tests.py
```

此包只适用于私有研究归档。`history.zb64` 含四个旧补丁、原发布映射和旧目录对象。验证器重建旧树的四步变化，核对发布记录和每个路径。提交回读来自存量记录，不在线验证托管服务。`base.zb64`、`entries.zb64` 和 `current.zb64` 提供新父本、重算新根所需目录和相关上游源码。离线重算八件的完整字节、规范差异与根，CLI 另以受测端五次路径解析、Git 对象和文件 SHA-256 为准。

`checks.zb64`、`complete.zb64` 为压缩后的脱敏日志及实参。`jobs.json` 保留调度终态、各命令退出、采样、路径身份与原始日志摘要。原日志的主机路径、运行编号和依赖诊断摘录未交付，不能还原这些被删去的字节。`verified.json` 中 `sorted_roster_sha256` 按“目标名、制表符、完整测试名”排序，每行以换行结束。脱敏全包日志可重算全部 373 个组合。编译产物只留元数据，跨环境未要求同字节。

原生运行使用离线依赖和私有 RAM 副本，Rust 1.96.0、just 1.58.0、构建并行 2、nextest 单线程。共享内存文件系统和系统可用内存最低采样为 44.87 GiB、82.17 GiB。采样不构成全过程下界。结束时已释放本轮 RAM 目录。九条子命令均退出 0。保留 imbl 补丁未使用、依赖的 `len_without_is_empty` 和稳定 rustfmt 忽略 `imports_granularity` 提示。整库 `just fmt` 改动了四件范围外的 bridge 格式，仅在独立副本恢复。八件目标通过 rustfmt，严格包内及带依赖的常规 Clippy 通过，`just fix` 没有产生差异。

## 原生复验

在干净、独立的 230 索引副本根目录运行，需要配好与原锁一致的私有离线依赖缓存。指定绝对路径 `BUNDLE` 和 `PRIVATE` 分别为本包和独立工作目录。外部编译单元只验证接口可被其他 crate 调用。以下复现测试与 lint，整库格式工具可能改写无关文件，未包含其写入步骤。

```bash
set -eu
test "$(git write-tree --missing-ok)" = b6545861b4da8a28b4b35a58fe6f2b906acb75c9
git apply --check --index "$BUNDLE/combined.patch"
git apply --index "$BUNDLE/combined.patch"
test "$(git write-tree --missing-ok)" = a1d2eb92e5bf3c27d5fc936ae40a6d84cb323ec6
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
just test --locked --retries 0 -p codex-hepta-neuron --lib --success-output final -E 'test(/^cell_journal::tests::temporal::mixed::/) | test(=cell_journal::tests::temporal::typed_trace_cold_reopen_replays_without_model_and_next_encoder_consumes_state) | test(=cell::tests::updates_are_next_generation_bounded_candidates_and_do_not_mutate_live_state)'
just test --locked --retries 0 -p codex-hepta-neuron
just clippy --locked -p codex-hepta-neuron --no-deps -- -D warnings
just clippy --locked -p codex-hepta-neuron
rustfmt --check --edition 2024 hepta-neuron/src/{cell_journal,cell_mixed_coordination_tests,cell_mixed_journal_tests,cell_mixed_process_tests,cell_mixed_successor_tests,cell_population,cell_population_coordination,lib}.rs
```
