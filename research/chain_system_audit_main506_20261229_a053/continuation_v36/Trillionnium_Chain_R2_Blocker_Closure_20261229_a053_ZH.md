# Trillionnium-Chain / Hepta：持续审计更新 V36

**审计日期：2026-12-29，America/New_York。** 本版汇总固定源码、保存的历史结果、本轮实际执行、条件证明与未执行候选。当前结论之后逐字保留 V28 固定历史；原 31 项编号、能力、闭合条件与旧 evidence 前缀保持。来源中的 20261231 等日期按原值保留，不据其推算连续工作时长。本轮没有设置周期续研任务，已经发生的执行与后续必要工作分别登记。

## 1. 当前判断

**Trillionnium-Chain 已有详细开发文档、可运行的局部组件和多批有限验证；尚不能认定已成为去中心化 Hepta 持续演化系统的完整最终层。** 主要缺口已经从“有没有分片、有没有 worker 接口”推进到普通请求是否消费经过授权的模型版本、跨来源质量是否保持、历史恢复是否正确续接，以及独立运营者能否持续提供数据和共识服务。

固定 Chain main 为 `660e56ddb933c9a30740599d86ea932d07dc6f5e`。权威配置仍有 runtime_implemented=false、work_profile_qualified=false、active_consensus_implementation=null、production_candidate=false、public_testnet_ready=false、release_ready=false。这些状态不能由一次研究实验或一次本地提交改写。完整开发计划为 1,168,533 字符、15,800 分行、356 个标题，确有详细技术开发文档；文档规模不能换算工程完成率。[权威配置](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/config/consensus-mainline.json) · [开发计划](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md)

