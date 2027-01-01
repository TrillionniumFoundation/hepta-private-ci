# F32 raw sidecar V2：保存原件的独立实际验收

## 结论与阅读范围

**保存记录验收通过，未发现必须改动原件的缺陷。** V2 权威回执为 completed_passed：12 个父控制全部通过、0 失败；通常测试入口中的 1 个 crash child 保持 ignored，4 个专门父控制各自显式启动它并完成一次 SIGKILL、wait 和冷打开恢复。10 个 owner 阶段均有退出码 0 的原始 wait4，清理后 owned tree 为空，无 UNKNOWN。

本轮没有重跑 Rust 测试、编译、模型、HIA、H 或旧资格，没有导入产品 Python 模块。原 Actions 的 Rust 测试二进制确实执行；其 native_calls=0 表示没有另做模型/原生推理验收，不能误写为“完全没有执行机器码”。

独立标准库元数据审计完整读取两层 ZIP 的每个成员，核 CRC、SHA、长度及保存副本；同时核对 JSON 关联身份、控制事件和终态。机器报告保留 **2268/2268 个检查**、12 个完整控制结果和10个原 wait4 阶段。2268 是原件/元数据检查数，不是新增科学断言。正式审计一次通过；此前只读 schema 打印曾因将 list 当 dict 而退出，未调用产品源码，更正的只是显示命令。

静态阅读范围包括完整 f32_raw_journal_tests.rs、完整 owned_children.py，以及 actions_once.py 的阶段生命周期、source pin/postcheck、归档和终态编码相关段。原 closure 121 个源码身份的清单已解析，不冒称重新全文审完所有源码或全仓语义。

## 1. 固定原件身份与归档

| 物件 | 字节数 | SHA256 |
| --- | ---: | --- |
| 外层下载 ZIP | 59814966 | `8bb4e9c65a6af6e5e424dd1719c71ce7f54f64516efc64ac47fb00f1c250b7de` |
| RUN_RECEIPT.json | 63355 | `19961c03560c3b10e792d6d49975608b9f1225ad2542524f7c23c8e9100fb9d5` |
| ARTIFACT_SEAL.json | 22688 | `e60dab8d0bcccd1e5d4bd04172a5638c8fca011cef57fb10f141ad57cb8c7660` |
| 内层 RESULTS_ARCHIVE.zip | 29823719 | `61314fb6babcc148c2947ecc74b54df436cbef8395c78304aaaf819906170880` |
| FILESYSTEM_ENTRIES.json | 27474 | `51bd4b0887cfef30460897a80f4f84bb951f2ba11c463917ffe3f8799ccac313` |
| owner.stdout | 63413 | `335df6113a7ff45ddeb5ff14c0bd5dcf5d596b1110710318e0f4d1758b32ffd8` |
| controls.stdout | 29277 | `321eadca6832ee4b0950677322d0fb58d0f25b9089589b18b33890ea70faf780` |
| 实际测试二进制 | 26711088 | `2d6aa3140791fd27c67b2230dc76de63a32ce2b12024e39ce3606dee73946a99` |

外 ZIP 恰为131个不重复、无路径穿越、未加密的 ZIP_STORED 文件，全部完整 CRC/SHA/长度与解包副本一致。seal 的130条精确覆盖外 ZIP 除 seal 自身以外的成员，逻辑内容总量59753390 B；加 seal 的22688 B等于外 ZIP 总未压缩59776078 B。

内 ZIP 恰为125个 ZIP_STORED 成员，全部完整读取校验。roster 精确等于124个 regular retained 文件加 FILESYSTEM_ENTRIES.json。regular内容29775425 B，加27474 B清单得到29802899 B；内 ZIP 剩余为格式开销。没有用重建产品输出填补缺件。

**链接保全边界：** 原控制故意构造的一条 symlink，其目标文本及 inode/mode/nlink 等元数据保存在清单中，内 ZIP 不将其作为可跟随链接打包；外 upload 将该路径保存为目标的4 B内容，seal 明示 followed_upload_identity。文本和payload均核对一致，但下载副本不能宣称重建了原链接拓扑。硬链接路径各自保存完整内容及原关系元数据；实际防链接拒绝证据在控制原记录中。

