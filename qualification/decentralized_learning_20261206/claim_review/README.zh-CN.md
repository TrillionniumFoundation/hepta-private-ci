# 本轮结论核验：哪些边界已经验证，哪些仍未闭合

**不能声称全部 blocker 已闭合。** 本轮完成了两处候选产品修复、具体运行入口审计和可复现的有限模型实验。候选尚未合入两个仓库的 main，普通启动仍没有完整的真实轨迹学习接线；跨用户实际采用、真实网络规模化、效用奖励和共识资格也没有由这些结果证明。

本页不创建新的运行 schema、授权或完成声明。它只对已发布代码、实测证据和 GitHub 只读状态进行核对，没有重新触发 CI、模型训练或模型评估。

用户随后明确真实接入对象为 **hepta，设备 x230**。实际部署盘点和接线工作正在继续。本页记录此前固定源码及运行证据的边界，不把尚未检查的 x230 部署资源判定为不存在，也不表示任务结束。

## 实际远端状态

观察时间为 **2026-12-06 05:54:55 America/New_York（10:54:55 UTC）**。这是固定快照，后续状态以新的 GitHub 读取为准；完整字段与检查列表保存在 `REMOTE_OBSERVATION.json`。

| 仓库 | 当前 main | 本轮 PR 最新 head | PR 实际状态与基线 |
| --- | --- | --- | --- |
| Trillionnium-Chain | `59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88` | [#1070](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1070)，`f8b0bdc8d51aed373884e3d4656b55c000efd3c2` | open、未合并；45 checks 为 1 success、44 queued；base 为 `36827a4cc7a36c8202de453a3b849f44d10e6f35` 的前置集成分支 |
| hepta-private-ci | `494689d10dde0883f9140b9ed6c42f1c97833fac` | [#8053](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8053)，`9c0dd24a40723fb1b4529530eb35d4c2bf11928f` | open、未合并；1 check queued；base 为 `8f3ad9ed419dd9017fdf13c117a752649bfd8ead` 的前置集成分支 |

两个 main 均显示 protected；两个 PR 显示 `mergeable=true`、`mergeable_state=unstable`。`mergeable=true` 不能改写为已合并、CI 全绿或已经成为用户默认运行版本。

9c0dd24 的 parent 是 4bc24cc；独立 GitHub commit 读取确认仅增加 40 个 qualification 证据文件，没有 Rust 或 toolchain pin 变化。它没有新增普通产品学习接线。研究结果的完整发布点为 [734c689](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/734c689346d89ec507aa4f7bc588d7315e90b3fa/qualification/decentralized_learning_20261206)。

## 12 项状态表

“已修”只表示对应候选中的具体缺陷有修复和验证；不表示已经在 main 或生产启用。“已限定验证”只覆盖列出的模型、数据、代码和运行条件。

| 子系统 | 状态 | 现有证据与尚缺的具体条件 |
| --- | --- | --- |
| 1. Chain Circuit 时序、内部 verifier 与 per-Cell 限制组合 | **已修：候选范围** | #1070 合并原先分散的串行时间关系和 zero-internal-verifier 约束，并保留已有每 Cell cap。原实现六个测试方法出现 39 个预期断言失败；组合后 111 方法通过，root 独立复跑通过。它们核对已有证据、输入与拒绝边界，没有运行真实训练或支付。[证据](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/f8b0bdc8d51aed373884e3d4656b55c000efd3c2/evidence/circuit-composed-guards-20261206/README.md) |
| 2. Hepta Cell edge backend 结果保真 | **已修：候选范围** | #8053 的产品改动仅两个 Rust 文件：保持 Unavailable / Rejected / Indeterminate 原状态，外层保留 Indeterminate fencing。两项新增回归实际先红，修复后 neuron lib 424 项通过。不能据此声称所有 Cell 训练、跨进程运行或真实采用已经完成。[PR](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8053) |
| 3. 两仓集成、CI 与默认产品版本 | **未闭合** | 两个修复 PR 都未合并，而且都叠在前置集成分支上；最新 checks 仍有队列。需要前置分支及仓库既定合并门完成、精确整合树验证和实际版本交付。不能用本地定向测试替代尚未完成的 hosted checks。 |
| 4. 普通 daemon/worker 的学习运行入口 | **未闭合** | main 不构造 SharedTerminal bootstrap / product intuition host；canonical invocation provider 只有 trait、字段和 setter，没有实现或 caller。runtime handle 是进程内 mpsc，普通 worker 是独立可执行文件，现有 Agentd wire 没有该学习协议。需要真实 host composition 或受认证且可恢复的窄 IPC；增加空队列或一个 CLI 开关不能闭合。[调用链](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9c0dd24a40723fb1b4529530eb35d4c2bf11928f/qualification/terminal_runtime_ingress_20261206_dcd2/README.zh-CN.md) |
| 5. 原始用户轨迹、训练权限与 Observer | **未闭合** | 真实 NativeObservedTurn 只能由 live run 私有构造、默认 DENY_ALL，普通 worker 未启用；它不提供完整隐藏推理、teacher 正确性、训练同意或 Replay grant。durable learning 还要求原 ProductionDecision、唯一原 LedgerWriter / witness、Memory 当前权限、artifact owner 和独立 Observer 签名。需要部署中的这些真实 owner/issuer 资源；旧 JSON、测试签名人或模型成功文字不能替代。[边界与资源](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9c0dd24a40723fb1b4529530eb35d4c2bf11928f/qualification/terminal_runtime_ingress_20261206_dcd2/README.zh-CN.md) |
| 6. 模型家族与生产依赖闭包 | **未闭合** | 当前 native 候选缺少 Chain Python 调用所需的 `scripts/cell_experiments` producer；独立旧分支的工程包不等于已集成 producer。Python coding_sft / routed Circuit、native tabular terminal、strict SourceSet head 也不是同一 artifact/runtime 家族。需要选择真实目标家族并完成其既有 owner 下的执行连接。72 个旧文件的历史兼容性测试没有代替这一步。[精确断点](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/f8b0bdc8d51aed373884e3d4656b55c000efd3c2/evidence/owner-bootstrap-boundaries-20261206/README.md) |
| 7. 跨用户 A→B→C 的效用、实际采用与 FinalUse | **未闭合** | 目前没有本轮真实用户 A 的合法训练、独立 B 实际采用及独立 C 保留能力的完整执行。tabular preview 仍为 DENY_ALL；final_use_binding 是另一个 effect owner 的义务，strict SourceSet ModelUpdate lease 明确不授予 publication/adoption/FinalUse。需要当前真实基准模型、冻结候选、独立新任务、实际采用回读和真实 effect grant。合成数据中的 A/B 是任务分支，不是真实用户。[owner 路径](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/f8b0bdc8d51aed373884e3d4656b55c000efd3c2/evidence/owner-bootstrap-boundaries-20261206/README.md) |
| 8. PoUW 奖励、Sybil 与共识资格 | **未闭合** | 原生 service operation 能记录执行/交付/支付，合法 NoUpdate 也可收服务费；这不等于独立学习增益或共识信用。当前 main 的 [consensus-mainline](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/config/consensus-mainline.json) 仍将 runtime/work qualification、testnet/release/production 标为 false；候选 [joint qualification](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/f8b0bdc8d51aed373884e3d4656b55c000efd3c2/config/pon/joint-consensus-qualification-v1.json) 仍为 HOLD_NO_GO，13 obligations 全 open，lifetime failure bound 为 null。需要独立需求/管理控制证据、完整资源/复用模型和对应的安全证明；签名 key 数不证明独立用户数量。 |
| 9. Neural Circuit 通信与保留能力 | **已限定验证** | 本轮 1,176 校准头先冻结，再完成 240 组 fresh。程序缓存组步幅 4 的逻辑载荷 960→240B/例，平均 ID/OOD MSE 比其步幅 1 低 7.58% / 3.49%；但仅 4/6 模板隐藏参数不变，任务 B 对自身步幅 1 仍有 ID1/6、OOD2/6 回退超过 .005。步幅 8 明显退化。需要真实多进程/WAN、延迟/丢包/重启、版本失效、资源容量和采用基准绑定验证；不能称四倍真实网络或训练提速。[完整结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/734c689346d89ec507aa4f7bc588d7315e90b3fa/qualification/decentralized_learning_20261206/communication_match_results/README.md) |
| 10. 权重编辑替代 BP 与训练时间优势 | **已限定验证** | 闭式 ridge/SVD 能在已冻结小型特征系统中拟合读出头，本轮匹配阶段没有新增 BP；但缓存 adjoint 候选继承父搜索的 102 backward 调用及成本。结果不能证明通用隐藏层训练、所有算子、完整基础模型或持续任务学习可由编辑全面替代 BP。需要同质量、同资源、同搜索与验证成本的代表性模型比较；不能把免费缓存或单次编辑耗时当整体训练优势。[协议与成本](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/89266015a2a99bfd76ed90f2460b6abf0d71d344/qualification/decentralized_learning_20261206/communication_match/PROTOCOL.md) |
| 11. HIA 的真实编译与训练能力 | **已限定验证** | 所审 HIA direct profile 有整数、buffer、borrow/effect、显式 trap，可用于有精确整数语义的受限协议/kernel；没有浮点/vector/tensor primitive。binary64 位串处理不是 FP ALU。未来 schema 测试漂移修复仅改测试，两个固定源上的单类各 3 项通过，未执行生成机器码，也不验证训练算法。当前主产品候选没有该独立 HIA 编译集成目录；需要明确 lowering、真实数据布局、完整 Cell 语义和运行测量。[精确 scope](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9c0dd24a40723fb1b4529530eb35d4c2bf11928f/qualification/hia_source_scope_20261206_dcd2/README.zh-CN.md) |
| 12. 自发组织、用户规模效应与新 foundation model | **未闭合** | 现有实验使用预设小型电路、少量模板和合成任务，没有证明拓扑/组织自主形成、用户增多时有效学习吞吐增长，也没有多 teacher 的广泛能力、负迁移/遗忘和持续泛化证据。需要真实分布的长期序列、足够独立用户/节点、冻结基准与预先指定比较。原目标仍是研究假设，不是已经产出的通用模型。 |

## 明确不能写成的结论

- “全部 blocker 已闭合”“两仓主分支已经实现并发布完整产品”“CI 已全绿”。
- “任意外部 agent 一接入，就已经自动获得合法轨迹、在线训练、跨用户采用和收益”。
- “服务回执、签名、支付成功或样例答对，已经证明独立 useful learning / 共识安全 / Sybil 抵抗”。
- “固定同一套隐藏权重在全部模板上无损四倍减频”“四倍 WAN 吞吐”“任务 B 全部保留”。
- “最新权重编辑已全面取代 BP，而且整体训练更快”“HIA 已直接提供 FP32/BF16/GPU tensor 训练后端”。
- “用户越多系统就会自发形成组织并综合所有大模型长处”。目前没有对应的规模化或能力证据。

同样，库存扫描、已物化的 6,583 个 Rust 文件和大量 tests 不等于对所有代码逐行完成形式化安全证明。实际执行时长应由原始起止回执支持，不能把多个 agent 的 CPU 时间相加当作连续墙钟时间，也不能在没有相应时段证据时声称已经连续运行 20 小时。

可准确报告的是：**具体候选缺陷已修；当前普通学习入口和授权/模型/采用断点已经定位；局部非 BP 读出校准及通信匹配取得有条件、可复算的结果，同时发现了明确保留能力和步幅边界。产品接线、真实跨用户效用和原目标的规模化假设仍需继续完成。**
