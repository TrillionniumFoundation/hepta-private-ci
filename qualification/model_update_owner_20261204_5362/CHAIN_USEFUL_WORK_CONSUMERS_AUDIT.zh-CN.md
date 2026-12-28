# Chain 有用工作证据到真实记账消费者：固定源码审计

## 结论

**现在已有真实的开发账本写入与结算内核，但“用户训练确实创造独立净效用”不是挖矿补贴或 chainwork 的判据。** 不能把本文结论概括成“只有 mock、没有任何付款代码”；也不能把现有余额写入概括成“PoUW 已闭合”。

本轮从外部命令/证明入口追到了三种实际消费者：

| 消费者 | 当前能使状态记账的事实 | 实际改变 | 不因此成立的结论 |
| --- | --- | --- | --- |
| 区块工作、补贴和费用 | 完整 W1 数学关系、header challenge/task/target、父状态及任务材料、完整交易执行和 successor root 全部通过，再由原 Node owner 提交 | 累计 chainwork；新增待成熟 reward；之后成熟时收款账户入账 | 新的独立有用产出、模型提升、训练成本下界、正净效用 |
| 付费服务 | 原付款人资金预留、provider 的已签名交付，以及原付款人接受或合同指定 arbitrator 的裁决 | 从已有预算向 provider 支付，或向 payer 退款 | 接受者独立于 provider、标签正确、模型优于 baseline、该费用就是学习奖励 |
| 模型贡献与 release | 选定评估 profile；签名/冻结 roster/commit-reveal；严格整数 profile 下还实际重跑 parent、candidate、controls，采用时再次核验；funded release 及一次性 claim | 付款人的预算被预留；合资格 contribution owner 可领取开发账本中的分配 | 数据从未见过、来源相互独立、所有训练尝试成本已计入、外部任务真正获益或公开奖励已获资格 |

最接近“条件 utility 证明”的现有计算切口是整数模型的 `model_evidence_v3::record/adoption/reserve_release`。最接近“已有明示主体可以为独立评估结果付费”的切口是 funded service 的 payer/arbitrator 接受分支。**前者模型和数据协议与 Hepta Cell 不兼容，后者只验证真实裁决的授权与资金条件；两者均不能通过新增 caller-supplied digest 直接升级成通用 PoUW。**

在已核调用链内，本轮没有确认一个可在不改变经济政策或授权语义的条件下局部修复的伪造字段、重复付款或替换输入漏洞。因此没有为制造进展而增加一个弱验证 adapter，也没有改奖励政策、创建链上交易或启动新原生测试。

## 1. 版本、主分支与恢复证据

根代理本轮通过 GitHub `GET branches/main` 确认当前默认分支仍为：

- main：`59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88`，tree `4c554367bbbff5a8a7183b30eb37a7e321a561cb`，提交时间 2026-11-15。
- 本轮已发布审计候选：`d078e4effd39192d3193688c43840a9d37f4509d`，tree `7314e8294266d6b66196bcfd0dd610d45515d606`。它不是已经合入 main 的版本。

初始 `/tmp/chain-audit-5362` 的工作区干净；`bash scripts/project-preflight.sh --audit` 实际返回 PASS、26 packages。初始源码是稀疏 checkout；读取不存在的工作区文件前先查 Git tree，未把 sparse 中未展开的文件当成缺失功能。

审计中共享 exec 环境离线后重建，原 `/tmp` 和 `/dev/shm` 文件丢失。一次旧 main blob 读取触发 Git 的缺失对象获取，因网络审批未完成而取消；这是原件获取/环境中断，**不是编译、测试或协议拒绝结果**。随后通过现有 GitHub connector 精确读取固定 commit 的文件，并从 retained tool content 恢复到独占目录：

`/tmp/hepta-chain-useful-audit-5362-recovery/`

其中 `SOURCE_MANIFEST.json` 保存 22 份原件的完整路径、固定 commit、Git blob SHA、重算 SHA-256 和字节数，总计 1,745,775 字节；22/22 重算 Git blob 身份均匹配。清单 SHA-256：

