# 最新 8c4 主线与共享 writer／历史查询候选：V37 增量审阅

## 结论

固定 Hepta 主线 8c4c8d6e303f4719ed45c0d0488b3c36fdcac799，Chain 主线 660e56ddb933c9a30740599d86ea932d07dc6f5e。Hepta 相对 0e2f721417fa36c4d312da55ccd79fbf43cc45a3 向前 79 个提交；全量路径差分为 894 项，其中新增 891、修改 3、删除 0。所有变化都在 research。codex-rs、tools、.github、AGENTS 的原树或正文身份未变，生产核心 codex-rs 树仍为 443a429225a61ac637260b16b45f29b375b0b4b4。

项目有详细开发和研究材料，新增有限数值结果、HCSN 时钟接口分析及 ACK 恢复设计值得吸收。当前材料仍不能支持“去中心化 Hepta 持续演化生产闭环已经完成”。研究方法、已保存的有限运行、源码候选、普通 Owner 接线、自然质量收益和多运营商验收继续分列。原 31 项 blocker 的能力与关闭条件保持。

本轮另完成两份实际源码候选的 root 静态审阅：共享 writer 的生产增量 +64/-18；历史 RetrievalAssignment 只读查询的生产增量 +60/-0。二者分别附六组、四组测试稿，原工程门尚未运行。没有以源码存在代替编译或测试通过。

## 1. 最新版本与审阅覆盖

GitHub compare 初次只返回 300 个文件，不能当作全量。随后逐层比较两个完整 root tree（各 56 项、truncated=false），再沿实际变化的 research 子树下探；NDU 大递归读取两次连接中断后改为浅树定位和小子树读取，最终枚举 894 个完整叶路径。附件 LATEST_8C4_CHANGED_PATHS.csv 保留前后 Git blob、模式、长度及新增/修改状态。

路径完整不等于正文全量语义审阅。本轮固定取得 17 份最新文档/索引/验收文本，共 206850 字节；各份范围在 LATEST_8C4_SOURCE_SCOPE.json 单列。CONTROL_ARCHITECTURE 全文 369 行、ACK 恢复说明、H36 I/S quality 的方法与接口文档已逐段读完。HCSN clock packet 的七份内嵌全文共 38,956 字节全部核 pin，其中三份关键当前文本全文语义审阅。普通结果 acceptance 只读取声明范围的状态、执行和剩余条件，未把所有历史日志或 ZIP 重新计算写成自己的实际实验。

按 exact head 查询的 workflow 集合此次为空。该结果不证明本提交 CI 通过，也不覆盖旧资格失败、取消或无结果状态。固定内容可追溯至 [8c4 源码树](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/8c4c8d6e303f4719ed45c0d0488b3c36fdcac799)。

## 2. 有限 NDU 数值结果与真实质量仍须分开

[控制架构文档](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8c4c8d6e303f4719ed45c0d0488b3c36fdcac799/research/ndu_portfolio_continuation_20261229/CONTROL_ARCHITECTURE_V2_ZH.md) 保存的普通有限测试记录包括 Leaf 9、Q32 10、DAG 8、TV104-DAG 10、Frozen-family 6 项。它们对应各自冻结的有限输入、预算和原观察，不能相加成为生产验收比例。Frozen-family 的保存记录包括原工具 exit 0、约 0.502 秒工具时长、约 0.148 秒科学阶段和六个具体测试；其他包也分别有自己的 readback 限定。这里报告的是已保存记录，本轮没有再执行。

Approximate-inner-gap 资格包保存 22 次文档调用、8 次返回和 14 次预期拒绝，8 次参考计算；相关计数为 829/824 primitives、1683/1681 checkpoints、2340 reference steps、62 events。这些支持声明范围内有限算术和拒绝路径的分析，不证明自然数据法则已校准，也不提供吞吐基准。

Rectangular 下层 9 项与 bridge 11 项仍是测试准备稿，实际为 0。原粗粒度最坏预算 104,373,208 超过 100,000,000 上限，不能通过扩大上限或仅报成功前缀来声称所有 257 节点可完成。应保留原拒绝与预算含义。

