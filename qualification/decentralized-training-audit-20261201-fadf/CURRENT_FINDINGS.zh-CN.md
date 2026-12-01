# Hepta / Trillionnium：当前实现、科学证据与剩余距离

本文件接续[原始完整报告](REPORT.zh-CN.md)，状态时间与精确执行身份见
[当前检查点](CHECKPOINT_CURRENT.json)和[blocker 台账](BLOCKERS.json)。
历史原件、失败、跳过项和已消耗终测保持原样。18:22:56 UTC 的旧检查点已[逐字节保留](CHECKPOINT_20261201_182256UTC.json)；本次只更新其后实际取得的工程结果与源码阶段。

## 1. 对原目标的直接判断

**授权的 Agent 轨迹驱动本地 Cell 学习、共享可验证能力并逐步学习路由，是可实现的系统方向。现有代码和实验证据支持若干必要组件；还没有支持“用户越多必然越强”“自发产生有效组织”或“已经形成综合所有模型优势的独立 foundation model”的系统级结论。**

最适合当前结构的路线，是让固定表示上的小读出、局部线性算子和受保护更新采用解析求解，把需要新表示的部分保留为可训练模块。模型更新、数据来源、执行事实、成本、未来效用和付款分别验收。它们可以组合，但其中一个通过不能给另一个授予真实性。

当前最明确的科学负结果仍是原独立终测：固定候选在 1,902 个新样本中答对 1,564 个，同时造成 61 个旧样本回退，违反事前冻结的零回退门。已使用的数据池保持 consumed；本轮增加的保持性生命周期拒绝，不会把旧池重新变成未见数据。[原终测](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/918f45490bfa6cf87964d187f7e5481fa70c19f0/qualification/dense-calibrated-router-results-20261201/FINAL_RESULT.zh-CN.md)、[生命周期修复](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7832)

## 2. 已经实际推进到哪里

以下结果各自绑定自己的提交、构建和执行环境。通过数是该次完整指定范围的结果，不能相加成一个统一部署版本。

| 路径                                     | 已取得的实际证据                                                                                                                                          | 当前边界                                                                                                                                                                                                            |
| ---------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Native turn → Memory → 当前 Replay grant | `9a80492e…` 产品的最新 Linux 资格原件包含 1,202 个通过、13 个原跳过、5 个必需控制；签名 issuer 在同范围 test-target build 后冻结，测试/fix/fmt 后身份一致 | 新资格的 Mac ARM 两次均未取得 runner；真实用户授权与语义编码器仍开放；新 D2 七包已执行，但两平台均在真实 owner 写入 parent 失败，Memory 提交结果 UNKNOWN                                                            |
| 实际 worker CLI 显式采集                 | 已新增 `--capture-native-turn-record`，在真实 factory 附加有界 owner；仅新鲜、成功结算的调用可导出；已有真正启动 worker 子进程的测试源码                  | 新产品 `8e58ace3…` 的首轮 Linux 资格实际 1,203 通过、4 失败、13 原跳过，四个失败 fixture 的窄修后，新 Linux 原始日志 1,207 全通过、13 原跳过、0 重试；完整归档独立回读通过；本轮 Mac ARM 取消、零步骤，原因 UNKNOWN |
| 数值 Cell 边                             | 原生非线性上游、固定宽度/摘要/代际绑定，完整资格 250 通过；结构目标和两种结构选择 257 通过                                                                | 两种候选和一条边是显式定义的搜索空间                                                                                                                                                                                |
| 公平 flat 对照                           | 259 个原生测试通过；独立拟合相同特征的 flat 头，与原 Cell 路径的完整 Q24 输出一致；失败和未选候选成本保留                                                 | 证明了机制一致性；尚无组织结构优于匹配 flat/ensemble 的独立任务证据                                                                                                                                                 |
| Session/Pong/Memory/Skills 回归          | Session Linux 500/3、Windows 372/23；Pong 第三 Intel 506/0/3；Memory 两平台各 285/7；Skills 175/0，均有完整原件回读                                       | 数字分别为通过/跳过或通过/失败/跳过；原失败、条件性提前返回、平台未运行项保留                                                                                                                                       |
| COST 数字解释                            | default 与 `arbitrary_precision` 两个真实配置各 18 通过、8 原 ignored；4 个新增控制均实际执行；旧 `1e999` 歧义在原版本复现                                | 8 个 ignored 未执行；成本声明的语义一致性仍不证明物理来源或 useful work                                                                                                                                             |
| 消耗终测的生命周期                       | `d5acca…` 与 `614b…` 各自的 243 原生库测试、3 个 Python 拒绝控制通过；3 个 release examples 仅构建；study 真实 exit 3                                     | `614b…` 的两 router 执行完成但各 56 候选均不合格；Blob CI 在 Fence setup 失败，检查器未执行                                                                                                                         |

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