`19c0c9e38a186b0c7898a283cdf1c35c3bc9b56ef8a55f6d121eb47ddc1e83f1`

两版的关键比较已经实际完成：

| 文件 | 当前 main blob | d078 blob | 比较 |
| --- | --- | --- | --- |
| `trnm-mvcc-fee/src/pon_executor.rs` | `612e56d7412c82c8d2538d7da31effef7740def0` | 同左 | UTF-8 全文件逐字相同 |
| `trnm-mvcc-fee/src/model_evidence_v3.rs` | `06d420f186eda281981b20ef312d534e524a92a8` | 同左 | UTF-8 全文件逐字相同 |
| `trnm-pon-node/src/store.rs` | `7942a89b4395834183741df95a43872fa4db002c` | `895a4a41f365496b2b9ff19f78702894208407fc` | 唯一差别为 `persist_admission_execution` 中历史算术缓存的 9→14 行；候选额外向 opt-in legacy 提供该缓存，付款、工作量和事务提交规则相同 |

其余 source manifest 中以 main 为 lane 的文件是当前 main 的独立固定原件，不冒充逐文件比过整个候选仓库。下文链接均用固定 main commit；审计范围是所列执行消费链，不是对所有仓库文件逐行给出安全认证。

## 2. 工作证明到底如何变成区块权重和补贴

### 2.1 W1 验证的是具体算术关系

`trnm-crypto-primitives/src/pon_work.rs` 的 `VerifiedWork` 字段私有，成功值由实际 verifier 构造。核心路径：

`checked_proof_statement/checked_proof_inputs → verify_checked_with_kernel → VerifiedWork`

验证固定 wire 形状、A/B 对应的 task ID、challenge 绑定的 ticket 是否达到 target；随后重放完整 transcript，核对 trace，计算实际 product，并与提交 product 对比。只提交一个正确 hash 不会绕过 transcript 和 product 重放。`VerifiedWork` 的原文注释也明确它是一个精确 statement 的数学检查结果，不是独立能力。

它不接收 baseline、heldout labels、训练数据权限、任务收益、失败训练成本或用户需求。正确矩阵乘积不是完整 LLM 推理正确性，也不是用户效用的证明。原 source admission 的 recipe 只解释两份各 4096 个规范 LE32 域元素的固定线性收缩。[W1 原 verifier](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/trillionnium/crates/trnm-crypto-primitives/src/pon_work.rs)；[task admission](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/trillionnium/crates/trnm-crypto-primitives/src/qualified_work_task.rs)。

### 2.2 原 Node owner 再核当前父状态和原件

`Node::admit` 经 `check_admission_context`、`begin_owner_work`、私有 `WorkCheckedPacket`，进入原 `admit_work_checked` 分支。私有 wrapper 持有同一个完整 packet，外部不能在已验证 work 后替换 header/body/proof。

`check_admission_parent` 从实际父状态加载 eligible task；对带 manifest 的路径直接从 proof 的 A/B 原字节导出 artifact commitments，要求它们等于已注册的 model/input，之后仍需完整 work 验证。准入还核 network、parameters、height、parent、所需 target、时间、transactions root、原 owner permit 及 operation journal。缓存的是精确数学事实；当前 parent、状态 epoch、权限和时钟不由旧缓存授予。

其后 `execute_derived_core_with_rejection` 实际调用 M06 执行完整交易；task output 也来自 `verified_work.product()`，而不是客户端给出的“成功”字段。最终 root/receipts 必须和 header 完全一致。[Node 原调用和提交所有者](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/trillionnium/crates/trnm-pon-node/src/store.rs)。

### 2.3 权重公式、补贴和成熟入账

`consensus::required_work(T)` 实际计算：

\[
W(T)=\left\lfloor\frac{2^{256}}{T+1}\right\rfloor .
\]

`persist_admission_execution` 将其加到真实 parent 的 chainwork。在原 SQLite `BEGIN IMMEDIATE` 事务内写 block、状态 deltas、原件和 ancestry，完成原 readback/owner fence 后提交。任意调用者单独拿到 `VerifiedWork` 不能直接向该表写一条有效 block。

