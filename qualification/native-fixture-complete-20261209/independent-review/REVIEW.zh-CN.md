# Native fixture 十文件候选：独立源码与覆盖边界复核

## 结论

**该候选保留了 7b19 已有的 Supervisor 原生子进程生命周期测试目标。它没有把 7b19 的真实 Agentd + Matrixd 产品组合替换成受控替身：7b19 的这两个 paired 测试原本就是受控协议子进程。** 本次把父测试 executable 中的相同 handler 抽成小型专用 binary，降低 fixture 的完整文件复制/散列成本，同时保留真实 PID、Unix socket、信号、生产 Supervisor/UnixProcessDriver 和 FleetRegistry 路径。

**本轮九个目标用例最终得到通过记录，不能证明生产双 daemon 集成或五对生产 daemon 冷接管已经闭合。** 原测试与本候选都没有运行产品 `codex-hepta-agentd`、`codex-hepta-matrixd` 的工作循环，也没有真实 Matrix 同步。另一个可运行的 R4 qualification 覆盖真实双产品 daemon + Synapse，但它是独立 feature/runner，当前九项未包含，而且现代码并不在活跃双 daemon 存在时重建 Supervisor。

本审查没有发现这次 handler 抽取删掉既有生命周期断言的阻断错误。应当按“原生受控子进程 fixture 修复与目标回归”发布。若发布主张包含生产双 daemon 或十个生产子进程的完整接管，则证据范围仍不足。

## 身份和方法

- 仓库：`/workspace/scratch/ef27b88c9cac/hepta-native-fixture-complete`。
- 基底/实际 HEAD：`7b19b2269f57776d464d0f5364dd601a2765ba2b`。
- 八文件 donor：`211dee7384275f10d68d3e6bd084ce20dde3a17a`；另两文件只改测试临时根。
- 完整十文件 patch SHA-256：`baee3b9d599be4556c623ca54f2b1a4173908caab53e2bbf0c9e170e6e3a03c3`。
- 独立检查程序：`compare_sources.py`。只读本地 Git blob、源字节、既有 tar/JSON/JUnit；没有导入产品代码，没有构建、模型/行为测试、远端调用或候选修改。
- `SOURCE_COMPARISON.json` 记录十个候选的完整 SHA/Git blob，并逐项匹配原 SOURCE_PROVENANCE 和 FINALIZATION 的 as-run 文件。六个移出的 handler 函数体逐字相同；三个测试、`test_config`、binding 和 kill helper 的函数体逐字相同；从 `PairFleet::start_all` 到其等待、关闭及配置 helper 的整个区块逐字相同。
- `READ_MANIFEST.json` 区分完整字节散列与实际语义阅读区间。本报告的“现有覆盖”是源码中的可执行断言，不擅自转换成当前候选的已执行结果。

以下代码位置均相对于上述仓库；除明确标记 7b19 旧行号外，对应当前候选文件。

## 1. 必须纠正的版本事实

7b19 的 `hepta-supervisor/tests/paired_process_product.rs:241–255` 使用 `std::env::current_exe()?.canonicalize()?`，将同一个测试 executable 安装为 release 的 Agentd 和 Matrixd 两个 program，参数为 `--exact paired_child_process --ignored --nocapture`。旧 `paired_child_process:527` 根据 `HEPTA_MATRIXD_CONTROL_SOCKET` 选择自己文件中的 `run_agent_child` 或 `run_matrix_child`。

旧 `run_matrix_child:638–676` 从 Supervisor 注入的环境变量回显身份与代数，返回真实 `std::process::id()`，但 `agentd_connected: true`、`matrix_sync_connected: true` 是第 669–670 行的固定值。它没有连接另一个 Agentd、读取 Matrix durable store、登录 homeserver 或执行 Matrix SDK sync。旧 Agent child 同样只是响应 Health 和特定 draining generation，`running_turns: 0`、`drained: true` 对这个不接工作负载的替身成立。

候选 `paired_process_product.rs:249–262` 改为 `cargo_bin("hepta-supervisor-paired-fixture")` 和显式 `--paired-process-fixture` 参数。新 `src/bin/paired_fixture_support/mod.rs` 的六个 handler 函数体与旧版完全相同；只发生位置/可见性/函数签名排版变化。新 bin 根据同一个环境变量选择角色。