## 2. 十二控制与崩溃状态

每个 CASE_RESULT 的文件身份、完整 JSON、stdout事件及receipt收录对象均一致；所有案例 authority_claim=false、model_calls=0、native_calls=0。

| 控制 | 实际保存结论 | 范围 |
| --- | --- | --- |
| full-profile | 201216 B完整payload；cold reopen Exact/Retained；重复begin/retain不追加 | 50304个F32字的长度合同，不是模型输出资格 |
| raw-negative | 7 B短payload保留但shape不符；完整NaN字payload保留且shape匹配 | finite_scan=false；shape不等于数值合法 |
| late-unknown | 迟到Returned仍Cancelling；Indeterminate仍Assigned；原bytes保留 | 不升级owner终态或授权 |
| admission-caps | generation/身份/过期/大小/selected-head拒绝；准入未写时Missing | 固定有限拒绝边界 |
| existing-raw | 原3 B不覆盖；保留Writing/Partial | 无重新生产/自动重试 |
| readback-paths | 篡改DigestMismatch；symlink和hardlink读取拒绝 | 未做同UID对手并发竞态 |
| budget | 32768 B pending元数据预留阻止另一append；Q24事件cap仍65536 B | 计数器注入，不是disk-full/fsync实验 |
| partial-journal | 原2598 B不完整journal保留且cold open拒绝；raw201216 B不变 | 无自动repair/retry |
| after_intent | SIGKILL已wait；Admitted/Missing | intent不等于完成 |
| after_raw_chunk | SIGKILL已wait；Writing/Partial，65536 B | 部分payload不等于完成 |
| after_raw_sync | SIGKILL已wait；Writing/Exact，201216 B，但complete_retention=false | raw写完并sync不等于journal commit |
| after_commit | SIGKILL已wait；Retained/Exact，全量保全为真 | native/dispatch/model adoption仍无授权 |

四个子进程均保留 CHILD_INTENT、READY、stdout/stderr和父wait结果，pid依次3245、3242、3248、3251，各一次SIGKILL，producer_callbacks=0、automatic_replay=false。子进程单独CPU/RSS为null，不能把观察到的wall微秒当CPU加入外层wait4。

原Rust汇总为12 passed、0 failed、1 ignored、178 filtered out。4个父控制以精确crash_child名称和 --ignored 独立启动原被忽略入口；它不是普通运行中第13个成功返回控制。178旧测试未重跑。冷打开仅检查已有journal/raw。

## 3. 源、编译闭包、V1失败与V2修复

14件prepared冻结源逐字匹配；receipt before清单与freeze相等，实际after检查为真。22件有效源由17件原baseline加5候选组成，after-overlay、after-build、final及receipt全部同身份。17件baseline和2件有意替换的旧源均有原副本并核SHA；5候选及owned_children.py逐字等于V1保留源。

固定baseline为92d7285263766dce888f7d18ec46f4e5f1960fa1，candidate tree为45840cac9555eecefd63b701d122961713cc67f5。Cargo.lock为426853 B / e761f34c0388cfaad6f981e8a77acca463ac788bf435025399019792ed86dbc5，保持原字节。使用原完整workspace/lock的一次locked fetch及一次locked offline no-run编译，没有最小替代workspace绕门。

V1缺失HIA include fixture的编译阻断在V2真实越过。新增的四个同baseline目录中，8个实际必需include文件均已pin、保留且前后核对；本次重新核8个原件与closure/bindings完全相同。121件closure身份只是清单覆盖，未另取其全部源码正文。HIA旧测试源参加编译不表示旧suite或可选hia-native backend获新资格。

原rustc日志与receipt完全相同：1.96.0，commit ac68faa20c58cbccd01ee7208bf3b6e93a7d7f96，host x86_64-unknown-linux-gnu，LLVM22.1.2；cargo1.96.0。channel manifest986127 B / 05f944dcb8056d866baef94e971ecad5804e6e52ac88518cbbb2c20d06461624已核。工具链可执行身份来自原receipt；本轮只重新hash归档中的测试二进制，没有执行或另取整个工具链镜像。

