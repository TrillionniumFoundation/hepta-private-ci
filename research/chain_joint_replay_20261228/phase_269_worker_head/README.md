# LEARN-269 · 保持控制身份的双进程 Q24 请求与独立恢复

## 实现的范围

**[已实现]** 开发宿主和 worker-host 的库测试程序用一对短时管道处理明确同意的一项请求。原控制者持有打开的 DurableInferenceControl，先提交、保留、指派、记录开始，再给独立进程一次请求。对端从固定 2×2 Q24 参数表计算目录与头身份，经实际的 InferenceWorker::load_model、run_neuron_features_receipt、unload_model 得到结果。控制者从收到的数组和测量重新构造同一回执，核对原请求、运行时、输出、完整回执和 DENY_ALL，随后通过原控制 API 写入。两种请求摘要使用不同的规范编码，归档分别核对。

本轮新增两个显式忽略、需配合启动的 Rust 测试。原有 Delayed 的准入步骤提取为 admit，老测试保留原先的模型和调用逻辑。改动触及四项，正式二进制的入口和库签名不变，没有新增依赖。独立的非测试示例 local_cell_host 沿用 261 原文件。Python 只启动本地固定的测试与客户端程序、原样转送请求回执和记录证据，没有计算或代写数值输出。

**[未解决 / 纯概念]** 正式 hepta-infer-worker 的 native-app-server 入口要求 Agentd、独立最终使用授权、文本请求及相应属主。此处只运行其 --help。真实 CPU 头的 GatedHeadCpuDriverV2 由仓库明确限制在 cfg(test) 内，本轮遵循该边界。没有把 Q24 输入发往正式文本入口，没有应用层签票、独立角色、计费、真实用户调用或模型效果测量。正式需要双日志的宿主仍须经 run_authorized_feature_v2 与 recover_neuron_feature_v2 核对许可、原任务范围和 worker 实际执行摘要。新的受控实验不提供这些条件。

来源与 Sparse 同伴沿用原有受控夹具。原候选包只给出间隔 30 和代次 2。开发选择另有固定的数值头、参数目录、运行时元组及绑定原候选摘要的新 bundle。只在新建消费端前登记。没有修改旧模型、旧授权或原始控制记录。时钟是同域测试值，限定单请求、一个写入世代和显式保留。头的实际局部耗时按原样归档，内存计量只覆盖张量与临时分配，不涵盖系统内存、进程启动或管道等待。没有用开发时钟推断端到端时延。

**[理论可行]** 在原文件映射稳定、开发宿主独占、控制端保留原采样、调用者仍选择同一来源及合同等前提下，已受理请求只能经相同输入和原控制结果补交。当前见证已提交则重开只返回该决定。完整撤回来源后停止进入审批及控制查询。这里的边界覆盖受控调用和重开，不证明任意并发、断电、回滚或跨端原子提交。缺失终态不构成重新发送的授权。

## 固定构建

| 对象 | 身份 |
|---|---|
| 261 直接父树 | `48af88a18524279ccebd0a8a20490972342b1902` |
| 269 格式化后树 | `0b22a2dad2817bb8791f3927f97b618471ccef45` |
| 四文件 host.patch | 22,374 B，SHA-256 `eb2d093d2658e7b6da09200b8db61d65d4b6cadd748f0f002957092a817a78eb` |
| 锁定的三项 trnm | `878b8f9bbdd03b642ff9745283126232fa83210e` |
| 260 的单独命令帮助对照 | 树 `5a5ffdffa4a9bb0e952770a74be1dcab5cffa006`，仅比较 CLI 使用说明 |

父树有 23,260 项，新树 23,262 项，237 件研究和实验路径仅核对索引，其余真实物化字节与模式逐文件回核。主机单独建立 Cargo 目录，元数据 1,533 个包。三个预备作业按原状保留。第一次检查到早先缓存缺少目标 Git 对象路径。第二次切换到完整锁定对象并完成父树叠加后遇到预检脚本缺少 meta 名称。第三次在主盘空间门槛停下。三次均未启动实际构建。随后仅清除本次临时副本中独立缓存的重复 evidence 目录，复核父树，构建目标改在单独内存目录。保留磁盘和内存的检查仅针对采样点。

## 两条合成流程

**[已验证]** 两次新建目录的调用共启动 27 个被观察进程，包含 11 次宿主夹具、4 次独立 worker-host 测试程序和 12 次独立 Rust 示例。转发脚本和两个版本的 --help 未计入 27。两次都使用固定的 269 程序组。宿主主动选择、保留控制锁，先写满四条控制前缀再经标准管道转送请求。每个控制文件只容纳一项请求。原控制文件在本项的受理与恢复间始终相同。首步与后续新任务各自使用专有的单请求控制文件，未验证多请求共享额度。程序许可和账本未移交给转发脚本。

