# Hepta / Trillionnium：当前实现、科学证据与剩余距离

本文件接续[原始完整报告](REPORT.zh-CN.md)，状态时间与精确执行身份见
[当前检查点](CHECKPOINT_CURRENT.json)和[blocker 台账](BLOCKERS.json)。本次报告与证据集成的源码准备记录保留在[准备原件](refresh-source-20261202-fadf/PREPARATION.zip)。
历史原件、失败、跳过项和已消耗终测保持原样。18:22:56 UTC、20:28:51 UTC 与 23:00:55 UTC 的旧检查点分别[保留](CHECKPOINT_20261201_182256UTC.json)、[留存](CHECKPOINT_20261201_202851UTC.json)和[本轮归档](CHECKPOINT_20261201_230055UTC.json)。本轮接续 D5 完整原件回读、D6 的首次真实失败、显式持久历史修复稿、Provider 一致快照源码、完整测试字节关系和本地分片源码；同时补充实际 provider/cost 路径及新的原始研究。各历史阶段按自己的执行身份描述，源码审查、原生执行、原件保全与科学结果分别标记。

## 1. 对原目标的直接判断

**授权的 Agent 轨迹驱动本地 Cell 学习、共享可验证能力并逐步学习路由，是可实现的系统方向。现有代码和实验证据支持若干必要组件；还没有支持“用户越多必然越强”“自发产生有效组织”或“已经形成综合所有模型优势的独立 foundation model”的系统级结论。**

最适合当前结构的路线，是让固定表示上的小读出、局部线性算子和受保护更新采用解析求解，把需要新表示的部分保留为可训练模块。模型更新、数据来源、执行事实、成本、未来效用和付款分别验收。它们可以组合，但其中一个通过不能给另一个授予真实性。

当前最明确的科学负结果仍是原独立终测：固定候选在 1,902 个新样本中答对 1,564 个，同时造成 61 个旧样本回退，违反事前冻结的零回退门。已使用的数据池保持 consumed；本轮增加的保持性生命周期拒绝，不会把旧池重新变成未见数据。[原终测](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/918f45490bfa6cf87964d187f7e5481fa70c19f0/qualification/dense-calibrated-router-results-20261201/FINAL_RESULT.zh-CN.md)、[生命周期修复](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7832)

## 2. 已经实际推进到哪里

以下结果各自绑定自己的提交、构建和执行环境。通过数是该次完整指定范围的结果，不能相加成一个统一部署版本。

| 路径                                     | 已取得的实际证据                                                                                                                                          | 当前边界                                                                                                                                                                                                                                                                                                                           |
| ---------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Native turn → Memory → 当前 Replay grant | `9a80492e…` 产品的最新 Linux 资格原件包含 1,202 个通过、13 个原跳过、5 个必需控制；签名 issuer 在同范围 test-target build 后冻结，测试/fix/fmt 后身份一致 | 新资格的 Mac ARM 两次均未取得 runner；真实用户授权与语义编码器仍开放；D2 原提交结果仍 UNKNOWN；D3 观察到本次已存记录但未 ACK；D4 普通测试 1,229 通过、1 失败；D5 普通 1,230 通过但第二个显式 parent 失败；D6 八包普通 1,284 通过、1 失败、19 原跳过，四个 parent 未到达；显式持久历史新稿尚未原生验收，完整 owner 组合仍无通过结论 |
| 实际 worker CLI 显式采集                 | 已新增 `--capture-native-turn-record`，在真实 factory 附加有界 owner；仅新鲜、成功结算的调用可导出；已有真正启动 worker 子进程的测试源码                  | 新产品 `8e58ace3…` 的首轮 Linux 资格实际 1,203 通过、4 失败、13 原跳过，四个失败 fixture 的窄修后，新 Linux 原始日志 1,207 全通过、13 原跳过、0 重试；完整归档独立回读通过；本轮 Mac ARM 取消、零步骤，原因 UNKNOWN                                                                                                                |
| 数值 Cell 边                             | 原生非线性上游、固定宽度/摘要/代际绑定，完整资格 250 通过；结构目标和两种结构选择 257 通过                                                                | 两种候选和一条边是显式定义的搜索空间                                                                                                                                                                                                                                                                                               |
| 公平 flat 对照                           | 259 个原生测试通过；独立拟合相同特征的 flat 头，与原 Cell 路径的完整 Q24 输出一致；失败和未选候选成本保留                                                 | 证明了机制一致性；尚无组织结构优于匹配 flat/ensemble 的独立任务证据                                                                                                                                                                                                                                                                |
| Session/Pong/Memory/Skills 回归          | Session Linux 500/3、Windows 372/23；Pong 第三 Intel 506/0/3；Memory 两平台各 285/7；Skills 175/0，均有完整原件回读                                       | 数字分别为通过/跳过或通过/失败/跳过；原失败、条件性提前返回、平台未运行项保留                                                                                                                                                                                                                                                      |
| COST 数字解释                            | default 与 `arbitrary_precision` 两个真实配置各 18 通过、8 原 ignored；4 个新增控制均实际执行；旧 `1e999` 歧义在原版本复现                                | 8 个 ignored 未执行；成本声明的语义一致性仍不证明物理来源或 useful work                                                                                                                                                                                                                                                            |
| 消耗终测的生命周期                       | `d5acca…` 与 `614b…` 各自的 243 原生库测试、3 个 Python 拒绝控制通过；3 个 release examples 仅构建；study 真实 exit 3                                     | `614b…` 的两 router 执行完成但各 56 候选均不合格；Blob CI 在 Fence setup 失败，检查器未执行                                                                                                                                                                                                                                        |

上一次 18:22:56 UTC 检查点读取的 Hepta main，已从本次初始审计的 `a50fce5f…` 前进到 `7898157a…`，新增的是另一条工作的 typed boundary-solver candidate handoff。已读这三份新文件：它检查声明、字节绑定和 candidate 发布，不验证数值求解真伪，也没有接通普通 Memory owner 或赋予模型激活权限。本次报告刷新没有重新查询两个 main；既有资格继续绑定各自原提交，不能借其他 main 变更自动升级。[该次合并](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/7898157a33d95e552891c40e203448f961e08129)

原件及读回入口：[Replay](native-replay-46611617062/ubuntu-24.04/README.md)、[新 CLI 首轮完整失败](native-cli-failure-46631150649/README.md)、[Pong](relay-pong-46610137229/README.md)、[恢复的历史原件](restored-artifacts-20261201/)、[生命周期](lifecycle-46622462661/README.md)、[checkout 修复后的完整回读](lifecycle-614/README.md)、[Cell flat](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7830)、[COST 双配置](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/10f3122ffc841080ce55b7beec07716111511280/evidence/owned-cost-json-feature-20261201-fadf/qualified-53b/README.md)。

### 真实 CLI 接入与生产 Memory 接入的差距

