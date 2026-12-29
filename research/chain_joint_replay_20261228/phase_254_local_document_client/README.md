# LEARN-254 · 独立本地 Cell 调用与跨进程重开

**[已验证]** 单独编译的 Rust 示例程序 `local_cell_host` 使用 249 的公开接口，打开两份既有日志及各自的见证。两轮共启动非测试程序 17 次。其中 3 次返回当前已记录决策，2 次按显式槽位命令实际写入本地退役，其他命令只观察或停在审批前。原始日志上的首次执行和后续新请求仍由既有受控测试宿主完成。真实外部执行权与生产启用均未获得。

| 对象 | 固定值 |
|---|---|
| 249 父树 | `afa33a1634e60030e113118cd2b9d0a9168882d2` |
| 254 已编译树 | `da2023f8b6aa72e408ecbd930e1a98ce99bba4c9` |
| `host.patch` | 23,909 B，SHA-256 `5a02c3a8dc25b62b598e28f3106f8393c78256bdfd0c02a879478bda99d6e70f` |
| 独立客户端 | 3,126,392 B，SHA-256 `e71032194810f963f3e45107f51cd40827fb3e36ebb27c0072ba52dea3fb0a74` |
| 同树测试程序 | 13,499,704 B，SHA-256 `c6536c58796f359e9639dc0dbe85d946aaeab679b56506268e08373581d4ac70` |
| Cargo 依赖 | 1,533 包，三个 trnm 包同为 `878b8f9bbdd03b642ff9745283126232fa83210e` |

## 实测边界

两轮分别在空的本地临时工作目录按顺序启动 23、10 个进程。共启动 16 个带精确测试选择器的宿主进程和 17 个独立客户端进程。统计按进程启动次数计算。每条记录给出退出码、输出摘要、实参及每个文件的前后长度与 SHA-256。两轮在 host-select、host-file、host-first、host-second、host-next 五个阶段后的全部文件相同。重复对照使用同一受控输入，两次运行不构成独立外部使用。

| 阶段 | 观察及断言 |
|---|---|
| 固定原件 | 在消费端创建前，宿主导出两份各 19,186 B 的文件，包含同一来源步骤、共享头、角色配置、完整初始表和候选下一请求。初始时钟为 50、51，后续请求为 65 与 76。Memory 从代次 1 到 2，时间常数从 86,400,000,000 到 30 微秒，权重摘要相同。Sparse 保持代次 1 |
| 初始化与下一次 | 宿主在各自的受控进程提交首槽和第二槽。中间客户端看到 initialize-1，完成后看到 continue。check-first 和 check-next 进入 249 审批回调后明确拒绝，保持目录字节不变 |
| 常规步骤与重开 | 既有受控宿主在 65、66、76 执行后续调用。客户端在 65 提交后读回共享序号 9、分区修订 2，76 提交后两次独立重开均为 15 和 4。返回的序号、共享头、语义请求与数值检查点逐一对照 104 B 的原始提交锚。76 的重复读取没有重复追加 |
| 来源退役 | 宿主重置来源后，旧请求在审批前停止。客户端显式退役槽 0，重复槽 0 不会误退役槽 1。独立重开后单独退役槽 1，消费端见证从 15 到 16 再到 17。最终 closed，旧请求仍无返回。末次 host-archived 核对两个槽均为代次 2 且清空，三个历史锚仍能查询 |
| 来源只推进 | 第二轮只让来源 Sparse 追加，来源见证从 6 到 9，消费端仍为 9。宿主检查与独立客户端的状态、重放、退役命令均维持 hold，没有执行审批或修改目录 |

**[已实现]** 原有库、普通 Agentd、Cargo 清单、锁、默认 `hepta-cell-population` 均未变。独立示例直接调用 `host_progress`、`initialize_selected`、`step_selected`、`retire_selected_one`。文件转换器由示例和测试导出端共享，仅支持 Temporal V2 的 MemoryRead 与 Sparse 的 Plasticity 两种明确角色组合，使用标准指标、固定的 Checkpointed 和 OutcomeProposal 类型及 DENY_ALL。重建的角色绑定定义必须与原始槽位和代次一致。文档最多 2 MiB，严格要求以本版编解码器重新序列化后逐字节相同。

程序无可执行的编码器和推理端口。重放只在当前选择、当前见证、原输入与 DENY_ALL 都满足时允许读取，再核对库返回的整个决策与见证相同。最大 u64 时钟值用于禁止把这条离线路径用于新鲜请求，精确重放先查询历史提交。单独的 `retire-local-slot` 决策由操作方指定位置，通过已固定的槽位、目标前沿与写入代次核对后，最多只允许重置一个消费端槽位。它没有来源端重置命令。每次启动重新打开现有文件 `origin.journal`、`origin.witness`、`child.journal`、`child.witness`，拒绝创建空白替代件。正式 owner 的 open 可完成既有未决恢复，所以只在调用方独占、可恢复和可写的本地开发副本使用。本次 15 次客户端命令前后文件相同，另两次仅修改消费端日志与见证。该观察不保证所有恢复场景均无写入。

