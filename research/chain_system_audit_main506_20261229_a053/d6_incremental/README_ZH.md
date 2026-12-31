# Trillionnium–Hepta：固定 d6 主线增量与执行资格复核

## 结论

Hepta 主分支在此前已审固定 5062087 之后前进 106 个提交；本增补固定到 d6c847e9944d7302d9ac47209a0a94bbf05a760e。新增成果主要是有限数学模型、Python 研究实现、实际结果归档和源码审阅记录。**核心 codex-rs 目录完全相同，新增研究记录没有自动变成普通 Agentd、真实 Owner、跨主机模型消费或完整 RSI 的实现。**

本增补保留此前 main506 审计、模型字节门五项实际结果、R1 分块读取实际结果及原 blocker 关闭条件。它将新增证据放到正确层次，不累加检查数作为系统完成百分比。Chain 固定身份仍为 660e56ddb933c9a30740599d86ea932d07dc6f5e。

文件名中的 20261231 沿用原仓库命名。状态由固定提交、具体输入和原终态确定，不由目录日期或实验挂钟长度推定。

## 1. 完整差量覆盖

| 项目 | 固定事实 |
|---|---|
| 基线 / 当前提交 | 5062087888e095631bcf48bd84d299dbfef5f3e9 / d6c847e9944d7302d9ac47209a0a94bbf05a760e |
| 基线 / 当前树 | e45c7ad3e875e8dc666b787170792b11f9b008c1 / 564720f4a544dbc85c5f768af24ebcf6e4c53f02 |
| ancestry | ahead 106；behind 0 |
| 全部变化 leaf | 707：702 新增、5 修改、0 删除 |
| 目录分布 | research 688；tools 19 |
| codex-rs | 树 443a429225a61ac637260b16b45f29b375b0b4b4，完全不变 |
| 其余根目录 | 两端各 56 项；仅 research、tools 变化 |
| 重点证据正文 | 37 份完整文本，463,976 bytes；身份见 EVIDENCE_SCOPE.json |

GitHub compare 的文件列表达到 300 项上限，因此不能用它证明全量覆盖。本次沿固定根树比较不同子树，使用明确 truncated=false 的完整子树响应，跳过相同子树，生成三个 CSV，共 707 行。路径及 blob 全覆盖不等于对 707 文件每一行都做了语义证明。重点审阅的是方法合同、真实结果与终态、准入和普通消费路径；大结果 JSON 逐字段核对所用计数和范围，没有重新求解其科学结果。

## 2. 新进入固定主线的实际结果

| 分支 | 原始执行或保存证据 | 可支持的有限结论 | 仍需区分 |
|---|---|---|---|
| 有限剩余观察次数 | 53 heads、536 rows；6328/6328 checks；原 terminal exit 0 | H=0/1/3/6 的有限观察 Bellman 状态、保存/恢复及精确 rebase | 64 是输入帽，不是全部 H 已验证；H=6 未穷举全部策略；0 Owner/native/provider |
| 任意先验 exact rebase | 121 cases、2357 checks；原 terminal exit 0；完整原 ZIP 保存记录 | 原 counterfactual continuation 到新 head 的有限精确映射 | 新 head load 发生于同一 Python 过程，不代表 OS 冷恢复或真实 Owner 状态迁移 |
| finite utility15 | 15 heads、44 rows、166 Q；60 个新 dense Fraction 参照、16 个旧残差检查 | 固定二元隐状态、条件 IID 通道、有限终端效用和费用变换 | 13 个编译加 2 个 stored-Q 变换；目标变换不是同目标收益；0 自然任务/native/Owner |
| arbitrary prior13 | 13 heads、70 rows；448 个新 dense systems、128 个旧保存参照复用 | 有限 rational 参数域的独立核对 | 128 不是重新执行；13 次恢复不是 13 次冷 OS 启动 |
| M20 | 20 公开调用，10 返回、10 预期拒绝；11 点、5 备份、53 个保存参考数 | 固定联合情景、费用和目标下的有限 P256 控制求解 | P10 仅 RESERVATION_LIMIT，lower/gap/selected policy 仍为空；0 真实 decoder/训练 |
| TV24 | 24 调用，10 返回、14 拒绝；10 独立 reference；2501 active-set groups、45 batches、510 moves | 冻结有限 CDF、误差和原件保留资格 | 0 模型/训练/native；全局耦合行极值、自然校准和自然净效用仍未知 |
| two-moment / TV104 | 两组各 8 个原普通 Python 测试实际通过，分别完整 32-member ZIP | 各自有限统计核和宽分母适配器的功能正确性 | 51/21 API 位置及 4/266 原语是源码计划计数，不是新动态计量；非普通 Hepta Owner 端到端 |
| R17 | 原科学 driver exit 0，45 vectors、36 Robin 比较、6 控制、14 预期域拒绝 | 固定实轴算子的实际数值结果已存在 | 全归档收集仍不完整；公开 JSON 是改路径投影，并非原 RESULTS.json 的同字节替代 |

