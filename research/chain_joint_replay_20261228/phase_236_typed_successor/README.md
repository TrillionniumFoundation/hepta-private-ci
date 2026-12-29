# LEARN-236 · Temporal V2 与 Sparse 联合后继的冷重开

**[已验证]** 同一台开发机上，九次子进程启动依次完成来源观测、选择后继、两次冷开使用、来源退役和消费端双槽收敛。两个持久化日志各有独立文件见证。按 Q61 保留的分数在第二次冷开时带来可辨别的一单位 Q24 差异。已退役的来源不能再提案，关联的下一请求不执行。三件真实历史提交仍可按原始锚点读取。

**[已实现]** 正式库增加三个显式调用的方法。主机控制调用、输入、来源准入、学习端口、选择及资格。跨进程回归中的提案规则和接纳流程只存在于测试代码。原有 Sparse 接口的公开签名、原有提案检查逻辑和所有 V1 编码保持原样。未修改默认运行或派发路径。

## 来源及适用范围

| 对象 | 身份 |
|---|---|
| 230 共同树 | b6545861b4da8a28b4b35a58fe6f2b906acb75c9 |
| 本包补丁的 234 父树 | a1d2eb92e5bf3c27d5fc936ae40a6d84cb323ec6 |
| 236 格式化前的临时树 | f191ef0f2d51e67bee7c56885a306d6e967a2225 |
| 236 实际编译和测试树 | f8dd8759ea8eb4f6b4f87538db07ed143267f8ef |
| typed.patch | 28,806 字节，SHA-256 c2a887d5c2c9c8cb6f3d383579e3bfe9ade03cf5f2bfaad66f927c384df7a357 |
| 锁定的三项 Chain 依赖 | 878b8f9bbdd03b642ff9745283126232fa83210e |

可提交的四个完整文件以 target.json 的 paths 指定的相对路径为准，都在 codex-rs/hepta-neuron/src/。public_api.rs 为下游类型检查探针，单独按 metadata 编译，不进入树。版本按实际受测树标记，未将后来产生的提交列为原生证据。

* cell_update.rs 从原提案函数抽出内部泛型检查入口 propose_for_kernel。原 Sparse 方法继续委托这一逻辑。基线、掩码、代次、预算、候选权能和所有者前后状态按原约束验证。
* cell_population.rs 的 witnessed_step 从同一运行的定义导出语义请求摘要并回查当前见证。propose_update_for_current 检查作用域、当前已提交步骤、既有提案合同和返回时的前沿锚点。witnessed_history 原样转交给既有类型化历史读取器。调用者仍须保证同一来源同伴、数据集、信用约束和选择均合法。被观察的步骤本身不授予这些权利。学习端口已执行时若外层失败，重试前须先按候选身份核对结果。
* cell_temporal_v2_mixed_tests.rs 仅引入新测试模块。cell_temporal_v2_successor_tests.rs 使用实际的文件见证存储、混合角色内核、提案接口和双端协调器。受控编码及模型端口沿用已有的记录夹具。所有执行权能保持 DENY_ALL。

## 原生执行及可分辨的数值

| 进程 | 验证点 |
|---|---|
| propose | 来源同一头下的 Memory V2 与 Sparse Plasticity 分别在 10、40 微秒提交。以真实头、原始步骤、检查点及时间绑定 280 字节观测。测试端口将 30 微秒的间隔作为唯一可变参数，形成 77 字节后继，原运行状态不变。 |
| accept | 新进程按来源重读观测并重构期望工件逐字节相等。显式新建消费运行，Memory 代次从 1 到 2，Sparse 保持 1。权重摘要不变。时刻 50、51、65 依次产生首个 V2、Sparse 和带分数的 V2 检查点。 |
| advance、consume | 两次独立重开，校验当前双方的槽位和代次，调用者再检选择。时刻 66 和 76 先读取前次状态，再执行实际下一步骤，核对表示、提交和检查点。 |
| retire-source | 以 writer_epoch 2 重置两个来源槽。原请求得到 CommitConflict，既有端口未产生候选。 |
| gap、reset-memory、reset-sparse、cold-history | 每次重新打开两个日志。两个槽位的新请求均不进入选择和执行端口。先观察停用间隔，再按计划每步重置一个消费槽，最后确认 Closed。gap 和 cold-history 在父进程逐件比较整个夹具目录前后文件名和字节。 |

在后四个进程中，每次用三份 104 字节描述符查询原始提交。描述符在各次提交后立即保存，包含提交序号、帧摘要、语义请求摘要和检查点摘要。历史按 76、51、65 的请求顺序返回，核对当前消费结果、Sparse 类型及 V2 分数，保留历史的来源和写入代次 1。允许历史读取不恢复当前资格。

