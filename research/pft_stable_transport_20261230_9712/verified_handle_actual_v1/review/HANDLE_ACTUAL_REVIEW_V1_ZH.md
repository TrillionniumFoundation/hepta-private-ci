# 已验证记录句柄：唯一实际运行的独立只读审阅 V1

## 结论

本次固定实例的 handle 实际运行可接受。原 operator 已正常收到 exit 0，未超时、未发送 kill、未重试；公开结果与私有审计、seal、来源冻结及当前保留字节一致。独立只读脚本完成 120 项元数据、计数和字节一致性检查，全部通过。审阅没有 import 或调用 Arena、ledger、优化器、模型或 NPZ，也没有重跑任何资格或实际序列。[E01–E04]

有一项必须精确说明：**12 次 apply 包含 9 次变化重建和 3 次同父重复；整个序列的 state_assembly 是 10 次。** 第十次发生在原初态准入的 restore_state → validate_state → assemble。其尝试/完成计数都在原私有 trace 中，静态调用链一致。9 次是变化 apply 的直接 assemble 数，不是完整进程数学重建的总数。[E01、E03、E04]

资格历史为 **两次新 adapter 资格尝试，一次失败、一次成功**。V1 是 7/8，V2 是 8/8。首次失败和其成本完整保留，不能写成首次全过。V2 顶层共 15 个 Python 文件，14 个与 V1 逐字节相同；唯一 Python 差异是测试用 reads.get("file_reads_completed", 0) 读取未产生的零值计数。生产路径均未变，19 份原 qualified_wrapper 副本也全部逐字节相同。[E04–E07]

本结论只覆盖固定 Context、原 parent/basis/gauge、42 条约束对应的 764 个选中列、四个逻辑分片及同进程不可变句柄调用。它没有证明物理去中心化网络、跨进程句柄传输、模型训练或稳定的端到端加速。[E01、E04、E08]

## 1. 真实调用和返回语义

| API 类别 | 尝试 | 完成 | 本次工作 |
|---|---:|---:|---|
| open | 1 | 1 | 读取并绑定固定 Context |
| admit_message | 5 | 5 | 四条原 Addition 与一条 Removal 准入 |
| admit_state | 1 | 1 | 原初态准入；内部另有一次真实 state_assembly |
| apply | 12 | 12 | 正序 5 次、逆序 4 次、撤销分支 3 次 |
| export | 10 | 10 | 初态前后、六个 checkpoint、两份最终 State |
| usage | 1 | 1 | 查询保留记录和逻辑收费 |
| close | 1 | 1 | 正常 finally 关闭 |
| **合计** | **31** | **31** | 原始 trace 与公开投影逐条一致 |

固定消息序列为 forward=[0,1,2,3,2]、reverse=[3,2,1,0]、withdrawal=[4,1,4]。三次重复是 forward:4、withdrawal:1、withdrawal:2：原执行均记录返回同一父句柄，registry_committed=false，legacy_calls 为空。其他九次 apply 均有一次完成的原 assemble，且发布了新记录。不能把重复返回所避免的重建推广为所有 apply 都没有包络计算。[E01、E03、E04]

直接 legacy 入口共 26 次：read_context 1、restore_message 5、restore_state 1、checked_state_bytes 10、assemble 9。restore_state 内部的一次 state_assembly 不另占公开 API 调用，但必须纳入整体数学工作说明。因此完整 state_assembly 尝试/完成均为 10，而不是 9。[E03、E04]

13 个命名比较全部完成并为真：

- S0—S5：六个 checkpoint 的完整 canonical State bytes 与原封存目标摘要及字节比较。
- C0：正序与逆序末态 canonical bytes 相等。
- C1：初态前后以及准入前原初态字节相等。
- M0—M3：从完整末态投影四条保留 Addition，与五次准入中的对应消息字节比较。
- M4：从撤销末态投影 Removal，与原撤销消息字节比较。

M0—M4 的方法是 state_projection，binary encode/decode 均为 0。独立审阅核对了全部原比较记录及对应源码；另对两份保留的最终 State 与原 expected 文件直接进行了不解析内容的逐字节比较。没有再次执行这些投影，也不把原执行记录审阅声称为十三项数学计算重跑。[E01、E03、E04]

最终完整状态身份：

| 输出 | 字节 | SHA256 |
|---|---:|---|
| forward | 800573 | 20c6d2a24fcf521ceb0fb07d9adfface375ccb26d3f586ff81ce474b5db41d18 |
| withdrawal | 790089 | 37a8cfebb14d6aef47639c26b58e65de62d93ac29da7dedcddb72d479ad7cdd9 |

以上仅公开身份；State 内容不在公开发布包中。[E01–E04]

## 2. 成本应按范围阅读

| 成本范围 | wall 秒 | CPU 秒 | RSS |
|---|---:|---:|---|
| 原实际完整 child | 6.999198671 | 6.902526000 | wait4 峰值 70568 KiB |
| child 内部记录区间 | 6.727255742 | 6.651553258 | 内部采样峰值 70568 KiB |
| 实际 operator 整段 | 7.048045061 | operator 自身 0.356818922 | 不与 child 峰值相加 |
| 31 次公开 API 外层区间合计 | 5.851789218 | 5.810375833 | 无独立 API RSS |