有限观察证据：[结果说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d6c847e9944d7302d9ac47209a0a94bbf05a760e/research/hcsn_binary_stopping_field_20261231/FINITE_OBSERVATION_RESULTS_ZH.md)、[原终态](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d6c847e9944d7302d9ac47209a0a94bbf05a760e/research/hcsn_binary_stopping_field_20261231/finite_observation_qualification/EXECUTION_TERMINAL.json)、[原件读回](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d6c847e9944d7302d9ac47209a0a94bbf05a760e/research/hcsn_binary_stopping_field_20261231/finite_observation_qualification/ROOT_RAW_READBACK.json)。

Exact rebase：[原结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d6c847e9944d7302d9ac47209a0a94bbf05a760e/research/hcsn_binary_stopping_field_20261231/rebase_qualification/RESULT.json)、[终态](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d6c847e9944d7302d9ac47209a0a94bbf05a760e/research/hcsn_binary_stopping_field_20261231/rebase_qualification/EXECUTION_TERMINAL.json)、[归档身份](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d6c847e9944d7302d9ac47209a0a94bbf05a760e/research/hcsn_binary_stopping_field_20261231/rebase_qualification/RAW_ARCHIVE_CHECK.json)。Utility 与 prior：[utility15 资格](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d6c847e9944d7302d9ac47209a0a94bbf05a760e/research/hcsn_finite_utility_stopping_20261231/QUALIFICATION.json)、[prior13 结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d6c847e9944d7302d9ac47209a0a94bbf05a760e/research/hcsn_arbitrary_prior_stopping_20261231/qualification01/RESULT.json)。

NDU 实际接受：[M20](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d6c847e9944d7302d9ac47209a0a94bbf05a760e/research/ndu_portfolio_continuation_20261229/multimodal20_actual_v1/reviews/ROOT_ACTUAL_ACCEPTANCE_V1.json)、[TV24](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d6c847e9944d7302d9ac47209a0a94bbf05a760e/research/ndu_portfolio_continuation_20261229/tv24_actual_v1/reviews/ROOT_ACTUAL_ACCEPTANCE_V1.json)、[两组普通核](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d6c847e9944d7302d9ac47209a0a94bbf05a760e/research/ndu_portfolio_continuation_20261229/ordinary_two_moment_tv104_actual_v1/reviews/ROOT_ACTUAL_ACCEPTANCE_V1.json)。

6328、2357、3919、740 等计数来自不同种类的资格或保存证据检查；不能相加成模型调用、真实任务成功数或生产测试数。本增补只读与比较已有原件，新增科学调用为 0。此前本任务实际完成的五项模型字节门仍有单独原件和执行身份，不混入本表。

## 3. 当前 CI 与历史 overlay 资格错配

当前 d6 的 push 运行 53053072492（postmerge-ci）和 53053072501（blocking-ci）均为 completed/cancelled。取消不等于测试通过，也不能用较早绿色结果代替。