因此，“real pairs”在这些用例中准确指**真实 OS 进程与 socket 对**。候选及旧版第 41 行“real agentd+matrixd pairs”注释容易被理解成两个生产 daemon；建议在下一次说明性变更中明确该范围，不应以测试名作为产品身份依据。本审查未更改已格式化候选。

## 2. 保留的真实生产路径与原断言

| 被验证关系 | 当前源码入口与断言 | 结论及限制 |
| --- | --- | --- |
| release 安装、allowance、完整字节校验 | `paired_process_product.rs:256–270,283–290`；生产 `hepta-fleet/src/release.rs:234–303,690–704` | 仍走真实不可变 release 复制及全文件 SHA/长度检查。只更换被安装的 fixture executable，不绕过散列。小 fixture 的延迟不代表大型生产 executable 的同等延迟。 |
| 原生 spawn/health/identity | `UnixProcessDriver`；`hepta-supervisor/src/unix.rs:160–185,188–225,486–552,649–724` | 真实 PID、UDS、请求/响应 envelope、代数、根目录、incarnation/epoch 校验仍由生产 driver 执行。仅证明 driver 消费受控回复；被回复的连接健康状态本身不是生产观察。 |
| 两对中指定一对 restart | `paired_process_product.rs:77–119` | 两个目标 PID 都变；spawn/runtime generation 符合精确增量；Matrix 绑定新 spawn；整个 peer `PairRuntimeFence` 不变。函数体与 7b19 完全相同。 |
| 五对十进程 recover/adopt | `:121–178` | 先启动五对，断开一次探针连接，drop 旧 Supervisor，再真实 `recover`；报告无 fault；十个接管后 PID 与此前完整向量相等。保留真实进程存活和接管路径，但父协调进程没有被 SIGKILL。 |
| Matrix-only crash 与其他四对隔离 | `:180–191,361–388` | 对观测到的目标 Matrix PID 真正 SIGKILL；等到新的 Matrix PID 且 pair healthy；其他四对两种 PID 均保持。没有断言受害 pair 的 Agent PID/代数不变，此缺口在 7b19 已存在。 |
| 关闭、探针断开 | `:450–497,542–561` | shutdown 5 秒、health 等待 60 秒、drain 2 秒、stop grace 1 秒等原值不变；空/半帧 EOF 以及写到已关闭连接只影响该连接。没有新增 skip 或 retry。 |
| nextest 隔离 | `.config/nextest.toml:118–127` | 两个用例在 nextest 独立测试进程之间串行；原 Mutex 只能隔离同一 libtest 进程。新增 test group 不调整原 watchdog；它没有排斥所有其他 package 的并发负载，也不证明并行五对场景吞吐。 |

新 binary 与 Cargo/Bazel flags 都仅定位 `hepta-supervisor-paired-fixture`。`defs.bzl:429–453,589–650` 将该 bin 纳入 Cargo-like runfile 映射，并将共享 handler 作为 integration compile data。这里的链接压缩是在缩减 fixture 文件体积；本次静态审查不重复宣称独立验证了每个平台的 DWARF 解压语义或 Bazel 实际运行。

## 3. 另外两处临时根和 native capture 变化

`hepta-matrixd/src/control.rs` 生产代码前缀逐字不变，SHA 为 `4d3afc4d00e0bdae4619b63de318058d6776540248d150c4e5a7d8f864784824`。变化仅在测试设置：明确接受短、可写绝对根，创建真实数据库和 socket，并检查实际 socket 长度。原 `MatrixDurableStore::open`、`MatrixdControlServer::bind`、真实 UDS request/response 和取消/join 不变。

但该测试的 `state:672–688` 仍接收 `FakeTransport`。第 970–974 行由测试直接调用 `connections.set_agentd_connected(true)` 与 `set_matrix_sync_connected(true)`，再检查 Ready/Fenced。因此本轮该方法通过证明真实 control server/store 与连接状态投影契约，不能证明产品网络任务已真正互联。

`hepta-supervisor/tests/daemon_product.rs` 从 `let workspace = root.join("workspace")` 开始的全部运行与断言后缀相同。它真实启动 `hepta-supervisord`，检查单实例、0600、错误/超长 frame 隔离、重启 epoch、roster 和 SIGTERM；它只注册 Agent，**没有启动 Agentd/Matrixd pair**。`native_capture_driver_host.rs` 的变化同样是临时根与 socket 长度检查，原 Native capture 工作路径没有被替换。

