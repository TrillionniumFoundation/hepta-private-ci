# Trillionnium-Chain 最新开发与 Hepta 学习衔接审计

审计截面：2026-12-31。审计固定 Git 提交、远端 Actions 和本次实际执行。PR 正文中的旧头、来源清点、文档声明与独立验收分别记录。范围为工程实现、协议功能正确性、科学证据边界和可修 blocker；未研究密码攻击、数学安全性弱点或其难度。

## 核心结论

Chain 已有大量可运行的原生协议和防错实现，包括学习材料读回、采用权限与撤销边界、进程成本归属、版本化模型材料、服务结算、持久化恢复和本地 Cell 评估。最新学习工作主要在未合并分支，main 明确仍处于原生应用候选阶段，生产激活、公共测试网、工作配置资格和发布均为 false。

利用用户授权的 agent/MCP 轨迹进行局部在线学习，再由受保护的后续任务决定采用，有可建设的路径。现有 Chain 证据没有证明人数或 Cell 数增加就必然产生可用 Neural Circuit、优于 BP 的通用训练器，或者综合所有模型优势的 foundation model。近期距离是补全真实 native 执行与训练谱系、跨 owner 的采用/下一次消费、独立来源的未来效用及全成本。

本轮已固定最新 V2 源码，找到已提交 Hepta evaluator 并真实构建，运行原 21 项测试：21 passed、0 failed、0 skipped，三个 native 测试均通过。原先“18 passed / 3 skipped”保持历史原义。本轮补上真实执行证据，没有改测试、阈值或权限。

## 1. 范围与并行开发

已清点 553 个 Chain 分支，其中 67 个名称含 hia。按目录读取主干 config、docs/development、docs/research、trillionnium、scripts、.github 树，深入学习、采用、评估、结算、分发与 CI 关键路径。主干 trillionnium 子树为 1700 文件、28,881,381 字节；scripts 为 557 文件、11,239,700 字节。目录分类不等于逐行审核所有历史证据和源码。最新 CI 另报告完整 checkout 为 42,696 tracked entries、4,048,714,587 字节；这是 CI 来源核对量，不是本次语义审查覆盖量。

| 角色 | 固定远端提交 | 观察 |
| --- | --- | --- |
| main | 660e56ddb933c9a30740599d86ea932d07dc6f5e；tree 2cf04cbc100c84c59eb8c834532816dcbf116673 | 2026-12-24 提交 |
| Rust 整合 PR #1118 | 1537e4bf38af4a87c8039b297b7e465dbbd2f37c | draft；3709 commits、1484 changed files；正文旧头不等于 live head |
| owned readback PR #1119 | 7036395693dc3d8512d6fe15b41281c0254c8afe | #1120 实际 base |
| 学习 PR #1120 | 8ec1f0edb1258f0a66386e58aba0ddc1a3df585c；tree 3ffd163a4a083887192e5bd7cc45b739eb4bce95 | draft；29 commits、218 changed files；2026-12-30 更新 |
| 最新 Native Head V2 | 264ee88493062598a507d50c68f8c590554a4cf8；tree f5acb0d8dc4f8fe98b2e7f86eb4868d8ebbf6e04 | feature/chain-native-partition-v2-20261230-b949；比 #1120 多 2 commits |
| HIA PR #949 | 010f1261d7afa6de31965a71b9ad878f9a0c4060 | draft；2026-12-31 更新；11 push workflows 运行/排队/等待 |

