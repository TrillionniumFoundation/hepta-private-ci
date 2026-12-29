# 固定主树 canonical 增量全文审阅：第 02 批

## 结论与覆盖

固定仓库 TrillionniumFoundation/hepta-private-ci，ref `28cb55193e2fb9373c293635dd464d9910f3790b`。本批逐字读取 26 个不同 Git blob，合计 294876 B；其中 24 个属于父包的 canonical/priority 候选范围，两个是独立 owner service 测试源。前批 86 件加本批为 112 件全文阅读。父包的全树元数据仍为 26,292 路径、24,410 唯一 blob，不能把该库存数称为源码语义阅读。

按父包已有 27 个无重叠旧全文 body 接合，canonical 候选覆盖为 127 / 4,081，尚有 3,954 个未读或历史范围未解决；18 个 priority crate 覆盖为 125 / 532，尚有 407 个。此处是元数据候选范围的算术延续，保留 cfg(test)、未调用导出、宿主提供 port 与实际生产入口的区别。执行器离线后通过固定 Git 原件保全本批，没有重新执行本地候选或科学程序。

## 已有可复用实现与真实边界

### Owner 记录到小型终端预测器

`hepta-bellman-operator/src/owner_terminal.rs` 确有从原 LedgerWriter 当前记录构造学习样本的代码：它限制最多 4096 条源记录，匹配同一 objective、run、action set 和 units，要求 terminal outcome 唯一，在拟合前再次复核撤回状态。下层 `learned.rs` 以 i128 累加和 Q32 ties-even 得到每个 sensor/action 单元的样本均值。该实现适合已认证 terminal 记录的有界表格预测，不等于动态递归 NDU 的参数梯度或自然生成器训练。

`loaded.rs` 提供 payload/独立 pins 验证与一次结构准入后的 immutable 查询。候选、训练 digest、发布、CURRENT、选择和后续使用各有独立语义，不应因为已能 load/predict 就省略独立质量评估或当前授权。

### 跨 owner 复用的当前性接合

本批四个 `cross_owner_terminal*.rs` 原文保留原 owner A 训练、发布和 payload，另绑定 recipient B 的 Replay、qualification 和 selection。Memory await 在双 writer 锁之前，锁按稳定 Arc 地址顺序取得；昂贵读取/验证之后重新取真实时钟。validation 明确重验原始 Decision-Replay 关系、ACK publication/CURRENT、recipient longitudinal evaluation、selector、当前 trust/撤回/grant windows。

这是一条实际实现的只读复用适配链，而不是权限放宽。preview 始终 DENY_ALL，FinalUse 仍是后续必须满足的 obligation；本批没有证明主 daemon 已实例化并调用该适配器。尤其不能因另一个 ranker API 不带 verifier/clock，就泛化声称整个仓库都遗漏当前选择复核：cross-owner 路径对此有明确实现。

`shared_terminal_source_binding.rs` 完整验证 frozen dataset 中每个 authenticated Decision 对应的原 Generator 签署 Replay 源关系，限制 4096 条、对 exact event-digest 集合和原 Generator 身份进行接合。该纯函数自己不会刷新 cloned grant，也不会证明被签署的质量事实为真，仍要求调用者从当前 Memory 和 sole writer 取得原件。

### Intuition、credit 与训练边界

Intuition policy/product/service/serving 源码固定完整 policy/model/scorer/calibration/OOD/risk/RNG profile、独立证据角色和当前 admission，在 commit 后的拒绝中保留已提交 receipt。生产 disposition 缺少 host 时 fail closed；显式开发 bypass 另列。它们提供可靠决策与持久化接合，但不生成外部质量观测或神经参数更新。此前固定树 caller 搜索的构造命中位于 tests/support，不能由导出自动推论主服务已启用。

`credit_canonical.rs` 检查分配唯一、finalized 和精确守恒 `terminal = allocated + residual`；这种守恒不能证明 credit 为真实因果或 global-NDU 导数。feature opt-in 的 `objective_frozen_credit.rs` 按 host 声明的 observed-group 与 probability 得到两方向 Q24 调制/eligibility，返回无权限 preview。它不替代外部 outcome、同目标梯度和受限采用。