[Phase4 Stage1 原 checkpoint](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d6c847e9944d7302d9ac47209a0a94bbf05a760e/research/cell_system_review_20261231/PHASE4_STAGE1_VALIDATION_CHECKPOINT.json) 明确绑定 5a39f8609ba5156515c840f826b86f1e5830f970 加 15 个源文件 overlay，平台 aarch64-apple-darwin、rustc 1.96.0。它保留 723 个已执行测试中的 722 pass / 1 fail，另 1 skip 不在 723 内；一个 flaky case 已计入 722。后续 focused recovery 的 1 pass 和 ignored growth 的 1 pass 各自独立，不能改写为一次 723/723 通过。

本次把其全部 15 个源身份和 4 个构建身份与固定 d6 比较：

- 15 源文件中，9 个当前同路径文件 SHA256 不同，另 6 个路径不存在；0 个精确相同。
- 6 个缺失路径同时由固定-ref 404 和三个完整父目录确认，目录分别含 70、143、45 项。
- Cargo.toml、nextest.toml、justfile 三项相同；Cargo.lock 不同。
- 完整逐文件结果在 PHASE4_SOURCE_COMPARISON.json。由此，历史运行不能为当前 main 或本轮新 Owner 候选提供编译/测试通过资格。

历史 growth 记录仍有参考价值：64 到 4096 records 的 append p50 约 7.8 ms；reopen 从 4.80925 ms 增至 602.443833 ms。它属于那个有限 overlay 的本地持久日志测试，没有记录 RSS、CPU ticks，也不是 Chain TPS、跨主机确认延迟或生产吞吐。源不一致时不能把曲线直接移植到当前实现。

[Stage10 审阅](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d6c847e9944d7302d9ac47209a0a94bbf05a760e/research/cell_system_review_20261231/STAGE10_COMPILE_BOUNDARY_REVIEW_ZH.md) 是另一个固定 PR 候选的静态编译边界检查，Rust 执行次数为 0；同样不填补当前 Linux 编译门。

## 4. 真正影响模型版本与 Owner 接入的约束

有限观察实验已经给出精确反例：H=3、初始 posterior=1/2，先收到正观察再收到负观察后，posterior 又为 1/2，但剩余配额为 1、已付费用为 1/32。此时继续价值是 47/64，而不是重置到 H=3 后的 413/512。错误重置平白增加 37/512 的条件价值。

因此，Cell 的有效状态至少要将后验、剩余配额、历史已付成本和当前模型/目标/观察律身份连在一起。数学 rebase 可以保持一个给定状态的 continuation；它无法判断调用者是否重放了另一个本来合法的旧 row。这个判断仍需原 Owner 的当前状态、原已执行事件与提交顺序。具体命题和接口义务在 STATE_CONTINUATION_PROOF_ZH.md。

本次 Owner 双时间域候选在原 ProcessBootstrap、原 mailbox 和原 learning writer 中增加条件式 PrepareSelection；它保持原 Freeze evidence 和历史前缀，不另造 writer。该候选仍为 SOURCE_ONLY，当前真实微秒 CURRENT/floor 适配器及独立 Generator/Evaluator/Observer 输入尚缺；其 5 个测试是定义，实际 Rust 执行仍为 0。µs/ms 时间桥与有限观察配额是两个独立合同，不能互相替代。

## 5. 新理论与普通控制入口的距离

[控制架构](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d6c847e9944d7302d9ac47209a0a94bbf05a760e/research/ndu_portfolio_continuation_20261229/CONTROL_ARCHITECTURE_V2_ZH.md) 与 [NDU V5 增量审阅](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d6c847e9944d7302d9ac47209a0a94bbf05a760e/research/cell_system_review_20261231/NDU_V5_GAP_SOURCE_REVIEW_ZH.md) 明确区分三种 NDU 时间目标、完整联合后继律、偏好尺度、资源份额和随机动作概率。普通 Cell 仍由合法候选中的激活值选择 one-hot 输出；ndu_snapshot_digest 本身不是 M20 或一般 NDU 求解调用。

