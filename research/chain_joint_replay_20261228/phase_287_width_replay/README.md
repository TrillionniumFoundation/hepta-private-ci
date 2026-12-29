# 复核归档

依次合并各段，核对摘要后解压。离线步骤见下文。

~~~sh
sha256sum -c SHA256SUMS
cat part*.bin > replay.zip
echo 'a37e4b1c7adede8147d8a96555d66479ad7c6a44b44f22b22a2c629013a46ec5  replay.zip' | sha256sum -c -
~~~

# LEARN-287 · 保留已预约请求的控制和授权边界

仅供私有研究分支。包内源码、选择器、合成账本及回执应保留在所属工作域。

## 改动与适用范围

**[已实现]** 在 269 的已验收树 `0b22a2dad2817bb8791f3927f97b618471ccef45` 上，`host.patch` 只改 hepta-infer-worker-host 的两个 Rust 文件。提交候选树为 `33f838a876678fcf95679364a60b558fc9f29525`。完整路径、模式、旧新 Git blob 与字节摘要可由 `target.json`、`entries.zb64`、`sources.zb64` 和两份同名 Rust 文件复算。

`ReservedTurnInput` 属于私有模块。它把同一预约的请求编号、提示、可选上下文查询和可选智能绑定一起传递。调用点仍在控制层确认 Reserved 并排除恢复分支之后。接收点立即解构，后面的物理操作保持逐字节相同。仍然单独传递可变控制日志、取消信号和待保存观察。没有引入复制提示内容的 clone，没有修改载荷摘要、保留额度、任务结算、最终使用授权方式或外部接口。复核脚本将父树逐字符变换和真实补丁逐块回放作两份独立对照。

**[理论可行]** 在控制者不变且执行环境满足同一预检的条件下，参数打包与立即解包的复合为恒等变换。把 request_id、prompt、context_query 和 intelligence 记作 A、B、C、D。打包没有校验或分支，字段按 A、B、C、D 原样传入，解包不触发复制、生成许可或修改内容。两个借用只在原异步调用存活期内使用。原程序在分派前已登记的失败、重开后已有终态以及尚未确认的派发仍走原控制分支。该论证只覆盖值传递与调用次序，不能据此断言两个二进制有相同的布局、耗时或任意调度下的表现。

**[已验证]** 父本在相同严格 Clippy 命令下退出 101，定位到 `native_app_server.rs` 原第 485 行 run_once 形参 8/7。候选将其降为含 self 在内共 5 项。相同严格命令退出 0，没有 lint 豁免。该检查仅覆盖 worker-host 和包装命令包含的测试目标，依赖警告不在 --no-deps 的验收范围。两份源码通过 2024 版 rustfmt 检查。`just fmt` 还重排了四份既有 HCSN 文件，单独副本中已逐项恢复其索引内容。没有把它们混入此修复。237 份研究路径仅有索引记录，故未证明整个工作树符合格式规则。

| 项目 | 核验边界 |
|---|---|
| 正式 `hepta-infer-worker` | 原生构建和 --help。使用真实 Agentd 及本地 mock 的测试由同一 crate 的测试程序执行。没有通过正式文本入口提交外部请求 |
| 269 的两维 MemoryRead | 沿用旧的控制者和固定 Gated 头，独立的测试进程执行真实数值计算。原始控制日志与模拟时钟只在各试次内有效 |
| 现有序列读出桥 | 受控选择、预约及 Unix 测试签发者。通过正式调度与恢复 API。实际输入是两行、每行两个特征，读出的宽度是另一个参数 |
| 授权边界 | 测试签发者只为单独冻结的开发计划提供本地许可。观察不能授予外部业务执行权、报酬、采用或版本发布权 |

## 已发布的两文件修复

主控独立私有分支回读记录把 269 映射到 `d070faeb5391bb9b4e44605914a81fc885ab81a7`，把 287 映射到 `546073b43a1738919da02731e31b13ac566ab8f8`。离线复核分别重建树、核对每个变更文件和保留的四项开发入口。没有从这些记录推断已合并主线。

**[已验证]** 原生 worker-host 单线程、零重试。187 项通过，另跳过 2 项。178 项来自库，其中 native_app_server 下有 22 项，4 项来自 CLI 解析，1 项来自独立签发测试进程，4 项来自持久化顺序的有限状态回归。最后 4 项属于模型化的状态转换测试，没有中断业务程序。受控真实调用采用同树编译的 Codex CLI 配合 Agentd、App Server 和本机 mock 回复，覆盖受理和智能绑定、正式使用前的撤回、未派发退出、已派发重开、相同已完成请求的免重发。没有对外调用用户模型。测试名单按程序和完整用例名归并，187 项中已有 6 项 Cell 桥回归，不能重复计数。