### 现有 HCSN/PFT publication

前批确认的 HCSN handoff 仍只接受 TaskLossBackpropagation，明确拒绝 NduCredit 与 EligibilityModulation。该 guard 不应为“接通”而放开。PFT boundary 是另一种 exact job/metric/layout/batch/base/steps/evidence 的 local-constraints handoff；它也不自动证明独立效果、NDU gain 或 adopted model 已被下一请求消费。

本批完整阅读了原 owner_service 两份测试源及 crate facade，未执行测试。已单独交付 publication 双错误最小 SOURCE_ONLY 修复包 `530dae1d2844d7ba5dc8b59171ffb99302b820e0`（374,598 B，SHA256 `05eab1af3eb190a95e1c912c892eca9dd81da2ab2fe8295e48f461dd341b1950`）；本批不覆盖或改写它，更不把修复源当测试通过。

## 新确定问题：strict learner 的工作在准入之前

固定 blob `9b14f10b9296a14e5a9fb8bde2e5ac69805f3abf` 的 `hepta-bellman-operator/src/learned_strict.rs`：

- `fit_tabular_operator_strict_v2` 先调用 `reject_duplicate_evidence`，后调用基础 fit。
- `fit_tabular_operator_strict_controlled_v3` 也先调用同一 helper，后进入带 control 的 fit。
- helper 对所有 sample 的 digest collect 成新 Vec，并 sort_unstable。
- 基础 fit 的样本门和 controlled 第一个 checkpoint 都在这个复制与排序之后；compatibility cap 为 100,000、controlled cap 为 1,000,000。

因此，直接调用 strict 入口时，超限或已经取消的 plan 仍先发生额外 O(n) 内存和 O(n log n) 排序。这是有界工作入口顺序的问题，不涉及数学拟合错误。当前 owner_terminal 与 dataset-bound caller 分别另有 4096 / compatibility sample 前置门，不能把这个入口缺口描述成已证实所有 owner 请求都能无界消耗。

建议最小后续修复是在任何额外 Vec/sort 前先使用与底层一致的 sample cap，并在 controlled 包装器之前检查取消/期限；若复用底层已存在的 evidence 去重逻辑，需保持实际 DuplicateEvidence 语义和 numeric output。回归应检查 cap+1 与预取消输入在 helper 分配/排序前拒绝，而不只断言最后返回错误；另外保留合法小样本和重复证据拒绝测试。此处仅提出有限回归设计，0 测试、0 编译、0输入压力执行。

## 资源与失败口径

process-local terminal actor 的 64 个 queue slot 不是整个消息对象的字节上限。源码给 PrepareNativeTerminal、Pen manifest 和 TrainBound bindings 等字段明确前置门；其他请求仍须下游 owner 接合。Opaque handle、Closed/recovery facts 不能被解释成模型选择或副作用授权。

本批仅进行源码阅读与 UTF-8 字节身份核验。无 candidate import、无模型/solver/reference/native/F/B、无 cargo/格式化/编译/测试、无 H、无普通 ref 写入。工具输出曾因误将完整 fetch response 放入 metadata 而截断；已改成逐件有界输出并完成两份待读源全文，未将截断当作阅读完成。未知调用链继续留未知。

## 来源与历史范围更正

所有本批原文、固定 blob、bytes/SHA256 与逐路径说明在本包 `SEMANTIC_READ_LEDGER.json` 和 `authority/`。首批源/元数据/caller 搜索原件在 `311430e4da6a838a380e7a1debf2a00baf498f30`，1,940,991 B，SHA256 `22956747cbf21d8274ac1e28741ca5596d30eab01b140d014bca3396baadfb9c`。

旧“647”只接 49 项明确 READ_LOG；ORDERED_PLAN 不算已读，parent41 保存数据 rows 不算源码语义，d16d7 原件实际属于 strict Rust/FIX/FMT reuse。本批维持该更正，不把无法接合的历史摘要补成全仓覆盖。