M06 的 `block_reward_updates` 计算原参数中的 halving subsidy，建立：

`reward_id = H("reward", parent_id, height, miner)`

`amount = fees + subsidy`

再设置 `maturity = height + reward_maturity_blocks`，增加 `meta:issued` 的 subsidy。在后续 `mandatory` 路径中，成熟 reward 被移除并通过 `credit_state` 给原 owner 入账。此逻辑没有读取 model gain、holdout 或 `BoundTaskOutput.maximum_output_credit`。[chainwork 算术](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/trillionnium/crates/trnm-pon-node/src/consensus.rs)；[M06 交易与 reward 消费者](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/trillionnium/crates/trnm-mvcc-fee/src/pon_executor.rs)。

### 2.4 “有用产出只算一次”与“区块仍有补贴”同时成立

Node 的 `record_task_output` 对同一 output meter 只记录一次 product，重复相同 product 返回 false，冲突 product 拒绝。lifecycle 的 `consume_output` 同样维护 `output_count`；Maintenance 不增加有用产出计数，本块撤销也会抑制该计数。

这些函数不会额外发 reward；其去重也不会把一条后续合法区块的正常 subsidy 改成零。因此不能把“相同数学产出不重复增加 arithmetic_output_count”解释成“只有新的独立有用工作才能挖到奖励”。这是一项已存在的经济/协议分离，不是可以偷偷补一条 if 就关闭的实现缺陷。[lifecycle 消费点](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/trillionnium/crates/trnm-mvcc-fee/src/qualified_task_lifecycle.rs)。

## 3. 原生付费服务：谁的签名使钱移动

`pon_executor::prepare` 先根据实际配置验证原 envelope：经典路径检查 network、expiry、严格签名；PQ 路径走当前 parent、timestamp 和真实 generation 对应的 prepare。私有 Prepared 之后才能进入 `apply_authenticated_application`；它继续要求 exact next nonce、fee limit 和余额。

共同 `apply_task_command` 先尝试 `funded_service_v1::apply_task_command`。在该 profile 中：

1. tag 2：payer 签名预留合同预算。task identity 绑定 network、parameters、payer、nonce 和合同；必须不存在同 task，原余额真实 debit。
2. tag 4：只有合同 provider 能在 delivery deadline 内提交非零 output；只建立 receipt，还不向 provider 入账。
3. tag 5：payer 可以接受已交付的 exact output；或合同指定 arbitrator 签名裁决，绑定合同 digest 和 exact delivered output。接受/裁决通过后，原预算向 provider 或 payer credit，remaining 归零并记录 resolution。
4. tag 3：仅满足原未交付、付款人及时间条件时退款；closed/resolution 检查防止二次付款。

未选新合同 profile 的旧服务路径也要求原 owner 的接受、当前 receipt、exact output、deadline 和 remaining。它不是任意 provider 单方面写一个 output hash 就发钱。[funded service 实现](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/trillionnium/crates/trnm-mvcc-fee/src/pon_executor/funded_service_v1.rs)。

这里没有模型 baseline 推理、真实训练输出解码、holdout 抽样或效用计算。`decision.evidence` 是具名裁决引用；内核不能从这个 hash 推出裁决准确。付款人的明示接受可以合法地为一次没有模型提升的完成服务付款。将这种付款认成 permissionless learning reward 会混淆合同条件。

**可用切口：** 由现有合同明确选定的真实 payer/arbitrator，在自身 owner 内验证完整条件 utility 证据，再使用原签名交易裁决。链会验证该主体确实作出裁决并执行资金规则；链不会因此独立证明这套统计前提或数据真实性。不得自动建立 arb key、替用户接受服务或隐式批准训练。

## 4. 模型贡献分配：既有实际 baseline，也仍缺独立效用

### 4.1 普通签名评估 profile

经典 tag 7 或公开 commit/reveal tag 14/15 要求原 evaluator roster、作者排除、当前 parent、固定 plan、时间窗、每 signer 去重和对应承诺。公开 round 的关闭与采用继续核缺失 reveal、冲突、冻结资格和 score。