完整 child 包含该进程的启动、读取、准入、重建、导出、比较和最终输出写入。内部区间止于最后的绑定扫描，不含启动及最终 audit/public/seal 序列化。operator wall 已包含等待 child；不能再加上 child wall。operator 自身 CPU 加完整 child CPU 为 7.259344922 秒，其范围仍不包含 operator 最后回执序列化。[E01、E02、E04]

| API 类别 | wall 秒 | CPU 秒 |
|---|---:|---:|
| admit_message，5 次 | 1.668127222 | 1.646032774 |
| admit_state，1 次 | 0.057502060 | 0.055973208 |
| apply，12 次 | 3.294676001 | 3.286140310 |
| export，10 次 | 0.800203955 | 0.791995146 |
| open，1 次 | 0.000872643 | 0.002928069 |
| usage，1 次 | 0.000856440 | 0.000000000 |
| close，1 次 | 0.029550897 | 0.027306326 |

9 个变化 apply 的合计 wall 为 3.294559890 秒、CPU 为 3.286140310 秒。这是整个变化 apply 的外层成本，包含句柄核验、记录复制与真实 assemble，不能当成单独 assembler 本体的隔离计时。3 个重复 apply 合计 wall 为 0.000116111 秒，记录的 CPU 差值为 0.0。后者不是“没有执行工作”：它们仍分别有 4、6、4 个完成的 wrapper units。[E01、E03、E04]

本次主要 API CPU 仍在变化 apply、消息准入和 export。历史原 strict API 的 12 apply CPU 为 10.461276729 秒，只是旧环境的一次历史参考。本次没有重跑比较组、配对测量或重复性能抽样，不报告稳定速度倍数，也不把旧 binary 通信压缩纳入收益。[E01、E04、E08]

Arena usage 记录 states=10、additions=4、removals=1、payload_cache_bytes=595915、state_byte_charge=5204308、empty_registered=false。这些是逻辑保留记录与收费，不是实际 heap、整树峰值内存或网络传输字节。[E01、E04]

child 原包装器限制为单 CPU affinity、AS 512 MiB、CPU 180/181 秒、wall 180 秒、每文件 8 MiB。这里依据被冻结包装器设置与终态记录，不声称另有独立 cgroup 观测。完整逻辑/物理 I/O 未测：显式受控读取 child 为 127/127 次、9836435 B；operator 为 99/99 次、3567189 B。这些读取数包含重复扫描，排除隐式 import I/O 与物理存储/缓存流量。[E01、E02、E04、E08]

## 3. 资格失败与修复必须保留

| 新 adapter 资格 | 结果 | 完整 qualifier child wall 秒 | 完整 child tree CPU 秒 | wait4 RSS KiB | operator 自身 CPU 秒 |
|---|---|---:|---:|---:|---:|
| V1 首次 | 7/8，exit 1 | 0.713476242 | 0.584055000 | 23156 | 0.042169661 |
| V2 独立副本 | 8/8，exit 0 | 0.858149377 | 0.761521000 | 23152 | 0.070298011 |

V1 唯一失败项是 pinned_profile_and_capacity，错误为 KeyError: 'file_reads_completed'。被测 cap+1 读取已经返回并收费 5 字节，随后按上限拒绝；未完成的读取自然没有生成 completed 字段。测试直接访问不存在的键而失败。V2 只把该测试观察改为缺失视为零，输入 profile 的 qualified-copy 路径改指独立 V2 副本；没有改变生产读取门、容量、数学核心或允许条件。[E05–E07]

两轮各有两个真实的负向 CLI 子进程，均正常得到预期 exit 1。它们是对应 qualifier child tree 的子集，其 CPU 不能在完整 tree CPU 之外再加一次。两轮的 mock API 成本也不能充作真实 Arena 性能。两轮真实 Arena、实际私有输入解析、模型、优化器、NPZ 和旧资格套件重跑均为 0。[E05、E06]

两轮 qualifier child tree CPU 合计 1.345576 秒。两轮新资格与这一次 actual 的完整 child tree CPU 合计 8.248102 秒；再加三份 operator 自身记录的 CPU，合计 8.717388594 秒。该合计包含首次失败，排除各 operator 最后回执序列化、前期恢复/准备及本次独立审阅。三段 operator wall 的算术合计为 8.697409 秒，它不是包含任务间隙的连续日历时长。[E02、E04–E06]

ACTUAL_FREEZE_V1.json 中 qualification.attempts=1 是当前 V2 版本的单次资格门快照；全历史仍是两次尝试、一次失败。原准备文档中的 prepared/actual_not_started 是不可变前置记录，完成状态由本次实际 public/operator/seal 给出，不回写旧快照。[E01、E02、E07、E09]

## 4. 字节绑定与复核方法

实际 child 的 60 个 binding keys 对应 57 个不同 pathname。三组别名分别是旧 wrapper source manifest、旧 CONTROLS 和旧 operator 的来源角色与 source 角色；不是 60 个不同文件。operator 另核对 45 个来源、资格与协议绑定项。原 before/after、私有 audit、公开投影和本次现存字节全部一致，未见缺失、变化或绑定错误。[E01–E04]