同一控制文档存在两处过时进度描述：§5.1 与 §6.1 仍把 TV104 宽律的消费接入列为未提供/待办，而 §5.2 已记录有限 TV104-DAG 消费者与十项普通测试。这应修订成“有限宽律消费者已有保存资格；真实 producer、普通 Owner 接线、worst-law 及自然校准仍开放”。本审计记录这个冲突，未直接改写上游 main 文档或覆盖原记录。

## 3. 新 H36 I/S quality 方案的条件

[方法](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8c4c8d6e303f4719ed45c0d0488b3c36fdcac799/research/ndu_portfolio_continuation_20261229/natural_inputs/h36_is_quality_replay_v1/source_v1/METHOD_V1_ZH.md) 与 [接口验证](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8c4c8d6e303f4719ed45c0d0488b3c36fdcac799/research/ndu_portfolio_continuation_20261229/natural_inputs/h36_is_quality_replay_v1/source_v1/INTERFACE_AND_VALIDATION_V1_ZH.md) 是离线质量 replay 方案，状态为 SOURCE_ACCEPTED_PENDING_ORDINARY_AND_ACTUAL_INTEGRATION。十二项普通测试计划均未运行，capture、model、native、training 实际亦为 0。

图像使用按 784 归一化的 MSE；语音使用按 4n 归一化的有界 MSE。F32 输入按精确分数处理，最终单次向上舍入；在缩放 S=10^10 的合同内保留 G-1/S < G_S <= G 的声明方向。非扩张常数等前件必须由对应实际 decoder 与输入证明，不能从“已知 metadata”推出质量界或零成本。

真实 capture 必须来自原未确认 outbox 的完整身份。缺少 decoder、原 context、输入或执行回执时，不允许用重放猜测替代丢失事实。原自然输入路线的 46 项实际仍为 0；文档所记 Colab busy、不是 task-owned、局部 Torch 缺失只是当时观察，不是本轮新的资源可用事实。

因此 B08/B09/B29 的核心缺口仍是同任务、同信息集、独立 holdout、完整成本下的可重复质量与净收益。有限选择器正确性不单独解决这个问题。

## 4. HCSN 时钟接口对模型范围的约束

[七文本审阅包](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8c4c8d6e303f4719ed45c0d0488b3c36fdcac799/research/ndu_portfolio_continuation_20261229/hcsn_clock_ndu_interface_v2/COMPLETE_REVIEW_PACKET_V2.json) 明确区分当前 leased Stem、ClockOrgan fixture 与 HIA kernel。

当前 Stem 是 32 维数值输入、两层宽 64、28 维 readout，包含 37,380 个 F32 与 30 个 F64 参数；连续状态计数 316=2×2×64+4×15，另有 core ID、cursor、time 和 receipt。不能因输出 family 标签便称其为已完成的语义 foundation model。

elapsed=0 仍执行完整 step 并改变 cursor/内部时间。elapsed-theta 路径采用新 boundary 投影，把末层前四维广播到十五个 mode；它与在旧 boundary 下单纯等待不同。原 NDU WAIT 语义和成本应按真实状态转移接线。

新增 readout 编辑的范数和 finite 检查是局部 F32 编辑约束；未改变 forward。在同一 runtime 的相同 F32 readout 可能是 no-op，但源或 runtime 变化后旧 NPZ 不自动继承资格。保存的 ClockOrgan 116 步对应两个 520-F32 Cell，不能写成 37,380 参数 Stem 已运行 116 步。

HIA 当前覆盖 affine kernel；Python/NumPy 的 exp、matmul、readout 与 SQLite 持久化仍在路径中。同一条件 Owner 事务也不自动成为跨 Owner、跨设备原子提交。正文下游原十一份源及 116 步日志本轮未重新运行或全部重新读回。

## 5. 共享 writer 候选已完成源码审阅