仅使用这个普通 profile 时，签名证明 evaluator 对某 score/evidence 作出声明；它不直接证明 score 是真实客观模型质量。源码明确保留 `objective_model_quality:false` 和 `independent_governance_accepted:false`。不能因为两个不同公钥签名就认定两名独立用户。[public evaluation](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/trillionnium/crates/trnm-mvcc-fee/src/public_evaluation.rs)。

### 4.2 严格整数 profile 的 score 不能由 caller 任意填写

启用 V3 及相关整数 profile 后，`model_evidence_v3::record` 从实际 branch state 加载完整 candidate 和 parent，以及四个冻结 controls，逐模型执行原整数 forward。`strongest` 是 parent 与这些 controls 的最大正确数，得分为：

\[
s=\left\lfloor
\frac{10^6\max(c_{candidate}-c_{strongest},0)}{n}
\right\rfloor .
\]

`check_reveal` 要求 wire score 和 evidence digest 等于此前原生重算的记录；`adoption` 再次执行 `record` 并与持久原件逐项比较。符合该 profile 时，伪造一个正 score 或自一致 JSON digest 并不能绕过实际 model inference。

不过这套模型使用固定整数 family 和有限任务，不是 Hepta 的 Q24 Cell action/value head。默认任务公开且是 retrospective；policy 内明确 `prospective_accepted:false`、`independent_accepted:false`、`public_reward_eligible:false`。它确实提供一个数学和内核层面的 baseline 比较，不能称作“根本没有 baseline”；它也没有证明候选训练过程没看过这些公开 labels。[原生整数评估](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/trillionnium/crates/trnm-mvcc-fee/src/model_evidence_v3.rs)。

### 4.3 外部 task window 改善原件绑定，未解决泄漏和用户独立性

`TaskWindows::decode` 核完整 manifest 的安装前 SHA、固定 owner 公钥及签名、owner revision、source revision、实际 content bytes、重新提取的 features、task roots 与时间窗口。它也拒绝和原内置任务/其他窗口重复的内容，并由原配置选择生效 generation，候选不能临时换数据 root。

但两个合法 source class 就是 `controlled-source` 与 `external-source-unqualified`。全部 window bytes 在 genesis 前已安装，source integrity 不等于真实标签、秘密独立 holdout、训练历史不污染或不同来源拥有不同利益控制。owner revision 在这条已安装配置中固定，也不是对 Hepta source grant 的实时授权读回。[task-window owner 和内容检查](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/trillionnium/crates/trnm-mvcc-fee/src/model_task_windows_v1.rs)。

### 4.4 release 的钱来自现有预算，claim 有实际保护

tag 8 在相同当前 parent、完整评估及 adoption gate 后，核 allocation root、total、bundle 和 component 身份；创建不存在的 release，原 sender 真实 debit budget，记录 maturity、deadline、claims，并更新 `model:current`。tag 9 由 claim owner 签名，核成熟期/截止期、CID 未领取、allocation proof、sender、score/marker、remaining，再实际 credit 并记录领取。

`model_composition_v6::validate` 还会按安装的 author→source 映射先聚合完整 parent-relative deltas，实际构造完整组合、每个 source alone 和完整 source omission。它的 omission weight 来自实际正确数差值，按 source 统一舍入/cap 后才分配到贡献者，wire weight 只能是规定 marker，不能自报贡献价值。原 source game 的身份含 context、任务、parent、完整 deltas、budget 和冻结 caps。

这仍是固定整数任务上的局部 counterfactual。作者映射不是未知 Sybil 的独立来源证明；omit-one 也不是一般 Shapley 或全局 coalition incentive guarantee。fees 在该规则中明确独立，全部收集、训练、失败搜索、传输、重新验证及服务机会成本没有被这个 gain score 消去。[source composition 与实际分配](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/trillionnium/crates/trnm-mvcc-fee/src/model_composition_v6.rs)。

开发 profile 的 `public_reward_eligible:false` 不意味着上述开发余额变化不存在。准确表述是：它具备真实执行的开发资金分配机制，同时主动拒绝将其结果资格外推到公开网络奖励。

## 5. 原生 payment readback 与 M12 的真正边界