此前 `with_observation_owner` 只有测试调用，普通 worker factory 默认没有 capture owner。本轮已把 opt-in 接到实际可执行程序，保留原 stdout 模型结果，向 stderr 只写路径、字节数和摘要的收据。目标须为调用者已有的 canonical、0700 私有目录；文件为 0600，使用 create-only 发布。既有文件、符号链接和并发覆盖会被拒绝；完整序列化仍受原 64 KiB 上限约束。[源码 #7838](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7838)、[真实 CLI 测试 #7839](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7839)、[七包资格 #7841](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7841)

窄修后的产品为 `a468dec1a7b91e39c82b82f989c292853ce87294`，资格源码为 `2a27cc6eb7a8b42d4553437f54fe6f455398893a`。新 run `46636965034` 的 Linux 作业实际成功，完整原始日志显示 1,207 通过、13 原跳过、0 重试；fix/fmt 步骤成功。完整归档独立回读通过：506 个实际 Git 源码对象逐项一致，40 个成员及 38 项清单完整，10 个必需用例全通过，三份可执行文件在测试、fix、fmt 后均保持冻结身份，源码差分为空，临时目录实际清理。完整解码日志 160,091 字节也与主审计独立获取的日志一致。[成功原件](native-cli-success-46636965034/README.md)保留完整范围和 13 项原跳过。Mac ARM 作业 `142605915375` 取消，runner 0、步骤 0；其 annotation 读取返回 403，本轮具体原因 UNKNOWN，未重试。

首轮四个失败均原样保留；修复只补 fixture 的私有目录权限、正确 signer 名称及诊断。上述完整新资格已经完成，不能据此删除首轮失败或补写未执行的平台结果。

这个接口记录当前 worker 自己的调用，默认关闭。它没有拦截任意第三方 Agent，也没有建立隐藏推理链采集。导出文件不能重新构造私有 `NativeObservedTurnV1` 权限；capture、Memory 写入、Replay、训练和共享需要各自的当前授权。目录身份复核的威胁范围是稳定的私有 owner 目录；它没有提供抵御恶意同 UID 换目录的完整 dirfd 隔离。发布后的目录同步失败可能留下文件，所以失败处理不会自动重跑推理或删除身份不确定的文件。

该旧版本普通入口缺少具体 Memory owner。新的显式 dev 接线已加入普通 Agentd 启动与实际 Worker 调用端：Agentd 使用独立 UID 的签名 current-cut/recovery owner，Worker 将本次私有 live turn 生成的记录送往受限写入口；外部 JSON 仍不能变成私有 `NativeObservedTurnV1`。首轮构建失败后的依赖修复和锁资格已经完成；D2 两个平台的七包测试通过，但随后实际 owner 写入 parent 失败，真实 Worker 正向组合尚未执行，不能写成整条路径已通过。[原缺口读回](production-owner-readback/PRODUCTION_OWNER_READBACK.json)、[Agentd 接线 #7879](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7879)、[Worker 调用端 #7880](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7880)、[D2 #7896](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7896)

### 具体 Memory owner：Linux 跨身份服务通过，真实写入组合正在验收

owner A 产品 `f641cc8c…` 的显式初始化、私有目录和密钥权限、有效 UID、排他 owner 锁及固定 operator 公钥绑定已有独立资格。原 Ubuntu 作业完整执行 Agentd 包：283 个测试身份中 **277 通过、0 失败、6 个原 ignored、0 重试**，三个 owner CLI 必需用例通过。原锁更新与检查成功且锁字节未变。原 ZIP 的 202 个成员、200 项清单和 155 份实际 Git 源码完成独立回读；它保存可执行文件身份，没有保存 ELF 字节。Mac ARM 原作业取消、零步骤，原因 UNKNOWN。A 的历史结果仅证明初始化，不含后续跨身份 RPC 或 Memory 写入。[A 完整证据 #7866](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7866)

后续 B 资格 `b1785f32…` 已取得实际结果。Ubuntu 作业完整 Agentd 包 **282 通过、0 失败、8 个原 ignored**；另以同一冻结测试 executable 显式执行跨 UID parent，**1 通过、0 失败、2 个同 binary 用例被 exact filter 排除**。该 parent 实际运行四个子调用，分别核对允许的 UID 65534、拒绝的 UID 65533、状态和撤销语义。九条命令按 preflight、构建、清单、完整测试、显式 parent、fix、fmt、差分顺序成功；最终 fix/fmt 后没有再运行测试。五个冻结可执行身份保持一致。原 1,099,694 字节 ZIP 的全部 212 个成员、210 项清单和 159 份原始源码完成独立回读；另两份 pin 的原字节未在该 ZIP 中留存，已按固定 Git 身份分别恢复，不能把原归档改称完整依赖闭包。[B 实际运行](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46694673041)、[B 固定资格](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/b1785f328b5a99da77b50b1e8ffd09023b7959e2) 完整 Linux 成功和 Intel 失败证据现已在独立 [#7897](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/85bbca1e98b2fc4a1552deb3cdf21f92eedd1ac8/qualification/dev-memory-owner-rpc-terminal-evidence-20261201-fadf/README.md) 可达。

同一 B 轮的 Intel macOS 为 **275 通过、7 失败、8 个原 ignored**；跨 UID parent、fix 和最终 fmt 均未执行。六个失败明确报告 endpoint 的 `02710`/group 检查，另一失败仅记录 initialize 成功断言未满足。不能给第七个补写没有记录的 stderr。独立 Mac 物理诊断确认：新 endpoint 若继承非当前 group，直接 chmod 后 setgid 位会消失；将本次新建目录归到当前有效 group 后，同一 inode 能保留 `02710`。这是独立复现的夹具机制，原失败没有记录实际 stat，二者的证据边界保留。三份夹具的窄修先设置自身 group，再断言真实 UID/GID/mode；生产权限检查没有放宽。[夹具修复 #7886](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7886)、[合并产品 #7887](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7887)

B 更早的两个 formatter epoch 各有 Linux/Intel 原失败：先是缺少 DotSlash，再是 BUILD 属性顺序；四份 ZIP 各 174 个成员、172 项清单、159 份原始源码，已完整回读，原生执行均为零。后续成功不消除它们。三个 epoch 的 ARM 取消原因仍 UNKNOWN。原旧数据库回退断言也没有删除：新增逻辑快照和 sidecar 诊断的用例在 B Linux 实际通过（0.265 秒），在 B Intel 也通过（0.706 秒）；更早的独立 musl 失败仍保留，其根因未被证明为 WAL 或 SQLx close 缺陷。[原 musl 失败](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46647328717)、[原前置诊断改动](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/22b55227b758b90ba0078afc915f9fc7272ba5cd) 四份完整前置失败及其实际读回已在 [#7894](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0dc6d0ded6eb501879ea04fb91118e2ef495c3c4/qualification/dev-memory-owner-rpc-preflight-evidence-20261201-fadf/README.md) 可达；证据发布没有重跑这些作业。

新 D 产品已加入默认关闭的 `--dev-memory-owner-file` 和 `--remember-native-turn-with-dev-owner`。它先取得独占 recovery，再建立共享读和专用受限写入口；签名 Begin/Check/Ack 绑定 nonce、head、操作及当前 cut，Pending 或结果未知不得自动重放写入。Worker 保留原模型 stdout，逐项核验完整 receipt，并把原私有 live-turn 能力留在进程内。记录仅获 `ProvisionalAgentPrivate`、无 KG、无 Replay、训练/采用/奖励均未授权。[服务端与写入口 #7872](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7872)、[receipt 控制 #7881](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7881)、[真实 owner/Agentd 物理用例 #7884](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7884)

D 首轮资格 `8378004d…` 保留七个完整包、31 个必需身份、17 个 ignored 身份和三个精确且唯一的跨身份 parent；原 24 个纯控制通过。[#7890](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7890) / [run 46708422809](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46708422809) 的 Linux 与 Intel 均在 fixture-binaries 编译退出 101：生产协议使用 `serde_json::Value`，但该依赖只在 dev-dependencies 中声明，实际报 E0433。两平台尚未进入清单、原生测试、显式 parent、fix 或最终 fmt；ARM 取消、runner 0、零步骤，原因 UNKNOWN。两份原失败 ZIP 各有 561 个成员、558 项清单和 541 份选定源文件，已完成完整回读，并在 [#7898](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/88c359131efcedf260b500071e68288bc8fd0052/qualification/dev-native-owner-compile-failure-20261201-fadf/README.md) 保全。同一证据中的 D2_PREPUBLICATION 仅是九个资格文件的准备记录，不含 D2 原生结果。

窄修把已有 workspace 依赖移入生产区，不改 wire、权限或超时。产品 `66f5a6f035308c2538fd99fe583629ce8c97aaba` 还包含独立审阅的真实 Worker 正向组合用例。其 [Bazel 锁资格 #7893](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7893) / [run 46717477827](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46717477827) 已实际通过原九条格式、锁生成、锁检查、查询和差分命令，生成的锁字节未变。这只闭合该源码的锁准备门，不等同于所有仓库 CI 或组合资格通过。

### D2：普通七包通过，真实 owner 写入仍失败

新资格固定 `674d37b241e814ec241f95dc234a355da1db7fe8`，对应上述 `66f5…` 产品。它保留原三个 parent，并加入 `native_worker_live_capture_reaches_separate_dev_owner_and_cold_memory` 作为第四个；完整普通清单保留 18 个 ignored 身份，31 个必需用例仍逐身份验收。[#7896](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7896) / [run 46722255971](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46722255971) 已实际终态：

| 平台 / 原 job          | 七包完整普通测试                            | 显式 parent 0：B 跨 UID 协议                   | 显式 parent 1：D 实际 owner 写入 | 其后                                       |
| ---------------------- | ------------------------------------------- | ---------------------------------------------- | -------------------------------- | ------------------------------------------ |
| Linux / `142910541836` | 1,227 通过、0 失败、18 ignored；31 必需通过 | 1 通过，2 个同 binary 用例被 exact filter 排除 | 0 通过、1 失败，退出 101         | parent 2、parent 3、fix、最终 fmt 均未到达 |
| Intel / `142910541336` | 1,225 通过、0 失败、18 ignored；31 必需通过 | 1 通过，2 个同 binary 用例被 exact filter 排除 | 0 通过、1 失败，退出 101         | parent 2、parent 3、fix、最终 fmt 均未到达 |
| ARM / `142910542022`   | runner 0、步骤 0；取消原因 UNKNOWN          | 未执行                                         | 未执行                           | 未执行                                     |

parent 1 使用显式合成记录，真实 Worker 正向组合另由尚未执行的 parent 3 验收。两个失败均只留下通用协议错误：“dev native record response did not confirm the write”。原归档没有 owner Current/Pending/Ack、Memory cut 或 Agentd 的内部阶段诊断，临时目录已经清理。因此 **Memory 是否提交仍为 UNKNOWN**；不能从错误推出零写入，也不能把它归因为超时、权限、receipt 或某个已知内部步骤，更不能自动重试。parent 2 的 wrong-cut 拒绝和 parent 3 的实际 Worker 正向组合都没有执行。

两份完整原 ZIP 各有 590 个成员、587 项清单、543 份实际 Git 源文件，独立读回通过；49 个冻结可执行身份在实际到达的原生阶段后保持一致。除了独立 issuer，其他 executable 字节未保留。该结果是“普通包通过、显式写入失败”，不是全流程资格通过；两份 wrapper wall 和 waited-child CPU 也不是完整物理成本。两平台完整终态现已在 [#7906](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c58ffd0376df3a6cd6c54bfdaa8ed191c3c69d95/qualification/dev-native-owner-d2-terminal-20261201-fadf/README.md) 可达；#7898 仍只保存 D1 原失败和 D2 准备记录，二者不混用。

为下一次新源码诊断，已发布两份独立 draft：[服务端与客户端 #7904](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7904) 固定 `56d7842ccacc2bd5a65ff26d33565f804acc051e`；[失败现场与测试 #7905](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7905) 固定 `d124eb77381dca419a0ceba49167fe251171da82`。27 个封闭阶段码只标记实际调用位置，不携带 record、token、路径或底层错误正文；客户端仅接受 `request_rejected`、原 `agentd protocol error: ` 前缀和完整阶段白名单，再生成静态消息。failure-only helper 保留两个原始结果、经签名核验的 owner Head，以及确认停止 Agentd 后复制数据库的只读观察，不打开原数据库做迁移，不重放未知写入。正向用例和 helper 使用现有 SQLite 只读 shim，保留原 SQL、断言、时限和写入顺序。

这两份源码的原 `just fmt` / check / diff 已实际通过，但 **新的编译、原生测试、Clippy 和组合资格仍为 NOT_RUN**。它们改进可观察性，尚未证明修复 D2 原失败；`MemoryCall` 错误仍不能说明提交有无，`AfterMemoryReturn` 也只是原 Memory 调用返回过 `Ok`。后续 Linux e3 尚在准备，原 D2 失败与 UNKNOWN 不被覆盖。

### D3 / D4 / D5：generation 契约已修正，完整 owner 组合仍未通过

D3 资格 `31df130de5c5244cff52ffc1c8f8b22b59f30b6e` / run `46738735141` 的七包普通测试实际 **1,227 通过、0 失败、18 原忽略项**。第一个跨 UID parent 通过，第二个真实 owner 写入 parent 失败，其后的两个 parent 和 fix/fmt 均未到达。新增的只读故障观察区分了两个不同阶段：第一次受控输入停在 Begin 之前的 host 状态检查，第二次停在 Memory 返回后的 generation 检查。第二次输入对应的恢复数据库实际存在一条 revision 1、`ProvisionalAgentPrivate` 记录，owner 却仍停在 `PendingRememberNativeRecord`，没有取得这次操作的 Ack。它证明了本次有界数据库观察中的“已存记录但未确认”，不证明任意旧 UNKNOWN 都已提交，也不能自动重发写入。原 D2 的提交结果仍是 UNKNOWN。[D3 原件与诊断 #7912](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7912)

D4 产品 `9c9b6809f337415c0511d1b69ef7df42ce6d257b` 修正的是实际生命周期契约：Running 的 current generation 为 spawn generation 加一。服务端在 Begin 前和 Memory 返回后都复核真实 Running 状态及完整 readiness，客户端对成功存储回复要求同一 spawn 身份和该 Running generation；错误回复不能获得存储真实性。新增三个状态控制，保留其余生产权限检查。两次状态观察仍不是横跨所有 owner 的原子租约，不能据此宣称跨进程事务已经原子化。[产品修复 #7911](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7911)

D4 完整资格 run `46751094911` / job `143014114357` 执行了 **1,230 个普通测试：1,229 通过、1 失败，另有 18 原忽略项**。34 个必需身份中 33 通过、1 失败；四个显式 parent 和 fix/fmt 尚未执行。唯一失败为 Worker 的 `native_dev_owner_accepts_actual_sealed_receipt_without_replay_authority`。原 JUnit 只写了通用的“persistence outcome unknown; do not repeat this write”，generation 原因来自独立源码分析，不能补写成原日志的内层异常。共享测试 responder 仍把成功回复的 current generation 写成 spawn generation，既挡住正向用例，也可能使负向 receipt 用例过早退出；因此旧负向 PASS 不能单独证明其内层字段检查已经被触达。完整原 ZIP 的 598 个成员、595 项清单、561 份选定 Git 源码、84 项 pin 及失败后的 49 个冻结 executable 身份已独立核对。[D4 资格 #7913](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7913)、[原运行](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46751094911)

D5 源码 `74acb7ea4160a3d13d2a85880b61de6385626048` 仅把这个共享 mock 的成功回复改为 checked `spawn + 1`：一个文件、4 行新增、1 行删除。原三个用例身份、20 个变异字段、缺失/额外字段、丢回复不重连和无 RPC 拒绝控制均保留。[#7919](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7919) 已发布为草稿。新的完整资格 [#7920](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7920) 固定 `6d9b4a0b8befbb2a09d0377b0fc9744534a09125`，唯一自动 run [46761523135](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46761523135) 已终态失败。完整原 job log 记录七包 **1,230 通过、0 失败、18 原跳过项**，nextest 126.399 秒；第一个跨 UID parent 通过，第二个 parent 在实际 context 调用被原生产门拒绝：查询结果数必须在 1..4 之间。其后的两个 parent、`just fix` 和最终 `just fmt` 均未到达。完整原 ZIP 已实际独立回读：615 个成员、612 项清单、568 份选定原始 Git 源码和 91 项 pin 全部核对；49 个冻结 executable 身份在到达的阶段后保持一致，只有 issuer 的 executable 字节被原件保存。原 reader 的首个错误与修正历史均保留。新的证据容器和单路径 ZIP 例外已经准备；其集成状态以本次审计提交树为准。[D5 完整原件入口](../dev-native-owner-d5-terminal-20261201-fadf/README.md)

D5 执行脚本与 D4 逐字节相同，七包、34 必需身份、18 原忽略项、四个显式 parent、39 控制、原时限和零重试全部保持。91 项 pin 已按实际源字节复核。此次错误与此前 generation 错配不同；后续只修夹具调用，并完整审阅四个 parent 的实际参数与接口前提。通过同一个测试函数前段的断言，不等于已经保留其完整签名回复或通过尚未执行的冷数据库验收；原 D2 UNKNOWN 和本轮未达范围都保持原样。

D6 已修正的另一个源码问题位于原恢复路径：`native_app_server.rs` 的 `reconcile_existing` 重建结果时把既有 `Some(output_tokens)` 置为 `None`，并丢弃此前的 owner `Lost` 与取消／超时边界；`native_control.rs` 的原单调性门会拒绝其中的事实回退。该修复已进入产品 d83a9b0b，D6 的 infer-core 完整包实际 55 通过、1 原忽略项；其中新增 missing-terminal-usage 拒绝控制通过。实际历史正向组合仍在 D6 失败，不能把 core 通过转移给它。修复只在严格的 operation/thread/turn/model/provider 身份关系内保留历史观测，继续实际读取终态；不改 core 门，不生成新的 live capture。若只留有取消意图而缺少原因，保留物理终态并隔离，不伪造正常授权成功或猜测取消类型。

D3 的源/资格准备记录及此前 Bazel 锁原件已分别在 [#7915](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7915)、[#7917](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7917) 保全。它们没有重新执行原 native run，也没有把有界源码准备、普通架构 CI 或原件保存升级为完整 Worker→owner→冷 Memory 组合通过。

### D6：真实历史验收失败；明确持久历史模式是下一次修复

产品 [#7923](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7923) 固定 d83a9b0b17ac34461506d1a9be552932e09f1033。资格 [#7925](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7925) 固定 56a97cb539a7d3d8ddc271b6de402f20210c7657，唯一 [run 46773983623](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46773983623) / job 143094526128 / attempt 1 已失败。八包清单为 1,304 个身份，其中 1,285 个 active、19 个原 ignored；完整 JUnit 为 **1,284 通过、1 失败**，35 个必需身份为 34 通过、1 失败。nextest 为 124.054 秒，四个显式 parent、fix、最终 fmt 均未到达。失败后的 51 个冻结 executable 身份未变化，不代表随后未执行的门通过。

唯一失败是既有函数 native_app_server::tests::real_agentd_worker_accepts_fresh_context_and_rejects_final_use_tombstone 内新插入的恢复矩阵，原错误为“missing actual thread/read terminal correlation”。原 JUnit 没写具体 history case，也没保留底层 ThreadRead RPC 结果；不能把后续源码诊断补写成那次运行实际返回的错误。原 ZIP 为 3,333,392 字节，SHA256 a3343dd8ad7119bb9d82afa8c5358f8d265c5dfc59fd783cb939795f7a4ac94a，635 个成员、631 项清单、596 份选定源码、118 项 pin 已实际完整回读。

固定源存在确定的接口冲突：driver 创建 ephemeral=true 的新 thread，而恢复要求 includeTurns=true；App Server 的 load_live_thread_view 明确拒绝这个组合。普通无订阅卸载等待 30 分钟，因此不能把耗时 0.621 秒的失败归为“断开就卸载”。这是足以解释原正向夹具不成立的源码契约，不是对原 RPC 日志的追认。[driver](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d83a9b0b17ac34461506d1a9be552932e09f1033/codex-rs/hepta-infer-worker-host/src/native_app_server.rs)、[实际 ThreadRead 门](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d83a9b0b17ac34461506d1a9be552932e09f1033/codex-rs/app-server/src/request_processors/thread_processor.rs)、[卸载生命周期](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d83a9b0b17ac34461506d1a9be552932e09f1033/codex-rs/app-server/src/request_processors/thread_lifecycle.rs)

下一次源码候选增加显式 with_persistent_thread_history()。默认仍为 ephemeral，原 v1/v2 admission 摘要字节保持；持久模式另设摘要域，将模式和实际请求使用的两项固定 policy 一起绑定。相同 request ID 改模式在任何模型连接前拒绝，不能把旧未知执行改成新调用。原 ephemeral 夹具保留五个 issuer claim，改为验收真实拒绝、UNKNOWN、占位未释放、journal 字节不变和无新 capture；独立持久夹具使用自己的一个 claim、一个真实受控 SSE 响应，并保留全部十种历史和 wrong-turn 拒绝。

持久模式请求 features.memories=false 与 memories.generate_memories=false，防止该请求默认参加普通记忆生成；host 的独立强制 policy 仍可能覆盖 feature 设置，因此不保证任意 host 没有后台工作或收费。此模式没有授予 Hepta capture、训练、分享、Replay 或付款权限。生产事件写入通常在通知前 flush，但存储失败会被记录后吞掉；文件 flush 也不是 fsync。真实 thread/read 的精确身份与终态仍是恢复条件，不把 TurnComplete 当作无条件持久确认。[session](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d83a9b0b17ac34461506d1a9be552932e09f1033/codex-rs/core/src/session/mod.rs)、[配置合并](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d83a9b0b17ac34461506d1a9be552932e09f1033/codex-rs/app-server/src/config_manager.rs)

截至本次记录，六路径 policy V2 已完成完整差分主审、独立全源复审与逐字节 Git 身份核对；后续 V3 将测试用全局 revalidation hook 绑定 request ID，避免新夹具在共享 libtest 进程中消费旧竞态用例的 hook，非 test 生产文本保持。最终六文件实际原格式准备 18 条命令全零退出，460 行新增、22 行删除；完整排版差分机械应用也逐字节复核。格式后 manifest 为 5a75d501e1a960e0d2c013f94e5b215aa2863428，最终主审为 1f5aa958b67a864477ffbdfcf211a2c765e14893，完整 430,466 字节源码准备包保留 V1/V2/V3、原工具和实际日志。源码已发布为[草稿 #7928](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7928)，head 为 6f7fa3e5ff27a125420ae3c39970a15803e88aa9，唯一父提交仍是 d83，全部六路径及 PR／commit／ref 已完整读回；编译与新原生资格均 NOT_RUN，尚不构成 D6 失败闭合。

D6 完整 reader 在本地环境失联前实际 exit 0。断连后另一次只读下载取回同一 artifact，整件字节/SHA/Git 与原 ZIP 一致，原 reader、原执行回执、原日志、原源期望和原完整 Git tree 元数据也已逐字节保全到不可变对象。旧 READBACK 文件仍在失联文件系统。另一次明确授权的独立回读于 01:21:06 UTC 使用同一原 ZIP、原 reader 和已保全输入实际 exit 0，生成的 21,685 字节 NEW_READBACK 与失联前记录的整件 SHA256/Git 身份恰好相同，完整结果正文由此可复查。它被标为新执行，没有冒充从旧文件系统取回原件；之前十三文件的历史状态未改。原 ZIP 和[新回读附录](../dev-native-owner-d6-terminal-20261202-fadf/NEW_READBACK.md) 保留两次下载与两次 reader 的各自身份，新增回读没有下载 artifact 或重跑 native，原 D6 仍失败。

## 3. 用户、轨迹和独立训练信息不能使用同一个分母

本轮实际下载并校验了 SWE-Gym 的固定任务 Parquet 和官方 OpenHands-SFT 的固定成功轨迹 Parquet。完整字节共 54,023,882；任务数据固定在 `bb94ed9e39bbeb96a7fcbfb533b80f25a7fd59cb`，SFT 固定在 `4aaa5a4a4b5861f4799d2336908760c190ac3b17`。[严格 schema/join 原件 #7836](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7836)

| 观测量                 | 实际数量 | 解释                                                                   |
| ---------------------- | -------: | ---------------------------------------------------------------------- |
| 原任务行               |    2,438 | 11 个 Python 仓库；具有固定 repo/base_commit 和测试材料                |
| 原成功轨迹行           |      491 | 原列仅 `messages(content, role)`，没有直接可用的 instance_id 字段      |
| 可唯一关联的轨迹       |      487 | 精确匹配原问题文本及 repo/version，未做模糊猜配                        |
| 这些轨迹覆盖的不同任务 |      290 | 多条轨迹对应同一个任务，不能作为独立的 487 个未来任务                  |
| 仍有两个候选的轨迹     |        4 | 物理行 135、186、254、312；保留歧义并拒绝猜选                          |
| 当前准入科学任务       |        0 | schema/join 通过不代替特征、目标、许可、完整成本、owner 和未来评价协议 |

随后对同一固定任务表的测试字段进行了完整只读检查：2,438 行中，210 行的 `PASS_TO_PASS` 为空，其余 2,228 行满足事前冻结的非空、无重复、无交集 schema 门。解析错误、重复 instance ID 和其他测试字段类型错误均为零。210 行保留在全分母内；这是软件任务自己的回归清单，不等于 Cell 的跨任务旧能力保持面板。所有行仍未准入科学执行。

上述工作已拆成[任务 schema #7845](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7845)、[补丁与评价绑定 #7846](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7846)、[拒绝控制 #7847](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7847)和[完整证据 #7848](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7848)。相同 29 项绑定控制在原实现实际 24 通过、5 失败，修复 OCI 层描述与 rootfs 约束后 29 通过、0 失败；7 项 schema 控制通过。独立回读核对了全部 34 个 ZIP 成员、33 项清单和实际源码。它们仍是 schema/身份控制，不是任务执行或物理计量。原始 source-head 架构 CI 在 V8 下载阶段失败，原生步骤尚未执行；base-merge 的绿色作业跳过了原生步骤，不能代替完整验收。官方 TestSpec 生成还会读取 `environment_setup_commit`，因此新的准备阶段显式绑定该字段的存在性和值。实际完整读取确认：这份固定 Parquet 的物理 schema 没有此列，全部 2,438 行使用官方 absent-key 的 `base_commit` 回退；此前是潜在接口遗漏，并非这份原件已发生错配。下一阶段按事先固定的规则选取每个仓库首个原 schema 有效物理行，共 11 个仓库；生成或资源失败后不换题。这 11 个固定行的官方生成器现已实际调用并完成独立回读；该生成资格没有执行任务、模型或容器。其后的空补丁 harness 保留两次前置失败，新 e3 已完成固定空基线，详见下节。

这批成功轨迹缺少完整失败尝试和历史 teacher 成本。它能用于研究可获得的行为材料，不能据其条数估算独立用户增益或全成本训练速度。重复、同源和多次尝试应按 task/repo/来源聚类；分割训练与未来评价时也要在这些来源层面隔离。

官方 evaluator 还要求真正的 `instance_id + model_patch` 预测表。SFT 消息不能自动转成合法补丁或 resolved 标签。固定 fork 可读取本地 JSON/JSONL，适合绑定已冻结任务表；快捷 OpenHands 脚本则要求外部 RemoteRuntime，镜像名称仍有 `:latest`，运行前还需绑定实际 OCI 内容身份。Docker client 的 waited CPU 不包含 daemon 持有的容器 CPU。[实际源码契约及 11 个文件 pin](lifecycle-46622462661/OFFICIAL_EVALUATOR_CONTRACT.md)

### 官方 TestSpec 已实际调用；首个空补丁 harness 在任务前失败

第二次准备资格固定了全部 97 份官方源码、11 个事先选定的任务和 53 个依赖 wheel；原 4,409,266 字节 ZIP 的 239 个成员、238 项清单及实际源字节均独立核验。该准备阶段实际发出 65 次 HTTP 请求、读取 48,358,653 字节响应，还未安装依赖或调用函数。[准备资格 #7856](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7856)、[准备证据 #7861](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7861)

首个生成 epoch `01e2443c…` 实际下载并离线安装全部 53 个固定 wheel，却在 verifier 对 pip 脚本首行改写的处理处失败：只完成 10 个包、444 份 payload 校验，11 个官方调用全为 NOT_CALLED。该失败的原件、首次 HTTP 403 和当时没有保留的 installed script/post-source-check 缺口均保留。[原失败运行](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46661064588)

后续窄修仍逐字节比较剩余脚本正文，要求恰好出现原四个脚本，保持全部 wheel、11 个固定行、900 秒和 100 MB wheel 响应预算。新 `5c090077…` 的实际官方调用已成功，原四份 ZIP 的完整字节身份独立回读通过。成功 e2 的 660 个成员、659 项清单、34 份实际 Git 源码和 97 份官方源码均核验；观测为 **53 个包、6,682 份 installed payload、四份实际脚本、12 个物理文件控制、11 次官方函数调用**。五次资源 GET 共 7,306 字节，包含原始一次 404；1,347 个 loaded module-file binding 对应 1,269 个路径。生成得到的是原 TestSpec/程序字符串，**任务、模型、Docker、训练执行仍为零**。[修复 #7864](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7864)、[成功运行](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46668302645)、[完整 reader #7870](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7870)、[canonical 回读报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c4d4598b6b7f49dc2e7ec6b091b60e17fbb95dcc/qualification/official-generation-custody-publish-20261201-fadf/assets/READBACK_CANONICAL.json.gz)

全部原 ZIP 的再次代码仓库发布另有失败，不能与上述独立字节核验混为同一个结论。首个 API publisher 在第 22 个 blob 请求收到 HTTP 422，但响应正文未保留，具体原因 UNKNOWN。随后单次普通 Git publisher 也失败，精确目标 ref 仍未出现；新失败归档的下载只读到 12,582,912 字节，后续同 URL 小范围 GET 返回 403，故这份新失败归档尚无 whole-file 回读，Git 拒绝原因仍 UNKNOWN。原状态不改写为成功，不重试推送，也不更换写入路径绕过可能的权限拒绝。[API 原失败](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46693643875)、[普通 Git 原失败](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46707088885)

首个实际 harness 候选仍固定为原物理行 1957、`Project-MONAI__MONAI-3837`，保留 10 个 FAIL_TO_PASS 和 36 个 PASS_TO_PASS；官方 ID 规范化为小写的事实保留，提交的是空 patch，失败后不换题、不注入 gold patch。不可变 OCI manifest 仍是 `sha256:341499664b410357e225997bd8815ce26c3557d7bbeeaf1e0cc7544764923e0a`。五个源码阶段 [#7899](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7899)–[#7903](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7903) 的最终源为 `13093338bdf14c068a13e90dec7289e63a589bd8`；唯一 [run 46730466876](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46730466876) / job `142940093438` 首轮实际失败。

原 116,588,529 字节 ZIP 的全部 327 个成员、326 项清单已完整读取和校验；[完整原 ZIP](https://chatgpt.com/library?file_id=libfile_fde3_f-1ce917b0c11481918318822cef676234_2a707b49f4e88191b36ca8a6f555e3a2&account_id=personal) 已另行持久保存，对应小型证据已在 [#7909](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7909) 可达。原 outer 记录的 `task_calls = UNKNOWN` 保持原值。内层 supervisor 实际退出 1，首个且唯一的 host command 是 `systemctl show … --property=LoadState --value`：命令退出 0、stdout 为 `loaded\n`，随后原 `owner.start()` 的 `not-found` 条件拒绝。依据这份原始 trace 与固定源码顺序，失败发生在本次创建、镜像 pull 和 worker 调用之前；这是**阶段推导**，不把 outer 的 UNKNOWN 改写成零。outer 随后还因缺少尚未生成的 worker loaded-code 文件而报告 custody 错误，两层原失败都保留。

该首个失败 epoch 实际通过 53 个 wheel / 6,682 份 installed payload / 四份脚本校验、原 12 个物理文件控制和六个普通子进程控制。这些只是依赖与工程控制；任务测试、模型、训练和 useful work 没有得到通过证据，hosted 最终格式和 blob-policy 步骤也未到达。尚无本任务 container CPU 结果，daemon、teacher 和历史轨迹成本依然单列 UNKNOWN；不能把 host `wait4` 或 wrapper wall 当作容器计量。新诊断不会重跑或删除这一失败。

原 action setup 的传递安装器曾使用 `cargo-binstall latest`（实际 1.15.11），不能补称 bootstrap 已全部事前 pin。Driver、子进程、函数和 HTTP 是嵌套计量；Docker daemon、teacher 和历史轨迹成本需要各自来源。

### 空补丁 harness e2 / e3：固定基线首次完整通过

e2 `aad98e5ba3d79943068a750979c1524b905b2403` / run `46743927452` 仍在创建容器前失败：实际 loaded-unit 查询退出 0 且输出为空；带精确模式的 unit-file 查询退出 1 且输出为空。原 outer 的 `task_calls = UNKNOWN` 保留。官方 systemd 源码确认某个版本中“精确模式无匹配”存在返回非零的路径，但这不能补证原 host 版本，也不能把任意空输出的 exit 1 当作不存在。e2 的 207,234,378 字节原 ZIP 已完整读回，624 个成员、623 项清单和 35 份实际源文件核验通过；首次附件保存失败的事实也已保留。[e2 失败原件 #7916](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7916)

e3 改为读取完整、无过滤的 unit-file 清单，只有实际 exit 0 才进入严格解析，并分别核对这两个任务自有 unit 名称确实不存在。原 loaded-unit 检查、创建身份、双 generation、cgroup device/inode、PID/start-time/pidfd、清理与计量门均保留。新 14 个清单控制验证的是解析边界，不是模拟出任务通过。[e3 源码 #7914](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7914)

固定源 `733003ac214179b8098b8948dcf67ae7503e2542` / run [46751880865](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46751880865) / job `143016940662` **实际成功完成这次受控空补丁基线**。原任务、OCI、预算、46 个测试名字和空补丁约束均未更换，实际 task attempt 为 1。原 pytest 输出、官方 parser 和官方 report 三者按实名逐项相等：10 个 FAIL_TO_PASS 全部 FAILED，36 个 PASS_TO_PASS 全部 PASSED，无缺项；原 `resolved=false` 正是该空基线的预期结果。容器内实际读回的候选 patch 为零字节，前后 HEAD/index 与工作区检查保持未应用候选补丁的状态。官方评测脚本自己的 test patch 与零字节候选分开记录。模型调用、训练、采用和支付仍为零，科学准入仍为 BLOCKED。

[完整原 ZIP](https://chatgpt.com/library?file_id=libfile_fde3_f-f3e4efeee6d481919a0ef6c7401bab68_2a707b49f4e88191b36ca8a6f555e3a2&account_id=personal) 为 212,652,690 字节，SHA-256 `356e1050a9aab2b21992d8109391c61ec33a8815f5aac51f7ee321abbe5d9af8`。完整独立读回覆盖 1,049 个成员、1,048 项清单、36 份选定 Git 源码、97 份官方源码、53 个 wheel 与四份实际安装脚本。6,682 项是原运行对 installed payload 的 hash 观测，其中四项按事先固定的 pip shebang 转换核验；不能写成离线又读到了全部 6,682 份安装实物。1,529 个运行时代码来源路径也完成联结，其中 510 份 host runtime 原字节已保留；这仍不是 kernel、daemon 或全部可能代码路径的执行证明。独立 reader 首两轮对文件 mode 和四个脚本转换的错误假设已保留原 exit 1；修正的是离线 reader，没有重跑任务或改写原资格结果。

| 实际成本范围                         |           原观测 | 解释                                                                        |
| ------------------------------------ | ---------------: | --------------------------------------------------------------------------- |
| 外层 driver wall                     | 194.764605950 秒 | 包含主体取证，不含最终 receipt/manifest 写入及 hosted 上传                  |
| 拉取固定镜像 wall                    | 147.334891610 秒 | CLI waited CPU 仅 0.186564 秒；daemon、真实 wire bytes 和内部重试仍 UNKNOWN |
| 官方整个 bash eval 调用              |   6.993498087 秒 | 包含脚本准备与测试；pytest 自身日志另报 3.10 秒                             |
| 任务自有父 cgroup CPU 增量           |      7.758991 秒 | 包含容器启动、观察 exec、测试与清理，不能称纯测试或模型 CPU                 |
| 外层 20 个命令 waited child CPU 合计 |     16.186242 秒 | 已含被等待的 supervisor/worker 子孙，不能再次加上内层命令或函数 CPU         |

父 cgroup 的原 `usage_usec` 从 1,130 增至 7,760,121；差值为 7,758,991 微秒，其中 user 5,626,188、system 2,132,803。原 device 31 / inode 6,942 与创建 owner 相符，实际 PID 2,695 绑定 pidfd；清理后 `populated=0`、进程表为空，原 cleanup 返回且容器已不存在。该证据闭合本次任务自有父 cgroup 范围的工程计量；全机器、daemon、远端 teacher 和历史轨迹成本仍不闭合。后续速度比较必须明确冷启动与复用情景，并保留全部失败尝试。

### 外部 Agent 接入：可借鉴已有框架，但必须另建可信的尝试账本

本轮另行核对了 Microsoft Agent Lightning 的当前 v1 源码 `6d7f272806d0f210f6c98b32081adeccdeb343f7`（提交时间 2026-11-26），完整阅读代理、事件路由、schema、存储及训练配置等八份固定文件。这个版本与早期 v0.2 tracing 文档不同，不能用旧使用说明推断当前接入行为。[固定版本目录](https://github.com/microsoft/agent-lightning/tree/6d7f272806d0f210f6c98b32081adeccdeb343f7)

具体源码揭示了几个会影响 Hepta 接入设计的边界：

- 代理会强制配置的 model、训练/验证 temperature、token ID 等选项，训练还会要求 logprobs；它记录的是处理后的请求。因此直接插入用户现有调用会改变实际采样，不是保持原请求的旁路采集。
- 当前该路由拒绝 `stream=true`。对 SSE 部分输出、用户取消、超时和断连，Hepta 需要独立保留实际发生的片段与终态；不能只导入成功的整段 response。
- 上游调用最多尝试六次。成功事件保留 retry_count，但不是每次真实请求、失败和消耗的完整账本；某些最终 transport error 在事件采集前抛出。要比较全成本，必须在每次实际调用边界记录尝试，并将未知 provider/GPU 消耗保留为 UNKNOWN。
- 事件存储是内存对象，事件 API 接受调用者提交的 model_request/reward。step/model_version 和 JSON hash 可以做关联，不能替代不可变权重身份、独立 owner receipt 或用户的训练/共享授权；`reward_fillna=0` 也不能照搬为 Hepta 的 UNKNOWN 标签处理。

上述发现分别来自固定 [proxy](https://github.com/microsoft/agent-lightning/blob/6d7f272806d0f210f6c98b32081adeccdeb343f7/agentlightning/server/proxy.py)、[代理路由](https://github.com/microsoft/agent-lightning/blob/6d7f272806d0f210f6c98b32081adeccdeb343f7/agentlightning/server/routes/proxy.py)、[事件路由](https://github.com/microsoft/agent-lightning/blob/6d7f272806d0f210f6c98b32081adeccdeb343f7/agentlightning/server/routes/events.py)、[store](https://github.com/microsoft/agent-lightning/blob/6d7f272806d0f210f6c98b32081adeccdeb343f7/agentlightning/server/store.py) 和[训练配置](https://github.com/microsoft/agent-lightning/blob/6d7f272806d0f210f6c98b32081adeccdeb343f7/docs/20-trainer-configuration.md)。本轮没有把该框架安装、运行或复制接入 Hepta。

较合适的接入方式是明确 opt-in 的 framework hook 或保留原请求的采集层，分别绑定用户可见输入、实际工具调用、返回结果、尝试状态和可获得的成本。第三方 Agent 的隐藏思维链、内部激活和不可见候选并不在可采集事实中。外部导入记录应保持自己的来源类型与授权门，不能由 JSON 重新构造当前 Hepta 仅在 live native turn 内生成的私有能力。当前成功 turn 采集接口本来就排除失败、取消和已协调恢复的结果；保留这个能力边界的同时，需要另一份持久尝试/成本账本覆盖这些失败分母。[Hepta 当前 capture](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9c9b6809f337415c0511d1b69ef7df42ce6d257b/codex-rs/hepta-infer-worker-host/src/native_turn_capture.rs)

完整轨迹也不能直接等同于可做 off-policy RL 的样本。不同 teacher 的 tokenizer、动作空间、工具协议和采样分布必须先建立明确映射；仅有文本并不提供可追溯的行为概率。一个 teacher 的成功示范可用于局部监督，但要声称同时获得多个模型的优势，还需要对同一任务观察竞争动作及结果、做共享表示中的能力归因，并验证停止调用 teacher 后的独立能力。

### Hepta 已有真实 provider 与费用通道；Cell 归因和完整分母仍需接通

对固定 D5 / d83 的逐函数审查发现，产品已经有 durable provider attempt intent/terminal、SessionTelemetry 数值 token 和时间、默认关闭的本地 rollout trace，以及实际向费用后端查询的 TurnCostWorker。不能把目前 Cell 的成本缺口说成整个产品没有成本通道。root 的 23 份原始源码以 d83 实际树核对，其中 21 份完整阅读、体积较大的 client 与 SessionTelemetry 按相关函数定向阅读；另一份 42 文件分析包含完整文件和相关函数阅读，固定在 D5，其中被 d83 修改的 Native 文件没有被冒称字节未变。此前准备的两份完整来源 ZIP 仍在失联环境，尚未集成；这里的结论依赖下面固定 Git 源码，不假称已上传那两份包。

| 已有路径                              | 实际语义                                                                                              | 尚不能推出                                                      |
| ------------------------------------- | ----------------------------------------------------------------------------------------------------- | --------------------------------------------------------------- |
| provider attempt owner / SQLite store | 真实 intent 与 terminal；Pending 的 receipt 为 None；Shadow 与 Enforce 模式分别处理写入失败和重复尝试 | 全部物理调用必定被记录、任务可付费、token 等于真实美元账单      |
| transport admission / attempt lease   | governed HTTP 尝试受实际 admission；取消活进程可写已知边界                                            | marker 已进入 transport 等于对端已收到，或进程死亡必有 terminal |
| SessionTelemetry                      | 输入、输出、缓存、reasoning、total token 及时间等真实观测                                             | HTTP headers 返回时间等于完整 SSE/GPU 执行成本                  |
| opt-in rollout trace                  | 保存当前可见请求与事件，有独立 inference UUID                                                         | 自动授予训练权限、覆盖全部有效上下文或保存成功即 fsync          |
| TurnCostWorker                        | 在支持的配置下查询实际费用后端并处理 Priced total_usd                                                 | 所有 provider/失败尝试/历史费用都完整，或已按 Cell teacher 分摊 |

provider 的物理 attempt UUID 与 logical request、rollout inference UUID 分工不同。请求绑定包含 model/provider/thread/turn/kind 和实际 body 等字段，但其中 provider configuration 的摘要不能当作全部配置与凭据的完整身份。ordinary capture 默认排除的失败、取消和恢复项仍需要独立分母。Shadow 允许记录失败后继续；脱离 owner 的 lease 没有 terminal；进程死于 intent 之后会留下 Pending，而不是凭空补一张 Indeterminate receipt。[attempt binding](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d83a9b0b17ac34461506d1a9be552932e09f1033/codex-rs/core/src/model_provider_policy/binding.rs)、[evidence store](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4b989f6c84347da048b597ee31b80c5296eb597a/codex-rs/hepta-evidence/src/provider_store.rs)

原 trace 是 best-effort，本地请求记录可能先于额外 ephemeral context 的最终注入；写失败并不一定阻止模型调用。训练入口应明确接收获准的可见输入、工具动作及返回值，保留变换和来源，不自动导入整个 trace bundle 或不可见推理。缺少上下文时可以提出有特权信息的蒸馏目标，但不能把部分输入称为完整条件下的原策略复制。[core client](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d83a9b0b17ac34461506d1a9be552932e09f1033/codex-rs/core/src/client.rs)、[rollout trace](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/d83a9b0b17ac34461506d1a9be552932e09f1033/codex-rs/core/src/rollout)

费用 worker 的队列、缓存、轮询和停止条件也限制覆盖：队列容量 16,384，try_send 失败可丢事件；最多 4,096 个活跃内存项；每批最多 100 个，轮询窗口 150 秒、请求 timeout 15 秒，连续五次无进展后移除；auth 改变会清缓存。匹配的是观察到的已完成 response，不是所有物理 attempt 的完整账本。Native 里的累计 output tokens 不能再与 attempt 逐条 token 相加，home 路径摘要也不能当作数据库谱系。[实际 TurnCostWorker](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d83a9b0b17ac34461506d1a9be552932e09f1033/codex-rs/app-server/src/turn_cost_worker.rs)

已发布的 [Provider 快照 #7927](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7927) 固定 4b989f6c84347da048b597ee31b80c5296eb597a，唯一父提交 d83。它增加 read_provider_turn_snapshot(thread, turn, max_attempts)：一次 SQLite 事务内选定同一 thread/turn 的完整索引行，用 limit+1 拒绝截断，再复用原 canonical/hash/ID/index/authoritative-intent 解码检查。Pending 和五类 terminal 均保留；max seq 仅为诊断，不是谱系证明、分页令牌或签名。有效 limit 为 1..1000，是行数界，不是单行字节或耗时界。

该 PR 恰好三路径、530 行新增，13 个原源码格式命令实际通过，发布前恢复后的三个文件与此前审阅字节完全一致。六个实际 SQLite 控制已写但 NOT_RUN，包括两个 WAL pool 的并发一致快照、Pending 只读重开、超限整体拒绝和 canonical/index 腐坏拒绝；只读重开不是 crash 试验。当前仅为库 API，尚未接 App Server endpoint、Cell teacher-attempt join、完整物理 denominator 或费用真实性；该接口不改变原授权、存储 schema、模式或 transport 行为。

## 4. 一个可持续增长的系统需要怎样组合

下图是目标架构中的责任关系，不是已部署能力图。

```mermaid
flowchart TD
    A["获准的 Agent 交互"] --> B["来源与当前使用权限"]
    B --> C["固定语义表示与训练事件"]
    C --> D["本地影子 Cell 更新"]
    C --> E["任务来源与成本账本"]
    D --> F["版本化候选与路由图"]
    F --> G["独立未来任务与保持性评价"]
    E --> G
    G --> H["当前 owner 采纳与真实使用"]
    H --> I["可挑战的效用结算"]
    G --> J["拒绝及保留全部失败"]
```

最初的 Cell 应承担能明确度量的工作，例如工具选择、受限候选排序、结果校验或局部状态预测。其输入必须来自真实语义 encoder 或有明确含义的结构化特征；不能使用字符串 hash 填满维度后宣称获得了语言理解。小动作头也不能自动表示任意长文本生成。若最终目标是独立 foundation model，还必须建设可生成、可迁移的共享表示和内部推理能力，并在关闭实时外部 teacher 后验证。

各 Cell 需要共享可解释的接口契约：encoder/schema/归一化/量化尺度/维度/状态代际、适用分布、误差或不确定性校准、限额、当前权限和撤销来源。同一数字向量在不同编码坐标下通常含义不同；带相同维度不代表可以直接交换或汇总充分统计量。

### 高效 Neural Circuit 的实际目标

1. **限制激活与通信。** 每个请求只调度有预算的一小部分 Cell，采用明确的回压、截止时间和故障回退；共享一次 encoder 前向，避免各 Cell 重复编码同一输入。压缩和 batch 必须计入同步/等待延迟。
2. **让连接承担可测的作用。** 给边定义真实数值映射、状态和成本，冻结 generation/digest；通过切边、错配父状态和同特征 flat 对照检查收益是否来自这条边。
3. **学习条件路由。** 选择输入适合的模块，控制置信度和预算；未知分布允许 abstain。原生两结构 selector 是一个可审的起点，尚未实现任意拓扑或自组织。
4. **按边际贡献分配信用。** Cell 加入已有集合后的增益才是它在该组合中的贡献。把每个 Cell 单独相对同一个弱 baseline 的收益相加，会重复计奖；未来任务上的路由成本和负迁移也要计入。
5. **迁移表示时同步迁移下游。** 更新共享 encoder 会使旧 Gram/RHS 和下游权重失效。必须固定迁移语义，或重新计算原授权数据，并保留冷启动/回滚的真实成本。

当前独立 flat 对照是必要的机制检查：在完全相同的固定特征、先验、正则与数值规则下，Cell 组合与 flat 头产生相同函数是合理结果。若希望证明组织的价值，需展示在同质量下减少实际激活/通信成本，或者在同预算下获得新任务收益，并与同特征 masked-flat、完整 flat、直接头和 ensemble 公平比较。[目标与 selector](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7818)、[flat 原生控制](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7826)、[尚未准入的研究协议](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7822)

### 新 Neural Circuit 实验协议与首个可见输入边界

新的科学协议提案 [#7918](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7918) 已把公平比较和实际执行约束写到固定源码中，但原 20 个未绑定项仍为空、准入样本仍为零、DENY_ALL 未改变。它提出最多 256 个训练行、64 维固定表示、两动作加一个 value 的三个可训练输出；uncertainty 和 abstain 阈值保持固定。Cell 的下游使用同一共享表示与上游实际动作变换；相同特征的 flat 对照应先满足等价，不能把等价结构计为能力增益。另一条分片执行比较保持同一参数量、候选和结果口径，必须计入传输、归约、调度和验证开销，本地串行分片源码现已发布，原生执行与实际并发性能尚未验收。

对当前整数 affine kernel，已有一个可用的实现约束推导：原验证器限制 feature、weight、bias 的绝对值不超过 `2^27`，输入维度不超过 4,096。因此单个乘积不超过 `2^54`，每个原累加前缀的绝对值最多 `2^51 + 4,096 × 2^54 < 2^67`，在 i128 范围内。在保留原类型、形状、范围、encoder 和 generation 门的前提下，可以按完整且互斥的维度分片计算未舍入 partial，bias 只计一次，归约后只做一次原 Q24 除法。最终输出范围、全部四类输出及 abstain 行为必须继续执行原检查。据此实现的本地分片产品 [#7926](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7926) 固定 e74adcb76798ae45e5a03ce026c97648ba42367d，唯一父提交 e6325ee1；四路径共 506 行新增，原 evaluate 字节未改。K 为 1、2、4 且不超过维度，私有 i128 partial 在归约前核完整唯一连续覆盖，bias 一次、最终除法一次，四类输出和 abstain 不变。六个新 native 控制尚未执行，12 个原格式命令已通过。这是本地串行机制，不能称为真实并行、远端 partial 认证或学习/速度优势。首版资格脚本只有失联环境中的原件，发现 deadline 与总 job 预算冲突后没有触发；新的明确修订正在准备，原 17 个纯控制 PASS 不转移到新脚本。[原 head](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e6325ee1040e3ada1a5424e502e4b840edb8b941/codex-rs/hepta-neuron/src/cell_head.rs)、[原共享特征](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e6325ee1040e3ada1a5424e502e4b840edb8b941/codex-rs/hepta-neuron/src/shared_encoder.rs)

协议也明确保留所有已暴露的 11 个开发任务、失败尝试和已消耗终测。新的单一主要假设需在未来任务与来源组上提前冻结，只比较一次选定候选；所提组级精确检验还依赖真实组独立性与配对交换性，元数据填满不构成这些统计前提的证据。训练、保持和未来使用必须有实际 producer、编码器、结果与成本来源，不能用空补丁、成功轨迹消息或调用者声明补齐真值。

首版适配器把已声明任务行中的 `problem_statement` 投影为精确 UTF-8，可见字节不包含 hints、test patch、gold patch、测试名单或结果；任务身份作为独立 sidecar。另一个入口复验原补丁/任务/镜像/evaluator 绑定，再绑定两个有序 producer 声明及原 report 字节。两个 recipe 或 operation 不同只证明声明不同；相同 patch 可以由两者提交。仅两个已知的声明可产生 `declared_targets_q24`，UNKNOWN 保持空值，producer/标签/成本真实性全部为 false。它不生成数值特征，尤其不会把可见文本 hash 塞进原 SharedEncoder 的 Q24 向量 input_digest。

该适配器的原 7 个 schema 与 29 个 binding 控制通过；新增边界控制先为 27 通过，再用同一份加强后的 29 项控制实际捕获两个 UTF-8 问题，修复后 29 通过。初始格式失败与完整原 stdout 均保留，最后格式检查通过；这是 authored 结构控制，任务、模型、真实 producer 和训练执行仍为零。源码与控制已分别发布为草稿 [#7921](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7921) / [#7922](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7922)，完整组合固定为 `c9e15507ba63b72b573f05d3ad4be8eeb2daf379`；两阶段新增 358 / 489 行，原准备 ZIP 的 135 成员和 134 项清单完整读回。

后续 [完整测试字节关系 #7924](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7924) 固定 3c75761010907cf9121e4e43bf93febed83882fc，四路径 447 行新增。52 个纯控制实际通过；使用同一份已保存 e3 的 11 个原始成员，完整关系仍得到 46 个实名结果，即 10 fail-to-pass 失败、36 pass-to-pass 通过，以及 untrusted FAIL。没有重跑 e3、调用 teacher、训练或采用。它检查唯一完整 test assignment、两个 panel 非空、每个身份恰好一次 PASSED/FAILED，以及严格 JSON/UTF-8/数值/深度/大小边界；首次前导空白 node 解析错误及修正历史完整保留。输入字节一致性依然不认证实际 producer、测试标签真值或成本，authority 保持 DENY_ALL。

## 5. HIA 有用在哪里

HIA 的合适角色是 Cell/Neuron 算子的受约束执行与交换层：固定 ABI、显式输入输出布局、数值规则、trap、资源限额和可追溯 artifact。它可以减少执行语义差异，为本地/远端复验提供共同对象。学习目标、语义表示、跨 Cell 信用分配和独立效用仍由上层决定。

本轮 Cauchy 同编译器比较已经实际完成 763 次前向、10 项 trap 与 239 项 crate 测试。64-feature warm helper 的中位测量由 81.4469 降至 59.2352 微秒，约减少 27.27%；外层调用由 109.8685 降至 101.0827 毫秒，约减少 8.00%，另有一个 batch 的外层结果回退约 3.71%。两个时间口径不同，不能混成一个“训练加速倍数”。原 ZIP 缺少的一份 634-byte Cargo config 已作为单独来源恢复记录，未修改原 ZIP。[原件及边界](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7806)

因此，HIA 可以支持更高效、可验证的局部计算；是否节省完整训练或服务时间，需要端到端计量。已经存在类神经算子、可组合语言或确定的数值执行，并不能单独证明新任务表征已经学会。

## 6. 最新权重编辑是否能取代 BP

### 固定表示中的真实机会

设固定表示矩阵为 $\Phi$，目标为 $Y$，采用共同固定先验 $W_0$，则

$$
\min_W\;\|\Phi W-Y\|_F^2+\lambda\|W-W_0\|_F^2
$$

可以通过稳定的线性求解器求解，也可在条件满足时用充分统计量或 RLS 增量维护。这个局部训练确实可以不使用 BP。实际实现仍应比较达到相同误差/保持性所需的总成本，避免拿解析求解只和不合适的长步数 GD 比。

固定表示的限制同样明确：若不引入新特征，最佳可达残差至少包含 $\|(I-\Phi\Phi^\dagger)Y\|_F^2$。目标在原表示张成空间之外的部分不会通过更快的读出求解消失。若固定的是平均损失中的正则系数，样本量改变会改变未归一化目标的 $\lambda_N$；递推更新须同步处理该变化，不能沿用固定 $\lambda$ 的秩更新并声称仍严格等价。[FWSP 的能力边界与递推条件](https://arxiv.org/pdf/2611.34612v2)

### 从批量解析求解到真实在线更新，还缺少什么

固定源 `e6325ee1040e3ada1a5424e502e4b840edb8b941` 的实现每次最多接收 256 个样本、64 维输入；构造完整 Gram/RHS，再运行 Cholesky、逆矩阵残差与条件数诊断，最后冻结为 Q24。更新 owner 对同一 admitted dataset 只允许一次数值尝试，缓存成功或失败的决定。它尚未维护可跨多批轨迹延续的 RLS 状态。[当前 Ridge](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e6325ee1040e3ada1a5424e502e4b840edb8b941/codex-rs/hepta-neuron/src/cell_head_ridge.rs)、[数值检查](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e6325ee1040e3ada1a5424e502e4b840edb8b941/codex-rs/hepta-neuron/src/cell_head_ridge_solver.rs)、[更新 owner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e6325ee1040e3ada1a5424e502e4b840edb8b941/codex-rs/hepta-neuron/src/cell_head_update.rs)

数学上，在特征坐标、正则系数和先验固定时，可保留 `A = λI + Σzzᵀ`、`B = λW_prior + Σzyᵀ`，使用秩一更新处理新样本。它有机会减少重复构造和分解，但不能把以下三种目标混在一起：固定先验上累计全部历史样本；每次围绕最新 parent 只拟合新批；随样本数重新缩放 λ 的平均损失。三者的统计状态和最优解不同。只保存新 W 不足以恢复前者的历史充分统计量，保存了 A/B 也不代表数据许可、撤回和来源分母自然被保存。

当前完整逆矩阵与残差诊断仍含立方阶工作。若递归版每次照做，更新公式的二次阶复杂度不会自动成为完整流程的二次阶时间；若省略原诊断，又不能再声称沿用相同数值门。新数值 profile 必须明确证书、重算策略、误差、条件数和全成本。整数 Q48 累加可能改善可合并性，但其舍入顺序与当前 FP64 累加不同，尚无逐比特 Q24 等价或速度优势的原生证据。

上游 Cell 改变动作特征、编码器版本改变语义坐标或路由改变采样分布时，旧统计量是否仍适用也必须逐项判定。保持性检查还要覆盖旧任务的实际动作、uncertainty、abstain 和最终 Q24 输出；降低新批损失不能代替旧能力保持。解析更新最有价值的地方是可验证的局部读出与小算子，并不能让固定表示长出原本不存在的概念和推理路径。

### 近期原论文实际支持的范围

| 方法       | 可借鉴的机制                                                     | 必须保留的实验边界                                                                                                                                        |
| ---------- | ---------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------- |
| WeightCode | 由已有模型编写可复用权重程序，将明确任务知识写入已训练网络       | 程序发现、失败尝试和 writer 成本属于总成本；附录的新 lookup 与旧操作组合只有 5.95% exact match，同规则微调在该实验为 100%，说明安装局部能力不保证组合泛化 |
| FWSP       | 解析权重拟合、受保护子空间、配对验证和不通过时回滚               | 多教师结果使用同一 Qwen3-4B-OT3 基座的四个预训练领域 teacher；不等同于任意架构/黑盒模型的权重直接合并                                                     |
| AlphaEdit  | 将编辑限制到保留知识的零空间，降低顺序编辑干扰                   | 隐层目标求取仍有优化步骤；矩阵更新有解析形式不代表完整编辑流程都不使用梯度                                                                                |
| RLSEdit    | 软约束、固定锚点和 Woodbury 递推，避免更新成本随编辑历史线性增长 | 报告的 1.37–1.79 倍是相对 AlphaEdit 的 update computation，不能外推为全流程训练加速                                                                       |
| StableEdit | 用持续统计的归一化稳定长期编辑                                   | 方法显式使用 value gradients；文中 0.10 秒/编辑也不是快于所有基线，表中 ULTRAEDIT 为 0.07 秒                                                              |

这里引用的是作者报告，并非 Hepta 已独立复现的结果。原论文：[WeightCode v2](https://arxiv.org/html/2611.25476v2)、[FWSP v2](https://arxiv.org/pdf/2611.34612v2)、[AlphaEdit v4](https://arxiv.org/html/2410.02355v4)、[RLSEdit v2](https://arxiv.org/html/2601.15686v2)、[StableEdit v2](https://arxiv.org/html/2605.11836v2)。

原 Hepta 小实验的 ridge 相对 4,096 步 GD 的 24.4 倍优势，在换成 CG/PCG 后约为 1.26–1.29 倍 CPU 优势，且没有满足保持性要求。它支持继续研究局部求解，不支持宣称全面替代 BP。[原 Krylov 对照](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/aa836fb4cc80df9f251db92d95a991a4744e91e4/qualification/public-digits-krylov-supplement-20261130/RESULTS.json)

合理的系统策略是分层：成熟固定表示上的 Cell 使用解析更新；表征不足时允许明确预算的特征学习或局部适配；每个候选仍经历同一独立保持性/质量门。教师若有不同 tokenizer、维度和架构，优先在获准的行为/结果空间对齐，之后再研究兼容基座上的权重合成。要综合长处，还需测量老师之间的错误相关性、互相矛盾的目标和各自优势分布。

### 多教师与去中心化训练的近期原始证据

新核对的 π-Distill、MOPD 和 ACLArena 支持继续研究有条件的多教师学习，但没有证明“把任意用户正在使用的模型接过来，便能无条件汇成一个更强基础模型”。π-Distill 将 teacher 的额外信息作为显式特权输入；因此行为蒸馏未必需要导出隐藏推理链，但学生自己的任务条件、目标和评价必须另行定义。其原算法有梯度更新，不能用作替代 BP 的证据。[ICML 2026 原论文](https://proceedings.mlr.press/v306/penaloza26a.html)、[v3 算法附录](https://arxiv.org/html/2602.04942v3)

MOPD 在学生自己的 rollout 上用领域 teacher 的 token 概率提供目标，原实验教师来自共同 SFT 起点；更强外部 Qwen3-235B 教师替换反而下降，某 Top-K 配置在第 18 步发散。这些是论文报告的具体配置结果，说明 teacher 更强不保证蒸馏更好；任意黑盒 agent 未必提供所需概率。异步重叠 teacher 推断可以减少等待，不会消除 teacher 算力费用。[MOPD v1](https://arxiv.org/html/2606.30406v1)

ACLArena 在共享 Qwen3-8B/SDFT 起点与领域 LoRA 专家上研究顺序增长，路由利用已观测环境；模糊环境、环境变化和单个 turn 内多专家组合未在其公开范围内全部验收。它能支持具体模块化方案的研究，不能当作未知用户分布下自发组织的现成保证。[ACLArena v1](https://arxiv.org/html/2609.23989v1)

Agora 的原论文报告 8.6B、500B token、40 天、330 个节点、约 170k token/s、达到其集中式 H100 基线吞吐的约 63%；这是作者的系统结果，未由 Hepta 复现。该系统的 admission authorizer、稳定头尾节点与当前文档中的 MetadataStore 仍有集中协调职责；训练仍包含 backward。其迟到同步可能计零贡献，优化器 warm-up 的真实计算也可能不计贡献，因此贡献积分不是原始全成本。论文与后续文档的本地步数等配置不能合并成一个实验。[Agora 原论文](https://arxiv.org/pdf/2607.13332)、[当前架构](https://pluralis.ai/docs/agora-system/training-architecture/)、[当前积分定义](https://pluralis.ai/docs/quick-start/points/)

Decoupled DiLoCo 使用本地 AdamW、异步参数片段和带 quorum/grace/token 权重的 Syncer。减少广域通信是可借鉴的目标，依然有 BP 与协调角色。对 Hepta 最直接的工程含义是先冻结同一模型/坐标和训练目标，分别验收局部工作、全局同步、坏节点和完整通信成本，再逐步扩大异构程度。[原论文 v1](https://arxiv.org/html/2604.21428v1)

### 完整成本与复用摊销

总成本应覆盖 teacher/数据获取、所有候选和失败搜索、编码、求解、重编码、独立评价、验证、通信、持久化与实际服务。共享工作只记一次，嵌套 wall/CPU 不能跨层重复相加。缺失的历史或远端计量保留 UNKNOWN。

若程序发现成本为 $S$，每次合法兼容复用的成本为 $A$，基线成本为 $B$，只有在 $B>A$ 且实际复用次数 $m>S/(B-A)$ 时，才出现这部分摊销优势。这里的 $m$ 是可兼容且实际发生的复用次数；注册用户数、Cell 数和重复轨迹数不能直接代入。

## 7. PoUW 需要证明哪几件不同的事

| 事实                 | 可以支持它的证据                                                       | 当前不能替代它的东西                                |
| -------------------- | ---------------------------------------------------------------------- | --------------------------------------------------- |
| 计算关系正确         | 原生重放、具体 typed verifier、受约束证明及实际输入绑定                | 任意调用者返回的 `verified=true`                    |
| 某 worker 真正执行过 | 当前授权 executor 产生并认证的 dispatch/terminal、源码/运行时/进程身份 | 输入或结果 hash、事后重复计算                       |
| 成本完整             | 真实进程/cgroup/GPU/远端 owner 对同一 operation 的计量，包含所有尝试   | 自报数值正确解析、client wait4 或可选 output tokens |
| 学到了新且保留的能力 | 同父版本、冻结未来任务、保持性门与公平基线                             | teacher 输出、成功 split、训练误差下降              |
| 真实被使用           | 消费者当前版本/权限/FinalUse owner 的实际收据                          | 已存 artifact、候选通过或服务收费                   |
| 可获得奖励           | 原生结算规则对上面事实的明确消费与可挑战性                             | 将几个不同作用域的能力拼成一个新付款权限            |

Chain 的当前服务费可以与 `NoGain` 同时存在；已记录的 2,000 development units 不授权学习奖励、实际消费者使用或 chain work。exact main `59bd6ae…` 的 `record_costs` 调用目前仍来自测试，生产路径中的 operation store 主要作为 reconciliation 读取参数。COST 新修复使 feature-dependent JSON 数字解释一致，但真实 executor 的物理计量和独立效用仍须接入。[主线实际调用路径读回](production-owner-readback/CHAIN_MAIN_READBACK.json)、[原开发付款](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1050)、[当前 COST 资格](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/10f3122ffc841080ce55b7beec07716111511280/evidence/owned-cost-json-feature-20261201-fadf/qualified-53b/README.md)

可继续利用的真实基础是 Node 的私有 `ExpectedCellTask` / `VerifiedCell`：既有 verifier 实际重放输入处理、路由、状态和有界训练关系。已完成下述指定原生资格的窄桥将这种计算结果绑定到原生冻结 Task、原始 begin anchor 和当前 journal head。它只返回可审的只读计算观察；worker 历史执行、物理成本、当前撤销、独立质量和付款能力仍按各自来源验收。相同输入的计算可重用，也不等于新增了一份独立工作。

### Cell 与冻结 Task 的指定原生桥接已通过

原资格 `43353489…` 首个 bridge 组 **9 通过、1 失败**，后续 28 个指定用例、私有类型 rustdoc 和 Clippy 没有运行。失败夹具错误地假设激活旧祖先能倒退当前链；生产 fork choice 的严格更高累计工作规则正确拒绝。原 141,895 字节、51 个成员的失败 ZIP 保留。[原失败运行](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/46647326863)

修复 `dad8dd0f…` 仅改测试，构造等工作和严格更多工作的分叉，保留原十个测试名、Task pins、begin anchor 和生产规则。新资格 `28a76e46…` 的实际 [run 46677431698](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/46677431698) 已完整通过指定范围：**bridge 10、funding 12、Cell 12、Task 4，共 38 个原生用例；1 个私有类型 compile-fail rustdoc；完整 workspace、all-targets、all-features 的严格 Clippy**。六次 source fence 逐字节覆盖 41,843 份源文件并保持一致。1,585 个列出的测试身份是清单，不是全 workspace 已运行数。可执行身份已冻结，ELF 字节没有归档。[精确新资格](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/28a76e469272ee091aae31efdaae87f9e83fcad6)

证据提交 `ee2d7083…` 已通过原 Mac 通道发布到独立分支，29 个固定文件共 1,743,783 字节完成远端完整字节、SHA 和 Git blob 回读。首次 publisher 在已创建 ref 后，第 19 个文件 GET 因网络超时退出，原 RESULT 仍为 FAILED_OR_UNKNOWN；另一个只读过程复用前 18 份完整响应、补齐余下 11 个文件，得到独立 EVIDENCE_READBACK_VERIFIED。没有重新发布、触发原生任务或合并 main。[完整证据入口](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/ee2d70833cb33011f60b211820cf884ab393b8e8/evidence/native-cell-task-computation-dev-v1-20261201-fadf/README.md)

真实 Task producer 仍要先绑定冻结任务、取得唯一新 begin，再执行原 reference prover 并复核当前 Node。已有 Pending/Done、失败或未知结果不能自动变成新执行。M12 existing-only journal 的两份源码候选和四个新增物理用例已准备，合计 14 个原生用例尚未运行；前述 funding 12 不等于 M12 通过。新的 Chain 原生执行、M12 写入和压力/调度后续仍暂停，证据归档与只读对账没有解除这些边界。尚未连接真实物理 cost producer、消费者未来效用或结算。

原有限确认门仍失败：固定 4 秒窗口、0.25 core、16 workers，baseline 只形成一次确认（3.075960277 秒），压力窗口零确认；472 次调用中 456 拒绝、16 错误、0 成功。具体被安全终止的步骤仍 UNKNOWN，没有通过其他通道重发。[完整压力失败证据](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/630e9cea6e36359ff47c621bf3d93809013d9257/evidence/cookie-original-pressure-20261201-fadf/qualified-1611/README.md)

## 8. 当前继续推进的闭合顺序

1. 完成显式持久历史六路径源码的原格式门和正常独立 source PR，再用新源执行原八包、全部必需身份及四个显式 parent。D6 的真实失败不靠轮询、重放、删除正例或改弱终态检查关闭。
2. 完成 Provider 快照六个 SQLite 控制的完整包资格；随后接入现有 StateDbHandle 所有者下的只读 API，再绑定 Cell 使用的真实 teacher attempt 集合与成本。不能接受调用者任意文件路径、只挑成功记录或把 Pending 当零成本。
3. 对已发布本地分片产品准备可执行的新资格，保留原首版预算缺陷与不可用原件状态；固定 K/参数/数据后再测真实并发、通信和验证成本，随后才研究分布式分片。
4. 把实际用户获准的可见条件、真实 producer、语义编码器、任务结果和全成本接到已有严格字节边界。现有 20 项科学绑定仍为空，准入样本为零；不以测试脚本、recipe 名称或存储成功填充训练真值。
5. 在新数据上按原协议验收未来净增益、旧任务保持、匹配 flat/ensemble/路由和全成本；之后验证增加独立来源/Cell 的扩展趋势，并在停止外部 teacher 后验证内部独立服务。原 consumed 终测仍不可重用。
6. Chain 新执行、M12、压力与调度保持暂停。继续准确保留已经通过的 38 个指定用例及 doc/Clippy 范围，不通过其他通道续跑暂停动作。

### 当前集成门

此前审计提交 `dba3f867…` 的源码架构检查通过，但 base-merge 和 required gate 没有通过；阻塞作业报告 checkout 既非事件中的 source head，也非按事件 base 构成的精确合并。独立读取确认真实 main 为 `7898157a…`，PR 的 base 元数据仍为 `a50fce5f…`，而实际 merge ref 的第一父提交为 `7898157a…`。这是已观察到的身份不一致，其底层托管原因仍 UNKNOWN。Blob、源码格式及 Intel Mac 等作业通过不能替代整体门；四个 ARM 作业和 native path 作业未取得 runner 而取消。检查规则、保护设置和原失败没有被改弱，也没有执行强制更新或主线合并。[原架构运行](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46643443158)、[原阻塞运行](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46643444047)

本次报告以审计提交 `8bfe6d0e0e24a7c5797cbba9c5efa3180b7261b3` 的远端完整原文为编辑基准；失联前另一个本地刷新稿没有被冒称已经发布或逐字节恢复。Hepta `7898157a…`、Chain `59bd6ae4…` 是前一检查点保存的 main 读回，本次未重新查询。原 B01–B13 未闭合项、已消耗终测、保持性负结果和 CG/PCG 速度口径不变；本次没有主线合并、生产激活、全仓库语义审计完成或所有 gate 通过的声明。

本轮没有创建每小时续研任务。本地 executor 的断连是基础设施不可用，不是已知的自动审批拒绝；原配置 Mac 的源码准备和 GitHub 对象工作仍继续，Chain 暂停不变。后续原生执行、来源认证、学习收益和集成门仍各自需要实际证据；没有声称已经连续运行 20 小时、完成全仓库语义审计、关闭全部 blocker 或获得新的训练优势。