| 开发请求 | 本次输入 | 实际 drive | 实际 prediction |
|---|---|---|---|
| 首个 MemoryRead，t=50，两组分别执行 | [16777216, 0] | [8388608, 0] | [0, 4194304] |
| 待恢复的 MemoryRead，t=65，仅有终态组执行 | [0, 8388608] | [2097152, 4194304] | [0, 0] |
| 独立冷开后的下一条，t=66 | [0, 6291456] | [1572864, 3145728] | [0, 0] |

1. 两次首步初始化真实计算的数组和检查点相同，耗时记录不同，所以回执摘要也不同。独立进程另初始化 Sparse 同伴，随后原控制端在新任务 t=65 形成 1,652 B 四条记录的逐字节相同前缀。
2. 未取得终态的一组仅作受理和等待。未启动 t=65 的 worker。两次真实客户端冷读为 pending。来源撤回后返回 hold，未进入审批或控制查询。待决项没有被清除。不能据此推断任意实际未决任务绝无执行。
3. 有终态的一组由同一控制者在收到真实数组、测量并核对后追加 487 B，控制文件变为 2,139 B。在此处明确不给 Cell 同步成功确认，保留已开始但未完成的语义，随后正常退出。没有人为中断进程。原客户端重新打开并一次提交，消费端见证序号 8→9、修订 2。再次重开读取同一当前见证，不查控制端，不二次执行。
4. 新进程 t=66 读回此前检查点的第一维，按原 V2 编码器投影为 6,291,456，实际作为第二个特征输入。下一次物理输出已改变，重新打开客户端核对修订 3、序号 12。来源两个槽位撤回后，旧请求恢复返回 hold，当前任务重放也不可用。两个独立显式操作把消费端序号推进到 13、14，之后恢复仍为 hold，状态查询为 closed。全程未自动切换新代或发布新授权。
5. 四份物理回执的账面常驻张量分别为 112 B，瞬时 48 B，队列值 0。t=65 的局部测量为 52 微秒，恢复后保留该值，另有开发时钟下的宿主队列值 1。数值从实际输出读取，不用这四次调用估计吞吐。

复核器从固定清单与实际输出核对 Gated 头、目录、定义、输入、原请求和本地 worker 的不同摘要，逐项核对回复、两端测量和无权状态。它用归档的实测 drive 和预测值复算原隐式欧拉递推与 Q61 检查点摘要，并对三个固定输入验证整数等式。复核不执行模型、联网或启动 Rust。两个试次的 23 个外部阶段都核对前后文件集合和摘要，按见证记录宽度复查共享序号。四次局部进程交接另核对输入、回复字节和等待时控制文件的摘要。独占与调用方控制均为开发测试前提，进程观察未替代第三方验收。

## 原生回归与仍未通过的检查

**[已验证]** 格式化与四文件 rustfmt 检查均退出 0。codex-hepta-neuron 原有 387 项全数通过，同 261 的包名和测试名逐项相同，另跳过新增的交互入口。已有 7 项定向回归包含在 387 项内。worker-host 按 model_worker::tests:: 定向通过 21 项、跳过 159 项，包含单独运行过的 1 项。新增两个受控入口在 27 次进程启动的驱动中按全名和 --ignored 运行。这里没有全仓测试通过的结论。

**[未解决 / 纯概念]** hepta-neuron 严格 Clippy 退出 0。第一次 worker-host 检查向已带 --tests 的 just 包装命令重复传参，工具退出 1。修正参数后 --no-deps -- -D warnings 退出 101。父树和本轮同一 Git blob `9879a974af05c094450fe4fe3c02335035fd23b1` 的 native_app_server.rs 第 485 行 run_once 有 8 个形参，超过 Clippy 默认的 7 个。单独的普通 Clippy 退出 0 并保留该警告。两包分别执行 just fix --locked -p 包名 --allow-staged --no-deps，退出均为 0，自动修改数均为 0，前后复核树相同。构建还保留未使用 imbl 补丁及依赖警告。后两项不能冲抵 --deny warnings 的失败。

## 后续接入边界

**[已实现]** 同一树的 hepta-infer-worker-host/src/cell_sequence_bridge_v1.rs 第 66、158 行已有 SequenceReaderHostV2::dispatch_prepared_cell 和 recover_cell_step。入口要求预先完成的来源选择、Cell 调度准备、原控制者 Assigned 状态、相同 scope 和 NDU 快照、冻结的计划、独立资源与尝试记录。按原计划从控制者和 worker 两份记录核对。

