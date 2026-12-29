# LEARN-261 · 已受理 Cell 后续请求的原控制回读

**[已验证]** 在本地开发副本上，先前只允许读取已有 Cell 决策的独立程序现在能从同一控制请求的持久特征终态补齐一次 Cell 提交。缺少终态时保持 pending。冷重开原请求返回同一检查点且不再查控制端。来源更新、撤回或退役后恢复请求均停在审批之前。没有上线或调用第三方。

| 项目 | 值 |
|---|---|
| 254 父树 | `da2023f8b6aa72e408ecbd930e1a98ce99bba4c9` |
| 格式化后实测树 | `48af88a18524279ccebd0a8a20490972342b1902` |
| `host.patch` | 28,539 B，SHA-256 `9179739561827e599d7719e664526c5739f32bc4bb8830b3c7942be4f3233b5a` |
| 非测试客户端 | 4,406,344 B，SHA-256 `8fdedffdf1124e8e5f8f67f7b7388a5ea3772c8211ea07be5b1acde2e30d85c8` |
| 同树库测试程序 | 14,848,840 B，SHA-256 `83ce22b519148873b6640fdba475d895102698f1295f51fb8f618699c4fdfb03` |
| 离线依赖 | 1,533 个包，三项 trnm 均锁定 `878b8f9bbdd03b642ff9745283126232fa83210e` |

## 实现与边界

**[已实现]** 库入口 `cell_population_selected.rs` 第 230 行的 `recover_selected` 需要原计划、编码器、只读返回端口、精确原输入、原时钟及本次宿主审批。它仅适用于已初始化群组的后续步骤。本次增加的内部检查只允许该操作携带完全匹配的待处理项，核实原始来源、共享头、首步历史、前沿、槽位和写入代次。普通初始化、继续和退役仍使用原来的等待规则。审批通过且确有待处理项才进入原来的 `recover_step`。已提交的重试要求当前见证一致。不同的后续状态不能通过旧历史重新生效。

独立 Rust 示例新增 `--local-development-v1 recover-local-v2 CONTROL_SHA NOW_MICROS DOCUMENT EXPECTED_SHA`。两个摘要由受控调用者提供。当前目录必须是独占、稳定路径、可恢复的本地副本，含原 origin 和 child 日志、见证、`local-cell.control`。客户端在匹配开发配置的请求上以原角色和原输入重新编码，同时检查持久请求、模型、控制分配、保留、主体绑定及原记录摘要。原控制文件须已存在，采用原控制所有者的打开和加锁方法，采用只读 `neuron_feature_record` 查询。它不提交、保留、指派、执行、结算任何新控制工作。Cell 所有者的打开允许正常恢复，成功补交也会写 Cell 日志与见证，整个命令不能视为全程只读。

**[未解决 / 纯概念]** 示例仅覆盖明确受控的单字节 Temporal V2 输入和开发控制身份。测试中的原始特征来自仓库既有 RecordedModel，使用隔离的本地 submit、reserve、assign、begin 流程与测试时钟。特征终态成功时普通控制状态仍为 Assigned，零实际令牌或费用结算。实际生产宿主仍须验证身份、有效授权、原始时钟、真实观测与模型绑定。需要 worker 双重事实的宿主仍应核对原 worker 执行记录和控制记录。这里不能代替其 `recover_neuron_feature_v2` 路径。没有模拟第三方授权，未外发、重训或证明真实用户采用和效果收益。

## 两项进程实验

修正后的独立驱动在两个新临时目录共记录 27 次直接进程启动，含 18 次固定库测试入口和 9 次非测试客户端。另有一次由夹具内部启动、退出码经夹具核实的发布前独立读取。嵌套过程仅留外层断言和观察标记，不另算直接驱动回执。

| 情况 | 结果 |
|---|---|
| 终态尚无 | 控制端四条记录 1,635 B。Cell 已见证受理及实测队列，消费端共享序号为 8。两次 CLI 重开都读到原请求且没有终态，文件完全不变。来源端另一槽推进后，旧恢复保持 hold，连读取回调也未进入 |
| 已执行但未交付 | 既有受控端口执行一次，原结果由同一测试进程保存到发布前独立观察结束。补入控制端的实际数组和测量通过原 API 形成第 5 条记录，控制日志共 2,120 B，追加 485 B。核对重建结果与原端口完整返回相同 |
| 恢复与幂等 | 两次试验中待处理阶段的 Cell 文件和见证相同，控制日志前四条也逐字节相同。成功轮客户端以原 t=65 输入和 t=90 的同域开发时钟补交，消费端序号 8→9，修订 2。t=91 再次冷开只取当前见证，不重新读取控制。代价为原队列 3 加已测等待 1，延迟 20，均为受控微秒值 |
| 后续与撤销 | 原宿主继续 t=66、76，随后撤回来源。客户端回读停在审批前，两个明示槽位分别退役，序号 15→16→17。重开再次停止，原宿主仍能核对三个历史锚。全轮没有改写原控制文件 |
| 254 对照 | 与直接完成路径的请求、检查点、共享序号与分区修订一致。共享帧摘要不同，保留其日志身份，不能宣称全库字节一致 |