本次独立脚本没有使用项目内的校验函数：只用标准库读取 JSON、聚合计数、比较原始字节与 SHA、核 source/public 投影，并检查原记录中的成本算术。13 项命名比较的语义靠原操作源码与封存 trace 对应；两份最终 State 额外做原始字节比对。四份原私有输入及最终 State 只以不解析的字节用于身份和等值核对，不输出其内容。私有 audit 则被解析以核对 31 个完整 API trace 与其中的重建计数。[E03、E04]

独立脚本自身记录 wall 0.206429286 秒、CPU 0.172244492 秒、峰值 RSS 22328 KiB，范围止于最终审阅 JSON 写入前，不包含前面的人工静态阅读或后续打包；不能并入原 actual 的 6.902526 秒 CPU。该次审阅没有新 Arena/ledger、优化器、模型、NPZ 或资格调用。[E04]

## 5. 能得到的结论与尚未覆盖的范围

本次证据支持：在固定 Context 和可信串行调用条件下，一次完成消息/初态准入后，以不可变句柄执行原消息序列，能保留正逆序一致、永久撤销、重复幂等与初态不变的既有语义。重复路径实际返回原父句柄并避免 legacy 重建；变化路径仍做原 assemble，导出仍做 canonical 编码。[E01、E03、E04]

这里的句柄有同 Arena 的 owner/slot 身份，适用范围是 trusted serial same-process。它不是对恶意同进程代码的安全沙箱，也没有证明 wrapper 与旧 strict API 的所有预算拒绝行为等价。新实际没有物理网络实验、binary codec、跨机调度、模型 forward、权重构造或优化器调用。[E01、E04、E08]

“有用的同进程已验证记录复用”已获得本实例实测；“完整高效去中心化训练”“任意 parent/basis 的提案合并”与“稳定端到端性能提升”仍需各自的来源、协议和实际证据，不能从这 31 次调用外推。

## 6. 发布分离

公开包保留 V2 源码、协议、freeze/root review，V1 失败与 V2 成功的公开资格投影及原记录身份，实际 public/seal/operator，以及本报告、独立审阅源码和机器结果。公开资格投影明确标示其由哪份原始字节产生，保留每组成功/失败、异常、成本和 source SHA，不伪装成原始 CONTROLS 文件。

完整 API trace、私有 State、原私有输入、原始资格全记录/fixtures/日志及来源恢复文件进入另一个私有包。公开 manifest 逐文件列出精确 SHA 和用途，并列出被省略的原绑定文件及其公开替代件。只有 root 负责后续 Git tree/commit/ref；本审阅未发布 Git。

## 证据身份

| 编号 | 原件或审阅记录 | 字节 | SHA256 |
|---|---|---:|---|
| E01 | actual HANDLE_PUBLIC_RESULTS.json | 119822 | 683e7e11979287c61ac84fd1c7bec102467b5d9438ee3243df1aef72441d3433 |
| E02 | actual HANDLE_OPERATOR_RECEIPT.json | 55909 | 43629eacea4f0481e79891d6cd3ea74c5331cd6d68ef57068beb5513a8c0ed15 |
| E03 | 原私有 HANDLE_AUDIT.private.json；仅身份公开 | 163343 | 58e4eb55224ff0d82223d5c412d9e3a010529429ce86de7735a91eab71a92a7e |
| E04 | HANDLE_ACTUAL_INDEPENDENT_REVIEW_V1.json | 47587 | 51ef1091401401d5889fa3f41c07f5c9b574f662f7439d7c31857965eeeadb18 |
| E05 | V1 原 ADAPTER_CONTROLS.json；公开投影另列 | 103902 | bcb9ec7d31663a2312ad099616f7a292d28a14d256d9d0f2ae023de8da75912d |
| E06 | V2 原 ADAPTER_CONTROLS.json；公开投影另列 | 104444 | 69042801ced645045804a978bd56a56837e6802524f542941211ed9027437756 |
| E07 | QUALIFICATION_REVISION_V2.json | 1041 | 7a593db5c029fff70d7968e49741432867a6a3b2e0803a053ddccef26b2fc5a8 |
| E08 | READONLY_ACTUAL_PROTOCOL_V1_ZH.md | 6362 | 其完整 SHA 与相关源码读取范围见 E04 和来源索引 |
| E09 | ACTUAL_FREEZE_V1.json | 13590 | af0fe716513ce7cb4648360d4e89520e831c237c8fdadeb44da1bb5773c73e89 |

READ_EVIDENCE_IDENTITIES_V1.json（29008 B，SHA7386dbb2101148f33545bf94e4c5b122f9ca602aa61252482a2091ba39ad5cfc）记录实际只读证据及其摘要。它区分语义源码审阅与仅字节身份核对，不把目录枚举或哈希清单称为全源码语义审计。独立脚本 SHA 为 ace6e511c76a591db9e51e4ea97d731d95abbb592138fe02b605344a365d25b9，433 行，未引用或执行项目数学模块。