Hepta **此前已审计固定基线**为 `59dbd4fab62684ea17d7f4590e3ecc58f790c009`。相对 f9fc，这一固定区间的完整变化叶子为 **390 项：377 新增、13 修改、0 删除**；其中核心 27、研究 83、工具 280，ahead 50、behind 0。这里的“完整”指固定版本间的路径和 Git blob 枚举。保存的重点正文为 38 份前后核心源码、45 份研究文档、16 份重点工具源码，共 99 份、976,161 B；不宣称每个变化文件或整个仓库的每一函数已完成语义审阅。[固定来源与完整清单](https://chatgpt.com/library?file_id=libfile_fde3_f-17a2ed1060808191a81aeecacd6b0931_8da960a3c0b48191a74898256d846263&account_id=personal) · [核心精度审阅](https://chatgpt.com/space/page_4f7c9ce6fd048191a957fbe5fed7e3d2)

Hepta 第二次固定审计基线为 `5062087888e095631bcf48bd84d299dbfef5f3e9`，tree 为 `e45c7ad3e875e8dc666b787170792b11f9b008c1`，相对 59db ahead 139 / behind 0。初始 compare 的 300 文件、100 commits 触及接口上限；固定 tree 完整枚举已补齐 **965 个变化叶子：930 新增、35 修改、0 删除；core 36、research 470、tools 459**，相关 tree 响应 truncated=false。指定核心增量已完成 75 份正文、668,925 B 的审阅，研究重点另分层说明；不宣称 965 份正文都已语义审完。59db 原审阅/资格继续保留，只有明确核对的来源与新候选才绑定 506。[核心审阅](https://chatgpt.com/library?file_id=libfile_fde3_f-3208ef90ed5c819187e506d803a748e5_8da960a3c0b48191a74898256d846263&account_id=personal) · [完整变化清单](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/3398b63c793b1a2d56e5fb285c1c57d51bc02f00/research/chain_system_audit_main506_20261229_a053)

第三固定基线为 Hepta d6c847e9944d7302d9ac47209a0a94bbf05a760e，tree 564720f4a544dbc85c5f768af24ebcf6e4c53f02，相对 506 ahead 106 / behind 0。根完整比较 56 项根 tree，只有 research/tools 改变；codex-rs tree 443a429225a61ac637260b16b45f29b375b0b4b4 逐 SHA 相同。初始 compare 达到 300 文件上限，随后完整树枚举补齐 **707 个变化叶子：702 新增、5 修改、0 删除，research 688 / tools 19**。37 份重点正文共 463,976 B 已单独保存与核对；707 是路径/blob 覆盖，不是每件源码都完成语义审阅。[d6 完整增补与来源](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/66d1e01510157e63ed9c08d7fb7b1cbce6f55977/research/chain_system_audit_main506_20261229_a053/d6_incremental)

**第四个已审固定基线为 Hepta a9685740129f2033fb1d9d8764977e6da1605fc0**，tree 12b75d8ab0ac0366ec660c9faec5b40a388b5167，相对 d6 ahead 18 / behind 0。比较接口返回 106 个变化路径，未触及 300 上限：99 新增、7 修改、0 删除；research 105、tools 1。两份完整根 tree 各 56 项、truncated=false，仍只有 research/tools 改变，codex-rs 与 506/d6 相同。本版保存的新增正文、Stage11、预算/时钟、校准和 NDU 独审范围分别列出，不把 106 个路径都称为逐函数审完。该固定 SHA 的两项 push CI 53056692410 / 53056692451 新鲜读回均为 completed/cancelled，不能计为通过。[a968 固定提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/a9685740129f2033fb1d9d8764977e6da1605fc0)

**发布前最新读取固定在 Hepta 0e2f721417fa36c4d312da55ccd79fbf43cc45a3**，tree 4674b062b2e1a4a0b4d79ab4253e514fe46a2346，相对 a968 ahead 3 / behind 0；43 个变化路径为 41 新增、2 修改、0 删除，research 35 / tools 8。完整根 tree 仍各 56 项、truncated=false，仅 research/tools 改变；生产 codex-rs 树仍相同。根取得其中 30 件完整正文并核身份，独审读取有限原生桥另 13 件/80,837 B；正文取得、身份核对和语义审阅的实际范围分别登记。新增旧 PRED 诊断的原执行终态未知、新条件风险 consumer 为 SOURCE_ONLY；桥的 Host 观察与 native 未运行状态分列于 §12.3。这个固定提交是本版的观察截止，不是对后来移动的 main 作持续实时承诺。[0e2 固定提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/0e2f721417fa36c4d312da55ccd79fbf43cc45a3) 该 SHA 的 push CI 53060569684（blocking）与 53060569839（postmerge）最新读回均为 completed/cancelled，未取得新的完整 CI 通过。

typed R0/R1 那一轮发布后研究分支固定在 `a70b3b9ba73f5038a96cbda0cc4691c3942e6361`，tree 为 `8b884f5ade5ee2b993f6ac8fb4f9050262146ace`。typed R0/R1 投影已按原 22 个文件、120,583 B 分七个提交发布；22 份远端正文、Git blob 和最终 ref 全部回读一致。精确 compare 为 22 新增、2,773 新增行、0 删除行、0 既有文件修改，没有改 main、workflow 或 HIA 分支，也未合入 main。此前累计 50 个研究提交、539 新增、1 修改、0 删除的历史记录保持；本次单列这七个提交，不把发布计成新的科学资格。[正式发布](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/a70b3b9ba73f5038a96cbda0cc4691c3942e6361) · [完整发布回执](https://chatgpt.com/library?file_id=libfile_fde3_f-d6af73e342d4819180448c43ad2fcf49_8da960a3c0b48191a74898256d846263&account_id=personal)

随后根已完成独立 **documentation/data-only** 发布：研究分支由 a70b3b9 推进 `3398b63c793b1a2d56e5fb285c1c57d51bc02f00`，tree `e33432fb9d1abca4d8cf1ddc74a1a46ce7bd0dd7`。四提交 3256236b、b916a612、277eab5c、3398b63c，9 新文件、255,025 B、1,653 新增行、0 旧文件修改/删除；根逐件完整正文/Git blob及最终 ref 核同。目录含 README、成本推导、来源/BT边界、三个变化 CSV、新五项实际摘要和 manifest。本版独立读回其中 6 份文档/摘要/manifest并核五份受 manifest 覆盖的正文 pins；没有重新读取根已核的三个大 CSV，九文件全回读结论引用根原发布记录。**这是文档与保存值发布，不是新 runtime 补丁、main/HIA 修改、手动 CI、PR 或科学执行。** raw-cap 与 cold/ingest 运行时代码状态仍分别保留。[精确发布目录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/3398b63c793b1a2d56e5fb285c1c57d51bc02f00/research/chain_system_audit_main506_20261229_a053)

d6 文档增补已经正式发布：研究分支从 3398b63c 前进到 **66d1e01510157e63ed9c08d7fb7b1cbce6f55977**，tree fd19fb3a3a849a9ca2c1e68f6651aac0b3c367d0。四个顺序提交为 88e1da7、b4d4978、17f0018、66d1e；8 新文件、177,207 B、1,436 新增行，0 既有文件修改/删除。全部 8 份远端正文、Git blob、compare 与最终 ref 已核同。内容包括完整 707 路径清单、有限状态续接证明、Phase4 身份比较及来源范围；没有 runtime 源码变更、main/HIA 变更、PR 或手动 CI。[正式增补目录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/66d1e01510157e63ed9c08d7fb7b1cbce6f55977/research/chain_system_audit_main506_20261229_a053/d6_incremental)

| 能力层 | 已有证据 | 尚未满足的验收 |
|---|---|---|
| 开发合同 | 详细开发计划、接口和资格状态可定位 | 原 18 项未知参数、13 项证明义务未取得逐项全闭合证据 |
| 权重数据面 | 固定 LAN 传输、断源重开、3-of-6 恢复；真实混合 dtype NPZ 精确恢复 | 独立运营、WAN、长期修复与普通消费者 |
| Hepta 普通入口 | shared-learning 原 capture/Commit；506 authored/history、lattice、comparison 显式路径 | 默认 AppServer 的完整 Cell 采用、下一请求、结算及合法跨代冷恢复 |
| 局部计算 | 固定数值模型、内核及 selected tests 有实际记录 | 自然任务收益、真实成本、完整候选树 CI |
| 演化质量 | 固定模型下有条件证明和局部实测改进 | 原保留门仍失败，跨来源、跨类别和长期多轮收益未验收 |
| Chain 最终层 | 局部协议、存储和本地提交证据 | 生产共识、独立部署、数据可用性和端到端标准后量子迁移 |

### 506 核心增量：已有显式入口与仍缺的普通循环

本轮核心增量审阅已完成指定范围：36 份当前 core、19 份旧 core、11 份依赖及 9 份研究文档，合计 **75 份完整正文、668,925 B**。其中 17 个新增核心文件全文语义检查、19 个修改文件完整差异检查，关键 Owner/protocol/CLI/model/eval 调用链另全文阅读。它补齐指定 506 增量的来源和语义范围，不代表全部 965 个变化文件已逐函数审完；本轮没有 Rust/Cargo/模型/provider 执行。[核心审阅](https://chatgpt.com/library?file_id=libfile_fde3_f-3208ef90ed5c819187e506d803a748e5_8da960a3c0b48191a74898256d846263&account_id=personal) · [完整源包](https://chatgpt.com/library?file_id=libfile_fde3_f-8c96f7ec39ec819182e5070311ffc09d_8da960a3c0b48191a74898256d846263&account_id=personal)

| 固定 506 已存在的路径 | 当前能够证明的行为 | 仍未取得的普通业务闭合 |
|---|---|---|
| native_cli_shared_learning → run_intelligence_with_durable_learning | 原 request、签名 response 持久化、Observer capture 与 Commit 源码已接通 | 真实数据进入独立评价、当前 Cell 选择及普通下一请求采用 |
| authored publication/history CLI | 原 Decision/ACK、当前 trust/CURRENT 与固定产物的发布、查询、历史恢复 | 默认 AppServer 下一任务真实消费所发布 Cell |
| lattice / stopping comparison | 显式数值头装配；两个模型在同一 Compare 操作中核相同目标、先验与当前 Owner | DENY_ALL 数学建议不授予执行权限；两次 Load 加 Compare 不是一个跨请求原子事务 |
| SelfEvolutionUnixTimeV1 | 一次 Unix 微秒采样及毫秒投影，保留原签名字段、溢出/epoch 拒绝 | 普通 Owner 尚无该新准备入口 caller；宿主时钟真实性与跨机同步仍外部保证 |
| FinalUse / native_run_control | 当前实际 model/provider/turn 绑定与 reserve/run/settle 结构 | 真实 learner/allocator、具体 Cell 消费、Chain Credit 及业务结算同链证据 |

保存的 selected qualifications 必须分列：authored publication 为 87 pass / 0 fail / 820 skip，21/21 源 pin 与 506 相同；time bridge 为 162 pass / 0 fail / 0 skip，6/6 源 pin 相同；旧 stopping pair 为 80 pass / 0 fail / 820 skip，但 19 个 main pins 中只有 9 个仍同、10 个已变，9/9 依赖相同。87 与 80 覆盖重叠，不能相加；源 pin 一致也不是本轮重新编译。完整私有原运行流未在本次全部重取，采用的是上游保存资格、manifest 与源核对。作者发布的 82 pass/4 fail、取消、86 pass/1 fail 等历史均保留；未把恢复 witness 前缀的 fixture 当成真实进程崩溃或断电资格。[范围与原失败](https://chatgpt.com/library?file_id=libfile_fde3_f-3208ef90ed5c819187e506d803a748e5_8da960a3c0b48191a74898256d846263&account_id=personal)

## 2. 已闭合的新证据缺口：R1 完整原件、独审与正式发布

R1 唯一固定比较实际退出 0：6 组、1,400 检查，36 构造、1,272 读取尝试、1,258 返回、14 预定拒绝、62 统计、36 关闭。25 输出共 27,478,343 B；9 份执行源、计划及选定环境前后相同。dictionary provider 共 34,974 调用、279,740 返回字节。没有模型、Stem、Owner、网络、科学子进程或新线程调用。原 R0 资格未重跑；R1 中的旧 reader 是本次明确冻结的比较基线。[原实际结果](https://chatgpt.com/space/page_68340ee70a8c8191ab6a0a30bb78bf16)

此前“仅取得 10 件小原件、其余 15 件待导出”已经解决。独立归档操作完整检查 35 个源/输出原件及解压内容，形成 **9,538,801 B、35 成员** ZIP，SHA256 为 `9b99ec1df5d32a2f88b60e48f2a13ac372ff561430a986e4821db0f97e410e7f`。完整文件经分块取得、重组和整包校验后已保存到 Library。[完整 R1 原件](https://chatgpt.com/library?file_id=libfile_fde3_f-6cff60d6ec8481918a76d3fcec1eae88_8da960a3c0b48191a74898256d846263&account_id=personal) · [恢复与保存原回执](https://chatgpt.com/space/page_6abbd7c364c881919755eeba1d925173)

独立保存记录审阅实际退出 0，完成 **181,435 个机械一致性检查**：70 次完整文件读取、2,837 事件、34,974 provider 记录、1,258 返回值、24 条元数据观察及全部 9 个配对计时。没有导入或调用候选、oracle、模型，没有重跑原实验。这是保存记录和字节守恒证据，不能记作 181,435 个独立科学样本。[完整独审](https://chatgpt.com/space/page_54b4b348c0288191b9ea97f5f8d18a8d)

R1 发布时的真实格式门另有完整原件：9 条命令实际退出 0，18 份流完整，26 个受核文件前后相同，耗时约 0.250188 秒。回执明确不声称格式器选中了这些 Python 源，也不声称执行完整 checkout 或 required CI；未手动派发 CI。格式门和 Git 发布均未重跑 R1 科学调用。[发布及格式门回执](https://chatgpt.com/library?file_id=libfile_fde3_f-d6af73e342d4819180448c43ad2fcf49_8da960a3c0b48191a74898256d846263&account_id=personal)

固定 506 的此前 CI 只读观察继续保留（未取得 d6c847e 的新完整 CI 资格）：Hepta 506 的 push runs `53046272863`（postmerge-ci）、`53046272864`（blocking-ci）均为 cancelled，blocking required job `164259121700` 也为 cancelled。Chain 660 的 push run `51581706042` 为 baseline failure：external evidence/protocol/quality/x64-from-zero 失败，runtime/fuzz/repo-truth/arm64 通过，fan-in rust baseline 失败；CodeQL `51581706300` 为 cancelled。这里只记录原状态，没有触发或重跑 CI，取消不算通过，局部格式和机械回归不能关闭 B03。[Hepta blocking](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/53046272864) · [Chain 原 CI](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/51581706042)

### 索引优化的准确收益

| 查询 | 旧 reader 元数据访问 | 新 reader 元数据访问 |
|---|---:|---:|
| 首部 | m | 2 |
| 中部 | m | 4 |
| 尾部 | m | 1 |
| 空切片 | m | 0 |

在严格正长度、连续且完整覆盖的分区下，新增不可变 offset 索引把非空选择降为 O(log m+k)，构造和存储增加 O(M)。非末尾请求可能多读一个停止哨兵。等值论证要求同一初始缓存和相同顺序的 provider 返回/异常流；时间敏感 provider 不自动满足该条件，分配失败也不在等值结论内。

全部九对计时保留，包含不利构造结果。m=16,384 的 64 次暖缓存尾读批次比值为 118.961、211.745、308.950；前两对构造分别增加约 30.267 ms、18.177 ms，不能省略。三个配对不是性能分布或置信区间。实际 fixture 使用 8 B 块以隔离元数据成本，不是生产块大小建议。

新增的 V58 摊销分析只读取上述九对原计时，没有新增实验。令 C0/C1 为 R0/R1 构造成本，B0/B1 为一批 64 次暖缓存尾读的成本；若同一不可变版本复用 q 批且批次成本可线性近似，已计时子和收益为 G(q)=C0−C1+q(B0−B1)。若未计入部分的净差额为 ΔU=U1−U0，完整成本有利还须满足 **ΔU<G(q)**。首次 warming、计时外 hash、网络获取、模型组装、Owner 权限、持久化与版本失效成本均在 ΔU 中，不能默认为零。[九对原值与完整推导](https://chatgpt.com/library?file_id=libfile_fde3_f-b763dbb3ee5881918c442f413d8096ab_8da960a3c0b48191a74898256d846263&account_id=personal)

| chunks m | 配对 | R1 构造额外耗时（ns） | 一批64读的计时子和收益（ns） | 线性投影最少正批数 |
| ---: | ---: | ---: | ---: | ---: |
| 16 | 1 | -43150 | 74078 | 1 |
| 16 | 2 | -3296 | 53560 | 1 |
| 16 | 3 | -38411 | 62767 | 1 |
| 1024 | 1 | -803128 | 3304771 | 1 |
| 1024 | 2 | 4709227 | -2248221 | 2 |
| 1024 | 3 | -121356 | 3021182 | 1 |
| 16384 | 1 | 30267224 | 12561521 | 1 |
| 16384 | 2 | 18176910 | 57628108 | 1 |
| 16384 | 3 | -7686867 | 83146000 | 1 |

1024 chunks 的第二对在首次构造加一批读取后仍慢 2,248,221 ns；线性投影到两批也只剩 212,785 ns 子和收益。这个例子以及 16,384 chunks 的两次构造退化均保留。q>1 的结果是条件投影，不是测得的新批次；九对观测也不是延迟分布、置信区间或未来性能保证。索引应与不可变 manifest 版本一起复用，版本改变时重新绑定。

对同一串行工作负载，原成本恒等式 T1=To+Ts/s+ΔC/q 仍可用于区分加速部分和未变部分；真实服务的 Ts/T0、复用次数 q 和 ΔU 尚未测量。网络、验证、串行状态写入或模型执行仍可能决定吞吐上限，B26 的普通请求全成本门未关闭。

## 3. 真实混合 dtype 模型和 BT 式分发

typed-v3 R0 的固定资格已有 9 组、206 检查通过，353 输出、3,706,696 B、27 输入保持；独立原件核对为 1,303 个机械谓词。两份真实 NPZ 各 156,744 B，含 19 个 F32 参数数组、2 个 F64 参数数组和 uint8 metadata。4 次完整 materialize 逐字恢复原 NPZ，2 次原 Stem.loads 成功。没有前向推理、训练、质量评价或采用。[R0 完整原件](https://chatgpt.com/library?file_id=libfile_fde3_f-488a789f0acc81918f462be96b6ac246_8da960a3c0b48191a74898256d846263&account_id=personal)

当前实现保留 dtype、shape、原始位、NPY header、ZIP local 前缀和 central tail，支持有界 ZIP_STORED、C-order、非空正维数组。上限为 256 MiB；F16/BF16、空或零维数组、压缩 NPZ 和任意大模型流式加载不在已实现范围。publisher 读取全归档，完整 materialize 仍需全部载荷；缓存上限只统计保留的 body，不等于进程内存上限。R1 没有再次调用 materialize，完整恢复资格仍属于原 R0。

固定 4 B 权重编辑后，按 NPY 边界的 16 KiB 分块新增载荷为 9,302 B；整文件为 156,744 B。该对比不含 manifest、校验、网络、重试、保管和采用成本。BEP52 的 piece 至少 16 KiB 且为 2 的幂，因此内部 4 KiB 分块不能直接称为标准 BT v2 piece。[BEP52](https://www.bittorrent.org/beps/bep_0052.html)

可采用内容寻址、多源取得、分块校验与后台修复，让网络上的 Cell 集合共同覆盖一个固定模型版本。版本 manifest 还须绑定完整 Cell 集合、依赖顺序、dtype/shape/字节序、runtime/Core 和原模型身份。下载到合法片段、完整模型可重建、发布者有授权、CURRENT 允许采用、实际任务收益合格是五个不同事实。

按需装配可提高访问效率，但不能让同一次推理混用未经验证的不同版本 Cell。应由不可变 manifest 固定本次版本；更新先成为候选，取得内容和资格后再由原 Owner 原子切换。独立运营商的保留期、副本承诺、掉线补偿、修复流量和恢复时间仍需真实多主机验收。

### 当前 Chain 保留和多跳发现的实现纠正

固定 Chain 660e 的 TCA3 **已经实现完整版本 catalog、Pending/Active/expired-unretired roots 与 rooted GC**，并有普通 Node/M12 retain/repair/retire 接线。retire_object 在原 writer transaction 中检查所有未退休 roots；到期不等于自动可删。Node 将实际资金锚与 native 高度用于退休判断。两个独立 owner 不构成一个原子事务，复制或扣费后的部分失败仍须沿原 operation reconcile。旧接受规范中“尚无完整版本 owner”的文字不能覆盖当前源码。[完整 BT 接线审阅](https://chatgpt.com/space/page_99b60585c7848191929ac755768b471d)

DHT 当前已有最多 **8 queries / 32 peers** 的 IPv4 有界多跳查询、XOR 排序、去重与原 session 聚合预算。旧文档的 one-hop 描述已落后；这不证明持久公共 routing、announce、独立 bootstrap、返回 peer 自动 dial 或公网长期资格已经完成。

| 待衔接边界 | 已有实现可复用 | 仍需真实完成的事项 |
|---|---|---|
| 单一完整版本 | TCD/TCV/CTS 固定闭包、模型/环境及状态兼容；Owner CURRENT 与每次 use 检查 | 普通 Owner 认可的 release/typed manifest/NPZ/loader 唯一绑定，禁止随意拼接历史版本 |
| NPZ 格式 | typed v3 原 ZIP_STORED/NPY 字节与 F32/F64；TCM 可承载 opaque payload | 当前 dense safetensors F32/F16/BF16 与 typed NPZ 不同；不能默默转 dtype、丢 metadata 或扩大 profile |
| 活动使用与保留 | TCA3 rooted GC；Hepta File/Arc/Weak 与进程驻留 | lazy read、未知切换和 restart 的未来读取需求须登记原持久 retention 根，并在实际任务/设备完成后释放 |
| 独立可取得性 | 原完整版本 fetch/readback 与聚合预算 | 独立 provider/failure-domain 来源、发布者离线 cold retrieval、长期修复、全部失败与实际成本 |

已有完整复制到独立 RAM 的模型不会因磁盘 GC 自动产生内存悬空；反之 Arc 存活不能保证未来远端块可得。8 B 的 typed 软件 fixture 也不是 16 KiB–4 MiB TCM 传输块：必须显式按原 NPZ offsets 映射并核原聚合预算。所审调用闭包没有建立普通 Hepta loader 到 TypedChunkReader/BT fetch 的真实 NPZ 消费链；这是一条具体缺口，不是声称全仓绝无其他 caller。独立运营、持久 active-use 和普通消费仍分别约束 B18、B23、B24、B30/B31，不合并或删除原条件。

本次 BT 审阅保存 65 份正文、788,898 B，范围为 Chain 660e、Hepta 506 和已发布 a70b3b9 typed profile；未逐函数讨论的部分不称已审。历史同机 composed BT 运行的第二次算术答复错误、efficacy=false、六个同宿主 shard slots 等限制保留；该历史不是当前版本新实验或独立运营者证据。[已公开文档](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3398b63c793b1a2d56e5fb285c1c57d51bc02f00/research/chain_system_audit_main506_20261229_a053/BT_INTEGRATION_SCOPE.md)

### NPZ→TCM 范围映射：新 14 项机械资格已经实际通过

最初 8 文件 V1、随后 19 文件 V1R1 均完整保留；最终冻结 V1R2 为 **23 件、240,899 B**。它明确 32-byte 身份通常写成 64 hex 字符；跨 dtype 相同内容的 plan 只表示首个物理 occurrence；成功 clear fence 与 return 之间的任意异步中断不能称为原子交付。mapper 按固定 NPZ offsets 求 TCM block intersections，fetch seam 借用调用者同一原 session。[完整冻结原件](https://chatgpt.com/space/page_e960e7f4e9f08191b6f984ec2800a594)

运行前新鲜核同 Python、CPU0、空间、全部 23 文件与不存在的唯一输出目录，按原计划 1c9dca6c3303446c8c6659814f983766e66cea062dbe7935e14938a93960d411 **只执行一次**。实际 **14/14**：116 次显式 API＝71 返回＋45 预期拒绝；recording-bridge admission 21＝20＋1，read 86＝84＋2；25 fixture、42 test 事件。worker 3.305460097 s，末端 supervisor 4.210436641 s；父子退出 0、child 已回收、原进程组已消失。原 16/17/20 秒条件及 32 MiB 分账未改。

根独立核对全部调用与分项清单、54 原始文件/2,562,709 B、53 个末端 inventory pin、42 blobs 和 261 次内容引用。首版只读收集器误设调用事件必相邻，遇原重入顺序 94-start→95-start→95-reject→94-return 时失败；原脚本和 exit1 保留，第二版仅修正按唯一 sequence 和嵌套顺序配对，未重跑候选。完整 ZIP **86 members / 164,828 B / SHA256 14010dab83cbf65337b6e73e6812d3c60062d45fe1011f70d09b5ceb5e916b88** 已逐成员读回并存入 Library。[实际说明](https://chatgpt.com/library?file_id=libfile_fde3_f-dcc427f84ef0819195fcc89681d4a03f_8da960a3c0b48191a74898256d846263&account_id=personal) · [完整实际原件](https://chatgpt.com/library?file_id=libfile_fde3_f-265332b3d9dc81918dce584ccdec8432_8da960a3c0b48191a74898256d846263&account_id=personal)

此资格覆盖作者小型 ZIP_STORED/NPY v1、F32/F64、TCM1 的范围/格式/拒绝/预算机械行为。recording session 是模拟，**native_bridge_qualified、async_atomic_return_qualified、ordinary_owner_qualified 均为 false**。没有网络、训练、模型或原旧任务调用；耗时不是速度增益或 TPS。真正 Python→Rust session、普通 Owner、持久 active-use/GC、独立保存者和下一请求采用仍按原 B18/B23/B24/B30/B31 条件验收。

## 4. 59db 至 506 的普通模型接线与冷恢复边界

59db 原审阅确认，新增显式 `hcsn-lattice-query` profile 已进入普通 CLI/worker 路径：配置 digest 和合法 state 0–8，经过 owner 加载、activation/health，再执行 LoadLattice/PredictLattice。它是固定九态数值头的消费入口，不能称为完整 HCSN foundation model 或任意 Cell 采用。fixture 为 1,226 B，三步基线为 1,230 B。[worker 入口](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/59dbd4fab62684ea17d7f4590e3ecc58f790c009/codex-rs/hepta-infer-worker-host/src) · [Agentd 模型入口](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/59dbd4fab62684ea17d7f4590e3ecc58f790c009/codex-rs/hepta-agentd/src)

加载逻辑要求 Model/Parameters 的 DatasetIndependent 作用域、完整 V2 manifest/snapshot/payload/profile，并在使用时重核当前信任和授权。时钟倒退或错误会清除 resident/state。descriptor、manifest、registry、payload 分别有 1 MiB、64 KiB、16 MiB、16 KiB 限额；启动/查询预算 120,000/30,000 ms，queue/resident 为 64。目录和文件有 canonical absolute、NOFOLLOW、nlink=1 等约束。profile digest 不能替代执行 binary 来源，daemon shutdown 等待也未自动受 work timeout 约束。

上游 lattice consumption 记录为 71 passed / 821 skipped，四个测试二进制；其 24 个源 pin 中 22 个仍匹配 59db 已审基线，neuron lib 与 BUILD 已变化。three-step 记录为 5 passed / 396 skipped，五个相关 Rust/fixture pin 与 59db 相同。这两份不同筛选与来源的记录不能合并成当前完整套件 76 全通过。较早 worker 的 540 pass / 4 fail / 6 skip 与四项限定重跑，也不能改写成一次完整 544 pass。

原 stored-only R2 已重新对应到 59db，32 件源码/证据共 439,576 B；五个候选文件 74,710 B，与原 R2 内容相同，14 worker 加 6 owner 测试仍为 SOURCE_ONLY。两被改生产文件与基线相同，三个新增路径不存在，未覆盖当前 27 项核心增量。相关查询只读取已打开 Owner 的内存/frontier，不调用 Observer；外层 owner 打开、恢复以及 prune/clear 的副作用须分别描述。[重定位源码](https://chatgpt.com/space/page_d590fe54e7488191adea0e9b80f7170c) · [作用范围](https://chatgpt.com/space/page_b7b4db41acdc8191a5865b9aada0668e)

针对 terminal 早退的原缺口，冷 CLI V1R2 已形成完整 **43 件、665,217 B 的 SOURCE_ONLY 候选及证据**：11 个 Rust 文件涉及四处修改、七个新增，差分 +1,519/−3；另有 **23 个新增测试函数定义**，核心 7、绑定 6、CLI 10。它们均未编译或执行；上面原 14 worker 加 6 owner 测试也未取得新资格。原默认 terminal 拒绝重放与 lattice 代码保留，新显式历史 profile 在 driver、FinalUse、stdin 和 RunStart 之前分流。[源码与测试清单](https://chatgpt.com/space/page_529be1d89e7481918643c287a8d167b7) · [完整差异及静审](https://chatgpt.com/space/page_789ff2a22eb081918917f75ffa27ad38) · [固定来源与权威索引](https://chatgpt.com/space/page_37d1fec1e8948191a2afddd7a81b47e2)

候选只打开既存的固定 journal，保留只读、NOFOLLOW、普通文件及同一独占 lease 边界，完整内容上限为 64 MiB；不完整尾部拒绝，不转入原 create/append/repair 路径。原默认 open 保持。初稿中 Pending 提前构造 AgentdConfig 并触及 writer.lock 的问题已独立修订；原 worker 与经正常 Supervisor Starting、锁、bootstrap/readiness 取得的当前 owner 身份分开。

| 五路径源码条件 | 候选控制流及权限边界 |
|---|---|
| 无 stored response | 完成本地原身份核对后 Pending，不构造 config/owner，不调用 Observer；Pending 不证明全局从无 effect |
| 有 response、当前 run 表 None | None 仅表示当前表无行；仍须当前 owner 身份、原 Decision 绑定及精确 Outcome 查询，不制造 terminal、receipt 或 admission |
| 当前 run 表 Some 冲突 | 前置冲突拒绝；查询后冲突保留已观察历史与错误并最终 Err，不改写当前行或授予权限 |
| owner generation 更新 | 历史 worker generation 固定，当前 owner 走正常 Starting/锁/readiness；历史记录不铸造新 generation，真实跨代全过程未验证 |
| 精确提交回执缺失或查询失败 | None 为 NoReceiptObserved；取消/超时/拒绝保留 SignedIntentStored 与原因；原 unacknowledged 回执不升级为 ACK，不自动 retry/Commit/推进 witness |

未发现 run_status=None 直接把 Pending/Unknown 提升成确认历史的源码路径。CLI 的 Ok/exit0 只表示完成检查；SignedIntentStored 也不能单凭标签认证签名。精确原 ledger/event/support/witness 回执只证明对应历史，不证明外部物理真实性或当前任务权限。[五路径独立语义原文](https://chatgpt.com/library?file_id=libfile_fde3_f-42725e8334c48191ba618b83e5bb09f3_8da960a3c0b48191a74898256d846263&account_id=personal)

只读声明限定该历史入口及查询链。正常 daemon 打开/恢复可能维护文件和锁，owner loop 可能 prune/clear 内存模型；取得 journal lease 也不是毫无 OS 状态变化。源码审阅与未执行的测试定义不关闭普通 CLI 的真实编译、冷启动、并发及跨代资格。

### cold CLI 对 506 的最小源码合并

旧 59db V1R2 完整文件不能直接覆盖 506：那会删除新增 StoppingComparison、Authored 及其 history 分流。现已以固定 506 为底完成 **16 路径、6 修改/10 新增、207,895 B** 的独立 SOURCE_ONLY 合并，13 件保留候选逐字不变，仅 CLI、bin 和历史测试三件作适配；原五件 R2 overlay 仍须一起包含。当前原 reconcile_capture 的缺 response 分支会查询 Observer，不可替代候选 stored-only helper。[合并报告](https://chatgpt.com/library?file_id=libfile_fde3_f-6fe4fcbf953c81918c1c064edb95799b_8da960a3c0b48191a74898256d846263&account_id=personal) · [完整候选与来源](https://chatgpt.com/library?file_id=libfile_fde3_f-742d63d94f648191bd27818b60971804_8da960a3c0b48191a74898256d846263&account_id=personal)

完整补丁 125,809 B / SHA256 e5a7e805ea2d96c25ce67f317e50b905c7562f927932bb2db338aa550524b586；相对旧保留候选的差分 11,735 B / 4fe4a28cde246f47dd59c60ceca03c6255a9510b73ec8223f9839e66e79cf139。187 项是来源、字节、逆差分与定义核对，**不是 Rust 测试**。根另从原 Page 核实新 13,279 B 历史测试含旧 10,878 B / SHA256 fecdd77802f018cd89b81539f77bdeca2a3a320e7b9cf65adf00b5376f29aa9b 的逐字前缀；这是源码保留事实，不是编译结果。

静态定义应逐项计数：旧 cold CLI 23、新增跨 profile 拒绝 1、R2 worker 14、R2 owner 6，共 **44 个 cold 定义**；另保留 6 个当前上游父测试，合计 **50 个定义，编译/执行/通过数均为 0**。新增一个函数覆盖三种现有 profile 的五条断言，不把 15 条断言扩充为 15 个测试。原五路径 Pending/None/冲突/代际/缺精确回执语义保持；历史事实不能铸造当前 admission，daemon open 维护写与该历史查询本身无 ledger 写分别陈述。

原合并报告笼统的“没有执行授权”应勘误：**用户已授权持续推进**；本轮实际交付限定 SOURCE_ONLY，旧 E08 自动审查拒绝的执行不能重派或变体绕过，当前正式工具链不可用。它们是执行与证据边界，不是要求用户重复授权。未编译源码和 50 个定义不关闭普通冷启动、并发、跨代及完整业务资格。

## 5. 本地机械回归与输入字节门

### 关闭后的调用隔离

固定 59db 的整数计算适配器 close 释放 owner/service/journal，却未先设置 fenced。旧源码在关闭后接收下一个合法序号时，先递增 sequence、创建 calls 目录、保存三份输入和 INTENT，随后才因 owner=None 报错。

本次完成一个新的、有界的本地机械对照：按固定源码 AST 只装配六个 I/O/校验 helper 与 invoke/close，不执行构造器、不导入仓库模块，也不调用 HIA/native。旧版的上述副作用实际复现；候选仅在 close 第一行增加 `self.fenced = True`，新增单项回归通过：拒绝前 sequence 仍 0、owner 调用 0、无 calls 目录、无输入或记录写入。

执行退出 0，外层 1.512169345 秒，原输入前后相同；13 件输出清单核同，全部输出与根回执均保留。18 成员完整包为 25,168 B。原 17 个测试定义逐 AST 保持，但没有重新运行；这是一项真实回归，不是 18 个全套通过，也不证明并发 in-flight 调用安全。补丁尚未取得正式 Git 发布回执。[实际原件](https://chatgpt.com/library?file_id=libfile_fde3_f-0dd7769bbfd08191a1ef92232bdead49_8da960a3c0b48191a74898256d846263&account_id=personal) · [源差异](https://chatgpt.com/space/page_f31adeac32708191a55509c744b66d5f) · [完整实际结果](https://chatgpt.com/space/page_89b53323826881918778556da49aad82)

整数 ABI 的状态 10/11 仍要求完整 output 不变，状态 15 只保证 commit=0，不能写成完全失败原子性。固定 59db 的 host adapter 写盘/hex 前缺 raw-byte 上限，clock-memory restore 在摘要/JSON 解码前也缺 raw 大小门；这些源问题与前述 close 一行修复分别留证。

### Raw-byte 上限候选的 11 项实际机械资格

三个独立 Python 模块候选已完成本地唯一机械运行：`clock_memory_20261231/model.py`、`clock_memory_native_20261231/adapter.py`、`integer_mass_bellman_native_20261231/adapter.py`。父监督器与 worker 均实际退出 0；11 个新测试方法产生 33 个原事件，8 个冻结输入前后相同，stdout/stderr 原字节完整，worker 已回收，未超时。外层约 2.226978 秒；0 旧测试套件重跑、0 native/remote 调用、0 正式发布。[旧 11 项完整实际报告](https://chatgpt.com/library?file_id=libfile_fde3_f-cbcdf74b4c5081918f43d711034892ad_8da960a3c0b48191a74898256d846263&account_id=personal)

有限范围包括 host 超限在 hash/hex/sequence/写入前拒绝，精确 cap、原类型与请求拒绝语义保留；ABI plus-one 不被重新标成 host 拒绝；restore 超限先于 hash/JSON，行数与宽度先于 sample 构造拒绝。native 状态部分使用显式回执替身，不能继承原 native 资格或证明真实 native 已运行。

原最大声明域测试对象的 dumps 返回观测为 **Gene 1,028,364 B、State/Memory 1,257,604 B**（根回执类型键为 `Memory`）。这是逐测试 CPython return profiling 记录的既有测试编码长度，没有为统计额外调用 dumps，不是生产输入大小或 cap 常数。三个模块仍未正式 Git 发布，普通 Owner 与生产网络资格均为 false。

固定 506 的上游 model 已加入 2 MiB byte cap，两 adapter 在上游仍未包含本 lane 的修复。原 11 方法只绑定其原固定输入；下面的五项是对新的 506 model 候选独立运行，不能将旧 actual 自动套用新源码。

### 新 506 model 的独立五项实际结果

原 11 项的完整实际归档已经补齐 Library，原 ID 待补不再是当前缺口。[旧 11 项报告](https://chatgpt.com/library?file_id=libfile_fde3_f-cbcdf74b4c5081918f43d711034892ad_8da960a3c0b48191a74898256d846263&account_id=personal) · [旧完整原件](https://chatgpt.com/library?file_id=libfile_fde3_f-6a832e46676c8191a39b9c8af8032937_8da960a3c0b48191a74898256d846263&account_id=personal)。它仍绑定原三模块、8 输入和显式 adapter receipt 替身；没有重跑旧 17 项套件或 close 回归。

固定 506 上游 model 已有正长度与 2 MiB byte cap。新的重定位候选保留这些原语义，加入 JSON 行数/行宽在 Sample 构造前的检查；候选 model 为 8,622 B / SHA256 32110ae7fbca6fee7d4f75f8be0edeb643e358f205032bd17a17d8cbd6bc9b58。它另完成唯一一次 **5/5** 有限机械资格，controller/worker 均实际 0；15 个 start/success/stop 事件、6 个冻结输入前后同，完整 stdout/stderr、无 timeout/truncation，worker 已回收。[新五项报告](https://chatgpt.com/library?file_id=libfile_fde3_f-3944aedba4bc8191a4c5c8e9e63db500_8da960a3c0b48191a74898256d846263&account_id=personal) · [24 件完整原包](https://chatgpt.com/library?file_id=libfile_fde3_f-0c61bc3648e08191a46e12e69d0333cf_8da960a3c0b48191a74898256d846263&account_id=personal)

controller 为 0.9890346259999205 秒，worker 为 0.792297430999497 秒；0 adapter、close、旧套件、native、Owner、网络调用，也没有新增模型训练/forward。该次直接受测的是 model 的格式/边界方法，不能把“0 native/Owner”读成“没有执行任何 Python model 方法”。完整 24 成员 ZIP 为 36,309 B / SHA256 80ef889b87a72817756cf007aab157319da5cbd540a5471ecb39005c1e372bc9。

五项分别覆盖：零长度或超过 cap 在 hash/parse 前拒绝；精确 cap 到达原 parser 的显式 sentinel；最大声明域 roundtrip；行数/宽度在 Sample 前拒绝；canonical/identity/cursor/bytes 行为保持。既有 dumps 返回 profiling 的五次 Gene 和两次 Memory 长度与旧记录一致，未另加 dumps。旧十一与新五是不同输入/范围的两次固定资格，**不能合并成完整 16 项产品套件**。新 model 和两个 adapter 的候选代码仍未正式 Git 发布，真实格式门未完成；后来的文档/data-only 发布不改变这个状态。输入 bytes 进入接口前已经分配，前置文件读取、网络、解压、深度、RSS 与耗时仍各有预算义务。

## 6. 新的独立数学结果：更高价值需要更多观察

本轮对八态三步基线和九态格点候选独立构造 I−P 线性系统，用 BigInt 约分有理数消元同时求成功率和期望观察数，再核对固定策略价值、后验转移、Bellman 条件和有限时钟语义。两组系统、17 个策略状态、10 个有限时域参考状态、**184 项检查全部通过**；Rust、HIA、模型前向、云调用和自然任务样本均为 0。[完整证明与实际结果](https://chatgpt.com/library?file_id=libfile_fde3_f-ececdb8fec0c8191a2fc2adfb87949a8_8da960a3c0b48191a74898256d846263&account_id=personal)

| 同一固定模型与目标 | 三步基线 | 格点候选 |
|---|---:|---:|
| 成功概率 | 27/32 | 27/28 |
| 期望观察数 | 19/8 | 39/7 |
| 每观察成本 1/64 时的价值 | 413/512 | 393/448 |

候选价值增益为 253/3584，额外观察数为 179/56，观察次数比为 312/133，约 2.35 倍。在保持两个策略不变且每次观察同加费用 κ 时：

ΔV(κ)=253/3584−κ·179/56。

严格正增益要求 κ<253/11456；若同时维持候选原最优策略区域，从 c=1/64 出发的余量为 κ<61/5312。κ 必须以同一效用单位实测，不能把设备、通信、验证和动作费用默认为零。

候选动作区域为 27/2564≤c<9/332。无限格点论证还需要固定隐藏二元状态、条件正确率 3/4、hazard=0、三步到达阈值概率至少 1/64，由此有 P(τ>3n)≤(63/64)^n 及有限期望终止。有限算术检查本身不证明真实任务符合此概率模型。这些假设下的数学成立，与真实训练质量和共识工作量真实性分别验收。

### 七先验的完整费用条件

对原保存七先验、同一 p=3/4、原 c=1/64、各行固定策略，设新增共同单位观察费用 κ、其他期望费用差 ΔF，且不重复计入原 c，则 ΔJ=ΔV−κΔT−ΔF。T 是期望观察数，不能直接替换成物理秒数；若改变策略、生成律、目标或反馈须重新建立条件期望。[原值与完整公开推导](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3398b63c793b1a2d56e5fb285c1c57d51bc02f00/research/chain_system_audit_main506_20261229_a053/NET_COST_CONDITIONS.md)

| 先验 | ΔT | ΔV | ΔF=0 的严格 κ 上界 |
|---|---:|---:|---:|
| 1/10 | 537/560 | 759/35840 | 253/11456 |
| 1/3 | 5309/2184 | 799/10752 | 10387/339776 |
| 2/5 | 179/56 | 253/3584 | 253/11456 |
| 1/2 | 179/56 | 253/3584 | 253/11456 |
| 3/5 | 179/56 | 253/3584 | 253/11456 |
| 2/3 | 5309/2184 | 799/10752 | 10387/339776 |
| 9/10 | 537/560 | 759/35840 | 253/11456 |

在**共同 κ≥0、共同 ΔF≥0** 下，全部七行严格改进当且仅当 **(537/560)κ+ΔF<759/35840**。中间三行的 ΔV 与 ΔT 同为端点行的 10/3 倍；1/3 与 2/3 行相对端点行的净差在 κ=0 为 5713/107520，在 κ=253/11456 为 48/2327，线性区间两端均正。等号只持平；一旦端点行不正，就不能宣称全部七行严格提高。若 ΔF 因先验不同，必须逐行代入，不适用共同费用的单一 iff。

非负权重和为 1 的预先声明七类混合可按条件期望加权；每行严格正保证任何这种混合严格正，某个混合正不能反推每类保持。这个代数结论没有新模型/求解器/样本调用，没有重优化保证；真实 κ、ΔF、类别条件及普通采用费用仍未测量。

### 506 新增上游有限结果的范围

新增 dual-native Cell 记录为 15 次真实 owned HIA 调用：主进程 9、冷进程 6，Memory 7、stopping 8。固定事件展示父状态分裂为两个子状态、一个子节点切换完整 Head、以及通过外部最新锚在新进程恢复。相邻独审的 3,003 项是保存原件核对，没有新增 candidate/reference/native 调用。其 1/64 与 1/37 是不同模型费用目标，不能用作同目标收益改进；自然样本和生产采用均为 0。外部锚仍须真实保管，内容一致性不证明外部事件真实。[上游双核实际公开记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5062087888e095631bcf48bd84d299dbfef5f3e9/research/hcsn_dual_native_cell_qualification_20261231/RESULT.public.json) · [保存记录独审](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5062087888e095631bcf48bd84d299dbfef5f3e9/research/hcsn_dual_native_cell_independent_review_20261231/REVIEW_ZH.md)

任意先验的 CPU 构造资格新增 140 配置、6,581 检查；同目标的七先验对比另有 57 检查，native=0、new_external_samples=0、production_adoption=false。范围仍是给定二元生成律和有限目标；不能将它们加成自然任务质量、普通下一请求净收益或长期 RSI 资格。[原资格与对比](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5062087888e095631bcf48bd84d299dbfef5f3e9/research/hcsn_binary_stopping_field_20261231/arbitrary_prior_qualification/QUALIFICATION.json)

以上均为上游固定记录的只读审阅，不是根代理新运行。原 regime 保留门仍失败，dense64/renewal 也保留独立退化；新小模型组合不关闭 B08、B09、B29 的原生产阻塞。[本次根保全的研究正文集合](sandbox:/workspace/scratch/a05362eb1284/main506_delta_v58/SELECTED_RESEARCH_SOURCES.json)

## 7. 研究进度与有效吞吐的剩余约束

当前研究账本明确 all_original_goals_closed=false。最新 Stem 固定结果含 2,560 episodes、1,280 mirror pairs、14 actors，fixed_original_gates_pass=false、simultaneous_retention_pass=false、adopted=false；总体均值 +0.859375 pp 不能覆盖 simultaneous lower −8.32079005 pp，两组 Markov 保持差分别 −4.6875、−3.90625 pp。NLL 改善也未阻止正确率由 194/256 降为 192/256。不能以优化了数值目标宣称原保留任务通过。

原 NDU residual32 V1 只尝试 8 个输入、返回 7 个，第八个超时，其余 24 未执行、postcheck 未执行；这个失败永久保留。**较晚独立 F64 residual32 V2 已完成**：32 个作者合成 supplied-word 调用＝10 正常返回+22 预期拒绝，candidate work 8,078、reader work 8,202、独立 reader 3,326 检查；科学执行 1 次、科学重试 0，神经网络/native 调用 0。固定 ROOT_ACTUAL_ACCEPTANCE_V2.json 为 6,635 B / SHA256 9b1af5d28f4a873910c962cfabe01543a6a2a639997f2a9498a6c972b620f552；本版完整只读，不重新运行其候选或 oracle。[V2 完成原件](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5062087888e095631bcf48bd84d299dbfef5f3e9/research/ndu_portfolio_continuation_20261229/f64_residual32_completed_actual_v2/reviews/ROOT_ACTUAL_ACCEPTANCE_V2.json)

V2 后续两个只读收集失败也保留：science job 1a2cbf31795-13a23-4260 实际 0；reader V1 1a2cbf97d6e-13a23-432d 与 V2 1a2cc02466e-13a23-4436 各实际 1；reader V3 1a2cc06f4ea-13a23-44e4 实际 0。原报告将读器排序问题定位为 whole-string 与 Path.parts 的差异；只修读器检查，没有改科学源码/原结果。最后记录 153 个科学原件、247 个全部原件、2,622,201 B；P10 未提供高精度独立 oracle、自然校准/物理费用/model/projection error 等仍未补证，不能提升 B08/B09/B29。

PFT 分支的 321,908,995 参数模型仍为 2 次加载、98 次 forward、independent_holdout=0；已见特征上的 protected-head 条件结论不等于任意完整权重可由输入/输出唯一确定。这些是上游原记录，本版没有重新训练或制造独立样本。[既有研究原文集合](https://chatgpt.com/space/page_af5466741f208191a26f1122be043225)

整数 Bellman、lattice stopping、clock-memory 分别有上游固定 native 资格记录；范围是声明的有限 ABI、样本和资源合同，不能相加成一个生产全套。clock-memory 的 nilpotent shift 和有限历史表示不自动给出一般部分观测任务的充分统计量。容量公式中的过程条件、Lipschitz 常数和真实成本仍是外部前提；程序生成摘要不证明这些条件成立。

吞吐需同时记录任务受理、共识确认、有效更新、采用及下一请求收益。对每个实际采用更新的计算工作 C、网络字节 D 和顺序 owner 占用 S，理想化上界受 min(P/C,B/D,1/S) 约束；法定人数等待、长尾、失败、screen 回退、恢复和保管还会降低实际值。单内核速度、暖缓存读取或一次导入耗时不能换算链 TPS。

当前具体热点包括：完整 manifest/索引构造、完整模型 materialize、shared owner 串行部分、历史 ledger snapshot 复制、重复 prefix 验证。已有 snapshot_anchor 草稿可在保持原锁和 writer 语义的前提下避免一处 O(N) 历史复制，但未编译；另一个历史前缀每步 O(mT) 校验会累计至 O(mT²)，应以有界可信状态和可恢复增量验证设计另行证明。

### clock-memory 窗口候选：单次实际失败，完整前缀已归档

固定 506 的 Memory.ingest 原中段由 Gene.document 构造 shift/scatter 再重建 rows。候选只将这一中段改为新 Sample 加旧 rows 的前 S−1 项，保留 admission、expected_state 和最终 Memory.__post_init__。旧源 8,434 B / 9adca7cf1d78581e0866efcfcc6cf6eba902c705e19bb1ad8c2a1f37c427b54e；候选 7,823 B / d03916c1151522a00de660e21e0457fa0a9988448bde8378ea8b39666dbe5d45；它与已通过五项测试的 8,622 B byte-cap model 是不同源码身份。

等值证明只覆盖已准入精确类型、frozen Sample/tuple 的合同值、规范序列化及后续合法 API。复用对象的 Python identity/别名不同；反射、覆写、子类、异步中断和分配失败不在证明内。最终检查仍线性，整次 ingest 不能称为 O(1)，历史移位也不是权重训练。

原准备包的计时编号歧义已在唯一执行前明确为 zero-based input index、output pair=index+1；原版本完整保留。实际冻结输入 **27 件、237,715 B**，计划 SHA256 **920d75db30e00d5e46d683c7d73bbd1b7a6c2af43bb27f6c8fc2060290cf1ce0**。预定 380 API/62 ingest/9 timing pairs 没有全部完成。外部命令 exit1、child −14/SIGALRM，最后写后观察 16.237236492 s；已回收且原进程组消失，整体 passed=false。[原准备记录](https://chatgpt.com/space/page_7806aaea6ab08191a053c4e0cec3485e)

完成后的原件有 **210 条已经保存的 API 返回/异常记录**，202 返回＋8 预期拒绝，baseline/candidate 各 105；其中 ingest 18。记录在 API 返回后写入，因此 210 不是保证精确的全部发起次数。P01–P08 两变体完成，8 个功能配对相等；18 observations 中有 17 个已落盘检查组、270 条检查均为真。**计时 API 0、timing pairs 0、无吞吐增益结论**。N01 的 candidate observation 已存，末端相应检查行尚未落盘；既有有限检查不能把这次整体失败改写为成功。

根只读收集核同 27 输入、65 原始文件、64 个 POST pin、284 blob 引用。完整 ZIP **99 members / 2,921,016 B / SHA256 ee723e83b5293955663edab4828ce67ee790d101600c578d4812e8afa8bc6395** 已逐成员读回并存 Library；未重跑、加预算、换命名空间或删除前缀。[失败说明](https://chatgpt.com/library?file_id=libfile_fde3_f-5190a6faaac4819188e7a7c1a1f056b2_8da960a3c0b48191a74898256d846263&account_id=personal) · [完整失败原件](https://chatgpt.com/library?file_id=libfile_fde3_f-df13c238d22c8191b6f7660d38808550_8da960a3c0b48191a74898256d846263&account_id=personal)

独立失败审阅指出，重复序列化、完整 blob 读回/核验、每次新增 blob 的目录 metadata 扫描和 fsync 均在观测路径；父级完整 inventory 哈希主要发生在 child 终止后，不能拿它解释先前超时。原件没有阶段 timing，故尚不能认定某一项为主因。后续若研究测量成本，应将 API、捕获、独立 oracle、持久化和父收集分别计量；这份建议没有执行成新实验。[独立只读审阅](https://chatgpt.com/space/page_c8eaa2eae2108191a56c094ef81c98cd)

## 8. PoN 与总体架构

建议保留已验证的局部数据面、确定性格式、持久原请求身份和 Owner 授权边界，重点重构普通装配与协议职责。PoN 至少需要分别定义工作身份、结果验证、模型有用性、数据可用性、排序确认和模型采用。一个分数或摘要不能同时证明这些事实。

模型计算和评估在执行层完成；大权重在数据面分发；共识层排序任务/版本/结算引用；普通消费者在获得完整授权及符合合同的内容后切换 CURRENT。全节点重复训练和同步全量权重会把有效吞吐与最慢验证者、带宽及同步状态增长绑定，不能仅靠调整出块频率解决。

可借鉴 Narwhal/Tusk 的数据传播与排序分离、Mysticeti 的 DAG 排序与低延迟管线思路，以及 Bitcoin-NG 将领导者选举与交易传播分离的设计。它们各自的安全前提、负载和评估条件不同；本项目应先固定故障、同步、成员与资源模型，再验证对应状态机，不能直接继承论文吞吐数字或把 PoW 选举替代成模型得分就宣称协议等价。[Narwhal/Tusk](https://discovery.ucl.ac.uk/id/eprint/10172331/) · [Mysticeti](https://www.ndss-symposium.org/ndss-paper/mysticeti-reaching-the-latency-limits-with-uncertified-dags/) · [Bitcoin-NG](https://www.usenix.org/conference/nsdi16/technical-sessions/presentation/eyal)

下一轮真实验收应锁定同一双仓版本和普通入口，覆盖候选生成、独立评价、原身份发布、确认、内容获取、授权/撤销、CURRENT 切换、下一请求、原日志冷重开及结算。验收结果同时给出 p50/p95/p99、成功率、全路径总字节、验证/求解成本、状态增长、恢复时间和独立副本费用。多进程同机或逻辑 actor 数不能充当独立运营商数。

## 9. 原未知执行、云资源与后量子迁移

仍优先通过 hepta-runtime 使用 Colab/Kaggle。原资源检查记录 Kaggle 三 alias 刷新 401，Colab qiqian 容量记录冲突、sunfo 需明确绑定，tomas 显示 ready；原 d6274ae5-16fd-4f44-bc77-5d26193f0a6a 仍为 unknown、单次 submit、stop=false、receipt=null。ready 不能解除原任务 custody，未换 key 重放或手改 ledger。[原云身份记录](https://chatgpt.com/library?file_id=libfile_fde3_f-d439c36328f481918f2a7d07216dcef6_8da960a3c0b48191a74898256d846263&account_id=personal)

最新上游 R15 另有 Colab 成功：18 个 F64/F32 字段、8 个负控、7 个门通过，记录已 collected/released；这是固定常负漂移/指数奖励模型，不能解决原 d627 未知身份，也不能宣称网络训练优势或 foundation 能力。本轮新的有理数运算和小型机械回归不需 GPU，分别在 functions V8 与本地 Python 完成，未虚报使用 Colab/Kaggle。

506 上游另保存 controlled-belief Colab 请求 `ca3e874f-25d0-49a4-8e5a-80e85711cd37`：原 receipt 记录 compute_succeeded=true、provider terminal succeeded、state=COLLECTED、resource_released=true。它是独立请求和有限二元 CTMC 资格，不是根代理新增运行，不能解除原 d627 的未知 custody。[原 Colab 回执](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5062087888e095631bcf48bd84d299dbfef5f3e9/research/hcsn_fbsde_review_20261231/colab_validation/RECEIPT.json)

当前基础设施按实际时间顺序登记：先前 shim/dispatcher 只读超时、exec-server 502/offline 原记录保留；本地恢复后执行并完整归档 ingest 原失败，随后曾再次离线。本次重新恢复后已取得 NPZ→TCM 的一轮新机械结果。 NPZ 原件及报告保存 Library 后，执行器又经历 reconnecting→offline；后续新数学资格包未派发。H host_list 最新仍为 NOT_FOUND/404、tunnel_client_not_seen，没有取得新的 Colab/Kaggle allocation。这既不是云任务 stop 证据，也不改变原 d627、P2P V95、B05 V72 的未知身份；不可由不可达、目录缺失或另一运行成功推断原任务结束。

P2P V94 原 47 命令实际退出 0，本地 M20 提交及全部 133 原件已保存；仍无正式 push 成功事实。V95 的 AST 58/58 通过，纯函数 V3 原失败保留，V4 原 launch_unknown 未解决；目录缺失不是“未执行”的证明。B05 V72 原首写未知与 E08/旧 RunStart 自动审查拒绝继续保留，没有重放、换键或改道执行。五个生产资格标志保持 false。

后量子工作限于已有标准库的防御性集成、编码、算法协商、密钥轮换和恢复互操作；不开展密码分析、困难性评估或量子攻击研究。固定 32 B key / 64 B signature 类型和局部标准组件使用均不足以认定逐 consumer 已完成迁移。需检查交易、投票、节点身份、版本 manifest、升级授权、传输及恢复消费方的算法标识、尺寸、序列化和兼容行为。[FIPS 204](https://csrc.nist.gov/pubs/fips/204/final) · [FIPS 205](https://csrc.nist.gov/pubs/fips/205/final)

用户已授权持续推进，当前未运行工作按实际工具、固定源码、未完成资格和原自动拒绝分别记录，不再次要求笼统授权。文档/data-only 新发布不消除这些条件。

B25 原研究 lane 保留为开放，不删项后宣布原门通过。当前已闭合的是明确有限的证据导出、记录核对和功能缺陷子项；生产共识、真实多轮收益、跨故障域运营和同双仓普通完整循环仍按原条件继续验收。

## 10. 最新 d6 保存结果增补：与 506 和旧未知分开

根已将固定 d6 的完整路径清单、重点正文 pins、有限状态续接与 Phase4 比较正式发布到 66d1e015，并完整回读。下表保留各原作者资格的分母与限制；这些保存值没有在本轮重新运行。707 路径枚举、37 份正文、有限数学资格和普通生产验收分别计量。

| 上游保存工作 | 根提供的有限结果 | 不能据此推出 |
|---|---|---|
| finite-observation | 6,328 checks、536 rows、53 heads；H=0/1/3/6；0 Owner/native/provider | H3 先正后负虽回 posterior=1/2，remaining=1，不能重置为新的 H3；原 Owner/current witness 仍缺 |
| exact rebase | 2,357 checks、121 cases | 不代表真正冷 OS 重启 |
| finite utility | 15 heads、44 rows、166 Q、60 个新 dense 参考；0 native/Owner | 不是普通任务物理成本或新自然收益 |
| arbitrary prior | 13 heads、70 rows、448 新 dense 加 128 旧复用 | 新/旧参考分列，不将复用样本计新；不能继承七先验固定策略成本 iff 到不同策略 |
| R17 | science driver 实际 exit 0：45 vectors、36 Robin、6 controls、14 rejects | 全 archive 只收 65,536/78,209 B，collector launch_unknown、14 member 校验待闭合；不是完整已归档成功，更不解决原 d627 |
| multimodal20 / TV24 | 前者 20 calls＝10 return+10 reject；后者 24＝10+14 | 有限作者 profile 不是天然收益/原生完整链 |
| ordinary two-moment / TV104 | 各 8 个测试的实际通过记录 | 所选入口局部资格不闭合同双仓完整生产链 |

d6 的 push CI runs 53053072492（postmerge-ci）、53053072501（blocking-ci）均为 completed/cancelled；a968 的两项 CI 亦已读回 cancelled。取消不是通过，也不替换 506 或历史 overlay 的原记录。上表不得相加为“原生端到端”或独立样本总数；B08、B09、B29 及其他原 31 条闭合条件保持。d6 的 8 文件正式发布与 3398 的 9 文件发布是两个已完成、分别核验的文档增量。

### 10.1 Phase4：历史 overlay 资格，不能转记当前 d6

固定 d6 的 [PHASE4_STAGE1_VALIDATION_CHECKPOINT.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d6c847e9944d7302d9ac47209a0a94bbf05a760e/research/cell_system_review_20261231/PHASE4_STAGE1_VALIDATION_CHECKPOINT.json) 已在本次修订中完整读到。其实际身份是 `5a39f8609ba5156515c840f826b86f1e5830f970` 基线加明确列出的 **15 份源码 overlay**，平台为 macOS aarch64，Rust 1.96.0；不是仅固定基线树，更不是当前 d6 的完整测试。

原三 package 范围记录 **722 passed、1 failed、另 1 skipped**，723 executed 中包括一个 flaky 后通过的用例。原 failure 为缺少 source-built codex CLI；原整轮失败保持。后续同来源二进制的 focused setup recovery 只另记 1 pass/167 filtered，并保留 macOS TMPDIR 的 SUN_LEN 两次失败。另一个显式 ignored growth 测试是 1 pass/140 filtered。三份记录不能拼成一次 723/723 绿色套件。Linux-only WorkerHost recovery 在 macOS 被祖先 cfg 排除，仍未取得该 Linux 运行资格。

根针对当前 d6 又逐一核对：15 source pins 中 **9 个同路径正文不同、6 个当前完整 src 目录中缺失**；4 个 build pins 中 **3 个相同、Cargo.lock 不同**。缺失项分别是 worker 的 `cell_sequence_committed_source_tests.rs`，neuron 的 `cell_journal_committed.rs`、`cell_journal_committed_source_tests.rs`、`cell_population_committed.rs`，ledger 的 `production_current_read.rs`、`production_current_read_tests.rs`。根的三份完整目录记录数为 70/143/45；本代理没有重复该目录枚举，当前身份比较结论明确引用根的实际只读观察。

growth 原记录在 64→4096 records 时 reopen 为 4.80925→602.443833 ms，append p50 约 7.8 ms，来源是历史 overlay 的本地签名软件 fixture。它不是链 TPS、普通多用户吞吐、当前 d6 回归或独立生产资格。记录的 test duration 与包含增量编译的命令 duration 分列，RSS/CPU ticks 为 null，不能填补成已测值。

### 10.2 普通 Owner 双时间域准备：已有最小源码，真实输入与采用仍缺

新的 [Owner SOURCE_ONLY 报告](https://chatgpt.com/space/page_afd9a1393e2c8191b03265182f52b2dc)、[完整候选](https://chatgpt.com/space/page_a752f0cc96a08191bedd874313f3459c) 与 [固定上下文](https://chatgpt.com/space/page_0490925138948191ba9ea88fbbabd84e) 已保存。报告全文已在本版读到；根另核 48 个 envelope 身份，读完整 patch 与新增 5 源。候选是固定 506 上 **10 源文件、5 新增/5 加法改动、+547/−0 行**，含 **5 个未编译测试定义**；204 项是来源/补丁机械检查，不是 Rust 测试。当前 0 compile/fmt/Rust tests/Owner 启动/Provider/Git。

新增链为受信宿主显式 `with_selection_preparation` → 原 compose/handle/mailbox/Owner → `PrepareSelection` → 同一 writer 的 acknowledged dataset prefix → 原双时间单位 prepare。prefix 以原 Freeze receipt 的 frontier/head 在当前已验证 core 中定位，要求独立 witness 确认、原 Freeze 签名仍有效、producer 同一，并重新检查当前 active sources；4096 是整个前缀的上限。后续尾部 append 不会混入原 dataset，correction/revocation/unlearning 也不会被旧 snapshot 遮蔽。

真实 µs authority/纵向 G/E/O 原证据及 CURRENT/floor 适配仍未实现，默认配置 None 拒绝。原 terminal Observer 不能充当纵向 future-window 生产者；原 ms 签名不能乘 1000 后冒充 µs 签名。authority 的准备前后读只检查被观察的变化，与 learning writer 没有共同原子锁，不授予持续租约。返回原 `PreparedSelfEvolutionSelectionV1` 且 DENY_ALL 不变；不完成 Selector admission、active predecessor CAS、FinalUse、采用、模型消费或下一请求收益。

因此，原“普通 Owner 没有该新增 prepare caller”应区分为：**506/d6 当前已发布生产树仍无此新 caller；独立候选已经给出条件式接线源码，但没有真实成功输入或执行资格。** 用户持续推进授权保持；缺真实 µs authority 是实现/来源义务，不是再次要求用户授权。原生产 blocker 与旧 E08/未知执行边界均不改变。

### 10.3 双时间域候选的独立消费边界复核

后续独审保全 54 份原件/924,492 B，并对 41 条消费路径作静态定位；根核同全部封装。4096 是原 acknowledged dataset prefix 的绝对结束位置上限，不是随意滑动的窗口长度。prepare 保留 DENY_ALL，原 Selection admission 本身没有 LedgerWriter 与完整 Dataset receipt；未来实际采用方仍须重核原完整 receipt、current active sources、µs authority、原 baseline 与 CAS。旧 snapshot 或准备前后读取不自动提供持续租约。**这仍是源码与接口复核，0 Rust 编译/测试、0 普通 Owner 成功输入。** [完整独立审阅](https://chatgpt.com/space/page_c5c9896d80148191a083cdf1bfd7d1bd)

## 11. a968 新增研究与生产接线的准确位置

### 11.1 Stage11 与三种 stopping loader

a968 保存的 Stage11 R0 审阅覆盖一个独立 23 文件传输候选，固定基线 b648eab6a6f50d3cd557733480c1595c17cb6bdb。23 个候选 blob 身份相同，19 Rust/Bazel、4 文档；8 个新测试定义中 2 portable、6 受 Linux cfg 约束。当前为 0 编译、0 fmt、0 测试、0 live Owner。局部有序投影须绑定原 global head、原 indices 与 split lineage；不能将它称为任意 predictor、普通默认 registry 或已经运行的完整模型。[Stage11 固定审阅](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a9685740129f2033fb1d9d8764977e6da1605fc0/research/cell_system_review_20261231/STAGE11_R0_INDEPENDENT_REVIEW_ZH.md)

当前至少有三个不同研究载荷合同：64-bit binary arbitrary-prior loader 重新构造/求解后完整比对；32-bit arbitrary-prior loader 重建轨道并验证已存 Bellman 行；finite-utility 是独立扩展。后两者不重新 policy solve，但 admission 仍有 JSON、精确算术和完整行核验成本。它们的 schema、wire、容量、state/source/runtime 身份不同，不能静默互换或继承旧资格。统一发现与选择应显式登记原合同，保留冻结 bytes；没有必要为命名统一而再建一套 compiler。[接口与成本核对](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a9685740129f2033fb1d9d8764977e6da1605fc0/research/cell_system_review_20261231/HCSN_STOPPING_PROFILE_RECONCILIATION_ZH.md)

有限观察旧 ZIP 的上游新回读记录确认 1,049,963 B、1,146 members 与其原 Git blob 相等。这补的是原归档身份，不是本轮新增模型执行或原生资格。[上游 ZIP 回读](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a9685740129f2033fb1d9d8764977e6da1605fc0/research/hcsn_binary_stopping_field_20261231/finite_observation_qualification/PUBLISHED_ZIP_READBACK.json)

### 11.2 已有真实四模态 Owner，新评分仍需正确接入

新独审保存 4 份完整交付/83,670 B；来源清单 83 条中 60 条为全文语义阅读记录、对应 52 个不同 SHA256，2 条容器解析、1 条指定字段、20 条仅身份核对。两个容器的 31＋32 个成员身份均核同，不把身份检查计为科学案例。根完整读回四件并核 pin；原三份大型历史 QUALIFICATION 的数值仍明确归属于上游记录，未伪称本轮重验。[完整独审](https://chatgpt.com/space/page_aeb8f6882740819190daa6a6443edc45)

原 JointForward→JointOwner.admit_batch→execute_admitted→complete_batch 已有同一 SQLite owner。桥在准入前取得原 adapter quote 并核输入；事务内核成员 frontier、状态、action、唯一性和余额，按 ticket.cost 统一预留；执行后核 observed_cost==quote，再统一提交 snapshots/outbox。原事务不是重新调用 adapter.quote 的边界。失败不退款；提交未知不自动重做；恢复增加 epoch 且不充值。这里支持恢复后的旧句柄 fencing，**不证明能撤销正在执行的模型**，因为 restore 本身拒绝 pending。

新增 capture/require_current 只做前后状态和 quote 一致性观察，没有锁住观察—估值—执行全程；真正 consumer 仍须把估值时的 epoch/revision/state、目录与 quote 绑定到原准入对象，并由原 admission 再核其支持的当前字段和余额；若要求事务内重新取得真实 quote，须另有实现及验证。P256 max-lower 的局部 gap 界依赖每个区间确实包含同状态、同目标、同 continuation 家族真值；合法 digest 不能证明 utility/law 已校准。DENY_ALL、物理费用未知和 storage_admission_proven=false 均保持。

新 MP1 Q32 独立 blob 接受 caller-supplied bounds，没有调用 NDU evaluator；声明路径在固定 a968 返回 404，按不可变 blob 可读，不能称已落入该主树普通调用链。state_id 未被 decide 读取，source/contract digest 与真实 evaluator 输入、输出及 Owner receipt 的对应关系仍缺。原 MP1 硬钉 351232 MAC、两次 refine、四输出 Emit，与自然四模态 H36 WAIT、四轴计量和 initialize/readout/advance/stop 不是同一生命周期。

原持久计划的策略家族是服务前缀后进入不可逆 WAIT 尾段；原 audit_control 按旧 plan 核历史。单改 choice 会破坏历史合同，需版本化选择/审计。新 Decision 单件最多 512 KiB，旧 controller snapshot 4 MiB；36 槽历史不能由单件上限推断可保存。该真实存储与求值费用直接约束 B09/B10/B12/B28/B29。

### 11.3 固定 DAG 与 affine-clock 的数学边界

joint_bounded_dag_v1 求值的是固定完整 P0 的 Chance/ScoreLeaf 图，没有策略 max/argmax 或真实 law producer。固定 law/fee、有界参数及同 paid face 等前提下，值单调包络和 signed gradient 的非负组合作为条件数学成立；一个 Work 对象贯穿叶与 backup，异常及 provisional 保留。新 8 测试定义未执行，旧叶/算术资格不继承；逻辑 work 上界不等于 CPU、墙钟或物理费用。[DAG 方法](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a9685740129f2033fb1d9d8764977e6da1605fc0/research/ndu_portfolio_continuation_20261229/joint_bounded_dag_v1/source_v1/METHOD_AND_API_V1_ZH.md)

affine-clock 结果要求有限完全可观察 CTMC、生成元/费用对 action 仿射、紧多面体控制域以及明确的有界/折扣参数条件。相应局部 Hamiltonian 的凸/仿射结构保证至少存在一个最优顶点动作，不意味着所有最优策略都 one-hot；一般多面体顶点本来可能多模态。整个 slot 固定 action 的转移 exp(dQ) 不仿射，不能继承该结论；joint payoff 的协方差风险也不是同一模型。本项没有模型/原生新执行。[完整条件及反例](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a9685740129f2033fb1d9d8764977e6da1605fc0/research/ndu_portfolio_continuation_20261229/affine_clock_vertex_v1/AFFINE_CLOCK_VERTEX_COROLLARY_V1_ZH.md)

## 12. 两个新的可审数学结果与原 Owner 契约

### 12.1 预测校准转化为当前分类收益的条件

已有源码分别输出下一观察概率和当前隐状态概率。根重新读取五份固定源码/31,907 B，核同原 9e729709548e47714dac2fb6bd0cd24b0893f2f8 来源；当前状态分类与下一观察 NLL 不能直接互换。若 \(\eta=P(Z=1\mid\mathcal F)\)、\(\hat\eta\) 使用同一可用信息、分类阈值为 1/2，则完整推导给出自然对数下的二元 0–1 风险界：

\[
R(\hat g)-R(g^*)\le
\min\{1,\,2E|\eta-\hat\eta|\}
\le \min\{1,\sqrt{2E\,D_{\rm KL}(\mathrm{Ber}(\eta)\Vert\mathrm{Ber}(\hat\eta))}\}.
\]

这里的 log-loss 差必须相对于同一真实 posterior 的 Bayes log loss。由下一观察 NLL 推入这个界还需逐信息状态成立的两条共同关系，使用同一已知非零通道系数 \(\gamma\)，才可除以 \(|\gamma|\)；总体平均或异质 mixture 不自动满足该条件。若直接从 forecast 分类而 \(\gamma<0\)，阈值方向必须反转。

新精确反例在相同混合权重 (1/10,9/10)、通道系数 (4/5,2/25) 下，两组当前均值 (4/5,−1/5) 与 (53/100,1/10) 给出相同下一观察概率 328/625，forecast KL=0；当前 posterior 却从 9/20 变为 1143/2000，分类额外风险为 1/10。零 KL 指未揭示当前分量的混合 forecast；全正性指当前 (M,Z) 的四格联合分布。它**没有声称为原初始状态可达轨迹、Q16/F32 实测或新 holdout**。

独立代理已完整读回证明和五份原源码，重新核全部身份并复核上述界与精确反例，未发现必修公式错误，0 模型/panel/训练执行。下一质量协议应同时保留两种 proper score 与逐步共同状态/目标/时钟记录，以完整轨迹或镜像对作独立单元。原 Markov/high-hazard 等失败保留；dense64/renewal 已经尝试过，不能把“加大 bank”描述为尚未试过的修复。[完整证明](https://chatgpt.com/library?file_id=libfile_fde3_f-315730cc124081919f2d59addd6defe5_8da960a3c0b48191a74898256d846263&account_id=personal) · [五份原源码与证明](https://chatgpt.com/library?file_id=libfile_fde3_f-a8c5aba9ae6481918ff6c0f8aabebef2_8da960a3c0b48191a74898256d846263&account_id=personal)

### 12.2 有效符号、真实尝试和费用必须分别继承

a968 的预算/时钟审阅确认已有 Rust AuthBusAuthorityHost，而非一个缺失的 Python budget owner。原 reserve、dispatch fence、Indeterminate 占额、认证 settle、重启与独立 checkpoint 已存在；Bao 也有真实组合。缺口是有限头到**原 attempt—有效符号—原 cursor** 的唯一持久接受关系。Completed 结算可以对应收费失败，不等于获得有效符号；queue=None 也不能补零。[现有原 Owner 合同](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a9685740129f2033fb1d9d8764977e6da1605fc0/research/cell_system_review_20261231/FINITE_OBSERVATION_OWNER_BUDGET_CLOCK_REVIEW_ZH.md)

新的独立纯函数稿以精确后验 q、剩余有效符号 s、**原任务真实有限尝试政策**的剩余 a 为状态；无该政策即不能把通用 AuthBus unit 随意解释为 a。对完整终态字母表、条件 IID 的固定二元隐藏状态、确定非负模型成本 c_y，有

\[
q_y=\frac{q\lambda_0(y)}{q\lambda_0(y)+(1-q)\lambda_1(y)},\qquad
V(q,s,a)=\max\left\{q,1-q,\sum_y m_y[V(q_y,s-I_y,a-1)-c_y]\right\},
\]

其中只对 \(m_y>0\) 的分支求和；只有 s>0 且 a>0 可观察，否则只能停止；\(I_y=1\) 仅指有已验证有效符号。所有分支 a 严格递减，避免将“成功次数有限”误当“失败重试次数有限”。对非退化 q，失败后 q 不变当且仅当该事件的两个条件似然相等。中间 timeout、未知执行或可晚到删失不属于此完整终态模型。

在原声明域内归纳得到 \(V=\Pi-K\)、\(0\le T\le a\)、\(0\le U\le\min(s,T)\)。原累计 S/A/N/模型成本、AuthBus 余额/保留/period、绝对 D 与时钟域都必须在 rebase 保留；沉没成本不改变无额外绑定约束的未来最优动作，但全程收益仍为 V−已发生成本。重复 rebase 的恒等性质和冷恢复结论都依赖恢复同一完整原状态，不能由公开 dataclass 的格式有效性推出。

交付为 **9 件/108,924 B**，含完整证明、15,262 B 原纯函数、最初 attempt-only 草稿及差分、原接口/10项义务映射。16 件完整原来源/253,375 B 另保留；其中 11 必要 Rust pin 与 a968 索引同，未声称全部 33 路径都逐函数重审。根读完新源码及全部说明，核同 25 个 envelope。当前仍 **SOURCE_ONLY：0 候选导入、0 科学用例、0 Owner/native**；10 项是尚未执行的真实义务，不是 10 项测试通过。独立资格源码另已准备 12 个作者小域场景、穷举 2,204 棵语法策略树/16,360 个叶、104 次直接候选入口与 220 个具名检查；这些全是未执行的固定计划，参考求值用完整路径联合权重，不复用候选 Bellman 递推。执行器再次离线，新包没有派发。[完整条件与契约](https://chatgpt.com/space/page_9103674344a88191bd45cc482ac737a7) · [固定原来源](https://chatgpt.com/space/page_38994d2761788191ae96fa52a1e9ae4d) · [完整 Library 原件](https://chatgpt.com/library?file_id=libfile_fde3_f-fadc636e6134819188065a0050cf1416_8da960a3c0b48191a74898256d846263&account_id=personal)

### 12.3 0e2 增量：真实状态比方案名称更重要

**有限观察原生桥。** 新四个 Python 模块已有完整 head identity、row(k,h)、Q16 与 h≤3 的有限数据适配；H3 返回树为 15 个路径节点、对应 10 个不同 head 行，归一化含总质量 M，h=0 的观察槽为 None。独审完整读了指定 13 件，未发现这四件新源的必修错误。上游 R0 Host 9/9、R1 Host 10/10 分别有观察记录；R1 原始日志随环境重置缺失，仅保留原工具摘要，未重建或重跑。新真实 native/HIA/Core VM/provider 均为 0；夹具中的 mocked UNKNOWN 不是实际作业未知。新 native 计划尚无 materialized_request_protocol，6 次 constructor admission 加最多 1 次 owned 调用是未来上限，不能把“一次 owned”写成总共一次。constructor 之后的 workload 拒绝也不能抹掉已发生的 admission。该桥仍明确没有认证执行来源、当前 Owner、真实观察、物理 deadline 或生产采用。[源与返回核对](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0e2f721417fa36c4d312da55ccd79fbf43cc45a3/tools/hcsn/finite_observation_native_bridge_20261231/bridge.py) · [Host 与保管状态](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0e2f721417fa36c4d312da55ccd79fbf43cc45a3/research/cell_system_review_20261231/finite_observation_native_bridge/OBSERVED_HOST_VALIDATION_R1.json) · [未执行计划](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0e2f721417fa36c4d312da55ccd79fbf43cc45a3/research/cell_system_review_20261231/finite_observation_native_bridge/NATIVE_PRE_EXECUTION_PLAN_R1.json)

**旧 PRED 诊断。** 冻结协议 119ec91fd7e8a3a50dc43cece1c38540b344933fc785f61ef9ca04eb5d7ffad5 的唯一原调用曾显示 running；同身份后续读取遇断连，恢复时 original session 为 unknown_process_id，原 output/wrapper/prepared 目录缺失。实际 exit、科学调用数、完成行数均为 null；缺目录不能推出未执行、失败或成功。旧 STATUS/PROTOCOL 中的“0 执行”是派发前历史，当前应以 EXECUTION_OBSERVATION_R1/RECOVERY_STATUS_R1 的未知状态为准。根没有重放该调用，也没有重建其所缺输出。512 条/256 镜像对、32,768 原观察步和 180 秒 CPU/240 秒 main 均属原成功目标或上限，不是本次完成值。[原执行观察](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0e2f721417fa36c4d312da55ccd79fbf43cc45a3/research/cell_system_review_20261231/pred_old_panel_diagnostic/EXECUTION_OBSERVATION_R1.json) · [只读恢复](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0e2f721417fa36c4d312da55ccd79fbf43cc45a3/research/cell_system_review_20261231/pred_old_panel_diagnostic/RECOVERY_STATUS_R1.json)

**保存终端的条件风险。** 新 consumer 只读取原保存字节；当前 imports/executions 为 0。它要求原外层 exit 0、stdout/stderr、完整 23 成员 ZIP、512 行及七个数组相符；未解决的 input pins 为 null，当前无法进入数据消费。根完整读了 26,281 B consumer、旧三件诊断源和对应理论/状态。冻结参考律下，实际分类动作 d 的 0–1 超额风险为 |2q−1|·1[d≠d*]，单坐标 Brier 超额为 (p−q)²，log-loss 超额为 Bernoulli KL。d 必须保留原 plus−minus>0；浮点规范化使它不能被未经核对地替换为 saved plus>1/2。KL 端点无限值保留；400/440 位两式一致性是数值核对，不是严格误差包围。名义参考律不自动等于有限精度生成器或真实任务律；旧镜像对不计新 holdout。原反例及 §12.1 风险界的阈值/信息条件保持。[风险推导](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0e2f721417fa36c4d312da55ccd79fbf43cc45a3/research/cell_system_review_20261231/pred_terminal_conditional_risk/THEORY_ZH.md) · [实际 consumer](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0e2f721417fa36c4d312da55ccd79fbf43cc45a3/tools/hcsn/pred_terminal_conditional_risk_20261231/consume.py)

**共享 retrieval writer。** 最新三件交付仍是设计：计划让检索 sink 借用既有 Arc<IntuitionPolicyLearningSink>，保留 standalone/process 双侧互斥，再增加只从原 bootstrap 派生的显式 opt-in；不另开 LedgerWriter。根额外读回 5 个固定生产文件/78,559 B，完整读 sink、bootstrap、native CLI，并核 config 两侧准入和 context append 路径。这五个 blob 与设计所引原基点一致。当前 colocated CLI 的 context_query 仍为 None；retrieval sink 把原错误转 String，core 再变为 RetrievalLearningUnavailable，成功 AppendReceipt 也未交给 context caller。因而同 writer 组合即使完成，也还不能关闭 receipt/unknown 恢复、assignment→run/Decision 显式关联、独立评价及延迟 correction 生产者。这些应在原 owner/原历史查询上完成，不能删除互斥后重开文件或重新派发模型来补事实。[共享设计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0e2f721417fa36c4d312da55ccd79fbf43cc45a3/research/cell_system_review_20261231/shared_retrieval_writer/SHARED_RETRIEVAL_WRITER_DESIGN_R0_ZH.md) · [原 sink](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0e2f721417fa36c4d312da55ccd79fbf43cc45a3/codex-rs/hepta-agentd/src/cognitive_retrieval_learning.rs) · [当前 CLI](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0e2f721417fa36c4d312da55ccd79fbf43cc45a3/codex-rs/hepta-infer-worker-host/src/native_cli_shared_learning.rs)

## 13. 当前推进顺序与验收口径

优先把已有真实能力连成同一普通请求：原有效观察接受关系与预算/时钟恢复；普通 Owner 的真实 µs provenance、Selector 准入与当前状态复核；NPZ→原 Rust session→持久 active-use→普通 loader；NDU 的真实 producer/utility/law 与版本化历史存储；同双仓确认、采用、下一请求、冷重开及结算。每段先固定同一源码、原身份、预期效果和恢复规则，再执行对应的完整测试。局部 Python 通过、条件 Bellman 正确或旧历史 CI 不替代该链。

性能实验分别度量 admission/加载、求值、通信、共识/最终性等待、持久化、恢复、失败和保留修复；记录各阶段 CPU、墙钟、峰值内存、总字节、p50/p95/p99 与成功率。质量实验保留原退化家族，并通过事先固定的新协议评价真实下一请求收益，不能删失败后换门或把复用样本计成新证据。

本版已闭合的是明确有限的原件保全、来源核对、数学条件和 NPZ机械接口子项。原生产共识、自然跨来源收益、独立运营商长期可用性、普通双仓完整循环与标准后量子逐消费者迁移仍开放。B25 原研究边界保持，不执行受限密码分析或困难性研究，也不删除原项后宣称全部闭合。

## V28 固定历史观察（完整原文；当前状态以上节为准）

# Trillionnium-Chain / Hepta：当前审计更新 V28

**2026-12-29，America/New_York。** 本节按固定源码、实际运行和远端发布分别更新，后文保留 V27 原文。31 项原能力与闭合条件不变。当前完成了参数区间实现的有限验证、Owner 运行来源对齐和活动 Cell 的固定软件生命周期资格；去中心化持续演化、普通业务全循环和独立运营资格继续开放。

## 1. 这次推进实际解决了什么

| 工作 | 已取得的结果 | 完整目标仍需什么 |
|---|---|---|
| Owner 活动 Cell | V35 对齐唯一不同的 model.py；新增活动 Cell 资格三阶段实际 0，18 软件场景、7 次 Stem 和 3 次真实求解完成，1883 项独立谓词通过。 | 普通产品请求与自然任务保持、真实授权/结算、崩溃恢复和独立运营。 |
| 参数盒过滤 | 32 B MIB1 唯一实际运行退出 0；16 条作者构造轨迹、116 次更新、228 精确后验、456 风险比较、52 拒绝控制全部通过；根另核保存值 1894 项。 | 有来源的真实参数覆盖、同一信息集的业务使用、自然任务保持及普通接口接线。 |
| 有标签有限算术 | 唯一原运行 56 调用（28 正常、28 预期拒绝），125 次精确参考求值、883 项断言通过；根另核 432 项保存身份和输出。 | 真实标签、采样与条件信息合同，参数重绑定及普通模型使用。 |
| 无标签方向 | 条件明确的不可辨识性证明与精确参考源码已审阅、发布；p 与 1−p 的观测同律和互补后验已给出完整推导。 | 外部真实标签或已证语义锚；该证明本身不提供任务质量或链共识资格。 |
| P2P 对象闭包 | V90 完整失败确认只有索引 inode/mtime/ctime 改变，98 个文件正文全部相同；V91 只读盘点实际 0，547 所需对象中 346 已有、201 blob 缺失，全部 50 命令退出 0。 | 定向恢复所需对象、原完整候选树门禁；五项发布资格仍 false。 |
| 研究发布 | V35–V39 共 20 提交；新增 217 件、修改 1 件。最新研究 HEAD 为 2c6a88e0f9d98cd5a6fb2404b6d735f87fe5e48d。 | 研究分支发布与生产 main 采用分别验收；未合并 main。 |

## 2. Owner 来源对齐与普通下一请求

原研究分支 model.py 为 15362 B，已验证运行 profile 为 15886 B。V35 将唯一差异对齐到完整审阅的上游版本；其余 16 个运行依赖相同，独立检查涵盖全部 33 份绑定源码。新增逻辑在 F32 存储后检查有限值和实际更新范数，因此求解器报告的 F64 范数不再独自决定能否存储。

NumPy 2.3.5、x86_64、小端 profile 的 runtime 标识从 `2ac2d077c6faab3a94c1a9724e9db7ed2f0501d6200e196984524bbb378b5ed0` 变为 `a807389eda3ff4dbb142556dc4803024affc466e92242596dac998093e3e76fb`。旧 HIA NPZ 原样保留，并继续由原加载规则拒绝；没有暗中迁移元数据或覆盖旧数据库。前一轮原生事件资格没有调用 Stem.edit。新增活动 Cell 资格另行执行了 3 次真实求解，正例实际存入 F32，两个负例均在原 F64 求解器正常返回后命中存储检查。

后续候选新增显式活动 Cell 租约：在同一数据库事务中以预期 epoch/model 创建租约，完整绑定模型、运行来源、父会话及初始状态。活动头后续变化不重定向旧租约；新进程从保存的租约恢复。一次冻结运行的 edit/adopt/lease、cold consumption、independent verify 三阶段实际均为 0/full，分别用时 2.783362999、1.891872252、0.536825425 秒。每阶段全部 68 项输入守卫通过，owned 进程最终为空。第一阶段 12 个软件场景、53 项谓词，第二阶段 6 个场景、27 项谓词；独立标准库核验器完成 1883 项检查，根又对保存终态、全输出和来源作 156 项复核，没有再次调用模型或求解器。

真实非空编辑只把 readout[8,70] 从 F32 正零改为 1/16；20 个其他数组、core、runtime 和完整状态保持。原 Owner.adopt 进入 4 次，评价器回调 2 次；显式成功采用一次后，新 model1 为 `ad480fa7f4a8cf2d7e999ef2b803da65a866f31ec5b1a16217bc5eee91c87fd1`。新租约经正常关闭及独立子进程冷重开，在下一事件使用 model1/epoch1；旧租约使用 model0/epoch0。回滚活动头后，新租约同一请求返回原回执，新增 forward 为 0；撤销新模型和终结旧会话后对应请求均拒绝。

这次总共 7 次 Stem 正常返回、3 次真实求解正常返回。3 份回执共 59524 B，租约 1352 B；数据库从 200704 B 增至 397312 B，再至 442368 B。实际只改变 4 B 参数仍保存 156744 B 的完整 NPZ，说明当前快照路径尚未取得增量存储效率。两个软件评价 probe 的目标由作者预先定义，只验证接线与拒绝语义；它们不提供自然 heldout 收益。continued 同 core/contract 模式取得局部资格，initial 模式、跨 core、新进程崩溃、并发 CAS、HIA、普通产品流程和去中心化部署仍各自开放。

## 3. 参数区间：有限实现已经运行，校准条件仍须成立

参数盒实验覆盖 9 种区间乘法符号分支。116 次决策中，38 次为正、41 次为负（含平局）、37 次保留基线；456 个同信息集风险比较中，112 个严格下降、344 个相同。作者构造的真参数包括非网格有理数，但不作为自然参数样本。平均后验区间宽度为 `31789423393/124554051584`，约 0.255226；14 次零宽，0 次完整宽度。固定参数版本的 22062 次原转移与其 h=0 长反向退化结果保持，各自计账。

唯一新 child 在写出结果后记录 0.053379750 秒，controller 记录 0.307462039 秒，owned 子进程最终为空。20 个旧 MIQ1 保存行比较、6 个 ratio 控制及 52 个拒绝控制均按冻结计划验收。根的 1894 项复核只读取保存值与格式，没有重复调用候选、参考递推或模型；这些局部时长不换算链 TPS。

无标签方向证明说明，在指定对称生成模型和 uniform 初态下，整体翻转隐藏路径会保留 Y 的分布，并把后验 q 变为 1−q。对同一条件信息和同一随机化核，两侧条件风险差互为相反数。要求两侧都不增加风险时，非平局历史上的严格改进无法仅由这些无标签信息保证。只给期望风险条件时可以存在历史之间的抵消，证明没有把它混同为逐历史条件。

外部标签校准的候选采用固定 uniform-mixture 似然比，分别为正确性和相邻一步翻转构造闭置信序列；两路用预先分配的 alpha 作并集界，不要求两路独立。它要求真实标签、结果揭示前的可预见选择和固定生成参数。标签若来自当前预测历史，还会改变条件信息集；与原仅条件于 Y 的过滤器连接，需要独立校准轨迹或另行证明带标签后验。真实标签、采样记录和计数来源仍全部未知。冻结源码中的 SOURCE_ONLY 历史字段保持原样；此后对作者构造计数的唯一有限算术运行已实际退出 0，原运行与统计前提分别记账。

独立审阅进一步得到有限域的静态边界：当 n≤4096、alpha<1 时，连续置信区间至少包含 `[s/(n+1),(s+1)/(n+1)]`。该段宽度至少 1/4097，大于 Q16 网格间隔，所以“完全没有接受网格点”在本候选范围内不可达；实际资格遵守这个有限域，没有制造越界案例。p 的外向区间触及 0 或 1 时保留完整覆盖并回退，不能裁剪端点来满足 MIB1 格式。

校准实际运行包含18个单参数 hull、5个联合包装、5个闭区间交集及28个预期拒绝。25个非零 hull 各做5个带位置标签的参考求值，合计125次；这不是125个不同坐标或真实样本。独立参考使用阶乘/Fraction与单调性，不调用候选二分搜索。H01 的精确根为1/4，H03为1/8与7/8；n=4096原上限通过，n=4097按原规则拒绝。5个联合包装中4个因p触端点而回退，另1个仅通过MIB1格式域检查，0状态构造。

子进程和监督器的写后观察分别为1.269624713997473和1.486404773000686秒，真实工具终态0、owned进程为空。15份输入、12份完整实际输出249145 B均保持，独立参考JSONL195729 B完整留存。代理484项运行后复核与根432项只读复核分别记录，0数值重跑。根首版对账曾用错拒绝字段名，后又遇共享卷ENOSPC使对账文件为空；修正只涉及检查器字段与保存位置，原科学输入、运行结果和资源上限未改。

固定参数过滤、参数盒过滤、校准算术是三个独立结果。当前没有真实标签覆盖证据，也没有把校准包装的声明计数认证为外部标签。显式参数重绑定入口仍为后续源码工作；普通节点原生worker的模型和授权/结算合同尚未与Python Active Cell接通。

## 4. P2P 缺失对象与原门禁

V89 原 staged gate 的缺失历史对象失败保持。V90 原只读请求实际退出 99，完整终态 462 B；98 个 Git 文件全部正文和名单相同，97 个物理身份相同，唯一差异为 `.git/index` 的 inode、mtime 和 ctime。它在任何原生 Git 查询前停止，0 fetch/import/门禁/M20/commit/push。索引仍为 7237936 B、SHA256 `957fb9798a58a6cbabdfe214fc4b5e8f6a01293fe291a01c6bc3adb5aa8f67ff`。

原 V89 第 23 个命令为成功的 write-tree，但没有足够证据证明索引替换由谁造成，报告不作因果归属。V91 仅绑定 V90 原快照与另一次独立完整 file_info 共同确认的具体索引身份，保留全部 98 个内容、另外 97 个身份、6212 份源码、原配置和完整索引语义检查；原 IMPORT_REPORT 未改写。

V91 唯一只读盘点实际退出 0，完整终态 470 B；报告写前用时 5.569452519994229 秒，50 个原生命令全部退出 0，owned 进程最终为空。冻结的 547 个所需对象由 15 commit、135 tree、397 blob 构成；实际已有 346 个，正文合计 45374338 B；缺失的 201 个全部为 blob，OID 集与冻结投影清单逐项相同。随后13份固定GitHub树元数据确认208路径/201唯一blob，报告唯一raw合计10411529 B，最大810337 B；根另取固定A2 commit确认tree，并核239项元数据与路径绑定。这是远端元数据报告值；尚未取得201正文或原生验证pack，不能当成已导入结果。根端只读重核原件 28 项全部通过，未重复盘点。

本次 98 个 Git 物理身份、全部内容、42621 条暂存索引语义以及 6212 份源码前后保持。显式 Python 读量为 837780900 B，未将原生 Git 内部读取混算成这个计数。全程 0 fetch/import/项目门/M20/commit/push，五项资格继续 false。此前只有 e7 有原 M20 的实际缺失失败；现在其余 200 个也有原生只读存在性检查，但仍不是对它们执行了 M20。完整日志收集与定向恢复候选分开推进。辅助日志收集的一次start及一次原session读取均超时；后来同session报unknown persistent terminal，精确输出根不存在。这些当前读取不能反证早先请求从未执行，原未知身份继续保留，不重发。文件通道恢复后继续读取原V91完整日志。V92冻结候选只允许201精确对象原生获取、正文核验、独立pack及原仓库dry-run；完整V91原件留存与根源码审阅仍是前置，当前0派发。

B05 的 V72 同一路径另取得一次只读 FileNotFoundError/ENOENT，说明本次观察时 PLAN 文件不存在。原首次写入没有操作身份或完整回执，这个当前缺席事实不能回填过去的写入效果；依原恢复合同继续保留 unknown，0 重发、0 新 key、0 新 PTY。

## 5. 发布、留存与原始失败

最新固定研究分支：[2c6a88e0f9d98cd5a6fb2404b6d735f87fe5e48d](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/2c6a88e0f9d98cd5a6fb2404b6d735f87fe5e48d)。自 V31 后，本轮累计 30 提交、378 新增文件、1 修改文件、0 删除（按各批已核精确compare汇总）。V35 的 9 份正文、V36 的 53 份、V37 的 8 份、V38 的 95 份、V39 的 53 份，以及各自父提交、tree、compare 和最终 ref 均完整核对。

V35 完整包 124975 B/SHA256 `a99b1f642b856bd30567b986a9524d4252fa1a1f63870c300340258d333f4578`；V36 完整包 454840 B/SHA256 `7b6400d16946a75366e8e788457e3cfdcdddb5a0354eda53b4e1f64a0394fe73`；V37 完整包 61793 B/SHA256 `1c180ecd0798344374a30d1bf41713abdaa1916bd2209c2a625ebddb0259ad6d`。V36 准备阶段曾因核心组恰为 500 行而停止，随后只调整提交分组，53 份原字节未改。V38 6提交95件1390752 B，V39 6提交53件591747 B，新增源码与全部实际原件分组保存。V38完整包111成员497550 B/SHA256 ad00acb8af0302fb5d620b101f147e82b9db25bc897be756e819cb839320d61b；V39完整包68成员321943 B/SHA256 34f0187fb9772d6c120894d9479b49386a1de2e0de6dbcfcb01f1e53a8c64098。各批原 just fmt 实际0，V39约0.430791312秒；原配方不选择 tools/hcsn Python，不能作为完整 CI 通过。

本地执行环境又一次重建清空临时目录。上述科学原件和发布包均已在重建前保存；新候选转入独立持久目录，冻结与实际原件分别保全。为保持 Active Cell 原 32 MiB 入场门，已将本任务旧 Stage B 缓存 597 件/53061208 B 完整保存到 Library，逐件核同后只删除本地副本；新源码、输入和远端状态未变。B05 的 B71 严格 Clippy 失败、V72 首次写入效果未知、原学习质量保持失败与其余失败记录全部保留。B25 原研究选择器不执行，后量子工作限于既有标准库的防御实施、编码协商、轮换及恢复互操作；这些项目继续按原条件开放。

原始来源：[Hepta_Owner_Runtime_Source_Alignment_V35_20261229_a053.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-ae882b6debe88191842f95395ff4d792_8da960a3c0b48191a74898256d846263&account_id=personal)；[Markov_Parameter_Box_Publication_V36_20261229_a053.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-71b05180a1748191b7c78e44704d0cb3_8da960a3c0b48191a74898256d846263&account_id=personal)；[Markov_Unlabeled_Identifiability_Publication_V37_20261229_a053.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-4cd90f80abf08191bef584fa890f0d92_8da960a3c0b48191a74898256d846263&account_id=personal)；[P2P V91 原始盘点依据](https://chatgpt.com/library?file_id=libfile_fde3_f-e6dc8ba6bfec81918ecdd6d3e470029f_8da960a3c0b48191a74898256d846263&account_id=personal)；[Active Cell 固定资格源与计划](https://chatgpt.com/library?file_id=libfile_fde3_f-2a6f3856d52881919b48f3ec23b99360_8da960a3c0b48191a74898256d846263&account_id=personal)。

[Active Cell 完整实际原件](https://chatgpt.com/library?file_id=libfile_fde3_f-bacbce79aaf88191bb225820264f26d0_8da960a3c0b48191a74898256d846263&account_id=personal) 共 158 成员、921553 B，SHA256 `7b728a86862ff6a22a80a570dc69cdd32e1ef41b5888019394fb53377b90f7d0`。

新增出版原件：[Hepta_Active_Cell_Publication_V38_20261229_a053.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-db792e3205548191bc8c2649be1db50c_8da960a3c0b48191a74898256d846263&account_id=personal)；[Markov_External_Label_Calibration_Publication_V39_20261229_a053.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-6918e01ec65081919008c7f0544df656_8da960a3c0b48191a74898256d846263&account_id=personal)。根校准432项复核：[ROOT_LABELED_CALIBRATION_ACTUAL_RECONCILIATION_V1.json](https://chatgpt.com/library?file_id=libfile_fde3_f-4f8e10798a408191bf45d6ef454470c2_8da960a3c0b48191a74898256d846263&account_id=personal)。

## V27 固定历史观察（完整原文；当前状态以上节为准）

# Trillionnium-Chain / Hepta：当前审计更新 V27

**2026-12-29，America/New_York。** 本节记录最新完成的实际工作，后文逐字保留 V26 及原历史。31 项能力和原闭合条件保持一致。当前仍是具备多项功能证据的候选基础设施，尚未达到去中心化持续演化网络的整体验收条件。

## 新增实现、实际验证与发布

| 工作 | 已取得的实际结果 | 对完整目标仍缺什么 |
|---|---|---|
| 固定参数 Markov Q30 | 唯一运行22062转移、44124同信息集风险比较、22062 codec及13644适用宽界全部通过，另12 ratio和42预期拒绝。 | 真实生成律/参数校准、生产ABI和普通业务消费。 |
| Owner 原生事件接口 | 三阶段0/full；18软件组、173资格谓词、1837独立核对。四numeric32事件与原Owner输出/状态比特一致；重复0forward、冷重开和计算后SQL回滚通过。 | 新Cell激活后的普通下一请求、完整费用/结算、长期持久性和独立运营。 |
| GitHub发布 | 两批10提交、161新增文件、5455248字节已推送到研究分支638c5937cd32247fe52b93d38bf26148196d62ab；161全文/Git blob及父节点/tree/ref核同。 | 仍为隔离研究发布，0旧文件修改/删除；发布分支model.py与Owner已验证profile的完整来源对齐继续。 |
| 最新主分支审计 | ce74c9f→305348a共70提交，完整555路径548新增7修改；16份完整证据、54保存标量/身份检查通过。 | 该范围只改research/tools，生产codex-rs与.github未变；局部研究成功不等于普通入口采用。 |
| P2P门禁 | V89原staged gate实际失败，24命令前23为0，完整105成员失败原件已保存；0commit尝试/0push。 | 历史投影对象缺失须完整修复；五项发布资格仍false。 |

### 1. Markov：包含正确，区间紧度仍有明确限制

24字节MIQ1实现绑定已知固定p/h、观察游标及Q30后验上下界。22,062次转移中20,814次能确定Bayes动作，1,248次保留基线；“确定”表示动作风险次序，不表示隐藏状态概率为1。平均宽度为 `586541244965/23688892121088`，约0.02476018；128次出现完整[0,1]区间。两条h=0长同号后反向诊断，末真实后验分别为1/4和3/4，但区间接近全域，需要回退。

包含与风险结论依赖正确生成律、有效初始/恢复历史，以及同一信息集的基线。真实参数覆盖尚无校准证据，有限网格不能替代自然任务保持集。完整输出2952693字节及展开输入492507字节均已按原字节分片发布，可精确重组。初版Markdown曾漏掉一处E-10展示指数，原件与修正版V1R1均保留，精确分数和实际结果不变。

另行提出的参数闭区间版本为32字节MIB1，以预测四角、似然补区间与单调Bayes端点保持包含。其源码和证明已独立审阅，但尚未运行新资格。严格跨1/2的p盒从uniform起会持续回退；固定参数logit宽界不能直接用于该版本。

### 2. Owner：首次真实原生事件路径及记录成本

新增NativeEventOwner不覆盖原Owner.step。它在同一SQLite事务中保存原events/session和native_events_v1，将原Stem.step产生的71维特征、28维输出、前后完整状态及租约/来源绑定。四个作者提供的软件事件使用宽64模型，明确区别于旧研究2×28二分类读出。

fixture、qualify、verify三阶段实际耗时4.135428307、5.988093047、4.627157188秒，均有34项输入守卫和完整owned进程回收。原Owner入口6次，新接口19次，Stem.step进入10次、9次返回、1次原域拒绝。独立verifier使用标准库检查数组、数据库、完整记录及规定标量关系，未重复调用模型；非线性hidden递推仍以固定原实现及原Owner对照作为参考。

原HIA NPZ仍被原runtime绑定拒绝。本次新NumPy夹具显式改变backend/runtime/core_id/identity四项元数据，21数组的dtype、shape和字节保持。它没有取得HIA兼容资格。已通过profile的model.py为15886字节，研究发布分支仍为15362字节旧版；接口保持严格来源检查，不能把发布源码自动视为发布分支已运行通过。

四回执共79391字节，8份前后状态原字节共29455字节，在JSON中使用58910个hex字符。新数据库299008字节，原reference为208896字节，增加90112字节。重复请求零次forward仍需冷加载和来源核对。这些是四个软件事件的局部成本，不能换算为TPS、WAN吞吐或掉电持久性。

### 3. 最新研究结果与失败保留

R8频率编辑、R9耦合定常场和R10时钟编辑各有有限实际结果，R9/R10的runtime adoption为false；R11 Q58 HIA消费者仍属源码阶段。正重心R4有15/36检查点未过原门，12案例各至少一失败，五个fine末时点的实际误差下界超过0.01。保存复核通过不能改写科学验收失败。

NDU八项整数测试实际通过，与原收取步骤失败分别记账；残差32案资格在P08原时限失败，其后未尝试。B05维持B71严格Clippy失败、V72首写效果未知。P2P V89缺少e7a4003d1a4075edcd94f3750ff3b6505259581b；工作线依赖盘点得到208路径/201 blob均不在已证明10319逻辑对象目录中，只有e7属于门禁实际读取失败，其余是目录缺席，仍待根审与有界修复。

原B25研究选择器保持不执行/未闭合；后量子工作继续限于标准防御实施、编码协商、轮换与恢复互操作。不会以其他测试补写原密码分析路径通过。

### 4. 实际发布和留存

第一批84件发布至fdbeffd5，完整99成员发布包1210879字节，SHA256 `009405abe6ac45aa65e46457ee94b80d10d0a15d96d9afaf4f1af0f3edbb5d0a`。第二批77件发布至638c5937，完整88成员回执包626458字节，SHA256 `beae249187c9f15cd2f0a9d24bf85085ec67fd2bfe2b08f4f62380690f20989e`。

本地执行器再次重建清空/tmp后，77件源码及Git完整响应从函数存储逐字恢复并保存Library，没有重跑科学资格。原Owner完整128成员科学包、Markov完整实际包及候选发布包均在重连前已保存。丢失的是第二批本地格式化完整JSON，原工具输出仍记录exit0、0.395476253秒和77件未变；不宣称恢复其全文。原配方本就不选择这些Python路径，不代表Python lint或完整CI。当前本地exec已恢复，后续工作按冻结来源续接。

来源：[最新固定发布](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/638c5937cd32247fe52b93d38bf26148196d62ab)、[V33完整发布](https://chatgpt.com/library?file_id=libfile_fde3_f-490282aa67d881919eb03cd3c4e3455e_8da960a3c0b48191a74898256d846263&account_id=personal)、[V34完整发布](https://chatgpt.com/library?file_id=libfile_fde3_f-8a3914c67c2081918f445d1c0206ccc8_8da960a3c0b48191a74898256d846263&account_id=personal)、[Owner完整实际](https://chatgpt.com/library?file_id=libfile_fde3_f-4eb5f41f4fe081919fc25f06e23f438b_8da960a3c0b48191a74898256d846263&account_id=personal)、[P2P V89完整失败](https://chatgpt.com/library?file_id=libfile_fde3_f-a2452ec686a48191989a1942f6dac2a3_8da960a3c0b48191a74898256d846263&account_id=personal)、[最新主分支审计](https://chatgpt.com/library?file_id=libfile_fde3_f-5f48fe88ff188191ad9447a77e650556_8da960a3c0b48191a74898256d846263&account_id=personal)。

## V26固定历史观察（完整原文；当前状态以上节为准）


# Trillionnium-Chain / Hepta：当前审计更新 V26

**2026-12-29，America/New_York。** 当前状态以上方V26为准；其后保留完整V25固定观察，不将后来的实际结果写回历史。31项原能力与闭合条件保持，仍未宣称全部完成或连续20小时已达成。

## 当前新增的实际结果

| 路径 | 已实际取得 | 仍开放 |
| --- | --- | --- |
| 研究代码发布 | 四commit已推至7cf62c598bad441f535f3c94aa6687bce5fbaab1；新增85文件/80不同blob/1154822B；全部远端正文、父节点、树、ref核同，200检查通过；旧文件零改删。 | 独立研究分支，未合main，未派发工作流。just fmt实际0，其规则未覆盖这些Python路径。 |
| B05确认 | V70新A构建0；B71实际1/58.397566480秒，严格Clippy101/55.282531625秒，两处nonminimal_bool。 | 八例、ELF和子模式均0。V72仅等价改写一处条件、其余6223源路径保持；首个PLAN写与同路径只读返回tunnel404，效果未知，未重发，未执行新源/格式化/A/B。 |
| P2P对象恢复 | V88原repo唯一导入0/0.602123116秒，17命令0；19新loose对象631750B，旧79份Git文件身份保持，refs/index/shallow/两JSON不变。 | 98是.git物理文件总数而非逻辑对象数。V89准备包因执行器重建丢失临时输入，正从原包恢复；0V89目标部署/启动，原M20与发布资格未闭合，五旗false。 |
| 普通Owner外部诊断 | fixture/qualify/verify全部0/full，分别1.666024704/1.602366035/0.275291002秒；15软件组、49只读观察、独立501检查通过；6次同1536旧行读出、2最终报告、0Stem.step/新轨迹/采用。 | 真实numeric32在线producer、任务质量和产品采用仍待。旧2×28字段不等于Stem的28行动作矩阵。 |

原NPZ因runtime绑定不同被原Stem.loads实际拒绝。诊断软件夹具只重绑runtime/core_id/identity三项元数据，21数组的dtype/shape/字节保持；原NPZ未改，也未恢复兼容。诊断在Owner写事务外读出，最终事务重新检查关闭、撤销、前沿和到期。到期是软件时钟控制；epoch仅验证同模型rollback+1；state_sha损坏拒绝不等于结构合法的前沿竞争。

B71完整before-source为6224路径/241745339B，before-target为3404项，与原来源相同；失败后的after门不能由before守卫推定。V72保留原五路径rustfmt和180/190+5/220秒、2GiB门，根143静态检查通过；ROG通道阻断下保持原未知写身份。

执行器重建使根/tmp工作副本丢失；从Library当前V25及V31完整发布包恢复，491成员逐摘要相同，0实验重跑。Git和Library中的已保存原件保持。继续并行推进原M20门、B05普通owner/换届接线及真实Owner事件producer；密码分析与原语硬度研究不开展，相关条目不标闭合。

来源：[GitHub固定发布](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/7cf62c598bad441f535f3c94aa6687bce5fbaab1)、[完整发布证据](https://chatgpt.com/library?file_id=libfile_fde3_f-3b640b4221308191ac4bebee0cfeb374_8da960a3c0b48191a74898256d846263&account_id=personal)、[B71完整失败](https://chatgpt.com/library?file_id=libfile_fde3_f-85f914e9d6dc8191bf6268b37fbfa466_8da960a3c0b48191a74898256d846263&account_id=personal)、[B71完整before守卫](https://chatgpt.com/library?file_id=libfile_fde3_f-1bfe35aadebc8191be213a6cc381a5f6_8da960a3c0b48191a74898256d846263&account_id=personal)、[V72原未知写与续接](https://chatgpt.com/library?file_id=libfile_fde3_f-80e6ea3ca190819180dd7503384a119d_8da960a3c0b48191a74898256d846263&account_id=personal)、[V88完整导入](https://chatgpt.com/library?file_id=libfile_fde3_f-0bf3a84f1afc819193e74d35f5aba2ad_8da960a3c0b48191a74898256d846263&account_id=personal)、[Owner诊断完整实际](https://chatgpt.com/library?file_id=libfile_fde3_f-3151a3fd8d7c81918936dd6b88416956_8da960a3c0b48191a74898256d846263&account_id=personal)。

## V25固定历史观察（全文保留；当前状态见上）

# Trillionnium-Chain / Hepta：工程、共识与持续演化审计 V25

**2026-12-29，America/New_York。** 本文按固定源码与实际证据更新。源提交、执行主机和 Library 返回的其他日期原样保存，不用于宣称本次已经持续研究 20 小时。完整 V23 原报告与 31 项原闭合条件已另行归档；V24 保留在 Library 版本历史中。本文 V25、历史学习实验 V29–V36、追加诊断 V26–V30 和工程执行 V70/V87 使用不同编号序列，均以完整路径和摘要区分。

## 1. 项目完成度与源码范围

**Trillionnium-Chain 具备继续建设 Hepta 版本登记、确认与结算层的工程基础，当前尚未完成去中心化持续演化基础设施的资格验收。** 它已有详细开发文档、原生组件、受控节点入口、版本化模型对象及实际跨主机分发证据。主要距离集中在普通业务完整闭环、学习收益跨窗口保持、生产 owner 与持久恢复、独立运营者的数据可用性，以及完整候选树的正式资格。

Owner 缓存身份缺陷已复现、修复并发布；固定模型对象的分片传输、断源重开、原生消费与离线纠删恢复均有实际证据。C 生命周期新增四项原生用例首轮通过。研究字段在旧观察面板上取得改善，但最新另一套固定字段在新观察的高切换场景未通过保持门。源码量、测试数量、只读核对数量不能换算成项目完成百分比。

| 对象 | 本次固定身份 | 覆盖与限制 |
|---|---|---|
| Chain main | `660e56ddb933c9a30740599d86ea932d07dc6f5e` | 重新回读 head、当前实施导航、开发共识配置和项目边界；原生证据保持各自原始来源。 |
| Hepta 最新读取的 main | `ce74c9f0c8a7d09748f91271f39b8fe4f5457853` | 相对 `c5623ed` 前进72提交。compare截在300项后，完整分层树核出457文件变化：449新增、8修改，research305、tools152；56个根项中54项相同，codex-rs和工作流未改变。13份重点材料全文取得，未声称457份全部语义审阅。 |
| 已核研究发布基线 | `16a4db7dd4dd0446413829446440f1e05f7b276f` | 独立research/chain-history-budget-20261229-a053分支，父d02b540；此前138新文件基础上再增25文件、334012字节，新增树、父提交、每份正文与远端ref核同。本文后续增量的实际提交另附发布回执。 |
| Owner修复发布 | `b7315fb361cf22f8302f6c72b1ca7fc3b64aedab` | 独立修复分支三份正文及Git blob核同；未并入main。 |

先前8ecbbc9→c5623ed的148路径检查保持有效；本次c5623ed→ce74的compare触及300项上限，已用完整分层树补齐457项。目录与摘要覆盖、13份重点材料语义审阅和实际执行证据分别记录。普通Owner在ce74仍用cache[identity]加载Stem；独立b731修复分支的payload摘要/CAS资格不能直接移植为main已通过。

### 1.1 开发文档与实现层次

当前实施导航列出 **26 packages、39个注册procedure、18个模块M00–M17**，具有共识、模型公地、经济、恢复、网络、状态、性能和模块技术规范。它区分原生组件、开发owner、受控入口、普通产品入口与独立验收。18个模块的产品入口数均为0，product_integrated和independent_accepted均为false；原生开发CLI仍真实存在。

权威配置保持runtime_implemented=false、work_profile_qualified=false、active_consensus_implementation=null，以及生产候选、生产激活、公测和release ready全部false。这些是项目自己的验收状态，不能由某个开发CLI成功替换。

来源：[当前实施导航](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/docs/architecture/CURRENT_IMPLEMENTATION.md)、[权威状态](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/config/consensus-mainline.json)、[Hepta固定head](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/ce74c9f0c8a7d09748f91271f39b8fe4f5457853)、[研究发布基线](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/16a4db7dd4dd0446413829446440f1e05f7b276f)、[完整457项增量与重点全文](https://chatgpt.com/library?file_id=libfile_fde3_f-928560fc4bb48191b179a8a45001e18e_8da960a3c0b48191a74898256d846263&account_id=personal)。

## 2. 本轮工程推进

| 工作 | 实际结果 | 尚缺证据 |
|---|---|---|
| Owner缓存身份 | 新五例在原实现中两例失败；V28R1候选53唯一全通过、0skip；修复已发布。 | 普通消费者持久生命周期、真实采用与下一请求。首次临时目录原件丢失与留存复验分列。 |
| B05持久会话 | V67恢复41个缺失种子对象；V68新A在原8GiB磁盘入口拒绝、0Cargo；V69只读观察后，独立V70新A实际exit0，总220.212905381秒，17命令0。新ELF为232379064字节、SHA256 b26cae17…9696d1。 | V70仅构建，0Clippy/ELF测试。B71固定绑定新A完整报告、依赖与目标目录，原八例与资源门保持，已通过根静态复核，尚无B71通过声明。原A缺失与原B失败仍保留。 |
| C PluginManager | 原请求actual0；434发现、4首PASS、430skip、0retry，总411.506748秒。V80按原版本恢复244块、7份大正文，完整644成员包已保存。 | 这是原请求原件恢复，0新增原生执行；真实FinalUse、learner、allocator、Credit、采用和普通下一请求仍开放。 |
| P2P源码与M20 | V86单次定向读取取得4433个历史metadata对象；V87再以一次定向获取取得六个所需blob，生成恰好19对象的恢复pack，实际0/10.962116128秒，35命令0；8份原diff摘要及原仓库前后状态一致。根另核19对象原生pack与82项证据。 | V87只有隔离恢复包和原仓库dry-run；0真实导入、0M20重跑、0commit/push。真实19对象导入与原M20门分别推进，五项资格旗保持false。 |
| 最新Hepta Cell | 上游报告最终410/410、0skip；根核对其13份被测源码与当前正文、测试后摘要全部相同。 | 三crate投影不等于完整workspace或下游Agentd；本轮没有重新执行410项。 |
| 28维读出接口 | 独立loader已完成固定资格；新只读消费器的controls、consume、verify三阶段均实际0，1536旧行/768镜像对的F64分数位与预测全部相同，独立核验14322项。完整93成员包已保存。 | 0新轨迹/训练/Owner调用/在线采用。它消费external retained-history，不是普通Owner的numeric32→Stem入口；在线28维特征与状态、租约/撤销、终端一次性和冷恢复仍需对应实现。 |

B05的release-finality服务与PoN概率确认分别验收。局部持久会话测试不改变链的分叉选择或确认语义。M20本次总14.732秒、前24命令0、第25命令0.518秒内失败，25个owned cleanup完成、剩余子进程为空；不能将其记为超时或提交成功。

V65恢复程序完成两根588项前置盘点后，在读取原A ELF前退出；created_targets和publication_attempts均为空、payload_write_bytes为0，cleanup_errors为空。原运行成功与后续输入缺失是两个不同事实；未观察到删除者，不作归因。原失败和恢复失败都保留，不能通过取消旧保护门补写成功。

V70保留了实际构建终态、完整报告、依赖文件、3404行目标目录记录和4+1监督命令。核心96成员包已持久保存；两份约2.21MB源码守卫与全部日志仍按原版本补收，232MB ELF正文未下载到本地。目标端构建记录对ELF做了完整摘要，B71还会在实际执行前后重新核验同一文件；远端记录与本地取得正文分别记账。V68原失败没有保留当时磁盘字节数，V69/V70的后续容量观察不用于回填它。

V87恢复包原始对象共1973699字节：1 commit、12 trees、6 blobs；其中六blob为1921060字节。完整pack为529995字节，索引1604字节。原79份Git文件、refs、index、shallow、两份暂存JSON及工具守卫前后相同，隔离库额外对象数为0。正确恢复指定历史对象并不授予模型发布或公网数据可用性资格。

来源：[V70实际核心原件](https://chatgpt.com/library?file_id=libfile_fde3_f-614e034b36f0819197d1bd703389e8ef_8da960a3c0b48191a74898256d846263&account_id=personal)、[V87完整实际原件](https://chatgpt.com/library?file_id=libfile_fde3_f-9e0a7c6036148191b4eacd890fc5346e_8da960a3c0b48191a74898256d846263&account_id=personal)、[C原请求完整恢复包](https://chatgpt.com/library?file_id=libfile_fde3_f-6783063859808191b564a34bfc9b393e_8da960a3c0b48191a74898256d846263&account_id=personal)、[只读消费器完整实际原件](https://chatgpt.com/library?file_id=libfile_fde3_f-cb52090c28fc81919d242b2d10337cc3_8da960a3c0b48191a74898256d846263&account_id=personal)。


最新ProgramCell只接受有界数值JSON：状态宽度1–32、事件宽度1–16、规则数1–128、输出宽度1–32，按固定首匹配规则进行整数状态更新；不存在从JSON执行任意程序文本的路径。它是离散阈值矩阵内核，不能直接当作连续HCSN或已经学习的新基础模型。类型化readback保持原kernel，Sparse eligibility拒绝Temporal和ProgramCell的重解释；返回历史观察不授予学习、执行或采用权。

来源：[ProgramCell](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c5623ed32d7597f9e06e07064596ab5c579cc114/codex-rs/hepta-neuron/src/program_cell.rs)、[上游410项原记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c5623ed32d7597f9e06e07064596ab5c579cc114/research/cell_system_review_20261231/rust_readback_validation/FINAL_INTEGRATION_TEST.json)。

## 3. 学习质量与表示接口

### 3.1 本轮固定2×28字段

V30在旧表示与预算下得到两个不可行结果；V31区分旧下界与新增特征后的可行域。V32在固定TRAIN上扩展出28维候选，新增unknown_bayes、clock_gate、majority、last四特征。这些特征依赖完整观察历史和过滤状态，其效果不能全部归于旧神经状态。

V34只在原CAL与固定字段上评价，0重新优化/新轨迹。原门为静态至少+5个百分点、保护族至少−2个百分点。H三门通过；E在forced从120/128降至116/128，−3.125个百分点，被拒绝。H选择在V36前固定。

V36只消费保存的历史后续面板：1536行、768镜像对；没有新轨迹、LP或字段重选。

| 场景 | parent正确/256 | 固定H正确/256 | 修复 | 损失 |
|---|---:|---:|---:|---:|
| static_iid | 180 | 230 | 50 | 0 |
| markov_iid | 202 | 204 | 8 | 6 |
| forced_iid | 240 | 240 | 0 | 0 |
| static_long_shift | 182 | 232 | 54 | 4 |
| markov_high_hazard | 182 | 190 | 14 | 6 |
| double_switch | 230 | 234 | 4 | 0 |

六个有限门通过，累计130修复、16损失。总正确数1216→1330，同面板unknown_bayes为1334；H相对它三族较好、三族较差。74176项独立检查通过不增加样本数。该结果尚未回答新任务、长期保持、普通产品净收益或HCSN独占优势。

### 3.2 最新上游2×48字段的新观察：两候选拒绝

最新c5623ed中的R4使用另一套 **2×48字段**，与本轮2×28不同。预冻结协议在六个已知生成场景使用新seed，两个候选全部报告，0LP/优化/校准/字段选择。上游原件记录1536episodes；主程序251904次核心调用，加冷消费252034次。独立整数参考与浮点bank的决策变化为0，最大q误差上界约1.9027e−15。

| 场景 | H相对parent | E相对parent | 原质量门 |
|---|---:|---:|---|
| static_iid | +8.59375pp | +8.59375pp | 两者通过 |
| markov_iid | −0.78125pp | −0.78125pp | 两者通过 |
| forced_iid | −0.78125pp | 0pp | 两者通过 |
| static_long_shift | +22.65625pp | +17.1875pp | 两者通过 |
| markov_high_hazard | **−4.6875pp** | **−3.125pp** | **两者拒绝** |
| double_switch | 0pp | 0pp | 两者通过 |

总体均值为正不能抵消保护族回退。高切换场景H为4修复/16损失，E为4修复/12损失；数值复核通过并未解决任务保持问题。协议以镜像seed对为统计单位，保守区间保持原样。此处是上游运行的身份核对与审阅，0根新执行；原provider为HeptaRuntime ROG CPU fallback，不能记成新的Colab成功。

来源：[预冻结协议](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c5623ed32d7597f9e06e07064596ab5c579cc114/tools/hcsn/posterior_validation_20261230_r4/PROTOCOL_ZH.md)、[结果摘要](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c5623ed32d7597f9e06e07064596ab5c579cc114/tools/hcsn/posterior_validation_20261230_r4/results/SUMMARY.json)、[独立检查](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c5623ed32d7597f9e06e07064596ab5c579cc114/tools/hcsn/posterior_validation_20261230_r4/results/INDEPENDENT_CHECK.json)。

### 3.3 有限数学结论与实际接线

若有效编辑d、正尺度s_j满足c=Σ_j s_j|d_j|，则给定特征行u有：

\[
|d^T u|\le c\max_j|u_j|/s_j.
\]

这是编辑增量的逐行界。未来统一保持还需要未来特征上界、parent有效margin、状态生成误差及部署输入范围；有限TRAIN的RMS和面板margin不自动提供这些条件。

若η是真实条件概率P(Y=1|history)，相同信息下的Bayes决策d*满足：

\[
R(d)-R(d^*)=\mathbb E[|2η-1|\mathbf1\{d\ne d^*\}].
\]

这个结论要求正确生成律。当前bank为有限HMM混合，而六场景含网格外参数及确定翻转，不能将其后验当作所有实际场景的真条件概率。下一候选要明确区分表示改善、模型错设与新增状态作用。

运行时存在三套不同合同：旧读出F32[2,24]；本轮研究F32[2,28]；生产Stem的F32[28,width+7]。同样出现数字28不代表兼容。旧model.py全文绑定runtime_id；生产Owner固定加载Stem。需要独立版本和严格shape/dtype/特征顺序/来源检查，完整冻结过滤状态，定义终端事件只执行一次，并保证trial/CAS不修改共享缓存。224字节研究权重不是完整在线状态或运行成本。

### 3.4 对保持失败的精确诊断与有条件准入

V26只读取R4已保存的1536行、768镜像对，重核12组原质量比较。高切换族中，parent与last虽都正确196/256，但有36个不同预测，分别18次修复、18次损失；相同准确率不能推出逐行等价。在源协议给定生成律下，last与真实Bayes决策一致。逐行精确条件风险给出parent、H、E相对该决策的样本条件超额风险约0.03792848、0.07562376、0.06811319。该量对固定观察逐行积分标签条件分布，既不是新样本准确率，也不是总体风险置信区间。

V27证明了一项明确有前提的保留门。设真实条件均值为m=E[Y|X]，原决策b与候选c取±1；当c≠b时，条件风险差为−cm。若有确实覆盖m的区间[l,u]，只在c=+1且l≥0、或c=−1且u≤0时更改，条件风险不会增加。对给定参数范围的二状态过滤，四角包络和观测更新的单调性给出递归覆盖。实际有限检查覆盖6138个前缀、42966次包含关系；允许全范围翻转时，门非常保守。错误参数范围在“++−”上的反例会放行真实风险增加1/5的决策，因此参数覆盖是必须验证的前提。

来源：[V26完整原件](https://chatgpt.com/library?file_id=libfile_fde3_f-01664f68c2408191a78d841fda04b882_8da960a3c0b48191a74898256d846263&account_id=personal)、[V27推导与精确检查](https://chatgpt.com/library?file_id=libfile_fde3_f-309d102ca35c8191bbb18bdf72b1118d_8da960a3c0b48191a74898256d846263&account_id=personal)。

### 3.5 Q30概率支持丢失与静态子模型修复

对ce74中的原整数参考，V29R1检查K=1、h=0、p=3/4、均匀先验下两条构造观察路径：32个同号观察后接33个反号观察及其镜像。Q30状态在第19步归零一个分量；h=0时，归零分量成为吸收边界。第65步整数决策与精确Bayes决策相反，条件错误率3/4与1/4相差1/2。证明使用原递推；实际130次更新及24项边界控制共979项检查退出0。路径具有正概率，本文没有估计它们的总体出现频率，也没有将参考行为称作原生实现不一致。

原V29的终端摘要仍保留，但其73198字节完整结果在临时文件系统重连前未持久保存，已丢失。V29R1是明确的新复验，保存了45128字节新结果；两条路径摘要与旧终端完全相同，不声称恢复了旧结果正文。

V30在这个静态子模型中改用有符号计数D=n₊−n₋，不再用定点概率表示决策状态。令Q=65536，p表示Q16整数参数；后验赔率为(p/(Q−p))ᴰ，精确决策为(2p−Q)D>0时取+1，否则取−1。固定p、均匀先验、h=0的全部合法历史均满足此推导。游标最多2³²−1时，绝对乘积不超过65534(2³²−1)<2⁴⁸，足以用有符号64位整数精确表示。20字节BSC1格式绑定p、游标与D，并校验范围、奇偶及溢出。

参考实现实际退出0，执行502328项算术与状态谓词检查：全部65535个合法p、131070个单观察状态、11055个计数网格状态、21450个网格更新、两条构造路径、四个最大游标状态及14个拒绝控制。它闭合的是这个子模型的精确决策表示；不是后验概率计算、一般Markov/混合模型、生产ABI或Owner采用。未更改原Q30内核，0新统计样本、0原生编译、0训练和0线上采用。

来源：[V29R1完整复验](https://chatgpt.com/library?file_id=libfile_fde3_f-cab675aa800c819196ab07ad9411f6c6_8da960a3c0b48191a74898256d846263&account_id=personal)、[V30证明、实现与实际检查](https://chatgpt.com/library?file_id=libfile_fde3_f-d6ca1faa64ec81919bc10403ede195f4_8da960a3c0b48191a74898256d846263&account_id=personal)。

### 3.6 最新研究与生产进度的区别

ce74新增材料包括非负后验编辑R5、定点belief、语义权重编译和金融反馈field。R5原Colab任务d6274ae5-16fd-4f44-bc77-5d26193f0a6a仍有未知终态；取消意图不等于已停止，不新建key重放。单行Farkas未取得见证或给定预算下的局部数值，不能证明联合约束可行或不可行。

定点belief公开恢复记录包含95次受控调用（60 kernel、35 integration），不是95个独立任务；语义编译器固定六个F32案例和18个拒绝控制也不构成跨任务质量验证。金融field已有Colab 12/12实际结果，保留源STATUS中的冻结前0执行语义，不能用旧STATUS否认后来的RESULTS。Phase4 Agentd Cell提交、动作、同一LedgerWriterV2和Artifact CURRENT仍需普通入口证据；本次457项增量没有改变codex-rs生产源码。

来源：[V28全文与增量原件](https://chatgpt.com/library?file_id=libfile_fde3_f-928560fc4bb48191b179a8a45001e18e_8da960a3c0b48191a74898256d846263&account_id=personal)。


## 4. PoN共识与系统安全

### 4.1 当前共识的准确含义

当前目标pon-nakamoto-v1包含独立区块有效性检查、累计已验证required work的分叉选择、难度调整和概率确认。旧PoCO-BFT已退出开发目标；现行配置关闭validator voting、quality-weighted chainwork、自动BFT fallback及自动hash-only fallback。Hepta-PoH在文档中指共享智能系统，不是另一套隐藏投票共识。

共享智能系统要分别建立：对象字节取得、评价通过、链收录、本地有权采用、真实使用和结算。链排序不能代替其他业务事实。历史训练贡献、模型质量、内容可用性、执行收据和新鲜共识工作也各有不同声明。

本轮继续处理防御性工程和功能正确性。涉及破解密码保护、原语硬度或量子攻击研究的部分不开展；B25保留未执行与未闭合，不能删除该lane后称原门通过。未满足的共识工作资格不由其他组件测试补齐。

来源：[PoN协议概览](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/docs/protocol/pon-nakamoto-v1/README.md)、[明确选择与关闭项](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/config/pon-nakamoto-v1.json)。

### 4.2 工程验证的关键边界

| 边界 | 需要成立的条件 | 当前距离 |
|---|---|---|
| 区块与执行 | 版本、长度、规范化编码和资源门先于昂贵处理；确定性迁移、错误身份、恢复路径可重放。 | 多个局部原生profile已验证；完整普通入口与持续负载仍独立验收。 |
| 质量与模型来源 | 提交绑定源模型、授权任务、评价版本及保持集；评价与贡献者职责区分；奖励关联实际采用和用途。 | 最新新观察存在保持失败，长期跨来源/类别净收益开放。 |
| 激励与重复计费 | 一个语义操作、一次采用、一次可结算用途有一致身份；撤销、重组、重试和冷重开不重复付款。 | Credit/Owner局部功能推进，完整业务流水尚未同树闭合。 |
| 节点独立性 | 字节身份、发布来源、使用许可、运营者独立性各自有证据。 | 多个公钥或多台自有设备不能直接视为独立运营者。 |
| 外部副作用 | 概率确认、资金成熟、本地授权和外部ACK顺序明确；未知执行经过对账。 | 局部进程退出用例不等于任意断电、外部执行或生产服务资格。 |
| 故障输入成本 | 消息/并发/队列/对象预算有界；取消和回收真实生效；拒绝路径成本有测量。 | 零压力控制不代替原压力门，平均速度不代替尾延迟。 |

经济兼容性还需要完整成本账：贡献者训练/编辑成本、评价者验证成本、保存者带宽和保留成本、真实用户收益与资金来源。对同一模型的重复包装、无效版本累积和未使用对象不能仅因有收据就获得同等长期奖励。这里提出的是应实现并验证的计费合同，不把它当作当前已具备的机制。

## 5. 去中心化模型权重与Cell分发

### 5.1 BT方式可行的部分

分块、按内容定位、多peer并行获取适合不可变模型权重。BEP5的DHT返回peer定位信息，BEP52描述v2文件树与piece layers；模型版本还需要完整语义依赖。

一个release manifest应同时绑定：版本和父版本、Cell/张量角色与坐标、dtype与字节序、layout、tokenizer、路由器、连接器、量化尺度、runtime ABI、必需依赖及验证后的对象摘要。接收方要在组合前校验这些条件。

设版本V的依赖闭包为D(V)，节点已取得且验证的集合为S。可加载至少要求D(V)⊆S、所有必需角色唯一、连接兼容、布局与ABI一致。全网Cell数量多或已取得大部分字节，并不自动满足这些条件。每次加载固定release根，CURRENT在准备完成后原子切换；运行中的owner持有明确版本，不能混装不同版本的同名Cell。

来源：[BEP5](https://www.bittorrent.org/beps/bep_0005.html)、[BEP52](https://www.bittorrent.org/beps/bep_0052.html)。BEP52页面仍标记Draft，本文不改称正式已接受标准。

### 5.2 现有证据与分布式系统缺口

已有固定版本互补分片、metadata和runtime wheel分发、源离线typed重开、选定Cell原生消费，以及真实HCSN四模块权重和状态续接。固定6成员HCSN对象的P2P传输和离线6F消费有完整原件，对应负控制未调用模型。固定3-of-6离线codec在128子集检查中84次恢复、44次按条件拒绝，范围是该对象与codec。

上游C27两主机发现/故障切换属于同一运营者；本轮V83是固定源码物化。这些不建立公网独立保存者、长期保留、全网完整模型拼装或生产CURRENT/FinalUse业务闭环。内容摘要验证解决字节身份，持有一张对象目录或peer列表也不证明这些对象在未来仍可取得。

数据面应让小metadata和大权重分开排队，优先所需Cell，支持多源并行、热Cell预取和不可变缓存。增量权重限制父依赖链长度，并定期形成可独立恢复快照。版本垃圾回收必须考虑活动owner、rollback窗口、冷重开依赖和未结算用途，不能只按最新版本覆盖旧块。

下一轮验收应包含独立运营者、冷/热缓存、错误版本、缺失必需Cell、部分节点离线、发布者离线、缺片修复、撤销和新进程恢复。副本数只在故障域独立性有证据时才有对应含义；复制到三台同一控制者的机器只能作为部署功能测试。

## 6. 吞吐与架构重构

### 6.1 当前性能结果能说明什么

V27R1固定到达短突发完成18场景、14016次模型调用、576逻辑请求；基线158提交/130busy，候选288提交，九组持锁时间均缩短。但两组重放更慢，另有一组响应p95约为基线3.092倍。每场景仅32请求、64Hz、到达窗口0.484375秒，使用tmpfs；不能据此报告生产链TPS、物理持久化或WAN扩展性。

新R4记录核心、bank、特征、读出、冷消费和独立检查成本。核心与bank时间包含在完整观察时间内，不能重复相加；字段点积的速度也不能省略状态更新、数据移动、对象验证和采用成本。完整字段2×28仅224字节不代表模型在线执行只需要224字节状态。

### 6.2 有效吞吐的定义与实验

同一请求cohort应分别报告接收、有效、确认、质量准入、采用和真实使用速率，同时记录失败、取消、重试、返工和队列长度。条件概率分解可写为：

\[
\lambda_{used}=\lambda_{offered}p(valid)p(confirmed\mid valid)p(accepted\mid confirmed,valid)p(adopted\mid accepted,\ldots)p(used\mid adopted,\ldots).
\]

它不需要独立性假设，但不能把不同时窗的计数机械相乘。对资源k，到达率λ、每请求平均需求d_k和可持续容量C_k至少要满足λd_k<C_k；这个必要容量条件本身不保证尾延迟或公平性。

正式benchmark应固定源、协议、模型规模、输入分布、节点和网络条件，持续注入直到稳态或明确饱和；同步记录CPU、内存、磁盘、带宽、验证成本、状态增长、恢复时间与p50/p95/p99。权重分发还应测首次可用Cell和完整可加载模型延迟。仅给处理空块、少量内存请求或单机局部kernel的速度，无法判断完整系统吞吐。

### 6.3 保留与重构

| 应保留 | 应重构或补齐 |
|---|---|
| 明确类型/版本/来源、规范化对象、确定性replay、持久intent、独立见证、owner生命周期与CAS。 | 训练/编辑、评价、权重可用性、链排序/结算、本地授权/采用分为可独立测量的层，交接责任明确。 |
| 内容分片、typed解码、断源重开、原状态迁移与恢复边界。 | 完整release依赖图、独立运营者发现/保留/修复、持续访问缓存与版本回收。 |
| 固定来源测试、质量门、资源账、失败与原始证据。 | 普通业务入口贯穿RunStart、实际forward、评价、发布、确认、采用、FinalUse、Credit及冷重开。 |

```mermaid
flowchart TD
    A["授权任务与普通请求"] --> B["类型化轨迹与候选编辑"]
    B --> C["独立质量与保持评价"]
    B --> D["P2P Cell数据面"]
    C --> E["链上版本与确认记录"]
    E --> F["本地授权与版本采用"]
    D --> F
    F --> A
    F --> G["FinalUse与Credit"]
    G --> E
```

### 6.4 可借鉴的共识设计

Bitcoin-NG将leader election与transaction serialization分开；Prism分解提议、投票和交易传播职责。可借鉴的是让必须串行的排序和可并行的数据传播分别扩展，不能直接继承论文的性能数值或安全条件。Narwhal/Tusk与Bullshark提供了数据传播与排序分离的另一组设计经验，适合在相同业务负载、带宽和节点条件下比较。

当前项目边界禁止外部/备用共识引擎，因此这些需要独立协议设计与验证，不能暗作运行时fallback。优先补齐当前普通入口和持续测量，才可判断下一步收益来自共识顺序、权重网络、验证工作还是状态存储。

来源：[Bitcoin-NG，NSDI2016](https://www.usenix.org/conference/nsdi16/technical-sessions/presentation/eyal)、[Prism，CCS2019](https://doi.org/10.1145/3319535.3363213)、[Narwhal and Tusk，EuroSys2022](https://research-explorer.ista.ac.at/record/11331)、[Bullshark，CCS2022](https://research-explorer.ista.ac.at/record/12229)。

## 7. 后量子防御工程

当前不能宣称整条链完成端到端后量子资格。五项资格旗仍为false；普通消费者、身份、协商、轮换、持久恢复和迁移是否一致采用目标标准，需要逐个实际调用方核对。一个库可调用、一个对象编码通过或一个历史corpus存在，不能证明所有生产路径完成迁移。

这里继续核对既有标准库集成、算法/参数标识、规范编码、版本协商、密钥轮换与撤销、旧状态恢复、混合过渡合同和跨实现功能互操作。密码分析、原语硬度评估、量子攻击算法与破解研究不开展，相关未执行项不标闭合。

清单需要覆盖交易和发行身份、peer握手、治理/升级、权重发布、评价者身份、恢复根和历史离线对象。旧字节的兼容与迁移由明确版本合同决定，不能仅替换一个签名函数后沿用旧验收。

## 8. 接续执行与原闭合条件

1. **推进已具备前件的工程执行。** B05基于实际V70新ELF完成B71的原Clippy和八例资格；测试是否通过只依据真实终态。P2P将V87已核19对象精确导入，再单独通过原M20提交与push门。C完整原件已恢复，继续真实业务接线。未知执行不自动换key重放。
2. **推进实际消费者生命周期。** 2×28 loader及保存行只读消费者已通过固定资格；下一接口显式声明external retained-history，验证租约、撤销和只读状态不变。普通Owner在线28维特征生成、终端一次性、冷恢复和真正采用继续单列，保持numeric32→Stem合同。
3. **解决动态质量与表示误差。** 继续根据V26逐行诊断和V27有条件准入构建候选；静态子模型已有V30精确计数表示，一般Markov/混合模型单独研究。预冻结训练、选择和新验证职责，保留强基线、状态消融及每族保持门。同一失败heldout上的推导与调参不增加独立验证样本。算力优先正式HeptaRuntime Colab/Kaggle，使用实际可用资源并保持原请求身份。
4. **完成同一双仓普通业务流水。** 固定输入、数据授权、候选、评价、发布、确认、本地采用、下一普通请求、FinalUse、Credit和新进程重开由同源的一条运行串起。组件控制、mock和手动拷贝对象不代替业务验收。
5. **扩大独立运营与持续负载。** 在明确运营者、网络和费用条件下测量权重保留、来源离线、缺片修复、持续请求和状态增长；以实际故障域计算覆盖，保留负结果。
6. **继续长期研究。** PoN未知参数与证明义务、跨来源/类别稳定收益、状态/激活全成本及完整后量子迁移均需独立证据。原记录中的18个未知参数与13个证明义务不凭记忆补造名称，也不因概念可行而标已完成。

矩阵维持原31个id、capability和closure_condition，只修改当前状态与证据。指定profile已满足的项保留其完成范围；普通入口、独立公网、持续质量等后续条件仍在原行中。

## 9. 原件保全、时序与交付

执行环境曾断连；恢复后持久workspace中的V23主报告与CSV摘要一致，而先前/tmp和/a053-retained临时副本已丢失。Git与Library中已保存的原件仍可恢复。C按现在实际保留块重新盘点，不沿用重连前剩余数量；重新取得原版本日志不算重新运行。没有把副本恢复回填成旧未知请求的终态。

原d02研究发布共138新增文件、109唯一blob；16a发布再增25文件、334012字节。三份大行JSON使用可逆gzip并固定mtime=0，原字节摘要和恢复路径在LARGE_EVIDENCE_MAP中；完整原ZIP保留于Library。没有修改仓库大文件阈值或allowlist。真正just fmt执行退出0，但规则没有匹配Python格式组，因此不称Python全面lint或全仓CI。

| 原件 | 身份与范围 |
|---|---|
| [Trillionnium_Chain_Audit_V23_Complete_History_20261229_a053.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-47d6473e512c8191b539ef4324b80ca8_8da960a3c0b48191a74898256d846263&account_id=personal) | 114850B，SHA256 385c1f3f88913bf5ad3bd3237ab031e362987b55ab28015ce4705882a0e76a00；旧主报告243853B、CSV8852B，原字节与Library V23一致。 |
| [研究发布完整回执V35](https://chatgpt.com/library?file_id=libfile_fde3_f-a328fe37e6848191a2e3d8a4046b0cfe_8da960a3c0b48191a74898256d846263&account_id=personal) | 231成员、1220653B，SHA256 c9446a1b73af2f775b2696ac51eb6af296b16942f58960abe988f4f3f0c29646。 |
| [V34完整原件](https://chatgpt.com/library?file_id=libfile_fde3_f-bb35dc94c8408191b5c57ffa8f16a67e_8da960a3c0b48191a74898256d846263&account_id=personal) | 41成员、1674416B，SHA256 8b6713372c27461fdf8ca9ab7d53af35c1d9c2f129d4272b1779fc7fc37d2251。 |
| [V36完整原件](https://chatgpt.com/library?file_id=libfile_fde3_f-0bfa52064fd48191b3fb48208ec7f25c_8da960a3c0b48191a74898256d846263&account_id=personal) | 41成员、1865571B，SHA256 a8a6d55efd8804330041b755fe32074f1d6a0766db0c1b7b1df6a756a8bdcde7。 |
| [运行时接口合同](https://chatgpt.com/library?file_id=libfile_fde3_f-3ae0576dc3988191ab186332bada449c_8da960a3c0b48191a74898256d846263&account_id=personal) | 旧读出、研究读出与生产Stem的完整区别，15727B，SHA256 039bba48c3d6789476b448c7c79aec2126b4ac9759b44bf322a73f93240b820b。 |
| [P2P V83完整原件](https://chatgpt.com/library?file_id=libfile_fde3_f-66805b70ef08819186b1a6150e912667_8da960a3c0b48191a74898256d846263&account_id=personal) | 159成员、3040799B，SHA256 1ca867e34147e3c8df239780094c0395aad06d136d9e3ef3e43a0ed3482e67e1。 |
| [M20固定候选包V84](https://chatgpt.com/library?file_id=libfile_fde3_f-385456adfda48191b09518303a9495b1_8da960a3c0b48191a74898256d846263&account_id=personal) | 43成员、1337494B，SHA256 c771c50a25b6535fa1d88330e1a342d30677b42a37bae5c23ab6adfe4e540932。冻结不等于实际提交。 |
| [B05原失败与两份完整只读盘点](https://chatgpt.com/library?file_id=libfile_fde3_f-e9e7e893958c819187ff6ea110d99fc1_8da960a3c0b48191a74898256d846263&account_id=personal) | 120成员、2167207B，SHA256 2a40c43ce376942905260a535e7b2ee9127265d671ae498061f3e24e5409d79d。 |
| [B05固定依赖恢复包V65](https://chatgpt.com/library?file_id=libfile_fde3_f-b413bfcb6c1c8191a2394e0779365a1d_8da960a3c0b48191a74898256d846263&account_id=personal) | 16成员、435568B，SHA256 76af41da2f55ed666803faedc9fdb5f9f0988b8b1f850240f8e5db5f4be776eb；只恢复126缺项，0B测试。 |

研究发布基线：[16a4db7](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/16a4db7dd4dd0446413829446440f1e05f7b276f)。Owner修复：[b7315fb](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/b7315fb361cf22f8302f6c72b1ca7fc3b64aedab)。两者均有独立分支与来源，没有改记为main已合入。

每次推进都依据上一结果处理具体缺口；没有创建小时续研任务，也没有用长时空转作业替代推导、实验与工程验证。