Gap22 保存的是 45 份 source acceptance 与元数据原件；计划 22 次候选、8 次参考尚不构成实际执行。P256→Q32 与 NDU→MP1 的源码接受也不能代替编译、真实后继 ACK 和实际 owner 采用。架构汇总中 TV24 尚待执行的旧句，以本增补核到的固定 TV24 实际接受为准；Gap22 仍保持未执行。

[多通道参数场理论](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d6c847e9944d7302d9ac47209a0a94bbf05a760e/research/hcsn_multi_observation_parameter_field_20261231/THEORY_ZH.md) 及其 [独立数学审阅](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d6c847e9944d7302d9ac47209a0a94bbf05a760e/research/hcsn_multi_observation_parameter_field_20261231/INDEPENDENT_REVIEW_ZH.md) 给出已知二元静态隐藏态、条件 IID 通道和正费用下的有限策略及缓存算子条件。它改变可选观察通道，需要新的实现、完整通道状态及预算资格，不能继承 utility15 单通道执行结果。

[FBSDE 接入决定](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d6c847e9944d7302d9ac47209a0a94bbf05a760e/research/hcsn_fbsde_review_20261231/FBSDE_RECONSTRUCTION_REVIEW_ZH.md) 支持在已确定模型与目标内使用控制、边值和后向表示；该文也保留一般 coupled FBSDE 的适定性条件及反例。解析表示不提供未知观察律、自然 encoder 校准或免费的训练替代。R19 的新 exact readout 仍是理论和源码层次，没有新的数值执行资格。

## 6. 未知资源必须保持原身份

R17 应从旧“仅计划”更新为“科学 driver 有实际结果、整体交付资格仍待闭合”。[执行回执](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d6c847e9944d7302d9ac47209a0a94bbf05a760e/tools/hcsn/state_clock_transform_20261231_r17/results_rog/SCIENTIFIC_EXECUTION_RECEIPT.json) 与 [收集进度](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d6c847e9944d7302d9ac47209a0a94bbf05a760e/tools/hcsn/state_clock_transform_20261231_r17/results_rog/COLLECTION_PROGRESS.json) 记录：原 RESULTS.json 为 40,682 bytes；公开投影 52,494 bytes 不同；原归档已收 65,536 / 78,209 bytes，14 个 member 校验尚待完成。后续零科学调用 collector 为 launch_unknown。没有重投 collector 或科学请求。

另一项 arbitrary-prior Colab 请求的 [CLOUD_STATUS](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d6c847e9944d7302d9ac47209a0a94bbf05a760e/research/hcsn_arbitrary_prior_20261231/CLOUD_STATUS.json) 仍显示 EXECUTE 已发送后失联，allocation/execution/release 未知。它与本任务原 d6274ae5-16fd-4f44-bc77-5d26193f0a6a 是不同请求；任意其他成功释放记录均不能替它销账。新增 Natural46 状态也不替换这些身份。

本轮再次只读检查执行资源：本地 executor 502、hepta-runtime host discovery 404 tunnel_client_not_seen，未启动新计算。新科学、Native、Owner 和 Provider 调用均为 0；未知旧任务、B05 原 first-write-unknown、P2P 原 launch_unknown 保持原状。

## 7. 对原目标的影响与可执行顺序

本增量改善 B01/B02 的证据与最新进度定位，并为 B09、B10、B13、B18、B26、B28、B29 提供更具体的接口和模型条件。它没有把真实自然收益、多运营商保管/发现、当前 Owner 采用、跨仓实际消费、全链 PQC 互操作和最终确认资格标为已闭合。

当前顺序是：完成已冻结源码复核；在可用且身份明确的执行器上验证新候选；为原 Owner 取得真实输入和当前信任来源；固定同任务、同预算及完整成本评估新模型；最后验证真实多运营商权重保管、发现和消费。任何当前状态推进都应附原件、源身份和失败记录。原 31 项 ID、能力与关闭条件保持不变。