上述工作已拆成[任务 schema #7845](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7845)、[补丁与评价绑定 #7846](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7846)、[拒绝控制 #7847](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7847)和[完整证据 #7848](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7848)。相同 29 项绑定控制在原实现实际 24 通过、5 失败，修复 OCI 层描述与 rootfs 约束后 29 通过、0 失败；7 项 schema 控制通过。独立回读核对了全部 34 个 ZIP 成员、33 项清单和实际源码。它们仍是 schema/身份控制，不是任务执行或物理计量。原始 source-head 架构 CI 在 V8 下载阶段失败，原生步骤尚未执行；base-merge 的绿色作业跳过了原生步骤，不能代替完整验收。官方 TestSpec 生成还会读取 `environment_setup_commit`，因此新的准备阶段显式绑定该字段的存在性和值。实际完整读取确认：这份固定 Parquet 的物理 schema 没有此列，全部 2,438 行使用官方 absent-key 的 `base_commit` 回退；此前是潜在接口遗漏，并非这份原件已发生错配。下一阶段按事先固定的规则选取每个仓库首个原 schema 有效物理行，共 11 个仓库；生成或资源失败后不换题。这 11 个固定行的官方生成器现已实际调用并完成独立回读；该生成资格没有执行任务、模型或容器。其后的首个空补丁 harness 已有单独失败结果，详见下节。

这批成功轨迹缺少完整失败尝试和历史 teacher 成本。它能用于研究可获得的行为材料，不能据其条数估算独立用户增益或全成本训练速度。重复、同源和多次尝试应按 task/repo/来源聚类；分割训练与未来评价时也要在这些来源层面隔离。

官方 evaluator 还要求真正的 `instance_id + model_patch` 预测表。SFT 消息不能自动转成合法补丁或 resolved 标签。固定 fork 可读取本地 JSON/JSONL，适合绑定已冻结任务表；快捷 OpenHands 脚本则要求外部 RemoteRuntime，镜像名称仍有 `:latest`，运行前还需绑定实际 OCI 内容身份。Docker client 的 waited CPU 不包含 daemon 持有的容器 CPU。[实际源码契约及 11 个文件 pin](lifecycle-46622462661/OFFICIAL_EVALUATOR_CONTRACT.md)

### 官方 TestSpec 已实际调用；首个空补丁 harness 在任务前失败

第二次准备资格固定了全部 97 份官方源码、11 个事先选定的任务和 53 个依赖 wheel；原 4,409,266 字节 ZIP 的 239 个成员、238 项清单及实际源字节均独立核验。该准备阶段实际发出 65 次 HTTP 请求、读取 48,358,653 字节响应，还未安装依赖或调用函数。[准备资格 #7856](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7856)、[准备证据 #7861](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7861)

首个生成 epoch `01e2443c…` 实际下载并离线安装全部 53 个固定 wheel，却在 verifier 对 pip 脚本首行改写的处理处失败：只完成 10 个包、444 份 payload 校验，11 个官方调用全为 NOT_CALLED。该失败的原件、首次 HTTP 403 和当时没有保留的 installed script/post-source-check 缺口均保留。[原失败运行](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46661064588)

后续窄修仍逐字节比较剩余脚本正文，要求恰好出现原四个脚本，保持全部 wheel、11 个固定行、900 秒和 100 MB wheel 响应预算。新 `5c090077…` 的实际官方调用已成功，原四份 ZIP 的完整字节身份独立回读通过。成功 e2 的 660 个成员、659 项清单、34 份实际 Git 源码和 97 份官方源码均核验；观测为 **53 个包、6,682 份 installed payload、四份实际脚本、12 个物理文件控制、11 次官方函数调用**。五次资源 GET 共 7,306 字节，包含原始一次 404；1,347 个 loaded module-file binding 对应 1,269 个路径。生成得到的是原 TestSpec/程序字符串，**任务、模型、Docker、训练执行仍为零**。[修复 #7864](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7864)、[成功运行](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46668302645)、[完整 reader #7870](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7870)、[canonical 回读报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c4d4598b6b7f49dc2e7ec6b091b60e17fbb95dcc/qualification/official-generation-custody-publish-20261201-fadf/assets/READBACK_CANONICAL.json.gz)

全部原 ZIP 的再次代码仓库发布另有失败，不能与上述独立字节核验混为同一个结论。首个 API publisher 在第 22 个 blob 请求收到 HTTP 422，但响应正文未保留，具体原因 UNKNOWN。随后单次普通 Git publisher 也失败，精确目标 ref 仍未出现；新失败归档的下载只读到 12,582,912 字节，后续同 URL 小范围 GET 返回 403，故这份新失败归档尚无 whole-file 回读，Git 拒绝原因仍 UNKNOWN。原状态不改写为成功，不重试推送，也不更换写入路径绕过可能的权限拒绝。[API 原失败](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46693643875)、[普通 Git 原失败](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46707088885)

首个实际 harness 候选仍固定为原物理行 1957、`Project-MONAI__MONAI-3837`，保留 10 个 FAIL_TO_PASS 和 36 个 PASS_TO_PASS；官方 ID 规范化为小写的事实保留，提交的是空 patch，失败后不换题、不注入 gold patch。不可变 OCI manifest 仍是 `sha256:341499664b410357e225997bd8815ce26c3557d7bbeeaf1e0cc7544764923e0a`。五个源码阶段 [#7899](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7899)–[#7903](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7903) 的最终源为 `13093338bdf14c068a13e90dec7289e63a589bd8`；唯一 [run 46730466876](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46730466876) / job `142940093438` 首轮实际失败。

原 116,588,529 字节 ZIP 的全部 327 个成员、326 项清单已完整读取和校验；[完整原 ZIP](https://chatgpt.com/library?file_id=libfile_fde3_f-1ce917b0c11481918318822cef676234_2a707b49f4e88191b36ca8a6f555e3a2&account_id=personal) 已另行持久保存，代码仓库中的小型证据入口仍在准备。原 outer 记录的 `task_calls = UNKNOWN` 保持原值。内层 supervisor 实际退出 1，首个且唯一的 host command 是 `systemctl show … --property=LoadState --value`：命令退出 0、stdout 为 `loaded\n`，随后原 `owner.start()` 的 `not-found` 条件拒绝。依据这份原始 trace 与固定源码顺序，失败发生在本次创建、镜像 pull 和 worker 调用之前；这是**阶段推导**，不把 outer 的 UNKNOWN 改写成零。outer 随后还因缺少尚未生成的 worker loaded-code 文件而报告 custody 错误，两层原失败都保留。

本轮已实际通过 53 个 wheel / 6,682 份 installed payload / 四份脚本校验、原 12 个物理文件控制和六个普通子进程控制。这些只是依赖与工程控制；任务测试、模型、训练和 useful work 没有得到通过证据，hosted 最终格式和 blob-policy 步骤也未到达。尚无本任务 container CPU 结果，daemon、teacher 和历史轨迹成本依然单列 UNKNOWN；不能把 host `wait4` 或 wrapper wall 当作容器计量。新诊断不会重跑或删除这一失败。

原 action setup 的传递安装器曾使用 `cargo-binstall latest`（实际 1.15.11），不能补称 bootstrap 已全部事前 pin。Driver、子进程、函数和 HTTP 是嵌套计量；Docker daemon、teacher 和历史轨迹成本需要各自来源。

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

可继续利用的真实基础是 Node 的私有 `ExpectedCellTask` / `VerifiedCell`：既有 verifier 实际重放输入处理、路由、状态和有界训练关系。正在实现的窄桥将这种计算结果绑定到原生冻结 Task、原始 begin anchor 和当前 journal head。它只返回可审的只读计算观察；worker 历史执行、物理成本、当前撤销、独立质量和付款能力仍按各自来源验收。相同输入的计算可重用，也不等于新增了一份独立工作。

### Cell 与冻结 Task 的指定原生桥接已通过

原资格 `43353489…` 首个 bridge 组 **9 通过、1 失败**，后续 28 个指定用例、私有类型 rustdoc 和 Clippy 没有运行。失败夹具错误地假设激活旧祖先能倒退当前链；生产 fork choice 的严格更高累计工作规则正确拒绝。原 141,895 字节、51 个成员的失败 ZIP 保留。[原失败运行](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/46647326863)

修复 `dad8dd0f…` 仅改测试，构造等工作和严格更多工作的分叉，保留原十个测试名、Task pins、begin anchor 和生产规则。新资格 `28a76e46…` 的实际 [run 46677431698](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/46677431698) 已完整通过指定范围：**bridge 10、funding 12、Cell 12、Task 4，共 38 个原生用例；1 个私有类型 compile-fail rustdoc；完整 workspace、all-targets、all-features 的严格 Clippy**。六次 source fence 逐字节覆盖 41,843 份源文件并保持一致。1,585 个列出的测试身份是清单，不是全 workspace 已运行数。可执行身份已冻结，ELF 字节没有归档。[精确新资格](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/28a76e469272ee091aae31efdaae87f9e83fcad6)

证据提交 `ee2d7083…` 已通过原 Mac 通道发布到独立分支，29 个固定文件共 1,743,783 字节完成远端完整字节、SHA 和 Git blob 回读。首次 publisher 在已创建 ref 后，第 19 个文件 GET 因网络超时退出，原 RESULT 仍为 FAILED_OR_UNKNOWN；另一个只读过程复用前 18 份完整响应、补齐余下 11 个文件，得到独立 EVIDENCE_READBACK_VERIFIED。没有重新发布、触发原生任务或合并 main。[完整证据入口](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/ee2d70833cb33011f60b211820cf884ab393b8e8/evidence/native-cell-task-computation-dev-v1-20261201-fadf/README.md)

真实 Task producer 仍要先绑定冻结任务、取得唯一新 begin，再执行原 reference prover 并复核当前 Node。已有 Pending/Done、失败或未知结果不能自动变成新执行。M12 existing-only journal 的两份源码候选和四个新增物理用例已准备，合计 14 个原生用例尚未运行；前述 funding 12 不等于 M12 通过。新的 Chain 原生执行、M12 写入和压力/调度后续仍暂停，证据归档与只读对账没有解除这些边界。尚未连接真实物理 cost producer、消费者未来效用或结算。

原有限确认门仍失败：固定 4 秒窗口、0.25 core、16 workers，baseline 只形成一次确认（3.075960277 秒），压力窗口零确认；472 次调用中 456 拒绝、16 错误、0 成功。具体被安全终止的步骤仍 UNKNOWN，没有通过其他通道重发。[完整压力失败证据](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/630e9cea6e36359ff47c621bf3d93809013d9257/evidence/cookie-original-pressure-20261201-fadf/qualified-1611/README.md)

## 8. 当前继续推进的闭合顺序

1. D 的生产依赖遗漏与独立锁门已闭合；下一新源码资格保留七个完整包、四个精确 parent 和原时限，利用安全阶段诊断定位真实 owner 写入失败。原 D1/D2 失败、跳过、取消及 UNKNOWN 全部保留。
2. 实际执行同一次 Worker 调用到独立 owner、普通 Agentd 写入口和冷重启 Memory 的正向组合，核对完整记录与 receipt；继续分离采集、存储、Replay、训练和共享授权。
3. 先处理首个空补丁 harness 在 cgroup owner 启动前置条件处的真实失败，保持固定首题、不可变镜像和原预算；取得任务评价资格后，再用独立 patch、真实语义表示、来源隔离和未见未来保持面板冻结学习协议。
4. 保持 Chain 指定 38 个用例已经通过的范围；M12 与真实 Task producer 仍需各自原生和物理计量证据，压力/调度暂停不被证据发布绕过。
5. 在新数据上验证未来净增益、旧任务保持、匹配 flat/ensemble/路由对照和全成本，再验证多 Cell 增长及撤掉外部 teacher 后的独立服务能力。

### 当前集成门

此前审计提交 `dba3f867…` 的源码架构检查通过，但 base-merge 和 required gate 没有通过；阻塞作业报告 checkout 既非事件中的 source head，也非按事件 base 构成的精确合并。独立读取确认真实 main 为 `7898157a…`，PR 的 base 元数据仍为 `a50fce5f…`，而实际 merge ref 的第一父提交为 `7898157a…`。这是已观察到的身份不一致，其底层托管原因仍 UNKNOWN。Blob、源码格式及 Intel Mac 等作业通过不能替代整体门；四个 ARM 作业和 native path 作业未取得 runner 而取消。检查规则、保护设置和原失败没有被改弱，也没有执行强制更新或主线合并。[原架构运行](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46643443158)、[原阻塞运行](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46643444047)

本次报告以审计提交 `62d91c287c92f95ebe114201269567f7222f4f23` 为编辑基准。Hepta `7898157a…`、Chain `59bd6ae4…` 是前一检查点保存的 main 读回，本次未重新查询。原 B01–B13 未闭合项、已消耗终测、保持性负结果和 CG/PCG 速度口径不变；本次没有主线合并、生产激活、全仓库语义审计完成或所有 gate 通过的声明。

本轮没有创建每小时续研任务。工作继续由实际源码、原生执行、独立原件回读和明确的未闭合项推动；没有把运行时长承诺、测试数量或组件通过当成原目标已经完成。