两项新增设置不应和 donor 的 child binary 抽取混称为新的产品网络修复。短根解决 fixture 几何/可写性；旧裸 `MatrixDurableError::Unavailable` 已丢失底层 errno，不能仅凭本次绿转来唯一归因为 `/tmp` quota。

## 4. 既有其他 e2e 能补什么

| 现有入口 | 实际参与者与断言 | 当前覆盖边界 |
| --- | --- | --- |
| `hepta-agentd/tests/supervised_two_agents.rs:33–155`；`support/fleet.rs:129–135,402–404` | 两个真实 `codex-hepta-agentd`；App Server/home/独立 cognitive store；杀死/重启 A，B PID/服务/记忆保留，旧 ingress 失效。 | Agentd 产品覆盖；没有 Matrixd。 |
| `hepta-agentd/tests/supervisord_product_e2e.rs:52–71,89–100,299–330` | 独立子进程执行真实 `run_supervisord`；注册真实 Agentd wrapper release；五 Agent 运行、daemon 被杀后恢复接管、旧/new epoch、PID/fence、upgrade/rollback/peer 隔离。 | 真实 Supervisor daemon 实现 + 五个真实 Agentd；`install_release` 没有 companion Matrixd。 |
| `hepta-matrixd/tests/real_synapse_e2e.rs:438–457,666–715,975–1118` | 单个 R4 用例启动两套真实 Agentd/Matrixd，接 pinned 本地 Synapse；真实加密消息、重复事务、网络故障、sidecar SIGKILL、更换 generation 和 peer 隔离。LLM Responses 是确定性 mock server，不是模型能力实验。 | 直接补足“生产两个 daemon 互联并处理真实 Matrix 流量”。Matrixd 带显式 `real-synapse-e2e`/SDK failpoint qualification feature，须如实披露。不是默认 feature/no-failpoint 的发布二进制证明。 |
| 同一 R4 的 `:988–1007,1074–1092` | Matrix-only kill 后明确断言目标 Agent PID/spawn/runtime generation 不变、Matrix PID/fence 变化；完整 Agent restart 后两 PID/generation/fence 更新、peer 不变。 | 比受控五对用例更强地覆盖受害 Agent 不被连带重启；只涉及两对。 |

R4 的两个 `Supervisor::recover` 出现在 harness 初建（5008）和注册阶段（5406）；后者有 `ensure!(!self.started)`（5394）。源码没有在两套产品 daemon 都活跃时 drop/recover Supervisor。因此不能把“两个真实 daemon 重启恢复”混同为“Supervisor 冷接管两个活跃产品 pair”，更不能推到五对十产品进程。

`hepta-matrixd/Cargo.toml:22–26` 要求 `real-synapse-e2e` feature；默认 package 扫描并不执行它。其 E2eEnvironment 要求真实 source root/HEAD/tree/dirty 状态、产品 binary SHA、构建工具和 manifest，缺失时硬失败，没有替身或 skip 路径。当前九项 JUnit 中也确实没有该名字。

## 5. 本轮结果的精确表达

我只读解析了原 `native-final-evidence.tar.gz` 中两份 JUnit，而非只看汇总 receipt：

- 第一轮 selected：9 个用例、5 pass、4 fail、0 skip。五个通过是 Matrix control、Supervisor daemon、closed probe、五对和两对；五对 54.338 秒，两对 15.320 秒。四个失败原因为找不到被清理的 `codex` executable，原 XML 和日志保留。
- pinned CLI continuation：仅重跑那四项，4 pass、0 fail/skip。该轮 `codex` 文件 SHA `350f09fdb6bc74995e558751ea09debc198d98f32d79352055a7a82c8431bc02`，不是另造产品替身。
- 所以准确表述为“九个目标用例分别已有通过记录；第一轮 5/9，指定四项续跑 4/4”。它不是同一轮 9/9，不是重跑后的完整 49-package 绿转。
- 实际 source composition 是 `7b19 + 原 identity/overflow CellSplit V2 + 十个 fixture 文件`。十个发布文件与 as-run 相同，不等于已经直接测试了仅含十文件的独立 pristine tree；正式 CI 仍需按最终真实 commit 运行。
- FINALIZATION 记录 scoped fix 与最终 fmt exit 0、原格式失败保留、格式化后没有再做行为测试。本只读复核没有追加行为执行。

## 6. 最小后续补齐方案

### A. 先将既有受控断言补到其名字承诺的范围