### 5.1 NativeFundingOwner 的真实 Node 实现

`NativeFundingOwnerV1` 是受信 host 集成边界，不是供远端调用者实现的密码学证明接口。实际 `impl NativeFundingOwnerV1 for Node` 从原当前 owner 读取 active anchor、generation、完整状态和 exact funding row，并在读前后检查 epoch。

`Node::native_payment_observation` 沿真实已发布分支查找精确 operation；deltas 仅定位候选，选中后重新执行原交易/mandatory 路径，并核 receipt、source、beneficiary、gross debit 和实际账户 credit。只能从真实 canonical observer 回调构成付款观察。仅同 beneficiary 出现一笔余额增量，不够成为该 operation 的付款证据。

本地 budget journal 的 `record_native_payment` 只记录这个已发生的普通付款，根本没有 mint/account credit API。`Positive` 是本地 outcome，不会自行创造链上金额；`NoGain` 完成服务仍可观察 Task/Quota 费用，而不应被改称学习奖励。`reobserve_native_payment` 再读当前 chain，保留历史金额和物理成本，不在 reorg 后把过去付款或未知外部效果抹掉然后重新派工。[原 Node 资金 owner](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/trillionnium/crates/trnm-pon-node/src/store/funding.rs)；[实际付款重放](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/trillionnium/crates/trnm-pon-node/src/store/funding/payment.rs)；[单调本地 budget journal](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/trillionnium/crates/trnm-service-settlement/src/native_budget.rs)。

这条 production-shaped owner seam 可以复用来确认未来评估服务是否真正支付；它不能作为独立业务收益、完整物理成本或不可回滚系统资格的替代。源码也明确整个本地数据库被 operator 回退到旧备份超出其 anti-rollback 保证，未知物理用量按原 reservation 消耗而非零成本。

### 5.2 通用 consumption settlement 是另一套候选内核

`ConsumptionSettlementStoreV1 → engine::settle` 核 bootstrap trust 中的 task/lease/result/asset、exact revisions、双方 receipts/rollup、原双签、challenge window、资金守恒和一次性状态，确实能写其本地 SQLite 的 account/escrow。

但是其 `ConsumptionCommittedExecutionContextV1` 是公开的 local CAS 输入，bootstrap 的 FinalValid 和初始资金也是受信 verifier 输入；库注释明确它们不是链上 finality 或跨内核权限。初始全 crate 源码检索未找到把该通用 store 自动接成 Node 的共识付款后门。当前 Node native funding 使用的是上一节的真实 owner readback。

因此不能拿一个用自造 trust bundle 创建的 M12 SQLite fixture 去宣布链上付费或原用户模型收益已发生。[M12 库边界](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/trillionnium/crates/trnm-service-settlement/src/lib.rs)；[settle 实现](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/trillionnium/crates/trnm-service-settlement/src/engine.rs)；[SQLite store](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/trillionnium/crates/trnm-service-settlement/src/store.rs)。

## 6. 与 Hepta 条件 utility 证明的最小真实连接

下列是最小协议/实现义务，而不是本轮已实现的功能。现有条件数值定理只有在其前提被真实 owner 满足后，才可由正确的消费接口使用。

| 必需事实 | 已有可复用点 | 尚需闭合 |
| --- | --- | --- |
| exact candidate/parent 和模型 ABI | Node 原件加载、M06 parent/current 检查、Hepta 冷 artifact 执行 | Hepta Q24/Circuit 到 Chain 新明确 model/evaluation profile；不能把它冒充原整数 ILM family |
| 同样实际运行的 baseline 和 candidate | Chain 整数 evidence 的重复执行；Hepta 三路径 heldout 数值切片 | 接真实独立任务，保留每条失败/弃权；同一 parent/base/decoder/generation 和全部实际输出 |
| 冻结、不泄漏、独立的 consumer B | pinned task-window 原件/签名机制 | 真实 B 身份和需求、全部候选训练/retention/exposure lineage、冻结采样；来源 hash 或不同公钥不等于独立性 |
| 原始轨迹和训练授权 | Hepta 原 Replay/ModelUpdate/current-revalidate owner | 与 exact training attempt、输入投影、candidate、评估权的显式 binding；没有从录制或保存自动生出的 grant |
| 全尝试成本及净收益 | Native budget/effect journal、真实 payment observer | 所有失败训练/调参/选择/重试/传输/验证/serve 成本；测量来源和未知项的有限保守界限；费用和效用采用同一声明计量单位 |
| 一次性奖励和 current owner | 原 release/claim 去重、任务 nonce/resolution、SQLite owner、当前 payment observation | 新资格对象绑定 network/parameters、profile、candidate/parent、plan/cohort、完整 attempt ledger、当前原权限及撤销状态；消费时由原 owner 原子保留使用身份 |
| 可声明的奖励结论 | 现有 funded service 的真实付款方/仲裁方裁决 | 明确裁决的信任假设；若要求链独立验 utility，则需要独立新 verifier/profile 和协议资格，不能只加 signature/hash 字段 |