[main 固定树](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/660e56ddb933c9a30740599d86ea932d07dc6f5e)、[PR #1118](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1118)、[PR #1120](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1120)、[V2 固定树](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/264ee88493062598a507d50c68f8c590554a4cf8)、[HIA PR #949](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/949)。

## 2. 主干自己的完成状态

config/consensus-mainline.json 和 CURRENT_SNAPSHOT_V1.json 的阶段为 invariant-driven-native-application-candidate，共 26 packages。runtime_implemented、work_profile_qualified、production_candidate、production_consensus_activation、public_testnet_ready、release_ready 均 false，active_consensus_implementation 为 null。

CURRENT_IMPLEMENTATION 列出 39 procedures、26 packages、M00–M17；各模块 product entrypoint 计数为零、product integrated/independent accepted 为 false。不能据此说没有实现：开发 CLI、原生包与控制测试确实存在。准确解释是未满足仓库自己的产品整合及独立验收定义。

[主干配置](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/config/consensus-mainline.json#L1-L15)；[实现目录](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/docs/architecture/CURRENT_IMPLEMENTATION.md)。

main 保护要求 repository-truth、protocol-contract、fuzz-smoke、external-evidence-contract、rust-baseline。AGENTS 要求原 preflight、保留 owner 与失败材料、经候选分支整合；撤销和本地操作历史不能随 reorg 回退。

## 3. 已有功能与真实闭环差距

| 子系统 | 已有实现或契约 | 尚缺证据 |
| --- | --- | --- |
| 学习/采用读回 | 原始请求、预算、evaluation profile、owner roster、receipts、selected bundle 与 next use 绑定；新旧 namespace 分离 | 跨 owner 生产适配器、独立 checkpoint custody、当前权限与同一真实循环 |
| 原生 Cell head | 完整 Q24 head、独立重放、三冷进程 parent/candidate/selected-next-use、Selection/NoUpdate | 未训练 encoder；正文绑定不证明候选由它训练；未接 trainer receipt |
| 来源/簇 | cluster/event/outcome 传递连通分量去重，精确有理数均值 | 不同声明 ID 不等于独立用户；未知依赖不能由标签推断 |
| 模型组合 | 按 source 合并完整 parent-relative 更新、有限 source omission 与预算 | 固定小整数模型、有限 roster；不是任意异构模型融合 |
| M09 分发 | chunks、BEP52/发现、保留与 release 验证、缓存预算 | 多 operator 实际部署；完整 bytes 不授予当前使用权限 |
| M12 结算/恢复 | 本地日志、escrow 守恒、一次操作身份、当前锚点和 Unknown 对账 | 独立付款 owner、真实外部资源与结算、reorg 后确认 |
| HIA | ABI、核实现、源与二进制材料、同语义迁移工作 | 完整产品迁移、全路径性能、学习质量和独立用户效用 |

[原始学习 join](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/docs/development/specs/pon/CELL_LEARNING_ITERATION_JOIN_V2.md) 对完整 PoN-funded evolution cycle 明示 HOLD_NO_GO。它区分供经验的旧任务 receipt 和新 training operation receipt；HEPLCP02 reader 不会把后继 header/tag 静默解释成旧格式。本地建议或决定不等于原 owner 最终采用。

[执行/学习边界](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/docs/development/specs/pon/HEPTA_OPERATING_BOUNDARIES_V1.md) 的三种节奏合理：快路径推理与私有状态不等待每次链确认；中路径做 Cell/organ 预算化适配；慢路径做 base release 与版本资格。W_i = W_base + B_organ A_organ + B_i A_i 只对约定兼容层/profile 成立。

## 4. “有用工作”的三个独立问题

1. 合同授权且实际交付的服务可按原合同获得基础服务费；合规完成的 NoUpdate 评估也可能获费。
2. 改进奖励需要事先冻结的未来对照、保留集、干扰及完整成本；零退出码、新权重、投票和暴露过的分数不够。
3. 工作/共识资格属于其原版本化 owner，不自动授予采用、FinalUse、来源权限或额外付款。

[原有契约](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/docs/development/specs/pon/HEPTA_OPERATING_BOUNDARIES_V1.md#L101-L152) 已保留该区分。支付读回核对完整 journal 与代际锚点，但只读观察不让独立 owner 变成原子事务。Unknown 必须由原 owner 对账，不能重新发单/付款。

近期系统应交付：授权轨迹接入、预算化候选生成、执行正确性与未来效用分开验收、当前 owner 采用、服务和额外效用分账。成功执行线性算子不能直接写成贡献了通用模型能力。

## 5. 模型演化和多源组合实际规模

model-evolution-v5.json 的 artifact_exact_bytes=7758，目标 base/router/三个 experts，最多 3 操作、rank≤2、rank sum≤3、固定 3-bit expert mask；arbitrary_topology=false。这是有限组合规则，不是任意 Neural Circuit 生长。

model-source-composition-v6.json 限定 2–4 sources/components，先按 source 合并完整 parent-relative 更新，再做 leave-source-out。收益是正的正确计数增益，按整数 floor 分配；同 source 拆分不变成独立来源。prospective_accepted、independent_accepted、unknown_common_control_discovered、public_reward_eligible、shapley_fairness_accepted 均 false。Rust model_composition_v6.rs 的 revision 17/profile 与配置 revision 18 不是同一 profile，不应混报。

[演化配置](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/config/pon/model-evolution-v5.json)；[多源配置](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/config/pon/model-source-composition-v6.json)；[组合代码](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/trillionnium/crates/trnm-mvcc-fee/src/model_composition_v6.rs)。

更多 Cell 同时增加候选容量、来源依赖、重复更新、评估风险消耗、路由成本和版本冲突；需独立任务证明新增 Cell 边际净效用才能称为能力增长。

## 6. 最新学习分支进步与负结果

### 来源分量与配对 next use

dev_native_head_cluster_review.py 用冻结 admission 中的 cluster/event/outcome 传递闭包，按唯一来源观察计算精确均值。回归例子里，复制成功行 31 次会改变旧 row-count Selection 门，新 equal-component gain 仍为零。新增 reader 保留原决策，只增加摘要。

dev_native_head_next_use_pair.py 在原三次 cold execution 后追加 parent-next-use，在同一批 next-use 任务上比较 retained parent。总进程成本不摊成伪独立分量样本；training/storage/network 为 NOT_MEASURED。固定运行顺序不证明延迟优势。

[来源分量规格](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8ec1f0edb1258f0a66386e58aba0ddc1a3df585c/docs/development/specs/pon/NATIVE_HEAD_PROVENANCE_CLUSTER_REVIEW_V1.md)；[配对 next use](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8ec1f0edb1258f0a66386e58aba0ddc1a3df585c/docs/development/specs/pon/NATIVE_HEAD_NEXT_USE_PAIR_V1.md)。

### 统计账本的条件

dev_clustered_usefulness.py 用本地 SQLite 暴露/风险账本、精确有理数、预先提交的簇及有界收益/成本区间；V3 要求 source × category 完整交叉 roster。顺序 alpha 预算与可预测 betting 结论依赖条件均值等假设。新建/复制数据库不是共享全球风险 owner；source label 不是独立用户证明；未观测依赖、外部 owner 回滚与完整成本仍是系统责任。

[实现](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8ec1f0edb1258f0a66386e58aba0ddc1a3df585c/scripts/dev_clustered_usefulness.py)；[V3](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8ec1f0edb1258f0a66386e58aba0ddc1a3df585c/docs/development/specs/pon/STRATIFIED_NET_USEFULNESS_V3.md)。

### 已保留的真实 SmolLM 结果尚无行动质量提升

固定已发表 gen2/gen3 的 64 次 forward 中，两边均为 16/32 正确、32/32 预测 no、0 个 yes。候选排序 AUC 从 129/256 到 41/64；事后最优常数 offset 上界从 18/32 到 22/32。这不等于原 action policy 已提升，也不是可部署校准。

32 个 next-task 全是整数大小比较，training/calibration/evaluation 出现相同两个 source_group。尚未证明多来源、多类别外推。需要在独立冻结校准集上决定参数，再对保护的未来交叉任务实际运行；继续读同份日志无法填补它。

[固定结果](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8ec1f0edb1258f0a66386e58aba0ddc1a3df585c/docs/development/specs/pon/STRATIFIED_NET_USEFULNESS_V3.md#L66-L98)。

## 7. Native Head V2 的具体价值与 main 差距

V2 将完整 training/calibration/future/retention/next_use 正文纳入承诺。calibration 可为空，但必须承诺严格空正文。读取有界、no-follow、regular-one-link，复核文件身份/大小/hash，捕获字节不可变。task ID 全局唯一；cluster/event/outcome/feature 身份不能跨分区；同一分区合法重复保留。

它补上训练正文未保存在审计 snapshot 中的缺口，但未证明该正文产生了候选权重。V2 包装原 native 三进程协议，没有新增 trainer 或训练谱系 receipt，权限、独立性、奖励和生产 flags 保持 false。

[分区代码](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/264ee88493062598a507d50c68f8c590554a4cf8/scripts/dev_native_head_partitions_v2.py)；[V2 执行/读回](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/264ee88493062598a507d50c68f8c590554a4cf8/scripts/dev_native_head_evaluation_v2.py)；[原 21 项测试](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/264ee88493062598a507d50c68f8c590554a4cf8/scripts/test_dev_native_head_evaluation_v2.py)。

本次定位：Hepta 最新 main 完整 codex-rs 树无 head_snapshot_eval.rs；真实 committed 实现在 PR #8823 的 9d03b7c178fcf250395dbb5757f7f0ed87511952。该 example Git blob 为 c171fa5803757c69e3da873289bd4b7a9a765b2b。应固定此分支构建，不能任意叠到 main 后声称 main 已支持。

[实际 evaluator](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9d03b7c178fcf250395dbb5757f7f0ed87511952/codex-rs/hepta-neuron/examples/head_snapshot_eval.rs)。

## 8. CI 与具体功能 blocker

| 精确源 | CI 观察 | 结论 |
| --- | --- | --- |
| main 660e56 | required-baseline 51581706042 failure；repository-truth/fuzz-smoke/runtime shard/arm64 cost success；external-evidence/protocol/quality/x64 cost/aggregate rust-baseline failure | 必需门未整体通过 |
| #1118 1537e4 | all-events 32 runs；required-baseline 52261620872 cancelled | PR 本地旧结果不等于当前 CI 绿 |
| #1120 8ec1f0 | all-events 27 runs；15 success、11 failure、1 cancelled；business readback/HEPLCP04/composition 成功，required-baseline 失败 | 学习读回有进步，整体未闭合 |
| V2 264ee8 | 当前 head all-events total_count=0 | 无该 head hosted 验收 |
| HIA 010f12 | 11 workflows 运行/排队/等待 | 不能提前写 PASS |

[main required](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/51581706042)；[#1120 required](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/52820679028)；[business controls](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/52820679505)。

最明确的可修功能错误：runtime shard 的 trnm-checkpoint-store --test cold_recovery 为 14 pass / 1 fail。impossible_external_count_is_rejected_without_replay_or_repair 的第 328 行预期 InvalidConfig("external journal checkpoint length overflow")，当前未满足，原 exit 101 保留。

独立复核定位：open_profile 的 ExistingPinned 分支先调用 profile.length；engine_profile_v1.rs 的 checked length 返回 InvalidLog("checkpoint journal length overflow")。测试预期的外部 pin InvalidConfig 分类尚未到达。当前代码已经拒绝算术溢出；这是错误分类/边界顺序回归，不是接受了不可能长度。最小修复应局限外部 pin 边界，保留一般日志错误与 Adoption 容量语义，且维持失败前不重放/不修补文件。

[失败 job](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/52820679028/job/163521675123)；[原测试](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8ec1f0edb1258f0a66386e58aba0ddc1a3df585c/trillionnium/crates/trnm-checkpoint-store/tests/cold_recovery.rs#L300-L337)。

后续已在固定8ec1f0ed基线上完成最小补丁：外部checkpoint长度先于目录和锁操作进行checked arithmetic校验，并在同一回归测试加入不存在的父目录不得被创建的控制。原失败14/15与exit101保留；修复后cold recovery为15/15，整个crate为88/88（15项是其子集），严格Clippy、格式、locked metadata、diff检查和项目preflight均通过。源修改仅两个文件、22行新增；后继C27整合与必需CI按最终发布回执另行确认。

quality shard 已见 supply-chain receipt FAIL，未取完整内部 receipt 前不能归因具体依赖。confirmation process cost disabled/enabled 两个 job 都失败，二者 binary SHA 相同，native passed=false/systemd_run_exit=1/host errors=[]；摘要不足以判断压力是唯一原因。owned cleanup 的 Linux 子项通过、macOS 两项取消、整体 failure；不能写全平台兼容。

## 9. Blocker 与关闭标准

| 优先级 | Blocker | 实际关闭标准 |
| --- | --- | --- |
| P0 工程，局部已闭合 | V2 三项 native 原未执行 | 本轮固定 committed Hepta 源构建 ELF/manifest，原三项通过、0 skip；原执行、成本、readback 和完整输入已保留 |
| P0 工程，本地修复已验证 | required-baseline 冷恢复失败 | 最小修复后cold recovery 15/15、crate 88/88，原失败保留；最终整合提交通过必需CI |
| P0 整合 | 最新能力分散分支，main 缺 evaluator | 可重放双仓 source pair、完整依赖、必需 CI、经保护规则整合 |
| P1 来源，局部推进 | 原生owner生成谱系未接；本轮已有真实局部训练到冷消费链接 | 本轮实际QR/SVD trainer消费冻结正文、生成候选并完成V2冷消费；正式owner receipt、权限与原生checkpoint仍待接通 |
| P1 权限 | 同 operator 冷进程尚非跨用户 | 实际独立 owner/授权、当前撤销、资源及 FinalUse；不同 ID 不足 |
| P1 科学 | 无跨来源/类别未来净效用 | 冻结校准、source × category future/retention，持久风险 owner，原 action 和全成本提升 |
| P1 成本 | 局部 cold process CPU 非全成本 | training/features/GPU/失败/storage/network/verification/adoption 完整、无重复计费 |
| P1 系统 | 跨 owner 锚点/外部结算未闭合 | 实际安装、neural load、next-task、当前权限、真实分账、Unknown/reorg/撤销恢复 |
| P2 规模 | 固定小模型/有限 source 尚非 foundation model | 受控增长的边际效用、路由成本、干扰/遗忘、消息时延与长期版本稳定 |
| P2 HIA | 核迁移非完整训练优势 | 同语义/输入/精度/资源原生对照，完整路径成本及质量；保留未迁移包/失败门 |

这些 blocker 各需要不同证据与 owner，不能用一套 reader 单测同时关闭。源码、整合和可复现实验可自主推进；独立需求、长期泛化和外部结算不可由虚构用户或放宽旗标代替。

## 10. 本次 Native V2 执行记录

独立 ROG 工作目录：/home/qian-qi/work/chain-decentral-native-ed6d/repository。HTTPS Git 只读 shallow/filter clone 既有 feature 分支，未改其他工作树。

首次为核 SHA 使用 detached HEAD，原 project-preflight.sh --dev 正确拒绝 not an allowed development branch。随后切回原 feature/chain-native-partition-v2-20261230-b949，未改 guard；preflight PASS、26 packages、remote_policy_mutated=false，git status 干净。原失败与后继成功为不同操作，均保留 durable job：
- detached：1a2cb5d8640-13a23-2e25
- branch：1a2cb5eaceb-13a23-2e3e

实际执行 job：1a2cb63534e-13a23-2ef6，exit 0。Linux x86_64、Python 3.14.4；原 unittest 为 21 tests in 1.922s、OK，无 skip；外层完整 subprocess wall 为 2.0476317680149805 秒。七份 wrapper/collector/test 源字节前后相同，git status 干净。

Hepta committed 源为 9d03b7c178fcf250395dbb5757f7f0ed87511952、tree 82dffafa30c30d03b2311bfd0ec33ee707b23ef9；Rust 1.96.0。ELF SHA-256 为 34c567a1e79e87cc663d99e2bfab505186861ccc3d8e67f6ab58f0cb2db91397；build manifest SHA-256 为 d077801ea5c1a5fdd003e4fcb1ca3ac5c5dd793ccacc93e925397736b8d6c705。

| 原 native 测试 | 决策 | later use 正确数 | 三冷进程实际归属 CPU |
| --- | --- | --- | --- |
| NoUpdate 保留 parent | NoUpdate | 0/1 | 133527000 ns |
| training/calibration 篡改拒绝 | Selection；篡改后拒绝，恢复后通过 | 1/1 | 143874000 ns |
| 三冷进程与完整分区读回 | Selection | 1/1 | 161104000 ns |

这是手工控制 fixture 的功能测试，未执行真实轨迹训练或独立用户评估；CPU 仅为原 collector 归属范围。production_activation、independent_user_evidence、training_lineage_verified、learning_reward_authorized 等仍为 false。

三个 native case 通过 TRNM_NATIVE_V2_TEST_ARTIFACTS 保留，各61文件，无临时目录清理。完整输入、真实 ELF、manifest、源副本、requests、raw wait4、尝试与 COMPLETION 仍位于 ROG /home/qian-qi/work/chain-decentral-native-ed6d/native-v2-run-001。原 inventory 为189条、5870770字节，不包括自身；18个非native控制的临时目录按原测试清理，仅原逐项日志保留。

完整 ZIP：ROG /home/qian-qi/work/chain-decentral-native-ed6d/native-v2-original-run-001.zip，2066026字节、194条目，SHA-256 326fa40807168faaee1d4aa309f307f25087fec0e486d34519a2f3cef4351b9f。18个小文本原件已按字节hash校验传至 research/chain_native_evidence，共129425字节，另有TRANSFER_MANIFEST.json。Selection控制故意改写外部training源，retained run/partitions仍为冻结原件；tampering控制恢复内部原字节后完成readback。

原测试 admission 的 chain source_pair 保留旧 fixture 8ec1f0ed；实际 wrapper/test 为264ee884，由source-before.json和七份hash独立记录。此差异未改写，不把受控fixture当生产来源认证。原archive对位置也有绑定，保存ZIP不代表移动到任意新目录即可直接重放；原位读回已由测试完成。

原始远端快照：research/chain_audit_sources/live_snapshot.json、branches.json。本文不宣称所有 blocker 关闭、连续运行 20 小时、CI 全绿、生产可用或新 foundation model 已形成。

## 11. 真实解析训练候选的后续功能链接

在原21项测试之后，本轮又冻结了明确的合成两类数据（8训练、0校准、6future、4retention、4next-use），复用Hepta现有mergeable_readout.py的QR/SVD closest-to-prior恢复。没有ridge参数；rcond固定1e-12。训练只收到training正文、parent和spec，future/retention/next-use目标不进入trainer。更新action权重及其bias；value/uncertainty这两行及各自bias逐字保留。

两次真实trainer进程产生相同candidate字节（SHA-256 88d614e71455946a9a57286d303b15d2a15c6773f125f348ec4b0fc0ef6111af）。真实越界输入在solver计算后因Q24参数范围退出1，没有发布candidate。随后将原候选接入未改的V2三个冷进程：future parent3/6、candidate6/6，retention回退0，Selection后next-use4/4，原reader独立回读一致。parent-next-use未另跑，保持null。所有冻结文件与源前后不变，原authority和traininglineage flags全false。

这是同operator、同合成规则、固定二维特征的功能实证，不是独立用户、跨域泛化或生产采用。centered训练目标0.8与分类正确数是不同指标；不称为真实教师logits。原训练第一进程wall142385187ns、归属CPU约0.095592s；三冷collector CPU154928000ns、wall608634345ns；外层V2 execute1372753812ns，各窗口分列，不冒充完整系统成本。

完整说明与60个已核对小文本位于research/chain_trainer_bridge_evidence。共同ZIP在ROG /home/qian-qi/work/chain-decentral-native-ed6d/qrfit-v1-original-run-001.zip，738852字节、107条目，SHA-256 b847d875b21a946101ea78ed5631919aa10efe9b1f229fe5dc15ece201c2dfb5；包含训练重复性、真实失败控制、五分区、实际ELF、完整native执行与源。新admission的Chain源使用实际264ee884，不复用旧fixture声明。