原生结果与取证结果分开保留。`checks287.zb64` 记录原命令退出 0，原日志 116,460 字节，SHA-256 `b0a78f6b347173b08c808c1accafd2d1820ade5b5c46972cfd0c84372b69186e`。随后完整日志未通过路径检查，外层作业退出 1。`prewidth287.zb64` 是在前一作业尚未结束时等待输入的状态，不计测试。`restore287.zb64` 是主盘余量不足的另一次启动前退出，未启动构建或测试。`suite287.zb64` 仅从同一日志白名单提取测试名、退出汇总和指定 Cell 标记，保存原件摘要，无需重跑。独立复核以原命令的 rc 为准，核对 187 个编号、完整名称、严格检查、构建身份及四项业务标记。路径检查的失败与重新提取同时保留。

**[已验证]** 5 维现有序列桥将 2×2 输入经本机加载的真实序列读头折算为标量，将值放到输出的首坐标，预测向量全零。两组固定输入得到 10,485,760 和 5,592,405。普通调度必须先具备 Assigned 状态、符合原范围和 NDU 快照的冻结请求、测试许可与独立尝试记录。原控制端和计量端各保留原始事实。队列时间为原夹具给出的 20 微秒，不能解读为实测排队性能。重开时只使用一次已执行的结果，提交修订 1。恢复写入在原测试进程内完成，随后另起独立子进程只读相同 Cell 检查点和当前回复。父进程核对控制日志、计量、Cell 日志、见证与尝试文件均未改变，两个观察窗口没有新的签发端联系。子进程回执对比基于同一测试二进制的调试表示摘要，未产生新跨域凭据。

**[未解决 / 纯概念]** 缺少原始队列采样时，现有路径保留待决且返回 UnmeasuredQueueCost。正式序列路径的测试许可、来源前沿和双日志只属于该序列。269 的受控两维调用沿用其专有控制记录，不能把序列的五维读出转成它的授权或已执行证据。此处未测真实部署签发方、收费、第三方采纳或跨域一致性。

## 同树管道复测

**[已验证]** 在保留原始 187 项日志后，主盘可用容量一度低于早期检查门槛。第二个等待作业 `cont287.zb64` 没有启动测试。经主控重新分配预算，后续程序、输出和临时目录仅用隔离内存盘。新作业要求启动前主盘可用量超过 45.5 GiB，内存盘可用量超过 35 GiB，系统可用内存超过 45 GiB。各次初始采样和每条命令前采样分别保留。没有在主盘重建大目标。`continuation287.zb64` 先把 116,460 字节的旧日志按原始摘要再次核对，之后单独运行 hepta-neuron 的 7 项选定测试，全部通过，跳过 360 项。这 7 项另计。

`cargo build` 和 `just test` 的目标选取与编译配置不同。整包前后检测到 hepta-infer-worker、test_final_use_issuer 的程序摘要有变化。正式 worker 在直接构建时为 94,522,688 字节，--help 只对应此版本，测试套件完成后目标目录的同名文件为 94,557,192 字节。两份 issuer 也分开记账。保留两次测量，不能据此倒推某个时刻内核载入的是哪一份 issuer。Codex CLI 和 local_cell_host 在两次取样一致。独立 CPU 管道不调用上述两个发生变化的程序。

独立管道在同一来源树重新编译两个库的测试程序。与 269 比较，neuron 夹具及示例程序的字节摘要相同，worker-host 库测试程序摘要不同。以原始进程交接记录复算 11 次宿主、4 次物理 worker、12 次客户端，共 27 次启动。两组分别用临时目录，旧记录不计入新执行次数。新报告为 160,536 字节，SHA-256 `de5fabd983c14ec92fdf37dd50ff842b968a3390a41f677ec81a42b5f11df268`。

| 分支 | 受控请求结果 | 撤回与重开 |
|---|---|---|
| 没有收到终态 | 两次读取均为 pending，消费端序号保留 8，未为该待决项运行数值程序 | 来源撤回后 hold |
| 原控制端已有终态 | 首次读回补交至 9，重复读回仍为 9，下一项以 6,291,456 作为第二特征，推进至 12 | 来源撤回后 hold，显式退役两个槽位后为 13、14，状态 closed |