**[理论可行]** 在调用方保持原有双端文件、外部审定的完整清单与顺序、独占运行、来源已全部停用、见证可恢复的条件下，每次真正写入退役最多减少一个未重置槽位。重复审批同一位置时，现行待处理位置已经改变，不能推进下一项。此条件论证不提供双端原子写入保证。

**[未解决 / 纯概念]** 真实宿主仍须认证输入、来源与新鲜度，独立选择活动版本，保管原日志身份及许可并检查实时受理、时钟和控制租约。开发调用方在生成后、首次消费前固定文件摘要，这一步仅约束输入一致性。未替换线上调用者，未派发新推理，未证明真实用户授权、业务收益、分布式采用或模型升级。既有主机调用使用受控测试端口。三个回读对应两个已执行请求。

## 离线复核

    sha256sum -c SHA256SUMS
    python3 -IBO verify.py | cmp - verified.json
    python3 -IBO tests.py

只需 Python 标准库。zb64 依次为 Base64、zlib、JSON。entries、base、support 含目录元数据、父树测试原件与相关已固定源码。submitted 为格式化前输入。native254、run254、refresh254 和 cleanup254 保存去除主机标识后的作业状态及原始标准输出，内嵌编译、实参、输出、两轮进程和回读资料。before 为 249 原始全包投影。子命令的本机路径已替换，无法从处理过的编译诊断独立重算未经处理的原始长日志摘要。两条驱动的完整标准输出可复算。第二次的隔离导出保留两份纯测试文档，和第一次执行前已固定的摘要完全一致。未归档可执行文件和完整日志数据库。验证器核对原始锚、见证长度、文件摘要的连续性和独立进程结果，重新执行需另有源码与开发工具链。

`verified.json` 的 client_events 依次记录命令标签、前状态、后状态、是否抵达审批回调、来源见证序号、消费端见证序号。序号根据既有见证布局的 112 B 头和每项 112 B 计算，并在提交处核对原始锚。policy_checked 仅表示进入回调。

## 原生复现

在与 249 父树一致的专用工作副本根应用补丁。下文假定 EVIDENCE 指向本私有材料目录，CARGO_TARGET_DIR 为全新的私有目标目录，使用 Rust 1.96.0、just 1.58、仓库规定的 nextest 和已准备的离线依赖。不要将开发入口指向运行中的目录或用户文件。

    git apply --check --index "$EVIDENCE/host.patch"
    git apply --index "$EVIDENCE/host.patch"
    git write-tree --missing-ok
    cd codex-rs
    export CARGO_NET_OFFLINE=true CARGO_INCREMENTAL=0 CARGO_BUILD_JOBS=2
    export CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0 NEXTEST_TEST_THREADS=1
    cargo build --locked --offline -p codex-hepta-neuron --example local_cell_host
    just test --locked --retries 0 -p codex-hepta-neuron --lib --success-output final -E 'test(/^cell_journal::tests::temporal::v2::mixed::successor::initialization::selected::/)'
    just test --locked --retries 0 -p codex-hepta-neuron
    just clippy --locked -p codex-hepta-neuron --example local_cell_host --no-deps -- -D warnings
    just clippy --locked -p codex-hepta-neuron --no-deps -- -D warnings
    just clippy --locked -p codex-hepta-neuron

在专用目标目录中确认下列通配符只对应一个可执行的库测试程序，再运行独立对照。

    set -- "$CARGO_TARGET_DIR"/debug/deps/codex_hepta_neuron-*
    for f in "$@"; do if test -x "$f"; then export FIXTURE="$f"; fi; done
    CLIENT="$CARGO_TARGET_DIR/debug/examples/local_cell_host"
    python3 -IB "$EVIDENCE/exercise.py" "$FIXTURE" "$CLIENT"
    python3 -IB "$EVIDENCE/refresh.py" "$FIXTURE" "$CLIENT"

每个驱动仅在临时工作目录内启动两种已指定程序。已授权开发调用者单独访问与本例相同的自有日志时，调用格式为 `local_cell_host --local-development-v1 ACTION [INDEX] DOCUMENT EXPECTED_SHA256`。ACTION 只允许 status、check-first、check-next、replay-current 和 retire-local-slot。只有最后一个命令要求 INDEX。EXPECTED_SHA256 必须来自调用方独立固定的原件。不要根据不受信的接收件临时生成批准依据。

原生整包 385/385，七个目标不跳过、不重试。与 249 比对完整名称，保留 384 项，新增一项文档导出。上面的过滤器只用于快速复现相关模块，原生归档用更广的 31 项过滤器，31/31，另跳过 333 项库测试，见 verify.py 的 FILTER。示例严格 Clippy、包内严格 Clippy、常规 Clippy、三件 rustfmt、just fix 退出均为 0，fix 无改动。保留 imbl 补丁未使用、依赖 SequenceFeatureCacheV3 的 len 提示及 rustfmt 对不稳定配置的提示。预格式化额外影响的四份无关 bridge 文件已在受控副本编译前恢复。Git 树 23,258 文件，23,021 件逐对象核对，237 项研究和实验记录沿用索引。使用只读 Git 对象借用和独立 Cargo 缓存，结束后已释放本次私有可再生目录。记录的最低检查点磁盘余量为 69,242,654,720 B。