V1原receipt22966 B / d291a8795bd2d798d08c24bfafbb81171e311008eb9a10a82bbb1d2471b18d47仍为failed_or_incomplete、build exit101、controls_attempts=0，未覆盖也未重跑。V1两个preserved=false是旧初始化口径，不能倒推出原lock实际损坏。

V2三态已静态/原件交叉核对：初值null、postcheck=not_reached；观察完成才写matched/mismatched及expected/observed。当前实际两项matched。未到达和不匹配分支是静态合同，本次没有注入运行。workspace_preserved=true指git status仅含预期2修改+3新增候选，配合22pin；不是“生产tree完全未改”，也不是对所有ignored文件/权限/外部并发的证明。

## 4. 编码、终态与成本

成功stdout精确等于30 B BEGIN marker +63355 B RUN_RECEIPT原文+28 B END marker，各marker一次。JSON payload逐字同一编码，长度差58 B只是framing。自身最后write/fsync/stdout不在编码快照的I/O/计时内。失败写回另作failed snapshot的路径本次未发生。

10个PHASE原文件与receipt完整相等，全部日志身份一致。每阶段handle已返回、primary终态已收到、owned tree为空、complete_owned_cost_available=true，wait4 status均可解为exit0，所有原wall限制满足，无阶段重试。下表CPU为原wait4，wall包含清理，RSS为该记录的高水位。

| 阶段 | CPU秒 | wall秒 | RSS KiB |
| --- | ---: | ---: | ---: |
| baseline_head | .002094 | .053247456 | 13724 |
| baseline_clean | .452195 | .511588091 | 26148 |
| toolchain | 6.436264 | 7.022163007 | 208760 |
| rustc_version | .006818 | .077581960 | 79096 |
| cargo_version | .004006 | .074677625 | 14940 |
| fetch | 11.970984 | 16.862803318 | 616496 |
| build | 20.530256 | 30.612147365 | 509988 |
| source_after_build | .054826 | .574858342 | 26148 |
| controls | .049491 | .582049840 | 15780 |
| source_after_controls | .057120 | .592907358 | 25944 |

十段合计39.564054 CPU秒；owner自身截至编码另记CPU5.423918726秒、wall57.972054862秒、RSS74900 KiB；seal另记CPU.032282765秒。不能隐去安装/构建只报control CPU。RSS不能把各阶段或嵌套child简单相加。控制门实际为CPU30/35秒、AS512MiB、wall40秒、one CPU affinity及nice≥15。

完整owned_children源码保留no-handle UNKNOWN：Popen attempted但无handle，即使随后没看到child也不能判已完成；未收到主终态或剩余owned child也不能有完整费用。V2实际未触及这些故障分支。pidfd/父子身份/subreaper限定清理对象，不是任意恶意fork的无限隔离证明。

checkout/upload的CPU/RSS和网络真实传输/续传量仍unknown。磁盘为轮询逻辑观察而非硬聚合quota，CPU限额逐进程。job成功不能把这些未测项改成零。

## 5. 可采用结论与未覆盖项

可以采用：固定Linux、工具链、五候选源及新test namespace下，真实journal/sidecar保全、明确拒绝路径、四个SIGKILL持久化点和只读恢复通过；V1 fixture阻断已修复；V2成功receipt/file/stdout和三态正路径闭合。

不能迁移为：真实Pythia/full-vocab质量、数值finite合法、field/owner adoption、跨主机CAS、权重部署、自动retry、任意丢handle/迟到故障、断电/设备掉电语义、同UID竞态、真实disk-full/fsync失败、完整旧Q24/HIA suite。SIGKILL不是power-loss proof。

本轮139件原件读取后device/inode/size/mtime/ctime无变化，0原件写打开。两层ZIP完整SHA/CRC与原实际多阶段source pins已核；最后stat检查不伪称第二遍全SHA。元数据审计CPU .617438010秒、wall .617882758秒、RSS16348 KiB，截至报告编码前，与原Actions成本分列。

审阅产物为同目录独立新增的PEER_ACTUAL_REVIEW_V2.json、本报告和PEER_METADATA_AUDIT_V2.py，供Root纳入既有Git项目；原V1/V2任何文件均未修改，没有更新ref。
