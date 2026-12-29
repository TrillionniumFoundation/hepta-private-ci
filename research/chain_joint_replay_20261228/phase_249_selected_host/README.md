# LEARN-249 · 宿主选择、首次初始化、继续使用和显式退役

**[已验证]** 受控应用回归把固定来源、首次两项提交、实际后续步骤、同一请求重放和退役串联起来。新增四项运行共启动 29 个测试子进程。此前只写入首槽就发生来源撤销的场景，现在可在两次独立重开中依次停用已提交槽和从未执行过的槽。退役需要主机逐次单独批准。未决推理保持等待。未启用 Agentd 的默认调用。

| 对象 | 值 |
|---|---|
| 247 补丁父树 | cec6e79517f9da9649b80a34a4926cc2784f09d2 |
| 草稿树 | b2740f783c7953ac1d6aedcc9cedc66d887ddc86 |
| 经格式化并实测的树 | afa33a1634e60030e113118cd2b9d0a9168882d2 |
| host.patch | 24,601 字节，SHA-256 5632e8a73ae05860b96c00b4b4372b35406d254aa495c10fd6bf9f2b82d4c934 |
| 业务代码范围 | codex-rs/hepta-neuron/src/ 下六件，原始路径和 Git 对象见 target.json。树外类型检查使用 public_api.rs |

## 为什么补库入口

先在 247 上核对 7,047 个实际物化的 Rust 源文件，所选固定符号和全部 hepta-cell-population 源文件合计命中 47 个文件。标为测试的依据是目录和文件名。直接引用初始化与继续方法的非测试路径仅有定义本身。五个 hepta-cell-population 源文件没有这些入口。其 main.rs 提供本地 Q24 仿射参考、逐条路由和分组写入，使用不同的日志及合同。

实际异步桥接位于 codex-rs/hepta-infer-worker-host/src/cell_sequence_bridge_v1.rs，Git blob 6ffa7664bf85da25822008c4afbe92d12e38bc7d。第 41、66–68 行使用默认 Sparse 内核的准备令牌和运行对象。第 96–109 行依赖原有 Assigned 请求与已记录的控制和工作进程事实。第 154–177 行经原始只读回执恢复。这次核对未发现一个非测试程序能用这条桥直接执行整套 Temporal V2 混合流程。检索不能排除动态派发、生成代码与外部消费者。本次保留既有身份、控制和资格边界，提供独立调用的生产库方法和树外编译探针。未用普通测试身份替代真实主机准入。

## 库合同

**[已实现]** CellHostPlanV1 只借用调用方已经固定的来源步骤、精确共享日志头、日志头部摘要和全套原始首步请求。宿主须保管经过认证的完整原计划、独占的原始双端文件与独立见证、稳定时钟、来源角色和全部依赖关系。测试中保存的选择文件为 72 字节，含头部摘要、序号和共享帧摘要。真正的请求与首步顺序仍由调用方提供。它不能充当凭据。

* host_progress 只读。活跃来源要求完整在用且原始步骤的头部和共享日志头均相符。在消费端，即使数值检查点已继续推进，仍通过原始语义请求回查第一条提交，要求初始检查点为空、作用域和模型版本一致、未切换写入代次。未提交后缀始终由外部计划约束。
* initialize_selected 仅在首步前缀以后、出现未启动槽时进入现有首次初始化门，调用宿主的审批函数，最多推进一项。
* step_selected 在完整首步后再次使用既有继续门和宿主选择。已完成请求的精确重放返回旧回执。获准进入下一次调用也需要当时的有效控制租约。
* retire_selected_one 仅在全部来源已经按主机的退役计划停用时，要求独立核准目标作用域、目标前沿与代次。允许按原计划封闭未启动的后缀。旧来源一旦退役，原有当前观察不可继续使用。此时退役依据为主机信任的双端身份、计划、实际前沿和当次批准，不将旧观察当作现行许可。调用失败应重新开原日志核对现状。

## 受控运行

| 场景 | 子进程 | 断言与限制 |
|---|---:|---|
| host-full | 13 | 两次首步在 50、51 生效，中间的拒选保持目录不变。65、66、76 三次继续调用。76 再次读回同一结果，编码和端口新增执行为零。退役后历史三个原始锚点仍可读 |
| host-partial | 7 | 复用 241 的首项提交后直接退出子进程。来源退役后先拒绝重置，再分别核准 Memory 和从未执行的 Sparse 两项。重开均为代次 2、无检查点 |
| host-review | 5 | 首步完成后来源侧另一分区正常推进。共享头发生变化，原选择保持 Hold，不触发下一次使用或退役 |
| host-pending | 4 | 第二槽仅记入延迟推理申请。重开为 InferencePending，不重新派发 |

定向回执中 29 个新增进程阶段均记录退出 0。1 次为此前的测试子进程在确保持久化后主动退出，另外 28 次各有一次测试成功汇总。8 个只读阶段核对完整夹具目录前后内容。复用了原测试的进程入口、建表、见证、提案、端口和读取函数。未创建真实用户工作负载。V2 的数值投影 10,824,010 由固定 Rust 断言与整数复算支持。verified.json 中的 derived_state_from_test_assertions 是根据已通过的受控代码及确切阶段顺序推导的状态，不是另行采集的日志原件。

