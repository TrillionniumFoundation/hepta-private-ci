# LEARN-227 · 两份 Cell 日志的显式协调接口

**[已验证]** `codex-hepta-neuron` 的非测试库已公开三种类型。单独的下游 Rust 编译单元通过公共路径绑定接口。两项新测试和十项已有测试均通过，再选其中四项复跑，全通过。原宿主默认流程没有调用新增接口，未改变已有服务的权限、推理策略或存储格式。未发布。

| 对象 | 精确范围 |
|---|---|
| 原生实测父树 | `5aa79f250302d7e03a209d257ad0c72dad49d49a`，前一轮 224，22,938 条 |
| 实测候选 | `9f07bc10bfb2271c1e3b429d4cf1e93d669ae8bc`，22,939 条 |
| 补丁 | `frontier.patch`，26,122 字节，SHA-256 `e69ecf5bf4ee72d1d9252bc4d4e080fdb7a5d43e8294db781db651d33f0bf3fd` |
| 对照树 | 仅在上游及 216、220、224 组合的 `fdd193eeee1349308204890649bb7d1b485542d9` 上重建 Git 对象，结果 `75142282b060b2e3e71e07d26a3057c3414af809`，没有另做原生测试 |
| 工程范围 | 五个源文件位于 `codex-rs/hepta-neuron/src/`。保留原测试名，改在原 owner 上调用新接口。一个新模块、一个日志内部见证检查、两处导出，无 Cargo 或 Bazel 改动 |
| 构建与回归 | Rust 1.96.0、锁定离线构建。普通库构建、外部编译单元、格式检查、严格本包 Clippy、带依赖 Clippy、fix 均退出 0。宽选 12/12，未选 325。定向 4/4，未选 333。共 12 个不同测试名 |

## 生产库内的能力和前置条件

按格式化后的候选源码定位，`lib.rs` 第 102 行开始导出，`cell_journal.rs` 第 193 行提供内部见证检查。`cell_population_coordination.rs` 第 139、173、196、217 行分别为绑定、观察、单步协调、受控继续消费。测试模块 `cell_mixed_coordination_tests.rs` 第 194 行重新验收选择，第 343 行启动 13 个子进程，第 392 行保留原参考表，第 458 和 590 行为新增的两项原生用例。

**[已实现]** `CellFrontierLinkV1::attach` 接收两个已由宿主独占打开的 `CellPopulationRunV1`、两份 `CellFrontierSlotV1` 非空清单、当前来源摘要，以及可选的退役摘要。每项显式指定 scope、定义摘要、运行代次、当前和退役的写入代次。宿主需要先验证依赖关系、哪些分区必须列入、重置次序、各值的来源与授权。内核与见证存储可以分别泛型化。两个 owner 需要同一主体和 agent、不同运行标识。两端不要求写入代次相等。指定 `None` 将关闭该链接的退役动作。绑定本身不改写日志。

`progress()` 重读两端每个指定分区的待决状态和检查点，核对两个独立见证与各自日志头。一个 owner 打开时已要求同一运行、主体、agent 且分区唯一。槽位必须在它的冻结入表项中，定义和代次匹配。当前要求前沿、写入代次吻合且存在数值检查点。退役要求匹配指定退役前沿和写入代次且无检查点。一个尚未完成首次消费的空槽不能凭配置直接获得使用资格。待决推理、见证不可读、重放不确定等错误向调用者返回，调用者应停止并先按原 owner 规则恢复。

| `CellFrontierProgressV1` | 条件与允许的下一步 |
|---|---|
| `CheckSelection` | 全部指定位均当前。仅允许继续校验选择与本次请求。 |
| `ResetNext(scope)` | 显式配置退役，来源端全部退役，消费端严格为已退役前缀和非空的当前后缀。只标识后缀首项。 |
| `Closed` | 指定的两端已经全部退役。重复协调不产生新重置。 |
| `Hold` | 其他可读但未收敛的组合，包括来源端只重置一部分、非前缀或缺少允许的退役目标。 |

显式调用 `reconcile_one()` 先重新观察，再按当前结果最多调用一次原生 `reset_at_frontier` 并复核。最后一次观察失败时，重置可能已持久化。应恢复两端并根据实际前缀继续，不能自行递增游标。没有新增另一份协调日志。

`step_if_current()` 只接收列入的消费分区和适用前沿。两端同时当前时还需调用方通过传入的选择核对函数。调用方仍负责请求与有效授权，原控制端口继续执行既有检查。未满足阶段或主动拒绝时返回 `Ok(None)`，没有新请求、信用或拒绝回执。允许调用原 `step` 时，原重试语义保留。直接执行、分阶段派发、历史回读、创建和接纳其他运行均沿用原路径。生产接入须另行保证每个有关入口都受该策略约束。

## 真实文件 owner 的受控验证

**[已验证]** 224 的原 13 进程用例接入正式接口，对照测试内的旧判定。进程在整步之间正常退出。源端只退役一部分、源端全退出而消费端未动、消费端退役一部分和收敛后的旧请求均停止。重开后一次只推进一项。五个标作只读的阶段比较目录内文件名和完整字节，检查未变化。旧决策即使还能回放，既不触发新的控制调用，也不证明当前有效。宽选还运行了另一个 11 进程的 220 用例。标记按进程启动及退出计，未用作独立参与方数量。

两端属于原测试创建的本地真实日志与见证。测试内的选择核对使用原接收器重算当前来源的两项证据并比对已入表参数、代次和 `DENY_ALL`。使用原来记录式端口。最初和主动重新接收后的测试消费驱动分别为 `[0,2Q]`、`[0,3Q]`，Q 为 2 的 24 次方。均是同一代 1 基础上两套代 2 配方。未训练或运行真实模型，也没有外部用户、采纳资格或质量收益。