**[理论可行]** 若外部调用者保证原文件映射和独占、新鲜选择、同一时钟与审批，且恢复只读取原有特征记录，则一次正常补交消除该待处理项。后续同输入只在当前见证相符时返回已有决策。前提不成立、缺少队列记录、缺少终态、持久写入不确定时，仍需原流程独立解决。没有证明断电下的任意故障恢复或双端原子性。

## 验收与首败

定向原生 33/33，另跳 333 项。整包 387/387，7 个目标，零跳过和零重试，按目标与完整用例名保留 254 的 385 项。包内及示例严格 Clippy、常规 Clippy、五件 rustfmt 和 fix 均退出 0。保留 imbl 补丁未使用、依赖 SequenceFeatureCacheV3 的 len 提示及 rustfmt 的稳定版配置提示。无关格式化改动在编译前已恢复。两次程序摘要完全一致。

第一次驱动 `observe_initial.py` 在 host-control-wait 返回后只接受测试名紧接 ok，无法解析中间的 READBACK261 观察行，导致驱动和外层作业退出 1。该次没有可计入的完整流程回执。该作业其余命令包括整包均成功。修正版本 `observe.py` 仅允许固定测试名和 ok 间出现 READBACK261 行，同时保持单项成功、进程状态与输出检查。本次同一客户端与同一测试程序重新取证，驱动退出 0。首次提交预构建作业的通信响应超时，按同一幂等标识取得终态，以一份实际构建回执计。

## 离线复核

    sha256sum -c SHA256SUMS
    python3 -IB verify.py | cmp - verified.json
    python3 -IBO verify.py | cmp - verified.json
    python3 -IBO tests.py

全部 zb64 文件按 Base64、zlib、JSON 次序解开。entries 与 base 用于重建目录树及补丁，support 包含引用源。ledger261 含核对过 Git 对象的 9 件既有源文件。submitted 为初稿。native261、run261、runb261、clean261 为移除机器标识的作业记录。before 与 baseline254 是上一轮全包和对照资料。复核器按原生字段编码重新计算 Cell 语义、特征请求、运行时、输出与终态回执，逐进程核对实参、CLI 标准输出字节、前后文件身份、原始提交锚、实际事件与变化计数。client_events 按操作、状态、来源与消费端见证序号排列。完整本地控制内容和请求仅含隔离夹具数据。主机路径已替换，不能据此重算未脱敏的编译日志。没有归档程序二进制或整套 Cell 数据库。只凭归档可复核已记录的观察和源码关系。

## 原生复现

仅在 254 同一树的干净私有副本上操作。使用全新的独立 CARGO_TARGET_DIR、已就绪离线依赖、Rust 1.96.0、just 1.58 和仓库的 nextest。EVIDENCE 指本材料目录。下方过滤器为两个新增用例的直接入口，完整定向正则另见 verify.py 的 FILTER。

    git apply --check --index "$EVIDENCE/host.patch"
    git apply --index "$EVIDENCE/host.patch"
    git write-tree --missing-ok
    cd codex-rs
    export CARGO_NET_OFFLINE=true CARGO_INCREMENTAL=0 CARGO_BUILD_JOBS=2
    export CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0 NEXTEST_TEST_THREADS=1
    cargo build --locked --offline -p codex-hepta-neuron --example local_cell_host
    just test --locked --retries 0 -p codex-hepta-neuron --lib --success-output final -E 'test(/^cell_journal::tests::temporal::v2::mixed::successor::initialization::selected::local_control::/)'
    just test --locked --retries 0 -p codex-hepta-neuron
    just clippy --locked -p codex-hepta-neuron --example local_cell_host --no-deps -- -D warnings
    just clippy --locked -p codex-hepta-neuron --no-deps -- -D warnings
    just clippy --locked -p codex-hepta-neuron

确认独立目录中的测试可执行程序唯一后进行实际交接。

    FIXTURE=$(find "$CARGO_TARGET_DIR/debug/deps" -maxdepth 1 -type f -name 'codex_hepta_neuron-*' -executable)
    test -x "$FIXTURE" && python3 -IB "$EVIDENCE/observe.py" "$FIXTURE" "$CARGO_TARGET_DIR/debug/examples/local_cell_host"

测试驱动会把受控原件输出到标准输出，限定私有目录保存。实测使用原树 23,260 路径，23,023 逐文件核对，其余 237 项沿用研究与实验目录索引。最低检查点剩余磁盘 73,209,827,328 B。本次专用缓存和构建副本已释放。
