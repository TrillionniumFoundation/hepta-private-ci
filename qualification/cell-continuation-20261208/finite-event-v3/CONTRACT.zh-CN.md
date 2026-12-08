# 有限测试失败事件 v3：联合采样与 checker 身份

本阶段闭合事件合同的字段缺口，并保持原有历史证据与权限边界。没有执行候选程序，没有模型前向或重新拟合。
新模块为 `source_memory_domain/finite_event.py`；旧 v2 合同、四个 core 源码与 checkpoint 53d 的原字节均未修改。

## 必须绑定的公开字段

| 层 | v3 必填内容 |
| --- | --- |
| 事件 | `finite_test_failure`、明确 domain、完整 test_protocol |
| 预算与执行 | planned_check_count 为 1 至 1000000 的精确 int；sequential；protocol revision |
| 边际分布 | 与 domain 相同的 id/version；公开 descriptor SHA256；均匀有限 population 的大小 |
| 联合采样 | 三个明确 law 之一、law revision、对应 replacement、fresh_suite；无放回时预算不得超过 population |
| sampler | id、revision、完整 source manifest SHA256 与 runtime semantics SHA256 |
| 停止 | fixed_count 或 first_failure；中断保留部分观察 |
| 聚合 | any_failure、revision、未完整观察且未看到失败时保持 unknown |
| checker | id/revision、source/runtime/public-spec SHA256；精确内置类型与值比较；exception/timeout/transport 口径 |

v1 已保存的反例中，四点域 D={-333333334,0,1,2} 的同一个程序只有一个失败点。n=4 的三个联合采样律分别给出 175/256、1/4、1，而其边际分布和预算相同。这个反例要求绑定联合采样律；本阶段不追加执行或重新生成标签。
只支持明确列出的均匀有限域采样语法；非均匀、适应性或固定抽样表等方案须有另行审查的版本，不能借现有 law 的名字接入。

## API 与签名边界

`validate_finite_contract_v3` 拒绝缺字段、隐藏输入、权威旗标、不一致的 marginal/replacement、不合法 count 与未注册语义；它只验证声明形状与内部一致性，不认证实现。
`finite_binding_from_legacy` 保留原 binding 的完整 SHA256 与五个学习器身份，始终将 original_train_event、original_calibration_event 和新 receipt 置 null。当前计划不能回填旧数据的历史测试事件。
`finite_statement_for` 将两个 split 的完整事件合同 SHA256 与学习器身份一起放进新版本 statement。沿用 Ed25519 数学验签信封；旧 statement 的签名不能用于新事件。
`assess_finite_binding` 对缺失历史事件返回 UNBOUND；任一 split 的 domain/protocol 不明、事件不匹配或签名损坏均不能放行。即使声明完全一致且数学签名通过，也只返回 CONSISTENT_UNANCHORED。
`aggregate_observed_checks` 只解释 caller 提供的有限标签：已观察失败则 failure，完整且全部成功才 pass，其余 unknown。transport 永远 unknown；超时/异常严格遵循显式口径；first_failure 后的额外观察被拒绝。它不执行、不认证 checker，也不产生概率。

9 项最终单元测试通过，包含每个原始 split、同 D/n 不同联合律、所有身份变更、真实 Ed25519 statement 变更，以及部分观察/异常聚合。测试耗时 0.029 秒；实际 solve、NN 前向、训练或校准拟合及独立科学确认样本均为 0。
descriptor 的 SHA256 是内容承诺，当前尚无该 descriptor 原件的可信解析、实际 sampler/checker 一致性或 owner/native 执行见证。故 `descriptors_attested=false`、`qualified_risk=null`、`native_authority=false`、NO_ADOPTION 固定成立。
这完成事件表示与比较条件，尚未补足旧 53d 数据集缺失的历史测试计划，也未证明跨任务选择或校准可迁移。服务接线必须产生新的源码/估计器 artifact epoch，不能重用已经封存的旧 manifest。