本夹具首次驱动为 1，后续驱动为零。V2 存储 Q61，投影到 Q24 时除以 2^37。令 A 为时刻 65 的状态，B 为时刻 66 的状态。在这些非负值上使用整数下取整。

    A = floor(2^61 × 30 / 45) = 1537228672809129301
    B = floor(A × 30 / 31) = 1487640651105609000
    floor(B / 2^37) = 10824010
    floor(floor(A / 2^37) × 30 / 31) = 10824009

时刻 76 的输入表示读取上一个持久化状态。10824010 由通过的 Rust 断言及独立整数复算支持。日志直接记录阶段及通过标记，不包含原始状态文件或数值明文。10824009 是假设过早截断的算术参照，未对生产实现改值。测试自报的 16 字节工作量只计两项 u64 可变参数，未计输入、产物、堆或进程开销，不能作为资源上界。

## 试次、分母和边界

* 首次外层程序退出 1，因 Python 局部变量 stage 名称冲突停在 230 元数据解析后，尚未装入受测补丁，测试启动数为零。修复启动器后以另一独立副本执行，九条子命令和外层均退出 0。次轮监视时一次在输出增长前请求了超出长度的游标，改为按已产生的字节读取，收齐 42,735 字节。没有重跑原生测试来覆盖失败。
* 整包 374/374，7 个测试目标，零跳过，零重试。逐个目标和全名对齐 234 的 373 个既有用例，新增 1。库 353，二进制 2，另外五个目标分别 7、4、4、3、1。另取整包内的 20 项开成功输出，20/20，跳过 333 个库用例。原有 220 的 11 步、224 的 13 步和新增 236 的 9 步按三个命名测试各自的成功区段核对。子进程、定向和整包不叠加为独立样本。上游 15 项 V2 与历史测试在整包全数匹配，定向覆盖其中 7 项。
* 实测以 230 独立副本复原精确 234 树，测试树 23,252 个索引项中已物化 23,015，另 237 个 research 与 experiments 项保持仅索引。对应元数据未作原文复核。运行器在格式化后、测试后、检查后和 fix 后四次复核树、锁和业务 CLI。just fmt 同时改动了四件无关 bridge 文件，已在编译前于临时副本恢复，四件交付源文件的 rustfmt 检查通过。just fix 未改动。保留 imbl 补丁未使用、依赖的 len_without_is_empty 和稳定 rustfmt 忽略 imports_granularity 提示。严格包内 Clippy 和含依赖的常规 Clippy 通过。未执行 Bazel。
* 依赖元数据解析 1,533 包。构建使用独立 RAM 副本，最低采样为共享内存文件系统余量 47,345,897,472 字节、可用内存 89,632,043,008 字节，仅限实际采样点。临时 RAM 目录已释放。

**[理论可行]** 在来源一直退役、独占双端、计划不变且每次重置均成功的条件下，待重置的消费槽数逐步从 2 降至 0。**[未解决 / 纯概念]** 本次不覆盖双端原子提交、并发原子选择、异常中断恢复、真实训练或效益、第三方授权与采用。测试的单间隔规则、fixture-no-credit 标识和显式接纳仅服务于所述用例。没有新授权、生产激活或一般性学习结论。

## 复算

只使用 Python 标准库，以下命令均在本私有包中执行。

    sha256sum -c SHA256SUMS
    python3 -IBO verify.py | cmp - verified.json
    python3 -IBO tests.py

zb64 文件为 Base64、zlib、JSON 依次解码。entries 提供目录祖先图，base 提供原三份源码。submitted 是原生格式化前输入，formatted-b 是实际回传的格式化产物。验证器重建 234 父树、临时树及受测树，核对完整差异和四件源码。v2 含父树相邻参考源，业务 CLI 单独按四次回执核对。before 含 234 既有整包记录。checks-b、complete-b 和 receipt-a、receipt-b 核对调度终态、命令参数、脱敏日志及其原机器摘要字段。离线可重算投影字节和原始标准输出长度。原日志删去机器路径、部分依赖诊断细节，无法从投影复原被删字节、重算原日志哈希或凭本包确认外部机器身份。编译产物仅留长度和摘要。

## 原生复验

在干净、独立的 234 索引副本根目录运行，需要配好与原锁一致的私有离线依赖缓存。指定绝对路径 `BUNDLE` 和 `PRIVATE` 分别为本包和独立工作目录。外部编译单元只验证接口可被其他 crate 调用。以下复现测试与 lint，整库格式工具可能改写无关文件，未包含其写入步骤。

```bash
set -eu
test "$(git write-tree --missing-ok)" = a1d2eb92e5bf3c27d5fc936ae40a6d84cb323ec6
git apply --check --index "$BUNDLE/typed.patch"
git apply --index "$BUNDLE/typed.patch"
test "$(git write-tree --missing-ok)" = f8dd8759ea8eb4f6b4f87538db07ed143267f8ef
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
rustfmt --check --edition 2024 hepta-neuron/src/{cell_population,cell_temporal_v2_mixed_tests,cell_temporal_v2_successor_tests,cell_update}.rs
```