一个很小的后续测试改动即可在五对用例 Matrix-only kill 前后保存/比较目标 `PairRuntimeFence`：目标 Agent PID、spawn/runtime generation 保持；只有 Matrix PID/incarnation/epoch 按对应恢复语义改变；Matrix attached generation 仍等于原 Agent spawn。不要把整个 fence 做等值比较，因为 Matrix PID 应改变。保留四个 peer 的完整向量断言。该补充不需要新 daemon 或新模型，不调整任何 deadline。

另外，五对现测试只比较接管后的 PID 向量，可同时比较 Agent spawn/runtime、Matrix attached generation 与原 pair fence。这样闭合“接管不偷偷改变代数”的具体漏项，仍只是受控 child 的机制契约。

变更后仅需既有 scoped 入口（在真实源 checkout、原 repo toolchain 和明确的短根上）：

```sh
HEPTA_TEST_SOCKET_TMPDIR=/absolute/short/private/root just test --locked -p codex-hepta-supervisor --test paired_process_product -E 'test(=two_real_pairs_restart_one_without_peer_pid_churn) | test(=five_real_pairs_adopt_all_ten_children_and_isolate_one_matrix_crash)' --retries 0
```

这是下一步方案，**本审查未改动或执行**。通过不能替代下面 B/C 的产品覆盖。

### B. 产品双 daemon 的现成最小执行入口

复用已存在的一项 R4，不编写新的简化 Matrix 替身、不伪造 fixture manifest。匹配其真实前置环境时，直接入口为：

```sh
/absolute/source/codex-rs/hepta-matrixd/tests/fixtures/run-hermetic-synapse.sh --source-root /absolute/source --source-mode exact --artifacts-dir /absolute/new-artifacts
```

`--source-mode exact` 要求真实 clean commit；对开发中的 dirty 候选如使用其现有 `diagnostic` mode，必须保留 non-exact 状态，不能出具 exact/promotion 结论。当前 runner 明确绑定 `/opt/homebrew/bin/python3`、Bash 和 Apple/Xcode 工具链（脚本 9–54、105–109、2878–2917），因此**不能把这条命令直接送给 Linux Rog 并预计成功**。需要匹配的既有 Mac runtime；如要 Linux，需要单独审阅的 runner port，保留同等来源/工具/产品/清理绑定，而非删除现有门槛。

R4 原固定 deadline、pinned Synapse、真实产品 binary、failpoint 规格和错误日志都保持。结果只能关闭双产品 daemon 的具体流量/故障隔离契约。没有执行之前，该项仍是未核实，而非“原九绿自然包含”。

### C. 若目标是生产双 daemon 的冷接管

最小增量是给 R4 的初始双 pair Ready 后（现第 678–682 行）、首次业务消息前加入一次真实 Supervisor detach/recover 阶段：

1. 保存两个 `PairObservation`、四 PID/driver incarnation、spawn/runtime generation、Matrix fence 及 release 完整文件身份。
2. 明确释放旧 Supervisor/health probes，原进程保持运行；用相同 registry、`UnixProcessDriver`、相同配置 recover。不能先恢复新 owner 再 drop 旧 owner而制造重叠所有权，也不能靠额外 `kill/start` 冒充 adoption。
3. 在原 READY_TIMEOUT 内确认 recovery faults 为空、四 PID/代数/产品身份与此前相等；记录恢复前后 release 检查；再让既有加密业务消息和后续 crash/restart 场景全部执行。
4. 对成功和失败都沿既有 process ledger、显式 stop、历史 PID 缺席和 socket 清理路径收尾，原 failure 保留。

这新增一个明确的待验证命题：**真实活跃 pair 能被新 Supervisor 接管而无需替换进程，随后继续服务。** 它可以复用现有两对产品/已经注册的模型响应，无需再增加模型调用；需要新的源身份、协议/结果记录。它仍不是五对十个产品进程的容量结论。如果发布明确要求五对，须另设五对真实产品的容量资格测试，不能从“受控五对 + 真实两对”相加得到。

## 建议用于发布说明的措辞

“保留生产 Supervisor、UnixProcessDriver、FleetRegistry 与真实 OS PID/socket/signals，抽出与旧版逐字一致的受控 child handler，缩小原生 fixture release 体积；串行指定 nextest pair 场景并提供可验证短 socket 根。九个目标用例分别取得通过记录，原失败、续跑和 source composition 均保留。本修复不宣称生产 Agentd/Matrixd 双 daemon 或十产品进程冷接管已由这些目标用例验证。”
