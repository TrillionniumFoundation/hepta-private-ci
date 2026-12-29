# LEARN-247 · 上游泛型更新和既有进程恢复的兼容验证

本包以 241 实测树 3e6da5f116b04301ac0480bc17b8f6dd3f9ba1d7 为父，只接入 c2ac0ba882a14cf3fff6d838cba6daa81ebee54b 的三个 Rust 对象并调整一处调用。受测树 cec6e79517f9da9649b80a34a4926cc2784f09d2。generic.patch 共 18,562 字节，SHA-256 为 1dce4dd3226a2ef326511b42d6c5ace2c09ba9790b1440d0cfbb1ef03fa848ef。未合并该提交的研究材料或将实测身份套用到其他完整树。

## 源码

四份可提交文件均属于 codex-rs/hepta-neuron/src/，完整身份见 target.json。上游提交和来源清单来自已有项目记录，离线复核具体 blob 及本地目录树。未在线验证托管平台。

| 文件 | 处理 |
|---|---|
| cell_update.rs | 上游原件 dd23689e9dc2bd1fb8adda51b5ed2508acb15a8d。原先 236 的内部泛型函数由上游公开 propose_cell_update 接替。自求 definition_digest 起至结束的验证逻辑逐字相同 |
| cell_update_typed_journal_tests.rs | 上游原件 3ee56f7902f9f3db9646ae7d7983867d699bfd24，新增三项类型化提案持久性回归 |
| cell_temporal_v2_mixed_tests.rs | 上游 b921b0c26798a8be4ad959bf06159acc1eead910 后追加原 successor 子模块，保留 history、update 和 successor 及嵌套的 initialization |
| cell_population.rs | 仅把当前有见证请求的提案入口从 propose_for_kernel 切换到 propose_cell_update。阶段 241 的首次接续协调器不变 |

**[已实现]** 复用上游通用内核入口，继续由 population 使用当前准入表和 owner 做请求及独立见证检查。public_api.rs 仅在库外做编译探针，覆盖未显式给泛型参数的 Sparse 调用、泛型调用、population 入口及初始化恢复。探针不进入受测树，也不证明其他任意调用者均兼容。

## 受控范围

**[已验证]** 上游三项在原 V2、角色绑定 V2、混合分区上检查提案前后及重开时既有状态不改变。原受控 successor 流程由夹具显式选择另一个运行的后继，继续核对数值保真和冷开读取。三个初始化场景总计 21 个测试子进程，分别覆盖在两个首槽提交后退出再打开、首槽后来源退役、第二槽入账而未决。四次测试子进程在提交完成后主动退出，父测试检查专有阶段输出、退出码和没有返回测试汇总。其余 17 次各返回一次测试成功。六次核对夹具目录内容保持不变。子进程与定向试次不另外计入整包分母。

**[理论可行]** 在最初有序计划、见证和独占所有者保持稳定时，一次获选择的接续从原日志计算已提交的首步前缀长度 k，只推进到 k+1。**[未解决 / 纯概念]** 现有未提交计划后缀仍由宿主持有，缺终态的入账仍待原生读回。未证明真实训练、外部授权、用户收益、任意宕机或分布式原子性。测试采用受控输入和记录端口，所有权能维持 DENY_ALL。

## 私有离线回放

    sha256sum -c SHA256SUMS
    python3 -IBO verify.py | cmp - verified.json
    python3 -IBO tests.py

所有 zb64 文件按 Base64、zlib、JSON 顺序解码。base 和 entries 保存父树改动文件、目录对象。v2 提供旧树相关参考源，before 是 241 整包回执。formatted-b 取自实际执行目录。checks-b、complete-b 与 receipt.json 记录实参、退出状态、原长度、原始摘要和脱敏日志。可重算投影及运行器输出长度。日志中的工作目录、运行编号及部分依赖诊断摘录已删改，不能仅靠脱敏副本导出未编辑整件原始摘要。编译产物仅归档字节数及摘要。

**[已验证]** 整包 380/380，七个测试目标零跳过、零重试。按目标和完整测试名与 241 对齐，377 项全部保留，只增列上游三个用例。定向 26/26，另跳 333 个库用例，已在整包计入。九条子命令和作业退出码均为 0。外部编译探针、严格包内及常规 Clippy、四件源码 rustfmt 全部通过，just fix 未产生变化。保留依赖 len_without_is_empty、imbl 补丁未采用和稳定格式工具配置提示。just fmt 引起的四件范围外 bridge 格式差异在编译前已于独立副本恢复。新提交的四件实际源码与格式化前逐字相同。

以独立磁盘副本和新目标目录执行。依次重建 230、234、236、241 和本次四件增量树，物化 23,017 项，237 项 research 和 experiments 延用索引，未读其正文。构建前后共四次复核受测树和锁及 population CLI。离线解析 1,533 个包，三个 Chain 依赖均为 878b8f9bbdd03b642ff9745283126232fa83210e。未执行 Bazel。结束时释放本次临时磁盘副本。

只读取回进程的中段日志曾超时，使用重叠字节区间再次核对。完整长度 39,866 字节，覆盖 [16,256, 24,640) 的额外读取与独立分段拼接结果一致。该情况仅影响取件，没有重启作业或测试。

## 原生复验

在干净、独立的 241 索引副本根目录运行，需要配好与原锁一致的私有离线依赖缓存。指定绝对路径 `BUNDLE` 和 `PRIVATE` 分别为本包和独立工作目录。外部编译单元只验证接口可被其他 crate 调用。以下复现测试与 lint，整库格式工具可能改写无关文件，未包含其写入步骤。

```bash
set -eu
test "$(git write-tree --missing-ok)" = 3e6da5f116b04301ac0480bc17b8f6dd3f9ba1d7
git apply --check --index "$BUNDLE/generic.patch"
git apply --index "$BUNDLE/generic.patch"
test "$(git write-tree --missing-ok)" = cec6e79517f9da9649b80a34a4926cc2784f09d2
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
rustfmt --check --edition 2024 hepta-neuron/src/{cell_population,cell_temporal_v2_mixed_tests,cell_update,cell_update_typed_journal_tests}.rs
```