`protocol.py` 用两份实际报告的特征、候选、操作摘要、原始控制前缀、Q24 输出、Q61 检查点和重开顺序逐项核对。每轮测量进入各自的观察和回执摘要，跨轮不要求字节相同。四次真实数值调用使用受限测试驱动；申请不是前述 Unix 序列授权。没有自动重发、外部模型、真实客户或再次授权。

## 306 独立的序列端点测试增量

**主控已在同一私有分支回读端点测试提交 `98c4c7489eb2e113a1ad8867910d5ef51590f702`，父提交为 `546073b4`。** `success306-published.json` 逐项核对两个 blob、父树和实测树。`endpoints.patch` 是基于 287 已发布树的两项测试文件增量。 `wide.patch` 是首次失败的历史草稿，保留用于复核。两者都没有改生产实现、修改使用授权或提升校准资格。不能把两者依次应用。

**[已验证]** 初次只把宽度参数化，运行前格式化树为 `880f15feebed219deecc04504673bf17329afd79`。5 维沿用夹具通过。256 维停在 `cell_sequence_bridge_tests.rs:216` 的 SparseConfig.digest，返回 InvalidConfig，尚未进入数值阶段。零重试结果 1 成功、1 失败、179 跳过，测试命令退出 100，外层退出 1。未格式化草稿记录在 `wide.json`，原机格式化内容及运行时身份记录在 `upper287.zb64`。

`sparse.rs` 第 118–120 行先检查 5 ≤ width ≤ 256，再要求 top_k ≤ floor(width/5) 且 100 × top_k ≥ width。故 top_k=1 仅适用于这个区间内的 5 至 100 维。单一公式 ceil(width/100) 在 252 种允许宽度上都合法，这一点由独立整数枚举复算。只在测试中按此设置最小容量，重新初始化各自的合成作用域与审批。原始五维夹具仍为 1，不改任何既有授权记录。

**[已验证]** 后续独立实测树 `b07161ae23dde47938799c20e3af248a67cc99f8` 的严格 Clippy、两文件格式检查和三项定向测试均成功，跳过 178 项。三项含原五维双输入、五维冷恢复及显式选取的新增 256 维双输入。该端点树尚未重跑完整的 187 项。5 维冷恢复包含子进程只读。256 维验证同进程关闭重开后的完整回执相同、原控制日志及计量日志和 Cell 日志不变、无需再次联系签发者或重新采时。没有把冷恢复或历史重放解释为另一次成功派发。

| 读出宽度 | top_k | 两条实际首坐标观测 Q24 | 夹具断言的已知临时载荷 |
|---|---|---|---|
| 5 | 1 | 10,485,760 和 5,592,405 | 224 B |
| 256 | 3 | 10,485,760 和 5,592,405 | 4,240 B |

载荷是夹具精确核对的已知向量部分 (18 + 2 × width) × 8 B。没有测量进程峰值或吞吐量。读头返回一个标量，其他坐标与预测分量均为 0。256 维的活动比例上界为 floor(3 × 1,000,000 / 256) = 11,718 ppm，低于原始 100,000 ppm 校准下限。两条数值观测都选择 abstain，均未超时且不生成执行权。该上界本身已足以强制弃权，不能据此排除其他同时成立的限制。

**[未解决 / 纯概念]** 没有对中间 250 种输出宽度做运行时逐值验收，没有证明可用的 256 维多坐标学习头、真实输入采纳、跨业务改进或外部许可。两条输入是固定的历史开发夹具。仓库正式序列读头采用的是固定已编码特征和单坐标读出，不会把 269 的两维轨迹或权限自动迁移过来。

## 离线复核

在本目录使用 Python 标准库即可，复核时不启动原生程序或模型。

    sha256sum -c SHA256SUMS
    python3 -IBO verify.py --worker-only | cmp - worker.json
    python3 -IB verify.py | cmp - verified.json
    python3 -IBO verify.py | cmp - verified.json
    python3 -IBO tests.py

`zb64` 先按 Base64 解码，接着 zlib 解压并读取 JSON。内层日志按类型保留命令、退出码、原始大小与 SHA-256；另保存经过路径脱敏、删去依赖编译进度和无关输出的摘录。可逐字节复算的完整运行材料包括控制管道报告和帮助输出。原机完整编译日志、程序二进制、真实账户、运行目录和部署材料不在包内。所有原机空间数值仅是执行前采样。