**[已验证]** 整包 384/384，七个目标，零跳过、零重试。与 247 的 380 项按二进制及完整名称比对，仅新增四项。定向 30/30，另跳过 333 个库内用例，已包含在整包中。原有进程标记和三个上游泛型更新测试都保留。九条子命令和外层作业全部退出 0。外部类型探针仅执行 metadata 编译。严格包内 Clippy、常规含依赖 Clippy、六件格式检查和 just fix 均通过。just fmt 额外改动四件无关 bridge 文件，在编译前的独立副本已恢复。保留 imbl 补丁未采用、依赖 len_without_is_empty 及稳定 rustfmt 忽略 imports_granularity 的提示。

**[理论可行]** 在主机按原始顺序保管槽位、独占两端、原来源已处于固定退役状态、没有未决写入、每次批准和重置均成功的条件下，剩余待退役槽数每次成功减少 1。对两个槽最多需要两次明确允许的重置。拒绝批准时不前进。**[未解决 / 纯概念]** 不提供跨机原子提交，未证明断电、缺少原始回执时的恢复、真实外部采用、训练或收益。这里的确认不授予任何模型或业务执行权。

## 离线回放

    sha256sum -c SHA256SUMS
    python3 -IBO verify.py | cmp - verified.json
    python3 -IBO tests.py

所有 zb64 文件依次按 Base64、zlib 和 JSON 解码。entries 与 base 包含复算所需祖先目录及父树改动文件，v2 提供相关参考源。submitted 与 formatted-b 分别是原始输入与执行端格式化回传。before 为上一轮整包投影，checks-b、complete-b 和 receipt.json 为本次实参、退出、原始摘要及脱敏回执。可复算目录根、变更文件、精确命令、投影和标准输出长度，无法从移除机器路径及部分诊断细节的日志副本单独重算未经删改的整件原日志摘要。编译产物仅留身份。

survey-b 记录父树的 Rust 符号检索、Git 对象及命中数。若持有物化的 247 父树，可另运行 python3 -IBO scope.py "$PARENT" 对原件作全量比对。包内默认复核不需要整个仓库，只校验投影、可见源码和关键身份。全部真实命令均在独立持久盘副本执行，结束后释放临时目录。磁盘最低采样 58,227,056,640 字节，高于预留 54 GiB。采样不构成全过程的下界。23,256 个目标索引项中物化 23,019，237 份研究项仅索引，未将缺失正文算作已检。Cargo 离线解析 1,533 包，三个 Chain 依赖使用 878b8f9bbdd03b642ff9745283126232fa83210e。未运行 Bazel。

## 原生复验

在干净、独立的 247 索引副本根目录运行，需要配好与原锁一致的私有离线依赖缓存。指定绝对路径 `BUNDLE` 和 `PRIVATE` 分别为本包和独立工作目录。外部编译单元只验证接口可被其他 crate 调用。以下复现测试与 lint，整库格式工具可能改写无关文件，未包含其写入步骤。

```bash
set -eu
test "$(git write-tree --missing-ok)" = cec6e79517f9da9649b80a34a4926cc2784f09d2
git apply --check --index "$BUNDLE/host.patch"
git apply --index "$BUNDLE/host.patch"
test "$(git write-tree --missing-ok)" = afa33a1634e60030e113118cd2b9d0a9168882d2
export CARGO_HOME="$PRIVATE/cargo" CARGO_TARGET_DIR="$PRIVATE/artifacts"
export CARGO_NET_OFFLINE=true CARGO_BUILD_JOBS=2 NEXTEST_TEST_THREADS=1
export CARGO_INCREMENTAL=0 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0
export RUSTUP_TOOLCHAIN=1.96.0 GIT_NO_LAZY_FETCH=1 GIT_ALLOW_PROTOCOL=file
cd codex-rs
cargo build --locked --offline -p codex-hepta-neuron --lib
types=("$CARGO_TARGET_DIR"/debug/deps/libcodex_hepta_types-*.rlib)
test "${#types[@]}" -eq 1
test -f "${types[0]}"
rustc --edition=2024 --crate-name hepta_link_consumer --crate-type=lib --emit=metadata \
  --extern "codex_hepta_neuron=$CARGO_TARGET_DIR/debug/libcodex_hepta_neuron.rlib" \
  --extern "codex_hepta_types=${types[0]}" \
  -L "dependency=$CARGO_TARGET_DIR/debug/deps" -D warnings \
  -o "$PRIVATE/consumer.rmeta" "$BUNDLE/public_api.rs"
just test --locked --retries 0 -p codex-hepta-neuron --lib --success-output final -E 'test(/^cell_journal::tests::temporal::mixed::/) | test(/^cell_journal::tests::temporal::v2::/) | test(=cell_journal::tests::temporal::typed_trace_cold_reopen_replays_without_model_and_next_encoder_consumes_state) | test(=cell::tests::updates_are_next_generation_bounded_candidates_and_do_not_mutate_live_state)'
just test --locked --retries 0 -p codex-hepta-neuron
just clippy --locked -p codex-hepta-neuron --no-deps -- -D warnings
just clippy --locked -p codex-hepta-neuron
rustfmt --check --edition 2024 hepta-neuron/src/{cell_population,cell_population_coordination,cell_population_selected,cell_temporal_v2_initialization_tests,cell_temporal_v2_selected_tests,lib}.rs
```