* `configured_groups_resume_in_plan_order_without_changing_an_unlisted_peer` 检查另设两项来源和三项消费组。来源槽 2、3 从写入代次 7 到 12，消费槽按 5、0、1 从 4 到 9。宿主核对返回 false 时没有调用。关闭退役时不推进。显式允许退役后逐次关闭和重开，按顺序重置，非成员槽 6 的快照逐次相同。收敛重试保持关闭，无选择回调。
* `only_the_pinned_generation_and_order_allow_reconciliation` 检查所指定的代次与已入表代次不符时返回 `IncompatibleBundle`。此前按另一份计划退役了第二槽。当前顺序不含这样的前缀，保持暂缓且首槽快照不变。

**[理论可行]** 假设独占有效、来源保持退役、信任的槽位与次序不变、原 owner 和见证均可恢复、重置成功且调用者反复推进。以消费方当前后缀长度为非负整数，消费方的已退役槽只能构成前缀。每次合法重置令长度严格减少 1。因此已有 k 个退役前缀的 m 项清单最多需要 m−k 次成功重置。该推导不保证外部进度。离线程序分别枚举 2×2 的 162 项和 2×3 的 486 项抽象状态。原 Rust 测试只对夹具中的 2×2 参考分类器枚举 162 项，正式接口仅对实际访问的状态做原生验证。

**[未解决 / 纯概念]** 跨文件原子提交、跨机仲裁、真实授权根、运行中外部变更、因故失去见证时的新任务恢复、自动采纳与宿主默认启用不在实测范围。没有对写入中断、网络异常或异地见证作出保证。正式接口是显式绑定的本地协调工具，调用者仍须确立计划完整性、失效语义、权限和重开策略。

## 离线复核

```bash
sha256sum -c SHA256SUMS
python3 -IBO verify.py | cmp - verified.json
python3 -IBO tests.py
```

`base.zb64` 包含四个原文件，`entries.zb64` 为两条 Git 路径的目录对象。只应存入受限私库。验证器独立还原五个目标、两种树和完整差异。日志剔除主机路径、运行编号和依赖诊断中的源码摘录，保留未编辑日志的摘要、长度、每项退出和原生成功标记。被移除的原字节无法从投影复原。产物摘要是运行端观察值，无二进制归档，跨环境重编无需字节一致。外部编译单元只验证公共类型可供调用，无独立业务调用方。

`just fmt` 触及四个既往 bridge 文件，比较 Git 对象后撤回这四个额外格式改动。五个目标文件通过 rustfmt。保留稳定工具链忽略 `imports_granularity`、未用 imbl 补丁和依赖 `SequenceFeatureCacheV3` 的 `len_without_is_empty` 诊断。`just fix` 后再次核对全部跟踪文件与候选树无差异。独立 RAM 工作副本和新 target 只使用项目已有的离线依赖，未借用其他任务的构建锁。七个调度记录均成功，九个校验子命令均返回 0。系统可用内存和磁盘采样最低分别为 85.12 GiB 和 59.12 GiB。最后核对候选文件与持久副本后已释放该 RAM 工作目录。采样值不等于全过程可用空间的下限。

## 原生复跑

需要私库准确的父树副本、项目预先准备的离线依赖和私有 target。`BUNDLE` 与 `PRIVATE` 分别指本包和独立工作目录，以下从副本根目录执行。

```bash
set -eu
test "$(git write-tree)" = 5aa79f250302d7e03a209d257ad0c72dad49d49a
git apply --check --index "$BUNDLE/frontier.patch"
git apply --index "$BUNDLE/frontier.patch"
test "$(git write-tree)" = 9f07bc10bfb2271c1e3b429d4cf1e93d669ae8bc
export CARGO_HOME="$PRIVATE/cargo" CARGO_TARGET_DIR="$PRIVATE/artifacts"
export CARGO_NET_OFFLINE=true CARGO_BUILD_JOBS=2 NEXTEST_TEST_THREADS=1
export CARGO_INCREMENTAL=0 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0
export RUSTUP_TOOLCHAIN=1.96.0 GIT_NO_LAZY_FETCH=1 GIT_ALLOW_PROTOCOL=file
cd codex-rs
cargo build --locked --offline -p codex-hepta-neuron --lib
just test --locked --retries 0 -p codex-hepta-neuron --lib --success-output final -E 'test(/^cell_journal::tests::temporal::mixed::/) | test(=cell_journal::tests::temporal::typed_trace_cold_reopen_replays_without_model_and_next_encoder_consumes_state) | test(=cell::tests::updates_are_next_generation_bounded_candidates_and_do_not_mutate_live_state)'
rustfmt --check --edition 2024 hepta-neuron/src/{cell_journal,cell_mixed_coordination_tests,cell_population,cell_population_coordination,lib}.rs
just clippy --locked -p codex-hepta-neuron --no-deps -- -D warnings
just clippy --locked -p codex-hepta-neuron
rustc --edition=2024 --crate-name hepta_link_consumer --crate-type=lib --emit=metadata \
  --extern "codex_hepta_neuron=$CARGO_TARGET_DIR/debug/libcodex_hepta_neuron.rlib" \
  -L "dependency=$CARGO_TARGET_DIR/debug/deps" -D warnings \
  -o "$PRIVATE/consumer.rmeta" "$BUNDLE/public_api.rs"
just test --locked --retries 0 -p codex-hepta-neuron --lib --success-output final -E 'test(/^cell_journal::tests::temporal::mixed::successor::process::coordination::/)'
just fix --locked -p codex-hepta-neuron --allow-staged --no-deps
git diff --exit-code
```