**[未解决 / 纯概念]** 这一入口所用 cell_sequence_reader_v1.rs 与 cell_sequence_input_v1.rs 要求 5 到 256 维的序列读出和 HCSQ0001 格式。本次两维 Temporal 路径只使用独立测试进程、固化参数及其原始控制日志。后续可单独对已有合格序列请求与许可做配对复读。要继续当前两维路径，仍需适配该语义的正式提供者、有效授权及原 worker 计量日志。两条路径的申请和回执不能相互替代。

## 可重复运行

以下命令用于私有离线证据目录，使用标准库。复核不要求重新编译。

    sha256sum -c SHA256SUMS
    python3 -IB verify.py | cmp - verified.json
    python3 -IBO verify.py | cmp - verified.json
    python3 -IBO tests.py

zb64 表示依次以 Base64、zlib、JSON 解码。entries、base、submitted 和 host.patch 用于核实初稿、格式化后每个 Git 对象及两棵树。support 按 Git blob 绑定 34 份相邻源码。reference260.json 摘录旧构建摘要，未收录其原机二进制或完整旧日志。bootstrap 是三次构建前退出与两次预检。native269 绑定提交前后树、编译、定向回归和帮助输出。live269 的 experiment.trial.log 为 160,536 B 原生驱动输出，SHA-256 为 `2a120c099c0be8b8001c9ff06e2c89bd1f7a13c7c02181c6c9d9c320a19f56b9`，含独立试次合成文件、控制端原文、各进程投影和同一测试输入。归档未保存完整 Cell 数据库和程序二进制。主机调用去除个人路径与运行标识，编译日志省略依赖逐条进度等行，无法从摘录复原脱敏前日志字节。before 为 261 全量测试名对照，lint269 等保留回归与工具状态。

要在受控开发副本重做，须先准备 261 父树和原有锁定的离线依赖。EVIDENCE 指本包的绝对位置。CARGO_TARGET_DIR 指向独立新目录。避免在现有服务、用户目录、共享状态日志上执行。运行需要两套库测试程序配合，不能单独运行全部被忽略用例。真实 CPU 功能复验仍须按项目算力规则安排，私有源与回执不得交给外部服务。

    git apply --check --index "$EVIDENCE/host.patch"
    git apply --index "$EVIDENCE/host.patch"
    git write-tree --missing-ok
    cd codex-rs
    export CARGO_NET_OFFLINE=true CARGO_INCREMENTAL=0 CARGO_BUILD_JOBS=2
    export CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0 NEXTEST_TEST_THREADS=1
    cargo build --locked --offline -p codex-hepta-neuron --example local_cell_host
    just test --locked --retries 0 -p codex-hepta-neuron --lib -E 'test(/^cell_journal::tests::temporal::v2::mixed::successor::initialization::selected::/)'
    cargo build --locked --offline -p codex-hepta-infer-worker-host --bin hepta-infer-worker
    "$CARGO_TARGET_DIR/debug/hepta-infer-worker" --help
    just test --locked --retries 0 -p codex-hepta-infer-worker-host --lib -E 'test(=model_worker::tests::neuron_feature_worker_projects_exact_inference_control_receipt)'
    N=$(find "$CARGO_TARGET_DIR/debug/deps" -maxdepth 1 -type f -executable -name 'codex_hepta_neuron-*')
    W=$(find "$CARGO_TARGET_DIR/debug/deps" -maxdepth 1 -type f -executable -name 'codex_hepta_infer_worker_host-*')
    test -x "$N" && test -x "$W" && python3 -IB "$EVIDENCE/observe.py" "$N" "$W" "$CARGO_TARGET_DIR/debug/examples/local_cell_host"
    just test --locked --retries 0 -p codex-hepta-neuron
    just test --locked --retries 0 -p codex-hepta-infer-worker-host --lib -E 'test(/^model_worker::tests::/)'
    just clippy --locked -p codex-hepta-neuron --no-deps -- -D warnings
    just clippy --locked -p codex-hepta-infer-worker-host --no-deps -- -D warnings

调用端独占两个临时目录。驱动只接受明确选择的程序，启动一次后保持原控制者存活。先确认没有并发任务改写这些程序。需要保留输出时写到新的私有文件。重跑产生的本地瞬时测量、程序内容、帧和回执摘要可变化。不要用重新生成的内容替换已归档回执。

重跑时将 observe.py 的标准输出另存到 PRIVATE_REPORT。运行 `python3 -IBO verify.py --new-local-trial "$PRIVATE_REPORT"` 可按同一协议复核单次新记录。这个模式单独核对进程间交接与状态演进，程序所属 Git 树、构建选项和身份仍需另行固定。