固定环境使用 Linux、Rust 1.96.0、Cargo 离线锁、单测试线程和 2 个编译任务。独立构建从本人先前 269 的内存构建缓存和只读父源复制，自有新副本按 Git 对象检查 23,025 项物化文件和 237 项索引文件，共 23,262 项。没有把缓存复用写成从零编译。复核器对照 269 树、287 树、两个版本严格检查和 269 同协议原始观测。前一版本的试次仅用于比较，不计为新增运行。

## 私有开发机复验

只在新建专用检出副本、已有可信离线依赖、测试专用文件系统和既有开发授权下执行。固定 EVIDENCE 为本证据目录，CARGO_TARGET_DIR 采用独立目标目录，TMPDIR 使用有权限控制的短路径，CODEX_HOME 使用独立空目录。不得把私有材料送往外部服务。以下复验需要遵循本项目的原生功能运行约束。

    git apply --index --check "$EVIDENCE/host.patch"
    git apply --index "$EVIDENCE/host.patch"
    git write-tree --missing-ok
    cd codex-rs
    export CARGO_NET_OFFLINE=true CARGO_INCREMENTAL=0 CARGO_BUILD_JOBS=2
    export CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0 NEXTEST_TEST_THREADS=1
    rustfmt --check --edition 2024 hepta-infer-worker-host/src/{native_app_server,native_run_control}.rs
    just clippy --locked -p codex-hepta-infer-worker-host --no-deps -- -D warnings
    cargo build --locked --offline -p codex-hepta-infer-worker-host --bin hepta-infer-worker
    "$CARGO_TARGET_DIR/debug/hepta-infer-worker" --help
    cargo build --locked --offline -p codex-cli --bin codex
    cargo build --locked --offline -p codex-hepta-infer-worker-host --bin test_final_use_issuer
    cargo build --locked --offline -p codex-hepta-neuron --example local_cell_host
    export HEPTA_COGNITIVE_TEST_CODEX_EXE="$CARGO_TARGET_DIR/debug/codex"
    export HEPTA_NATIVE_CAPTURE_TEST_TMPDIR="$TMPDIR"
    just test --locked --retries 0 -p codex-hepta-infer-worker-host --success-output immediate
    just test --locked --retries 0 -p codex-hepta-neuron --lib -E 'test(/^cell_journal::tests::temporal::v2::mixed::successor::initialization::selected::/)'
    N=$(find "$CARGO_TARGET_DIR/debug/deps" -maxdepth 1 -type f -executable -name 'codex_hepta_neuron-????????????????')
    W=$(find "$CARGO_TARGET_DIR/debug/deps" -maxdepth 1 -type f -executable -name 'codex_hepta_infer_worker_host-????????????????')
    test -x "$N" && test -x "$W" && python3 -IB "$EVIDENCE/observe.py" "$N" "$W" "$CARGO_TARGET_DIR/debug/examples/local_cell_host"

复验时确保每个库只有一个被选中的测试程序。进程重开测试需要 Linux /proc 和 Unix 套接字。不要单独启动需要配对的 --ignored 入口，勿使用既有客户目录。两个离线试次使用各自的临时目录，时间与回执字节允许变化。

如需独立复验端点增量，回到前述 287 已发布树的干净副本根目录，仅应用 endpoints.patch。使用相同私有测试环境，三个选择器共同执行。新增测试为显式忽略项。

    git apply --index --check "$EVIDENCE/endpoints.patch"
    git apply --index "$EVIDENCE/endpoints.patch"
    git write-tree --missing-ok
    cd codex-rs
    rustfmt --check --edition 2024 hepta-infer-worker-host/src/cell_sequence_bridge_{behavior_tests,tests}.rs
    just clippy --locked -p codex-hepta-infer-worker-host --no-deps -- -D warnings
    M=sequence_reader_provider_v1::tests::host_tests::integration::async_host::cell_bridge::behavior::
    just test --locked --retries 0 -p codex-hepta-infer-worker-host --lib --run-ignored all --success-output immediate -E "test(=${M}real_cell_inputs_change_numeric_output_and_commit_original_bound_receipts) | test(=${M}maximum_readout_width_preserves_original_score_and_abstention) | test(=${M}cold_pending_recovers_original_two_wal_result_without_reexecution)"

端点试次恢复了临时工作副本的原始 287 源码后核对树。不同测试程序的哈希单独记录。若继续复用该编译目录，下一次要先核验对应程序来自所选树。