可先用已有 funded service 承载“按明确规则完成评估服务”的付费：在真实 payer/arbitrator owner 内校验完整 evidence bundle、当前源授权与约定结果，再由其原合法签名入口裁决。该步骤无须改变矿工补贴和 fork weight，但它得到的是**有前提、有明确裁决主体的服务结算**。

若目标是“任何人提供的 Cell 更新都可由公开网络自动证明净效用并领取学习奖励”，则必须新增严格的模型/评估消费协议。现有 `check_reveal` 会强制 wire score 等于原整数计算结果，因此直接塞入一个 Hepta score/digest 本来就不应该通过。新的能力须由实际 evaluator owner 构造，保留可拒绝、撤销、冷重放及未知状态；不能以 `verify(caller_digest)==true` 代替这些工作。

原 task-window 不会凭签名证明 source-owner 的 grant 或用户 B 的独立性；同理，强 witness 和原子 claim 只能证明哪个资格被消费，不能从缺失的事实中创造 utility。没有真实 B 和完整成本材料时，这个 blocker 必须保留，不能用 fixture 封口。

## 7. 定向风险判断与本轮没有做的变更

对三条核心消费者，已核到以下具体防线：private WorkCheckedPacket 的 exact packet、实际 proof A/B 与注册材料绑定、真实 source/evaluator/payer 的签名入口、exact account nonce、当前 parent、task/release/current row、领取去重、成熟/截止期和原事务写入。公共 `State`、`NativeFundingObservationV1` 或 `ConsumptionCommittedExecutionContextV1` 可被 caller 构造，是其受信宿主/纯内核 API 的边界；没有证据表明任意远端 JSON 能直接进入 Node 的私有 commit 能力。

仍然重要、但不是局部无政策修复的问题：

- 已知公开任务可以被反复研究，有限集合 gain 不是未见任务泛化。
- 多个合法签名或安装的 author/source map 不证明真实需求独立，更不证明无关联方自流量。
- 同一 arithmetic product 可以只记一次有用产出，同时后续合法 W1 区块照原规则获得 subsidy；不能据字段名声称奖励都来自新增模型贡献。
- 计算正确性不证明最低训练/出块物理成本，优化算法、复用、硬件和跨任务摊销仍是独立研究义务。
- Hepta source/ModelUpdate/current-owner 与 Chain candidate/reward owner 尚无经真实用户材料验证的完整桥接；通用 M12 fixture 不填补该缺口。

当前顶层配置也明确 `quality_is_work:false`、`historical_training_is_fresh_work:false`、`cost_hardness_accepted:false`、`work_profile_qualified:false`、`public_model_efficacy_measured:false`、`production_consensus_activation:false`。这些与实际调用链一致，不能为关闭 blocker 而改成 true。[当前 main 配置](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/config/pon-nakamoto-v1.json)。

本轮没有执行链上交易、没有经济政策变更、没有源码修补，也没有另开 Cargo/大 CI/训练。执行过的是初始只读 preflight、固定源码提取、只读 GitHub 原件获取、逐字比较与 22 项 Git blob/SHA-256 核验。原环境故障和未知结果已单列，旧测试通过记录没有被继承为新 utility 资格。