[完整候选](https://chatgpt.com/space/page_3a38c9f37ef48191b346a32a1ef591a4) 含十七份全文、198,301 字节；[原三十九份来源](https://chatgpt.com/space/page_0dc05b3b44bc81919ae1affcba58d654) 共 653,187 字节。root 已逐份重新核 byte/SHA，按完整 patch 对六份固定原件重建候选全文完全一致。

实际生产变化三处：retrieval sink 持有原 IntuitionPolicyLearningSink 的共享 Arc；bootstrap 严格核原 Agentd identity 和 Arc::ptr_eq；config 只在显式 shared profile、current provider 和 process bootstrap 齐备时接入。原 standalone 构造、旧互斥配置路径、事件构造及原 writer/witness 身份保留。

完整改动 +506/-41；生产部分 +64/-18。六个新增测试稿覆盖同一 writer 的历史幂等与冲突、poison、真实只读 witness 失败、完整 context/decision 路径、冷重开、配置与 owner/generation 错配。八个原带测试属性的测试函数保留；原十三个命名函数中包含 helper，不能误报十三个旧测试。

root 与独立同行在声明的源码范围未见新的确定阻断。测试中的 current provider 是显式 fixture，冷重开是同进程正常关闭后重开；没有普通 CLI、真实模型消费或跨进程崩溃验收。原 just fmt 与 just test -p codex-hepta-agentd 仍待执行，当前格式化、编译、测试、Owner/Provider 实际均为 0。

## 6. 历史查询候选已完成 root 增量审阅

[完整 V1R1 候选](https://chatgpt.com/space/page_09b613d0c8808191b09d0be99140b618) 十二份全文 165,586 字节；[十五份原件](https://chatgpt.com/space/page_082d4707d7948191b1ee5932fae3a4fa) 共 301,710 字节；[独立同行回执](https://chatgpt.com/space/page_6eaf06fc278c8191a1e0f2ed41205196) 五正文 22,197 字节。root 全部核 pin、完整读 production diff、四测试、作者报告和同行报告，并按完整 patch 重建五文件，+370/-0 全文相同，其中生产增加 60 行。

方法复用原 historical_record 和 historical_receipt，先严格核原预期 binding，再取得原可读 backend/witness 和一致性视图，随后区分缺席、事件类型与 episode，返回完整 assignment、原 predecessor 和历史 receipt。它不 append、不补 witness、不恢复或新开 writer。

Ok(None) 只描述当前视图尚未观察到记录；原异步操作仍可能晚完成。poison 状态即使 key 缺席也返回错误；合法 lag-one 只可报告 LedgerCommittedUnacknowledged。历史 receipt 的 IdempotentReplay 不表示查询执行 retry，更不恢复当前授权。

四测试稿包含原 A/B 身份与 owned-copy、binding/type/episode 冲突、真实只读 witness 故障与正常冷重开、512 候选完整返回。运行均为 0。原 just fmt 与 just test -p codex-hepta-learning-ledger 未替代。新方法不恢复未入账的 query、limit、context body 或 lease，亦不证明外部 ACK 到达。完整 typed carrier、提交后失败的知识保留、晚完成、外部 wire、64KiB frame 和当前许可仍开放。

## 7. 对整体闭合顺序的直接影响

生产核心未变化，使两份固定 0e2 候选仍能对照 8c4 的同一核心树，但这是来源兼容判断，不是编译保证。先取得真实可用执行环境并完成原 crate 门；随后组合共享 writer、历史查询与不丢失 receipt 的内部载体，再做真实普通请求的前后状态与失败恢复实验。

性能实验应测成功、拒绝、失败和未确认路径的总成本，包括排队、验证、上下文 materialization、journal/witness、网络和恢复；只统计返回成功的样本会漏掉当前关键成本。共享 Mutex 会带来排队，当前未测其等待、p95/p99 或吞吐。

模型方面先固定真实输入和独立质量目标，再将有限 NDU/HCSN 状态与完整成本接到 ordinary Owner；链上发布/确认和 P2P 权重可用性分别验收。已有 LAN 指定版本读取不能代替公共发现、跨运营商长期保存或普通按需采用。

这些工作使 blocker 的实现方案具体化。当前不报告“全项目完成百分比”，不把 31 项中的限定子项通过或单个历史证据缺口闭合写成全部关闭。
